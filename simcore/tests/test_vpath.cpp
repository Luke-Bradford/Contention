// Vehicles on paths: docs/design/vehicles.md 9.4-9.8 (rules V2-V5), tests T-VPATH-5 .. 13 of 9.10 (#547,
// #162). T-VPATH-1 .. 4 (rule V1 and the map 01 gateways, #161) are in test_map.cpp.
#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <limits>
#include <optional>
#include <vector>

#include "simcore/command.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/snapshot.h"
#include "simcore/types.h"
#include "simcore/vehicle.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const Scalar kInf = std::numeric_limits<Scalar>::infinity();
const Scalar kNaN = std::numeric_limits<Scalar>::quiet_NaN();

const DataTables& realData() {
    static const DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    return r.tables;
}

const GameplayGrid& map01() {
    static const MapLoadResult r = loadMapFile(
        std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/map.json", realData().terrain);
    REQUIRE(r.ok());
    return r.map->grid;
}

// The chassis of vehicles.md 9.10: the shipped wheeled row with a 70 km/h top speed, and the tracked row at
// 48 km/h. Read from the data, so a balance change moves these tests' inputs with it.
ChassisParams truck() {
    ChassisParams c = realData().chassis[std::size_t(Mobility::Wheeled)];
    c.maxSpeed = Scalar(70) / Scalar(3.6);
    return c;
}
ChassisParams tank() {
    ChassisParams c = realData().chassis[std::size_t(Mobility::Tracked)];
    c.maxSpeed = Scalar(48) / Scalar(3.6);
    return c;
}

// A 64 x 64-cell grid with the shipped rules; `build` sets features before the costs are built.
template <typename F> GameplayGrid grid64(F build) {
    auto g = GameplayGrid::create(64, 64);
    REQUIRE(g.has_value());
    build(*g);
    g->rebuildCosts(realData().terrain);
    return *g;
}
GameplayGrid openGrid64() {
    return grid64([](GameplayGrid&) {});
}

bool blockedCell(const GameplayGrid& g, std::int64_t x, std::int64_t y, Mobility m) {
    return !g.inBounds(x, y) || !g.passable(std::uint32_t(x), std::uint32_t(y), m);
}
bool blockedAt(const GameplayGrid& g, Vec2 p, Mobility m) {
    const CellXY c = cellOf(p);
    return blockedCell(g, c.x, c.y, m);
}

// Distance in metres from p to the nearest cell blocked for m (vehicles.md 9.1: impassable, or outside the
// map), looking 8 cells round; 16 if none is that near.
Scalar clearance(const GameplayGrid& g, Vec2 p, Mobility m) {
    const CellXY c = cellOf(p);
    Scalar best = 16;
    for (std::int64_t y = std::int64_t(c.y) - 8; y <= std::int64_t(c.y) + 8; ++y)
        for (std::int64_t x = std::int64_t(c.x) - 8; x <= std::int64_t(c.x) + 8; ++x) {
            if (!blockedCell(g, x, y, m)) continue;
            const Scalar x0 = Scalar(x) * kCellSizeM, y0 = Scalar(y) * kCellSizeM;
            const Scalar dx = std::max({x0 - p.x, p.x - (x0 + kCellSizeM), Scalar(0)});
            const Scalar dy = std::max({y0 - p.y, p.y - (y0 + kCellSizeM), Scalar(0)});
            best = std::min(best, std::sqrt(dx * dx + dy * dy));
        }
    return best;
}

Command spawnUnit(const char* unit, Vec2 at, PlayerId p = 0) {
    const auto type = realData().unitIndex(unit);
    REQUIRE(type);
    Command c;
    c.player = p;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.unitType = *type;
    return c;
}
Command order(CommandType type, std::uint32_t squad, Vec2 to, Tick tick) {
    Command c;
    c.tick = tick;
    c.type = type;
    c.squad = squad;
    c.target = to;
    return c;
}

// One vehicle of `unit`, squad 0 and soldier 0, standing exactly at `at` with its nose along `heading`.
World parked(const GameplayGrid& g, const char* unit, Vec2 at, Vec2 heading = {0, 1}) {
    World w({.seed = 5, .data = &realData(), .grid = &g});
    w.submit(spawnUnit(unit, at));
    w.step();
    WorldTestAccess::place(w, 0, at);
    WorldTestAccess::setHeading(w, 0, heading);
    return w;
}

// What squad 0's vehicle did over a drive.
struct Trip {
    std::uint32_t ticks = 0;
    Scalar minClear = 16;         // nearest it came to a blocked cell
    Scalar minSpeed = 0;          // most negative speed (reversing)
    Scalar maxSpeedNear = 0;      // top |speed| within `nearM` of `near`
    std::uint32_t kturns = 0;     // K-turns started
    std::uint32_t kturnLegs = 0;  // highest leg number of any K-turn
    std::uint32_t backoffs = 0;   // back-off legs started
    std::uint32_t moveFailed = 0; // MoveFailed events
    Scalar maxX = -kInf;
    bool inBlocked = false; // its position was in a blocked cell at the end of a tick
};

// Steps until squad 0 stops moving, at most maxTicks.
Trip drive(World& w, const GameplayGrid& g, Mobility m, std::uint32_t maxTicks, Vec2 near = {0, 0},
           Scalar nearM = -1) {
    Trip t;
    VehicleManoeuvre last = w.squads()[0].manoeuvre;
    do {
        w.step();
        ++t.ticks;
        const Squad& s = w.squads()[0];
        const Vec2 p = w.soldierPosition(0);
        const Scalar v = w.soldierSpeed(0);
        t.minClear = std::min(t.minClear, clearance(g, p, m));
        t.inBlocked = t.inBlocked || blockedAt(g, p, m);
        t.minSpeed = std::min(t.minSpeed, v);
        t.maxX = std::max(t.maxX, p.x);
        if (length(p - near) <= nearM) t.maxSpeedNear = std::max(t.maxSpeedNear, std::abs(v));
        if (s.manoeuvre != last) {
            t.kturns += s.manoeuvre == VehicleManoeuvre::KTurn;
            t.backoffs += s.manoeuvre == VehicleManoeuvre::BackOff;
        }
        if (s.manoeuvre == VehicleManoeuvre::KTurn)
            t.kturnLegs = std::max<std::uint32_t>(t.kturnLegs, s.manoeuvreLegs);
        last = s.manoeuvre;
        for (const CombatEvent& e : w.events())
            t.moveFailed += e.type == CombatEventType::MoveFailed;
    } while (w.squads()[0].moving && t.ticks < maxTicks);
    return t;
}

} // namespace

// --- Rule V2 (9.4) ---

TEST_CASE("T-VPATH-5: a wheeled vehicle turns at full lock toward a carrot inside its turning circle") {
    const ChassisParams c = truck();
    REQUIRE(c.accel == Scalar(1.5));
    REQUIRE(c.decel == Scalar(5));
    REQUIRE(c.minTurnRadius == Scalar(9));
    REQUIRE(c.maxLateralAccel == Scalar(3));
    // (4, 3) is ahead and to the right, on an arc of radius 3.125 m: well inside the 9 m circle.
    VehicleState v{.pos = {0, 0}, .heading = {0, 1}, .speed = 5};
    CHECK_FALSE(stepVehicle(v, c, {4, 3}, false, 1));
    CHECK(double(v.speed) == doctest::Approx(5.075).epsilon(1e-6));
    CHECK(std::abs(double(v.heading.x) - 0.028191) < 1e-4); // 5.075 x 0.05 / 9 rad to the right
    CHECK(std::abs(double(v.heading.y) - 0.999603) < 1e-4);
    CHECK(std::abs(double(v.pos.x) - 0.007153) < 1e-4);
    CHECK(std::abs(double(v.pos.y) - 0.253649) < 1e-4);
    // A goal to stop on is still driven past, straight on.
    VehicleState s{.pos = {0, 0}, .heading = {0, 1}, .speed = 5};
    CHECK_FALSE(stepVehicle(s, c, {4, 3}, true, 1));
    CHECK(s.heading == Vec2{0, 1});
    CHECK(s.pos.x == 0);
    CHECK(double(s.pos.y) == doctest::Approx(0.25375).epsilon(1e-6));
    // To the left it turns left, and a carrot behind is not this rule's (the loop-back plan keeps it).
    VehicleState l{.pos = {0, 0}, .heading = {0, 1}, .speed = 5};
    stepVehicle(l, c, {-4, 3}, false, 1);
    CHECK(std::abs(double(l.heading.x) + 0.028191) < 1e-4);
    VehicleState b{.pos = {0, 0}, .heading = {0, 1}, .speed = 5};
    stepVehicle(b, c, {2, -3}, false, 1);
    CHECK(b.heading == Vec2{0, 1}); // behind and inside the circle: drive on
}

// --- Rule V3 (9.5) ---

TEST_CASE("T-VPATH-6: corner radius and corner speed of the worked examples") {
    const ChassisParams w = truck(), t = tank();
    const Scalar W = 12;
    struct Row {
        std::vector<Vec2> path;
        std::size_t i;
        double radius, wheeled, tracked; // < 0: infinite
    };
    const Scalar d = Scalar(14.142136);
    for (const Row& r : {
             Row{{{0, -20}, {0, 0}, {20, 0}}, 1, 12.0, 6.0, 4.189},    // 90 degrees, both legs >= 12 m
             Row{{{0, -20}, {0, 0}, {d, d}}, 1, 28.971, 9.323, 9.323}, // 45 degrees
             Row{{{0, -20}, {0, 0}, {0, 20}}, 1, -1, -1, -1},          // straight on
             Row{{{0, -20}, {0, 0}, {0, -10}}, 1, 0.0, 5.196, 0.0},    // doubles back
             Row{{{0, -4}, {0, 0}, {20, 0}}, 1, 4.0, 5.196, 1.396},    // short leg in: radius floor on wheels
             Row{{{0, 0}, {0, 10}, {2, 12}, {2, 30}}, 1, 112.60, 18.38, 18.38}, // an A* staircase jog
             Row{{{0, 0}, {0, 10}, {2, 12}, {2, 30}}, 2, 127.80, 19.58, 19.58},
         }) {
        CAPTURE(r.radius);
        const Scalar R = cornerRadius(r.path, r.i, W);
        if (r.radius < 0) {
            CHECK(R == kInf);
            CHECK(cornerSpeed(w, R) == kInf);
            CHECK(cornerSpeed(t, R) == kInf);
            continue;
        }
        CHECK(std::abs(double(R) - r.radius) < 0.02);
        CHECK(std::abs(double(cornerSpeed(w, R)) - r.wheeled) < 5e-3);
        CHECK(std::abs(double(cornerSpeed(t, R)) - r.tracked) < 5e-3);
    }
    // The ends of a path are not corners, and a zero-length chord is none either.
    const std::vector<Vec2> corner{{0, -20}, {0, 0}, {20, 0}};
    CHECK(cornerRadius(corner, 0, W) == kInf);
    CHECK(cornerRadius(corner, 2, W) == kInf);
    CHECK(cornerRadius(corner, 7, W) == kInf);
    CHECK(cornerRadius(std::vector<Vec2>{{0, 0}, {0, 0}, {5, 0}}, 1, W) == kInf);
    // The chords follow the path: 12 m back along a path that bends on the way is not 12 m back in a line.
    const std::vector<Vec2> dogleg{{-6, -6}, {0, -6}, {0, 0}, {20, 0}};
    CHECK(double(cornerRadius(dogleg, 2, W)) ==
          doctest::Approx(std::sqrt(72.0) * (1 + 0.70710678) / 0.70710678).epsilon(1e-4));
    // No cornering limit (0, a chassis built by hand, #98): wheels have none; a tank keeps its turn rate.
    ChassisParams free = w;
    free.maxLateralAccel = 0;
    CHECK(cornerSpeed(free, 12) == kInf);
    free = t;
    free.maxLateralAccel = 0;
    CHECK(double(cornerSpeed(free, 12)) == doctest::Approx(double(t.turnRate) * 12));
    ChassisParams broken = w;
    broken.accel = 0;
    CHECK(cornerSpeed(broken, 12) == kInf);
}

TEST_CASE("T-VPATH-6: the approach cap lets a vehicle brake down to the corner speed one look-ahead early") {
    const ChassisParams w = truck();
    const CornerPlan plan{.windowM = 12, .lookaheadMinM = 6, .lookaheadS = Scalar(0.6)};
    const std::vector<Vec2> corner{{0, -60}, {0, 0}, {40, 0}};
    // 30, 20, 6 and 3 m before a 90 degree corner (corner speed 6.0, look-ahead 6 m at that speed).
    CHECK(double(cornerSpeedCap({0, -30}, w, corner, 1, plan)) == doctest::Approx(16.613).epsilon(1e-4));
    CHECK(double(cornerSpeedCap({0, -20}, w, corner, 1, plan)) == doctest::Approx(13.266).epsilon(1e-4));
    CHECK(double(cornerSpeedCap({0, -6}, w, corner, 1, plan)) == doctest::Approx(6.0).epsilon(1e-4));
    CHECK(double(cornerSpeedCap({0, -3}, w, corner, 1, plan)) == doctest::Approx(6.0).epsilon(1e-4));
    // Beyond reach (19.44^2 / 10 + 0.6 x 19.44 = 49.5 m) the corner does not count yet.
    CHECK(cornerSpeedCap({0, -55}, w, corner, 1, plan) == kInf);
    CHECK(cornerSpeedCap({0, -45}, w, corner, 1, plan) < kInf);
    // Past it (next is the last waypoint) there is nothing to slow for; nor on a 2-point path, nor straight
    // on.
    CHECK(cornerSpeedCap({5, 0}, w, corner, 2, plan) == kInf);
    CHECK(cornerSpeedCap({0, -5}, w, std::vector<Vec2>{{0, -60}, {0, 0}}, 1, plan) == kInf);
    CHECK(cornerSpeedCap({0, -5}, w, std::vector<Vec2>{{0, -60}, {0, 0}, {0, 40}}, 1, plan) == kInf);
    CHECK(cornerSpeedCap({0, -5}, w, corner, 3, plan) == kInf); // next past the end
    // Waypoint 0 is never a corner even when the vehicle still heads for it.
    CHECK(double(cornerSpeedCap({0, -70}, w, corner, 0, plan)) > 19.0);
    // Two corners: the lower cap wins, also when it is the farther one (a hairpin after a gentle bend).
    // The hairpin at (1, 20) is 28.02 m of path away: sqrt(27 + 10 x 22.02) = 15.72 m/s, while the 3 degree
    // bend at (0, 0) on the way gives a cap far above the truck's top speed.
    const std::vector<Vec2> two{{0, -60}, {0, 0}, {1, 20}, {1, 0}};
    CHECK(double(cornerSpeedCap({0, -8}, w, two, 1, plan)) == doctest::Approx(15.72).epsilon(1e-3));
    CHECK(cornerSpeedCap({0, -8}, w, std::vector<Vec2>{{0, -60}, {0, 0}, {1, 20}, {2, 40}}, 1, plan) >
          w.maxSpeed);
    // And the nearer one when that is lower: the same hairpin 40 m after a 90 degree corner.
    const std::vector<Vec2> near{{0, -60}, {0, 0}, {40, 0}, {40, -30}};
    CHECK(double(cornerSpeedCap({0, -20}, w, near, 1, plan)) == doctest::Approx(13.266).epsilon(1e-4));
    // pursuePath applies it: the same vehicle 20 m before the corner at 19 m/s brakes with the plan, and
    // speeds up without it.
    VehicleState a{.pos = {0, -20}, .heading = {0, 1}, .speed = 19}, b = a;
    pursuePath(a, w, corner, 1, 11.4f, 1, &plan);
    pursuePath(b, w, corner, 1, 11.4f, 1);
    CHECK(double(a.speed) == doctest::Approx(19 - 5 * 0.05));
    CHECK(b.speed > 19);
}

// --- Rules V4 and V5: the pure parts (9.1, 9.6) ---

TEST_CASE("vpath: a carrot is reachable when the arc through it is no tighter than the chassis turns") {
    const VehicleState v{.pos = {10, 10}, .heading = {0, 1}, .speed = 0};
    CHECK(carrotReachable(v, {10, 10}, 9));      // where it stands
    CHECK(carrotReachable(v, {10, 16}, 9));      // dead ahead
    CHECK_FALSE(carrotReachable(v, {10, 4}, 9)); // dead behind
    // The arc through (x, y) relative has curvature 2x / (x^2 + y^2): (9, 9) is exactly the 9 m circle.
    CHECK(carrotReachable(v, {19, 19}, 9));
    CHECK(carrotReachable(v, {1, 19}, 9));
    CHECK_FALSE(carrotReachable(v, {19, 18}, 9)); // (9, 8): an 8.06 m arc
    CHECK_FALSE(carrotReachable(v, {16, 10}, 9)); // abeam, 6 m: needs a 3 m radius
    CHECK(carrotReachable(v, {16, 10}, 3));
    CHECK_FALSE(carrotReachable(v, {16, Scalar(9.9)}, 3)); // just behind abeam: not ahead
    // No slack: 5% inside the circle is not reachable (stepVehicle's band is for a moving vehicle).
    CHECK_FALSE(carrotReachable(v, {10 + Scalar(8.8), 10 + Scalar(8.8)}, 9));
    CHECK(manoeuvreSide(v, {4, 12}) == 1);   // left
    CHECK(manoeuvreSide(v, {16, 12}) == -1); // right
    CHECK(manoeuvreSide(v, {10, 16}) == 1);  // dead ahead and dead behind: left
    CHECK(manoeuvreSide(v, {10, 4}) == 1);
}

TEST_CASE("vpath: a K-turn starts only standing, off the nose by more than 45 degrees, carrot unreachable") {
    const ChassisParams c = truck();
    REQUIRE(c.manoeuvreSpeed == Scalar(2));
    const auto at = [](Scalar speed) {
        return VehicleState{.pos = {0, 0}, .heading = {0, 1}, .speed = speed};
    };
    const Vec2 abeam{-6, 0}, behind{0, -6};
    CHECK(kturnStarts(at(0), c, abeam, false, Scalar(0.5), 1));
    CHECK(kturnStarts(at(0), c, behind, false, Scalar(0.5), 1));
    CHECK(kturnStarts(at(Scalar(0.5)), c, abeam, false, Scalar(0.5), 1));  // standing is <= 0.5 m/s
    CHECK(kturnStarts(at(Scalar(-0.5)), c, abeam, false, Scalar(0.5), 1)); // either way
    CHECK_FALSE(kturnStarts(at(Scalar(0.6)), c, abeam, false, Scalar(0.5), 1));
    CHECK_FALSE(kturnStarts(at(Scalar(-0.6)), c, abeam, false, Scalar(0.5), 1));
    CHECK(kturnWanted(at(Scalar(8)), c, abeam, false, 1)); // the same test without "standing"
    // 30 degrees off at 6 m: unreachable (needs a 6 m radius) but inside 45 degrees, so no K-turn.
    const Vec2 off30{3, Scalar(5.196152)};
    REQUIRE_FALSE(carrotReachable(at(0), off30, c.minTurnRadius));
    CHECK_FALSE(kturnStarts(at(0), c, off30, false, Scalar(0.5), 1));
    CHECK_FALSE(kturnWanted(at(0), c, off30, false, 1));
    // 46 degrees off does, 44 does not (cos 45 = 0.70710678).
    CHECK(kturnStarts(at(0), c, {Scalar(4.316), Scalar(4.168)}, false, Scalar(0.5), 1));
    CHECK_FALSE(kturnStarts(at(0), c, {Scalar(4.168), Scalar(4.316)}, false, Scalar(0.5), 1));
    // A reachable carrot never starts one, however far round: 40 m abeam is a 20 m arc... but not ahead.
    CHECK(kturnStarts(at(0), c, {-40, 0}, false, Scalar(0.5), 1) == !carrotReachable(at(0), {-40, 0}, 9));
    CHECK_FALSE(kturnStarts(at(0), c, {-30, 30}, false, Scalar(0.5), 1)); // 45 degrees, far: reachable
    // The last waypoint within the arrive radius is not turned round for.
    CHECK_FALSE(kturnStarts(at(0), c, {Scalar(-0.8), 0}, true, Scalar(0.5), 1));
    CHECK(kturnStarts(at(0), c, {Scalar(-0.8), 0}, false, Scalar(0.5), 1));
    CHECK(kturnStarts(at(0), c, {Scalar(-1.2), 0}, true, Scalar(0.5), 1));
    // Never a tracked chassis (it pivots), one with no manoeuvre speed, or an invalid one.
    CHECK_FALSE(kturnStarts(at(0), tank(), abeam, false, Scalar(0.5), 1));
    ChassisParams noLeg = c;
    noLeg.manoeuvreSpeed = 0;
    CHECK_FALSE(kturnStarts(at(0), noLeg, abeam, false, Scalar(0.5), 1));
    ChassisParams broken = c;
    broken.decel = 0;
    CHECK_FALSE(kturnStarts(at(0), broken, abeam, false, Scalar(0.5), 1));
}

TEST_CASE("vpath: one tick of a manoeuvre leg (9.6 steps 1-3)") {
    const ChassisParams c = truck();
    // Reverse, nose to the left: speed 0 -> -0.075, heading turned 0.075 x 0.05 / 9 rad counter-clockwise.
    VehicleState v{.pos = {101, 101}, .heading = {0, 1}, .speed = 0};
    CHECK(double(stepManoeuvre(v, c, -1, 1, false)) == doctest::Approx(0.00375));
    CHECK(double(v.speed) == doctest::Approx(-0.075));
    CHECK(std::abs(double(v.heading.x) + 0.000417) < 1e-5);
    CHECK(std::abs(double(v.heading.y) - 1.0) < 1e-5);
    CHECK(std::abs(double(v.pos.x) - 101.0) < 1e-4);
    CHECK(double(v.pos.y) == doctest::Approx(100.99625).epsilon(1e-6));
    // Forward, nose to the left: the same swing, moving the other way. To the right: mirrored.
    VehicleState f{.pos = {0, 0}, .heading = {0, 1}, .speed = 0};
    stepManoeuvre(f, c, +1, 1, false);
    CHECK(double(f.speed) == doctest::Approx(0.075));
    CHECK(f.heading.x < 0);
    CHECK(f.pos.y > 0);
    VehicleState r{.pos = {0, 0}, .heading = {0, 1}, .speed = 0};
    stepManoeuvre(r, c, -1, -1, false);
    CHECK(double(r.heading.x) == doctest::Approx(-double(v.heading.x)));
    // The speed stops at the manoeuvre speed.
    VehicleState fast{.pos = {0, 0}, .heading = {0, 1}, .speed = Scalar(-1.99)};
    stepManoeuvre(fast, c, -1, 1, false);
    CHECK(fast.speed == -c.manoeuvreSpeed);
    // Ending: it brakes at decel (0.25 m/s per tick), still swinging while it rolls, and stops at 0.
    VehicleState e{.pos = {0, 0}, .heading = {0, 1}, .speed = -2};
    CHECK(double(stepManoeuvre(e, c, -1, 1, true)) == doctest::Approx(1.75 * 0.05));
    CHECK(double(e.speed) == doctest::Approx(-1.75));
    CHECK(e.heading.x < 0);
    VehicleState last{.pos = {3, 4}, .heading = {0, 1}, .speed = Scalar(-0.2)};
    CHECK(stepManoeuvre(last, c, -1, 1, true) == 0);
    CHECK(last.speed == 0);
    CHECK(last.pos == Vec2{3, 4});
    CHECK(last.heading == Vec2{0, 1});
    VehicleState fwd{.pos = {0, 0}, .heading = {0, 1}, .speed = 2};
    stepManoeuvre(fwd, c, +1, 1, true);
    CHECK(double(fwd.speed) == doctest::Approx(1.75));
    // A tracked chassis keeps its heading exactly.
    VehicleState t{.pos = {0, 0}, .heading = {1, 0}, .speed = 0};
    for (int i = 0; i < 40; ++i)
        stepManoeuvre(t, tank(), -1, 1, false);
    CHECK(t.heading == Vec2{1, 0});
    CHECK(t.pos.y == 0);
    CHECK(t.pos.x < -1);
    // The heading stays a unit vector over a whole leg.
    VehicleState leg{.pos = {0, 0}, .heading = {0, 1}, .speed = 0};
    for (int i = 0; i < 200; ++i)
        stepManoeuvre(leg, c, -1, 1, false);
    CHECK(double(length(leg.heading)) == doctest::Approx(1.0).epsilon(1e-5));
    // An invalid chassis only stops.
    ChassisParams broken = c;
    broken.accel = kNaN;
    VehicleState b{.pos = {1, 2}, .heading = {0, 1}, .speed = -1};
    CHECK(stepManoeuvre(b, broken, -1, 1, false) == 0);
    CHECK(b.speed == 0);
    CHECK(b.pos == Vec2{1, 2});
}

// --- The rules in a World ---

TEST_CASE("T-VPATH-7: truck and tank take a 10 m L-shaped corridor without touching its walls") {
    // Everything blocked except cells x 29..33 for y <= 51, and y 47..51 for x >= 29: the corner's centre is
    // (63, 99).
    const GameplayGrid g = grid64([](GameplayGrid& grid) {
        for (std::uint32_t y = 0; y < 64; ++y)
            for (std::uint32_t x = 0; x < 64; ++x) {
                const bool open = (x >= 29 && x <= 33 && y <= 51) || (y >= 47 && y <= 51 && x >= 29);
                if (!open) grid.setFeature(x, y, Feature::Building);
            }
    });
    struct Case {
        const char* unit;
        Mobility m;
        Scalar clear, cornerSpeed;
    };
    for (const Case& c : {Case{"adc_ltv", Mobility::Wheeled, Scalar(1.25), Scalar(8.0)},
                          Case{"adc_mbt", Mobility::Tracked, Scalar(1.85), Scalar(7.0)}}) {
        CAPTURE(c.unit);
        World w = parked(g, c.unit, {63, 3});
        w.submit(order(CommandType::Move, 0, {125, 99}, w.tick()));
        const Trip t = drive(w, g, c.m, 3000, {63, 99}, 10);
        CAPTURE(t.ticks);
        CHECK_FALSE(w.squads()[0].moving);
        CHECK(length(w.soldierPosition(0) - Vec2{125, 99}) <= 1);
        CHECK_FALSE(t.inBlocked);
        CHECK(t.minClear >= c.clear);
        CHECK(t.maxSpeedNear <= c.cornerSpeed);
        CHECK(t.maxSpeedNear > 2); // it does not crawl round either
        CHECK(t.backoffs == 0);
        CHECK(t.moveFailed == 0);
        CHECK(w.squads()[0].backoffs == 0);
    }
}

TEST_CASE(
    "T-VPATH-8: a truck ordered back past its tail makes a one-leg K-turn, clear of the block beside it") {
    // A building block just north-west of the start: cells x <= 50, y 53..60.
    const GameplayGrid g = grid64([](GameplayGrid& grid) {
        for (std::uint32_t y = 53; y <= 60; ++y)
            for (std::uint32_t x = 0; x <= 50; ++x)
                grid.setFeature(x, y, Feature::Building);
    });
    World w = parked(g, "adc_ltv", {101, 101});
    w.submit(order(CommandType::Move, 0, {21, 101}, w.tick()));
    // The first tick it moves on its path: reversing, nose swinging west.
    std::uint32_t waited = 0;
    while (w.soldierSpeed(0) == 0 && waited < 10) {
        w.step();
        ++waited;
    }
    REQUIRE(w.soldierSpeed(0) != 0);
    CHECK(double(w.soldierSpeed(0)) == doctest::Approx(-0.075));
    CHECK(std::abs(double(w.soldierHeading(0).x) + 0.000417) < 1e-5);
    CHECK(std::abs(double(w.soldierHeading(0).y) - 1.0) < 1e-5);
    const Squad& s = w.squads()[0];
    CHECK(s.manoeuvre == VehicleManoeuvre::KTurn);
    CHECK(s.manoeuvreDir == -1);
    CHECK(s.manoeuvreSide == 1);
    CHECK(s.manoeuvreLegs == 1);
    CHECK(double(s.manoeuvreLeft) == doctest::Approx(9 - 0.00375));
    const Trip t = drive(w, g, Mobility::Wheeled, 2000);
    CAPTURE(t.ticks);
    CHECK_FALSE(w.squads()[0].moving);
    CHECK(length(w.soldierPosition(0) - Vec2{21, 101}) <= 1);
    CHECK(t.kturnLegs == 1); // exactly one leg
    CHECK(w.squads()[0].manoeuvre == VehicleManoeuvre::None);
    CHECK(t.backoffs == 0);
    CHECK(w.squads()[0].backoffs == 0);
    CHECK(t.moveFailed == 0);
    CHECK_FALSE(t.inBlocked);
    CHECK(t.minClear >= 2);
    CHECK(double(t.minSpeed) == doctest::Approx(-2.0)); // it reached the manoeuvre speed in reverse, no more
    CHECK(t.maxX < 103);                                // no loop out to the east
    CHECK(t.ticks <= 400);
}

TEST_CASE("T-VPATH-9: a carrot 30 degrees off the nose starts no K-turn; the truck pulls across") {
    const GameplayGrid g = openGrid64();
    World w = parked(g, "adc_ltv", {61, 21});
    WorldTestAccess::setPath(w, 0, {{61, 21}, {86, Scalar(64.30127)}});
    w.step();
    CHECK(double(w.soldierSpeed(0)) == doctest::Approx(0.075));
    CHECK(w.squads()[0].manoeuvre == VehicleManoeuvre::None);
    const Trip t = drive(w, g, Mobility::Wheeled, 2000);
    CHECK_FALSE(w.squads()[0].moving);
    CHECK(length(w.soldierPosition(0) - Vec2{86, Scalar(64.30127)}) <= 1);
    CHECK(t.kturns == 0);
    CHECK(t.backoffs == 0);
    CHECK(t.minSpeed == 0); // never reverses
}

TEST_CASE(
    "T-VPATH-10: a path through a wall: three back-offs, then the move fails; the vehicle never enters") {
    // Buildings along column x = 30 (metres 60..62), every y.
    const GameplayGrid g = grid64([](GameplayGrid& grid) {
        for (std::uint32_t y = 0; y < 64; ++y)
            grid.setFeature(30, y, Feature::Building);
    });
    struct Case {
        const char* unit;
        Mobility m;
    };
    for (const Case& c : {Case{"adc_ltv", Mobility::Wheeled}, Case{"adc_mbt", Mobility::Tracked}}) {
        CAPTURE(c.unit);
        World w = parked(g, c.unit, {41, 65}, {1, 0});
        WorldTestAccess::setPath(w, 0, {{41, 65}, {101, 65}});
        std::uint32_t starts = 0, failed = 0, ticks = 0;
        std::uint8_t seen = 0;
        VehicleManoeuvre last = VehicleManoeuvre::None;
        bool straight = true;
        Vec2 nose{};
        do {
            w.step();
            ++ticks;
            const Squad& s = w.squads()[0];
            REQUIRE(w.soldierPosition(0).x < 60);
            REQUIRE_FALSE(blockedAt(g, w.soldierPosition(0), c.m));
            if (s.manoeuvre == VehicleManoeuvre::BackOff && last != VehicleManoeuvre::BackOff) {
                ++starts;
                CHECK(s.backoffs == starts); // each block counts once, when its back-off starts
                CHECK(double(s.manoeuvreLeft) == doctest::Approx(3.0));
                CHECK(s.manoeuvreDir == -1);
                CHECK(w.soldierSpeed(0) == 0); // the blocked step was undone and the vehicle stands
                nose = w.soldierHeading(0);
            }
            if (s.manoeuvre == VehicleManoeuvre::BackOff) CHECK(w.soldierSpeed(0) <= 0);
            // A tank backs off without turning: its heading after the leg is bit for bit the one it had when
            // the leg began (east, to within the rounding of the drive up to the wall).
            if (last == VehicleManoeuvre::BackOff && s.manoeuvre == VehicleManoeuvre::None)
                straight =
                    straight && w.soldierHeading(0) == nose && std::abs(nose.x - 1) < 1e-6f && nose.y == 0;
            seen = std::max(seen, s.backoffs);
            last = s.manoeuvre;
            for (const CombatEvent& e : w.events())
                failed += e.type == CombatEventType::MoveFailed;
        } while (w.squads()[0].moving && ticks < 4000);
        CAPTURE(ticks);
        CHECK(starts == 3);
        CHECK(seen == 3);
        CHECK(failed == 1);
        CHECK_FALSE(w.squads()[0].moving);
        CHECK(w.soldierSpeed(0) == 0);
        CHECK(w.squads()[0].backoffs == 0); // the halt cleared the path and its count
        CHECK(w.squads()[0].manoeuvre == VehicleManoeuvre::None);
        CHECK(w.squadPath(0).empty());
        if (c.m == Mobility::Tracked) CHECK(straight);
        // It stays where it failed.
        const Vec2 at = w.soldierPosition(0);
        w.stepN(100);
        CHECK(w.soldierPosition(0) == at);
        for (const CombatEvent& e : w.events())
            CHECK(e.type != CombatEventType::MoveFailed);
    }
}

TEST_CASE("vpath: maxBackoffs sets how many blocks a path survives; a new path starts the count again") {
    const GameplayGrid g = grid64([](GameplayGrid& grid) {
        for (std::uint32_t y = 0; y < 64; ++y)
            grid.setFeature(30, y, Feature::Building);
    });
    for (const std::uint8_t allowed : {std::uint8_t(0), std::uint8_t(1), std::uint8_t(5)}) {
        CAPTURE(int(allowed));
        World w({.seed = 5, .data = &realData(), .grid = &g, .maxBackoffs = allowed});
        w.submit(spawnUnit("adc_mbt", {41, 65}));
        w.step();
        WorldTestAccess::place(w, 0, {41, 65});
        WorldTestAccess::setHeading(w, 0, {1, 0});
        WorldTestAccess::setPath(w, 0, {{41, 65}, {101, 65}});
        const Trip t = drive(w, g, Mobility::Tracked, 6000);
        CHECK(t.backoffs == allowed);
        CHECK(t.moveFailed == 1);
        CHECK_FALSE(t.inBlocked);
    }
    // A chassis with no manoeuvre speed (0: only tables built by hand) makes no leg: its first block fails
    // the move.
    DataTables noLeg = realData();
    noLeg.chassis[std::size_t(Mobility::Tracked)].manoeuvreSpeed = 0;
    {
        World w({.seed = 5, .data = &noLeg, .grid = &g});
        w.submit(spawnUnit("adc_mbt", {41, 65}));
        w.step();
        WorldTestAccess::place(w, 0, {41, 65});
        WorldTestAccess::setHeading(w, 0, {1, 0});
        WorldTestAccess::setPath(w, 0, {{41, 65}, {101, 65}});
        const Trip t = drive(w, g, Mobility::Tracked, 6000);
        CHECK(t.backoffs == 0);
        CHECK(t.moveFailed == 1);
        CHECK(t.minSpeed == 0);
        CHECK_FALSE(t.inBlocked);
        CHECK_FALSE(w.squads()[0].moving);
    }
    // Two blocks on one path, then a new path: the third and fourth blocks do not fail the move yet.
    World w = parked(g, "adc_mbt", {41, 65}, {1, 0});
    WorldTestAccess::setPath(w, 0, {{41, 65}, {101, 65}});
    std::uint32_t ticks = 0;
    while (w.squads()[0].backoffs < 2 && ticks++ < 4000)
        w.step();
    REQUIRE(w.squads()[0].backoffs == 2);
    WorldTestAccess::setPath(w, 0, {w.soldierPosition(0), {101, 65}});
    CHECK(w.squads()[0].backoffs == 0);
    const Trip t = drive(w, g, Mobility::Tracked, 6000);
    CHECK(t.moveFailed == 1);
    CHECK(t.backoffs >= 3);
}

TEST_CASE("vpath: a back-off backs a truck 3 m and swings its nose toward the side its carrot is on") {
    // A wall column at x = 30; the path crosses it slanting north-east, so the carrot is to the truck's left.
    const GameplayGrid g = grid64([](GameplayGrid& grid) {
        for (std::uint32_t y = 0; y < 64; ++y)
            grid.setFeature(30, y, Feature::Building);
    });
    for (const int side : {1, -1}) {
        CAPTURE(side);
        World w = parked(g, "adc_ltv", {53, 65}, {1, 0});
        WorldTestAccess::setPath(w, 0, {{53, 65}, {101, Scalar(65 + side * 20)}});
        std::uint32_t ticks = 0;
        Vec2 before = w.soldierHeading(0), at = w.soldierPosition(0);
        while (w.squads()[0].manoeuvre != VehicleManoeuvre::BackOff && ticks++ < 400) {
            before = w.soldierHeading(0);
            at = w.soldierPosition(0);
            w.step();
        }
        REQUIRE(w.squads()[0].manoeuvre == VehicleManoeuvre::BackOff);
        CHECK(w.squads()[0].manoeuvreSide == side);
        // The blocked step was undone whole: the truck was turning toward its carrot, and it has the
        // position and the heading it had before that step.
        CHECK(w.soldierPosition(0) == at);
        CHECK(w.soldierHeading(0) == before);
        CHECK(before.y * Scalar(side) > 0); // it had turned off due east by then
        const Vec2 from = w.soldierPosition(0), nose = w.soldierHeading(0);
        while (w.squads()[0].manoeuvre == VehicleManoeuvre::BackOff && ticks++ < 800) {
            w.step();
            CHECK(w.soldierSpeed(0) <= 0);
            CHECK(w.soldierSpeed(0) >= -2);
        }
        CHECK(w.squads()[0].manoeuvre == VehicleManoeuvre::None);
        CHECK(w.soldierSpeed(0) == 0);
        // 3 m at the manoeuvre speed, plus the braking distance from 2 m/s (0.4 m): about 3.4 m back.
        const Scalar back = length(w.soldierPosition(0) - from);
        CHECK(back > 3);
        CHECK(back < Scalar(3.8));
        // The nose swung toward the carrot's side by about back / 9 rad.
        const Vec2 now = w.soldierHeading(0);
        const Scalar swing = nose.x * now.y - nose.y * now.x; // sin of the angle turned, left positive
        CHECK(double(swing * Scalar(side)) == doctest::Approx(std::sin(double(back) / 9)).epsilon(0.05));
    }
}

TEST_CASE("vpath: a back-off leg the guard ends is not counted as another block") {
    // Walls ahead (cells x = 30) and close behind (x = 28): the tank has cell column 29 (metres 58..60) only,
    // so each 3 m back-off is cut short by the wall behind it.
    const GameplayGrid g = grid64([](GameplayGrid& grid) {
        for (std::uint32_t y = 0; y < 64; ++y) {
            grid.setFeature(30, y, Feature::Building);
            grid.setFeature(28, y, Feature::Building);
        }
    });
    World w = parked(g, "adc_mbt", {59, 65}, {1, 0});
    WorldTestAccess::setPath(w, 0, {{59, 65}, {101, 65}});
    std::uint32_t starts = 0, failed = 0, ticks = 0, cutShort = 0;
    VehicleManoeuvre last = VehicleManoeuvre::None;
    Scalar minX = 59;
    do {
        w.step();
        const Squad& s = w.squads()[0];
        REQUIRE_FALSE(blockedAt(g, w.soldierPosition(0), Mobility::Tracked));
        if (s.manoeuvre == VehicleManoeuvre::BackOff && last != VehicleManoeuvre::BackOff) {
            ++starts;
            CHECK(s.backoffs == starts);
        }
        // A leg ended by the guard: standing, budget gone, with most of the 3 m not driven.
        if (s.manoeuvre == VehicleManoeuvre::BackOff && s.manoeuvreLeft == 0 && w.soldierSpeed(0) == 0) {
            ++cutShort;
            CHECK(s.backoffs == starts); // not counted again
        }
        minX = std::min(minX, w.soldierPosition(0).x);
        last = s.manoeuvre;
        for (const CombatEvent& e : w.events())
            failed += e.type == CombatEventType::MoveFailed;
    } while (w.squads()[0].moving && ticks++ < 4000);
    CHECK(starts == 3); // three blocks ahead, each with its back-off; the fourth fails the move
    CHECK(failed == 1);
    CHECK(cutShort >= 3);
    CHECK(minX >= 58);
    CHECK(minX < Scalar(58.2)); // it did reach the wall behind
}

TEST_CASE(
    "vpath: the guard keeps a vehicle out of a blocked cell, but one that starts in one may drive out") {
    // A block of building cells x 20..22, y 30..34 (metres 40..46 x 60..70).
    const GameplayGrid g = grid64([](GameplayGrid& grid) {
        for (std::uint32_t y = 30; y <= 34; ++y)
            for (std::uint32_t x = 20; x <= 22; ++x)
                grid.setFeature(x, y, Feature::Building);
    });
    for (const char* unit : {"adc_ltv", "adc_mbt"}) {
        CAPTURE(unit);
        const Mobility m = *realData().units[*realData().unitIndex(unit)].mobility;
        // Inside the block, nose east, with a path out to the east: it drives out through blocked cells.
        World w = parked(g, unit, {41, 65}, {1, 0});
        REQUIRE(blockedAt(g, w.soldierPosition(0), m));
        WorldTestAccess::setPath(w, 0, {{41, 65}, {81, 65}});
        bool out = false, backIn = false;
        std::uint32_t ticks = 0;
        do {
            w.step();
            const bool in = blockedAt(g, w.soldierPosition(0), m);
            out = out || !in;
            backIn = backIn || (out && in);
        } while (w.squads()[0].moving && ticks++ < 2000);
        CHECK(out);
        CHECK_FALSE(backIn);
        CHECK(length(w.soldierPosition(0) - Vec2{81, 65}) <= 1);
        CHECK(w.squads()[0].backoffs == 0);
        // The same block from outside, with a path through it: it is never entered.
        World v = parked(g, unit, {21, 65}, {1, 0});
        WorldTestAccess::setPath(v, 0, {{21, 65}, {81, 65}});
        const Trip t = drive(v, g, m, 6000);
        CHECK_FALSE(t.inBlocked);
        CHECK(t.maxX < 40);
        CHECK(t.moveFailed == 1);
    }
}

TEST_CASE("vpath: a halted vehicle rolling to its rest point stops at a blocked cell and stands there") {
    const GameplayGrid g = grid64([](GameplayGrid& grid) {
        for (std::uint32_t y = 0; y < 64; ++y)
            grid.setFeature(30, y, Feature::Building);
    });
    for (const char* unit : {"adc_ltv", "adc_mbt"}) {
        CAPTURE(unit);
        const Mobility m = *realData().units[*realData().unitIndex(unit)].mobility;
        // 8 m short of the wall at 10 m/s: braking takes 10 m (truck) or 12.5 m (tank), so the rest point of
        // a Stop lies beyond the wall.
        World w = parked(g, unit, {52, 65}, {1, 0});
        WorldTestAccess::setSpeed(w, 0, 10);
        w.submit(order(CommandType::Stop, 0, {}, w.tick()));
        std::uint32_t failed = 0;
        for (int i = 0; i < 200; ++i) {
            w.step();
            REQUIRE_FALSE(blockedAt(g, w.soldierPosition(0), m));
            REQUIRE(w.squads()[0].manoeuvre == VehicleManoeuvre::None);
            for (const CombatEvent& e : w.events())
                failed += e.type == CombatEventType::MoveFailed;
        }
        const Vec2 at = w.soldierPosition(0);
        CHECK(at.x < 60);
        CHECK(at.x > 59); // it rolled up to the wall, not short of it
        CHECK(w.soldierSpeed(0) == 0);
        CHECK(w.soldierHeading(0) == Vec2{1, 0});
        CHECK(w.soldierGoal(0) == at); // its goal is where it stands now, not the rest point past the wall
        CHECK(failed == 0);            // no path, so no block is counted and nothing fails
        CHECK(w.squads()[0].backoffs == 0);
        w.stepN(100);
        CHECK(w.soldierPosition(0) == at); // its goal is where it stands: it does not push at the wall
    }
}

TEST_CASE("vpath: a truck under way whose carrot calls for a K-turn brakes to a stand first (no loop)") {
    const GameplayGrid g = openGrid64();
    World w = parked(g, "adc_ltv", {30, 64}, {1, 0});
    WorldTestAccess::setPath(w, 0, {{30, 64}, {110, 64}});
    for (int i = 0; i < 400 && w.soldierSpeed(0) < 10; ++i)
        w.step();
    REQUIRE(w.soldierSpeed(0) >= 10);
    // A new path back the way it came, while it rolls east at 10 m/s.
    const Vec2 turn = w.soldierPosition(0);
    WorldTestAccess::setPath(w, 0, {turn, {20, 64}});
    Scalar lastSpeed = w.soldierSpeed(0);
    std::uint32_t ticks = 0;
    while (w.squads()[0].manoeuvre == VehicleManoeuvre::None && ticks++ < 400) {
        w.step();
        if (w.squads()[0].manoeuvre != VehicleManoeuvre::None) break;
        // Braking at 5 m/s^2 every tick. It still steers while it rolls, so it swings a few metres to one
        // side: far short of the 18 m a 9 m loop takes.
        CHECK(double(w.soldierSpeed(0)) ==
              doctest::Approx(std::max(double(lastSpeed) - 0.25, 0.0)).epsilon(1e-4));
        CHECK(std::abs(w.soldierPosition(0).y - 64) < 6);
        lastSpeed = w.soldierSpeed(0);
    }
    REQUIRE(w.squads()[0].manoeuvre == VehicleManoeuvre::KTurn);
    CHECK(lastSpeed <= Scalar(0.5));                 // the K-turn started only once it stood
    CHECK(length(w.soldierPosition(0) - turn) < 11); // 10 m of braking from 10 m/s
    const Trip t = drive(w, g, Mobility::Wheeled, 3000);
    CHECK_FALSE(w.squads()[0].moving);
    CHECK(length(w.soldierPosition(0) - Vec2{20, 64}) <= 1);
    CHECK(t.backoffs == 0);
    // A tank does not: it has no K-turn (it slows and pivots by its own turn plan).
    World k = parked(g, "adc_mbt", {30, 64}, {1, 0});
    WorldTestAccess::setPath(k, 0, {{30, 64}, {110, 64}});
    for (int i = 0; i < 400 && k.soldierSpeed(0) < 8; ++i)
        k.step();
    REQUIRE(k.soldierSpeed(0) >= 8);
    WorldTestAccess::setPath(k, 0, {k.soldierPosition(0), {20, 64}});
    const Trip kt = drive(k, g, Mobility::Tracked, 3000);
    CHECK(kt.kturns == 0);
    CHECK(kt.minSpeed == 0);
    CHECK(length(k.soldierPosition(0) - Vec2{20, 64}) <= 1);
}

TEST_CASE("vpath: a boxed-in truck's K-turn legs count as blocks, and the move fails") {
    // A pocket one cell wide and deep: cell (31, 31) open, everything round it blocked except nothing.
    const GameplayGrid g = grid64([](GameplayGrid& grid) {
        for (std::uint32_t y = 28; y <= 34; ++y)
            for (std::uint32_t x = 28; x <= 34; ++x)
                if (!(x == 31 && y == 31)) grid.setFeature(x, y, Feature::Building);
    });
    World w = parked(g, "adc_ltv", {63, 63}, {0, 1});
    WorldTestAccess::setPath(w, 0, {{63, 63}, {43, 63}}); // due west: a K-turn, with no room for a leg
    std::uint32_t failed = 0, ticks = 0, legs = 0;
    std::uint8_t seen = 0;
    do {
        w.step();
        const Squad& s = w.squads()[0];
        REQUIRE_FALSE(blockedAt(g, w.soldierPosition(0), Mobility::Wheeled));
        REQUIRE(s.manoeuvre != VehicleManoeuvre::BackOff); // a blocked K-turn leg starts no back-off
        legs = std::max<std::uint32_t>(legs, s.manoeuvreLegs);
        seen = std::max(seen, s.backoffs);
        for (const CombatEvent& e : w.events())
            failed += e.type == CombatEventType::MoveFailed;
    } while (w.squads()[0].moving && ticks++ < 4000);
    CHECK(failed == 1);
    CHECK(seen == 3);
    CHECK(legs >= 2); // it tried both ways
    CHECK_FALSE(w.squads()[0].moving);
    CHECK(w.squads()[0].manoeuvre == VehicleManoeuvre::None);
}

TEST_CASE("vpath: a K-turn has at most kturnMaxLegs legs, alternating, each of min_turn_radius_m") {
    const GameplayGrid g = openGrid64();
    for (const std::uint8_t maxLegs : {std::uint8_t(1), std::uint8_t(4)}) {
        CAPTURE(int(maxLegs));
        // A manoeuvre speed so low that one leg's swing (9 m at full lock) is all a leg gives; the carrot is
        // dead behind, which needs more than one leg.
        World w({.seed = 5, .data = &realData(), .grid = &g, .kturnMaxLegs = maxLegs});
        w.submit(spawnUnit("adc_ltv", {64, 64}));
        w.step();
        WorldTestAccess::place(w, 0, {64, 64});
        WorldTestAccess::setHeading(w, 0, {0, 1});
        WorldTestAccess::setPath(w, 0, {{64, 64}, {64, 24}});
        w.step();
        REQUIRE(w.squads()[0].manoeuvre == VehicleManoeuvre::KTurn);
        std::uint32_t ticks = 0;
        std::uint8_t leg = 1, top = 1;
        std::int8_t dir = -1;
        Scalar rolled = 0;
        Vec2 at = w.soldierPosition(0);
        while (w.squads()[0].manoeuvre == VehicleManoeuvre::KTurn && ticks++ < 2000) {
            const Squad& s = w.squads()[0];
            if (s.manoeuvreLegs != leg) {
                CHECK(s.manoeuvreLegs == leg + 1);
                CHECK(s.manoeuvreDir == -dir);                          // the other way
                CHECK(double(s.manoeuvreLeft) == doctest::Approx(9.0)); // a fresh budget
                CHECK(w.soldierSpeed(0) == 0);                          // started from a stand
                CHECK(rolled > 9);                                      // the leg before used its budget
                CHECK(rolled < Scalar(9.6));                            // plus only its braking distance
                rolled = 0;
                leg = s.manoeuvreLegs;
                dir = s.manoeuvreDir;
            }
            CHECK(w.soldierSpeed(0) * Scalar(dir) >= 0); // it rolls the way the leg says
            top = std::max(top, s.manoeuvreLegs);
            w.step();
            rolled += length(w.soldierPosition(0) - at);
            at = w.soldierPosition(0);
        }
        CHECK(top <= maxLegs);
        if (maxLegs == 1) CHECK(top == 1);
        CHECK(w.squads()[0].manoeuvre == VehicleManoeuvre::None);
    }
}

TEST_CASE("vpath: a Stop or a new order during a reverse leg drops the manoeuvre; the vehicle brakes to 0") {
    const GameplayGrid g = openGrid64();
    for (const bool stop : {true, false}) {
        CAPTURE(stop);
        World w = parked(g, "adc_ltv", {64, 64}, {0, 1});
        WorldTestAccess::setPath(w, 0, {{64, 64}, {24, 64}});
        for (int i = 0; i < 400 && w.soldierSpeed(0) > Scalar(-1.5); ++i)
            w.step();
        REQUIRE(w.squads()[0].manoeuvre == VehicleManoeuvre::KTurn);
        WorldTestAccess::squad(w, 0).backoffs = 2;
        w.submit(order(stop ? CommandType::Stop : CommandType::Move, 0, {100, 100}, w.tick()));
        Scalar last = w.soldierSpeed(0);
        w.step();
        const Squad& s = w.squads()[0];
        CHECK(s.manoeuvre == VehicleManoeuvre::None);
        CHECK(s.backoffs == 0);
        CHECK(s.manoeuvreLegs == 0);
        // Only braking, at decel, until it stands: the turn plans never see the negative speed.
        for (int i = 0; i < 12 && last < 0; ++i) {
            CHECK(double(w.soldierSpeed(0)) ==
                  doctest::Approx(std::min(double(last) + 0.25, 0.0)).epsilon(1e-4));
            last = w.soldierSpeed(0);
            w.step();
        }
        CHECK(last == 0);
        if (stop) {
            w.stepN(50);
            CHECK(w.soldierSpeed(0) == 0);
            CHECK_FALSE(w.squads()[0].moving);
        } else {
            const Trip t = drive(w, g, Mobility::Wheeled, 3000);
            CHECK(length(w.soldierPosition(0) - Vec2{100, 100}) <= 1);
            CHECK(t.moveFailed == 0);
        }
    }
}

TEST_CASE("vpath: a carrier reversing faster than the ramp speed is not stopped (speed is signed now)") {
    const GameplayGrid g = openGrid64();
    World w = parked(g, "adc_apc", {64, 64});
    const Scalar ramp = realData().combat->transport.rampMaxSpeedMps;
    REQUIRE(ramp > 0);
    REQUIRE(ramp < 2); // below the manoeuvre speed, or this case shows nothing
    CHECK(WorldTestAccess::carrierStopped(w, 0));
    WorldTestAccess::setSpeed(w, 0, ramp);
    CHECK(WorldTestAccess::carrierStopped(w, 0));
    WorldTestAccess::setSpeed(w, 0, -ramp);
    CHECK(WorldTestAccess::carrierStopped(w, 0));
    WorldTestAccess::setSpeed(w, 0, 2);
    CHECK_FALSE(WorldTestAccess::carrierStopped(w, 0));
    WorldTestAccess::setSpeed(w, 0, -2); // a K-turn's reverse leg
    CHECK_FALSE(WorldTestAccess::carrierStopped(w, 0));
}

TEST_CASE("T-VPATH-11: the two #155 drives to the farmyard on map 01 arrive clear of every wall") {
    const GameplayGrid& g = map01();
    for (const Vec2 from : {Vec2{512, 505}, Vec2{510, 440}}) {
        CAPTURE(from.y);
        World w = parked(g, "adc_ltv", from);
        w.submit(order(CommandType::Move, 0, {225, 400}, w.tick()));
        const Trip t = drive(w, g, Mobility::Wheeled, 1000);
        CAPTURE(t.ticks);
        CHECK_FALSE(w.squads()[0].moving);
        CHECK(length(w.soldierPosition(0) - Vec2{225, 400}) <= 1);
        CHECK_FALSE(t.inBlocked);
        CHECK(t.minClear >= Scalar(1.25));
        CHECK(t.backoffs == 0);
        CHECK(w.squads()[0].backoffs == 0);
        CHECK(t.moveFailed == 0);
    }
}

TEST_CASE("T-VPATH-12: the #156 vehicle trips on map 01 still arrive, now clear of what blocks them") {
    const GameplayGrid& g = map01();
    struct Drive {
        const char* unit;
        Mobility m;
        Vec2 from, to;
        Scalar clear;
    };
    for (const Drive& d : {
             Drive{"adc_ltv", Mobility::Wheeled, {505, 150}, {512, 420}, Scalar(1.25)}, // the y 300 road gap
             Drive{
                 "adc_ltv", Mobility::Wheeled, {510, 560}, {700, 725}, Scalar(1.25)}, // onto the ridge track
             Drive{"adc_mbt", Mobility::Tracked, {560, 420}, {470, 480}, Scalar(1.85)}, // into the village
             Drive{"adc_mbt", Mobility::Tracked, {400, 200}, {620, 880}, Scalar(1.85)}, // across country
         }) {
        CAPTURE(d.unit);
        CAPTURE(d.to.x);
        World w = parked(g, d.unit, d.from);
        w.submit(order(CommandType::Move, 0, d.to, w.tick()));
        const Trip t = drive(w, g, d.m, 8000);
        CAPTURE(t.ticks);
        CHECK_FALSE(w.squads()[0].moving);
        CHECK(length(w.soldierPosition(0) - d.to) <= 1);
        CHECK_FALSE(t.inBlocked);
        CHECK(t.minClear >= d.clear);
        CHECK(t.backoffs == 0);
        CHECK(t.moveFailed == 0);
    }
}

TEST_CASE("T-VPATH-13: manoeuvres are deterministic, replay, and every new field is in the state hash") {
    const GameplayGrid& g = map01();
    const WorldConfig config{.seed = 13, .data = &realData(), .grid = &g};
    const auto start = [&](World& w) {
        w.submit(spawnUnit("adc_ltv", {512, 505}));
        w.submit(order(CommandType::Move, 0, {225, 400}, 1));
    };
    World a(config), b(config);
    start(a);
    start(b);
    bool kturn = false, reversed = false;
    for (int i = 0; i < 20; ++i) {
        for (int k = 0; k < 50; ++k) {
            a.step();
            b.step();
            kturn = kturn || a.squads()[0].manoeuvre == VehicleManoeuvre::KTurn;
            reversed = reversed || a.soldierSpeed(0) < 0;
        }
        REQUIRE(a.stateHash() == b.stateHash());
    }
    CHECK(kturn); // the drive starts with a K-turn (the farmyard is west, the truck faces north)
    CHECK(reversed);
    const World r = World::fromReplay(a.replay(), a.tick(), config);
    CHECK(r.stateHash() == a.stateHash());

    // Each new field alone changes the hash, perturbed at tick 5 (mid K-turn).
    const auto at5 = [&](World& w) {
        start(w);
        w.stepN(5);
        REQUIRE(w.squads()[0].manoeuvre == VehicleManoeuvre::KTurn);
        REQUIRE(w.soldierSpeed(0) < 0);
    };
    World base(config);
    at5(base);
    const std::uint64_t h = base.stateHash();
    const auto changed = [&](auto perturb) {
        World w(config);
        at5(w);
        REQUIRE(w.stateHash() == h);
        perturb(w);
        return w.stateHash() != h;
    };
    CHECK(changed([](World& w) { WorldTestAccess::squad(w, 0).manoeuvreSide = -1; }));
    CHECK(changed([](World& w) { WorldTestAccess::squad(w, 0).manoeuvreDir = 1; }));
    CHECK(changed([](World& w) { WorldTestAccess::squad(w, 0).manoeuvreLeft -= Scalar(0.5); }));
    CHECK(changed([](World& w) { WorldTestAccess::squad(w, 0).manoeuvreLegs = 2; }));
    CHECK(changed([](World& w) { WorldTestAccess::squad(w, 0).backoffs = 1; }));
    CHECK(changed([](World& w) { WorldTestAccess::squad(w, 0).manoeuvre = VehicleManoeuvre::BackOff; }));
    CHECK(changed(
        [](World& w) { WorldTestAccess::setSpeed(w, 0, -w.soldierSpeed(0)); })); // the sign of the speed
}

TEST_CASE("T-VPATH-13: a gridless world never manoeuvres, reverses or hashes manoeuvre state") {
    World w({.seed = 13, .data = &realData()});
    w.submit(spawnUnit("adc_ltv", {100, 100}));
    w.submit(spawnUnit("adc_mbt", {140, 100}));
    w.submit(order(CommandType::Move, 0, {100, 20}, 1)); // straight behind: the loop of the wheeled plan
    w.submit(order(CommandType::Move, 1, {60, 60}, 1));
    for (int i = 0; i < 1500; ++i) {
        w.step();
        for (std::uint32_t s = 0; s < 2; ++s) {
            REQUIRE(w.squads()[s].manoeuvre == VehicleManoeuvre::None);
            REQUIRE(w.squads()[s].backoffs == 0);
            REQUIRE(w.soldierSpeed(w.squads()[s].members[0]) >= 0);
        }
    }
    CHECK_FALSE(w.squads()[0].moving);
    // The manoeuvre fields are not in a gridless hash (the movement and armed reference runs keep theirs).
    const std::uint64_t h = w.stateHash();
    WorldTestAccess::squad(w, 0).manoeuvreSide = -1;
    WorldTestAccess::squad(w, 0).manoeuvreLegs = 3;
    WorldTestAccess::squad(w, 0).backoffs = 2;
    CHECK(w.stateHash() == h);
}

TEST_CASE(
    "vpath snapshot: a save in the middle of a K-turn and of a back-off loads and steps on identically") {
    const GameplayGrid wall = grid64([](GameplayGrid& grid) {
        for (std::uint32_t y = 0; y < 64; ++y)
            grid.setFeature(30, y, Feature::Building);
    });
    const WorldConfig config{.seed = 5, .data = &realData(), .grid = &wall};
    struct Save {
        VehicleManoeuvre kind;
        int dir; // the leg under way when saved: -1 reverse, +1 forward
    };
    for (const Save save : {Save{VehicleManoeuvre::KTurn, -1}, Save{VehicleManoeuvre::KTurn, 1},
                            Save{VehicleManoeuvre::BackOff, -1}}) {
        const VehicleManoeuvre kind = save.kind;
        CAPTURE(int(kind));
        CAPTURE(save.dir);
        World w(config);
        w.submit(spawnUnit("adc_ltv", {41, 65}));
        w.step();
        if (kind == VehicleManoeuvre::KTurn) {
            w.submit(order(CommandType::Move, 0, {41, 21}, w.tick())); // behind it: spawns face north
        } else {
            WorldTestAccess::setHeading(w, 0, {1, 0});
            WorldTestAccess::setPath(w, 0, {w.soldierPosition(0), {101, 65}});
        }
        std::uint32_t ticks = 0;
        const auto there = [&] {
            const Squad& q = w.squads()[0];
            return q.manoeuvre == kind && q.manoeuvreDir == save.dir &&
                   w.soldierSpeed(0) * Scalar(save.dir) > 1;
        };
        while (!there() && ticks++ < 1200)
            w.step();
        REQUIRE(there());
        const std::vector<std::uint8_t> blob = w.saveSnapshot();
        std::optional<World> loaded = World::loadSnapshot(blob, config);
        REQUIRE(loaded);
        CHECK(loaded->stateHash() == w.stateHash());
        const Squad& s = loaded->squads()[0];
        const Squad& o = w.squads()[0];
        CHECK(s.manoeuvre == o.manoeuvre);
        CHECK(s.manoeuvreDir == o.manoeuvreDir);
        CHECK(s.manoeuvreSide == o.manoeuvreSide);
        CHECK(s.manoeuvreLeft == o.manoeuvreLeft);
        CHECK(s.manoeuvreLegs == o.manoeuvreLegs);
        CHECK(s.backoffs == o.backoffs);
        CHECK(loaded->soldierSpeed(0) == w.soldierSpeed(0));
        for (int i = 0; i < 300; ++i) {
            w.step();
            loaded->step();
            REQUIRE(loaded->stateHash() == w.stateHash());
        }
    }
}

TEST_CASE("vpath snapshot: a save with manoeuvre state that cannot be is refused") {
    const GameplayGrid g = openGrid64();
    const WorldConfig config{.seed = 5, .data = &realData(), .grid = &g};
    const auto loads = [&](auto perturb, bool onPath) {
        World w(config);
        w.submit(spawnUnit("adc_ltv", {64, 64}));
        w.step();
        if (onPath) WorldTestAccess::setPath(w, 0, {w.soldierPosition(0), {64, 24}});
        perturb(WorldTestAccess::squad(w, 0));
        return World::loadSnapshot(w.saveSnapshot(), config).has_value();
    };
    CHECK(loads([](Squad&) {}, true));
    CHECK(loads([](Squad&) {}, false));
    CHECK(loads(
        [](Squad& s) {
            s.manoeuvre = VehicleManoeuvre::KTurn;
            s.manoeuvreLegs = 4;
            s.backoffs = 3;
        },
        true));
    CHECK(loads(
        [](Squad& s) {
            s.manoeuvre = VehicleManoeuvre::BackOff;
            s.manoeuvreLegs = 1;
        },
        true));
    // A manoeuvre, or a count of blocks, without a path.
    CHECK_FALSE(loads([](Squad& s) { s.manoeuvre = VehicleManoeuvre::KTurn; }, false));
    CHECK_FALSE(loads([](Squad& s) { s.manoeuvre = VehicleManoeuvre::BackOff; }, false));
    CHECK_FALSE(loads([](Squad& s) { s.backoffs = 1; }, false));
    // A manoeuvre while the path is still being searched, or with the squad halted.
    CHECK_FALSE(loads(
        [](Squad& s) {
            s.manoeuvre = VehicleManoeuvre::KTurn;
            s.moving = false;
        },
        true));
    // More blocks than fail a move, more legs than a K-turn has, a leg budget that is not a number.
    CHECK_FALSE(loads([](Squad& s) { s.backoffs = 4; }, true));
    CHECK_FALSE(loads([](Squad& s) { s.manoeuvreLegs = 5; }, true));
    CHECK_FALSE(loads([](Squad& s) { s.manoeuvreLeft = kNaN; }, true));
    CHECK_FALSE(loads([](Squad& s) { s.manoeuvreLeft = kInf; }, true));
    // A manoeuvre kind the enum does not have.
    CHECK_FALSE(loads([](Squad& s) { s.manoeuvre = static_cast<VehicleManoeuvre>(3); }, true));
    // And a save from before this format (version 12) is refused: the version is the blob's second word.
    World w(config);
    w.step();
    std::vector<std::uint8_t> blob = w.saveSnapshot();
    REQUIRE(blob.size() > 8);
    REQUIRE(blob[4] == kSnapshotVersion);
    CHECK(kSnapshotVersion == 37);
    blob[4] = 36; // before a path request's `covered` (#1364)
    CHECK_FALSE(World::loadSnapshot(blob, config).has_value());
    blob[4] = 35; // before the hulk list (#1335)
    CHECK_FALSE(World::loadSnapshot(blob, config).has_value());
    blob[4] = 34; // before the crossing objective (#1255)
    CHECK_FALSE(World::loadSnapshot(blob, config).has_value());
    blob[4] = 33; // before the casualty carry (#1256)
    CHECK_FALSE(World::loadSnapshot(blob, config).has_value());
    blob[4] = 32; // before blast dust (#939)
    CHECK_FALSE(World::loadSnapshot(blob, config).has_value());
    blob[4] = 31; // before the commander's garrison record (#1061)
    CHECK_FALSE(World::loadSnapshot(blob, config).has_value());
    blob[4] = 30; // before building fire (#1036)
    CHECK_FALSE(World::loadSnapshot(blob, config).has_value());
    blob[4] = 29; // before the per-soldier climb state
    CHECK_FALSE(World::loadSnapshot(blob, config).has_value());
    blob[4] = 12;
    CHECK_FALSE(World::loadSnapshot(blob, config).has_value());
}

TEST_CASE("vpath: a config whose back-off, corner window or standing speed cannot work is refused (#96)") {
    const auto error = [](auto change) {
        WorldConfig c{.data = &realData()};
        change(c);
        return worldConfigError(c);
    };
    CHECK(error([](WorldConfig&) {}).empty());
    for (const Scalar bad : {Scalar(0), Scalar(-3), kNaN, kInf}) {
        CAPTURE(bad);
        CHECK(error([&](WorldConfig& c) { c.backoffM = bad; }) ==
              "WorldConfig::backoffM must be finite and greater than 0");
        CHECK(error([&](WorldConfig& c) { c.cornerWindowM = bad; }) ==
              "WorldConfig::cornerWindowM must be finite and greater than 0");
    }
    for (const Scalar bad : {Scalar(-0.5), kNaN, kInf})
        CHECK(error([&](WorldConfig& c) { c.standingSpeed = bad; }) ==
              "WorldConfig::standingSpeed must be finite and not negative");
    CHECK(error([](WorldConfig& c) { c.standingSpeed = 0; }).empty()); // 0: only a vehicle at rest K-turns
    // A snapshot loads only under the same engine numbers.
    const GameplayGrid g = openGrid64();
    const WorldConfig config{.seed = 5, .data = &realData(), .grid = &g};
    World w(config);
    w.step();
    const std::vector<std::uint8_t> blob = w.saveSnapshot();
    CHECK(World::loadSnapshot(blob, config).has_value());
    for (const auto& change : std::vector<void (*)(WorldConfig&)>{
             [](WorldConfig& c) { c.backoffM = 4; }, [](WorldConfig& c) { c.maxBackoffs = 2; },
             [](WorldConfig& c) { c.cornerWindowM = 8; }, [](WorldConfig& c) { c.standingSpeed = 1; },
             [](WorldConfig& c) { c.kturnMaxLegs = 2; }}) {
        WorldConfig other = config;
        change(other);
        CHECK_FALSE(World::loadSnapshot(blob, other).has_value());
    }
}
