#include <doctest/doctest.h>

#include "simcore/world.h"

using namespace simcore;

namespace {
Command spawn(Tick t, PlayerId p, Vec2 at, std::uint32_t count) {
    Command c;
    c.tick = t;
    c.player = p;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.count = count;
    return c;
}
Command move(Tick t, PlayerId p, std::uint32_t squad, Vec2 to) {
    Command c;
    c.tick = t;
    c.player = p;
    c.type = CommandType::Move;
    c.squad = squad;
    c.target = to;
    return c;
}
} // namespace

TEST_CASE("world: spawn creates soldiers in a squad") {
    World w({.seed = 1});
    w.submit(spawn(0, 0, {0, 0}, 8));
    w.step();
    CHECK(w.soldierCount() == 8);
    REQUIRE(w.squads().size() == 1);
    CHECK(w.squads()[0].members.size() == 8);
    CHECK(w.soldierOwner(0) == 0);
}

TEST_CASE("world: commands execute on their tick, not before") {
    World w({.seed = 1});
    w.submit(spawn(5, 0, {0, 0}, 4));
    w.stepN(5);
    CHECK(w.soldierCount() == 0);
    w.step();
    CHECK(w.soldierCount() == 4);
}

TEST_CASE("world: squad moves to destination and stops") {
    World w({.seed = 3});
    w.submit(spawn(0, 0, {0, 0}, 4));
    Command order = move(1, 0, 0, {100, 0});
    order.formation = Formation::Line; // halts abreast, everyone at x = 100
    w.submit(order);
    w.step();
    w.step();
    CHECK(w.squads()[0].moving);
    // 100 m at 1.6 m/s is about 63 s = 1250 ticks; give it margin.
    w.stepN(2000);
    CHECK_FALSE(w.squads()[0].moving);
    for (auto m : w.squads()[0].members) {
        CHECK(w.soldierPosition(m).x == doctest::Approx(100).epsilon(0.1));
    }
}

TEST_CASE("world: a player cannot order another player's squad") {
    World w({.seed = 3});
    w.submit(spawn(0, 0, {0, 0}, 4));
    w.submit(move(1, /*player*/ 1, 0, {100, 0}));
    w.stepN(10);
    CHECK_FALSE(w.squads()[0].moving);
}

TEST_CASE("world: soldiers move no faster than their speed") {
    World w({.seed = 3});
    w.submit(spawn(0, 0, {0, 0}, 1));
    w.submit(move(1, 0, 0, {1000, 0}));
    w.stepN(2);
    const Vec2 before = w.soldierPosition(0);
    w.step();
    const Vec2 after = w.soldierPosition(0);
    CHECK(length(after - before) <= 1.6f * kTickSeconds + 1e-4f);
}
