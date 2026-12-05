#pragma once
// Commands are the only way anything outside the simulation changes it
// (player input, AI decisions, scripted events). They are recorded, so a
// match can be replayed exactly from (seed + command log). ADR-0003.

#include <cstdint>
#include <vector>

#include "simcore/types.h"

namespace simcore {

enum class CommandType : std::uint8_t {
    SpawnSquad = 0, // spawn `count` soldiers around `target` for `player`
    Move = 1,       // squad moves to `target`
    Stop = 2,       // squad halts
};

struct Command {
    Tick tick = 0;          // tick on which the command executes
    PlayerId player = 0;
    CommandType type = CommandType::Move;
    std::uint32_t squad = 0; // squad index (Move/Stop); ignored for SpawnSquad
    Vec2 target{};
    std::uint32_t count = 0; // SpawnSquad only

    friend bool operator==(const Command&, const Command&) = default;
};

// A replay is everything needed to reproduce a match bit-for-bit.
struct Replay {
    std::uint64_t seed = 0;
    std::vector<Command> commands;
};

} // namespace simcore
