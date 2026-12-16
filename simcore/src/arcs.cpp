// Firing arcs (#912, #928; docs/design/arcs.md 4): a vehicle listed in combat_rules.json -> arcs.turrets has
// a gun with its own yaw. The gun turns a fixed step each tick toward its target (or its guard) and fires
// only on a tick it is on that bearing. No angle is measured and no libm call is made: the rotation is
// turnToward() (vehicle.h), the same helper the hulls and formation headings use.

#include "simcore/world.h"

namespace simcore {

// 4.1 steps 1-3 for soldier i (isTurret(i), living and armed: updateCombat() checks that). `target` is the
// soldier the gun is to lay on, or kNoTarget for its guard (the hull heading, or the bearing G an order set).
// A dead or non-finite target counts as none. The gun reads the hull heading as it was at the end of the
// last tick (movement is step 8), so with guard `hull` it lags the hull by one tick (arcs.md 4.3 example 3).
// Returns whether the gun now lies exactly on the desired bearing: turnToward() returns that bearing itself
// once it is within one step, so the comparison is exact, not a tolerance.
bool World::gunStep(std::uint32_t i, std::uint32_t target) {
    const Vec2 gun{gunX_[i], gunY_[i]};
    Vec2 desired = guardMode_[i] != 0 ? Vec2{guardX_[i], guardY_[i]} : Vec2{headX_[i], headY_[i]};
    if (target < posX_.size() && hp_[target] > 0) {
        const Vec2 to = soldierPosition(target) - soldierPosition(i);
        const Scalar len = length(to);
        // Two soldiers on one spot cannot be enemies in range; if it happens the gun has nothing to turn to.
        desired = len > 0 ? to * (Scalar(1) / len) : gun;
    }
    const Vec2 turned = turnToward(gun, desired, rules_->arcs.turrets[turretOf_[unitType_[i]]].stepRad);
    gunX_[i] = turned.x;
    gunY_[i] = turned.y;
    return turned == desired;
}

// 4.2: the guard of listed vehicle i becomes the bearing from `from` to `to` (a world bearing, so the hull
// turning later does not move it). A zero-length bearing changes nothing.
void World::setGuard(std::uint32_t i, Vec2 from, Vec2 to) {
    const Vec2 v = to - from;
    const Scalar len = length(v);
    if (!(len > 0)) return;
    const Vec2 g = v * (Scalar(1) / len);
    guardMode_[i] = 1;
    guardX_[i] = g.x;
    guardY_[i] = g.y;
}

// 4.2: every listed vehicle of the squad returns to guard `hull` (Move without a final heading, Mount,
// Dismount, FallBack).
void World::resetGuard(const Squad& s) {
    for (const auto m : s.members)
        if (isTurret(m)) {
            guardMode_[m] = 0;
            guardX_[m] = 0;
            guardY_[m] = 0;
        }
}

UnitArc World::unitArc(std::uint32_t unitType) const {
    UnitArc a;
    if (!rules_ || !rules_->arcs.enabled || !config_.data || unitType >= config_.data->units.size()) return a;
    const std::string& id = config_.data->units[unitType].id;
    if (unitType < turretOf_.size() && turretOf_[unitType] != kNoTurret) {
        a.kind = UnitArc::Kind::Turret;
        a.traverseDegs = rules_->arcs.turrets[turretOf_[unitType]].traverseDegs;
    } else if (const TeamArc* t = rules_->arcs.team(id)) {
        a.kind = UnitArc::Kind::Team;
        a.arcDeg = t->arcDeg;
        a.setupS = t->setupS;
        a.teardownS = t->teardownS;
    }
    return a;
}

} // namespace simcore
