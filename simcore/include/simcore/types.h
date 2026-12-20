#pragma once
// Core value types for the simulation.
//
// Determinism rule (ADR-0003): all simulation maths goes through `Scalar`.
// Today it is `float`, which is deterministic for single-player and for replays
// on the same build. If we choose lockstep multiplayer, `Scalar` becomes a
// fixed-point type and only this header (plus maths helpers) needs to change.

#include <cmath>
#include <cstdint>

namespace simcore {

using Scalar = float;
using Tick = std::uint32_t;
using PlayerId = std::uint8_t;

// Simulation runs at a fixed rate; the engine interpolates between ticks.
inline constexpr std::uint32_t kTicksPerSecond = 20;
inline constexpr Scalar kTickSeconds = Scalar(1) / Scalar(kTicksPerSecond);

struct Vec2 {
    Scalar x = 0;
    Scalar y = 0;

    friend constexpr Vec2 operator+(Vec2 a, Vec2 b) { return {a.x + b.x, a.y + b.y}; }
    friend constexpr Vec2 operator-(Vec2 a, Vec2 b) { return {a.x - b.x, a.y - b.y}; }
    friend constexpr Vec2 operator*(Vec2 a, Scalar s) { return {a.x * s, a.y * s}; }
    friend constexpr bool operator==(Vec2 a, Vec2 b) = default;
};

// A map point in whole metres, x east, y north (the same frame as world positions). Here rather than in
// map.h so victory.h's crossing exit zone can use it (#1255).
struct MapPoint {
    std::int64_t x = 0;
    std::int64_t y = 0;
    friend constexpr bool operator==(MapPoint, MapPoint) = default;
};

inline Scalar lengthSq(Vec2 v) {
    return v.x * v.x + v.y * v.y;
}
inline Scalar length(Vec2 v) {
    return std::sqrt(lengthSq(v));
}

// Stable handle to an entity. `index` addresses the dense arrays; `generation`
// detects stale handles after an entity is destroyed and its slot reused.
struct EntityId {
    std::uint32_t index = UINT32_MAX;
    std::uint32_t generation = 0;

    constexpr bool valid() const { return index != UINT32_MAX; }
    friend constexpr bool operator==(EntityId, EntityId) = default;
};

inline constexpr EntityId kInvalidEntity{};

} // namespace simcore
