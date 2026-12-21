// Indirect fire, direct HE and HE blast (#186, #187, docs/design/indirect-fire.md 1-5, 7, 8): the FireMission
// order, set-up, ranging, launches, rounds in flight, direct HE shots and the blast of an impact. World
// members; the tick order and the hooks into orders, halts and breaking are in world.cpp.

#include <algorithm>
#include <cmath>

#include "simcore/los.h"
#include "simcore/world.h"

namespace simcore {

namespace {

// "N s" in data means round(N x 20) ticks (combat.md, Terms).
Tick secondsToTicks(Scalar seconds) {
    return static_cast<Tick>(std::lround(seconds * Scalar(kTicksPerSecond)));
}

} // namespace

const HeWeaponRule* World::heRule(std::uint32_t weapon) const {
    if (weapon >= heRuleOf_.size() || heRuleOf_[weapon] == kNoWeapon) return nullptr;
    return &rules_->he.weapons[heRuleOf_[weapon]];
}

// 1 "indirect squad": the unit's first weapon (the leader's) has delivery indirect. Every member of such a
// squad carries it (spawnSquad), so whoever is the tube after succession fires the same weapon.
const HeWeaponRule* World::indirectRule(const Squad& s) const {
    if (s.members.empty()) return nullptr;
    const std::uint32_t type = unitType_[s.members.front()];
    if (type == kNoUnitType || config_.data->units[type].weapons.empty()) return nullptr;
    const HeWeaponRule* w = heRule(config_.data->units[type].weapons.front());
    return w && w->delivery == HeDelivery::Indirect ? w : nullptr;
}

// 1 "observed": some living ground soldier o of the side has distance(o, P) <= its eye (combat.md 2.6) and
// opacity(cell(o), cell(P)) < 1. Suppression, posture, signature and concealment do not apply. An elevated
// observer (buildings.md 7.2) counts out to eye x elevated_spot_mult with elevated LOS.
// weather.md 5.3 (#939): the ray reads smoke(c) only, not blast dust: the observer sees the fall of shot.
// 1.1 (#1212): an intermediate cell owned by F(P), the building or prop entry P is in, adds no feature term
// (its terrain and smoke still count); every other cell counts as in sightOpacity.
// height-sight.md 2.4 (#1323): the ray runs from h(o) to aim_point_m above H(cell(P)), so a reverse slope is
// unobserved.
bool World::observed(PlayerId side, Vec2 p) const {
    const CellXY pc = cellOf(p);
    struct Owned {
        const World* world;
        CellOwner owner;
    };
    const Owned fp{this, cellOwner(pc)};
    LosExempt exempt;
    if (fp.owner.kind != CellOwner::Kind::None)
        exempt = {[](const void* context, CellXY c) {
                      const Owned& o = *static_cast<const Owned*>(context);
                      return o.world->cellOwner(c) == o.owner;
                  },
                  &fp};
    const Scalar aim = reliefOn() ? rules_->heightSight.aimPointM : Scalar(-1);
    for (std::uint32_t o = 0; o < posX_.size(); ++o) {
        if (owner_[o] != side || hp_[o] <= 0 || aboard(o)) continue; // transport.md 6: passengers see nothing
        if (rules_->classSight(classOf(o)).air) continue;
        const Vec2 at = soldierPosition(o);
        const bool up = elevated(o);
        const Scalar range = soldierEye(o); // combat.md 2.6: the unit's optics count for the mortar too
        if (lengthSq(p - at) > range * range) continue;
        if (smokeSightOpacity(cellOf(at), pc, up, exempt, {sightHeight(o), aim}) < Scalar(1)) return true;
    }
    return false;
}

World::CellOwner World::cellOwner(CellXY c) const {
    if (const std::optional<std::uint32_t> b = buildingAt(c)) return {CellOwner::Kind::Building, *b};
    const std::vector<std::uint32_t>& at = propAt_.empty() ? propOwnerAt_ : propAt_;
    if (at.empty() || !config_.grid || !config_.grid->inBounds(c.x, c.y)) return {};
    const std::uint32_t p = at[std::size_t(c.y) * config_.grid->width() + std::size_t(c.x)];
    if (p == kNoProp) return {};
    return {CellOwner::Kind::Prop, p};
}

// 3.3 spread, n = adjust_rounds: n >= 1 narrows linearly with the observed impacts k; n = 0 (guided) is final
// when P is observed at the launch, else first.
Scalar World::spreadFor(const Squad& s, const HeWeaponRule& w, bool isObserved) const {
    const auto n = static_cast<std::uint32_t>(w.adjustRounds);
    if (n == 0) return isObserved ? w.spreadFinalM : w.spreadFirstM;
    const std::uint32_t k = std::min(s.hasRanging ? s.rangedCount : 0u, n);
    return w.spreadFirstM -
           (w.spreadFirstM - w.spreadFinalM) * static_cast<Scalar>(k) / static_cast<Scalar>(n);
}

Scalar World::missionSpread(std::uint32_t si) const {
    if (!rules_ || si >= squads_.size()) return 0;
    const Squad& s = squads_[si];
    const HeWeaponRule* w = indirectRule(s);
    if (!w || !s.missionActive) return 0;
    return spreadFor(s, *w, observed(s.owner, s.missionPoint));
}

Vec2 World::clampToMap(Vec2 p) const {
    if (!config_.grid) return p;
    const Scalar half = kCellSizeM * Scalar(0.5);
    p.x = std::clamp(p.x, half, static_cast<Scalar>(config_.grid->width()) * kCellSizeM - half);
    p.y = std::clamp(p.y, half, static_cast<Scalar>(config_.grid->height()) * kCellSizeM - half);
    return p;
}

// 3.4 steps 1-3. tri(s) = (u_a + u_b - 1) x s; the draws are always these four, in this order.
Vec2 World::scatter(Vec2 from, Vec2 p, Scalar s) {
    const Vec2 d = p - from;
    const Scalar len = length(d);
    const Vec2 u = len > 0 ? d * (Scalar(1) / len) : Vec2{1, 0}; // a FireMission has len >= min_range_m > 0
    const Vec2 v{-u.y, u.x};
    const Scalar ua = rng_.unit(), ub = rng_.unit();
    const Scalar a = (ua + ub - Scalar(1)) * s;
    const Scalar uc = rng_.unit(), ud = rng_.unit();
    const Scalar b = (uc + ud - Scalar(1)) * (s * rules_->he.deflectionRatio);
    return clampToMap(p + u * a + v * b);
}

void World::endMission(Squad& s, bool resetRanging) {
    s.missionActive = false;
    s.roundsLeft = 0;
    if (resetRanging) {
        s.hasRanging = false;
        s.rangingPoint = {};
        s.rangedCount = 0;
    }
}

// 3.1, after the ownership check. A squad with no living member ignores it silently (like Face). Refused:
// broken; not an indirect squad; a smoke shell for a weapon with no smoke.shells row (combat.md 6.5 rule 2b);
// P not finite, off the map, or distance(tube, P) outside [min_range_m, range_m] (both inclusive). Accepted:
// the squad halts as for Stop (set-up restarts only if it was moving: lead ruling #186), the mission starts
// with mission_rounds (the shell's, for smoke) and the shell, and the ranging is kept within reuse_radius_m
// of R ("shift fire") or restarts at P. A running mission is replaced, whatever the two shells are.
void World::orderFireMission(const Command& cmd) {
    Squad& s = squads_[cmd.squad];
    refreshLeader(s);
    if (s.leader == kNoSoldier) return;
    const HeWeaponRule* w = rules_ ? indirectRule(s) : nullptr;
    if (s.broken || !w) return dropOrder(cmd);
    // combat.md 6.5 rule 2b, before the range rule: a smoke mission needs the tube's weapon in smoke.shells.
    const SmokeShellRule* smoke = nullptr;
    if (cmd.shell == Shell::Smoke) {
        smoke = smokeShellRule(weapon_[s.leader]);
        if (!smoke) return dropOrder(cmd);
    }
    const Vec2 p = cmd.target;
    const Scalar dSq = lengthSq(p - soldierPosition(s.leader));
    bool valid = std::isfinite(dSq) && onMap(p);
    const Scalar maxRange = static_cast<Scalar>(config_.data->weapons[weapon_[s.leader]].rangeM);
    if (valid) valid = dSq >= w->minRangeM * w->minRangeM && dSq <= maxRange * maxRange;
    if (!valid) return dropOrder(cmd);
    stopSquad(cmd.squad);
    s.missionActive = true;
    s.missionPoint = p;
    s.roundsLeft = static_cast<std::uint32_t>(smoke ? smoke->missionRounds : w->missionRounds);
    s.missionShell = cmd.shell;
    const Scalar reuse = rules_->he.reuseRadiusM;
    if (!(s.hasRanging && lengthSq(s.rangingPoint - p) <= reuse * reuse)) s.rangedCount = 0;
    s.hasRanging = true;
    s.rangingPoint = p;
    reLayMortar(s, p); // arcs.md 6: a mission outside the laid sector re-lays (set-up restarts)
}

// Step 5b (3.6): every round due this tick lands, in list (launch) order, then leaves the list.
void World::resolveImpacts() {
    bool any = false;
    for (const RoundInFlight& r : rounds_)
        if (r.landTick <= tick_) {
            landRound(r);
            any = true;
        }
    if (any) std::erase_if(rounds_, [&](const RoundInFlight& r) { return r.landTick <= tick_; });
}

// 3.6: blast at I (5), the ranging count (3.3: the round was aimed at the squad's current R, and R is
// observed by the firing side now, positions as at the start of the tick), then the Impact event. A round
// lands even if its squad is gone; its firer keeps the kill credit. A smoke round (combat.md 6.5) has no
// blast: after the ranging count it adds one cloud at cell(I), active from the next tick (no Hit, damage,
// suppression or vehicle effect, and no RNG draw).
// Blast dust (#939, weather.md 5.1): an HE round of a blast_dust.weapons weapon, after the blast and the
// ranging count, adds a dust cloud at cell(I) unless that cell's terrain is in no_dust_terrain (a building
// cell's terrain is not: plaster and brick raise dust). No RNG draw. Direct HE (fireHe) raises none.
void World::landRound(const RoundInFlight& r) {
    if (r.shell == Shell::HE)
        if (const HeWeaponRule* w = heRule(r.weapon)) blast(r.firer, r.weapon, *w, r.impact, r.impact);
    if (r.squad < squads_.size()) {
        Squad& s = squads_[r.squad];
        if (s.hasRanging && s.rangingPoint == r.rangingPoint && observed(r.owner, s.rangingPoint))
            ++s.rangedCount;
    }
    if (r.shell == Shell::Smoke)
        if (const SmokeShellRule* sm = smokeShellRule(r.weapon))
            addShellCloud(r.weapon, *sm, cellOf(r.impact), tick_ + 1);
    if (r.shell == Shell::HE)
        if (const BlastDustWeapon* d = dustRule(r.weapon)) {
            const CellXY c = cellOf(r.impact);
            if (!rules_->blastDust.noDust[static_cast<std::size_t>(terrainOfCell(config_.grid, c))])
                addDustCloud(r.weapon, *d, c);
        }
    events_.push_back({.type = CombatEventType::Impact,
                       .shooter = r.firer,
                       .target = kNoSoldier,
                       .weapon = r.weapon,
                       .squad = r.squad,
                       .at = r.impact,
                       .indirect = true,
                       .shell = r.shell});
}

// Step 5c (3.2, 3.4), squads in index order. Only the tube (the leader) fires; the squad must be halted (a
// Face re-slot keeps the mission but launches nothing until it ends: lead ruling #186).
void World::launchRounds() {
    if (!rules_) return;
    const HeRules& he = rules_->he;
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        if (!s.missionActive || s.moving) continue;
        const HeWeaponRule* w = indirectRule(s);
        refreshLeader(s);
        const std::uint32_t tube = s.leader;
        if (!w || tube == kNoSoldier || disarmed_[tube])
            continue; // vehicles.md 8.5: a disarmed gun never fires
        if (tick_ < s.setUpTick + secondsToTicks(w->setupS) || cooldown_[tube] != 0) continue;
        const bool isObserved = observed(s.owner, s.missionPoint);
        // Adjust wait (3.3): observed adjustment is one round at a time, each watched before the next.
        if (s.rangedCount < static_cast<std::uint32_t>(w->adjustRounds) && isObserved &&
            std::any_of(
                rounds_.begin(), rounds_.end(), [&](const RoundInFlight& r) { return r.squad == si; }))
            continue;
        const Vec2 from = soldierPosition(tube);
        const Scalar dist = length(s.missionPoint - from);
        const Vec2 impact = scatter(from, s.missionPoint, spreadFor(s, *w, isObserved));
        const Scalar flight = (w->tofBaseS + w->tofPerKmS * dist / Scalar(1000)) * Scalar(kTicksPerSecond);
        const Tick tof = std::max<Tick>(1, static_cast<Tick>(std::lround(flight)));
        const std::uint32_t weapon = weapon_[tube];
        rounds_.push_back({.id = nextRoundId_++,
                           .owner = s.owner,
                           .squad = si,
                           .firer = tube,
                           .weapon = weapon,
                           .impact = impact,
                           .landTick = tick_ + tof,
                           .rangingPoint = s.rangingPoint,
                           .shell = s.missionShell});
        --s.roundsLeft;
        // 3.2: max(1, round(1200 / rof x m)), m = the tube's suppression cooldown_mult x the short-crew mult.
        // Set to the full interval (not minus one as for a direct shot): the countdown runs in step 3 of the
        // next ticks and the launch check comes after it, in 5c.
        Scalar m = Scalar(1);
        if (const SuppressionStateRule* st = stateRule(tube)) m *= st->cooldownMult;
        const auto living = static_cast<std::int32_t>(
            std::count_if(s.members.begin(), s.members.end(), [&](std::uint32_t k) { return hp_[k] > 0; }));
        if (living < he.shortCrewMinCrew) m *= he.shortCrewCooldownMult;
        const Scalar interval =
            Scalar(60 * kTicksPerSecond) / config_.data->weapons[weapon].roundsPerMinute * m;
        cooldown_[tube] = interval < Scalar(1) ? 1u : static_cast<std::uint32_t>(std::lround(interval));
        lastShotTick_[tube] = tick_; // firing reveals the tube (combat.md 2.1 posture firing)
        events_.push_back({.type = CombatEventType::RoundLaunched,
                           .shooter = tube,
                           .target = kNoSoldier,
                           .weapon = weapon,
                           .squad = si,
                           .at = s.missionPoint,
                           .shell = s.missionShell});
        if (s.roundsLeft == 0) {
            endMission(s, false);
            events_.push_back({.type = CombatEventType::FireMissionComplete,
                               .shooter = kNoSoldier,
                               .target = kNoSoldier,
                               .weapon = kNoWeapon,
                               .squad = si});
        }
    }
}

// 4: `direct` always fires HE; `direct_soft` only at a soft target (a class that uses cover), else the built
// armour-piercing shot. Without combat rules there is no he block: every shot is the built one.
const HeWeaponRule* World::directHeRule(std::uint32_t shooter, std::uint32_t target) const {
    if (!rules_) return nullptr;
    const HeWeaponRule* w = heRule(weapon_[shooter]);
    if (!w || w->delivery == HeDelivery::Indirect) return nullptr;
    if (w->delivery == HeDelivery::DirectSoft && !rules_->classSight(classOf(target)).usesCover)
        return nullptr;
    return w;
}

// 4 steps 1-4, in place of the built hit roll, block roll and damage step (combat.md 3.3). Targeting and the
// cooldown stay as built (updateCombat). s = lerp(spread_near_m, spread_far_m, d / range_m) / acc_mult, where
// acc_mult is the shooter's suppression acc_mult (1 for vehicles: they are never suppressed) x the
// vehicles.md 8.5 shaken acc_mult while the shooter is shaken (#149). scatter draws the four tri() draws (a
// along the line of fire, b = tri(s x deflection_ratio) across it) and clamps I into the map. No "fired at"
// or near-miss suppression (combat.md 4.1 rules 1-2): the blast's suppression is the only one, lastThreat =
// the shooter's position (5.3: you saw the tank).
void World::fireHe(std::uint32_t shooter, std::uint32_t target, Scalar distance, const HeWeaponRule& w) {
    const std::uint32_t weapon = weapon_[shooter];
    const WeaponDef& wd = config_.data->weapons[weapon];
    events_.push_back({CombatEventType::Shot, shooter, target, weapon});
    shooters_.push_back(shooter); // lastShotTick_ / lastShotSquad_ are written after targeting, as built
    // range_m >= 1 (weapons.schema.json), as for the built shot's d / range_m in fire().
    const Scalar frac = std::min(distance / Scalar(wd.rangeM), Scalar(1));
    Scalar s = w.spreadNearM + (w.spreadFarM - w.spreadNearM) * frac;
    if (const SuppressionStateRule* st = stateRule(shooter)) s /= st->accMult;
    if (shaken(shooter)) s /= rules_->vehicleDamage.shakenAccMult; // vehicles.md 8.5 (#149)
    const Vec2 from = soldierPosition(shooter);
    const Vec2 impact = scatter(from, soldierPosition(target), s);
    events_.push_back({.type = CombatEventType::Impact,
                       .shooter = shooter,
                       .target = kNoSoldier,
                       .weapon = weapon,
                       .squad = squadOf_[shooter],
                       .at = impact,
                       .indirect = false});
    blast(shooter, weapon, w, impact, from, target);
}

// buildings.md 8: the burst is in soldier j's own building (j is inside and cell(I) is a cell of his
// building).
bool World::burstInHisBuilding(std::uint32_t j, CellXY atCell) const {
    if (!inside(j)) return false;
    const std::optional<std::uint32_t> b = buildingAt(atCell);
    return b && *b == slotBuilding_[j];
}

// 5.1-5.2: p = f(d) x posture_exposure x cover_exposure(cover of j against cell(I)). A man inside a building
// (buildings.md 8): p = f(d) x he_exposure.inside for a burst in his building, else x he_exposure.outside; no
// posture factor and no directional cover.
Scalar World::blastHitChance(std::uint32_t j, const HeWeaponRule& w, Vec2 at) const {
    const Scalar d = length(soldierPosition(j) - at);
    if (d >= w.outerM) return 0;
    const Scalar f = d <= w.innerM ? Scalar(1) : (w.outerM - d) / (w.outerM - w.innerM);
    if (inside(j)) { // buildings.md 19.4: inside, the exposure of his building's current state
        const GarrisonRules& g = rules_->garrison;
        return f * (burstInHisBuilding(j, cellOf(at))
                        ? heInside(slotBuilding_[j], {slotX_[j], slotY_[j]}, slotFloor_[j]) * storeyFactor(j)
                        : g.heExposureOutside);
    }
    const HeRules& he = rules_->he;
    Scalar posture = he.exposureHalted;
    if (suppState_[j] == static_cast<std::uint8_t>(SuppressionState::Pinned))
        posture = he.exposurePinned;
    else if (moved_[j])
        posture = he.exposureMoving;
    const CoverClass c =
        coverAgainst(config_.grid, *rules_, cellOf(soldierPosition(j)), cellOf(at), true).cover;
    return f * posture * he.coverExposure[static_cast<std::size_t>(c)];
}

// 5: every living ground soldier of either side, in index order, positions as at the start of the tick.
// - Soft target (class uses cover): inside outer_m, exactly one rng.unit() draw; hit if < p (5.2).
// - Armoured target (5.4; a key of vehicle_damage.crew, #149): within vehicle_hit_m a roof hit: Hit, then
//   vehicles.md 8.4 steps 3-6 with facing top and pen = he_pen (u3 always, u4 on a penetration); further
//   out but within inner_m, a shaken mark if damage >= shake_min_damage (no hit, no draw). Tables without
//   vehicle_damage keep the interim step of #186 for every other ground class: he_pen against armour_top,
//   no draw, no shaken mark.
// - Suppression (5.3) to every suppressible soldier inside supp_radius_m, lastThreat = `threat`.
// Damage and suppression are pending until the apply step, as for shots.
// - Building damage (buildings.md 19.3, #295): a burst whose cell is a cell of building b adds
//   matrix[weapon].building points to D(b) and to the face nearest I (no draw); the state changes only in the
//   damage step, so this tick's exposures above read the state the building had at the start of the tick.
void World::blast(std::uint32_t firer, std::uint32_t weapon, const HeWeaponRule& w, Vec2 at, Vec2 threat,
                  std::uint32_t target) {
    const WeaponDef& wd = config_.data->weapons[weapon];
    const CellXY atCell = cellOf(at);
    addPropImpact(weapon, w, at); // destruction.md 3.3: the props near the burst (no draw)
    addCellImpact(weapon, at);    // and the cells: lines, woods, ground (#613)
    addTreeImpact(weapon, at);    // and the lone trees (#617)
    // destruction.md 3.3: the building takes matrix[W].building, and the face nearest I gets the same (8.1).
    // With destruction v2 (destruction-v2.md 4) the same points also land on a wall section or roof cell and
    // a storey; the exposures below read the storey factor of 7.1 (sections.cpp).
    blast_ = blastBuilding(weapon, w, at, target);
    if (damageOn())
        if (buildingAt(atCell)) landImpactOnBuilding(firer, weapon, w, at, target);
    for (std::uint32_t j = 0; j < posX_.size(); ++j) {
        if (hp_[j] <= 0 || aboard(j)) continue; // transport.md 6: a passenger is never hit or suppressed
        const ClassSight& cs = rules_->classSight(classOf(j));
        if (cs.air) continue;
        const Scalar d = length(soldierPosition(j) - at);
        bool hit = false, damages = false;
        if (armoured(j)) { // 5.4 with vehicle damage (#149)
            if (d <= w.vehicleHitM) {
                events_.push_back({CombatEventType::Hit, firer, j, weapon});
                armourHit(firer, j, weapon, {.hit = true, .facing = ArmourTop}, wd.hePen); // #1107: no side
            } else if (d <= w.innerM && wd.damage >= Scalar(rules_->vehicleDamage.shakeMinDamage)) {
                markVehicle(j, VehicleOutcome::Shaken);
            }
        } else if (cs.usesCover) {
            if (d < w.outerM) {
                const Scalar p = blastHitChance(j, w, at);
                hit = damages = rng_.unit() < p;
            }
        } else if (d <= w.vehicleHitM) {
            hit = true;
            const std::int32_t armour =
                unitType_[j] == kNoUnitType ? 0 : config_.data->units[unitType_[j]].armour[ArmourTop];
            damages = wd.hePen >= armour;
        }
        if (hit) events_.push_back({CombatEventType::Hit, firer, j, weapon});
        if (damages) queueHit(j, wd.damage, firer, weapon);
        if (suppressible(j) && d < w.suppRadiusM && wd.suppression > 0) {
            // buildings.md 8: a man inside takes m = 1 from a burst in his building, else the garrison
            // row's supp_mult; everyone else the cover class against cell(I) (5.3).
            Scalar m = 1;
            if (!burstInHisBuilding(j, atCell))
                m = coverRow(j, atCell, cs.usesCover).suppMult;
            else
                m = storeyFactor(j); // destruction-v2.md 7.1: 1 without sections
            gainSuppression(j, wd.suppression * (Scalar(1) - d / w.suppRadiusM) * m, &threat);
        }
    }
    blast_ = {};
}

} // namespace simcore
