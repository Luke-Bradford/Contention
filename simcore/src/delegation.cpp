// Player-side delegation (#317): docs/design/delegation.md 2-5 and 8. Section numbers below refer to that
// document.

#include "simcore/delegation.h"

#include <algorithm>
#include <array>

#include "simcore/hash.h"
#include "simcore/world.h"

namespace simcore {

Delegation::Delegation(PlayerId player, const AiLevel& level, std::uint64_t matchSeed)
    : player_(player), level_(level), seed_(matchSeed) {}

std::uint32_t Delegation::handOver(const World& w, std::span<const std::uint32_t> squads,
                                   std::uint32_t point) {
    refusal_ = HandOverRefusal::None;
    const VictoryConfig* vc = w.victory();
    if (!vc || point >= vc->points.size()) {
        refusal_ = HandOverRefusal::BadPoint;
        return 0;
    }
    // Section 2's filter: P's squads with a living member, not Idle; in index order, each once.
    std::vector<std::uint32_t> req(squads.begin(), squads.end());
    std::sort(req.begin(), req.end());
    req.erase(std::unique(req.begin(), req.end()), req.end());
    std::vector<std::uint32_t> keep;
    bool rifle = false;
    Vec2 sum{};
    for (const auto s : req) {
        if (s >= w.squads().size() || w.squads()[s].owner != player_) continue;
        const AiSquadClass c = aiClassify(w, s, level_.spentFrac);
        if (!c.alive || c.kind == AiSquadKind::Idle) continue;
        keep.push_back(s);
        rifle = rifle || (c.kind == AiSquadKind::Line && !c.spent);
        sum = sum + c.centroid;
    }
    if (keep.empty()) {
        refusal_ = HandOverRefusal::NoSquads;
        return 0;
    }
    const auto owner = w.pointOwnerPlayer(point);
    const AiTask task = owner && *owner == player_ ? AiTask::Hold : AiTask::Take;
    if (task == AiTask::Take && !rifle) {
        refusal_ = HandOverRefusal::NoRifleSquad;
        return 0;
    }
    // The lowest free number, counting a group this request would empty as free (rule 1 runs first).
    std::array<bool, kMaxDelegationGroups + 1> used{};
    for (const Group& g : groups_)
        used[g.number] =
            std::any_of(g.commander.scope().begin(), g.commander.scope().end(),
                        [&](std::uint32_t s) { return !std::binary_search(keep.begin(), keep.end(), s); });
    std::uint32_t number = 0;
    for (std::uint32_t g = 1; g <= kMaxDelegationGroups && number == 0; ++g)
        if (!used[g]) number = g;
    if (number == 0) {
        refusal_ = HandOverRefusal::NoFreeGroup;
        return 0;
    }
    for (const auto s : keep)
        release(s);
    const AiGroupSpec spec{.number = number,
                           .made = w.tick(),
                           .squads = keep,
                           .task = task,
                           .point = point,
                           .g0 = sum * (Scalar(1) / Scalar(keep.size()))};
    const auto at = std::lower_bound(groups_.begin(), groups_.end(), number,
                                     [](const Group& g, std::uint32_t n) { return g.number < n; });
    groups_.insert(at, Group{.number = number, .commander = Commander(player_, level_, seed_, spec)});
    return number;
}

void Delegation::release(std::uint32_t squad) {
    for (Group& g : groups_)
        g.commander.release(squad);
    dropEmpty();
}

void Delegation::dropEmpty() {
    std::erase_if(groups_, [](const Group& g) { return g.commander.scope().empty(); });
}

std::uint32_t Delegation::groupOf(std::uint32_t squad) const {
    for (const Group& g : groups_)
        if (g.commander.inScope(squad)) return g.number;
    return 0;
}

void Delegation::update(World& world) {
    events_.clear();
    // Rule 3: a squad with no living member goes back to the player.
    for (Group& g : groups_) {
        const std::vector<std::uint32_t> scope = g.commander.scope();
        for (const auto s : scope) {
            const Squad& sq = world.squads()[s];
            if (std::any_of(sq.members.begin(), sq.members.end(),
                            [&](std::uint32_t m) { return world.soldierAlive(m); }))
                continue;
            g.commander.release(s);
            if (!g.commander.scope().empty()) continue;
            Vec2 sum{};
            for (const auto m : sq.members)
                sum = sum + world.soldierPosition(m);
            const Vec2 at = sq.members.empty() ? sum : sum * (Scalar(1) / Scalar(sq.members.size()));
            events_.push_back({.type = DelegationEvent::Type::GroupDestroyed, .group = g.number, .at = at});
        }
    }
    dropEmpty();
    for (Group& g : groups_) {
        g.commander.update(world);
        const AiTaskOutcome& o = g.commander.outcome();
        if (o.kind == AiTaskOutcome::Kind::Done)
            events_.push_back({.type = DelegationEvent::Type::TakeDone, .group = g.number, .point = o.point});
        else if (o.kind == AiTaskOutcome::Kind::Failed)
            events_.push_back({.type = DelegationEvent::Type::TakeFailed,
                               .group = g.number,
                               .point = o.point,
                               .fallback = o.fallback});
    }
    std::erase_if(groups_, [](const Group& g) { return g.commander.dissolved(); });
}

std::uint64_t Delegation::stateHash() const {
    StateHasher h;
    h.add(player_);
    h.add(static_cast<std::uint64_t>(groups_.size()));
    for (const Group& g : groups_) {
        h.add(g.number);
        h.add(g.commander.stateHash());
    }
    return h.value();
}

std::vector<DelegationGroup> Delegation::groups() const {
    std::vector<DelegationGroup> out;
    out.reserve(groups_.size());
    for (const Group& g : groups_)
        out.push_back({.number = g.number,
                       .task = g.commander.task(),
                       .point = g.commander.taskPoint(),
                       .hasHoldDir = g.commander.hasHoldDir(),
                       .holdDir = g.commander.holdDir(),
                       .squads = g.commander.scope(),
                       .intent = &g.commander.intent()});
    return out;
}

} // namespace simcore
