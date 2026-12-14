// Map loader tests: docs/design/maps.md "Tests the sim must pass (maps)", T-MAP-1 .. T-MAP-7 (#90).
#include <doctest/doctest.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <filesystem>
#include <string>
#include <utility>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/path.h"
#include "simcore/world.h"

using namespace simcore;

namespace {

std::vector<CellXY> sorted(std::vector<CellXY> v) {
    std::sort(v.begin(), v.end(), [](CellXY a, CellXY b) { return a.y != b.y ? a.y < b.y : a.x < b.x; });
    v.erase(std::unique(v.begin(), v.end()), v.end());
    return v;
}

std::vector<CellXY> cellsOf(std::initializer_list<std::array<int, 2>> list) {
    std::vector<CellXY> v;
    for (const auto& c : list)
        v.push_back({c[0], c[1]});
    return sorted(v);
}

// The real balance tables (terrain.csv, features.csv, mobility.csv, units.csv ...).
const DataTables& realData() {
    static const DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    return r.tables;
}

// A 128 m (64-cell) map with the given terrain and features JSON arrays.
std::string smallMap(const std::string& terrain, const std::string& features,
                     const std::string& relief = "[]", const std::string& size = "128") {
    return R"({"version": 1, "id": "t", "name": "T", "doc": "", "size_m": )" + size +
           R"(, "default_terrain": "open", "terrain": )" + terrain + R"(, "relief": )" + relief +
           R"(, "features": )" + features + "}";
}

bool hasError(const std::vector<std::string>& errors, const std::string& needle) {
    for (const auto& e : errors)
        if (e.find(needle) != std::string::npos) return true;
    return false;
}

} // namespace

TEST_CASE("T-MAP-1: rule P gives the cells of maps.md section 5") {
    CHECK(sorted(polygonCells({{0, 0}, {4, 0}, {4, 4}, {0, 4}}, 64)) ==
          cellsOf({{0, 0}, {1, 0}, {0, 1}, {1, 1}}));
    // Edges through cell centres: in on the west/south edges, out on the east/north ones.
    CHECK(sorted(polygonCells({{1, 1}, {5, 1}, {5, 5}, {1, 5}}, 64)) ==
          cellsOf({{0, 0}, {1, 0}, {0, 1}, {1, 1}}));
    const auto tri = cellsOf({{0, 0}, {1, 0}, {2, 0}, {0, 1}, {1, 1}, {0, 2}});
    CHECK(sorted(polygonCells({{0, 0}, {8, 0}, {0, 8}}, 64)) == tri);
    CHECK(sorted(polygonCells({{0, 8}, {8, 0}, {0, 0}}, 64)) == tri); // winding does not matter
}

TEST_CASE("T-MAP-2: lines walk combat.md 1.1 and widen by Chebyshev distance") {
    CHECK(sorted(lineCells({{1, 1}, {9, 1}})) == cellsOf({{0, 0}, {1, 0}, {2, 0}, {3, 0}, {4, 0}}));
    // Widened by 1 on a 64-cell map: x 0..5, y 0..1 (x -1 and y -1 clipped) = 12 cells.
    const auto r = parseMapJson(
        smallMap(R"([{"id": "r", "class": "road", "line": [[1, 1], [9, 1]], "half_width_cells": 1}])", "[]"),
        "t.json", realData().terrain);
    REQUIRE(r.ok());
    std::vector<CellXY> roads;
    for (std::int32_t y = 0; y < 64; ++y)
        for (std::int32_t x = 0; x < 64; ++x)
            if (r.map->grid.terrainAt(x, y) == TerrainClass::Road) roads.push_back({x, y});
    CHECK(roads.size() == 12);
    CHECK(std::all_of(roads.begin(), roads.end(), [](CellXY c) { return c.x <= 5 && c.y <= 1; }));

    // Diagonal (1,1) -> (9,9): the 5 diagonal cells plus both side cells at each of the 4 corners.
    const auto diag = sorted(lineCells({{1, 1}, {9, 9}}));
    CHECK(diag.size() == 13);
    CHECK(diag == cellsOf({{0, 0},
                           {1, 0},
                           {0, 1},
                           {1, 1},
                           {2, 1},
                           {1, 2},
                           {2, 2},
                           {3, 2},
                           {2, 3},
                           {3, 3},
                           {4, 3},
                           {3, 4},
                           {4, 4}}));
}

TEST_CASE("T-MAP-3: ridge heights") {
    const std::vector<MapPoint> crest{{11, 51}, {91, 51}};
    CHECK(ridgeHeightAt(crest, 8, 10, 25, 25) == doctest::Approx(8.0).epsilon(1e-6));
    CHECK(ridgeHeightAt(crest, 8, 10, 25, 28) == doctest::Approx(5.12).epsilon(1e-6));
    CHECK(ridgeHeightAt(crest, 8, 10, 3, 25) == doctest::Approx(6.72).epsilon(1e-6));
    CHECK(ridgeHeightAt(crest, 8, 10, 25, 30) == 0.0);
    // Through the loader: stored as Scalar.
    const auto r = parseMapJson(
        smallMap("[]", "[]",
                 R"([{"id": "g", "crest": [[11, 51], [91, 51]], "height_m": 8, "half_width_m": 10}])"),
        "t.json", realData().terrain);
    REQUIRE(r.ok());
    CHECK(std::fabs(r.map->grid.heightAt(25, 28) - 5.12f) < 1e-4f);
    CHECK(r.map->grid.heightAt(25, 30) == 0.0f);
}

TEST_CASE("T-MAP-4: track gaps and feature precedence, whatever the file order") {
    const std::string terrain =
        R"([{"id": "trk", "class": "track", "line": [[0, 21], [127, 21]], "half_width_cells": 0}])";
    const std::string hedge = R"({"id": "h", "type": "hedge", "line": [[21, 0], [21, 127]]})";
    const std::string wall = R"({"id": "w", "type": "wall", "line": [[21, 41], [21, 61]]})";
    const std::string building =
        R"({"id": "b", "type": "building", "polygon": [[18, 30], [24, 30], [24, 34], [18, 34]], "height_m": 7, "kind": "house"})";
    for (const std::string& features :
         {"[" + hedge + "," + wall + "," + building + "]", "[" + building + "," + wall + "," + hedge + "]",
          "[" + wall + "," + building + "," + hedge + "]"}) {
        CAPTURE(features);
        const auto r = parseMapJson(smallMap(terrain, features), "t.json", realData().terrain);
        REQUIRE(r.ok());
        const GameplayGrid& g = r.map->grid;
        CHECK(g.featureAt(10, 10) == Feature::None); // track gap
        for (std::uint32_t y = 0; y < 64; ++y) {
            CAPTURE(y);
            if (y == 10) continue;
            if (y >= 15 && y <= 16) {
                for (std::uint32_t x = 9; x <= 11; ++x)
                    CHECK(g.featureAt(x, y) == Feature::Building);
            } else if (y >= 20 && y <= 30) {
                CHECK(g.featureAt(10, y) == Feature::Wall);
            } else {
                CHECK(g.featureAt(10, y) == Feature::Hedge);
            }
        }
        REQUIRE(r.map->buildings.size() == 1);
        CHECK(r.map->buildings[0].id == "b");
        CHECK(r.map->buildings[0].heightM == 7.0f);
        CHECK(r.map->buildings[0].kind == "house");
    }
}

TEST_CASE("T-MAP-5: movement cost is terrain x feature") {
    const std::string terrain =
        R"([{"id": "f", "class": "forest", "polygon": [[0, 40], [127, 40], [127, 60], [0, 60]]},
        {"id": "m", "class": "marsh", "polygon": [[0, 80], [127, 80], [127, 100], [0, 100]]}])";
    const std::string features = R"([{"id": "h", "type": "hedge", "line": [[1, 1], [1, 30]]},
        {"id": "w", "type": "wall", "line": [[11, 41], [11, 99]]}])";
    const auto r = parseMapJson(smallMap(terrain, features), "t.json", realData().terrain);
    REQUIRE(r.ok());
    const GameplayGrid& g = r.map->grid;
    REQUIRE(g.terrainAt(0, 5) == TerrainClass::Open);
    REQUIRE(g.featureAt(0, 5) == Feature::Hedge);
    CHECK(g.costAt(0, 5, Mobility::Foot) == 77);
    CHECK(g.costAt(0, 5, Mobility::Wheeled) == kImpassable);
    // 1.4 x 2.0 x 16 = 45 for the hedge; column 0 is the map edge, so the cell is tight for tracks
    // (vehicles.md 9.3, #161): min(45 x 8, 254).
    CHECK(g.costAt(0, 5, Mobility::Tracked) == 254);
    REQUIRE(g.terrainAt(5, 25) == TerrainClass::Forest);
    REQUIRE(g.featureAt(5, 25) == Feature::Wall);
    CHECK(g.costAt(5, 25, Mobility::Foot) == 86);
    REQUIRE(g.terrainAt(5, 45) == TerrainClass::Marsh);
    REQUIRE(g.featureAt(5, 45) == Feature::Wall);
    CHECK(g.costAt(5, 45, Mobility::Tracked) == 160);
    // A cell without a feature costs its terrain alone; a building blocks everything.
    CHECK(g.costAt(20, 5, Mobility::Foot) == 19); // open 1.2 x 16 = 19.2
}

TEST_CASE("rebuildCosts caps the multiplier at 15.9") {
    auto g = GameplayGrid::create(32, 32);
    REQUIRE(g);
    TerrainRules rules;
    for (auto& row : rules.multiplier)
        row.fill(Scalar(10));
    rules.maxGradePct.fill(Scalar(100));
    rules.featureMultiplier[static_cast<std::size_t>(Feature::Hedge)] = {Scalar(10), Scalar(0), Scalar(1)};
    g->setFeature(1, 1, Feature::Hedge);
    g->rebuildCosts(rules);
    CHECK(g->costAt(1, 1, Mobility::Foot) == 254); // 100 -> 15.9 x 16 = 254.4
    CHECK(g->costAt(1, 1, Mobility::Wheeled) == kImpassable);
    CHECK(g->costAt(1, 1, Mobility::Tracked) == 160);
    CHECK(g->costAt(0, 0, Mobility::Foot) == 160);
}

// --- vehicles.md 9.10, T-VPATH-1 .. 3 (#161): rule V1 with the shipped rules (open ground costs 19 on foot,
// 26 on wheels, 22 on tracks). The design's grids are 16 x 16 and 24 x 12 cells; a grid is a multiple of 32
// cells a side, so these are 32 x 32 with the same layout, and the far-corner edge probe is (31, 31).

namespace {
GameplayGrid openMap(const TerrainRules& rules) {
    auto g = GameplayGrid::create(32, 32);
    REQUIRE(g.has_value());
    g->rebuildCosts(rules);
    return *g;
}
// The shipped rules with rule V1 switched off (no data file can say this: the loader refuses it).
TerrainRules withoutTightCells() {
    TerrainRules r = realData().terrain;
    r.tightCostMult = {1, 1, 1};
    return r;
}
} // namespace

TEST_CASE("T-VPATH-1: tight cells cost 8 times more for wheels and tracks, capped at 254; foot unchanged") {
    const TerrainRules& rules = realData().terrain;
    auto g = openMap(rules);
    g.setFeature(8, 8, Feature::Building);
    g.setFeature(3, 12, Feature::Hedge);
    g.setTerrain(9, 9, TerrainClass::Field);
    auto plain = g;
    g.rebuildCosts(rules);
    plain.rebuildCosts(withoutTightCells());
    struct Row {
        std::uint32_t x, y;
        Cost foot, wheeled, tracked;
    };
    for (const Row& r : {
             Row{8, 8, 0, 0, 0},        // the building
             Row{7, 7, 19, 208, 176},   // next to it (diagonal)
             Row{9, 8, 19, 208, 176},   // next to it (side)
             Row{9, 9, 22, 254, 208},   // field next to it: wheeled 32 x 8 = 256, capped; tracked 26 x 8
             Row{6, 8, 19, 26, 22},     // two cells away
             Row{3, 12, 77, 0, 45},     // the hedge: tracks pass it, and it is not tight for them
             Row{4, 12, 19, 208, 22},   // next to the hedge: blocked for wheels only
             Row{4, 13, 19, 208, 22},   //
             Row{5, 12, 19, 26, 22},    //
             Row{0, 5, 19, 208, 176},   // map edge
             Row{31, 31, 19, 208, 176}, // map corner
             Row{1, 1, 19, 26, 22},     // one cell in
         }) {
        CAPTURE(r.x);
        CAPTURE(r.y);
        CHECK(g.costAt(r.x, r.y, Mobility::Foot) == r.foot);
        CHECK(g.costAt(r.x, r.y, Mobility::Wheeled) == r.wheeled);
        CHECK(g.costAt(r.x, r.y, Mobility::Tracked) == r.tracked);
    }
    // Only the cost changes: every cell is passable exactly as without the rule, and foot costs the same.
    for (std::uint32_t y = 0; y < 32; ++y)
        for (std::uint32_t x = 0; x < 32; ++x) {
            for (const Mobility m : {Mobility::Foot, Mobility::Wheeled, Mobility::Tracked})
                CHECK(g.passable(x, y, m) == plain.passable(x, y, m));
            CHECK(g.costAt(x, y, Mobility::Foot) == plain.costAt(x, y, Mobility::Foot));
        }
    CHECK(plain.costAt(7, 7, Mobility::Wheeled) == 26);
    CHECK(plain.costAt(0, 5, Mobility::Tracked) == 22);
}

TEST_CASE("T-VPATH-2: a wheeled path keeps one cell off the wall of a corridor") {
    // Buildings along rows 3 and 8: a corridor of rows 4..7, whose rows 4 and 7 are tight.
    auto g = openMap(realData().terrain);
    for (std::uint32_t x = 0; x < 32; ++x) {
        g.setFeature(x, 3, Feature::Building);
        g.setFeature(x, 8, Feature::Building);
    }
    auto plain = g;
    g.rebuildCosts(realData().terrain);
    plain.rebuildCosts(withoutTightCells());
    const PathRequest q{{1, 4}, {22, 4}, Mobility::Wheeled, 0};
    Pathfinder pf(g);
    const PathResult r = pf.find(q);
    REQUIRE(r.status == PathStatus::Found);
    std::vector<GridCell> expected{{1, 4}};
    for (std::uint32_t x = 2; x <= 22; ++x)
        expected.push_back({x, 5});
    expected.push_back({22, 4});
    CHECK(r.cells == expected);
    CHECK(r.cost == 7644); // 14 x 26 + 20 x 10 x 26 + 10 x 208
    // Without the rule: straight along the wall.
    Pathfinder pfPlain(plain);
    const PathResult p = pfPlain.find(q);
    REQUIRE(p.status == PathStatus::Found);
    REQUIRE(p.cells.size() == 22);
    for (const GridCell& c : p.cells)
        CHECK(c.y == 4);
    CHECK(p.cost == 5460); // 21 x 10 x 26
}

TEST_CASE("T-VPATH-3: a wheeled path still squeezes through a one-cell gap when that is the only way") {
    auto g = openMap(realData().terrain);
    for (std::uint32_t y = 0; y < 32; ++y)
        if (y != 6) g.setFeature(12, y, Feature::Building);
    auto plain = g;
    g.rebuildCosts(realData().terrain);
    plain.rebuildCosts(withoutTightCells());
    const PathRequest q{{2, 6}, {21, 6}, Mobility::Wheeled, 0};
    for (const auto& [grid, cost] :
         {std::pair{&g, 10400u}, {&plain, 4940u}}) { // 16 x 260 + 3 x 2080; 19 x 260
        CAPTURE(cost);
        Pathfinder pf(*grid);
        const PathResult r = pf.find(q);
        REQUIRE(r.status == PathStatus::Found);
        REQUIRE(r.cells.size() == 20);
        for (std::size_t i = 0; i < r.cells.size(); ++i)
            CHECK(r.cells[i] == GridCell{std::uint32_t(2 + i), 6});
        CHECK(r.cost == cost);
    }
    // The gap cell and the cells before and after it are the tight ones.
    for (std::uint32_t x = 10; x <= 14; ++x)
        CHECK(g.costAt(x, 6, Mobility::Wheeled) == (x >= 11 && x <= 13 ? 208 : 26));
}

TEST_CASE("T-MAP-6 / T-VPATH-4: map 01 with its gateways matches the reference rasteriser") {
    const auto r = loadMapFile(std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/map.json",
                               realData().terrain);
    for (const auto& e : r.errors)
        MESSAGE(e);
    REQUIRE(r.ok());
    const GameplayGrid& g = r.map->grid;
    CHECK(r.map->id == "greybox_01");
    CHECK(r.map->sizeM == 1024);
    REQUIRE(g.width() == 512);
    REQUIRE(g.height() == 512);

    std::array<std::size_t, kTerrainClassCount> terrain{};
    std::array<std::size_t, kFeatureCount> features{};
    Scalar highest = 0, steepestRise = 0;
    for (std::uint32_t y = 0; y < 512; ++y) {
        for (std::uint32_t x = 0; x < 512; ++x) {
            ++terrain[static_cast<std::size_t>(g.terrainAt(x, y))];
            ++features[static_cast<std::size_t>(g.featureAt(x, y))];
            highest = std::max(highest, g.heightAt(x, y));
            if (x + 1 < 512)
                steepestRise = std::max(steepestRise, std::fabs(g.heightAt(x + 1, y) - g.heightAt(x, y)));
            if (y + 1 < 512)
                steepestRise = std::max(steepestRise, std::fabs(g.heightAt(x, y + 1) - g.heightAt(x, y)));
        }
    }
    const auto t = [&](TerrainClass c) { return terrain[static_cast<std::size_t>(c)]; };
    const auto f = [&](Feature c) { return features[static_cast<std::size_t>(c)]; };
    CHECK(t(TerrainClass::Open) == 183241);
    CHECK(t(TerrainClass::Field) == 36977);
    CHECK(t(TerrainClass::Forest) == 31628);
    CHECK(t(TerrainClass::Urban) == 5874);
    CHECK(t(TerrainClass::Marsh) == 2210);
    CHECK(t(TerrainClass::Road) == 1573);
    CHECK(t(TerrainClass::Track) == 561);
    CHECK(t(TerrainClass::Water) == 80);
    CHECK(f(Feature::Building) == 609);
    CHECK(f(Feature::Hedge) == 1945);
    CHECK(f(Feature::Wall) == 443);
    CHECK(f(Feature::Hulk) == 0);

    struct Probe {
        std::uint32_t x, y;
        TerrainClass terrain;
        Feature feature;
        float height; // < 0: not checked
    };
    const Probe probes[] = {
        {0, 0, TerrainClass::Open, Feature::None, 0},
        {255, 256, TerrainClass::Road, Feature::None, 0},
        {250, 150, TerrainClass::Open, Feature::Hedge, -1},
        {245, 232, TerrainClass::Urban, Feature::Building, -1},
        {115, 175, TerrainClass::Urban, Feature::Wall, -1},
        {100, 380, TerrainClass::Forest, Feature::None, -1},
        {420, 150, TerrainClass::Forest, Feature::None, -1},
        {70, 154, TerrainClass::Water, Feature::None, -1},
        {322, 300, TerrainClass::Marsh, Feature::None, 0.6016f},
        {320, 360, TerrainClass::Open, Feature::None, 7.6031f},
        {380, 370, TerrainClass::Track, Feature::None, 7.9996f},
        {450, 370, TerrainClass::Open, Feature::None, 7.8631f},
    };
    for (const Probe& p : probes) {
        CAPTURE(p.x);
        CAPTURE(p.y);
        CHECK(g.terrainAt(p.x, p.y) == p.terrain);
        CHECK(g.featureAt(p.x, p.y) == p.feature);
        if (p.height >= 0) CHECK(std::fabs(g.heightAt(p.x, p.y) - p.height) < 1e-3f);
    }
    // Gaps cut by tracks, widened into gateways by the three gate_* entries (T-VPATH-4, vehicles.md 9.9,
    // #161): hedge_w_south, hedge_w_east and wall_farmyard. The cell past each end still holds its feature.
    for (std::uint32_t x = 142; x <= 148; ++x)
        CHECK(g.featureAt(x, 220) == Feature::None);
    CHECK(g.featureAt(141, 220) == Feature::Hedge);
    CHECK(g.featureAt(149, 220) == Feature::Hedge);
    for (std::uint32_t y = 251; y <= 254; ++y)
        CHECK(g.featureAt(220, y) == Feature::None);
    CHECK(g.featureAt(220, 250) == Feature::Hedge);
    CHECK(g.featureAt(220, 255) == Feature::Hedge);
    for (std::uint32_t y = 204; y <= 208; ++y)
        CHECK(g.featureAt(123, y) == Feature::None);
    CHECK(g.featureAt(123, 203) == Feature::Wall);
    CHECK(g.featureAt(123, 209) == Feature::Wall);
    // Since #811 a fourth gateway, gate_field_w_mid, cuts hedge_w_mid; the cells past its ends keep the
    // hedge.
    for (std::uint32_t y = 238; y <= 242; ++y)
        CHECK(g.featureAt(175, y) == Feature::None);
    CHECK(g.featureAt(175, 237) == Feature::Hedge);
    CHECK(g.featureAt(175, 243) == Feature::Hedge);
    // The map rule (9.11): a gap meant for vehicles is at least 3 cells wide, so its middle is not tight
    // for wheels (a track cell costs round(1.25 x 16) = 20; the gap's end cells 20 x 8).
    CHECK(g.costAt(145, 220, Mobility::Wheeled) == 20);
    CHECK(g.costAt(123, 206, Mobility::Wheeled) == 20);
    CHECK(g.costAt(123, 204, Mobility::Wheeled) == 160);

    CHECK(std::fabs(highest - 8.0f) < 1e-3f);
    // Grade per 2 m cell: 9.875% = 0.1975 m rise.
    CHECK(std::fabs(steepestRise * 50 - 9.875f) < 1e-3f);
    // All mobility classes pass the slope: every non-water, non-building, non-forest-wheeled cell is
    // passable.
    CHECK(g.passable(320, 360, Mobility::Wheeled));

    // Buildings keep their shape for drawing.
    CHECK(r.map->buildings.size() >= 8);
    for (const MapBuilding& b : r.map->buildings) {
        CHECK(b.heightM > 0);
        CHECK(b.polygon.size() >= 3);
    }

    // The same file gives the same grid (and so the same World hash) every time.
    const auto again = loadMapFile(std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/map.json",
                                   realData().terrain);
    REQUIRE(again.ok());
    CHECK(again.map->grid.contentHash() == g.contentHash());
}

TEST_CASE("T-MAP-7: scenario_demo queues 14 spawns in file order") {
    const DataTables& data = realData();
    const auto map =
        loadMapFile(std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/map.json", data.terrain);
    REQUIRE(map.ok());
    const auto r = loadScenarioFile(
        std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/scenario_demo.json", data);
    for (const auto& e : r.errors)
        MESSAGE(e);
    REQUIRE(r.ok());
    CHECK(r.scenario->map == "greybox_01");
    REQUIRE(r.scenario->sides.size() == 2);

    World w({.seed = 1, .data = &data, .grid = &map.map->grid});
    submitScenario(w, *r.scenario);
    REQUIRE(w.replay().commands.size() == 14);
    for (const Command& c : w.replay().commands) {
        CHECK(c.type == CommandType::SpawnSquad);
        CHECK(c.tick == 0);
    }
    w.step();
    REQUIRE(w.squads().size() == 14);
    const char* units[] = {"rifle_squad", "rifle_squad", "rifle_squad", "rifle_squad",
                           "mg_team",     "at_team",     "mbt"};
    for (std::uint32_t i = 0; i < 14; ++i) {
        CAPTURE(i);
        const PlayerId owner = i < 7 ? 0 : 1;
        CHECK(w.squads()[i].owner == owner);
        const std::string expected = std::string(owner == 0 ? "adc_" : "edp_") + units[i % 7];
        const std::uint32_t soldier = w.squads()[i].members.front();
        CHECK(data.units[w.soldierUnitType(soldier)].id == expected);
    }

    // An unknown unit fails the load: nothing to submit.
    const std::string bad = R"({"version": 1, "id": "x", "map": "t", "doc": "",
        "sides": [{"player": 0, "faction": "adc", "start_zone": [[0, 0], [10, 0], [10, 10]]}],
        "forces": [{"player": 0, "unit": "adc_rifle_squad", "at": [1, 1]},
                   {"player": 0, "unit": "no_such_unit", "at": [2, 2]}]})";
    const auto failed = parseScenarioJson(bad, "bad.json", data);
    CHECK_FALSE(failed.ok());
    CHECK_FALSE(failed.scenario.has_value());
    CHECK(hasError(failed.errors, "no_such_unit"));
}

TEST_CASE("scenario: a force's player needs a side, sides are unique") {
    const std::string text = R"({"version": 1, "id": "x", "map": "t", "doc": "",
        "sides": [{"player": 0, "faction": "adc", "start_zone": [[0, 0], [10, 0], [10, 10]]},
                  {"player": 0, "faction": "edp", "start_zone": [[0, 0], [10, 0], [10, 10]]}],
        "forces": [{"player": 3, "unit": "adc_rifle_squad", "at": [1, 1]}]})";
    const auto r = parseScenarioJson(text, "s.json", realData());
    CHECK(hasError(r.errors, "listed twice"));
    CHECK(hasError(r.errors, "has no side"));
}

TEST_CASE("T-SPAWN-1: scenario key face is optional and read like at (#406)") {
    const std::string text = R"({"version": 1, "id": "x", "map": "t", "doc": "",
        "sides": [{"player": 0, "faction": "adc", "start_zone": [[0, 0], [10, 0], [10, 10]]}],
        "forces": [{"player": 0, "unit": "adc_rifle_squad", "at": [1, 1], "face": [9, 1]},
                   {"player": 0, "unit": "adc_rifle_squad", "at": [2, 2]}]})";
    const auto r = parseScenarioJson(text, "s.json", realData());
    for (const auto& e : r.errors)
        MESSAGE(e);
    REQUIRE(r.ok());
    REQUIRE(r.scenario->forces.size() == 2);
    REQUIRE(r.scenario->forces[0].face.has_value());
    CHECK(*r.scenario->forces[0].face == MapPoint{9, 1});
    CHECK_FALSE(r.scenario->forces[1].face.has_value());
    CHECK(scenarioSpawnHeading(*r.scenario, r.scenario->forces[0]) == Vec2{8, 0});

    // End to end: the squad with face east spawns heading (1, 0).
    World w({.seed = 1, .data = &realData()});
    submitScenario(w, *r.scenario);
    w.step();
    REQUIRE(w.squads().size() == 2);
    CHECK(double(w.squads()[0].heading.x) == doctest::Approx(1.0));
    CHECK(double(w.squads()[0].heading.y) == doctest::Approx(0.0));

    // Same point rules as at: a pair of non-negative whole metres.
    for (const char* bad :
         {R"("face": [1])", R"("face": [-1, 0])", R"("face": [1.5, 0])", R"("face": "e")"}) {
        CAPTURE(bad);
        const std::string t = std::string(R"({"version": 1, "id": "x", "map": "t", "doc": "",
            "sides": [{"player": 0, "faction": "adc", "start_zone": [[0, 0], [10, 0], [10, 10]]}],
            "forces": [{"player": 0, "unit": "adc_rifle_squad", "at": [1, 1], )") +
                              bad + "}]}";
        const auto f = parseScenarioJson(t, "s.json", realData());
        CHECK_FALSE(f.ok());
        CHECK(hasError(f.errors, "forces[0].face"));
    }
}

TEST_CASE("map loader: buildings on road, track or water are rejected (lead ruling, #90)") {
    const std::string building =
        R"([{"id": "b", "type": "building", "polygon": [[0, 0], [8, 0], [8, 8], [0, 8]], "height_m": 7, "kind": "shed"}])";
    for (const char* cls : {"road", "track", "water"}) {
        CAPTURE(cls);
        const std::string terrain = std::string(R"([{"id": "x", "class": ")") + cls +
                                    R"(", "polygon": [[4, 4], [20, 4], [20, 20], [4, 20]]}])";
        const auto r = parseMapJson(smallMap(terrain, building), "t.json", realData().terrain);
        CHECK_FALSE(r.ok());
        CHECK_FALSE(r.map.has_value());
        CHECK(hasError(r.errors, "building 'b' covers cell (2, 2)"));
    }
    // A building too small to hold a cell centre blocks nothing: also an error.
    const auto tiny = parseMapJson(
        smallMap(
            "[]",
            R"([{"id": "s", "type": "building", "polygon": [[2, 2], [3, 2], [3, 3]], "height_m": 3, "kind": "shed"}])"),
        "t.json", realData().terrain);
    CHECK(hasError(tiny.errors, "covers no cell centre"));
}

TEST_CASE("map loader: untrusted input gives errors, never a grid") {
    const TerrainRules& rules = realData().terrain;
    const auto bad = [&](const std::string& text, const std::string& needle) {
        CAPTURE(text);
        const auto r = parseMapJson(text, "t.json", rules);
        CHECK_FALSE(r.ok());
        CHECK_FALSE(r.map.has_value());
        CHECK(hasError(r.errors, needle));
    };
    bad("not json", "invalid JSON");
    bad("[]", "top level must be an object");
    bad(R"({"version": 2})", "version");
    bad(smallMap("[]", "[]", "[]", "100"), "multiple of 64");
    bad(smallMap("[]", "[]", "[]", "8192"), "between 64 and 4096");
    bad(smallMap("[]", "[]", "[]", "0"), "between 64 and 4096");
    bad(smallMap("[]", "[]", "[]", "128.0"), "size_m: must be an integer");
    bad(smallMap(R"([{"id": "a", "class": "field", "polygon": [[0, 0], [128, 0], [0, 10]]}])", "[]"),
        "must lie in [0, 128)");
    bad(smallMap(R"([{"id": "a", "class": "field", "polygon": [[0, 0], [-1, 0], [0, 10]]}])", "[]"),
        "must lie in [0, 128)");
    bad(smallMap(R"([{"id": "a", "class": "field", "polygon": [[0, 0], [1.5, 0], [0, 10]]}])", "[]"),
        "must be an integer");
    bad(smallMap(R"([{"id": "a", "class": "field", "polygon": [[0, 0], [1, 0]]}])", "[]"),
        "at least 3 points");
    bad(smallMap(R"([{"id": "a", "class": "lava", "polygon": [[0, 0], [9, 0], [0, 9]]}])", "[]"),
        "unknown terrain class 'lava'");
    bad(smallMap(R"([{"id": "a", "class": "road", "line": [[0, 0], [9, 0]], "half_width_cells": 99}])", "[]"),
        "half_width_cells: must be between 0 and 8");
    bad(smallMap(
            R"([{"id": "a", "class": "road", "line": [[0, 0], [9, 0]], "polygon": [[0, 0], [9, 0], [0, 9]]}])",
            "[]"),
        "exactly one of");
    bad(smallMap("[]", R"([{"id": "h", "type": "hulk", "line": [[0, 0], [9, 0]]}])"),
        "must be hedge, wall, building, vehicle, shed, pile, bales or fence (not 'hulk')");
    bad(smallMap("[]", R"([{"id": "h", "type": "hedge", "line": [[0, 0], [99999999999999999999, 0]]}])"),
        "must be an integer");
    bad(smallMap("[]", "[]",
                 R"([{"id": "g", "crest": [[0, 0], [9, 0]], "height_m": 1e400, "half_width_m": 10}])"),
        "height_m");
    bad(smallMap("[]", "[]", R"([{"id": "g", "crest": [[0, 0], [9, 0]], "height_m": 5, "half_width_m": 1}])"),
        "half_width_m");
    bad(smallMap(
            "[]",
            R"([{"id": "b", "type": "building", "polygon": [[0, 0], [9, 0], [0, 9]], "height_m": 5, "kind": "castle"}])"),
        "unknown building kind");
}

TEST_CASE("map loader: hostile sizes are capped before any work is done") {
    const TerrainRules& rules = realData().terrain;
    // A crest with more points than any shape may have.
    std::string crest = "[";
    for (int i = 0; i < 1025; ++i)
        crest += std::string(i ? "," : "") + "[" + std::to_string(i % 100) + ", 5]";
    crest += "]";
    auto r = parseMapJson(
        smallMap("[]", "[]",
                 R"([{"id": "g", "crest": )" + crest + R"(, "height_m": 5, "half_width_m": 10}])"),
        "t.json", rules);
    CHECK(hasError(r.errors, "more than 1024 points"));

    // More entries than an array may hold.
    std::string many = "[";
    for (int i = 0; i < 4097; ++i)
        many += std::string(i ? "," : "") + R"({"id": "h", "type": "hedge", "line": [[0, 0], [2, 0]]})";
    many += "]";
    r = parseMapJson(smallMap("[]", many), "t.json", rules);
    CHECK(hasError(r.errors, "more than 4096 entries"));

    // Each shape within limits, but the total work is too much: 1000-point wide ridges on a 4096 m map.
    std::string wide = "[";
    for (int i = 0; i < 1000; ++i)
        wide += std::string(i ? "," : "") + "[" + std::to_string(i * 4) + ", 2000]";
    wide += "]";
    std::string ridges = "[";
    for (int i = 0; i < 20; ++i)
        ridges += std::string(i ? "," : "") + R"({"id": "g", "crest": )" + wide +
                  R"(, "height_m": 5, "half_width_m": 2048})";
    ridges += "]";
    r = parseMapJson(smallMap("[]", "[]", ridges, "4096"), "t.json", rules);
    CHECK_FALSE(r.map.has_value());
    CHECK(hasError(r.errors, "too complex to rasterise"));
}

TEST_CASE("features.csv: every feature needs a row; feeds costs and the data hash") {
    DataLoadResult a;
    parseFeaturesCsv("id,mult_foot,mult_wheeled,mult_tracked,height_m\nhedge,4.0,0,2.0,2.0\n", "features.csv",
                     a);
    CHECK(hasError(a.errors, "no row for id 'wall'"));
    CHECK(hasError(a.errors, "no row for id 'hulk'"));

    const DataTables& real = realData();
    const auto hedge = static_cast<std::size_t>(Feature::Hedge);
    CHECK(real.terrain.featureMultiplier[hedge][0] == 4.0f);
    CHECK(real.terrain.featureMultiplier[hedge][1] == 0.0f);
    CHECK(real.featureHeightM[hedge] == 2.0f);
    CHECK(real.featureHeightM[static_cast<std::size_t>(Feature::Building)] == 7.0f);

    DataTables changed = real;
    changed.terrain.featureMultiplier[hedge][0] = 5.0f;
    CHECK(changed.contentHash() != real.contentHash());
    DataTables redrawn = real;
    redrawn.featureHeightM[hedge] = 3.0f; // presentation only
    CHECK(redrawn.contentHash() == real.contentHash());

    DataLoadResult dup;
    parseFeaturesCsv("id,mult_foot,mult_wheeled,mult_tracked,height_m\nhedge,4,0,2,2\nhedge,4,0,2,2\n"
                     "wall,3,0,2.5,1.2\nbuilding,0,0,0,7\nhulk,2,0,0,2.5\n",
                     "features.csv", dup);
    CHECK(hasError(dup.errors, "duplicate id 'hedge'"));
}

TEST_CASE("map loader: the loaded grid blocks line of sight and enters the World hash") {
    const DataTables& data = realData();
    REQUIRE(data.combat);
    const auto map =
        loadMapFile(std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/map.json", data.terrain);
    REQUIRE(map.ok());
    const GameplayGrid* grid = &map.map->grid;
    // losOpacity takes cells (CellXY), not metres. Build the endpoints from world points so the units are
    // explicit: x 461 m / 501 m -> cells 230 / 250, y 465 m -> row 232. The ray runs along row 232 through
    // the village_house_1 cell (245, 232) (village: x 450-580 m, y 440-600 m).
    const CellXY building{245, 232};
    REQUIRE(grid->featureAt(std::uint32_t(building.x), std::uint32_t(building.y)) == Feature::Building);
    const CellXY west = cellOf({Scalar(2 * 230 + 1), Scalar(2 * 232 + 1)});
    const CellXY east = cellOf({Scalar(2 * 250 + 1), Scalar(2 * 232 + 1)});
    REQUIRE(west == CellXY{230, 232});
    REQUIRE(east == CellXY{250, 232});
    bool crossesBuilding = false;
    walkRay(west, east, [&](CellXY c) {
        crossesBuilding |= c == building;
        return true;
    });
    REQUIRE(crossesBuilding);
    CHECK(losOpacity(grid, *data.combat, west, east) >= Scalar(1));
    // Over open ground in the south-west corner (cells (0, 0) -> (10, 0)): clear.
    REQUIRE(grid->terrainAt(5, 0) == TerrainClass::Open);
    CHECK(losOpacity(grid, *data.combat, CellXY{0, 0}, CellXY{10, 0}) == Scalar(0));
    // Without a grid (the endless plain) the same ray is clear.
    CHECK(losOpacity(nullptr, *data.combat, west, east) == Scalar(0));
    // The World hashes the grid it is given.
    World with({.seed = 1, .data = &data, .grid = grid});
    World without({.seed = 1, .data = &data});
    CHECK(with.stateHash() != without.stateHash());
}

namespace {

struct AdvanceRun {
    std::uint64_t hash = 0;
    std::size_t shots = 0, hits = 0, coverHits = 0, stateChanges = 0;
};

// What simcli --map-file .../map.json --scenario demo --advance-to X,Y --ticks N does (#131).
AdvanceRun runAdvance(const DataTables& data, const LoadedMap& map, const LoadedScenario& scenario,
                      MapPoint to, std::uint32_t ticks) {
    World w({.seed = 1, .data = &data, .grid = &map.grid});
    submitScenario(w, scenario);
    submitScenarioAdvance(w, scenario, to);
    AdvanceRun r;
    for (std::uint32_t t = 0; t < ticks; ++t) {
        w.step();
        for (const auto& e : w.events()) {
            r.shots += e.type == CombatEventType::Shot;
            r.hits += e.type == CombatEventType::Hit;
            r.coverHits += e.type == CombatEventType::CoverHit;
            r.stateChanges += e.type == CombatEventType::StateChanged;
        }
    }
    r.hash = w.stateHash();
    return r;
}

} // namespace

TEST_CASE("scenario advance (#131): one tick-0 Move per force after the spawns, and the sides fight") {
    const DataTables& data = realData();
    const auto map =
        loadMapFile(std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/map.json", data.terrain);
    REQUIRE(map.ok());
    const auto sc = loadScenarioFile(
        std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/scenario_demo.json", data);
    REQUIRE(sc.ok());
    const LoadedScenario& scenario = *sc.scenario;
    const MapPoint village{512, 520}; // docs/design/scenarios.md section 9

    World w({.seed = 1, .data = &data, .grid = &map.map->grid});
    submitScenario(w, scenario);
    submitScenarioAdvance(w, scenario, village);
    const auto& cmds = w.replay().commands;
    const std::size_t n = scenario.forces.size();
    REQUIRE(cmds.size() == 2 * n);
    for (std::size_t i = 0; i < n; ++i) {
        CAPTURE(i);
        CHECK(cmds[i].type == CommandType::SpawnSquad);
        const Command& m = cmds[n + i];
        CHECK(m.type == CommandType::Move);
        CHECK(m.tick == 0);
        CHECK(m.squad == i);
        CHECK(m.player == scenario.forces[i].player);
        CHECK(m.target == Vec2{Scalar(512), Scalar(520)});
        CHECK(m.formation == Formation::Auto);
    }
    // Every squad of both sides accepts its order on tick 0 (an order naming the wrong player would be
    // ignored and leave that squad standing).
    w.step();
    REQUIRE(w.squads().size() == n);
    for (const auto& s : w.squads())
        CHECK(s.moving);

    // The reference run: 4,800 ticks (4 min) gives contact, fire and suppression. CoverHit is reported, not
    // required: the sides halt in the open after breaking and rallying, and nothing makes soldiers seek walls
    // yet, so no target is ever within cover_reach_cells of heavy cover (lead ruling on #131; CoverHit itself
    // is tested in test_cover.cpp).
    const AdvanceRun a = runAdvance(data, *map.map, scenario, village, 4800);
    MESSAGE("shots " << a.shots << " hits " << a.hits << " cover hits " << a.coverHits
                     << " suppression changes " << a.stateChanges);
    CHECK(a.shots > 0);
    CHECK(a.hits > 0);
    CHECK(a.stateChanges > 0);
    const AdvanceRun b = runAdvance(data, *map.map, scenario, village, 4800);
    CHECK(a.hash == b.hash);
    CHECK(a.shots == b.shots);
}

TEST_CASE("parseMapPointArg: two whole metres inside the map, nothing else") {
    CHECK(parseMapPointArg("512,520", 1024) == MapPoint{512, 520});
    CHECK(parseMapPointArg("0,0", 1024) == MapPoint{0, 0});
    CHECK(parseMapPointArg("1023,1023", 1024) == MapPoint{1023, 1023});
    for (const char* bad : {"1024,0", "0,1024", "-1,5", "5,-1", "+5,5", " 5,5", "5, 5", "5,5 ", "5", "5,",
                            ",5", "5,5,5", "5.5,5", "a,b", "", "99999999999999999999,1"}) {
        CAPTURE(bad);
        CHECK_FALSE(parseMapPointArg(bad, 1024).has_value());
    }
}
