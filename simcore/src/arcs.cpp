// Firing arcs (#912, #928; docs/design/arcs.md 4): a vehicle listed in combat_rules.json -> arcs.turrets has
// a gun with its own yaw. The gun turns a fixed step each tick toward its target (or its guard) and fires
// only on a tick it is on that bearing. No angle is measured and no libm call is made: the rotation is
// turnToward() (vehicle.h), the same helper the hulls and formation headings use.

#include <algorithm>
#include <cmath>

#include "simcore/world.h"

namespace simcore {

namespace {

Scalar dot(Vec2 a, Vec2 b) {
    return a.x * b.x + a.y * b.y;
}

// "N s" in data means round(N x 20) ticks (arcs.md 1).
Tick secondsToTicks(Scalar seconds) {
    return static_cast<Tick>(std::lround(seconds * Scalar(kTicksPerSecond)));
}

} // namespace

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

// ---- S-ARC-2 (#929): directed teams (arcs.md 5), the mortar lay (6) and the squad reads (9) ----

// 5: the row of soldier i's team when his weapon is one of the team's directed weapons (a rifleman of an MG
// team carries a rifle: nullptr). Without the arcs block teamOf_ is empty and nobody is directed.
const TeamArc* World::directedTeam(std::uint32_t i) const {
    if (teamOf_.empty() || i >= unitType_.size()) return nullptr;
    const std::uint32_t type = unitType_[i];
    if (type >= teamOf_.size() || teamOf_[type] == kNoTurret) return nullptr;
    const auto& weapons = teamWeapons_[teamOf_[type]];
    if (std::find(weapons.begin(), weapons.end(), weapon_[i]) == weapons.end()) return nullptr;
    return &rules_->arcs.teams[teamOf_[type]];
}

// The row of the squad's unit (a squad is one unit type), whatever each man carries.
const TeamArc* World::teamOfSquad(const Squad& s) const {
    if (teamOf_.empty() || s.members.empty() || s.members.front() >= unitType_.size()) return nullptr;
    const std::uint32_t type = unitType_[s.members.front()];
    if (type >= teamOf_.size() || teamOf_[type] == kNoTurret) return nullptr;
    return &rules_->arcs.teams[teamOf_[type]];
}

// 5.2: set up = halted for round(setup_s x 20) ticks since setUpTick. (The caller tests `moving` separately.)
bool World::teamSetUp(const Squad& s, const TeamArc& t) const {
    return tick_ >= s.setUpTick + secondsToTicks(t.setupS);
}

// 5.1: dot(heading, normalise(to - from)) >= cos(arc / 2), written as dot(heading, d) >= cos x |d| so no
// division is made. cosHalf comes from cosDegreesSeries() at load (-1 for 360: always inside). The edge
// counts as inside; `to == from` (|d| = 0) is inside, a case that cannot occur between enemies in range.
bool World::inArc(Vec2 from, Vec2 to, Vec2 heading, Scalar cosHalf) {
    const Vec2 d = to - from;
    return dot(heading, d) >= cosHalf * length(d);
}

// 5.2 and 6: every halt that sets setUpTick (an arrival, a Stop to a moving squad, MoveFailed, rallying, a
// contact halt) stamps it here, and a listed mortar squad is laid. (Spawn lays a mortar squad in
// spawnSquad(), and becoming Garrisoned sets setUpTick of a listed team in entryStep().)
void World::markHalt(Squad& s) {
    s.setUpTick = tick_;
    layMortar(s);
}

// The arcs.mortars row of a squad whose first weapon is listed (and indirect); nullptr otherwise.
const MortarArc* World::mortarOfSquad(const Squad& s) const {
    // Bounds first: readSnapshot() calls this on a squad of a blob it has not finished checking (a failed
    // `require` does not stop the reads that follow), so no index is trusted here.
    if (mortarOf_.empty() || s.members.empty() || !s.hasLay || s.members.front() >= unitType_.size())
        return nullptr;
    const std::uint32_t type = unitType_[s.members.front()];
    if (type >= config_.data->units.size() || config_.data->units[type].weapons.empty()) return nullptr;
    const std::uint32_t weapon = config_.data->units[type].weapons.front();
    if (weapon >= mortarOf_.size() || mortarOf_[weapon] == kNoTurret) return nullptr;
    return &rules_->arcs.mortars[mortarOf_[weapon]];
}

// 6: at a halt L = the bearing from the tube (the leader) to the active mission's point, else the heading.
void World::layMortar(Squad& s) {
    if (!s.hasLay) return;
    s.lay = s.heading;
    if (!s.missionActive) return;
    const std::uint32_t tube = leaderFor(s);
    if (tube == kNoSoldier) return;
    const Vec2 d = s.missionPoint - soldierPosition(tube);
    const Scalar len = length(d);
    if (len > 0) s.lay = d * (Scalar(1) / len);
}

// 6, an accepted FireMission at P to a halted squad: inside +-lay_half_deg of L nothing more (the shift-fire
// rule of indirect-fire.md 3.2 applies); outside, L = the new bearing and set-up restarts. The ranging is not
// touched: the tube turns, it does not move.
void World::reLayMortar(Squad& s, Vec2 missionPoint) {
    const MortarArc* m = mortarOfSquad(s);
    if (!m) return;
    const std::uint32_t tube = leaderFor(s);
    if (tube == kNoSoldier) return;
    const Vec2 d = missionPoint - soldierPosition(tube);
    const Scalar len = length(d);
    if (!(len > 0)) return; // P == tube cannot be accepted (min_range_m > 0)
    const Vec2 b = d * (Scalar(1) / len);
    if (dot(b, s.lay) >= m->cosLayHalf)
        return; // the 5.1 test with arc = 2 x lay_half_deg (b and L are unit vectors)
    s.lay = b;
    s.setUpTick = tick_;
}

// 5.4: a halted directed team that accepts a moving order waits teardown_s with no new goals.
void World::startPacking(Squad& s) {
    const TeamArc* t = teamOfSquad(s);
    if (!t || !(t->teardownS > 0)) return;
    s.packUntil = tick_ + secondsToTicks(t->teardownS);
}

// 5.3, first in the drills step (7b), for each listed team in squad index order. A halted, set-up, not
// held-fire team that was shot at this tick, with no directed member holding a target, turns to face the
// shooter when he stood outside the arc (tested from the centroid, 5.1) and more than arriveRadius from the
// leader: exactly as if the player had sent Face(Qr) (the end of that turn is a halt, so the team sets up
// again), with an ArcReaim event. shotAtBy_ holds this tick's contact shooter (the first in shot order); he
// has not moved since he fired (movement is step 8).
void World::updateReaim() {
    if (!rules_ || !rules_->arcs.enabled || teamOf_.empty()) return;
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        const TeamArc* t = teamOfSquad(s);
        if (!t || !(t->arcDeg < Scalar(360))) continue; // no cone: nothing is outside it
        const std::uint32_t shooter = si < shotAtBy_.size() ? shotAtBy_[si] : kNoSoldier;
        if (shooter == kNoSoldier) continue; // 3: not shot at this tick
        if (s.moving || s.broken || s.fallingBack || s.garrisonState != GarrisonState::None ||
            s.mountState != MountState::None || s.fireMode == FireMode::HoldFire)
            continue;                    // 1
        if (!teamSetUp(s, *t)) continue; // 2: a team still setting up finishes first
        const std::uint32_t leader = leaderFor(s);
        if (leader == kNoSoldier) continue;
        bool busy = false; // 4: a directed member with a living target after step 4
        for (const auto m : s.members)
            if (hp_[m] > 0 && target_[m] != kNoTarget && hp_[target_[m]] > 0 && directedTeam(m)) busy = true;
        if (busy) continue;
        const std::optional<Vec2> centroid = centroidOf(s);
        if (!centroid) continue;
        const Vec2 q = soldierPosition(shooter);
        if (inArc(*centroid, q, s.heading, t->cosHalfArc)) continue; // 5: inside: nothing to turn for
        const Scalar dSq = lengthSq(q - soldierPosition(leader));
        if (!(std::isfinite(dSq) && dSq > config_.arriveRadius * config_.arriveRadius) || !onMap(q)) continue;
        Command face;
        face.type = CommandType::Face;
        face.squad = si;
        face.player = s.owner;
        face.target = q;
        orderFace(face);
        events_.push_back({.type = CombatEventType::ArcReaim,
                           .shooter = kNoSoldier,
                           .target = kNoSoldier,
                           .weapon = kNoWeapon,
                           .squad = si,
                           .at = q});
    }
}

std::optional<SquadArc> World::squadArc(std::uint32_t squad) const {
    if (squad >= squads_.size()) return std::nullopt;
    const TeamArc* t = teamOfSquad(squads_[squad]);
    if (!t) return std::nullopt;
    return SquadArc{squads_[squad].heading, t->arcDeg};
}

SquadSetUp World::squadSetUp(std::uint32_t squad) const {
    if (squad >= squads_.size()) return {};
    const Squad& s = squads_[squad];
    const TeamArc* t = teamOfSquad(s);
    if (!t) return {};
    if (s.moving)
        return tick_ < s.packUntil ? SquadSetUp{SetUpState::Packing, s.packUntil}
                                   : SquadSetUp{SetUpState::Moving, 0};
    const Tick ready = s.setUpTick + secondsToTicks(t->setupS);
    return tick_ < ready ? SquadSetUp{SetUpState::SettingUp, ready} : SquadSetUp{SetUpState::Ready, 0};
}

std::optional<SquadLay> World::squadLay(std::uint32_t squad) const {
    if (squad >= squads_.size()) return std::nullopt;
    const Squad& s = squads_[squad];
    const MortarArc* m = mortarOfSquad(s);
    const HeWeaponRule* w = m ? indirectRule(s) : nullptr;
    if (!m || !w) return std::nullopt;
    return SquadLay{s.lay, m->layHalfDeg, s.setUpTick + secondsToTicks(w->setupS)};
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
