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
    std::uint32_t mapSizeM = 8000; // square battle map edge, metres (8 km: the reference recorded in STATUS.md)
};

// Queues the scenario's commands (spawns, then a move order wave every 20 ticks) into a fresh world
// created with WorldConfig{.seed = s.seed}. Does not step the world.
void submitReferenceScenario(World& world, const ReferenceScenario& s);

// Creates the world, queues the scenario and steps it s.ticks times. Returns the final world.
World runReferenceScenario(const ReferenceScenario& s);

} // namespace simcore
