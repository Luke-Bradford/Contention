// Map props (#274; docs/design/props.md): data/props.json, the map loader's two new entry shapes, and the
// design's acceptance tests T-PROP-1 .. T-PROP-6 (the T-COV-2 rates of T-PROP-4 are in test_cover.cpp).

#include <doctest/doctest.h>

#include <algorithm>
#include <array>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "simcore/building.h"
#include "simcore/data.h"
#include "simcore/los.h"
#include "simcore/map.h"

using namespace simcore;

namespace {

// The real balance tables (with props.json).
const DataTables& realData() {
    static const DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    return r.tables;
}

const CombatRules& rules() {
    REQUIRE(realData().combat);
    return *realData().combat;
}

std::string readData(const std::string& name) {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/" + name, std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

// A 128 m (64-cell) map with the given terrain and features JSON arrays.
std::string smallMap(const std::string& terrain, const std::string& features) {
    return R"({"version": 1, "id": "t", "name": "T", "doc": "", "size_m": 128, "default_terrain": "open", "terrain": )" +
           terrain + R"(, "relief": [], "features": )" + features + "}";
}

bool hasError(const std::vector<std::string>& errors, const std::string& needle) {
    for (const auto& e : errors)
        if (e.find(needle) != std::string::npos) return true;
    return false;
}

GameplayGrid openGrid(std::uint32_t w, std::uint32_t h) {
    auto g = GameplayGrid::create(w, h);
    REQUIRE(g);
    return *g;
}

constexpr std::array kProps = {Feature::Vehicle, Feature::Shed, Feature::Pile, Feature::Bales,
                               Feature::Fence};

} // namespace

TEST_CASE("props.json: the five prop rows fill the feature tables and the data hash") {
    const DataTables& d = realData();
    CHECK(d.terrain.propMaxCells == 8);
    const auto at = [](Feature f) { return static_cast<std::size_t>(f); };
    const FeatureSight& car = rules().featureSight(Feature::Vehicle);
    CHECK(car.cover == CoverClass::Heavy);
    CHECK(car.concealment == doctest::Approx(0.3));
    CHECK(car.opacity == doctest::Approx(0.5));
    CHECK(car.peek);
    CHECK(rules().featureSight(Feature::Shed).cover == CoverClass::Light);
    CHECK_FALSE(rules().featureSight(Feature::Shed).peek);
    CHECK(rules().featureSight(Feature::Fence).cover == CoverClass::None);
    CHECK(rules().featureSight(Feature::Fence).opacity == 0.0f);
    CHECK(d.terrain.featureMultiplier[at(Feature::Pile)][static_cast<std::size_t>(Mobility::Foot)] == 2.5f);
    CHECK(d.terrain.featureMultiplier[at(Feature::Shed)][static_cast<std::size_t>(Mobility::Tracked)] ==
          3.0f);
    CHECK(d.featureHeightM[at(Feature::Bales)] == 2.4f);
    CHECK(d.featureHeightM[at(Feature::Fence)] == 1.2f);
    // The old features keep their rows.
    CHECK(rules().featureSight(Feature::Wall).cover == CoverClass::Heavy);

    // Every number the sim reads is in the content hash; the drawn height is not.
    DataTables changed = d;
    changed.terrain.featureMultiplier[at(Feature::Fence)][0] = 3.0f;
    CHECK(changed.contentHash() != d.contentHash());
    changed = d;
    changed.combat->features[at(Feature::Bales)].concealment = 0.7f;
    CHECK(changed.contentHash() != d.contentHash());
    changed = d;
    changed.terrain.propMaxCells = 9;
    CHECK(changed.contentHash() != d.contentHash());
    changed = d;
    changed.featureHeightM[at(Feature::Shed)] = 3.0f;
    CHECK(changed.contentHash() == d.contentHash());

    // Without combat rules loaded first, props.json fails (its sight rows would otherwise be dropped, or
    // wiped by a later parseCombatRulesJson) and sets nothing.
    DataLoadResult alone;
    parsePropsJson(readData("props.json"), "props.json", alone);
    CHECK(hasError(alone.errors, "load combat_rules.json first"));
    CHECK(alone.tables.terrain.propMaxCells == 0);
    CHECK(alone.tables.terrain.featureMultiplier[at(Feature::Pile)][0] == 1.0f);
}

TEST_CASE("T-PROP-1: rasterising and precedence, whatever the file order") {
    const std::string terrain =
        R"([{"id": "trk", "class": "track", "line": [[0, 21], [127, 21]], "half_width_cells": 0}])";
    const std::string fence =
        R"({"id": "f", "type": "fence", "asset": "fence_garden", "line": [[21, 0], [21, 127]]})";
    const std::string wall = R"({"id": "w", "type": "wall", "line": [[21, 41], [21, 61]]})";
    const std::string building =
        R"({"id": "b", "type": "building", "polygon": [[18, 30], [24, 30], [24, 34], [18, 34]], "height_m": 7, "kind": "house"})";
    const std::string vehicle =
        R"({"id": "v", "type": "vehicle", "asset": "car_parked", "polygon": [[20, 40], [24, 40], [24, 44], [20, 44]]})";
    const std::string shed =
        R"({"id": "s", "type": "shed", "asset": "garden_shed", "polygon": [[16, 30], [20, 30], [20, 32], [16, 32]]})";
    const std::vector<std::string> orders[] = {
        {fence, wall, building, vehicle, shed},
        {shed, vehicle, building, wall, fence},
        {wall, shed, fence, vehicle, building},
    };
    for (const auto& order : orders) {
        std::string features = "[";
        for (const std::string& e : order)
            features += (features.size() > 1 ? "," : "") + e;
        features += "]";
        CAPTURE(features);
        const auto r = parseMapJson(smallMap(terrain, features), "t.json", realData().terrain);
        for (const auto& e : r.errors)
            MESSAGE(e);
        REQUIRE(r.ok());
        const GameplayGrid& g = r.map->grid;
        CHECK(g.featureAt(10, 10) == Feature::None); // track gap in the fence
        for (std::uint32_t y = 0; y < 64; ++y) {
            CAPTURE(y);
            if (y == 10) continue;
            if (y >= 15 && y <= 16)
                CHECK(g.featureAt(10, y) == Feature::Building);
            else if (y >= 20 && y <= 21)
                CHECK(g.featureAt(10, y) == Feature::Vehicle); // vehicle > wall
            else if (y >= 22 && y <= 30)
                CHECK(g.featureAt(10, y) == Feature::Wall); // wall > fence
            else
                CHECK(g.featureAt(10, y) == Feature::Fence);
        }
        for (std::uint32_t y = 15; y <= 16; ++y)
            for (std::uint32_t x = 9; x <= 11; ++x)
                CHECK(g.featureAt(x, y) == Feature::Building);
        CHECK(g.featureAt(11, 20) == Feature::Vehicle);
        CHECK(g.featureAt(11, 21) == Feature::Vehicle);
        CHECK(g.featureAt(8, 15) == Feature::Shed);     // building > shed at (9, 15)
        CHECK(g.featureAt(9, 15) == Feature::Building); // ...
        CHECK(g.featureAt(8, 16) == Feature::None);

        // The props keep their entries for drawing, with the cells they won.
        REQUIRE(r.map->props.size() == 3);
        for (const MapProp& p : r.map->props) {
            CAPTURE(p.id);
            if (p.id == "v") {
                CHECK(p.type == Feature::Vehicle);
                CHECK(p.asset == "car_parked");
                CHECK(p.cells == std::vector<CellXY>{{10, 20}, {11, 20}, {10, 21}, {11, 21}});
            } else if (p.id == "s") {
                CHECK(p.type == Feature::Shed);
                CHECK(p.asset == "garden_shed");
                CHECK(p.cells == std::vector<CellXY>{{8, 15}}); // (9, 15) went to the building
            } else {
                CHECK(p.id == "f");
                CHECK(p.type == Feature::Fence);
                // 64 walked cells minus the track gap (y 10), the building (15, 16), the vehicle (20, 21) and
                // the wall (22..30), in walk order.
                CHECK(p.cells.size() == 64 - 1 - 2 - 2 - 9);
                CHECK(p.cells.front() == CellXY{10, 0});
                CHECK(p.cells.back() == CellXY{10, 63});
                CHECK(std::is_sorted(p.cells.begin(), p.cells.end(),
                                     [](CellXY a, CellXY b) { return a.y < b.y; }));
            }
        }
        REQUIRE(r.map->buildings.size() == 1); // props are not buildings
    }
}

TEST_CASE("T-PROP-2: movement costs of props.md section 3") {
    auto g = openGrid(32, 32);
    // Row 5, away from the map edge: no cell here is tight for tracks (vehicles.md 9.3, #161; every cell of
    // the row is passable for them), so the costs are the plain terrain x prop products.
    g.setTerrain(5, 5, TerrainClass::Open);
    g.setFeature(5, 5, Feature::Vehicle);
    g.setTerrain(6, 5, TerrainClass::Field);
    g.setFeature(6, 5, Feature::Bales);
    g.setTerrain(7, 5, TerrainClass::Urban);
    g.setFeature(7, 5, Feature::Fence);
    g.setTerrain(8, 5, TerrainClass::Open);
    g.setFeature(8, 5, Feature::Shed);
    g.rebuildCosts(realData().terrain);
    CHECK(g.costAt(5, 5, Mobility::Foot) == 38);
    CHECK(g.costAt(5, 5, Mobility::Wheeled) == kImpassable);
    CHECK(g.costAt(5, 5, Mobility::Tracked) == 45);
    CHECK(g.costAt(6, 5, Mobility::Foot) == 67);
    CHECK(g.costAt(7, 5, Mobility::Foot) == 38);
    CHECK(g.costAt(7, 5, Mobility::Wheeled) == kImpassable);
    CHECK(g.costAt(7, 5, Mobility::Tracked) == 24);
    CHECK(g.costAt(8, 5, Mobility::Foot) == kImpassable);
    CHECK(g.costAt(8, 5, Mobility::Wheeled) == kImpassable);
    CHECK(g.costAt(8, 5, Mobility::Tracked) == 67);
}

TEST_CASE("T-PROP-3: line of sight through props, symmetric, and nothing when elevated") {
    const CellXY o{10, 50}, t{110, 50};
    struct Case {
        std::vector<std::pair<std::uint32_t, Feature>> cells; // x on row 50
        float opacity;
    };
    const Case cases[] = {
        {{{60, Feature::Vehicle}}, 0.5f},
        {{{60, Feature::Vehicle}, {61, Feature::Vehicle}}, 1.0f},
        {{{60, Feature::Pile}, {61, Feature::Vehicle}}, 1.0f},
        {{{108, Feature::Vehicle}}, 0.0f}, // peek: 2 cells from T
        {{{60, Feature::Shed}}, 1.0f},
        {{{109, Feature::Shed}}, 1.0f}, // no peek
        {{{60, Feature::Bales}}, 1.0f},
        {{{109, Feature::Bales}}, 0.0f}, // peek
        {{{60, Feature::Fence}}, 0.0f},
    };
    for (const Case& c : cases) {
        auto g = openGrid(128, 128);
        for (const auto& [x, f] : c.cells)
            g.setFeature(x, 50, f);
        CAPTURE(c.cells.size());
        CAPTURE(c.cells.front().first);
        CAPTURE(static_cast<int>(c.cells.front().second));
        const Scalar there = losOpacity(&g, rules(), o, t), back = losOpacity(&g, rules(), t, o);
        CHECK(there == doctest::Approx(c.opacity).epsilon(1e-4));
        CHECK(there == back);
        CHECK((there < 1) == (c.opacity < 1)); // clear vs blocked
        // buildings.md 7.2 / props.md 2.1 item 5: an elevated ray sees over every prop.
        CHECK(losOpacity(&g, rules(), o, t, {}, true) == 0.0f);
        CHECK(losOpacity(&g, rules(), t, o, {}, true) == 0.0f);
    }
    for (const Feature f : kProps)
        CHECK(isLowFeature(f));
}

TEST_CASE("T-PROP-4: cover class and concealment behind each prop") {
    const CellXY target{50, 50}, front{100, 50}, behind{0, 50};
    struct Expect {
        Feature f;
        CoverClass cover;
        float concealment;
    };
    const Expect expect[] = {{Feature::Vehicle, CoverClass::Heavy, 0.3f},
                             {Feature::Pile, CoverClass::Heavy, 0.4f},
                             {Feature::Bales, CoverClass::Light, 0.6f},
                             {Feature::Shed, CoverClass::Light, 0.5f},
                             {Feature::Fence, CoverClass::None, 0.1f}};
    for (const Expect& e : expect) {
        CAPTURE(static_cast<int>(e.f));
        auto g = openGrid(128, 128);
        g.setFeature(51, 50, e.f);
        const CoverResult r = coverAgainst(&g, rules(), target, front, true);
        CHECK(r.cover == e.cover);
        CHECK(r.concealment == doctest::Approx(e.concealment));
        const CoverResult away = coverAgainst(&g, rules(), target, behind, true);
        CHECK(away.cover == CoverClass::None);
        CHECK(away.concealment == 0.0f);
    }
    // A class that does not use cover (mbt) behind the car: no cover, but the concealment still counts.
    auto g = openGrid(128, 128);
    g.setFeature(51, 50, Feature::Vehicle);
    const CoverResult tank = coverAgainst(&g, rules(), target, front, false);
    CHECK(tank.cover == CoverClass::None);
    CHECK(tank.concealment == doctest::Approx(0.3));
}

TEST_CASE("T-PROP-5: loader failures name the entry") {
    const TerrainRules& tr = realData().terrain;
    const auto bad = [&](const std::string& terrain, const std::string& features, const std::string& needle) {
        CAPTURE(features);
        const auto r = parseMapJson(smallMap(terrain, features), "t.json", tr);
        CHECK_FALSE(r.ok());
        CHECK_FALSE(r.map.has_value());
        CHECK(hasError(r.errors, needle));
    };
    const std::string road =
        R"([{"id": "r", "class": "road", "line": [[1, 21], [127, 21]], "half_width_cells": 0}])";
    bad(road,
        R"([{"id": "car", "type": "vehicle", "asset": "a", "polygon": [[16, 18], [20, 18], [20, 22], [16, 22]]}])",
        "vehicle 'car' covers cell (8, 10), which is road, track or water");
    bad("[]", R"([{"id": "tiny", "type": "pile", "asset": "a", "polygon": [[2, 2], [3, 2], [3, 3]]}])",
        "pile 'tiny' covers no cell centre");
    bad("[]", R"([{"id": "big", "type": "pile", "asset": "a", "polygon": [[0, 0], [6, 0], [6, 6], [0, 6]]}])",
        "pile 'big' covers 9 cells, more than props.json max_cells (8)");
    bad("[]", R"([{"id": "wreck", "type": "hulk", "line": [[0, 0], [9, 0]]}])", "not 'hulk'");
    bad("[]", R"([{"id": "fp", "type": "fence", "asset": "a", "polygon": [[0, 0], [9, 0], [0, 9]]}])",
        "fence 'fp' needs a 'line', not a 'polygon'");
    bad("[]", R"([{"id": "vl", "type": "vehicle", "asset": "a", "line": [[0, 0], [9, 0]]}])",
        "vehicle 'vl' needs a 'polygon', not a 'line'");
    bad("[]", R"([{"id": "na", "type": "bales", "polygon": [[0, 0], [4, 0], [4, 4], [0, 4]]}])",
        "missing 'asset'");
    // Exactly 8 cells is allowed.
    const auto eight = parseMapJson(
        smallMap(
            "[]",
            R"([{"id": "ok", "type": "pile", "asset": "a", "polygon": [[0, 0], [8, 0], [8, 4], [0, 4]]}])"),
        "t.json", tr);
    CHECK(eight.ok());
    // Without props.json (max_cells 0) no polygon prop fits.
    TerrainRules noProps = tr;
    noProps.propMaxCells = 0;
    const auto none = parseMapJson(
        smallMap(
            "[]",
            R"([{"id": "p", "type": "pile", "asset": "a", "polygon": [[0, 0], [2, 0], [2, 2], [0, 2]]}])"),
        "t.json", noProps);
    CHECK(hasError(none.errors, "more than props.json max_cells (0)"));

    // props.json itself: exactly the five types and the four top-level keys.
    const std::string good = readData("props.json");
    const auto propsErrors = [](const std::string& text) {
        DataLoadResult out;
        parseCombatRulesJson(readData("combat_rules.json"), "combat_rules.json", out);
        REQUIRE(out.ok());
        parsePropsJson(text, "props.json", out);
        CHECK(out.tables.terrain.propMaxCells == 0); // nothing set on error
        CHECK(out.tables.combat->features[static_cast<std::size_t>(Feature::Vehicle)].opacity == 0.0f);
        return out.errors;
    };
    {
        std::string noFence = good;
        const auto key = noFence.find("\"fence\": {");
        REQUIRE(key != std::string::npos);
        const auto at = noFence.rfind(',', key); // the comma before the fence row
        const auto end = noFence.find('}', noFence.find("height_m", key));
        noFence.erase(at, end + 1 - at);
        CHECK(hasError(propsErrors(noFence), "props: missing 'fence'"));
    }
    {
        std::string extraProp = good;
        const auto at = extraProp.find("\"props\": {");
        REQUIRE(at != std::string::npos);
        extraProp.insert(at + 10, R"("hulk": {},)");
        CHECK(hasError(propsErrors(extraProp), "props: unknown entry 'hulk'"));
    }
    {
        std::string extraTop = good;
        extraTop.insert(1, R"("colour": 1,)");
        CHECK(hasError(propsErrors(extraTop), "unknown key 'colour'"));
    }
    {
        std::string extraField = good;
        const auto at = extraField.find("\"cover\": \"heavy\"");
        REQUIRE(at != std::string::npos);
        extraField.insert(at, R"("armour": 3, )");
        CHECK(hasError(propsErrors(extraField), "props.vehicle: unknown key 'armour'"));
    }
    {
        std::string wrongShape = good;
        const auto at = wrongShape.find("\"shape\": \"line\"");
        REQUIRE(at != std::string::npos);
        wrongShape.replace(at, 15, "\"shape\": \"polygon\"");
        CHECK(hasError(propsErrors(wrongShape), "props.fence.shape: must be \"line\""));
    }
    {
        std::string noMax = good;
        const auto at = noMax.find("\"max_cells\": 8,");
        REQUIRE(at != std::string::npos);
        noMax.erase(at, 15);
        CHECK(hasError(propsErrors(noMax), "missing 'max_cells'"));
    }
}

TEST_CASE("T-PROP-6: map 01 props oracle") {
    const auto r = loadMapFile(std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/map.json",
                               realData().terrain);
    for (const auto& e : r.errors)
        MESSAGE(e);
    REQUIRE(r.ok());
    const GameplayGrid& g = r.map->grid;
    std::array<std::size_t, kTerrainClassCount> terrain{};
    std::array<std::size_t, kFeatureCount> features{};
    for (std::uint32_t y = 0; y < g.height(); ++y)
        for (std::uint32_t x = 0; x < g.width(); ++x) {
            ++terrain[static_cast<std::size_t>(g.terrainAt(x, y))];
            ++features[static_cast<std::size_t>(g.featureAt(x, y))];
        }
    const auto f = [&](Feature c) { return features[static_cast<std::size_t>(c)]; };
    const auto t = [&](TerrainClass c) { return terrain[static_cast<std::size_t>(c)]; };
    CHECK(f(Feature::Vehicle) == 27);
    CHECK(f(Feature::Pile) == 14);
    CHECK(f(Feature::Shed) == 24);
    CHECK(f(Feature::Fence) == 213);
    CHECK(f(Feature::Bales) == 14);
    // As T-MAP-6 (the #811 cover data moved them).
    CHECK(f(Feature::Building) == 609);
    CHECK(f(Feature::Hedge) == 1945);
    CHECK(f(Feature::Wall) == 443);
    CHECK(f(Feature::Hulk) == 0);
    CHECK(t(TerrainClass::Open) == 183241);
    CHECK(t(TerrainClass::Field) == 36977);
    CHECK(t(TerrainClass::Forest) == 31628);
    CHECK(t(TerrainClass::Urban) == 5874);
    CHECK(t(TerrainClass::Marsh) == 2210);
    CHECK(t(TerrainClass::Road) == 1573);
    CHECK(t(TerrainClass::Track) == 561);
    CHECK(t(TerrainClass::Water) == 80);

    struct Probe {
        std::uint32_t x, y;
        TerrainClass terrain; // checked only where props.md names it
        bool checkTerrain;
        Feature feature;
    };
    const Probe probes[] = {
        {108, 193, TerrainClass::Open, false, Feature::Vehicle},
        {114, 193, TerrainClass::Open, false, Feature::Vehicle},
        {99, 177, TerrainClass::Open, false, Feature::Pile},
        {253, 228, TerrainClass::Open, false, Feature::Shed},
        {260, 229, TerrainClass::Open, false, Feature::Vehicle},
        {222, 240, TerrainClass::Open, false, Feature::Hedge},
        {236, 242, TerrainClass::Open, false, Feature::Hedge},   // both on hedge_plot_w1_w2
        {226, 240, TerrainClass::Open, false, Feature::None},    // a hedge before #696
        {244, 237, TerrainClass::Open, false, Feature::Shed},    // garage_w1
        {232, 236, TerrainClass::Open, false, Feature::Shed},    // privy_w1
        {276, 248, TerrainClass::Open, false, Feature::Vehicle}, // trailer_e2
        {253, 282, TerrainClass::Open, false, Feature::Wall},    // wall_plot_w3_front
        {181, 120, TerrainClass::Open, false, Feature::Bales},
        {182, 120, TerrainClass::Field, true, Feature::None},
    };
    for (const Probe& p : probes) {
        CAPTURE(p.x);
        CAPTURE(p.y);
        CHECK(g.featureAt(p.x, p.y) == p.feature);
        if (p.checkTerrain) CHECK(g.terrainAt(p.x, p.y) == p.terrain);
    }

    // The 53 entries, in file order, each drawing its own cells (292 in all, none lost to precedence).
    REQUIRE(r.map->props.size() == 53);
    CHECK(r.map->props.front().id == "farm_tractor");
    CHECK(r.map->props.front().asset == "tractor");
    CHECK(r.map->props.back().id == "bales_n_2");
    std::size_t drawn = 0;
    for (const MapProp& p : r.map->props) {
        CAPTURE(p.id);
        CHECK_FALSE(p.cells.empty());
        CHECK_FALSE(p.asset.empty());
        for (const CellXY c : p.cells)
            CHECK(g.featureAt(std::uint32_t(c.x), std::uint32_t(c.y)) == p.type);
        drawn += p.cells.size();
    }
    CHECK(drawn == 292); // vehicle 27 + pile 14 + shed 24 + fence 213 + bales 14, as the oracle above

    // No building loses a door cell: the same map with the prop cells cleared has the same doors.
    GameplayGrid bare = g;
    for (const MapProp& p : r.map->props)
        for (const CellXY c : p.cells)
            bare.setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::None);
    bare.rebuildCosts(realData().terrain);
    const GarrisonRules* garrison = &rules().garrison;
    const BuildingTable with = BuildingTable::build(r.map->buildings, g, garrison);
    const BuildingTable without = BuildingTable::build(r.map->buildings, bare, garrison);
    REQUIRE(with.count() == without.count());
    for (std::uint32_t b = 0; b < with.count(); ++b) {
        CAPTURE(r.map->buildings[b].id);
        CHECK_FALSE(with[b].doors.empty());
        CHECK(with[b].doors == without[b].doors);
    }
}
