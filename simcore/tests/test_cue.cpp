// The approach cue's sim queries (#1286, docs/design/crossing.md 7): World::previewRoute() against the path a
// real Move gets from the path queue, and World::knownEnemySees() against updateSpotting(). Routes run on map
// 01 (walls, hedges, buildings with facades) with the repository's data; sight runs on an open 256 x 256 grid
// with a hedge and a smoke cloud, test unit rows and the repository's combat_rules.json.
#include <doctest/doctest.h>

#include <cstdint>
#include <filesystem>
#include <fstream>
#include <limits>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const DataTables& realData() {
    static const DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    return r.tables;
}

const LoadedMap& map01() {
    static const MapLoadResult r = loadMapFile(
        std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/map.json", realData().terrain);
    REQUIRE(r.ok());
    return *r.map;
}

World map01World() {
    const LoadedMap& m = map01();
    return World({.seed = 7, .data = &realData(), .grid = &m.grid, .buildings = &m.buildings});
}

// The first unit row of the repository's data that drives with mobility `m`.
std::uint32_t unitWith(Mobility m) {
    const auto& units = realData().units;
    for (std::uint32_t i = 0; i < units.size(); ++i)
        if (units[i].mobility && *units[i].mobility == m) return i;
    FAIL("no unit row with that mobility");
    return 0;
}

// Spawns a squad for player 0 (generic soldiers when unitType is kNoUnitType) and steps once; its index.
std::uint32_t spawnSquad(World& w, Vec2 at, std::uint32_t unitType, std::uint32_t count = 4) {
    Command c;
    c.tick = w.tick();
    c.player = 0;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.unitType = unitType;
    c.count = count;
    w.submit(c);
    w.step();
    REQUIRE(!w.squads().empty());
    return static_cast<std::uint32_t>(w.squads().size() - 1);
}

// Orders the Move now and steps until the path queue has answered it; the squad's whole path (empty when the
// move failed).
std::vector<Vec2> realRoute(World& w, std::uint32_t si, Vec2 target) {
    Command c;
    c.tick = w.tick();
    c.player = 0;
    c.type = CommandType::Move;
    c.squad = si;
    c.target = target;
    w.submit(c);
    w.step();
    for (int t = 0; w.squadPathPending(si) && t < 20 * 60; ++t)
        w.step();
    REQUIRE_FALSE(w.squadPathPending(si));
    return w.squads()[si].path;
}

// previewRoute() now, with no state change, then the real Move's path: the two must be equal.
void checkPreview(World& w, std::uint32_t si, Vec2 target, bool expectRoute = true) {
    const std::uint64_t before = w.stateHash();
    const std::vector<Vec2> preview = w.previewRoute(si, target);
    CHECK(w.stateHash() == before); // no state change, no Rng draw
    CHECK(preview.empty() == !expectRoute);
    const std::vector<Vec2> real = realRoute(w, si, target);
    CHECK(preview == real);
}

Vec2 centre(std::uint32_t x, std::uint32_t y) {
    return GameplayGrid::cellCentre(x, y);
}

} // namespace

TEST_CASE("route preview: on map 01 the preview is the path a real Move gets, on foot and driving") {
    struct Trip {
        GridCell from, to;
        std::optional<Mobility> drives; // nullopt: generic soldiers on foot
    };
    // map 01's trips from the path tests (walled farm, farmyard, village, the road's hedge gap, across
    // country, round the woods): long enough that the queue spreads each search over several ticks.
    const Trip trips[] = {
        {{160, 201}, {60, 201}, std::nullopt},       {{150, 175}, {100, 196}, std::nullopt},
        {{240, 240}, {256, 276}, std::nullopt},      {{252, 60}, {256, 256}, Mobility::Wheeled},
        {{200, 100}, {300, 450}, Mobility::Tracked}, {{60, 450}, {480, 60}, Mobility::Wheeled},
    };
    for (const Trip& trip : trips) {
        CAPTURE(trip.from.x);
        CAPTURE(trip.from.y);
        World w = map01World();
        const std::uint32_t type = trip.drives ? unitWith(*trip.drives) : kNoUnitType;
        const std::uint32_t si = spawnSquad(w, centre(trip.from.x, trip.from.y), type);
        // Off the cell centre, so the destination the route ends on is the target itself.
        checkPreview(w, si, centre(trip.to.x, trip.to.y) + Vec2{Scalar(0.3), Scalar(-0.4)});
    }
}

TEST_CASE("route preview: a snapped goal, a clamped target, a dead leader, a second order") {
    const LoadedMap& m = map01();
    SUBCASE("a target inside a building snaps to the nearest enterable cell, then outside the facade") {
        World w = map01World();
        const std::uint32_t si = spawnSquad(w, centre(160, 201), kNoUnitType);
        REQUIRE(w.buildingCount() > 0);
        const CellXY inside = w.buildingInfo(0).cells.front();
        REQUIRE(m.grid.featureAt(std::uint32_t(inside.x), std::uint32_t(inside.y)) == Feature::Building);
        checkPreview(w, si, centre(std::uint32_t(inside.x), std::uint32_t(inside.y)));
        CHECK(w.squads()[si].destination != centre(std::uint32_t(inside.x), std::uint32_t(inside.y)));
    }
    SUBCASE("a target off the map is clamped into the edge cells") {
        World w = map01World();
        const std::uint32_t si = spawnSquad(w, centre(200, 100), unitWith(Mobility::Tracked));
        checkPreview(w, si, {Scalar(-50), Scalar(301)});
        CHECK(w.squads()[si].destination.x == kCellSizeM * Scalar(0.5));
    }
    SUBCASE("the leader dead: the next living member leads, from where he stands") {
        World w = map01World();
        const std::uint32_t si = spawnSquad(w, centre(150, 175), kNoUnitType);
        const std::uint32_t leader = w.squads()[si].leader;
        WorldTestAccess::kill(w, leader);
        // Far enough from the dead man's cell that the start cell matters.
        WorldTestAccess::place(w, w.squads()[si].members[1], centre(156, 170));
        checkPreview(w, si, centre(100, 196));
        CHECK(w.squads()[si].leader != leader);
    }
    SUBCASE("a squad already moving: the preview is the new order's route") {
        World w = map01World();
        const std::uint32_t si = spawnSquad(w, centre(240, 240), kNoUnitType);
        realRoute(w, si, centre(256, 276));
        w.stepN(40);
        REQUIRE(w.squads()[si].moving);
        checkPreview(w, si, centre(160, 201));
    }
}

TEST_CASE("route preview: waypoints beside a facade are pushed clear of it, as the real path's are") {
    // A building whose south face runs from (0, 20) to (60, 22) m, y = 20 + x / 30. On row 10 (centres at
    // y = 21 m) the cells west of x = 15 are inside it; the open cells 15..19 have their centres (2i + 1) /
    // 30 - 1 m below the face, 0.03 to 0.30 m, nearer than kFootRoom (0.32 m), so outsideFacade() moves a
    // waypoint there off the centre (it keeps a point in its own cell).
    const std::vector<MapBuilding> buildings = {
        {.id = "b", .kind = "house", .heightM = 6, .polygon = {{0, 20}, {60, 22}, {60, 64}, {0, 64}}}};
    auto g = GameplayGrid::create(32, 32);
    REQUIRE(g);
    for (const CellXY c : polygonCells(buildings[0].polygon, 32))
        g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    REQUIRE(g->featureAt(14, 10) == Feature::Building);
    for (std::uint32_t x = 15; x <= 19; ++x) {
        CAPTURE(x);
        REQUIRE(g->featureAt(x, 10) == Feature::None);
        REQUIRE(g->featureAt(x, 11) == Feature::Building);
    }
    TerrainRules rules = openRules();
    rules.featureMultiplier[static_cast<std::size_t>(Feature::Building)].fill(Scalar(0));
    g->rebuildCosts(rules);
    std::uint32_t pushed = 0;
    // Routes from the south-west that end on row 10 east of the cells beside the face walk along it.
    for (const GridCell from : {GridCell{8, 4}, GridCell{9, 4}})
        for (const GridCell to : {GridCell{17, 10}, GridCell{19, 10}, GridCell{24, 10}}) {
            CAPTURE(from.x);
            CAPTURE(from.y);
            CAPTURE(to.x);
            World w({.seed = 1, .data = &realData(), .grid = &*g, .buildings = &buildings});
            REQUIRE(w.buildingCount() == 1);
            const std::uint32_t si = spawnSquad(w, centre(from.x, from.y), kNoUnitType, 1);
            WorldTestAccess::place(w, w.squads()[si].members.front(), centre(from.x, from.y));
            const std::vector<Vec2> preview = w.previewRoute(si, centre(to.x, to.y));
            REQUIRE_FALSE(preview.empty());
            for (std::size_t k = 0; k + 1 < preview.size(); ++k) { // the waypoints before the destination
                const CellXY c = cellOf(preview[k]);
                pushed += preview[k] != centre(std::uint32_t(c.x), std::uint32_t(c.y));
            }
            CHECK(preview == realRoute(w, si, centre(to.x, to.y)));
        }
    CHECK(pushed > 0);
}

TEST_CASE("route preview: empty when the Move would not path") {
    SUBCASE("no grid") {
        World w({.seed = 1, .data = &realData()});
        const std::uint32_t si = spawnSquad(w, {10, 10}, kNoUnitType);
        CHECK(w.previewRoute(si, {50, 50}).empty());
        CHECK(w.previewRoute(si + 1, {50, 50}).empty()); // not a squad
    }
    SUBCASE("an immobilised vehicle, a target that is not finite, a squad with nobody left") {
        World w = map01World();
        const std::uint32_t tank = spawnSquad(w, centre(200, 100), unitWith(Mobility::Tracked));
        const std::uint32_t foot = spawnSquad(w, centre(160, 201), kNoUnitType);
        CHECK_FALSE(w.previewRoute(tank, centre(300, 200)).empty());
        WorldTestAccess::setVehicleDamage(w, w.squads()[tank].members[0], true, false, 0);
        CHECK(w.previewRoute(tank, centre(300, 200)).empty());
        CHECK(w.previewRoute(foot, {std::numeric_limits<Scalar>::quiet_NaN(), 10}).empty());
        for (const auto m : w.squads()[foot].members)
            WorldTestAccess::kill(w, m);
        CHECK(w.previewRoute(foot, centre(100, 196)).empty());
    }
    SUBCASE("a broken squad: toward its threat the Move is dropped, away it is a run on the same route") {
        World w = map01World();
        const std::uint32_t si = spawnSquad(w, centre(150, 175), kNoUnitType);
        WorldTestAccess::setBroken(w, si, true);
        WorldTestAccess::setRunFrom(w, si, centre(200, 175)); // the threat is east
        CHECK(w.previewRoute(si, centre(170, 175)).empty());  // toward it: orders.md 6.2 drops the order
        CHECK(realRoute(w, si, centre(170, 175)).empty());
        bool dropped = false;
        for (const auto& e : w.events())
            dropped |= e.type == CombatEventType::OrderDropped && e.squad == si;
        CHECK(dropped);
        checkPreview(w, si, centre(100, 196)); // away from it: a run, pathed as any Move
    }
    SUBCASE("inside a building or on a carrier: empty; still walking to a carrier: the Move as built") {
        World w = map01World();
        const std::uint32_t si = spawnSquad(w, centre(150, 175), kNoUnitType);
        WorldTestAccess::setGarrisonState(w, si, GarrisonState::Garrisoned);
        CHECK(w.previewRoute(si, centre(100, 196)).empty());
        WorldTestAccess::setGarrisonState(w, si, GarrisonState::None);
        for (const MountState m : {MountState::Boarding, MountState::Aboard, MountState::Dismounting}) {
            WorldTestAccess::setMountState(w, si, m);
            CHECK(w.previewRoute(si, centre(100, 196)).empty());
        }
        WorldTestAccess::setMountState(w, si, MountState::Approaching);
        checkPreview(w, si, centre(100, 196));
        CHECK(w.squads()[si].mountState == MountState::None); // the Move dropped the approach, then pathed
    }
    SUBCASE("a goal ring with no enterable cell, and a goal walled off: the real Move fails too") {
        auto g = GameplayGrid::create(128, 128);
        REQUIRE(g);
        // A building block 40 cells across at x, y in [40, 79] (snapGoal's rings reach goalSnapCells = 16
        // from (60, 60): all inside), and a closed ring of building cells round (10, 10).
        for (std::uint32_t y = 0; y < 128; ++y)
            for (std::uint32_t x = 0; x < 128; ++x) {
                const bool block = x >= 40 && x < 80 && y >= 40 && y < 80;
                const bool ring =
                    ((x == 6 || x == 14) && y >= 6 && y <= 14) || ((y == 6 || y == 14) && x >= 6 && x <= 14);
                if (block || ring) g->setFeature(x, y, Feature::Building);
            }
        TerrainRules rules = openRules();
        rules.featureMultiplier[static_cast<std::size_t>(Feature::Building)].fill(Scalar(0));
        g->rebuildCosts(rules);
        World w({.seed = 1, .data = &realData(), .grid = &*g});
        const std::uint32_t si = spawnSquad(w, centre(100, 100), kNoUnitType);
        checkPreview(w, si, centre(60, 60), false);
        checkPreview(w, si, centre(10, 10), false);
        checkPreview(w, si, centre(100, 20)); // and an open target still paths
    }
}

namespace {

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "rifle,Test Rifle,small_arms,400,60,0.5,0.5,1,0,0,1\n";

const char* kUnits = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                     "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
                     "man,a,Man,infantry,rifle,1,1000,6,5,0,0,0,0,,1,x,foot\n"            // 0: unarmed
                     "truck,a,Truck,truck,logistics,1,1000,60,40,0,0,0,0,,1,x,wheeled\n"; // 1

enum : std::uint32_t { Man, Truck };

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

const DataTables& tables() {
    static const DataTables t = [] {
        DataLoadResult r;
        parseTestFormations(r);
        parseWeaponsCsv(kWeapons, "w", r);
        parseUnitsCsv(kUnits, "u", r);
        parseTestMobility(r);
        parseCombatRulesJson(repoCombatRules(), "combat_rules.json", r);
        REQUIRE(r.ok());
        return r.tables;
    }();
    return t;
}

// Open 256 x 256 grid with a hedge on x = 60, y in [60, 80], built before the World that points at it, and a
// grenade cloud on (100, 100) from tick 0 (full and steady from age 80 to well past 600).
struct Field {
    GameplayGrid grid;
    std::optional<World> w;
    Field() : grid(*GameplayGrid::create(256, 256)) {
        for (std::uint32_t y = 60; y <= 80; ++y)
            grid.setFeature(60, y, Feature::Hedge);
        grid.rebuildCosts(openRules());
        w.emplace(WorldConfig{.seed = 1, .data = &tables(), .grid = &grid});
        WorldTestAccess::addCloud(*w, SmokeSource::Grenade, {100, 100}, 0);
    }
    Field(const Field&) = delete;
    Field& operator=(const Field&) = delete;

    // One soldier of `unitType` for player p, put exactly at the centre of cell `c`; its soldier index.
    std::uint32_t spawn(PlayerId p, CellXY c, std::uint32_t unitType) {
        const auto i = static_cast<std::uint32_t>(w->soldierCount());
        w->submit({.tick = w->tick(),
                   .player = p,
                   .type = CommandType::SpawnSquad,
                   .target = at(c),
                   .unitType = unitType});
        w->step();
        WorldTestAccess::place(*w, i, at(c));
        return i;
    }
    static Vec2 at(CellXY c) { return GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y)); }
    // Steps until the next step is a spotting pass (tick() % spotEveryTicks == 0).
    void toSpotTick() {
        while (w->tick() % 5 != 0)
            w->step();
    }
};

constexpr Tick kMemoryTicks = 60; // spotting.memory_s 3 s

} // namespace

TEST_CASE(
    "known enemy sees: the answer is updateSpotting's for the man moved there, hedge and smoke included") {
    for (const std::uint32_t type : {Man, Truck}) {
        CAPTURE(type);
        Field f;
        const std::uint32_t o = f.spawn(1, {10, 100}, Man); // the enemy observer, unarmed
        const CellXY home{250, 250};                        // far out of his sight
        const std::uint32_t t = f.spawn(0, home, type);
        WorldTestAccess::forceSpotted(*f.w, 0, o); // side 0 knows of him
        while (f.w->tick() < 200)
            f.w->step();
        std::vector<CellXY> samples = {{61, 70}, {61, 130}, {64, 70}, {96, 100}, {97, 100}};
        for (std::int32_t x = 20; x <= 150; x += 6)
            for (const std::int32_t y : {70, 100, 104, 130})
                samples.push_back({x, y});
        std::uint32_t seen = 0, hidden = 0;
        for (const CellXY c : samples) {
            CAPTURE(c.x);
            CAPTURE(c.y);
            f.toSpotTick();
            // Our man's own sighting of him can lower the forced mark to a 3 s memory: keep him known.
            WorldTestAccess::forceSpotted(*f.w, 0, o);
            WorldTestAccess::place(*f.w, t, Field::at(home));
            const bool asked = f.w->knownEnemySees(0, t, Field::at(c)); // he still stands at home
            WorldTestAccess::place(*f.w, t, Field::at(c));
            CHECK(f.w->knownEnemySees(0, t, Field::at(c)) == asked);
            const Tick spotTick = f.w->tick();
            f.w->step(); // the spotting pass, with him standing at c
            CHECK((f.w->spottedUntil(1, t) == spotTick + kMemoryTicks) == asked);
            (asked ? seen : hidden) += 1;
            if (type == Man) {
                // combat.md 2.1 by hand (R = 400 x 0.6 = 240 m stationary in the open): right behind the
                // hedge, concealment 0.6 leaves 96 m < 118 m; the mirror cell is open; further behind it the
                // hedge blocks the ray; T-SMK-3's two cells at the cloud's edge.
                if (c == CellXY{61, 70} || c == CellXY{64, 70} || c == CellXY{97, 100}) CHECK_FALSE(asked);
                if (c == CellXY{61, 130} || c == CellXY{96, 100}) CHECK(asked);
            }
        }
        CHECK(seen > 10);
        CHECK(hidden > 10);
        REQUIRE(f.w->tick() < 700); // the cloud was steady all along
    }
}

TEST_CASE("known enemy sees: never an enemy the side has not spotted") {
    // T-SPOT-2's asymmetry: he waits right behind the hedge (concealment 0.6: our man would need to be within
    // 96 m), our man stands in the open 102 m west (he sees him out to 240 m).
    Field f;
    const std::uint32_t o = f.spawn(1, {61, 70}, Man);
    const std::uint32_t t = f.spawn(0, {10, 70}, Man);
    const Vec2 here = Field::at({10, 70});
    f.w->stepN(20);
    REQUIRE(f.w->spottedBy(1, t));       // he sees our man
    REQUIRE_FALSE(f.w->spottedBy(0, o)); // we have never seen him
    CHECK_FALSE(f.w->knownEnemySees(0, t, here));
    WorldTestAccess::forceSpotted(*f.w, 0, o);
    CHECK(f.w->knownEnemySees(0, t, here));
    // Not one of side 0's men, a point off the map or not finite, a dead man: false.
    CHECK_FALSE(f.w->knownEnemySees(1, t, here));
    CHECK_FALSE(f.w->knownEnemySees(0, t, {Scalar(-1), here.y}));
    CHECK_FALSE(f.w->knownEnemySees(0, t, {std::numeric_limits<Scalar>::infinity(), here.y}));
    WorldTestAccess::kill(*f.w, t);
    CHECK_FALSE(f.w->knownEnemySees(0, t, here));
}

// #1306 (lead ruling): the cue's projected form judges the man at the posture of the previewed Move. Observer
// and target on row 160, clear of the hedge and the cloud. Home is 496 m east of the observer: past a still
// man's 240 m (400 x 1.0 x 0.6) and a parked truck's 480 m (400 x 2.0 x 0.6); a moving man is seen out to
// 400 m at the normal pace, 480 m fast, 240 m careful; a moving truck twice that.
TEST_CASE(
    "known enemy sees, projected: a still man's answer is updateSpotting's once he moves at that pace") {
    for (const std::uint32_t type : {Man, Truck})
        for (const MovePace pace : {MovePace::Normal, MovePace::Fast, MovePace::Careful}) {
            CAPTURE(type);
            CAPTURE(static_cast<int>(pace));
            Field f;
            World& w = *f.w;
            const std::uint32_t o = f.spawn(1, {2, 160}, Man); // the enemy observer, unarmed
            const CellXY home{250, 160};
            const std::uint32_t t = f.spawn(0, home, type);
            const auto si = static_cast<std::uint32_t>(w.squads().size() - 1);
            WorldTestAccess::forceSpotted(w, 0, o);
            // Parked at home: unseen as he stands, seen on the move only for a truck at normal or fast.
            REQUIRE_FALSE(WorldTestAccess::moved(w, t));
            CHECK_FALSE(w.knownEnemySees(0, t, Field::at(home)));
            CHECK(w.knownEnemySees(0, t, Field::at(home), pace) ==
                  (type == Truck && pace != MovePace::Careful));
            w.submit({.tick = w.tick(),
                      .player = 0,
                      .type = CommandType::Move,
                      .squad = si,
                      .target = Field::at({40, 160}),
                      .pace = pace});
            std::uint32_t seen = 0, hidden = 0, differs = 0;
            for (int k = 0; k < 20 * 600 && (k < 20 || w.squads()[si].moving); ++k) {
                // The next step is a spotting pass and he moved in the last one: he is moving at `pace`.
                if (w.tick() % 5 != 0 || !WorldTestAccess::moved(w, t)) {
                    w.step();
                    continue;
                }
                const Vec2 at = w.soldierPosition(t);
                CAPTURE(at.x);
                // Our man's own sighting of him can lower the forced mark to a 3 s memory: keep him known.
                WorldTestAccess::forceSpotted(w, 0, o);
                // Asked as the cue asks it, of a man standing still, and again as he is now: the same answer.
                WorldTestAccess::setMoved(w, t, false);
                const bool asked = w.knownEnemySees(0, t, at, pace);
                const bool still = w.knownEnemySees(0, t, at);
                WorldTestAccess::setMoved(w, t, true);
                CHECK(w.knownEnemySees(0, t, at, pace) == asked);
                const Tick spotTick = w.tick();
                w.step(); // the spotting pass, with him moving at `pace` at `at`
                CHECK((w.spottedUntil(1, t) == spotTick + kMemoryTicks) == asked);
                (asked ? seen : hidden) += 1;
                differs += asked != still;
            }
            CHECK_FALSE(w.squads()[si].moving); // he arrived: the walk covered the whole row
            CHECK(seen > 10);
            if (type == Man && pace != MovePace::Careful) {
                CHECK(hidden > 0);  // beyond 400 m (480 m fast)
                CHECK(differs > 0); // the band past the still man's 240 m: seen moving, not still
            }
            if (type == Truck && pace != MovePace::Careful) CHECK(differs > 0); // 480 to 496 m
        }
}

TEST_CASE(
    "known enemy sees, projected: a broken squad's Move runs fast; firing and pinned are not projected") {
    Field f;
    World& w = *f.w;
    const std::uint32_t o = f.spawn(1, {2, 160}, Man);
    const CellXY c{210, 160}; // 416 m: past a moving man's 400 m at the normal pace, within 480 m fast
    const std::uint32_t t = f.spawn(0, c, Man);
    const auto si = static_cast<std::uint32_t>(w.squads().size() - 1);
    const Vec2 here = Field::at(c);
    WorldTestAccess::forceSpotted(w, 0, o);
    CHECK_FALSE(w.knownEnemySees(0, t, here));
    CHECK_FALSE(w.knownEnemySees(0, t, here, MovePace::Normal));
    CHECK(w.knownEnemySees(0, t, here, MovePace::Fast));
    CHECK_FALSE(w.knownEnemySees(0, t, here, MovePace::Careful));
    CHECK_FALSE(w.knownEnemySees(0, t, here, static_cast<MovePace>(kMovePaceCount))); // orders.md 7
    // Firing (800 m): the three-argument form sees him; the projected one judges him moving all the same.
    WorldTestAccess::setLastShot(w, t, w.tick());
    CHECK(w.knownEnemySees(0, t, here));
    CHECK_FALSE(w.knownEnemySees(0, t, here, MovePace::Normal));
    CHECK(w.knownEnemySees(0, t, here, MovePace::Fast));
    WorldTestAccess::setLastShot(w, t, kNeverTick);
    // Pinned (160 m), moving or not: unseen as he is, seen projected fast.
    WorldTestAccess::setMoved(w, t, true);
    WorldTestAccess::setSuppression(w, t, 70, SuppressionState::Pinned, w.tick(), std::nullopt);
    CHECK_FALSE(w.knownEnemySees(0, t, here));
    CHECK(w.knownEnemySees(0, t, here, MovePace::Fast));
    WorldTestAccess::setSuppression(w, t, 0, SuppressionState::None, kNeverTick, std::nullopt);
    // orders.md 6.2: a broken squad's Move is a run, so every pace is asked as fast, as spotting reads a
    // broken squad that is moving at the normal pace (paceRule()).
    WorldTestAccess::setPace(w, si, MovePace::Normal);
    CHECK_FALSE(w.knownEnemySees(0, t, here)); // moving, normal pace: 400 m
    WorldTestAccess::setBroken(w, si, true);
    CHECK(w.knownEnemySees(0, t, here)); // moving, broken: fast
    for (const MovePace p : {MovePace::Normal, MovePace::Fast, MovePace::Careful})
        CHECK(w.knownEnemySees(0, t, here, p));
}
