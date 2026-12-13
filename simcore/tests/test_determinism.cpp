// Determinism tests (ADR-0003). These guard replays now and lockstep
// multiplayer later. A failure here is always a real bug.

#include <doctest/doctest.h>

#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {
void scriptBattle(World& w) {
    Rng script(777); // drives the *test script*, not the sim
    for (std::uint32_t i = 0; i < 40; ++i) {
        Command c;
        c.tick = i;
        c.player = static_cast<PlayerId>(i % 2);
        c.type = CommandType::SpawnSquad;
        c.target = {Scalar(script.below(2000)), Scalar(script.below(2000))};
        c.count = 4 + script.below(6);
        w.submit(c);
    }
    for (std::uint32_t i = 0; i < 400; ++i) {
        Command c;
        c.tick = 50 + i * 3;
        c.squad = script.below(40);
        c.player = static_cast<PlayerId>(c.squad % 2);
        c.type = (i % 17 == 0) ? CommandType::Stop : CommandType::Move;
        c.target = {Scalar(script.below(2000)), Scalar(script.below(2000))};
        w.submit(c);
    }
}
} // namespace

TEST_CASE("determinism: identical inputs give identical state every tick") {
    World a({.seed = 2026, .formations = &testFormations()}),
        b({.seed = 2026, .formations = &testFormations()});
    scriptBattle(a);
    scriptBattle(b);
    for (int t = 0; t < 2000; ++t) {
        a.step();
        b.step();
        REQUIRE(a.stateHash() == b.stateHash());
    }
}

TEST_CASE("determinism: different seed gives different state") {
    World a({.seed = 1, .formations = &testFormations()}), b({.seed = 2, .formations = &testFormations()});
    scriptBattle(a);
    scriptBattle(b);
    a.stepN(100);
    b.stepN(100);
    CHECK(a.stateHash() != b.stateHash());
}

TEST_CASE("determinism: replay reproduces the match exactly") {
    World live({.seed = 99, .formations = &testFormations()});
    scriptBattle(live);
    live.stepN(1500);
    const World replayed = World::fromReplay(live.replay(), live.tick(), {.formations = &testFormations()});
    CHECK(replayed.tick() == live.tick());
    CHECK(replayed.stateHash() == live.stateHash());
}

TEST_CASE("determinism: commands submitted late run next tick, and replay agrees") {
    World live({.seed = 5, .formations = &testFormations()});
    live.stepN(10);
    Command c;
    c.tick = 3; // already in the past
    c.type = CommandType::SpawnSquad;
    c.count = 6;
    live.submit(c);
    live.stepN(10);
    CHECK(live.soldierCount() == 6);
    const World replayed = World::fromReplay(live.replay(), live.tick(), {.formations = &testFormations()});
    CHECK(replayed.stateHash() == live.stateHash());
}
