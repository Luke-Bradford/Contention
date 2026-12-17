#include "simcore/building.h"

#include <algorithm>
#include <cmath>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/map.h"

namespace simcore {

namespace {
constexpr CellXY kFour[] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}; // E, W, N, S

// Squared distance from p to the segment a-b (a zero-length segment is the point a).
Scalar segmentDistSq(Vec2 p, Vec2 a, Vec2 b) {
    const Vec2 ab = b - a;
    const Scalar len2 = lengthSq(ab);
    Scalar t = 0;
    if (len2 > 0) {
        t = ((p.x - a.x) * ab.x + (p.y - a.y) * ab.y) / len2;
        t = std::clamp(t, Scalar(0), Scalar(1));
    }
    return lengthSq(p - (a + ab * t));
}

// destruction.md 8.1, 8.3: the faces (polygon edges in file order; a closing vertex equal to the first adds
// no zero-length face), then per facade cell its face, then the half of every face midpoint and facade cell.
void buildFaces(BuildingInfo& info, const std::vector<MapPoint>& polygon) {
    std::size_t n = polygon.size();
    if (n > 1 && polygon.front() == polygon.back()) --n;
    if (n < 2) return;
    for (std::size_t f = 0; f < n; ++f) {
        const MapPoint& a = polygon[f];
        const MapPoint& b = polygon[(f + 1) % n];
        info.faces.push_back({{Scalar(a.x), Scalar(a.y)}, {Scalar(b.x), Scalar(b.y)}});
    }
    std::int64_t x0 = polygon[0].x, x1 = x0, y0 = polygon[0].y, y1 = y0;
    for (std::size_t k = 1; k < n; ++k) {
        x0 = std::min(x0, polygon[k].x);
        x1 = std::max(x1, polygon[k].x);
        y0 = std::min(y0, polygon[k].y);
        y1 = std::max(y1, polygon[k].y);
    }
    const bool splitY = x1 - x0 >= y1 - y0; // width >= height: the split line is y = (ymin + ymax) / 2
    const Scalar mid = splitY ? Scalar(y0 + y1) / 2 : Scalar(x0 + x1) / 2;
    const auto halfOf = [&](Vec2 p) {
        const Scalar v = splitY ? p.y : p.x;
        return v < mid ? kHalfLow : (v > mid ? kHalfHigh : kHalfNeither);
    };
    for (const BuildingFace& face : info.faces)
        info.faceHalf.push_back(halfOf((face.a + face.b) * Scalar(0.5)));
    for (const CellXY c : info.facade) {
        const Vec2 centre{Scalar(2 * c.x + 1), Scalar(2 * c.y + 1)};
        info.facadeFace.push_back(nearestFace(info, centre));
        info.facadeHalf.push_back(halfOf(centre));
    }
    // Destruction v2 (destruction-v2.md 1, 11.1): outward normals and the bays of each face. The sign of the
    // polygon's area says which side is outside (counter-clockwise: the right of the edge).
    std::int64_t twiceArea = 0;
    for (std::size_t f = 0; f < n; ++f) {
        const MapPoint& a = polygon[f];
        const MapPoint& b = polygon[(f + 1) % n];
        twiceArea += std::int64_t(a.x) * b.y - std::int64_t(b.x) * a.y;
    }
    for (const BuildingFace& face : info.faces) {
        const Vec2 d = face.b - face.a;
        const Scalar len = length(d);
        const Vec2 dir = len > 0 ? d * (Scalar(1) / len) : Vec2{1, 0};
        info.faceNormal.push_back(twiceArea >= 0 ? Vec2{dir.y, -dir.x} : Vec2{-dir.y, dir.x});
    }
    info.faceBays.assign(info.faces.size(), {});
    for (std::uint32_t k = 0; k < info.facade.size(); ++k)
        if (info.facadeFace[k] != kNoFace) info.faceBays[info.facadeFace[k]].push_back(k);
    const auto tOf = [&](std::uint32_t face, std::uint32_t k) {
        const Vec2 centre{Scalar(2 * info.facade[k].x + 1), Scalar(2 * info.facade[k].y + 1)};
        const Vec2 p = centre - info.faces[face].a, e = info.faces[face].b - info.faces[face].a;
        return p.x * e.x + p.y * e.y;
    };
    info.facadeBay.assign(info.facade.size(), 0);
    for (std::uint32_t f = 0; f < info.faceBays.size(); ++f) {
        // The facade is sorted (y, then x), so a stable sort on t keeps y, then x on a tie.
        std::stable_sort(info.faceBays[f].begin(), info.faceBays[f].end(),
                         [&](std::uint32_t a, std::uint32_t z) { return tOf(f, a) < tOf(f, z); });
        for (std::uint32_t j = 0; j < info.faceBays[f].size(); ++j)
            info.facadeBay[info.faceBays[f][j]] = j;
    }
}
} // namespace

std::uint32_t nearestFace(const BuildingInfo& info, Vec2 p) {
    std::uint32_t best = kNoFace;
    Scalar bestSq = 0;
    for (std::uint32_t f = 0; f < info.faces.size(); ++f) {
        const Scalar d = segmentDistSq(p, info.faces[f].a, info.faces[f].b);
        if (best == kNoFace || d < bestSq) { // a tie keeps the lower index
            best = f;
            bestSq = d;
        }
    }
    return best;
}

std::uint32_t facadeRank(const BuildingInfo& info, CellXY c) {
    const auto it = std::lower_bound(info.facade.begin(), info.facade.end(), c,
                                     [](CellXY a, CellXY z) { return a.y != z.y ? a.y < z.y : a.x < z.x; });
    if (it == info.facade.end() || it->x != c.x || it->y != c.y) return kNoFace;
    return std::uint32_t(it - info.facade.begin());
}

std::uint32_t cellRank(const BuildingInfo& info, CellXY c) {
    const auto it = std::lower_bound(info.cells.begin(), info.cells.end(), c,
                                     [](CellXY a, CellXY z) { return a.y != z.y ? a.y < z.y : a.x < z.x; });
    if (it == info.cells.end() || it->x != c.x || it->y != c.y) return kNoFace;
    return std::uint32_t(it - info.cells.begin());
}

std::uint32_t faceOfFacadeCell(const BuildingInfo& info, CellXY c) {
    const auto it = std::lower_bound(info.facade.begin(), info.facade.end(), c,
                                     [](CellXY a, CellXY z) { return a.y != z.y ? a.y < z.y : a.x < z.x; });
    if (it == info.facade.end() || it->x != c.x || it->y != c.y || info.facadeFace.empty()) return kNoFace;
    return info.facadeFace[std::size_t(it - info.facade.begin())];
}

BuildingTable BuildingTable::build(const std::vector<MapBuilding>& buildings, const GameplayGrid& grid,
                                   const GarrisonRules* rules) {
    BuildingTable t;
    t.width_ = grid.width();
    t.height_ = grid.height();
    if (buildings.empty()) return t;
    t.index_.assign(std::size_t(t.width_) * t.height_, kNoBuilding);
    t.fringe_.assign(t.index_.size(), false);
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
        buildFaces(info, buildings[b].polygon);
        // Rebuilt with the building table. Mark every original facade regardless of its
        // initial foot cost. Blasts, ruins, trunks and snapshot restoration change the live
        // grid, never these base polygons. footRoom reads passability and floors live.
        for (const CellXY c : info.facade) {
            for (int y = c.y - 1; y <= c.y + 1; ++y)
                for (int x = c.x - 1; x <= c.x + 1; ++x)
                    if (grid.inBounds(x, y)) t.fringe_[std::size_t(y) * t.width_ + std::size_t(x)] = true;
        }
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
