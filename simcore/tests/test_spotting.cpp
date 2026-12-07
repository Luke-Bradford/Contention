// Spotting and engaging (#83; docs/design/combat.md 2). T-SPOT-* are the design's acceptance tests. Unit
// and weapon rows are written here; the sight rules are the repository's combat_rules.json.

#include <doctest/doctest.h>

#include <fstream>
#include <sstream>
#include <string>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/world.h"

using namespace simcore;

namespace {

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "rifle,Test Rifle,small_arms,400,60,0.5,0.5,1,0,0,1\n";

const char* kUnits = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                     "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class\n"
                     "watcher,a,Watcher,infantry,recon,1,1,6,5,0,0,0,0,,1,x\n"         // 0: unarmed eyes
                     "rifleman,a,Rifleman,infantry,rifle,1,1,6,5,0,0,0,0,rifle,1,x\n"  // 1
                     "dummy,a,Dummy,infantry,rifle,1,1000,6,5,0,0,0,0,,1,x\n"          // 2: unarmed, tough
                     "section,a,Section,infantry,rifle,4,1000,6,5,0,0,0,0,rifle,1,x\n" // 3
                     "uav,a,UAV,drone,uav,1,1,120,120,0,0,0,0,,1,x\n";                 // 4: air

enum : std::uint32_t { Watcher, Rifleman, Dummy, Section, Uav };

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

DataTables makeTables() {
    DataLoadResult r;
    parseWeaponsCsv(kWeapons, "w", r);
    parseUnitsCsv(kUnits, "u", r);
    parseCombatRulesJson(repoCombatRules(), "combat_rules.json", r);
    REQUIRE(r.ok());
    return r.tables;
}

const DataTables& tables() {
    static const DataTables t = makeTables();
    return t;
}

// Every terrain class at normal speed for every mobility, no slope limit.
TerrainRules openRules() {
    TerrainRules r;
    for (auto& row : r.multiplier)
        row.fill(Scalar(1));
    r.maxGradePct.fill(Scalar(1000));
    return r;
}

GameplayGrid openGrid(std::uint32_t w = 256, std::uint32_t h = 128) {
    auto g = GameplayGrid::create(w, h);
    REQUIRE(g);
    g->rebuildCosts(openRules()); // walkable everywhere: moves follow A* paths on a grid (#143)
    return *g;
}

void column(GameplayGrid& g, std::uint32_t x, Feature f) {
    for (std::uint32_t y = 0; y < g.height(); ++y)
        g.setFeature(x, y, f);
}

// The centre of cell (x, y) in world metres. Spawn jitter (< 1 m) keeps a lone soldier inside its cell.
Vec2 cell(std::uint32_t x, std::uint32_t y) {
    return GameplayGrid::cellCentre(x, y);
}

Command spawn(PlayerId p, Vec2 at, std::uint32_t unitType) {
    Command c;
    c.player = p;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.unitType = unitType;
    return c;
}

Command order(PlayerId p, std::uint32_t squad, CommandType type, Tick tick, Vec2 to = {}) {
    Command c;
    c.tick = tick;
    c.player = p;
    c.type = type;
    c.squad = squad;
    c.target = to;
    return c;
}

int countShots(const World& w, std::uint32_t shooter = kNoSoldier) {
    int n = 0;
    for (const auto& e : w.events())
        n += e.type == CombatEventType::Shot && (shooter == kNoSoldier || e.shooter == shooter);
    return n;
}

} // namespace

TEST_CASE("spotting: T-SPOT-1 posture, moving reveals and memory") {
    const auto g = openGrid();
    World w({.seed = 1, .data = &tables(), .grid = &g});
    w.submit(spawn(0, cell(0, 50), Watcher));   // soldier 0
    w.submit(spawn(1, cell(150, 50), Watcher)); // soldier 1, 300 m east
    w.stepN(10);
    CHECK_FALSE(w.spottedBy(0, 1)); // stationary: R = 400 x 0.6 = 240 m
    CHECK_FALSE(w.spottedBy(1, 0));

    w.submit(order(1, 1, CommandType::Move, 10, cell(250, 50))); // it moves from tick 10
    w.stepN(5);                                                  // ticks 10..14
    CHECK_FALSE(w.spottedBy(0, 1));                              // the spotting tick 10 saw tick 9: still
    w.step();                                                    // tick 15 sees it moving: R = 400 m
    CHECK(w.spottedBy(0, 1));
    CHECK(w.spottedUntil(0, 1) == 15 + 60);
    CHECK_FALSE(w.spottedBy(1, 0)); // the watcher never moved

    w.submit(order(1, 1, CommandType::Stop, 30));
    w.stepN(31 - w.tick()); // through tick 30, which still sees tick 29's movement
    REQUIRE(w.spottedUntil(0, 1) == 30 + 60);
    w.stepN(90 - w.tick());
    CHECK(w.spottedBy(0, 1)); // spotted during tick 90 ...
    CHECK(w.spottedUntil(0, 1) == 90);
    w.step();
    CHECK_FALSE(w.spottedBy(0, 1)); // ... and not after
    w.stepN(50);
    CHECK_FALSE(w.spottedBy(0, 1));
}

namespace {

// T-SPOT-2's setup: hedge at x = 50, unarmed O at (0, 50), T right behind the hedge at (51, 50), 102 m
// apart. Returns {tick of T's first shot, first tick O's side spotted T} over 200 ticks (kNeverTick if it
// never happened).
//
// combat.md's version adds a dummy on O's side at (151, 50) as T's target. It is left out: an armed T
// already sees O (O stands in the open: R = 240 m) and fires at it, and the dummy, east of T, would spot T
// itself, because the hedge is behind T from there and gives no concealment (3.1 is directional).
std::pair<Tick, Tick> fireReveals(const DataTables& data, std::uint32_t tUnit) {
    auto g = openGrid();
    column(g, 50, Feature::Hedge);
    World w({.seed = 1, .data = &data, .grid = &g});
    w.submit(spawn(0, cell(0, 50), Watcher)); // soldier 0: O
    w.submit(spawn(1, cell(51, 50), tUnit));  // soldier 1: T
    Tick firstShot = kNeverTick, firstSpotted = kNeverTick;
    for (int i = 0; i < 200; ++i) {
        const Tick now = w.tick();
        w.step();
        if (firstShot == kNeverTick && countShots(w, 1) > 0) firstShot = now;
        if (firstSpotted == kNeverTick && w.spottedBy(0, 1)) firstSpotted = now;
    }
    if (tUnit == Watcher) CHECK(w.spottedBy(1, 0)); // T sees O (an armed T soon kills it)
    return {firstShot, firstSpotted};
}

} // namespace

TEST_CASE("spotting: T-SPOT-2 firing reveals a soldier behind a hedge") {
    // Holding fire: R = 400 x 0.6 x (1 - 0.6) = 96 m < 102 m, never spotted.
    auto [shot, spotted] = fireReveals(tables(), Watcher);
    CHECK(shot == kNeverTick);
    CHECK(spotted == kNeverTick);

    // Firing: R = 400 x 2.0 x 0.4 = 320 m. T fires at tick 0, O's side spots it at the next spotting tick.
    std::tie(shot, spotted) = fireReveals(tables(), Rifleman);
    CHECK(shot == 0);
    CHECK(spotted == 5);

    // Only the firing posture does it: at 0.6 the same run never spots T, though it keeps firing.
    DataTables calm = tables();
    calm.combat->postureFiring = Scalar(0.6);
    std::tie(shot, spotted) = fireReveals(calm, Rifleman);
    CHECK(shot == 0);
    CHECK(spotted == kNeverTick);
}

namespace {

int shotsAcrossRow(Feature between, int ticks, Tick* firstShot) {
    auto g = openGrid();
    if (between != Feature::None) column(g, 57, between);
    World w({.seed = 3, .data = &tables(), .grid = &g});
    w.submit(spawn(0, cell(20, 50), Section));
    w.submit(spawn(1, cell(95, 50), Section)); // 150 m east
    int shots = 0;
    *firstShot = kNeverTick;
    for (int i = 0; i < ticks; ++i) {
        const Tick now = w.tick();
        w.step();
        const int n = countShots(w);
        if (n > 0 && *firstShot == kNeverTick) *firstShot = now;
        shots += n;
    }
    return shots;
}

} // namespace

TEST_CASE("spotting: T-SPOT-3 no shooting the unseen") {
    Tick first = 0;
    CHECK(shotsAcrossRow(Feature::Building, 400, &first) == 0);
    CHECK(shotsAcrossRow(Feature::None, 400, &first) > 0);
    CHECK(first < 5);
    // A hedge row 37 cells from both sides blocks too; a wall row does not.
    CHECK(shotsAcrossRow(Feature::Hedge, 400, &first) == 0);
    CHECK(shotsAcrossRow(Feature::Wall, 400, &first) > 0);
}

TEST_CASE("spotting: a target spotted by the side but out of the shooter's own LOS is not engaged") {
    auto g = openGrid();
    // A short building wall between the shooter at (20, 50) and the target at (60, 50), with a watcher on
    // the shooter's side at (20, 80) who sees the target past the end of the wall.
    for (std::uint32_t y = 40; y <= 60; ++y)
        g.setFeature(40, y, Feature::Building);
    World w({.seed = 1, .data = &tables(), .grid = &g});
    w.submit(spawn(0, cell(20, 50), Rifleman)); // 0: shooter, blocked
    w.submit(spawn(0, cell(20, 80), Watcher));  // 1: spotter, clear view
    w.submit(spawn(1, cell(60, 50), Dummy));    // 2: target, unarmed
    int shots = 0;
    for (int i = 0; i < 100; ++i) {
        w.step();
        shots += countShots(w, 0);
    }
    CHECK(w.spottedBy(0, 2));
    CHECK(shots == 0);
    CHECK(w.soldierTarget(0) == kNoTarget);
}

TEST_CASE("spotting: a target that leaves the shooter's LOS is dropped when it is ready to fire") {
    auto g = openGrid();
    for (std::uint32_t y = 0; y < 48; ++y)
        g.setFeature(40, y, Feature::Building); // a wall south of y = 48
    World w({.seed = 1, .data = &tables(), .grid = &g});
    w.submit(spawn(0, cell(20, 50), Rifleman)); // 0
    w.submit(spawn(1, cell(60, 50), Dummy));    // 1, in the open north of the wall's end
    w.stepN(10);
    CHECK(w.soldierTarget(0) == 1);
    // The dummy walks south behind the wall; the shooter must stop firing at it.
    w.submit(order(1, 1, CommandType::Move, w.tick(), cell(60, 20)));
    w.stepN(400);
    int shots = 0;
    for (int i = 0; i < 100; ++i) {
        w.step();
        shots += countShots(w, 0);
    }
    CHECK(shots == 0);
    CHECK(w.soldierTarget(0) == kNoTarget);
}

TEST_CASE("spotting: air units neither spot nor are spotted by ground spotting") {
    const auto g = openGrid();
    World w({.seed = 1, .data = &tables(), .grid = &g});
    w.submit(spawn(0, cell(10, 50), Watcher)); // 0
    w.submit(spawn(1, cell(20, 50), Uav));     // 1, 20 m away
    w.stepN(20);
    CHECK_FALSE(w.spottedBy(0, 1));
    CHECK_FALSE(w.spottedBy(1, 0));
}

TEST_CASE("spotting: without a grid the world is an open plain; without combat rules everyone is visible") {
    World open({.seed = 1, .data = &tables()});
    open.submit(spawn(0, {0, 0}, Watcher));
    open.submit(spawn(1, {200, 0}, Watcher)); // 200 m: R = 240 m stationary
    open.submit(spawn(1, {300, 0}, Watcher)); // 300 m: out of R
    open.step();
    CHECK(open.spottedBy(0, 1));
    CHECK_FALSE(open.spottedBy(0, 2));

    DataTables v0 = tables();
    v0.combat.reset();
    World w({.seed = 1, .data = &v0});
    w.submit(spawn(0, {0, 0}, Rifleman));
    w.submit(spawn(1, {390, 0}, Dummy)); // beyond any stationary spot range, inside the rifle's
    w.step();
    CHECK(countShots(w, 0) == 1);
    CHECK(w.spottedUntil(0, 1) == kNeverTick);
}

TEST_CASE("spotting: battles with a grid replay exactly, and spotting state is in the hash") {
    auto g = openGrid();
    column(g, 57, Feature::Hedge);
    for (std::uint32_t x = 70; x < 80; ++x)
        for (std::uint32_t y = 0; y < 128; ++y)
            g.setTerrain(x, y, TerrainClass::Forest);
    const WorldConfig cfg{.seed = 9, .data = &tables(), .grid = &g};
    World live(cfg);
    live.submit(spawn(0, cell(20, 50), Section));
    live.submit(spawn(1, cell(95, 50), Section));
    live.submit(order(1, 1, CommandType::Move, 40, cell(30, 60)));
    live.stepN(300);
    const World again = World::fromReplay(live.replay(), 300, cfg);
    CHECK(again.stateHash() == live.stateHash());

    // Same battle on a different map: different hash (the grid is part of the state).
    auto other = g;
    other.setFeature(0, 0, Feature::Wall);
    const World moved = World::fromReplay(live.replay(), 300, {.seed = 9, .data = &tables(), .grid = &other});
    CHECK(moved.stateHash() != live.stateHash());
}
