#pragma once
// The reference scenario: a scripted battle used for benchmarks and for checking determinism across
// machines and builds. simcli (CMake build) and the Unreal module both run it, and the same parameters
// must give the same final state hash everywhere (ADR-0003).

#include <cstdint>

#include "simcore/world.h"

namespace simcore {

struct ReferenceScenario {
    std::uint64_t seed = 1;
    std::uint32_t squads = 250;
    std::uint32_t size = 8;    // soldiers per squad
    std::uint32_t ticks = 1200;
    // Square battle map edge, metres (8 km: the reference recorded in STATUS.md). 0 is allowed and
    // well-defined (Rng::below(0) == 0): every spawn and move target is the origin.
    std::uint32_t mapSizeM = 8000;
    // With data, squads spawn typed and armed: each takes the next rifle-role unit of the data in file
    // order (so `size` is ignored and squad sizes come from the units), and the world fights (#12).
    // Not owned; must outlive the world. Null = the unarmed movement-only scenario.
    const DataTables* data = nullptr;
};

// Queues the scenario's commands (spawns, then a move order wave every 20 ticks) into a fresh world
// created with WorldConfig{.seed = s.seed, .data = s.data}. Does not step the world.
void submitReferenceScenario(World& world, const ReferenceScenario& s);

// Creates the world, queues the scenario and steps it s.ticks times. Returns the final world.
World runReferenceScenario(const ReferenceScenario& s);

} // namespace simcore
