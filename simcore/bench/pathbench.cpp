// pathbench: A* throughput on a procedurally generated map (issue #8).
//
//   pathbench --size 1024 --queries 200 --seed 1 [--budget 20000]
//
// Builds a size x size cell grid (2 m cells) with forest blobs, lakes and a
// road grid, then runs random Foot/Tracked queries. Prints timing and a hash of
// every result: the hash must match across platforms (it is pure sim data);
// the timings are only for comparison on one machine. Wall-clock time is used
// here, in a tool, never inside simcore.

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "simcore/hash.h"
#include "simcore/path.h"
#include "simcore/rng.h"

using namespace simcore;

namespace {

// Benchmark-only rules; real balance comes from data.
TerrainRules benchRules() {
    TerrainRules r;
    for (auto& row : r.multiplier)
        row = {1, 1, 1};
    r.multiplier[std::size_t(TerrainClass::Road)] = {Scalar(0.8), Scalar(0.5), Scalar(0.7)};
    r.multiplier[std::size_t(TerrainClass::Forest)] = {Scalar(1.5), 0, Scalar(3)};
    r.multiplier[std::size_t(TerrainClass::Marsh)] = {Scalar(2.5), 0, Scalar(4)};
    r.multiplier[std::size_t(TerrainClass::Water)] = {0, 0, 0};
    r.maxGradePct = {Scalar(100), Scalar(25), Scalar(60)};
    return r;
}

void blob(GameplayGrid& g, Rng& rng, TerrainClass t, std::uint32_t maxRadius) {
    const std::int64_t cx = rng.below(g.width()), cy = rng.below(g.height());
    const std::int64_t r = 4 + rng.below(maxRadius);
    for (std::int64_t y = cy - r; y <= cy + r; ++y)
        for (std::int64_t x = cx - r; x <= cx + r; ++x)
            if (g.inBounds(x, y) && (x - cx) * (x - cx) + (y - cy) * (y - cy) <= r * r)
                g.setTerrain(std::uint32_t(x), std::uint32_t(y), t);
}

GameplayGrid buildMap(std::uint32_t size, std::uint64_t seed) {
    auto g = *GameplayGrid::create(size, size);
    Rng rng(seed);
    const std::uint32_t area = size / 64;
    for (std::uint32_t i = 0; i < area * area * 3; ++i)
        blob(g, rng, TerrainClass::Forest, 24);
    for (std::uint32_t i = 0; i < area * area / 2 + 1; ++i)
        blob(g, rng, TerrainClass::Water, 16);
    for (std::uint32_t i = 0; i < area * area / 2 + 1; ++i)
        blob(g, rng, TerrainClass::Marsh, 10);
    for (std::uint32_t k = 0; k < size; k += 128) // road grid every 256 m
        for (std::uint32_t i = 0; i < size; ++i) {
            g.setTerrain(i, k, TerrainClass::Road);
            g.setTerrain(k, i, TerrainClass::Road);
        }
    g.rebuildCosts(benchRules());
    return g;
}

std::uint32_t argU32(int argc, char** argv, const char* name, std::uint32_t fallback) {
    for (int i = 1; i + 1 < argc; ++i)
        if (std::strcmp(argv[i], name) == 0) return std::uint32_t(std::strtoul(argv[i + 1], nullptr, 10));
    return fallback;
}

} // namespace

int main(int argc, char** argv) {
    const std::uint32_t size = argU32(argc, argv, "--size", 1024);
    const std::uint32_t queries = argU32(argc, argv, "--queries", 200);
    const std::uint32_t seed = argU32(argc, argv, "--seed", 1);
    const std::uint32_t budget = argU32(argc, argv, "--budget", 20000);
    if (size == 0 || size % kChunkCells != 0 || size > 8192) {
        std::fprintf(stderr, "--size must be a multiple of %u, at most 8192\n", kChunkCells);
        return 2;
    }

    using Clock = std::chrono::steady_clock;
    const auto t0 = Clock::now();
    const GameplayGrid grid = buildMap(size, seed);
    const auto t1 = Clock::now();

    PathQueue queue(grid);
    Rng rng(seed ^ 0x5eed);
    for (std::uint32_t i = 0; i < queries; ++i) {
        PathRequest q;
        q.start = {rng.below(size), rng.below(size)};
        q.goal = {rng.below(size), rng.below(size)};
        q.mobility = rng.below(2) ? Mobility::Tracked : Mobility::Foot;
        q.maxExpansions = size * size / 4;
        queue.submit(q);
    }

    StateHasher hash;
    std::uint64_t expansions = 0, ticks = 0;
    std::uint32_t found = 0, noPath = 0, invalid = 0, limited = 0;
    double worstTickMs = 0;
    while (queue.pending() > 0) {
        const auto a = Clock::now();
        queue.tick(budget);
        const double ms = std::chrono::duration<double, std::milli>(Clock::now() - a).count();
        if (ms > worstTickMs) worstTickMs = ms;
        ++ticks;
        for (const auto& c : queue.takeCompleted()) {
            const auto& r = c.result;
            expansions += r.expansions;
            hash.add(c.ticket);
            hash.add(std::uint8_t(r.status));
            hash.add(r.cost);
            hash.add(std::uint32_t(r.cells.size()));
            for (const auto& cell : r.cells) {
                hash.add(cell.x);
                hash.add(cell.y);
            }
            switch (r.status) {
            case PathStatus::Found:
                ++found;
                break;
            case PathStatus::NoPath:
                ++noPath;
                break;
            case PathStatus::InvalidEndpoints:
                ++invalid;
                break;
            case PathStatus::ExpansionLimit:
                ++limited;
                break;
            case PathStatus::Pending:
                break;
            }
        }
    }
    const auto t2 = Clock::now();
    const double buildMs = std::chrono::duration<double, std::milli>(t1 - t0).count();
    const double runMs = std::chrono::duration<double, std::milli>(t2 - t1).count();

    std::printf("map %ux%u cells (%.1f km), seed %u, build %.0f ms\n", size, size, size * 2 / 1000.0, seed,
                buildMs);
    std::printf("queries %u: found %u, no path %u, invalid %u, capped %u\n", queries, found, noPath, invalid,
                limited);
    std::printf("expansions %llu (%.0f per query), %.0f per ms\n",
                static_cast<unsigned long long>(expansions), double(expansions) / queries,
                double(expansions) / (runMs > 0 ? runMs : 1));
    std::printf("total %.1f ms, %.2f ms per query; %llu ticks at budget %u, worst tick %.2f ms\n", runMs,
                runMs / queries, static_cast<unsigned long long>(ticks), budget, worstTickMs);
    std::printf("result hash %016llx\n", static_cast<unsigned long long>(hash.value()));
    return 0;
}
