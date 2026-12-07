// Line of sight, cover cells and concealment on the gameplay grid (#83; docs/design/combat.md 1 and 3.1).
// T-LOS-* are the design's acceptance tests; the numbers come from the repository's combat_rules.json.

#include <doctest/doctest.h>

#include <algorithm>
#include <fstream>
#include <sstream>
#include <vector>

#include "simcore/los.h"

using namespace simcore;

namespace {

const CombatRules& rules() {
    static const CombatRules c = [] {
        std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
        std::ostringstream ss;
        ss << in.rdbuf();
        DataLoadResult r;
        parseCombatRulesJson(ss.str(), "combat_rules.json", r);
        REQUIRE(r.ok());
        return *r.tables.combat;
    }();
    return c;
}

GameplayGrid openGrid(std::uint32_t w, std::uint32_t h) {
    auto g = GameplayGrid::create(w, h);
    REQUIRE(g);
    return *g;
}

void column(GameplayGrid& g, std::uint32_t x, Feature f) {
    for (std::uint32_t y = 0; y < g.height(); ++y)
        g.setFeature(x, y, f);
}

std::vector<CellXY> walk(CellXY a, CellXY b) {
    std::vector<CellXY> cells;
    walkRay(a, b, [&](CellXY c) {
        cells.push_back(c);
        return true;
    });
    return cells;
}

Scalar los(const GameplayGrid& g, CellXY a, CellXY b) {
    return losOpacity(&g, rules(), a, b);
}

} // namespace

TEST_CASE("los: T-LOS-1 forest depth adds opacity per metre") {
    auto g = openGrid(128, 128);
    for (std::uint32_t x = 60; x <= 79; ++x)
        for (std::uint32_t y = 0; y < 128; ++y)
            g.setTerrain(x, y, TerrainClass::Forest);
    const CellXY o{10, 50}, t{110, 50};
    CHECK(los(g, o, t) == doctest::Approx(0.8).epsilon(1e-4));
    CHECK(los(g, o, t) < 1);
    CHECK(los(g, o, t) == los(g, t, o)); // same bits both ways

    for (std::uint32_t x = 80; x <= 89; ++x)
        for (std::uint32_t y = 0; y < 128; ++y)
            g.setTerrain(x, y, TerrainClass::Forest);
    CHECK(los(g, o, t) == doctest::Approx(1.2).epsilon(1e-4));
    CHECK(los(g, o, t) >= 1);
    CHECK(los(g, o, t) == los(g, t, o));
}

TEST_CASE("los: T-LOS-2 a hedge blocks unless one end is right behind it; buildings always block") {
    auto g = openGrid(256, 128);
    column(g, 100, Feature::Hedge);
    CHECK(los(g, {10, 50}, {101, 50}) < 1);  // (a) hedge 1 cell from T
    CHECK(los(g, {10, 50}, {110, 50}) >= 1); // (b) 10 from T, 90 from O
    CHECK(los(g, {99, 50}, {190, 50}) < 1);  // (c) 1 cell from O
    CHECK(los(g, {98, 50}, {190, 50}) < 1);  // exactly peek_cells (2) away still peeks
    CHECK(los(g, {97, 50}, {190, 50}) >= 1); // 3 away does not

    column(g, 100, Feature::Building);
    CHECK(los(g, {10, 50}, {101, 50}) >= 1);
    CHECK(los(g, {10, 50}, {110, 50}) >= 1);
    CHECK(los(g, {99, 50}, {190, 50}) >= 1);
}

TEST_CASE("los: T-LOS-3 the walk visits both side cells at corners, so diagonals do not leak") {
    const std::vector<CellXY> expected{{1, 0}, {0, 1}, {1, 1}, {2, 1}, {1, 2}, {2, 2}};
    CHECK(walk({0, 0}, {2, 2}) == expected);
    CHECK(walkRay(CellXY{0, 0}, CellXY{2, 2}, [](CellXY) { return true; }) == 6u);

    auto g = openGrid(128, 128);
    for (std::uint32_t k = 0; k <= 100; ++k)
        g.setFeature(k, 100 - k, Feature::Hedge);
    CHECK(los(g, {40, 40}, {70, 70}) >= 1);
}

TEST_CASE("los: the walk covers every direction and ends at B") {
    for (const CellXY b : {CellXY{7, 3}, CellXY{-7, 3}, CellXY{7, -3}, CellXY{-7, -3}, CellXY{0, 5},
                           CellXY{-5, 0}, CellXY{3, 3}, CellXY{-4, 4}}) {
        const auto cells = walk({0, 0}, b);
        REQUIRE_FALSE(cells.empty());
        CHECK(cells.back() == b);
        CellXY prev{0, 0};
        for (const CellXY c : cells) { // each visit is a 4-neighbour of the last cell, or a corner step
            CHECK(chebyshev(c, prev) <= 1);
            prev = c;
        }
        // Same cells from the other end.
        auto back = walk(b, {0, 0});
        back.pop_back();              // drops (0, 0) ...
        back.insert(back.begin(), b); // ... and adds b, so both lists hold the cells after (0, 0) plus b
        std::vector<CellXY> fwd{cells};
        auto key = [](CellXY c) { return std::pair{c.x, c.y}; };
        std::sort(fwd.begin(), fwd.end(), [&](CellXY l, CellXY r) { return key(l) < key(r); });
        std::sort(back.begin(), back.end(), [&](CellXY l, CellXY r) { return key(l) < key(r); });
        CHECK(fwd == back);
    }
    CHECK(walk({4, 4}, {4, 4}).empty());
}

TEST_CASE("los: walls do not block sight, ends are not intermediate, no grid is open ground") {
    auto g = openGrid(64, 64);
    column(g, 20, Feature::Wall);
    CHECK(los(g, {0, 10}, {40, 10}) == 0);
    column(g, 20, Feature::Building);
    CHECK(los(g, {20, 10}, {40, 10}) == 0); // standing in the building cell: A is never intermediate
    CHECK(los(g, {0, 10}, {20, 10}) == 0);
    CHECK(los(g, {5, 5}, {5, 5}) == 0);
    // Rays may leave the map: cells outside count as open ground.
    CHECK(los(g, {-10, 10}, {10, 10}) == 0);
    CHECK(los(g, {-10, 10}, {30, 10}) >= 1);
    CHECK(losOpacity(nullptr, rules(), {0, 0}, {500, 300}) == 0);
}

TEST_CASE("los: cellOf floors world metres into 2 m cells") {
    CHECK(cellOf({0, 0}) == CellXY{0, 0});
    CHECK(cellOf({1.99f, 2.0f}) == CellXY{0, 1});
    CHECK(cellOf({-0.5f, 3.5f}) == CellXY{-1, 1});
}

TEST_CASE("cover: T-COV-1 cover is directional and close to the target") {
    auto g = openGrid(128, 128);
    g.setFeature(51, 50, Feature::Wall);
    const CellXY t{50, 50};
    CHECK(coverAgainst(&g, rules(), t, {100, 50}, true).cover == CoverClass::Heavy);
    CHECK(coverAgainst(&g, rules(), t, {0, 50}, true).cover == CoverClass::None);
    g.setFeature(51, 50, Feature::None);
    g.setFeature(55, 50, Feature::Wall);
    CHECK(coverAgainst(&g, rules(), t, {100, 50}, true).cover == CoverClass::None);
    g.setFeature(55, 50, Feature::None);
    g.setTerrain(50, 50, TerrainClass::Forest);
    CHECK(coverAgainst(&g, rules(), t, {100, 50}, true).cover == CoverClass::Light);
    CHECK(coverAgainst(&g, rules(), t, {0, 50}, true).cover == CoverClass::Light);
    CHECK(coverAgainst(&g, rules(), t, {100, 50}, false).cover == CoverClass::None); // e.g. an MBT
}

TEST_CASE("cover: concealment is the best of the target's cell and nearby features on the threat side") {
    auto g = openGrid(128, 128);
    column(g, 50, Feature::Hedge);
    // combat.md 2.4: T right behind a hedge, observer to the west.
    CHECK(coverAgainst(&g, rules(), {51, 50}, {0, 50}, true).concealment == doctest::Approx(0.6));
    CHECK(coverAgainst(&g, rules(), {51, 50}, {0, 50}, true).cover == CoverClass::Light);
    CHECK(coverAgainst(&g, rules(), {51, 50}, {0, 50}, false).concealment == doctest::Approx(0.6));
    CHECK(coverAgainst(&g, rules(), {51, 50}, {120, 50}, true).concealment == 0); // hedge behind him
    CHECK(coverAgainst(&g, rules(), {53, 50}, {0, 50}, true).concealment == 0);   // 3 cells: not using it
    CHECK(coverAgainst(&g, rules(), {50, 50}, {0, 50}, true).concealment == doctest::Approx(0.6)); // in it
    g.setTerrain(80, 80, TerrainClass::Forest);
    CHECK(coverAgainst(&g, rules(), {80, 80}, {0, 0}, true).concealment == doctest::Approx(0.5));
    CHECK(coverAgainst(nullptr, rules(), {80, 80}, {0, 0}, true).concealment == 0);
}
