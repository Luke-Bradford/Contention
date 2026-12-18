// Building fire (#1036; docs/design/building-fire.md): the building_fire block, fire classes from the
// construction, fire points from HE, ignition, the four stages, the garrison driven out, the fall, the fire
// cloud, spread, the roof after the fall, the same-tick order, determinism and map 01. T-FIRE-1 to 11 of
// building-fire.md 16, in 12 test cases; T-FIRE-12 (the slice soak) is reported in the PR, not a gate.
//
// Unless stated (building-fire.md 16, buildings.md 15): a 128 x 128 grid (256 m), open terrain, building B0 =
// the polygon [[100,100],[120,100],[120,112],[100,112]] height 7 (cells x 50..59, y 50..55, 2 floors, SP 120,
// states at D = 18 / 48 / 84 / 120) of the kind each test names (its constructions.json `defaults` entry),
// combat rules and constructions as shipped. "Hook F" is WorldTestAccess::addFirePoints and "hook P"
// WorldTestAccess::addBuildingDamage, each called before the step it acts in.

#include <doctest/doctest.h>

#include <algorithm>
#include <cstdint>
#include <fstream>
#include <functional>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <tuple>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

// The shipped data plus test_dummy (one unarmed infantry soldier, 1,000,000 hp). `noBlock` drops the
// building_fire block, `noConstructions` constructions.json (fire off both ways, 15).
DataTables makeTables(bool noBlock = false, bool noConstructions = false) {
    DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    DataTables d = r.tables;
    applyFixtureBuildingRules(d);
    UnitDef u = d.units[*d.unitIndex("adc_rifle_squad")];
    u.id = "test_dummy";
    u.size = 1;
    u.hp = 1000000;
    u.weapons = {};
    d.units.push_back(u);
    if (noBlock) d.combat->buildingFire = {};
    if (noConstructions) d.constructions.reset();
    return d;
}

const DataTables& tables() {
    static const DataTables t = makeTables();
    return t;
}

std::uint32_t unit(const char* id) {
    const auto u = tables().unitIndex(id);
    REQUIRE(u);
    return *u;
}

std::uint32_t weapon(const char* id) {
    const auto w = tables().weaponIndex(id);
    REQUIRE(w);
    return *w;
}

std::string readFile(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

const std::vector<MapPoint> kB0 = {{100, 100}, {120, 100}, {120, 112}, {100, 112}};

MapBuilding building(std::vector<MapPoint> polygon, Scalar heightM, std::string kind, std::string id = "b") {
    return {.id = std::move(id), .kind = std::move(kind), .heightM = heightM, .polygon = std::move(polygon)};
}

MapBuilding b0(const char* kind, Scalar heightM = 7) {
    return building(kB0, heightM, kind, "b0");
}

struct Rig {
    GameplayGrid grid;
    std::vector<MapBuilding> buildings;
    std::unique_ptr<World> world;
    WorldConfig config;
};

std::unique_ptr<Rig> rig(std::vector<MapBuilding> buildings, const DataTables* data = &tables()) {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    for (const MapBuilding& b : buildings)
        for (const CellXY c : polygonCells(b.polygon, 128))
            g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    g->rebuildCosts(openRules());
    auto r = std::make_unique<Rig>(Rig{*g, std::move(buildings), nullptr, {}});
    r->config = {.seed = 7, .data = data, .grid = &r->grid, .buildings = &r->buildings};
    r->world = std::make_unique<World>(r->config);
    return r;
}

Command spawn(PlayerId p, Vec2 at, std::uint32_t count, Tick t, std::uint32_t unitType = kNoUnitType) {
    return {.tick = t,
            .player = p,
            .type = CommandType::SpawnSquad,
            .target = at,
            .count = count,
            .unitType = unitType};
}

Command order(CommandType type, std::uint32_t squad, Vec2 at, Tick t, PlayerId p = 0) {
    return {.tick = t, .player = p, .type = type, .squad = squad, .target = at};
}

// One BuildingFire event as (tick, building, stage, cause).
using FireEv = std::tuple<Tick, std::uint32_t, std::int32_t, std::int32_t>;
using FireLog = std::vector<FireEv>;

void collectFire(const World& w, FireLog& log) {
    for (const CombatEvent& e : w.events())
        if (e.type == CombatEventType::BuildingFire)
            log.emplace_back(w.tick() - 1, e.building, e.fireStage, e.fireCause);
}

// Step until the next step runs tick `t` (w.tick() == t), logging BuildingFire events.
void stepTo(World& w, Tick t, FireLog* log = nullptr) {
    while (w.tick() < t) {
        w.step();
        if (log) collectFire(w, *log);
    }
}

// One step; its BuildingFire events appended to `log`.
void stepLog(World& w, FireLog& log) {
    w.step();
    collectFire(w, log);
}

bool hadEvent(const World& w, CombatEventType type, std::uint32_t squad) {
    return std::any_of(w.events().begin(), w.events().end(),
                       [&](const CombatEvent& e) { return e.type == type && e.squad == squad; });
}

bool dropped(const World& w, std::uint32_t squad) {
    return std::any_of(w.events().begin(), w.events().end(), [&](const CombatEvent& e) {
        return e.type == CombatEventType::OrderDropped && e.squad == squad &&
               e.order == CommandType::Garrison;
    });
}

std::vector<std::pair<std::uint32_t, std::int32_t>> damaged(const World& w) {
    std::vector<std::pair<std::uint32_t, std::int32_t>> out;
    for (const CombatEvent& e : w.events())
        if (e.type == CombatEventType::BuildingDamaged) out.emplace_back(e.building, e.buildingState);
    return out;
}

Tick runUntilGarrisoned(World& w, std::uint32_t s, std::uint32_t limit = 1500) {
    for (std::uint32_t k = 0; k < limit; ++k) {
        w.step();
        if (hadEvent(w, CombatEventType::GarrisonEntered, s)) return w.tick() - 1;
    }
    FAIL("squad never garrisoned");
    return kNeverTick;
}

// T-BLD-2's one-man squad placed at (111, 79) and ordered into B0 at once; returns his index.
std::uint32_t garrisonOneMan(World& w) {
    w.submit(spawn(0, {111, 79}, 1, w.tick()));
    w.step();
    const auto i = static_cast<std::uint32_t>(w.soldierCount() - 1);
    WorldTestAccess::place(w, i, {111, 79});
    w.submit(order(CommandType::Garrison, w.soldierSquad(i), {110, 106}, w.tick()));
    runUntilGarrisoned(w, w.soldierSquad(i));
    return i;
}

// An unarmed player-1 dummy far from B0 (the impacts' firer); returns its index.
std::uint32_t spawnFirer(World& w) {
    w.submit(spawn(1, {240, 240}, 0, w.tick(), unit("test_dummy")));
    w.step();
    return static_cast<std::uint32_t>(w.soldierCount() - 1);
}

// An unarmed player-0 dummy put on slot (cell, floor) of building b; returns its index.
std::uint32_t manAt(World& w, std::uint32_t b, CellXY cell, std::int32_t floor) {
    w.submit(spawn(0, {111, 150}, 0, w.tick(), unit("test_dummy")));
    w.step();
    const auto i = static_cast<std::uint32_t>(w.soldierCount() - 1);
    WorldTestAccess::takeSlot(w, i, b, cell, floor);
    return i;
}

// One indirect impact of `id` at `at`, landed in the next step.
void impact(World& w, std::uint32_t firer, const char* id, Vec2 at, FireLog* log = nullptr) {
    WorldTestAccess::queueRound(w, firer, weapon(id), at);
    w.step();
    if (log) collectFire(w, *log);
}

const SmokeCloud* fireCloud(const World& w) {
    for (const SmokeCloud& c : WorldTestAccess::clouds(w))
        if (c.source == SmokeSource::Fire) return &c;
    return nullptr;
}

// T-BLD-13's run (16 mortar_81 bombs on B0 at (111, 107)) and 200 more ticks; the World hash at the end.
std::uint64_t runBld13(const DataTables& d) {
    auto r = rig({b0("house")}, &d);
    World& w = *r->world;
    const std::uint32_t f = spawnFirer(w);
    for (int k = 0; k < 16; ++k)
        impact(w, f, "mortar_81", {111, 107});
    w.stepN(200);
    return w.stateHash();
}

} // namespace

TEST_CASE("T-FIRE-1: the building_fire block loads, refuses what it must, and off it changes nothing") {
    const BuildingFireRules& f = tables().combat->buildingFire;
    REQUIRE(f.enabled);
    CHECK(f.cls(FireClass::Shell).ignitePoints == 60);
    CHECK(f.cls(FireClass::Shell).untenableS == 30);
    CHECK(f.cls(FireClass::Shell).fallS == 240);
    CHECK(f.cls(FireClass::Shell).burnS == 480);
    CHECK(f.cls(FireClass::Shell).burntState == 2);
    CHECK(f.cls(FireClass::Shell).spreadM == Scalar(4));
    CHECK(f.cls(FireClass::Upper).ignitePoints == 20);
    CHECK(f.cls(FireClass::Upper).untenableS == 10);
    CHECK(f.cls(FireClass::Upper).fallS == 120);
    CHECK(f.cls(FireClass::Upper).burnS == 600);
    CHECK(f.cls(FireClass::Upper).burntState == 2);
    CHECK(f.cls(FireClass::Upper).spreadM == Scalar(12));
    CHECK(f.cls(FireClass::Whole).ignitePoints == 16);
    CHECK(f.cls(FireClass::Whole).untenableS == 10);
    CHECK(f.cls(FireClass::Whole).fallS == 60);
    CHECK(f.cls(FireClass::Whole).burnS == 240);
    CHECK(f.cls(FireClass::Whole).burntState == 4);
    CHECK(f.cls(FireClass::Whole).spreadM == Scalar(12));
    CHECK(f.smokeMarginM == 6);
    CHECK(f.smokeBuildS == 30);
    CHECK(f.smokeFadeS == 60);

    const std::string good = readFile(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json");
    const auto load = [](const std::string& text) {
        DataLoadResult r;
        parseCombatRulesJson(text, "combat_rules.json", r);
        return r;
    };
    REQUIRE(load(good).ok());
    // `from` must occur once; the result is `good` with it replaced.
    const auto swap = [&](const std::string& from, const std::string& to) {
        std::string s = good;
        const auto at = s.find(from);
        REQUIRE(at != std::string::npos);
        REQUIRE(s.find(from, at + 1) == std::string::npos);
        s.replace(at, from.size(), to);
        return s;
    };
    const auto fails = [&](const std::string& text, const std::string& path) {
        const DataLoadResult r = load(text);
        CAPTURE(path);
        CHECK_FALSE(r.ok());
        const bool named = std::any_of(r.errors.begin(), r.errors.end(), [&](const std::string& e) {
            return e.find(path) != std::string::npos;
        });
        CHECK(named);
        if (!named)
            for (const std::string& e : r.errors)
                MESSAGE(e);
    };
    const std::string shellHead = R"("shell": {"ignite_points": 60, "untenable_s": 30, "fall_s": 240,)";
    const std::string upperRow = R"("upper": {"ignite_points": 20, "untenable_s": 10, "fall_s": 120, )"
                                 R"("burn_s": 600, "burnt_state": 2, "spread_m": 12},)";
    // A class key other than the three; a missing class.
    fails(swap(R"("shell": {"ignite_points": 60,)", R"("shed": {"ignite_points": 60,)"),
          "building_fire.classes: unknown key 'shed'");
    fails(swap(upperRow, ""), "building_fire.classes");
    // ignite_points 0; untenable_s >= fall_s; fall_s >= burn_s; burnt_state 1 or 5.
    fails(swap(shellHead, R"("shell": {"ignite_points": 0, "untenable_s": 30, "fall_s": 240,)"),
          "building_fire.classes.shell.ignite_points");
    fails(swap(shellHead, R"("shell": {"ignite_points": 60, "untenable_s": 240, "fall_s": 240,)"),
          "building_fire.classes.shell.untenable_s");
    fails(swap(shellHead, R"("shell": {"ignite_points": 60, "untenable_s": 30, "fall_s": 480,)"),
          "building_fire.classes.shell.fall_s");
    fails(swap(R"("burn_s": 480, "burnt_state": 2,)", R"("burn_s": 480, "burnt_state": 1,)"),
          "building_fire.classes.shell.burnt_state");
    fails(swap(R"("burn_s": 480, "burnt_state": 2,)", R"("burn_s": 480, "burnt_state": 5,)"),
          "building_fire.classes.shell.burnt_state");
    // margin_m odd; build_s + fade_s over a class's burn_s; an unknown key.
    fails(swap(R"("margin_m": 6,)", R"("margin_m": 5,)"), "building_fire.smoke.margin_m");
    fails(swap(R"("build_s": 30, "fade_s": 60)", R"("build_s": 30, "fade_s": 220)"),
          "build_s + fade_s must be at most building_fire.classes.whole.burn_s");
    fails(swap(R"("smoke": {"margin_m": 6,)", R"("smoke": {"colour": 1, "margin_m": 6,)"),
          "building_fire.smoke: unknown key 'colour'");
    fails(swap(R"("burnt_state": 4, "spread_m": 12})", R"("burnt_state": 4, "spread_m": 12, "x": 1})"),
          "building_fire.classes.whole: unknown key 'x'");

    // Fire off (15): without the block, or with it but without constructions.json, nothing burns, and neither
    // the tables' nor the World's hash carries a fire term (the block's numbers do not matter). The PR body
    // gives the same runs measured on main: equal hashes.
    const DataTables noBlock = makeTables(true, false);
    const DataTables noCon = makeTables(false, true);
    const DataTables noConNoBlock = makeTables(true, true);
    CHECK_FALSE(noBlock.combat->buildingFire.enabled);
    {
        auto r = rig({b0("house")}, &noBlock);
        World& w = *r->world;
        CHECK_FALSE(w.fireOn());
        const std::uint32_t firer = spawnFirer(w);
        FireLog log;
        for (int k = 0; k < 16; ++k)
            impact(w, firer, "mortar_81", {111, 107}, &log);
        CHECK(log.empty());
        CHECK(w.buildingFirePoints(0) == 0);
        CHECK(w.buildingFireClass(0) == 0);
        CHECK(w.buildingFireTick(0) == -1);
        CHECK(w.fireNeighbours(0).empty());
        CHECK(fireCloud(w) == nullptr); // the mortar bursts raise blast dust clouds only (#939)
    }
    CHECK_FALSE(rig({b0("shed")}, &noCon)->world->fireOn());
    CHECK(noCon.contentHash() == noConNoBlock.contentHash());
    CHECK(runBld13(noCon) == runBld13(noConNoBlock));
    DataTables noCon2 = noCon;
    noCon2.combat->buildingFire.classes[0].burnS += 1;
    noCon2.combat->buildingFire.classes[0].ignitePoints = 1;
    CHECK(noCon2.contentHash() == noCon.contentHash());
    CHECK(runBld13(noCon2) == runBld13(noCon));
    // With the block and constructions the fire is on, its numbers hash, and the same run differs.
    CHECK(tables().contentHash() != noBlock.contentHash());
    CHECK(runBld13(tables()) != runBld13(noBlock));
}

TEST_CASE("T-FIRE-2: the fire class from the construction") {
    const auto cls = [](MapBuilding b) {
        auto r = rig({std::move(b)});
        return r->world->buildingFireClass(0);
    };
    const auto withKey = [](MapConstruction k) {
        MapBuilding b = b0("house");
        b.construction = std::move(k);
        return b;
    };
    CHECK(cls(b0("house")) == int(FireClass::Shell));
    CHECK(cls(b0("barn")) == int(FireClass::Upper));
    CHECK(cls(b0("shed")) == int(FireClass::Whole));
    CHECK(cls(b0("shop")) == int(FireClass::None));
    CHECK(cls(withKey({.walls = "block_200", .roof = "fibre_cement_on_timber"})) == int(FireClass::Shell));
    CHECK(cls(withKey({.walls = "brick_380", .roof = "felt_on_slab"})) == int(FireClass::None));
    // upper_from_m 1.0 >= aim_height_m 1.0: the structure wall is boards.
    CHECK(cls(withKey({.walls = "brick_250",
                       .upperWalls = "boards_on_frame",
                       .upperFromM = Scalar(1.0),
                       .roof = "felt_on_slab"})) == int(FireClass::Whole));
    // Timber floors alone make a shell; a key built in code with neither record burns nowhere.
    CHECK(cls(withKey({.walls = "brick_380", .roof = "felt_on_slab", .floors = "timber_joists"})) ==
          int(FireClass::Shell));
    CHECK(cls(withKey({.walls = "brick_380"})) == int(FireClass::None));
    // A roof that is not a roofs record, or floors that are not a floors record, is refused, naming the
    // building and the key.
    {
        std::vector<MapBuilding> bs{withKey({.walls = "brick_380", .roof = "brick_380"})};
        auto g = GameplayGrid::create(128, 128);
        REQUIRE(g);
        const std::string err =
            worldConfigError({.seed = 1, .data = &tables(), .grid = &*g, .buildings = &bs});
        CHECK(err.find("building 'b0'") != std::string::npos);
        CHECK(err.find("construction.roof") != std::string::npos);
        bs[0].construction =
            MapConstruction{.walls = "brick_380", .roof = "pantile_on_timber", .floors = "nope"};
        CHECK(worldConfigError({.seed = 1, .data = &tables(), .grid = &*g, .buildings = &bs})
                  .find("construction.floors") != std::string::npos);
    }
    // constructions.json: a structure that is not a material is refused, naming the record; a material's
    // burns decides (here a timber roof over a brick wall: shell).
    {
        const auto parse = [](const std::string& roofStructure, const std::string& wallStructure) {
            DataLoadResult r;
            parseConstructionsJson(
                R"({"aim_height_m": 1.0, "materials": {"timber": {"burns": true}, "brick": {}},
                "walls": {"w": {"structure": ")" +
                    wallStructure +
                    R"(", "sim": {"block_chance": 0.6, "stops_pen": 2,
                "points_pct": {"bullet": 100, "shaped": 100, "blast": 100, "charge": 100}}}},
                "roofs": {"r": {"structure": ")" +
                    roofStructure + R"("}}, "defaults": {"house": {"walls": "w", "roof": "r"}}})",
                "c.json", r);
            return r;
        };
        const DataLoadResult good = parse("timber", "brick");
        REQUIRE(good.ok());
        const ConstructionRules& k = *good.tables.constructions;
        CHECK(k.fireClass(*k.defaultFor("house")) == FireClass::Shell);
        CHECK(parse("brick", "brick")
                  .tables.constructions->fireClass(
                      *parse("brick", "brick").tables.constructions->defaultFor("house")) == FireClass::None);
        CHECK(parse("brick", "timber")
                  .tables.constructions->fireClass(
                      *parse("brick", "timber").tables.constructions->defaultFor("house")) ==
              FireClass::Whole);
        const auto named = [](const DataLoadResult& r, const std::string& path) {
            return std::any_of(r.errors.begin(), r.errors.end(),
                               [&](const std::string& e) { return e.find(path) != std::string::npos; });
        };
        CHECK(named(parse("nope", "brick"), "roofs.r.structure"));
        CHECK(named(parse("timber", "nope"), "walls.w.structure"));
    }
    // With fire off the read API gives none.
    const DataTables noBlock = makeTables(true, false);
    auto off = rig({b0("shed")}, &noBlock);
    CHECK(off->world->buildingFireClass(0) == 0);
    CHECK(off->world->buildingFireIgnitePoints(0) == 0);
}

TEST_CASE("T-FIRE-3: fire points from HE impacts") {
    SUBCASE("house, mortar_81: 8 a bomb; the 8th ignites") {
        auto r = rig({b0("house")});
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        CHECK(w.buildingFireIgnitePoints(0) == 60);
        FireLog log;
        for (int k = 1; k <= 7; ++k)
            impact(w, f, "mortar_81", {111, 107}, &log);
        CHECK(w.buildingFirePoints(0) == 56);
        CHECK(log.empty());
        CHECK(w.buildingFireStage(0) == 0);
        impact(w, f, "mortar_81", {111, 107}, &log);
        const Tick t = w.tick() - 1;
        CHECK(w.buildingFirePoints(0) == 64);
        CHECK(log == FireLog{{t, 0, 1, -1}});
        CHECK(w.buildingFireTick(0) == std::int32_t(t));
        CHECK(w.buildingFireCause(0) == -1);
        CHECK(w.buildingOnFire(0));
    }
    SUBCASE("house, cannon_120 direct: 20 a round, ignites on the 3rd") {
        auto r = rig({b0("house")});
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        FireLog log;
        for (int k = 1; k <= 3; ++k) {
            WorldTestAccess::directBlast(w, f, weapon("cannon_120"), {111, 107}, kNoSoldier);
            stepLog(w, log);
            CHECK(w.buildingFirePoints(0) == 20 * k);
            CHECK(log.size() == (k == 3 ? 1u : 0u));
        }
    }
    SUBCASE("house: agl_40, the breach charge, a burst outside, struck at_rocket rounds: no fire points") {
        auto r = rig({b0("house")});
        World& w = *r->world;
        const std::uint32_t man = garrisonOneMan(w);
        const std::uint32_t f = spawnFirer(w);
        for (int k = 0; k < 5; ++k)
            WorldTestAccess::strikeGarrison(w, f, man, weapon("at_rocket"));
        w.step();
        CHECK(w.buildingDamage(0) == 40);
        for (int k = 0; k < 100; ++k)
            impact(w, f, "agl_40", {111, 107});
        WorldTestAccess::chargeBlast(w, f, {111, 111});
        w.step();
        impact(w, f, "mortar_81", {111, 117});
        CHECK(w.buildingFirePoints(0) == 0);
        CHECK(w.buildingFireTick(0) == -1);
    }
    SUBCASE("a hand grenade bursting in B0 adds no fire points, whatever its building column") {
        // A deep copy (DataTables::combat is a std::optional held by value): the shared tables keep 0.
        DataTables d = tables();
        bool found = false;
        for (auto& row : d.combat->destruction.matrix)
            if (row.first == "frag_grenade") {
                row.second[static_cast<std::size_t>(DestructionClass::Building)] = 30;
                found = true;
            }
        REQUIRE(found);
        auto r = rig({b0("house")}, &d);
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::addGrenade(w, f, 0, {111, 107}, 0, false, w.tick()); // an ordinary blast at P
        w.step();
        CHECK(w.buildingDamage(0) > 0); // it reached the building
        CHECK(w.buildingFirePoints(0) == 0);
        for (const auto& row : tables().combat->destruction.matrix)
            if (row.first == "frag_grenade")
                CHECK(row.second[static_cast<std::size_t>(DestructionClass::Building)] == 0);
    }
    SUBCASE("barn: one cannon_120 gives D 25, F 20 and ignites") {
        auto r = rig({b0("barn")});
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        FireLog log;
        WorldTestAccess::directBlast(w, f, weapon("cannon_120"), {111, 107}, kNoSoldier);
        stepLog(w, log);
        CHECK(w.buildingDamage(0) == 25);
        CHECK(w.buildingFirePoints(0) == 20);
        CHECK(log.size() == 1u);
        CHECK(w.buildingFireStage(0) == 1);
    }
    SUBCASE("shop: 10 mortar_81 give F 80 and it never ignites") {
        auto r = rig({b0("shop")});
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        FireLog log;
        for (int k = 0; k < 10; ++k)
            impact(w, f, "mortar_81", {111, 107}, &log);
        CHECK(w.buildingFirePoints(0) == 80);
        CHECK(w.buildingDamage(0) == 80);
        CHECK(w.buildingState(0) == 2);
        stepTo(w, w.tick() + 100, &log);
        CHECK(log.empty());
        CHECK(w.buildingFireIgnitePoints(0) == 0);
        CHECK(fireCloud(w) == nullptr); // the mortar bursts raise blast dust clouds only (#939)
        // F is capped at destruction.max_points.
        WorldTestAccess::addFirePoints(w, 0, 9990);
        WorldTestAccess::addFirePoints(w, 0, 9990);
        CHECK(w.buildingFirePoints(0) == tables().combat->destruction.maxPoints);
    }
    SUBCASE("house ruined first: later impacts add nothing and it never ignites") {
        auto r = rig({b0("house")});
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::addBuildingDamage(w, 0, 120, f, weapon("mortar_81"));
        w.step();
        REQUIRE(w.buildingState(0) == 4);
        FireLog log;
        for (int k = 0; k < 10; ++k)
            impact(w, f, "mortar_81", {111, 107}, &log);
        WorldTestAccess::addFirePoints(w, 0, 100);
        stepLog(w, log);
        CHECK(w.buildingFirePoints(0) == 0);
        CHECK(log.empty());
    }
}

TEST_CASE("T-FIRE-4: the four stages and the fall") {
    SUBCASE("house: stages on 100 / 700 / 4,900 / 9,700; the fall takes D to 48") {
        auto r = rig({b0("house")});
        World& w = *r->world;
        FireLog log;
        stepTo(w, 100);
        WorldTestAccess::addFirePoints(w, 0, 60);
        while (w.tick() < 9800) {
            const Tick t = w.tick(); // the stage the rules read during tick t (B0 is lit in tick 100's step)
            const std::int32_t want = t <= 100 ? 0 : t < 700 ? 1 : t < 4900 ? 2 : t < 9700 ? 3 : 4;
            if (w.buildingFireStage(0) != want || w.buildingOnFire(0) != (want >= 1 && want <= 3)) {
                CAPTURE(t);
                CHECK(w.buildingFireStage(0) == want);
                CHECK(w.buildingOnFire(0) == (want >= 1 && want <= 3));
            }
            const std::int32_t d = w.buildingDamage(0);
            stepLog(w, log);
            if (t == 4900) {
                CHECK(d == 0);
                CHECK(w.buildingDamage(0) == 48);
                CHECK(damaged(w) == std::vector<std::pair<std::uint32_t, std::int32_t>>{{0, 2}});
                CHECK(w.buildingFloors(0) == 1);
                CHECK(w.buildingCapacity(0) == 6);
            }
        }
        CHECK(log == FireLog{{100, 0, 1, -1}, {700, 0, 2, -1}, {4900, 0, 3, -1}, {9700, 0, 4, -1}});
        CHECK(w.buildingFireTick(0) == 100);
        CHECK(w.buildingFireCause(0) == -1);
        // After stage 4, 20 more bombs: F counts until the 9th ruins B0 (60 + 9 x 8); no new BuildingFire.
        const std::uint32_t f = spawnFirer(w);
        log.clear();
        for (int k = 0; k < 20; ++k)
            impact(w, f, "mortar_81", {111, 107}, &log);
        CHECK(w.buildingState(0) == 4);
        CHECK(w.buildingFirePoints(0) == 132);
        CHECK(log.empty());
        CHECK(w.buildingFireStage(0) == 4);
    }
    SUBCASE("barn: stages 2 / 3 / 4 on 300 / 2,500 / 12,100; D to 48, no half fallen") {
        auto r = rig({b0("barn")});
        World& w = *r->world;
        FireLog log;
        stepTo(w, 100);
        WorldTestAccess::addFirePoints(w, 0, 20);
        stepTo(w, 12200, &log);
        CHECK(log == FireLog{{100, 0, 1, -1}, {300, 0, 2, -1}, {2500, 0, 3, -1}, {12100, 0, 4, -1}});
        CHECK(w.buildingDamage(0) == 48);
        CHECK(w.buildingState(0) == 2);
        CHECK(w.buildingFallenHalf(0) == 0);
    }
    SUBCASE("shed (height 3.5, SP 60): the fall on 1,300 ruins it; stage 4 on 4,900") {
        auto r = rig({b0("shed", Scalar(3.5))});
        World& w = *r->world;
        REQUIRE(w.buildingStructure(0) == 60);
        FireLog log;
        stepTo(w, 100);
        WorldTestAccess::addFirePoints(w, 0, 16);
        stepTo(w, 1300, &log);
        CHECK(w.buildingDamage(0) == 0);
        stepLog(w, log);
        CHECK(w.buildingDamage(0) == 60);
        CHECK(w.buildingState(0) == 4);
        CHECK(w.isRuinCell({55, 53}));
        stepTo(w, 5000, &log);
        CHECK(log == FireLog{{100, 0, 1, -1}, {300, 0, 2, -1}, {1300, 0, 3, -1}, {4900, 0, 4, -1}});
    }
    SUBCASE("a one-storey house of 18 cells (SP 18): the fall takes D to ceil(40 x 18 / 100) = 8") {
        auto r = rig({building({{100, 100}, {112, 100}, {112, 106}, {100, 106}}, Scalar(3.5), "house", "b")});
        World& w = *r->world;
        REQUIRE(w.buildingStructure(0) == 18);
        WorldTestAccess::addFirePoints(w, 0, 60);
        const Tick t0 = w.tick();
        stepTo(w, t0 + 4801);
        CHECK(w.buildingFireStage(0) == 3);
        CHECK(w.buildingDamage(0) == 8);
        CHECK(w.buildingState(0) == 2);
    }
    SUBCASE("house at D 90 before ignition: the fall changes nothing") {
        auto r = rig({b0("house")});
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::addBuildingDamage(w, 0, 90, f, weapon("mortar_81"));
        w.step();
        REQUIRE(w.buildingState(0) == 3);
        const Tick t0 = w.tick();
        WorldTestAccess::addFirePoints(w, 0, 60);
        FireLog log;
        stepTo(w, t0 + 4800, &log);
        stepLog(w, log); // the fall
        REQUIRE_FALSE(log.empty());
        CHECK(log.back() == FireEv{t0 + 4800, 0, 3, -1});
        CHECK(damaged(w).empty());
        CHECK(w.buildingDamage(0) == 90);
        CHECK(w.buildingState(0) == 3);
    }
}

TEST_CASE("T-FIRE-5: the garrison driven out, and Garrison on a building on fire") {
    SUBCASE("(a) the one-man garrison leaves on 900 by the door farthest from Q; (b) Garrison dropped, then "
            "not") {
        auto r = rig({b0("house")});
        World& w = *r->world;
        const std::uint32_t man = garrisonOneMan(w); // squad 0
        REQUIRE(w.soldierSlot(man).has_value());
        w.submit(spawn(0, {111, 79}, 1, w.tick()));
        w.step();
        const auto other = static_cast<std::uint32_t>(w.soldierCount() - 1);
        const std::uint32_t s1 = w.soldierSquad(other);
        REQUIRE(s1 == 1u);
        stepTo(w, 300);
        WorldTestAccess::addFirePoints(w, 0, 60);
        w.step();
        w.submit(order(CommandType::Garrison, s1, {110, 106}, 301));
        w.step(); // 301: rule 2b
        CHECK(dropped(w, s1));
        CHECK(w.squadGarrison(s1).state == GarrisonState::None);
        stepTo(w, 900);
        CHECK(w.squadGarrison(0).state == GarrisonState::Garrisoned);
        w.step(); // 900: stage 2
        CHECK(hadEvent(w, CombatEventType::GarrisonExited, 0));
        CHECK(w.squadGarrison(0).door == CellXY{50, 49});
        CHECK(w.squadGarrison(0).state == GarrisonState::None);
        CHECK_FALSE(w.soldierSlot(man).has_value());
        CHECK(w.soldierPosition(man).x == doctest::Approx(101));
        CHECK(w.soldierPosition(man).y == doctest::Approx(99));
        CHECK_FALSE(w.squads()[0].moving);
        stepTo(w, 5100);
        w.submit(order(CommandType::Garrison, s1, {110, 106}, 5100));
        w.step();
        CHECK(dropped(w, s1));
        CHECK(w.buildingState(0) == 2);
        stepTo(w, 9900);
        w.submit(order(CommandType::Garrison, s1, {110, 106}, 9900));
        w.step(); // stage 4: no longer on fire
        CHECK_FALSE(dropped(w, s1));
        CHECK(w.squadGarrison(s1).state == GarrisonState::Approaching);
        CHECK(w.buildingCapacity(0) == 6);
    }
    SUBCASE("(c) a squad Approaching on ignition: dropped, halted") {
        auto r = rig({b0("house")});
        World& w = *r->world;
        w.submit(spawn(0, {111, 79}, 1, 0));
        w.step();
        WorldTestAccess::place(w, 0, {111, 79});
        w.submit(order(CommandType::Garrison, 0, {110, 106}, w.tick()));
        stepTo(w, 100);
        REQUIRE(w.squadGarrison(0).state == GarrisonState::Approaching);
        WorldTestAccess::addFirePoints(w, 0, 60);
        w.step();
        CHECK(dropped(w, 0));
        CHECK(w.squadGarrison(0).state == GarrisonState::None);
        CHECK_FALSE(w.squads()[0].moving);
        stepTo(w, 400);
        CHECK_FALSE(w.soldierSlot(0).has_value());
    }
    SUBCASE("(d) a squad Entering with 2 in: the 2 outside hold; the 2 inside leave on t0 + 600 and + 610") {
        auto r = rig({b0("house")});
        World& w = *r->world;
        w.submit(spawn(0, {111, 79}, 4, 0));
        w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
        w.step(); // the squad exists from here
        const auto inside = [&] {
            std::vector<std::uint32_t> in;
            for (const std::uint32_t m : w.squads()[0].members)
                if (w.soldierSlot(m)) in.push_back(m);
            return in;
        };
        for (int k = 0; k < 1500 && inside().size() < 2; ++k)
            w.step();
        REQUIRE(inside().size() == 2u);
        REQUIRE(w.squadGarrison(0).state == GarrisonState::Entering);
        const std::vector<std::uint32_t> in = inside();
        std::vector<std::uint32_t> out;
        for (const std::uint32_t m : w.squads()[0].members)
            if (!w.soldierSlot(m)) out.push_back(m);
        REQUIRE(out.size() == 2u);
        const Tick t0 = w.tick();
        WorldTestAccess::addFirePoints(w, 0, 60);
        w.step();
        w.step();
        const Vec2 held0 = w.soldierPosition(out[0]), held1 = w.soldierPosition(out[1]);
        std::vector<Tick> left(2, kNeverTick);
        while (w.tick() < t0 + 620) {
            const Tick t = w.tick();
            w.step();
            for (std::size_t k = 0; k < 2; ++k)
                if (left[k] == kNeverTick && !w.soldierSlot(in[k])) left[k] = t;
            CHECK_FALSE(w.soldierSlot(out[0]).has_value());
            CHECK_FALSE(w.soldierSlot(out[1]).has_value());
            if (t == t0 + 599) {
                CHECK(w.squadGarrison(0).state == GarrisonState::Entering);
                CHECK(w.soldierPosition(out[0]).x == held0.x);
                CHECK(w.soldierPosition(out[0]).y == held0.y);
                CHECK(w.soldierPosition(out[1]).x == held1.x);
                CHECK(w.soldierPosition(out[1]).y == held1.y);
            }
        }
        std::sort(left.begin(), left.end());
        CHECK(left[0] == t0 + 600);
        CHECK(left[1] == t0 + 610);
    }
    SUBCASE("(d2) a man already at the door when B0 ignites is not let in") {
        auto r = rig({b0("house")});
        World& w = *r->world;
        w.submit(spawn(0, {111, 79}, 4, 0));
        w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
        w.step();
        const Scalar radius = tables().combat->garrison.doorRadiusM;
        const auto atDoor = [&]() -> std::optional<std::uint32_t> {
            if (w.squadGarrison(0).state != GarrisonState::Entering) return std::nullopt;
            const CellXY d = w.squadGarrison(0).door;
            const Vec2 c = GameplayGrid::cellCentre(std::uint32_t(d.x), std::uint32_t(d.y));
            for (const std::uint32_t m : w.squads()[0].members) {
                const Vec2 v = w.soldierPosition(m) - c;
                if (!w.soldierSlot(m) && v.x * v.x + v.y * v.y <= radius * radius) return m;
            }
            return std::nullopt;
        };
        for (int k = 0; k < 1500 && !atDoor(); ++k)
            w.step();
        const std::optional<std::uint32_t> m = atDoor();
        REQUIRE(m);
        const Tick t0 = w.tick();
        WorldTestAccess::addFirePoints(w, 0, 60);
        stepTo(w, t0 + 590);
        CHECK_FALSE(w.soldierSlot(*m).has_value());
    }
    SUBCASE("(e) a garrison ordered from B2 into B0 just before B0 ignites: out of B2, then dropped") {
        auto r =
            rig({b0("house"), building({{100, 118}, {110, 118}, {110, 126}, {100, 126}}, 7, "house", "b2")});
        World& w = *r->world;
        w.submit(spawn(0, {105, 140}, 4, 0));
        w.submit(order(CommandType::Garrison, 0, {105, 122}, 1));
        runUntilGarrisoned(w, 0);
        w.stepN(20);
        REQUIRE(w.squadGarrison(0).state == GarrisonState::Garrisoned);
        REQUIRE(w.squadGarrison(0).building == 1u);
        const Tick t0 = w.tick() + 5;
        w.submit(order(CommandType::Garrison, 0, {110, 106}, t0 - 5));
        std::vector<Tick> left;
        Tick droppedAt = kNeverTick;
        std::vector<bool> was(4, true);
        while (w.tick() < t0 + 60) {
            const Tick t = w.tick();
            if (t == t0) WorldTestAccess::addFirePoints(w, 0, 60);
            w.step();
            for (std::size_t k = 0; k < 4; ++k) {
                const bool now = w.soldierSlot(w.squads()[0].members[k]).has_value();
                if (was[k] && !now) left.push_back(t);
                was[k] = now;
            }
            if (dropped(w, 0)) droppedAt = t;
        }
        std::sort(left.begin(), left.end());
        CHECK(left == std::vector<Tick>{t0 - 5, t0 + 5, t0 + 15, t0 + 25});
        CHECK(droppedAt == t0 + 25);
        CHECK(w.squadGarrison(0).state == GarrisonState::None);
        CHECK_FALSE(w.squads()[0].moving);
        for (const std::uint32_t m : w.squads()[0].members)
            CHECK(w.soldierPosition(m).y > Scalar(112)); // by B2, never at B0
    }
    SUBCASE("(f) a broken garrison with no fall-back is driven out like (a)") {
        auto r = rig({b0("house")});
        World& w = *r->world;
        const std::uint32_t man = garrisonOneMan(w);
        WorldTestAccess::setSuppression(w, man, 85, SuppressionState::Pinned, w.tick(), std::nullopt);
        w.step();
        REQUIRE(w.squads()[0].broken);
        REQUIRE(w.squadGarrison(0).state == GarrisonState::Garrisoned);
        const Tick t0 = w.tick();
        WorldTestAccess::addFirePoints(w, 0, 60);
        stepTo(w, t0 + 600);
        CHECK(w.squadGarrison(0).state == GarrisonState::Garrisoned);
        w.step();
        CHECK(hadEvent(w, CombatEventType::GarrisonExited, 0));
        CHECK(w.squadGarrison(0).door == CellXY{50, 49});
        CHECK_FALSE(w.soldierSlot(man).has_value());
    }
}

TEST_CASE("T-FIRE-6: the fire cloud") {
    auto r = rig({b0("house")});
    World& w = *r->world;
    stepTo(w, 100);
    WorldTestAccess::addFirePoints(w, 0, 60);
    w.step();
    const SmokeCloud* c = fireCloud(w);
    REQUIRE(c != nullptr);
    CHECK(WorldTestAccess::cloudCount(w) == 1u);
    CHECK(c->centre == CellXY{55, 53});
    CHECK(c->rc == 8u);
    CHECK(c->startTick == 101);
    CHECK(c->buildTicks == 600);
    CHECK(c->lifeTicks == 9600);
    CHECK(c->fadeTicks == 1200);
    const auto views = w.smokeClouds();
    REQUIRE(views.size() == 1u);
    CHECK(views[0].source == SmokeSource::Fire);
    // (55, 60), dy 7: covered from r 7 (age 524). smokeDensity reads at tick().
    stepTo(w, 624);
    CHECK(w.smokeDensity({55, 60}) == Scalar(0));
    stepTo(w, 625);
    CHECK(w.smokeDensity({55, 60}) == Scalar(1));
    // The ray (50..60, 59), dy 6, as gameplay read it on the tick the last step ran (tick() - 1).
    const auto ray = [&] { return WorldTestAccess::sight(w, {50, 59}, {60, 59}); };
    auto r2 = rig({b0("house")});
    World& v = *r2->world;
    stepTo(v, 100);
    WorldTestAccess::addFirePoints(v, 0, 60);
    const auto rayV = [&] { return WorldTestAccess::sight(v, {50, 59}, {60, 59}); };
    stepTo(v, 550); // 549
    CHECK(rayV() == Scalar(0));
    stepTo(v, 551); // 550
    CHECK(rayV() == doctest::Approx(0.5));
    stepTo(v, 625); // 624
    CHECK(rayV() == doctest::Approx(0.5));
    stepTo(v, 626); // 625
    CHECK(rayV() == doctest::Approx(3.5));
    // Full radius (tick 700): 197 cells at density 1.
    stepTo(w, 700);
    int full = 0;
    for (std::int32_t y = 0; y < 128; ++y)
        for (std::int32_t x = 0; x < 128; ++x)
            full += w.smokeDensity({x, y}) == Scalar(1);
    CHECK(full == 197);
    CHECK(ray() == doctest::Approx(3.5));
    // Gone on tick 9,701.
    stepTo(w, 9701);
    CHECK(fireCloud(w) != nullptr);
    w.step();
    CHECK(fireCloud(w) == nullptr);
}

TEST_CASE("T-FIRE-6: the cloud cap counts and removes only non-fire clouds") {
    auto r = rig({b0("house")});
    World& w = *r->world;
    WorldTestAccess::addFirePoints(w, 0, 60);
    w.step();
    REQUIRE(fireCloud(w) != nullptr);
    const auto cap = static_cast<std::uint32_t>(tables().combat->smoke.maxClouds);
    REQUIRE(cap == 128u);
    for (std::uint32_t k = 0; k < cap; ++k)
        WorldTestAccess::addCloud(w, SmokeSource::Grenade, {10, std::int32_t(k % 100)}, w.tick() + 1);
    CHECK(WorldTestAccess::cloudCount(w) == cap + 1);
    REQUIRE(WorldTestAccess::clouds(w)[1].source == SmokeSource::Grenade);
    const std::uint32_t firstGrenade = WorldTestAccess::clouds(w)[1].id;
    WorldTestAccess::addCloud(w, SmokeSource::Grenade, {20, 20}, w.tick() + 1);
    CHECK(WorldTestAccess::cloudCount(w) == cap + 1);
    CHECK(fireCloud(w) != nullptr);
    const auto& cl = WorldTestAccess::clouds(w);
    CHECK(std::none_of(cl.begin(), cl.end(), [&](const SmokeCloud& k) { return k.id == firstGrenade; }));
}

TEST_CASE("T-FIRE-7: spread at the fall") {
    const MapBuilding barn = b0("barn");
    const auto b1 = [](std::vector<MapPoint> p) { return building(std::move(p), Scalar(3.5), "shed", "b1"); };
    const auto b2 = [](std::vector<MapPoint> p) { return building(std::move(p), 7, "house", "b2"); };
    const std::vector<MapPoint> shed = {{124, 100}, {134, 100}, {134, 108}, {124, 108}};
    const std::vector<MapPoint> house = {{100, 118}, {110, 118}, {110, 126}, {100, 126}};
    // B0 lit by hook F 20 on tick 100; the BuildingFire events of its fall tick, 2,500.
    const auto atFall = [](std::vector<MapBuilding> bs, const std::function<void(World&)>& before = {}) {
        auto r = rig(std::move(bs));
        World& w = *r->world;
        FireLog log;
        stepTo(w, 100);
        WorldTestAccess::addFirePoints(w, 0, 20);
        if (before) before(w);
        stepTo(w, 2501, &log);
        FireLog at;
        for (const FireEv& e : log)
            if (std::get<0>(e) == 2500) at.push_back(e);
        return at;
    };
    SUBCASE("B1 (gap 4) lights, B2 (gap 6) does not; B1's own fall lights nothing") {
        auto r = rig({barn, b1(shed), b2(house)});
        World& w = *r->world;
        CHECK(w.fireNeighbours(0) == std::vector<std::uint32_t>{1});
        CHECK(w.fireNeighbours(1) == std::vector<std::uint32_t>{0});
        CHECK(w.fireNeighbours(2) ==
              std::vector<std::uint32_t>{0}); // one-way: B0's spread_m 12 >= 6, B2's 4 < 6
        FireLog log;
        stepTo(w, 100);
        WorldTestAccess::addFirePoints(w, 0, 20);
        stepTo(w, 4000, &log);
        CHECK(log == FireLog{{100, 0, 1, -1},
                             {300, 0, 2, -1},
                             {2500, 0, 3, -1},
                             {2500, 1, 1, 0},
                             {2700, 1, 2, -1},
                             {3700, 1, 3, -1}});
        CHECK(w.buildingFireCause(1) == 0);
        CHECK(w.buildingFireTick(1) == 2500);
        CHECK(w.buildingFireTick(2) == -1);
    }
    SUBCASE("B2 at y 116-124 (gap 4) lights too") {
        CHECK(atFall({barn, b1(shed), b2({{100, 116}, {110, 116}, {110, 124}, {100, 124}})}) ==
              FireLog{{2500, 0, 3, -1}, {2500, 1, 1, 0}, {2500, 2, 1, 0}});
    }
    SUBCASE("gap 12 point to edge lights (vertex to vertex 12.17); gap 13 does not") {
        CHECK(atFall({barn, b1({{132, 102}, {142, 102}, {142, 110}, {132, 110}})}) ==
              FireLog{{2500, 0, 3, -1}, {2500, 1, 1, 0}});
        CHECK(atFall({barn, b1({{133, 100}, {143, 100}, {143, 108}, {133, 108}})}) ==
              FireLog{{2500, 0, 3, -1}});
    }
    SUBCASE("B1 ruined before the fall is not lit") {
        CHECK(atFall({barn, b1(shed)}, [](World& w) {
                  WorldTestAccess::addBuildingDamage(w, 1, 60, 0, weapon("mortar_81"));
              }) == FireLog{{2500, 0, 3, -1}});
    }
}

TEST_CASE("T-FIRE-8: after the fall the roof no longer halves a roof burst") {
    const MapBuilding b3 = b0("house", Scalar(3.5));
    const std::uint32_t mortar = weapon("mortar_81");
    // B3 has one storey: SP 60, so state 2 is D 24 (the fall's ceil(40 x 60 / 100)). Control: D 24 by hook
    // P, not burnt.
    auto c = rig({b3});
    World& wc = *c->world;
    const std::uint32_t fc = spawnFirer(wc);
    WorldTestAccess::addBuildingDamage(wc, 0, 24, fc, mortar);
    wc.step();
    REQUIRE(wc.buildingState(0) == 2);
    const std::uint32_t mc = manAt(wc, 0, {55, 55}, 0);
    REQUIRE(wc.roofState(0, {55, 53}) == 0);
    const Scalar control = WorldTestAccess::blastChance(wc, mc, mortar, {111, 107});
    // Burnt: lit by hook F, D 24 from the fall, the same man after stage 4.
    auto b = rig({b3});
    World& wb = *b->world;
    spawnFirer(wb);
    WorldTestAccess::addFirePoints(wb, 0, 60);
    stepTo(wb, 9800);
    REQUIRE(wb.buildingFireStage(0) == 4);
    REQUIRE(wb.buildingDamage(0) == 24);
    REQUIRE(wb.buildingState(0) == 2);
    const std::uint32_t mb = manAt(wb, 0, {55, 55}, 0);
    REQUIRE(wb.roofState(0, {55, 53}) == 0);
    const Scalar burnt = WorldTestAccess::blastChance(wb, mb, mortar, {111, 107});
    CHECK(control > Scalar(0));
    CHECK(burnt == doctest::Approx(2 * control).epsilon(1e-5));
    // From stage 3 on, not before.
    auto e = rig({b3});
    World& we = *e->world;
    const std::uint32_t fe = spawnFirer(we);
    WorldTestAccess::addBuildingDamage(we, 0, 24, fe, mortar);
    WorldTestAccess::addFirePoints(we, 0, 60);
    const Tick t0 = we.tick();
    const std::uint32_t me = manAt(we, 0, {55, 55}, 0);
    stepTo(we, t0 + 4800);
    REQUIRE(we.buildingFireStage(0) == 3);
    CHECK(WorldTestAccess::blastChance(we, me, mortar, {111, 107}) == doctest::Approx(burnt).epsilon(1e-5));
    auto e2 = rig({b3});
    World& we2 = *e2->world;
    const std::uint32_t fe2 = spawnFirer(we2);
    WorldTestAccess::addBuildingDamage(we2, 0, 24, fe2, mortar);
    WorldTestAccess::addFirePoints(we2, 0, 60);
    const Tick t2 = we2.tick();
    const std::uint32_t me2 = manAt(we2, 0, {55, 55}, 0);
    stepTo(we2, t2 + 4799);
    REQUIRE(we2.buildingFireStage(0) == 2);
    CHECK(WorldTestAccess::blastChance(we2, me2, mortar, {111, 107}) ==
          doctest::Approx(control).epsilon(1e-5));
}

TEST_CASE("T-FIRE-9: ignition and the damage step on the same tick") {
    SUBCASE("house at F 56: one howitzer_155 lights it and takes it to state 1, BuildingFire first") {
        auto r = rig({b0("house")});
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::addFirePoints(w, 0, 56);
        w.step();
        REQUIRE(w.buildingFireTick(0) == -1);
        impact(w, f, "howitzer_155", {111, 107});
        CHECK(w.buildingFirePoints(0) == 101);
        CHECK(w.buildingDamage(0) == 45);
        std::vector<CombatEventType> seen;
        for (const CombatEvent& e : w.events())
            if (e.type == CombatEventType::BuildingFire || e.type == CombatEventType::BuildingDamaged)
                seen.push_back(e.type);
        CHECK(seen ==
              std::vector<CombatEventType>{CombatEventType::BuildingFire, CombatEventType::BuildingDamaged});
        CHECK(w.buildingState(0) == 1);
        CHECK(w.buildingFireStage(0) == 1);
    }
    SUBCASE("shed lit and ruined on one tick: the cloud runs, the stages still come") {
        auto r = rig({b0("shed")});
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::addBuildingDamage(w, 0, 119, f, weapon("mortar_81"));
        WorldTestAccess::addFirePoints(w, 0, 15);
        w.step();
        REQUIRE(w.buildingState(0) == 3);
        REQUIRE(w.buildingFireTick(0) == -1);
        WorldTestAccess::directBlast(w, f, weapon("cannon_120"), {111, 107}, kNoSoldier);
        const Tick t = w.tick();
        FireLog log;
        stepLog(w, log);
        CHECK(w.buildingFirePoints(0) == 35);
        CHECK(w.buildingState(0) == 4);
        CHECK(log == FireLog{{t, 0, 1, -1}});
        REQUIRE(fireCloud(w) != nullptr);
        CHECK(fireCloud(w)->lifeTicks == 4800);
        stepTo(w, t + 4801, &log);
        CHECK(log == FireLog{{t, 0, 1, -1}, {t + 200, 0, 2, -1}, {t + 1200, 0, 3, -1}, {t + 4800, 0, 4, -1}});
        CHECK(w.buildingDamage(0) == 120);
    }
}

TEST_CASE("T-FIRE-10: the fire state is hashed, saved and replayed") {
    // Commands only (so fromReplay can rebuild it): a mortar team shells B0 (a barn) until it burns.
    auto r = rig({b0("barn"),
                  building({{124, 100}, {134, 100}, {134, 108}, {124, 108}}, Scalar(3.5), "shed", "b1"),
                  building({{200, 20}, {210, 20}, {210, 30}, {200, 30}}, 7, "shop", "b2")});
    World& w = *r->world;
    w.submit(spawn(0, {111, 240}, 0, 0, unit("psa_mortar_team")));
    w.step();
    for (int k = 0; k < 40 && w.buildingFireTick(0) < 0; ++k) {
        w.submit({.tick = w.tick(),
                  .player = 0,
                  .type = CommandType::FireMission,
                  .squad = 0,
                  .target = {110, 106}});
        for (int j = 0; j < 400 && w.buildingFireTick(0) < 0; ++j) {
            w.step();
            if (hadEvent(w, CombatEventType::FireMissionComplete, 0)) break;
        }
    }
    REQUIRE(w.buildingOnFire(0));
    const Tick lit = w.buildingFireTick(0);
    stepTo(w, lit + 1000); // stage 2: B1 not lit yet
    // Each of F, t_i and cause is in the hash (on a copy through the snapshot).
    const std::uint64_t h = w.stateHash();
    const auto bumped = [&](std::int32_t points, std::int32_t tick, std::int32_t cause) {
        auto copy = World::loadSnapshot(w.saveSnapshot(), r->config);
        REQUIRE(copy);
        WorldTestAccess::setFire(*copy, 1, points, tick, cause);
        return copy->stateHash();
    };
    const std::int32_t f1 = w.buildingFirePoints(1); // stray bombs may have landed in B1
    REQUIRE(w.buildingFireTick(1) == -1);
    CHECK(bumped(f1, -1, -1) == h);
    CHECK(bumped(f1 + 1, -1, -1) != h);
    CHECK(bumped(f1, 5, -1) != h);
    CHECK(bumped(f1, 5, 0) != bumped(f1, 5, -1));
    // A save mid-fire reloads to the same stage ticks and cloud.
    auto loaded = World::loadSnapshot(w.saveSnapshot(), r->config);
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == h);
    FireLog a, b;
    stepTo(w, lit + 13000, &a);
    stepTo(*loaded, lit + 13000, &b);
    CHECK(a == b);
    CHECK(a.size() >= 4u); // B0's fall, B1 lit by it, and on
    CHECK(w.buildingFireCause(1) == 0);
    CHECK(w.stateHash() == loaded->stateHash());
    // fromReplay matches.
    const World replayed = World::fromReplay(w.replay(), w.tick(), r->config);
    CHECK(replayed.stateHash() == w.stateHash());
    // A snapshot whose fire state the rules cannot reach is refused, each invariant on its own.
    const auto refused = [&](std::uint32_t b, std::int32_t points, std::int32_t tick, std::int32_t cause) {
        auto bad = World::loadSnapshot(w.saveSnapshot(), r->config);
        REQUIRE(bad);
        WorldTestAccess::setFire(*bad, b, points, tick, cause);
        return !World::loadSnapshot(bad->saveSnapshot(), r->config).has_value();
    };
    const std::int32_t now = std::int32_t(w.tick());
    const std::int32_t t0 = w.buildingFireTick(0), t1 = w.buildingFireTick(1);
    REQUIRE(t1 > t0);
    CHECK_FALSE(refused(1, 5, t1, 0));                                    // as saved, with F 5: fine
    CHECK(refused(1, -1, t1, 0));                                         // F below 0
    CHECK(refused(1, tables().combat->destruction.maxPoints + 1, t1, 0)); // F above max_points
    CHECK(refused(1, 0, now, 0));                                         // t_i not before the saved tick
    CHECK(refused(1, 0, -2, -1));                                         // t_i below -1
    CHECK(refused(2, 0, 100, -1));                                        // lit, but a shop never burns
    CHECK(refused(1, 0, -1, 0));                                          // a cause while not lit
    CHECK(refused(1, 16, -1, -1)); // not lit at F >= ignite_points (16 for a shed)
    CHECK_FALSE(refused(1, 15, -1, -1));
    CHECK_FALSE(refused(2, 500, -1, -1)); // a shop holds any F
    CHECK(refused(1, 0, t1, 1));          // its own cause
    CHECK(refused(1, 0, t1, 3));          // no such building
    CHECK(refused(1, 0, t1, 2));          // a cause never lit
    CHECK(refused(0, 0, t0, 1));          // a cause lit after it
    // Changing one burn_s changes contentHash() (a deep copy: the shared tables keep 600).
    DataTables changed = tables();
    changed.combat->buildingFire.classes[1].burnS += 1;
    CHECK(changed.contentHash() != tables().contentHash());
    CHECK(tables().combat->buildingFire.classes[1].burnS == 600);
}

TEST_CASE("T-FIRE-11: map 01's fire classes, clouds and neighbours") {
    const std::string dir = std::string(CONTENTION_DATA_DIR) + "/maps/greybox_01/";
    const MapLoadResult map = loadMapFile(dir + "map.json", tables().terrain, &tables().combat->destruction,
                                          &*tables().constructions);
    for (const auto& e : map.errors)
        MESSAGE(e);
    REQUIRE(map.ok());
    const WorldConfig config{
        .seed = 1, .data = &tables(), .grid = &map.map->grid, .buildings = &map.map->buildings};
    struct Row {
        FireClass cls;
        CellXY centre;
        std::uint32_t rc;
    };
    // Research 49 §5 (building-fire.md 13), in file order: farmhouse, farm_barn, farm_shed, village_house_1,
    // village_house_2, village_church, village_house_3, village_house_4, village_shop, village_house_5,
    // village_workshop, village_cottage, village_barn, field_barn_e, field_barn_n.
    const std::vector<Row> want = {
        {FireClass::Shell, {92, 200}, 7},   {FireClass::Upper, {110, 185}, 10},
        {FireClass::Whole, {92, 183}, 6},   {FireClass::Shell, {244, 233}, 8},
        {FireClass::Shell, {244, 246}, 8},  {FireClass::Shell, {239, 264}, 11},
        {FireClass::Shell, {244, 281}, 8},  {FireClass::Shell, {268, 236}, 8},
        {FireClass::None, {267, 250}, 0},   {FireClass::Shell, {269, 265}, 9},
        {FireClass::Shell, {269, 284}, 10}, {FireClass::Shell, {224, 284}, 6},
        {FireClass::Upper, {281, 270}, 6},  {FireClass::Upper, {403, 252}, 6},
        {FireClass::Upper, {273, 387}, 6},
    };
    const auto& bs = map.map->buildings;
    REQUIRE(bs.size() == want.size());
    // Every building given 10,000 fire points at once: each that burns lights with its own cloud.
    World w(config);
    REQUIRE(w.fireOn());
    for (std::uint32_t b = 0; b < bs.size(); ++b)
        WorldTestAccess::addFirePoints(w, b, 10000);
    w.step();
    std::vector<const SmokeCloud*> clouds;
    for (const SmokeCloud& k : WorldTestAccess::clouds(w))
        if (k.source == SmokeSource::Fire) clouds.push_back(&k);
    std::size_t next = 0;
    for (std::uint32_t b = 0; b < bs.size(); ++b) {
        CAPTURE(bs[b].id);
        CHECK(w.buildingFireClass(b) == int(want[b].cls));
        CHECK(w.fireNeighbours(b) ==
              (b == 9 ? std::vector<std::uint32_t>{12} : std::vector<std::uint32_t>{}));
        if (want[b].cls == FireClass::None) {
            CHECK(w.buildingFireTick(b) == -1);
            continue;
        }
        REQUIRE(next < clouds.size());
        CHECK(clouds[next]->centre == want[b].centre);
        CHECK(clouds[next]->rc == want[b].rc);
        ++next;
    }
    CHECK(clouds.size() == want.size() - 1);
}
