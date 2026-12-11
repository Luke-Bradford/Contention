// Destruction D (#617; docs/design/destruction.md 3.2, 10, 12, 13, 15): lone trees as map entries: the
// `trees` array of a map file, the matrix column and the class `tree`, points from impacts (with splash), the
// fall direction, trunks on the grid (the row that stops wheels), a crusher felling a tree and clearing a
// trunk, the wheeled squads that plan again when a trunk closes their route, the hash and the snapshot.
// T-TREE-1 to 12; the numbering is this file's (the design's T-DESTR list ends at 17).
//
// Unless stated: grid G0, 64 x 64 cells (128 m) of open ground, one tree T0 at (41, 41) (cell (20, 20)),
// height 10 m. Impacts land through the real step 5b path (WorldTestAccess::queueRound) from an unarmed
// player-1 firer far away. "hook" = WorldTestAccess.

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <fstream>
#include <functional>
#include <memory>
#include <sstream>
#include <string>
#include <tuple>
#include <type_traits>
#include <utility>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

DataTables makeTables() {
    DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    DataTables d = r.tables;
    d.combat->classes[static_cast<std::size_t>(UnitClass::Infantry)].suppressible = false;
    UnitDef u = d.units[*d.unitIndex("adc_rifle_squad")];
    u.size = 1;
    u.hp = 1000000;
    u.weapons = {};
    u.id = "test_dummy";
    d.units.push_back(u);
    return d;
}

const DataTables& tables() {
    static const DataTables t = makeTables();
    return t;
}

const CombatRules& rules() {
    return *tables().combat;
}

std::uint32_t unit(const char* id) {
    const auto u = tables().unitIndex(id);
    REQUIRE(u);
    return *u;
}

std::uint32_t weapon(const char* id) {
    const auto w = tables().weaponIndex(id);
    REQUIRE(w);
    return *w;
}

using Dress = std::function<void(GameplayGrid&)>;

MapTree tree(const char* id, float x, float y, float height = 10) {
    return {.id = id, .x = x, .y = y, .heightM = height, .asset = "tree_birch"};
}

struct Rig {
    GameplayGrid grid;
    std::vector<MapBuilding> buildings;
    std::vector<MapTree> trees;
    std::unique_ptr<World> world;
    WorldConfig config;
    std::uint32_t firer = kNoSoldier;
};

std::unique_ptr<Rig> rig(const Dress& dress = {}, std::vector<MapTree> trees = {tree("t0", 41, 41)},
                         const DataTables* data = &tables(), std::uint32_t pathExpansions = 0) {
    auto g = GameplayGrid::create(64, 64);
    REQUIRE(g);
    if (dress) dress(*g);
    g->rebuildCosts(data->terrain);
    auto r = std::make_unique<Rig>(Rig{*g, {}, std::move(trees), nullptr, {}});
    r->config = {.seed = 7, .data = data, .grid = &r->grid, .buildings = &r->buildings, .trees = &r->trees};
    if (pathExpansions > 0) r->config.pathExpansionsPerTick = pathExpansions;
    r->world = std::make_unique<World>(r->config);
    return r;
}

std::uint32_t spawn(World& w, PlayerId p, Vec2 at, std::uint32_t unitType) {
    const auto i = static_cast<std::uint32_t>(w.soldierCount());
    w.submit(
        {.tick = w.tick(), .player = p, .type = CommandType::SpawnSquad, .target = at, .unitType = unitType});
    w.submit({.tick = w.tick(),
              .player = p,
              .type = CommandType::SetFireMode,
              .squad = i,
              .fireMode = FireMode::HoldFire});
    w.step();
    REQUIRE(w.soldierCount() == i + 1);
    WorldTestAccess::place(w, i, at);
    return i;
}

void queue(Rig& r, const char* weaponId, Vec2 at) {
    if (r.firer == kNoSoldier) r.firer = spawn(*r.world, 1, {120, 120}, unit("test_dummy"));
    WorldTestAccess::queueRound(*r.world, r.firer, weapon(weaponId), at);
}

// One impact of `weaponId` at `at`; the step it lands in is run.
void impact(Rig& r, const char* weaponId, Vec2 at) {
    queue(r, weaponId, at);
    r.world->step();
}

// The TreeDamaged events of the last step as (tree, state).
using TreeEvents = std::vector<std::pair<std::uint32_t, std::int32_t>>;
TreeEvents treeEvents(const World& w) {
    TreeEvents out;
    for (const CombatEvent& e : w.events())
        if (e.type == CombatEventType::TreeDamaged) out.emplace_back(e.tree, e.treeState);
    return out;
}

std::size_t countEvents(const World& w, CombatEventType type) {
    return std::size_t(std::count_if(w.events().begin(), w.events().end(),
                                     [&](const CombatEvent& e) { return e.type == type; }));
}

struct Costs {
    Cost foot, wheeled, tracked;
    bool operator==(const Costs&) const = default;
};
Costs costs(const World& w, CellXY c) {
    const GameplayGrid& g = *w.grid();
    return {g.costAt(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Foot),
            g.costAt(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Wheeled),
            g.costAt(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Tracked)};
}
constexpr Cost kNo = kImpassable;
using Cells = std::vector<CellXY>;
using Trees = std::remove_reference_t<decltype(WorldTestAccess::treeStates(std::declval<World&>()))>;

float dist(Vec2 a, Vec2 b) {
    return std::sqrt(float((a.x - b.x) * (a.x - b.x) + (a.y - b.y) * (a.y - b.y)));
}

// The impact point inside cell (20, 20) that makes T0 (41, 41) fall in direction d (0..7 = E, NE, N, NW, W,
// SW, S, SE): on the opposite side of the tree, 0.8 m off.
Vec2 blastFor(int d) {
    constexpr int dx[8] = {1, 1, 0, -1, -1, -1, 0, 1}, dy[8] = {0, 1, 1, 1, 0, -1, -1, -1};
    return {41.f - 0.8f * float(dx[d]), 41.f - 0.8f * float(dy[d])};
}

void waterOutside(GameplayGrid& g, std::uint32_t x0, std::uint32_t x1) {
    for (std::uint32_t y = 0; y < 64; ++y)
        for (std::uint32_t x = 0; x < 64; ++x)
            if (x < x0 || x > x1) g.setTerrain(x, y, TerrainClass::Water);
}

// Water outside cells x0..x1 on rows y0..y1: a corridor a trunk can fill from side to side.
void corridor(GameplayGrid& g, std::uint32_t y0, std::uint32_t y1, std::uint32_t x0, std::uint32_t x1) {
    for (std::uint32_t y = y0; y <= y1; ++y)
        for (std::uint32_t x = 0; x < 64; ++x)
            if (x < x0 || x > x1) g.setTerrain(x, y, TerrainClass::Water);
}

// A strip of ground, cells x = 14..24, with a road in x = 19..21 and water either side: the only way north.
void strip(GameplayGrid& g) {
    waterOutside(g, 14, 24);
    for (std::uint32_t y = 0; y < 64; ++y)
        for (std::uint32_t x = 19; x <= 21; ++x)
            g.setTerrain(x, y, TerrainClass::Road);
}

} // namespace

namespace doctest {
template <> struct StringMaker<Costs> {
    static String convert(const Costs& c) {
        return String(std::to_string(int(c.foot)).c_str()) + "/" + std::to_string(int(c.wheeled)).c_str() +
               "/" + std::to_string(int(c.tracked)).c_str();
    }
};
} // namespace doctest

TEST_CASE("T-TREE-1: the data: the class, the column, and each bad shape fails naming its path") {
    const DestructionRules& ds = rules().destruction;
    REQUIRE(ds.enabled);
    const DestructionClassRules& tr = ds.cls(DestructionClass::Tree);
    REQUIRE(tr.states.size() == 4);
    CHECK(tr.states[0].id == "standing");
    CHECK(tr.states[1].id == "stripped");
    CHECK(tr.states[1].points == 20);
    CHECK(tr.states[1].slot == -1); // the picture only: no row
    CHECK(ds.treeSnapped == 2);
    CHECK(ds.treeFelled == 3);
    CHECK(tr.states[2].points == 40);
    CHECK(tr.states[3].points == 80);
    CHECK(tr.crush == 3);
    CHECK(ds.slotsUsed == 15); // 13 of the other classes, and one row each for snapped and felled
    // The trunk row (destruction.md 10): heavy / 0.3 / 0 / peek / foot x2.0 / wheels none / tracked x1.5.
    for (std::int32_t k : {2, 3}) {
        REQUIRE(tr.states[std::size_t(k)].row);
        const DestructionRow& row = *tr.states[std::size_t(k)].row;
        CHECK(row.sight.cover == CoverClass::Heavy);
        CHECK(row.sight.concealment == doctest::Approx(0.3));
        CHECK(row.sight.opacity == doctest::Approx(0));
        CHECK(row.sight.peek);
        CHECK(row.mult[std::size_t(Mobility::Foot)] == doctest::Approx(2.0));
        CHECK(row.mult[std::size_t(Mobility::Wheeled)] == 0); // the one passable cell a state closes
        CHECK(row.mult[std::size_t(Mobility::Tracked)] == doctest::Approx(1.5));
        CHECK(rules().lowFeature(destructionFeature(std::size_t(tr.states[std::size_t(k)].slot))));
    }
    // The tree column of the matrix is the forest column's numbers (destruction.md 10), row by row.
    REQUIRE(ds.matrix.size() >= 20);
    for (const auto& [id, pts] : ds.matrix)
        CHECK_MESSAGE(pts[std::size_t(DestructionClass::Tree)] == pts[std::size_t(DestructionClass::Forest)],
                      id);

    const std::string good = [] {
        std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
        REQUIRE(in);
        std::ostringstream ss;
        ss << in.rdbuf();
        return ss.str();
    }();
    const auto load = [](const std::string& text) {
        DataLoadResult r;
        parseCombatRulesJson(text, "combat_rules.json", r);
        return r;
    };
    REQUIRE(load(good).ok());
    const auto swap = [&](const std::string& from, const std::string& to) {
        std::string s = good;
        const auto at = s.find(from);
        REQUIRE(at != std::string::npos);
        REQUIRE(s.find(from, at + 1) == std::string::npos);
        s.replace(at, from.size(), to);
        return s;
    };
    const auto fails = [&](const std::string& text, const std::string& path) {
        const DataLoadResult r = load(text);
        CAPTURE(path);
        CHECK_FALSE(r.ok());
        CHECK(std::any_of(r.errors.begin(), r.errors.end(),
                          [&](const std::string& e) { return e.find(path) != std::string::npos; }));
    };
    fails(swap("{\"id\": \"snapped\"", "{\"id\": \"cracked\""), "destruction.classes.tree");
    fails(swap("\"crush\": \"felled\",", ""), "destruction.classes.tree: needs a crush state");
    fails(swap("{\"id\": \"snapped\", \"points\": 40,", "{\"id\": \"snapped\", \"points\": 15,"),
          "destruction.classes.tree.states[2].points");
    // Optional means optional: no class, or a matrix row without the column, loads (trees then do not fall /
    // take no points).
    {
        const std::size_t from = good.find(",\n      \"tree\": {\n        \"crush\"");
        REQUIRE(from != std::string::npos);
        const std::size_t to = good.find("\n    }\n  }\n}", from); // the end of the tree block
        REQUIRE(to != std::string::npos);
        const DataLoadResult r = load(good.substr(0, from) + good.substr(to));
        REQUIRE(r.ok());
        CHECK(r.tables.combat->destruction.treeSnapped == -1);
        CHECK(r.tables.combat->destruction.treeFelled == -1);
        CHECK(r.tables.combat->destruction.cls(DestructionClass::Tree).states.empty());
        CHECK(r.tables.combat->destruction.slotsUsed == 13);
    }
    {
        const DataLoadResult r = load(swap("\"building\": 8, \"tree\": 10}", "\"building\": 8}"));
        REQUIRE(r.ok());
        const auto& m = r.tables.combat->destruction.matrix;
        const auto it =
            std::find_if(m.begin(), m.end(), [](const auto& e) { return e.first == "mortar_81"; });
        REQUIRE(it != m.end());
        CHECK(it->second[std::size_t(DestructionClass::Tree)] == 0);
        CHECK(it->second[std::size_t(DestructionClass::Forest)] == 10);
    }
}

TEST_CASE("T-TREE-2: the map's `trees` array: fields, decimals, and each bad entry fails naming it") {
    const auto map = [](const std::string& trees) {
        return std::string(R"({"version": 1, "id": "t", "name": "t", "doc": "", "size_m": 64,
          "default_terrain": "open", "terrain": [], "relief": [], "features": [])") +
               (trees.empty() ? "" : ", \"trees\": " + trees) + "}";
    };
    const auto load = [&](const std::string& trees) {
        return parseMapJson(map(trees), "t.json", tables().terrain, &rules().destruction);
    };
    const auto fails = [&](const std::string& trees, const std::string& path) {
        const MapLoadResult r = load(trees);
        CAPTURE(trees);
        CHECK_FALSE(r.ok());
        CHECK(std::any_of(r.errors.begin(), r.errors.end(),
                          [&](const std::string& e) { return e.find(path) != std::string::npos; }));
    };
    {
        const MapLoadResult r =
            load(R"([{"id": "a", "at": [12.5, 40.25], "height_m": 14.5, "asset": "tree_birch"},
                                          {"id": "b", "at": [0, 63.99], "height_m": 60, "asset": "tree_oak"}])");
        REQUIRE(r.ok());
        REQUIRE(r.map->trees.size() == 2);
        CHECK(r.map->trees[0].id == "a");
        CHECK(r.map->trees[0].x == Scalar(12.5));
        CHECK(r.map->trees[0].y == Scalar(40.25));
        CHECK(r.map->trees[0].heightM == Scalar(14.5));
        CHECK(r.map->trees[0].asset == "tree_birch");
        CHECK(r.map->trees[1].y == doctest::Approx(63.99));
    }
    CHECK(load("").ok());   // no key: no trees
    CHECK(load("[]").ok()); // an empty array
    CHECK(load("[]").map->trees.empty());
    fails(R"({"id": "a"})", "trees: must be an array");
    fails(R"([7])", "trees[0]: must be an object");
    fails(R"([{"at": [1, 1], "height_m": 5, "asset": "x"}])", "trees[0]: missing 'id'");
    fails(R"([{"id": "a", "height_m": 5, "asset": "x"}])", "trees[0]: missing 'at'");
    fails(R"([{"id": "a", "at": [1, 1], "asset": "x"}])", "trees[0]: missing 'height_m'");
    fails(R"([{"id": "a", "at": [1, 1], "height_m": 5}])", "trees[0]: missing 'asset'");
    fails(R"([{"id": "a", "at": [64, 1], "height_m": 5, "asset": "x"}])", "trees[0].at");
    fails(R"([{"id": "a", "at": [1, 64.0], "height_m": 5, "asset": "x"}])", "trees[0].at");
    fails(R"([{"id": "a", "at": [-0.5, 1], "height_m": 5, "asset": "x"}])", "trees[0].at");
    fails(R"([{"id": "a", "at": [1], "height_m": 5, "asset": "x"}])", "trees[0].at");
    fails(R"([{"id": "a", "at": ["1", 1], "height_m": 5, "asset": "x"}])", "trees[0].at");
    fails(R"([{"id": "a", "at": [1, 1], "height_m": 0, "asset": "x"}])", "trees[0].height_m");
    fails(R"([{"id": "a", "at": [1, 1], "height_m": 60.5, "asset": "x"}])", "trees[0].height_m");
    fails(R"([{"id": "a", "at": [1, 1], "height_m": -3, "asset": "x"}])", "trees[0].height_m");
    fails(R"([{"id": "a", "at": [1, 1], "height_m": 5, "asset": "x"},
              {"id": "a", "at": [3, 3], "height_m": 5, "asset": "x"}])",
          "trees[1].id: 'a' listed twice");
    {
        std::string many = "[";
        for (std::size_t k = 0; k <= kMaxMapTrees; ++k)
            many += std::string(k ? "," : "") + R"({"id": "t)" + std::to_string(k) +
                    R"(", "at": [1, 1], "height_m": 5, "asset": "x"})";
        fails(many + "]", "trees: has more than");
        many.resize(many.rfind(",{"));
        CHECK(load(many + "]").ok()); // exactly kMaxMapTrees entries
        CHECK(load(many + "]").map->trees.size() == kMaxMapTrees);
    }
}

TEST_CASE("T-TREE-3: the fall direction: the nearest of eight, E for a tie or no vector") {
    const auto dir = [](float x, float y) { return WorldTestAccess::fallDirection({x, y}); };
    CHECK(dir(1, 0) == 0);
    CHECK(dir(1, 1) == 1);
    CHECK(dir(0, 1) == 2);
    CHECK(dir(-1, 1) == 3);
    CHECK(dir(-1, 0) == 4);
    CHECK(dir(-1, -1) == 5);
    CHECK(dir(0, -1) == 6);
    CHECK(dir(1, -1) == 7);
    // The sector edges are at 22.5 degrees (tan = 0.41421356): just inside each side.
    CHECK(dir(1, 0.41f) == 0);
    CHECK(dir(1, 0.42f) == 1);
    CHECK(dir(0.42f, 1) == 1);
    CHECK(dir(0.41f, 1) == 2);
    CHECK(dir(1, -0.41f) == 0);
    CHECK(dir(1, -0.42f) == 7);
    CHECK(dir(-1, 0.41f) == 4);
    CHECK(dir(-1, 0.42f) == 3);
    // No vector, and a vector that is not finite: the tie rule gives the lowest index, E.
    CHECK(dir(0, 0) == 0);
    CHECK(dir(std::nanf(""), 1) == 0);
    // Length does not matter.
    CHECK(dir(900, 900) == 1);
    CHECK(dir(0.001f, -0.001f) == 7);
}

TEST_CASE(
    "T-TREE-4: impacts: points like the cells (full in cell(I), half in the splash), states and events") {
    struct Row {
        const char* weapon;
        Vec2 at;
        std::int32_t points, state;
    };
    const Row rows[] = {
        {"cannon_120", {41, 41}, 20, 1},   // k 0: the tree's own cell, 20 = stripped
        {"cannon_120", {43, 41}, 0, 0},    // the next cell: splash 0
        {"mortar_81", {41, 41}, 10, 0},    // 10 < 20
        {"mortar_120", {41, 41}, 30, 1},   // 30
        {"mortar_120", {43, 41}, 15, 0},   // k 1, one cell off: 30 / 2
        {"mortar_120", {45, 41}, 0, 0},    // two cells off: out of reach
        {"howitzer_155", {41, 41}, 60, 2}, // 60 >= 40: snapped
        {"howitzer_155", {45, 41}, 30, 1}, // k 2, two cells off: 30
        {"howitzer_155", {47, 41}, 0, 0},  // three cells off
        {"howitzer_155", {45, 45}, 30, 1}, // two cells off diagonally (Chebyshev 2)
        {"howitzer_155", {47, 45}, 0, 0},  // (23, 22): 3 cells in x
        {"rocket_122", {41, 41}, 50, 2},   {"agl_40", {41, 41}, 4, 0},
        {"rifle_556", {41, 41}, 0, 0}, // no HE, no impact at all
        {"hmg_127", {41, 41}, 0, 0},
    };
    for (const Row& row : rows) {
        CAPTURE(row.weapon);
        CAPTURE(row.at.x);
        CAPTURE(row.at.y);
        auto r = rig();
        World& w = *r->world;
        impact(*r, row.weapon, row.at);
        CHECK(w.treePoints(0) == row.points);
        CHECK(w.treeState(0) == row.state);
        CHECK(treeEvents(w) == (row.state > 0 ? TreeEvents{{0, row.state}} : TreeEvents{}));
        // An impact on the tree's own point is no vector at all: a tree that falls falls E (T-TREE-3).
        CHECK(w.treeFallDir(0) == (row.state >= 2 ? 0 : -1));
    }
}

TEST_CASE("T-TREE-4: two impacts in a tick add and give one event at the highest state; each state once") {
    auto r = rig();
    World& w = *r->world;
    queue(*r, "cannon_120", {41, 41});
    queue(*r, "cannon_120", {41.4f, 41});
    queue(*r, "cannon_120", {40.6f, 41});
    queue(*r, "cannon_120", {41, 40.6f});
    r->world->step();
    CHECK(w.treePoints(0) == 80);
    CHECK(treeEvents(w) == TreeEvents{{0, 3}}); // stripped and snapped skipped: one event, felled
    CHECK(w.treeState(0) == 3);
    impact(*r, "howitzer_155", {41, 41});
    CHECK(treeEvents(w).empty()); // nothing above felled
    CHECK(w.treePoints(0) == 140);
    // From stripped to snapped to felled on separate ticks: one event each.
    auto s = rig();
    impact(*s, "mortar_120", {41, 41});
    CHECK(treeEvents(*s->world) == TreeEvents{{0, 1}});
    impact(*s, "mortar_120", {41, 41});
    CHECK(treeEvents(*s->world) == TreeEvents{{0, 2}}); // 60: snapped
    impact(*s, "mortar_120", {41, 41});
    CHECK(treeEvents(*s->world) == TreeEvents{{0, 3}}); // 90 >= 80: felled
}

TEST_CASE(
    "T-TREE-5: a tree falls away from the blast, one of eight ways; its trunk is the walk from its cell") {
    constexpr int dx[8] = {1, 1, 0, -1, -1, -1, 0, 1}, dy[8] = {0, 1, 1, 1, 0, -1, -1, -1};
    for (int d = 0; d < 8; ++d) {
        CAPTURE(d);
        auto r = rig();
        World& w = *r->world;
        impact(*r, "howitzer_155", blastFor(d));
        REQUIRE(w.treeState(0) == 2);
        CHECK(w.treeFallDir(0) == d);
        // Snapped: 10 m / 2 = 5 m = 3 cells, the tree's own cell first.
        Cells want;
        for (int k = 0; k < 3; ++k)
            want.push_back({20 + dx[d] * k, 20 + dy[d] * k});
        CHECK(w.treeTrunk(0) == want);
        for (const CellXY c : want) {
            const Feature f = w.grid()->featureAt(std::uint32_t(c.x), std::uint32_t(c.y));
            CHECK(f != Feature::None);
            CHECK(rules().featureSight(f).cover == CoverClass::Heavy);
            CHECK(costs(w, c) ==
                  Costs{38, kNo, 34}); // open 19 / 19 / 22 x 2.0 / none / x 1.5 (34: 33 rounded up)
        }
        CHECK(w.grid()->featureAt(std::uint32_t(20 + dx[d] * 3), std::uint32_t(20 + dy[d] * 3)) ==
              Feature::None);
        // Felled: the whole 10 m = 5 cells, along the same line; the snapped cells stay.
        impact(*r, "howitzer_155", blastFor((d + 4) % 8)); // from the other side: the direction is kept
        REQUIRE(w.treeState(0) == 3);
        CHECK(w.treeFallDir(0) == d);
        want.clear();
        for (int k = 0; k < 5; ++k)
            want.push_back({20 + dx[d] * k, 20 + dy[d] * k});
        CHECK(w.treeTrunk(0) == want);
        CHECK(costs(w, want.back()) == Costs{38, kNo, 34});
    }
    // The length: ceil(length / 2 m) cells, the tree's own included (a 9 m tree: snapped 4.5 m = 3 cells,
    // felled 9 m = 5; a 4 m tree: snapped 1 cell, felled 2; a 0.5 m sapling: 1 and 1).
    for (const auto& [height, snapped, felled] :
         {std::tuple{9.f, 3, 5}, {4.f, 1, 2}, {0.5f, 1, 1}, {12.f, 3, 6}}) {
        CAPTURE(height);
        auto r = rig({}, {tree("t", 41, 41, height)});
        impact(*r, "howitzer_155", blastFor(0));
        CHECK(int(r->world->treeTrunk(0).size()) == snapped);
        impact(*r, "howitzer_155", blastFor(0));
        CHECK(int(r->world->treeTrunk(0).size()) == felled);
    }
}

TEST_CASE("T-TREE-6: a trunk stops before a feature, another trunk and the edge of the grid") {
    {
        // A wall in cell (22, 20): the felled trunk E has 2 of its 5 cells. A holed wall is still a wall.
        auto r = rig([](GameplayGrid& g) { g.setFeature(22, 20, Feature::Wall); });
        impact(*r, "howitzer_155", blastFor(0));
        impact(*r, "howitzer_155", blastFor(0));
        REQUIRE(r->world->treeState(0) == 3);
        CHECK(r->world->treeTrunk(0) == Cells{{20, 20}, {21, 20}});
        CHECK(rules().featureSight(r->world->grid()->featureAt(22, 20)).cover !=
              CoverClass::Heavy); // holed or rubble
        CHECK(r->world->cellState({22, 20}, DestructionClass::Wall) > 0);
    }
    {
        // A wall cell a tank has already flattened (gone: no feature) does not stop the trunk, and the
        // trunk's row stays on it whatever happens to the wall's entry: the cell is re-settled and still
        // reads the trunk.
        auto r = rig([](GameplayGrid& g) { g.setFeature(22, 20, Feature::Wall); });
        World& w = *r->world;
        WorldTestAccess::setCellState(w, {22, 20}, DestructionClass::Wall,
                                      w.cellGoneState(DestructionClass::Wall));
        REQUIRE(w.grid()->featureAt(22, 20) == Feature::None);
        impact(*r, "howitzer_155", blastFor(0));
        impact(*r, "howitzer_155", blastFor(0));
        REQUIRE(w.treeTrunk(0).size() == 5);
        const Feature f = w.grid()->featureAt(22, 20);
        CHECK(f != Feature::None);
        CHECK(rules().featureSight(f).cover == CoverClass::Heavy);
        CHECK(costs(w, {22, 20}) == Costs{38, kNo, 34});
        WorldTestAccess::settleCell(w, {22, 20});
        CHECK(w.grid()->featureAt(22, 20) == f);
        CHECK(w.cellState({22, 20}, DestructionClass::Wall) == w.cellGoneState(DestructionClass::Wall));
    }
    {
        // The tree stands in the last two columns: the trunk ends at the edge.
        auto r = rig({}, {tree("edge", 125, 41)});
        impact(*r, "howitzer_155", {124.2f, 41});
        impact(*r, "howitzer_155", {124.2f, 41});
        CHECK(r->world->treeCell(0) == CellXY{62, 20});
        CHECK(r->world->treeTrunk(0) == Cells{{62, 20}, {63, 20}});
        auto s = rig({}, {tree("edge", 127.5f, 41)});
        impact(*s, "howitzer_155", {127.2f, 41});
        CHECK(s->world->treeTrunk(0) == Cells{{63, 20}}); // snapped: a 5 m trunk would be 3 cells, it has 1
    }
    {
        // T1 stands in cell (23, 20), under T0's felled trunk (cells 20..24): when it falls E its first cell
        // is taken, so its trunk is empty. T2 at (53, 41), cell (26, 20), falls W: cells 26 and 25, then T0's
        // cell 24 is in the way.
        auto r = rig({}, {tree("t0", 41, 41), tree("t1", 47, 41), tree("t2", 53, 41)});
        World& w = *r->world;
        impact(*r, "howitzer_155", blastFor(0));
        impact(*r, "howitzer_155", blastFor(0));
        REQUIRE(w.treeTrunk(0).size() == 5);
        impact(*r, "howitzer_155", {46.2f, 41}); // T1 alone: T0 and T2 are 3 cells off
        impact(*r, "howitzer_155", {46.2f, 41});
        REQUIRE(w.treeState(1) == 3);
        CHECK(w.treeFallDir(1) == 0);
        CHECK(w.treeTrunk(1).empty());
        CHECK_FALSE(w.treeCleared(1));
        CHECK(w.treeTrunk(0).size() == 5); // T0's trunk is untouched
        impact(*r, "howitzer_155", {53.8f, 41});
        impact(*r, "howitzer_155", {53.8f, 41});
        REQUIRE(w.treeState(2) == 3);
        CHECK(w.treeFallDir(2) == 4);
        CHECK(w.treeTrunk(2) == Cells{{26, 20}, {25, 20}});
    }
}

TEST_CASE("T-TREE-7: a trunk closes wheels on a road, slows men and tanks, and leaves sight alone") {
    const auto road = [](GameplayGrid& g) {
        for (std::uint32_t y = 0; y < 64; ++y)
            for (std::uint32_t x = 21; x <= 24; ++x)
                g.setTerrain(x, y, TerrainClass::Road);
    };
    auto control = rig(road, {});
    auto r = rig(road);
    World& w = *r->world;
    const CellXY on{22, 20};
    const Costs before = costs(*control->world, on);
    REQUIRE(before.wheeled != kNo);
    REQUIRE(w.grid()->passable(22, 20, Mobility::Wheeled));
    impact(*r, "howitzer_155", blastFor(0));
    impact(*r, "howitzer_155", blastFor(0));
    REQUIRE(w.treeState(0) == 3);
    REQUIRE(w.treeTrunk(0).size() == 5);
    const Costs after = costs(w, on);
    CHECK(after.wheeled == kNo);
    CHECK_FALSE(w.grid()->passable(22, 20, Mobility::Wheeled));
    CHECK(std::abs(int(after.foot) - 2 * int(before.foot)) <= 1);
    CHECK(std::abs(int(after.tracked) - 3 * int(before.tracked) / 2) <= 1);
    CHECK(w.grid()->passable(22, 20, Mobility::Foot));
    CHECK(w.grid()->passable(22, 20, Mobility::Tracked));
    // Sight: opacity 0, so a ray along the trunk is clear; cover heavy (a man behind it).
    CHECK(rules().featureSight(w.grid()->featureAt(22, 20)).opacity == Scalar(0));
    CHECK(losOpacity(w.grid(), rules(), {10, 20}, {30, 20}) == Scalar(0));
    // A trunk is neither a wall nor a hedge: a charge cannot breach it.
    CHECK_FALSE(w.isBreachableCell({22, 20}));
}

TEST_CASE(
    "T-TREE-8: the direction comes from the heaviest impact of the tick (the first on a tie) and is kept") {
    {
        // A ring impact 2 cells east (30 points) queued before the centre one (60): the centre one decides.
        auto r = rig();
        queue(*r, "howitzer_155", {45, 41});
        queue(*r, "howitzer_155", {40.2f, 41}); // away from I: E
        r->world->step();
        CHECK(r->world->treePoints(0) == 90);
        CHECK(treeEvents(*r->world) == TreeEvents{{0, 3}});
        CHECK(r->world->treeFallDir(0) == 0);
        CHECK(r->world->treeTrunk(0).size() == 5);
    }
    for (bool eastFirst : {true, false}) {
        // Two centre impacts of 60: the first queued decides.
        CAPTURE(eastFirst);
        auto r = rig();
        queue(*r, "howitzer_155", eastFirst ? Vec2{40.2f, 41} : Vec2{41.8f, 41});
        queue(*r, "howitzer_155", eastFirst ? Vec2{41.8f, 41} : Vec2{40.2f, 41});
        r->world->step();
        CHECK(r->world->treeFallDir(0) == (eastFirst ? 0 : 4));
    }
    {
        // Snapped from the west side, then felled by one from the east: the direction stays E.
        auto r = rig();
        impact(*r, "howitzer_155", {40.2f, 41});
        REQUIRE(r->world->treeFallDir(0) == 0);
        impact(*r, "howitzer_155", {41.8f, 41});
        CHECK(r->world->treeState(0) == 3);
        CHECK(r->world->treeFallDir(0) == 0);
    }
    {
        // A tick with no tree points leaves the heaviest-impact record alone for the next one: an impact 3
        // cells off gives a tree nothing, so a later one decides alone.
        auto r = rig();
        impact(*r, "howitzer_155", {47, 41});
        CHECK(r->world->treePoints(0) == 0);
        impact(*r, "howitzer_155", {41, 41.8f});
        CHECK(r->world->treeFallDir(0) == 6); // I north of the tree: away is S
    }
}

TEST_CASE("T-TREE-9: a tank fells the tree it enters along its step and clears a trunk it enters") {
    struct Run {
        std::unique_ptr<Rig> r;
        std::vector<Tick> damaged, cleared;
    };
    const auto drive = [](const char* unitId, Vec2 from, Vec2 to, std::int32_t before, Dress dress = {}) {
        Run run;
        run.r = rig(dress);
        World& w = *run.r->world;
        if (before > 0) {
            if (before == 1)
                impact(*run.r, "howitzer_155", {40.2f, 41}); // snapped, falling E
            else
                impact(*run.r, "mortar_120", {41, 41}); // stripped
        }
        const std::uint32_t i = spawn(w, 0, from, unit(unitId));
        w.submit({.tick = w.tick(),
                  .player = 0,
                  .type = CommandType::Move,
                  .squad = w.soldierSquad(i),
                  .target = to});
        for (int k = 0; k < 700; ++k) {
            w.step();
            if (countEvents(w, CombatEventType::TreeDamaged)) run.damaged.push_back(w.tick());
            if (countEvents(w, CombatEventType::TreeCleared)) run.cleared.push_back(w.tick());
        }
        return run;
    };
    constexpr int dx[8] = {1, 1, 0, -1, -1, -1, 0, 1}, dy[8] = {0, 1, 1, 1, 0, -1, -1, -1};
    struct Way {
        Vec2 from, to;
        int dir;
    };
    for (const Way& way : {Way{{31, 41}, {71, 41}, 0}, Way{{61, 41}, {21, 41}, 4}, Way{{41, 31}, {41, 61}, 2},
                           Way{{41, 61}, {41, 21}, 6}}) {
        CAPTURE(way.dir);
        const Run run = drive("adc_mbt", way.from, way.to, 0);
        const World& w = *run.r->world;
        REQUIRE(run.damaged.size() == 1);
        REQUIRE(run.cleared.size() == 1);
        CHECK(run.damaged[0] <
              run.cleared[0]); // laid when it entered the tree's cell, cleared on the next one
        CHECK(w.treeState(0) == 3);
        CHECK(w.treeFallDir(0) == way.dir);
        CHECK(w.treeCleared(0));
        CHECK(w.treeTrunk(0).empty());
        for (int k = 0; k < 5; ++k)
            CHECK(w.grid()->featureAt(std::uint32_t(20 + dx[way.dir] * k),
                                      std::uint32_t(20 + dy[way.dir] * k)) == Feature::None);
        CHECK(costs(w, {20 + dx[way.dir] * 2, 20 + dy[way.dir] * 2}) == costs(*rig({}, {})->world, {20, 20}));
        CHECK(w.treePoints(0) >= 80);
    }
    {
        // A snapped tree (HE from the west, trunk cells 20..22 of row 20) in a corridor of ground three cells
        // wide (rows 15..25): the trunk fills it from side to side, and a tank driving north must cross it
        // (tracks pass a trunk at x1.5). It clears all three cells at once when it enters the first, and the
        // tree stays snapped (the tank did not enter its own cell, (20, 20), first: it came up column 21 or
        // 22).
        const Run run =
            drive("adc_mbt", {43, 31}, {43, 61}, 1, [](GameplayGrid& g) { corridor(g, 15, 25, 20, 22); });
        const World& w = *run.r->world;
        CHECK(run.damaged.empty()); // the snapping was before the drive was recorded
        REQUIRE(run.cleared.size() == 1);
        CHECK(w.treeState(0) == 2);
        CHECK(w.treeCleared(0));
        for (std::uint32_t x : {20u, 21u, 22u})
            CHECK(w.grid()->featureAt(x, 20) == Feature::None);
        // ... and more HE fells it again: the trunk is laid anew, the whole 5 cells, not cleared.
        Rig& r = *run.r;
        impact(r, "howitzer_155", {41.8f, 41});
        CHECK(w.treeState(0) == 3);
        CHECK_FALSE(w.treeCleared(0));
        CHECK(w.treeTrunk(0).size() == 5);
    }
    {
        // A snapped tree (trunk E) driven over from the south: the tank enters its cell, clears the trunk,
        // fells the tree again; the direction stays E (the trunk lies E of the tree, not N along the tank's
        // step).
        const Run run = drive("adc_mbt", {41, 31}, {41, 61}, 1);
        const World& w = *run.r->world;
        CHECK(w.treeState(0) == 3);
        CHECK(w.treeFallDir(0) == 0);
        CHECK(w.treeTrunk(0) == Cells{{20, 20}, {21, 20}, {22, 20}, {23, 20}, {24, 20}});
        CHECK_FALSE(w.treeCleared(0));
    }
    {
        // A tree already felled and cleared is left alone by the next tank: no event, no trunk laid again.
        Run run = drive("adc_mbt", {31, 41}, {71, 41}, 0);
        World& w = *run.r->world;
        REQUIRE(w.treeCleared(0));
        const std::uint32_t second = spawn(w, 0, {31, 41}, unit("adc_mbt"));
        w.submit({.tick = w.tick(),
                  .player = 0,
                  .type = CommandType::Move,
                  .squad = w.soldierSquad(second),
                  .target = {65, 41}});
        std::size_t damaged = 0, cleared = 0;
        for (int k = 0; k < 400; ++k) {
            w.step();
            damaged += countEvents(w, CombatEventType::TreeDamaged);
            cleared += countEvents(w, CombatEventType::TreeCleared);
        }
        CHECK(w.soldierPosition(second).x > 62); // it did drive through the tree's cell
        CHECK(damaged == 0);
        CHECK(cleared == 0);
        CHECK(w.treeCleared(0));
        CHECK(w.treeTrunk(0).empty());
    }
    {
        // A stripped tree driven over: felled along the step, at once.
        const Run run = drive("adc_mbt", {31, 41}, {71, 41}, 2);
        CHECK(run.r->world->treeState(0) == 3);
        CHECK(run.r->world->treeFallDir(0) == 0);
    }
    for (const char* other : {"adc_ltv", "test_dummy"}) {
        // Wheels and men do not crush: the tree stands, whatever their step.
        CAPTURE(other);
        const Run run = drive(other, {31, 41}, {71, 41}, 0);
        CHECK(run.damaged.empty());
        CHECK(run.r->world->treeState(0) == 0);
        CHECK(run.r->world->treeFallDir(0) == -1);
    }
}

TEST_CASE("T-TREE-10: a wheeled squad plans again round a trunk that closes its road") {
    const auto lone = [](float height) { return std::vector<MapTree>{tree("t", 49, 61, height)}; };
    struct Out {
        std::unique_ptr<Rig> r;
        std::uint32_t car = 0;
        std::size_t moveFailed = 0;
        float westmost = 1000;     // the least x the car had while its y was in the tree's row
        bool onClosedCell = false; // after the fall, the car stood in a cell wheels cannot enter
        bool fell = false;
    };
    const auto drive = [&](float height, bool fall, bool wheeledStart, Dress dress = strip) {
        Out o;
        o.r = rig(dress, lone(height));
        World& w = *o.r->world;
        o.car = spawn(w, 0, wheeledStart ? Vec2{45, 61} : Vec2{41, 10}, unit("adc_ltv"));
        const auto move = [&] {
            w.submit({.tick = w.tick(),
                      .player = 0,
                      .type = CommandType::Move,
                      .squad = w.soldierSquad(o.car),
                      .target = {41, 120}});
        };
        if (!wheeledStart) move();
        for (int k = 0; k < 900; ++k) {
            if (fall && k == (wheeledStart ? 5 : 40)) {
                for (int n = 0; n < 4; ++n)
                    queue(*o.r, "cannon_120", {49.8f, 61}); // E of the tree: it falls W
                o.fell = true;
            }
            if (wheeledStart && k == 20) move();
            w.step();
            o.moveFailed += countEvents(w, CombatEventType::MoveFailed);
            const Vec2 p = w.soldierPosition(o.car);
            if (p.y > 58 && p.y < 64) o.westmost = std::min(o.westmost, float(p.x));
            const CellXY c = cellOf(p);
            if (o.fell && w.treeState(0) == 3 &&
                !w.grid()->passable(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Wheeled) &&
                !wheeledStart)
                o.onClosedCell = true;
        }
        return o;
    };
    {
        // Control: no tree falls. The car stays on the road (x 38..44) and arrives.
        const Out o = drive(12, false, false);
        CHECK(o.moveFailed == 0);
        CHECK(o.westmost > 38);
        CHECK(dist(o.r->world->soldierPosition(o.car), {41, 120}) < 3.f);
    }
    {
        // A 12 m tree falls W over cells x 24..19 of its row: the road is shut at that row. Open ground on
        // cells x 14..18 is not: the car plans again, drives round the trunk's end, and arrives; it never
        // stood in a cell wheels cannot enter.
        const Out o = drive(12, true, false);
        REQUIRE(o.r->world->treeState(0) == 3);
        CHECK(o.r->world->treeTrunk(0).size() == 6);
        CHECK(o.moveFailed == 0);
        CHECK(o.westmost < 37.9f); // round the end of the trunk: west of the road
        CHECK_FALSE(o.onClosedCell);
        CHECK(dist(o.r->world->soldierPosition(o.car), {41, 120}) < 3.f);
    }
    {
        // A 24 m tree reaches the water on the other side: no way north. The plan fails: one MoveFailed, the
        // car halts south of the trunk and the squad is no longer moving.
        const Out o = drive(24, true, false);
        CHECK(o.r->world->treeTrunk(0).size() == 12);
        CHECK(o.moveFailed == 1);
        const Vec2 p = o.r->world->soldierPosition(o.car);
        CHECK(p.y < 60);
        CHECK(p.y > 11);
        CHECK_FALSE(o.r->world->squads()[o.r->world->soldierSquad(o.car)].moving);
    }
    {
        // A squad still waiting for its path when the trunk is laid asks again: the search may have read the
        // open cells (a path budget of 5 expansions a tick makes the wait long).
        auto r = rig(strip, lone(12), &tables(), 5);
        World& w = *r->world;
        const std::uint32_t car = spawn(w, 0, {41, 10}, unit("adc_ltv"));
        const std::uint32_t sq = w.soldierSquad(car);
        w.submit(
            {.tick = w.tick(), .player = 0, .type = CommandType::Move, .squad = sq, .target = {41, 120}});
        w.step();
        w.step();
        const std::uint32_t before = w.squads()[sq].pathTicket;
        REQUIRE(before != 0); // still searching
        for (int n = 0; n < 4; ++n)
            queue(*r, "cannon_120", {49.8f, 61});
        w.step();
        REQUIRE(w.treeState(0) == 3);
        CHECK(w.squads()[sq].pathTicket != 0);
        CHECK(w.squads()[sq].pathTicket != before);
        std::size_t failed = 0;
        for (int k = 0; k < 1500; ++k) {
            w.step();
            failed += countEvents(w, CombatEventType::MoveFailed);
        }
        CHECK(failed == 0);
        CHECK(dist(w.soldierPosition(car), {41, 120}) < 3.f);
    }
    {
        // A trunk laid in the crush step shuts the road too: a tank drives west over the tree (cells 26 to 24
        // of its row, open ground east of the road this time) and fells it across the road, with a car on its
        // way north. The step the tank fells it, the car has asked for a new path.
        auto r = rig(
            [](GameplayGrid& g) {
                strip(g);
                g.setTerrain(25, 30, TerrainClass::Open);
            },
            lone(12));
        World& w = *r->world;
        const std::uint32_t car = spawn(w, 0, {41, 10}, unit("adc_ltv"));
        const std::uint32_t sq = w.soldierSquad(car);
        w.submit(
            {.tick = w.tick(), .player = 0, .type = CommandType::Move, .squad = sq, .target = {41, 120}});
        const std::uint32_t tank = spawn(w, 0, {51, 61}, unit("adc_mbt"));
        w.submit({.tick = w.tick(),
                  .player = 0,
                  .type = CommandType::Move,
                  .squad = w.soldierSquad(tank),
                  .target = {35, 61}});
        std::size_t failed = 0;
        bool saw = false;
        for (int k = 0; k < 900; ++k) {
            w.step();
            failed += countEvents(w, CombatEventType::MoveFailed);
            if (countEvents(w, CombatEventType::TreeDamaged)) {
                saw = true;
                CHECK(w.treeFallDir(0) == 4);
                CHECK(w.squads()[sq].pathTicket != 0);
            }
        }
        CHECK(saw);
        CHECK(failed == 0);
        CHECK(dist(w.soldierPosition(car), {41, 120}) < 3.f);
    }
    {
        // Tracks cross a trunk (x1.5): a tank keeps the path it has, and clears the trunk where it meets it.
        auto r = rig(strip, lone(12));
        World& w = *r->world;
        const std::uint32_t tank = spawn(w, 0, {41, 10}, unit("adc_mbt"));
        const std::uint32_t sq = w.soldierSquad(tank);
        w.submit(
            {.tick = w.tick(), .player = 0, .type = CommandType::Move, .squad = sq, .target = {41, 120}});
        for (int k = 0; k < 40; ++k)
            w.step();
        const std::vector<Vec2> path = w.squads()[sq].path;
        REQUIRE_FALSE(path.empty());
        for (int n = 0; n < 4; ++n)
            queue(*r, "cannon_120", {49.8f, 61});
        std::size_t failed = 0, cleared = 0;
        for (int k = 0; k < 900; ++k) {
            w.step();
            failed += countEvents(w, CombatEventType::MoveFailed);
            cleared += countEvents(w, CombatEventType::TreeCleared);
            if (k == 2) {
                REQUIRE(w.treeState(0) == 3);
                CHECK(w.squads()[sq].path == path); // not planned again
            }
        }
        CHECK(failed == 0);
        CHECK(cleared == 1);
        CHECK(dist(w.soldierPosition(tank), {41, 120}) < 3.f);
    }
    {
        // A car standing on a cell that closes under it leaves it: its new order plans from the closed cell.
        const Out o = drive(12, true, true);
        REQUIRE(o.r->world->treeState(0) == 3);
        REQUIRE_FALSE(o.r->world->grid()->passable(22, 30, Mobility::Wheeled)); // the cell it was on
        CHECK(o.moveFailed == 0);
        CHECK(dist(o.r->world->soldierPosition(o.car), {41, 120}) < 3.f);
    }
}

TEST_CASE(
    "T-TREE-11: the hash covers each piece of tree state; trees that are never touched change nothing else") {
    auto r = rig({}, {tree("a", 41, 41), tree("b", 81, 81)});
    World& w = *r->world;
    impact(*r, "howitzer_155", blastFor(0));
    REQUIRE(w.treeState(0) == 2);
    const std::uint64_t base = w.stateHash();
    const auto changes = [&](const std::function<void(Trees&)>& edit) {
        auto s = rig({}, {tree("a", 41, 41), tree("b", 81, 81)});
        impact(*s, "howitzer_155", blastFor(0));
        REQUIRE(s->world->stateHash() == base); // two runs agree
        auto& t = WorldTestAccess::treeStates(*s->world);
        edit(t);
        return s->world->stateHash() != base;
    };
    CHECK(changes([](auto& t) { t[1].points = 5; }));
    CHECK(changes([](auto& t) { t[1].state = 1; }));
    CHECK(changes([](auto& t) { t[0].points += 1; }));
    CHECK(changes([](auto& t) { t[0].state = 3; }));
    CHECK(changes([](auto& t) { t[0].dir = 2; }));
    CHECK(changes([](auto& t) { t[0].cleared = true; }));
    CHECK(changes([](auto& t) { t[0].trunk.pop_back(); }));
    CHECK(changes([](auto& t) { t[0].trunk[1].y += 1; }));
    CHECK_FALSE(changes([](auto&) {})); // the control: an edit that edits nothing
    // The world with trees (never touched) is not the world without them: the table is hashed.
    auto none = rig({}, {});
    auto some = rig({}, {tree("a", 41, 41)});
    none->world->step();
    some->world->step();
    CHECK(none->world->stateHash() != some->world->stateHash());
    // Trees on rules with no tree class are ignored: no trees, no hash term, the same world.
    DataTables noClass = tables();
    noClass.combat->destruction.classes[std::size_t(DestructionClass::Tree)] = {};
    noClass.combat->destruction.treeSnapped = noClass.combat->destruction.treeFelled = -1;
    noClass.combat->destruction.slotsUsed = 13;
    auto ignored = rig({}, {tree("a", 41, 41)}, &noClass);
    auto bare = rig({}, {}, &noClass);
    ignored->world->step();
    bare->world->step();
    CHECK(ignored->world->treeCount() == 0);
    CHECK(ignored->world->stateHash() == bare->world->stateHash());
}

TEST_CASE("T-TREE-11: trees survive a snapshot, mid-battle, and the copy steps on identically") {
    // b stands in a corridor (rows 30..45, cells x 20..22) that its snapped trunk fills across: the tank must
    // cross it.
    auto r = rig([](GameplayGrid& g) { corridor(g, 30, 45, 20, 22); },
                 {tree("a", 41, 41), tree("b", 41, 81), tree("c", 81, 101)});
    World& w = *r->world;
    impact(*r, "howitzer_155", {40.2f, 41});
    impact(*r, "howitzer_155", {40.2f, 41}); // a: felled E
    impact(*r, "howitzer_155", {40.2f, 81}); // b: snapped E
    impact(*r, "mortar_120", {81, 101});     // c: stripped
    const std::uint32_t tank = spawn(w, 0, {43, 61}, unit("adc_mbt"));
    w.submit({.tick = w.tick(),
              .player = 0,
              .type = CommandType::Move,
              .squad = w.soldierSquad(tank),
              .target = {43, 95}});
    for (int k = 0; k < 200; ++k) // the tank crosses b's trunk on its way north
        w.step();
    REQUIRE(w.treeState(0) == 3);
    REQUIRE(w.treeState(1) >= 2);
    REQUIRE(w.treeState(2) == 1);
    REQUIRE(w.treeCleared(1));
    const auto saved = w.saveSnapshot();
    auto copy = World::loadSnapshot(saved, r->config);
    REQUIRE(copy);
    CHECK(copy->stateHash() == w.stateHash());
    CHECK(copy->grid()->contentHash() == w.grid()->contentHash());
    for (std::uint32_t t = 0; t < 3; ++t) {
        CHECK(copy->treeState(t) == w.treeState(t));
        CHECK(copy->treePoints(t) == w.treePoints(t));
        CHECK(copy->treeFallDir(t) == w.treeFallDir(t));
        CHECK(copy->treeCleared(t) == w.treeCleared(t));
        CHECK(copy->treeTrunk(t) == w.treeTrunk(t));
    }
    CHECK(copy->treeTrunk(0).size() == 5);
    for (int k = 0; k < 300; ++k) {
        w.step();
        copy->step();
        REQUIRE(copy->stateHash() == w.stateHash());
    }
    // And fresh: save before anything fell, load, then everything falls.
    auto fresh = rig({}, {tree("a", 41, 41)});
    auto loaded = World::loadSnapshot(fresh->world->saveSnapshot(), fresh->config);
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == fresh->world->stateHash());
}

TEST_CASE("T-TREE-11: a snapshot's tree block is checked: a flag that disagrees, a state that cannot be") {
    const auto made = [](Dress dress = {}) {
        auto r = rig(dress, {tree("a", 41, 41), tree("b", 81, 81), tree("a2", 41.5f, 41.5f)});
        impact(*r, "howitzer_155", {40.2f, 41});
        impact(*r, "howitzer_155", {40.2f, 41}); // a and a2 (same cell): both felled E; a's trunk wins
        return r;
    };
    {
        auto r = made();
        REQUIRE(r->world->treeState(0) == 3);
        REQUIRE(r->world->treeTrunk(0).size() == 5);
        REQUIRE(r->world->treeTrunk(2).empty()); // a2's way was taken
        REQUIRE(World::loadSnapshot(r->world->saveSnapshot(), r->config));
        // The flag: a save with trees is refused by a config without them, and the other way round.
        WorldConfig without = r->config;
        without.trees = nullptr;
        CHECK_FALSE(World::loadSnapshot(r->world->saveSnapshot(), without));
        auto bare = rig({}, {});
        WorldConfig with = bare->config;
        std::vector<MapTree> trees = {tree("a", 41, 41)};
        with.trees = &trees;
        CHECK_FALSE(World::loadSnapshot(bare->world->saveSnapshot(), with));
        // The count: a config with other trees.
        std::vector<MapTree> other = {tree("a", 41, 41)};
        WorldConfig fewer = r->config;
        fewer.trees = &other;
        CHECK_FALSE(World::loadSnapshot(r->world->saveSnapshot(), fewer));
    }
    const auto bad = [&](const std::function<void(Trees&)>& edit) {
        auto r = made();
        edit(WorldTestAccess::treeStates(*r->world));
        return !World::loadSnapshot(r->world->saveSnapshot(), r->config);
    };
    CHECK(bad([](auto& t) { t[0].dir = -1; })); // fallen with no direction
    CHECK(bad([](auto& t) { t[0].dir = 8; }));  // not one of eight
    CHECK(bad([](auto& t) { t[1].dir = 3; }));  // a direction on a tree that stands
    CHECK(bad([](auto& t) {
        t[0].dir = -1; // fallen, no direction, and no trunk to give it away
        t[0].trunk.clear();
        t[0].cleared = true;
    }));
    CHECK(bad([](auto& t) { t[0].state = 1; })); // a direction before the tree fell
    CHECK(bad([](auto& t) { t[0].state = 9; })); // past the class's states
    CHECK(bad([](auto& t) { t[0].state = -1; }));
    CHECK(bad([](auto& t) { t[0].points = -1; }));
    CHECK(bad([](auto& t) { t[0].points = 1000000; }));          // over max_points
    CHECK(bad([](auto& t) { t[0].trunk.push_back({25, 20}); })); // one cell too long for a 10 m tree
    CHECK(bad([](auto& t) { t[0].trunk[2].y = 21; }));           // off the line of the fall
    CHECK(bad([](auto& t) { t[0].trunk[0] = {19, 20}; }));
    CHECK(bad([](auto& t) { t[0].cleared = true; }));            // cleared, yet a trunk lies there
    CHECK(bad([](auto& t) { t[1].trunk.push_back({40, 40}); })); // a trunk on a tree still standing
    CHECK(bad([](auto& t) { t[1].cleared = true; }));            // cleared before it fell
    CHECK(bad([](auto& t) {
        t[2].trunk = t[0].trunk;
        t[2].state = 3;
        t[2].dir = 0;
    })); // cells that are a's
    // Valid, if odd: a trunk that is a prefix (a feature stopped it), and a cleared one (empty).
    CHECK_FALSE(bad([](auto& t) { t[0].trunk.pop_back(); }));
    CHECK_FALSE(bad([](auto& t) {
        t[0].trunk.clear();
        t[0].cleared = true;
    }));
    CHECK_FALSE(bad([](auto&) {}));
}

TEST_CASE("T-TREE-12: the map 01 trees: the file's numbers, every tree on a clear cell, a felled avenue tree "
          "shuts the road") {
    const std::string file = std::string(CONTENTION_DATA_DIR) + "/maps/greybox_01/map.json";
    MapLoadResult m = loadMapFile(file, tables().terrain, &rules().destruction);
    REQUIRE(m.ok());
    const LoadedMap& map = *m.map;
    // The ids say how many of each kind (destruction.md 10; the generator is
    // simcore/tools/gen_map01_trees.py).
    std::vector<std::pair<std::string, std::size_t>> kinds = {
        {"tree_avenue_", 57}, {"tree_open_", 23}, {"tree_fruit_", 12}, {"tree_snag_", 6},
        {"tree_alder_", 4},   {"tree_ridge_", 3}, {"tree_lime_", 2},   {"tree_willow_", 2},
        {"tree_yard_", 4},    {"tree_plot_", 22}, {"tree_pine_", 4}};
    std::size_t total = 0;
    for (const auto& [prefix, n] : kinds) {
        const auto count =
            std::size_t(std::count_if(map.trees.begin(), map.trees.end(),
                                      [&](const MapTree& t) { return t.id.rfind(prefix, 0) == 0; }));
        CAPTURE(prefix);
        CHECK(count == n);
        total += n;
    }
    CHECK(map.trees.size() == total);
    CHECK(total == 139);
    // Every tree stands on a cell with no feature and no water, road, track or forest; one to a cell.
    std::vector<CellXY> cells;
    for (const MapTree& t : map.trees) {
        CAPTURE(t.id);
        REQUIRE((t.x >= 0 && t.x < Scalar(map.sizeM) && t.y >= 0 && t.y < Scalar(map.sizeM)));
        const CellXY c = cellOf({t.x, t.y});
        CHECK(map.grid.featureAt(std::uint32_t(c.x), std::uint32_t(c.y)) == Feature::None);
        const TerrainClass tc = map.grid.terrainAt(std::uint32_t(c.x), std::uint32_t(c.y));
        CHECK(tc != TerrainClass::Water);
        CHECK(tc != TerrainClass::Road);
        CHECK(tc != TerrainClass::Track);
        CHECK(tc != TerrainClass::Forest);
        CHECK(std::find(cells.begin(), cells.end(), c) == cells.end());
        cells.push_back(c);
    }
    // A World built on it: a 155 mm shell, then another, fell the avenue tree 0 across the road.
    std::vector<MapTree> trees = map.trees;
    WorldConfig cfg{.seed = 1,
                    .data = &tables(),
                    .grid = &map.grid,
                    .buildings = &map.buildings,
                    .props = &map.props,
                    .trees = &trees};
    World w(cfg);
    REQUIRE(w.treeCount() == map.trees.size());
    const MapTree& a = map.trees[0];
    REQUIRE(a.id == "tree_avenue_001");
    const CellXY ac = cellOf({a.x, a.y});
    const Vec2 from{(Scalar(ac.x) + Scalar(0.5)) * kCellSizeM + Scalar(0.9),
                    a.y}; // E of the tree: it falls W
    const std::uint32_t firer = spawn(w, 1, {20, 20}, unit("test_dummy"));
    for (int k = 0; k < 2; ++k) {
        WorldTestAccess::queueRound(w, firer, weapon("howitzer_155"), from);
        w.step();
    }
    REQUIRE(w.treeState(0) == 3);
    CHECK(w.treeFallDir(0) == 4);
    bool shut = false;
    for (const CellXY c : w.treeTrunk(0))
        shut |= map.grid.terrainAt(std::uint32_t(c.x), std::uint32_t(c.y)) == TerrainClass::Road &&
                !w.grid()->passable(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Wheeled) &&
                w.grid()->passable(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Foot);
    CHECK(shut);
    CHECK(map.grid.passable(std::uint32_t(ac.x - 2), std::uint32_t(ac.y),
                            Mobility::Wheeled)); // the input grid is untouched
}
