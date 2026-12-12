#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <limits>
#include <optional>
#include <vector>

#include "simcore/map.h"
#include "simcore/scenario.h"
#include "test_helpers.h"

using namespace simcore;

TEST_CASE("reference scenario: spawns squads x size soldiers and is repeatable") {
    const ReferenceScenario s{
        .seed = 3, .squads = 20, .size = 4, .ticks = 200, .formations = &testFormations()};
    const World a = runReferenceScenario(s);
    const World b = runReferenceScenario(s);
    CHECK(a.soldierCount() == 80);
    CHECK(a.squads().size() == 20);
    CHECK(a.tick() == 200);
    CHECK(a.stateHash() == b.stateHash());
}

TEST_CASE("reference scenario: run == submit + manual stepping (what simcli does)") {
    const ReferenceScenario s{
        .seed = 9, .squads = 12, .size = 3, .ticks = 120, .formations = &testFormations()};
    World manual({.seed = s.seed, .formations = &testFormations()});
    submitReferenceScenario(manual, s);
    for (std::uint32_t t = 0; t < s.ticks; ++t)
        manual.step();
    CHECK(manual.stateHash() == runReferenceScenario(s).stateHash());
}

TEST_CASE("reference scenario: seed changes the result") {
    const World a = runReferenceScenario(
        {.seed = 1, .squads = 10, .size = 4, .ticks = 100, .formations = &testFormations()});
    const World b = runReferenceScenario(
        {.seed = 2, .squads = 10, .size = 4, .ticks = 100, .formations = &testFormations()});
    CHECK(a.stateHash() != b.stateHash());
}

TEST_CASE("reference scenario: map size bounds spawns and changes the result") {
    ReferenceScenario small{
        .seed = 4, .squads = 30, .size = 4, .ticks = 1, .mapSizeM = 200, .formations = &testFormations()};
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
    const ReferenceScenario s{
        .seed = 5, .squads = 6, .size = 2, .ticks = 60, .mapSizeM = 0, .formations = &testFormations()};
    const World a = runReferenceScenario(s);
    CHECK(a.soldierCount() == 12);
    CHECK(a.stateHash() == runReferenceScenario(s).stateHash());
}

// T-SPAWN-1 (vehicles.md 10.7, 10.8; #386): SpawnSquad's optional heading.
TEST_CASE("T-SPAWN-1: SpawnSquad faces its heading, normalised; absent, zero or non-finite = (0, 1)") {
    const Scalar nan = std::numeric_limits<Scalar>::quiet_NaN();
    const Scalar inf = std::numeric_limits<Scalar>::infinity();
    const struct {
        Vec2 given;
        Vec2 want;
    } cases[] = {{{0, 1}, {0, 1}},
                 {{3, 0}, {1, 0}},
                 {{0, -2}, {0, -1}},
                 {{-3, 4}, {-0.6f, 0.8f}},
                 {{0, 0}, {0, 1}},
                 {{nan, 1}, {0, 1}},
                 {{1, nan}, {0, 1}},
                 {{0, -inf}, {0, 1}},
                 {{2, inf}, {0, 1}},
                 {{inf, 0}, {0, 1}},
                 // #407 review: no overflow or underflow in the square; a denormal is too small to aim
                 {{1e-30f, 0}, {1, 0}},
                 {{1e30f, 1e30f}, {0.70710678f, 0.70710678f}},
                 {{-3e38f, 0}, {-1, 0}},
                 {{1e-40f, 0}, {0, 1}},
                 {{1.2e-38f, 0}, {1, 0}},
                 {{1.2e-38f, -1.2e-38f}, {0.70710678f, -0.70710678f}}};
    for (const auto& c : cases) {
        CAPTURE(c.given.x);
        CAPTURE(c.given.y);
        World w({.seed = 1, .formations = &testFormations()});
        Command spawn;
        spawn.type = CommandType::SpawnSquad;
        spawn.target = {100, 100};
        spawn.count = 4;
        spawn.heading = c.given;
        w.submit(spawn);
        w.step();
        REQUIRE(w.squads().size() == 1);
        CHECK(w.squads()[0].heading.x == doctest::Approx(c.want.x).epsilon(1e-6));
        CHECK(w.squads()[0].heading.y == doctest::Approx(c.want.y).epsilon(1e-6));
    }
    Command plain;
    CHECK(plain.heading == Vec2{0, 1}); // absent = the built (0, 1)
}

TEST_CASE("T-SPAWN-1: the formation is laid out around the spawn heading") {
    // Same seed, so every member draws the same jitter j whatever the heading: p = c + R(h) slot + j. Facing
    // north and south cancel the slot, giving j; then facing east must put each slot turned 90 degrees right.
    const Vec2 c{500, 500};
    const auto place = [&](Vec2 heading) {
        World w({.seed = 1, .formations = &testFormations()});
        Command spawn;
        spawn.type = CommandType::SpawnSquad;
        spawn.target = c;
        spawn.count = 8;
        spawn.heading = heading;
        w.submit(spawn);
        w.step();
        std::vector<Vec2> out;
        for (std::uint32_t i = 0; i < w.soldierCount(); ++i)
            out.push_back(w.soldierPosition(i));
        return out;
    };
    const auto north = place({0, 1});
    const auto south = place({0, -1});
    const auto east = place({1, 0});
    REQUIRE(north.size() == 8);
    Scalar farthest = 0;
    for (std::size_t i = 0; i < north.size(); ++i) {
        CAPTURE(i);
        const Vec2 slot = (north[i] - south[i]) * Scalar(0.5); // R(north) slot = slot
        const Vec2 jitter = (north[i] + south[i]) * Scalar(0.5) - c;
        const Vec2 eastSlot = east[i] - c - jitter;
        CHECK(eastSlot.x == doctest::Approx(slot.y).epsilon(1e-4)); // right of east is south: (y, -x)
        CHECK(eastSlot.y == doctest::Approx(-slot.x).epsilon(1e-4));
        farthest = std::max(farthest, length(slot));
    }
    CHECK(farthest > 3); // the slots are spread, so the turn is visible
}

TEST_CASE("T-SPAWN-1: scenario forces face the nearest other side's start-zone centre") {
    LoadedScenario sc;
    // Player 0 zone around (100, 100); player 1 centre (100, 900); player 2 centre (900, 100).
    sc.sides.push_back({.player = 0, .startZone = {{0, 0}, {200, 0}, {200, 200}, {0, 200}}});
    sc.sides.push_back({.player = 1, .startZone = {{0, 800}, {200, 800}, {200, 1000}, {0, 1000}}});
    sc.sides.push_back({.player = 2, .startZone = {{800, 0}, {1000, 0}, {1000, 200}, {800, 200}}});
    const auto heading = [&](PlayerId p, MapPoint at) {
        return scenarioSpawnHeading(sc, ScenarioForce{.player = p, .unitType = 0, .at = at});
    };
    CHECK(heading(0, {100, 300}) == Vec2{0, 600});    // player 1 is nearer (600 m vs ~830 m)
    CHECK(heading(0, {300, 100}) == Vec2{600, 0});    // player 2 is nearer
    CHECK(heading(0, {500, 500}) == Vec2{-400, 400}); // tie (both ~566 m): lower player, 1
    CHECK(heading(1, {100, 700}) == Vec2{0, -600});   // own zone skipped: player 0 at 600 m beats player 2
    CHECK(heading(2, {900, 100}) == Vec2{-800, 0});   // nearer of 0 (800 m) and 1 (~1131 m)
    CHECK(heading(1, {100, 100}) == Vec2{0, 1});      // standing on the centre: (0, 1)

    // Vertex mean, not area centroid: a 5-point zone with a doubled corner.
    sc.sides[1].startZone = {{0, 800}, {200, 800}, {200, 1000}, {0, 1000}, {0, 1000}};
    CHECK(heading(0, {80, 100}) == Vec2{0, 820});

    // An empty zone, or no other side, gives (0, 1).
    LoadedScenario lone;
    lone.sides.push_back({.player = 0, .startZone = {{0, 0}, {10, 0}, {10, 10}}});
    lone.sides.push_back({.player = 1, .startZone = {}});
    CHECK(scenarioSpawnHeading(lone, {.player = 0, .unitType = 0, .at = {500, 500}}) == Vec2{0, 1});
    CHECK(scenarioSpawnHeading(LoadedScenario{}, {.player = 0, .unitType = 0, .at = {5, 5}}) == Vec2{0, 1});
}

// T-SPAWN-1's first clause (vehicles.md 10.7, #406): `face` overrides the start-zone default.
TEST_CASE("T-SPAWN-1: a force's face point sets its heading, face == at gives (0, 1)") {
    LoadedScenario sc;
    sc.sides.push_back({.player = 0, .startZone = {{0, 0}, {200, 0}, {200, 200}, {0, 200}}});
    sc.sides.push_back({.player = 1, .startZone = {{0, 800}, {200, 800}, {200, 1000}, {0, 1000}}});
    // Without face this force would head (0, 800) toward player 1's zone.
    sc.forces.push_back({.player = 0, .unitType = 0, .at = {100, 100}, .face = MapPoint{400, 100}});
    sc.forces.push_back({.player = 0, .unitType = 0, .at = {100, 100}, .face = MapPoint{100, 100}});
    sc.forces.push_back({.player = 0, .unitType = 0, .at = {100, 100}});
    CHECK(scenarioSpawnHeading(sc, sc.forces[0]) == Vec2{300, 0});
    CHECK(scenarioSpawnHeading(sc, sc.forces[1]) == Vec2{0, 1});
    CHECK(scenarioSpawnHeading(sc, sc.forces[2]) == Vec2{0, 800});
    // face is used even with no sides at all.
    CHECK(scenarioSpawnHeading(LoadedScenario{}, sc.forces[0]) == Vec2{300, 0});

    // submitScenario carries it onto the SpawnSquad (the World normalises it: first T-SPAWN-1 case).
    World w({.seed = 1, .formations = &testFormations()});
    submitScenario(w, sc);
    const auto& cmds = w.replay().commands;
    REQUIRE(cmds.size() == 3);
    CHECK(cmds[0].heading == Vec2{300, 0});
    CHECK(cmds[1].heading == Vec2{0, 1});
    CHECK(cmds[2].heading == Vec2{0, 800});
}

TEST_CASE("T-SPAWN-1: submitScenario puts the heading on each SpawnSquad") {
    LoadedScenario sc;
    sc.sides.push_back({.player = 0, .startZone = {{0, 0}, {200, 0}, {200, 200}, {0, 200}}});
    sc.sides.push_back({.player = 1, .startZone = {{0, 800}, {200, 800}, {200, 1000}, {0, 1000}}});
    sc.forces.push_back({.player = 0, .unitType = 0, .at = {100, 100}});
    sc.forces.push_back({.player = 1, .unitType = 0, .at = {100, 900}});
    World w({.seed = 1, .formations = &testFormations()});
    submitScenario(w, sc);
    const auto& cmds = w.replay().commands;
    REQUIRE(cmds.size() == 2);
    CHECK(cmds[0].heading == Vec2{0, 800});
    CHECK(cmds[1].heading == Vec2{0, -800});
}

TEST_CASE("T-SPAWN-1: the reference battle keeps spawning facing (0, 1)") {
    World w({.seed = 1, .formations = &testFormations()});
    submitReferenceScenario(w, {.seed = 1, .squads = 20, .size = 4, .ticks = 40});
    for (const Command& c : w.replay().commands)
        if (c.type == CommandType::SpawnSquad) CHECK(c.heading == Vec2{0, 1});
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
    unarmed.formations = &testFormations();
    CHECK(runReferenceScenario(unarmed).stateHash() != a.stateHash());
}

TEST_CASE("demo skirmish: mirrored forces close, fight, and replay identically") {
    const auto r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    auto run = [&](std::uint32_t ticks) {
        World w({.seed = 1, .data = &r.tables});
        REQUIRE(submitDemoSkirmish(w, r.tables));
        w.stepN(ticks);
        return w;
    };
    const World start = run(1);
    REQUIRE(start.squads().size() == 14);
    std::uint32_t perSide[2] = {0, 0};
    for (std::uint32_t i = 0; i < start.soldierCount(); ++i)
        ++perSide[start.soldierOwner(i) == 0 ? 0 : 1];
    // Same order of battle (7 squads each); head counts differ because squad sizes come from data.
    CHECK(perSide[0] > 0);
    CHECK(perSide[1] > 0);

    const World end = run(2400); // the length simcli --demo and the Unreal view use
    CHECK(end.stateHash() == run(2400).stateHash());
    std::uint32_t dead[2] = {0, 0};
    for (std::uint32_t i = 0; i < end.soldierCount(); ++i)
        dead[end.soldierOwner(i) == 0 ? 0 : 1] += !end.soldierAlive(i);
    CHECK(dead[0] > 0); // both sides take losses: neither line is out of range of the other
    CHECK(dead[1] > 0);
}

TEST_CASE("T-DEMO-1: toy demo, seeds 1-40: no Shot before the advance at tick 40 (vehicles.md 10.7)") {
    const auto r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    for (std::uint64_t seed = 1; seed <= 40; ++seed) {
        CAPTURE(seed);
        World w({.seed = seed, .data = &r.tables});
        REQUIRE(submitDemoSkirmish(w, r.tables));
        std::uint32_t shots = 0;
        while (w.tick() < 40) {
            w.step();
            for (const auto& e : w.events())
                shots += e.type == CombatEventType::Shot;
        }
        CHECK(shots == 0);
        // The MBT hulls (one-crew squads, so the hull is the spawn centre plus jitter of at most 1 m per
        // axis) start 1,120 m apart and have not moved: no order reaches anyone before the Moves queued for
        // tick 40, and the loop above stops with tick() == 40, before that step runs.
        REQUIRE(w.tick() == 40);
        std::optional<Vec2> mbt[2];
        for (const Squad& s : w.squads())
            if (r.tables.units[w.soldierUnitType(s.members[0])].unitClass == UnitClass::Mbt) {
                REQUIRE(s.members.size() == 1);
                mbt[s.owner] = w.soldierPosition(s.members[0]);
            }
        REQUIRE(mbt[0]);
        REQUIRE(mbt[1]);
        CHECK(std::abs(double(mbt[1]->y - mbt[0]->y) - 1120.0) <= 2.0);
        CHECK(double(mbt[1]->y - mbt[0]->y) > 900.0); // beyond the 900 m a stationary MBT is seen at

        // #416: the MBTs hold in overwatch until their Moves at tick 1,200. Before that step runs, each
        // living MBT is within 2 m of its spawn point (jitter is at most 1 m per axis, so 1.42 m).
        while (w.tick() < 1200)
            w.step();
        REQUIRE(w.tick() == 1200);
        const Vec2 spawn[2] = {{0, -310}, {0, 810}};
        for (const Squad& s : w.squads()) {
            const std::uint32_t m = s.members[0];
            if (r.tables.units[w.soldierUnitType(m)].unitClass != UnitClass::Mbt || !w.soldierAlive(m))
                continue;
            const Vec2 p = w.soldierPosition(m);
            CAPTURE(s.owner);
            CHECK(std::hypot(double(p.x - spawn[s.owner].x), double(p.y - spawn[s.owner].y)) <= 2.0);
        }
    }
}

TEST_CASE("T-DEMO-2: toy demo balance, seeds 1-40: both sides lose, dead split 40-60, no early MBT kill "
          "(vehicles.md 10.8, #416)") {
    const auto r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    std::uint32_t bothLose = 0;
    std::uint64_t dead[2] = {0, 0};
    for (std::uint64_t seed = 1; seed <= 40; ++seed) {
        CAPTURE(seed);
        World w({.seed = seed, .data = &r.tables});
        REQUIRE(submitDemoSkirmish(w, r.tables));
        std::uint32_t earlyMbtKills = 0;
        while (w.tick() < 2400) {
            w.step();
            if (w.tick() > 600) continue; // events of the step that ran tick() - 1
            for (const auto& e : w.events())
                earlyMbtKills += e.type == CombatEventType::Kill &&
                                 r.tables.units[w.soldierUnitType(e.target)].unitClass == UnitClass::Mbt;
        }
        CHECK(earlyMbtKills == 0); // (c) no MBT is killed before tick 600
        std::uint32_t d[2] = {0, 0};
        for (std::uint32_t i = 0; i < w.soldierCount(); ++i)
            d[w.soldierOwner(i) == 0 ? 0 : 1] += !w.soldierAlive(i);
        bothLose += d[0] > 0 && d[1] > 0;
        dead[0] += d[0];
        dead[1] += d[1];
    }
    CHECK(bothLose >= 30); // (a) both players have a dead in at least 30 of 40 seeds
    REQUIRE(dead[0] + dead[1] > 0);
    const double share = double(dead[0]) / double(dead[0] + dead[1]);
    CAPTURE(dead[0]);
    CAPTURE(dead[1]);
    CHECK(share >= 0.40); // (b) player 0's share of all dead
    CHECK(share <= 0.60);
}

TEST_CASE("demo skirmish: refuses data without its units and queues nothing") {
    World w({.seed = 1, .formations = &testFormations()});
    CHECK_FALSE(submitDemoSkirmish(w, DataTables{}));
    w.step();
    CHECK(w.soldierCount() == 0);
}
TEST_CASE("T-SPAWN-1: toy demo player 1 faces (0, -1), player 0 (0, 1)") {
    const auto r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    World w({.seed = 1, .data = &r.tables});
    REQUIRE(submitDemoSkirmish(w, r.tables));
    w.step();
    REQUIRE(w.squads().size() == 14);
    for (const Squad& s : w.squads()) {
        const Vec2 want = s.owner == 1 ? Vec2{0, -1} : Vec2{0, 1};
        CHECK(s.heading == want);
        for (std::uint32_t m : s.members)
            CHECK(w.soldierHeading(m) == want); // the MBT hulls too
    }
}
#endif
