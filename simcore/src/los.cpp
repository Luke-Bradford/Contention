#include "simcore/los.h"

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

Scalar losOpacity(const GameplayGrid* grid, const CombatRules& rules, CellXY a, CellXY b) {
    // Without a grid every cell is open ground with no feature: nothing to sum.
    if (!grid || a == b) return 0;
    // The walk visits the same cells from either end, but float sums depend on order: always walk from the
    // lexicographically smaller end so los(a, b) and los(b, a) are the same bits.
    if (b.x < a.x || (b.x == a.x && b.y < a.y)) std::swap(a, b);
    // Terrain opacity per metre is summed over the cells first and multiplied by l once at the end, since
    // l needs S, the visit count, which is only known when the walk is done.
    Scalar perMetre = 0, features = 0;
    const std::uint32_t visits = walkRay(a, b, [&](CellXY c) {
        if (c == b) return true; // b is the last visit and never an intermediate cell
        perMetre += rules.terrainSight(terrainOfCell(grid, c)).opacityPerM;
        if (const Feature f = featureOfCell(grid, c); f != Feature::None) {
            const FeatureSight& fs = rules.featureSight(f);
            const bool peeked =
                fs.peek && (chebyshev(c, a) <= rules.peekCells || chebyshev(c, b) <= rules.peekCells);
            if (!peeked) features += fs.opacity;
        }
        return true;
    });
    if (perMetre == 0) return features;
    const std::int64_t dx = std::int64_t(b.x) - a.x, dy = std::int64_t(b.y) - a.y;
    const Scalar distance = kCellSizeM * std::sqrt(static_cast<Scalar>(dx * dx + dy * dy));
    return perMetre * (distance / static_cast<Scalar>(visits)) + features;
}

CoverResult coverAgainst(const GameplayGrid* grid, const CombatRules& rules, CellXY target, CellXY threat,
                         bool usesCover) {
    const TerrainSight& ts = rules.terrainSight(terrainOfCell(grid, target));
    CoverClass cover = ts.cover;
    Scalar concealment = ts.concealment;
    const auto consider = [&](CellXY c) {
        const Feature f = featureOfCell(grid, c);
        if (f == Feature::None) return;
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
