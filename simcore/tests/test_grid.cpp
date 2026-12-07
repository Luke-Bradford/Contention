#include <doctest/doctest.h>

#include "simcore/grid.h"

#include <cmath>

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
}
