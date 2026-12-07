#include <doctest/doctest.h>

#include "simcore/path.h"
#include "simcore/rng.h"

#include <cstdlib>
#include <limits>
#include <queue>
#include <tuple>

using namespace simcore;

namespace {

// Test rules only; real values come from data. Open = 16, Road = 8,
// Forest = 32 (wheeled can't enter), Water impassable.
TerrainRules testRules() {
    TerrainRules r;
    for (auto& row : r.multiplier)
        row = {1, 1, 1};
    r.multiplier[std::size_t(TerrainClass::Road)] = {Scalar(0.5), Scalar(0.5), Scalar(0.5)};
    r.multiplier[std::size_t(TerrainClass::Forest)] = {Scalar(2), 0, Scalar(2)};
    r.multiplier[std::size_t(TerrainClass::Water)] = {0, 0, 0};
    r.maxGradePct = {Scalar(100), Scalar(100), Scalar(100)};
    return r;
}

GameplayGrid makeGrid(std::uint32_t w, std::uint32_t h) {
    auto g = GameplayGrid::create(w, h);
    REQUIRE(g.has_value());
    g->rebuildCosts(testRules());
    return *g;
}

void wall(GameplayGrid& g, std::uint32_t x, std::uint32_t y0, std::uint32_t y1,
          TerrainClass t = TerrainClass::Water) {
    for (std::uint32_t y = y0; y <= y1; ++y)
        g.setTerrain(x, y, t);
}

// Every step is to an 8-neighbour, passable, with no corner cutting, and the
// step costs add up to the reported cost.
void checkValidPath(const GameplayGrid& g, const PathResult& r, const PathRequest& q) {
    REQUIRE(r.status == PathStatus::Found);
    REQUIRE(!r.cells.empty());
    CHECK(r.cells.front() == q.start);
    CHECK(r.cells.back() == q.goal);
    std::uint64_t cost = 0;
    bool ok = true;
    for (std::size_t i = 1; i < r.cells.size(); ++i) {
        const auto a = r.cells[i - 1], b = r.cells[i];
        const int dx = int(b.x) - int(a.x), dy = int(b.y) - int(a.y);
        ok = ok && std::abs(dx) <= 1 && std::abs(dy) <= 1 && (dx != 0 || dy != 0);
        ok = ok && g.passable(b.x, b.y, q.mobility);
        const bool diag = dx != 0 && dy != 0;
        if (diag) ok = ok && g.passable(b.x, a.y, q.mobility) && g.passable(a.x, b.y, q.mobility);
        cost += std::uint64_t(g.costAt(b.x, b.y, q.mobility)) * (diag ? kDiagonalStep : kStraightStep);
    }
    CHECK(ok);
    CHECK(cost == r.cost);
}

// Independent reference: plain Dijkstra with the same step rules.
std::uint64_t dijkstra(const GameplayGrid& g, GridCell s, GridCell t, Mobility m) {
    const std::uint32_t w = g.width(), h = g.height();
    constexpr auto kInf = std::numeric_limits<std::uint64_t>::max();
    std::vector<std::uint64_t> dist(std::size_t(w) * h, kInf);
    using Item = std::tuple<std::uint64_t, std::uint32_t>;
    std::priority_queue<Item, std::vector<Item>, std::greater<>> pq;
    dist[s.y * w + s.x] = 0;
    pq.emplace(0, s.y * w + s.x);
    const int dxs[8] = {0, 1, 0, -1, 1, 1, -1, -1}, dys[8] = {-1, 0, 1, 0, -1, 1, 1, -1};
    while (!pq.empty()) {
        auto [d, id] = pq.top();
        pq.pop();
        if (d != dist[id]) continue;
        const std::uint32_t x = id % w, y = id / w;
        if (x == t.x && y == t.y) return d;
        for (int k = 0; k < 8; ++k) {
            const std::int64_t nx = std::int64_t(x) + dxs[k], ny = std::int64_t(y) + dys[k];
            if (!g.inBounds(nx, ny) || !g.passable(std::uint32_t(nx), std::uint32_t(ny), m)) continue;
            const bool diag = k >= 4;
            if (diag && (!g.passable(std::uint32_t(nx), y, m) || !g.passable(x, std::uint32_t(ny), m)))
                continue;
            const std::uint64_t nd = d + std::uint64_t(g.costAt(std::uint32_t(nx), std::uint32_t(ny), m)) *
                                             (diag ? kDiagonalStep : kStraightStep);
            const std::uint32_t nid = std::uint32_t(ny) * w + std::uint32_t(nx);
            if (nd < dist[nid]) {
                dist[nid] = nd;
                pq.emplace(nd, nid);
            }
        }
    }
    return kInf;
}

GameplayGrid randomGrid(std::uint64_t seed, std::uint32_t size) {
    auto g = GameplayGrid::create(size, size);
    REQUIRE(g.has_value());
    Rng rng(seed);
    for (std::uint32_t y = 0; y < size; ++y)
        for (std::uint32_t x = 0; x < size; ++x) {
            const std::uint32_t r = rng.below(100);
            g->setTerrain(x, y,
                          r < 20   ? TerrainClass::Water
                          : r < 35 ? TerrainClass::Forest
                          : r < 45 ? TerrainClass::Road
                                   : TerrainClass::Open);
        }
    g->rebuildCosts(testRules());
    return *g;
}

} // namespace

TEST_CASE("path: straight and diagonal moves on open ground cost 10 and 14 per Open cell") {
    const auto g = makeGrid(32, 32);
    Pathfinder pf(g);
    const PathRequest straight{{2, 5}, {12, 5}, Mobility::Foot, 0};
    const auto a = pf.find(straight);
    checkValidPath(g, a, straight);
    CHECK(a.cells.size() == 11);
    CHECK(a.cost == 10u * 16u * 10u);

    const PathRequest diag{{0, 0}, {7, 7}, Mobility::Foot, 0};
    const auto b = pf.find(diag);
    checkValidPath(g, b, diag);
    CHECK(b.cells.size() == 8);
    CHECK(b.cost == 7u * 16u * 14u);

    const PathRequest same{{4, 4}, {4, 4}, Mobility::Foot, 0};
    const auto c = pf.find(same);
    CHECK(c.status == PathStatus::Found);
    CHECK(c.cells.size() == 1);
    CHECK(c.cost == 0);
}

TEST_CASE("path: routes through the gap in a wall and never cuts a corner") {
    auto g = makeGrid(32, 32);
    wall(g, 10, 0, 20);  // gap at y = 21..31
    wall(g, 10, 22, 31); // leaves exactly y = 21 open
    g.rebuildCosts(testRules());
    Pathfinder pf(g);
    const PathRequest q{{2, 2}, {20, 2}, Mobility::Foot, 0};
    const auto r = pf.find(q);
    checkValidPath(g, r, q);
    bool usesGap = false;
    for (const auto& c : r.cells)
        usesGap = usesGap || (c.x == 10 && c.y == 21);
    CHECK(usesGap);
}

TEST_CASE("path: prefers a cheaper road even when it is longer") {
    auto g = makeGrid(32, 32);
    // Forest (cost 32) from x = 4..20 and y = 3 to the bottom edge, so the
    // straight line from (2, 8) to (22, 8) crosses 17 forest cells. A road
    // (cost 8) runs up x = 2, along y = 1 and down x = 22: about 50% longer.
    for (std::uint32_t y = 3; y < 32; ++y)
        for (std::uint32_t x = 4; x <= 20; ++x)
            g.setTerrain(x, y, TerrainClass::Forest);
    for (std::uint32_t y = 1; y <= 8; ++y) {
        g.setTerrain(2, y, TerrainClass::Road);
        g.setTerrain(22, y, TerrainClass::Road);
    }
    for (std::uint32_t x = 2; x <= 22; ++x)
        g.setTerrain(x, 1, TerrainClass::Road);
    g.rebuildCosts(testRules());
    Pathfinder pf(g);
    const PathRequest q{{2, 8}, {22, 8}, Mobility::Tracked, 0};
    const auto r = pf.find(q);
    checkValidPath(g, r, q);
    std::size_t road = 0, forest = 0;
    for (std::size_t i = 1; i < r.cells.size(); ++i) {
        const auto t = g.terrainAt(r.cells[i].x, r.cells[i].y);
        road += t == TerrainClass::Road;
        forest += t == TerrainClass::Forest;
    }
    CHECK(forest == 0);
    CHECK(road * 4 >= (r.cells.size() - 1) * 3);        // mostly on the road
    CHECK(r.cells.size() > 21);                         // longer than the straight line
    CHECK(r.cost < (16u + 17u * 32u + 2u * 16u) * 10u); // cheaper than the forest crossing
}

TEST_CASE("path: mobility matters (wheeled cannot enter forest)") {
    auto g = makeGrid(32, 32);
    for (std::uint32_t y = 0; y < 32; ++y)
        g.setTerrain(15, y, TerrainClass::Forest); // full-height forest line
    g.rebuildCosts(testRules());
    Pathfinder pf(g);
    CHECK(pf.find({{2, 2}, {28, 2}, Mobility::Foot, 0}).status == PathStatus::Found);
    CHECK(pf.find({{2, 2}, {28, 2}, Mobility::Wheeled, 0}).status == PathStatus::NoPath);
}

TEST_CASE("path: invalid endpoints, enclosed goals and the expansion cap") {
    auto g = makeGrid(32, 32);
    // Ring of water around (20, 20).
    for (std::uint32_t i = 18; i <= 22; ++i) {
        g.setTerrain(i, 18, TerrainClass::Water);
        g.setTerrain(i, 22, TerrainClass::Water);
        g.setTerrain(18, i, TerrainClass::Water);
        g.setTerrain(22, i, TerrainClass::Water);
    }
    g.setTerrain(5, 5, TerrainClass::Water);
    g.rebuildCosts(testRules());
    Pathfinder pf(g);
    CHECK(pf.find({{0, 0}, {40, 0}, Mobility::Foot, 0}).status == PathStatus::InvalidEndpoints);
    CHECK(pf.find({{0, 0}, {5, 5}, Mobility::Foot, 0}).status == PathStatus::InvalidEndpoints);
    const auto enclosed = pf.find({{0, 0}, {20, 20}, Mobility::Foot, 0});
    CHECK(enclosed.status == PathStatus::NoPath);
    CHECK(enclosed.expansions > 0);
    const auto capped = pf.find({{0, 0}, {20, 20}, Mobility::Foot, 50});
    CHECK(capped.status == PathStatus::ExpansionLimit);
    CHECK(capped.expansions == 50);
    // Starting on an impassable cell is allowed (walk off it).
    CHECK(pf.find({{5, 5}, {8, 8}, Mobility::Foot, 0}).status == PathStatus::Found);
}

TEST_CASE("path: A* cost equals an independent Dijkstra on random terrain") {
    bool allMatch = true;
    int found = 0;
    for (std::uint64_t seed = 1; seed <= 40; ++seed) {
        const auto g = randomGrid(seed, 64);
        Pathfinder pf(g);
        Rng rng(seed * 7919);
        for (int i = 0; i < 5; ++i) {
            const PathRequest q{{rng.below(64), rng.below(64)},
                                {rng.below(64), rng.below(64)},
                                static_cast<Mobility>(rng.below(3)),
                                0};
            const auto r = pf.find(q);
            const bool goalOk = g.passable(q.goal.x, q.goal.y, q.mobility);
            const auto ref =
                goalOk ? dijkstra(g, q.start, q.goal, q.mobility) : std::numeric_limits<std::uint64_t>::max();
            if (r.status == PathStatus::Found) {
                ++found;
                checkValidPath(g, r, q);
                allMatch = allMatch && r.cost == ref;
            } else {
                allMatch = allMatch && ref == std::numeric_limits<std::uint64_t>::max();
            }
        }
    }
    CHECK(allMatch);
    CHECK(found > 50); // the comparison actually exercised real paths
}

TEST_CASE("path: stepping one node at a time gives exactly the one-shot result") {
    const auto g = randomGrid(99, 64);
    Pathfinder oneShot(g), stepped(g);
    const PathRequest q{{1, 1}, {62, 60}, Mobility::Foot, 0};
    const auto a = oneShot.find(q);
    stepped.begin(q);
    std::uint32_t total = 0;
    while (!stepped.done())
        total += stepped.step(1);
    const auto b = stepped.take();
    CHECK(a.status == b.status);
    CHECK(a.cells == b.cells);
    CHECK(a.cost == b.cost);
    CHECK(a.expansions == b.expansions);
    CHECK(total == b.expansions);
}

TEST_CASE("path: a grid reassigned with new dimensions resizes the scratch") {
    auto g = makeGrid(32, 32);
    Pathfinder pf(g);
    CHECK(pf.find({{0, 0}, {31, 31}, Mobility::Foot, 0}).status == PathStatus::Found);
    g = makeGrid(96, 64); // bigger map behind the same reference
    pf.refreshCosts();
    const PathRequest far{{0, 0}, {95, 63}, Mobility::Foot, 0};
    const auto r = pf.find(far);
    checkValidPath(g, r, far);
    g = makeGrid(32, 32); // and smaller again, without refreshCosts()
    CHECK(pf.find({{0, 0}, {31, 31}, Mobility::Foot, 0}).status == PathStatus::Found);

    // A resize found by begin() also rescans costs: an all-road 64x64 map
    // (cost 8) must not keep the old heuristic floor (16, inadmissible).
    auto road = GameplayGrid::create(64, 64);
    REQUIRE(road.has_value());
    for (std::uint32_t y = 0; y < 64; ++y)
        for (std::uint32_t x = 0; x < 64; ++x)
            road->setTerrain(x, y, TerrainClass::Road);
    road->rebuildCosts(testRules());
    g = *road;
    const PathRequest q{{0, 0}, {63, 40}, Mobility::Foot, 0};
    const auto rr = pf.find(q);
    checkValidPath(g, rr, q);
    CHECK(rr.cost == dijkstra(g, q.start, q.goal, q.mobility));

    // Resizing under an active search aborts it instead of indexing stale scratch.
    pf.begin({{0, 0}, {63, 63}, Mobility::Foot, 0});
    pf.step(5);
    g = makeGrid(32, 32);
    pf.refreshCosts();
    CHECK(pf.done());
    CHECK(pf.take().status == PathStatus::InvalidEndpoints);
}

TEST_CASE("path queue: respects the per-tick budget and finishes in submission order") {
    const auto g = randomGrid(5, 64);
    Pathfinder direct(g);
    PathQueue queue(g);
    std::vector<PathRequest> reqs;
    Rng rng(42);
    for (int i = 0; i < 12; ++i)
        reqs.push_back({{rng.below(64), rng.below(64)}, {rng.below(64), rng.below(64)}, Mobility::Foot, 0});
    for (const auto& q : reqs)
        queue.submit(q);
    CHECK(queue.pending() == 12);

    std::vector<PathQueue::Completed> done;
    bool withinBudget = true;
    for (int tick = 0; tick < 10000 && queue.pending() > 0; ++tick) {
        withinBudget = withinBudget && queue.tick(37) <= 37;
        for (auto& c : queue.takeCompleted())
            done.push_back(std::move(c));
    }
    CHECK(withinBudget);
    REQUIRE(done.size() == reqs.size());
    bool sameAsDirect = true;
    for (std::size_t i = 0; i < done.size(); ++i) {
        sameAsDirect = sameAsDirect && done[i].ticket == i + 1;
        const auto ref = direct.find(reqs[i]);
        sameAsDirect =
            sameAsDirect && ref.status == done[i].result.status && ref.cells == done[i].result.cells;
    }
    CHECK(sameAsDirect);
    CHECK(queue.tick(100) == 0); // idle
}
