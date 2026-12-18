#pragma once
// Kinematic ground-vehicle movement (#13, research 05 §2.2). No physics: a vehicle is a point on the
// map with a heading and a forward speed. Each tick it steers toward a goal point, limited by its
// chassis (acceleration, braking, turn rate, and for wheeled vehicles a minimum turn radius), then moves.
// The engine only visualises the result (hull pitch/roll, wheels, track scroll).
//
// Steering is pure pursuit: the circular arc that leaves along the current heading and passes through
// the goal has curvature k = 2 * sin(a) / d (a = angle to the goal, d = distance to it). The turn plan
// is how each chassis copes when that arc is too tight:
// - Tracked: pivot in place when the goal is more than the pivot angle off the nose; otherwise slow
//   down until the arc fits the turn rate (radius = speed / turn rate), so a tank never orbits its goal.
// - Wheeled: cannot turn without moving and never tighter than its minimum radius. A goal it must stop on
//   that lies inside the turning circle is driven past and looped back to, like a car making a U-turn; a
//   point it only steers at (a path's carrot) gets the tightest turn toward it (vehicles.md 9.4).
//
// Determinism (ADR-0003): headings are unit vectors and rotations use short polynomials for sin/cos of
// the small per-tick angle (only +, *, / and sqrt, which are exactly rounded on every platform).

#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/types.h"

namespace simcore {

// ChassisParams (how a chassis drives) is in data.h, with the table that loads it (#97).

// Kinematic state of one vehicle. `heading` is a unit vector.
struct VehicleState {
    Vec2 pos{};
    Vec2 heading{0, 1};
    // Metres per second along the heading. Negative only while a manoeuvre leg reverses (stepManoeuvre(),
    // vehicles.md 9.7): stepVehicle(), pivotVehicle() and the path followers are never given one.
    Scalar speed = 0;
};

// Turn unit vector `h` toward unit vector `dir` by at most `maxAngle` radians (0 <= maxAngle <= 0.5; <= 0
// leaves `h` alone). Within one step it returns `dir` exactly. Vehicle hulls use it, and so does a
// formation's heading (#411).
Vec2 turnToward(Vec2 h, Vec2 dir, Scalar maxAngle);

// Every number is finite, and every rate and the radius used are positive: accel > 0, decel > 0,
// maxSpeed >= 0, turnRate >= 0, minTurnRadius >= 0, maxLateralAccel >= 0 (0 = no cornering limit, #98),
// manoeuvreSpeed >= 0 (0 = no manoeuvre leg, #162), and either minTurnRadius > 0 (wheeled) or turnRate > 0
// (tracked). stepVehicle() leaves an invalid chassis standing still (speed 0, never arrives) and
// stoppingDistance() returns 0 for it, so bad numbers can never put inf or NaN into the state. A World never
// gets that far: the mobility.csv loader refuses such a wheeled or tracked row, and worldConfigError()
// (world.h, #96) refuses tables whose driving units have one.
bool chassisValid(const ChassisParams& chassis);

// Distance needed to brake from `speed` to a stop.
Scalar stoppingDistance(Scalar speed, const ChassisParams& chassis);

// Advance one tick toward `goal`. With `stopAtGoal` the vehicle brakes to halt on the goal; without it
// it keeps its speed through (an intermediate path waypoint). While it turns with curvature k > 0 (the
// wheeled turn plan's choice, or the tracked arc through the goal) the target speed is also at most
// sqrt(maxLateralAccel / k) (vehicles.md 4.4, #98); a vehicle already faster brakes at `decel`. Returns true
// once the vehicle has stopped within `arriveRadius` of the goal (always false without stopAtGoal).
bool stepVehicle(VehicleState& v, const ChassisParams& chassis, Vec2 goal, bool stopAtGoal,
                 Scalar arriveRadius);

// Pivot to face `point` (#120, orders.md 5): brake toward a stop while the hull yaws toward the point at the
// tracked turn rate (rolling on along the heading meanwhile), and snap to face it exactly once the angle left
// is no more than one tick's turn. Returns true once it faces the point (also when the point is where the
// vehicle stands, and for an invalid chassis, which only stops: nothing left to do).
bool pivotVehicle(VehicleState& v, const ChassisParams& chassis, Vec2 point);

// Follow a polyline: aims for path[next], moving on to the next waypoint once within `switchRadius`, and
// stops on the last one. Returns the updated `next`; the path is done when stepVehicle reported arrival
// at the last point, which this signals by returning path.size().
std::size_t followPath(VehicleState& v, const ChassisParams& chassis, std::span<const Vec2> path,
                       std::size_t next, Scalar switchRadius, Scalar arriveRadius);

// Pure pursuit along a polyline with a look-ahead "carrot" (#143), for A* paths whose waypoints can be a
// cell apart: chasing each one in turn makes a fast vehicle overshoot and weave. path[next] is the first
// waypoint not yet passed; it moves on while path[next] is nearer than `lookahead` (and is not the last).
// The carrot is where the circle of radius `lookahead` round the vehicle leaves the segment
// path[next - 1] -> path[next] (path[next] itself when next is 0, when that waypoint is beyond the circle
// with no crossing, or when it is the last and inside it). The vehicle steers at the carrot and brakes to
// halt on the last waypoint. With `corners` its target speed is also capped by cornerSpeedCap() for the
// waypoints ahead (vehicles.md 9.5). Returns the new `next`; path.size() once stopped within `arriveRadius`
// of the last point.
struct CornerPlan;
std::size_t pursuePath(VehicleState& v, const ChassisParams& chassis, std::span<const Vec2> path,
                       std::size_t next, Scalar lookahead, Scalar arriveRadius,
                       const CornerPlan* corners = nullptr);

// Slowing for corners (vehicles.md 9.5, rule V3). All three are pure functions of their arguments; a result
// of infinity means "no corner" / "no limit".
//
// The engine numbers: the chord length the radius is measured over, and the look-ahead of pursuePath()'s
// caller (max(lookaheadMinM, lookaheadS x speed)), which decides where the vehicle starts to turn.
struct CornerPlan {
    Scalar windowM = 12;
    Scalar lookaheadMinM = 6;
    Scalar lookaheadS = Scalar(0.6);
};
// Radius of the bend at interior waypoint i: with A and B the points `window` metres back and forward along
// the path (the path's ends if it is shorter), la = |P[i] - A|, lb = |B - P[i]| and u, w the two unit chords,
// R = min(la, lb) x (1 + dot(u, w)) / |cross(u, w)|: the arc tangent to both chords min(la, lb) from the
// waypoint. Infinity when the chords are in line (or one has no length, or i is the first or last waypoint);
// 0 when the path doubles back exactly.
Scalar cornerRadius(std::span<const Vec2> path, std::size_t i, Scalar window);
// The speed a chassis may take a bend of `radius` at. Wheeled: sqrt(maxLateralAccel x max(radius,
// minTurnRadius)). Tracked: min(sqrt(maxLateralAccel x radius), turnRate x radius), 0 for radius 0. With
// maxLateralAccel 0 (no cornering limit, #98) only the tracked turn-rate term is left. Infinity for an
// infinite radius or an invalid chassis.
Scalar cornerSpeed(const ChassisParams& chassis, Scalar radius);
// The lowest of sqrt(v_c,i^2 + 2 x decel x max(s_i - L(v_c,i), 0)) over the interior waypoints i >= next
// whose path distance s_i from `pos` (to path[next], then along the path) is within reach =
// maxSpeed^2 / (2 x decel) + L(maxSpeed), where L(v) is the look-ahead at speed v. Infinity when no such
// waypoint limits the speed (always for a path of fewer than 3 points).
Scalar cornerSpeedCap(Vec2 pos, const ChassisParams& chassis, std::span<const Vec2> path, std::size_t next,
                      const CornerPlan& plan);

// The carrot pursuePath() steers at from `pos`, as described above. `next` moves on as it does there.
// Precondition: next < path.size().
Vec2 pursuitCarrot(Vec2 pos, std::span<const Vec2> path, std::size_t& next, Scalar lookahead);

// vehicles.md 9.1: whether the arc that leaves along the heading and passes through `carrot` is no tighter
// than the chassis can turn (the carrot is where the vehicle stands, or ahead with 2 |cross(h, c)| / d^2 <=
// 1 / minTurnRadius, c = carrot - pos, d = |c|). No slack: the 5% band of stepVehicle() is for a moving
// vehicle.
bool carrotReachable(const VehicleState& v, Vec2 carrot, Scalar minTurnRadius);
// Which way a manoeuvre swings the nose: +1 (left) when the carrot is to the left, dead ahead or dead
// behind (cross(h, c) >= 0), else -1.
int manoeuvreSide(const VehicleState& v, Vec2 carrot);
// vehicles.md 9.6: whether a wheeled vehicle following a path starts a K-turn this tick. All of: it stands
// (|speed| <= standingSpeed); the carrot is not reachable; the carrot is more than 45 degrees off the nose
// (dot(h, c) < 0.70710678 x d); and it is not the last waypoint within arriveRadius. Never for a tracked
// or invalid chassis, or one without a manoeuvre speed.
bool kturnStarts(const VehicleState& v, const ChassisParams& chassis, Vec2 carrot, bool carrotIsLast,
                 Scalar standingSpeed, Scalar arriveRadius);
// The same without the standing test: the carrot calls for a K-turn, whatever the speed.
bool kturnWanted(const VehicleState& v, const ChassisParams& chassis, Vec2 carrot, bool carrotIsLast,
                 Scalar arriveRadius);

// One tick of a manoeuvre leg (vehicles.md 9.6 steps 1-3; the 9.7 back-off is a reverse leg): a short move
// at walking pace outside the turn plans above. `direction` is -1 (reverse) or +1 (forward), `side` +1
// (nose swings left, counter-clockwise) or -1 (right). The speed moves toward direction x manoeuvreSpeed by
// accel x dt, or toward 0 by decel x dt when `ending`. Then the vehicle rolls speed x dt along its heading;
// a wheeled chassis (minTurnRadius > 0) first turns its nose toward `side` by rolled / minTurnRadius
// radians (full lock, whichever way it rolls), a tracked one keeps its heading. Returns the distance
// rolled this tick (>= 0). An invalid chassis only stops and returns 0. The caller keeps the leg's budget
// and checks where the vehicle ended up.
Scalar stepManoeuvre(VehicleState& v, const ChassisParams& chassis, int direction, int side, bool ending);

// Vehicle damage by facing (vehicles.md 8, #149): the pure rules, used by World::fire and the HE blast and
// tested directly (T-VDM-1..3).
//
// 8.2: which armour a hit from `shooter` on a vehicle at `target` with unit heading `heading` strikes. Top
// for a top-attack weapon (checked first), front at zero distance, else front within the front half arc of
// the nose (c >= cosF x dist), rear within the rear half arc of the tail (c <= -cosR x dist), else side.
// Boundaries are inclusive.
ArmourFacing facingOf(Vec2 heading, Vec2 target, Vec2 shooter, bool topAttack,
                      const VehicleDamageRules& rules);
// The same facing as facingOf() (which returns this function's `facing`, so the two can never disagree) with
// `hit` true and, for a side hit only, which side of the hull: +1 left (cross(heading, shooter - target) >
// 0, the shooter counter-clockwise from the nose), else -1 right. A shooter on the hull axis is a front or
// rear hit, so a cross of exactly 0 on a side hit could only come from rounding at the arc limits; it counts
// as right. Front, rear and top hits carry side 0 (#1107).
HullContact hullContactOf(Vec2 heading, Vec2 target, Vec2 shooter, bool topAttack,
                          const VehicleDamageRules& rules);

// 8.3: P = 0 for margin < 0, else min(1, (margin + 1) / (penBand + 1)). Quarters for pen_band 3, exact in
// binary floating point.
Scalar penetrationChance(std::int32_t margin, std::int32_t penBand);

// 8.4 step 6: walk `row` (percent weights in VehicleOutcome order), summing; the outcome is the first whose
// running sum is > u4 (u4 = rng.below(100)). A row that never passes u4 (sums to less: the validator's
// error) gives NoEffect.
VehicleOutcome pickOutcome(const std::array<std::int32_t, kVehicleOutcomeCount>& row, std::uint32_t u4);

} // namespace simcore
