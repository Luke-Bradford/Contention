// Garrisoning buildings, S2 (#226, docs/design/buildings.md 4-6, 9-12): the Garrison order, the approach to a
// door, the door step (one man per door interval, exits before entries), slots and reslots, orders while
// inside, the exit and breaking inside. Fighting from inside, S3 (#227, 7-8): a man inside fights from his
// slot cell's centre with the garrison cover row (coverRow, here); elevated LOS and spot range are applied
// where LOS is read (world.cpp spotting and targets, indirect.cpp "observed"), HE exposure in
// indirect.cpp's blast.
//
// Everything here is integer cell maths, squad and member index order, and no RNG draw (buildings.md 12).

#include <algorithm>
#include <cmath>
#include <cstdint>

#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/world.h"

namespace simcore {

namespace {

// "N s" in data means round(N x 20) ticks (combat.md, Terms); at least one tick.
Tick ticksOf(Scalar seconds) {
    const auto t = static_cast<Tick>(std::lround(seconds * Scalar(kTicksPerSecond)));
    return t < 1 ? 1 : t;
}

std::int64_t cellDistSq(CellXY a, CellXY b) {
    const std::int64_t dx = std::int64_t(a.x) - b.x, dy = std::int64_t(a.y) - b.y;
    return dx * dx + dy * dy;
}

Vec2 centreOf(CellXY c) {
    return GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y));
}

} // namespace

// 7.3: a man inside has the garrison row against every shooter or threat; directional cover cells do not
// apply to him (the walls are already in his row). Needs combat rules: every caller runs only with rules_
// set (fire, near-miss and recovery are inside `if (rules_)` paths; blast needs the he rules).
CoverEffect World::coverRow(std::uint32_t i, CellXY threat, bool usesCover) const {
    // 19.4: the row of b's current state; 8.2: a holed face reads state max(state, holed_state).
    if (inside(i)) return garrisonCover(slotBuilding_[i], {slotX_[i], slotY_[i]}, slotFloor_[i]);
    const CoverClass c =
        coverAgainst(config_.grid, *rules_, cellOf(soldierPosition(i)), threat, usesCover).cover;
    return rules_->cover[static_cast<std::size_t>(c)];
}

std::uint32_t World::buildingOccupants(std::uint32_t b) const {
    std::uint32_t n = 0;
    for (std::uint32_t i = 0; i < slotBuilding_.size(); ++i)
        n += slotBuilding_[i] == b; // the dead hold no slot
    return n;
}

std::optional<PlayerId> World::buildingOwner(std::uint32_t b) const {
    for (std::uint32_t i = 0; i < slotBuilding_.size(); ++i)
        if (slotBuilding_[i] == b) return owner_[i]; // one side per building (5.2)
    return std::nullopt;
}

CellXY World::nearestDoor(std::uint32_t b, CellXY from) const {
    // Doors are sorted (y, then x), so a strict < keeps the lower y, then the lower x, on a tie.
    const std::vector<CellXY>& doors = buildings_[b].doors;
    CellXY best = doors.front();
    std::int64_t bestSq = cellDistSq(best, from);
    for (const CellXY d : doors)
        if (const std::int64_t dSq = cellDistSq(d, from); dSq < bestSq) {
            best = d;
            bestSq = dSq;
        }
    return best;
}

// buildings.md 5.1, 10.2 and destruction-v2.md 5.2: the door interval in ticks through door cell `door` of b,
// shortened by breach_door_interval_mult through a breach door.
Tick World::doorInterval(std::uint32_t b, CellXY door) const {
    Scalar seconds = rules_->garrison.doorIntervalS;
    if (isBreachDoor(b, door)) seconds *= rules_->destructionV2.breachDoorIntervalMult;
    return ticksOf(seconds);
}

void World::emitGarrison(CombatEventType type, std::uint32_t squad, std::uint32_t b) {
    events_.push_back({.type = type,
                       .shooter = kNoSoldier,
                       .target = kNoSoldier,
                       .weapon = kNoWeapon,
                       .squad = squad,
                       .building = b});
}

// 4, after the ownership check. An out-of-range pace is ignored silently (orders.md 7), as is a squad with no
// living member (like Face). Refusals in the order of 4, then: nobody inside -> approach; someone inside ->
// exit first, with the Garrison stored (6.4).
void World::orderGarrison(const Command& cmd) {
    if (static_cast<std::size_t>(cmd.pace) >= kMovePaceCount) return;
    Squad& s = squads_[cmd.squad];
    if (!hasLivingMember(s)) return;
    // 1: the target's cell is a building cell (a non-finite point or one off the grid is none).
    std::optional<std::uint32_t> b;
    const Vec2 p = cmd.target;
    if (config_.grid && onMap(p)) b = buildings_.at(cellOf(p));
    if (!b) return dropOrder(cmd);
    const BuildingInfo& info = buildings_[*b];
    // 2 (no rules: capacity 0; a ruin, 19.6: capacity 0)
    if (bldCapacity_[*b] <= 0 || info.doors.empty()) return dropOrder(cmd);
    if (fireOn_ && onFire(*b)) return dropOrder(cmd); // 2b (building-fire.md 7): on fire, stages 1-3
    for (const auto m : s.members)                    // 3: vehicles cannot go in
        if (hp_[m] > 0 && !rules_->classSight(classOf(m)).usesCover) return dropOrder(cmd);
    if (s.broken) return dropOrder(cmd); // 4
    // 5, and 6.4's "Garrison (the same building)": inside it, entering it, approaching it or leaving it.
    if (s.garrisonState != GarrisonState::None && s.garrisonBuilding == *b) return dropOrder(cmd);
    endMission(s, true); // indirect-fire.md 3.1: the tube moves
    if (hasInside(s))
        startExit(cmd.squad, ExitOrder::Garrison, p, cmd.pace, Formation::Auto);
    else
        beginApproach(cmd.squad, *b, cmd.pace, p);
}

// 4 "Accepted, nobody inside": D = the door nearest the centroid's cell; cover is given up (orderMove) and
// the squad walks to D's centre at `pace` through the pathfinder. A failed path (MoveFailed) clears the state
// again (stopSquad -> cancelApproach).
void World::beginApproach(std::uint32_t si, std::uint32_t b, MovePace pace, std::optional<Vec2> aim) {
    Squad& s = squads_[si];
    const std::optional<Vec2> centroid = centroidOf(s);
    if (!centroid) return;
    s.garrisonState = GarrisonState::Approaching;
    s.garrisonBuilding = b;
    s.door = nearestDoor(b, cellOf(*centroid));
    // destruction-v2.md 5.2: aimed at a bay breached on storey 0, the squad goes in by that bay's breach door
    // nearest the aim point (squared distance from the door cell's centre; doors are sorted y, then x, so a
    // tie keeps the lower y, then x).
    if (aim && sectionsOn_ && onMap(*aim)) {
        const CellXY target = cellOf(*aim);
        if (sectionHoledAt(b, target, 0, 2)) {
            std::optional<CellXY> best;
            Scalar bestSq = 0;
            for (const CellXY d : buildings_[b].doors) {
                if (std::abs(d.x - target.x) + std::abs(d.y - target.y) != 1) continue;
                const Scalar dSq = lengthSq(centreOf(d) - *aim);
                if (!best || dSq < bestSq) {
                    best = d;
                    bestSq = dSq;
                }
            }
            if (best) s.door = *best;
        }
    }
    s.pace = pace;
    s.fallingBack = false;
    orderMove(si, centreOf(s.door), s.formation);
}

void World::cancelApproach(Squad& s) {
    if (s.garrisonState != GarrisonState::Approaching) return;
    s.garrisonState = GarrisonState::None;
    s.garrisonBuilding = kNoBuilding;
    s.door = {};
}

// 10.1. X = the door nearest the order's point (Stop keeps the current X). Men outside (an Entering squad's
// stragglers) stop walking to the old door and hold where they stand. If the leader is already out, the
// stored order starts at once (10.2).
void World::startExit(std::uint32_t si, ExitOrder order, Vec2 target, MovePace pace, Formation formation) {
    Squad& s = squads_[si];
    const bool wasExiting = s.garrisonState == GarrisonState::Exiting;
    s.garrisonState = GarrisonState::Exiting;
    s.exitOrder = order;
    s.exitTarget = target;
    s.exitPace = pace;
    s.exitFormation = formation;
    s.exitStarted = false;
    if (order != ExitOrder::Stop) s.door = nearestDoor(s.garrisonBuilding, cellOf(target));
    if (!wasExiting && !s.moving) { // an Entering squad's breadcrumbs (5.2) are no longer needed
        s.path.clear();
        s.pathNext = 0;
    }
    if (!wasExiting)
        for (const auto m : s.members)
            if (hp_[m] > 0 && !inside(m)) {
                goalX_[m] = posX_[m];
                goalY_[m] = posY_[m];
            }
    refreshLeader(s);
    if (s.leader != kNoSoldier && !inside(s.leader)) beginExitOrder(si);
}

// 10.2 "The stored order starts": given to the squad as if just commanded (the broken filter does not run
// again). Men still inside are skipped by movement and formation until they are out. A Garrison to another
// building waits by the door until the last man is out, then begins its own approach (the squad has one
// garrison state; buildings.md 10.2 "from there").
void World::beginExitOrder(std::uint32_t si) {
    Squad& s = squads_[si];
    s.exitStarted = true;
    switch (s.exitOrder) {
    case ExitOrder::Stop: // as the Stop command: focus cleared, ranging kept, halt
        s.focusSquad = kNoSquad;
        endMission(s, false);
        stopSquad(si);
        break;
    case ExitOrder::Move:
        s.pace = s.exitPace;
        s.fallingBack = s.broken; // orders.md 6.2: a Move the broken filter let through is a run (pace fast)
        orderMove(si, s.exitTarget, s.exitFormation);
        break;
    case ExitOrder::FallBack: // orders.md 6, its point fixed when ordered
        s.pace = MovePace::Fast;
        s.focusSquad = kNoSquad;
        s.fallingBack = true;
        orderMove(si, s.exitTarget, s.formation);
        break;
    case ExitOrder::Run: // combat.md 4.4's fall-back of a squad that broke inside (9)
        s.fallingBack = true;
        orderMove(si, s.exitTarget, s.formation);
        break;
    case ExitOrder::Garrison:
    case ExitOrder::Mount: // transport.md 4.1: the approach to the carrier starts once the last man is out
        break;
    }
}

void World::takeSlot(std::uint32_t i, std::uint32_t b, CellXY cell, std::int32_t floor) {
    slotBuilding_[i] = b;
    slotX_[i] = cell.x;
    slotY_[i] = cell.y;
    slotFloor_[i] = floor;
    const Vec2 at = centreOf(cell); // 6.1: the slot cell's centre
    posX_[i] = goalX_[i] = at.x;
    posY_[i] = goalY_[i] = at.y;
    hasCover_[i] = 0; // 7.3: never a cover seeker
}

void World::leaveSlot(std::uint32_t i) {
    slotBuilding_[i] = kNoBuilding;
    slotX_[i] = slotY_[i] = slotFloor_[i] = 0;
}

// 6.2: every slot of b sorted by squared cell distance to Qc, then floor descending, then y, then x. Only the
// floors b has in its current state (19.4).
void World::buildSlotOrder(std::uint32_t b, CellXY qc) {
    const BuildingInfo& info = buildings_[b];
    slotOrder_.clear();
    // destruction.md 8.3: no slots on a facade cell strictly in the half that fell.
    const std::uint8_t fallen = bldFallen_.empty() ? std::uint8_t(0) : bldFallen_[b];
    for (std::size_t k = 0; k < info.facade.size(); ++k) {
        if (fallen != 0 && k < info.facadeHalf.size() && info.facadeHalf[k] == fallen) continue;
        for (std::int32_t f = 0; f < bldFloors_[b]; ++f)
            slotOrder_.push_back({info.facade[k], f});
    }
    // The validator (destruction.md 17, #611) keeps standing facade cells in every half for the state-3
    // slots; a hand-built building that fails it keeps all its slots rather than none (capacity > 0, no
    // slot).
    if (slotOrder_.empty() && fallen != 0)
        for (const CellXY c : info.facade)
            for (std::int32_t f = 0; f < bldFloors_[b]; ++f)
                slotOrder_.push_back({c, f});
    std::sort(slotOrder_.begin(), slotOrder_.end(), [&](const SlotRef& a, const SlotRef& z) {
        const std::int64_t da = cellDistSq(a.cell, qc), dz = cellDistSq(z.cell, qc);
        if (da != dz) return da < dz;
        if (a.floor != z.floor) return a.floor > z.floor;
        if (a.cell.y != z.cell.y) return a.cell.y < z.cell.y;
        return a.cell.x < z.cell.x;
    });
}

// 5.2. Refused when an occupant of b belongs to another player, or occupants + the living men outside of the
// other squads Entering b + this squad's living men exceed the capacity.
bool World::firstEntryRefused(std::uint32_t si) const {
    const Squad& s = squads_[si];
    const std::uint32_t b = s.garrisonBuilding;
    std::int64_t need = 0;
    for (std::uint32_t j = 0; j < slotBuilding_.size(); ++j)
        if (slotBuilding_[j] == b) {
            if (owner_[j] != s.owner) return true;
            ++need;
        }
    for (std::uint32_t t = 0; t < squads_.size(); ++t) {
        const Squad& o = squads_[t];
        if (t == si || o.garrisonState != GarrisonState::Entering || o.garrisonBuilding != b) continue;
        for (const auto m : o.members)
            need += hp_[m] > 0 && !inside(m);
    }
    for (const auto m : s.members)
        need += hp_[m] > 0;
    return need > bldCapacity_[b]; // the current state's capacity (19.4)
}

// 10.2, one Exiting squad: the stored order starts on the first tick the leader is out; then, if the door is
// free this tick, the next man out (the leader if inside, else the lowest member index inside) leaves his
// slot for X's centre. Once nobody living is inside: state None, GarrisonExited, and a Stop halts the squad
// (a Garrison starts its approach).
void World::exitStep(std::uint32_t si) {
    Squad& s = squads_[si];
    refreshLeader(s);
    if (!s.exitStarted && s.leader != kNoSoldier && !inside(s.leader)) beginExitOrder(si);
    if (tick_ >= s.nextDoorTick) {
        std::uint32_t next = kNoSoldier;
        if (s.leader != kNoSoldier && inside(s.leader))
            next = s.leader;
        else
            for (const auto m : s.members)
                if (hp_[m] > 0 && inside(m)) {
                    next = m;
                    break;
                }
        if (next != kNoSoldier) {
            leaveSlot(next);
            const Vec2 x = centreOf(s.door);
            posX_[next] = goalX_[next] = x.x;
            posY_[next] = goalY_[next] = x.y;
            s.nextDoorTick = tick_ + doorInterval(s.garrisonBuilding, s.door);
            if (next == s.leader) {
                if (!s.exitStarted)
                    beginExitOrder(si);
                else if (s.moving && paths_) // a new leader (the old one died outside): path from him
                    orderMove(si, s.destination, s.formation);
            }
        }
    }
    for (const auto m : s.members)
        if (hp_[m] > 0 && inside(m)) return;
    finishExit(si);
}

void World::finishExit(std::uint32_t si) {
    Squad& s = squads_[si];
    const std::uint32_t b = s.garrisonBuilding;
    s.garrisonState = GarrisonState::None;
    s.garrisonBuilding = kNoBuilding;
    emitGarrison(CombatEventType::GarrisonExited, si, b);
    if (s.exitOrder == ExitOrder::Stop) {
        stopSquad(si); // take cover (formations.md 11.2 rule 2)
    } else if (s.exitOrder == ExitOrder::Garrison) {
        // Validated when ordered (a building cell of a building that can hold this squad's kind). A target
        // ruined since (19.6) has no room: the squad halts instead (as the first-entry check would refuse
        // it).
        // building-fire.md 7: a target on fire now (stages 1-3) drops the stored Garrison (OrderDropped) and
        // the squad halts.
        const auto target = buildings_.at(cellOf(s.exitTarget));
        if (target && fireOn_ && onFire(*target)) {
            events_.push_back({.type = CombatEventType::OrderDropped,
                               .shooter = kNoSoldier,
                               .target = kNoSoldier,
                               .weapon = kNoWeapon,
                               .squad = si,
                               .order = CommandType::Garrison});
            stopSquad(si);
        } else if (target && bldCapacity_[*target] <= 0)
            stopSquad(si);
        else if (target && hasLivingMember(s))
            beginApproach(si, *target, s.exitPace, s.exitTarget);
    } else if (s.exitOrder == ExitOrder::Mount) {
        // transport.md 4.1 (#400): the Mount as if just ordered (its checks again: the carrier may have died
        // or filled since), from the centroid now.
        Command mount;
        mount.tick = tick_;
        mount.player = s.owner;
        mount.type = CommandType::Mount;
        mount.squad = si;
        mount.targetSquad = s.exitCarrier;
        mount.pace = s.exitPace;
        orderMount(mount);
    }
}

// 5.1, one Approaching or Entering squad: each living member outside, in member order, within door_radius_m
// of D's centre enters if the door is free this tick (so at most one man per tick); the first one runs the
// first-entry check (5.2). Then, once every living member is inside: Garrisoned and GarrisonEntered.
void World::entryStep(std::uint32_t si) {
    Squad& s = squads_[si];
    const std::uint32_t b = s.garrisonBuilding;
    const GarrisonRules& g = rules_->garrison;
    const Vec2 d = centreOf(s.door);
    const Scalar radiusSq = g.doorRadiusM * g.doorRadiusM;
    // building-fire.md 7: the door step lets nobody into a building on fire; an Entering squad's men outside
    // hold where they are (stage 2 drives the squad out). No squad is Approaching one: rule 2b refuses the
    // order, finishExit drops a stored one, and ignition drops every approach.
    if (fireOn_ && onFire(b) && s.garrisonState == GarrisonState::Entering) return;
    for (const auto m : s.members) {
        if (tick_ < s.nextDoorTick) break;
        if (hp_[m] <= 0 || inside(m) || lengthSq(soldierPosition(m) - d) > radiusSq) continue;
        if (s.garrisonState == GarrisonState::Approaching) {
            if (firstEntryRefused(si)) {
                events_.push_back({.type = CombatEventType::OrderDropped,
                                   .shooter = kNoSoldier,
                                   .target = kNoSoldier,
                                   .weapon = kNoWeapon,
                                   .squad = si,
                                   .order = CommandType::Garrison});
                stopSquad(si); // halts and takes cover as a Stop; cancelApproach clears the state
                return;
            }
            // Accepted: Q by formations.md 11.3 rules 1-4 from the living members' positions now (m not yet
            // placed); the move ends without a halt (nobody takes cover); the rest walk to D (below). The
            // approach path is kept (not walked any more) as breadcrumbs for stragglers whose straight walk
            // to D is blocked (updateFormations); it is cleared once the squad is Garrisoned.
            s.garrisonState = GarrisonState::Entering;
            s.garrisonStartTick = tick_;
            bool guessed = false;
            s.coverThreat = threatPoint(s, *centroidOf(s), guessed);
            s.hasCoverThreat = true;
            s.moving = false;
            s.fallingBack = false;
            if (s.pathTicket != 0) paths_->cancel(s.pathTicket);
            s.pathTicket = 0;
            halted_[si] = 0;
            for (const auto k : s.members)
                if (hp_[k] > 0 && k != m) {
                    goalX_[k] = d.x;
                    goalY_[k] = d.y;
                }
        }
        // 6.2: the first slot of the order that no living soldier holds (slots >= capacity: there is one).
        buildSlotOrder(b, cellOf(s.coverThreat));
        for (const SlotRef& slot : slotOrder_) {
            bool held = false;
            for (std::uint32_t j = 0; j < slotBuilding_.size() && !held; ++j)
                held = slotBuilding_[j] == b && slotX_[j] == slot.cell.x && slotY_[j] == slot.cell.y &&
                       slotFloor_[j] == slot.floor;
            if (held) continue;
            takeSlot(m, b, slot.cell, slot.floor);
            break;
        }
        s.nextDoorTick = tick_ + doorInterval(b, s.door);
    }
    if (s.garrisonState != GarrisonState::Entering || !hasLivingMember(s)) return;
    for (const auto m : s.members)
        if (hp_[m] > 0 && !inside(m)) return;
    s.garrisonState = GarrisonState::Garrisoned;
    // arcs.md 5.2 (#929): a directed team that walks into a house sets up at its windows. Listed teams only:
    // any other squad keeps the setUpTick it had ("an unlisted unit behaves exactly as today", arcs.md 1).
    if (teamOfSquad(s)) s.setUpTick = tick_;
    s.path.clear();
    s.pathNext = 0;
    emitGarrison(CombatEventType::GarrisonEntered, si, b);
}

// 6.3 steps 2-4 against the squad's current Q: T = the first k slots of the slot order free for the squad (no
// living soldier of another squad holds them); members whose slot is in T keep it, the others in member order
// take T's untaken slots in slot order, are placed there and hold fire for reslot_hold_s. Two members holding
// the same slot of T (after a floor is lost, 19.5 step 4): the lower member index keeps it.
void World::reslot(std::uint32_t si) {
    Squad& s = squads_[si];
    const std::uint32_t b = s.garrisonBuilding;
    buildSlotOrder(b, cellOf(s.coverThreat));
    std::uint32_t k = 0;
    for (const auto m : s.members)
        k += hp_[m] > 0 && inside(m);
    const auto heldByOther = [&](const SlotRef& slot) {
        for (std::uint32_t j = 0; j < slotBuilding_.size(); ++j)
            if (slotBuilding_[j] == b && squadOf_[j] != si && slotX_[j] == slot.cell.x &&
                slotY_[j] == slot.cell.y && slotFloor_[j] == slot.floor)
                return true;
        return false;
    };
    // T in slot order, with the member of the squad that keeps it (kNoSoldier: nobody yet).
    std::vector<std::pair<SlotRef, std::uint32_t>> t;
    for (const SlotRef& slot : slotOrder_) {
        if (t.size() == k) break;
        if (!heldByOther(slot)) t.push_back({slot, kNoSoldier});
    }
    const auto inT = [&](std::uint32_t m) -> std::pair<SlotRef, std::uint32_t>* {
        for (auto& e : t)
            if (e.first.cell.x == slotX_[m] && e.first.cell.y == slotY_[m] && e.first.floor == slotFloor_[m])
                return &e;
        return nullptr;
    };
    for (const auto m : s.members) // ascending: the lower index keeps a shared slot
        if (hp_[m] > 0 && inside(m))
            if (auto* e = inT(m); e && e->second == kNoSoldier) e->second = m;
    const auto hold = static_cast<std::uint32_t>(ticksOf(rules_->garrison.reslotHoldS));
    for (const auto m : s.members) {
        if (hp_[m] <= 0 || !inside(m)) continue;
        if (const auto* e = inT(m); e && e->second == m) continue;
        for (auto& e : t)
            if (e.second == kNoSoldier) {
                e.second = m;
                takeSlot(m, b, e.first.cell, e.first.floor);
                cooldown_[m] = std::max(cooldown_[m], hold);
                break;
            }
    }
}

// 11 step 8, after movement: a. exits, b. entries, c. reslots due this tick, each in squad index order.
void World::updateGarrisons() {
    if (!rules_ || buildings_.count() == 0) return;
    for (std::uint32_t si = 0; si < squads_.size(); ++si)
        if (squads_[si].garrisonState == GarrisonState::Exiting) exitStep(si);
    for (std::uint32_t si = 0; si < squads_.size(); ++si)
        if (squads_[si].garrisonState == GarrisonState::Approaching ||
            squads_[si].garrisonState == GarrisonState::Entering)
            entryStep(si);
    const Tick every = ticksOf(rules_->garrison.reslotS);
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        if (s.garrisonState != GarrisonState::Entering && s.garrisonState != GarrisonState::Garrisoned)
            continue;
        if (tick_ <= s.garrisonStartTick || (tick_ - s.garrisonStartTick) % every != 0) continue;
        const std::optional<Vec2> centroid = centroidOf(s);
        if (!centroid) continue;
        // 6.3 step 1: rules 1-2 (who shoots at us, the nearest spotted enemy); otherwise Q is kept.
        if (const auto seen = seenThreat(s, *centroid)) s.coverThreat = *seen;
        reslot(si);
    }
}

// --- Building damage S4 (#295, buildings.md 19). D(b) and state(b) are integers; the only RNG draws are the
// collapse rolls (19.5 step 2, 19.9).

bool World::isRuinCell(CellXY c) const {
    const std::optional<std::uint32_t> b = buildings_.at(c);
    return b && bldState_[*b] == static_cast<std::int32_t>(BuildingDamageState::Ruined);
}

// 19.4: states[s].cover / he_inside if present, else the garrison rows. Without building damage every
// building stays in state 0, whose row has neither.
// destruction.md 8.2: a man on a slot of a facade cell of a holed face reads the row of state max(state(b),
// holed_state), the others the row of state(b). The holed flag is the damage step's, so a face reaches it the
// tick after its points arrive.
// destruction-v2.md 5.1: also the worst of the man's own section: holed reads at least holed_state, breached
// at least breached_state.
std::size_t World::rowState(std::uint32_t b, CellXY slotCell, std::int32_t floor) const {
    auto s = std::size_t(bldState_[b]);
    if (facesOn_) {
        const std::uint32_t f = faceOfFacadeCell(buildings_[b], slotCell);
        if (f != kNoFace && bldFaceHoled_[b][f]) s = std::max(s, std::size_t(rules_->destruction.holedState));
    }
    if (sectionsOn_) {
        const DestructionV2Rules& v = rules_->destructionV2;
        if (sectionHoledAt(b, slotCell, floor, 2))
            s = std::max(s, std::size_t(v.sectionBreachedState));
        else if (sectionHoledAt(b, slotCell, floor, 1))
            s = std::max(s, std::size_t(v.sectionHoledState));
    }
    return s;
}

CoverEffect World::garrisonCover(std::uint32_t b, CellXY slotCell, std::int32_t floor) const {
    CoverEffect row = rules_->garrison.cover;
    if (damageOn())
        if (const auto& stateRow = rules_->buildingDamage.state(rowState(b, slotCell, floor)).cover)
            row = *stateRow;
    // construction.md 5.2: damage only makes a wall worse (a cap on block_chance); what the wall stops is
    // its material (block_pen is set). hit_mult, supp_mult and recovery_mult stay the row's.
    if (const std::uint32_t w = slotWallOf(b, floor); w != kNoWall) {
        const WallRule& wall = config_.data->constructions->walls[w];
        row.blockChance = std::min(row.blockChance, wall.blockChance);
        row.blockPen = wall.stopsPen;
    }
    return row;
}

Scalar World::heInside(std::uint32_t b, CellXY slotCell, std::int32_t floor) const {
    if (damageOn())
        if (const auto& v = rules_->buildingDamage.state(rowState(b, slotCell, floor)).heInside) return *v;
    return rules_->garrison.heExposureInside;
}

std::int32_t World::buildingPointsOf(std::uint32_t weapon, std::uint32_t wall, WallGroup group) const {
    if (weapon >= destrMatrix_.size()) return 0;
    const std::int32_t points = destrMatrix_[weapon][static_cast<std::size_t>(DestructionClass::Building)];
    if (wall == kNoWall) return points;
    // construction.md 5.3: P = floor(matrix x pct / 100), in 64 bits (a matrix cell x 1000 cannot overflow
    // it).
    const std::int32_t pct =
        config_.data->constructions->walls[wall].pointsPct[static_cast<std::size_t>(group)];
    return static_cast<std::int32_t>(std::int64_t(points) * pct / 100);
}

WallGroup World::struckGroup(std::uint32_t weapon) const {
    return config_.data->weapons[weapon].kind == WeaponKind::Atgm ? WallGroup::Shaped : WallGroup::Bullet;
}

// construction.md 5.1: floor f of b reads wallAt(b, f x floor_height_m + aim_height_m); the structure wall is
// floor 0's. Static: derived once from the map's keys (or defaults[kind]) and the table. A building that does
// not resolve (the table and the map disagree; worldConfigError() refuses that config) has no construction.
void World::initConstructions() {
    bldSlotWall_.clear();
    bldStructWall_.clear();
    if (!config_.data || !config_.data->constructions || !rules_ || !config_.buildings) return;
    const ConstructionRules& k = *config_.data->constructions;
    const std::uint32_t n = buildings_.count();
    bldSlotWall_.assign(n, {});
    bldStructWall_.assign(n, kNoWall);
    for (std::uint32_t b = 0; b < n && b < config_.buildings->size(); ++b) {
        const MapBuilding& mb = (*config_.buildings)[b];
        ConstructionSpec spec;
        std::string why;
        if (!resolveConstruction(k, mb.kind, mb.construction ? &*mb.construction : nullptr, spec, why)) {
            bldSlotWall_[b].assign(std::size_t(buildings_[b].floors), kNoWall);
            continue;
        }
        for (std::int32_t f = 0; f < buildings_[b].floors; ++f)
            bldSlotWall_[b].push_back(
                ConstructionRules::wallAt(spec, Scalar(f) * rules_->garrison.floorHeightM + k.aimHeightM));
        bldStructWall_[b] = ConstructionRules::wallAt(spec, k.aimHeightM);
    }
}

std::uint32_t World::slotWallOf(std::uint32_t b, std::int32_t floor) const {
    if (b >= bldSlotWall_.size() || bldSlotWall_[b].empty()) return kNoWall;
    const auto f = std::size_t(std::clamp<std::int32_t>(floor, 0, std::int32_t(bldSlotWall_[b].size()) - 1));
    return bldSlotWall_[b][f];
}

std::optional<std::uint32_t> World::buildingWall(std::uint32_t b, std::int32_t floor) const {
    if (b >= bldSlotWall_.size() || floor < 0 || std::size_t(floor) >= bldSlotWall_[b].size())
        return std::nullopt;
    const std::uint32_t w = bldSlotWall_[b][std::size_t(floor)];
    return w == kNoWall ? std::nullopt : std::optional<std::uint32_t>(w);
}

std::optional<std::uint32_t> World::buildingStructureWall(std::uint32_t b) const {
    if (b >= bldStructWall_.size() || bldStructWall_[b] == kNoWall) return std::nullopt;
    return bldStructWall_[b];
}

std::string_view World::wallId(std::uint32_t wall) const {
    if (!config_.data || !config_.data->constructions || wall >= config_.data->constructions->walls.size())
        return {};
    return config_.data->constructions->walls[wall].id;
}

// Construction: every building intact with its static floors and capacity; with building damage, SP(b) =
// |cells| x intact floors x points_per_cell_floor, the weapons' points by index, and the battle file's damage
// (19.10: state derived, no event, no roll, no points; a ruin's cells change now).
void World::initBuildingDamage() {
    const std::uint32_t n = buildings_.count();
    bldDamage_.assign(n, 0);
    bldState_.assign(n, 0);
    bldSP_.assign(n, 0);
    bldFloors_.resize(n);
    bldCapacity_.resize(n);
    lastFirer_.assign(n, kNoSoldier);
    lastWeapon_.assign(n, kNoWeapon);
    bldFace_.assign(n, {});
    bldFaceHoled_.assign(n, {});
    bldFallen_.assign(n, 0);
    for (std::uint32_t b = 0; b < n; ++b) {
        bldFloors_[b] = buildings_[b].floors;
        bldCapacity_[b] = buildings_[b].capacity;
        bldFace_[b].assign(buildings_[b].faces.size(), 0);
        bldFaceHoled_[b].assign(buildings_[b].faces.size(), 0);
    }
    if (!damageOn()) return;
    const BuildingDamageRules& d = rules_->buildingDamage;
    // Faces: the matrix is the source of the points (initDestruction ran before this), so with no matrix
    // there are no building points and no faces to keep.
    facesOn_ = !destrMatrix_.empty();
    initSections(); // destruction-v2.md 12: before the battle file's damage sets states (applyFloors reads
                    // it)
    ruinTerrain_ = config_.data->terrain;
    ruinTerrain_.featureMultiplier[static_cast<std::size_t>(Feature::Ruin)] = d.ruinMult;
    // The cell rules rebuild costs too (destruction_cells.cpp settleCell, breach gaps): one rule set for
    // every rebuildCostsAt call, so ruinTerrain_ also holds the destruction rows and destrTerrain_ the ruin
    // row.
    // destrTerrain_ exists whenever the destruction rules are loaded and the World owns its grid (props alone
    // need it); the destruction rows go into ruinTerrain_ only with the cell rules.
    if (rules_->destruction.enabled && ownGrid_)
        destrTerrain_.featureMultiplier[static_cast<std::size_t>(Feature::Ruin)] = d.ruinMult;
    if (cellsOn_) applyDestructionTerrain(ruinTerrain_);
    for (std::uint32_t b = 0; b < n; ++b) {
        const std::int64_t sp =
            std::int64_t(buildings_[b].cells.size()) * buildings_[b].floors * d.pointsPerCellFloor;
        bldSP_[b] = static_cast<std::int32_t>(std::min<std::int64_t>(sp, INT32_MAX));
        if (config_.buildingDamage && b < config_.buildingDamage->size()) {
            bldDamage_[b] = std::clamp((*config_.buildingDamage)[b], 0, bldSP_[b]);
            setBuildingState(b, stateFor(b, bldDamage_[b]));
            // destruction.md 12.1: loaded in state 3, no face has points, so the low half has fallen.
            if (facesOn_ && bldState_[b] == static_cast<std::int32_t>(BuildingDamageState::PartialCollapse))
                bldFallen_[b] = kHalfLow;
        }
    }
    // destruction-v2.md 9.2: the doors of a building that starts in state 3 or 4 carry the spill from tick 0
    // (the start is not a change: groundRevision starts at 0).
    for (std::uint32_t b = 0; b < n; ++b)
        applySpill(b);
    groundDirty_ = false;
}

// 19.3: the highest k with 100 x D >= min_pct_k x SP (integers, exact). State 0's min_pct is 0.
std::int32_t World::stateFor(std::uint32_t b, std::int32_t damage) const {
    const auto& states = rules_->buildingDamage.states;
    std::int32_t s = 0;
    for (std::size_t k = 1; k < states.size(); ++k)
        if (std::int64_t(100) * damage >= std::int64_t(states[k].minPct) * bldSP_[b]) s = std::int32_t(k);
    return s;
}

// 19.4 for s <= 3: floors_s = min(floors_cap_s, max(1, floors - floors_lost_s)), capacity_s =
// min(max_capacity, floor(|cells| x 4 x floors_s x capacity_pct_s / (100 x m2_per_soldier))). 19.6 for s = 4:
// floors 0, capacity 0 and every cell of b becomes a ruin cell (the World's grid: Feature::Ruin with the ruin
// row's movement costs), then the path finder rescans its cheapest costs.
void World::setBuildingState(std::uint32_t b, std::int32_t s) {
    bldState_[b] = s;
    const BuildingInfo& info = buildings_[b];
    if (s == static_cast<std::int32_t>(BuildingDamageState::Ruined)) {
        bldFloors_[b] = bldCapacity_[b] = 0;
        for (const CellXY c : info.cells) {
            ownGrid_->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Ruin);
            ownGrid_->rebuildCostsAt(std::uint32_t(c.x), std::uint32_t(c.y), ruinTerrain_);
        }
        paths_->finder().refreshCosts();
        return;
    }
    applyFloors(b); // destruction-v2.md 6: floors_s and the storeys still standing
}

void World::addBuildingDamage(std::uint32_t b, std::int32_t points, std::uint32_t firer, std::uint32_t weapon,
                              std::uint32_t face) {
    if (points <= 0 || bldState_[b] == static_cast<std::int32_t>(BuildingDamageState::Ruined)) return;
    if (facesOn_ && face != kNoFace && face < bldFace_[b].size())
        bldFace_[b][face] = static_cast<std::int32_t>(
            std::min<std::int64_t>(rules_->destruction.maxPoints, std::int64_t(bldFace_[b][face]) + points));
    bldDamage_[b] =
        static_cast<std::int32_t>(std::min<std::int64_t>(bldSP_[b], std::int64_t(bldDamage_[b]) + points));
    lastFirer_[b] = firer;
    lastWeapon_[b] = weapon;
}

// 8.3: the half whose faces (by midpoint; a midpoint on the split line is neither) hold more points; a tie
// the low half.
std::uint8_t World::chooseFallenHalf(std::uint32_t b) const {
    std::int64_t low = 0, high = 0;
    const BuildingInfo& info = buildings_[b];
    for (std::size_t f = 0; f < bldFace_[b].size() && f < info.faceHalf.size(); ++f) {
        if (info.faceHalf[f] == kHalfLow) low += bldFace_[b][f];
        if (info.faceHalf[f] == kHalfHigh) high += bldFace_[b][f];
    }
    return high > low ? kHalfHigh : kHalfLow;
}

// 19.5, buildings in index order, for each whose damage reached a higher state this tick: the event, the
// collapse roll, the shock, then the floors lost (drop and reslot) or the ruin (19.6). lastDamager is reset
// for every building at the end (it never outlives the tick).
void World::updateBuildingDamage() {
    if (!damageOn()) return;
    const BuildingDamageRules& d = rules_->buildingDamage;
    const std::size_t n = posX_.size();
    for (std::uint32_t b = 0; b < buildings_.count(); ++b) {
        bool reslotNeeded = false; // 19.5 step 4, run once after the storey rule (destruction-v2.md 6)
        bool stateRose = false;
        // destruction.md 8.2: a face that reached face_holed_points is holed from now on (faces in index
        // order).
        if (facesOn_ && rules_->destruction.faceHoledPoints > 0)
            for (std::uint32_t f = 0; f < bldFace_[b].size(); ++f)
                if (!bldFaceHoled_[b][f] && bldFace_[b][f] >= rules_->destruction.faceHoledPoints) {
                    bldFaceHoled_[b][f] = 1;
                    events_.push_back({.type = CombatEventType::BuildingFaceHoled, .building = b, .face = f});
                }
        const std::int32_t s = stateFor(b, bldDamage_[b]);
        if (s <= bldState_[b]) {
            if (sectionsOn_ && bldTouched_[b]) updateSections(b, false, reslotNeeded);
            if (reslotNeeded) dropAndReslot(b);
            lastFirer_[b] = kNoSoldier;
            lastWeapon_[b] = kNoWeapon;
            continue;
        }
        stateRose = true;
        const BuildingStateRule& rule = d.state(std::size_t(s));
        // 1. The new state (floors and capacity; a ruin's cells change after the men are out of their slots,
        // which is the same: nothing reads the grid in between).
        events_.push_back({.type = CombatEventType::BuildingDamaged,
                           .shooter = kNoSoldier,
                           .target = kNoSoldier,
                           .weapon = kNoWeapon,
                           .building = b,
                           .buildingState = s});
        // 2. Collapse roll: one draw per living man inside, in soldier index order (the dead hold no slot).
        if (rule.collapseKill > 0)
            for (std::uint32_t j = 0; j < n; ++j) {
                if (slotBuilding_[j] != b) continue;
                if (rng_.unit() < rule.collapseKill) {
                    hp_[j] = 0;
                    target_[j] = kNoTarget;
                    hasCover_[j] = 0;
                    leaveSlot(j);
                    events_.push_back({CombatEventType::Kill, lastFirer_[b], j, lastWeapon_[b]});
                }
            }
        // 3. The shock: an apply-step gain, capped; no supp_mult, lastThreat unchanged.
        if (rule.collapseSupp > 0)
            for (std::uint32_t j = 0; j < n; ++j)
                if (slotBuilding_[j] == b && suppressible(j)) {
                    supp_[j] = std::min(supp_[j] + Scalar(rule.collapseSupp), rules_->suppression.cap);
                    lastSuppressedTick_[j] = tick_;
                }
        setBuildingState(b, s);
        // destruction.md 8.3: on reaching state 3, the half with more face points falls.
        if (facesOn_ && s == static_cast<std::int32_t>(BuildingDamageState::PartialCollapse))
            bldFallen_[b] = chooseFallenHalf(b);
        if (s == static_cast<std::int32_t>(BuildingDamageState::Ruined)) {
            ruinSquads(b); // 5. the ruin (19.6)
        } else {
            // 4. Floors lost: men above the top floor drop to it (same cell), then every Entering or
            // Garrisoned squad of b reslots now with its Q, in squad index order: dropAndReslot, once, after
            // destruction v2's section, roof and storey steps (6).
            reslotNeeded = true;
        }
        if (sectionsOn_ && (bldTouched_[b] || stateRose)) updateSections(b, stateRose, reslotNeeded);
        if (sectionsOn_) applySpill(b); // destruction-v2.md 9.2: the doors of a fallen half or a ruin
        if (reslotNeeded && bldState_[b] != static_cast<std::int32_t>(BuildingDamageState::Ruined))
            dropAndReslot(b);
        lastFirer_[b] = kNoSoldier;
        lastWeapon_[b] = kNoWeapon;
    }
}

// 19.6, after the collapse roll and the points: every living man inside leaves his slot where he stands (his
// slot cell's centre, now a walkable ruin cell); then the squads of b, in index order: Approaching -> the
// Garrison is dropped and the squad halts; Entering / Garrisoned -> out (GarrisonExited) and halt; Exiting ->
// out, and the stored order starts now as if the last man were out (10.2).
void World::ruinSquads(std::uint32_t b) {
    for (std::uint32_t j = 0; j < slotBuilding_.size(); ++j)
        if (slotBuilding_[j] == b) leaveSlot(j);
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        if (s.garrisonBuilding != b) continue;
        switch (s.garrisonState) {
        case GarrisonState::Approaching:
            events_.push_back({.type = CombatEventType::OrderDropped,
                               .shooter = kNoSoldier,
                               .target = kNoSoldier,
                               .weapon = kNoWeapon,
                               .squad = si,
                               .order = CommandType::Garrison});
            stopSquad(si); // cancelApproach clears the state; the halt takes cover
            break;
        case GarrisonState::Entering:
        case GarrisonState::Garrisoned:
            s.garrisonState = GarrisonState::None;
            s.garrisonBuilding = kNoBuilding;
            emitGarrison(CombatEventType::GarrisonExited, si, b);
            stopSquad(si); // stragglers stop walking to D; everyone takes cover where he stands
            break;
        case GarrisonState::Exiting:
            refreshLeader(s);
            if (!s.exitStarted) beginExitOrder(si);
            finishExit(si);
            break;
        case GarrisonState::None:
            break;
        }
    }
}

} // namespace simcore
