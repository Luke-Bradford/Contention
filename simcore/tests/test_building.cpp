// Buildings S1 (#225; docs/design/buildings.md 1-3, 12): buildings in the World as static map data. T-BLD-1
// is the design's acceptance test (map 01 gives the 3 table exactly); the rest pins the edges of the rules
// (doors, facade, overlap, the garrison block) and that nothing about behaviour or the state hash changes.

#include <doctest/doctest.h>

#include <array>
#include <filesystem>
#include <fstream>
#include <limits>
#include <sstream>
#include <string>
#include <vector>

#include "simcore/building.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const DataTables& realData() {
    static const DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    return r.tables;
}

const LoadedMap& map01() {
    static const MapLoadResult r = loadMapFile(
        std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/map.json", realData().terrain);
    REQUIRE(r.ok());
    return *r.map;
}

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

DataLoadResult loadRules(const std::string& rules) {
    DataLoadResult out;
    parseCombatRulesJson(rules, "combat_rules.json", out);
    return out;
}

// A building from a polygon of whole metres (kind and id only matter for drawing and errors).
MapBuilding building(std::vector<MapPoint> polygon, Scalar heightM, std::string id = "b") {
    return {.id = std::move(id), .kind = "house", .heightM = heightM, .polygon = std::move(polygon)};
}

// A 64 x 64 open grid, passable everywhere, with each building's cells marked as Feature::Building (what the
// map loader does), then costs rebuilt.
GameplayGrid gridWith(const std::vector<MapBuilding>& buildings) {
    auto g = GameplayGrid::create(64, 64);
    REQUIRE(g);
    for (const MapBuilding& b : buildings)
        for (const CellXY c : polygonCells(b.polygon, 64))
            g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    g->rebuildCosts(openRules());
    return *g;
}

bool hasError(const std::vector<std::string>& errors, const std::string& needle) {
    for (const auto& e : errors)
        if (e.find(needle) != std::string::npos) return true;
    return false;
}

} // namespace

TEST_CASE("T-BLD-1: map 01 gives the buildings.md 3 table exactly") {
    struct Row {
        const char* id;
        double height;
        int cells, floors, capacity, facade, slots, doors;
    };
    // buildings.md 3, from an independent Python rasteriser (tools/data/map_checks.py building_table()).
    constexpr std::array<Row, 15> kTable{{
        {"farmhouse", 9, 44, 2, 14, 25, 50, 29},
        {"farm_barn", 10, 78, 2, 24, 34, 68, 38},
        {"farm_shed", 4.5, 24, 1, 4, 16, 16, 20},
        {"village_house_1", 9, 36, 2, 12, 23, 46, 27},
        {"village_house_2", 9, 39, 2, 13, 25, 50, 29},
        {"village_church", 14, 63, 3, 24, 32, 96, 36},
        {"village_house_3", 9, 45, 2, 15, 27, 54, 31},
        {"village_house_4", 9, 36, 2, 12, 23, 46, 27},
        {"village_shop", 8, 51, 2, 17, 27, 54, 31},
        {"village_house_5", 9, 37, 2, 12, 24, 48, 28},
        {"village_workshop", 6, 72, 1, 12, 33, 33, 37},
        {"village_cottage", 6, 12, 1, 2, 10, 10, 14},
        {"village_barn", 7, 24, 2, 8, 16, 32, 20},
        {"field_barn_e", 7, 24, 2, 8, 16, 32, 20},
        {"field_barn_n", 7, 24, 2, 8, 16, 32, 20},
    }};
    const LoadedMap& m = map01();
    const World w({.seed = 1, .data = &realData(), .grid = &m.grid, .buildings = &m.buildings});
    REQUIRE(w.buildingCount() == kTable.size());
    std::size_t total = 0;
    for (std::uint32_t b = 0; b < kTable.size(); ++b) {
        const Row& row = kTable[b];
        const BuildingInfo& info = w.buildingInfo(b);
        CAPTURE(row.id);
        CHECK(m.buildings[b].id == row.id);
        CHECK(m.buildings[b].heightM == Scalar(row.height));
        CHECK(info.cells.size() == std::size_t(row.cells));
        CHECK(w.buildingFloors(b) == row.floors);
        CHECK(w.buildingCapacity(b) == row.capacity);
        CHECK(info.facade.size() == std::size_t(row.facade));
        CHECK(info.facade.size() * std::size_t(info.floors) == std::size_t(row.slots));
        CHECK(info.doors.size() == std::size_t(row.doors));
        CHECK(w.buildingOccupants(b) == 0);
        CHECK_FALSE(w.buildingOwner(b));
        total += info.cells.size();
        // buildingAt is b on every cell of b; every door is a featureless, foot-passable cell of no building.
        for (const CellXY c : info.cells)
            CHECK(w.buildingAt(c) == b);
        for (const CellXY d : info.doors) {
            CHECK_FALSE(w.buildingAt(d));
            CHECK(m.grid.featureAt(std::uint32_t(d.x), std::uint32_t(d.y)) == Feature::None);
            CHECK(m.grid.passable(std::uint32_t(d.x), std::uint32_t(d.y), Mobility::Foot));
        }
    }
    CHECK(total == 609); // maps.md T-MAP-6

    // buildingAt is none everywhere else: the building cells are exactly the grid's building features.
    std::size_t indexed = 0;
    for (std::int32_t y = 0; y < 512; ++y)
        for (std::int32_t x = 0; x < 512; ++x) {
            const auto b = w.buildingAt({x, y});
            CHECK((b.has_value() ==
                   (m.grid.featureAt(std::uint32_t(x), std::uint32_t(y)) == Feature::Building)));
            indexed += b.has_value();
        }
    CHECK(indexed == 609);
    CHECK_FALSE(w.buildingAt({-1, 0}));
    CHECK_FALSE(w.buildingAt({512, 0}));
    CHECK_FALSE(w.buildingAt({0, 512}));
}

TEST_CASE("T-BLD-1: a 4-cell building has 1 floor and capacity 0; facade and doors in y, then x order") {
    const std::vector<MapBuilding> list{building({{10, 10}, {14, 10}, {14, 14}, {10, 14}}, 3)};
    const GameplayGrid g = gridWith(list);
    const World w({.seed = 1, .data = &realData(), .grid = &g, .buildings = &list});
    REQUIRE(w.buildingCount() == 1);
    const BuildingInfo& b = w.buildingInfo(0);
    CHECK(b.cells == std::vector<CellXY>{{5, 5}, {6, 5}, {5, 6}, {6, 6}});
    CHECK(w.buildingFloors(0) == 1);   // floor(3 / 3.5) = 0, clamped to 1
    CHECK(w.buildingCapacity(0) == 0); // 4 x 4 x 1 / 24 = 0: cannot be garrisoned
    CHECK(b.facade == b.cells);        // every cell of a 2 x 2 block has an outside neighbour
    CHECK(b.doors == std::vector<CellXY>{{5, 4}, {6, 4}, {4, 5}, {7, 5}, {4, 6}, {7, 6}, {5, 7}, {6, 7}});
    CHECK_FALSE(w.buildingAt({4, 5}));
    CHECK(w.buildingAt({6, 6}) == 0u);
}

TEST_CASE("buildings: floors and capacity clamp to max_floors and max_capacity") {
    // 20 x 20 m = 100 cells; 60 m tall = 17 floors -> 3; 100 x 4 x 3 / 24 = 50 -> 24.
    const std::vector<MapBuilding> list{building({{20, 20}, {40, 20}, {40, 40}, {20, 40}}, 60),
                                        building({{0, 50}, {8, 50}, {8, 60}, {0, 60}}, Scalar(10.5))};
    const GameplayGrid g = gridWith(list);
    const World w({.seed = 1, .data = &realData(), .grid = &g, .buildings = &list});
    REQUIRE(w.buildingCount() == 2);
    CHECK(w.buildingInfo(0).cells.size() == 100);
    CHECK(w.buildingFloors(0) == 3);
    CHECK(w.buildingCapacity(0) == 24);
    CHECK(w.buildingInfo(0).facade.size() == 36); // the ring of a 10 x 10 block
    // 10.5 / 3.5 = 3 floors exactly; 20 cells x 4 x 3 / 24 = 10. On the west edge of the map: the off-map
    // side is facade but never a door.
    CHECK(w.buildingFloors(1) == 3);
    CHECK(w.buildingCapacity(1) == 10);
    for (const CellXY d : w.buildingInfo(1).doors)
        CHECK(d.x >= 0);
    CHECK(w.buildingInfo(1).doors.size() == 4 + 5 + 4); // south row, east column, north row

    // Hand-built heights the map loader would refuse: clamped on the float, before any cast.
    const Scalar nan = std::numeric_limits<Scalar>::quiet_NaN(),
                 inf = std::numeric_limits<Scalar>::infinity();
    const std::vector<MapBuilding> odd{
        building({{20, 20}, {40, 20}, {40, 40}, {20, 40}}, nan, "nan"),
        building({{0, 50}, {8, 50}, {8, 60}, {0, 60}}, inf, "inf"),
        building({{50, 50}, {60, 50}, {60, 60}, {50, 60}}, Scalar(1e30), "huge"),
        building({{50, 0}, {60, 0}, {60, 10}, {50, 10}}, -inf, "neg")};
    const GameplayGrid g2 = gridWith(odd);
    const World w2({.seed = 1, .data = &realData(), .grid = &g2, .buildings = &odd});
    REQUIRE(w2.buildingCount() == 4);
    CHECK(w2.buildingFloors(0) == 1);
    CHECK(w2.buildingFloors(1) == 3);
    CHECK(w2.buildingFloors(2) == 3);
    CHECK(w2.buildingFloors(3) == 1);
}

TEST_CASE("buildings: a door is in the grid, in no building, featureless and passable on foot") {
    // Two 2 x 2 blocks side by side, 2 cells apart: (5..6, 5..6) and (9..10, 5..6).
    const std::vector<MapBuilding> list{building({{10, 10}, {14, 10}, {14, 14}, {10, 14}}, 7, "a"),
                                        building({{18, 10}, {22, 10}, {22, 14}, {18, 14}}, 7, "b")};
    GameplayGrid g = gridWith(list);
    g.setFeature(5, 4, Feature::Hedge); // a hedge below a's south-west cell: not a door
    g.setTerrain(7, 6, TerrainClass::Water);
    TerrainRules rules = openRules();
    rules.multiplier[static_cast<std::size_t>(TerrainClass::Water)].fill(Scalar(0)); // water: impassable
    g.rebuildCosts(rules);
    const World w({.seed = 1, .data = &realData(), .grid = &g, .buildings = &list});
    REQUIRE(w.buildingCount() == 2);
    CHECK(w.buildingInfo(0).doors == std::vector<CellXY>{{6, 4}, {4, 5}, {7, 5}, {4, 6}, {5, 7}, {6, 7}});
    CHECK(w.buildingInfo(1).doors ==
          std::vector<CellXY>{{9, 4}, {10, 4}, {8, 5}, {11, 5}, {8, 6}, {11, 6}, {9, 7}, {10, 7}});

    // Touching buildings: a cell of the other building is facade but not a door.
    const std::vector<MapBuilding> touching{building({{10, 10}, {14, 10}, {14, 14}, {10, 14}}, 7, "a"),
                                            building({{14, 10}, {18, 10}, {18, 14}, {14, 14}}, 7, "b")};
    const GameplayGrid g2 = gridWith(touching);
    const World w2({.seed = 1, .data = &realData(), .grid = &g2, .buildings = &touching});
    CHECK(w2.buildingInfo(0).facade.size() == 4);
    CHECK(w2.buildingInfo(0).doors == std::vector<CellXY>{{5, 4}, {6, 4}, {4, 5}, {4, 6}, {5, 7}, {6, 7}});
    CHECK(w2.buildingAt({7, 5}) == 1u);
}

TEST_CASE("buildings: none without a grid or a building list; no garrison rules = capacity 0") {
    const std::vector<MapBuilding> list{building({{20, 20}, {40, 20}, {40, 40}, {20, 40}}, 8)};
    const GameplayGrid g = gridWith(list);
    CHECK(World({.seed = 1, .data = &realData(), .buildings = &list}).buildingCount() == 0);
    CHECK(World({.seed = 1, .data = &realData(), .grid = &g}).buildingCount() == 0);
    const World bare({.seed = 1,
                      .grid = &g,
                      .buildings = &list,
                      .formations = &testFormations()}); // no data: no garrison rules
    REQUIRE(bare.buildingCount() == 1);
    CHECK(bare.buildingFloors(0) == 1);
    CHECK(bare.buildingCapacity(0) == 0);
    CHECK(bare.buildingInfo(0).doors.size() == 40);
    CHECK_FALSE(bare.buildingAt({0, 0}));
}

TEST_CASE("buildings: the static table changes no behaviour; only their damage state joins the hash") {
    // Map 01's demo forces for 200 ticks, with and without the building table: every soldier the same every
    // tick. Since #295 (buildings.md 19.9) each building's damage and state are hashed, so the hashes differ.
    const LoadedMap& m = map01();
    const auto scenario = loadScenarioFile(
        std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/scenario_demo.json", realData());
    REQUIRE(scenario.ok());
    World with({.seed = 1, .data = &realData(), .grid = &m.grid, .buildings = &m.buildings});
    World without({.seed = 1, .data = &realData(), .grid = &m.grid});
    submitScenario(with, *scenario.scenario);
    submitScenarioAdvance(with, *scenario.scenario, {512, 520});
    submitScenario(without, *scenario.scenario);
    submitScenarioAdvance(without, *scenario.scenario, {512, 520});
    for (int t = 0; t < 200; ++t) {
        with.step();
        without.step();
        REQUIRE(with.soldierCount() == without.soldierCount());
        for (std::uint32_t i = 0; i < with.soldierCount(); ++i) {
            REQUIRE(with.soldierPosition(i) == without.soldierPosition(i));
            REQUIRE(with.soldierHp(i) == without.soldierHp(i));
            REQUIRE(with.soldierSuppression(i) == without.soldierSuppression(i));
        }
        REQUIRE(with.events().size() == without.events().size());
    }
    CHECK(with.buildingCount() == 15);
    CHECK(with.stateHash() != without.stateHash());
}

TEST_CASE("buildings: the map loader refuses buildings that share a cell") {
    const auto mapWith = [](const std::string& features) {
        return R"({"version": 1, "id": "t", "name": "T", "doc": "", "size_m": 128, "default_terrain": "open",
                   "terrain": [], "relief": [], "features": )" +
               features + "}";
    };
    const std::string a =
        R"({"id": "a", "type": "building", "polygon": [[10, 10], [20, 10], [20, 20], [10, 20]], "height_m": 7, "kind": "house"})";
    const std::string b =
        R"({"id": "b", "type": "building", "polygon": [[18, 18], [30, 18], [30, 30], [18, 30]], "height_m": 7, "kind": "shed"})";
    const std::string c =
        R"({"id": "c", "type": "building", "polygon": [[40, 40], [50, 40], [50, 50], [40, 50]], "height_m": 7, "kind": "shed"})";
    const auto bad = parseMapJson(mapWith("[" + a + ", " + c + ", " + b + "]"), "t.json", realData().terrain);
    CHECK_FALSE(bad.ok());
    CHECK_FALSE(bad.map);
    // a covers cells 5..9, b 9..14: they share (9, 9) only. One report per pair, as map_checks.py words it.
    CHECK(hasError(bad.errors, "buildings 'a' and 'b' share cell (9, 9)"));
    CHECK(bad.errors.size() == 1);
    const auto good = parseMapJson(mapWith("[" + a + ", " + c + "]"), "t.json", realData().terrain);
    CHECK(good.ok());

    // Twelve copies of one building (66 overlapping pairs): reports stop at ten.
    std::string many = "[";
    for (int k = 0; k < 12; ++k)
        many +=
            (k ? ", " : "") + std::string(R"({"id": "x)") + std::to_string(k) +
            R"(", "type": "building", "polygon": [[10, 10], [20, 10], [20, 20], [10, 20]], "height_m": 7, "kind": "house"})";
    const auto capped = parseMapJson(mapWith(many + "]"), "t.json", realData().terrain);
    CHECK_FALSE(capped.ok());
    CHECK(capped.errors.size() == 10);
}

TEST_CASE("buildings: the garrison block loads with the designed numbers, range-checked and hashed") {
    const GarrisonRules& g = realData().combat->garrison;
    CHECK(g.floorHeightM == doctest::Approx(3.5));
    CHECK(g.maxFloors == 3);
    CHECK(g.m2PerSoldier == 24);
    CHECK(g.maxCapacity == 24);
    CHECK(g.doorRadiusM == doctest::Approx(2.0));
    CHECK(g.doorIntervalS == doctest::Approx(0.5));
    CHECK(g.reslotS == doctest::Approx(5.0));
    CHECK(g.reslotHoldS == doctest::Approx(2.0));
    CHECK(g.elevatedSpotMult == doctest::Approx(1.2));
    CHECK(g.cover.hitMult == doctest::Approx(0.4));
    CHECK(g.cover.blockChance == doctest::Approx(0.6));
    CHECK(g.cover.blockPen == 2);
    CHECK(g.cover.suppMult == doctest::Approx(0.4));
    CHECK(g.cover.recoveryMult == doctest::Approx(2.5));
    CHECK(g.heExposureInside == doctest::Approx(0.6));
    CHECK(g.heExposureOutside == doctest::Approx(0.15));

    const std::string text = repoCombatRules();
    const DataLoadResult base = loadRules(text);
    REQUIRE(base.ok());
    const auto edit = [&](const std::string& from, const std::string& to) {
        std::string s = text;
        const auto at = s.find(from);
        REQUIRE(at != std::string::npos);
        s.replace(at, from.size(), to);
        return loadRules(s);
    };
    // Every key is in the content hash.
    for (const auto& [from, to] : std::vector<std::pair<std::string, std::string>>{
             {"\"floor_height_m\": 3.5", "\"floor_height_m\": 3.6"},
             {"\"max_floors\": 3", "\"max_floors\": 4"},
             {"\"m2_per_soldier\": 24", "\"m2_per_soldier\": 25"},
             {"\"max_capacity\": 24", "\"max_capacity\": 25"},
             {"\"door_radius_m\": 2.0", "\"door_radius_m\": 2.5"},
             {"\"door_interval_s\": 0.5", "\"door_interval_s\": 0.6"},
             {"\"reslot_s\": 5.0", "\"reslot_s\": 6.0"},
             {"\"reslot_hold_s\": 2.0", "\"reslot_hold_s\": 3.0"},
             {"\"elevated_spot_mult\": 1.2", "\"elevated_spot_mult\": 1.3"},
             // The garrison row's own numbers (data/combat_rules.json garrison.cover): hit_mult 0.4 and
             // supp_mult 0.4 are also the heavy cover row's since #816, so each anchors on the garrison's
             // neighbouring value (block_chance 0.6).
             {"\"hit_mult\": 0.4, \"block_chance\": 0.6", "\"hit_mult\": 0.5, \"block_chance\": 0.6"},
             {"\"block_chance\": 0.6", "\"block_chance\": 0.7"},
             {"\"block_chance\": 0.6, \"block_pen\": 2", "\"block_chance\": 0.6, \"block_pen\": 3"},
             {"\"supp_mult\": 0.4, \"recovery_mult\": 2.5", "\"supp_mult\": 0.3, \"recovery_mult\": 2.5"},
             {"\"recovery_mult\": 2.5", "\"recovery_mult\": 3.0"},
             {"\"inside\": 0.6", "\"inside\": 0.7"},
             {"\"outside\": 0.15", "\"outside\": 0.2"}}) {
        CAPTURE(from);
        const DataLoadResult other = edit(from, to);
        REQUIRE(other.ok());
        CHECK(other.tables.contentHash() != base.tables.contentHash());
    }
    // Out of the schema's ranges: refused, nothing loaded.
    for (const auto& [from, to, path] : std::vector<std::array<std::string, 3>>{
             {"\"floor_height_m\": 3.5", "\"floor_height_m\": 0", "garrison.floor_height_m"},
             {"\"max_floors\": 3", "\"max_floors\": 0", "garrison.max_floors"},
             {"\"m2_per_soldier\": 24", "\"m2_per_soldier\": 0", "garrison.m2_per_soldier"},
             {"\"max_capacity\": 24", "\"max_capacity\": 101", "garrison.max_capacity"},
             {"\"door_radius_m\": 2.0", "\"door_radius_m\": 0", "garrison.door_radius_m"},
             {"\"door_interval_s\": 0.5", "\"door_interval_s\": 0.01", "garrison.door_interval_s"},
             {"\"reslot_s\": 5.0", "\"reslot_s\": 61", "garrison.reslot_s"},
             {"\"reslot_hold_s\": 2.0", "\"reslot_hold_s\": -1", "garrison.reslot_hold_s"},
             {"\"elevated_spot_mult\": 1.2", "\"elevated_spot_mult\": 0.9", "garrison.elevated_spot_mult"},
             {"\"recovery_mult\": 2.5", "\"recovery_mult\": 0.5", "garrison.cover.recovery_mult"},
             {"\"outside\": 0.15", "\"outside\": 1.5", "garrison.he_exposure.outside"},
             {"\"max_floors\": 3", "\"max_floors\": 2.5", "garrison.max_floors"}}) {
        CAPTURE(to);
        const DataLoadResult bad = edit(from, to);
        CHECK_FALSE(bad.ok());
        CHECK_FALSE(bad.tables.combat);
        CHECK(hasError(bad.errors, path));
    }
}
