#pragma once
// The authoritative game state and its fixed-step update.
//
// Layout is data-oriented: soldiers live in parallel arrays (structure of
// arrays), squads reference their members by index. This keeps thousands of
// units cheap to update and trivially hashable. The engine never writes here;
// it reads snapshots/events and sends Commands (ADR-0002, ADR-0005).

#include <cstdint>
#include <vector>

#include "simcore/command.h"
#include "simcore/rng.h"
#include "simcore/types.h"

namespace simcore {

struct Squad {
    PlayerId owner = 0;
    std::vector<std::uint32_t> members; // soldier indices
    Vec2 destination{};
    bool moving = false;
};

struct WorldConfig {
    std::uint64_t seed = 0;
    Scalar soldierSpeed = Scalar(1.6); // metres per second, steady walk/jog
    Scalar arriveRadius = Scalar(0.25);
    Scalar formationSpacing = Scalar(3.0); // metres between squad members
};

class World {
public:
    explicit World(const WorldConfig& config = {});

    // Queue a command. It runs at the start of `cmd.tick` (or the next tick
    // if that tick is already past). Commands are also kept for replays.
    void submit(const Command& cmd);

    // Advance the simulation by exactly one fixed tick.
    void step();
    void stepN(std::uint32_t ticks);

    std::uint64_t stateHash() const;
    Tick tick() const { return tick_; }
    const Replay& replay() const { return replay_; }

    // Read-only views for the presentation layer and tests.
    std::size_t soldierCount() const { return posX_.size(); }
    Vec2 soldierPosition(std::uint32_t i) const { return {posX_[i], posY_[i]}; }
    PlayerId soldierOwner(std::uint32_t i) const { return owner_[i]; }
    const std::vector<Squad>& squads() const { return squads_; }

    // Re-run a recorded match from scratch to `untilTick`.
    static World fromReplay(const Replay& replay, Tick untilTick, const WorldConfig& base = {});

private:
    void applyCommands();
    void apply(const Command& cmd);
    void spawnSquad(PlayerId player, Vec2 centre, std::uint32_t count);
    void orderMove(std::uint32_t squad, Vec2 target);
    void updateMovement();
    Vec2 formationSlot(const Squad& squad, std::size_t slot) const;

    WorldConfig config_;
    Rng rng_;
    Tick tick_ = 0;

    // Soldiers (structure of arrays).
    std::vector<Scalar> posX_, posY_;
    std::vector<Scalar> goalX_, goalY_;
    std::vector<PlayerId> owner_;
    std::vector<std::uint32_t> squadOf_;

    std::vector<Squad> squads_;

    std::vector<Command> pending_; // not yet executed, kept sorted
    Replay replay_;
};

} // namespace simcore
