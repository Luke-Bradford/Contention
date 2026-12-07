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
    for (std::uint32_t t = 0; t < s.ticks; ++t) manual.step();
    CHECK(manual.stateHash() == runReferenceScenario(s).stateHash());
}

TEST_CASE("reference scenario: seed changes the result") {
    const World a = runReferenceScenario({.seed = 1, .squads = 10, .size = 4, .ticks = 100});
    const World b = runReferenceScenario({.seed = 2, .squads = 10, .size = 4, .ticks = 100});
    CHECK(a.stateHash() != b.stateHash());
}
