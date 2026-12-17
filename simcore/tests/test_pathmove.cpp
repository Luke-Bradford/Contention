// World moves follow A* paths on a loaded grid (#143).
#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <optional>
#include <vector>

#include "simcore/building.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/path.h"
#include "simcore/scenario.h"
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

TEST_CASE("pathmove: a formation's heading turns at most its row's turn rate per second (#411)") {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    g->rebuildCosts(openRules());
    // A move that turns the squad by more than the row's reslot_deg snaps the heading instead (#420). The
    // largest reslot_deg the data allows is 90 (the loader's cap), so the squad starts 85 degrees off the
    // route: it is then the capped turn that is timed, which is what a path's corners get.
    FormationTable table = testFormations();
    for (FormationRow& r : table.rows)
        r.reslotDeg = 90;
    const WorldConfig cfg{.seed = 5, .grid = &*g, .formations = &table};
    World w(cfg);
    Command spawnEast = spawnGeneric({121, 121}, 5);
    spawnEast.heading = {Scalar(0.99619), Scalar(-0.08716)}; // 85 degrees from due south
    w.submit(spawnEast);
    w.step();
    w.submit(move(0, {121, 21}, w.tick())); // due south
    const Scalar maxStep = table.row(Formation::Wedge).turnRateDegS * kRadiansPerDegree * kTickSeconds;
    Vec2 was = w.squads()[0].heading;
    int capped = 0; // ticks that turned by the full cap
    for (int t = 0; t < 20 * 10; ++t) {
        w.step();
        const Vec2 h = w.squads()[0].heading;
        const Scalar c = std::clamp(h.x * was.x + h.y * was.y, Scalar(-1), Scalar(1));
        CHECK(std::acos(c) <= maxStep + Scalar(1e-3));
        capped += std::acos(c) >= maxStep - Scalar(1e-3);
        was = h;
    }
    CHECK(was.y == doctest::Approx(-1)); // faces south in the end
    // 85 degrees at 90 deg/s = 4.5 degrees a tick: 18 full steps (the path request takes a tick or two
    // first), then the last few degrees as the heading settles on the route.
    CHECK(capped >= 17);
    CHECK(capped <= 19);
}

// #411 acceptance: a squad ordered along a diagonal that is not 45 degrees on an open grid. Each tick, the
// squad's mean direction is the sum of its members' steps; a follower whose step points against it
// (dot < 0) walks backwards. Before #411 the formation faced the next A* waypoint, so the staircase swung the
// wedge at every zig and the arms walked back and forth; now it faces a point lead_s seconds along
// the route and turns at most turn_rate_deg_s, and no follower walks back on more than one tick.
TEST_CASE("pathmove: on a diagonal move no follower walks against the squad for more than one tick") {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    g->rebuildCosts(openRules());
    for (const Vec2 dest : {Vec2{201, 121}, Vec2{121, 201}, Vec2{201, 81}}) {
        CAPTURE(dest.x);
        CAPTURE(dest.y);
        World w({.seed = 5, .grid = &*g, .formations = &testFormations()});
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
                // Against = a real step backwards (cos below -0.1, i.e. 5.7 degrees past square on): a
                // sideways step that is a hair past square (cos -0.002 seen with #105's smooth pace) is not.
                const Scalar along = d.x * mean.x + d.y * mean.y;
                against[i] += along < 0 && along * along > Scalar(0.01) * (d.x * d.x + d.y * d.y) *
                                                               (mean.x * mean.x + mean.y * mean.y);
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
    World w({.seed = 3, .grid = &g, .formations = &testFormations()});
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
    World w({.seed = 4, .grid = &g, .formations = &testFormations()});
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
    World w({.seed = 5, .grid = &g, .formations = &testFormations()});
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
        World w({.seed = 6, .grid = &g, .formations = &testFormations()});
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
        World w({.seed = 6, .grid = &*g, .formations = &testFormations(), .goalSnapCells = 3});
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
    World w({.seed = 7, .grid = &g, .formations = &testFormations()});
    w.submit(spawnGeneric(GameplayGrid::cellCentre(100, 20), 1));
    w.submit(move(0, GameplayGrid::cellCentre(80, 20 + 20))); // cell (80, 40): the ring's corner
    w.step();
    // Ring 1 around (80, 40): of its open cells, (81, 39) is the nearest to the leader at (100, 20) (#174;
    // lowest y then x gave (79, 39), round the corner from him).
    CHECK(w.squads()[0].destination == GameplayGrid::cellCentre(81, 39));
    runUntilHalted(w, g, 20 * 200);
    CHECK(length(w.soldierPosition(0) - GameplayGrid::cellCentre(81, 39)) <= 0.25);
}

namespace {

// A 128 x 128-cell open grid with building cells on x in [x0, x1], y in [y0, y1].
GameplayGrid blockGrid(std::uint32_t x0, std::uint32_t x1, std::uint32_t y0, std::uint32_t y1) {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    for (std::uint32_t y = y0; y <= y1; ++y)
        for (std::uint32_t x = x0; x <= x1; ++x)
            g->setFeature(x, y, Feature::Building);
    g->rebuildCosts(blockRules());
    return *g;
}

Vec2 centreOf(CellXY c) {
    return GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y));
}

} // namespace

// formations.md 10.1 rule 1 as fixed by 10.2 P1 (#174). The block is cells 50..59 both ways and the
// destination its cell (55, 55): the first ring with an enterable cell is ring 5, whose open cells are the
// row y = 60 (north of the block) and the column x = 60 (east of it).
TEST_CASE("pathmove: a destination on a building snaps to the cell of the first open ring nearest the "
          "leader (#174 P1)") {
    const GameplayGrid g = blockGrid(50, 59, 50, 59);
    struct Case {
        CellXY leader, snapped;
    };
    const Case cases[] = {
        {{55, 80}, {55, 60}}, // 20 cells north of the block: its north face, straight ahead of him
        {{80, 55}, {60, 55}}, // from the east: the east face
        {{80, 80}, {60, 60}}, // from the north-east: the ring's corner
        {{55, 30}, {60, 50}}, // from the south: the ring has no southern cell; the nearest of what it has
    };
    for (const Case& c : cases) {
        CAPTURE(c.leader.x);
        CAPTURE(c.leader.y);
        World w({.seed = 7, .grid = &g, .formations = &testFormations()});
        w.submit(spawnGeneric(centreOf(c.leader), 1));
        w.submit(move(0, GameplayGrid::cellCentre(55, 55)));
        w.step();
        CHECK(w.squads()[0].destination == centreOf(c.snapped));
    }
}

TEST_CASE("pathmove: two ring cells equally near the leader: the lowest y, then the lowest x (#174 P1)") {
    // Building cells (55, 54) and (55, 55); the destination is (55, 55). Ring 1's open cells nearest a
    // leader due south at (55, 40) are (54, 54) and (56, 54), both 1 + 14 * 14 away (lowest x wins); for one
    // due west at (40, 55) the single nearest is (54, 55), so a second block cell there, (54, 55), leaves
    // (54, 54) and (54, 56) tied (lowest y wins).
    {
        const GameplayGrid g = blockGrid(55, 55, 54, 55);
        World w({.seed = 7, .grid = &g, .formations = &testFormations()});
        w.submit(spawnGeneric(GameplayGrid::cellCentre(55, 40), 1));
        w.submit(move(0, GameplayGrid::cellCentre(55, 55)));
        w.step();
        CHECK(w.squads()[0].destination == GameplayGrid::cellCentre(54, 54));
    }
    {
        const GameplayGrid g = blockGrid(54, 55, 55, 55);
        World w({.seed = 7, .grid = &g, .formations = &testFormations()});
        w.submit(spawnGeneric(GameplayGrid::cellCentre(40, 55), 1));
        w.submit(move(0, GameplayGrid::cellCentre(55, 55)));
        w.step();
        CHECK(w.squads()[0].destination == GameplayGrid::cellCentre(54, 54));
    }
}

// 10.2 P2 (a), by construction. A wedge of five walks east along row 50, two rows south of a long building
// (rows 52..60), so its two left-hand slots (5 m and 10 m north of the leader) fall inside the building for
// the whole move and at the halt. Each of those men's goal is then the open cell nearest him in the first
// open ring around his slot: a cell of row 51, the building's south face. Without the snap he can walk
// straight to no slot and takes the leader's current waypoint as his breadcrumb, so both end on top of the
// leader.
TEST_CASE("pathmove: a follower whose slot is inside a building goes to the nearest open cell beside it, "
          "not to the leader's waypoint (#174 P2a)") {
    const GameplayGrid g = blockGrid(30, 100, 52, 60);
    World w({.seed = 9, .grid = &g, .formations = &testFormations()});
    w.submit(spawnGeneric(GameplayGrid::cellCentre(20, 50), 5));
    Command go = move(0, GameplayGrid::cellCentre(80, 50));
    go.formation = Formation::Wedge;
    w.submit(go);
    std::uint32_t t = 0;
    do {
        w.step();
        ++t;
        // Once the path is there, nobody's goal is a cell he cannot enter.
        if (!w.squadPath(0).empty())
            for (std::uint32_t i = 0; i < w.soldierCount(); ++i) {
                CAPTURE(i);
                CAPTURE(t);
                REQUIRE_FALSE(onBuilding(g, w.soldierGoal(i)));
            }
    } while (w.squads()[0].moving && t < 20 * 300);
    REQUIRE_FALSE(w.squads()[0].moving);
    int onFace = 0;
    for (std::uint32_t i = 0; i < w.soldierCount(); ++i) {
        onFace += cellOf(w.soldierPosition(i)).y == 51;
        for (std::uint32_t j = i + 1; j < w.soldierCount(); ++j) {
            CAPTURE(i);
            CAPTURE(j);
            CHECK(length(w.soldierPosition(i) - w.soldierPosition(j)) > Scalar(1.5)); // nobody stacked
        }
    }
    CHECK(onFace == 2); // the two left-hand men, on the building's south face
}

// 10.2 P2 (b), by construction. The follower stands west of a wall that spans the map (column 20); his
// slot and every waypoint but one lie east of it, so he can walk straight only to that one. The leader walks
// to path[6]: the breadcrumbs are path[2..6].
TEST_CASE("pathmove: breadcrumbs reach back four waypoints from the leader's current one, no further "
          "(#174 P2b)") {
    const GameplayGrid g = blockGrid(20, 20, 0, 127);
    World w({.seed = 3, .grid = &g, .formations = &testFormations()});
    w.submit(spawnGeneric(GameplayGrid::cellCentre(10, 10), 2));
    w.step();
    WorldTestAccess::place(w, 1, GameplayGrid::cellCentre(10, 10));
    const Vec2 slot = GameplayGrid::cellCentre(30, 10); // open, but behind the wall
    const Vec2 near = GameplayGrid::cellCentre(15, 12); // the one waypoint on his side
    const auto pathWith = [&](std::size_t clearAt) {
        std::vector<Vec2> path;
        for (std::uint32_t k = 0; k < 8; ++k)
            path.push_back(k == clearAt ? near : GameplayGrid::cellCentre(30, 20 + 2 * k));
        return path;
    };
    // In reach: the oldest (pathNext - 4) and the newest (pathNext itself).
    CHECK(WorldTestAccess::followerGoal(w, 0, 1, slot, pathWith(2), 6) == near);
    CHECK(WorldTestAccess::followerGoal(w, 0, 1, slot, pathWith(6), 6) == near);
    // Out of reach: one older than that, and one the leader has not reached yet. The slot goal stays.
    CHECK(WorldTestAccess::followerGoal(w, 0, 1, slot, pathWith(1), 6) == slot);
    CHECK(WorldTestAccess::followerGoal(w, 0, 1, slot, pathWith(7), 6) == slot);
    // The window moves with the leader, and stops at the start of a short path.
    CHECK(WorldTestAccess::followerGoal(w, 0, 1, slot, pathWith(1), 5) == near);
    CHECK(WorldTestAccess::followerGoal(w, 0, 1, slot, pathWith(0), 3) == near);
    // Several in reach: the latest wins.
    std::vector<Vec2> two = pathWith(3);
    two[5] = GameplayGrid::cellCentre(12, 30);
    CHECK(WorldTestAccess::followerGoal(w, 0, 1, slot, two, 6) == GameplayGrid::cellCentre(12, 30));
}

// 10.2 P2 (a), the rule alone. The building is cells 50..59 both ways.
TEST_CASE("pathmove: a slot goal inside a building snaps to the open cell of the first open ring nearest "
          "the follower; ties lowest y, then x (#174 P2a)") {
    const GameplayGrid g = blockGrid(50, 59, 50, 59);
    World w({.seed = 3, .grid = &g, .formations = &testFormations()});
    w.submit(spawnGeneric(GameplayGrid::cellCentre(40, 40), 2));
    w.step();
    const std::vector<Vec2> path{GameplayGrid::cellCentre(40, 40)};
    struct Case {
        CellXY follower, slot, goal;
    };
    const Case cases[] = {
        {{45, 59}, {50, 59}, {49, 59}}, // one cell inside the west face: the adjacent cell beside him
        {{45, 59}, {50, 55}, {49, 56}}, // ring 1's open cells are (49, 54..56): the one nearest him
        {{45, 55}, {50, 59}, {49, 58}}, // the same ring from the south-west: its lowest cell
        {{55, 70}, {50, 59}, {51, 60}}, // from the north: the north face, not the west one
        {{40, 55}, {50, 55}, {49, 55}}, // level with the slot: straight in front of it
        {{52, 40}, {52, 51}, {52, 49}}, // two cells inside the south face: ring 2
        {{45, 62}, {59, 59}, {58, 60}}, // corner slot, follower nearer the north face
        {{60, 60}, {55, 55}, {60, 60}}, // the block's centre: ring 5, which holds his own cell
        {{55, 75}, {55, 55}, {55, 60}}, // the centre, from the north
    };
    for (const Case& c : cases) {
        CAPTURE(c.follower.x);
        CAPTURE(c.follower.y);
        CAPTURE(c.slot.x);
        CAPTURE(c.slot.y);
        WorldTestAccess::place(w, 1, centreOf(c.follower));
        CHECK(WorldTestAccess::followerGoal(w, 0, 1, centreOf(c.slot), path, 0) == centreOf(c.goal));
    }
    // A tie on distance: building cells (55, 54) and (55, 55), slot (55, 55), follower due south at
    // (55, 40). (54, 54) and (56, 54) are equally near him: the lowest x.
    const GameplayGrid g2 = blockGrid(55, 55, 54, 55);
    World w2({.seed = 3, .grid = &g2, .formations = &testFormations()});
    w2.submit(spawnGeneric(GameplayGrid::cellCentre(40, 40), 2));
    w2.step();
    WorldTestAccess::place(w2, 1, GameplayGrid::cellCentre(55, 40));
    CHECK(WorldTestAccess::followerGoal(w2, 0, 1, GameplayGrid::cellCentre(55, 55), path, 0) ==
          GameplayGrid::cellCentre(54, 54));
    // A slot off the map snaps onto it; an open slot is left alone, to the metre.
    WorldTestAccess::place(w, 1, GameplayGrid::cellCentre(5, 5));
    CHECK(WorldTestAccess::followerGoal(w, 0, 1, Vec2{-3, 11}, path, 0) == GameplayGrid::cellCentre(0, 5));
    CHECK(WorldTestAccess::followerGoal(w, 0, 1, Vec2{20.25f, 30.75f}, path, 0) == Vec2{20.25f, 30.75f});
    // goalSnapCells (16) rings is the reach: a slot 16 cells off the map still finds its edge cell; one 17
    // cells off finds nothing, is no straight walk away, and the breadcrumb (path[0], in the open) is taken.
    CHECK(WorldTestAccess::followerGoal(w, 0, 1, Vec2{-31, 11}, path, 0) == GameplayGrid::cellCentre(0, 5));
    CHECK(WorldTestAccess::followerGoal(w, 0, 1, Vec2{-33, 11}, path, 0) == path[0]);
}

// 10.2 P2 (b), the case it was found on: map 01's demo forces, every squad ordered to the farm at
// (206, 385), seed 1. A follower beside the farm wall had its goal at the start of the leader's path, 278 m
// back. With breadcrumbs reaching back four waypoints, no follower's goal is ever far from his leader.
TEST_CASE("pathmove: on map 01's advance to the farm no follower's goal is ever more than 60 m, scaled with "
          "walk_mps, from his leader unless it is one of the four breadcrumb waypoints (#174 P2b)") {
    const MapLoadResult map = loadMapFile(
        std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/map.json", realData().terrain);
    REQUIRE(map.ok());
    const auto scenario = loadScenarioFile(
        std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/scenario_demo.json", realData());
    REQUIRE(scenario.ok());
    World w({.seed = 1, .data = &realData(), .grid = &map.map->grid, .buildings = &map.map->buildings});
    submitScenario(w, *scenario.scenario);
    submitScenarioAdvance(w, *scenario.scenario, {206, 385});
    // 60 m at 1.6 m/s; the look-ahead grows with the walk speed (#822). 278 m was the bug.
    const Scalar bound = Scalar(60) * realData().combat->walkMps / Scalar(1.6); // 82.5 m at 2.2 m/s
    // A follower who cannot walk straight to his slot heads for the latest of the leader's waypoints he can
    // see, reaching back kBreadcrumbReach = 4 of them from the one the leader walks to (world.cpp). Where he
    // stands behind a wall that waypoint can be farther than `bound` from the leader (96.0 m on this seed
    // after react to contact, #836, changed the squads' timing). The bug was a goal at the path's start,
    // more than four waypoints back, so a goal beyond `bound` must be one of those five.
    constexpr std::size_t kReach = 4;
    Scalar worst = 0;
    std::uint32_t checked = 0, breadcrumbs = 0;
    for (int t = 0; t < 4800; ++t) {
        w.step();
        for (std::uint32_t si = 0; si < w.squads().size(); ++si) {
            const Squad& s = w.squads()[si];
            if (w.squadPath(si).empty() || s.leader == kNoSoldier) continue;
            for (const auto m : s.members) {
                if (m == s.leader || !w.soldierAlive(m)) continue;
                const Scalar d = length(w.soldierGoal(m) - w.soldierPosition(s.leader));
                worst = std::max(worst, d);
                ++checked;
                if (d <= bound) continue;
                ++breadcrumbs;
                const std::size_t last = std::min<std::size_t>(s.pathNext, s.path.size() - 1);
                bool allowed = false;
                for (std::size_t k = last >= kReach ? last - kReach : 0; k <= last; ++k)
                    allowed = allowed || w.soldierGoal(m) == s.path[k];
                CHECK(allowed);
            }
        }
    }
    MESSAGE("largest follower-goal to leader distance (m): " << worst << ", beyond " << bound
                                                             << " m (breadcrumbs): " << breadcrumbs);
    CHECK(checked > 10000);
}

TEST_CASE("pathmove: a squad waiting for its path holds, then walks the same path as with a big budget") {
    const GameplayGrid& g = map01();
    World slow({.seed = 8, .grid = &g, .formations = &testFormations(), .pathExpansionsPerTick = 7});
    World fast({.seed = 8, .grid = &g, .formations = &testFormations()});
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
    World a({.seed = 10, .grid = &g, .formations = &testFormations(), .pathExpansionsPerTick = 500});
    World b({.seed = 10, .grid = &g, .formations = &testFormations(), .pathExpansionsPerTick = 500});
    const auto ha = run(a);
    CHECK(ha == run(b));
    const World r = World::fromReplay(
        a.replay(), a.tick(), {.grid = &g, .formations = &testFormations(), .pathExpansionsPerTick = 500});
    CHECK(r.stateHash() == a.stateHash());
}

TEST_CASE("pathmove: a gridless world keeps the straight-line move and has no paths") {
    World w({.seed = 11, .formations = &testFormations()});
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
    World w({.seed = 12, .grid = &g, .formations = &testFormations()});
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
    World w({.seed = 13, .grid = &g, .formations = &testFormations()});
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

TEST_CASE("pathmove: the Vale breach squad clears the house, takes the cut and reforms off the wall") {
    const auto root = std::filesystem::path(CONTENTION_DATA_DIR) / "maps/brodek_vale";
    const auto field = loadMapFile(root / "map.json", realData().terrain);
    const auto scenario = loadScenarioFile(root / "scenario_valley.json", realData());
    REQUIRE(field.ok());
    REQUIRE(scenario.ok());
    const auto& slice = *scenario.scenario;
    const auto& map = *field.map;
    // Fail loudly if either of the landmarks below moves in a map regeneration.
    const auto houseIt = std::find_if(map.buildings.begin(), map.buildings.end(),
                                      [](const MapBuilding& b) { return b.id == "west_4"; });
    REQUIRE(houseIt != map.buildings.end());
    const std::vector<MapPoint> outline{{480, 478}, {489, 478}, {489, 485}, {480, 485}};
    REQUIRE(houseIt->polygon == outline);
    REQUIRE(map.grid.featureAt(246, 248) == Feature::Hedge);
    REQUIRE(map.grid.featureAt(246, 254) == Feature::Wall);
    World w(WorldConfig{.seed = 14,
                        .data = &realData(),
                        .grid = &map.grid,
                        .victory = slice.victory ? &*slice.victory : nullptr,
                        .sides = &slice.sides,
                        .buildings = &map.buildings,
                        .props = &map.props,
                        .trees = &map.trees});
    submitScenario(w, slice);
    const auto type = realData().unitIndex("adc_combat_engineers");
    REQUIRE(type);
    for (Tick t = 0; t < 100; ++t)
        w.step();
    const auto squad = static_cast<std::uint32_t>(w.squads().size());
    w.submit(Command{.tick = 100, .type = CommandType::SpawnSquad, .target = {493, 483}, .unitType = *type});
    w.submit(Command{.tick = 167, .type = CommandType::Breach, .squad = squad, .target = {493, 497}});
    w.submit(Command{.tick = 873,
                     .type = CommandType::Move,
                     .squad = squad,
                     .target = {493, 517},
                     .pace = MovePace::Fast});
    w.step();
    REQUIRE(w.squads().size() == squad + 1);
    const auto members = w.squads()[squad].members;
    REQUIRE(members.size() == 8);
    std::vector<bool> crossed(members.size());
    unsigned house = 0, hedge = 0, near = 0;
    Scalar closestSq = 100;
    for (Tick t = 101; t < 1500; ++t) {
        w.step();
        for (std::size_t i = 0; i < members.size(); ++i) {
            const Vec2 p = w.soldierPosition(members[i]);
            if (t >= 873)
                for (std::size_t j = 0; j < i; ++j)
                    closestSq = std::min(closestSq, lengthSq(p - w.soldierPosition(members[j])));
            if (p.x > 480 && p.x < 490 && p.y > 478 && p.y < 486) ++near;
            // west_4 ends at odd metre coordinates inside passable cells.
            if (p.x > 480 && p.x < 489 && p.y > 478 && p.y < 485) ++house;
            const CellXY c = cellOf(p);
            if (t >= 873 && c.y == 248) {
                if (w.isBreachedCell(c))
                    crossed[i] = true;
                else
                    ++hedge;
            }
        }
    }
    CHECK(near > 0);
    CHECK(closestSq >= Scalar(0.6) * Scalar(0.6));
    CHECK(house == 0);
    CHECK(hedge == 0);
    CHECK(std::count(crossed.begin(), crossed.end(), true) == 8);
    CHECK_FALSE(w.squads()[squad].moving);
    for (auto m : members) {
        const auto c = cellOf(w.soldierPosition(m));
        CHECK(c.y > 254);
        for (const auto other : members)
            if (other < m) CHECK(lengthSq(w.soldierPosition(other) - w.soldierPosition(m)) > 1);
        CHECK(w.grid()->featureAt(c.x, c.y) != Feature::Wall);
    }
}

TEST_CASE("pathmove: a passable cell with an odd-metre facade has a safe destination") {
    const std::vector<MapBuilding> buildings{
        {.id = "odd", .kind = "house", .heightM = 6, .polygon = {{20, 20}, {29, 20}, {29, 29}, {20, 29}}}};
    auto grid = GameplayGrid::create(32, 32);
    REQUIRE(grid);
    for (auto c : polygonCells(buildings[0].polygon, 32))
        grid->setFeature(c.x, c.y, Feature::Building);
    grid->rebuildCosts(blockRules());
    World w(WorldConfig{.grid = &*grid, .buildings = &buildings, .formations = &testFormations()});
    w.submit(spawnGeneric({37, 25}, 3));
    w.step();
    REQUIRE(w.soldierCount() == 3);
    SUBCASE("the leader can arrive in that cell outside the face") {
        w.submit(move(0, {28.5f, 25}, w.tick()));
        w.stepN(300);
        CHECK_FALSE(w.squads()[0].moving);
        CHECK(w.soldierPosition(0).x > 29);
        CHECK(cellOf(w.soldierPosition(0)) == CellXY{14, 12});
    }
    SUBCASE("two followers converging on one patch do not both wait") {
        const Vec2 goal{29.6f, 25};
        WorldTestAccess::place(w, 1, {29.6f, 24.68f});
        WorldTestAccess::place(w, 2, {29.6f, 25.32f});
        WorldTestAccess::setGoal(w, 1, goal);
        WorldTestAccess::setGoal(w, 2, goal);
        w.stepN(10);
        CHECK(lengthSq(w.soldierPosition(1) - goal) < Scalar(0.25) * Scalar(0.25));
        CHECK(w.soldierPosition(2).y >= 25.32f);
    }

    SUBCASE("the lower index approaches from the other side") {
        WorldTestAccess::place(w, 1, {29.6f, 25.32f});
        WorldTestAccess::place(w, 2, {29.6f, 24.68f});
        for (auto m : {1u, 2u})
            WorldTestAccess::setGoal(w, m, {29.6f, 25});
        w.step();
        CHECK(w.soldierPosition(1).y < 25.32f);
        CHECK(w.soldierPosition(2).y == 24.68f);
    }
    SUBCASE("a stationary higher index or leader holds his place") {
        std::uint32_t blocker = 2;
        SUBCASE("higher index") {}
        SUBCASE("leader") {
            blocker = 0;
        }
        const Vec2 at{29.6f, 25};
        const Vec2 start{29.6f, 24.35f};
        WorldTestAccess::place(w, blocker, at);
        WorldTestAccess::place(w, 1, start);
        WorldTestAccess::setGoal(w, 1, at);
        w.stepN(5);
        CHECK(w.soldierPosition(1) == start);
        CHECK(w.soldierPosition(blocker) == at);
    }
    SUBCASE("separating followers can both leave") {
        WorldTestAccess::place(w, 1, {29.6f, 24.9f});
        WorldTestAccess::place(w, 2, {29.6f, 25.1f});
        WorldTestAccess::setGoal(w, 1, {29.6f, 24});
        WorldTestAccess::setGoal(w, 2, {29.6f, 26});
        w.step();
        CHECK(w.soldierPosition(1).y < 24.9f);
        CHECK(w.soldierPosition(2).y > 25.1f);
    }
    SUBCASE("the fringe includes facades even when their cells begin passable") {
        grid->rebuildCosts(openRules());
        const auto table = BuildingTable::build(buildings, *grid, nullptr);
        CHECK(table.nearFacade({14, 12}));
        CHECK_FALSE(table.nearFacade({19, 12}));
    }
}

TEST_CASE("pathmove: a wall folds a trailing wedge file onto clear frontage only") {
    auto grid = GameplayGrid::create(64, 64);
    REQUIRE(grid);
    for (unsigned k = 0; k < 64; ++k)
        grid->setFeature(k, 20, Feature::Wall);
    grid->rebuildCosts(realData().terrain);
    FormationRow form;
    form.sideSpacingM = 3;
    form.wideRanks = 2;
    const Vec2 end{29, 49}, slot{23, 41};
    CHECK(wallRank(*grid, slot, end, Formation::Wedge, form, 6) == Vec2{24.5f, 43});
    CHECK(wallRank(*grid, {35, 39}, end, Formation::Wedge, form, 7) == Vec2{30.5f, 43});
    CHECK(wallRank(*grid, slot, end, Formation::Wedge, form, 4) == slot);
    CHECK(wallRank(*grid, slot, end, Formation::Column, form, 6) == slot);
    grid->setFeature(12, 21, Feature::Building);
    CHECK(wallRank(*grid, slot, end, Formation::Wedge, form, 6) == slot);
}

TEST_CASE("pathmove: wall climb plants, lifts straight across and lands on both axes") {
    for (bool vertical : {false, true}) {
        for (int sign : {-1, 1}) {
            CAPTURE(vertical);
            CAPTURE(sign);
            auto grid = GameplayGrid::create(64, 64);
            REQUIRE(grid);
            for (unsigned k = 0; k < 64; ++k)
                grid->setFeature(vertical ? 20 : k, vertical ? k : 20, Feature::Wall);
            grid->rebuildCosts(realData().terrain);
            const auto point = [&](Scalar along, Scalar dist) {
                return vertical ? Vec2{41 + dist * sign, along} : Vec2{along, 41 + dist * sign};
            };
            const WorldConfig config{.data = &realData(), .grid = &*grid};
            World w(config);
            w.submit(spawnGeneric(point(25, -7), 1));
            auto order = move(0, point(29, 7));
            order.pace = MovePace::Fast;
            w.submit(order);
            unsigned plants = 0, lands = 0, crossings = 0;
            Vec2 entry{};
            std::optional<World> loaded;
            for (unsigned tick = 0; tick < 420; ++tick) {
                w.step();
                if (loaded) {
                    loaded->step();
                    CHECK(loaded->stateHash() == w.stateHash());
                }
                const auto& c = w.soldierClimb(0);
                if (!c.active()) continue;
                const auto p = w.soldierPosition(0);
                if (c.elapsed == 1) {
                    ++crossings;
                    entry = p;
                }
                REQUIRE(c.normal() == point(0, 1) - point(0, 0));
                CHECK((vertical ? p.y : p.x) == (vertical ? entry.y : entry.x));
                const auto dist = ((vertical ? p.x : p.y) - 41) * sign;
                if (c.phase() < Scalar(0.2)) {
                    CHECK(p == entry);
                    CHECK(dist < Scalar(-0.6));
                    ++plants;
                }
                if (c.phase() > Scalar(0.9)) {
                    CHECK(dist > Scalar(0.6));
                    ++lands;
                }
                if (c.elapsed == 2 || c.elapsed == c.duration / 2) {
                    const auto save = w.saveSnapshot();
                    loaded = World::loadSnapshot(save, config);
                    REQUIRE(loaded);
                    CHECK(loaded->stateHash() == w.stateHash());
                    CHECK(loaded->soldierClimb(0).elapsed == c.elapsed);
                }
            }
            CHECK(loaded.has_value());
            CHECK(crossings == 1);
            CHECK(plants >= 3);
            CHECK(lands >= 2);
            CHECK_FALSE(w.squads()[0].moving);
            const auto last = w.soldierPosition(0);
            CHECK(((vertical ? last.x : last.y) - 41) * sign > 6);
        }
    }
}

TEST_CASE("pathmove: a section follows its leader through a wall gate and stays across after a halt") {
    for (bool vertical : {false, true}) {
        for (int sign : {-1, 1}) {
            for (unsigned width : {1u, 3u}) {
                CAPTURE(vertical);
                CAPTURE(sign);
                CAPTURE(width);
                auto grid = GameplayGrid::create(64, 64);
                REQUIRE(grid);
                // The narrow gate is on the direct line. The wider one needs a short detour.
                const unsigned first = width == 1 ? 23 : 25;
                for (unsigned k = 0; k < 64; ++k)
                    if (k < first || k >= first + width)
                        grid->setFeature(vertical ? 26 : k, vertical ? k : 26, Feature::Wall);
                grid->rebuildCosts(realData().terrain);
                World w(WorldConfig{.data = &realData(), .grid = &*grid});
                const auto point = [&](Scalar dist) {
                    return vertical ? Vec2{53 + sign * dist, 47} : Vec2{47, 53 + sign * dist};
                };
                w.submit(spawnGeneric(point(-14), 8));
                auto order = move(0, point(18));
                order.pace = MovePace::Fast;
                w.submit(order);
                bool passed[8]{};
                for (unsigned k = 0; k < 500; ++k) {
                    w.step();
                    for (unsigned i = 0; i < 8; ++i) {
                        REQUIRE_FALSE(w.soldierClimb(i).active());
                        const auto p = w.soldierPosition(i);
                        // A panel runs down the centre of the two-metre cell.
                        // Check the body at the face, including room for a pack.
                        if (std::abs((vertical ? p.x : p.y) - 53) > Scalar(0.4)) continue;
                        const auto across = vertical ? p.y : p.x;
                        CAPTURE(i);
                        CAPTURE(k);
                        REQUIRE(across >= first * kCellSizeM + Scalar(0.32));
                        REQUIRE(across <= (first + width) * kCellSizeM - Scalar(0.32));
                        passed[i] = true;
                    }
                }
                CHECK_FALSE(w.squads()[0].moving);
                for (unsigned i = 0; i < 8; ++i) {
                    CHECK(passed[i]);
                    const auto p = w.soldierPosition(i);
                    CHECK(((vertical ? p.x : p.y) - 53) * sign > 1);
                }
            }
        }
    }
}

TEST_CASE("pathmove: a soldier killed halfway over a wall stops there and loses the climb clock") {
    auto grid = GameplayGrid::create(64, 64);
    REQUIRE(grid);
    for (unsigned x = 0; x < 64; ++x)
        grid->setFeature(x, 20, Feature::Wall);
    grid->rebuildCosts(realData().terrain);
    World w(WorldConfig{.data = &realData(), .grid = &*grid});
    w.submit(spawnGeneric({25, 31}, 1));
    w.submit(move(0, {25, 51}));
    for (unsigned k = 0; k < 400; ++k) {
        w.step();
        const auto& climb = w.soldierClimb(0);
        if (!climb.active() || climb.elapsed < climb.duration / 2) continue;
        const auto at = w.soldierPosition(0);
        WorldTestAccess::kill(w, 0);
        w.step();
        CHECK_FALSE(w.soldierClimb(0).active());
        w.stepN(60);
        CHECK(w.soldierPosition(0) == at);
        return;
    }
    FAIL("soldier never reached the top of the wall");
}

TEST_CASE("pathmove: no wall climb at a clear cut, beside the line or after a stop") {
    auto grid = GameplayGrid::create(64, 64);
    REQUIRE(grid);
    for (unsigned x = 0; x < 64; ++x)
        grid->setFeature(x, 20, Feature::Wall);
    Vec2 from{25, 31}, to{25, 51};
    bool stop = false;
    SUBCASE("gap") {
        grid->setFeature(12, 20, Feature::None);
    }
    SUBCASE("beside") {
        from = {25, 39};
        to = {49, 39};
    }
    SUBCASE("stop on the wall centre") {
        to = {25, 41};
    }
    SUBCASE("cancel at the plant") {
        stop = true;
    }
    grid->rebuildCosts(realData().terrain);
    World w(WorldConfig{.data = &realData(), .grid = &*grid});
    w.submit(spawnGeneric(from, 1));
    w.submit(move(0, to));
    for (unsigned k = 0; k < 400; ++k) {
        w.step();
        if (!w.soldierClimb(0).active()) continue;
        REQUIRE(stop);
        const auto p = w.soldierPosition(0);
        w.submit(Command{.type = CommandType::Stop, .squad = 0});
        w.step();
        CHECK_FALSE(w.soldierClimb(0).active());
        CHECK(w.soldierPosition(0) == p);
        return;
    }
    CHECK_FALSE(stop);
    CHECK(lengthSq(w.soldierPosition(0) - to) < 1);
}
