#include "simcore/vehicle.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace simcore {

namespace {

Scalar dot(Vec2 a, Vec2 b) {
    return a.x * b.x + a.y * b.y;
}

// z of the 3D cross product: positive when b is counter-clockwise (to the left) of a.
Scalar cross(Vec2 a, Vec2 b) {
    return a.x * b.y - a.y * b.x;
}

// sin and cos of a small angle (|x| <= 0.5 rad) by Taylor series: error below 3e-6 at 0.5 rad and far
// smaller at the per-tick angles used here (~0.04 rad). Only + and *, so identical on every platform.
Scalar sinSmall(Scalar x) {
    const Scalar x2 = x * x;
    return x * (Scalar(1) - x2 / Scalar(6) * (Scalar(1) - x2 / Scalar(20)));
}
Scalar cosSmall(Scalar x) {
    const Scalar x2 = x * x;
    return Scalar(1) - x2 / Scalar(2) * (Scalar(1) - x2 / Scalar(12));
}

Vec2 normalised(Vec2 v) {
    return v * (Scalar(1) / length(v));
}

} // namespace

Vec2 turnToward(Vec2 h, Vec2 dir, Scalar maxAngle) {
    if (maxAngle <= 0) return h;
    const Scalar c = cosSmall(maxAngle);
    if (dot(h, dir) >= c) return dir; // within one step: face it exactly
    const Scalar s = cross(h, dir) >= 0 ? sinSmall(maxAngle) : -sinSmall(maxAngle);
    return normalised({h.x * c - h.y * s, h.x * s + h.y * c});
}

namespace {

// The per-tick yaw limit must stay inside sinSmall/cosSmall's range.
constexpr Scalar kMaxTickAngle = Scalar(0.5);

// The wheeled turn plan's two bands round the turning circle (1 / min_turn_radius_m), see stepVehicle().
constexpr Scalar kLoopBackMargin = Scalar(0.8);  // goal behind: loop back once it is this far outside
constexpr Scalar kTightTurnSlack = Scalar(1.05); // goal ahead, just inside: the tightest turn still arrives

// vehicles.md 9.6: a K-turn starts only for a carrot more than 45 degrees off the nose.
constexpr Scalar kCos45 = Scalar(0.70710678);

} // namespace

bool chassisValid(const ChassisParams& c) {
    for (const Scalar x : {c.maxSpeed, c.accel, c.decel, c.turnRate, c.minTurnRadius, c.pivotCos,
                           c.maxLateralAccel, c.manoeuvreSpeed})
        if (!std::isfinite(x)) return false; // #96: NaN fails the comparisons below, infinity would not
    if (c.maxLateralAccel < 0) return false; // #98: 0 = no cornering limit; sqrt of a negative would be NaN
    if (c.manoeuvreSpeed < 0) return false;  // #162: 0 = no manoeuvre leg
    // A negative turn rate with a radius would be a wheeled chassis all the same, but no data means it.
    const bool turns = c.minTurnRadius > 0 || c.turnRate > 0; // wheeled radius, or tracked rate
    return c.maxSpeed >= 0 && c.accel > 0 && c.decel > 0 && c.minTurnRadius >= 0 && c.turnRate >= 0 && turns;
}

Scalar stoppingDistance(Scalar speed, const ChassisParams& c) {
    if (!chassisValid(c)) return 0;
    return speed * speed / (Scalar(2) * c.decel);
}

bool stepVehicle(VehicleState& v, const ChassisParams& c, Vec2 goal, bool stopAtGoal, Scalar arriveRadius) {
    if (!chassisValid(c)) {
        v.speed = 0; // never divide by a zero rate or radius: a broken chassis stands still
        return false;
    }
    const Vec2 to = goal - v.pos;
    const Scalar d = length(to);
    const bool there = stopAtGoal && d <= arriveRadius; // brake in a straight line
    const Vec2 dir = d > 0 ? to * (Scalar(1) / d) : v.heading;
    const Scalar cosA = dot(v.heading, dir);
    // Curvature of the arc that leaves along the heading and passes through the goal.
    const Scalar needed = d > 0 ? Scalar(2) * std::abs(cross(v.heading, dir)) / d : 0;
    Scalar targetSpeed = there ? 0 : c.maxSpeed;
    if (stopAtGoal && !there) {
        // Brake so the vehicle halts about half an arrive radius short of the goal.
        const Scalar brakeRoom = std::max(d - arriveRadius * Scalar(0.5), Scalar(0));
        targetSpeed = std::min(targetSpeed, std::sqrt(Scalar(2) * c.decel * brakeRoom));
    }
    const bool tracked = c.minTurnRadius <= 0;
    // The curvature this tick's turn follows, chosen before the speed update so the cornering limit (4.4,
    // #98) applies on the same tick. 0 = straight on, or a tracked pivot (target speed 0 already).
    Scalar curve = 0;
    if (tracked && !there) {
        // Pivot when the goal is well off the nose; otherwise slow until the arc fits the turn rate.
        if (cosA < c.pivotCos) {
            targetSpeed = 0;
        } else if (needed > 0) {
            targetSpeed = std::min(targetSpeed, c.turnRate / needed);
            curve = needed;
        }
    } else if (!there) {
        // Wheeled: yaw = distance rolled * curvature (0 = straight on). needed > 1 / radius means the
        // goal is inside the turning circle and cannot be reached by turning.
        // - Goal ahead: follow the arc through it exactly (pure pursuit); just inside the circle (5%
        //   slack), the tightest turn still passes within the arrive radius.
        // - Goal ahead and well inside: a goal to stop on is driven past, straight on (the vehicle loops back
        //   to it). A carrot (stopAtGoal false) gets the tightest turn toward it instead (vehicles.md 9.4,
        //   rule V2): driving straight on, a vehicle off its path never steered back onto it.
        // - Goal behind: drive on until it is comfortably outside the circle (needed <= 0.8 / radius),
        //   then loop back with the tightest turn. The margin keeps step-by-step drift from carrying the
        //   goal back inside the circle mid-loop, which would make the vehicle orbit.
        const Scalar maxCurve = Scalar(1) / c.minTurnRadius;
        if (cosA < 0) {
            if (needed <= maxCurve * kLoopBackMargin) curve = maxCurve;
        } else if (needed <= maxCurve) {
            curve = needed;
        } else if (needed <= maxCurve * kTightTurnSlack || !stopAtGoal) {
            curve = maxCurve;
        }
    }
    // 4.4: lateral acceleration a = v^2 * k, so v <= sqrt(a / k) while turning. It caps the target, so a
    // vehicle that comes into a turn faster brakes at `decel` like any other slow-down.
    if (curve > 0 && c.maxLateralAccel > 0)
        targetSpeed = std::min(targetSpeed, std::sqrt(c.maxLateralAccel / curve));
    if (v.speed < targetSpeed)
        v.speed = std::min(targetSpeed, v.speed + c.accel * kTickSeconds);
    else
        v.speed = std::max(targetSpeed, v.speed - c.decel * kTickSeconds);
    if (!there) {
        Scalar maxYaw = 0; // radians this tick
        if (tracked)
            maxYaw = c.turnRate * kTickSeconds;
        else
            maxYaw = v.speed * kTickSeconds * curve; // the curvature chosen above, at this tick's speed
        v.heading = turnToward(v.heading, dir, std::min(maxYaw, kMaxTickAngle));
    }
    v.pos = v.pos + v.heading * (v.speed * kTickSeconds);
    return stopAtGoal && v.speed == 0 && length(goal - v.pos) <= arriveRadius;
}

bool pivotVehicle(VehicleState& v, const ChassisParams& c, Vec2 point) {
    if (!chassisValid(c)) {
        v.speed = 0;
        return true;
    }
    v.speed = std::max(Scalar(0), v.speed - c.decel * kTickSeconds);
    const Vec2 to = point - v.pos;
    bool faces = true;
    if (const Scalar d = length(to); d > 0) {
        const Vec2 dir = to * (Scalar(1) / d);
        const Scalar maxYaw = std::min(c.turnRate * kTickSeconds, kMaxTickAngle);
        faces = dot(v.heading, dir) >= cosSmall(maxYaw); // turnToward() snaps to dir exactly then
        v.heading = turnToward(v.heading, dir, maxYaw);
    }
    v.pos = v.pos + v.heading * (v.speed * kTickSeconds);
    return faces;
}

std::size_t followPath(VehicleState& v, const ChassisParams& c, std::span<const Vec2> path, std::size_t next,
                       Scalar switchRadius, Scalar arriveRadius) {
    if (next >= path.size()) return path.size();
    if (next + 1 < path.size() && length(path[next] - v.pos) <= switchRadius) ++next;
    const bool last = next + 1 == path.size();
    if (stepVehicle(v, c, path[next], last, arriveRadius) && last) return path.size();
    return next;
}

Scalar stepManoeuvre(VehicleState& v, const ChassisParams& c, int direction, int side, bool ending) {
    if (!chassisValid(c)) {
        v.speed = 0;
        return 0;
    }
    const Scalar target = ending ? Scalar(0) : Scalar(direction) * c.manoeuvreSpeed;
    // Braking to a stop uses decel, like every other stop; getting a leg under way uses accel.
    const Scalar rate = (ending ? c.decel : c.accel) * kTickSeconds;
    v.speed = v.speed < target ? std::min(target, v.speed + rate) : std::max(target, v.speed - rate);
    const Scalar step = v.speed * kTickSeconds; // signed: negative while reversing
    const Scalar rolled = std::abs(step);
    if (c.minTurnRadius > 0 && rolled > 0) {
        // Full lock: backward or forward, the nose swings toward `side` (how a three-point turn works).
        const Scalar angle = Scalar(side) * std::min(rolled / c.minTurnRadius, kMaxTickAngle);
        const Scalar cs = cosSmall(angle), sn = sinSmall(angle);
        v.heading = normalised({v.heading.x * cs - v.heading.y * sn, v.heading.x * sn + v.heading.y * cs});
    }
    v.pos = v.pos + v.heading * step;
    return rolled;
}

bool carrotReachable(const VehicleState& v, Vec2 carrot, Scalar minTurnRadius) {
    const Vec2 c = carrot - v.pos;
    const Scalar d2 = lengthSq(c);
    if (d2 == 0) return true;
    // 2 |cross(h, c)| / d^2 is the curvature of the arc through the carrot; no slack (9.1).
    return dot(v.heading, c) >= 0 && Scalar(2) * std::abs(cross(v.heading, c)) * minTurnRadius <= d2;
}

int manoeuvreSide(const VehicleState& v, Vec2 carrot) {
    return cross(v.heading, carrot - v.pos) >= 0 ? 1 : -1;
}

bool kturnStarts(const VehicleState& v, const ChassisParams& c, Vec2 carrot, bool carrotIsLast,
                 Scalar standingSpeed, Scalar arriveRadius) {
    return std::abs(v.speed) <= standingSpeed && kturnWanted(v, c, carrot, carrotIsLast, arriveRadius);
}

bool kturnWanted(const VehicleState& v, const ChassisParams& c, Vec2 carrot, bool carrotIsLast,
                 Scalar arriveRadius) {
    if (!chassisValid(c) || !(c.minTurnRadius > 0) || !(c.manoeuvreSpeed > 0)) return false;
    if (carrotReachable(v, carrot, c.minTurnRadius)) return false;
    const Vec2 to = carrot - v.pos;
    const Scalar d = length(to);
    if (!(dot(v.heading, to) < kCos45 * d)) return false; // within 45 degrees: rule V2 pulls it across
    return !(carrotIsLast && d <= arriveRadius);
}

Vec2 pursuitCarrot(Vec2 pos, std::span<const Vec2> path, std::size_t& next, Scalar lookahead) {
    const Scalar l2 = lookahead * lookahead;
    while (next + 1 < path.size() && lengthSq(path[next] - pos) < l2)
        ++next;
    Vec2 carrot = path[next];
    if (next > 0 && lengthSq(path[next] - pos) >= l2) {
        // Farthest point of segment A -> B on the circle |X - pos| = lookahead: |f + t d|^2 = l^2. Plain
        // +, *, / and sqrt (exactly rounded); simcore builds with -ffp-contract=off (GCC/Clang) and
        // /fp:precise (MSVC), so no fused multiply-adds change the result between platforms (ADR-0003).
        const Vec2 a = path[next - 1];
        const Vec2 d = path[next] - a, f = a - pos;
        const Scalar qa = dot(d, d), qb = Scalar(2) * dot(f, d), qc = dot(f, f) - l2;
        const Scalar disc = qb * qb - Scalar(4) * qa * qc;
        if (qa > 0 && disc >= 0) {
            const Scalar t = std::clamp((std::sqrt(disc) - qb) / (Scalar(2) * qa), Scalar(0), Scalar(1));
            carrot = a + d * t;
        }
    }
    return carrot;
}

namespace {
// The point `window` metres along the path from path[i], backward (step -1) or forward (+1); the path's end
// if it is shorter.
Vec2 pointAlong(std::span<const Vec2> path, std::size_t i, int step, Scalar window) {
    Vec2 at = path[i];
    Scalar left = window;
    while (step < 0 ? i > 0 : i + 1 < path.size()) {
        const Vec2 to = path[step < 0 ? i - 1 : i + 1];
        const Scalar seg = length(to - at);
        if (seg >= left) return seg > 0 ? at + (to - at) * (left / seg) : at;
        left -= seg;
        at = to;
        i = step < 0 ? i - 1 : i + 1;
    }
    return at;
}
} // namespace

Scalar cornerRadius(std::span<const Vec2> path, std::size_t i, Scalar window) {
    const Scalar none = std::numeric_limits<Scalar>::infinity();
    if (i == 0 || i + 1 >= path.size()) return none; // the ends are not corners
    const Vec2 in = path[i] - pointAlong(path, i, -1, window);
    const Vec2 out = pointAlong(path, i, +1, window) - path[i];
    const Scalar la = length(in), lb = length(out);
    if (!(la > 0) || !(lb > 0)) return none;
    const Vec2 u = in * (Scalar(1) / la), w = out * (Scalar(1) / lb);
    const Scalar cr = std::abs(cross(u, w)), dt = dot(u, w);
    if (cr == 0) return dt > 0 ? none : Scalar(0); // straight on, or doubling back
    return std::min(la, lb) * (Scalar(1) + dt) / cr;
}

Scalar cornerSpeed(const ChassisParams& c, Scalar radius) {
    const Scalar none = std::numeric_limits<Scalar>::infinity();
    if (!chassisValid(c) || !(radius < none)) return none;
    const Scalar r = std::max(radius, Scalar(0));
    // 0 = no cornering limit (a chassis built by hand, #98): only a tank's turn rate is left.
    const bool lateral = c.maxLateralAccel > 0;
    if (c.minTurnRadius > 0) // wheeled: it cannot turn tighter than its radius anyway
        return lateral ? std::sqrt(c.maxLateralAccel * std::max(r, c.minTurnRadius)) : none;
    const Scalar byRate = c.turnRate * r;
    return lateral ? std::min(std::sqrt(c.maxLateralAccel * r), byRate) : byRate;
}

Scalar cornerSpeedCap(Vec2 pos, const ChassisParams& c, std::span<const Vec2> path, std::size_t next,
                      const CornerPlan& plan) {
    Scalar cap = std::numeric_limits<Scalar>::infinity();
    if (!chassisValid(c) || path.size() < 3 || next >= path.size()) return cap;
    const auto lookahead = [&](Scalar speed) {
        return std::max(plan.lookaheadMinM, plan.lookaheadS * speed);
    };
    const Scalar reach = c.maxSpeed * c.maxSpeed / (Scalar(2) * c.decel) + lookahead(c.maxSpeed);
    Scalar s = length(path[next] - pos); // path distance to waypoint i
    for (std::size_t i = next; i + 1 < path.size(); ++i) {
        if (i > next) s += length(path[i] - path[i - 1]);
        if (s > reach) break;
        const Scalar vc = cornerSpeed(c, cornerRadius(path, i, plan.windowM));
        if (!(vc < cap)) continue; // no limit here, or no lower than one nearer
        // The vehicle starts to turn when its carrot rounds the corner, one look-ahead before the waypoint:
        // that is where it must be down to vc.
        const Scalar room = std::max(s - lookahead(vc), Scalar(0));
        cap = std::min(cap, std::sqrt(vc * vc + Scalar(2) * c.decel * room));
    }
    return cap;
}

std::size_t pursuePath(VehicleState& v, const ChassisParams& c, std::span<const Vec2> path, std::size_t next,
                       Scalar lookahead, Scalar arriveRadius, const CornerPlan* corners) {
    if (next >= path.size()) return path.size();
    const Vec2 carrot = pursuitCarrot(v.pos, path, next, lookahead);
    const bool last = next + 1 == path.size();
    // Brake for the end of the path, not just for the carrot: cap the speed so the vehicle can still stop
    // within the path length left (to path[next], then along the rest), as stepVehicle() does for a goal.
    Scalar left = length(path[next] - v.pos);
    for (std::size_t k = next + 1; k < path.size(); ++k)
        left += length(path[k] - path[k - 1]);
    ChassisParams capped = c;
    if (chassisValid(c))
        capped.maxSpeed =
            std::min(c.maxSpeed,
                     std::sqrt(Scalar(2) * c.decel * std::max(left - arriveRadius * Scalar(0.5), Scalar(0))));
    // vehicles.md 9.5 (rule V3): and slow for the corners ahead.
    if (corners) capped.maxSpeed = std::min(capped.maxSpeed, cornerSpeedCap(v.pos, c, path, next, *corners));
    // The vehicle stops on the carrot only when the carrot is the path's last point. On the last segment
    // but still a look-ahead or more from its end, the carrot is a point on the way: steering at it as at
    // any other carrot lets rule V2 (9.4) pull the vehicle onto the segment, and the cap above already
    // brakes for the end. (Before #162 the whole last segment counted as "stop on the carrot", which braked
    // for a point 6 m ahead and so held every vehicle to sqrt(2 x decel x 5.5 m) on its final leg.)
    const bool stopOnCarrot = last && carrot == path[next];
    if (stepVehicle(v, capped, carrot, stopOnCarrot, arriveRadius) && last) return path.size();
    return next;
}

ArmourFacing facingOf(Vec2 heading, Vec2 target, Vec2 shooter, bool topAttack,
                      const VehicleDamageRules& rules) {
    return hullContactOf(heading, target, shooter, topAttack, rules).facing;
}

HullContact hullContactOf(Vec2 heading, Vec2 target, Vec2 shooter, bool topAttack,
                          const VehicleDamageRules& rules) {
    if (topAttack) return {.hit = true, .facing = ArmourTop};
    const Vec2 d = shooter - target;
    const Scalar dist = length(d);
    if (dist == 0) return {.hit = true, .facing = ArmourFront};
    const Scalar c = dot(heading, d);
    if (c >= rules.cosF * dist) return {.hit = true, .facing = ArmourFront};
    if (c <= -rules.cosR * dist) return {.hit = true, .facing = ArmourRear};
    return {.hit = true, .facing = ArmourSide, .side = std::int8_t(cross(heading, d) > 0 ? 1 : -1)};
}

Scalar penetrationChance(std::int32_t margin, std::int32_t penBand) {
    if (margin < 0) return 0;
    return std::min(Scalar(1), Scalar(margin + 1) / Scalar(penBand + 1));
}

VehicleOutcome pickOutcome(const std::array<std::int32_t, kVehicleOutcomeCount>& row, std::uint32_t u4) {
    std::int64_t sum = 0;
    for (std::size_t k = 0; k < kVehicleOutcomeCount; ++k) {
        sum += row[k];
        if (sum > static_cast<std::int64_t>(u4)) return static_cast<VehicleOutcome>(k);
    }
    return VehicleOutcome::NoEffect;
}

} // namespace simcore
