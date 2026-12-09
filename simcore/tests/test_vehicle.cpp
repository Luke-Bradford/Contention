// Kinematic vehicle movement (#13): acceleration, braking, tracked pivot, wheeled turn radius, path
// following, and vehicles driving as one-member squads in the World.

#include <doctest/doctest.h>

#include <cmath>
#include <limits>
#include <string>
#include <vector>

#include "simcore/data.h"
#include "simcore/vehicle.h"
#include "simcore/world.h"

using namespace simcore;

namespace {

ChassisParams tracked() {
    return {.maxSpeed = Scalar(12), .accel = Scalar(1.2), .decel = Scalar(4), .turnRate = Scalar(0.5236)};
}
ChassisParams wheeled() {
    return {.maxSpeed = Scalar(20), .accel = Scalar(1.8), .decel = Scalar(5), .minTurnRadius = Scalar(9)};
}

Scalar angleBetween(Vec2 a, Vec2 b) {
    const Scalar c = a.x * b.x + a.y * b.y;
    return std::acos(std::min(Scalar(1), std::max(Scalar(-1), c))); // tests only: not sim maths
}

// Drives until the vehicle reports arrival; returns the ticks taken, or -1 after `limit`.
int driveTo(VehicleState& v, const ChassisParams& c, Vec2 goal, int limit = 4000) {
    for (int t = 1; t <= limit; ++t)
        if (stepVehicle(v, c, goal, true, Scalar(1))) return t;
    return -1;
}

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "rifle,Rifle,small_arms,400,60,0.5,0.5,1,0,0,1\n";
const char* kUnits = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                     "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class\n"
                     "tank,a,Tank,mbt,mbt,1,10,65,36,22,8,4,2,,1,x\n"         // 0: tracked, 10 m/s
                     "truck,a,Truck,truck,logistics,1,4,90,54,0,0,0,0,,1,x\n" // 1: wheeled, 15 m/s
                     "squad,a,Squad,infantry,rifle,4,1,6,5,0,0,0,0,,1,x\n";   // 2: on foot
enum : std::uint32_t { TankT, TruckT, SquadT };

const DataTables& tables() {
    static const DataTables t = [] {
        DataLoadResult r;
        parseWeaponsCsv(kWeapons, "w", r);
        parseUnitsCsv(kUnits, "u", r);
        REQUIRE(r.ok());
        return r.tables;
    }();
    return t;
}

Command spawn(Vec2 at, std::uint32_t unitType) {
    Command c;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.unitType = unitType;
    return c;
}

Command order(CommandType type, Tick t, std::uint32_t squad, Vec2 to = {}) {
    Command c;
    c.tick = t;
    c.type = type;
    c.squad = squad;
    c.target = to;
    return c;
}

} // namespace

TEST_CASE("vehicle: class to mobility (interim map until #79)") {
    CHECK(vehicleMobility(UnitClass::Mbt) == Mobility::Tracked);
    CHECK(vehicleMobility(UnitClass::Ifv) == Mobility::Tracked);
    CHECK(vehicleMobility(UnitClass::Truck) == Mobility::Wheeled);
    CHECK(vehicleMobility(UnitClass::Apc) == Mobility::Wheeled);
    CHECK_FALSE(vehicleMobility(UnitClass::Infantry).has_value());
    CHECK_FALSE(vehicleMobility(UnitClass::Helicopter).has_value());
    CHECK_FALSE(vehicleMobility(UnitClass::Drone).has_value());
}

TEST_CASE("vehicle: accelerates to top speed, never beyond") {
    VehicleState v;
    const ChassisParams c = tracked();
    for (int i = 0; i < 20; ++i) // one second
        stepVehicle(v, c, {0, 1000}, true, 1);
    CHECK(v.speed == doctest::Approx(1.2).epsilon(0.001));
    for (int i = 0; i < 400; ++i) {
        stepVehicle(v, c, {0, 1000}, true, 1);
        CHECK(v.speed <= c.maxSpeed);
    }
    CHECK(v.speed == c.maxSpeed);
    CHECK(v.heading == Vec2{0, 1});
}

TEST_CASE("vehicle: brakes to a halt on the goal, not past it") {
    VehicleState v;
    const ChassisParams c = tracked();
    const int ticks = driveTo(v, c, {0, 200});
    REQUIRE(ticks > 0);
    CHECK(v.speed == 0);
    CHECK(length(v.pos - Vec2{0, 200}) <= 1);
    CHECK(v.pos.y <= 200); // braked short of it, never overshot
    // Parked: further steps do nothing.
    const VehicleState parked = v;
    CHECK(stepVehicle(v, c, {0, 200}, true, 1));
    CHECK(v.pos == parked.pos);
    CHECK(v.heading == parked.heading);
}

TEST_CASE("vehicle: stopping distance is v^2 / 2a") {
    CHECK(stoppingDistance(10, tracked()) == doctest::Approx(12.5));
    CHECK(stoppingDistance(0, wheeled()) == 0);
}

TEST_CASE("vehicle: an invalid chassis stands still instead of dividing by zero") {
    CHECK(chassisValid(tracked()));
    CHECK(chassisValid(wheeled()));
    ChassisParams noBrakes = tracked();
    noBrakes.decel = 0;
    ChassisParams noTurn = wheeled();
    noTurn.minTurnRadius = 0; // and turnRate 0: cannot steer at all
    // #96: numbers that are not finite, each alone (NaN fails a comparison; infinity would pass one), and a
    // negative turn rate hiding behind a radius.
    const Scalar nan = std::numeric_limits<Scalar>::quiet_NaN(),
                 inf = std::numeric_limits<Scalar>::infinity();
    ChassisParams nanAccel = tracked(), infAccel = tracked(), infDecel = tracked(), infSpeed = tracked(),
                  infTurn = tracked(), infRadius = wheeled(), nanPivot = tracked(), backTurn = wheeled();
    nanAccel.accel = nan;
    infAccel.accel = inf;
    infDecel.decel = inf;
    infSpeed.maxSpeed = inf;
    infTurn.turnRate = inf;
    infRadius.minTurnRadius = inf;
    nanPivot.pivotCos = nan;
    backTurn.turnRate = -1;
    for (const ChassisParams& c : {ChassisParams{}, noBrakes, noTurn, nanAccel, infAccel, infDecel, infSpeed,
                                   infTurn, infRadius, nanPivot, backTurn}) {
        CHECK_FALSE(chassisValid(c));
        CHECK(stoppingDistance(10, c) == 0);
        VehicleState v{.pos = {1, 2}, .heading = {0, 1}, .speed = 5};
        CHECK_FALSE(stepVehicle(v, c, {50, 50}, true, 1));
        CHECK(v.pos == Vec2{1, 2});
        CHECK(v.heading == Vec2{0, 1});
        CHECK(v.speed == 0);
    }
}

TEST_CASE("vehicle: a tracked vehicle pivots in place toward a goal behind it") {
    VehicleState v; // facing north at the origin, at rest
    const ChassisParams c = tracked();
    const Vec2 goal{0, -100};
    Vec2 before = v.heading;
    int pivotTicks = 0;
    while (angleBetween(v.heading, {0, -1}) > Scalar(0.7854)) { // until within 45 degrees
        stepVehicle(v, c, goal, true, 1);
        CHECK(v.pos == Vec2{0, 0}); // turns on the spot
        CHECK(v.speed == 0);
        // Never faster than the turn rate.
        CHECK(angleBetween(before, v.heading) <= c.turnRate * kTickSeconds + Scalar(1e-4));
        before = v.heading;
        REQUIRE(++pivotTicks < 200);
    }
    // 135 degrees at 30 deg/s is 4.5 s = 90 ticks.
    CHECK(pivotTicks == doctest::Approx(90).epsilon(0.03));
    CHECK(driveTo(v, c, goal) > 0);
    CHECK(length(v.pos - goal) <= 1);
}

TEST_CASE("vehicle: a wheeled vehicle cannot turn at rest and never turns tighter than its radius") {
    VehicleState v;
    const ChassisParams c = wheeled();
    const Vec2 goal{-60, 0}; // due west, 90 degrees left
    for (int i = 0; i < 600; ++i) {
        const VehicleState prev = v;
        if (stepVehicle(v, c, goal, true, 1)) break;
        const Scalar moved = length(v.pos - prev.pos);
        // Yaw this tick <= distance rolled / radius (curvature limit), with float slack.
        CHECK(angleBetween(prev.heading, v.heading) <= moved / c.minTurnRadius + Scalar(1e-3));
    }
    CHECK(v.speed == 0);
    CHECK(length(v.pos - goal) <= 1);
}

TEST_CASE("vehicle: a goal inside the wheeled turning circle is looped back to, not orbited") {
    VehicleState v;
    const ChassisParams c = wheeled();
    const Vec2 goal{4, 2}; // 4 m right, 2 m ahead: well inside a 9 m turning circle
    const int ticks = driveTo(v, c, goal);
    REQUIRE(ticks > 0);
    CHECK(length(v.pos - goal) <= 1);
}

TEST_CASE("vehicle: both chassis reach goals in every direction and at every range") {
    for (const ChassisParams& c : {tracked(), wheeled()}) {
        for (int dir = 0; dir < 32; ++dir) {
            for (Scalar range :
                 {Scalar(1.5), Scalar(3), Scalar(7), Scalar(15), Scalar(19), Scalar(40), Scalar(200)}) {
                CAPTURE(dir);
                CAPTURE(range);
                CAPTURE(c.minTurnRadius);
                const Scalar a = Scalar(dir) * Scalar(0.19635); // 11.25 degree steps (test setup only)
                const Vec2 goal{std::sin(a) * range, std::cos(a) * range};
                VehicleState v;
                // Bounded: no orbiting. 200 m from rest is ~25 s; a loop-back adds ~15 s.
                const int ticks = driveTo(v, c, goal, 1200);
                CHECK(ticks > 0);
                CHECK(length(v.pos - goal) <= 1);
                CHECK(std::abs(length(v.heading) - 1) < Scalar(1e-4));
            }
        }
    }
}

TEST_CASE("vehicle: follows a path through its waypoints and stops on the last") {
    const std::vector<Vec2> path{{0, 50}, {50, 50}, {50, 100}};
    for (const ChassisParams& c : {tracked(), wheeled()}) {
        VehicleState v;
        std::size_t next = 0;
        Scalar closestToCorner = 1e9f;
        int t = 0;
        while (next < path.size() && ++t < 4000) {
            next = followPath(v, c, path, next, Scalar(10), Scalar(1));
            closestToCorner = std::min(closestToCorner, length(v.pos - path[1]));
        }
        CHECK(next == path.size());
        CHECK(length(v.pos - path.back()) <= 1);
        CHECK(closestToCorner < Scalar(15)); // went via the corner, not straight to the end
    }
}

TEST_CASE("world: a tank squad has one member, its leader, and drives with heading and speed") {
    World w({.seed = 1, .data = &tables()});
    w.submit(spawn({0, 0}, TankT));
    w.submit(order(CommandType::Move, 1, 0, {100, 0})); // due east: needs a pivot first
    w.step();
    const Squad& s = w.squads()[0];
    REQUIRE(s.members.size() == 1);
    const std::uint32_t tank = s.members[0];
    CHECK(s.leader == tank);
    CHECK(w.soldierIsVehicle(tank));
    CHECK(w.soldierHeading(tank) == Vec2{0, 1});
    const Vec2 start = w.soldierPosition(tank);
    w.stepN(20);
    CHECK(w.soldierPosition(tank) == start); // still pivoting
    CHECK(w.soldierHeading(tank).x > 0);
    w.stepN(2000);
    CHECK_FALSE(w.squads()[0].moving);
    CHECK(w.soldierSpeed(tank) == 0);
    CHECK(length(w.soldierPosition(tank) - Vec2{100, 0}) <= 1);
    CHECK(w.soldierHeading(tank).x == doctest::Approx(1).epsilon(0.01));
}

TEST_CASE("world: a Stop brakes a vehicle to rest ahead, instead of stopping dead") {
    World w({.seed = 1, .data = &tables()});
    w.submit(spawn({0, 0}, TruckT));
    w.submit(order(CommandType::Move, 1, 0, {0, 1000}));
    w.submit(order(CommandType::Stop, 200, 0));
    w.stepN(200);
    const std::uint32_t truck = w.squads()[0].members[0];
    const Scalar speed = w.soldierSpeed(truck);
    REQUIRE(speed > 10);
    const Vec2 at = w.soldierPosition(truck);
    w.stepN(200);
    CHECK(w.soldierSpeed(truck) == 0);
    const Scalar rolled = length(w.soldierPosition(truck) - at);
    // Comes to rest where full braking from the Stop takes it (v^2 / 2a), give or take the first tick.
    CHECK(std::abs(rolled - stoppingDistance(speed, WorldConfig{}.wheeled)) < Scalar(0.6));
    CHECK_FALSE(w.squads()[0].moving);
}

// #96: this config used to build a World whose tank "arrived" at once (atGoal() counted a chassis it could
// not drive as there). Now the World is refused: no tank, no finished move, and the caller can see why.
TEST_CASE("world: a config with an invalid chassis is refused, so no vehicle silently 'arrives' (#96)") {
    WorldConfig cfg{.seed = 1, .data = &tables()};
    cfg.tracked.turnRate = 0; // a tracked chassis that cannot steer
    CHECK(worldConfigError(cfg).find("WorldConfig::tracked") != std::string::npos);
    CHECK_FALSE(World::create(cfg).has_value());
    World w(cfg);
    w.submit(spawn({0, 0}, TankT));
    w.submit(order(CommandType::Move, 1, 0, {50, 50}));
    w.stepN(5);
    CHECK(w.soldierCount() == 0);
    CHECK(w.squads().empty());
    CHECK(w.tick() == 0);
}

TEST_CASE("world: infantry keep walking as before, with no heading or speed") {
    World w({.seed = 1, .data = &tables()});
    w.submit(spawn({0, 0}, SquadT));
    w.submit(order(CommandType::Move, 1, 0, {30, 0}));
    w.stepN(800);
    for (auto m : w.squads()[0].members) {
        CHECK_FALSE(w.soldierIsVehicle(m));
        CHECK(w.soldierSpeed(m) == 0);
        CHECK(w.soldierHeading(m) == Vec2{0, 1});
    }
    CHECK_FALSE(w.squads()[0].moving);
}

TEST_CASE("world: vehicle movement is deterministic and in the state hash") {
    auto run = [](Tick stopAt) {
        World w({.seed = 9, .data = &tables()});
        w.submit(spawn({0, 0}, TankT));
        w.submit(spawn({20, 0}, TruckT));
        w.submit(order(CommandType::Move, 1, 0, {-40, -60}));
        w.submit(order(CommandType::Move, 1, 1, {90, 30}));
        w.stepN(stopAt);
        return w.stateHash();
    };
    CHECK(run(300) == run(300));
    CHECK(run(300) != run(301));
}
