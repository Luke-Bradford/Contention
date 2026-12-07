#pragma once
// Commands are the only way anything outside the simulation changes it
// (player input, AI decisions, scripted events). They are recorded, so a
// match can be replayed exactly from (seed + command log). ADR-0003.

#include <cstdint>
#include <vector>

#include "simcore/types.h"

namespace simcore {

// SpawnSquad without a unit type: generic unarmed soldiers (movement-only scenarios and benchmarks).
inline constexpr std::uint32_t kNoUnitType = UINT32_MAX;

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
    std::uint32_t count = 0; // SpawnSquad without a unit type only (a typed squad uses the unit's size)
    // SpawnSquad only: index into DataTables::units of the World's data, or kNoUnitType.
    std::uint32_t unitType = kNoUnitType;

    friend bool operator==(const Command&, const Command&) = default;
};

// A replay is everything needed to reproduce a match bit-for-bit.
struct Replay {
    std::uint64_t seed = 0;
    // DataTables::contentHash() of the balance data the match ran with (0 = none). Unit types in
    // commands are indices into that data, so a replay is only valid against data with this hash.
    std::uint64_t dataHash = 0;
    std::vector<Command> commands;
};

} // namespace simcore
