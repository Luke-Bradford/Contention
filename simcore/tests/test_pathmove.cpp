// World moves follow A* paths on a loaded grid (#143).
#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <vector>

#include "simcore/data.h"
#include "simcore/map.h"
#include "simcore/path.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const DataTables& realData() {
    static const DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    return r.tables;
}

// Map 01 (docs/design/maps.md), rasterised with the real terrain rules. Loaded once.
const GameplayGrid& map01() {
    static const MapLoadResult r = loadMapFile(
        std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/map.json", realData().terrain);
    REQUIRE(r.ok());
    return r.map->grid;
}

// Open ground everywhere, buildings impassable for every mobility.
TerrainRules blockRules() {
    TerrainRules r = openRules();
    r.featureMultiplier[static_cast<std::size_t>(Feature::Building)].fill(Scalar(0));
    return r;
}

// A 128 x 128-cell open grid with a ring of building cells on x, y in [lo, hi]. `gapLo..gapHi` (rows) are
// left open in the ring's east side; an empty gap (gapLo > gapHi) closes the ring.
GameplayGrid ringGrid(std::uint32_t lo, std::uint32_t hi, std::uint32_t gapLo, std::uint32_t gapHi) {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    for (std::uint32_t i = lo; i <= hi; ++i) {
        g->setFeature(i, lo, Feature::Building);
        g->setFeature(i, hi, Feature::Building);
        g->setFeature(lo, i, Feature::Building);
        if (i < gapLo || i > gapHi) g->setFeature(hi, i, Feature::Building);
    }
    g->rebuildCosts(blockRules());
    return *g;
}

Command spawnGeneric(Vec2 at, std::uint32_t count, PlayerId p = 0) {
    Command c;
    c.player = p;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.count = count;
    return c;
}

Command spawnTyped(Vec2 at, std::uint32_t unitType, PlayerId p = 0) {
    Command c;
    c.player = p;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.unitType = unitType;
    return c;
}

Command move(std::uint32_t squad, Vec2 to, Tick tick = 0, PlayerId p = 0) {
    Command c;
    c.tick = tick;
    c.player = p;
    c.type = CommandType::Move;
    c.squad = squad;
    c.target = to;
    return c;
}

bool onBuilding(const GameplayGrid& g, Vec2 at) {
    const CellXY c = cellOf(at);
    return g.inBounds(c.x, c.y) && g.featureAt(std::uint32_t(c.x), std::uint32_t(c.y)) == Feature::Building;
}

// Steps until squad 0 stops moving (at most maxTicks); checks every tick that no living soldier stands on
// a building cell. Returns the ticks stepped.
std::uint32_t runUntilHalted(World& w, const GameplayGrid& g, std::uint32_t maxTicks) {
    std::uint32_t t = 0;
    do {
        w.step();
        ++t;
        for (std::uint32_t i = 0; i < w.soldierCount(); ++i)
            if (w.soldierAlive(i)) REQUIRE_FALSE(onBuilding(g, w.soldierPosition(i)));
    } while (w.squads()[0].moving && t < maxTicks);
    return t;
}

} // namespace

TEST_CASE("pathmove: waypoints keep the 2nd cell, turns, the 2nd-to-last cell and the destination") {
    const std::vector<GridCell> cells{{0, 0}, {1, 0}, {2, 0}, {3, 1}, {4, 2}, {4, 3}};
    const Vec2 dest{9.3, 7.1}; // inside cell (4, 3)
    const auto wp = pathWaypoints(cells, dest);
    REQUIRE(wp.size() == 4);
    CHECK(wp[0] == GameplayGrid::cellCentre(1, 0));
    CHECK(wp[1] == GameplayGrid::cellCentre(2, 0)); // straight -> diagonal
    CHECK(wp[2] == GameplayGrid::cellCentre(4, 2)); // diagonal -> straight, and 2nd-to-last
    CHECK(wp[3] == dest);
    CHECK(pathWaypoints({{5, 5}}, dest) == std::vector<Vec2>{dest});
    CHECK(pathWaypoints({{5, 5}, {6, 5}}, dest) == std::vector<Vec2>{dest});
}

TEST_CASE("pathmove: a formation's heading turns at most formationTurnRate per second (#411)") {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    g->rebuildCosts(openRules());
    // An order's big turn snaps the heading instead (#420): switched off here to time the capped turn
    // itself, which is what a path's corners get.
    WorldConfig cfg{.seed = 5, .grid = &*g};
    cfg.formationReslotCos = Scalar(-2);
    World w(cfg);
    w.submit(spawnGeneric({121, 121}, 5));
    w.step();                               // spawns face north
    w.submit(move(0, {121, 21}, w.tick())); // due south: an about-turn
    const Scalar maxStep = WorldConfig{}.formationTurnRate * kTickSeconds;
    Vec2 was = w.squads()[0].heading;
    int turning = 0;
    for (int t = 0; t < 20 * 10; ++t) {
        w.step();
        const Vec2 h = w.squads()[0].heading;
        const Scalar c = std::clamp(h.x * was.x + h.y * was.y, Scalar(-1), Scalar(1));
        CHECK(std::acos(c) <= maxStep + Scalar(1e-3));
        turning += h.x != was.x || h.y != was.y;
        was = h;
    }
    CHECK(was.y == doctest::Approx(-1)); // faces south in the end
    // 180 degrees at 90 deg/s: about 40 ticks of turning (the path request takes a tick or two first).
    CHECK(turning >= 38);
    CHECK(turning <= 42);
}

// #411 acceptance: a squad ordered along a diagonal that is not 45 degrees on an open grid. Each tick, the
// squad's mean direction is the sum of its members' steps; a follower whose step points against it
// (dot < 0) walks backwards. Before #411 the formation faced the next A* waypoint, so the staircase swung the
// wedge at every zig and the arms walked back and forth; now it faces a point formationLeadSeconds along
// the route and turns at most formationTurnRate, and no follower walks back on more than one tick.
TEST_CASE("pathmove: on a diagonal move no follower walks against the squad for more than one tick") {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    g->rebuildCosts(openRules());
    for (const Vec2 dest : {Vec2{201, 121}, Vec2{121, 201}, Vec2{201, 81}}) {
        CAPTURE(dest.x);
        CAPTURE(dest.y);
        World w({.seed = 5, .grid = &*g});
        w.submit(spawnGeneric({41, 41}, 9));
        w.step(); // spawn
        // Face the destination and settle into the wedge first (spawns face north), so the count covers
        // the walk itself.
        Command face = move(0, dest, w.tick());
        face.type = CommandType::Face;
        w.submit(face);
        w.step();
        for (int t = 0; w.squads()[0].moving && t < 20 * 120; ++t)
            w.step();
        REQUIRE_FALSE(w.squads()[0].moving);
        w.submit(move(0, dest, w.tick()));
        const std::size_t n = w.soldierCount();
        std::vector<Vec2> was(n);
        std::vector<std::uint32_t> against(n, 0);
        std::uint32_t ticks = 0;
        do {
            for (std::uint32_t i = 0; i < n; ++i)
                was[i] = w.soldierPosition(i);
            w.step();
            Vec2 mean{0, 0};
            for (std::uint32_t i = 0; i < n; ++i)
                mean = mean + (w.soldierPosition(i) - was[i]);
            for (std::uint32_t i = 0; i < n; ++i) {
                const Vec2 d = w.soldierPosition(i) - was[i];
                against[i] += d.x * mean.x + d.y * mean.y < 0;
            }
        } while (w.squads()[0].moving && ++ticks < 20 * 300);
        REQUIRE_FALSE(w.squads()[0].moving);
        for (std::uint32_t i = 0; i < n; ++i) {
            CAPTURE(i);
            CHECK(against[i] <= 1);
        }
    }
}

TEST_CASE("pathmove: on map 01 every waypoint segment walks only cells the mobility can enter") {
    const GameplayGrid& g = map01();
    Pathfinder finder(g);
    struct Trip {
        GridCell from, to;
        Mobility m;
    };
    const Trip trips[] = {
        {{160, 201}, {60, 201}, Mobility::Foot},     // across the walled farm, past the farmhouse
        {{150, 175}, {100, 196}, Mobility::Foot},    // from the east into the farmyard
        {{240, 240}, {256, 276}, Mobility::Foot},    // through the village between the houses
        {{252, 60}, {256, 256}, Mobility::Wheeled},  // north up the road through the hedge gap
        {{200, 100}, {300, 450}, Mobility::Tracked}, // across country
        {{60, 450}, {480, 60}, Mobility::Wheeled},   // around the woods
    };
    for (const auto& trip : trips) {
        CAPTURE(trip.from.x);
        CAPTURE(trip.from.y);
        const PathResult r = finder.find({.start = trip.from, .goal = trip.to, .mobility = trip.m});
        REQUIRE(r.status == PathStatus::Found);
        const Vec2 dest = GameplayGrid::cellCentre(trip.to.x, trip.to.y);
        const auto wp = pathWaypoints(r.cells, dest);
        REQUIRE(wp.size() <= r.cells.size());
        CellXY at{std::int32_t(trip.from.x), std::int32_t(trip.from.y)};
        for (const Vec2& p : wp) {
            const CellXY next = cellOf(p);
            CHECK(walkClear(g, at, next, trip.m));
            at = next;
        }
        CHECK(at == CellXY{std::int32_t(trip.to.x), std::int32_t(trip.to.y)});
    }
}

TEST_CASE("pathmove: a foot path along the village follows the road where it is cheaper") {
    const GameplayGrid& g = map01();
    Pathfinder finder(g);
    // From open ground west of the road in the south to open ground east of it in the north: road costs
    // 1.0, open 1.2, field 1.4, so the cheapest way rides the road through the village.
    const PathResult r = finder.find({.start = {242, 75}, .goal = {268, 475}, .mobility = Mobility::Foot});
    REQUIRE(r.status == PathStatus::Found);
    std::size_t road = 0;
    for (const auto& c : r.cells)
        road += g.terrainAt(c.x, c.y) == TerrainClass::Road;
    CHECK(road * 10 >= r.cells.size() * 9); // at least 90 % of its cells
}

TEST_CASE("pathmove: a squad crossing map 01 past the walled farm never enters a building") {
    const GameplayGrid& g = map01();
    World w({.seed = 3, .grid = &g});
    // East of the farm to the west of it along y 403: the straight line runs through the farmhouse.
    w.submit(spawnGeneric({320, 403}, 9));
    const Vec2 dest{120, 403};
    w.submit(move(0, dest));
    w.step();
    REQUIRE_FALSE(w.squadPathPending(0));
    REQUIRE(w.squadPath(0).size() >= 2);
    CHECK(w.squadPath(0).back() == dest);
    const std::uint32_t ticks = runUntilHalted(w, g, 20 * 400);
    CHECK(ticks < 20 * 400);
    CHECK_FALSE(w.squads()[0].moving);
    CHECK(length(w.soldierPosition(w.squads()[0].leader) - dest) <= 0.25);
    CHECK(w.squadPath(0).empty());
}

TEST_CASE("pathmove: a squad walks into the map 01 farmyard through its gap and every soldier ends inside") {
    const GameplayGrid& g = map01();
    World w({.seed = 4, .grid = &g});
    w.submit(spawnGeneric({300, 430}, 9));
    w.submit(move(0, {206, 390})); // between the barn and the farmhouse
    const std::uint32_t ticks = runUntilHalted(w, g, 20 * 400);
    CHECK(ticks < 20 * 400);
    for (std::uint32_t i = 0; i < w.soldierCount(); ++i) {
        const Vec2 p = w.soldierPosition(i);
        CAPTURE(i);
        CHECK(p.x > 166);
        CHECK(p.x < 246);
        CHECK(p.y > 350);
        CHECK(p.y < 420);
    }
}

TEST_CASE("pathmove: followers blocked by a wall take the leader's breadcrumbs through the gap") {
    // Building ring x, y 40..80 with a 5-cell gap in the east side (rows 58..62): impassable to all.
    const GameplayGrid g = ringGrid(40, 80, 58, 62);
    World w({.seed = 5, .grid = &g});
    w.submit(spawnGeneric(GameplayGrid::cellCentre(100, 60), 9));
    const Vec2 dest = GameplayGrid::cellCentre(55, 60);
    w.submit(move(0, dest));
    const std::uint32_t ticks = runUntilHalted(w, g, 20 * 300);
    CHECK(ticks < 20 * 300);
    for (std::uint32_t i = 0; i < w.soldierCount(); ++i) {
        const CellXY c = cellOf(w.soldierPosition(i));
        CAPTURE(i);
        CHECK(c.x > 40);
        CHECK(c.x < 80);
        CHECK(c.y > 40);
        CHECK(c.y < 80);
    }
}

TEST_CASE("pathmove: no way in halts the squad with MoveFailed") {
    SUBCASE("closed ring: NoPath") {
        const GameplayGrid g = ringGrid(40, 80, 1, 0);
        World w({.seed = 6, .grid = &g});
        w.submit(spawnGeneric(GameplayGrid::cellCentre(100, 60), 4));
        w.step();
        const Vec2 before = w.soldierPosition(0);
        w.submit(move(0, GameplayGrid::cellCentre(60, 60), 1));
        bool failed = false;
        for (int t = 0; t < 40 && !failed; ++t) {
            w.step();
            for (const auto& e : w.events())
                failed |= e.type == CombatEventType::MoveFailed && e.squad == 0;
        }
        REQUIRE(failed);
        CHECK_FALSE(w.squads()[0].moving);
        CHECK_FALSE(w.squadPathPending(0));
        CHECK(w.squadPath(0).empty());
        w.stepN(20);
        CHECK(w.soldierPosition(0) == before); // it never set off
    }
    SUBCASE("destination deep inside a block: nothing to snap to") {
        auto g = GameplayGrid::create(128, 128);
        REQUIRE(g);
        for (std::uint32_t y = 40; y <= 80; ++y)
            for (std::uint32_t x = 40; x <= 80; ++x)
                g->setFeature(x, y, Feature::Building);
        g->rebuildCosts(blockRules());
        World w({.seed = 6, .grid = &*g, .goalSnapCells = 3});
        w.submit(spawnGeneric(GameplayGrid::cellCentre(100, 60), 4));
        w.submit(move(0, GameplayGrid::cellCentre(60, 60)));
        w.step();
        bool failed = false;
        for (const auto& e : w.events())
            failed |= e.type == CombatEventType::MoveFailed && e.squad == 0;
        CHECK(failed);
        CHECK_FALSE(w.squads()[0].moving);
    }
}

TEST_CASE("pathmove: a destination on a building moves to the nearest enterable cell") {
    const GameplayGrid g = ringGrid(40, 80, 58, 62);
    World w({.seed = 7, .grid = &g});
    w.submit(spawnGeneric(GameplayGrid::cellCentre(100, 20), 1));
    w.submit(move(0, GameplayGrid::cellCentre(80, 20 + 20))); // cell (80, 40): the ring's corner
    w.step();
    // Ring 1 around (80, 40), lowest y then x: (79, 39) is open.
    CHECK(w.squads()[0].destination == GameplayGrid::cellCentre(79, 39));
    runUntilHalted(w, g, 20 * 200);
    CHECK(length(w.soldierPosition(0) - GameplayGrid::cellCentre(79, 39)) <= 0.25);
}

TEST_CASE("pathmove: a squad waiting for its path holds, then walks the same path as with a big budget") {
    const GameplayGrid& g = map01();
    World slow({.seed = 8, .grid = &g, .pathExpansionsPerTick = 7});
    World fast({.seed = 8, .grid = &g});
    for (World* w : {&slow, &fast}) {
        w->submit(spawnGeneric({320, 403}, 5));
        w->submit(move(0, {120, 403}, 1));
        w->step();
    }
    std::vector<Vec2> start;
    for (std::uint32_t i = 0; i < slow.soldierCount(); ++i)
        start.push_back(slow.soldierPosition(i));
    slow.step();
    fast.step();
    REQUIRE(slow.squadPathPending(0));
    REQUIRE_FALSE(fast.squadPathPending(0));
    const std::vector<Vec2> fastPath(fast.squadPath(0).begin(), fast.squadPath(0).end());
    std::uint32_t waited = 1;
    while (slow.squadPathPending(0) && waited < 20 * 60) {
        CHECK(slow.squads()[0].moving); // a pending move never ends
        for (std::uint32_t i = 0; i < slow.soldierCount(); ++i)
            REQUIRE(slow.soldierPosition(i) == start[i]);
        slow.step();
        ++waited;
    }
    REQUIRE_FALSE(slow.squadPathPending(0));
    CHECK(waited > 5);
    const std::vector<Vec2> slowPath(slow.squadPath(0).begin(), slow.squadPath(0).end());
    CHECK(slowPath == fastPath);
}

TEST_CASE("pathmove: vehicles follow their paths on map 01 and never leave cells they can enter") {
    const GameplayGrid& g = map01();
    struct Drive {
        const char* unit;
        Mobility m;
        Vec2 from, to;
    };
    const Drive drives[] = {
        {"adc_ltv", Mobility::Wheeled, {505, 150}, {512, 420}}, // up the road through the y 300 hedge gap
        {"adc_ltv",
         Mobility::Wheeled,
         {510, 560},
         {700, 725}}, // up the road, then east along the ridge track
        {"adc_mbt", Mobility::Tracked, {560, 420}, {470, 480}}, // into the village between the houses
        {"adc_mbt", Mobility::Tracked, {400, 200}, {620, 880}}, // across country, hedges and the ridge
    };
    for (const auto& d : drives) {
        CAPTURE(d.unit);
        CAPTURE(d.to.x);
        const auto unit = realData().unitIndex(d.unit);
        REQUIRE(unit);
        World w({.seed = 9, .data = &realData(), .grid = &g});
        w.submit(spawnTyped(d.from, *unit));
        w.submit(move(0, d.to));
        std::uint32_t t = 0;
        do {
            w.step();
            ++t;
            const Vec2 p = w.soldierPosition(0);
            const CellXY c = cellOf(p);
            CAPTURE(t);
            CAPTURE(p.x);
            CAPTURE(p.y);
            REQUIRE(g.inBounds(c.x, c.y));
            REQUIRE(g.passable(std::uint32_t(c.x), std::uint32_t(c.y), d.m));
        } while (w.squads()[0].moving && t < 20 * 400);
        CHECK_FALSE(w.squads()[0].moving);
        CHECK(length(w.soldierPosition(0) - d.to) <= 1);
    }
}

TEST_CASE("pathmove: same commands give the same hashes, and a replay matches") {
    const GameplayGrid& g = map01();
    const auto run = [&](World& w) {
        w.submit(spawnGeneric({320, 403}, 9, 0));
        w.submit(spawnGeneric({300, 430}, 5, 0));
        w.submit(spawnGeneric({520, 700}, 9, 1));
        w.submit(move(0, {120, 403}, 1));
        w.submit(move(1, {206, 390}, 1));
        w.submit(move(2, {470, 480}, 2, 1));
        w.submit(move(0, {250, 600}, 3)); // re-ordered while its first path may still be searched
        std::vector<std::uint64_t> hashes;
        for (int i = 0; i < 30; ++i) {
            w.stepN(100);
            hashes.push_back(w.stateHash());
        }
        return hashes;
    };
    World a({.seed = 10, .grid = &g, .pathExpansionsPerTick = 500});
    World b({.seed = 10, .grid = &g, .pathExpansionsPerTick = 500});
    const auto ha = run(a);
    CHECK(ha == run(b));
    const World r = World::fromReplay(a.replay(), a.tick(), {.grid = &g, .pathExpansionsPerTick = 500});
    CHECK(r.stateHash() == a.stateHash());
}

TEST_CASE("pathmove: a gridless world keeps the straight-line move and has no paths") {
    World w({.seed = 11});
    w.submit(spawnGeneric({0, 0}, 1));
    w.submit(move(0, {10, 0}));
    w.step();
    CHECK(w.squadPath(0).empty());
    CHECK_FALSE(w.squadPathPending(0));
    w.stepN(200);
    CHECK(length(w.soldierPosition(0) - Vec2{10, 0}) <= 0.25);
}

TEST_CASE("pathmove: when the leader dies mid-path the next member re-paths from where it stands") {
    const GameplayGrid& g = map01();
    World w({.seed = 12, .grid = &g});
    w.submit(spawnGeneric({320, 403}, 9));
    const Vec2 dest{120, 403};
    w.submit(move(0, dest));
    w.stepN(400);
    REQUIRE(w.squads()[0].moving);
    REQUIRE(w.squads()[0].leader == 0);
    WorldTestAccess::kill(w, 0);
    w.step();
    CHECK(w.squads()[0].leader == 1);
    CHECK(w.squadPathPending(0)); // re-ordered from the new leader
    runUntilHalted(w, g, 20 * 400);
    CHECK_FALSE(w.squads()[0].moving);
    CHECK(length(w.soldierPosition(1) - dest) <= 0.25);
}

TEST_CASE("pathmove: a follower far behind its slot keeps the move going until it gets there") {
    auto grid = GameplayGrid::create(128, 128);
    REQUIRE(grid);
    grid->rebuildCosts(openRules());
    const GameplayGrid& g = *grid;
    World w({.seed = 13, .grid = &g});
    w.submit(spawnGeneric(GameplayGrid::cellCentre(60, 60), 3));
    w.step();
    WorldTestAccess::place(w, 2, GameplayGrid::cellCentre(60, 30)); // 60 m south of the leader
    const Vec2 dest = GameplayGrid::cellCentre(60, 64);             // 8 m north
    w.submit(move(0, dest, w.tick()));
    std::uint32_t t = 0;
    bool leaderThere = false;
    do {
        w.step();
        ++t;
        leaderThere |= length(w.soldierPosition(0) - dest) <= 0.25;
    } while (w.squads()[0].moving && t < 20 * 200);
    CHECK(leaderThere);
    CHECK_FALSE(w.squads()[0].moving);
    // The leader was there after ~5 s; the follower needed ~40 s to close 60 m, and the move waited for it.
    CHECK(t > 20 * 25);
    CHECK(length(w.soldierPosition(2) - dest) < 15);
}
