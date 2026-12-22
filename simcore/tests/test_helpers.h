#pragma once
// Helpers shared by the simcore tests. Header-only; include it from any test source.

#include <algorithm>
#include <cstdint>
#include <optional>
#include <utility>
#include <vector>

#include "simcore/commander.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/world.h"

namespace simcore {

// Test-only set-up for states the design's tests start from ("set a soldier's value to 70"). Declared a
// friend in world.h; never used by game code. Defined only here, so every test source sees the same class.
struct WorldTestAccess {
    static void setSuppression(World& w, std::uint32_t i, Scalar value, SuppressionState state, Tick last,
                               std::optional<Vec2> threat) {
        w.supp_[i] = value;
        w.suppState_[i] = static_cast<std::uint8_t>(state);
        w.lastSuppressedTick_[i] = last;
        w.hasThreat_[i] = threat ? 1 : 0;
        w.threatX_[i] = threat ? threat->x : 0;
        w.threatY_[i] = threat ? threat->y : 0;
    }
    // #823: a man's cover cell and the goal on its centre, as a take-cover walk leaves them.
    static void setCover(World& w, std::uint32_t i, CellXY c) {
        w.hasCover_[i] = 1;
        w.coverX_[i] = c.x;
        w.coverY_[i] = c.y;
        const Vec2 centre = GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y));
        w.goalX_[i] = centre.x;
        w.goalY_[i] = centre.y;
    }
    static void place(World& w, std::uint32_t i, Vec2 at) {
        w.posX_[i] = w.goalX_[i] = at.x;
        w.posY_[i] = w.goalY_[i] = at.y;
    }
    static void kill(World& w, std::uint32_t i) {
        w.hp_[i] = 0;
        w.leaveSlot(i); // as applyDamage: the dead hold no slot
    }
    // #928 (arcs.md 13): a soldier's gun yaw alone.
    // #929: a squad's packUntil / lay alone (the state hash and the snapshot refusals).
    static void setPackUntil(World& w, std::uint32_t squad, Tick t) { w.squads_[squad].packUntil = t; }
    static void setLay(World& w, std::uint32_t squad, Vec2 lay) { w.squads_[squad].lay = lay; }
    static void setLayState(World& w, std::uint32_t squad, bool has, Vec2 lay) {
        w.squads_[squad].hasLay = has;
        w.squads_[squad].lay = lay;
    }
    static void setGunYaw(World& w, std::uint32_t i, Vec2 yaw) {
        w.gunX_[i] = yaw.x;
        w.gunY_[i] = yaw.y;
    }
    // #928: a guard bearing alone (mode bearing), for the snapshot refusals.
    static void setGuard(World& w, std::uint32_t i, Vec2 g) {
        w.guardMode_[i] = 1;
        w.guardX_[i] = g.x;
        w.guardY_[i] = g.y;
    }
    // #928: a soldier's weapon cooldown alone (a test rig starts every gun from rest).
    static void setCooldown(World& w, std::uint32_t i, std::uint32_t ticks) { w.cooldown_[i] = ticks; }
    // #928: side `side` spots soldier `i` for good (the tests say "spotted"); set between steps, the spotting
    // pass only ever renews it.
    static void forceSpotted(World& w, PlayerId side, std::uint32_t i) {
        if (w.spottedUntil_.size() <= side) w.spottedUntil_.resize(std::size_t(side) + 1);
        for (auto& row : w.spottedUntil_)
            if (row.size() < w.posX_.size()) row.resize(w.posX_.size(), kNeverTick);
        w.spottedUntil_[side][i] = UINT32_MAX - 1;
    }
    // #106: a soldier's formation side (0 right, 1 left; hash and snapshot tests).
    static void setSide(World& w, std::uint32_t i, std::uint8_t side) { w.side_[i] = side; }
    static void setBroken(World& w, std::uint32_t squad, bool broken) { w.squads_[squad].broken = broken; }
    // #1364: the fall-back flag alone (formations.md 14.2: the route of a squad falling back).
    static void setFallingBack(World& w, std::uint32_t squad, bool on) { w.squads_[squad].fallingBack = on; }
    // #1286: the point a broken squad runs from (orders.md 6.2's "toward the threat"), and a mount state.
    static void setRunFrom(World& w, std::uint32_t squad, Vec2 from) {
        w.squads_[squad].hasRunFrom = true;
        w.squads_[squad].runFrom = from;
    }
    static void setMountState(World& w, std::uint32_t squad, MountState m) {
        w.squads_[squad].mountState = m;
    }
    // #837: a squad's path and its next waypoint (the arrival check reads them), a halt as the movement
    // step's MoveFailed makes it (after the drills step), and a man's "blocked this tick" mark.
    static void setPath(World& w, std::uint32_t squad, std::vector<Vec2> path, std::uint32_t next) {
        w.squads_[squad].path = std::move(path);
        w.squads_[squad].pathNext = next;
    }
    static void haltSquad(World& w, std::uint32_t squad) { w.stopSquad(squad); }
    static void setBlocked(World& w, std::uint32_t i, bool blocked) { w.blocked_[i] = blocked ? 1 : 0; }
    // #837: a squad's bound state (hash and snapshot tests).
    static void setBound(World& w, std::uint32_t squad, std::uint8_t phase, Tick tick, Vec2 from) {
        w.squads_[squad].boundPhase = phase;
        w.squads_[squad].boundTick = tick;
        w.squads_[squad].boundFrom = from;
    }
    // #420: a squad's slot order alone (hash and snapshot tests).
    static void setSlotOrder(World& w, std::uint32_t squad, std::vector<std::uint32_t> order) {
        w.squads_[squad].slotOrder = std::move(order);
    }
    // Opponent AI S2 (#208, opponent-ai.md 13 T-AI-10): a squad's smoke uses left, and a soldier's hp
    // (overwritten directly: no event, no shooter; used to show an hp drop alone makes no discharger smoke).
    static void setSmokeCharges(World& w, std::uint32_t squad, std::uint32_t n) {
        w.squads_[squad].smokeCharges = n;
    }
    static void setHp(World& w, std::uint32_t i, Scalar hp) { w.hp_[i] = hp; }
    // #839 (drills.md 6): a soldier wounded as the apply step does it (hp 0, no cover cell, no slot,
    // `wounded`, then his crawl), with no shot behind it; and a squad's lastShotAt alone ("shot at" without a
    // shooter).
    static void wound(World& w, std::uint32_t i) {
        w.hp_[i] = 0;
        w.hasCover_[i] = 0;
        w.leaveSlot(i);
        w.wounded_[i] = 1;
        w.startCrawl(i);
    }
    // #839: mark a man as inside building 0 or aboard squad 0's carrier without any table behind it, then run
    // the apply step alone on a lethal hit to each of `hit`: the casualties of one step with no other rule.
    static void markInside(World& w, std::uint32_t i) { w.slotBuilding_[i] = 0; }
    static void markAboard(World& w, std::uint32_t i) { w.aboard_[i] = 0; }
    static void strike(World& w, std::initializer_list<std::uint32_t> hit) {
        w.events_.clear();
        for (const auto i : hit)
            w.pendingDamage_[i] = Scalar(100);
        w.applyDamage();
    }
    // #839: soldier i's step was blocked last tick; a shot at squad `squad` landed this tick (the drills step
    // reads both between the steps that write them).
    static void setBlocked(World& w, std::uint32_t i) { w.blocked_[i] = 1; }
    static void setShotAtBy(World& w, std::uint32_t squad, std::uint32_t shooter) {
        if (w.shotAtBy_.size() <= squad) w.shotAtBy_.resize(w.squads_.size(), kNoSoldier);
        w.shotAtBy_[squad] = shooter;
    }
    // #839: casualty links alone, for the snapshot refusals (a save whose links cannot be is refused).
    static void setWounded(World& w, std::uint32_t i, bool v) { w.wounded_[i] = v ? 1 : 0; }
    static void setDragging(World& w, std::uint32_t i, std::uint32_t target) { w.dragging_[i] = target; }
    static void setLastShotAt(World& w, std::uint32_t squad, Tick t) { w.squads_[squad].lastShotAt = t; }
    // #1256 (crossing.md 5.5): transport.md 8 alone for carrier soldier `c` (no killer), this tick's deaths
    // from it, and a carry link alone for the snapshot refusals.
    static void carrierKilled(World& w, std::uint32_t c, VehicleOutcome fate) {
        w.events_.clear();
        w.deaths_.clear();
        w.carrierKilled(c, fate, kNoTarget, kNoWeapon);
    }
    static const std::vector<std::uint32_t>& deaths(const World& w) { return w.deaths_; }
    static void updateCarries(World& w) {
        w.events_.clear();
        w.updateCarries();
    }
    static void setAboard(World& w, std::uint32_t i, std::uint32_t carrier) { w.aboard_[i] = carrier; }
    static void setGarrisonState(World& w, std::uint32_t squad, GarrisonState g) {
        w.squads_[squad].garrisonState = g;
    }
    static void setBearing(World& w, std::uint32_t i, std::uint32_t target, CarryPhase phase, Tick lift) {
        w.bearing_[i] = target;
        w.carryPhase_[i] = static_cast<std::uint8_t>(phase);
        w.carryTick_[i] = lift;
    }
    // #1255 (crossing.md 4.2): one listed wounded man's crossing state alone (the hash test), and a whole
    // drag link (both directions), as the drag assignment leaves it.
    static void setCrossingWounded(World& w, std::uint32_t i, CrossingWoundedState st, Tick t) {
        w.crossingWounded_[i] = {st, t};
    }
    static void setOutcomeReason(World& w, MatchEndReason r) { w.outcome_.reason = r; }
    static void drag(World& w, std::uint32_t dragger, std::uint32_t target) {
        w.dragging_[dragger] = target;
        w.draggedBy_[target] = dragger;
    }
    // #1256: a whole carry link (both directions), as an assignment leaves it, in any phase.
    static void link(World& w, std::uint32_t i, std::uint32_t target, CarryPhase phase, Tick lift) {
        setBearing(w, i, target, phase, lift);
        w.carriedBy_[target] = i;
    }
    // Vehicle damage (#149, vehicles.md 8.9): a hull heading (unit vector), a soldier's weapon (kNoWeapon
    // "removes the shooter's weapon"), and the three damage states directly (hash and snapshot tests).
    static void setHeading(World& w, std::uint32_t i, Vec2 h) {
        w.headX_[i] = h.x;
        w.headY_[i] = h.y;
    }
    static void setWeapon(World& w, std::uint32_t i, std::uint32_t weapon) {
        w.weapon_[i] = weapon;
        w.target_[i] = kNoTarget;
    }
    static void setVehicleDamage(World& w, std::uint32_t i, bool immobilised, bool disarmed,
                                 Tick shakenUntil) {
        w.immobilised_[i] = immobilised ? 1 : 0;
        w.disarmed_[i] = disarmed ? 1 : 0;
        w.shakenUntil_[i] = shakenUntil;
    }
    // #174 (formations.md 10.1 rule 6): the goal a follower gets for `slotGoal` when its squad's path is
    // `path` and the leader walks to path[pathNext]. Sets the squad's path; nothing else changes.
    static Vec2 followerGoal(World& w, std::uint32_t squad, std::uint32_t member, Vec2 slotGoal,
                             std::vector<Vec2> path, std::uint32_t pathNext) {
        w.squads_[squad].path = std::move(path);
        w.squads_[squad].pathNext = pathNext;
        return w.followerGoal(w.squads_[squad], member, slotGoal);
    }
    // #150 (vehicles.md 8.6): an outcome mark for the next apply step, with no shot behind it (no killer).
    static void markVehicle(World& w, std::uint32_t i, VehicleOutcome o) { w.markVehicle(i, o); }
    // #1107: one armour hit (vehicles.md 8.4 steps 3-6) with a chosen contact, through the same
    // World::armourHit a shot uses: its draws, Bounce / Penetration event and marks. Called between steps,
    // the event is cleared by the next step; the marks are applied in it.
    static void armourHit(World& w, std::uint32_t firer, std::uint32_t target, std::uint32_t weapon,
                          HullContact contact, std::int32_t pen) {
        w.armourHit(firer, target, weapon, contact, pen);
    }
    // #1107: damage queued with no armour hit behind it (no shot path does this to an armoured target today:
    // the hook stands in for a future one), through the same World::queueHit every hit uses.
    static void queueHit(World& w, std::uint32_t target, Scalar damage, std::uint32_t firer,
                         std::uint32_t weapon) {
        w.queueHit(target, damage, firer, weapon);
    }
    static void setMeter(World& w, std::uint32_t point, std::int32_t meter) {
        w.points_[point].meter = meter;
    }
    // Indirect fire (#186, indirect-fire.md 10): put a round of `weapon` fired by `firer` (its squad and
    // side) into the rounds in flight, landing at I on the next step. It then lands through the real step 5b
    // path (landRound: blast, ranging count, Impact), like any launched round.
    static void queueRound(World& w, std::uint32_t firer, std::uint32_t weapon, Vec2 at,
                           Shell shell = Shell::HE) {
        const std::uint32_t squad = w.squadOf_[firer];
        w.rounds_.push_back({.id = w.nextRoundId_++,
                             .owner = w.owner_[firer],
                             .squad = squad,
                             .firer = firer,
                             .weapon = weapon,
                             .impact = at,
                             .landTick = w.tick_,
                             .rangingPoint = at,
                             .shell = shell});
    }
    // Mortar smoke (#196): a squad's mission shell, or the shell of round k in flight, alone (hash tests).
    static void setMissionShell(World& w, std::uint32_t squad, Shell s) { w.squads_[squad].missionShell = s; }
    static void setRoundShell(World& w, std::size_t k, Shell s) { w.rounds_[k].shell = s; }
    // A smoke round's cloud through the same World::addShellCloud a landing round uses.
    static void addShellCloud(World& w, std::uint32_t weapon, const SmokeShellRule& r, CellXY cell,
                              Tick start) {
        w.addShellCloud(weapon, r, cell, start);
    }
    static void setMoved(World& w, std::uint32_t i, bool moved) { w.moved_[i] = moved ? 1 : 0; }
    static bool moved(const World& w, std::uint32_t i) { return w.moved_[i] != 0; } // #1306
    // Recon optics (#423, combat.md 2.8 T-OPT-3): posture(T) as the next spotting pass would read it, the
    // tick of a soldier's last shot, and a squad's pace, each alone.
    static Scalar posture(const World& w, std::uint32_t i) { return w.spotPosture(i); }
    static void setLastShot(World& w, std::uint32_t i, Tick t) { w.lastShotTick_[i] = t; }
    static void setPace(World& w, std::uint32_t squad, MovePace p) { w.squads_[squad].pace = p; }
    // #212 (formations.md 11.7): a soldier's goal alone and a squad's moving flag alone (with setPosition
    // below, the inputs of "walking to cover", each without the others).
    static void setGoal(World& w, std::uint32_t i, Vec2 goal) {
        w.goalX_[i] = goal.x;
        w.goalY_[i] = goal.y;
    }
    static void setMoving(World& w, std::uint32_t squad, bool moving) { w.squads_[squad].moving = moving; }
    // #97: the cost layer soldier i's paths use (World::mobilityOf).
    static Mobility mobilityOf(const World& w, std::uint32_t i) { return w.mobilityOf(i); }
    // #97: a soldier's cached "drives" flag alone (a save where it disagrees with his unit row is refused).
    static void setDrives(World& w, std::uint32_t i, bool drives) { w.drives_[i] = drives ? 1 : 0; }
    // #96: a generic squad through World::spawnSquad itself, without the SpawnSquad command's cap checks:
    // the only way to a World one soldier or one squad past kMaxSoldiers / kMaxSquads (snapshot refusal).
    static void spawnUnchecked(World& w, PlayerId player, Vec2 at, std::uint32_t count) {
        w.spawnSquad(player, at, count, kNoUnitType, {0, 1});
    }
    // 5.2's p, the same function the blast draws against.
    // With destruction v2 (#848) the chance carries the storey factor of 7.1, as blast() sets it for the
    // burst.
    static Scalar blastChance(World& w, std::uint32_t j, std::uint32_t weapon, Vec2 at,
                              std::uint32_t target = kNoSoldier) {
        const HeWeaponRule& rule = *w.heRule(weapon);
        w.blast_ = w.blastBuilding(weapon, rule, at, target);
        const Scalar p = w.blastHitChance(j, rule, at);
        w.blast_ = {};
        return p;
    }
    // 3.4's scatter, the same function a launch uses (four draws from the world Rng).
    static Vec2 scatter(World& w, Vec2 from, Vec2 p, Scalar s) { return w.scatter(from, p, s); }
    static Rng rng(const World& w) { return w.rng_; }
    // Smoke (#195, combat.md 6.10): add a cloud of `source` centred on `cell`, active from `start`, through
    // the same World::addCloud the Smoke order uses (cap included); step 1b then drops and layers it as any
    // cloud.
    static void addCloud(World& w, SmokeSource source, CellXY cell, Tick start) {
        w.addCloud(source, cell, start);
    }
    // The smoke layer and the opacity gameplay reads, as built by the last step (for tick() - 1).
    static Scalar layer(const World& w, CellXY c) {
        return w.smokeLayer_[std::size_t(c.y) * w.config_.grid->width() + std::size_t(c.x)];
    }
    static Scalar sight(const World& w, CellXY a, CellXY b) { return w.sightOpacity(a, b); }
    // Blast dust (#939, weather.md 5): a dust cloud of `weapon` on `cell` through the same
    // World::addDustCloud a landing round uses (its cap included), active from tick() + 1; `rule` replaces
    // the weapon's blast_dust row (a longer-lived cloud). dust(c) and seen(c) as built by the last step, and
    // the observed check's ray.
    static void addDust(World& w, std::uint32_t weapon, CellXY cell, const BlastDustWeapon* rule = nullptr) {
        w.addDustCloud(weapon, rule ? *rule : *w.dustRule(weapon), cell);
    }
    static Scalar dustLayer(const World& w, CellXY c) {
        return w.dustLayer_[std::size_t(c.y) * w.config_.grid->width() + std::size_t(c.x)];
    }
    static Scalar seenLayer(const World& w, CellXY c) {
        return w.seenLayer_[std::size_t(c.y) * w.config_.grid->width() + std::size_t(c.x)];
    }
    static Scalar smokeSight(const World& w, CellXY a, CellXY b) { return w.smokeSightOpacity(a, b); }
    // The cells step 1b wrote this tick (smoke, dust or both), in the order it found them.
    static const std::vector<std::uint32_t>& smokeSet(const World& w) { return w.smokeSet_; }
    // #938 (weather.md 4.2): formations.md 11.1's rank(c) against Q's cell, which reads the grid-only walk.
    static std::uint32_t coverRank(const World& w, CellXY c, CellXY q) { return w.coverRank(c, q); }
    // #1323 (height-sight.md 2.4): the same rank with c judged at stance `s` (Q crouched), and the stance's
    // height (negative when height in sight is off).
    static std::uint32_t coverRankAs(const World& w, CellXY c, CellXY q, int stance) {
        return w.coverRank(c, q, w.stanceHeight(static_cast<World::Stance>(stance)));
    }
    static Scalar stanceHeight(const World& w, int stance) {
        return w.stanceHeight(static_cast<World::Stance>(stance));
    }
    // #1323: a garrisoned man's slot floor alone (the same facade cell, another storey).
    static void setSlotFloor(World& w, std::uint32_t i, std::int32_t floor) { w.slotFloor_[i] = floor; }
    // #1323: one direct shot through World::fire (Shot, hit roll, cover, damage queued for the apply step).
    static void fire(World& w, std::uint32_t shooter, std::uint32_t target) {
        w.fire(shooter, target, length(w.soldierPosition(target) - w.soldierPosition(shooter)));
    }
    // indirect-fire.md 1 "observed" for `side` at P (#227: elevated observers, buildings.md 7.2).
    static bool observed(const World& w, PlayerId side, Vec2 p) { return w.observed(side, p); }
    static std::size_t cloudCount(const World& w) { return w.clouds_.size(); }
    static const std::vector<SmokeCloud>& clouds(const World& w) { return w.clouds_; }
    // Building fire (#1036, building-fire.md 16 "hook F"): add F fire points to building b through the same
    // World::addFirePoints an HE impact uses (capped, nothing on a ruin). Called between steps, it acts as an
    // impact in step 5 of the next tick: ignition only in that tick's fire step. setFire writes the fire
    // state directly (the hash and snapshot tests).
    static void addFirePoints(World& w, std::uint32_t b, std::int32_t points) { w.addFirePoints(b, points); }
    static void setFire(World& w, std::uint32_t b, std::int32_t points, std::int32_t tick,
                        std::int32_t cause) {
        w.fireF_[b] = points;
        w.fireT_[b] = tick;
        w.fireCause_[b] = cause;
    }
    // Building damage (#295, buildings.md 19.13 "hook P"): add P damage points to building b for firer F and
    // weapon W through the same World::addBuildingDamage an HE impact uses. Called between steps, it acts as
    // an impact in step 5 of the next tick: the state changes only in that tick's damage step.
    // `face` (default none) is the face the points also go to (destruction.md 8.1).
    static void addBuildingDamage(World& w, std::uint32_t b, std::int32_t points, std::uint32_t firer,
                                  std::uint32_t weapon, std::uint32_t face = kNoFace) {
        w.addBuildingDamage(b, points, firer, weapon, face);
    }
    // Faces (#614, destruction.md 15 "hooks"): `points` on face f of building b (F capped at max_points),
    // D(b) untouched. Called between steps; the holed flag and the state follow in the next damage step.
    static void addFacePoints(World& w, std::uint32_t b, std::uint32_t f, std::int32_t points) {
        w.bldFace_[b][f] = std::min(w.bldFace_[b][f] + points, w.rules_->destruction.maxPoints);
    }
    static void setFallenHalf(World& w, std::uint32_t b, std::uint8_t half) { w.bldFallen_[b] = half; }
    // Hand grenades (#850, destruction-v2.md 7.2): a grenade in the air as a throw leaves it, a squad's
    // grenades left and a soldier's ready tick, set alone (hash, snapshot and landing tests).
    static void addGrenade(World& w, std::uint32_t thrower, std::uint32_t b, Vec2 at, std::int32_t storey,
                           bool in, Tick landTick) {
        w.grenadesAir_.push_back(
            {.thrower = thrower, .building = b, .at = at, .storey = storey, .in = in, .landTick = landTick});
    }
    // World::throwGrenade called directly, as step 4 calls it for a man who would fire at `target` now.
    static bool throwGrenade(World& w, std::uint32_t thrower, std::uint32_t target) {
        return w.throwGrenade(thrower, target);
    }
    static void setGrenades(World& w, std::uint32_t squad, std::uint32_t n) { w.squads_[squad].grenades = n; }
    static void setGrenadeReady(World& w, std::uint32_t i, Tick t) { w.grenadeReady_[i] = t; }
    // D(b) and every face of b back to 0, holed flags too (the state does not move below state 1's
    // threshold): a tally of the points one step adds.
    static void clearBuildingDamage(World& w, std::uint32_t b) {
        w.bldDamage_[b] = 0;
        std::fill(w.bldFace_[b].begin(), w.bldFace_[b].end(), 0);
        std::fill(w.bldFaceHoled_[b].begin(), w.bldFaceHoled_[b].end(), 0);
        if (w.sectionsOn_) { // destruction v2 (#848): sections, roof cells and storeys are building damage
                             // too
            for (World::SectionState& s : w.sections_[b])
                s = World::SectionState{};
            for (World::RoofCell& r : w.roofs_[b])
                r = World::RoofCell{};
            std::fill(w.floorPts_[b].begin(), w.floorPts_[b].end(), 0);
        }
    }
    // A struck round of `weapon` on garrisoned man `target` from `shooter`'s position (the hit roll passes
    // and the block roll strikes: p 1, block_chance 1; block_pen 99 so the round stops and nobody is hurt),
    // through World::resolveShot. Called between steps; the points count in the next damage step.
    static void strikeGarrison(World& w, std::uint32_t shooter, std::uint32_t target, std::uint32_t weapon) {
        const Vec2 from = w.soldierPosition(shooter);
        CoverEffect c = w.coverRow(target, cellOf(from), true);
        c.blockChance = 1;
        c.blockPen = 99;
        w.resolveShot(shooter, target, weapon, Scalar(1), c, from);
    }
    // The cover row and HE exposure man i reads against a threat at cell `threat` (buildings.md 19.4,
    // destruction.md 8.2).
    static CoverEffect coverOf(const World& w, std::uint32_t i, CellXY threat) {
        return w.coverRow(i, threat, true);
    }
    static Scalar heInsideOf(const World& w, std::uint32_t i) {
        return w.heInside(w.slotBuilding_[i], {w.slotX_[i], w.slotY_[i]}, w.slotFloor_[i]);
    }
    // Destruction v2 (#848): a burst of `weapon` at I as a direct shot makes it (`target` aimed at), and the
    // burst of the breach charge `blast()` runs for a charge at I. Called between steps; the points count in
    // the next destruction step.
    static void directBlast(World& w, std::uint32_t firer, std::uint32_t weapon, Vec2 at,
                            std::uint32_t target) {
        w.blast(firer, weapon, *w.heRule(weapon), at, at, target);
    }
    static void chargeBlast(World& w, std::uint32_t firer, Vec2 at) {
        w.blast(firer, w.breachWeapon_, w.breachBlast_, at, at);
    }
    // Destruction v2 (#848, destruction-v2.md 14): a struck round's points on the section of target's slot,
    // as resolveShot lands them (same code), and the destruction step that follows, between steps.
    static void strikeBuilding(World& w, std::uint32_t shooter, std::uint32_t target, std::uint32_t weapon) {
        w.landStruckRound(target, shooter, weapon);
    }
    // The same for slot (cell, floor) of building b with nobody on it (the man may have died).
    static void strikeSlot(World& w, std::uint32_t shooter, std::uint32_t b, CellXY cell, std::int32_t floor,
                           std::uint32_t weapon) {
        w.landStruckAt(b, cell, floor, shooter, weapon);
    }
    // The wall section / roof cell / storey points of the tests, set directly (snapshot and hash tests).
    static void setSectionPoints(World& w, std::uint32_t b, std::uint32_t i, std::int32_t p) {
        w.sections_[b][i].points = p;
    }
    static void setFloorPoints(World& w, std::uint32_t b, std::int32_t k, std::int32_t p) {
        w.floorPts_[b][std::size_t(k)] = p;
        w.bldTouched_[b] = 1;
    }
    static void setSectionState(World& w, std::uint32_t b, std::uint32_t i, std::uint8_t s) {
        w.sections_[b][i].state = s;
    }
    static void setStanding(World& w, std::uint32_t b, std::int32_t n) { w.standing_[b] = n; }
    static void setRoofPoints(World& w, std::uint32_t b, CellXY c, std::int32_t p) {
        w.roofs_[b][cellRank(w.buildings_[b], c)].points = p;
    }
    static World::RoofCell& roofCellRef(World& w, std::uint32_t b, CellXY c) {
        return w.roofs_[b][cellRank(w.buildings_[b], c)];
    }
    static void setRoofState(World& w, std::uint32_t b, CellXY c, std::uint8_t s) {
        World::RoofCell& r = roofCellRef(w, b, c);
        r.state = s;
        r.points = std::max(r.points, s == 2 ? 24 : (s == 1 ? 8 : 0));
    }
    // Destruction (#612, destruction.md 15 "hooks"): P points on prop p through the capped add an impact
    // makes, and prop p set to state s as the destruction step does (rows, costs, stateTick = the current
    // tick, one path-finder refresh). Both are called between steps.
    static void addPropPoints(World& w, std::uint32_t p, std::int32_t points) {
        w.props_[p].points = std::min(w.props_[p].points + points, w.rules_->destruction.maxPoints);
    }
    static void setPropStateTick(World& w, std::uint32_t p, Tick t) { w.props_[p].stateTick = t; }
    static void setPropState(World& w, std::uint32_t p, std::int32_t s) {
        w.setPropState(p, s);
        w.paths_->finder().refreshCosts();
    }
    // Destruction cells (#613, destruction.md 15 "hooks"): `points` on cell c in class `cls` through the add
    // an impact makes (the destruction step of the next tick applies them), and the state of a table entry
    // set as the step does (rows, costs; the points are raised to the state's threshold).
    static void addStruckPoints(World& w, std::uint32_t weapon, CellXY c) { w.addStruckPoints(weapon, c); }
    static void addCellPoints(World& w, CellXY c, DestructionClass cls, std::int32_t points) {
        w.addCellPoints(std::uint32_t(c.y) * w.config_.grid->width() + std::uint32_t(c.x), cls, points);
    }
    // cellsOn() read, and set (a save made as if the cell rules were off); the table itself, to make one that
    // cannot be (the snapshot load must refuse it).
    static void settleCell(World& w, CellXY c) { w.settleCell(c); }
    static void setGroundRevision(World& w, std::uint32_t v) { w.groundRev_ = v; } // #851
    static bool cellsOn(const World& w) { return w.cellsOn_; }
    static void setCellsOn(World& w, bool on) { w.cellsOn_ = on; }
    static std::vector<CellDamage>& cellTable(World& w) { return w.cellDamage_; }
    // Lone trees (#617): the per-tree state (to make one that cannot be: the snapshot load must refuse it),
    // and the fall direction rule alone.
    static auto& treeStates(World& w) { return w.trees_; }
    // Vehicle wrecks (#1335): the hulk list (to make one that cannot be: the snapshot load must refuse it),
    // and the spotting test of one observer and one target where they stand (T-HULK-8), with the range it
    // starts from (eye x signature: open ground, no concealment).
    static std::vector<Hulk>& hulkList(World& w) { return w.hulks_; }
    static std::int32_t hulkStopPen(const World& w, std::size_t k) { return w.hulkStopPen(w.hulks_[k]); }
    // The hulk step alone, for vehicle v dying with `fate` (no other step of the tick runs).
    static void hulkStep(World& w, std::uint32_t v, VehicleOutcome fate) {
        w.hulkNew_.push_back({.vehicle = v, .died = true, .fate = fate});
        w.updateHulks();
    }
    static Pathfinder pathFinder(const World& w) { return w.paths_->finder(); } // a copy
    static bool spotsNow(const World& w, std::uint32_t o, std::uint32_t t) {
        const Vec2 from = w.soldierPosition(o);
        return w.spots(o, w.soldierEye(o), from, cellOf(from), t, w.spotSignatureOf(t), w.soldierPosition(t),
                       LosHeights{.a = w.sightHeight(o), .b = w.sightHeight(t)});
    }
    static Scalar openSpotRange(const World& w, std::uint32_t o, std::uint32_t t) {
        return w.soldierEye(o) * w.spotSignatureOf(t);
    }
    static std::int32_t fallDirection(Vec2 away) { return World::fallDirection(away); }
    static void setCellState(World& w, CellXY c, DestructionClass cls, std::int32_t state) {
        CellDamage* e =
            w.touchCell(std::uint32_t(c.y) * w.config_.grid->width() + std::uint32_t(c.x), cls, true);
        e->state = state;
        e->points =
            std::max(e->points, state > 0 && std::size_t(state) < w.rules_->destruction.cls(cls).states.size()
                                    ? w.rules_->destruction.cls(cls).states[std::size_t(state)].points
                                    : 0);
        w.settleCell(c);
        w.paths_->finder().refreshCosts();
    }
    static std::uint32_t cooldown(const World& w, std::uint32_t i) { return w.cooldown_[i]; }
    // Puts soldier i straight into a slot of b (World::takeSlot), skipping the walk and the door (trial
    // set-up).
    static void takeSlot(World& w, std::uint32_t i, std::uint32_t b, CellXY cell, std::int32_t floor) {
        w.takeSlot(i, b, cell, floor);
    }
    // Transport (#400, transport.md 15). queueDamage: `damage` points on soldier i from `shooter`, pending as
    // a shot's are, so the next step's apply phase (step 6) lands them (and kills, with every rule of that
    // step). unboard: soldier i is no longer aboard and his squad has no mount state (T-TRN-12's "the same
    // squad standing at the carrier's position").
    static void queueDamage(World& w, std::uint32_t i, Scalar damage, std::uint32_t shooter) {
        w.queueHit(i, damage, shooter, w.weapon_[shooter]);
    }
    // Breaching (#448, engineers.md 15 "hook A"): a charge on cell A for firer F (his squad and side), due in
    // step 5 of the next step. It then goes off through the same blast and gap code as a placed charge. The
    // building is A's, as when a Breach order is accepted. setBreachCharges: a squad's charges left, alone.
    static void setCharge(World& w, CellXY aim, std::uint32_t firer) {
        const std::optional<std::uint32_t> b = w.buildings_.at(aim);
        w.charges_.push_back({.aim = aim,
                              .building = b ? *b : kNoBuilding,
                              .owner = w.owner_[firer],
                              .firer = firer,
                              .squad = w.squadOf_[firer],
                              .blastTick = w.tick_});
    }
    static void setBreachCharges(World& w, std::uint32_t squad, std::uint32_t n) {
        w.squads_[squad].breachCharges = n;
    }
    // Vehicles on paths (#547, #162, vehicles.md 9.10). setPath: squad `s` now follows `path` (hand-made, no
    // A* search), as if that path had just arrived for a Move to its last point. squad: the squad itself,
    // to change one manoeuvre field alone (hash and snapshot tests).
    static void setPath(World& w, std::uint32_t s, std::vector<Vec2> path) {
        Squad& q = w.squads_[s];
        q.moving = true;
        q.destination = path.back();
        q.path = std::move(path);
        q.pathNext = 0;
        q.pathTicket = 0;
        w.clearManoeuvre(q);
    }
    static Squad& squad(World& w, std::uint32_t s) { return w.squads_[s]; }
    static void setSpeed(World& w, std::uint32_t i, Scalar speed) { w.speed_[i] = speed; }
    // transport.md 1 "stopped": whether men may use carrier squad `c`'s ramp now.
    static bool carrierStopped(const World& w, std::uint32_t c) { return w.carrierStopped(c); }
    // A soldier's position alone: his goal stays what the step last made it (place() sets both).
    static void setPosition(World& w, std::uint32_t i, Vec2 at) {
        w.posX_[i] = at.x;
        w.posY_[i] = at.y;
    }
    // Missiles (#384, vehicles.md 10.8). launchMissile: one missile of the shooter's weapon at `target` with
    // hit chance p, through the same World::launchMissile a shot uses (launch point, flight time, launch
    // order), without the Shot, the targeting checks or the cooldown: "N launches into a blocked line".
    // missile: missile k in flight, to change one field alone (hash and snapshot tests). board: soldier i
    // counts as aboard carrier squad `carrier` (only the flag: enough for the impact step's check).
    static void launchMissile(World& w, std::uint32_t shooter, std::uint32_t target, Scalar p) {
        w.launchMissile(shooter, target, w.weapon_[shooter],
                        length(w.soldierPosition(target) - w.soldierPosition(shooter)), p);
    }
    static MissileInFlight& missile(World& w, std::size_t k) { return w.missiles_[k]; }
    // #385: smoke reflex k, to change one field alone (hash and snapshot tests).
    static SmokeReflex& reflex(World& w, std::size_t k) { return w.reflexes_[k]; }
    static void board(World& w, std::uint32_t i, std::uint32_t carrier) { w.aboard_[i] = carrier; }
    static void unboard(World& w, std::uint32_t i) {
        w.aboard_[i] = kNoSquad;
        Squad& s = w.squads_[w.squadOf_[i]];
        s.mountState = MountState::None;
        s.mountCarrier = kNoSquad;
    }
};

// Every terrain class at normal speed for every mobility, no slope limit; features keep their default
// multiplier of 1 (no effect on movement). Grids used by moving squads need cost layers: since #143 a move
// on a grid follows an A* path, and a grid whose costs were never built is impassable everywhere.
inline TerrainRules openRules() {
    TerrainRules r;
    for (auto& row : r.multiplier)
        row.fill(Scalar(1));
    r.maxGradePct.fill(Scalar(1000));
    return r;
}

// #97: a mobility table for tables a test builds from CSV text. A World refuses tables whose vehicles have no
// usable chassis (worldConfigError()), so every fixture with a wheeled or tracked unit parses this after its
// units. The numbers are vehicles.md 2.1's (data/mobility.csv; test_data.cpp checks the real file).
inline constexpr const char* kTestMobilityCsv =
    "id,max_grade_pct,accel_ms2,decel_ms2,turn_rate_degs,"
    "min_turn_radius_m,pivot_angle_deg,max_lateral_accel_ms2,tight_cost_mult,manoeuvre_speed_ms\n"
    "foot,100,0,0,0,0,0,0,1,0\n"
    "wheeled,40,1.5,5.0,0,9,0,3.0,8,2.0\n"
    "tracked,60,1.2,4.0,20,0,45,3.0,8,2.0\n";
inline void parseTestMobility(DataLoadResult& out) {
    parseMobilityCsv(kTestMobilityCsv, "mobility.csv", out);
}

// #469: simcore has no formation numbers of its own, so a World built without data/ takes a table. This one
// holds data/formations.csv's values as of #420 (test_formation.cpp's "formations.csv: the shared test table
// matches the shipped data (#469)" reads the file and compares every field, so the two cannot drift). Use
// `.formations = &testFormations()` in a WorldConfig, or `tables.formations = testFormations()` in a
// hand-built DataTables.
inline const FormationTable& testFormations() {
    static const FormationTable table = [] {
        FormationTable t;
        for (FormationRow& r : t.rows) {
            r.leadS = 2;
            r.paceBandM = 2;
            r.hurryFactor = Scalar(1.25);
            r.easeFactor = Scalar(0.75);
            r.turnRateDegS = 90;
            r.reslotDeg = 60;
        }
        t.row(Formation::Line).sideSpacingM = 5;
        t.row(Formation::Wedge).sideSpacingM = 5;
        t.row(Formation::Wedge).backSpacingM = 5;
        t.row(Formation::Column).backSpacingM = 4;
        return t;
    }();
    return table;
}

// A fixture that parses its tables from CSV text gives them the test formations right after declaring its
// DataLoadResult (#469): a World refuses tables without a formations table.
inline void parseTestFormations(DataLoadResult& out) {
    out.tables.formations = testFormations();
}

// #96: generic SpawnSquad commands for `player` at `at`, this tick, that bring the World to exactly `total`
// soldiers (full squads of kMaxSquadSize, then the rest), and one step to run them.
inline void fillToSoldiers(World& w, std::uint32_t total, PlayerId player = 0, Vec2 at = {0, 0}) {
    for (std::uint32_t left = total - std::uint32_t(w.soldierCount()); left > 0;) {
        const std::uint32_t n = std::min(left, std::uint32_t(kMaxSquadSize));
        w.submit(
            {.tick = w.tick(), .player = player, .type = CommandType::SpawnSquad, .target = at, .count = n});
        left -= n;
    }
    w.step();
}

// #681: the garrison and building-damage numbers the T-BLD fixtures' expectations were derived with. Map 01
// moved to 24 m2 per soldier and 2 points per cell-floor (#667/#676); fixtures call this on their copy of
// the tables so the override lives in one place.
inline void applyFixtureBuildingRules(DataTables& d) {
    d.combat->garrison.m2PerSoldier = 40;
    d.combat->buildingDamage.pointsPerCellFloor = 1;
}

// Test-only access to a Commander's memo (friend in commander.h): sets one field of one squad's memo, so a
// snapshot test can show that field is in the hash without knowing where the snapshot puts its bytes (#486).
struct CommanderTestAccess {
    static void setBreachSent(Commander& c, std::uint32_t squad, bool v) { c.memo_[squad].breachSent = v; }
    static void setSentCharges(Commander& c, std::uint32_t squad, std::uint32_t v) {
        c.memo_[squad].sentCharges = v;
    }
    static void setNoBreachUntil(Commander& c, std::uint32_t squad, Tick v) {
        c.memo_[squad].noBreachUntil = v;
    }
    // #929: the tick of the commander's last Face for facing (arcs.md 8.2).
    static void setLastReface(Commander& c, std::uint32_t squad, Tick v) { c.memo_[squad].lastReface = v; }
    static Tick lastReface(const Commander& c, std::uint32_t squad) { return c.memo_[squad].lastReface; }
    // #1061 (opponent-ai.md 5.7): the garrison record of one squad, to change one field in a copy.
    static void setGarrisonBuilding(Commander& c, std::uint32_t squad, std::uint32_t v) {
        c.memo_[squad].garrisonBuilding = v;
    }
    static void setGarrisonPoint(Commander& c, std::uint32_t squad, std::uint32_t v) {
        c.memo_[squad].garrisonPoint = v;
    }
    static void setGarrisonT(Commander& c, std::uint32_t squad, Vec2 v) { c.memo_[squad].garrisonT = v; }
    static void setGarrisonEntered(Commander& c, std::uint32_t squad, bool v) {
        c.memo_[squad].garrisonEntered = v;
    }
    static void setGarrisonFaced(Commander& c, std::uint32_t squad, bool v) {
        c.memo_[squad].garrisonFaced = v;
    }
    // A contact as the think's contact pass would leave it (kept in squad order).
    static void putContact(Commander& c, const AiContact& ct) {
        auto it = std::lower_bound(c.contacts_.begin(), c.contacts_.end(), ct.squad,
                                   [](const AiContact& a, std::uint32_t q) { return a.squad < q; });
        if (it != c.contacts_.end() && it->squad == ct.squad)
            *it = ct;
        else
            c.contacts_.insert(it, ct);
    }
    static void setNoGarrisonUntil(Commander& c, std::uint32_t squad, Tick v) {
        c.memo_[squad].noGarrisonUntil = v;
    }
};

} // namespace simcore
