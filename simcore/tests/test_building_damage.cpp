// Building damage S4 (#295; docs/design/buildings.md 19): damage points from HE impacts, states 0-4, the
// damage step (collapse rolls, the shock, floors lost and the reslot), the ruin and its cells, damage carried
// in from a battle file, and the read API. T-BLD-13 to 20 are the design's acceptance tests (19.13).
//
// Unless stated (buildings.md 15, 19.13): a 128 x 128 grid (256 m), open terrain, building B0 = the polygon
// [[100,100],[120,100],[120,112],[100,112]] height 7 (cells x 50..59, y 50..55: 60 cells, 2 floors, SP 120,
// states at D = 18 / 48 / 84 / 120), combat rules as shipped. "Hook P" is WorldTestAccess::addBuildingDamage
// (the impacts' own World::addBuildingDamage) called before the step it acts in.

#include <doctest/doctest.h>

#include <algorithm>
#include <array>
#include <filesystem>
#include <fstream>
#include <functional>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

// The shipped data plus: test_dummy (one unarmed infantry soldier, 1,000,000 hp), test_crowd (the same, 20 to
// a squad), test_fast_rifle_556 (a rifle_556 that fires once a tick). `ruinKill` replaces
// building_damage.states[4].collapse_kill (T-BLD-17 sets it to 0).
DataTables makeTables(std::optional<Scalar> ruinKill) {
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
    u.id = "test_crowd";
    u.size = 20;
    d.units.push_back(u);
    WeaponDef fast = d.weapons[*d.weaponIndex("rifle_556")];
    fast.id = "fast_rifle_556";
    fast.roundsPerMinute = 1200;
    d.weapons.push_back(fast);
    u.id = "test_fast_rifle_556";
    u.size = 1;
    u.weapons = {static_cast<std::uint32_t>(d.weapons.size() - 1)};
    d.units.push_back(u);
    if (ruinKill) d.combat->buildingDamage.states[4].collapseKill = *ruinKill;
    return d;
}

const DataTables& tables() {
    static const DataTables t = makeTables(std::nullopt);
    return t;
}

const DataTables& noRuinKillTables() {
    static const DataTables t = makeTables(Scalar(0));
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

const CombatRules& rules() {
    return *tables().combat;
}

MapBuilding building(std::vector<MapPoint> polygon, Scalar heightM, std::string id = "b") {
    return {.id = std::move(id), .kind = "house", .heightM = heightM, .polygon = std::move(polygon)};
}

MapBuilding b0() {
    return building({{100, 100}, {120, 100}, {120, 112}, {100, 112}}, 7, "b0");
}

struct Rig {
    GameplayGrid grid;
    std::vector<MapBuilding> buildings;
    std::vector<std::int32_t> damage;
    std::unique_ptr<World> world;
    WorldConfig config;
};

struct RigOptions {
    std::vector<MapBuilding> buildings = {b0()};
    std::uint32_t size = 128;
    std::function<void(GameplayGrid&)> dress;
    std::vector<std::int32_t> damage; // WorldConfig::buildingDamage (empty: none)
    const DataTables* data = &tables();
};

std::unique_ptr<Rig> rig(RigOptions o = {}) {
    auto g = GameplayGrid::create(o.size, o.size);
    REQUIRE(g);
    for (const MapBuilding& b : o.buildings)
        for (const CellXY c : polygonCells(b.polygon, o.size))
            g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    if (o.dress) o.dress(*g);
    g->rebuildCosts(openRules());
    auto r = std::make_unique<Rig>(Rig{*g, std::move(o.buildings), std::move(o.damage), nullptr, {}});
    r->config = {.seed = 7, .data = o.data, .grid = &r->grid, .buildings = &r->buildings};
    if (!r->damage.empty()) r->config.buildingDamage = &r->damage;
    r->world = std::make_unique<World>(r->config);
    return r;
}

Command spawn(PlayerId p, Vec2 at, std::uint32_t count, Tick t = 0, std::uint32_t unitType = kNoUnitType) {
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

bool hadEvent(const World& w, CombatEventType type, std::uint32_t squad) {
    return std::any_of(w.events().begin(), w.events().end(),
                       [&](const CombatEvent& e) { return e.type == type && e.squad == squad; });
}

bool dropped(const World& w, std::uint32_t squad, CommandType type) {
    return std::any_of(w.events().begin(), w.events().end(), [&](const CombatEvent& e) {
        return e.type == CombatEventType::OrderDropped && e.squad == squad && e.order == type;
    });
}

// The BuildingDamaged events of the last step, as (building, state).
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

// T-BLD-2's man (generic, or `unitType`), placed at (111, 79) and ordered into B0 at once; returns his index.
std::uint32_t garrisonOneMan(World& w, std::uint32_t unitType = kNoUnitType) {
    w.submit(spawn(0, {111, 79}, 1, w.tick(), unitType));
    w.step();
    const auto i = static_cast<std::uint32_t>(w.soldierCount() - 1);
    WorldTestAccess::place(w, i, {111, 79});
    w.submit(order(CommandType::Garrison, w.soldierSquad(i), {110, 106}, w.tick()));
    runUntilGarrisoned(w, w.soldierSquad(i));
    return i;
}

// An unarmed player-1 dummy far from B0 (the hook's firer F); returns its index.
std::uint32_t spawnFirer(World& w) {
    w.submit(spawn(1, {240, 240}, 0, w.tick(), unit("test_dummy")));
    w.step();
    return static_cast<std::uint32_t>(w.soldierCount() - 1);
}

bool sameSlot(const std::optional<SoldierSlot>& s, std::uint32_t b, CellXY c, std::int32_t floor) {
    return s && s->building == b && s->cell == c && s->floor == floor;
}

bool sameRng(const World& a, const World& b) {
    const Rng ra = WorldTestAccess::rng(a), rb = WorldTestAccess::rng(b);
    return std::equal(ra.state(), ra.state() + 4, rb.state());
}

} // namespace

TEST_CASE("T-BLD-13: damage points and states from HE impacts") {
    const std::uint32_t mortar = weapon("mortar_81");
    SUBCASE("mortar_81 in B0: 8 a hit, states at 3, 6, 11 and 15 hits, then capped") {
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        REQUIRE(w.buildingStructure(0) == 120);
        const std::array<std::int32_t, 16> wantState = {0, 0, 1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4};
        for (std::int32_t k = 1; k <= 16; ++k) {
            WorldTestAccess::queueRound(w, f, mortar, {111, 107}); // cell (55, 53)
            w.step();
            CAPTURE(k);
            CHECK(w.buildingDamage(0) == std::min(8 * k, 120));
            CHECK(w.buildingState(0) == wantState[std::size_t(k - 1)]);
            const bool rises = k == 3 || k == 6 || k == 11 || k == 15;
            const auto ev = damaged(w);
            CHECK(ev.size() == (rises ? 1u : 0u));
            if (rises && !ev.empty())
                CHECK(ev[0] == std::pair<std::uint32_t, std::int32_t>{0, wantState[k - 1]});
        }
    }
    SUBCASE("a burst outside the footprint or an agl_40 burst inside adds nothing") {
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::queueRound(w, f, mortar, {111, 117});
        w.step();
        for (int k = 0; k < 5; ++k) {
            WorldTestAccess::queueRound(w, f, weapon("agl_40"), {111, 107});
            w.step();
        }
        CHECK(w.buildingDamage(0) == 0);
        CHECK(w.buildingState(0) == 0);
    }
    SUBCASE("howitzer_155: 45, then 90 (states 2 and 3 skipped into one event), then 120") {
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        const std::uint32_t how = weapon("howitzer_155");
        WorldTestAccess::queueRound(w, f, how, {111, 107});
        w.step();
        CHECK(w.buildingDamage(0) == 45);
        CHECK(w.buildingState(0) == 1);
        WorldTestAccess::queueRound(w, f, how, {111, 107});
        w.step();
        CHECK(w.buildingDamage(0) == 90);
        CHECK(w.buildingState(0) == 3);
        CHECK(damaged(w) == std::vector<std::pair<std::uint32_t, std::int32_t>>{{0, 3}});
        WorldTestAccess::queueRound(w, f, how, {111, 107});
        w.step();
        CHECK(w.buildingDamage(0) == 120);
        CHECK(w.buildingState(0) == 4);
    }
    SUBCASE("two howitzer_155 impacts on the same tick from 0: one event, state 3") {
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::queueRound(w, f, weapon("howitzer_155"), {111, 107});
        WorldTestAccess::queueRound(w, f, weapon("howitzer_155"), {105, 103});
        w.step();
        CHECK(w.buildingDamage(0) == 90);
        CHECK(damaged(w) == std::vector<std::pair<std::uint32_t, std::int32_t>>{{0, 3}});
    }
    SUBCASE("direct HE (a tank's cannon) adds its points through the same blast") {
        // An MBT of player 1 east of B0 firing HE at a player-0 dummy held 0.2 m off B0's east wall: rounds
        // that fly long land in the footprint and add 20 each; every point comes in steps of 20.
        auto r = rig();
        World& w = *r->world;
        w.submit(spawn(0, {121, 106}, 0, 0, unit("test_dummy")));
        w.submit(spawn(1, {200, 106}, 0, 0, *tables().unitIndex("edp_mbt")));
        w.step(); // spawns run in the step
        long shots = 0;
        for (int k = 0; k < 4000 && w.buildingDamage(0) == 0; ++k) {
            WorldTestAccess::place(w, 0, {120.2f, 106});
            w.step();
            for (const CombatEvent& e : w.events())
                shots += e.type == CombatEventType::Shot && e.shooter == 1;
        }
        CHECK(shots > 0);
        CHECK(w.buildingDamage(0) > 0);
        CHECK(w.buildingDamage(0) % 20 == 0);
    }
}

TEST_CASE("T-BLD-14: capacity and floors by state") {
    const std::uint32_t mortar = weapon("mortar_81");
    SUBCASE("state 2: 1 floor and capacity 6, nobody elevated (T-BLD-4's hedge now blocks)") {
        auto r = rig({.dress = [](GameplayGrid& g) {
            for (std::uint32_t x = 40; x <= 70; ++x)
                g.setFeature(x, 60, Feature::Hedge);
        }});
        World& w = *r->world;
        const std::uint32_t man = garrisonOneMan(w);
        REQUIRE(sameSlot(w.soldierSlot(man), 0, {55, 55}, 1));
        CHECK(WorldTestAccess::observed(w, 0, {111, 141})); // upstairs, over the hedge
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::addBuildingDamage(w, 0, 48, f, mortar);
        w.step();
        CHECK(w.buildingState(0) == 2);
        CHECK(w.buildingFloors(0) == 1);
        CHECK(w.buildingCapacity(0) == 6);
        CHECK(w.buildingInfo(0).floors == 2); // the static table keeps the intact numbers
        REQUIRE(w.soldierSlot(man));
        CHECK(w.soldierSlot(man)->floor == 0);
        CHECK_FALSE(WorldTestAccess::observed(w, 0, {111, 141}));
        WorldTestAccess::addBuildingDamage(w, 0, 36, f, mortar); // 84: state 3
        w.step();
        CHECK(w.buildingState(0) == 3);
        CHECK(w.buildingFloors(0) == 1);
        CHECK(w.buildingCapacity(0) == 3);
    }
    SUBCASE("state 2: a 9-man squad is refused at the door, a 6-man squad enters on the ground floor") {
        auto r = rig({.damage = {48}});
        World& w = *r->world;
        REQUIRE(w.buildingCapacity(0) == 6);
        w.submit(spawn(0, {111, 79}, 9));
        w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
        bool refused = false;
        for (int k = 0; k < 1500 && !refused; ++k) {
            w.step();
            refused = dropped(w, 0, CommandType::Garrison);
        }
        CHECK(refused);
        CHECK(w.squadGarrison(0).state == GarrisonState::None);
        CHECK(w.buildingOccupants(0) == 0);
        w.submit(spawn(0, {111, 30}, 6, w.tick()));
        w.step();
        w.submit(order(CommandType::Garrison, 1, {110, 106}, w.tick()));
        runUntilGarrisoned(w, 1);
        CHECK(w.buildingOccupants(0) == 6);
        for (const auto m : w.squads()[1].members) {
            REQUIRE(w.soldierSlot(m));
            CHECK(w.soldierSlot(m)->floor == 0);
        }
    }
}

TEST_CASE("T-BLD-15: a floor lost with men inside: they drop, reslot, are shaken, and nobody draws") {
    const std::uint32_t mortar = weapon("mortar_81");
    SUBCASE("the man of T-BLD-2") {
        auto a = rig(), b = rig();
        World& w = *a->world;
        World& twin = *b->world;
        const std::uint32_t man = garrisonOneMan(w);
        garrisonOneMan(twin);
        REQUIRE(sameSlot(w.soldierSlot(man), 0, {55, 55}, 1));
        const std::uint32_t f = spawnFirer(w);
        spawnFirer(twin);
        REQUIRE(sameRng(w, twin));
        const Scalar before = w.soldierSuppression(man);
        WorldTestAccess::addBuildingDamage(w, 0, 48, f, mortar);
        w.step();
        twin.step();
        CHECK(damaged(w) == std::vector<std::pair<std::uint32_t, std::int32_t>>{{0, 2}});
        CHECK(sameSlot(w.soldierSlot(man), 0, {55, 55}, 0));
        CHECK(w.soldierPosition(man).x == doctest::Approx(111));
        CHECK(w.soldierPosition(man).y == doctest::Approx(111));
        CHECK(w.soldierSuppression(man) == before + 20);
        CHECK(WorldTestAccess::cooldown(w, man) >= 40);
        CHECK(sameRng(w, twin)); // collapse_kill of state 2 is 0: no draw
        CHECK(w.squadGarrison(w.soldierSquad(man)).state == GarrisonState::Garrisoned);
    }
    SUBCASE("T-BLD-2's 4-man squad: the first four slots of the ground floor, the lower index keeps a shared "
            "one") {
        auto r = rig();
        World& w = *r->world;
        w.submit(spawn(0, {111, 79}, 4));
        w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
        runUntilGarrisoned(w, 0);
        // Upstairs men share their cell with a ground-floor man after the drop.
        std::vector<SoldierSlot> before;
        for (const auto m : w.squads()[0].members)
            before.push_back(*w.soldierSlot(m));
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::addBuildingDamage(w, 0, 48, f, mortar);
        w.step();
        REQUIRE(w.squadCoverThreat(0));
        const CellXY qc = cellOf(*w.squadCoverThreat(0));
        std::vector<CellXY> order = w.buildingInfo(0).facade; // 6.2 on floor 0 only
        std::sort(order.begin(), order.end(), [&](CellXY a, CellXY b) {
            const auto d = [&](CellXY c) {
                return (c.x - qc.x) * (c.x - qc.x) + (c.y - qc.y) * (c.y - qc.y);
            };
            if (d(a) != d(b)) return d(a) < d(b);
            if (a.y != b.y) return a.y < b.y;
            return a.x < b.x;
        });
        for (std::size_t k = 0; k < 4; ++k) {
            bool held = false;
            for (const auto m : w.squads()[0].members)
                held = held || sameSlot(w.soldierSlot(m), 0, order[k], 0);
            CHECK(held);
        }
        // For every cell two men shared after the drop, the lower index stayed in it.
        const auto& members = w.squads()[0].members;
        for (std::size_t a = 0; a < members.size(); ++a)
            for (std::size_t b = a + 1; b < members.size(); ++b)
                if (before[a].cell == before[b].cell)
                    CHECK(w.soldierSlot(members[a])->cell == before[a].cell);
        for (std::size_t k = 0; k < members.size(); ++k) // a man whose slot changed holds fire for 2 s
            if (!sameSlot(w.soldierSlot(members[k]), 0, before[k].cell, before[k].floor))
                CHECK(WorldTestAccess::cooldown(w, members[k]) >= 40);
    }
}

TEST_CASE("T-BLD-16: collapse rolls: one draw per man at the rate of the state reached") {
    // 20,000 trials as 20,000 men (1,000 squads of 20 dummies) put straight into B0's slots: every draw is
    // one man's own, in soldier index order, so one world gives 20,000 independent trials.
    const auto trial = [](std::int32_t hook, long& kills, long& men, bool& creditF, bool& shock) {
        auto r = rig();
        World& w = *r->world;
        for (int s = 0; s < 1000; ++s)
            w.submit(spawn(0, {111, 150}, 0, 0, unit("test_crowd")));
        w.submit(spawn(1, {240, 240}, 0, 0, unit("test_dummy")));
        w.step();
        const auto f = static_cast<std::uint32_t>(w.soldierCount() - 1);
        men = static_cast<long>(f);
        const auto& facade = w.buildingInfo(0).facade;
        for (std::uint32_t i = 0; i < f; ++i)
            WorldTestAccess::takeSlot(w, i, 0, facade[i % facade.size()], std::int32_t(i % 2));
        WorldTestAccess::addBuildingDamage(w, 0, hook, f, weapon("mortar_81"));
        w.step();
        kills = 0;
        creditF = true;
        for (const CombatEvent& e : w.events())
            if (e.type == CombatEventType::Kill) {
                ++kills;
                creditF = creditF && e.shooter == f && e.weapon == weapon("mortar_81");
            }
        shock = true;
        const Scalar want =
            Scalar(rules().buildingDamage.states[std::size_t(w.buildingState(0))].collapseSupp);
        for (std::uint32_t i = 0; i < f; ++i)
            if (w.soldierAlive(i)) shock = shock && w.soldierSuppression(i) == want;
    };
    long kills = 0, men = 0;
    bool credit = false, shock = false;
    SUBCASE("hook 84 (state 3): 0.2, survivors +40, Kill credited to F") {
        trial(84, kills, men, credit, shock);
        REQUIRE(men == 20000);
        CHECK(double(kills) / double(men) == doctest::Approx(0.2).epsilon(0.01 / 0.2));
        CHECK(credit);
        CHECK(shock);
    }
    SUBCASE("hook 120 from 0 (state 4): 0.5, one draw per man (not 0.2 then 0.5)") {
        trial(120, kills, men, credit, shock);
        CHECK(double(kills) / double(men) == doctest::Approx(0.5).epsilon(0.01 / 0.5));
        CHECK(credit);
        CHECK(shock);
    }
    SUBCASE("hook 48 (state 2): no Kill and no draw") {
        auto a = rig(), b = rig();
        for (World* w : {a->world.get(), b->world.get()}) {
            w->submit(spawn(0, {111, 150}, 0, 0, unit("test_crowd")));
            w->submit(spawn(1, {240, 240}, 0, 0, unit("test_dummy")));
            w->step();
            for (std::uint32_t i = 0; i < 20; ++i)
                WorldTestAccess::takeSlot(*w, i, 0, w->buildingInfo(0).facade[i], 1);
        }
        REQUIRE(sameRng(*a->world, *b->world));
        WorldTestAccess::addBuildingDamage(*a->world, 0, 48, 20, weapon("mortar_81"));
        a->world->step();
        b->world->step();
        CHECK(a->world->buildingState(0) == 2);
        CHECK(std::none_of(a->world->events().begin(), a->world->events().end(),
                           [](const CombatEvent& e) { return e.type == CombatEventType::Kill; }));
        CHECK(sameRng(*a->world, *b->world));
    }
}

TEST_CASE("T-BLD-17: the ruin") {
    const std::uint32_t mortar = weapon("mortar_81");
    SUBCASE("the garrison is out in the rubble, the cells are ruin cells, Garrison is refused") {
        auto r = rig({.data = &noRuinKillTables()});
        World& w = *r->world;
        w.submit(spawn(0, {111, 79}, 4));
        w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
        runUntilGarrisoned(w, 0);
        std::vector<Vec2> at;
        for (const auto m : w.squads()[0].members)
            at.push_back(w.soldierPosition(m));
        const std::uint32_t f = spawnFirer(w);
        for (const auto m : w.squads()[0].members)
            REQUIRE(w.soldierSuppression(m) == 0);
        WorldTestAccess::addBuildingDamage(w, 0, 120, f, mortar);
        w.step();
        CHECK(w.buildingState(0) == 4);
        CHECK(damaged(w) == std::vector<std::pair<std::uint32_t, std::int32_t>>{{0, 4}});
        CHECK(hadEvent(w, CombatEventType::GarrisonExited, 0));
        CHECK(w.squadGarrison(0).state == GarrisonState::None);
        CHECK_FALSE(w.squads()[0].moving);
        for (std::size_t k = 0; k < 4; ++k) {
            const std::uint32_t m = w.squads()[0].members[k];
            CHECK(w.soldierAlive(m));
            CHECK_FALSE(w.soldierSlot(m));
            CHECK(w.soldierPosition(m) == at[k]);
            CHECK(w.soldierSuppression(m) == 60);
            CHECK(w.soldierSuppressionState(m) == SuppressionState::Pinned);
        }
        const GameplayGrid& g = *w.grid();
        CHECK(g.featureAt(55, 53) == Feature::Ruin);
        CHECK(g.costAt(55, 53, Mobility::Foot) == 58);    // round(1.2 x 3.0 x 16)
        CHECK(g.costAt(55, 53, Mobility::Tracked) == 67); // round(1.4 x 3.0 x 16)
        CHECK_FALSE(g.passable(55, 53, Mobility::Wheeled));
        CHECK(r->grid.featureAt(55, 53) == Feature::Building); // WorldConfig::grid is not touched
        CHECK(losOpacity(&g, rules(), {45, 52}, {65, 52}) == doctest::Approx(5.0));
        CHECK(losOpacity(&g, rules(), {55, 52}, {55, 70}) == doctest::Approx(0.5));
        CHECK(w.isRuinCell({55, 53}));
        CHECK_FALSE(w.isRuinCell({55, 56}));
        CHECK(w.buildingAt({55, 53}) == std::optional<std::uint32_t>(0));
        CHECK(w.buildingCapacity(0) == 0);
        CHECK(w.buildingFloors(0) == 0);
        w.submit(order(CommandType::Garrison, 0, {110, 106}, w.tick()));
        w.step();
        CHECK(dropped(w, 0, CommandType::Garrison));
        // Further impacts add nothing.
        WorldTestAccess::queueRound(w, f, mortar, {111, 107});
        w.step();
        CHECK(w.buildingDamage(0) == 120);
        CHECK(damaged(w).empty());
    }
    SUBCASE(
        "an Approaching squad is dropped and halts; an Exiting squad's stored Move starts the same tick") {
        auto r = rig({.data = &noRuinKillTables()});
        World& w = *r->world;
        w.submit(spawn(0, {111, 79}, 4));
        w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
        runUntilGarrisoned(w, 0);
        w.submit(spawn(0, {111, 20}, 3, w.tick()));
        w.step();
        w.submit(order(CommandType::Garrison, 1, {110, 106}, w.tick()));
        w.stepN(5);
        REQUIRE(w.squadGarrison(1).state == GarrisonState::Approaching);
        const std::uint32_t f = spawnFirer(w);
        // Move and the ruin on the same tick: the leader is still inside when the damage step runs.
        w.submit(order(CommandType::Move, 0, {60, 160}, w.tick()));
        WorldTestAccess::addBuildingDamage(w, 0, 120, f, mortar);
        w.step();
        CHECK(dropped(w, 1, CommandType::Garrison));
        CHECK(w.squadGarrison(1).state == GarrisonState::None);
        CHECK_FALSE(w.squads()[1].moving);
        CHECK(hadEvent(w, CombatEventType::GarrisonExited, 0));
        CHECK(w.squadGarrison(0).state == GarrisonState::None);
        for (const auto m : w.squads()[0].members)
            CHECK_FALSE(w.soldierSlot(m));
        CHECK(w.squads()[0].moving);
        CHECK(w.squads()[0].destination == Vec2{60, 160});
    }
}

TEST_CASE("T-BLD-18: damage carried in from a battle file, and the result list") {
    SUBCASE("damage 90: state 3 at tick 0, no event, no draw, capacity 3") {
        auto a = rig({.damage = {90}}), b = rig();
        World& w = *a->world;
        CHECK(w.buildingDamage(0) == 90);
        CHECK(w.buildingState(0) == 3);
        CHECK(w.buildingCapacity(0) == 3);
        CHECK(w.buildingFloors(0) == 1);
        w.submit(spawn(0, {111, 30}, 3));
        b->world->submit(spawn(0, {111, 30}, 3));
        w.step();
        b->world->step();
        CHECK(damaged(w).empty());
        CHECK(sameRng(w, *b->world));
    }
    SUBCASE("damage 500: clamped to 120, a ruin from tick 0") {
        auto r = rig({.damage = {500}});
        World& w = *r->world;
        CHECK(w.buildingDamage(0) == 120);
        CHECK(w.buildingState(0) == 4);
        CHECK(w.isRuinCell({55, 53}));
        CHECK(w.grid()->costAt(55, 53, Mobility::Foot) == 58);
        w.submit(spawn(0, {111, 79}, 1));
        w.submit(order(CommandType::Garrison, 0, {110, 106}, 0));
        w.step();
        CHECK(dropped(w, 0, CommandType::Garrison)); // the loader refuses a force garrisoned in it (#282)
        CHECK(damaged(w).empty());
    }
    SUBCASE("after T-BLD-13's 6 impacts the result lists B0 with 48; an undamaged building is not listed") {
        auto r = rig({.buildings = {b0(), building({{10, 10}, {20, 10}, {20, 20}, {10, 20}}, 3.5, "shed")}});
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        for (int k = 0; k < 6; ++k) {
            WorldTestAccess::queueRound(w, f, weapon("mortar_81"), {111, 107});
            w.step();
        }
        std::vector<std::pair<std::string, std::int32_t>> result; // the battle result's buildings[] (19.10)
        for (std::uint32_t b = 0; b < w.buildingCount(); ++b)
            if (w.buildingDamage(b) > 0) result.emplace_back(r->buildings[b].id, w.buildingDamage(b));
        CHECK(result == std::vector<std::pair<std::string, std::int32_t>>{{"b0", 48}});
    }
}

namespace {
// T-BLD-5's rifle tally against the T-BLD-2 man (a test_dummy) in B0 loaded at `damage`: a fast rifle 4 m
// north at (111, 115), both held in place and the target calm, until `shots` shots.
struct Tally {
    long shots = 0, hits = 0, coverHits = 0;
};
Tally rifleAt(std::int32_t damage, long shots) {
    auto r = rig({.damage = {damage}});
    World& w = *r->world;
    const std::uint32_t man = garrisonOneMan(w, unit("test_dummy"));
    REQUIRE(sameSlot(w.soldierSlot(man), 0, {55, 55}, 0));
    w.submit(spawn(1, {111, 115}, 0, w.tick(), unit("test_fast_rifle_556")));
    w.step();
    const auto shooter = static_cast<std::uint32_t>(w.soldierCount() - 1);
    Tally t;
    for (long k = 0; k < 10 * shots && t.shots < shots; ++k) {
        WorldTestAccess::place(w, shooter, {111, 115});
        WorldTestAccess::setSuppression(w, man, 0, SuppressionState::None, kNeverTick, std::nullopt);
        w.step();
        for (const CombatEvent& e : w.events()) {
            if (e.shooter != shooter) continue;
            t.shots += e.type == CombatEventType::Shot;
            t.hits += e.type == CombatEventType::Hit;
            t.coverHits += e.type == CombatEventType::CoverHit;
        }
    }
    REQUIRE(t.shots >= shots);
    REQUIRE(sameSlot(w.soldierSlot(man), 0, {55, 55}, 0));
    return t;
}
} // namespace

TEST_CASE("T-BLD-19: exposures and cover by state") {
    const std::uint32_t mortar = weapon("mortar_81");
    const auto pIn = [&](std::int32_t damage) {
        auto r = rig({.damage = {damage}});
        World& w = *r->world;
        const std::uint32_t man = garrisonOneMan(w, unit("test_dummy"));
        REQUIRE(w.soldierSlot(man));
        CHECK(w.soldierSlot(man)->floor == 0);
        return WorldTestAccess::blastChance(w, man, mortar, {111, 107});
    };
    CHECK(pIn(48) == doctest::Approx(14.0 / 15.0 * 0.7).epsilon(1e-4)); // 0.6533
    CHECK(pIn(84) == doctest::Approx(14.0 / 15.0 * 0.8).epsilon(1e-4)); // 0.7467
    // The rifle's range and the garrisoned man's posture (combat.md 3.6.2; #816): at 4 m the range factor is
    // 1 / (1 + (4 / 150)^2) and he is stationary, x 0.6 (a garrisoned man is a man; man_target in data/).
    const double atMan = 1.0 / (1.0 + (4.0 / 150.0) * (4.0 / 150.0)) * 0.6;
    SUBCASE("state 2 rifle: 0.3473 x 0.45 to hit or strike the wall, half of them stopped") {
        const Tally t = rifleAt(48, 20000);
        CHECK(double(t.hits + t.coverHits) / double(t.shots) ==
              doctest::Approx(0.3473 * atMan * 0.45).epsilon(0.01 / (0.1563 * atMan)));
        CHECK(double(t.coverHits) / double(t.hits + t.coverHits) == doctest::Approx(0.5).epsilon(0.02 / 0.5));
    }
    SUBCASE("state 3 rifle: 0.3473 x 0.5, 40% stopped") {
        const Tally t = rifleAt(84, 20000);
        CHECK(double(t.hits + t.coverHits) / double(t.shots) ==
              doctest::Approx(0.3473 * atMan * 0.5).epsilon(0.01 / (0.1737 * atMan)));
        CHECK(double(t.coverHits) / double(t.hits + t.coverHits) == doctest::Approx(0.4).epsilon(0.02 / 0.4));
    }
    SUBCASE("loaded at 112: the impacts that ruin it still meet state 3 (p 0.7467), then the ruin") {
        auto r = rig({.damage = {112}});
        World& w = *r->world;
        const std::uint32_t man = garrisonOneMan(w, unit("test_dummy"));
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::setSuppression(w, man, 0, SuppressionState::None, kNeverTick, std::nullopt);
        for (int k = 0; k < 20000; ++k)
            WorldTestAccess::queueRound(w, f, mortar, {111, 107});
        w.step();
        long hits = 0;
        for (const CombatEvent& e : w.events())
            hits += e.type == CombatEventType::Hit && e.target == man;
        CHECK(double(hits) / 20000.0 == doctest::Approx(14.0 / 15.0 * 0.8).epsilon(0.01 / 0.7467));
        CHECK(w.buildingState(0) == 4);
        CHECK_FALSE(w.soldierSlot(man));
    }
}

TEST_CASE("T-BLD-20: a garrison battle that ruins the house is deterministic and replays") {
    // T-BLD-12's battle with B0 loaded at damage 100 (state 3, capacity 3). Two changes, both because of
    // state 3: the garrison is an MG team (3 men: the 9-man rifle squad would be refused at the door), and
    // the mortar is given a new mission every minute (one 10-round mission landed nothing in the 20 x 12 m
    // footprint).
    const auto battle = [](World& w) {
        w.submit(spawn(0, {111, 79}, 0, 0, *tables().unitIndex("adc_mg_team")));
        w.submit(spawn(1, {111, 330}, 0, 0, *tables().unitIndex("edp_rifle_squad")));
        w.submit(spawn(1, {150, 360}, 0, 0, *tables().unitIndex("edp_ltv")));
        w.submit(spawn(1, {111, 600}, 0, 0, *tables().unitIndex("edp_mortar_team")));
        w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
        w.submit(order(CommandType::Move, 1, {111, 220}, 400, 1));
        w.submit(order(CommandType::Move, 2, {150, 250}, 400, 1));
        for (Tick t = 500; t < 9600; t += 1200)
            w.submit(order(CommandType::FireMission, 3, {110, 106}, t, 1));
    };
    auto a = rig({.size = 512, .damage = {100}});
    auto b = rig({.size = 512, .damage = {100}});
    battle(*a->world);
    battle(*b->world);
    Tick ruinedAt = kNeverTick;
    bool garrisoned = false;
    for (int k = 0; k < 9600 && (ruinedAt == kNeverTick || a->world->tick() < ruinedAt + 400); ++k) {
        a->world->step();
        b->world->step();
        garrisoned = garrisoned || hadEvent(*a->world, CombatEventType::GarrisonEntered, 0);
        if (ruinedAt == kNeverTick && a->world->buildingState(0) == 4) ruinedAt = a->world->tick();
        if (k % 200 == 0) REQUIRE(a->world->stateHash() == b->world->stateHash());
    }
    CHECK(garrisoned);
    CHECK(ruinedAt != kNeverTick);
    MESSAGE("B0 ruined on tick " << ruinedAt << ", D " << a->world->buildingDamage(0));
    CHECK(a->world->stateHash() == b->world->stateHash());
    const World replayed = World::fromReplay(a->world->replay(), a->world->tick(), a->config);
    CHECK(replayed.stateHash() == a->world->stateHash());
}

TEST_CASE("building damage: state and damage are in the state hash; no damage without the rules") {
    auto a = rig(), b = rig();
    const std::uint32_t f = spawnFirer(*a->world);
    spawnFirer(*b->world);
    REQUIRE(a->world->stateHash() == b->world->stateHash());
    WorldTestAccess::addBuildingDamage(*a->world, 0, 8, f, weapon("mortar_81")); // D only, no state change
    a->world->step();
    b->world->step();
    CHECK(a->world->stateHash() != b->world->stateHash());

    DataTables bare = tables();
    bare.combat->buildingDamage = {};
    bare.combat->breach = {}; // nor gaps (#448): with breaching on the World always owns its grid
    bare.combat
        ->destruction = {};  // nor any destruction (#612, #613): with its rules every World owns its grid
    bare.combat->hulks = {}; // nor hulks (#1335, wrecks.md 7): the same
    auto c = rig({.data = &bare});
    World& w = *c->world;
    CHECK(w.buildingStructure(0) == 0);
    CHECK(w.grid() == &c->grid); // nothing can change the grid: no copy
    const std::uint32_t g = spawnFirer(w);
    for (int k = 0; k < 20; ++k) {
        WorldTestAccess::queueRound(w, g, *bare.weaponIndex("howitzer_155"), {111, 107});
        w.step();
    }
    CHECK(w.buildingDamage(0) == 0);
    CHECK(w.buildingState(0) == 0);
}

TEST_CASE("building damage: combat_rules.json building_damage is checked at load") {
    std::ifstream in(std::filesystem::path(CONTENTION_DATA_DIR) / "combat_rules.json", std::ios::binary);
    std::stringstream ss;
    ss << in.rdbuf();
    const std::string text = ss.str();
    const auto load = [](const std::string& t) {
        DataLoadResult r;
        parseCombatRulesJson(t, "combat_rules.json", r);
        return r;
    };
    {
        const DataLoadResult r = load(text);
        REQUIRE(r.ok());
        const BuildingDamageRules& d = r.tables.combat->buildingDamage;
        CHECK(d.enabled());
        CHECK(d.pointsPerCellFloor == 2);
        CHECK(d.states[3].floorsCap == 1);
        CHECK(d.states[2].cover.has_value());
        CHECK_FALSE(d.states[1].cover.has_value());
        CHECK(*d.states[3].heInside == doctest::Approx(0.8));
        CHECK(d.ruinMult[std::size_t(Mobility::Wheeled)] == 0);
        CHECK(r.tables.combat->featureSight(Feature::Ruin).opacity == doctest::Approx(0.5));
        CHECK(r.tables.combat->featureSight(Feature::Ruin).peek);
    }
    const auto with = [&](const std::string& from, const std::string& to) {
        std::string t = text;
        const auto at = t.find(from);
        REQUIRE(at != std::string::npos);
        t.replace(at, from.size(), to);
        return load(t);
    };
    CHECK_FALSE(with(R"("id": "light")", R"("id": "lite")").ok());
    CHECK_FALSE(with(R"("id": "light", "min_pct": 15)", R"("id": "light", "min_pct": 50)").ok()); // > 40
    CHECK_FALSE(
        with(R"("min_pct": 100, "collapse_kill": 0.5)", R"("min_pct": 90, "collapse_kill": 0.5)").ok());
    CHECK_FALSE(with(R"("collapse_kill": 0.5)", R"("collapse_kill": 1.5)").ok());
}

TEST_CASE("grid: rebuildCostsAt gives a cell what rebuildCosts gives it") {
    auto g = GameplayGrid::create(32, 32);
    REQUIRE(g);
    g->setHeight(5, 6, 3);
    g->setTerrain(5, 5, TerrainClass::Forest);
    TerrainRules rules = tables().terrain;
    g->rebuildCosts(rules);
    GameplayGrid h = *g;
    g->setFeature(5, 5, Feature::Hedge);
    g->rebuildCosts(rules);
    h.setFeature(5, 5, Feature::Hedge);
    h.rebuildCostsAt(5, 5, rules);
    CHECK(h.contentHash() == g->contentHash());
}
