#include "simcore/building.h"

#include <algorithm>
#include <cmath>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/map.h"

namespace simcore {

namespace {
constexpr CellXY kFour[] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}; // E, W, N, S
} // namespace

BuildingTable BuildingTable::build(const std::vector<MapBuilding>& buildings, const GameplayGrid& grid,
                                   const GarrisonRules* rules) {
    BuildingTable t;
    t.width_ = grid.width();
    t.height_ = grid.height();
    if (buildings.empty()) return t;
    t.index_.assign(std::size_t(t.width_) * t.height_, kNoBuilding);
    const auto slot = [&](CellXY c) -> std::uint32_t& {
        return t.index_[std::size_t(c.y) * t.width_ + std::size_t(c.x)];
    };

    // Cells first, for every building: doors must know every building's cells (buildings.md 1).
    t.buildings_.resize(buildings.size());
    for (std::uint32_t b = 0; b < buildings.size(); ++b) {
        // polygonCells clips to a square edge; a non-square test grid keeps only its own cells. Rule P gives
        // them in row order (y, then x).
        std::vector<CellXY> cells = polygonCells(buildings[b].polygon, std::max(t.width_, t.height_));
        std::erase_if(cells, [&](CellXY c) { return !grid.inBounds(c.x, c.y) || slot(c) != kNoBuilding; });
        for (const CellXY c : cells)
            slot(c) = b;
        t.buildings_[b].cells = std::move(cells);
    }

    for (std::uint32_t b = 0; b < buildings.size(); ++b) {
        BuildingInfo& info = t.buildings_[b];
        // 1: floors = clamp(floor(height_m / floor_height_m), 1, max_floors); capacity in integers.
        // The clamp runs on the float, before the cast: a NaN, infinite or huge height from hand-built input
        // (the map loader caps height_m) must not reach an out-of-range float-to-int conversion.
        if (rules) {
            const Scalar q = std::floor(buildings[b].heightM / rules->floorHeightM);
            info.floors = !(q >= 1)                       ? 1 // also NaN
                          : q >= Scalar(rules->maxFloors) ? rules->maxFloors
                                                          : static_cast<std::int32_t>(q);
            const std::int64_t room = std::int64_t(info.cells.size()) * 4 * info.floors / rules->m2PerSoldier;
            info.capacity = static_cast<std::int32_t>(std::min<std::int64_t>(rules->maxCapacity, room));
        }
        // Facade: a 4-neighbour outside b (off the grid counts as outside). Doors: a 4-neighbour that is in
        // the grid, in no building, featureless and passable on foot. Cells are visited in row order, so the
        // facade is sorted already; doors are collected, then sorted (y, then x) and de-duplicated.
        for (const CellXY c : info.cells) {
            bool facade = false;
            for (const CellXY d : kFour) {
                const CellXY n{c.x + d.x, c.y + d.y};
                if (!grid.inBounds(n.x, n.y)) {
                    facade = true;
                    continue;
                }
                const std::uint32_t owner = slot(n);
                if (owner == b) continue;
                facade = true;
                const auto nx = std::uint32_t(n.x), ny = std::uint32_t(n.y);
                if (owner == kNoBuilding && grid.featureAt(nx, ny) == Feature::None &&
                    grid.passable(nx, ny, Mobility::Foot))
                    info.doors.push_back(n);
            }
            if (facade) info.facade.push_back(c);
        }
        std::sort(info.doors.begin(), info.doors.end(),
                  [](CellXY a, CellXY c) { return a.y != c.y ? a.y < c.y : a.x < c.x; });
        info.doors.erase(std::unique(info.doors.begin(), info.doors.end()), info.doors.end());
    }
    return t;
}

std::optional<std::uint32_t> BuildingTable::at(CellXY c) const {
    if (index_.empty() || c.x < 0 || c.y < 0 || std::uint32_t(c.x) >= width_ || std::uint32_t(c.y) >= height_)
        return std::nullopt;
    const std::uint32_t b = index_[std::size_t(c.y) * width_ + std::size_t(c.x)];
    return b == kNoBuilding ? std::nullopt : std::optional<std::uint32_t>(b);
}

} // namespace simcore
