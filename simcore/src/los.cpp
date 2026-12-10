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

bool CombatRules::lowFeature(Feature f) const {
    const auto v = static_cast<std::size_t>(f);
    if (v >= kFeatureCount) return v < kGridFeatureCount && destructionLow[v - kFeatureCount];
    return isLowFeature(f);
}

Scalar losOpacity(const GameplayGrid* grid, const CombatRules& rules, CellXY a, CellXY b,
                  std::span<const Scalar> smoke, bool elevated) {
    // Without a grid every cell is open ground with no feature (and no smoke): nothing to sum.
    if (!grid || a == b) return 0;
    // The walk visits the same cells from either end, but float sums depend on order: always walk from the
    // lexicographically smaller end so los(a, b) and los(b, a) are the same bits.
    if (b.x < a.x || (b.x == a.x && b.y < a.y)) std::swap(a, b);
    // Smoke density of a cell: 0 outside the map or without a layer.
    const auto smokeAt = [&](CellXY c) -> Scalar {
        if (smoke.empty() || !grid->inBounds(c.x, c.y)) return 0;
        return smoke[std::size_t(c.y) * grid->width() + std::size_t(c.x)];
    };
    // Terrain opacity per metre (and smoke density) is summed over the cells first and multiplied by l once
    // at the end, since l needs S, the visit count, which is only known when the walk is done.
    Scalar perMetre = 0, features = 0, smokeSum = 0;
    const std::uint32_t visits = walkRay(a, b, [&](CellXY c) {
        if (c == b) return true; // b is the last visit and never an intermediate cell
        perMetre += rules.terrainSight(terrainOfCell(grid, c)).opacityPerM;
        smokeSum += smokeAt(c);
        if (const Feature f = featureOfCell(grid, c);
            f != Feature::None && !(elevated && rules.lowFeature(f))) {
            const FeatureSight& fs = rules.featureSight(f);
            const bool peeked =
                fs.peek && (chebyshev(c, a) <= rules.peekCells || chebyshev(c, b) <= rules.peekCells);
            if (!peeked) features += fs.opacity;
        }
        return true;
    });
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
