// Construction records (#712; docs/design/construction.md): the loader of data/constructions.json, the map's
// `construction` key, the slot wall (5.1), the cover cap (5.2), points per hit (5.3) and the hash (5.6).
// T-CON-1 to 7 are the design's acceptance tests (12); T-CON-8 (the slice soak) is a report, not a test.
//
// Unless stated (buildings.md 15): a 128 x 128 grid, open terrain, B0 = the polygon [[100,100],[120,100],
// [120,112],[100,112]] height 7 (cells x 50..59, y 50..55; 2 floors, SP 120), combat rules and
// constructions.json as shipped, B0 of kind house with the construction a test names.

#include <doctest/doctest.h>

#include <algorithm>
#include <array>
#include <cstdint>
#include <iterator>
#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "simcore/commander.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

// The shipped data plus test units: test_dummy (one unarmed soldier, 1,000,000 hp) and one soldier per
// fast weapon (the weapon of the same name, 1,200 rounds a minute: one shot a tick).
DataTables makeTables(bool withConstructions) {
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
    for (const char* w : {"rifle_556", "gpmg_762", "hmg_127"}) {
        WeaponDef fast = d.weapons[*d.weaponIndex(w)];
        fast.id = std::string("fast_") + w;
        fast.roundsPerMinute = 1200;
        d.weapons.push_back(fast);
        for (const auto& [id, row] : std::vector(d.combat->destruction.matrix))
            if (id == w)
                d.combat->destruction.matrix.emplace_back(fast.id, row); // the clone wears like the original
        u.id = "test_" + fast.id;
        u.weapons = {static_cast<std::uint32_t>(d.weapons.size() - 1)};
        d.units.push_back(u);
    }
    if (!withConstructions) d.constructions.reset();
    return d;
}

const DataTables& tables() {
    static const DataTables t = makeTables(true);
    return t;
}

const DataTables& tablesWithoutFile() {
    static const DataTables t = makeTables(false);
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

MapConstruction key(std::string walls, std::optional<std::string> upper = std::nullopt,
                    std::optional<Scalar> from = std::nullopt) {
    return {.walls = std::move(walls), .upperWalls = std::move(upper), .upperFromM = from};
}

MapBuilding b0(std::optional<MapConstruction> c = std::nullopt, std::string kind = "house") {
    return {.id = "b0",
            .kind = std::move(kind),
            .heightM = 7,
            .polygon = {{100, 100}, {120, 100}, {120, 112}, {100, 112}},
            .construction = std::move(c)};
}

struct Rig {
    GameplayGrid grid;
    std::vector<MapBuilding> buildings;
    std::vector<std::int32_t> damage;
    std::unique_ptr<World> world;
    WorldConfig config;
};

struct RigOptions {
    std::optional<MapConstruction> construction;
    std::int32_t damage = 0;
    const DataTables* data = &tables();
    std::string kind = "house";
};

std::unique_ptr<Rig> rig(RigOptions o = {}) {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    std::vector<MapBuilding> buildings = {b0(o.construction, o.kind)};
    for (const CellXY c : polygonCells(buildings[0].polygon, 128))
        g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    g->rebuildCosts(openRules());
    auto r = std::make_unique<Rig>(Rig{*g, std::move(buildings), {o.damage}, nullptr, {}});
    r->config = {.seed = 7, .data = o.data, .grid = &r->grid, .buildings = &r->buildings};
    if (o.damage > 0) r->config.buildingDamage = &r->damage;
    r->world = std::make_unique<World>(r->config);
    return r;
}

Command spawn(PlayerId p, Vec2 at, std::uint32_t count, Tick t, std::uint32_t unitType) {
    return {.tick = t,
            .player = p,
            .type = CommandType::SpawnSquad,
            .target = at,
            .count = count,
            .unitType = unitType};
}

bool hadEvent(const World& w, CombatEventType type, std::uint32_t squad) {
    return std::any_of(w.events().begin(), w.events().end(),
                       [&](const CombatEvent& e) { return e.type == type && e.squad == squad; });
}

// T-BLD-2's man: a test_dummy placed at (111, 79) and ordered into B0; he takes slot (55, 55).
std::uint32_t garrisonOneMan(World& w) {
    w.submit(spawn(0, {111, 79}, 1, w.tick(), unit("test_dummy")));
    w.step();
    const auto i = static_cast<std::uint32_t>(w.soldierCount() - 1);
    WorldTestAccess::place(w, i, {111, 79});
    w.submit({.tick = w.tick(),
              .player = 0,
              .type = CommandType::Garrison,
              .squad = w.soldierSquad(i),
              .target = {110, 106}});
    for (std::uint32_t k = 0; k < 1500; ++k) {
        w.step();
        if (hadEvent(w, CombatEventType::GarrisonEntered, w.soldierSquad(i))) return i;
    }
    FAIL("squad never garrisoned");
    return i;
}

std::uint32_t spawnFirer(World& w) {
    w.submit(spawn(1, {240, 240}, 0, w.tick(), unit("test_dummy")));
    w.step();
    return static_cast<std::uint32_t>(w.soldierCount() - 1);
}

// T-BLD-5's tally with `shooter` (a fast weapon's unit) 4 m north of the T-BLD-2 man: shots, shots that
// passed the cover roll as Hit (`struck` of them struck the building) and as CoverHit.
struct Tally {
    long shots = 0, hits = 0, struckHits = 0,
         coverHits = 0; // struckHits: points the building took (1 a round)
    std::int32_t floor = -1;
    std::int32_t damage = 0;
    double coverShare() const { return double(coverHits) / double(hits + coverHits); }
    double struckShare() const { return double(struckHits) / double(hits); }
};

Tally fire(RigOptions o, const char* shooterUnit, long shots, bool damaged = false) {
    auto r = rig(std::move(o));
    World& w = *r->world;
    const std::uint32_t man = garrisonOneMan(w);
    REQUIRE(w.soldierSlot(man));
    Tally t;
    t.floor = w.soldierSlot(man)->floor;
    w.submit(spawn(1, {111, 115}, 0, w.tick(), unit(shooterUnit)));
    w.step();
    const auto shooter = static_cast<std::uint32_t>(w.soldierCount() - 1);
    for (long k = 0; k < 10 * shots && t.shots < shots; ++k) {
        WorldTestAccess::place(w, shooter, {111, 115});
        WorldTestAccess::setSuppression(w, man, 0, SuppressionState::None, kNeverTick, std::nullopt);
        // A man inside has no struck cell, so a struck round that goes through is seen in D(b): one point a
        // round from these weapons (matrix 1 x 100 or 150 %), read each step and put back (faces too: a holed
        // face would change the row) so the building never changes state under the tally.
        if (damaged) WorldTestAccess::clearBuildingDamage(w, 0);
        w.step();
        if (damaged) t.struckHits += w.buildingDamage(0);
        for (const CombatEvent& e : w.events()) {
            if (e.shooter != shooter) continue;
            t.shots += e.type == CombatEventType::Shot;
            t.hits += e.type == CombatEventType::Hit;
            t.coverHits += e.type == CombatEventType::CoverHit;
        }
    }
    REQUIRE(t.shots >= shots);
    t.damage = damaged ? 0 : w.buildingDamage(0);
    return t;
}

std::string mapText(const std::string& building) {
    return R"({"version": 1, "id": "t", "name": "T", "doc": "", "size_m": 128, "default_terrain": "open",
              "terrain": [], "relief": [], "features": [)" +
           building + "]}";
}

std::string houseWith(const std::string& construction) {
    return R"({"id": "h1", "type": "building", "kind": "house", "height_m": 7,
               "polygon": [[18, 30], [24, 30], [24, 34], [18, 34]])" +
           (construction.empty() ? "" : R"(, "construction": )" + construction) + "}";
}

} // namespace

TEST_CASE("T-CON-1: the file loads; each bad map key fails naming the building and the key") {
    const ConstructionRules& k = *tables().constructions;
    CHECK(k.aimHeightM == Scalar(1));
    CHECK(k.walls.size() == 8);
    const auto brick = k.wallIndex("brick_380");
    REQUIRE(brick);
    CHECK(k.walls[*brick].blockChance == Scalar(0.6));
    CHECK(k.walls[*brick].stopsPen == 2);
    CHECK(k.walls[*brick].pointsPct == std::array<std::int32_t, kWallGroupCount>{100, 100, 100, 100});
    CHECK_FALSE(k.walls[*k.wallIndex("fieldstone_600")].hasSim);
    REQUIRE(k.defaultFor("barn"));
    CHECK(k.defaultFor("barn")->upperWalls == k.wallIndex("boards_on_frame"));
    CHECK(k.defaultFor("barn")->upperFromM == Scalar(2.5));
    CHECK(k.defaultFor("castle") == nullptr);

    const auto load = [&](const std::string& construction) {
        return parseMapJson(mapText(houseWith(construction)), "t.json", tables().terrain, nullptr, &k);
    };
    const auto errorsOf = [&](const std::string& construction) {
        const MapLoadResult r = load(construction);
        CHECK_FALSE(r.ok());
        std::string all;
        for (const std::string& e : r.errors)
            all += e + "\n";
        return all;
    };
    CHECK(load(R"({"walls": "brick_250", "roof": "pantile_on_timber"})").ok());
    CHECK(load("").ok()); // absent: defaults[kind]
    const std::string unknown = errorsOf(R"({"walls": "brick_999", "roof": "x"})");
    CHECK(unknown.find("construction.walls") != std::string::npos);
    CHECK(unknown.find("building 'h1'") != std::string::npos);
    CHECK(unknown.find("brick_999") != std::string::npos);
    const std::string noSim = errorsOf(R"({"walls": "fieldstone_600", "roof": "x"})");
    CHECK(noSim.find("construction.walls") != std::string::npos);
    CHECK(noSim.find("no sim block") != std::string::npos);
    const std::string noFrom =
        errorsOf(R"({"walls": "brick_250", "upper_walls": "boards_on_frame", "roof": "x"})");
    CHECK(noFrom.find("construction.upper_walls") != std::string::npos);
    CHECK(noFrom.find("upper_from_m") != std::string::npos);
    ConstructionRules noHouse = k;
    std::erase_if(noHouse.defaults, [](const auto& d) { return d.first == "house"; });
    const MapLoadResult noDefault =
        parseMapJson(mapText(houseWith("")), "t.json", tables().terrain, nullptr, &noHouse);
    REQUIRE_FALSE(noDefault.ok());
    CHECK(noDefault.errors[0].find("building 'h1'") != std::string::npos);
    CHECK(noDefault.errors[0].find("'house'") != std::string::npos);

    SUBCASE("the key is read as written; without the table it is not checked") {
        const MapLoadResult r = parseMapJson(
            mapText(
                houseWith(R"({"walls": "nonsense", "upper_walls": "x", "upper_from_m": 2.5, "roof": "r"})")),
            "t.json", tables().terrain);
        REQUIRE(r.ok());
        REQUIRE(r.map->buildings[0].construction);
        const MapConstruction& c = *r.map->buildings[0].construction;
        CHECK(c.walls == "nonsense");
        CHECK(c.upperWalls == "x");
        CHECK(c.upperFromM == Scalar(2.5));
        CHECK_FALSE(
            parseMapJson(mapText(houseWith("")), "t.json", tables().terrain).map->buildings[0].construction);
    }
    SUBCASE("the file itself: a wall number out of range, a default naming a wall without sim") {
        DataLoadResult r;
        parseConstructionsJson(
            R"({"aim_height_m": 1.0, "walls": {"a": {"sim": {"block_chance": 1.5, "stops_pen": 2,
                "points_pct": {"bullet": 100, "shaped": 100, "blast": 100, "charge": 100}}}, "b": {}},
                "defaults": {"house": {"walls": "b"}}})",
            "c.json", r);
        REQUIRE(r.errors.size() == 2);
        CHECK(r.errors[0].find("walls.a.sim.block_chance") != std::string::npos);
        CHECK(r.errors[1].find("defaults.house") != std::string::npos);
        CHECK_FALSE(r.tables.constructions);
    }
}

TEST_CASE("T-CON-1: without the file, a construction key changes nothing") {
    const auto run = [](std::optional<MapConstruction> c) {
        auto r = rig({.construction = std::move(c), .data = &tablesWithoutFile()});
        World& w = *r->world;
        const std::uint32_t man = garrisonOneMan(w);
        w.submit(spawn(1, {111, 115}, 0, w.tick(), unit("test_fast_rifle_556")));
        for (int k = 0; k < 600; ++k) {
            WorldTestAccess::setSuppression(w, man, 0, SuppressionState::None, kNeverTick, std::nullopt);
            w.step();
        }
        return w.stateHash();
    };
    const std::uint64_t plain = run(std::nullopt);
    CHECK(run(key("boards_on_frame")) == plain);
    CHECK(run(key("nonsense")) == plain);
    auto r = rig({.construction = key("boards_on_frame"), .data = &tablesWithoutFile()});
    CHECK_FALSE(r->world->buildingWall(0, 0));
    CHECK_FALSE(r->world->buildingStructureWall(0));
}

TEST_CASE("T-CON-1: a World refuses a map whose building the table cannot resolve") {
    std::string error;
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    std::vector<MapBuilding> buildings = {b0(key("brick_999"))};
    WorldConfig c{.seed = 1, .data = &tables(), .grid = &*g, .buildings = &buildings};
    CHECK_FALSE(World::create(c, &error));
    CHECK(error.find("b0") != std::string::npos);
    CHECK(error.find("construction.walls") != std::string::npos);
    buildings[0].construction = key("brick_250");
    CHECK(World::create(c, &error));
}

TEST_CASE("T-CON-1: a malformed key loaded without the table is refused by a World that has it") {
    // The map loader keeps a key it cannot read (it is not checked without the table); a World with the table
    // must not quietly read defaults[kind] in its place.
    struct Bad {
        const char* construction;
        const char* where;
    };
    for (const Bad& bad :
         {Bad{R"({"walls": "brick_250", "upper_from_m": "high", "roof": "r"})", "construction.upper_from_m"},
          Bad{R"({"walls": 5, "roof": "r"})", "construction.walls"},
          Bad{R"({"roof": "r"})", "construction.walls"},
          Bad{R"({"walls": "brick_250", "upper_walls": 7, "upper_from_m": 2.5, "roof": "r"})",
              "construction.upper_walls"},
          Bad{"3", "construction:"}}) {
        CAPTURE(bad.construction);
        MapLoadResult r = parseMapJson(mapText(houseWith(bad.construction)), "t.json", tables().terrain);
        REQUIRE(r.ok());
        REQUIRE(r.map->buildings[0].construction);
        CHECK_FALSE(r.map->buildings[0].construction->malformed.empty());
        std::string error;
        const WorldConfig config{
            .seed = 1, .data = &tables(), .grid = &r.map->grid, .buildings = &r.map->buildings};
        CHECK_FALSE(World::create(config, &error));
        CHECK(error.find("building 'h1'") != std::string::npos);
        CHECK(error.find(bad.where) != std::string::npos);
        // With the table at load time it is a map error naming the same key.
        const MapLoadResult checked = parseMapJson(mapText(houseWith(bad.construction)), "t.json",
                                                   tables().terrain, nullptr, &*tables().constructions);
        REQUIRE_FALSE(checked.ok());
        CHECK(checked.errors[0].find(bad.where) != std::string::npos);
    }
}

TEST_CASE("T-CON-2: courses: the wall a floor reads") {
    const auto walls = [](std::optional<MapConstruction> c) {
        auto r = rig({.construction = std::move(c)});
        const World& w = *r->world;
        std::vector<std::string> out;
        for (std::int32_t f = 0; f < 2; ++f) {
            const auto id = w.buildingWall(0, f);
            out.push_back(id ? std::string(w.wallId(*id)) : "none");
        }
        const auto s = w.buildingStructureWall(0);
        out.push_back(s ? std::string(w.wallId(*s)) : "none");
        CHECK_FALSE(w.buildingWall(0, 2)); // a floor B0 does not have
        CHECK_FALSE(w.buildingWall(0, -1));
        return out;
    };
    using V = std::vector<std::string>;
    CHECK(walls(key("brick_250", "boards_on_frame", Scalar(2.5))) ==
          V{"brick_250", "boards_on_frame", "brick_250"});
    CHECK(walls(key("brick_250", "boards_on_frame", Scalar(4.5))) ==
          V{"brick_250", "boards_on_frame", "brick_250"});
    CHECK(walls(key("brick_250", "boards_on_frame", Scalar(4.6))) ==
          V{"brick_250", "brick_250", "brick_250"});
    CHECK(walls(key("brick_250", "boards_on_frame", Scalar(0.5))) ==
          V{"boards_on_frame", "boards_on_frame", "boards_on_frame"});
    CHECK(walls(key("brick_600")) == V{"brick_600", "brick_600", "brick_600"});
    CHECK(walls(std::nullopt) == V{"brick_380", "brick_380", "brick_380"}); // defaults[house]
    CHECK(walls(std::nullopt) == walls(key("brick_380")));
}

TEST_CASE("T-CON-3: cover: the slot wall caps block_chance and sets block_pen") {
    constexpr long kShots = 20000;
    const MapConstruction barn = key("brick_250", "boards_on_frame", Scalar(2.5));
    SUBCASE("brick_380, the rifle: 0.6 of the rounds that reach him strike, as built") {
        const Tally t = fire({.construction = key("brick_380")}, "test_fast_rifle_556", kShots);
        CHECK(t.floor == 1);
        CHECK(t.coverShare() == doctest::Approx(0.6).epsilon(0.02 / 0.6));
        // No construction key at all (defaults[house] = brick_380) is the same.
        const Tally d = fire({}, "test_fast_rifle_556", kShots);
        CHECK(d.coverHits == t.coverHits);
        CHECK(d.hits == t.hits);
    }
    SUBCASE("boards on his floor: no round is struck, 0.3473 x 0.4 of the shots hit") {
        const Tally t = fire({.construction = barn}, "test_fast_rifle_556", kShots);
        CHECK(t.floor == 1);
        CHECK(t.coverHits == 0);
        CHECK(t.struckHits == 0);
        CHECK(double(t.hits) / double(t.shots) == doctest::Approx(0.3473 * 0.4).epsilon(0.01 / 0.1389));
        CHECK(t.damage == 0);
    }
    SUBCASE("brick_250 below the boards: the same man on floor 0 (state 2) is behind brick") {
        // Damage 48 = state 2: one floor, so the man is on floor 0 and reads brick_250 (row block 0.5).
        const Tally t = fire({.construction = barn, .damage = 48}, "test_fast_rifle_556", kShots);
        CHECK(t.floor == 0);
        CHECK(t.coverShare() == doctest::Approx(0.5).epsilon(0.02 / 0.5));
    }
    SUBCASE("state 2 row 0.5: boards cap it to 0, brick_380 keeps it") {
        const Tally boards =
            fire({.construction = key("boards_on_frame"), .damage = 48}, "test_fast_rifle_556", kShots);
        CHECK(boards.floor == 0);
        CHECK(boards.coverHits == 0);
        const Tally brick =
            fire({.construction = key("brick_380"), .damage = 48}, "test_fast_rifle_556", kShots);
        CHECK(brick.coverShare() == doctest::Approx(0.5).epsilon(0.02 / 0.5));
    }
    SUBCASE("block_200: the rifle is stopped, the GPMG and the HMG are struck and go through") {
        const Tally rifle = fire({.construction = key("block_200")}, "test_fast_rifle_556", kShots);
        CHECK(rifle.coverShare() == doctest::Approx(0.6).epsilon(0.02 / 0.6));
        // The GPMG (pen 1 > stops_pen 0) is never stopped. Its building points are 0 (matrix), so its strikes
        // are seen with the HMG (pen 3): 0.6 of the rounds that reach him struck, none stopped.
        const Tally gpmg = fire({.construction = key("block_200")}, "test_fast_gpmg_762", kShots);
        CHECK(gpmg.coverHits == 0);
        CHECK(gpmg.hits > 0);
        const Tally hmg = fire({.construction = key("block_200")}, "test_fast_hmg_127", kShots, true);
        CHECK(hmg.coverHits == 0);
        CHECK(hmg.struckShare() == doctest::Approx(0.6).epsilon(0.02 / 0.6));
    }
    SUBCASE("brick_600 stops the HMG; brick_380 lets it through") {
        const Tally thick = fire({.construction = key("brick_600")}, "test_fast_hmg_127", kShots);
        CHECK(thick.coverShare() == doctest::Approx(0.6).epsilon(0.02 / 0.6));
        const Tally thin = fire({.construction = key("brick_380")}, "test_fast_hmg_127", kShots, true);
        CHECK(thin.coverHits == 0);
        CHECK(thin.struckShare() == doctest::Approx(0.6).epsilon(0.02 / 0.6));
    }
}

TEST_CASE("T-CON-3: the row's other numbers stay the row's") {
    // hit_mult, supp_mult, recovery_mult are the state's; only block_chance (a cap) and block_pen (set) move.
    for (const std::int32_t damage : {0, 48}) {
        auto plain = rig({.damage = damage});
        auto boards = rig({.construction = key("boards_on_frame"), .damage = damage});
        auto church = rig({.construction = key("brick_600"), .damage = damage});
        const std::uint32_t a = garrisonOneMan(*plain->world), b = garrisonOneMan(*boards->world),
                            c = garrisonOneMan(*church->world);
        const CoverEffect p = WorldTestAccess::coverOf(*plain->world, a, {111, 115});
        const CoverEffect w = WorldTestAccess::coverOf(*boards->world, b, {111, 115});
        const CoverEffect k = WorldTestAccess::coverOf(*church->world, c, {111, 115});
        CAPTURE(damage);
        CHECK(w.hitMult == p.hitMult);
        CHECK(w.suppMult == p.suppMult);
        CHECK(w.recoveryMult == p.recoveryMult);
        CHECK(w.blockChance == 0);
        CHECK(w.blockPen == 0);
        CHECK(k.blockChance == p.blockChance);
        CHECK(k.blockPen == 3);
        CHECK(p.blockPen == 2);
    }
}

TEST_CASE("T-CON-4: points per hit") {
    struct Row {
        const char* wall;
        const char* weapon;
        std::int32_t after1, after5, state5;
    };
    const Row rows[] = {{"brick_380", "cannon_120", 20, 100, 3},
                        {"brick_250", "cannon_120", 25, 120, 4},
                        {"brick_600", "cannon_120", 12, 60, 2},
                        {"brick_600", "mortar_81", 4, 20, 1},
                        {"boards_on_frame", "mortar_81", 16, 80, 2}};
    for (const Row& row : rows) {
        CAPTURE(row.wall);
        CAPTURE(row.weapon);
        auto r = rig({.construction = key(row.wall)});
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        std::vector<std::int32_t> states;
        for (int k = 1; k <= 5; ++k) {
            WorldTestAccess::queueRound(w, f, weapon(row.weapon), {111, 107});
            w.step();
            if (k == 1) CHECK(w.buildingDamage(0) == row.after1);
            states.push_back(w.buildingState(0));
        }
        CHECK(w.buildingDamage(0) == row.after5);
        CHECK(w.buildingState(0) == row.state5);
        if (std::string(row.wall) == "brick_250") CHECK(states == std::vector<std::int32_t>{1, 2, 2, 3, 4});
        // The face nearest the impact took every impact's points, up to the face maximum
        // (destruction.md 8.1).
        std::int32_t mostFace = 0;
        for (std::uint32_t face = 0; face < w.buildingFaceCount(0); ++face)
            mostFace = std::max(mostFace, w.buildingFacePoints(0, face));
        CHECK(mostFace == std::min(5 * row.after1, tables().combat->destruction.maxPoints));
    }
    SUBCASE("breaching charges read the charge column of the structure wall") {
        struct ChargeRow {
            const char* wall;
            std::int32_t after1, after5;
        };
        for (const ChargeRow& row : {ChargeRow{"block_200", 60, 120}, ChargeRow{"boards_on_frame", 90, 120},
                                     ChargeRow{"brick_600", 60, 120}}) {
            CAPTURE(row.wall);
            auto r = rig({.construction = key(row.wall)});
            World& w = *r->world;
            w.submit(spawn(1, {240, 240}, 0, 0, unit("test_dummy")));
            w.step();
            for (int k = 1; k <= 5; ++k) {
                WorldTestAccess::setCharge(w, {55, 53}, 0);
                w.step();
                if (k == 1) CHECK(w.buildingDamage(0) == row.after1);
            }
            CHECK(w.buildingDamage(0) == row.after5);
            CHECK(w.buildingState(0) == 4);
        }
    }
    SUBCASE("a struck round reads the slot wall and its weapon group") {
        struct Struck {
            const char* wall;
            const char* weapon;
            std::int32_t points;
        };
        for (const Struck& s :
             {Struck{"block_200", "autocannon_30", 4}, Struck{"brick_250", "atgm_light", 12},
              Struck{"block_200", "atgm_light", 12}, /* bullet column 150 would give 15 */
              Struck{"brick_600", "hmg_127", 0}, Struck{"brick_380", "autocannon_30", 3}}) {
            CAPTURE(s.wall);
            CAPTURE(s.weapon);
            auto r = rig({.construction = key(s.wall)});
            World& w = *r->world;
            const std::uint32_t man = garrisonOneMan(w);
            const std::uint32_t f = spawnFirer(w);
            WorldTestAccess::strikeGarrison(w, f, man, weapon(s.weapon));
            CHECK(w.buildingDamage(0) == s.points);
            const std::uint32_t face = faceOfFacadeCell(w.buildingInfo(0), {55, 55});
            REQUIRE(face != kNoFace);
            CHECK(w.buildingFacePoints(0, face) == s.points);
        }
    }
    SUBCASE("an impact reads the structure wall (floor 0's), not the loft's") {
        // A barn (brick_250 to 2.5 m, boards above): cannon_120 is 20 x 125 % = 25, not 20 x 200 % = 40.
        auto r = rig({.construction = key("brick_250", "boards_on_frame", Scalar(2.5))});
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::queueRound(w, f, weapon("cannon_120"), {111, 107});
        w.step();
        CHECK(w.buildingDamage(0) == 25);
        // The farm shed's boards start at 0.6 m, below the aim height: its structure wall is the boards.
        auto shed = rig({.construction = key("brick_250", "boards_on_frame", Scalar(0.6))});
        const std::uint32_t g = spawnFirer(*shed->world);
        WorldTestAccess::queueRound(*shed->world, g, weapon("cannon_120"), {111, 107});
        shed->world->step();
        CHECK(shed->world->buildingDamage(0) == 40);
    }
    SUBCASE("a struck round on the loft reads the loft's wall") {
        // B0 as a barn: floor 0 brick_250, floor 1 boards. The man is on floor 1: boards, 200 % for a bullet.
        auto r = rig({.construction = key("brick_250", "boards_on_frame", Scalar(2.5))});
        World& w = *r->world;
        const std::uint32_t man = garrisonOneMan(w);
        REQUIRE(w.soldierSlot(man)->floor == 1);
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::strikeGarrison(w, f, man, weapon("autocannon_30"));
        CHECK(w.buildingDamage(0) == 6); // floor(3 x 200 / 100)
    }
}

namespace {

constexpr Tick kSliceTicks = 36000; // the slice's time limit (1,800 s)

// Map 01 and its slice scenario, loaded against `data` (the map's construction keys are checked when `data`
// has constructions.json).
struct Slice {
    MapLoadResult map;
    LoadedScenario scenario;
};

Slice loadSlice(const DataTables& data) {
    Slice out;
    const std::string dir = std::string(CONTENTION_DATA_DIR) + "/maps/greybox_01/";
    out.map = loadMapFile(dir + "map.json", data.terrain, &data.combat->destruction,
                          data.constructions ? &*data.constructions : nullptr);
    for (const auto& e : out.map.errors)
        MESSAGE(e);
    REQUIRE(out.map.ok());
    auto sc = loadScenarioFile(dir + "scenario_slice.json", data);
    for (const auto& e : sc.errors)
        MESSAGE(e);
    REQUIRE(sc.ok());
    out.scenario = *sc.scenario;
    return out;
}

WorldConfig sliceConfig(const Slice& s, const DataTables& data, std::uint64_t seed) {
    return {.seed = seed,
            .data = &data,
            .grid = &s.map.map->grid,
            .victory = &*s.scenario.victory,
            .sides = &s.scenario.sides,
            .buildings = &s.map.map->buildings};
}

} // namespace

TEST_CASE("T-CON-6: map 01's buildings read the walls the design names") {
    const Slice s = loadSlice(tables());
    World w(sliceConfig(s, tables(), 1));
    const auto index = [&](const char* id) {
        const auto& bs = s.map.map->buildings;
        for (std::uint32_t b = 0; b < bs.size(); ++b)
            if (bs[b].id == id) return b;
        FAIL("no building " << id);
        return 0u;
    };
    const auto wallOf = [&](std::uint32_t b, std::int32_t floor) {
        const auto id = w.buildingWall(b, floor);
        return id ? std::string(w.wallId(*id)) : std::string("none");
    };
    REQUIRE(w.buildingCount() == 15);
    const std::uint32_t barn = index("farm_barn"), shed = index("farm_shed"),
                        church = index("village_church"), workshop = index("village_workshop"),
                        vbarn = index("village_barn"), fbarnE = index("field_barn_e"),
                        fbarnN = index("field_barn_n");
    CHECK(wallOf(barn, 0) == "brick_250");
    CHECK(wallOf(barn, 1) == "boards_on_frame");
    CHECK(wallOf(shed, 0) == "boards_on_frame");
    REQUIRE(w.buildingInfo(church).floors == 3);
    for (std::int32_t f = 0; f < 3; ++f)
        CHECK(wallOf(church, f) == "brick_600");
    CHECK(wallOf(workshop, 0) == "block_200");
    CHECK(wallOf(vbarn, 1) == "boards_on_frame");
    CHECK(wallOf(vbarn, 0) == "brick_250");
    // The two field barns (map01-cover.md 5.4), rows 13 and 14: as the village barn.
    CHECK(fbarnE == 13);
    CHECK(fbarnN == 14);
    for (const std::uint32_t fb : {fbarnE, fbarnN}) {
        CAPTURE(fb);
        CHECK(wallOf(fb, 0) == "brick_250");
        CHECK(wallOf(fb, 1) == "boards_on_frame");
    }
    const std::uint32_t changed[] = {barn, shed, church, workshop, vbarn, fbarnE, fbarnN};
    for (std::uint32_t b = 0; b < w.buildingCount(); ++b) {
        CAPTURE(s.map.map->buildings[b].id);
        const auto structure = w.buildingStructureWall(b);
        REQUIRE(structure);
        CHECK(structure == w.buildingWall(b, 0));
        if (std::find(std::begin(changed), std::end(changed), b) != std::end(changed)) continue;
        for (std::int32_t f = 0; f < w.buildingInfo(b).floors; ++f)
            CHECK(wallOf(b, f) == "brick_380");
    }
}

TEST_CASE("T-CON-5: brick_380 everywhere plays as without the file (slice seeds 1-2)") {
    // Every building given the house default by key, against the same data without constructions.json.
    // The seed range of the design (1-20) runs in the soak; here the first seeds, to the end of the match.
    const Slice with = loadSlice(tables());
    Slice without = loadSlice(tablesWithoutFile());
    Slice houses = with;
    for (MapBuilding& b : houses.map.map->buildings)
        b.construction = key("brick_380");
    for (const std::uint64_t seed : {1, 2}) {
        CAPTURE(seed);
        struct Result {
            MatchOutcome outcome;
            std::vector<std::uint32_t> counts;
            std::vector<std::int32_t> damage;
        };
        const auto run = [&](const Slice& s, const DataTables& d) {
            World w(sliceConfig(s, d, seed));
            submitScenario(w, s.scenario);
            const AiLevel* level = d.combat->ai.level();
            REQUIRE(level);
            std::vector<Commander> commanders;
            commanders.emplace_back(PlayerId(0), *level, seed);
            commanders.emplace_back(PlayerId(1), *level, seed);
            Result r;
            r.counts.assign(64, 0);
            while (w.tick() < kSliceTicks && w.matchOutcome().state == MatchState::Running) {
                for (Commander& c : commanders)
                    c.update(w);
                w.step();
                for (const CombatEvent& e : w.events())
                    ++r.counts[std::size_t(e.type) % 64];
            }
            r.outcome = w.matchOutcome();
            for (std::uint32_t b = 0; b < w.buildingCount(); ++b)
                r.damage.push_back(w.buildingDamage(b));
            return r;
        };
        const Result a = run(houses, tables());
        const Result b = run(without, tablesWithoutFile());
        CHECK(a.outcome.winner == b.outcome.winner);
        CHECK(a.outcome.endTick == b.outcome.endTick);
        CHECK(a.counts == b.counts);
        CHECK(a.damage == b.damage);
    }
}

TEST_CASE("T-CON-7: the data hash") {
    const std::uint64_t base = tables().contentHash();
    SUBCASE("a points_pct changes it") {
        DataTables d = tables();
        d.constructions->walls[*d.constructions->wallIndex("brick_250")]
            .pointsPct[std::size_t(WallGroup::Blast)] = 130;
        CHECK(d.contentHash() != base);
    }
    SUBCASE("each sim number changes it") {
        DataTables d = tables();
        d.constructions->walls[0].blockChance = Scalar(0.5);
        CHECK(d.contentHash() != base);
        d = tables();
        d.constructions->walls[0].stopsPen += 1;
        CHECK(d.contentHash() != base);
        d = tables();
        d.constructions->aimHeightM = Scalar(1.2);
        CHECK(d.contentHash() != base);
    }
    SUBCASE("the file's words (materials, steps) do not: they are not read") {
        DataTables d = tables();
        DataLoadResult r;
        // The same numbers with different art text: the table that results hashes the same. Since #1036 the
        // roof is a record the fire rules read (building-fire.md 4), so both name the same one, with other
        // words.
        parseConstructionsJson(
            R"({"aim_height_m": 1.0, "materials": {"x": {"what": "other words"}}, "walls": {"w": {"what": "words",
            "steps": {"struck": "other"}, "sim": {"block_chance": 0.6, "stops_pen": 2,
            "points_pct": {"bullet": 100, "shaped": 100, "blast": 100, "charge": 100}}}},
            "roofs": {"r": {"what": "a roof"}}, "defaults": {"house": {"walls": "w", "roof": "r"}}})",
            "c.json", r);
        REQUIRE(r.ok());
        DataTables a = tables(), b = tables();
        a.constructions = r.tables.constructions;
        DataLoadResult r2;
        parseConstructionsJson(
            R"({"aim_height_m": 1.0, "materials": {}, "walls": {"w": {"what": "different",
            "steps": {"struck": "again"}, "sim": {"block_chance": 0.6, "stops_pen": 2,
            "points_pct": {"bullet": 100, "shaped": 100, "blast": 100, "charge": 100}}}},
            "roofs": {"r": {"what": "another roof"}}, "defaults": {"house": {"walls": "w", "roof": "r"}}})",
            "c.json", r2);
        REQUIRE(r2.ok());
        b.constructions = r2.tables.constructions;
        CHECK(a.contentHash() == b.contentHash());
        CHECK(a.contentHash() != base);
    }
    SUBCASE("tables without the file keep the hash they had") {
        CHECK(tablesWithoutFile().contentHash() != base);
    }
    SUBCASE("the walls a building resolved to are in the World's hash; two runs agree; a replay matches") {
        const auto hashOf = [](std::optional<MapConstruction> c) {
            auto r = rig({.construction = std::move(c)});
            r->world->stepN(5);
            return r->world->stateHash();
        };
        CHECK(hashOf(key("brick_380")) == hashOf(key("brick_380")));
        // The house default as a key: the same resolved walls, roof and floors. Since #1036 the roof and
        // floors records set the fire class, which is hashed: a key without them (built in code) burns
        // nowhere.
        MapConstruction house = key("brick_380");
        house.roof = "pantile_on_timber";
        house.floors = "timber_joists";
        CHECK(hashOf(house) == hashOf(std::nullopt));
        CHECK(hashOf(key("brick_380")) != hashOf(std::nullopt));
        CHECK(hashOf(key("brick_250")) != hashOf(key("brick_380")));
        CHECK(hashOf(key("brick_250", "boards_on_frame", Scalar(2.5))) != hashOf(key("brick_250")));
        // Commands only (a replay carries no test hooks): a squad garrisons B0 and is shot at.
        auto r = rig({.construction = key("brick_250", "boards_on_frame", Scalar(2.5))});
        World& w = *r->world;
        w.submit(spawn(0, {111, 79}, 4, 0, unit("test_dummy")));
        w.submit({.tick = 1, .player = 0, .type = CommandType::Garrison, .squad = 0, .target = {110, 106}});
        w.submit(spawn(1, {111, 125}, 0, 1, unit("test_fast_rifle_556")));
        w.stepN(900);
        const World replayed = World::fromReplay(w.replay(), w.tick(), r->config);
        CHECK(replayed.stateHash() == w.stateHash());
    }
}
