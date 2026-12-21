#pragma once
// Line of sight, cover cells and concealment on the gameplay grid (docs/design/combat.md sections 1 and
// 3.1, #83).
//
// LOS is a pure function of the grid and two cells (and, with height in sight, the two ends' sight heights:
// docs/design/height-sight.md, #1323). Everything here is integer maths on cell coordinates plus sums and
// products in Scalar in a fixed order per ray, so every platform visits the same cells and gets the same bits
// (ADR-0003).
//
// The grid is optional: a null grid is an endless open plain (no forest, no features), which is what the
// World uses until a map is loaded (#90). Cells outside a grid count as open ground with no feature, so a
// ray may leave the map without special cases.

#include <cstdint>
#include <cstdlib>
#include <span>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/types.h"

namespace simcore {

// A cell coordinate that may lie outside any grid (or there may be no grid at all).
struct CellXY {
    std::int32_t x = 0;
    std::int32_t y = 0;
    friend constexpr bool operator==(CellXY, CellXY) = default;
};

// The cell a world point falls in: cell (x, y) covers metres [2x, 2x + 2) x [2y, 2y + 2).
CellXY cellOf(Vec2 worldMetres);

// Chebyshev distance max(|dx|, |dy|) in cells: what "within k cells" means in combat.md.
inline std::int32_t chebyshev(CellXY a, CellXY b) {
    const std::int32_t dx = std::abs(a.x - b.x), dy = std::abs(a.y - b.y);
    return dx > dy ? dx : dy;
}

// The supercover ray walk of combat.md 1.1 from the centre of `a` to the centre of `b`. Calls
// visit(CellXY) for every visited cell in order; `a` itself is not visited and `b` is the last call. At an
// exact corner it visits the x-side cell, then the y-side cell, then the diagonal one. `visit` returns
// false to stop the walk early. Returns the number of visit calls made (S, if the walk ran to the end).
template <typename Visit> std::uint32_t walkRay(CellXY a, CellXY b, Visit&& visit) {
    const std::int64_t dx = std::int64_t(b.x) - a.x, dy = std::int64_t(b.y) - a.y;
    const std::int32_t sx = dx > 0 ? 1 : (dx < 0 ? -1 : 0), sy = dy > 0 ? 1 : (dy < 0 ? -1 : 0);
    const std::int64_t nx = dx < 0 ? -dx : dx, ny = dy < 0 ? -dy : dy;
    CellXY c = a;
    std::int64_t ix = 0, iy = 0;
    std::uint32_t visits = 0;
    while (ix < nx || iy < ny) {
        // Which cell edge the segment crosses next, both sides scaled by 2 * nx * ny (no division).
        const std::int64_t toX = (2 * ix + 1) * ny, toY = (2 * iy + 1) * nx;
        if (toX < toY) {
            c.x += sx;
            ++ix;
            ++visits;
            if (!visit(c)) return visits;
        } else if (toX > toY) {
            c.y += sy;
            ++iy;
            ++visits;
            if (!visit(c)) return visits;
        } else {
            ++visits;
            if (!visit(CellXY{c.x + sx, c.y})) return visits;
            ++visits;
            if (!visit(CellXY{c.x, c.y + sy})) return visits;
            c.x += sx;
            c.y += sy;
            ++ix;
            ++iy;
            ++visits;
            if (!visit(c)) return visits;
        }
    }
    return visits;
}

// Terrain class and feature of a cell: open ground with no feature without a grid or outside it.
TerrainClass terrainOfCell(const GameplayGrid* grid, CellXY c);
Feature featureOfCell(const GameplayGrid* grid, CellXY c);

// height-sight.md 2.2: H(c), the relief of the map at a cell (GameplayGrid::heightAt), 0 without a grid or
// outside it (as terrainOfCell() treats such a cell as open ground).
Scalar reliefOfCell(const GameplayGrid* grid, CellXY c);

// The terrain row a cell reads (cover, concealment, opacity per metre): its terrain class's row, with the
// destruction cell layers of the grid applied (#613, destruction.md 6, 7): a forest cell in a damaged state
// reads that state's row in place of the forest row, and a crater makes cover the better and concealment
// the larger of the two. Open ground without a grid or outside it.
TerrainSight cellTerrainSight(const GameplayGrid* grid, const CombatRules& rules, CellXY c);

// Opacity of the ray from cell a to cell b (combat.md 1.2): terrain opacity_per_m x l over the
// intermediate cells, where l = (distance between the cell centres) / S, plus each feature's opacity
// unless it peeks and lies within rules.peekCells of a or of b. 0 when a == b. Not clamped: LOS is clear
// while the result is < 1. Symmetric: losOpacity(a, b) == losOpacity(b, a).
//
// Smoke (#195, combat.md 6.6): `smoke` is the smoke density of every grid cell (row-major, y * width + x;
// empty = no smoke). It adds rules.smoke.opacity_per_m x l x (the intermediate cells' densities + half of
// each end cell's). A ray with no smoke on it gets the same bits as without the layer.
//
// Elevated (#227, buildings.md 7.2): when either end is a soldier upstairs in a building, the low features
// (hedge, hulk) add no opacity anywhere on the ray. It is a property of the pair, so LOS stays symmetric.
//
// Exempt (#1212, indirect-fire.md 1.1): an intermediate cell with a feature for which `exempt` returns true
// adds no feature term (its terrain and smoke still count). Only the observed check passes one; without it
// (the default) the sum is the same bits as before. A per-cell test, so LOS stays symmetric with it too.
//
// Heights (#1323, height-sight.md 2.2-2.3): `heights.a` and `heights.b` are the sight heights in metres above
// the ground H of cells a and b (in that order). When both are >= 0 the relief test runs inside the walk,
// before each cell's terms: from the lexicographically smaller end (the heights swapped with the ends),
// zA = H(A) + hA, zB = H(B) + hB, and for each intermediate cell c, t = (c - A).(B - A) in 64-bit integers,
// f = Scalar(t) / Scalar(L2), z = zA + (zB - zA) x f; H(c) > z blocks the ray, the walk stops and the result
// is exactly 1. A ray the relief does not block gets the built sum, the same bits as without heights. A
// negative height (the default) means none: no relief test.
struct LosExempt {
    bool (*test)(const void* context, CellXY c) = nullptr; // null: no cell is exempt
    const void* context = nullptr;
    bool operator()(CellXY c) const { return test && test(context, c); }
};
struct LosHeights {
    Scalar a = -1, b = -1; // sight heights of the first and the second end; negative = none
    // height-sight.md 5's shortcut (the same results): skip the test of a ray that no cell can block, when
    // GameplayGrid::heightBound() <= min(zA, zB) - 0.01. Only the shortcut's tests turn it off.
    bool shortcut = true;
    bool on() const { return a >= 0 && b >= 0; }
};
Scalar losOpacity(const GameplayGrid* grid, const CombatRules& rules, CellXY a, CellXY b,
                  std::span<const Scalar> smoke = {}, bool elevated = false, LosExempt exempt = {},
                  LosHeights heights = {});

// T-HLOS-9's hook: whether losOpacity() with these ends and heights runs the relief test on any cell (false
// with no grid, a == b, a negative height, or when the shortcut skips the ray).
bool reliefTestRuns(const GameplayGrid* grid, CellXY a, CellXY b, LosHeights heights);

// height-sight.md 2.2 alone (#1324, hull-down 6): whether the relief blocks the ray from a to b at these
// heights, with the same end order, walk and shortcut as losOpacity(), so it is true exactly when
// losOpacity() with these heights stops at a blocking cell. Terrain, features and smoke are not read. False
// whenever the test does not run (reliefTestRuns() false).
bool reliefBlocked(const GameplayGrid* grid, CellXY a, CellXY b, LosHeights heights);

// buildings.md 7.2: the features an elevated soldier sees over (walls already add no opacity). Props of
// every type are low too (props.md 2.1 item 5: the tallest, 2.4 m, is far below a first floor).
constexpr bool isLowFeature(Feature f) {
    switch (f) {
    case Feature::Hedge:
    case Feature::Hulk:
    case Feature::Vehicle:
    case Feature::Shed:
    case Feature::Pile:
    case Feature::Bales:
    case Feature::Fence:
    case Feature::BurningHulk: // wrecks.md 4.3: low, as a cold hulk
        return true;
    case Feature::None:
    case Feature::Wall:
    case Feature::Building:
    case Feature::Ruin: // buildings.md 19.7 "everything else as built": 7.2's list does not name it
        return false;
    }
    return false;
}

// combat.md 3.1: the cover and concealment a target in cell `target` has against a threat in cell
// `threat`. The cover cells are the target's cell plus the cells the walk from target to threat visits
// within rules.coverReachCells of the target. Cover is the best of the target cell's terrain and the
// features in the cover cells (None when !usesCover); concealment is the largest of the same.
struct CoverResult {
    CoverClass cover = CoverClass::None;
    Scalar concealment = 0;
};
CoverResult coverAgainst(const GameplayGrid* grid, const CombatRules& rules, CellXY target, CellXY threat,
                         bool usesCover);
// wrecks.md 4.5 (#1335): the same, with the features of the cells in `skip` not counted (a live immobilised
// vehicle's own hulk cells, when it is the target of a spotting check). The terrain still counts. An empty
// `skip` is the call above exactly.
CoverResult coverAgainst(const GameplayGrid* grid, const CombatRules& rules, CellXY target, CellXY threat,
                         bool usesCover, std::span<const CellXY> skip);

} // namespace simcore
