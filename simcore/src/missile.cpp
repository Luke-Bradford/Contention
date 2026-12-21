// Anti-tank missiles in flight (#384; docs/design/vehicles.md 10.5). A weapon with a missiles.weapons row
// leaves the tube when an instant weapon would resolve (World::fire, combat.md 3.3) and strikes some ticks
// later, at the start of the shooting step, if its target and its guidance are still there.

#include <algorithm>
#include <cmath>

#include "simcore/world.h"

namespace simcore {

namespace {

// A flight never lasts longer than this (an hour). The loader only asks for speed_mps > 0, so the quotient
// below can be huge (or not a number for a distance that is not finite): it is capped before it becomes a
// tick count.
constexpr Tick kMaxFlightTicks = 3600 * kTicksPerSecond;

// 10.5 rule 2: max(1, ceil(distance x 20 / speed_mps)).
Tick flightTicks(Scalar distance, Scalar speedMps) {
    const Scalar t = std::ceil(distance * Scalar(kTicksPerSecond) / speedMps);
    if (!(t >= Scalar(1))) return 1; // also a NaN
    if (t >= Scalar(kMaxFlightTicks)) return kMaxFlightTicks;
    return static_cast<Tick>(t);
}

} // namespace

const MissileWeaponRule* World::weaponMissile(std::uint32_t weapon) const {
    if (weapon >= missileRuleOf_.size() || missileRuleOf_[weapon] == kNoWeapon) return nullptr;
    return &rules_->missiles.weapons[missileRuleOf_[weapon]];
}

// Rule 2. The Shot, the firing record and the shot's suppression are already out (World::fire). Nothing is
// drawn. Shooters fire in index order, so appending keeps launch order with ties to the lower shooter index.
void World::launchMissile(std::uint32_t shooter, std::uint32_t target, std::uint32_t weapon, Scalar distance,
                          Scalar p) {
    missiles_.push_back({.shooter = shooter,
                         .target = target,
                         .weapon = weapon,
                         .launch = soldierPosition(shooter),
                         .elevated = elevated(shooter),
                         .hitChance = p,
                         .impactTick = tick_ + flightTicks(distance, weaponMissile(weapon)->speedMps)});
    warnOfMissile(missiles_.back());
}

// 10.6 rules 1-2. Only a command missile warns (a laser warner, or a crew that sees the launch; a
// fire-and-forget seeker is passive), and only a vehicle of a warned class. The reflex is scheduled when the
// squad could fire its dischargers this tick (combat.md 6.4: a discharger source, a charge left, the cooldown
// over) and has no reflex pending; whether it still can is checked again when it fires.
void World::warnOfMissile(const MissileInFlight& m) {
    const MissileRules& mr = rules_->missiles;
    if (weaponMissile(m.weapon)->guidance != MissileGuidance::Command) return;
    if (hp_[m.target] <= 0 || !mr.warningClasses[static_cast<std::size_t>(classOf(m.target))]) return;
    events_.push_back({.type = CombatEventType::MissileWarning,
                       .shooter = m.shooter,
                       .target = m.target,
                       .weapon = m.weapon});
    const std::uint32_t si = squadOf_[m.target];
    const Squad& s = squads_[si];
    if (s.smokeSource != SmokeSource::Discharger || s.smokeCharges == 0 || tick_ < s.smokeReadyTick) return;
    if (std::any_of(reflexes_.begin(), reflexes_.end(), [&](const SmokeReflex& r) { return r.squad == si; }))
        return;
    reflexes_.push_back({.squad = si, .toward = m.launch, .tick = tick_ + reactTicks_});
}

// 10.6 rule 3: at the start of the tick, before orders. The salvo goes toward the launch point exactly as a
// Smoke order would send it (World::launchSmoke: the same checks, charge, cooldown, clouds and
// SmokeLaunched). A check that fails now means nothing happens: it is a crew reflex, not an order, so there
// is no OrderDropped. (The order's gate for a squad inside a building, buildings.md 6.4, cannot apply: only a
// discharger squad gets a reflex, and a vehicle never garrisons.)
void World::fireSmokeReflexes() {
    if (reflexes_.empty()) return;
    std::size_t kept = 0;
    for (std::size_t k = 0; k < reflexes_.size(); ++k) {
        const SmokeReflex r = reflexes_[k];
        if (r.tick > tick_)
            reflexes_[kept++] = r;
        else
            launchSmoke(r.squad, r.toward);
    }
    reflexes_.resize(kept);
}

// Rule 3: every missile whose impact tick has come, in launch order; the others keep their order.
void World::resolveMissiles() {
    if (missiles_.empty()) return;
    std::size_t kept = 0;
    for (std::size_t k = 0; k < missiles_.size(); ++k) {
        const MissileInFlight m = missiles_[k];
        if (m.impactTick > tick_)
            missiles_[kept++] = m;
        else
            missileImpact(m);
    }
    missiles_.resize(kept);
}

// Rule 3 for one missile. Lost to a dead target or to command guidance: no draw. A fire-and-forget missile
// whose line from the launch point is blocked draws u0 against smoke_lost_ff. Otherwise the shot resolves as
// an instant one does from its hit roll on (World::resolveShot), with the hit chance kept from launch and
// everything about the target as it is now: its position and heading (the facing seen from L) and, for a
// soft target, its cover row against L's cell.
// Lead rulings (#384): a target that went aboard a carrier during the flight is lost like a dead one (a
// passenger is never a target, transport.md 6), and a command shooter who went aboard no longer guides.
void World::missileImpact(const MissileInFlight& m) {
    const auto lost = [&](MissileLostReason why) {
        events_.push_back({.type = CombatEventType::MissileLost,
                           .shooter = m.shooter,
                           .target = m.target,
                           .weapon = m.weapon,
                           .missileLost = why});
    };
    if (hp_[m.target] <= 0 || aboard(m.target)) return lost(MissileLostReason::Target);
    const CellXY at = cellOf(soldierPosition(m.target));
    const CellXY from = cellOf(m.launch);
    if (weaponMissile(m.weapon)->guidance == MissileGuidance::Command) {
        // height-sight.md 2.4, 7 (#1323): the operator's eye and the target, both now, so a target that
        // drives behind a crest during the flight is lost.
        if (hp_[m.shooter] <= 0 || aboard(m.shooter) ||
            sightOpacity(cellOf(soldierPosition(m.shooter)), at, elevatedPair(m.shooter, m.target),
                         {sightHeight(m.shooter), sightHeight(m.target)}) >= Scalar(1))
            return lost(MissileLostReason::Guidance);
        // Fire-and-forget: no heights (height-sight.md 2.4), the missile flies above the ground line.
    } else if (sightOpacity(from, at, m.elevated || elevated(m.target)) >= Scalar(1) &&
               rng_.chance(rules_->missiles.smokeLostFf)) {
        return lost(MissileLostReason::Smoke);
    }
    const bool usesCover = rules_->classSight(classOf(m.target)).usesCover;
    resolveShot(m.shooter, m.target, m.weapon, m.hitChance, coverRow(m.target, from, usesCover), m.launch);
}

} // namespace simcore
