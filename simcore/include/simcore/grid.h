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
    // A cold vehicle wreck (#1335, docs/design/wrecks.md): never placed by a map (maps.md: "Maps place
    // `hedge`, `wall` and `building`"); a World's own grid holds it on the cells of a dead or immobilised
    // vehicle's hull.
    Hulk = 4,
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
    // A cell of a burning vehicle wreck (#1335, docs/design/wrecks.md 5.1). Like Ruin, never in a map file:
    // only a World's own grid holds it, while a brewed-up vehicle's hulk burns. Its sight row is
    // combat_rules.json -> hulks.burning.row (CombatRules::features[BurningHulk]); its movement multipliers
    // are that row's mult_*, put into the loaded DataTables::terrain.featureMultiplier[BurningHulk] at load.
    BurningHulk = 11,
};
// Including None: the feature values below the destruction slots (the values a map file can hold, and Ruin
// and BurningHulk, which only a World's own grid holds).
inline constexpr std::size_t kFeatureCount = 12;
// Destruction (#612, docs/design/destruction.md 4): each damaged state of a prop (or line) that has its own
// sight and movement row gets one grid feature value, allocated from the loaded combat_rules.json ->
// destruction block in file order (DestructionState::slot). They live only in a World's own grid copy, never
// in a map file, and follow kFeatureCount, so the rule tables are sized kGridFeatureCount. Code that walks
// the values a map file can hold (the presentation's per-type arrays) keeps using kFeatureCount.
inline constexpr std::size_t kDestructionFeatureSlots = 16;
inline constexpr std::size_t kGridFeatureCount = kFeatureCount + kDestructionFeatureSlots;
constexpr Feature destructionFeature(std::size_t slot) {
    return static_cast<Feature>(kFeatureCount + slot);
}

// Destruction cell states (#613): the most states a class of combat_rules.json -> destruction can have (the
// loader's own limit of 16), so a cell's forest or crater state fits one byte and the cost tables one array.
inline constexpr std::size_t kCellStates = 16;

// Movement cost, quantised: travel time multiplier * kCostScale, so 16 means
// "normal speed", 32 "half speed". kImpassable blocks the cell.
using Cost = std::uint8_t;
inline constexpr Cost kImpassable = 0;
inline constexpr Scalar kCostScale = Scalar(16);

// Highest travel-time multiplier a cell can have (docs/design/maps.md 4): keeps every passable cost
// inside the quantised range (15.9 x 16 = 254.4 -> 254).
inline constexpr Scalar kMaxCostMultiplier = Scalar(15.9);
// The cost that multiplier quantises to: the highest a passable cell can have. The tight-cell rule
// (vehicles.md 9.3) caps its product here, so a tight cell never wraps round to kImpassable.
inline constexpr Cost kMaxPassableCost = 254;

// Balance inputs for building the cost layers, from data/terrain.csv, data/features.csv and
// data/mobility.csv (never hard-coded in production code).
struct TerrainRules {
    // Travel-time multiplier per [terrain class][mobility]; <= 0 = impassable.
    std::array<std::array<Scalar, kMobilityCount>, kTerrainClassCount> multiplier{};
    // Extra multiplier per [feature][mobility] for a cell holding that feature; <= 0 = impassable.
    // [Feature::None] is never read. Starts at 1 (no effect) so rules built by hand without features.csv
    // keep the costs they had before #90.
    std::array<std::array<Scalar, kMobilityCount>, kGridFeatureCount> featureMultiplier = [] {
        std::array<std::array<Scalar, kMobilityCount>, kGridFeatureCount> ones{};
        for (auto& row : ones)
            row.fill(Scalar(1));
        return ones;
    }();
    // Destruction cell rows (#613, docs/design/destruction.md 6, 7). A forest cell in state k > 0 with
    // cellForestRow[k] set reads cellForestMult[k] in place of its terrain row's multiplier; a cell with a
    // crater of state k > 0 multiplies its terrain x feature product by cellCraterMult[k]. Both tables start
    // at 1, so every other cell keeps the cost it had. Indexed by the state in combat_rules.json ->
    // destruction.classes.<forest|ground>.states (at most kCellStates).
    std::array<std::array<Scalar, kMobilityCount>, kCellStates> cellForestMult = [] {
        std::array<std::array<Scalar, kMobilityCount>, kCellStates> ones{};
        for (auto& row : ones)
            row.fill(Scalar(1));
        return ones;
    }();
    std::array<std::array<Scalar, kMobilityCount>, kCellStates> cellCraterMult = cellForestMult;
    // Rubble spill (#851, destruction-v2.md 9.2): a cell with the spill layer set multiplies its product by
    // this (after the crater's). Starts at 1.
    std::array<Scalar, kMobilityCount> spillMult = {Scalar(1), Scalar(1), Scalar(1)};
    std::array<bool, kCellStates> cellForestRow{};
    // Steepest grade (percent) each mobility class can climb.
    std::array<Scalar, kMobilityCount> maxGradePct{};
    // Clearance (vehicles.md 9.3 rule V1, #161): the path cost of a tight cell for [mobility] is its cost
    // times this, capped at kMaxPassableCost. A tight cell is passable for that mobility and has a cell
    // that is not (or the map edge) among its 8 neighbours. Whole numbers; 1 = no effect (foot, and rules
    // built by hand). From mobility.csv's tight_cost_mult.
    std::array<std::uint32_t, kMobilityCount> tightCostMult = {1, 1, 1};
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

    void setHeight(std::uint32_t x, std::uint32_t y, Scalar metres) {
        height_m_[index(x, y)] = metres;
        if (metres > heightBound_) heightBound_ = metres;
    }
    // At least the highest heightAt() of the grid (height-sight.md 5, #1323): every height ever set, and 0
    // (a fresh grid). Lowering a cell keeps the old bound, which is still an upper bound. Not hashed: it
    // follows from the heights, which are.
    Scalar heightBound() const { return heightBound_; }
    void setTerrain(std::uint32_t x, std::uint32_t y, TerrainClass t) { terrain_[index(x, y)] = t; }
    // Features start as None. Tests set them directly; the map loader (map.h) fills them from a map file.
    void setFeature(std::uint32_t x, std::uint32_t y, Feature f) { feature_[index(x, y)] = f; }

    // Destruction cell layers (#613, destruction.md 6, 7): the state of the forest row and of the crater
    // overlay a cell reads (0 = none), set by the World from its cell damage table (the table is hashed, so
    // these follow from it). Both layers are allocated by the first non-zero set; until then every read is 0
    // and every cost is as it was. rebuildCostsAt() applies them through TerrainRules::cellForestMult and
    // cellCraterMult; sight and cover read them through cellTerrainSight() (los.h).
    bool hasCellStates() const { return !forestState_.empty(); }
    std::uint8_t forestStateAt(std::uint32_t x, std::uint32_t y) const {
        return forestState_.empty() ? 0 : forestState_[index(x, y)];
    }
    std::uint8_t craterStateAt(std::uint32_t x, std::uint32_t y) const {
        return forestState_.empty() ? 0 : craterState_[index(x, y)];
    }
    void setForestState(std::uint32_t x, std::uint32_t y, std::uint8_t state) {
        if (forestState_.empty() && !allocCellStates(state)) return;
        forestState_[index(x, y)] = state;
    }
    void setCraterState(std::uint32_t x, std::uint32_t y, std::uint8_t state) {
        if (forestState_.empty() && !allocCellStates(state)) return;
        craterState_[index(x, y)] = state;
    }
    // The rubble-spill layer (#851, destruction-v2.md 9.2): 1 = the cell carries the spill overlay, set by
    // the World from the building states (derived, not hashed); allocated with the other layers.
    bool spillAt(std::uint32_t x, std::uint32_t y) const {
        return forestState_.empty() ? false : spill_[index(x, y)] != 0;
    }
    void setSpill(std::uint32_t x, std::uint32_t y, bool on) {
        if (forestState_.empty() && !allocCellStates(on ? 1 : 0)) return;
        spill_[index(x, y)] = on ? 1 : 0;
    }

    // Recompute every cost layer from terrain class, feature and slope (docs/design/maps.md 4). The
    // multiplier is terrain x feature (feature 1 if the cell has none), capped at kMaxCostMultiplier. A
    // cell is impassable for a mobility class if either factor is <= 0 or the grade to any 4-neighbour
    // exceeds that class's limit. Then the tight-cell rule (vehicles.md 9.3): for each mobility with
    // rules.tightCostMult > 1, a passable cell with an impassable cell or the map edge among its 8
    // neighbours costs min(cost x tightCostMult, kMaxPassableCost). Tightness reads the layer as it was
    // before this step, so the result does not depend on cell order, and no cell changes between passable
    // and impassable.
    void rebuildCosts(const TerrainRules& rules);
    // The same after cell (x, y) alone changed (its feature or terrain): that cell's costs are recomputed
    // for every mobility class, and the tight-cell rule is applied again to it and its 8 neighbours (whose
    // tightness may have changed with it). The neighbours' own terrain x feature x slope costs are kept as
    // they were built (a cell's slope reads heights only, which a feature change leaves alone), so `rules`
    // may differ from theirs in everything but tightCostMult (the World's ruin rules do).
    // Contract: one call for every cell that changed since the costs were last right. Several cells may
    // change first and the calls may come in any order: a cell's tightness is redone by the call for each of
    // its changed neighbours, and the last of those sees every changed cell's new cost. A changed cell that
    // gets no call keeps its old costs. The World's three callers (a ruined building's cells, a breach gap's
    // cells, and the same gaps on snapshot load) each set one cell's feature and call this for it at once.
    void rebuildCostsAt(std::uint32_t x, std::uint32_t y, const TerrainRules& rules);

    // Which world cell a point falls in (nullopt if outside the map).
    std::optional<std::array<std::uint32_t, 2>> cellAt(Vec2 worldMetres) const;
    // Centre of a cell in world metres.
    static Vec2 cellCentre(std::uint32_t x, std::uint32_t y) {
        return {(Scalar(x) + Scalar(0.5)) * kCellSizeM, (Scalar(y) + Scalar(0.5)) * kCellSizeM};
    }

    // Fingerprint of everything the sim reads (heights, classes, features, costs). The costs before the
    // tight-cell rule are kept only to redo that rule after a cell changes; they follow from the hashed
    // heights, classes and features and the rules (which are in DataTables::contentHash()), so they are
    // not hashed again.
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
    // Allocates all three layers for a first non-zero state; false (and no allocation) for a zero.
    bool allocCellStates(std::uint8_t state) {
        if (state == 0) return false;
        forestState_.assign(feature_.size(), std::uint8_t{0});
        craterState_.assign(feature_.size(), std::uint8_t{0});
        spill_.assign(feature_.size(), std::uint8_t{0});
        return true;
    }
    // One cell of rebuildCosts() before the tight-cell rule, into base_; riseLimit[m] = maxGradePct[m] x
    // kCellSizeM.
    void costCell(std::uint32_t x, std::uint32_t y, const TerrainRules& rules,
                  const std::array<Scalar, kMobilityCount>& riseLimit);
    // The tight-cell rule for one cell: cost_ from base_ and the passability of its 8 neighbours.
    void tightenCell(std::uint32_t x, std::uint32_t y, const TerrainRules& rules);

    std::uint32_t width_ = 0, height_ = 0;
    std::vector<Scalar> height_m_;
    Scalar heightBound_ = 0; // heightBound()
    std::vector<TerrainClass> terrain_;
    std::vector<Feature> feature_;
    std::vector<std::uint8_t> forestState_, craterState_,
        spill_; // #613, #851: all empty until a cell has a state
    std::array<std::vector<Cost>, kMobilityCount> cost_;
    std::array<std::vector<Cost>, kMobilityCount> base_; // costs before the tight-cell rule
};

} // namespace simcore
