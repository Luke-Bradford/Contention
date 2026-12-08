#pragma once
// Gameplay grid: the sim's view of the terrain (ADR-0004, ADR-0005).
//
// A regular grid of 2 m cells holding height, terrain class and a movement-cost
// layer per mobility class. Pathfinding, LOS and cover read this, never the
// rendered landscape. The terrain pipeline (tools/terrain, M2) emits it in the
// binary format below; tests build it in memory.
//
// Storage is chunk-major: the map is split into kChunkCells x kChunkCells
// chunks and each chunk's cells are contiguous. Neighbouring cells stay close
// in memory, and chunks are the natural clusters for hierarchical pathfinding.
// Callers only ever use cell coordinates; the layout is private.
//
// Determinism (ADR-0003): no trigonometry. Slope limits are percent grade
// (rise / run * 100), so checks are multiply-and-compare, identical on every
// platform. Costs are quantised to uint8 at build time.

#include <array>
#include <cstdint>
#include <optional>
#include <string>
#include <vector>

#include "simcore/types.h"

namespace simcore {

inline constexpr Scalar kCellSizeM = Scalar(2);
inline constexpr std::uint32_t kChunkCells = 32; // 64 m chunks

enum class Mobility : std::uint8_t { Foot = 0, Wheeled = 1, Tracked = 2 };
inline constexpr std::size_t kMobilityCount = 3;

// Ground cover per cell. Stored values; append only (the binary format and
// the terrain pipeline depend on these numbers).
enum class TerrainClass : std::uint8_t {
    Open = 0,  // grass, meadow
    Road = 1,  // paved
    Track = 2, // dirt road / farm track
    Field = 3, // ploughed or crops
    Forest = 4,
    Urban = 5, // built-up ground between buildings
    Marsh = 6,
    Water = 7,
};
inline constexpr std::size_t kTerrainClassCount = 8;

// A feature occupying a cell (docs/design/combat.md, "Map features"): at most one per cell. Stored values;
// append only. Line of sight, cover and concealment read them through data/combat_rules.json -> features;
// movement through data/features.csv (TerrainRules::featureMultiplier, docs/design/maps.md 4).
enum class Feature : std::uint8_t {
    None = 0,
    Hedge = 1,
    Wall = 2,
    Building = 3,
    Hulk = 4, // vehicle wreck (later)
    // Map props (#274, docs/design/props.md): sight and movement numbers from data/props.json.
    Vehicle = 5,
    Shed = 6,
    Pile = 7,
    Bales = 8,
    Fence = 9, // the only line prop
    // A cell of a ruined building (#295, docs/design/buildings.md 19.7). Never in a map file: only a World's
    // own grid copy holds it, set when one of its buildings reaches state 4. Its sight row is
    // combat_rules.json -> building_damage.ruin (CombatRules::features[Ruin]); its movement multipliers are
    // that row's mult_* (BuildingDamageRules::ruinMult), applied by the World when it rebuilds the cell.
    Ruin = 10,
};
inline constexpr std::size_t kFeatureCount = 11; // including None

// Movement cost, quantised: travel time multiplier * kCostScale, so 16 means
// "normal speed", 32 "half speed". kImpassable blocks the cell.
using Cost = std::uint8_t;
inline constexpr Cost kImpassable = 0;
inline constexpr Scalar kCostScale = Scalar(16);

// Highest travel-time multiplier a cell can have (docs/design/maps.md 4): keeps every passable cost
// inside the quantised range (15.9 x 16 = 254.4 -> 254).
inline constexpr Scalar kMaxCostMultiplier = Scalar(15.9);

// Balance inputs for building the cost layers, from data/terrain.csv, data/features.csv and
// data/mobility.csv (never hard-coded in production code).
struct TerrainRules {
    // Travel-time multiplier per [terrain class][mobility]; <= 0 = impassable.
    std::array<std::array<Scalar, kMobilityCount>, kTerrainClassCount> multiplier{};
    // Extra multiplier per [feature][mobility] for a cell holding that feature; <= 0 = impassable.
    // [Feature::None] is never read. Starts at 1 (no effect) so rules built by hand without features.csv
    // keep the costs they had before #90.
    std::array<std::array<Scalar, kMobilityCount>, kFeatureCount> featureMultiplier = [] {
        std::array<std::array<Scalar, kMobilityCount>, kFeatureCount> ones{};
        for (auto& row : ones)
            row.fill(Scalar(1));
        return ones;
    }();
    // Steepest grade (percent) each mobility class can climb.
    std::array<Scalar, kMobilityCount> maxGradePct{};
    // props.json max_cells (#274, props.md 1): the most cells one polygon prop may cover. The map loader
    // reads it; 0 (no props.json loaded) makes every polygon prop fail the map.
    std::uint32_t propMaxCells = 0;
};

class GameplayGrid {
  public:
    GameplayGrid() = default;
    // Dimensions in cells; both must be positive multiples of kChunkCells.
    // All cells start as Open, height 0, every cost impassable until
    // rebuildCosts() runs.
    static std::optional<GameplayGrid> create(std::uint32_t width, std::uint32_t height);

    std::uint32_t width() const { return width_; }
    std::uint32_t height() const { return height_; }
    std::uint32_t chunksX() const { return width_ / kChunkCells; }
    std::uint32_t chunksY() const { return height_ / kChunkCells; }
    bool inBounds(std::int64_t x, std::int64_t y) const {
        return x >= 0 && y >= 0 && x < std::int64_t(width_) && y < std::int64_t(height_);
    }

    // Cell (x, y) covers world metres [x*2, x*2+2) x [y*2, y*2+2).
    // Precondition for all accessors: inBounds(x, y).
    Scalar heightAt(std::uint32_t x, std::uint32_t y) const { return height_m_[index(x, y)]; }
    TerrainClass terrainAt(std::uint32_t x, std::uint32_t y) const { return terrain_[index(x, y)]; }
    Feature featureAt(std::uint32_t x, std::uint32_t y) const { return feature_[index(x, y)]; }
    Cost costAt(std::uint32_t x, std::uint32_t y, Mobility m) const {
        return cost_[static_cast<std::size_t>(m)][index(x, y)];
    }
    bool passable(std::uint32_t x, std::uint32_t y, Mobility m) const {
        return costAt(x, y, m) != kImpassable;
    }

    void setHeight(std::uint32_t x, std::uint32_t y, Scalar metres) { height_m_[index(x, y)] = metres; }
    void setTerrain(std::uint32_t x, std::uint32_t y, TerrainClass t) { terrain_[index(x, y)] = t; }
    // Features start as None. Tests set them directly; the map loader (map.h) fills them from a map file.
    void setFeature(std::uint32_t x, std::uint32_t y, Feature f) { feature_[index(x, y)] = f; }

    // Recompute every cost layer from terrain class, feature and slope (docs/design/maps.md 4). The
    // multiplier is terrain x feature (feature 1 if the cell has none), capped at kMaxCostMultiplier. A
    // cell is impassable for a mobility class if either factor is <= 0 or the grade to any 4-neighbour
    // exceeds that class's limit.
    void rebuildCosts(const TerrainRules& rules);
    // The same for one cell (x, y) only, every mobility class: what rebuildCosts() would give that cell. Its
    // neighbours keep their costs (a cell's slope reads heights only, which a feature change leaves alone).
    void rebuildCostsAt(std::uint32_t x, std::uint32_t y, const TerrainRules& rules);

    // Which world cell a point falls in (nullopt if outside the map).
    std::optional<std::array<std::uint32_t, 2>> cellAt(Vec2 worldMetres) const;
    // Centre of a cell in world metres.
    static Vec2 cellCentre(std::uint32_t x, std::uint32_t y) {
        return {(Scalar(x) + Scalar(0.5)) * kCellSizeM, (Scalar(y) + Scalar(0.5)) * kCellSizeM};
    }

    // Fingerprint of everything the sim reads (heights, classes, features, costs).
    std::uint64_t contentHash() const;

    // --- Binary format ("CGRD", version 1), all little-endian ---------------
    //   char[4]  magic "CGRD"
    //   u32      version (1)
    //   u32      width, height        (cells; multiples of kChunkCells)
    //   u32      cell size in millimetres (must be 2000)
    //   f32[w*h] height in metres, row-major (y outer, x inner)
    //   u8[w*h]  TerrainClass, row-major
    // Cost layers are not stored: they are rebuilt from TerrainRules so a
    // balance change never needs the terrain pipeline to re-run. Features are
    // not stored in v1 either (all None after loading); vector maps bring them
    // through the map loader (map.h).
    std::vector<std::uint8_t> serialize() const;
    // Returns nullopt and sets `error` on any malformed input.
    static std::optional<GameplayGrid> deserialize(const std::vector<std::uint8_t>& bytes,
                                                   std::string& error);

  private:
    std::size_t index(std::uint32_t x, std::uint32_t y) const {
        const std::uint32_t cx = x / kChunkCells, cy = y / kChunkCells;
        const std::uint32_t lx = x % kChunkCells, ly = y % kChunkCells;
        const std::size_t chunk = std::size_t(cy) * chunksX() + cx;
        return chunk * (kChunkCells * kChunkCells) + std::size_t(ly) * kChunkCells + lx;
    }
    // One cell of rebuildCosts(); riseLimit[m] = maxGradePct[m] x kCellSizeM.
    void costCell(std::uint32_t x, std::uint32_t y, const TerrainRules& rules,
                  const std::array<Scalar, kMobilityCount>& riseLimit);

    std::uint32_t width_ = 0, height_ = 0;
    std::vector<Scalar> height_m_;
    std::vector<TerrainClass> terrain_;
    std::vector<Feature> feature_;
    std::array<std::vector<Cost>, kMobilityCount> cost_;
};

} // namespace simcore
