// Win condition, M1 control mode (docs/design/scenarios.md, #128): the World's steps 9-11 and the
// victory config hash. Rules and their numbering follow scenarios.md. The crossing objective (#1255,
// docs/design/crossing.md 4) runs in the same place; its rules and numbering follow crossing.md.
#include "simcore/victory.h"

#include <algorithm>
#include <cstdint>

#include "simcore/hash.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/world.h"

namespace simcore {

std::uint64_t VictoryConfig::contentHash() const {
    StateHasher h;
    h.add(sideA);
    h.add(sideB);
    h.add(tickets);
    h.add(captureTicks);
    h.add(bleedTicks);
    h.add(timeLimitTicks);
    h.add(static_cast<std::uint64_t>(points.size()));
    for (const VictoryPointConfig& p : points) {
        h.add(p.centre.x);
        h.add(p.centre.y);
        h.add(p.radius);
        h.add(static_cast<std::uint8_t>(p.owner.has_value()));
        h.add(p.owner.value_or(0));
    }
    return h.value();
}

std::optional<PlayerId> World::pointOwnerPlayer(std::uint32_t p) const {
    switch (points_[p].owner) {
    case PointOwner::A:
        return config_.victory->sideA;
    case PointOwner::B:
        return config_.victory->sideB;
    case PointOwner::None:
        break;
    }
    return std::nullopt;
}

Tick World::ticksRemaining() const {
    if (outcome_.state != MatchState::Running) return 0;
    const Tick limit = config_.victory    ? config_.victory->timeLimitTicks
                       : config_.crossing ? config_.crossing->timeLimitTicks
                                          : 0;
    return tick_ < limit ? limit - tick_ : 0;
}

void World::updateVictory() {
    if (!config_.victory || outcome_.state != MatchState::Running) return; // 5: frozen after the end
    const VictoryConfig& v = *config_.victory;
    const auto c = static_cast<std::int32_t>(v.captureTicks);

    // 9. Points. Presence (3.1) is counted per soldier in index order, but counts do not depend on order.
    for (PointStatus& p : points_)
        p.presentA = p.presentB = 0;
    bool aliveA = false, aliveB = false; // for the end check (5: any unit type)
    for (std::uint32_t i = 0; i < posX_.size(); ++i) {
        if (hp_[i] <= 0) continue;
        const PlayerId o = owner_[i];
        const bool isA = o == v.sideA, isB = o == v.sideB;
        if (!isA && !isB) continue;
        (isA ? aliveA : aliveB) = true;
        const UnitClass cls = classOf(i); // a generic soldier counts as infantry
        if (cls != UnitClass::Infantry && cls != UnitClass::Engineer) continue;
        if (squads_[squadOf_[i]].broken) continue; // running away (combat.md 4.4); pinned still counts
        if (aboard(i)) continue; // transport.md 6 (scenarios.md 3.1 rule 6): a passenger is not present
        for (std::size_t p = 0; p < points_.size(); ++p) {
            const VictoryPointConfig& pc = v.points[p];
            const Scalar dx = posX_[i] - pc.centre.x, dy = posY_[i] - pc.centre.y;
            if (dx * dx + dy * dy <= pc.radius * pc.radius) // on the circle counts
                ++(isA ? points_[p].presentA : points_[p].presentB);
        }
    }
    for (std::uint32_t p = 0; p < points_.size(); ++p) {
        PointStatus& st = points_[p];
        // 3.2 The meter: one step a tick whatever the numbers; any enemy present freezes it.
        if (st.presentA > 0 && st.presentB > 0) {
            // contested
        } else if (st.presentA > 0) {
            st.meter = std::min(st.meter + 1, c);
        } else if (st.presentB > 0) {
            st.meter = std::max(st.meter - 1, -c);
        } else {
            const std::int32_t home = st.owner == PointOwner::A ? c : st.owner == PointOwner::B ? -c : 0;
            st.meter += st.meter < home ? 1 : st.meter > home ? -1 : 0;
        }
        // 3.3 Owner with hysteresis.
        const PointOwner before = st.owner;
        if (st.meter == c)
            st.owner = PointOwner::A;
        else if (st.meter == -c)
            st.owner = PointOwner::B;
        else if (st.owner == PointOwner::A && st.meter <= 0)
            st.owner = PointOwner::None;
        else if (st.owner == PointOwner::B && st.meter >= 0)
            st.owner = PointOwner::None;
        if (st.owner == before) continue;
        CombatEvent e;
        e.point = p;
        if (st.owner == PointOwner::None) {
            e.type = CombatEventType::PointNeutralised;
            e.player = before == PointOwner::A ? v.sideA : v.sideB;
        } else {
            // C >= 20 and the meter moves by at most 1 a tick, so a capture always starts from neutral.
            e.type = CombatEventType::PointCaptured;
            e.player = st.owner == PointOwner::A ? v.sideA : v.sideB;
        }
        events_.push_back(e);
    }

    // 10. Tickets: only the side holding fewer points bleeds, by the difference.
    if (v.bleedTicks > 0 && tick_ % v.bleedTicks == 0) {
        std::uint32_t pa = 0, pb = 0;
        for (const PointStatus& st : points_) {
            pa += st.owner == PointOwner::A;
            pb += st.owner == PointOwner::B;
        }
        if (pa > pb) tickets_[1] -= std::min(tickets_[1], pa - pb);
        if (pb > pa) tickets_[0] -= std::min(tickets_[0], pb - pa);
    }

    // 11. End check (5).
    const bool loseA = !aliveA || tickets_[0] == 0;
    const bool loseB = !aliveB || tickets_[1] == 0;
    if (loseA && loseB) {
        outcome_.state = MatchState::Draw;
        outcome_.reason = !aliveA || !aliveB ? MatchEndReason::Annihilation : MatchEndReason::Tickets;
    } else if (loseA || loseB) {
        outcome_.state = MatchState::Won;
        outcome_.winner = loseA ? v.sideB : v.sideA;
        const bool annihilated = loseA ? !aliveA : !aliveB;
        outcome_.reason = annihilated ? MatchEndReason::Annihilation : MatchEndReason::Tickets;
    } else if (tick_ >= v.timeLimitTicks) {
        outcome_.reason = MatchEndReason::Time;
        if (tickets_[0] == tickets_[1]) {
            outcome_.state = MatchState::Draw;
        } else {
            outcome_.state = MatchState::Won;
            outcome_.winner = tickets_[0] > tickets_[1] ? v.sideA : v.sideB;
        }
    }
    if (outcome_.state == MatchState::Running) return;
    outcome_.endTick = tick_;
    CombatEvent e;
    e.type = CombatEventType::MatchEnded;
    e.player = outcome_.state == MatchState::Won ? outcome_.winner : PlayerId(0);
    events_.push_back(e);
}

// ---------------------------------------------------------------------------------------------------------
// Crossing (#1255, crossing.md 4)

std::uint64_t CrossingConfig::contentHash() const {
    StateHasher h;
    h.add(side);
    h.add(other);
    h.add(static_cast<std::uint64_t>(exitZone.size()));
    for (const MapPoint& p : exitZone) {
        h.add(p.x);
        h.add(p.y);
    }
    h.add(static_cast<std::uint64_t>(vehicles.size()));
    for (const std::uint32_t v : vehicles)
        h.add(v);
    h.add(static_cast<std::uint64_t>(wounded.size()));
    for (const CrossingWounded& w : wounded) {
        h.add(w.squad);
        h.add(w.member);
    }
    h.add(static_cast<std::uint64_t>(deadlineTicks.size()));
    for (const Tick t : deadlineTicks)
        h.add(t);
    h.add(woundedNeeded);
    h.add(timeLimitTicks);
    return h.value();
}

std::uint32_t World::crossingSoldier(std::uint32_t i) const {
    if (!config_.crossing || i >= config_.crossing->wounded.size()) return kNoSoldier;
    const CrossingWounded& w = config_.crossing->wounded[i];
    if (w.squad >= squads_.size() || w.member >= squads_[w.squad].members.size()) return kNoSoldier;
    return squads_[w.squad].members[w.member];
}

// Rule P on the position's 2 m cell: the cell is los.h cellOf(), the one cell rule every LOS and cover read
// uses; its centre (2x + 1, 2y + 1) in whole metres makes the polygon test exact integer maths. A position
// too far out to be a cell (or not finite) is outside, before cellOf() narrows it to int32: the exit zone
// lies inside the map.
bool World::inExitZone(Vec2 p) const {
    if (!config_.crossing) return false;
    constexpr Scalar kFar = Scalar(1'000'000);
    if (!(p.x > -kFar && p.x < kFar && p.y > -kFar && p.y < kFar)) return false;
    const CellXY cell = cellOf(p);
    return insidePolygon(config_.crossing->exitZone, 2 * std::int64_t(cell.x) + 1,
                         2 * std::int64_t(cell.y) + 1);
}

// The end check's reading of listed vehicle k (4.2 step 3.1, crossing.md 1 "across"). A listed squad that
// does not exist (its spawn was refused) has no living vehicle: lost.
World::CrossingVehicle World::crossingVehicleState(std::uint32_t k) const {
    if (!config_.crossing || k >= config_.crossing->vehicles.size()) return CrossingVehicle::Lost;
    const std::uint32_t si = config_.crossing->vehicles[k];
    if (si >= squads_.size() || squads_[si].members.empty()) return CrossingVehicle::Lost;
    const std::uint32_t v = squads_[si].members[0]; // the squad's one soldier is the vehicle
    if (hp_[v] <= 0) return CrossingVehicle::Lost;
    const bool in = inExitZone(soldierPosition(v));
    if (in) return CrossingVehicle::Across;
    return immobilised_[v] ? CrossingVehicle::Lost : CrossingVehicle::EnRoute;
}

void World::updateCrossing() {
    if (!config_.crossing || outcome_.state != MatchState::Running)
        return; // 4.2: nothing changes after the end
    const CrossingConfig& c = *config_.crossing;
    const std::size_t n = crossingWounded_.size();
    const auto set = [&](std::size_t i, CrossingWoundedState st) { crossingWounded_[i] = {st, tick_}; };

    // crossing.md 1, "lost": a listed man who died aboard a destroyed carrier (5.5) is lost on the step it
    // happened. transport.cpp's carrierKilled() has already sent his WoundedLost and made him a plain
    // casualty; he is no longer wounded and not alive, which nothing else makes a listed man (the deadline
    // below is the other way, and it marks him itself; a listed man whose wounded spawn was refused is fit,
    // and if he is killed he is lost here too). Before step 1, so a dead man at R(c) is never treated.
    for (std::size_t i = 0; i < n; ++i) {
        const std::uint32_t w = crossingSoldier(std::uint32_t(i));
        if (crossingWounded_[i].state == CrossingWoundedState::Pending && w != kNoSoldier && !wounded_[w] &&
            hp_[w] <= 0)
            set(i, CrossingWoundedState::Lost);
    }

    // 1. Treated: in the exit zone on foot, or aboard a carrier that is (his carrier's position).
    for (std::size_t i = 0; i < n; ++i) {
        const std::uint32_t w = crossingSoldier(std::uint32_t(i));
        if (crossingWounded_[i].state != CrossingWoundedState::Pending || w == kNoSoldier) continue;
        const std::uint32_t at =
            aboard(w) && !squads_[aboard_[w]].members.empty() ? squads_[aboard_[w]].members[0] : w;
        if (!inExitZone(soldierPosition(at))) continue;
        set(i, CrossingWoundedState::Treated);
        events_.push_back({.type = CombatEventType::WoundedTreated,
                           .shooter = kNoSoldier,
                           .target = w,
                           .weapon = kNoWeapon});
    }

    // 2. Deadlines: he died of wounds. Any carry or drag of him is dropped first (CarryEnded / DragEnded, the
    // bearer or dragger free); then he is a plain casualty (no crawl, carry or drag), out of his seat if
    // aboard (he stays at the carrier's position), and WoundedLost goes out with no carrier. tick_ only grows
    // and a lost man stays lost, so ">=" acts on the deadline tick itself, as 4.2's "=" does.
    for (std::size_t i = 0; i < n; ++i) {
        const Tick d = c.deadlineTicks[i];
        if (d == 0 || tick_ < d || crossingWounded_[i].state != CrossingWoundedState::Pending) continue;
        set(i, CrossingWoundedState::Lost);
        // Lost all the same, with nothing to change, when his squad never spawned or its wounded spawn was
        // refused (carry.cpp spawnWounded(): he is then a fit man, and dying of wounds does not kill him).
        const std::uint32_t w = crossingSoldier(std::uint32_t(i));
        if (w == kNoSoldier || !wounded_[w]) continue;
        if (carriedBy_[w] != kNoSoldier) dropCarry(carriedBy_[w]);
        if (draggedBy_[w] != kNoSoldier) dropDrag(draggedBy_[w]);
        wounded_[w] = 0; // hp is already 0: a plain casualty
        aboard_[w] = kNoSquad;
        goalX_[w] = posX_[w];
        goalY_[w] = posY_[w];
        events_.push_back({.type = CombatEventType::WoundedLost,
                           .shooter = kNoSoldier,
                           .target = w,
                           .weapon = kNoWeapon,
                           .carrier = kNoSquad});
    }

    // 3. End check, while running.
    std::uint32_t lost = 0, treated = 0;
    bool resolved = true;
    for (const CrossingWoundedStatus& st : crossingWounded_) {
        lost += st.state == CrossingWoundedState::Lost;
        treated += st.state == CrossingWoundedState::Treated;
        resolved = resolved && st.state != CrossingWoundedState::Pending;
    }
    bool vehicleLost = false, allAcross = true;
    for (std::uint32_t k = 0; k < c.vehicles.size(); ++k) {
        const CrossingVehicle v = crossingVehicleState(k);
        vehicleLost = vehicleLost || v == CrossingVehicle::Lost;
        allAcross = allAcross && v == CrossingVehicle::Across;
    }
    const auto end = [&](PlayerId winner, MatchEndReason reason) {
        outcome_.state = MatchState::Won;
        outcome_.winner = winner;
        outcome_.reason = reason;
    };
    if (vehicleLost)
        end(c.other, MatchEndReason::VehicleLost); // 3.1
    else if (std::uint32_t(n) - lost < c.woundedNeeded)
        end(c.other, MatchEndReason::WoundedLost); // 3.2
    else if (allAcross && resolved)
        end(c.side, MatchEndReason::Crossed); // 3.3
    else if (tick_ >= c.timeLimitTicks) {     // 3.4 (">=" as in step 2: the first tick it holds is the limit)
        if (allAcross && treated >= c.woundedNeeded)
            end(c.side, MatchEndReason::Crossed);
        else
            end(c.other, MatchEndReason::Time);
    }
    if (outcome_.state == MatchState::Running) return;
    outcome_.endTick = tick_;
    CombatEvent e;
    e.type = CombatEventType::MatchEnded;
    e.player = outcome_.winner;
    events_.push_back(e);
}

} // namespace simcore
