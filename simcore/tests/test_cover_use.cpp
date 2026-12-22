// Covered routes (#1364, docs/design/formations.md 14.2, 14.5): T-USE-1..3 (14.8), which cells are covered
// ground, the request flag in the queue's hash and save, and the cover_use block's loader. The map is the
// design's worked example: 64 x 64 cells of open ground, a wall on row 26 from x = 16 to 48, from (12, 32) to
// (52, 32), with the repository's data.

#include <doctest/doctest.h>

#include <algorithm>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <limits>
#include <optional>
#include <sstream>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/hash.h"
#include "simcore/los.h"
#include "simcore/path.h"
#include "simcore/snapshot.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const DataTables& realData() {
    static const DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    REQUIRE(r.tables.combat);
    REQUIRE(r.tables.combat->coverUse.present);
    return r.tables;
}

const CombatRules& rules() {
    return *realData().combat;
}

constexpr std::uint32_t kWallRow = 26;
constexpr GridCell kFrom{12, 32}, kTo{52, 32};

GameplayGrid openGrid(std::uint32_t width = 64, std::uint32_t height = 64) {
    auto g = GameplayGrid::create(width, height);
    REQUIRE(g);
    g->rebuildCosts(realData().terrain);
    return *g;
}

void setWall(GameplayGrid& g, Feature f, std::uint32_t row = kWallRow) {
    for (std::uint32_t x = 16; x <= 48; ++x)
        g.setFeature(x, row, f);
    g.rebuildCosts(realData().terrain);
}

GameplayGrid exampleGrid() {
    GameplayGrid g = openGrid();
    setWall(g, Feature::Wall);
    return g;
}

PathRequest request(bool covered, GridCell from = kFrom, GridCell to = kTo) {
    return {.start = from, .goal = to, .mobility = Mobility::Foot, .covered = covered};
}

// Cells of a route within 2 cells (Chebyshev) of the example's wall.
std::size_t besideWall(const std::vector<GridCell>& cells) {
    return std::size_t(std::count_if(cells.begin(), cells.end(), [](GridCell c) {
        return c.y + 2 >= kWallRow && c.y <= kWallRow + 2 && c.x >= 14 && c.x <= 50;
    }));
}

Vec2 centre(GridCell c) {
    return GameplayGrid::cellCentre(c.x, c.y);
}

// A squad of player 0 whose leader stands on kFrom's centre; steps once.
std::uint32_t spawnAtStart(World& w, std::uint32_t unitType, std::uint32_t count) {
    w.submit({.tick = w.tick(),
              .player = 0,
              .type = CommandType::SpawnSquad,
              .target = centre(kFrom),
              .count = count,
              .unitType = unitType});
    w.step();
    REQUIRE(!w.squads().empty());
    const auto si = std::uint32_t(w.squads().size() - 1);
    WorldTestAccess::place(w, w.squads()[si].leader, centre(kFrom));
    return si;
}

// Gives the order and steps until the path queue has answered it; the squad's whole path.
std::vector<Vec2> routeOf(World& w, std::uint32_t si, CommandType type, MovePace pace = MovePace::Normal) {
    w.submit({.tick = w.tick(), .player = 0, .type = type, .squad = si, .target = centre(kTo), .pace = pace});
    w.step();
    for (int t = 0; w.squadPathPending(si) && t < 200; ++t)
        w.step();
    REQUIRE_FALSE(w.squadPathPending(si));
    REQUIRE_FALSE(w.squads()[si].path.empty());
    return w.squads()[si].path;
}

// Whether a route has a waypoint beside the example's wall (the straight way never leaves row 32).
bool hugs(const std::vector<Vec2>& path) {
    return std::any_of(path.begin(), path.end(),
                       [](Vec2 p) { return p.y < Scalar(kWallRow + 3) * kCellSizeM; });
}

std::string combatRulesText() {
    std::ifstream f(std::filesystem::path(CONTENTION_DATA_DIR) / "combat_rules.json", std::ios::binary);
    REQUIRE(f.good());
    std::ostringstream s;
    s << f.rdbuf();
    return s.str();
}

DataLoadResult load(const std::string& text) {
    DataLoadResult r;
    parseCombatRulesJson(text, "combat_rules.json", r);
    return r;
}

std::string replaced(std::string s, const std::string& from, const std::string& to) {
    const std::size_t at = s.find(from);
    REQUIRE(at != std::string::npos);
    REQUIRE(s.find(from, at + 1) == std::string::npos);
    return s.replace(at, from.size(), to);
}

constexpr const char* kBlock = R"("cover_use": {
    "doc": "x",
    "route": {"open_penalty_pct": 50, "near_cells": 2},
    "dash": {"radius_cells": 8, "block_cells": 2, "gain_men": 2, "light_value": 0.5, "metres_per_man": 10,
             "forward_m": 12, "back_m": 4, "standoff_m": 20, "settle_s": 2},
    "run_to_cover": true
  })";

// combat_rules.json with its cover_use block replaced by `block` (its closing brace found by counting).
std::string withBlock(const std::string& block) {
    std::string s = combatRulesText();
    const std::size_t at = s.find("\"cover_use\": {");
    REQUIRE(at != std::string::npos);
    std::size_t end = s.find('{', at);
    int depth = 0;
    do {
        depth += s[end] == '{' ? 1 : s[end] == '}' ? -1 : 0;
        ++end;
    } while (depth > 0 && end < s.size());
    REQUIRE(depth == 0);
    return s.replace(at, end - at, block);
}

} // namespace

TEST_CASE("cover use: T-USE-1 a covered request walks along the wall, any other goes straight") {
    const GameplayGrid g = exampleGrid();
    Pathfinder finder(g, &rules());
    const PathResult fast = finder.find(request(false));
    REQUIRE(fast.status == PathStatus::Found);
    CHECK(fast.cost == 7600);
    CHECK(fast.cells.size() == 41);
    CHECK(besideWall(fast.cells) == 0);
    const PathResult covered = finder.find(request(true));
    REQUIRE(covered.status == PathStatus::Found);
    CHECK(covered.cost == 9139);
    CHECK(covered.cells.size() == 41);
    CHECK(besideWall(covered.cells) == 33);

    // open_penalty_pct 0, no cover_use block, or no rules at all: both go the shortest way.
    CombatRules off = rules();
    off.coverUse.openPenaltyPct = 0;
    CombatRules absent = rules();
    absent.coverUse = {};
    const CombatRules* const without[] = {&off, &absent, nullptr};
    for (const CombatRules* r : without) {
        Pathfinder plain(g, r);
        CHECK(plain.find(request(true)).cost == 7600);
        CHECK(plain.find(request(false)).cost == 7600);
    }
}

TEST_CASE("cover use: the penalty is an integer division of each step, straight and diagonal") {
    const GameplayGrid g = openGrid();
    CombatRules r = rules();
    r.coverUse.openPenaltyPct = 33;
    Pathfinder finder(g, &r);
    // Open ground costs 19 on foot: 190 + 190 x 33 / 100 = 190 + 62, and 266 + 266 x 33 / 100 = 266 + 87.
    CHECK(finder.find(request(true, {5, 5}, {6, 5})).cost == 252);
    CHECK(finder.find(request(true, {5, 5}, {6, 6})).cost == 353);
}

TEST_CASE("cover use: which cells are covered ground (14.2)") {
    CombatRules r = rules();
    // Whether entering `c` from its west neighbour is charged; the only cells a test changes are near c.
    const auto covered = [&](const GameplayGrid& g, GridCell c) {
        Pathfinder finder(g, &r);
        const auto base = std::uint64_t(g.costAt(c.x, c.y, Mobility::Foot)) * kStraightStep;
        const PathResult p = finder.find(request(true, {c.x - 1, c.y}, c));
        REQUIRE(p.status == PathStatus::Found);
        REQUIRE(p.cells.size() == 2);
        CHECK((p.cost == base || p.cost == base + base / 2));
        return p.cost == base;
    };
    SUBCASE("a feature's reach is Chebyshev near_cells, itself included") {
        GameplayGrid g = openGrid();
        g.setFeature(30, 30, Feature::Hedge);
        g.rebuildCosts(realData().terrain);
        CHECK(covered(g, {30, 30}));
        CHECK(covered(g, {32, 32}));
        CHECK(covered(g, {28, 28}));
        CHECK_FALSE(covered(g, {33, 30}));
        CHECK_FALSE(covered(g, {30, 33}));
        CHECK_FALSE(covered(g, {27, 30}));
        CHECK_FALSE(covered(g, {30, 27}));
        r.coverUse.nearCells = 0;
        CHECK(covered(g, {30, 30}));
        CHECK_FALSE(covered(g, {31, 30}));
    }
    SUBCASE("a feature in the map's corner, and the far corner") {
        GameplayGrid g = openGrid(64, 32);
        g.setFeature(0, 0, Feature::Hedge);
        g.setFeature(63, 31, Feature::Hedge);
        g.rebuildCosts(realData().terrain);
        CHECK(covered(g, {2, 2}));
        CHECK_FALSE(covered(g, {3, 2}));
        CHECK(covered(g, {61, 29}));
        CHECK_FALSE(covered(g, {60, 29}));
        CHECK(covered(g, {62, 31}));      // the last row
        CHECK_FALSE(covered(g, {63, 1})); // no wrap round a row's start, nor its end
        CHECK_FALSE(covered(g, {1, 30}));
    }
    SUBCASE("each feature by its own sight row") {
        std::size_t giving = 0;
        for (std::size_t f = 1; f < kFeatureCount; ++f) {
            CAPTURE(f);
            GameplayGrid g = openGrid();
            g.setFeature(30, 32, static_cast<Feature>(f)); // costs not rebuilt: (30, 30) stays open ground
            const bool gives = r.features[f].cover != CoverClass::None;
            giving += gives;
            CHECK(covered(g, {30, 30}) == gives);
        }
        CHECK(giving > 0);
        CHECK(giving < kFeatureCount - 1);
        CHECK(r.featureSight(Feature::Hulk).cover != CoverClass::None);
        CHECK(r.featureSight(Feature::BurningHulk).cover == CoverClass::None);
    }
    SUBCASE("a terrain class that gives cover covers its own cell only; a crater covers nothing") {
        for (const TerrainClass t : {TerrainClass::Forest, TerrainClass::Urban}) {
            GameplayGrid g = openGrid();
            g.setTerrain(30, 30, t);
            g.rebuildCosts(realData().terrain);
            CHECK(covered(g, {30, 30}));
            CHECK_FALSE(covered(g, {31, 30}));
        }
        GameplayGrid g = openGrid();
        g.setCraterState(30, 30, 1);
        REQUIRE(cellTerrainSight(&g, r, {30, 30}).cover != CoverClass::None); // it does cover a man
        CHECK_FALSE(covered(g, {30, 30}));
    }
}

TEST_CASE("cover use: T-USE-2 who keeps to cover, and the preview is the path the order gets") {
    const GameplayGrid g = exampleGrid();
    const WorldConfig config{.seed = 5, .data = &realData(), .grid = &g};
    const auto tank = realData().unitIndex("adc_mbt");
    REQUIRE(tank);

    SUBCASE("on foot: normal and careful along the wall, fast straight") {
        for (const auto& [pace, wall] :
             {std::pair{MovePace::Normal, true}, {MovePace::Careful, true}, {MovePace::Fast, false}}) {
            CAPTURE(int(pace));
            World w(config);
            const std::uint32_t si = spawnAtStart(w, kNoUnitType, 4);
            const std::vector<Vec2> preview = w.previewRoute(si, centre(kTo), pace);
            CHECK(routeOf(w, si, CommandType::Move, pace) == preview);
            CHECK(hugs(preview) == wall);
        }
    }
    SUBCASE("a tracked vehicle: straight at every pace") {
        for (const MovePace pace : {MovePace::Normal, MovePace::Careful, MovePace::Fast}) {
            World w(config);
            const std::uint32_t si = spawnAtStart(w, *tank, 1);
            const std::vector<Vec2> preview = w.previewRoute(si, centre(kTo), pace);
            CHECK(routeOf(w, si, CommandType::Move, pace) == preview);
            CHECK_FALSE(hugs(preview));
        }
    }
    SUBCASE("a fall-back goes straight; the Move that ends it is judged by its own pace") {
        World w(config);
        const std::uint32_t si = spawnAtStart(w, kNoUnitType, 4);
        for (const auto m : w.squads()[si].members) // the threat is west: the run goes east past the wall
            WorldTestAccess::setSuppression(w, m, 10, SuppressionState::None, w.tick(), Vec2{-200, 65});
        CHECK_FALSE(hugs(routeOf(w, si, CommandType::FallBack)));
        REQUIRE(w.squads()[si].fallingBack);
        // Not for want of a wall: a normal Move to the point it runs to keeps to the wall.
        const Vec2 end = w.squads()[si].destination;
        CHECK(hugs(w.previewRoute(si, end, MovePace::Normal)));
        CHECK_FALSE(hugs(w.previewRoute(si, end))); // its own pace now: fast
        const std::vector<Vec2> preview = w.previewRoute(si, centre(kTo), MovePace::Normal);
        CHECK(hugs(preview));
        CHECK(routeOf(w, si, CommandType::Move) == preview);
        CHECK_FALSE(w.squads()[si].fallingBack);
    }
    SUBCASE("a squad that breaks on a normal move runs straight, though its stored pace stays normal") {
        World w(config);
        const std::uint32_t si = spawnAtStart(w, kNoUnitType, 4);
        REQUIRE(w.squads()[si].pace == MovePace::Normal);
        for (const auto m : w.squads()[si].members)
            WorldTestAccess::setSuppression(w, m, 95, SuppressionState::Pinned, w.tick(), Vec2{-200, 65});
        for (int t = 0; (!w.squads()[si].broken || w.squadPathPending(si)) && t < 40; ++t)
            w.step();
        REQUIRE(w.squads()[si].broken);
        REQUIRE(w.squads()[si].fallingBack);
        REQUIRE(w.squads()[si].pace == MovePace::Normal);
        REQUIRE_FALSE(w.squads()[si].path.empty());
        CHECK_FALSE(hugs(w.squads()[si].path));
        WorldTestAccess::setBroken(w, si, false); // rallied: a normal Move to that point keeps to the wall
        CHECK(hugs(w.previewRoute(si, w.squads()[si].destination, MovePace::Normal)));
    }
    SUBCASE("broken alone and falling back alone each go straight at a stored normal pace") {
        // A dead leader makes the squad ask for its path again (#143) without a new order, so the new request
        // reads the flags as set here: neither (along the wall), broken only, falling back only.
        for (const auto& [broken, falling] : {std::pair{false, false}, {true, false}, {false, true}}) {
            CAPTURE(broken);
            CAPTURE(falling);
            World w(config);
            const std::uint32_t si = spawnAtStart(w, kNoUnitType, 4);
            REQUIRE(hugs(routeOf(w, si, CommandType::Move)));
            for (const auto m : w.squads()[si].members) {
                WorldTestAccess::place(w, m, centre(kFrom));
                if (broken) // above the rally threshold, so he stays broken
                    WorldTestAccess::setSuppression(w, m, 95, SuppressionState::Pinned, w.tick(),
                                                    std::nullopt);
            }
            WorldTestAccess::setBroken(w, si, broken);
            WorldTestAccess::setFallingBack(w, si, falling);
            const std::uint32_t old = w.squads()[si].leader;
            WorldTestAccess::kill(w, old);
            w.step();
            for (int t = 0; w.squadPathPending(si) && t < 40; ++t)
                w.step();
            const Squad& s = w.squads()[si];
            REQUIRE(s.leader != old);
            REQUIRE(s.pace == MovePace::Normal);
            REQUIRE(s.broken == broken);
            REQUIRE(s.fallingBack == falling);
            REQUIRE_FALSE(s.path.empty());
            CHECK(hugs(s.path) == (!broken && !falling));
        }
    }
    SUBCASE("a broken squad runs straight whatever pace the order carries") {
        World w(config);
        const std::uint32_t si = spawnAtStart(w, kNoUnitType, 4);
        WorldTestAccess::setBroken(w, si, true);
        for (const auto m : w.squads()[si].members)
            WorldTestAccess::setSuppression(w, m, 95, SuppressionState::Pinned, w.tick(), std::nullopt);
        const std::vector<Vec2> preview = w.previewRoute(si, centre(kTo), MovePace::Normal);
        CHECK_FALSE(hugs(preview));
        CHECK(routeOf(w, si, CommandType::Move) == preview);
        REQUIRE(w.squads()[si].broken);
    }
    SUBCASE("the default pace is the squad's own, and an out-of-range pace gives no route") {
        World w(config);
        const std::uint32_t si = spawnAtStart(w, kNoUnitType, 4);
        REQUIRE(w.squads()[si].pace == MovePace::Normal);
        CHECK(hugs(w.previewRoute(si, centre(kTo))));
        routeOf(w, si, CommandType::Move, MovePace::Fast);
        CHECK_FALSE(hugs(w.previewRoute(si, centre(kTo))));
        CHECK(w.previewRoute(si, centre(kTo), static_cast<MovePace>(kMovePaceCount)).empty());
    }
    SUBCASE("without the block every pace goes straight") {
        DataTables plain = realData(); // a deep copy: the tables hold their rules by value
        plain.combat->coverUse = {};
        REQUIRE(realData().combat->coverUse.present);
        World w({.seed = 5, .data = &plain, .grid = &g});
        const std::uint32_t si = spawnAtStart(w, kNoUnitType, 4);
        CHECK_FALSE(hugs(routeOf(w, si, CommandType::Move)));
    }
}

TEST_CASE("cover use: T-USE-3 the covered ground follows the grid") {
    GameplayGrid g = exampleGrid();
    Pathfinder finder(g, &rules());
    REQUIRE(finder.find(request(true)).cost == 9139);
    SUBCASE("the wall gone: the next covered request goes straight, all of it open ground") {
        setWall(g, Feature::None);
        finder.refreshCosts();
        const PathResult p = finder.find(request(true));
        CHECK(p.cost == 11400);
        CHECK(std::all_of(p.cells.begin(), p.cells.end(), [](GridCell c) { return c.y == 32; }));
    }
    SUBCASE("a grid with other dimensions: begin() rebuilds it") {
        g = openGrid(96, 64);
        setWall(g, Feature::Wall);
        CHECK(finder.find(request(true)).cost == 9139);
    }
    SUBCASE("a hulk appears in a World: its finder and a loaded one's plan like a fresh one") {
        World w({.seed = 5, .data = &realData(), .grid = &g});
        const std::uint32_t si = spawnAtStart(w, kNoUnitType, 1);
        const auto mbt = realData().unitIndex("adc_mbt");
        REQUIRE(mbt);
        w.submit({.tick = w.tick(),
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = centre({32, 40}),
                  .unitType = *mbt});
        w.step();
        const std::uint32_t tank = w.squads()[si + 1].members[0];
        const auto cost = [&] {
            Pathfinder own = WorldTestAccess::pathFinder(w), fresh(*w.grid(), &rules());
            const PathRequest past = request(true, {20, 40}, {46, 44});
            const std::uint64_t c = own.find(past).cost;
            CHECK(c == fresh.find(past).cost);
            return c;
        };
        const std::uint64_t before = cost();
        WorldTestAccess::markVehicle(w, tank, VehicleOutcome::KnockedOut);
        w.step();
        REQUIRE(w.grid()->featureAt(32, 40) == Feature::Hulk);
        CHECK(cost() != before); // the hulk is cover beside the way
        const std::optional<World> loaded =
            World::loadSnapshot(w.saveSnapshot(), {.seed = 5, .data = &realData(), .grid = &g});
        REQUIRE(loaded);
        Pathfinder own = WorldTestAccess::pathFinder(w), theirs = WorldTestAccess::pathFinder(*loaded);
        const PathRequest past = request(true, {20, 40}, {46, 44});
        CHECK(own.find(past).cost == theirs.find(past).cost);
    }
}

TEST_CASE("cover use: a covered request in the queue is hashed, saved and searched on") {
    const GameplayGrid g = exampleGrid();
    const auto hashOf = [](const PathQueue& q) {
        StateHasher h;
        q.hashInto(h);
        return h.value();
    };
    // The flag alone tells two queues apart, waiting and being searched.
    for (const std::uint32_t budget : {0u, 1u}) {
        CAPTURE(budget);
        PathQueue a(g, &rules()), b(g, &rules());
        a.submit(request(true));
        b.submit(request(false));
        a.tick(budget);
        b.tick(budget);
        REQUIRE(a.finder().active() == (budget > 0));
        CHECK(hashOf(a) != hashOf(b));
    }
    // One search under way and three waiting, saved and loaded: the same hash, then the same answers.
    PathQueue live(g, &rules());
    live.submit(request(true));
    for (const bool covered : {false, true, true})
        live.submit(request(covered));
    live.tick(50);
    REQUIRE(live.finder().active());
    REQUIRE(live.pending() == 4);
    SnapshotWriter out;
    live.save(out);
    PathQueue loaded(g, &rules());
    SnapshotReader in(out.bytes());
    REQUIRE(loaded.load(in));
    REQUIRE(in.atEnd());
    CHECK(hashOf(loaded) == hashOf(live));
    // Only a request on foot is ever covered: a save with a covered vehicle request is refused, one with the
    // same request not covered loads.
    for (const bool covered : {true, false}) {
        PathQueue vehicle(g, &rules());
        PathRequest wheels = request(covered);
        wheels.mobility = Mobility::Wheeled;
        vehicle.submit(wheels);
        SnapshotWriter bad;
        vehicle.save(bad);
        PathQueue into(g, &rules());
        SnapshotReader badIn(bad.bytes());
        CHECK(into.load(badIn) == !covered);
    }
    constexpr std::uint32_t kAll = std::numeric_limits<std::uint32_t>::max();
    live.tick(kAll);
    loaded.tick(kAll);
    const auto a = live.takeCompleted(), b = loaded.takeCompleted();
    REQUIRE(a.size() == 4);
    REQUIRE(b.size() == 4);
    const std::uint64_t want[] = {9139, 7600, 9139, 9139};
    for (std::size_t k = 0; k < 4; ++k) {
        CAPTURE(k);
        CHECK(a[k].result.cost == want[k]);
        CHECK(b[k].result.cost == want[k]);
        CHECK(a[k].result.cells == b[k].result.cells);
        CHECK(a[k].result.expansions == b[k].result.expansions);
    }
}

TEST_CASE("cover use: the loader reads the whole block, hashes it only when present, refuses a bad one") {
    const DataLoadResult shipped = load(combatRulesText());
    REQUIRE(shipped.ok());
    const CoverUseRules& u = shipped.tables.combat->coverUse;
    CHECK(u.present);
    CHECK(u.openPenaltyPct == 50);
    CHECK(u.nearCells == 2);
    CHECK(u.dashRadiusCells == 8);
    CHECK(u.dashBlockCells == 2);
    CHECK(u.dashGainMen == 2);
    CHECK(u.dashLightValue == Scalar(0.5));
    CHECK(u.dashMetresPerMan == Scalar(10));
    CHECK(u.dashForwardM == Scalar(12));
    CHECK(u.dashBackM == Scalar(4));
    CHECK(u.dashStandoffM == Scalar(20));
    CHECK(u.dashSettleS == Scalar(2));
    CHECK(u.runToCover);
    const std::uint64_t hash = shipped.tables.contentHash();
    const DataLoadResult same = load(withBlock(kBlock));
    REQUIRE(same.ok());
    CHECK(same.tables.contentHash() == hash); // the test block is the shipped one

    // Absent: off and not hashed.
    const DataLoadResult absent = load(withBlock("\"cover_use_off\": {}"));
    REQUIRE(absent.ok());
    CHECK_FALSE(absent.tables.combat->coverUse.present);
    CHECK(absent.tables.contentHash() != hash);
    DataTables numbers = absent.tables;
    numbers.combat->coverUse.openPenaltyPct = 50;
    CHECK(numbers.contentHash() == absent.tables.contentHash());

    const auto refused = [](const std::string& block, const std::string& path) {
        const DataLoadResult bad = load(withBlock(block));
        CHECK_FALSE(bad.ok());
        return std::any_of(bad.errors.begin(), bad.errors.end(),
                           [&](const std::string& e) { return e.find(path) != std::string::npos; });
    };

    // Every number: both ends of its range load and move the hash, one step past either end is refused.
    struct Range {
        std::string object, key, now, below, low, high, above;
    };
    const Range ranges[] = {
        {"route", "open_penalty_pct", "50", "-1", "0", "400", "401"},
        {"route", "near_cells", "2", "-1", "0", "8", "9"},
        {"dash", "radius_cells", "8", "-1", "0", "12", "13"},
        {"dash", "block_cells", "2", "0", "1", "4", "5"},
        {"dash", "gain_men", "2", "0", "1", "12", "13"},
        {"dash", "light_value", "0.5", "-0.1", "0", "1", "1.1"},
        {"dash", "metres_per_man", "10", "0", "0.1", "100", "100.5"},
        {"dash", "forward_m", "12", "-0.5", "0", "50", "50.5"},
        {"dash", "back_m", "4", "-0.5", "0", "50", "50.5"},
        {"dash", "standoff_m", "20", "-0.5", "0", "100", "100.5"},
        {"dash", "settle_s", "2", "-0.5", "0", "10", "10.5"},
    };
    for (const Range& r : ranges) {
        CAPTURE(r.key);
        const std::string at = "\"" + r.key + "\": ";
        const auto with = [&](const std::string& v) { return replaced(kBlock, at + r.now, at + v); };
        for (const std::string& v : {r.low, r.high}) {
            const DataLoadResult ok = load(withBlock(with(v)));
            REQUIRE(ok.ok());
            CHECK(ok.tables.contentHash() != hash);
        }
        const std::string path = "cover_use." + r.object + "." + r.key;
        CHECK(refused(with(r.below), path));
        CHECK(refused(with(r.above), path));
        CHECK(refused(with("\"2\""), path));
        // Every key is required.
        CHECK(refused(replaced(kBlock, at, "\"renamed\": "), "cover_use." + r.object));
    }
    const DataLoadResult walk =
        load(withBlock(replaced(kBlock, "\"run_to_cover\": true", "\"run_to_cover\": false")));
    REQUIRE(walk.ok());
    CHECK_FALSE(walk.tables.combat->coverUse.runToCover);
    CHECK(walk.tables.contentHash() != hash);

    for (const auto& [from, to, path] : {
             std::tuple<std::string, std::string, std::string>{"\"doc\": \"x\"", "\"doc\": 1",
                                                               "cover_use.doc"},
             {"\"doc\": \"x\",", "", "cover_use"},
             {"\"doc\": \"x\",", "\"doc\": \"x\", \"extra\": 1,", "extra"},
             {"\"near_cells\": 2", "\"near_cells\": 2, \"extra\": 1", "extra"},
             {"\"settle_s\": 2", "\"settle_s\": 2, \"extra\": 1", "extra"},
             {"\"run_to_cover\": true", "\"run_to_cover\": 1", "cover_use.run_to_cover"},
             {",\n    \"run_to_cover\": true", "", "run_to_cover"},
             {"\"route\": {", "\"route\": 1, \"route_was\": {", "cover_use.route"},
             {"\"dash\": {", "\"dash\": [], \"dash_was\": {", "cover_use.dash"},
         }) {
        CAPTURE(to);
        CHECK(refused(replaced(kBlock, from, to), path));
    }
    CHECK(refused("\"cover_use\": []", "cover_use"));
}
