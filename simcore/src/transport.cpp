// Infantry transport (#400, docs/design/transport.md 4-11): the Mount and Dismount orders, the order table of
// 4.3, the ramp step (one man per carrier per ramp interval, dismounts before boardings), passengers riding
// at their carrier's position, and the passengers of a carrier that dies (8). The shape follows the garrison
// (garrison.cpp, buildings.md 4-12) with a carrier in place of a building: the same stored order, the same
// approach and the same first-entry check.
//
// Passengers are out of the fight: spotting, targets, shots, blasts, near misses, casualty points and point
// presence skip them where those rules live (world.cpp, indirect.cpp, victory.cpp). The only RNG draws are
// 8's, one per passenger of a dying carrier, in soldier index order.

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

#include "simcore/building.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/world.h"

namespace simcore {

namespace {

// "N s" in data means round(N x 20) ticks (combat.md, Terms). `atLeastOne` for an interval.
Tick ticksOf(Scalar seconds, bool atLeastOne) {
    const auto t = static_cast<Tick>(std::lround(seconds * Scalar(kTicksPerSecond)));
    return atLeastOne && t < 1 ? 1 : t;
}

} // namespace

std::uint32_t World::carrierSeats(std::uint32_t s) const {
    if (s >= squads_.size() || seatsOf_.empty()) return 0;
    const Squad& q = squads_[s];
    if (q.members.size() != 1) return 0; // a carrier is a one-soldier squad (1)
    const std::uint32_t u = unitType_[q.members[0]];
    return u == kNoUnitType ? 0 : seatsOf_[u];
}

// |aboard(c)|: every soldier aboard, wounded included (crossing.md 5.5, #1256). Nobody else dead rides: a
// passenger who dies leaves his seat (8), and so does a wounded man who is lost.
std::uint32_t World::carrierPassengers(std::uint32_t s) const {
    std::uint32_t n = 0;
    for (std::uint32_t i = 0; i < aboard_.size(); ++i)
        n += aboard_[i] == s;
    return n;
}

bool World::isRider(const Squad& s) const {
    for (const auto m : s.members) {
        if (hp_[m] <= 0) continue;
        const ClassSight& cs = rules_->classSight(classOf(m)); // a generic soldier counts as infantry
        if (drives_[m] || !cs.usesCover || cs.air) return false;
    }
    return true;
}

std::uint32_t World::livingCount(const Squad& s) const {
    std::uint32_t n = 0;
    for (const auto m : s.members)
        n += hp_[m] > 0;
    return n;
}

// 1: pos(c) - h(c) x ramp_offset_m when that point is in the grid, passable on foot, not a building cell and
// has no feature; else pos(c). Without a grid always the first.
Vec2 World::rampPoint(std::uint32_t c) const {
    const std::uint32_t k = squads_[c].members[0];
    const Vec2 pos = soldierPosition(k);
    const Vec2 r = pos - soldierHeading(k) * rules_->transport.rampOffsetM;
    if (!config_.grid) return r;
    const GameplayGrid& grid = *config_.grid;
    const CellXY cell = cellOf(r);
    if (!grid.inBounds(cell.x, cell.y) ||
        !grid.passable(std::uint32_t(cell.x), std::uint32_t(cell.y), Mobility::Foot) || buildings_.at(cell) ||
        featureOfCell(config_.grid, cell) != Feature::None)
        return pos;
    return r;
}

bool World::carrierStopped(std::uint32_t c) const {
    const std::uint32_t k = squads_[c].members[0];
    return immobilised_[k] || std::abs(speed_[k]) <= rules_->transport.rampMaxSpeedMps;
}

void World::dropSquadOrder(std::uint32_t si, CommandType order) {
    events_.push_back({.type = CombatEventType::OrderDropped,
                       .shooter = kNoSoldier,
                       .target = kNoSoldier,
                       .weapon = kNoWeapon,
                       .squad = si,
                       .order = order});
}

void World::haltAsStop(std::uint32_t si) {
    Squad& s = squads_[si];
    s.focusSquad = kNoSquad;
    endMission(s, false);
    stopSquad(si);
}

void World::cancelMount(Squad& s) {
    if (s.mountState != MountState::Approaching) return;
    s.mountState = MountState::None;
    s.mountCarrier = kNoSquad;
}

// 4.1, after the ownership check. An out-of-range pace is ignored silently (orders.md 7), as is a squad with
// no living member (like Garrison). Refusals in the order of 4.1, then by where the squad is: inside a
// building
// -> exit first with the Mount stored; aboard a carrier -> dismount first with it stored; else the approach.
void World::orderMount(const Command& cmd) {
    if (static_cast<std::size_t>(cmd.pace) >= kMovePaceCount) return;
    Squad& s = squads_[cmd.squad];
    if (!hasLivingMember(s)) return;
    const std::uint32_t c = cmd.targetSquad;
    // 1 (carrierSeats is 0 without combat rules, so a Mount needs them)
    if (c >= squads_.size() || squads_[c].owner != cmd.player || !hasLivingMember(squads_[c]) ||
        carrierSeats(c) == 0)
        return dropOrder(cmd);
    if (!isRider(s)) return dropOrder(cmd); // 2
    // 3; crossing.md 5.5: n counts the wounded members a bearer has (fetching, lifting or carrying)
    if (livingCount(s) + carriedWounded(s) > carrierSeats(c)) return dropOrder(cmd);
    if (s.broken) return dropOrder(cmd); // 4
    if (s.mountCarrier == c && (s.mountState == MountState::Approaching ||
                                s.mountState == MountState::Boarding || s.mountState == MountState::Aboard))
        return dropOrder(cmd); // 5
    // arcs.md 4.2: an accepted Mount hands the carrier's gun back to its hull. Every refusal (1-5 above) has
    // returned by here; what follows (exit first, dismount first, the approach) only starts an accepted
    // Mount.
    resetGuard(squads_[c]);
    endMission(s, true); // indirect-fire.md 3.1: the tube moves
    if (hasInside(s)) {  // buildings.md 10: out of the building first; the approach starts once out
        s.exitCarrier = c;
        return startExit(cmd.squad, ExitOrder::Mount, soldierPosition(squads_[c].members[0]), cmd.pace,
                         Formation::Auto);
    }
    if (hasAboard(s)) // aboard another carrier (or leaving one): out first
        return startDismount(cmd.squad, ExitOrder::Mount, {}, cmd.pace, Formation::Auto, c);
    cancelApproach(s); // a garrison approach ends, as a Move ends it
    beginMount(cmd.squad, c, cmd.pace);
}

// 4.1 "Accepted": cover is given up (orderMove) and the squad walks to R(c) at `pace` through the pathfinder.
// A failed path cancels the mount (failMove: OrderDropped, then stopSquad -> cancelMount).
void World::beginMount(std::uint32_t si, std::uint32_t c, MovePace pace) {
    Squad& s = squads_[si];
    s.mountState = MountState::Approaching;
    s.mountCarrier = c;
    s.pace = pace;
    s.fallingBack = false;
    orderMove(si, rampPoint(c), s.formation);
}

// 4.2, after the ownership check.
void World::orderDismount(const Command& cmd) {
    const auto act = [&](std::uint32_t t) {
        // arcs.md 4.2: an accepted Dismount hands the carrier's gun back to its hull (a mount that was still
        // approaching included; the carrier is the one the passengers are mounting). The switch below has no
        // refusal: Approaching cancels the mount, Boarding, Aboard and Dismounting start a dismount, and
        // None, the one case that does nothing, is left out of this condition. The refusals (no squad mounted
        // on the carrier, a rider with state None) are the `dropOrder` calls outside this lambda, and never
        // reach it.
        if (squads_[t].mountState != MountState::None && squads_[t].mountCarrier < squads_.size())
            resetGuard(squads_[squads_[t].mountCarrier]);
        switch (squads_[t].mountState) {
        case MountState::Approaching: // mount cancelled; it halts (take cover) as a Stop
            cancelMount(squads_[t]);
            haltAsStop(t);
            break;
        case MountState::Boarding:
        case MountState::Aboard:
        case MountState::Dismounting: // dismount with Stop stored (Dismounting: the stored order becomes
                                      // Stop)
            startDismount(t, ExitOrder::Stop, {}, MovePace::Normal, Formation::Auto, kNoSquad);
            break;
        case MountState::None:
            break;
        }
    };
    if (carrierSeats(cmd.squad) > 0) { // a carrier: every squad whose mount carrier it is, in index order
        bool any = false;
        for (std::uint32_t t = 0; t < squads_.size(); ++t)
            if (squads_[t].mountState != MountState::None && squads_[t].mountCarrier == cmd.squad) {
                any = true;
                act(t);
            }
        if (!any) dropOrder(cmd);
        return;
    }
    if (squads_[cmd.squad].mountState == MountState::None) return dropOrder(cmd);
    act(cmd.squad);
}

// 4.3: orders to a squad with a mount state. Mount and Dismount have their own handlers; SetFireMode and
// every order to a squad with state None run as built.
bool World::transportOrder(const Command& cmd) {
    if (cmd.squad >= squads_.size() || squads_[cmd.squad].owner != cmd.player) return false;
    Squad& s = squads_[cmd.squad];
    const MountState m = s.mountState;
    if (m == MountState::None) return false;
    const bool approaching = m == MountState::Approaching;
    switch (cmd.type) {
    case CommandType::Move:
        if (static_cast<std::size_t>(cmd.pace) >= kMovePaceCount) return false; // ignored as built
        if (approaching) return cancelMount(s), false;
        startDismount(cmd.squad, ExitOrder::Move, cmd.target, cmd.pace, cmd.formation, kNoSquad);
        return true;
    case CommandType::FallBack: {
        if (approaching) return cancelMount(s), false;
        // orders.md 6: the run's point is fixed now, from the centroid (passengers at their carrier).
        const std::optional<Vec2> centroid = centroidOf(s);
        if (!centroid) return true; // nobody left to run
        endMission(s, true);
        startDismount(cmd.squad, ExitOrder::FallBack,
                      clampToMap(fallBackPoint(s, *centroid, fallBackThreat(s))), MovePace::Fast, s.formation,
                      kNoSquad);
        return true;
    }
    case CommandType::Garrison:
        if (static_cast<std::size_t>(cmd.pace) >= kMovePaceCount) return false;
        if (approaching) return cancelMount(s), false;
        // Validated when it starts (finishDismount gives it to orderGarrison): until then it only waits.
        startDismount(cmd.squad, ExitOrder::Garrison, cmd.target, cmd.pace, Formation::Auto, kNoSquad);
        return true;
    case CommandType::Stop:
        if (approaching) return cancelMount(s), false; // the built Stop halts it
        if (m == MountState::Dismounting)
            startDismount(cmd.squad, ExitOrder::Stop, {}, MovePace::Normal, Formation::Auto, kNoSquad);
        return true; // Boarding / Aboard: no effect, no event
    case CommandType::Engage:
    case CommandType::Face:
    case CommandType::Smoke:
    case CommandType::FireMission:
        if (approaching) return false; // as built (a Face or FireMission halt cancels the mount)
        dropOrder(cmd);
        return true;
    default:
        return false;
    }
}

// 7.1, or 7.2's "replacing the stored order". A dismount that starts halts the carrier (the built halt:
// focus, fire mode and target kept), drops the ramp (ramp_s) and stops the men outside walking to the ramp.
void World::startDismount(std::uint32_t si, ExitOrder order, Vec2 target, MovePace pace, Formation formation,
                          std::uint32_t nextCarrier) {
    Squad& s = squads_[si];
    const bool was = s.mountState == MountState::Dismounting;
    s.mountState = MountState::Dismounting;
    s.mountOrder = order;
    s.mountTarget = target;
    s.mountPace = pace;
    s.mountFormation = formation;
    s.mountNextCarrier = nextCarrier;
    s.mountStarted = false;
    if (!was) {
        const std::uint32_t c = s.mountCarrier;
        if (hasLivingMember(squads_[c])) stopSquad(c);
        Squad& cs = squads_[c];
        cs.nextRampTick = std::max(cs.nextRampTick, tick_ + ticksOf(rules_->transport.rampS, false));
        if (!s.moving) { // a Boarding squad's breadcrumbs (5.2) are no longer needed
            if (s.pathTicket != 0) paths_->cancel(s.pathTicket);
            s.pathTicket = 0;
            s.path.clear();
            s.pathNext = 0;
        }
        for (const auto m : s.members)
            if (hp_[m] > 0 && !aboard(m)) {
                goalX_[m] = posX_[m];
                goalY_[m] = posY_[m];
            }
    }
    refreshLeader(s);
    if (s.leader != kNoSoldier && !aboard(s.leader)) beginMountOrder(si);
}

// 7.2 "The stored order starts": given to the squad as if just commanded (the broken filter does not run
// again). A stored Garrison or Mount waits for the last man (finishDismount); the men already out hold.
void World::beginMountOrder(std::uint32_t si) {
    Squad& s = squads_[si];
    s.mountStarted = true;
    switch (s.mountOrder) {
    case ExitOrder::Stop: // as the Stop command: focus cleared, ranging kept, halt
        haltAsStop(si);
        break;
    case ExitOrder::Move:
        s.pace = s.mountPace;
        s.fallingBack = s.broken; // orders.md 6.2: a broken squad's Move is a run
        endMission(s, true);
        orderMove(si, s.mountTarget, s.mountFormation);
        break;
    case ExitOrder::FallBack: // orders.md 6, its point fixed when ordered
        s.pace = MovePace::Fast;
        s.focusSquad = kNoSquad;
        s.fallingBack = true;
        orderMove(si, s.mountTarget, s.formation);
        break;
    case ExitOrder::Run: // combat.md 4.4's fall-back of a squad that broke while dismounting (9)
        s.fallingBack = true;
        orderMove(si, s.mountTarget, s.formation);
        break;
    case ExitOrder::Garrison:
    case ExitOrder::Mount:
        if (s.moving) stopSquad(si); // a replaced order: the men out hold at the ramp
        break;
    }
}

// 7.2 end: nobody living aboard. State None, Dismounted, then a stored Stop halts (take cover) and a stored
// Garrison or Mount is given to the squad as that order (its own checks, then its approach).
void World::finishDismount(std::uint32_t si) {
    Squad& s = squads_[si];
    const std::uint32_t c = s.mountCarrier;
    s.mountState = MountState::None;
    s.mountCarrier = kNoSquad;
    events_.push_back({.type = CombatEventType::Dismounted,
                       .shooter = kNoSoldier,
                       .target = kNoSoldier,
                       .weapon = kNoWeapon,
                       .squad = si,
                       .carrier = c});
    Command next;
    next.tick = tick_;
    next.player = s.owner;
    next.squad = si;
    next.pace = s.mountPace;
    switch (s.mountOrder) {
    case ExitOrder::Stop:
        stopSquad(si);
        break;
    case ExitOrder::Garrison:
        next.type = CommandType::Garrison;
        next.target = s.mountTarget;
        orderGarrison(next);
        break;
    case ExitOrder::Mount:
        next.type = CommandType::Mount;
        next.targetSquad = s.mountNextCarrier;
        orderMount(next);
        break;
    case ExitOrder::Move:
    case ExitOrder::FallBack:
    case ExitOrder::Run:
        break; // already running since the leader got out
    }
}

// 5.2: refused when the men aboard c, plus the living men not yet aboard of the other squads Boarding c, plus
// this squad's living men exceed seats(c). crossing.md 5.5 (#1256): the men aboard include the wounded, and
// each squad's count adds its wounded not aboard that have a bearer.
bool World::firstBoardingRefused(std::uint32_t si) const {
    const std::uint32_t c = squads_[si].mountCarrier;
    std::int64_t need = carrierPassengers(c);
    for (std::uint32_t t = 0; t < squads_.size(); ++t) {
        const Squad& o = squads_[t];
        if (t == si || o.mountState != MountState::Boarding || o.mountCarrier != c) continue;
        for (const auto m : o.members)
            need += hp_[m] > 0 && !aboard(m);
        need += carriedWounded(o);
    }
    need += livingCount(squads_[si]) + carriedWounded(squads_[si]);
    return need > std::int64_t(carrierSeats(c));
}

// 5.1, one Approaching or Boarding squad.
void World::boardStep(std::uint32_t si) {
    Squad& s = squads_[si];
    const std::uint32_t c = s.mountCarrier;
    if (!hasLivingMember(squads_[c])) { // a guard (8 clears the squads of a carrier that dies)
        dropSquadOrder(si, CommandType::Mount);
        s.mountState = MountState::None;
        s.mountCarrier = kNoSquad;
        haltAsStop(si);
        return;
    }
    const TransportRules& tr = rules_->transport;
    const Vec2 r = rampPoint(c);
    const std::uint32_t k = squads_[c].members[0];
    const bool stopped = carrierStopped(c);
    const Scalar radiusSq = tr.boardRadiusM * tr.boardRadiusM;
    for (const auto m : s.members) {
        if (!stopped || tick_ < squads_[c].nextRampTick) break; // nobody more boards this tick
        if (hp_[m] <= 0 || aboard(m) || lengthSq(soldierPosition(m) - r) > radiusSq) continue;
        // crossing.md 5.5: never a fetching or lifting bearer; he boards once he carries.
        if (const auto phase = static_cast<CarryPhase>(carryPhase_[m]);
            phase == CarryPhase::Fetching || phase == CarryPhase::Lifting)
            continue;
        if (s.mountState == MountState::Approaching) {
            if (firstBoardingRefused(si)) {
                dropSquadOrder(si, CommandType::Mount);
                haltAsStop(si); // stopSquad -> cancelMount clears the state
                return;
            }
            // 5.2 accepted: the move ends without a halt (nobody takes cover); the rest walk to R(c). The
            // approach path is kept (not walked any more) as breadcrumbs for stragglers (updateFormations).
            s.mountState = MountState::Boarding;
            s.moving = false;
            s.fallingBack = false;
            if (s.pathTicket != 0) paths_->cancel(s.pathTicket);
            s.pathTicket = 0;
            halted_[si] = 0;
            for (const auto o : s.members)
                if (hp_[o] > 0 && o != m && !aboard(o)) {
                    goalX_[o] = r.x;
                    goalY_[o] = r.y;
                }
        }
        // m boards: he rides at the carrier, holds no cover cell, no target, and is no longer spotted (6).
        aboard_[m] = c;
        posX_[m] = goalX_[m] = posX_[k];
        posY_[m] = goalY_[m] = posY_[k];
        hasCover_[m] = 0;
        target_[m] = kNoTarget;
        for (auto& row : spottedUntil_)
            row[m] = kNeverTick;
        // crossing.md 5.5: a carrying bearer's man boards with him, in the same step, a seat each; the carry
        // ends (CarryEnded, survived 1).
        if (static_cast<CarryPhase>(carryPhase_[m]) == CarryPhase::Carrying) {
            const std::uint32_t w = bearing_[m];
            aboard_[w] = c;
            posX_[w] = goalX_[w] = posX_[k];
            posY_[w] = goalY_[w] = posY_[k];
            bearing_[m] = kNoSoldier;
            carriedBy_[w] = kNoSoldier;
            carryPhase_[m] = static_cast<std::uint8_t>(CarryPhase::None);
            carryTick_[m] = 0;
            events_.push_back({.type = CombatEventType::CarryEnded,
                               .shooter = m,
                               .target = w,
                               .weapon = kNoWeapon,
                               .survived = 1});
        }
        squads_[c].nextRampTick = tick_ + ticksOf(tr.intervalS, true);
    }
    if (s.mountState != MountState::Boarding) return;
    for (const auto m : s.members)
        if (hp_[m] > 0 && !aboard(m)) return;
    s.mountState = MountState::Aboard;
    s.path.clear();
    s.pathNext = 0;
    events_.push_back({.type = CombatEventType::Mounted,
                       .shooter = kNoSoldier,
                       .target = kNoSoldier,
                       .weapon = kNoWeapon,
                       .squad = si,
                       .carrier = c});
}

// 7.2, one Dismounting squad: the stored order starts on the first tick the leader is out; then, if the
// carrier lives, is stopped and its ramp is free, the next man out (the leader if aboard, else the lowest
// member index aboard) is placed at R(c). Once nobody living is aboard: finishDismount.
void World::dismountStep(std::uint32_t si) {
    Squad& s = squads_[si];
    const std::uint32_t c = s.mountCarrier;
    refreshLeader(s);
    if (!s.mountStarted && s.leader != kNoSoldier && !aboard(s.leader)) beginMountOrder(si);
    if (hasLivingMember(squads_[c]) && carrierStopped(c) && tick_ >= squads_[c].nextRampTick) {
        std::uint32_t next = kNoSoldier;
        if (s.leader != kNoSoldier && aboard(s.leader))
            next = s.leader;
        else
            for (const auto m : s.members)
                if (hp_[m] > 0 && aboard(m)) {
                    next = m;
                    break;
                }
        if (next != kNoSoldier) {
            const Vec2 r = rampPoint(c);
            aboard_[next] = kNoSquad;
            posX_[next] = goalX_[next] = r.x;
            posY_[next] = goalY_[next] = r.y;
            squads_[c].nextRampTick = tick_ + ticksOf(rules_->transport.intervalS, true);
            if (next == s.leader) {
                if (!s.mountStarted)
                    beginMountOrder(si);
                else if (s.moving && paths_) // a new leader (the old one died outside): path from him
                    orderMove(si, s.destination, s.formation);
            }
        }
    }
    for (const auto m : s.members)
        if (hp_[m] > 0 && aboard(m)) return;
    finishDismount(si);
}

// 10 step 8b-c, after movement and the garrison step: passengers ride at their carrier; then the ramp step:
// dismounts, then boardings, then 5.3's re-walks, each in squad index order.
void World::updateTransport() {
    if (!rules_) return;
    for (std::uint32_t i = 0; i < aboard_.size(); ++i)
        if (aboard(i)) {
            const std::uint32_t k = squads_[aboard_[i]].members[0];
            posX_[i] = goalX_[i] = posX_[k];
            posY_[i] = goalY_[i] = posY_[k];
        }
    for (std::uint32_t si = 0; si < squads_.size(); ++si)
        if (squads_[si].mountState == MountState::Dismounting) dismountStep(si);
    for (std::uint32_t si = 0; si < squads_.size(); ++si)
        if (squads_[si].mountState == MountState::Approaching ||
            squads_[si].mountState == MountState::Boarding)
            boardStep(si);
    // 5.3: an Approaching squad whose move is over with nobody within board_radius_m of R(c) walks on to it.
    const Scalar radiusSq = rules_->transport.boardRadiusM * rules_->transport.boardRadiusM;
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        if (s.mountState != MountState::Approaching || s.moving || s.pathTicket != 0) continue;
        const Vec2 r = rampPoint(s.mountCarrier);
        bool near = false;
        for (const auto m : s.members)
            near = near || (hp_[m] > 0 && lengthSq(soldierPosition(m) - r) <= radiusSq);
        if (!near) orderMove(si, r, s.formation);
    }
}

// 8, inside the apply step's death branch of carrier soldier `c` (after its Kill and VehicleDamaged, before
// casualty points). `killer` is c's lastHitBy (kNoTarget: none) and `killerWeapon` the weapon of that hit.
void World::carrierKilled(std::uint32_t c, VehicleOutcome fate, std::uint32_t killer,
                          std::uint32_t killerWeapon) {
    const std::uint32_t cs = squadOf_[c];
    const VehicleDamageRules& vd = rules_->vehicleDamage;
    const Scalar p = fate == VehicleOutcome::BrewedUp ? vd.bailSurviveBrewedUp : vd.bailSurviveKnockedOut;
    const Vec2 r = rampPoint(cs); // c's position and heading at the start of the apply step
    const bool hasKiller = killer != kNoTarget;
    const Vec2 killerAt = hasKiller ? soldierPosition(killer) : Vec2{};
    // crossing.md 5.5 (#1256): first every wounded man aboard is lost: he leaves his seat at R(c), stops
    // being wounded (a plain casualty) and WoundedLost goes out. No draw (he cannot bail out), and no new
    // death for casualty points (he was already a casualty).
    for (std::uint32_t j = 0; j < aboard_.size(); ++j) {
        if (aboard_[j] != cs || !wounded_[j]) continue;
        aboard_[j] = kNoSquad;
        wounded_[j] = 0;
        posX_[j] = goalX_[j] = r.x;
        posY_[j] = goalY_[j] = r.y;
        events_.push_back({.type = CombatEventType::WoundedLost,
                           .shooter = kNoSoldier,
                           .target = j,
                           .weapon = kNoWeapon,
                           .carrier = cs});
    }
    std::vector<std::uint32_t> killed(squads_.size(), 0), survived(squads_.size(), 0);
    for (std::uint32_t j = 0; j < aboard_.size(); ++j) {
        if (aboard_[j] != cs) continue; // passengers are alive (the wounded aboard were lost above)
        aboard_[j] = kNoSquad;
        if (!rng_.chance(p)) {
            hp_[j] = 0;
            target_[j] = kNoTarget;
            hasCover_[j] = 0;
            events_.push_back({CombatEventType::Kill, killer, j, hasKiller ? killerWeapon : kNoWeapon});
            deaths_.push_back(j);
            ++killed[squadOf_[j]];
        } else {
            posX_[j] = goalX_[j] = r.x;
            posY_[j] = goalY_[j] = r.y;
            if (hasKiller) {
                hasThreat_[j] = 1;
                threatX_[j] = killerAt.x;
                threatY_[j] = killerAt.y;
            }
            ++survived[squadOf_[j]];
        }
    }
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        if (s.mountState == MountState::None || s.mountCarrier != cs) continue;
        const bool had = killed[si] + survived[si] > 0;
        if (had)
            events_.push_back({.type = CombatEventType::PassengersHit,
                               .shooter = kNoSoldier,
                               .target = kNoSoldier,
                               .weapon = kNoWeapon,
                               .squad = si,
                               .carrier = cs,
                               .killed = killed[si],
                               .survived = survived[si]});
        s.mountState = MountState::None;
        s.mountCarrier = kNoSquad;
        if (!hasLivingMember(s)) continue;
        if (had) {
            fallBackFrom(si, hasKiller ? std::optional<Vec2>(killerAt) : std::nullopt);
        } else {
            dropSquadOrder(si, CommandType::Mount);
            haltAsStop(si);
        }
    }
}

// orders.md 6 as the FallBack order (pace fast, focus cleared, no fire), from the centroid now.
void World::fallBackFrom(std::uint32_t si, std::optional<Vec2> threat) {
    Squad& s = squads_[si];
    const std::optional<Vec2> centroid = centroidOf(s);
    if (!centroid) return;
    const Vec2 point = fallBackPoint(s, *centroid, threat);
    endMission(s, true);
    cancelApproach(s);
    s.pace = MovePace::Fast;
    s.focusSquad = kNoSquad;
    s.fallingBack = true;
    orderMove(si, point, s.formation);
}

} // namespace simcore
