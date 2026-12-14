// Hand grenades through windows (#850, docs/design/destruction-v2.md 7.2, 11.2, 12): a rifleman of a carrier
// squad who would fire at a man garrisoned on a low storey of a building 10 to 25 m away throws a grenade
// instead (step 4, one draw: in the window or off the frame), and `delay_s` later it lands (step 5): a room
// blast on the target's storey only, or an ordinary blast 0.5 m outside the wall line. A grenade gives no
// points to anything structural (its destruction.matrix row is zero for buildings, walls and roofs).
//
// RNG: one draw per throw (in or out), then one per man of the room inside outer_m (12, "RNG"); the men in
// soldier index order. Inert unless combat_rules.json has `destruction_v2` and the buildings can be damaged
// (sectionsOn_), and its grenade weapon is a weapons row.

#include <algorithm>
#include <cmath>
#include <cstdint>

#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/world.h"

namespace simcore {

namespace {

// "N s" in data means round(N x 20) ticks (combat.md, Terms); at least one tick.
Tick ticksOf(Scalar seconds) {
    const auto t = static_cast<Tick>(std::lround(seconds * Scalar(kTicksPerSecond)));
    return t < 1 ? 1 : t;
}

Vec2 centreOf(CellXY c) {
    return GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y));
}

} // namespace

// 7.2 "Who throws", called in step 4 for a soldier who would fire at `target` now (cooldown 0, a target the
// built rules picked): he throws instead when his squad has a grenade left (only carrier squads ever do: the
// spawn gives them), he is ready (`tick >= grenadeReadyTick`), he is outside every building, not aboard, not
// pinned and his squad not broken (a broken squad picks no target, combat.md 4.4, so that test only guards a
// caller that does not), the target is garrisoned on a storey <= max_floor (in_window has max_floor + 1
// entries, the loader checks) and the distance from him to the centre of the target's slot cell is in
// [min_range_m, throw_range_m]. A garrisoned man is never in a ruin (the ruin empties it). Returns true
// if he threw (the caller sets his weapon cooldown as for a shot). One draw: in the window if u <
// in_window[storey]; P is the slot cell's centre for a grenade that goes in, else the point 0.5 m outside the
// wall line along the outward normal of the slot's face. The grenade lands `delay_s` later.
bool World::throwGrenade(std::uint32_t thrower, std::uint32_t target) {
    if (!grenadeOn()) return false;
    const DestructionV2Rules::Grenade& g = rules_->destructionV2.grenade;
    Squad& s = squads_[squadOf_[thrower]];
    if (s.grenades == 0 || tick_ < grenadeReady_[thrower] || s.broken) return false;
    if (inside(thrower) || aboard(thrower)) return false;
    if (suppState_[thrower] == static_cast<std::uint8_t>(SuppressionState::Pinned)) return false;
    if (!inside(target)) return false;
    const std::uint32_t b = slotBuilding_[target];
    const std::int32_t storey = slotFloor_[target];
    if (storey < 0 || std::size_t(storey) >= g.inWindow.size()) return false;
    const CellXY slot{slotX_[target], slotY_[target]};
    const Vec2 centre = centreOf(slot);
    const Scalar dSq = lengthSq(centre - soldierPosition(thrower));
    if (dSq < g.minRangeM * g.minRangeM || dSq > g.throwRangeM * g.throwRangeM) return false;

    const bool in = rng_.unit() < g.inWindow[std::size_t(storey)];
    Vec2 p = centre;
    if (!in) {
        const BuildingInfo& info = buildings_[b];
        const std::uint32_t face = faceOfFacadeCell(info, slot);
        // A slot that is not on a facade cell has no wall line to drop at: it bursts at the slot's centre.
        if (face != kNoFace && face < info.faceNormal.size())
            p = centre + info.faceNormal[face] * (kCellSizeM * Scalar(0.5) + g.outOffsetM);
    }
    --s.grenades;
    grenadeReady_[thrower] = tick_ + ticksOf(g.cooldownS);
    grenadesAir_.push_back({.thrower = thrower,
                            .building = b,
                            .at = p,
                            .storey = storey,
                            .in = in,
                            .landTick = tick_ + ticksOf(g.delayS)});
    shooters_.push_back(thrower); // firing posture: he is seen, as for a shot
    CombatEvent ev;
    ev.type = CombatEventType::GrenadeThrown;
    ev.shooter = thrower;
    ev.target = target;
    ev.weapon = grenadeWeapon_;
    ev.squad = squadOf_[thrower];
    ev.building = b;
    ev.cell = slot;
    ev.storey = storey;
    ev.interior = in;
    ev.at = p;
    events_.push_back(ev);
    return true;
}

// 7.2 "It lands", step 5 (before the impacts and charges): every grenade due this tick, in throwing order,
// then off the list. One that went in lands as a room blast, unless its building is a ruin by now: then, like
// one that missed the window, it is an ordinary blast at P (a target that died or moved does not move P).
void World::landGrenades() {
    if (grenadesAir_.empty()) return;
    bool any = false;
    for (const GrenadeInFlight& g : grenadesAir_) {
        if (g.landTick > tick_) continue;
        any = true;
        const bool ruined = bldState_[g.building] == static_cast<std::int32_t>(BuildingDamageState::Ruined);
        const bool room = g.in && !ruined;
        CombatEvent ev;
        ev.type = CombatEventType::Impact;
        ev.shooter = g.thrower;
        ev.target = kNoSoldier;
        ev.weapon = grenadeWeapon_;
        ev.squad = squadOf_[g.thrower];
        ev.at = g.at;
        ev.indirect = false;
        ev.interior = room;
        events_.push_back(ev);
        if (room)
            roomBlast(g);
        else
            blast(g.thrower, grenadeWeapon_, grenadeBlast_, g.at, soldierPosition(g.thrower));
    }
    if (any) std::erase_if(grenadesAir_, [&](const GrenadeInFlight& g) { return g.landTick <= tick_; });
}

// 7.2 "in": every living man inside the building on the grenade's storey, either side, in index order, whose
// distance d from P is inside outer_m draws once with p = f(d) x room_exposure, f as for every blast (1
// inside inner_m, falling to 0 at outer_m); suppression weapon.suppression x (1 - d / supp_radius_m) to the
// men of the room inside supp_radius_m, lastThreat = the thrower's position. Nobody else is touched, and no
// points go to anything: walls and floors hold it.
void World::roomBlast(const GrenadeInFlight& g) {
    const WeaponDef& wd = config_.data->weapons[grenadeWeapon_];
    const DestructionV2Rules::Grenade& gr = rules_->destructionV2.grenade;
    const HeWeaponRule& w = grenadeBlast_;
    const Vec2 threat = soldierPosition(g.thrower);
    for (std::uint32_t j = 0; j < posX_.size(); ++j) {
        if (hp_[j] <= 0 || aboard(j)) continue;
        if (!inside(j) || slotBuilding_[j] != g.building || slotFloor_[j] != g.storey) continue;
        const ClassSight& cs = rules_->classSight(classOf(j));
        if (cs.air) continue;
        const Scalar d = length(soldierPosition(j) - g.at);
        if (cs.usesCover && d < w.outerM) {
            const Scalar f = d <= w.innerM ? Scalar(1) : (w.outerM - d) / (w.outerM - w.innerM);
            if (rng_.unit() < f * gr.roomExposure) {
                events_.push_back({CombatEventType::Hit, g.thrower, j, grenadeWeapon_});
                queueHit(j, wd.damage, g.thrower, grenadeWeapon_);
            }
        }
        if (suppressible(j) && d < w.suppRadiusM && wd.suppression > 0)
            gainSuppression(j, wd.suppression * (Scalar(1) - d / w.suppRadiusM), &threat);
    }
}

} // namespace simcore
