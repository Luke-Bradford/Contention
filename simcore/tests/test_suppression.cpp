// Suppression, pinned and broken squads (#85; docs/design/combat.md 4). T-SUP-1..3 are the design's
// acceptance tests; transitions may shift by one tick from float accumulation (combat.md 4.6), so tick checks
// allow +-1. Weapon rows copy data/weapons.csv (gpmg_762 exactly; the rifle with a fast rate of fire and no
// suppression, for the hit-rate test); the rules are the repository's combat_rules.json.

#include <doctest/doctest.h>

#include <cstdlib>
#include <fstream>
#include <optional>
#include <sstream>
#include <string>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "gpmg_762,Test GPMG,mg,900,200,0.25,0.07,6,1,0,1\n"             // 0: as data/weapons.csv
    "rifle_fast,Test Rifle,small_arms,400,1200,0.35,0.08,0,0,0,1\n" // 1: a shot a tick, no suppression
    "rifle_supp,Test Rifle,small_arms,400,60,0.35,0.08,1,0,0,1\n";  // 2: as rifle_556

const char* kUnits = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                     "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
                     "gunner,a,Gunner,infantry,rifle,1,1000,6,5,0,0,0,0,gpmg_762,1,x,foot\n"        // 0
                     "dummy,a,Dummy,infantry,rifle,1,1000000,6,5,0,0,0,0,,1,x,foot\n"               // 1
                     "shooter,a,Shooter,infantry,rifle,1,1000,6,5,0,0,0,0,rifle_fast,1,x,foot\n"    // 2
                     "fourman,a,Four,infantry,rifle,4,1000,6,5,0,0,0,0,rifle_fast,1,x,foot\n"       // 3
                     "tank,a,Tank,mbt,mbt,1,1000,60,40,0,0,0,0,,1,x,tracked\n"                      // 4
                     "frail,a,Frail,infantry,rifle,1,1,6,5,0,0,0,0,,1,x,foot\n"                     // 5
                     "rifleman,a,Rifleman,infantry,rifle,1,1000,6,5,0,0,0,0,rifle_supp,1,x,foot\n"; // 6

enum : std::uint32_t { Gunner, Dummy, Shooter, FourMan, Tank, Frail, Rifleman };

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

const DataTables& tables() {
    static const DataLoadResult r = [] {
        DataLoadResult out;
        parseTestFormations(out);
        parseWeaponsCsv(kWeapons, "w", out);
        parseUnitsCsv(kUnits, "u", out);
        parseTestMobility(out);
        parseCombatRulesJson(repoCombatRules(), "combat_rules.json", out);
        return out;
    }();
    REQUIRE(r.ok());
    return r.tables;
}

// Spawns jitter positions by up to 1 m; the tests place soldiers exactly with WorldTestAccess::place after
// the spawn tick. A shooter spawned at tick 1 cannot fire before its side's first spotting tick (5), so it
// has been placed by then.
Command spawn(PlayerId p, Vec2 at, std::uint32_t unitType, Tick tick = 0) {
    Command c;
    c.tick = tick;
    c.player = p;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.unitType = unitType;
    return c;
}

GameplayGrid openGrid() {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    g->rebuildCosts(openRules()); // walkable everywhere: moves follow A* paths on a grid (#143)
    return *g;
}

bool near(long actual, long expected) {
    return std::labs(actual - expected) <= 1;
}

// The tick a step ran (tick() has already moved on).
long ranTick(const World& w) {
    return long(w.tick()) - 1;
}

const Vec2 kT{121, 101}; // cell (60, 50)'s centre: T-SUP-1/2's soldier, on a 128 x 128 grid
const Vec2 kWest{21, 101};

struct BuildUp {
    long suppressed = -1, pinned = -1; // ticks after the first shot
    int shots = 0;
    Scalar mate3 = 0, mate7 = 0; // the squadmates' values when T was pinned
};

// T-SUP-1: GPMG 100 m west of T; unarmed mates 3 m and 7 m north of T (further from the gunner).
BuildUp buildUp(const GameplayGrid& g) {
    World w({.seed = 85, .data = &tables(), .grid = &g});
    w.submit(spawn(0, kT, Dummy));              // 0: T
    w.submit(spawn(0, kT + Vec2{0, 3}, Dummy)); // 1
    w.submit(spawn(0, kT + Vec2{0, 7}, Dummy)); // 2
    w.submit(spawn(1, kWest, Gunner, 1));       // 3
    w.stepN(2);                                 // spawns (the jitter is undone next)
    WorldTestAccess::place(w, 0, kT);
    WorldTestAccess::place(w, 1, kT + Vec2{0, 3});
    WorldTestAccess::place(w, 2, kT + Vec2{0, 7});
    WorldTestAccess::place(w, 3, kWest);
    BuildUp r;
    long first = -1;
    while (r.pinned < 0 && w.tick() < 400) {
        w.step();
        for (const auto& e : w.events()) {
            if (e.type == CombatEventType::Shot) {
                CHECK(e.target == 0);
                if (first < 0) first = ranTick(w);
                ++r.shots;
            }
            if (e.type == CombatEventType::StateChanged && e.target == 0) {
                if (e.state == SuppressionState::Suppressed) r.suppressed = ranTick(w) - first;
                if (e.state == SuppressionState::Pinned) r.pinned = ranTick(w) - first;
            }
        }
    }
    r.mate3 = w.soldierSuppression(1);
    r.mate7 = w.soldierSuppression(2);
    CHECK(w.soldierLastThreat(0) == std::optional<Vec2>(kWest));
    return r;
}

} // namespace

TEST_CASE("suppression: T-SUP-1 an MG suppresses then pins its target; near misses fall off") {
    const GameplayGrid g = openGrid();
    const BuildUp open = buildUp(g);
    CHECK(near(open.suppressed, 24));
    CHECK(near(open.pinned, 54));
    CHECK(open.shots == 10);
    CHECK(open.mate3 == doctest::Approx(1.5 * open.shots));
    CHECK(open.mate7 == 0);

    GameplayGrid walled = g;
    walled.setFeature(59, 50, Feature::Wall); // west of T's cell, between T and the gunner
    const BuildUp wall = buildUp(walled);
    // T-MAN-4 (combat.md 3.6.6): the wall's supp_mult is 0.4 now, so 6 x 0.4 = 2.4 points a shot: pinned at
    // the 25th shot, tick 144.
    CHECK(near(wall.pinned, 144));
    CHECK(wall.shots == 25);
}

namespace {

struct Recovery {
    long suppressed = -1, none = -1;
};

// T-SUP-2: value 70, pinned, lastSuppressedTick 0, lastThreat 100 m west, then no fire.
Recovery recover(const GameplayGrid& g) {
    World w({.seed = 85, .data = &tables(), .grid = &g});
    w.submit(spawn(0, kT, Dummy));
    w.step(); // tick 0
    WorldTestAccess::place(w, 0, kT);
    WorldTestAccess::setSuppression(w, 0, 70, SuppressionState::Pinned, 0, kWest);
    Recovery r;
    while (r.none < 0 && w.tick() < 600) {
        w.step();
        for (const auto& e : w.events())
            if (e.type == CombatEventType::StateChanged) {
                if (e.state == SuppressionState::Suppressed) r.suppressed = ranTick(w);
                if (e.state == SuppressionState::None) r.none = ranTick(w);
            }
    }
    return r;
}

} // namespace

TEST_CASE("suppression: T-SUP-2 hysteresis and recovery, faster in heavy cover") {
    const GameplayGrid g = openGrid();
    const Recovery open = recover(g);
    CHECK(near(open.suppressed, 162));
    CHECK(near(open.none, 237));

    GameplayGrid walled = g;
    walled.setFeature(59, 50, Feature::Wall);
    const Recovery wall = recover(walled);
    CHECK(near(wall.suppressed, 102));
    CHECK(near(wall.none, 168));

    // 50 is above pinned.exit but a soldier that was never pinned does not become pinned.
    World w({.seed = 85, .data = &tables(), .grid = &g});
    w.submit(spawn(0, kT, Dummy));
    w.step();
    WorldTestAccess::setSuppression(w, 0, 50, SuppressionState::Suppressed, 1, kWest);
    for (int i = 0; i < 10; ++i) {
        w.step();
        CHECK(w.soldierSuppressionState(0) == SuppressionState::Suppressed);
    }
}

TEST_CASE("suppression: T-SUP-3 a pinned shooter fires half as often and hits 0.3x as often") {
    const GameplayGrid g = openGrid();
    auto measure = [&](bool pinned) {
        World w({.seed = 85, .data = &tables(), .grid = &g});
        w.submit(spawn(0, GameplayGrid::cellCentre(50, 50), Dummy));   // 0: target, 4 m away
        w.submit(spawn(1, GameplayGrid::cellCentre(52, 50), Shooter)); // 1
        w.step();
        WorldTestAccess::place(w, 0, GameplayGrid::cellCentre(50, 50));
        WorldTestAccess::place(w, 1, GameplayGrid::cellCentre(52, 50));
        int shots = 0, hits = 0;
        long lastShot = -1, gap = 0;
        while (shots < 20000 && w.tick() < 50000) {
            if (pinned)
                WorldTestAccess::setSuppression(w, 1, 70, SuppressionState::Pinned, w.tick(), std::nullopt);
            w.step();
            for (const auto& e : w.events()) {
                if (e.type == CombatEventType::Shot) {
                    if (lastShot >= 0) gap = ranTick(w) - lastShot;
                    lastShot = ranTick(w);
                    ++shots;
                }
                hits += e.type == CombatEventType::Hit;
            }
        }
        INFO("pinned=" << pinned << " shots=" << shots << " ticks=" << w.tick());
        CHECK(shots >= 20000);
        CHECK(gap == (pinned ? 2 : 1));
        return double(hits) / shots;
    };
    // 0.3473 as T-COV-2, at a still man 4 m away (combat.md 3.6.2): x 1 / (1 + (4 / 150)^2) x 0.6.
    const ManTargetRules& man = tables().combat->manTarget;
    const double r = 4.0 / man.halfM[std::size_t(WeaponKind::SmallArms)];
    const double base = (0.35 + (0.08 - 0.35) * 4.0 / 400.0) / (1.0 + r * r) * man.stationary;
    CHECK(measure(false) == doctest::Approx(base).epsilon(0.03));
    const double pinnedRate = measure(true);
    CHECK(pinnedRate >= base * 0.3 - 0.01);
    CHECK(pinnedRate <= base * 0.3 + 0.01);
}

TEST_CASE("suppression: T-SUP-3 a squad at 85 breaks, stops firing, runs west and rallies where it is") {
    const GameplayGrid g = openGrid();
    World w({.seed = 85, .data = &tables(), .grid = &g});
    const Vec2 home = GameplayGrid::cellCentre(64, 64);
    w.submit(spawn(0, home, FourMan));             // soldiers 0-3, squad 0
    w.submit(spawn(1, home + Vec2{50, 0}, Dummy)); // 4: a spotted enemy in range and LOS
    w.step();                                      // tick 0: the squad fires (calm)
    const Vec2 threat = home + Vec2{100, 0};
    for (std::uint32_t i = 0; i < 4; ++i)
        WorldTestAccess::setSuppression(w, i, 85, SuppressionState::Pinned, w.tick(), threat);
    const Scalar startX = w.soldierPosition(0).x;
    w.step(); // tick 1: pinned, but not broken yet when it shoots; breaks at the end of the tick
    bool brokeNow = false;
    for (const auto& e : w.events())
        brokeNow |= e.type == CombatEventType::SquadBroken && e.squad == 0;
    REQUIRE(brokeNow);
    REQUIRE(w.squads()[0].broken);
    CHECK(w.squads()[0].hasRunFrom);
    CHECK(w.squads()[0].runFrom == threat);
    CHECK(w.squads()[0].moving);
    CHECK(w.squads()[0].destination.x < startX - 45);

    long rallied = -1;
    Vec2 at10{}, at11{};
    while (rallied < 0 && w.tick() < 600) {
        w.step();
        if (w.tick() == 11) at10 = w.soldierPosition(0);
        if (w.tick() == 12) at11 = w.soldierPosition(0);
        for (const auto& e : w.events()) {
            if (e.type == CombatEventType::Shot) CHECK(e.shooter >= 4); // the broken squad never fires
            if (e.type == CombatEventType::SquadRallied && e.squad == 0) rallied = ranTick(w);
        }
        if (rallied < 0) {
            for (std::uint32_t i = 0; i < 4; ++i)
                CHECK(w.soldierTarget(i) == kNoTarget);
        }
    }
    // Fast while broken, though pinned: the leader runs 3.3 m/s / 20 a tick (pinned would be 0.2 x).
    CHECK(length(at11 - at10) == doctest::Approx(3.3 / 20));
    // 85 -> below 40: 0.2 a tick from tick 41, 0.4 from tick 161: about tick 214.
    CHECK(rallied > 200);
    CHECK(rallied < 230);
    CHECK_FALSE(w.squads()[0].broken);
    CHECK_FALSE(w.squads()[0].hasRunFrom);
    CHECK_FALSE(w.squads()[0].moving);
    CHECK(w.soldierPosition(0).x < startX - 10); // it ran west...
    const Vec2 stoppedAt = w.soldierPosition(0);
    w.stepN(20);
    CHECK(w.soldierPosition(0) == stoppedAt); // ...and stopped where it rallied
}

TEST_CASE("suppression: casualties frighten their own side within 15 m, without a threat") {
    const GameplayGrid g = openGrid();
    World w({.seed = 85, .data = &tables(), .grid = &g});
    const Vec2 at = GameplayGrid::cellCentre(64, 64);
    w.submit(spawn(0, at, Frail));                // 0: dies to the first hit
    w.submit(spawn(0, at + Vec2{0, 10}, Dummy));  // 1: same side, 10 m
    w.submit(spawn(0, at + Vec2{0, 20}, Dummy));  // 2: same side, 20 m
    w.submit(spawn(1, at + Vec2{4, 0}, Shooter)); // 3: no suppression points per shot
    w.submit(spawn(1, at + Vec2{4, 10}, Dummy));  // 4: enemy side, near the dead man
    w.step();
    for (std::uint32_t i = 0; i < 5; ++i)
        WorldTestAccess::place(w, i, w.soldierPosition(i)); // goals = positions: nobody wanders
    bool killed = false;
    while (!killed && w.tick() < 400) {
        w.step();
        for (const auto& e : w.events())
            killed |= e.type == CombatEventType::Kill && e.target == 0;
    }
    REQUIRE(killed);
    CHECK(w.soldierSuppression(1) == doctest::Approx(10));
    CHECK(w.soldierLastSuppressedTick(1) == w.tick() - 1);
    CHECK_FALSE(w.soldierLastThreat(1)); // casualty points set no threat
    CHECK(w.soldierSuppression(2) == 0);
    CHECK(w.soldierSuppression(4) == 0);
}

TEST_CASE("suppression: near misses stay on the target's side; vehicles are not suppressed") {
    const GameplayGrid g = openGrid();
    World w({.seed = 85, .data = &tables(), .grid = &g});
    const Vec2 at = GameplayGrid::cellCentre(64, 64);
    const Vec2 spots[] = {at, at + Vec2{3, 0}, at + Vec2{0, -3}, at + Vec2{-100, 0}};
    w.submit(spawn(0, spots[0], Tank));      // 0: target, not suppressible
    w.submit(spawn(0, spots[1], Dummy));     // 1: its side, 3 m behind it (further from the gunner)
    w.submit(spawn(1, spots[2], Dummy));     // 2: the shooter's side, 3 m from the target
    w.submit(spawn(1, spots[3], Gunner, 1)); // 3
    w.stepN(2);
    for (std::uint32_t i = 0; i < 4; ++i)
        WorldTestAccess::place(w, i, spots[i]);
    // Soldier 2 spotted the tank at tick 0, so the gunner already fired once, from its jittered spawn.
    const Scalar before = w.soldierSuppression(1);
    int shots = 0;
    for (int t = 0; t < 30; ++t) {
        w.step();
        for (const auto& e : w.events())
            shots += e.type == CombatEventType::Shot && e.target == 0;
    }
    REQUIRE(shots > 0);
    CHECK(w.soldierSuppression(0) == 0);
    CHECK(w.soldierSuppressionState(0) == SuppressionState::None);
    CHECK(w.soldierSuppression(1) - before == doctest::Approx(1.5 * shots));
    CHECK(w.soldierSuppression(2) == 0);
}

TEST_CASE("suppression: a suppressed soldier walks at 0.75 speed and a pinned one is easier to miss") {
    const GameplayGrid g = openGrid();
    World w({.seed = 85, .data = &tables(), .grid = &g});
    const Vec2 at = GameplayGrid::cellCentre(64, 64);
    w.submit(spawn(0, at, Dummy));
    w.step();
    WorldTestAccess::place(w, 0, at);
    Command move;
    move.tick = w.tick();
    move.type = CommandType::Move;
    move.target = at + Vec2{0, 50};
    w.submit(move);
    WorldTestAccess::setSuppression(w, 0, 30, SuppressionState::Suppressed, w.tick(), std::nullopt);
    w.step(); // the order lands, and the soldier takes its first step
    const Scalar y0 = w.soldierPosition(0).y;
    w.step();
    CHECK(w.soldierPosition(0).y - y0 == doctest::Approx(2.2 / 20 * 0.75));

    // Spotting posture: a stationary dummy is seen at 400 x 0.6 = 240 m, a pinned one at 400 x 0.4 = 160 m.
    auto seen = [&](bool pinned) {
        World v({.seed = 85, .data = &tables(), .grid = &g});
        v.submit(spawn(0, GameplayGrid::cellCentre(10, 64), Dummy));
        v.submit(spawn(1, GameplayGrid::cellCentre(110, 64), Dummy)); // 200 m east
        v.step();
        WorldTestAccess::place(v, 0, GameplayGrid::cellCentre(10, 64));
        WorldTestAccess::place(v, 1, GameplayGrid::cellCentre(110, 64));
        if (pinned)
            WorldTestAccess::setSuppression(v, 0, 70, SuppressionState::Pinned, v.tick(), std::nullopt);
        // Past tick 0's sighting (memory 60 ticks) to the spotting tick 100. A pinned soldier stays pinned:
        // it decays from tick 41 and is still above pinned.exit (45) at tick 100.
        v.stepN(100);
        CHECK(v.soldierSuppressionState(0) == (pinned ? SuppressionState::Pinned : SuppressionState::None));
        return v.spottedBy(1, 0);
    };
    CHECK(seen(false));
    CHECK_FALSE(seen(true));
}

TEST_CASE("suppression: a firefight with suppression replays exactly") {
    const GameplayGrid g = openGrid();
    World a({.seed = 7, .data = &tables(), .grid = &g});
    for (int i = 0; i < 4; ++i) {
        a.submit(spawn(0, GameplayGrid::cellCentre(20 + 4 * i, 60), Rifleman));
        a.submit(spawn(1, GameplayGrid::cellCentre(20 + 4 * i, 100), Gunner));
    }
    a.stepN(600);
    bool anySuppressed = false;
    for (std::uint32_t i = 0; i < a.soldierCount(); ++i)
        anySuppressed |= a.soldierLastSuppressedTick(i) != kNeverTick;
    CHECK(anySuppressed);
    const World b = World::fromReplay(a.replay(), a.tick(), {.data = &tables(), .grid = &g});
    CHECK(a.stateHash() == b.stateHash());
}

// #143: the fall-back goes through the pathfinder. Walled in on every side, the breaking squad finds no way
// out: it halts, and the MoveFailed event comes out in the same step() as SquadBroken (events() is cleared
// only at the start of step(); the fall-back is ordered in tick step 7 and its path searched in step 8).
TEST_CASE("suppression: a squad that breaks inside a closed ring halts with MoveFailed") {
    auto grid = GameplayGrid::create(128, 128);
    REQUIRE(grid);
    for (std::uint32_t i = 54; i <= 74; ++i) {
        grid->setFeature(i, 54, Feature::Building);
        grid->setFeature(i, 74, Feature::Building);
        grid->setFeature(54, i, Feature::Building);
        grid->setFeature(74, i, Feature::Building);
    }
    TerrainRules rules = openRules();
    rules.featureMultiplier[static_cast<std::size_t>(Feature::Building)].fill(Scalar(0));
    grid->rebuildCosts(rules);
    const GameplayGrid& g = *grid;
    World w({.seed = 143, .data = &tables(), .grid = &g});
    const Vec2 home = GameplayGrid::cellCentre(64, 64);
    w.submit(spawn(0, home, FourMan)); // soldiers 0-3, squad 0
    w.step();
    for (std::uint32_t i = 0; i < 4; ++i)
        WorldTestAccess::setSuppression(w, i, 85, SuppressionState::Pinned, w.tick(), home + Vec2{100, 0});
    w.step();
    bool broke = false, failed = false;
    for (const auto& e : w.events()) {
        broke |= e.type == CombatEventType::SquadBroken && e.squad == 0;
        failed |= e.type == CombatEventType::MoveFailed && e.squad == 0;
    }
    CHECK(broke);
    CHECK(failed);
    CHECK(w.squads()[0].broken);
    CHECK_FALSE(w.squads()[0].moving);
    w.step();
    for (const auto& e : w.events())
        CHECK(e.type != CombatEventType::MoveFailed); // reported once
}
