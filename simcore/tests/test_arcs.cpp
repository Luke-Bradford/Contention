// Firing arcs, vehicle half (#928, S-ARC-1; docs/design/arcs.md 4, 9 and 13). T-ARC-1..4, 11 and 12, the
// loader, the reads, the determinism and snapshot checks. Unit and weapon rows are written here (with the
// real ids, so the real `arcs` block of the repository's combat_rules.json applies); the rules are that file.
// "Spotted" is forced by the test, as arcs.md 13 says.

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <limits>
#include <optional>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/snapshot.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "cannon_120,120mm smoothbore,cannon,3000,8,0.80,0.55,10,26,12,9\n"
    "cannon_125,125mm smoothbore,cannon,3000,8,0.75,0.50,10,24,12,9\n"
    "hmg_127,H-12 HMG,mg,1500,150,0.22,0.06,8,3,0,2\n"
    "rifle_556,AR-5 assault rifle,small_arms,400,60,0.35,0.08,1,0,0,1\n";

// The vehicle rows carry the real ids of arcs.turrets; hp is huge so nothing dies. `target` is an unarmed
// man who cannot be hurt, `unlisted` a tracked vehicle the arcs block does not name.
const char* kUnits =
    "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
    "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
    "adc_mbt,adc,Ardent,mbt,mbt,1,1000000,68,48,24,8,4,2,cannon_120,760,x,tracked\n"      // 0
    "edp_mbt,edp,Kordan,mbt,mbt,1,1000000,60,42,20,7,3,2,cannon_125,620,x,tracked\n"      // 1
    "adc_ltv,adc,Vigil,truck,ltv,1,1000000,110,70,2,1,1,0,hmg_127,90,x,wheeled\n"         // 2
    "target,edp,Target,infantry,rifle,1,1000000,6,5,0,0,0,0,,1,x,foot\n"                  // 3
    "plain_tank,adc,Plain,mbt,mbt,1,1000000,68,48,24,8,4,2,cannon_120,1,x,tracked\n"      // 4
    "plain_truck,adc,Truck,truck,logistics,1,1000000,90,54,0,0,0,0,hmg_127,1,x,wheeled\n" // 5
    "adc_rifle,adc,Rifle,infantry,rifle,1,1000000,6,5,0,0,0,0,rifle_556,1,x,foot\n"       // 6
    "adc_target,adc,Target,infantry,rifle,1,1000000,6,5,0,0,0,0,,1,x,foot\n";             // 7
enum : std::uint32_t { AdcMbt, EdpMbt, AdcLtv, TargetT, PlainTank, PlainTruck, AdcRifle, AdcTarget };

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

DataTables makeTables() {
    DataLoadResult r;
    parseTestFormations(r);
    parseWeaponsCsv(kWeapons, "w", r);
    parseUnitsCsv(kUnits, "u", r);
    parseTestMobility(r);
    parseCombatRulesJson(repoCombatRules(), "combat_rules.json", r);
    REQUIRE(r.ok());
    return r.tables;
}

const DataTables& tables() {
    static const DataTables t = makeTables();
    return t;
}

const GameplayGrid& openGrid() {
    static const GameplayGrid g = [] {
        auto grid = GameplayGrid::create(256, 256);
        REQUIRE(grid);
        grid->rebuildCosts(openRules());
        return *grid;
    }();
    return g;
}

Command spawn(PlayerId p, Vec2 at, std::uint32_t unitType) {
    Command c;
    c.player = p;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.unitType = unitType;
    return c;
}

Command order(CommandType type, std::uint32_t squad, Tick tick, Vec2 at = {}, PlayerId player = 0) {
    Command c;
    c.tick = tick;
    c.player = player;
    c.type = type;
    c.squad = squad;
    c.target = at;
    return c;
}

constexpr Scalar kDeg = Scalar(3.14159265358979) / Scalar(180);

// The unit vector `deg` degrees clockwise of north.
Vec2 bearing(double deg) {
    const double r = deg * 3.14159265358979323846 / 180.0;
    return {Scalar(std::sin(r)), Scalar(std::cos(r))};
}

// Two vectors equal to float noise (acos of a dot product cannot resolve below about 0.03 degrees).
bool near(Vec2 a, Vec2 b, Scalar tol = Scalar(1e-4)) {
    return length(a - b) <= tol;
}

// The angle between two unit vectors, degrees.
double angleDeg(Vec2 a, Vec2 b) {
    const double d = std::clamp(double(a.x) * b.x + double(a.y) * b.y, -1.0, 1.0);
    return std::acos(d) * 180.0 / 3.14159265358979323846;
}

// One-soldier squads (index = squad = soldier = the order given), spawned and put at their exact positions
// (spawns jitter by up to 1 m). Player 0 owns every unit whose faction is adc, player 1 the rest, so a
// target is an enemy. The weapons of the vehicles are taken away until go(): nothing picks a target, and no
// gun moves, while the test sets its state up. After this the world is at tick 1.
struct Rig {
    World w;
    std::vector<std::uint32_t> armed; // soldier -> its weapon, restored by go()

    Rig(std::initializer_list<std::pair<Vec2, std::uint32_t>> units, const DataTables& data = tables(),
        std::uint32_t seed = 1)
        : w({.seed = seed, .data = &data, .grid = &openGrid()}) {
        for (const auto& [at, type] : units)
            w.submit(spawn(data.units[type].faction == "adc" ? 0 : 1, at, type));
        w.step();
        std::uint32_t i = 0;
        for (const auto& [at, type] : units) {
            WorldTestAccess::place(w, i, at);
            armed.push_back(w.soldierWeapon(i));
            WorldTestAccess::setWeapon(w, i, kNoWeapon);
            // The spawn step may already have laid a gun and fired: start every test from rest.
            WorldTestAccess::setCooldown(w, i, 0);
            if (w.soldierGunYaw(i)) WorldTestAccess::setGunYaw(w, i, w.soldierHeading(i));
            ++i;
        }
    }
    void go() {
        for (std::uint32_t i = 0; i < armed.size(); ++i)
            WorldTestAccess::setWeapon(w, i, armed[i]);
    }
    // One step with both sides spotting everything (forced before the step).
    void step() {
        for (PlayerId side : {PlayerId(0), PlayerId(1)})
            for (std::uint32_t i = 0; i < w.soldierCount(); ++i)
                WorldTestAccess::forceSpotted(w, side, i);
        w.step();
    }
};

int countOf(const World& w, CombatEventType type, std::uint32_t who = kNoSoldier) {
    int n = 0;
    for (const auto& e : w.events())
        if (e.type == type) n += who == kNoSoldier || e.shooter == who || e.squad == who;
    return n;
}

// The number of the step (1 = the first) on which soldier `shooter` first fires; 0 if none within `limit`.
int firstShotStep(Rig& r, std::uint32_t shooter, int limit) {
    for (int n = 1; n <= limit; ++n) {
        r.step();
        for (const auto& e : r.w.events())
            if (e.type == CombatEventType::Shot && e.shooter == shooter) return n;
    }
    return 0;
}

} // namespace

TEST_CASE("arcs: the block loads, its cosines are exact to the series and it is in the content hash") {
    const ArcRules& a = tables().combat->arcs;
    REQUIRE(a.enabled);
    REQUIRE(a.turrets.size() == 8);
    CHECK(a.turret("adc_mbt")->traverseDegs == Scalar(40));
    // 40 deg/s x pi/180 x 0.05 = 0.034907 rad a tick (arcs.md 4.1 step 2).
    CHECK(a.turret("adc_mbt")->stepRad == doctest::Approx(0.0349066).epsilon(1e-5));
    CHECK(a.turret("edp_mbt")->stepRad == doctest::Approx(0.0261799).epsilon(1e-5));
    REQUIRE(a.teams.size() == 4);
    const TeamArc* mg = a.team("adc_mg_team");
    REQUIRE(mg);
    CHECK(mg->arcDeg == Scalar(90));
    CHECK(mg->cosHalfArc == doctest::Approx(0.70710678).epsilon(1e-5)); // cos 45
    CHECK(a.team("adc_at_team")->cosHalfArc == Scalar(-1));             // 360: half 180, -cos(0)
    CHECK(a.team("edp_at_team")->setupS == Scalar(15));
    REQUIRE(a.mortars.size() == 3);
    CHECK(a.mortars[0].cosLayHalf == doctest::Approx(0.9659258).epsilon(1e-5)); // cos 15
    CHECK(a.aiRefaceS == Scalar(10));

    DataTables changed = tables();
    changed.combat->arcs.turrets[0].traverseDegs = Scalar(41);
    CHECK(changed.contentHash() != tables().contentHash());
    changed = tables();
    changed.combat->arcs.teams[0].arcDeg = Scalar(100);
    CHECK(changed.contentHash() != tables().contentHash());
    changed = tables();
    changed.combat->arcs.enabled = false;
    CHECK(changed.contentHash() != tables().contentHash()); // absent block = main's hash, present = moves
}

TEST_CASE("arcs: half-angles above 90 degrees use the supplementary cosine") {
    std::string text = repoCombatRules();
    const auto at = text.find("\"arc_deg\": 90");
    REQUIRE(at != std::string::npos);
    text.replace(at, 13, "\"arc_deg\": 240"); // half 120: cos = -0.5
    DataLoadResult r;
    parseTestFormations(r);
    parseCombatRulesJson(text, "combat_rules.json", r);
    REQUIRE(r.ok());
    CHECK(r.tables.combat->arcs.teams[0].cosHalfArc == doctest::Approx(-0.5).epsilon(1e-5));
}

TEST_CASE("arcs: a malformed block is a load error") {
    const std::string text = repoCombatRules();
    const auto bad = [&](const std::string& from, const std::string& to) {
        CAPTURE(from);
        CAPTURE(to);
        std::string t = text;
        const auto at = t.find(from);
        REQUIRE(at != std::string::npos);
        t.replace(at, from.size(), to);
        DataLoadResult r;
        parseTestFormations(r);
        parseCombatRulesJson(t, "combat_rules.json", r);
        CHECK_FALSE(r.ok());
        CHECK_FALSE(r.tables.combat);
    };
    bad("\"adc_ltv\": {\"traverse_degs\": 60}", "\"adc_ltv\": {\"traverse_degs\": 0}");
    bad("\"adc_ltv\": {\"traverse_degs\": 60}", "\"adc_ltv\": {\"traverse_degs\": 361}");
    bad("\"adc_ltv\": {\"traverse_degs\": 60}", "\"adc_ltv\": {\"traverse_degs\": 60, \"extra\": 1}");
    bad("\"ai_reface_s\": 10", "\"ai_reface_s\": 0");
    bad("\"lay_half_deg\": 15}", "\"lay_half_deg\": 181}");
    bad("\"weapons\": [\"gpmg_762\"], \"arc_deg\": 90",
        "\"weapons\": [\"gpmg_762\", \"gpmg_762\"], \"arc_deg\": 90");
    bad("\"arc_deg\": 90, \"setup_s\": 15", "\"arc_deg\": 90, \"setup_s\": 121");
}

TEST_CASE("arcs: T-ARC-1 a gun swings to a target 135 degrees off at its traverse rate") {
    // The first Shot comes on the 68th tick (Ardent, 2 degrees a tick), the 90th (Kordan, 1.5 degrees).
    const Vec2 foe{300 + 200 * Scalar(0.70710678), 300 - 200 * Scalar(0.70710678)}; // (441.42, 158.58)
    {
        Rig r({{{300, 300}, AdcMbt}, {foe, TargetT}});
        r.go();
        const int shot = firstShotStep(r, 0, 300);
        CAPTURE(shot);
        CHECK(shot >= 67);
        CHECK(shot <= 69);
    }
    {
        Rig r({{{300, 300}, EdpMbt}, {foe, AdcTarget}});
        r.go();
        const int shot = firstShotStep(r, 0, 300);
        CAPTURE(shot);
        CHECK(shot >= 89);
        CHECK(shot <= 91);
    }
    {
        // The gun already within a step of the bearing: the first tick.
        Rig r({{{300, 300}, AdcMbt}, {foe, TargetT}});
        WorldTestAccess::setGunYaw(r.w, 0, bearing(134));
        r.go();
        CHECK(firstShotStep(r, 0, 300) == 1);
    }
}

TEST_CASE("arcs: a gun that has not arrived keeps its target and fires the tick it snaps, cooldown at zero") {
    const Vec2 foe{300 + 200 * Scalar(0.70710678), 300 - 200 * Scalar(0.70710678)};
    Rig r({{{300, 300}, AdcMbt}, {foe, TargetT}});
    r.go();
    for (int n = 1; n <= 66; ++n) {
        r.step();
        CHECK(countOf(r.w, CombatEventType::Shot, 0) == 0);
        CHECK(r.w.soldierTarget(0) == 1);
    }
    // After 66 steps the gun has turned 132 degrees: 3 degrees short, more than one step of 2.
    CHECK(angleDeg(*r.w.soldierGunYaw(0), bearing(135)) == doctest::Approx(3.0).epsilon(0.01));
    r.step(); // 134: within one step of the bearing at the start of the 68th tick
    CHECK(countOf(r.w, CombatEventType::Shot, 0) == 0);
    r.step(); // the 68th tick: snaps and fires, the cooldown being 0
    CHECK(countOf(r.w, CombatEventType::Shot, 0) == 1);
    CHECK(near(*r.w.soldierGunYaw(0), bearing(135), Scalar(1e-6)));
}

TEST_CASE("arcs: T-ARC-2 a wheeled listed vehicle takes Face: its gun turns, its hull does not") {
    Rig r({{{300, 300}, AdcLtv}});
    r.go();
    r.step();
    REQUIRE(r.w.soldierHeading(0) == Vec2{0, 1});
    CHECK_FALSE(r.w.soldierGuard(0));
    const Vec2 at = r.w.soldierPosition(0);
    r.w.submit(order(CommandType::Face, 0, r.w.tick(), {400, 300}));
    int arrived = 0;
    for (int n = 1; n <= 60; ++n) {
        r.step();
        if (n == 1) {
            CHECK(countOf(r.w, CombatEventType::OrderDropped) == 0);
            REQUIRE(r.w.soldierGuard(0));
            CHECK(near(*r.w.soldierGuard(0), {1, 0}));
        }
        if (!arrived && near(*r.w.soldierGunYaw(0), {1, 0})) arrived = n;
    }
    CAPTURE(arrived);
    CHECK(arrived >= 29);
    CHECK(arrived <= 31);
    CHECK(near(r.w.soldierHeading(0), {0, 1}, Scalar(1e-6)));
    CHECK(r.w.soldierPosition(0) == at);
    CHECK_FALSE(r.w.squads()[0].moving);
    CHECK(r.w.squads()[0].heading == Vec2{0, 1});
}

TEST_CASE("arcs: T-ARC-2 an unlisted wheeled vehicle still drops Face, and has no gun yaw") {
    Rig r({{{300, 300}, PlainTruck}, {{300, 300}, AdcLtv}});
    REQUIRE_FALSE(r.w.soldierGunYaw(0));
    REQUIRE_FALSE(r.w.soldierGuard(0));
    r.w.submit(order(CommandType::Face, 0, r.w.tick(), {400, 300}));
    r.step();
    CHECK(countOf(r.w, CombatEventType::OrderDropped, 0) == 1);
    CHECK_FALSE(r.w.soldierGuard(0));
    CHECK(r.w.soldierHeading(0) == Vec2{0, 1});

    // The listed LTV with its row removed from the data behaves the same way.
    DataTables data = tables();
    auto& turrets = data.combat->arcs.turrets;
    turrets.erase(std::remove_if(turrets.begin(), turrets.end(),
                                 [](const TurretArc& t) { return t.unit == "adc_ltv"; }),
                  turrets.end());
    Rig u({{{300, 300}, AdcLtv}}, data);
    u.w.submit(order(CommandType::Face, 0, u.w.tick(), {400, 300}));
    u.step();
    CHECK(countOf(u.w, CombatEventType::OrderDropped, 0) == 1);
    CHECK_FALSE(u.w.soldierGunYaw(0));
}

TEST_CASE("arcs: Face refusals stand for a wheeled listed vehicle") {
    Rig r({{{300, 300}, AdcLtv}});
    r.w.submit(order(CommandType::Face, 0, r.w.tick(), {300.2f, 300})); // within arriveRadius
    r.w.submit(order(CommandType::Face, 0, r.w.tick(), {-5, 300}));     // off the map
    r.w.submit(order(CommandType::Face, 0, r.w.tick(), {std::numeric_limits<Scalar>::infinity(), 300}));
    r.step();
    CHECK(countOf(r.w, CombatEventType::OrderDropped, 0) == 3);
    CHECK_FALSE(r.w.soldierGuard(0));
}

TEST_CASE("arcs: T-ARC-3 Move puts the guard back to the hull and the gun follows it") {
    Rig r({{{300, 300}, AdcLtv}});
    r.go();
    r.w.submit(order(CommandType::Face, 0, r.w.tick(), {400, 300}));
    for (int n = 0; n < 40; ++n)
        r.step();
    REQUIRE(r.w.soldierGuard(0));
    REQUIRE(near(*r.w.soldierGunYaw(0), {1, 0}));
    Command m = order(CommandType::Move, 0, r.w.tick(), {300, 400});
    m.pace = MovePace::Normal;
    r.w.submit(m);
    r.step();
    CHECK_FALSE(r.w.soldierGuard(0));
    // 90 degrees back at 3 degrees a tick: north again within 31 ticks, then it follows the hull.
    for (int n = 0; n < 40; ++n)
        r.step();
    CHECK(angleDeg(*r.w.soldierGunYaw(0), r.w.soldierHeading(0)) < 1.5);
}

TEST_CASE("arcs: Move with a final heading sets the guard to it; Mount, Dismount and FallBack clear it") {
    Rig r({{{300, 300}, AdcLtv}});
    r.go();
    Command m = order(CommandType::Move, 0, r.w.tick(), {300, 400});
    m.pace = MovePace::Normal;
    m.finalHeading = {1, 0};
    r.w.submit(m);
    r.step();
    REQUIRE(r.w.soldierGuard(0));
    CHECK(near(*r.w.soldierGuard(0), {1, 0}));
    // A Move without one resets it to the hull.
    m.finalHeading = {0, 0};
    m.tick = r.w.tick();
    r.w.submit(m);
    r.step();
    CHECK_FALSE(r.w.soldierGuard(0));
    // FallBack clears a guard set by Face.
    r.w.submit(order(CommandType::Stop, 0, r.w.tick()));
    r.w.submit(order(CommandType::Face, 0, r.w.tick() + 1, {400, 300}));
    r.step();
    r.step();
    REQUIRE(r.w.soldierGuard(0));
    r.w.submit(order(CommandType::FallBack, 0, r.w.tick()));
    r.step();
    CHECK_FALSE(r.w.soldierGuard(0));
}

TEST_CASE("arcs: an accepted Mount or Dismount hands the carrier's gun back to its hull") {
    // The shipped data: adc_apc is a listed wheeled carrier with 9 seats, adc_rifle_squad a 9-man rider.
    DataLoadResult data = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(data.ok());
    const std::uint32_t apc = *data.tables.unitIndex("adc_apc");
    const std::uint32_t squad = *data.tables.unitIndex("adc_rifle_squad");
    World w({.seed = 1, .data = &data.tables});
    w.submit(spawn(0, {100, 100}, apc));
    w.submit(spawn(0, {100, 90}, squad));
    w.step();
    const auto face = [&] {
        w.submit(order(CommandType::Face, 0, w.tick(), {200, 100}));
        w.step();
        REQUIRE(w.soldierGuard(0));
    };
    face();
    Command mount = order(CommandType::Mount, 1, w.tick());
    mount.targetSquad = 0;
    mount.pace = MovePace::Normal;
    w.submit(mount);
    w.step();
    CHECK_FALSE(w.soldierGuard(0)); // an accepted Mount
    REQUIRE(w.squads()[1].mountState != MountState::None);

    // A Mount the rules refuse (4.1 rule 5: this squad is already mounting that carrier) leaves the guard.
    face();
    mount.tick = w.tick();
    w.submit(mount);
    w.step();
    CHECK(countOf(w, CombatEventType::OrderDropped, 1) == 1);
    CHECK(w.soldierGuard(0));

    w.submit(order(CommandType::Dismount, 1, w.tick())); // the rider squad is released
    w.step();
    CHECK_FALSE(w.soldierGuard(0));

    // A refused order leaves it: a Dismount to a carrier nobody is mounted on is dropped.
    face();
    w.submit(order(CommandType::Dismount, 0, w.tick())); // the carrier, no squad mounted on it
    w.step();
    CHECK(countOf(w, CombatEventType::OrderDropped, 0) == 1);
    CHECK(w.soldierGuard(0));
}

TEST_CASE("arcs: a refused Move leaves the guard as it is") {
    Rig r({{{300, 300}, AdcLtv}, {{320, 300}, AdcLtv}});
    r.w.submit(order(CommandType::Face, 0, r.w.tick(), {400, 300}));
    r.w.submit(order(CommandType::Face, 1, r.w.tick(), {400, 300}));
    r.step();
    REQUIRE(r.w.soldierGuard(0));
    REQUIRE(r.w.soldierGuard(1));
    Command nan = order(CommandType::Move, 0, r.w.tick(), {std::numeric_limits<Scalar>::quiet_NaN(), 300});
    nan.pace = MovePace::Normal;
    r.w.submit(nan);
    // An immobilised vehicle's Move is dropped (vehicles.md 8.5) and must not clear its guard either.
    WorldTestAccess::setVehicleDamage(r.w, 1, true, false, 0);
    Command stuck = order(CommandType::Move, 1, r.w.tick(), {300, 400});
    stuck.pace = MovePace::Normal;
    r.w.submit(stuck);
    r.step();
    CHECK(countOf(r.w, CombatEventType::OrderDropped, 0) == 1);
    CHECK(countOf(r.w, CombatEventType::OrderDropped, 1) == 1);
    CHECK(r.w.soldierGuard(0));
    CHECK(r.w.soldierGuard(1));
}

TEST_CASE("arcs: with guard hull the gun lands exactly on the hull heading of the last tick") {
    // The fire gate compares the gun with its desired bearing exactly: turnToward() returns that bearing
    // itself within one step. The hull of a Kordan pivots 1 degree a tick, the gun may turn 1.5, so each
    // tick the gun is the hull heading as it stood at the end of the tick before.
    Rig r({{{300, 300}, EdpMbt}});
    r.go();
    Command m = order(CommandType::Move, 0, r.w.tick(), {400, 300}, 1);
    m.pace = MovePace::Normal;
    r.w.submit(m);
    Vec2 hullBefore = r.w.soldierHeading(0);
    int turning = 0;
    for (int n = 0; n < 60; ++n) {
        r.step();
        CHECK(*r.w.soldierGunYaw(0) == hullBefore);
        if (!(r.w.soldierHeading(0) == hullBefore)) ++turning;
        hullBefore = r.w.soldierHeading(0);
    }
    CHECK(turning >= 30); // the hull really was swinging round while the gun kept up
}

TEST_CASE("arcs: Stop, Engage and SetFireMode leave the guard as it is") {
    Rig r({{{300, 300}, AdcLtv}, {{300, 900}, TargetT}});
    r.w.submit(order(CommandType::Face, 0, r.w.tick(), {400, 300}));
    r.step();
    REQUIRE(r.w.soldierGuard(0));
    r.w.submit(order(CommandType::Stop, 0, r.w.tick()));
    Command f = order(CommandType::SetFireMode, 0, r.w.tick());
    f.fireMode = FireMode::HoldFire;
    r.w.submit(f);
    r.step();
    CHECK(r.w.soldierGuard(0));
}

TEST_CASE("arcs: T-ARC-4 the gun and the hull turn apart; the gun is a world bearing") {
    Rig r({{{300, 300}, EdpMbt}});
    r.go();
    r.step();
    const Vec2 east{1, 0};
    r.w.submit(order(CommandType::Face, 0, r.w.tick(), {400, 300}, 1));
    int gunEast = 0, hullEast = 0;
    for (int n = 1; n <= 120; ++n) {
        r.step();
        if (!gunEast && near(*r.w.soldierGunYaw(0), east)) {
            gunEast = n;
            const double hullAngle = angleDeg(r.w.soldierHeading(0), {0, 1});
            CAPTURE(hullAngle);
            CHECK(hullAngle > 55.0);
            CHECK(hullAngle < 65.0);
        }
        if (!hullEast && near(r.w.soldierHeading(0), east)) hullEast = n;
        if (gunEast) CHECK(near(*r.w.soldierGunYaw(0), east)); // stays east while the hull turns
    }
    CAPTURE(gunEast);
    CAPTURE(hullEast);
    CHECK(gunEast >= 59);
    CHECK(gunEast <= 61);
    CHECK(hullEast >= 89);
    CHECK(hullEast <= 91);
}

TEST_CASE("arcs: with guard hull the gun follows the hull heading while the vehicle drives") {
    Rig r({{{300, 300}, EdpMbt}});
    r.go();
    r.step();
    r.w.submit(order(CommandType::Face, 0, r.w.tick(), {400, 300}, 1)); // hull pivots, guard east
    for (int n = 0; n < 5; ++n)
        r.step();
    // A Move resets the guard to the hull (a Stop would leave it, arcs.md 4.2) and the tank drives off.
    Command m = order(CommandType::Move, 0, r.w.tick(), {300, 500}, 1);
    m.pace = MovePace::Normal;
    r.w.submit(m);
    r.step();
    CHECK_FALSE(r.w.soldierGuard(0));
    for (int n = 0; n < 200; ++n)
        r.step();
    CHECK(angleDeg(*r.w.soldierGunYaw(0), r.w.soldierHeading(0)) < 1.6);
}

TEST_CASE("arcs: T-ARC-12 a disarmed vehicle's gun is frozen") {
    Rig r({{{300, 300}, AdcMbt}, {{400, 300}, TargetT}}); // the target is 90 degrees off
    r.go();
    WorldTestAccess::setVehicleDamage(r.w, 0, false, true, 0);
    const Vec2 yaw = *r.w.soldierGunYaw(0);
    for (int n = 0; n < 100; ++n) {
        r.step();
        CHECK(*r.w.soldierGunYaw(0) == yaw);
    }
    CHECK(countOf(r.w, CombatEventType::Shot, 0) == 0);
}

TEST_CASE("arcs: a dead vehicle's gun is frozen") {
    Rig r({{{300, 300}, AdcMbt}, {{400, 300}, TargetT}});
    r.go();
    r.step();
    const Vec2 yaw = *r.w.soldierGunYaw(0);
    WorldTestAccess::kill(r.w, 0);
    for (int n = 0; n < 50; ++n)
        r.step();
    CHECK(*r.w.soldierGunYaw(0) == yaw);
}

TEST_CASE("arcs: an immobilised vehicle's gun still slews") {
    Rig r({{{300, 300}, AdcMbt}, {{400, 300}, TargetT}});
    r.go();
    WorldTestAccess::setVehicleDamage(r.w, 0, true, false, 0);
    for (int n = 0; n < 60; ++n)
        r.step();
    CHECK(near(*r.w.soldierGunYaw(0), {1, 0}));
}

TEST_CASE("arcs: spawn gives the gun the spawn heading and the guard hull") {
    World w({.seed = 1, .data = &tables(), .grid = &openGrid()});
    Command c = spawn(0, {300, 300}, AdcMbt);
    c.heading = {1, 0};
    w.submit(c);
    w.submit(spawn(0, {320, 300}, AdcRifle));
    w.step();
    REQUIRE(w.soldierGunYaw(0));
    CHECK(*w.soldierGunYaw(0) == Vec2{1, 0});
    CHECK(*w.soldierGunYaw(0) == w.soldierHeading(0));
    CHECK_FALSE(w.soldierGuard(0));
    CHECK_FALSE(w.soldierGunYaw(1)); // infantry have no gun
    CHECK_FALSE(w.soldierGuard(1));
}

TEST_CASE("arcs: T-ARC-11 an unlisted vehicle fires at once all round, with or without the block") {
    // The same fight with the arcs block on and with it removed: the plain tank is unlisted, so every
    // position, target and event is the same (the state hashes differ only by the data hash).
    const auto run = [&](const DataTables& data) {
        Rig r({{{300, 300}, PlainTank}, {{150, 300}, TargetT}, {{300, 300}, PlainTruck}}, data);
        r.go();
        std::vector<int> shots;
        for (int n = 0; n < 200; ++n) {
            r.step();
            shots.push_back(countOf(r.w, CombatEventType::Shot));
        }
        return std::pair{shots, r.w.soldierPosition(0)};
    };
    DataTables none = tables();
    none.combat->arcs = ArcRules{};
    const auto withArcs = run(tables());
    const auto without = run(none);
    CHECK(withArcs == without);
    CHECK(withArcs.first[0] >= 1); // fires on the first tick, the target 180 degrees behind
}

TEST_CASE("arcs: unitArc reads the row of a unit type") {
    Rig r({{{300, 300}, AdcMbt}});
    const UnitArc mbt = r.w.unitArc(AdcMbt);
    CHECK(mbt.kind == UnitArc::Kind::Turret);
    CHECK(mbt.traverseDegs == Scalar(40));
    CHECK(r.w.unitArc(EdpMbt).traverseDegs == Scalar(30));
    CHECK(r.w.unitArc(PlainTank).kind == UnitArc::Kind::None);
    CHECK(r.w.unitArc(9999).kind == UnitArc::Kind::None);
    DataTables none = tables();
    none.combat->arcs = ArcRules{};
    World w({.seed = 1, .data = &none, .grid = &openGrid()});
    CHECK(w.unitArc(AdcMbt).kind == UnitArc::Kind::None);
}

TEST_CASE("arcs: determinism and the snapshot carry the gun and the guard") {
    const auto build = [&](World& w) {
        w.submit(spawn(0, {300, 300}, AdcMbt));
        w.submit(spawn(0, {320, 300}, AdcLtv));
        w.submit(spawn(1, {441, 158}, TargetT));
        w.submit(spawn(1, {300, 420}, EdpMbt));
        w.submit(order(CommandType::Face, 1, 3, {400, 300}));
    };
    const WorldConfig cfg{.seed = 7, .data = &tables(), .grid = &openGrid()};
    World a(cfg), b(cfg);
    build(a);
    build(b);
    a.stepN(90);
    b.stepN(90);
    CHECK(a.stateHash() == b.stateHash());

    const auto bytes = a.saveSnapshot(); // mid-turn: both guns are on the move
    const auto loaded = World::loadSnapshot(bytes, cfg);
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == a.stateHash());
    for (std::uint32_t i = 0; i < a.soldierCount(); ++i) {
        CHECK(loaded->soldierGunYaw(i) == a.soldierGunYaw(i));
        CHECK(loaded->soldierGuard(i) == a.soldierGuard(i));
    }
    a.stepN(300);
    auto c = World::loadSnapshot(bytes, cfg);
    REQUIRE(c);
    c->stepN(300);
    CHECK(c->stateHash() == a.stateHash());
}

TEST_CASE("arcs: the gun yaw and the guard are in the state hash, for listed vehicles only") {
    const WorldConfig cfg{.seed = 1, .data = &tables(), .grid = &openGrid()};
    World a(cfg), b(cfg);
    for (World* w : {&a, &b}) {
        w->submit(spawn(0, {300, 300}, AdcMbt));
        w->submit(spawn(0, {320, 300}, PlainTank));
        w->step();
    }
    CHECK(a.stateHash() == b.stateHash());
    WorldTestAccess::setGunYaw(b, 0, bearing(10));
    CHECK(a.stateHash() != b.stateHash());
    WorldTestAccess::setGunYaw(b, 0, *a.soldierGunYaw(0));
    CHECK(a.stateHash() == b.stateHash());
    WorldTestAccess::setGunYaw(b, 1, bearing(10)); // an unlisted tank has no gun to hash
    CHECK(a.stateHash() == b.stateHash());
}

TEST_CASE("arcs: a save of any spawn heading loads: spawnHeading() always gives a unit vector") {
    // A soldier's gun yaw is his spawn heading until a gun turns it, and a save requires it to be a unit
    // vector (snapshot.cpp), so every heading a SpawnSquad can carry must come out as one.
    const WorldConfig cfg{.seed = 1, .data = &tables(), .grid = &openGrid()};
    World w(cfg);
    const Scalar nan = std::numeric_limits<Scalar>::quiet_NaN();
    const Scalar inf = std::numeric_limits<Scalar>::infinity();
    const std::vector<Vec2> headings = {{0, 0},      {3, 4},         {nan, 1}, {1, inf},
                                        {1e-38f, 0}, {1e30f, 1e30f}, {-1, 0}};
    Vec2 at{20, 20};
    for (const Vec2 h : headings) {
        for (const std::uint32_t type : {AdcMbt, AdcRifle, PlainTruck}) {
            Command c = spawn(0, at, type);
            c.heading = h;
            w.submit(c);
            at.x += 8;
        }
        at = {20, at.y + 8};
    }
    w.step();
    for (std::uint32_t i = 0; i < w.soldierCount(); ++i) {
        const Vec2 g = w.soldierHeading(i);
        CHECK(std::abs(g.x * g.x + g.y * g.y - 1) < 1e-5);
    }
    const auto loaded = World::loadSnapshot(w.saveSnapshot(), cfg);
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == w.stateHash());
}

TEST_CASE("arcs: a save with a guard on a soldier with no gun is refused") {
    const WorldConfig cfg{.seed = 1, .data = &tables(), .grid = &openGrid()};
    World w(cfg);
    w.submit(spawn(0, {300, 300}, AdcMbt));
    w.submit(spawn(0, {320, 300}, AdcRifle));
    w.step();
    REQUIRE(World::loadSnapshot(w.saveSnapshot(), cfg));
    WorldTestAccess::setGuard(w, 1, {1, 0}); // an infantryman
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), cfg));
}
