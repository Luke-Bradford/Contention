#include <doctest/doctest.h>

#include "simcore/grid.h"
#include "simcore/rng.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <utility>
#include <vector>

using namespace simcore;

namespace {

// Test rules only; real values come from data.
TerrainRules testRules() {
    TerrainRules r;
    for (auto& row : r.multiplier)
        row = {1, 1, 1};
    r.multiplier[std::size_t(TerrainClass::Road)] = {Scalar(0.8), Scalar(0.5), Scalar(0.7)};
    r.multiplier[std::size_t(TerrainClass::Forest)] = {Scalar(1.5), 0, Scalar(3)}; // wheeled can't enter
    r.multiplier[std::size_t(TerrainClass::Water)] = {0, 0, 0};
    r.maxGradePct = {Scalar(100), Scalar(25), Scalar(60)};
    return r;
}

GameplayGrid flat(std::uint32_t w = 64, std::uint32_t h = 64) {
    auto g = GameplayGrid::create(w, h);
    REQUIRE(g.has_value());
    return *g;
}

} // namespace

TEST_CASE("grid: dimensions must be positive multiples of the chunk size") {
    CHECK(GameplayGrid::create(32, 64).has_value());
    CHECK_FALSE(GameplayGrid::create(0, 32).has_value());
    CHECK_FALSE(GameplayGrid::create(33, 32).has_value());
    CHECK_FALSE(GameplayGrid::create(32, 65536 + 32).has_value());
    const auto g = flat(96, 64);
    CHECK(g.chunksX() == 3);
    CHECK(g.chunksY() == 2);
}

TEST_CASE("grid: every cell is independently addressable across chunk borders") {
    auto g = flat(64, 64);
    for (std::uint32_t y = 0; y < 64; ++y)
        for (std::uint32_t x = 0; x < 64; ++x)
            g.setHeight(x, y, Scalar(y * 64 + x));
    bool allMatch = true;
    for (std::uint32_t y = 0; y < 64; ++y)
        for (std::uint32_t x = 0; x < 64; ++x)
            allMatch = allMatch && g.heightAt(x, y) == Scalar(y * 64 + x);
    CHECK(allMatch);
}

TEST_CASE("grid: cells start impassable until costs are built") {
    auto g = flat();
    CHECK_FALSE(g.passable(0, 0, Mobility::Foot));
    g.rebuildCosts(testRules());
    CHECK(g.costAt(0, 0, Mobility::Foot) == 16); // multiplier 1 -> 1 * kCostScale
}

TEST_CASE("grid: cost comes from terrain class per mobility") {
    auto g = flat();
    g.setTerrain(1, 1, TerrainClass::Road);
    g.setTerrain(2, 2, TerrainClass::Forest);
    g.setTerrain(3, 3, TerrainClass::Water);
    g.rebuildCosts(testRules());

    CHECK(g.costAt(1, 1, Mobility::Wheeled) == 8);  // 0.5 * 16
    CHECK(g.costAt(1, 1, Mobility::Foot) == 13);    // 0.8 * 16 = 12.8 -> 13
    CHECK(g.costAt(2, 2, Mobility::Tracked) == 48); // 3 * 16
    CHECK_FALSE(g.passable(2, 2, Mobility::Wheeled));
    CHECK(g.passable(2, 2, Mobility::Foot));
    for (auto m : {Mobility::Foot, Mobility::Wheeled, Mobility::Tracked})
        CHECK_FALSE(g.passable(3, 3, m));
}

TEST_CASE("grid: tiny and huge multipliers stay in range") {
    TerrainRules r = testRules();
    r.multiplier[std::size_t(TerrainClass::Open)] = {Scalar(0.001), Scalar(100), Scalar(15.9)};
    auto g = flat();
    g.rebuildCosts(r);
    CHECK(g.costAt(0, 0, Mobility::Foot) == 1);      // never rounds down to impassable
    CHECK(g.costAt(0, 0, Mobility::Wheeled) == 254); // capped at kMaxCostMultiplier 15.9 (maps.md 4)
    CHECK(g.costAt(0, 0, Mobility::Tracked) == 254);
}

TEST_CASE("grid: slope limits use percent grade between 4-neighbours") {
    auto g = flat();
    // Cells are 2 m apart. A 0.5 m rise is a 25% grade; 0.75 m is 37.5%.
    // (Heights chosen to be exact in binary floating point, so the boundary
    // case really is on the boundary.)
    g.setHeight(10, 10, Scalar(0.5));
    g.setHeight(20, 20, Scalar(0.75));
    g.rebuildCosts(testRules());

    // Wheeled limit 25%: exactly at the limit is allowed, above is not.
    CHECK(g.passable(10, 10, Mobility::Wheeled));
    CHECK(g.passable(11, 10, Mobility::Wheeled)); // the neighbour sees the same step
    CHECK_FALSE(g.passable(20, 20, Mobility::Wheeled));
    CHECK_FALSE(g.passable(20, 21, Mobility::Wheeled));
    CHECK(g.passable(20, 20, Mobility::Tracked)); // 60% limit
    CHECK(g.passable(21, 21, Mobility::Wheeled)); // diagonal is not a 4-neighbour
}

TEST_CASE("grid: world points map to cells") {
    const auto g = flat(32, 32);
    CHECK(g.cellAt({0, 0}) == std::array<std::uint32_t, 2>{0, 0});
    CHECK(g.cellAt({Scalar(3.9), Scalar(2.0)}) == std::array<std::uint32_t, 2>{1, 1});
    CHECK(g.cellAt({Scalar(63.99), 0}) == std::array<std::uint32_t, 2>{31, 0});
    CHECK_FALSE(g.cellAt({64, 0}).has_value());
    CHECK_FALSE(g.cellAt({Scalar(-0.1), 0}).has_value());
    CHECK_FALSE(g.cellAt({std::nanf(""), 0}).has_value());
    const Vec2 c = GameplayGrid::cellCentre(1, 2);
    CHECK(c.x == 3);
    CHECK(c.y == 5);
}

TEST_CASE("grid: binary format round-trips and is row-major little-endian") {
    auto g = flat(64, 32);
    g.setHeight(5, 7, Scalar(123.25));
    g.setHeight(63, 31, Scalar(-4.5));
    g.setTerrain(40, 3, TerrainClass::Marsh);
    const auto bytes = g.serialize();
    REQUIRE(bytes.size() == 20 + 64 * 32 * 5);
    CHECK(bytes[0] == 'C');
    CHECK(bytes[8] == 64); // width, low byte first
    CHECK(bytes[20 + 64 * 32 * 4 + 3 * 64 + 40] == std::uint8_t(TerrainClass::Marsh));

    std::string error;
    auto back = GameplayGrid::deserialize(bytes, error);
    REQUIRE_MESSAGE(back.has_value(), error);
    CHECK(back->heightAt(5, 7) == Scalar(123.25));
    CHECK(back->heightAt(63, 31) == Scalar(-4.5));
    CHECK(back->terrainAt(40, 3) == TerrainClass::Marsh);

    g.rebuildCosts(testRules());
    back->rebuildCosts(testRules());
    CHECK(back->contentHash() == g.contentHash());
}

TEST_CASE("grid: malformed files are rejected with a reason") {
    auto bytes = flat(32, 32).serialize();
    std::string error;

    auto bad = bytes;
    bad[0] = 'X';
    CHECK_FALSE(GameplayGrid::deserialize(bad, error));
    CHECK(error == "not a CGRD grid file");

    bad = bytes;
    bad[4] = 2;
    CHECK_FALSE(GameplayGrid::deserialize(bad, error));
    CHECK(error == "unsupported CGRD version 2");

    bad = bytes;
    bad[8] = 33; // width 33
    CHECK_FALSE(GameplayGrid::deserialize(bad, error));
    CHECK(error.find("invalid dimensions") == 0);

    bad = bytes;
    bad.pop_back();
    CHECK_FALSE(GameplayGrid::deserialize(bad, error));
    CHECK(error.find("size mismatch") == 0);

    bad = bytes;
    bad.back() = 200; // terrain class of the last cell
    CHECK_FALSE(GameplayGrid::deserialize(bad, error));
    CHECK(error == "unknown terrain class 200 at cell 31,31");

    bad = bytes;
    for (int i = 0; i < 4; ++i)
        bad[20 + i] = 0xFF; // NaN height at cell 0,0
    CHECK_FALSE(GameplayGrid::deserialize(bad, error));
    CHECK(error == "non-finite height at cell 0,0");

    CHECK_FALSE(GameplayGrid::deserialize({}, error));
}

TEST_CASE("grid: content hash changes with any sim-relevant value") {
    auto a = flat();
    a.rebuildCosts(testRules());
    auto b = a;
    CHECK(a.contentHash() == b.contentHash());
    b.setTerrain(9, 9, TerrainClass::Forest);
    CHECK(a.contentHash() != b.contentHash());
    b = a;
    b.setHeight(0, 0, Scalar(0.01));
    CHECK(a.contentHash() != b.contentHash());
    TerrainRules faster = testRules();
    faster.multiplier[std::size_t(TerrainClass::Open)][0] = Scalar(0.9);
    b = a;
    b.rebuildCosts(faster);
    CHECK(a.contentHash() != b.contentHash());
    TerrainRules tighter = testRules(); // #161: the tight-cell multiplier changes costs at the map edge
    tighter.tightCostMult[std::size_t(Mobility::Wheeled)] = 4;
    b = a;
    b.rebuildCosts(tighter);
    CHECK(a.contentHash() != b.contentHash());
}

// --- vehicles.md 9.3, rule V1 (#161): a passable cell next to an impassable one, or to the map edge, costs
// more for the mobilities that have a tight-cell multiplier. testRules(): open 16, forest blocks wheels only.

namespace {
TerrainRules tightRules(std::uint32_t wheeled, std::uint32_t tracked) {
    TerrainRules r = testRules();
    r.maxGradePct = {Scalar(100), Scalar(100), Scalar(100)};
    r.tightCostMult = {1, wheeled, tracked};
    return r;
}
} // namespace

TEST_CASE("grid V1: a cell with an impassable 8-neighbour is tight, per mobility; foot never is") {
    auto g = flat();
    g.setTerrain(10, 10, TerrainClass::Water);  // blocks everyone
    g.setTerrain(30, 30, TerrainClass::Forest); // blocks wheels only
    g.rebuildCosts(tightRules(3, 5));
    for (int dy = -2; dy <= 2; ++dy)
        for (int dx = -2; dx <= 2; ++dx) {
            CAPTURE(dx);
            CAPTURE(dy);
            const bool ring = std::max(std::abs(dx), std::abs(dy)) == 1; // all 8 neighbours, diagonals too
            const bool centre = dx == 0 && dy == 0;
            const std::uint32_t wx = std::uint32_t(10 + dx), wy = std::uint32_t(10 + dy);
            CHECK(g.costAt(wx, wy, Mobility::Foot) == (centre ? kImpassable : 16));
            CHECK(g.costAt(wx, wy, Mobility::Wheeled) == (centre ? kImpassable : ring ? 48 : 16));
            CHECK(g.costAt(wx, wy, Mobility::Tracked) == (centre ? kImpassable : ring ? 80 : 16));
            const std::uint32_t fx = std::uint32_t(30 + dx), fy = std::uint32_t(30 + dy);
            CHECK(g.costAt(fx, fy, Mobility::Foot) == (centre ? 24 : 16)); // forest 1.5 x 16
            CHECK(g.costAt(fx, fy, Mobility::Wheeled) == (centre ? kImpassable : ring ? 48 : 16));
            CHECK(g.costAt(fx, fy, Mobility::Tracked) == (centre ? 48 : 16)); // forest 3 x 16, not tight
        }
}

TEST_CASE("grid V1: the map edge makes a cell tight, a cell one in from it is not") {
    auto g = flat();
    g.rebuildCosts(tightRules(3, 5));
    for (const auto& [x, y] : {std::pair{0u, 0u}, {0u, 20u}, {63u, 20u}, {20u, 0u}, {20u, 63u}, {63u, 63u}}) {
        CAPTURE(x);
        CAPTURE(y);
        CHECK(g.costAt(x, y, Mobility::Foot) == 16);
        CHECK(g.costAt(x, y, Mobility::Wheeled) == 48);
        CHECK(g.costAt(x, y, Mobility::Tracked) == 80);
    }
    for (const auto& [x, y] : {std::pair{1u, 1u}, {1u, 20u}, {62u, 20u}, {20u, 1u}, {20u, 62u}, {62u, 62u}}) {
        CAPTURE(x);
        CAPTURE(y);
        CHECK(g.costAt(x, y, Mobility::Wheeled) == 16);
        CHECK(g.costAt(x, y, Mobility::Tracked) == 16);
    }
}

TEST_CASE("grid V1: the product is capped at kMaxPassableCost and never wraps to impassable") {
    TerrainRules r = tightRules(8, 16);
    r.multiplier[std::size_t(TerrainClass::Field)] = {1, 2, Scalar(15.9)}; // wheeled 32, tracked 254
    auto g = flat();
    g.setTerrain(0, 5, TerrainClass::Field);
    g.setTerrain(0, 6, TerrainClass::Open);
    g.rebuildCosts(r);
    CHECK(g.costAt(0, 6, Mobility::Wheeled) == 128); // 16 x 8: under the cap, the plain product
    CHECK(g.costAt(0, 5, Mobility::Wheeled) == 254); // 32 x 8 = 256: capped (it would wrap to 0 in 8 bits)
    CHECK(g.costAt(0, 5, Mobility::Tracked) == 254); // 254 x 16: capped
    CHECK(g.costAt(0, 6, Mobility::Tracked) == 254); // 16 x 16 = 256: capped
    // The largest multiplier a uint32 holds still leaves every tight cell passable at the cap.
    r.tightCostMult = {1, 0xFFFFFFFFu, 0xFFFFFFFFu};
    g.rebuildCosts(r);
    CHECK(g.costAt(0, 6, Mobility::Wheeled) == kMaxPassableCost);
    CHECK(g.costAt(0, 5, Mobility::Tracked) == kMaxPassableCost);
    CHECK(g.costAt(5, 5, Mobility::Wheeled) == 16); // not tight: untouched
}

TEST_CASE("grid V1: tightness reads the costs before the rule, so tight cells do not spread") {
    // A corridor of cells that are all tight: each stays cost x mult once, whatever the scan order, and
    // their being dearer makes no further cell tight.
    auto g = flat();
    for (std::uint32_t x = 0; x < 64; ++x) {
        g.setTerrain(x, 10, TerrainClass::Water);
        g.setTerrain(x, 13, TerrainClass::Water);
    }
    g.rebuildCosts(tightRules(4, 4));
    for (std::uint32_t x = 1; x < 63; ++x) {
        CAPTURE(x);
        CHECK(g.costAt(x, 11, Mobility::Wheeled) == 64);
        CHECK(g.costAt(x, 12, Mobility::Wheeled) == 64);
        CHECK(g.costAt(x, 9, Mobility::Wheeled) == 64);
        CHECK(g.costAt(x, 8, Mobility::Wheeled) == 16); // next to tight cells only: not tight
        CHECK(g.costAt(x, 15, Mobility::Wheeled) == 16);
    }
    // Building twice gives the same layer (the rule is not applied on top of itself).
    const std::uint64_t once = g.contentHash();
    g.rebuildCosts(tightRules(4, 4));
    CHECK(g.contentHash() == once);
}

TEST_CASE("grid V1: passable() is the same with and without the rule; a multiplier of 1 changes nothing") {
    Rng rng(161);
    auto g = flat();
    for (std::uint32_t y = 0; y < 64; ++y)
        for (std::uint32_t x = 0; x < 64; ++x) {
            const std::uint32_t roll = rng.below(10);
            g.setTerrain(x, y,
                         roll == 0   ? TerrainClass::Water
                         : roll == 1 ? TerrainClass::Forest
                                     : TerrainClass::Open);
        }
    auto off = g, on = g, foot = g;
    off.rebuildCosts(tightRules(1, 1));
    on.rebuildCosts(tightRules(8, 8));
    TerrainRules plain = testRules(); // rules built by hand keep the default of 1
    plain.maxGradePct = {Scalar(100), Scalar(100), Scalar(100)};
    foot.rebuildCosts(plain);
    CHECK(off.contentHash() == foot.contentHash());
    std::size_t raised = 0;
    for (std::uint32_t y = 0; y < 64; ++y)
        for (std::uint32_t x = 0; x < 64; ++x)
            for (const Mobility m : {Mobility::Foot, Mobility::Wheeled, Mobility::Tracked}) {
                CHECK(on.passable(x, y, m) == off.passable(x, y, m));
                CHECK(on.costAt(x, y, m) >= off.costAt(x, y, m));
                if (m == Mobility::Foot) CHECK(on.costAt(x, y, m) == off.costAt(x, y, m));
                raised += on.costAt(x, y, m) != off.costAt(x, y, m);
            }
    CHECK(raised > 1000); // the rule did something on this grid
}

TEST_CASE("grid V1: rebuildCostsAt after one cell changes equals a full rebuild") {
    const TerrainRules rules = tightRules(8, 3);
    Rng rng(547);
    auto g = flat();
    g.rebuildCosts(rules);
    const auto same = [&](const GameplayGrid& a, const GameplayGrid& b) {
        for (std::uint32_t y = 0; y < 64; ++y)
            for (std::uint32_t x = 0; x < 64; ++x)
                for (const Mobility m : {Mobility::Foot, Mobility::Wheeled, Mobility::Tracked})
                    if (a.costAt(x, y, m) != b.costAt(x, y, m)) return false;
        return true;
    };
    // By construction first: blocking a cell tightens its 8 neighbours, opening it again loosens them.
    g.setTerrain(20, 20, TerrainClass::Water);
    g.rebuildCostsAt(20, 20, rules);
    CHECK(g.costAt(21, 21, Mobility::Wheeled) == 128);
    CHECK(g.costAt(19, 20, Mobility::Tracked) == 48);
    CHECK(g.costAt(22, 20, Mobility::Wheeled) == 16);
    g.setTerrain(20, 20, TerrainClass::Open);
    g.rebuildCostsAt(20, 20, rules);
    CHECK(g.costAt(21, 21, Mobility::Wheeled) == 16);
    CHECK(g.costAt(19, 20, Mobility::Tracked) == 16);
    CHECK(g.costAt(20, 20, Mobility::Wheeled) == 16);
    // A neighbour that stays next to another blocked cell stays tight.
    g.setTerrain(30, 30, TerrainClass::Water);
    g.setTerrain(32, 30, TerrainClass::Water);
    g.rebuildCosts(rules);
    g.setTerrain(30, 30, TerrainClass::Open);
    g.rebuildCostsAt(30, 30, rules);
    CHECK(g.costAt(31, 30, Mobility::Wheeled) == 128); // still next to (32, 30)
    CHECK(g.costAt(30, 30, Mobility::Wheeled) == 16);
    CHECK(g.costAt(29, 30, Mobility::Wheeled) == 16);
    // Then at random, corners, edges and chunk borders included: 400 single-cell changes, each followed by
    // the one-cell update on one grid and a full rebuild on a copy.
    for (int i = 0; i < 400; ++i) {
        const std::uint32_t x = i < 8 ? (i % 2 ? 63u : 0u) : rng.below(64);
        const std::uint32_t y = i < 8 ? (i / 2 % 2 ? 63u : 0u) : i < 40 ? 31u + rng.below(2) : rng.below(64);
        const std::uint32_t roll = rng.below(3);
        g.setTerrain(x, y,
                     roll == 0   ? TerrainClass::Water
                     : roll == 1 ? TerrainClass::Forest
                                 : TerrainClass::Open);
        g.rebuildCostsAt(x, y, rules);
        auto full = g;
        full.rebuildCosts(rules);
        REQUIRE(same(g, full));
    }
    // Several cells changed before any call (a block of neighbours, so each is in the others' rings): one
    // call per changed cell, in either order, still equals a full rebuild. A changed cell with no call does
    // not (the contract in grid.h).
    for (int round = 0; round < 50; ++round) {
        const std::uint32_t x0 = rng.below(62), y0 = rng.below(62);
        std::vector<std::pair<std::uint32_t, std::uint32_t>> changed;
        for (std::uint32_t dy = 0; dy < 3; ++dy)
            for (std::uint32_t dx = 0; dx < 3; ++dx)
                if (rng.below(2)) {
                    const std::uint32_t roll = rng.below(3);
                    g.setTerrain(x0 + dx, y0 + dy,
                                 roll == 0   ? TerrainClass::Water
                                 : roll == 1 ? TerrainClass::Forest
                                             : TerrainClass::Open);
                    changed.push_back({x0 + dx, y0 + dy});
                }
        auto backward = g;
        for (const auto& [x, y] : changed)
            g.rebuildCostsAt(x, y, rules);
        for (auto it = changed.rbegin(); it != changed.rend(); ++it)
            backward.rebuildCostsAt(it->first, it->second, rules);
        auto full = g;
        full.rebuildCosts(rules);
        REQUIRE(same(g, full));
        REQUIRE(same(backward, full));
    }
    auto stale = g;
    stale.setTerrain(
        40, 40, stale.terrainAt(40, 40) == TerrainClass::Water ? TerrainClass::Open : TerrainClass::Water);
    stale.rebuildCostsAt(41, 40, rules); // a neighbour's call does not stand in for the changed cell's own
    auto full = stale;
    full.rebuildCosts(rules);
    CHECK_FALSE(same(stale, full));
}
