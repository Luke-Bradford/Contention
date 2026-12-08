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
const CoverEffect& World::coverRow(std::uint32_t i, CellXY threat, bool usesCover) const {
    if (inside(i)) return rules_->garrison.cover;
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
    if (config_.grid && std::isfinite(p.x) && std::isfinite(p.y) && p.x >= 0 && p.y >= 0 &&
        p.x < static_cast<Scalar>(config_.grid->width()) * kCellSizeM &&
        p.y < static_cast<Scalar>(config_.grid->height()) * kCellSizeM)
        b = buildings_.at(cellOf(p));
    if (!b) return dropOrder(cmd);
    const BuildingInfo& info = buildings_[*b];
    if (info.capacity <= 0 || info.doors.empty()) return dropOrder(cmd); // 2 (no rules: capacity 0)
    for (const auto m : s.members)                                       // 3: vehicles cannot go in
        if (hp_[m] > 0 && !rules_->classSight(classOf(m)).usesCover) return dropOrder(cmd);
    if (s.broken) return dropOrder(cmd); // 4
    // 5, and 6.4's "Garrison (the same building)": inside it, entering it, approaching it or leaving it.
    if (s.garrisonState != GarrisonState::None && s.garrisonBuilding == *b) return dropOrder(cmd);
    endMission(s, true); // indirect-fire.md 3.1: the tube moves
    if (hasInside(s))
        startExit(cmd.squad, ExitOrder::Garrison, p, cmd.pace, Formation::Auto);
    else
        beginApproach(cmd.squad, *b, cmd.pace);
}

// 4 "Accepted, nobody inside": D = the door nearest the centroid's cell; cover is given up (orderMove) and
// the squad walks to D's centre at `pace` through the pathfinder. A failed path (MoveFailed) clears the state
// again (stopSquad -> cancelApproach).
void World::beginApproach(std::uint32_t si, std::uint32_t b, MovePace pace) {
    Squad& s = squads_[si];
    const std::optional<Vec2> centroid = centroidOf(s);
    if (!centroid) return;
    s.garrisonState = GarrisonState::Approaching;
    s.garrisonBuilding = b;
    s.door = nearestDoor(b, cellOf(*centroid));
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
        s.fallingBack = false;
        orderMove(si, s.exitTarget, s.exitFormation);
        break;
    case ExitOrder::FallBack: // orders.md 6, its point fixed when ordered
        s.pace = MovePace::Fast;
        s.focusSquad = kNoSquad;
        s.fallingBack = true;
        orderMove(si, s.exitTarget, s.formation);
        break;
    case ExitOrder::Run: // combat.md 4.4's fall-back of a squad that broke inside (9)
        orderMove(si, s.exitTarget, s.formation);
        break;
    case ExitOrder::Garrison:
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

// 6.2: every slot of b sorted by squared cell distance to Qc, then floor descending, then y, then x.
void World::buildSlotOrder(std::uint32_t b, CellXY qc) {
    const BuildingInfo& info = buildings_[b];
    slotOrder_.clear();
    for (const CellXY c : info.facade)
        for (std::int32_t f = 0; f < info.floors; ++f)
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
    return need > buildings_[b].capacity;
}

// 10.2, one Exiting squad: the stored order starts on the first tick the leader is out; then, if the door is
// free this tick, the next man out (the leader if inside, else the lowest member index inside) leaves his
// slot for X's centre. Once nobody living is inside: state None, GarrisonExited, and a Stop halts the squad
// (a Garrison starts its approach).
void World::exitStep(std::uint32_t si) {
    Squad& s = squads_[si];
    const std::uint32_t b = s.garrisonBuilding;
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
            s.nextDoorTick = tick_ + ticksOf(rules_->garrison.doorIntervalS);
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
    s.garrisonState = GarrisonState::None;
    s.garrisonBuilding = kNoBuilding;
    emitGarrison(CombatEventType::GarrisonExited, si, b);
    if (s.exitOrder == ExitOrder::Stop) {
        stopSquad(si); // take cover (formations.md 11.2 rule 2)
    } else if (s.exitOrder == ExitOrder::Garrison) {
        // Validated when ordered (a building cell of a building that can hold this squad's kind).
        if (const auto target = buildings_.at(cellOf(s.exitTarget)); target && hasLivingMember(s))
            beginApproach(si, *target, s.exitPace);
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
        s.nextDoorTick = tick_ + ticksOf(g.doorIntervalS);
    }
    if (s.garrisonState != GarrisonState::Entering || !hasLivingMember(s)) return;
    for (const auto m : s.members)
        if (hp_[m] > 0 && !inside(m)) return;
    s.garrisonState = GarrisonState::Garrisoned;
    s.path.clear();
    s.pathNext = 0;
    emitGarrison(CombatEventType::GarrisonEntered, si, b);
}

// 6.3 steps 2-4 against the squad's current Q: T = the first k slots of the slot order free for the squad (no
// living soldier of another squad holds them); members whose slot is in T keep it, the others in member order
// take T's untaken slots in slot order, are placed there and hold fire for reslot_hold_s.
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
    // T in slot order, with whether one of the squad already holds it.
    std::vector<std::pair<SlotRef, bool>> t;
    for (const SlotRef& slot : slotOrder_) {
        if (t.size() == k) break;
        if (!heldByOther(slot)) t.push_back({slot, false});
    }
    const auto inT = [&](std::uint32_t m) -> std::pair<SlotRef, bool>* {
        for (auto& e : t)
            if (e.first.cell.x == slotX_[m] && e.first.cell.y == slotY_[m] && e.first.floor == slotFloor_[m])
                return &e;
        return nullptr;
    };
    for (const auto m : s.members)
        if (hp_[m] > 0 && inside(m))
            if (auto* e = inT(m)) e->second = true;
    const auto hold = static_cast<std::uint32_t>(ticksOf(rules_->garrison.reslotHoldS));
    for (const auto m : s.members) {
        if (hp_[m] <= 0 || !inside(m) || inT(m)) continue;
        for (auto& e : t)
            if (!e.second) {
                e.second = true;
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

} // namespace simcore
