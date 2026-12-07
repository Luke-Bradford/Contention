#include "simcore/vehicle.h"

#include <algorithm>
#include <cmath>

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

// Turn unit vector `h` toward unit vector `dir` by at most `maxAngle` radians (0 <= maxAngle <= 0.5).
Vec2 turnToward(Vec2 h, Vec2 dir, Scalar maxAngle) {
    if (maxAngle <= 0) return h;
    const Scalar c = cosSmall(maxAngle);
    if (dot(h, dir) >= c) return dir; // within one step: face it exactly
    const Scalar s = cross(h, dir) >= 0 ? sinSmall(maxAngle) : -sinSmall(maxAngle);
    return normalised({h.x * c - h.y * s, h.x * s + h.y * c});
}

// The per-tick yaw limit must stay inside sinSmall/cosSmall's range.
constexpr Scalar kMaxTickAngle = Scalar(0.5);

} // namespace

std::optional<Mobility> vehicleMobility(UnitClass c) {
    switch (c) {
    case UnitClass::Mbt:
    case UnitClass::Ifv:
        return Mobility::Tracked;
    case UnitClass::Apc:
    case UnitClass::Truck:
    case UnitClass::Artillery:
    case UnitClass::AirDefence:
        return Mobility::Wheeled;
    case UnitClass::Infantry:
    case UnitClass::Engineer:
    case UnitClass::Helicopter:
    case UnitClass::Drone:
        break;
    }
    return std::nullopt;
}

bool chassisValid(const ChassisParams& c) {
    const bool turns = c.minTurnRadius > 0 || c.turnRate > 0; // wheeled radius, or tracked rate
    return c.maxSpeed >= 0 && c.accel > 0 && c.decel > 0 && c.minTurnRadius >= 0 && turns;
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
    if (tracked && !there) {
        // Pivot when the goal is well off the nose; otherwise slow until the arc fits the turn rate.
        if (cosA < c.pivotCos)
            targetSpeed = 0;
        else if (needed > 0)
            targetSpeed = std::min(targetSpeed, c.turnRate / needed);
    }
    if (v.speed < targetSpeed)
        v.speed = std::min(targetSpeed, v.speed + c.accel * kTickSeconds);
    else
        v.speed = std::max(targetSpeed, v.speed - c.decel * kTickSeconds);
    if (!there) {
        Scalar maxYaw = 0; // radians this tick
        if (tracked) {
            maxYaw = c.turnRate * kTickSeconds;
        } else {
            // Wheeled: yaw = distance rolled * curvature (0 = straight on). needed > 1 / radius means the
            // goal is inside the turning circle and cannot be reached by turning.
            // - Goal ahead: follow the arc through it exactly (pure pursuit); just inside the circle (5%
            //   slack), the tightest turn still passes within the arrive radius.
            // - Goal ahead and well inside: drive past it, straight on.
            // - Goal behind: drive on until it is comfortably outside the circle (needed <= 0.8 / radius),
            //   then loop back with the tightest turn. The margin keeps step-by-step drift from carrying the
            //   goal back inside the circle mid-loop, which would make the vehicle orbit.
            const Scalar maxCurve = Scalar(1) / c.minTurnRadius;
            Scalar curve = 0;
            if (cosA < 0) {
                if (needed <= maxCurve * Scalar(0.8)) curve = maxCurve;
            } else if (needed <= maxCurve) {
                curve = needed;
            } else if (needed <= maxCurve * Scalar(1.05)) {
                curve = maxCurve;
            }
            maxYaw = v.speed * kTickSeconds * curve;
        }
        v.heading = turnToward(v.heading, dir, std::min(maxYaw, kMaxTickAngle));
    }
    v.pos = v.pos + v.heading * (v.speed * kTickSeconds);
    return stopAtGoal && v.speed == 0 && length(goal - v.pos) <= arriveRadius;
}

std::size_t followPath(VehicleState& v, const ChassisParams& c, std::span<const Vec2> path, std::size_t next,
                       Scalar switchRadius, Scalar arriveRadius) {
    if (next >= path.size()) return path.size();
    if (next + 1 < path.size() && length(path[next] - v.pos) <= switchRadius) ++next;
    const bool last = next + 1 == path.size();
    if (stepVehicle(v, c, path[next], last, arriveRadius) && last) return path.size();
    return next;
}

} // namespace simcore
