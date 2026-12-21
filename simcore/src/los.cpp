#include "simcore/los.h"

#include <algorithm>
#include <cmath>
#include <utility>

namespace simcore {

CellXY cellOf(Vec2 p) {
    return {static_cast<std::int32_t>(std::floor(p.x / kCellSizeM)),
            static_cast<std::int32_t>(std::floor(p.y / kCellSizeM))};
}

TerrainClass terrainOfCell(const GameplayGrid* grid, CellXY c) {
    if (!grid || !grid->inBounds(c.x, c.y)) return TerrainClass::Open;
    return grid->terrainAt(std::uint32_t(c.x), std::uint32_t(c.y));
}

Feature featureOfCell(const GameplayGrid* grid, CellXY c) {
    if (!grid || !grid->inBounds(c.x, c.y)) return Feature::None;
    return grid->featureAt(std::uint32_t(c.x), std::uint32_t(c.y));
}

Scalar reliefOfCell(const GameplayGrid* grid, CellXY c) {
    if (!grid || !grid->inBounds(c.x, c.y)) return 0;
    return grid->heightAt(std::uint32_t(c.x), std::uint32_t(c.y));
}

namespace {

// height-sight.md 2.2 for a ray already in walk order (a the lexicographically smaller end, the heights
// swapped with the ends). `on` is false when the test does not run: no grid, a == b, a negative height, or
// the shortcut of 5 (no cell can rise above the lower end of the ray).
struct Relief {
    bool on = false;
    CellXY a{};
    std::int64_t dx = 0, dy = 0;
    Scalar l2 = 0, zA = 0, dz = 0; // Scalar(L2), zA, zB - zA

    Relief(const GameplayGrid* grid, CellXY from, CellXY to, LosHeights h) {
        if (!grid || from == to || !h.on()) return;
        a = from;
        dx = std::int64_t(to.x) - from.x;
        dy = std::int64_t(to.y) - from.y;
        const Scalar zB = reliefOfCell(grid, to) + h.b;
        zA = reliefOfCell(grid, from) + h.a;
        // 5: every intermediate cell has 0 < f < 1, so the ray is at least min(zA, zB) there (to within the
        // rounding, under 0.001 m below 1,000 m); a grid no higher than that less 0.01 m cannot block it.
        if (h.shortcut && grid->heightBound() <= std::min(zA, zB) - Scalar(0.01)) return;
        // Scalar(L2) here and Scalar(t) in blocks() (0 <= t <= L2) are exact while L2 < 2^24, a ray under
        // 4,096 cells (8.2 km): every sight check's range is far below that. A longer ray (grids go to 65,536
        // cells a side, `kMaxCells` in grid.cpp) rounds them to nearest, and the quotient is IEEE's correctly
        // rounded one, so the bits are the same on every platform either way (ADR-0003).
        l2 = static_cast<Scalar>(dx * dx + dy * dy);
        dz = zB - zA;
        on = true;
    }
    // Intermediate cell c rises above the ray: t = (c - A).D, f = t / L2, z = zA + (zB - zA) x f.
    bool blocks(const GameplayGrid* grid, CellXY c) const {
        const std::int64_t t = (std::int64_t(c.x) - a.x) * dx + (std::int64_t(c.y) - a.y) * dy;
        const Scalar f = static_cast<Scalar>(t) / l2;
        const Scalar z = zA + dz * f;
        return reliefOfCell(grid, c) > z;
    }
};

// losOpacity()'s end order: the lexicographically smaller end first, its height with it.
void orderEnds(CellXY& a, CellXY& b, LosHeights& h) {
    if (b.x < a.x || (b.x == a.x && b.y < a.y)) {
        std::swap(a, b);
        std::swap(h.a, h.b);
    }
}

} // namespace

bool reliefTestRuns(const GameplayGrid* grid, CellXY a, CellXY b, LosHeights heights) {
    orderEnds(a, b, heights);
    return Relief(grid, a, b, heights).on;
}

bool reliefBlocked(const GameplayGrid* grid, CellXY a, CellXY b, LosHeights heights) {
    orderEnds(a, b, heights);
    const Relief relief(grid, a, b, heights);
    if (!relief.on) return false;
    bool blocked = false;
    // losOpacity()'s walk and its relief step, without the cell terms.
    walkRay(a, b, [&](CellXY c) {
        if (c == b) return true; // b is the last visit and never an intermediate cell
        if (relief.blocks(grid, c)) {
            blocked = true;
            return false;
        }
        return true;
    });
    return blocked;
}

TerrainSight cellTerrainSight(const GameplayGrid* grid, const CombatRules& rules, CellXY c) {
    TerrainSight ts = rules.terrainSight(terrainOfCell(grid, c));
    if (!grid || !grid->hasCellStates() || !grid->inBounds(c.x, c.y)) return ts;
    const DestructionRules& d = rules.destruction;
    const auto x = std::uint32_t(c.x), y = std::uint32_t(c.y);
    if (const std::uint8_t k = grid->forestStateAt(x, y); k > 0) {
        const auto& states = d.cls(DestructionClass::Forest).states;
        if (k < states.size() && states[k].row) {
            ts.cover = states[k].row->sight.cover;
            ts.concealment = states[k].row->sight.concealment;
            ts.opacityPerM = states[k].row->opacityPerM;
        }
    }
    if (const std::uint8_t k = grid->craterStateAt(x, y); k > 0) {
        const auto& states = d.cls(DestructionClass::Ground).states;
        if (k < states.size() && states[k].overlay) {
            if (states[k].overlay->cover > ts.cover) ts.cover = states[k].overlay->cover;
            if (states[k].overlay->concealment > ts.concealment)
                ts.concealment = states[k].overlay->concealment;
        }
    }
    // #851 (destruction-v2.md 9.2): the rubble spill combines as a crater does: the better cover, the larger
    // concealment.
    if (rules.destructionV2.enabled && grid->spillAt(x, y)) {
        const DestructionV2Rules::Spill& sp = rules.destructionV2.spill;
        if (sp.cover > ts.cover) ts.cover = sp.cover;
        if (sp.concealment > ts.concealment) ts.concealment = sp.concealment;
    }
    return ts;
}

bool CombatRules::lowFeature(Feature f) const {
    const auto v = static_cast<std::size_t>(f);
    if (v >= kFeatureCount) return v < kGridFeatureCount && destructionLow[v - kFeatureCount];
    return isLowFeature(f);
}

Scalar losOpacity(const GameplayGrid* grid, const CombatRules& rules, CellXY a, CellXY b,
                  std::span<const Scalar> smoke, bool elevated, LosExempt exempt, LosHeights heights) {
    // Without a grid every cell is open ground with no feature (and no smoke): nothing to sum.
    if (!grid || a == b) return 0;
    // The walk visits the same cells from either end, but float sums depend on order: always walk from the
    // lexicographically smaller end so los(a, b) and los(b, a) are the same bits. height-sight.md 2.2: the
    // heights go with their ends.
    orderEnds(a, b, heights);
    const Relief relief(grid, a, b, heights);
    bool reliefBlocked = false;
    // Smoke density of a cell: 0 outside the map or without a layer.
    const auto smokeAt = [&](CellXY c) -> Scalar {
        if (smoke.empty() || !grid->inBounds(c.x, c.y)) return 0;
        return smoke[std::size_t(c.y) * grid->width() + std::size_t(c.x)];
    };
    // Terrain opacity per metre (and smoke density) is summed over the cells first and multiplied by l once
    // at the end, since l needs S, the visit count, which is only known when the walk is done.
    Scalar perMetre = 0, features = 0, smokeSum = 0;
    // The destruction cell layers (#613) exist only once a wood or the ground has been damaged: until then
    // the built read, with no call per cell. `grid` is not null here: the first line of this function is
    // `if (!grid || a == b) return 0;`.
    const bool cellLayers = grid->hasCellStates();
    const std::uint32_t visits = walkRay(a, b, [&](CellXY c) {
        if (c == b) return true; // b is the last visit and never an intermediate cell
        if (relief.on && relief.blocks(grid, c)) {
            reliefBlocked = true;
            return false; // height-sight.md 2.3: the walk stops at the blocking cell
        }
        perMetre += cellLayers ? cellTerrainSight(grid, rules, c).opacityPerM
                               : rules.terrainSight(terrainOfCell(grid, c)).opacityPerM;
        smokeSum += smokeAt(c);
        if (const Feature f = featureOfCell(grid, c);
            f != Feature::None && !(elevated && rules.lowFeature(f)) && !exempt(c)) {
            const FeatureSight& fs = rules.featureSight(f);
            const bool peeked =
                fs.peek && (chebyshev(c, a) <= rules.peekCells || chebyshev(c, b) <= rules.peekCells);
            if (!peeked) features += fs.opacity;
        }
        return true;
    });
    if (reliefBlocked) return Scalar(1); // height-sight.md 2.3: exactly 1, "no line of sight"
    // combat.md 6.6: the end cells count half (the share of the ray inside them).
    const Scalar ends = smokeAt(a) + smokeAt(b);
    if (perMetre == 0 && smokeSum == 0 && ends == 0) return features;
    const std::int64_t dx = std::int64_t(b.x) - a.x, dy = std::int64_t(b.y) - a.y;
    const Scalar distance = kCellSizeM * std::sqrt(static_cast<Scalar>(dx * dx + dy * dy));
    const Scalar l = distance / static_cast<Scalar>(visits);
    const Scalar sight = perMetre * l + features;
    if (smokeSum == 0 && ends == 0) return sight; // the built bits when the ray meets no smoke
    return sight + rules.smoke.opacityPerM * l * (smokeSum + ends * Scalar(0.5));
}

CoverResult coverAgainst(const GameplayGrid* grid, const CombatRules& rules, CellXY target, CellXY threat,
                         bool usesCover) {
    return coverAgainst(grid, rules, target, threat, usesCover, {});
}

CoverResult coverAgainst(const GameplayGrid* grid, const CombatRules& rules, CellXY target, CellXY threat,
                         bool usesCover, std::span<const CellXY> skip) {
    const TerrainSight ts = cellTerrainSight(grid, rules, target);
    CoverClass cover = ts.cover;
    Scalar concealment = ts.concealment;
    const auto consider = [&](CellXY c) {
        const Feature f = featureOfCell(grid, c);
        if (f == Feature::None) return;
        if (std::find(skip.begin(), skip.end(), c) != skip.end()) return; // wrecks.md 4.5
        const FeatureSight& fs = rules.featureSight(f);
        if (fs.cover > cover) cover = fs.cover;
        if (fs.concealment > concealment) concealment = fs.concealment;
    };
    if (grid) {
        consider(target);
        // The walk moves away from the target in both axes, so once a cell is out of reach the rest are.
        walkRay(target, threat, [&](CellXY c) {
            if (chebyshev(c, target) > rules.coverReachCells) return false;
            consider(c);
            return true;
        });
    }
    return {usesCover ? cover : CoverClass::None, concealment};
}

} // namespace simcore
