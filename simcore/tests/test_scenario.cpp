#include <doctest/doctest.h>

#include "simcore/scenario.h"

using namespace simcore;

TEST_CASE("reference scenario: spawns squads x size soldiers and is repeatable") {
    const ReferenceScenario s{.seed = 3, .squads = 20, .size = 4, .ticks = 200};
    const World a = runReferenceScenario(s);
    const World b = runReferenceScenario(s);
    CHECK(a.soldierCount() == 80);
    CHECK(a.squads().size() == 20);
    CHECK(a.tick() == 200);
    CHECK(a.stateHash() == b.stateHash());
}

TEST_CASE("reference scenario: run == submit + manual stepping (what simcli does)") {
    const ReferenceScenario s{.seed = 9, .squads = 12, .size = 3, .ticks = 120};
    World manual({.seed = s.seed});
    submitReferenceScenario(manual, s);
    for (std::uint32_t t = 0; t < s.ticks; ++t)
        manual.step();
    CHECK(manual.stateHash() == runReferenceScenario(s).stateHash());
}

TEST_CASE("reference scenario: seed changes the result") {
    const World a = runReferenceScenario({.seed = 1, .squads = 10, .size = 4, .ticks = 100});
    const World b = runReferenceScenario({.seed = 2, .squads = 10, .size = 4, .ticks = 100});
    CHECK(a.stateHash() != b.stateHash());
}

TEST_CASE("reference scenario: map size bounds spawns and changes the result") {
    ReferenceScenario small{.seed = 4, .squads = 30, .size = 4, .ticks = 1, .mapSizeM = 200};
    const World w = runReferenceScenario(small);
    // Formation spread is at most size * spacing around a spawn point inside [0, mapSizeM).
    const double slack = 4 * 3.0 + 1.0;
    for (std::uint32_t i = 0; i < w.soldierCount(); ++i) {
        const Vec2 p = w.soldierPosition(i);
        CHECK(double(p.x) >= -slack);
        CHECK(double(p.x) <= 200 + slack);
        CHECK(double(p.y) >= -slack);
        CHECK(double(p.y) <= 200 + slack);
    }
    ReferenceScenario big = small;
    big.mapSizeM = 8000;
    CHECK(runReferenceScenario(big).stateHash() != w.stateHash());
}

TEST_CASE("reference scenario: zero map size is well-defined") {
    const ReferenceScenario s{.seed = 5, .squads = 6, .size = 2, .ticks = 60, .mapSizeM = 0};
    const World a = runReferenceScenario(s);
    CHECK(a.soldierCount() == 12);
    CHECK(a.stateHash() == runReferenceScenario(s).stateHash());
}

#ifdef CONTENTION_DATA_DIR
#include "simcore/data.h"

TEST_CASE("reference scenario: with data, squads are rifle-role units and they fight") {
    const auto r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    const ReferenceScenario s{
        .seed = 2, .squads = 40, .size = 4, .ticks = 600, .mapSizeM = 600, .data = &r.tables};
    const World a = runReferenceScenario(s);
    CHECK(a.stateHash() == runReferenceScenario(s).stateHash());
    REQUIRE(a.soldierCount() > 40 * 4); // sizes come from the units (7-9), not s.size
    int dead = 0;
    for (std::uint32_t i = 0; i < a.soldierCount(); ++i) {
        CHECK(r.tables.units[a.soldierUnitType(i)].role == UnitRole::Rifle);
        dead += !a.soldierAlive(i);
    }
    CHECK(dead > 0);
    ReferenceScenario unarmed = s;
    unarmed.data = nullptr;
    CHECK(runReferenceScenario(unarmed).stateHash() != a.stateHash());
}
#endif
