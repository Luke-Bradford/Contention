// Destruction v2, part A (#848; docs/design/destruction-v2.md 3-7.1, 11-12, 14): the destruction_v2 block,
// wall sections, roof cells, storey points, the storey rule, the breach roll, breach doors, the storey
// factor, the events and the read API, and the hash and snapshot of the new state. T-DV2-1 to 8, 12, 13.
//
// Unless stated (destruction-v2.md 14, buildings.md 15): a 128 x 128 grid of open terrain, building B0 = the
// polygon [[100,100],[120,100],[120,112],[100,112]] height 7 (cells x 50..59, y 50..55, 2 floors, facade 28,
// SP 120, FS 60, the upper storey falls at 30 points), combat rules as shipped with m2_per_soldier 40 and one
// point per cell-floor. Faces: 0 south (y 100) 10 bays (50..59, 50); 1 east (x 120) 5 bays (59, 51..55); 2
// north (y 112) 9 bays (58, 55) to (50, 55); 3 west (x 100) 4 bays (50, 54) to (50, 51); 32 door cells. Man A
// sits on slot (55, 55) storey 1 (centre (111, 111)), man B on (54, 55) storey 0.

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <functional>
#include <memory>
#include <optional>
#include <set>
#include <sstream>
#include <string>
#include <vector>

#include "simcore/building.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/snapshot.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

DataTables makeTables() {
    DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    DataTables d = r.tables;
    applyFixtureBuildingRules(d);
    UnitDef u = d.units[*d.unitIndex("adc_rifle_squad")];
    u.id = "test_dummy";
    u.size = 1;
    u.hp = 1000000;
    u.weapons = {};
    d.units.push_back(u);
    return d;
}

const DataTables& tables() {
    static const DataTables t = makeTables();
    return t;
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

const CombatRules& rules() {
    return *tables().combat;
}

MapBuilding b0() {
    return {.id = "b0",
            .kind = "house",
            .heightM = 7,
            .polygon = {{100, 100}, {120, 100}, {120, 112}, {100, 112}}};
}

struct Rig {
    GameplayGrid grid;
    std::vector<MapBuilding> buildings;
    std::vector<std::int32_t> damage;
    std::unique_ptr<World> world;
    WorldConfig config;
};

struct RigOptions {
    std::vector<std::int32_t> damage;
    const DataTables* data = &tables();
    std::function<void(GameplayGrid&)> dress; // extra cell features, before the costs are built
};

std::unique_ptr<Rig> rig(RigOptions o = {}) {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    std::vector<MapBuilding> buildings{b0()};
    for (const CellXY c : polygonCells(buildings[0].polygon, 128))
        g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    if (o.dress) o.dress(*g);
    g->rebuildCosts(openRules());
    auto r = std::make_unique<Rig>(Rig{*g, std::move(buildings), std::move(o.damage), nullptr, {}});
    r->config = {.seed = 7, .data = o.data, .grid = &r->grid, .buildings = &r->buildings};
    if (!r->damage.empty()) r->config.buildingDamage = &r->damage;
    r->world = std::make_unique<World>(r->config);
    return r;
}

std::uint32_t dummy(World& w, PlayerId player, Vec2 at) {
    w.submit({.tick = w.tick(),
              .player = player,
              .type = CommandType::SpawnSquad,
              .target = at,
              .count = 0,
              .unitType = unit("test_dummy")});
    w.step();
    return static_cast<std::uint32_t>(w.soldierCount() - 1);
}

struct Scene {
    std::unique_ptr<Rig> rig;
    World* w = nullptr;
    std::uint32_t firer = 0;
};

Scene scene(RigOptions o = {}) {
    Scene s;
    s.rig = rig(std::move(o));
    s.w = s.rig->world.get();
    s.firer = dummy(*s.w, 1, {240, 240});
    return s;
}

std::uint32_t manAt(World& w, CellXY cell, std::int32_t floor) {
    const std::uint32_t i = dummy(w, 0, {111, 150});
    WorldTestAccess::takeSlot(w, i, 0, cell, floor);
    return i;
}

// `n` test_dummy men of player 0 on one slot (they all draw on it); spawned together in one step.
std::vector<std::uint32_t> crowd(World& w, CellXY cell, std::int32_t floor, int n) {
    for (int k = 0; k < n; ++k)
        w.submit({.tick = w.tick(),
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = {111, 150},
                  .count = 0,
                  .unitType = unit("test_dummy")});
    const std::size_t first = w.soldierCount();
    w.step();
    std::vector<std::uint32_t> out;
    for (std::size_t i = first; i < w.soldierCount(); ++i) {
        WorldTestAccess::takeSlot(w, std::uint32_t(i), 0, cell, floor);
        out.push_back(std::uint32_t(i));
    }
    return out;
}

void impact(Scene& s, const char* id, Vec2 at) {
    WorldTestAccess::queueRound(*s.w, s.firer, weapon(id), at);
    s.w->step();
}

std::uint32_t sectionIdx(const World& w, CellXY c, std::int32_t k) {
    const BuildingInfo& info = w.buildingInfo(0);
    const std::uint32_t rank = facadeRank(info, c);
    REQUIRE(rank != kNoFace);
    return rank * std::uint32_t(info.floors) + std::uint32_t(k);
}

std::vector<CombatEvent> eventsOf(const World& w, CombatEventType t) {
    std::vector<CombatEvent> out;
    for (const CombatEvent& e : w.events())
        if (e.type == t) out.push_back(e);
    return out;
}

long killCount(const World& w) {
    long n = 0;
    for (const CombatEvent& e : w.events())
        n += e.type == CombatEventType::Kill;
    return n;
}

bool sameCover(const CoverEffect& a, const CoverEffect& b) {
    return a.hitMult == b.hitMult && a.blockChance == b.blockChance && a.blockPen == b.blockPen &&
           a.suppMult == b.suppMult && a.recoveryMult == b.recoveryMult;
}

std::string readFile(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

bool hasError(const std::vector<std::string>& errors, const std::string& needle) {
    return std::any_of(errors.begin(), errors.end(),
                       [&](const std::string& e) { return e.find(needle) != std::string::npos; });
}

} // namespace

TEST_CASE("T-DV2-1: the destruction_v2 block loads, and each bad key fails naming its path") {
    const DestructionV2Rules& v = rules().destructionV2;
    REQUIRE(v.enabled);
    CHECK(v.sectionHoledPoints == 8);
    CHECK(v.sectionBreachedPoints == 40);
    CHECK(v.sectionHoledState == 2);
    CHECK(v.sectionBreachedState == 3);
    CHECK(v.breachKill == Scalar(0.25));
    CHECK(v.breachSupp == 30);
    CHECK(v.breachDoorIntervalMult == Scalar(0.5));
    CHECK(v.roofHoledPoints == 8);
    CHECK(v.roofOpenPoints == 24);
    CHECK(v.roofIntactBurstMult == Scalar(0.5));
    CHECK(v.collapsePct == 50);
    CHECK(v.betweenMult == Scalar(0.3));
    CHECK(v.collapseKill == Scalar(0.1));
    CHECK(v.collapseSupp == 30);
    CHECK(v.grenade.weapon == "frag_grenade");
    REQUIRE(v.grenade.inWindow.size() == 2);
    CHECK(v.grenade.inWindow[1] == Scalar(0.4));
    CHECK(v.grenade.carriers.size() == 2);
    REQUIRE(v.ram.classes.size() == 1);
    CHECK(v.ram.classes[0] == UnitClass::Mbt);
    CHECK(v.ram.points == 40);
    REQUIRE(v.craterCm.size() == 2);
    CHECK(v.craterCm[1].second == -100);
    CHECK(v.spill.cover == CoverClass::Light);
    REQUIRE(v.rutStates.size() == 3);
    CHECK(v.rutStates[2].points == 120);
    CHECK(v.rutTerrainPct.size() == 8);
    CHECK(v.rutMaxCells == 65536);

    const std::string good = readFile(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json");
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
        CHECK(hasError(r.errors, path));
    };
    // Thresholds that do not ascend.
    fails(
        swap("\"holed_points\": 8, \"breached_points\": 40", "\"holed_points\": 40, \"breached_points\": 40"),
        "destruction_v2.section.breached_points");
    fails(swap("\"holed_points\": 8, \"open_points\": 24", "\"holed_points\": 24, \"open_points\": 24"),
          "destruction_v2.roof.open_points");
    // A chance out of [0, 1].
    fails(swap("\"breach_kill\": 0.25", "\"breach_kill\": 1.5"), "destruction_v2.section.breach_kill");
    fails(swap("\"collapse_kill\": 0.1", "\"collapse_kill\": -0.1"), "destruction_v2.floors.collapse_kill");
    // in_window must be max_floor + 1 long.
    fails(swap("\"in_window\": [0.7, 0.4]", "\"in_window\": [0.7]"), "destruction_v2.grenade.in_window");
    fails(swap("\"in_window\": [0.7, 0.4]", "\"in_window\": [0.7, 1.4]"),
          "destruction_v2.grenade.in_window[1]");
    // A ram class that is not a unit class; a carrier that cannot carry.
    fails(swap("\"classes\": [\"mbt\"]", "\"classes\": [\"tankette\"]"), "destruction_v2.ram.classes");
    fails(swap("\"carriers\": [\"infantry\", \"engineer\"]", "\"carriers\": [\"mbt\"]"),
          "destruction_v2.grenade.carriers");
    // An unknown key, at the top and in a group; a missing key; a wrong type.
    fails(swap("\"roof\": {", "\"roof_x\": 1, \"roof\": {"), "destruction_v2: unknown key 'roof_x'");
    fails(swap("\"breach_supp\": 30", "\"breach_supp\": 30, \"breach_x\": 1"),
          "destruction_v2.section: unknown key");
    fails(swap("\"max_wall_cm\": 40,", ""), "destruction_v2.ram: missing 'max_wall_cm'");
    fails(swap("\"max_wall_cm\": 40", "\"max_wall_cm\": \"40\""), "destruction_v2.ram.max_wall_cm");
    fails(swap("\"crater_cm\": {\"crater\": -30", "\"crater_cm\": {\"crater\": 30"),
          "destruction_v2.ground.crater_cm");
    fails(swap("\"max_cells\": 65536", "\"max_cells\": 10"), "destruction_v2.ruts.max_cells");
    fails(swap("\"points\": 30, \"cm\": -10", "\"points\": 130, \"cm\": -10"),
          "destruction_v2.ruts.states[2].points");
    // Cross-file checks: a grenade weapon that is not kind he; a crater state the ground class lacks; a
    // terrain class that does not exist. (The grenade weapon of the shipped data is absent until #850.)
    {
        DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
        REQUIRE(r.ok());
        r.tables.combat->destructionV2.grenade.weapon = "rifle_556";
        r.tables.combat->destructionV2.craterCm.emplace_back("no_such_crater", -5);
        r.tables.combat->destructionV2.rutTerrainPct.emplace_back("no_such_terrain", 5);
        checkDestructionV2("combat_rules.json", r);
        CHECK(hasError(r.errors, "destruction_v2.grenade.weapon: 'rifle_556' is not of kind he"));
        CHECK(hasError(r.errors, "destruction_v2.ground.crater_cm.no_such_crater"));
        CHECK(hasError(r.errors, "destruction_v2.ruts.terrain_pct.no_such_terrain"));
        CHECK(r.errors.size() == 3);
    }
    // No block at all is fine: the table has no sections, and the block joins the data hash.
    const DataLoadResult none = load(swap("\"destruction_v2\": {", "\"destruction_v2_off\": {"));
    REQUIRE(none.ok());
    CHECK_FALSE(none.tables.combat->destructionV2.enabled);
    DataTables changed = tables();
    CHECK(changed.contentHash() == tables().contentHash());
    changed.combat->destructionV2.sectionHoledPoints += 1;
    CHECK(changed.contentHash() != tables().contentHash());
    changed = tables();
    changed.combat->destructionV2.rutStates[2].multWheeled += 1; // read by the ruts issue, hashed now
    CHECK(changed.contentHash() != tables().contentHash());
    changed = tables();
    changed.combat->destructionV2 = {};
    CHECK(changed.contentHash() != tables().contentHash());
}

TEST_CASE(
    "T-DV2-1: tables without the block play as v1: no sections, no new event, D(b) and the face as before") {
    DataTables off = tables();
    off.combat->destructionV2 = {};
    Scene s = scene({.data = &off});
    World& w = *s.w;
    CHECK_FALSE(w.sectionsOn());
    CHECK(w.sectionCount(0) == 0);
    const std::uint32_t a = manAt(w, {55, 55}, 1);
    const Scalar before = WorldTestAccess::heInsideOf(w, a);
    impact(s, "mortar_81", {111, 107});
    CHECK(w.buildingDamage(0) == 8);
    CHECK(eventsOf(w, CombatEventType::BuildingHit).empty());
    CHECK(eventsOf(w, CombatEventType::RoofDamaged).empty());
    CHECK(w.floorPoints(0, 1) == 0);
    CHECK(w.floorsStanding(0) == 2);
    CHECK(WorldTestAccess::heInsideOf(w, a) == before);
    CHECK(WorldTestAccess::blastChance(w, a, weapon("mortar_81"), {111, 107}) ==
          doctest::Approx(0.56).epsilon(1e-4));
    // Five bombs on the roof take the house to D 40, and no upper storey falls on its own.
    for (int k = 0; k < 4; ++k)
        impact(s, "mortar_81", {111, 107});
    CHECK(w.floorsNow(0) == 2);
    CHECK(w.buildingRevision(0) == 0);
}

TEST_CASE("T-DV2-2: sections, roof cells and bays from the map: B0") {
    auto r = rig();
    const World& w = *r->world;
    const BuildingInfo& info = w.buildingInfo(0);
    REQUIRE(w.sectionsOn());
    CHECK(info.facade.size() == 28);
    CHECK(w.sectionCount(0) == 56);
    CHECK(info.cells.size() == 60); // 60 roof cells
    CHECK(info.doors.size() == 32);
    REQUIRE(info.faceBays.size() == 4);
    CHECK(info.faceBays[0].size() == 10);
    CHECK(info.faceBays[1].size() == 5);
    CHECK(info.faceBays[2].size() == 9);
    CHECK(info.faceBays[3].size() == 4);
    // Face 0 runs west to east, face 2 east to west (the polygon's order), face 3 north to south... the bays
    // follow each face's direction.
    const auto bayCell = [&](std::uint32_t f, std::uint32_t j) { return info.facade[info.faceBays[f][j]]; };
    CHECK(bayCell(0, 0) == CellXY{50, 50});
    CHECK(bayCell(0, 9) == CellXY{59, 50});
    CHECK(bayCell(1, 0) == CellXY{59, 51});
    CHECK(bayCell(1, 4) == CellXY{59, 55});
    CHECK(bayCell(2, 0) == CellXY{58, 55});
    CHECK(bayCell(2, 8) == CellXY{50, 55});
    CHECK(bayCell(3, 0) == CellXY{50, 54});
    CHECK(bayCell(3, 3) == CellXY{50, 51});
    // Outward normals: south, east, north, west.
    CHECK(info.faceNormal[0] == Vec2{0, -1});
    CHECK(info.faceNormal[1] == Vec2{1, 0});
    CHECK(info.faceNormal[2] == Vec2{0, 1});
    CHECK(info.faceNormal[3] == Vec2{-1, 0});
    // The section of (55, 55) storey 1: face 2, bay 3.
    const World::SectionView v = w.sectionAt(0, sectionIdx(w, {55, 55}, 1));
    CHECK(v.cell == CellXY{55, 55});
    CHECK(v.face == 2);
    CHECK(v.bay == 3);
    CHECK(v.storey == 1);
    CHECK(v.points == 0);
    CHECK(w.sectionAt(0, sectionIdx(w, {55, 55}, 0)).storey == 0);
    // Every section index is its facade rank x floors + storey: 0 .. 55 once each.
    std::set<std::uint32_t> seen;
    for (const CellXY c : info.facade)
        for (std::int32_t k = 0; k < 2; ++k)
            seen.insert(sectionIdx(w, c, k));
    CHECK(seen.size() == 56);
    CHECK(*seen.rbegin() == 55);
    CHECK(w.floorsStanding(0) == 2);
    CHECK(w.floorsNow(0) == 2);
}

TEST_CASE("T-DV2-2: map 01's sections, roof cells and bays are the oracle table's (research 46, section 6)") {
    const DataLoadResult data = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(data.ok());
    const MapLoadResult map = loadMapFile(
        std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/map.json", data.tables.terrain,
        &data.tables.combat->destruction, data.tables.constructions ? &*data.tables.constructions : nullptr);
    REQUIRE(map.ok());
    World w({.seed = 1, .data = &data.tables, .grid = &map.map->grid, .buildings = &map.map->buildings});
    REQUIRE(w.sectionsOn());
    // The oracle's rows (id, facade cells, sections, roof cells, bays per face): the design's table of 13
    // buildings. Map 01 has since gained two field barns (field_barn_e, field_barn_n: 24 cells, 2 storeys, 16
    // facade cells, 32 sections each), so its totals are the oracle's 603 sections and 561 roof cells plus 64
    // and 48.
    struct Row {
        const char* id;
        std::size_t facade, sections, roof;
        std::vector<std::size_t> bays;
    };
    const std::vector<Row> oracle = {
        {"farmhouse", 25, 50, 44, {4, 2, 4, 3, 7, 5}},
        {"farm_barn", 34, 68, 78, {13, 5, 12, 4}},
        {"farm_shed", 16, 16, 24, {6, 3, 5, 2}},
        {"village_house_1", 23, 46, 36, {10, 3, 5, 0, 4, 1}},
        {"village_house_2", 25, 50, 39, {9, 5, 3, 2, 5, 1}},
        {"village_church", 32, 96, 63, {3, 1, 8, 0, 3, 2, 2, 1, 8, 0, 3, 1}},
        {"village_house_3", 27, 54, 45, {5, 5, 9, 2, 4, 2}},
        {"village_house_4", 23, 46, 36, {6, 0, 4, 2, 9, 2}},
        {"village_shop", 27, 54, 51, {5, 2, 4, 3, 8, 5}},
        {"village_house_5", 24, 48, 37, {6, 3, 2, 5, 0, 5, 3}},
        {"village_workshop", 33, 33, 72, {13, 5, 9, 1, 3, 2}},
        {"village_cottage", 10, 10, 12, {4, 2, 2, 2}},
        {"village_barn", 16, 32, 24, {6, 3, 5, 2}},
    };
    std::size_t sections = 0, roofs = 0;
    for (const Row& row : oracle) {
        std::uint32_t b = UINT32_MAX;
        for (std::uint32_t k = 0; k < map.map->buildings.size(); ++k)
            if (map.map->buildings[k].id == row.id) b = k;
        CAPTURE(row.id);
        REQUIRE(b != UINT32_MAX);
        const BuildingInfo& info = w.buildingInfo(b);
        CHECK(info.facade.size() == row.facade);
        CHECK(w.sectionCount(b) == row.sections);
        CHECK(info.cells.size() == row.roof);
        REQUIRE(info.faceBays.size() == row.bays.size());
        for (std::size_t f = 0; f < row.bays.size(); ++f)
            CHECK(info.faceBays[f].size() == row.bays[f]);
        sections += w.sectionCount(b);
        roofs += info.cells.size();
    }
    CHECK(sections == 603);
    CHECK(roofs == 561);
    std::size_t allSections = 0, allRoofs = 0;
    for (std::uint32_t b = 0; b < w.buildingCount(); ++b) {
        allSections += w.sectionCount(b);
        allRoofs += w.buildingInfo(b).cells.size();
    }
    CHECK(allSections == 603 + 64);
    CHECK(allRoofs == 561 + 48);
    // village_house_1's face 1 (the road side, x 498): bays (248, 232), (248, 233), (248, 234).
    for (std::uint32_t b = 0; b < map.map->buildings.size(); ++b)
        if (map.map->buildings[b].id == "village_house_1") {
            const BuildingInfo& info = w.buildingInfo(b);
            CHECK(info.facade[info.faceBays[1][0]] == CellXY{248, 232});
            CHECK(info.facade[info.faceBays[1][2]] == CellXY{248, 234});
        }
}

TEST_CASE("T-DV2-3: struck rounds wear the section of the man's slot: holed at 8, breached at 40") {
    Scene s = scene();
    World& w = *s.w;
    const std::uint32_t a = manAt(w, {55, 55}, 1), b = manAt(w, {54, 55}, 0);
    const std::uint32_t atRocket = weapon("at_rocket");
    const CellXY threat{55, 80};
    const CoverEffect bBefore = WorldTestAccess::coverOf(w, b, threat);
    const CoverEffect aBefore = WorldTestAccess::coverOf(w, a, threat);
    const std::uint32_t idx = sectionIdx(w, {55, 55}, 1);
    REQUIRE(w.sectionAt(0, idx).state == 0);

    WorldTestAccess::strikeBuilding(w, s.firer, a, atRocket); // (A is alive: nothing has rolled yet)
    // BuildingHit is made in step 5: the hook runs it between steps, so read it before the next step clears.
    const auto hits = eventsOf(w, CombatEventType::BuildingHit);
    w.step();
    CHECK(w.sectionAt(0, idx).points == 8);
    CHECK(w.sectionAt(0, idx).state == 1);
    CHECK(w.sectionAt(0, idx).u == 10);
    REQUIRE(hits.size() == 1);
    CHECK(hits[0].building == 0);
    CHECK(hits[0].sectionKind == HitKind::Wall);
    CHECK(hits[0].cell == CellXY{55, 55});
    CHECK(hits[0].storey == 1);
    CHECK(hits[0].points == 8);
    CHECK(hits[0].weapon == atRocket);
    CHECK(hits[0].hitGroup == WallGroup::Shaped);
    const auto dmg = eventsOf(w, CombatEventType::SectionDamaged);
    REQUIRE(dmg.size() == 1);
    CHECK(dmg[0].sectionState == 1);
    CHECK(dmg[0].u == 10);
    CHECK(dmg[0].storey == 1);
    CHECK(dmg[0].face == 2);
    CHECK(dmg[0].bay == 3);
    CHECK(w.floorPoints(0, 1) == 8);
    CHECK(w.buildingDamage(0) == 8);
    // A's slot reads state 2's row and he_inside 0.7; B's, a section away, is as before.
    const BuildingStateRule& state2 = rules().buildingDamage.state(2);
    REQUIRE(state2.cover);
    CHECK(WorldTestAccess::heInsideOf(w, a) == Scalar(0.7));
    const CoverEffect aNow = WorldTestAccess::coverOf(w, a, threat);
    CHECK(aNow.hitMult == state2.cover->hitMult);
    CHECK(aNow.blockChance <= state2.cover->blockChance);
    CHECK(aNow.hitMult != aBefore.hitMult);
    CHECK(sameCover(WorldTestAccess::coverOf(w, b, threat), bBefore));
    CHECK(WorldTestAccess::heInsideOf(w, b) == rules().garrison.heExposureInside);

    // The man may die on a roll below (the storey at 32 points, the breach at 40): strike the slot itself.
    for (int k = 0; k < 3; ++k) { // 32 points
        WorldTestAccess::strikeSlot(w, s.firer, 0, {55, 55}, 1, atRocket);
        w.step();
    }
    CHECK(w.sectionAt(0, idx).state == 1);
    WorldTestAccess::strikeSlot(w, s.firer, 0, {55, 55}, 1, atRocket);
    w.step();
    CHECK(w.sectionAt(0, idx).points == 40);
    CHECK(w.sectionAt(0, idx).state == 2);
    CHECK(eventsOf(w, CombatEventType::SectionDamaged).size() == 1);
    // A may have died on the breach roll (one in four): a fresh man on the same slot reads the section.
    const std::uint32_t c = manAt(w, {55, 55}, 1);
    const BuildingStateRule& state3 = rules().buildingDamage.state(3);
    REQUIRE(state3.cover);
    CHECK(WorldTestAccess::coverOf(w, c, threat).hitMult == state3.cover->hitMult);
    CHECK(WorldTestAccess::heInsideOf(w, c) == *state3.heInside);
    // `hmg_127` and `rifle_556`: the rifle gives nothing; the HMG wears a section in 8 struck rounds of 1.
    const std::uint32_t idxB = sectionIdx(w, {54, 55}, 0);
    for (int k = 0; k < 20; ++k)
        WorldTestAccess::strikeSlot(w, s.firer, 0, {54, 55}, 0, weapon("rifle_556"));
    w.step();
    CHECK(w.sectionAt(0, idxB).points == 0);
    const std::int32_t hmgP = w.sectionAt(0, idxB).points;
    for (int k = 0; k < 8; ++k)
        WorldTestAccess::strikeSlot(w, s.firer, 0, {54, 55}, 0, weapon("hmg_127"));
    w.step();
    CHECK(w.sectionAt(0, idxB).points - hmgP == 8);
    CHECK(w.sectionAt(0, idxB).state == 1);
}

TEST_CASE(
    "T-DV2-3: a man on a section that becomes breached gains exactly 30 and is killed one time in four") {
    // On storey 0: five struck rounds put 40 points on the storey too, and the upper storey falls at 30 (B0's
    // FS 60), so a man on storey 1 would also take the storey's roll (T-DV2-4); storey 0 never falls.
    Scene s = scene();
    World& w = *s.w;
    const std::uint32_t lone = manAt(w, {55, 55}, 0);
    for (int k = 0; k < 4; ++k)
        WorldTestAccess::strikeBuilding(w, s.firer, lone, weapon("at_rocket"));
    w.step();
    CHECK(w.sectionAt(0, sectionIdx(w, {55, 55}, 0)).state == 1); // holed: no roll yet
    CHECK(w.soldierSuppression(lone) == Scalar(0));
    CHECK(killCount(w) == 0);

    Scene t = scene();
    World& wt = *t.w;
    const int n = 4000;
    const std::vector<std::uint32_t> men = crowd(wt, {55, 55}, 0, n);
    for (int k = 0; k < 5; ++k)
        WorldTestAccess::strikeBuilding(wt, t.firer, men[0], weapon("at_rocket"));
    wt.step();
    CHECK(wt.sectionAt(0, sectionIdx(wt, {55, 55}, 0)).state == 2);
    CHECK(wt.floorsStanding(0) == 2); // nothing fell: no storey-1 points
    const long killed = killCount(wt);
    CHECK(std::abs(double(killed) / n - 0.25) <
          0.02); // 4,000 draws: sd 0.007 (not Approx: its scale 1 widens it)
    long supp30 = 0, alive = 0;
    for (const std::uint32_t i : men)
        if (wt.soldierHp(i) > 0) {
            ++alive;
            supp30 += wt.soldierSuppression(i) == Scalar(30);
        }
    CHECK(alive == n - killed);
    CHECK(supp30 == alive); // every survivor gains exactly 30 (no supp_mult)
    // The men who died hold no slot; the others keep it (the gap is the place to fire from).
    for (const std::uint32_t i : men)
        CHECK(wt.soldierSlot(i).has_value() == (wt.soldierHp(i) > 0));
    // Each Kill is credited to the firer of the hit that did it.
    for (const CombatEvent& e : wt.events())
        if (e.type == CombatEventType::Kill) {
            CHECK(e.shooter == t.firer);
            CHECK(e.weapon == weapon("at_rocket"));
        }
}

TEST_CASE("T-DV2-4: mortar bombs open the roof, then the upper storey falls on its own points") {
    Scene s = scene();
    World& w = *s.w;
    const std::vector<std::uint32_t> men = crowd(w, {55, 55}, 1, 3000);
    const std::uint32_t a = men[0];
    const CellXY roofCell{55, 53};
    impact(s, "mortar_81", {111, 107});
    CHECK(w.roofPoints(0, roofCell) == 8);
    CHECK(w.roofState(0, roofCell) == 1);
    CHECK(w.floorPoints(0, 1) == 8);
    CHECK(w.buildingDamage(0) == 8);
    REQUIRE(eventsOf(w, CombatEventType::RoofDamaged).size() == 1);
    CHECK(eventsOf(w, CombatEventType::RoofDamaged)[0].cell == roofCell);
    CHECK(eventsOf(w, CombatEventType::RoofDamaged)[0].sectionState == 1);
    impact(s, "mortar_81", {111, 107});
    impact(s, "mortar_81", {111, 107});
    CHECK(w.roofState(0, roofCell) == 2); // 24 points: open
    CHECK(w.floorsNow(0) == 2);
    CHECK(eventsOf(w, CombatEventType::FloorLost).empty());
    impact(s, "mortar_81", {111, 107}); // the fourth bomb: FP 32 >= 30
    const auto lost = eventsOf(w, CombatEventType::FloorLost);
    REQUIRE(lost.size() == 1);
    CHECK(lost[0].building == 0);
    CHECK(lost[0].storey == 1);
    CHECK(w.floorPoints(0, 1) == 32);
    CHECK(w.floorsNow(0) == 1);
    CHECK(w.floorsStanding(0) == 1);
    CHECK(w.buildingCapacity(0) == 6);
    CHECK(w.buildingDamage(0) == 32);
    CHECK(w.buildingState(0) == 1); // light
    // A man left alive upstairs dropped to storey 0 on the same cell (the bombs themselves also hurt the men
    // inside: the roof is open by now).
    CHECK(w.soldierSlot(a).has_value() == (w.soldierHp(a) > 0));
    if (w.soldierHp(a) > 0) {
        CHECK(w.soldierSlot(a)->floor == 0);
        CHECK(w.soldierSlot(a)->cell == CellXY{55, 55});
    }
    impact(s, "mortar_81", {111, 107}); // a fifth: no second FloorLost
    CHECK(eventsOf(w, CombatEventType::FloorLost).empty());
    CHECK(w.floorsStanding(0) == 1);
    // The same four bombs at the corner (101, 101), cell (50, 50): roof hits all the same.
    Scene c = scene();
    for (int k = 0; k < 3; ++k)
        impact(c, "mortar_81", {101, 101});
    CHECK(c.w->roofState(0, {50, 50}) == 2);
    impact(c, "mortar_81", {101, 101});
    CHECK(eventsOf(*c.w, CombatEventType::FloorLost).size() == 1);
    CHECK(c.w->floorsNow(0) == 1);
}

TEST_CASE("T-DV2-4: a storey that falls costs the men on it a 10 % roll and 30 points, and a reslot hold") {
    Scene s = scene();
    World& w = *s.w;
    const int n = 4000;
    const std::vector<std::uint32_t> men = crowd(w, {55, 55}, 1, n);
    // Put the storey points in directly: this tests the storey rule alone, with no blast in the tick.
    WorldTestAccess::setFloorPoints(w, 0, 1, 40);
    w.step();
    REQUIRE(eventsOf(w, CombatEventType::FloorLost).size() == 1);
    const long killed = killCount(w);
    CHECK(std::abs(double(killed) / n - 0.1) < 0.02); // sd 0.005
    for (const std::uint32_t i : men) {
        if (w.soldierHp(i) <= 0) continue;
        REQUIRE(w.soldierSlot(i));
        CHECK(w.soldierSlot(i)->floor == 0);
        CHECK(w.soldierSuppression(i) >= Scalar(30));
    }
}

TEST_CASE("T-DV2-5: the storey factor: a roof bomb hurts the top storey, 0.3 a storey below, half on a whole "
          "roof") {
    Scene s = scene();
    World& w = *s.w;
    const std::uint32_t a = manAt(w, {55, 55}, 1), b = manAt(w, {54, 55}, 0);
    const std::uint32_t mortar = weapon("mortar_81");
    const auto p = [&](std::uint32_t man, Vec2 at, std::uint32_t target = kNoSoldier,
                       const char* wp = "mortar_81") {
        return WorldTestAccess::blastChance(w, man, weapon(wp), at, target);
    };
    CHECK(p(a, {111, 107}) == doctest::Approx(0.28).epsilon(1e-3));
    CHECK(p(b, {111, 107}) == doctest::Approx(0.0812).epsilon(2e-3));
    // With roof (55, 53) holed first: v1's 0.56 upstairs, 0.3 of it downstairs.
    WorldTestAccess::setRoofState(w, 0, {55, 53}, 1);
    CHECK(p(a, {111, 107}) == doctest::Approx(0.56).epsilon(1e-3));
    CHECK(p(b, {111, 107}) == doctest::Approx(0.1623).epsilon(2e-3));
    // A tank round into the wall at (111, 109), aimed at B on storey 0: B takes f x 0.6, A x 0.3 of that.
    const Scalar direct = p(b, {111, 109}, b, "cannon_120");
    const Scalar upstairs = p(a, {111, 109}, b, "cannon_120");
    CHECK(direct == doctest::Approx(0.6).epsilon(1e-3)); // inside inner_m of both men: f = 1, he_inside 0.6
    CHECK(upstairs == doctest::Approx(0.18).epsilon(1e-3)); // a storey above the wall hit: x 0.3
    // A burst outside B0 is unchanged: no storey factor.
    CHECK(p(a, {111, 117}) == doctest::Approx(0.12).epsilon(1e-3));
    // B0 loaded at D 48 (state 2, one storey): the numbers are v1's (base 1), the man on storey 0.
    Scene t = scene({.damage = {48}});
    const std::uint32_t c = manAt(*t.w, {54, 55}, 0);
    CHECK(t.w->buildingState(0) == 2);
    CHECK(t.w->floorsNow(0) == 1);
    // f(d) at d 4.47 is 0.9017 (the 0.1623 above is f x 0.6 x 0.3): state 2's he_inside 0.7, nothing else.
    CHECK(WorldTestAccess::blastChance(*t.w, c, mortar, {111, 107}) ==
          doctest::Approx(0.9017 * 0.7).epsilon(2e-3));
    CHECK(WorldTestAccess::heInsideOf(*t.w, c) == Scalar(0.7));
}

TEST_CASE("T-DV2-6: a direct tank round lands on a bay: the man's window, or the nearest facade cell") {
    Scene s = scene();
    World& w = *s.w;
    const std::uint32_t a = manAt(w, {55, 55}, 1);
    const std::uint32_t cannon = weapon("cannon_120");
    // At (111, 111), cell (55, 55) itself a facade cell, aimed at A: section (55, 55, 1) +20, holed.
    WorldTestAccess::directBlast(w, s.firer, cannon, {111, 111}, a);
    w.step();
    const std::uint32_t idx1 = sectionIdx(w, {55, 55}, 1);
    CHECK(w.sectionAt(0, idx1).points == 20);
    CHECK(w.sectionAt(0, idx1).state == 1);
    CHECK(w.floorPoints(0, 1) == 20);
    CHECK(w.floorPoints(0, 0) == 0);
    CHECK(w.buildingFacePoints(0, 2) == 20); // face(c*) = 2, the north face
    WorldTestAccess::directBlast(w, s.firer, cannon, {111, 111}, a);
    w.step();
    CHECK(w.sectionAt(0, idx1).points == 40);
    CHECK(w.sectionAt(0, idx1).state == 2); // breached: A's breach roll (the Kill / gain is the T-DV2-3 test)
    // At (111, 109), cell (55, 54) interior, aimed at A: c* = A's slot cell, the same section.
    Scene t = scene();
    const std::uint32_t a2 = manAt(*t.w, {55, 55}, 1);
    WorldTestAccess::directBlast(*t.w, t.firer, cannon, {111, 109}, a2);
    t.w->step();
    CHECK(t.w->sectionAt(0, sectionIdx(*t.w, {55, 55}, 1)).points == 20);
    // Scatter carried the round far in, to (111, 105) (cell (55, 52), whose nearest facade cell is (55, 50)):
    // the target's slot cell still takes it (the round came in through his window).
    Scene t2 = scene();
    const std::uint32_t a3 = manAt(*t2.w, {55, 55}, 1);
    WorldTestAccess::directBlast(*t2.w, t2.firer, cannon, {111, 105}, a3);
    t2.w->step();
    CHECK(t2.w->sectionAt(0, sectionIdx(*t2.w, {55, 55}, 1)).points == 20);
    CHECK(t2.w->sectionAt(0, sectionIdx(*t2.w, {55, 50}, 0)).points == 0);
    // With no garrisoned target: the nearest facade cell of B0, storey 0: (55, 55) (d^2 4) here.
    Scene u = scene();
    WorldTestAccess::directBlast(*u.w, u.firer, cannon, {111, 109}, kNoSoldier);
    u.w->step();
    CHECK(u.w->sectionAt(0, sectionIdx(*u.w, {55, 55}, 0)).points == 20);
    CHECK(u.w->sectionAt(0, sectionIdx(*u.w, {55, 55}, 1)).points == 0);
    // u of (110.4, 111) on face 2 (it runs west): 6 decimetres past the bay centre, 16 from its start.
    Scene v = scene();
    WorldTestAccess::directBlast(*v.w, v.firer, cannon, {Scalar(110.4), 111}, kNoSoldier);
    v.w->step();
    const auto dmg = eventsOf(*v.w, CombatEventType::SectionDamaged);
    REQUIRE(dmg.size() == 1);
    CHECK(dmg[0].u == 16);
    CHECK(v.w->sectionAt(0, sectionIdx(*v.w, {55, 55}, 0)).u == 16);
}

TEST_CASE(
    "T-DV2-7: splash along the wall and across the roof; a charge breaches its bay and holes the next two") {
    Scene s = scene();
    World& w = *s.w;
    // A breach charge with A = (55, 55): +60 on (55, 55, 0), half (30) on bays 2 and 4 of face 2 (storey 0).
    WorldTestAccess::chargeBlast(w, s.firer, {111, 111});
    w.step();
    const std::int32_t charge = w.sectionAt(0, sectionIdx(w, {55, 55}, 0)).points;
    CHECK(charge == 60);
    CHECK(w.sectionAt(0, sectionIdx(w, {55, 55}, 0)).state == 2);
    for (const CellXY c : {CellXY{56, 55}, CellXY{54, 55}}) {
        CHECK(w.sectionAt(0, sectionIdx(w, c, 0)).points == 30);
        CHECK(w.sectionAt(0, sectionIdx(w, c, 0)).state == 1);
        CHECK(w.sectionAt(0, sectionIdx(w, c, 1)).points == 0); // storey 1 nothing
    }
    CHECK(w.sectionAt(0, sectionIdx(w, {57, 55}, 0)).points == 0);
    CHECK(w.buildingDamage(0) == 60); // D + 60, once
    CHECK(w.floorPoints(0, 0) == 60);
    // howitzer_155 at (111, 107): the roof cells within 2 of (55, 53) take half of the centre's 45, and
    // FP(0, 1) 45 >= 30 drops the upper storey the same tick.
    Scene h = scene();
    impact(h, "howitzer_155", {111, 107});
    CHECK(h.w->roofPoints(0, {55, 53}) == 45);
    CHECK(h.w->roofPoints(0, {53, 51}) == 22);
    CHECK(h.w->roofPoints(0, {57, 55}) == 22);
    CHECK(h.w->roofPoints(0, {53, 53}) == 22);
    CHECK(h.w->roofPoints(0, {58, 53}) == 0); // three away
    CHECK(h.w->roofPoints(0, {52, 53}) == 0);
    CHECK(h.w->floorPoints(0, 1) == 45);
    CHECK(eventsOf(*h.w, CombatEventType::FloorLost).size() == 1);
    CHECK(h.w->buildingDamage(0) == 45); // D + 45 once, not for splash
}

TEST_CASE("T-DV2-8: breach doors: two men a second, a Garrison aimed at the hole goes in by it") {
    Scene s = scene();
    World& w = *s.w;
    WorldTestAccess::chargeBlast(w, s.firer, {111, 111});
    w.step();
    const std::vector<CellXY> doors = w.breachDoors(0);
    REQUIRE(doors.size() == 1);
    CHECK(doors[0] == CellXY{55, 56});
    CHECK(w.breachDoors(0).size() == 1);
    // A 6-man squad (the charge's 60 points take B0 to `structural`: one storey, capacity 6), Garrison at
    // (111, 111.5): D = (55, 56); the entries are 5 ticks apart.
    CHECK(w.buildingCapacity(0) == 6);
    w.submit(
        {.tick = w.tick(), .player = 0, .type = CommandType::SpawnSquad, .target = {111, 126}, .count = 6});
    w.step();
    const auto squad = static_cast<std::uint32_t>(w.squads().size() - 1);
    w.submit({.tick = w.tick(),
              .player = 0,
              .type = CommandType::Garrison,
              .squad = squad,
              .target = {111, Scalar(111.5)}});
    // Each entry sets the next one's earliest tick: the interval through this door.
    std::vector<Tick> gaps;
    std::size_t inside = 0;
    for (int k = 0; k < 1500 && gaps.size() < 6; ++k) {
        w.step();
        std::size_t now = 0;
        for (const std::uint32_t m : w.squads()[squad].members)
            now += w.soldierSlot(m).has_value();
        if (now > inside) gaps.push_back(w.squads()[squad].nextDoorTick - (w.tick() - 1));
        inside = now;
    }
    REQUIRE(gaps.size() == 6);
    CHECK(w.squadGarrison(squad).door == CellXY{55, 56});
    for (const Tick g : gaps)
        CHECK(g == 5);
    // An exit through the same door (the Move's point is north of it): 5 ticks as well.
    for (int k = 0; k < 400 && w.squadGarrison(squad).state != GarrisonState::Garrisoned; ++k)
        w.step();
    REQUIRE(w.squadGarrison(squad).state == GarrisonState::Garrisoned);
    w.submit(
        {.tick = w.tick(), .player = 0, .type = CommandType::Move, .squad = squad, .target = {111, 125}});
    std::vector<Tick> outGaps;
    std::size_t left = 6;
    for (int k = 0; k < 400 && outGaps.size() < 4; ++k) {
        w.step();
        std::size_t now = 0;
        for (const std::uint32_t m : w.squads()[squad].members)
            now += w.soldierSlot(m).has_value();
        if (now < left && w.squads()[squad].garrisonState == GarrisonState::Exiting)
            outGaps.push_back(w.squads()[squad].nextDoorTick - (w.tick() - 1));
        left = now;
    }
    REQUIRE(outGaps.size() == 4);
    CHECK(w.squadGarrison(squad).door == CellXY{55, 56});
    for (const Tick g : outGaps)
        CHECK(g == 5);
    // Garrison at (101, 101), cell (50, 50), is no breached bay: D as built (the nearest door), 10 ticks.
    Scene t = scene();
    World& wt = *t.w;
    WorldTestAccess::chargeBlast(wt, t.firer, {111, 111});
    wt.step();
    wt.submit(
        {.tick = wt.tick(), .player = 0, .type = CommandType::SpawnSquad, .target = {101, 90}, .count = 4});
    wt.step();
    const auto sq = static_cast<std::uint32_t>(wt.squads().size() - 1);
    wt.submit(
        {.tick = wt.tick(), .player = 0, .type = CommandType::Garrison, .squad = sq, .target = {101, 101}});
    wt.step();
    CHECK(wt.squadGarrison(sq).door != CellXY{55, 56});
    CHECK(wt.squadGarrison(sq).door.y == 49); // a door on the south face
    std::vector<Tick> gaps2;
    std::size_t in2 = 0;
    for (int k = 0; k < 1500 && gaps2.size() < 3; ++k) {
        wt.step();
        std::size_t now = 0;
        for (const std::uint32_t m : wt.squads()[sq].members)
            now += wt.soldierSlot(m).has_value();
        if (now > in2) gaps2.push_back(wt.squads()[sq].nextDoorTick - (wt.tick() - 1));
        in2 = now;
    }
    REQUIRE(gaps2.size() >= 2);
    for (const Tick g : gaps2)
        CHECK(g == 10);
}

TEST_CASE(
    "T-DV2-12: events carry (tick, seq); a snapshot keeps every read; the revision rises once per change") {
    Scene s = scene();
    World& w = *s.w;
    const std::uint32_t a = manAt(w, {55, 55}, 1);
    std::set<std::pair<Tick, std::uint32_t>> ids;
    const auto collect = [&] {
        std::uint32_t k = 0;
        for (const CombatEvent& e : w.events()) {
            CHECK(e.seq == k++);
            CHECK(ids.insert({e.tick, e.seq}).second);
        }
    };
    CHECK(w.buildingRevision(0) == 0);
    impact(s, "mortar_81", {111, 107});
    collect();
    CHECK(w.buildingRevision(0) == 1); // the roof cell holed
    for (const char* wp : {"mortar_81", "mortar_81", "mortar_81"}) {
        impact(s, wp, {111, 107});
        collect();
    }
    CHECK(w.buildingRevision(0) == 3); // roof holed, roof open with D at `light`, then the storey fell
    // A tick with a hit and no state change leaves the revision.
    impact(s, "mortar_81", {101, 101});
    const std::uint32_t rev = w.buildingRevision(0);
    impact(s, "rifle_556", {100.5f, 100.5f});
    CHECK(w.buildingRevision(0) == rev);
    // Section, roof, storey and breach doors survive a snapshot.
    WorldTestAccess::chargeBlast(w, s.firer, {111, 111});
    w.step();
    collect();
    const std::vector<std::uint8_t> blob = w.saveSnapshot();
    const std::optional<World> loaded = World::loadSnapshot(blob, s.rig->config);
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == w.stateHash());
    for (std::uint32_t i = 0; i < w.sectionCount(0); ++i) {
        const World::SectionView x = w.sectionAt(0, i), y = loaded->sectionAt(0, i);
        CHECK(x.points == y.points);
        CHECK(x.state == y.state);
        CHECK(x.u == y.u);
        CHECK(w.sectionFallen(0, i) == loaded->sectionFallen(0, i));
    }
    for (const CellXY c : w.buildingInfo(0).cells) {
        CHECK(w.roofState(0, c) == loaded->roofState(0, c));
        CHECK(w.roofPoints(0, c) == loaded->roofPoints(0, c));
    }
    for (std::int32_t k = 0; k < 2; ++k)
        CHECK(w.floorPoints(0, k) == loaded->floorPoints(0, k));
    CHECK(w.floorsStanding(0) == loaded->floorsStanding(0));
    CHECK(w.floorsNow(0) == loaded->floorsNow(0));
    CHECK(w.buildingCapacity(0) == loaded->buildingCapacity(0));
    CHECK(w.buildingRevision(0) == loaded->buildingRevision(0));
    CHECK(w.breachDoors(0) == loaded->breachDoors(0));
    CHECK(w.floorsStanding(0) == 1);
    CHECK(w.sectionFallen(0, sectionIdx(w, {55, 55}, 1)));
    CHECK(loaded->sectionFallen(0, sectionIdx(w, {55, 55}, 1)));
    (void)a;
}

TEST_CASE("T-DV2-12: sectionFallen: a storey that is not standing, the fallen half, a ruin") {
    Scene s = scene();
    World& w = *s.w;
    const std::uint32_t up = sectionIdx(w, {55, 55}, 1), down = sectionIdx(w, {55, 55}, 0);
    CHECK_FALSE(w.sectionFallen(0, up));
    WorldTestAccess::setFloorPoints(w, 0, 1, 40);
    w.step();
    CHECK(w.floorsStanding(0) == 1);
    CHECK(w.sectionFallen(0, up));
    CHECK_FALSE(w.sectionFallen(0, down));
    // At state 3 the half with more face points falls: the north face (2, in the high half) here.
    Scene t = scene();
    for (int k = 0; k < 2; ++k) // 45 each on face 2: D 90, state 3 (84 .. 119)
        WorldTestAccess::directBlast(*t.w, t.firer, weapon("howitzer_155"), {111, 111}, kNoSoldier);
    t.w->step();
    REQUIRE(t.w->buildingState(0) == 3);
    CHECK(t.w->buildingFallenHalf(0) == kHalfHigh);
    CHECK(t.w->sectionFallen(0, sectionIdx(*t.w, {55, 55}, 0)));       // face 2's cells are in the high half
    CHECK_FALSE(t.w->sectionFallen(0, sectionIdx(*t.w, {55, 50}, 0))); // face 0's are in the low half
    // Sections of the fallen half keep their points and take no more (4); the others still do.
    const std::uint32_t high = sectionIdx(*t.w, {55, 55}, 0), low = sectionIdx(*t.w, {55, 50}, 0);
    const std::int32_t highBefore = t.w->sectionAt(0, high).points, lowBefore = t.w->sectionAt(0, low).points;
    const std::int32_t floorBefore = t.w->floorPoints(0, 0);
    WorldTestAccess::strikeSlot(*t.w, t.firer, 0, {55, 55}, 0, weapon("at_rocket"));
    WorldTestAccess::strikeSlot(*t.w, t.firer, 0, {55, 50}, 0, weapon("at_rocket"));
    t.w->step();
    CHECK(t.w->sectionAt(0, high).points == highBefore);
    CHECK(t.w->sectionAt(0, low).points == lowBefore + 8);
    // The storey still takes the hit's points (4: P goes to D(b), a face, the section or roof cell, and one
    // storey; only the section of the fallen half is spared): both strikes counted.
    CHECK(t.w->floorPoints(0, 0) == floorBefore + 16);
}

TEST_CASE("T-DV2-12: a ruin takes no section, roof or storey points and makes no event") {
    Scene s = scene({.damage = {120}}); // loaded in state 4
    World& w = *s.w;
    REQUIRE(w.buildingState(0) == 4);
    WorldTestAccess::strikeSlot(w, s.firer, 0, {55, 55}, 0, weapon("at_rocket"));
    WorldTestAccess::directBlast(w, s.firer, weapon("cannon_120"), {111, 111}, kNoSoldier);
    CHECK(eventsOf(w, CombatEventType::BuildingHit).empty());
    impact(s, "mortar_81", {111, 107});
    CHECK(eventsOf(w, CombatEventType::BuildingHit).empty());
    CHECK(w.sectionAt(0, sectionIdx(w, {55, 55}, 0)).points == 0);
    CHECK(w.roofPoints(0, {55, 53}) == 0);
    CHECK(w.floorPoints(0, 1) == 0);
    CHECK(w.buildingRevision(0) == 0);
    CHECK(w.sectionFallen(0, sectionIdx(w, {55, 55}, 0))); // a ruin: every section is gone
}

TEST_CASE("T-DV2-12: the hash and the snapshot refuse what is not a section state") {
    Scene s = scene();
    World& w = *s.w;
    const std::uint64_t base = w.stateHash();
    // Each new piece of state moves the hash.
    const auto moves = [&](auto&& change) {
        Scene t = scene();
        change(*t.w);
        return t.w->stateHash() != base;
    };
    CHECK(moves([](World& x) { WorldTestAccess::setSectionPoints(x, 0, 3, 5); }));
    CHECK(moves([](World& x) { WorldTestAccess::setRoofPoints(x, 0, {55, 53}, 5); }));
    CHECK(moves([](World& x) { WorldTestAccess::setFloorPoints(x, 0, 1, 5); }));
    CHECK(moves([](World& x) { WorldTestAccess::setRoofState(x, 0, {55, 53}, 1); }));
    // A snapshot of a World without the block is refused by one with it, and the reverse.
    DataTables off = tables();
    off.combat->destructionV2 = {};
    Scene o = scene({.data = &off});
    CHECK_FALSE(World::loadSnapshot(o.w->saveSnapshot(), s.rig->config).has_value());
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), o.rig->config).has_value());
    CHECK(World::loadSnapshot(o.w->saveSnapshot(), o.rig->config).has_value());
    // A section whose state is higher than its points reach is refused.
    WorldTestAccess::setSectionPoints(w, 0, 3, 5);
    CHECK(World::loadSnapshot(w.saveSnapshot(), s.rig->config).has_value());
    WorldTestAccess::setSectionState(w, 0, 3, 2);
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), s.rig->config).has_value());
    WorldTestAccess::setSectionState(w, 0, 3, 0);
    // Points past the cap, and a storey count past the floors.
    WorldTestAccess::setSectionPoints(w, 0, 3, 20000);
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), s.rig->config).has_value());
    WorldTestAccess::setSectionPoints(w, 0, 3, 0);
    WorldTestAccess::setStanding(w, 0, 3);
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), s.rig->config).has_value());
    WorldTestAccess::setStanding(w, 0, 0);
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), s.rig->config).has_value());
    WorldTestAccess::setStanding(w, 0, 2);
    // A building that is not a ruin has every state at what its points reach (the destruction step sees to it
    // every tick): 8 points and state 0 is refused, on a section and on a roof cell.
    WorldTestAccess::setSectionPoints(w, 0, 3, 8);
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), s.rig->config).has_value());
    WorldTestAccess::setSectionPoints(w, 0, 3, 0);
    WorldTestAccess::setRoofPoints(w, 0, {55, 53}, 8);
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), s.rig->config).has_value());
    WorldTestAccess::setRoofPoints(w, 0, {55, 53}, 0);
    CHECK(World::loadSnapshot(w.saveSnapshot(), s.rig->config).has_value());
    // A ruin keeps the states it had, whatever its points reached.
    Scene r = scene({.damage = {120}});
    WorldTestAccess::setSectionPoints(*r.w, 0, 3, 8);
    CHECK(World::loadSnapshot(r.w->saveSnapshot(), r.rig->config).has_value());
}

TEST_CASE("T-DV2-13: mortars, a charge and a Garrison replay to the same World, twice, and by replay") {
    const auto run = [] {
        auto r = rig();
        World& w = *r->world;
        w.submit({.tick = 0,
                  .player = 1,
                  .type = CommandType::SpawnSquad,
                  .target = {111, 20},
                  .count = 0,
                  .unitType = unit("psa_mortar_team")});
        w.submit({.tick = 0, .player = 0, .type = CommandType::SpawnSquad, .target = {111, 126}, .count = 6});
        w.step();
        w.submit({.tick = 1, .player = 0, .type = CommandType::Garrison, .squad = 1, .target = {110, 106}});
        w.submit(
            {.tick = 1, .player = 1, .type = CommandType::FireMission, .squad = 0, .target = {111, 107}});
        for (int k = 0; k < 1800; ++k) {
            w.step();
            if (k == 900) WorldTestAccess::chargeBlast(w, 0, {111, 111});
        }
        return std::make_pair(w.stateHash(), w.floorsStanding(0) * 1000 + std::int32_t(w.buildingDamage(0)));
    };
    const auto a = run(), b = run();
    CHECK(a.first == b.first);
    CHECK(a.second == b.second);
    CHECK(a.second % 1000 > 0); // the mortar did something to the house
    // A replay of the commands alone matches the hash of a run that has no test hook in it.
    auto r1 = rig(), r2 = rig();
    for (auto* r : {r1.get(), r2.get()}) {
        r->world->submit({.tick = 0,
                          .player = 1,
                          .type = CommandType::SpawnSquad,
                          .target = {111, 20},
                          .count = 0,
                          .unitType = unit("psa_mortar_team")});
        r->world->submit(
            {.tick = 0, .player = 0, .type = CommandType::SpawnSquad, .target = {111, 126}, .count = 6});
        r->world->step();
        r->world->submit(
            {.tick = 1, .player = 0, .type = CommandType::Garrison, .squad = 1, .target = {110, 106}});
        r->world->submit(
            {.tick = 1, .player = 1, .type = CommandType::FireMission, .squad = 0, .target = {111, 107}});
    }
    r1->world->stepN(2400);
    const World replayed = World::fromReplay(r1->world->replay(), r1->world->tick(), r2->config);
    CHECK(replayed.stateHash() == r1->world->stateHash());
    CHECK(replayed.floorsStanding(0) == r1->world->floorsStanding(0));
    CHECK(replayed.buildingRevision(0) == r1->world->buildingRevision(0));
}

// ---- #851: ground offsets, crater depth and rubble spill (destruction-v2.md 9, T-DV2-11) ----

namespace {

struct GroundCosts {
    Cost foot, wheeled, tracked;
    bool operator==(const GroundCosts&) const = default;
};
GroundCosts groundCosts(const World& w, CellXY c) {
    const GameplayGrid& g = *w.grid();
    return {g.costAt(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Foot),
            g.costAt(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Wheeled),
            g.costAt(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Tracked)};
}

std::set<std::pair<int, int>> spillCells(const World& w) {
    std::set<std::pair<int, int>> out;
    for (int y = 0; y < 128; ++y)
        for (int x = 0; x < 128; ++x)
            if (w.spillAt({x, y})) out.insert({x, y});
    return out;
}

// The doors 4-adjacent to a facade cell of `half`, computed from the static building table alone.
std::set<std::pair<int, int>> doorsOfHalf(const World& w, std::uint8_t half) {
    const BuildingInfo& info = w.buildingInfo(0);
    std::set<std::pair<int, int>> out;
    for (const CellXY d : info.doors)
        for (const CellXY k : {CellXY{1, 0}, CellXY{-1, 0}, CellXY{0, 1}, CellXY{0, -1}})
            for (std::size_t r = 0; r < info.facade.size(); ++r)
                if (info.facade[r] == CellXY{d.x + k.x, d.y + k.y} && info.facadeHalf[r] == half)
                    out.insert({d.x, d.y});
    return out;
}

} // namespace

TEST_CASE("T-DV2-11: crater depth: -30 / -100 cm, the costs of T-DESTR-11, the slope rule never sees it") {
    Scene s = scene();
    World& w = *s.w;
    const CellXY c{20, 20};
    CHECK(w.groundOffsetCm(c) == 0);
    CHECK(w.groundRevision() == 0);
    const GroundCosts flat = groundCosts(w, c);
    impact(s, "mortar_81", {41, 41}); // cell (20, 20): a crater
    REQUIRE(w.grid()->craterStateAt(20, 20) == 1);
    CHECK(w.groundOffsetCm(c) == -30);
    CHECK(w.groundHeightM(20, 20) == doctest::Approx(w.grid()->heightAt(20, 20) - 0.3));
    CHECK(groundCosts(w, c) == GroundCosts{23, 38, 25}); // T-DESTR-11's numbers: 1.2 x 1.2 x 16, ...
    CHECK(w.groundRevision() == 1);                      // the tick the crater showed
    s.w->step();
    CHECK(w.groundRevision() == 1); // a quiet tick leaves it
    impact(s, "howitzer_155", {41, 41});
    REQUIRE(w.grid()->craterStateAt(20, 20) == 2);
    CHECK(w.groundOffsetCm(c) == -100);
    CHECK(w.groundHeightM(20, 20) == doctest::Approx(w.grid()->heightAt(20, 20) - 1.0));
    CHECK(groundCosts(w, c) == GroundCosts{29, 77, 29});
    CHECK(w.groundRevision() == 2);
    // The ring of 24 cells within 2 took 22 points: a small crater each, -30.
    CHECK(w.groundOffsetCm({21, 20}) == -30);
    CHECK(w.groundOffsetCm({22, 22}) == -30);
    CHECK(w.groundOffsetCm({23, 20}) == 0);
    // The slope rule reads heightAt alone: a -1 m hole never shuts a cell to wheels, and heightAt is
    // untouched.
    CHECK(groundCosts(w, c).wheeled != kImpassable);
    CHECK(w.grid()->heightAt(20, 20) == 0);
    CHECK(flat.foot != 0);
    // Out of the grid: nothing.
    CHECK(w.groundOffsetCm({-1, 0}) == 0);
    CHECK(w.groundOffsetCm({0, 500}) == 0);
    CHECK(w.groundHeightM(-1, 0) == 0);
}

TEST_CASE("T-DV2-11: a crater under a wall is hidden: offset 0 until the wall is gone") {
    const auto wall = [](GameplayGrid& g) { g.setFeature(30, 25, Feature::Wall); };
    Scene s = scene({.dress = wall});
    World& w = *s.w;
    impact(s, "cannon_120", {61, 51}); // cell (30, 25): wall +20 = holed, crater points under it
    REQUIRE(w.cellState({30, 25}, DestructionClass::Ground) == 1);
    REQUIRE(w.grid()->featureAt(30, 25) != Feature::None);
    CHECK(w.grid()->craterStateAt(30, 25) == 0);
    CHECK(w.groundOffsetCm({30, 25}) == 0);
    CHECK(w.groundRevision() == 0);
    WorldTestAccess::setCellState(w, {30, 25}, DestructionClass::Wall,
                                  w.cellGoneState(DestructionClass::Wall));
    REQUIRE(w.grid()->featureAt(30, 25) == Feature::None);
    CHECK(w.groundOffsetCm({30, 25}) == -30); // the crater shows now
    w.step();
    CHECK(w.groundRevision() == 1); // the change came between steps: the next step counts it, once
    w.step();
    CHECK(w.groundRevision() == 1);
}

TEST_CASE(
    "T-DV2-11: rubble spill: a ruin spills on all 32 door cells, +40 cm, foot 29, tracked 27, wheels 51") {
    Scene s = scene({.damage = {120}}); // loaded in state 4
    World& w = *s.w;
    REQUIRE(w.buildingState(0) == 4);
    const BuildingInfo& info = w.buildingInfo(0);
    REQUIRE(info.doors.size() == 32);
    std::set<std::pair<int, int>> doors;
    for (const CellXY d : info.doors)
        doors.insert({d.x, d.y});
    CHECK(spillCells(w) == doors);
    CHECK(w.groundRevision() == 0); // the start is not a change
    const Cost tightWheels = std::uint8_t(
        std::min<std::uint32_t>(254, 51u * tables().terrain.tightCostMult[std::size_t(Mobility::Wheeled)]));
    for (const CellXY d : info.doors) {
        CHECK(w.groundOffsetCm(d) == 40);
        CHECK(w.groundHeightM(d.x, d.y) ==
              doctest::Approx(w.grid()->heightAt(std::uint32_t(d.x), std::uint32_t(d.y)) + 0.4));
        const GroundCosts c = groundCosts(w, d);
        CHECK(c.foot == 29);    // round(1.2 x 1.5 x 16)
        CHECK(c.tracked == 27); // round(1.4 x 1.2 x 16)
        // wheels: round(1.6 x 2.0 x 16) = 51, times the tight-cell multiplier beside a house
        CHECK(c.wheeled == tightWheels);
    }
    // Light cover and concealment 0.2 on a spill cell; none elsewhere.
    const CoverResult in = coverAgainst(w.grid(), rules(), info.doors.front(), {1, 1}, true);
    CHECK(in.cover == CoverClass::Light);
    CHECK(in.concealment == doctest::Approx(0.2));
    CHECK(coverAgainst(w.grid(), rules(), {20, 20}, {1, 1}, true).cover == CoverClass::None);
    CHECK_FALSE(w.spillAt({20, 20}));
    CHECK(w.groundOffsetCm({20, 20}) == 0);
}

TEST_CASE("T-DV2-11: at state 3 only the door cells beside the fallen half's facade take the spill") {
    // Loaded in state 3: no face has points, so the low half has fallen (destruction.md 12.1).
    Scene s = scene({.damage = {90}});
    World& w = *s.w;
    REQUIRE(w.buildingState(0) == 3);
    REQUIRE(w.buildingFallenHalf(0) == kHalfLow);
    const auto low = doorsOfHalf(w, kHalfLow);
    CHECK(spillCells(w) == low);
    CHECK(low.size() > 0);
    CHECK(low.size() < 32);
    for (const auto& [x, y] : doorsOfHalf(w, kHalfHigh))
        if (!low.count({x, y})) CHECK(w.groundOffsetCm({x, y}) == 0);
    // A door cell of the low half costs what a ruin's does; one of the high half is as built.
    for (const auto& [x, y] : low)
        CHECK(w.groundOffsetCm({x, y}) == 40);
    // Live: the high half (the north face) falls at state 3, then the ruin spills on every door.
    Scene t = scene();
    World& v = *t.w;
    CHECK(spillCells(v).empty());
    for (int k = 0; k < 2; ++k)
        WorldTestAccess::directBlast(v, t.firer, weapon("howitzer_155"), {111, 111}, kNoSoldier);
    v.step();
    REQUIRE(v.buildingState(0) == 3);
    REQUIRE(v.buildingFallenHalf(0) == kHalfHigh);
    const auto high = doorsOfHalf(v, kHalfHigh);
    CHECK(spillCells(v) == high);
    CHECK(high.size() > 0);
    const std::uint32_t rev = v.groundRevision();
    CHECK(rev == 1); // the tick state 3 came: the spill
    v.step();
    CHECK(v.groundRevision() == rev);
    WorldTestAccess::addBuildingDamage(v, 0, 100000, t.firer, weapon("howitzer_155"));
    v.step();
    REQUIRE(v.buildingState(0) == 4);
    CHECK(spillCells(v).size() == 32);
    CHECK(v.groundRevision() == rev + 1);
    v.step();
    CHECK(v.groundRevision() == rev + 1);
}

TEST_CASE(
    "T-DV2-11: a spill cell with a crater combines: offsets add, multipliers multiply, cover is the better") {
    Scene s = scene({.damage = {120}});
    World& w = *s.w;
    const CellXY d = w.buildingInfo(0).doors.front();
    const GroundCosts spill = groundCosts(w, d);
    WorldTestAccess::addCellPoints(w, d, DestructionClass::Ground, 8); // a small crater under the spill
    w.step();
    REQUIRE(w.grid()->craterStateAt(std::uint32_t(d.x), std::uint32_t(d.y)) == 1);
    CHECK(w.groundOffsetCm(d) == -30 + 40);
    CHECK(w.groundRevision() == 1);
    const GroundCosts both = groundCosts(w, d);
    CHECK(both.foot == 35);    // round(1.2 x 1.2 x 1.5 x 16) = 34.56
    CHECK(both.tracked == 30); // round(1.4 x 1.1 x 1.2 x 16) = 29.57
    CHECK(both.foot > spill.foot);
    // A large crater: heavy cover and 0.3 beat the spill's light 0.2; the offsets add.
    WorldTestAccess::addCellPoints(w, d, DestructionClass::Ground, 40);
    w.step();
    REQUIRE(w.grid()->craterStateAt(std::uint32_t(d.x), std::uint32_t(d.y)) == 2);
    CHECK(w.groundOffsetCm(d) == -100 + 40);
    const CoverResult in = coverAgainst(w.grid(), rules(), d, {1, 1}, true);
    CHECK(in.cover == CoverClass::Heavy);
    CHECK(in.concealment == doctest::Approx(0.3));
}

TEST_CASE("T-DV2-11: tables without the block have no offsets, no spill and no revision") {
    DataTables off = tables();
    off.combat->destructionV2 = {};
    Scene s = scene({.damage = {120}, .data = &off});
    World& w = *s.w;
    impact(s, "howitzer_155", {41, 41});
    REQUIRE(w.grid()->craterStateAt(20, 20) == 2);
    CHECK(w.groundOffsetCm({20, 20}) == 0);
    CHECK(w.groundHeightM(20, 20) == w.grid()->heightAt(20, 20));
    CHECK(spillCells(w).empty());
    CHECK(w.groundRevision() == 0);
}

TEST_CASE(
    "T-DV2-12: groundRevision and the spill survive a snapshot, are hashed, and a bad counter is refused") {
    Scene s = scene();
    World& w = *s.w;
    impact(s, "mortar_81", {41, 41});
    for (int k = 0; k < 2; ++k)
        WorldTestAccess::directBlast(w, s.firer, weapon("howitzer_155"), {111, 111}, kNoSoldier);
    w.step();
    REQUIRE(w.buildingState(0) == 3);
    REQUIRE(w.groundRevision() >= 2);
    const std::vector<std::uint8_t> blob = w.saveSnapshot();
    std::optional<World> loaded = World::loadSnapshot(blob, s.rig->config);
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == w.stateHash());
    CHECK(loaded->groundRevision() == w.groundRevision());
    CHECK(spillCells(*loaded) == spillCells(w));
    CHECK(loaded->groundOffsetCm({20, 20}) == -30);
    const CellXY d = *w.buildingInfo(0).doors.begin();
    for (const CellXY c : {d, CellXY{20, 20}}) {
        CHECK(loaded->groundOffsetCm(c) == w.groundOffsetCm(c));
        CHECK(groundCosts(*loaded, c) == groundCosts(w, c));
    }
    // Every cell of the grid: offset, spill and the three costs match the original (the spill's costs are
    // rebuilt on load, before the cell table settles the craters).
    for (int y = 0; y < 128; ++y)
        for (int x = 0; x < 128; ++x) {
            CHECK(loaded->groundOffsetCm({x, y}) == w.groundOffsetCm({x, y}));
            CHECK(loaded->spillAt({x, y}) == w.spillAt({x, y}));
            CHECK(groundCosts(*loaded, {x, y}) == groundCosts(w, {x, y}));
        }
    // The loaded World and the original step on alike (a spill the load rebuilt makes the same costs).
    for (int k = 0; k < 5; ++k) {
        loaded->step();
        w.step();
    }
    CHECK(loaded->stateHash() == w.stateHash());
    // The counter is part of the hash, and it cannot pass the saved tick.
    const std::uint64_t base = w.stateHash();
    WorldTestAccess::setGroundRevision(w, w.groundRevision() + 1);
    CHECK(w.stateHash() != base);
    CHECK(World::loadSnapshot(w.saveSnapshot(), s.rig->config).has_value());
    WorldTestAccess::setGroundRevision(w, w.tick() + 1);
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), s.rig->config).has_value());
}

TEST_CASE("T-DV2-12: a ruin's spill with a crater under it loads to the same costs and offsets") {
    Scene s = scene({.damage = {120}});
    World& w = *s.w;
    const CellXY d = w.buildingInfo(0).doors.front();
    WorldTestAccess::addCellPoints(w, d, DestructionClass::Ground, 40);
    w.step();
    REQUIRE(w.groundOffsetCm(d) == -100 + 40);
    std::optional<World> loaded = World::loadSnapshot(w.saveSnapshot(), s.rig->config);
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == w.stateHash());
    CHECK(spillCells(*loaded).size() == 32);
    CHECK(loaded->groundOffsetCm(d) == -60);
    CHECK(groundCosts(*loaded, d) == groundCosts(w, d));
    for (const CellXY c : w.buildingInfo(0).doors)
        CHECK(groundCosts(*loaded, c) == groundCosts(w, c));
}

TEST_CASE("T-DV2-13: craters, a ruin's spill and a replay: the same World twice, and by replay") {
    const auto run = [] {
        Scene s = scene();
        impact(s, "howitzer_155", {41, 41});
        for (int k = 0; k < 3; ++k)
            WorldTestAccess::directBlast(*s.w, s.firer, weapon("howitzer_155"), {111, 111}, kNoSoldier);
        s.w->stepN(10);
        return std::make_pair(s.w->stateHash(), s.w->groundRevision());
    };
    const auto a = run(), b = run();
    CHECK(a == b);
    CHECK(a.second >= 2);
}
