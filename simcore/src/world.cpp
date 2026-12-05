#include "simcore/world.h"

#include <algorithm>
#include <cmath>
#include <span>

#include "simcore/hash.h"

namespace simcore {

World::World(const WorldConfig& config) : config_(config), rng_(config.seed) {
    replay_.seed = config.seed;
}

void World::submit(const Command& cmd) {
    Command c = cmd;
    if (c.tick < tick_) c.tick = tick_;
    replay_.commands.push_back(c);
    // Keep pending commands in a fixed order: by tick, then submission order.
    // stable ordering is a determinism rule: no hash-map iteration, no pointers.
    auto it = std::upper_bound(pending_.begin(), pending_.end(), c,
                               [](const Command& a, const Command& b) { return a.tick < b.tick; });
    pending_.insert(it, c);
}

void World::step() {
    applyCommands();
    updateMovement();
    ++tick_;
}

void World::stepN(std::uint32_t ticks) {
    for (std::uint32_t i = 0; i < ticks; ++i) step();
}

void World::applyCommands() {
    std::size_t n = 0;
    while (n < pending_.size() && pending_[n].tick <= tick_) {
        apply(pending_[n]);
        ++n;
    }
    pending_.erase(pending_.begin(), pending_.begin() + static_cast<std::ptrdiff_t>(n));
}

void World::apply(const Command& cmd) {
    switch (cmd.type) {
    case CommandType::SpawnSquad:
        spawnSquad(cmd.player, cmd.target, cmd.count);
        break;
    case CommandType::Move:
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player)
            orderMove(cmd.squad, cmd.target);
        break;
    case CommandType::Stop:
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player) {
            Squad& s = squads_[cmd.squad];
            s.moving = false;
            for (auto m : s.members) {
                goalX_[m] = posX_[m];
                goalY_[m] = posY_[m];
            }
        }
        break;
    }
}

void World::spawnSquad(PlayerId player, Vec2 centre, std::uint32_t count) {
    Squad squad;
    squad.owner = player;
    squad.destination = centre;
    const auto squadIndex = static_cast<std::uint32_t>(squads_.size());
    for (std::uint32_t i = 0; i < count; ++i) {
        // Small seeded jitter so squads don't spawn on a perfect grid.
        const Scalar jx = (rng_.unit() - Scalar(0.5)) * Scalar(2.0);
        const Scalar jy = (rng_.unit() - Scalar(0.5)) * Scalar(2.0);
        const auto idx = static_cast<std::uint32_t>(posX_.size());
        squad.members.push_back(idx);
        const Vec2 slot = centre + Vec2{Scalar(i % 4) * config_.formationSpacing,
                                        Scalar(i / 4) * config_.formationSpacing};
        posX_.push_back(slot.x + jx);
        posY_.push_back(slot.y + jy);
        goalX_.push_back(slot.x + jx);
        goalY_.push_back(slot.y + jy);
        owner_.push_back(player);
        squadOf_.push_back(squadIndex);
    }
    squads_.push_back(std::move(squad));
}

// M0 formation: a simple line abreast behind the destination point. Real
// formations (wedge, column, terrain-adaptive, leader + slots) come in M1.
Vec2 World::formationSlot(const Squad& squad, std::size_t slot) const {
    const auto n = static_cast<Scalar>(squad.members.size());
    const Scalar offset = (static_cast<Scalar>(slot) - (n - 1) * Scalar(0.5)) * config_.formationSpacing;
    return squad.destination + Vec2{offset, 0};
}

void World::orderMove(std::uint32_t squadIndex, Vec2 target) {
    Squad& s = squads_[squadIndex];
    s.destination = target;
    s.moving = true;
    for (std::size_t i = 0; i < s.members.size(); ++i) {
        const Vec2 g = formationSlot(s, i);
        goalX_[s.members[i]] = g.x;
        goalY_[s.members[i]] = g.y;
    }
}

void World::updateMovement() {
    const Scalar step = config_.soldierSpeed * kTickSeconds;
    const Scalar arriveSq = config_.arriveRadius * config_.arriveRadius;
    const std::size_t n = posX_.size();
    for (std::size_t i = 0; i < n; ++i) {
        const Scalar dx = goalX_[i] - posX_[i];
        const Scalar dy = goalY_[i] - posY_[i];
        const Scalar distSq = dx * dx + dy * dy;
        if (distSq <= arriveSq) continue;
        const Scalar dist = std::sqrt(distSq);
        if (dist <= step) {
            posX_[i] = goalX_[i];
            posY_[i] = goalY_[i];
        } else {
            const Scalar k = step / dist;
            posX_[i] += dx * k;
            posY_[i] += dy * k;
        }
    }
    for (auto& s : squads_) {
        if (!s.moving) continue;
        bool arrived = true;
        for (auto m : s.members) {
            const Scalar dx = goalX_[m] - posX_[m];
            const Scalar dy = goalY_[m] - posY_[m];
            if (dx * dx + dy * dy > arriveSq) { arrived = false; break; }
        }
        if (arrived) s.moving = false;
    }
}

std::uint64_t World::stateHash() const {
    StateHasher h;
    h.add(tick_);
    for (auto w : std::span<const std::uint64_t, 4>(rng_.state(), 4)) h.add(w);
    h.add(static_cast<std::uint64_t>(posX_.size()));
    for (std::size_t i = 0; i < posX_.size(); ++i) {
        h.add(posX_[i]);
        h.add(posY_[i]);
        h.add(goalX_[i]);
        h.add(goalY_[i]);
        h.add(owner_[i]);
        h.add(squadOf_[i]);
    }
    h.add(static_cast<std::uint64_t>(squads_.size()));
    for (const auto& s : squads_) {
        h.add(s.owner);
        h.add(s.destination.x);
        h.add(s.destination.y);
        h.add(static_cast<std::uint8_t>(s.moving));
    }
    return h.value();
}

World World::fromReplay(const Replay& replay, Tick untilTick, const WorldConfig& base) {
    WorldConfig cfg = base;
    cfg.seed = replay.seed;
    World w(cfg);
    for (const auto& c : replay.commands) w.submit(c);
    while (w.tick() < untilTick) w.step();
    return w;
}

} // namespace simcore
