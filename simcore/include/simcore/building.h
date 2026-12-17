#pragma once
// Buildings as the sim sees them (docs/design/buildings.md 1, 3, 12; #225 = S1).
//
// Computed once from the map's building list, the grid and combat_rules.json -> garrison, in integer maths
// (one float divide for floors), and never changed afterwards: buildings are indestructible in M1. It is
// static map data, so it is not part of World::stateHash() (buildings.md 12); the grid's contentHash already
// covers the feature layer it is drawn from, and the garrison numbers are in DataTables::contentHash().
//
// S1 only builds the table and its read API: no rule reads it yet (S2 adds the Garrison order).

#include <cstdint>
#include <optional>
#include <vector>

#include "simcore/los.h"
#include "simcore/types.h"

namespace simcore {

class GameplayGrid;
struct GarrisonRules;
struct MapBuilding;

inline constexpr std::uint32_t kNoBuilding = UINT32_MAX;

// destruction.md 8.1, 8.3. A face is a polygon edge (face f: vertex f to vertex f + 1, the last one back to
// the first); the halves are the two sides of the bounding box's long-side split.
struct BuildingFace {
    Vec2 a{}, b{};
};
// Which half of the split a face midpoint or a facade cell's centre is in (8.3): `Neither` on the line.
inline constexpr std::uint8_t kHalfNeither = 0, kHalfLow = 1, kHalfHigh = 2;

struct BuildingInfo {
    std::vector<CellXY> cells;  // rule P (maps.md 1), row order: y, then x
    std::int32_t floors = 1;    // clamp(floor(height_m / floor_height_m), 1, max_floors)
    std::int32_t capacity = 0;  // min(max_capacity, floor(|cells| x 4 x floors / m2_per_soldier))
    std::vector<CellXY> facade; // cells of b with a 4-neighbour not in b; y, then x
    std::vector<CellXY> doors;  // buildings.md 1; y, then x
    // Faces (destruction.md 8.1), static like the rest: the polygon's edges in file order, the face each
    // facade cell belongs to (parallel to `facade`: nearest face to the cell's centre, point to segment, a
    // tie to the lower index), and the half (kHalfLow / kHalfHigh / kHalfNeither) of each face midpoint and
    // each facade cell centre (8.3: the long side of the polygon's bounding box is split in two; width >=
    // height splits y). Empty for a building with no polygon.
    std::vector<BuildingFace> faces;
    std::vector<std::uint32_t> facadeFace;
    std::vector<std::uint8_t> faceHalf, facadeHalf;
    // Destruction v2 (#848, destruction-v2.md 1, 11.1), static like the faces. faceNormal: the outward unit
    // normal of each face (away from the polygon's interior). facadeBay: parallel to `facade`, the bay of the
    // cell on its face (index into faceBays[face]; 0 when the face is kNoFace). faceBays: per face, the
    // indices into `facade` of its facade cells ordered by t(c) = (centre(c) - v_f) . (v_f+1 - v_f), a tie y
    // then x. A face may have no bay.
    std::vector<Vec2> faceNormal;
    std::vector<std::uint32_t> facadeBay;
    std::vector<std::vector<std::uint32_t>> faceBays;
};

inline constexpr std::uint32_t kNoFace = UINT32_MAX;
// The face of `info` nearest p (point to segment distance; a tie to the lower index), or kNoFace when the
// building has no faces.
std::uint32_t nearestFace(const BuildingInfo& info, Vec2 p);
// The face of facade cell c of `info` (the cell must be one of info.facade), or kNoFace.
std::uint32_t faceOfFacadeCell(const BuildingInfo& info, CellXY c);
// The rank of facade cell c in `info.facade` (y, then x), or kNoFace when c is not a facade cell. The section
// index of (c, storey k) is facadeRank * info.floors + k (destruction-v2.md 11.1).
std::uint32_t facadeRank(const BuildingInfo& info, CellXY c);
// The rank of cell c in `info.cells` (y, then x), or kNoFace when it is not a cell of the building: the roof
// cell index.
std::uint32_t cellRank(const BuildingInfo& info, CellXY c);

class BuildingTable {
  public:
    BuildingTable() = default;

    // Buildings b = 0.. in `buildings` order (the map file's order among buildings). A cell already claimed
    // by an earlier building stays with it (the map loader refuses overlapping buildings, so this only
    // matters for hand-built input); cells outside the grid are dropped. Without garrison rules every
    // building has 1 floor and capacity 0 (cannot be garrisoned). Door cells read the grid's features and
    // foot costs, so call it after rebuildCosts().
    static BuildingTable build(const std::vector<MapBuilding>& buildings, const GameplayGrid& grid,
                               const GarrisonRules* rules);

    std::uint32_t count() const { return static_cast<std::uint32_t>(buildings_.size()); }
    const BuildingInfo& operator[](std::uint32_t b) const { return buildings_[b]; }
    // Building index of cell c, or nullopt (not a building cell, outside the grid, or no buildings).
    std::optional<std::uint32_t> at(CellXY c) const;
    // One bit per cell. Only this fringe needs a continuous foot-clearance test.
    bool nearFacade(CellXY c) const {
        return !fringe_.empty() && c.x >= 0 && c.y >= 0 && std::uint32_t(c.x) < width_ &&
               std::uint32_t(c.y) < height_ && fringe_[std::size_t(c.y) * width_ + std::uint32_t(c.x)];
    }

  private:
    std::uint32_t width_ = 0, height_ = 0;
    std::vector<BuildingInfo> buildings_;
    // Per cell, row-major (y * width + x): building index or kNoBuilding. Empty when there are no buildings.
    std::vector<std::uint32_t> index_;
    std::vector<bool> fringe_;
};

} // namespace simcore
