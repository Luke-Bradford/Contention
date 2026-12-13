// Basic direct fire (#12): target acquisition, hit rolls, penetration, casualties and the event stream.

#include <doctest/doctest.h>

#include <string>

#include "simcore/data.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

// Weapon and unit rows written for the tests, so each rule is checked in isolation from balance changes.
const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "sure,Sure Rifle,small_arms,400,60,1.0,1.0,1,0,0,1\n"   // 0: always hits
    "blank,Blank Rifle,small_arms,400,60,0.0,0.0,1,0,0,1\n" // 1: never hits
    "lmg,Test LMG,mg,600,180,1.0,1.0,4,0,0,1\n"             // 2
    "gun,Test Gun,cannon,3000,8,1.0,1.0,10,26,12,9\n"       // 3
    "mortar,Test Mortar,he,5000,15,0.0,0.0,20,0,3,6\n"      // 4: indirect
    "half,Half Rifle,small_arms,400,60,1.0,0.0,1,0,0,1\n";  // 5: 100% -> 0% over range

const char* kUnits = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                     "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
                     "sure1,a,Sure,infantry,rifle,1,1,6,5,0,0,0,0,sure,1,x,foot\n"       // 0
                     "blank1,a,Blank,infantry,rifle,1,1,6,5,0,0,0,0,blank,1,x,foot\n"    // 1
                     "squad,a,Squad,infantry,rifle,9,1,6,5,0,0,0,0,sure;lmg,1,x,foot\n"  // 2
                     "tank,a,Tank,mbt,mbt,1,10,65,45,22,8,4,2,gun,1,x,tracked\n"         // 3
                     "uav,a,UAV,drone,uav,1,1,120,120,0,0,0,0,,1,x,air\n"                // 4
                     "mortar,a,Mortar,infantry,mortar,1,1,5,4,0,0,0,0,mortar,1,x,foot\n" // 5
                     "half1,a,Half,infantry,rifle,1,1,6,5,0,0,0,0,half,1,x,foot\n"       // 6
                     "target,a,Target,infantry,rifle,1,3,6,5,0,0,0,0,,1,x,foot\n";       // 7: unarmed, 3 hp

enum : std::uint32_t { Sure, Blank, SquadT, Tank, Uav, MortarT, Half, Target };

const DataTables& tables() {
    static const DataTables t = [] {
        DataLoadResult r;
        parseTestFormations(r);
        parseWeaponsCsv(kWeapons, "w", r);
        parseUnitsCsv(kUnits, "u", r);
        parseTestMobility(r);
        REQUIRE(r.ok());
        return r.tables;
    }();
    return t;
}

Command spawn(PlayerId p, Vec2 at, std::uint32_t unitType, Tick t = 0) {
    Command c;
    c.tick = t;
    c.player = p;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.unitType = unitType;
    return c;
}

int countEvents(const World& w, CombatEventType type) {
    int n = 0;
    for (const auto& e : w.events())
        n += e.type == type;
    return n;
}

// Spawns place soldiers with up to 1 m of seeded jitter; tests place squads far enough apart that it
// does not matter, and read positions back rather than assuming them.
World world(std::uint64_t seed = 1) {
    return World({.seed = seed, .data = &tables()});
}

} // namespace

TEST_CASE("combat: worlds without data never fight") {
    World w({.seed = 1, .formations = &testFormations()});
    Command a = spawn(0, {0, 0}, kNoUnitType), b = spawn(1, {5, 0}, kNoUnitType);
    a.count = b.count = 4;
    w.submit(a);
    w.submit(b);
    w.stepN(50);
    CHECK(w.events().empty());
    for (std::uint32_t i = 0; i < w.soldierCount(); ++i)
        CHECK(w.soldierAlive(i));
}

TEST_CASE("combat: fire is simultaneous, so two sure shots trade kills") {
    World w = world();
    w.submit(spawn(0, {0, 0}, Sure));
    w.submit(spawn(1, {100, 0}, Sure));
    w.step();
    CHECK(countEvents(w, CombatEventType::Shot) == 2);
    CHECK(countEvents(w, CombatEventType::Hit) == 2);
    CHECK(countEvents(w, CombatEventType::Kill) == 2);
    CHECK_FALSE(w.soldierAlive(0));
    CHECK_FALSE(w.soldierAlive(1));
    w.stepN(40);
    CHECK(w.events().empty()); // the dead do not shoot
}

TEST_CASE("combat: out of range means no shots") {
    World w = world();
    w.submit(spawn(0, {0, 0}, Sure));
    w.submit(spawn(1, {420, 0}, Sure)); // 400 m rifle, 1 m jitter at most each
    w.stepN(30);
    CHECK(w.soldierTarget(0) == kNoTarget);
    CHECK(w.soldierAlive(0));
    CHECK(w.soldierAlive(1));
}

TEST_CASE("combat: rate of fire spaces shots and misses do no damage") {
    World w = world();
    w.submit(spawn(0, {0, 0}, Blank));
    w.submit(spawn(1, {100, 0}, Target));
    int shots = 0, hits = 0;
    for (int t = 0; t < 100; ++t) {
        w.step();
        shots += countEvents(w, CombatEventType::Shot);
        hits += countEvents(w, CombatEventType::Hit);
    }
    CHECK(shots == 5); // 60 rounds/min at 20 ticks/s: one shot every 20 ticks, from tick 0
    CHECK(hits == 0);
    CHECK(w.soldierHp(1) == doctest::Approx(3));
}

TEST_CASE("combat: hit chance falls from acc_short to acc_long over range") {
    // 100% at 0 m, 0% at 400 m: at ~300 m about a quarter of shots hit.
    int hits = 0, shots = 0;
    for (std::uint64_t seed = 1; seed <= 40; ++seed) {
        World w = world(seed);
        w.submit(spawn(0, {0, 0}, Half));
        w.submit(spawn(1, {300, 0}, Target));
        for (int t = 0; t < 200; ++t) {
            w.step();
            shots += countEvents(w, CombatEventType::Shot);
            hits += countEvents(w, CombatEventType::Hit);
            if (!w.soldierAlive(1)) break;
        }
    }
    REQUIRE(shots > 100);
    const double rate = double(hits) / shots;
    CHECK(rate > 0.15);
    CHECK(rate < 0.35);
}

TEST_CASE("combat: damage adds up until hp runs out, then one kill event") {
    World w = world();
    w.submit(spawn(0, {0, 0}, Sure));
    w.submit(spawn(1, {100, 0}, Target)); // 3 hp, 1 damage a hit, a shot every 20 ticks
    int kills = 0;
    for (int t = 0; t < 120; ++t) {
        w.step();
        kills += countEvents(w, CombatEventType::Kill);
        if (t == 0) CHECK(w.soldierHp(1) == doctest::Approx(2));
    }
    CHECK_FALSE(w.soldierAlive(1));
    CHECK(kills == 1);
    CHECK(w.soldierTarget(0) == kNoTarget); // no one left to shoot
}

TEST_CASE("combat: armour stops weapons that cannot penetrate it") {
    World w = world();
    w.submit(spawn(0, {0, 0}, Sure));   // rifle: 0 pen against 22 front armour
    w.submit(spawn(1, {300, 0}, Tank)); // 26 KE pen against 0 armour
    w.step();
    CHECK(countEvents(w, CombatEventType::Hit) == 2);
    CHECK(w.soldierHp(1) == doctest::Approx(10)); // the rifle hit bounced
    CHECK_FALSE(w.soldierAlive(0));
}

TEST_CASE("combat: nearest enemy first; allies, air units and the dead are skipped") {
    World w = world();
    w.submit(spawn(0, {0, 0}, Blank));    // 0: shooter, never hits so nothing changes
    w.submit(spawn(0, {50, 0}, Target));  // 1: ally, closest
    w.submit(spawn(1, {80, 0}, Uav));     // 2: enemy drone, closer than 3
    w.submit(spawn(1, {200, 0}, Target)); // 3: nearest valid enemy
    w.submit(spawn(1, {300, 0}, Target)); // 4
    w.step();
    CHECK(w.soldierTarget(0) == 3);
}

TEST_CASE("combat: indirect weapons do not take direct shots") {
    World w = world();
    w.submit(spawn(0, {0, 0}, MortarT));
    w.submit(spawn(1, {100, 0}, Target));
    w.stepN(50);
    CHECK(w.events().empty());
    CHECK(w.soldierTarget(0) == kNoTarget);
}

TEST_CASE("combat: typed squads take size, hp and weapons from the unit row") {
    World w = world();
    w.submit(spawn(0, {0, 0}, SquadT));
    w.submit(spawn(0, {0, 100}, Tank));
    w.step();
    REQUIRE(w.soldierCount() == 10);
    for (std::uint32_t i = 0; i < 8; ++i)
        CHECK(w.soldierWeapon(i) == 0); // sure rifle
    CHECK(w.soldierWeapon(8) == 2);     // the last member carries the LMG
    CHECK(w.soldierWeapon(9) == 3);
    CHECK(w.soldierHp(9) == doctest::Approx(10));
    CHECK(w.soldierUnitType(9) == Tank);
}

TEST_CASE("combat: an unknown unit type is ignored") {
    World w = world();
    w.submit(spawn(0, {0, 0}, 999));
    World untyped({.seed = 1, .formations = &testFormations()});
    untyped.submit(spawn(0, {0, 0}, Sure)); // typed spawn without data
    w.stepN(2);
    untyped.stepN(2);
    CHECK(w.soldierCount() == 0);
    CHECK(untyped.soldierCount() == 0);
}

TEST_CASE("combat: the dead stay where they fell") {
    World w = world();
    w.submit(spawn(0, {0, 0}, Sure));
    w.submit(spawn(1, {100, 0}, Target));
    Command move;
    move.tick = 1;
    move.player = 1;
    move.type = CommandType::Move;
    move.squad = 1;
    move.target = {100, 500};
    w.submit(move);
    w.stepN(45); // three hits kill it at tick 40
    REQUIRE_FALSE(w.soldierAlive(1));
    const Vec2 fell = w.soldierPosition(1);
    w.stepN(100);
    CHECK(w.soldierPosition(1) == fell);
}

TEST_CASE("combat: battles replay exactly and record the data they ran on") {
    auto battle = [](World& w) {
        for (std::uint32_t k = 0; k < 6; ++k) {
            w.submit(spawn(0, {Scalar(k) * 30, 0}, k % 2 ? SquadT : Half));
            w.submit(spawn(1, {Scalar(k) * 30, 250}, k % 2 ? Half : SquadT));
        }
    };
    World live = world(42);
    battle(live);
    live.stepN(600);
    CHECK(live.replay().dataHash == tables().contentHash());
    const World again = World::fromReplay(live.replay(), live.tick(), {.data = &tables()});
    CHECK(again.stateHash() == live.stateHash());

    int dead = 0;
    for (std::uint32_t i = 0; i < live.soldierCount(); ++i)
        dead += !live.soldierAlive(i);
    CHECK(dead > 0); // the battle actually happened
}

#ifdef CONTENTION_DATA_DIR
TEST_CASE("combat: real data, two rifle squads at 250 m fight it out deterministically") {
    const auto r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    const auto adc = r.tables.unitIndex("adc_rifle_squad");
    const auto edp = r.tables.unitIndex("edp_rifle_squad");
    REQUIRE(adc);
    REQUIRE(edp);
    auto run = [&] {
        // #821: seed 7 and 8 see no kill in two minutes with the tight shipped squads; seeds 1-6 all do.
        World w({.seed = 1, .data = &r.tables});
        w.submit(spawn(0, {0, 0}, *adc));
        w.submit(spawn(1, {0, 250}, *edp));
        w.stepN(20 * 120); // two minutes
        return w;
    };
    const World a = run(), b = run();
    CHECK(a.stateHash() == b.stateHash());
    int deadA = 0, deadB = 0;
    for (std::uint32_t i = 0; i < a.soldierCount(); ++i)
        (a.soldierOwner(i) == 0 ? deadA : deadB) += !a.soldierAlive(i);
    CHECK(deadA + deadB > 0);
}
#endif
