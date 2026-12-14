#include "simcore/grid.h"

#include <algorithm>
#include <cmath>
#include <cstring>

#include "simcore/hash.h"

namespace simcore {
namespace {

constexpr char kMagic[4] = {'C', 'G', 'R', 'D'};
constexpr std::uint32_t kVersion = 1;
constexpr std::uint32_t kCellSizeMm = 2000;
constexpr std::size_t kHeaderBytes = 4 + 4 * 4;
// 65,536 cells = 131 km per side: far beyond ADR-0004's 32 km ceiling, and
// keeps width * height * 5 bytes well inside size_t on every target.
constexpr std::uint32_t kMaxCells = 65536;

bool validDimensions(std::uint32_t w, std::uint32_t h) {
    return w > 0 && h > 0 && w <= kMaxCells && h <= kMaxCells && w % kChunkCells == 0 && h % kChunkCells == 0;
}

void putU32(std::vector<std::uint8_t>& out, std::uint32_t v) {
    for (int i = 0; i < 4; ++i)
        out.push_back(static_cast<std::uint8_t>(v >> (8 * i)));
}

std::uint32_t getU32(const std::uint8_t* p) {
    return std::uint32_t(p[0]) | std::uint32_t(p[1]) << 8 | std::uint32_t(p[2]) << 16 |
           std::uint32_t(p[3]) << 24;
}

static_assert(sizeof(Scalar) == 4, "CGRD v1 stores heights as IEEE-754 binary32");

// Travel-time multiplier -> quantised cost. Anything passable is at least 1,
// so it never collides with kImpassable.
Cost quantise(Scalar multiplier) {
    if (!(multiplier > 0)) return kImpassable;
    const Scalar scaled = multiplier * kCostScale;
    if (scaled >= Scalar(255)) return 255;
    const auto q = static_cast<long>(std::lround(scaled));
    return static_cast<Cost>(q < 1 ? 1 : q);
}

} // namespace

std::optional<GameplayGrid> GameplayGrid::create(std::uint32_t width, std::uint32_t height) {
    if (!validDimensions(width, height)) return std::nullopt;
    GameplayGrid g;
    g.width_ = width;
    g.height_ = height;
    const std::size_t n = std::size_t(width) * height;
    g.height_m_.assign(n, Scalar(0));
    g.terrain_.assign(n, TerrainClass::Open);
    g.feature_.assign(n, Feature::None);
    for (auto& layer : g.cost_)
        layer.assign(n, kImpassable);
    for (auto& layer : g.base_)
        layer.assign(n, kImpassable);
    return g;
}

namespace {
// Grade check without division or trig:
//   rise / run * 100 > maxGradePct   <=>   rise * 100 > maxGradePct * run
std::array<Scalar, kMobilityCount> riseLimits(const TerrainRules& rules) {
    std::array<Scalar, kMobilityCount> riseLimit{};
    for (std::size_t m = 0; m < kMobilityCount; ++m)
        riseLimit[m] = rules.maxGradePct[m] * kCellSizeM;
    return riseLimit;
}
} // namespace

void GameplayGrid::rebuildCosts(const TerrainRules& rules) {
    const std::array<Scalar, kMobilityCount> riseLimit = riseLimits(rules);
    for (std::uint32_t y = 0; y < height_; ++y)
        for (std::uint32_t x = 0; x < width_; ++x)
            costCell(x, y, rules, riseLimit);
    for (std::uint32_t y = 0; y < height_; ++y)
        for (std::uint32_t x = 0; x < width_; ++x)
            tightenCell(x, y, rules);
}

void GameplayGrid::rebuildCostsAt(std::uint32_t x, std::uint32_t y, const TerrainRules& rules) {
    costCell(x, y, rules, riseLimits(rules));
    for (std::int64_t ny = std::int64_t(y) - 1; ny <= std::int64_t(y) + 1; ++ny)
        for (std::int64_t nx = std::int64_t(x) - 1; nx <= std::int64_t(x) + 1; ++nx)
            if (inBounds(nx, ny)) tightenCell(std::uint32_t(nx), std::uint32_t(ny), rules);
}

void GameplayGrid::tightenCell(std::uint32_t x, std::uint32_t y, const TerrainRules& rules) {
    const std::size_t i = index(x, y);
    for (std::size_t m = 0; m < kMobilityCount; ++m) {
        const Cost base = base_[m][i];
        const std::uint32_t mult = rules.tightCostMult[m];
        cost_[m][i] = base;
        if (base == kImpassable || mult <= 1) continue;
        bool tight = false;
        for (std::int64_t ny = std::int64_t(y) - 1; ny <= std::int64_t(y) + 1 && !tight; ++ny)
            for (std::int64_t nx = std::int64_t(x) - 1; nx <= std::int64_t(x) + 1 && !tight; ++nx)
                tight =
                    !inBounds(nx, ny) || base_[m][index(std::uint32_t(nx), std::uint32_t(ny))] == kImpassable;
        // Whole numbers, 64 bits wide: no product of a cost (<= 255) and a uint32 can wrap.
        if (tight)
            cost_[m][i] =
                static_cast<Cost>(std::min<std::uint64_t>(std::uint64_t(base) * mult, kMaxPassableCost));
    }
}

void GameplayGrid::costCell(std::uint32_t x, std::uint32_t y, const TerrainRules& rules,
                            const std::array<Scalar, kMobilityCount>& riseLimit) {
    const std::size_t i = index(x, y);
    const Scalar h = height_m_[i];
    // Steepest rise to a 4-neighbour, in metres * 100.
    Scalar steepest = 0;
    const auto consider = [&](std::uint32_t nx, std::uint32_t ny) {
        const Scalar rise = std::fabs(height_m_[index(nx, ny)] - h) * Scalar(100);
        if (rise > steepest) steepest = rise;
    };
    if (x > 0) consider(x - 1, y);
    if (x + 1 < width_) consider(x + 1, y);
    if (y > 0) consider(x, y - 1);
    if (y + 1 < height_) consider(x, y + 1);

    const auto cls = static_cast<std::size_t>(terrain_[i]);
    const Feature feature = feature_[i];
    // #613: the forest row and the crater overlay of the cell (0 = none, also without the layers).
    const std::uint8_t forest = forestState_.empty() ? 0 : forestState_[i];
    const std::uint8_t crater = forestState_.empty() ? 0 : craterState_[i];
    const bool spill = !spill_.empty() && spill_[i] != 0; // #851
    for (std::size_t m = 0; m < kMobilityCount; ++m) {
        Scalar terrainMult = rules.multiplier[cls][m];
        if (forest > 0 && forest < kCellStates && rules.cellForestRow[forest])
            terrainMult = rules.cellForestMult[forest][m];
        const Scalar featureMult = feature == Feature::None
                                       ? Scalar(1)
                                       : rules.featureMultiplier[static_cast<std::size_t>(feature)][m];
        Scalar mult = 0; // impassable unless both factors allow it
        if (terrainMult > 0 && featureMult > 0) {
            Scalar product = terrainMult * featureMult;
            if (crater > 0 && crater < kCellStates) product *= rules.cellCraterMult[crater][m];
            if (spill) product *= rules.spillMult[m];
            mult = std::min(product, kMaxCostMultiplier);
        }
        base_[m][i] = steepest > riseLimit[m] ? kImpassable : quantise(mult);
    }
}

std::optional<std::array<std::uint32_t, 2>> GameplayGrid::cellAt(Vec2 p) const {
    // Written so NaN fails the checks too.
    if (!(p.x >= 0) || !(p.y >= 0)) return std::nullopt;
    const Scalar fx = std::floor(p.x / kCellSizeM), fy = std::floor(p.y / kCellSizeM);
    if (!(fx < Scalar(width_)) || !(fy < Scalar(height_))) return std::nullopt;
    return std::array<std::uint32_t, 2>{static_cast<std::uint32_t>(fx), static_cast<std::uint32_t>(fy)};
}

std::uint64_t GameplayGrid::contentHash() const {
    StateHasher h;
    h.add(width_);
    h.add(height_);
    // Chunk-major storage order is fixed by the dimensions, so hashing the raw
    // arrays is stable across platforms.
    for (Scalar v : height_m_)
        h.add(v);
    h.addBytes(terrain_.data(), terrain_.size());
    h.addBytes(feature_.data(), feature_.size());
    for (const auto& layer : cost_)
        h.addBytes(layer.data(), layer.size());
    return h.value();
}

std::vector<std::uint8_t> GameplayGrid::serialize() const {
    const std::size_t n = std::size_t(width_) * height_;
    std::vector<std::uint8_t> out;
    out.reserve(kHeaderBytes + n * 5);
    out.insert(out.end(), std::begin(kMagic), std::end(kMagic));
    putU32(out, kVersion);
    putU32(out, width_);
    putU32(out, height_);
    putU32(out, kCellSizeMm);
    for (std::uint32_t y = 0; y < height_; ++y) {
        for (std::uint32_t x = 0; x < width_; ++x) {
            std::uint32_t bits;
            const Scalar v = heightAt(x, y);
            std::memcpy(&bits, &v, sizeof bits);
            putU32(out, bits);
        }
    }
    for (std::uint32_t y = 0; y < height_; ++y)
        for (std::uint32_t x = 0; x < width_; ++x)
            out.push_back(static_cast<std::uint8_t>(terrainAt(x, y)));
    return out;
}

std::optional<GameplayGrid> GameplayGrid::deserialize(const std::vector<std::uint8_t>& bytes,
                                                      std::string& error) {
    if (bytes.size() < kHeaderBytes || std::memcmp(bytes.data(), kMagic, 4) != 0) {
        error = "not a CGRD grid file";
        return std::nullopt;
    }
    const std::uint8_t* p = bytes.data() + 4;
    const std::uint32_t version = getU32(p), w = getU32(p + 4), h = getU32(p + 8), cellMm = getU32(p + 12);
    if (version != kVersion) {
        error = "unsupported CGRD version " + std::to_string(version);
        return std::nullopt;
    }
    if (cellMm != kCellSizeMm) {
        error = "cell size " + std::to_string(cellMm) + " mm, expected " + std::to_string(kCellSizeMm);
        return std::nullopt;
    }
    if (!validDimensions(w, h)) {
        error = "invalid dimensions " + std::to_string(w) + "x" + std::to_string(h) +
                " (must be multiples of " + std::to_string(kChunkCells) + ", at most " +
                std::to_string(kMaxCells) + ")";
        return std::nullopt;
    }
    const std::size_t n = std::size_t(w) * h;
    if (bytes.size() != kHeaderBytes + n * 5) {
        error = "size mismatch: expected " + std::to_string(kHeaderBytes + n * 5) + " bytes, got " +
                std::to_string(bytes.size());
        return std::nullopt;
    }

    auto grid = create(w, h);
    const std::uint8_t* heights = bytes.data() + kHeaderBytes;
    const std::uint8_t* classes = heights + n * 4;
    for (std::uint32_t y = 0; y < h; ++y) {
        for (std::uint32_t x = 0; x < w; ++x) {
            const std::size_t row = std::size_t(y) * w + x;
            const std::uint32_t bits = getU32(heights + row * 4);
            Scalar v;
            std::memcpy(&v, &bits, sizeof v);
            if (!std::isfinite(v)) {
                error = "non-finite height at cell " + std::to_string(x) + "," + std::to_string(y);
                return std::nullopt;
            }
            if (classes[row] >= kTerrainClassCount) {
                error = "unknown terrain class " + std::to_string(classes[row]) + " at cell " +
                        std::to_string(x) + "," + std::to_string(y);
                return std::nullopt;
            }
            grid->setHeight(x, y, v);
            grid->setTerrain(x, y, static_cast<TerrainClass>(classes[row]));
        }
    }
    return grid;
}

} // namespace simcore
