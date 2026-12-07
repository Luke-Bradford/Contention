#pragma once
// Helpers shared by the simcore tests. Header-only; include it from any test source.

#include <cstdint>
#include <optional>

#include "simcore/grid.h"
#include "simcore/world.h"

namespace simcore {

// Test-only set-up for states the design's tests start from ("set a soldier's value to 70"). Declared a
// friend in world.h; never used by game code. Defined only here, so every test source sees the same class.
struct WorldTestAccess {
    static void setSuppression(World& w, std::uint32_t i, Scalar value, SuppressionState state, Tick last,
                               std::optional<Vec2> threat) {
        w.supp_[i] = value;
        w.suppState_[i] = static_cast<std::uint8_t>(state);
        w.lastSuppressedTick_[i] = last;
        w.hasThreat_[i] = threat ? 1 : 0;
        w.threatX_[i] = threat ? threat->x : 0;
        w.threatY_[i] = threat ? threat->y : 0;
    }
    static void place(World& w, std::uint32_t i, Vec2 at) {
        w.posX_[i] = w.goalX_[i] = at.x;
        w.posY_[i] = w.goalY_[i] = at.y;
    }
    static void kill(World& w, std::uint32_t i) { w.hp_[i] = 0; }
    static void setBroken(World& w, std::uint32_t squad, bool broken) { w.squads_[squad].broken = broken; }
    static void setMeter(World& w, std::uint32_t point, std::int32_t meter) {
        w.points_[point].meter = meter;
    }
};

// Every terrain class at normal speed for every mobility, no slope limit; features keep their default
// multiplier of 1 (no effect on movement). Grids used by moving squads need cost layers: since #143 a move
// on a grid follows an A* path, and a grid whose costs were never built is impassable everywhere.
inline TerrainRules openRules() {
    TerrainRules r;
    for (auto& row : r.multiplier)
        row.fill(Scalar(1));
    r.maxGradePct.fill(Scalar(1000));
    return r;
}

} // namespace simcore
