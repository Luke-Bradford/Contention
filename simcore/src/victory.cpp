// Win condition, M1 control mode (docs/design/scenarios.md, #128): the World's steps 9-11 and the
// victory config hash. Rules and their numbering follow scenarios.md.
#include "simcore/victory.h"

#include <algorithm>

#include "simcore/hash.h"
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
    if (!config_.victory || outcome_.state != MatchState::Running) return 0;
    const Tick limit = config_.victory->timeLimitTicks;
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

} // namespace simcore
