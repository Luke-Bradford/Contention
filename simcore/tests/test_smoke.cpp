// Smoke S1 (#195; docs/design/combat.md 6): clouds, smoke in the line of sight, the Smoke order for hand
// grenades and vehicle dischargers. T-SMK-1..6, 9 and 10 are the design's acceptance tests (6.10); T-SMK-7
// and 8 (mortar smoke) are S2. Open 256 x 256 grid; the rules are the repository's combat_rules.json. Clouds
// that must sit at an exact cell and tick come from WorldTestAccess::addCloud, which goes through the same
// World::addCloud as the order. "Soldier" = infantry with 1,000 hp and a weapon with suppression 0.

#include <doctest/doctest.h>

#include <cmath>
#include <fstream>
#include <limits>
#include <sstream>
#include <string>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "rifle_556,Test Rifle,small_arms,400,60,0.35,0.08,0,0,0,1\n"; // 0: suppression 0

const char* kUnits = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                     "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
                     "rifle1,a,Rifleman,infantry,rifle,1,1000,6,5,0,0,0,0,rifle_556,1,x,foot\n" // 0
                     "man,a,Man,infantry,rifle,1,1000,6,5,0,0,0,0,,1,x,foot\n"                  // 1: unarmed
                     "pair,a,Pair,infantry,rifle,2,1000,6,5,0,0,0,0,,1,x,foot\n"                // 2
                     "truck,a,Truck,truck,logistics,1,1000,60,40,0,0,0,0,,1,x,wheeled\n"        // 3
                     "mbt,a,Tank,mbt,mbt,1,1000,60,40,10,6,4,2,,1,x,tracked\n"                  // 4
                     "sapper,a,Sapper,engineer,engineer,1,1000,6,5,0,0,0,0,,1,x,foot\n";        // 5

enum : std::uint32_t { Rifle1, Man, Pair, Truck, Mbt, Sapper };

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

DataLoadResult load(const std::string& rules) {
    DataLoadResult out;
    parseTestFormations(out);
    parseWeaponsCsv(kWeapons, "w", out);
    parseUnitsCsv(kUnits, "u", out);
    parseTestMobility(out);
    parseCombatRulesJson(rules, "combat_rules.json", out);
    return out;
}

const DataTables& tables() {
    static const DataLoadResult r = load(repoCombatRules());
    REQUIRE(r.ok());
    return r.tables;
}

GameplayGrid openGrid() {
    auto g = GameplayGrid::create(256, 256);
    REQUIRE(g);
    g->rebuildCosts(openRules());
    return *g;
}

// A World on its own grid (the World keeps a pointer to the grid, so they live together).
struct Field {
    GameplayGrid grid;
    World w;
    explicit Field(const DataTables& data = tables(), std::uint64_t seed = 1)
        : grid(openGrid()), w(WorldConfig{.seed = seed, .data = &data, .grid = &grid}) {}

    // Spawns a squad of `unitType` for player p (squads are numbered in spawn order), puts its members
    // exactly at `at` (and the next ones at `more`), steps once; returns the squad index.
    std::uint32_t spawn(PlayerId p, Vec2 at, std::uint32_t unitType, std::vector<Vec2> more = {}) {
        const auto first = static_cast<std::uint32_t>(w.soldierCount());
        w.submit({.tick = w.tick(),
                  .player = p,
                  .type = CommandType::SpawnSquad,
                  .target = at,
                  .unitType = unitType});
        w.step();
        WorldTestAccess::place(w, first, at);
        for (std::uint32_t k = 0; k < more.size(); ++k)
            WorldTestAccess::place(w, first + 1 + k, more[k]);
        return static_cast<std::uint32_t>(w.squads().size() - 1);
    }
    void smoke(PlayerId p, std::uint32_t squad, Vec2 at) {
        w.submit({.tick = w.tick(), .player = p, .type = CommandType::Smoke, .squad = squad, .target = at});
    }
    // Steps until step `t` has run: the layer and sight() are then those of tick t.
    void runThrough(Tick t) {
        while (w.tick() <= t)
            w.step();
    }
    // Steps until tick() == t: smokeDensity() and smokeClouds() then read tick t.
    void runTo(Tick t) {
        while (w.tick() < t)
            w.step();
    }
    Scalar sight(CellXY a, CellXY b) const { return WorldTestAccess::sight(w, a, b); }
};

const CombatEvent* find(const World& w, CombatEventType t) {
    for (const auto& e : w.events())
        if (e.type == t) return &e;
    return nullptr;
}

bool dropped(const World& w) {
    const CombatEvent* e = find(w, CombatEventType::OrderDropped);
    return e && e->order == CommandType::Smoke;
}

// Cells with smoke (read API) in the square of half-size `half` around (cx, cy).
int coveredCells(const World& w, std::int32_t cx, std::int32_t cy, std::int32_t half = 12) {
    int n = 0;
    for (std::int32_t y = cy - half; y <= cy + half; ++y)
        for (std::int32_t x = cx - half; x <= cx + half; ++x)
            if (w.smokeDensity({x, y}) > 0) ++n;
    return n;
}

// The layer step t builds equals the read API at tick t over the square around (cx, cy). Call at tick() == t.
void checkLayerMatchesReadApi(Field& f, std::int32_t cx, std::int32_t cy, std::int32_t half = 12) {
    std::vector<Scalar> expected;
    for (std::int32_t y = cy - half; y <= cy + half; ++y)
        for (std::int32_t x = cx - half; x <= cx + half; ++x)
            expected.push_back(f.w.smokeDensity({x, y}));
    f.w.step();
    std::size_t k = 0;
    for (std::int32_t y = cy - half; y <= cy + half; ++y)
        for (std::int32_t x = cx - half; x <= cx + half; ++x)
            CHECK(WorldTestAccess::layer(f.w, {x, y}) == expected[k++]);
}

constexpr Scalar kTol = Scalar(1e-4);

} // namespace

TEST_CASE("smoke: the smoke block loads with the designed numbers and is in the content hash") {
    const SmokeRules& s = tables().combat->smoke;
    CHECK(s.opacityPerM == doctest::Approx(0.25));
    CHECK(s.maxClouds == 128);
    const SmokeSourceRule& g = s.source(SmokeSource::Grenade);
    CHECK(g.throwRangeM == doctest::Approx(30));
    CHECK(g.radiusM == doctest::Approx(8));
    CHECK(g.lifeS == doctest::Approx(60));
    CHECK(g.offsetsM.empty());
    const SmokeSourceRule& d = s.source(SmokeSource::Discharger);
    REQUIRE(d.offsetsM.size() == 3);
    CHECK(d.offsetsM[1].x == doctest::Approx(26));
    CHECK(d.offsetsM[2].y == doctest::Approx(-15));
    CHECK(d.delayS == doctest::Approx(0.05));
    CHECK(s.carriers[static_cast<std::size_t>(UnitClass::Infantry)].source == SmokeSource::Grenade);
    CHECK(s.carriers[static_cast<std::size_t>(UnitClass::Engineer)].charges == 2);
    CHECK(s.carriers[static_cast<std::size_t>(UnitClass::Apc)].source == SmokeSource::Discharger);
    CHECK(s.carriers[static_cast<std::size_t>(UnitClass::Truck)].source == SmokeSource::None);
    CHECK(s.unitOverrides.empty());

    std::string text = repoCombatRules();
    const auto at = text.find("\"max_clouds\": 128");
    REQUIRE(at != std::string::npos);
    std::string other = text;
    other.replace(at, 17, "\"max_clouds\": 127");
    CHECK(load(text).tables.contentHash() != load(other).tables.contentHash());

    // What the sim would divide by zero or loop on is refused here too (the rest is validate.py's job).
    std::string bad = text;
    bad.replace(at, 17, "\"max_clouds\": 0  ");
    const DataLoadResult b = load(bad);
    CHECK_FALSE(b.ok());
    CHECK_FALSE(b.tables.combat);
}

TEST_CASE("smoke: carriers at spawn (class, override, generic)") {
    Field f;
    const auto rifle = f.spawn(0, {101, 101}, Rifle1);
    const auto sapper = f.spawn(0, {121, 101}, Sapper);
    const auto truck = f.spawn(0, {141, 101}, Truck);
    const auto tank = f.spawn(0, {201, 101}, Mbt);
    f.w.submit(
        {.tick = f.w.tick(), .player = 0, .type = CommandType::SpawnSquad, .target = {301, 101}, .count = 3});
    f.w.step();
    const auto& sq = f.w.squads();
    CHECK(sq[rifle].smokeSource == SmokeSource::Grenade);
    CHECK(sq[rifle].smokeCharges == 2);
    CHECK(sq[sapper].smokeSource == SmokeSource::Grenade);
    CHECK(sq[truck].smokeSource == SmokeSource::None);
    CHECK(sq[truck].smokeCharges == 0);
    CHECK(sq[tank].smokeSource == SmokeSource::Discharger);
    CHECK(sq[tank].smokeCharges == 2);
    CHECK(sq.back().smokeSource == SmokeSource::None); // the generic soldier carries none
    CHECK(sq[rifle].smokeReadyTick == 0);

    // unit_overrides replace the class entry by unit id; source none takes smoke away.
    std::string text = repoCombatRules();
    const auto at = text.find("\"unit_overrides\": {}");
    REQUIRE(at != std::string::npos);
    text.replace(at, 20,
                 "\"unit_overrides\": {\"rifle1\": {\"source\": \"none\", \"charges\": 0}, "
                 "\"truck\": {\"source\": \"grenade\", \"charges\": 5}}");
    const DataLoadResult r = load(text);
    REQUIRE(r.ok());
    Field g(r.tables);
    const auto r1 = g.spawn(0, {101, 101}, Rifle1);
    const auto t1 = g.spawn(0, {141, 101}, Truck);
    const auto m1 = g.spawn(0, {161, 101}, Man);
    CHECK(g.w.squads()[r1].smokeSource == SmokeSource::None);
    CHECK(g.w.squads()[t1].smokeSource == SmokeSource::Grenade);
    CHECK(g.w.squads()[t1].smokeCharges == 5);
    CHECK(g.w.squads()[m1].smokeSource == SmokeSource::Grenade); // no override: its class
}

TEST_CASE("T-SMK-1: a grenade cloud grows in whole cells, fades and is removed") {
    Field f;
    WorldTestAccess::addCloud(f.w, SmokeSource::Grenade, {100, 100}, 0);
    const std::pair<Tick, int> cells[] = {{0, 1},   {18, 1},  {19, 5},  {38, 5},
                                          {39, 13}, {59, 29}, {79, 49}, {899, 49}};
    for (const auto& [t, n] : cells) {
        CAPTURE(t);
        f.runTo(t);
        CHECK(coveredCells(f.w, 100, 100) == n);
        if (t == 79) {
            CHECK(f.w.smokeDensity({104, 100}) > 0);  // 16 <= 16
            CHECK(f.w.smokeDensity({104, 101}) == 0); // 17 > 16
        }
        checkLayerMatchesReadApi(f, 100, 100); // the layer step t builds is the read API's tick t
    }
    f.runTo(900);
    CHECK(f.w.smokeDensity({100, 100}) == doctest::Approx(1).epsilon(1e-6));
    f.runTo(1050);
    CHECK(f.w.smokeDensity({100, 100}) == doctest::Approx(0.5).epsilon(1e-6));
    checkLayerMatchesReadApi(f, 100, 100);
    f.runTo(1199);
    CHECK(std::abs(f.w.smokeDensity({100, 100}) - Scalar(1) / 300) <= Scalar(1e-6));
    REQUIRE(f.w.smokeClouds().size() == 1);
    CHECK(f.w.smokeClouds()[0].radius == 4);
    checkLayerMatchesReadApi(f, 100, 100);
    // Tick 1,200: gone from the read API at once, and from the list in step 1b.
    CHECK(f.w.smokeClouds().empty());
    CHECK(coveredCells(f.w, 100, 100) == 0);
    CHECK(WorldTestAccess::cloudCount(f.w) == 1);
    f.w.step();
    CHECK(WorldTestAccess::cloudCount(f.w) == 0);
    for (std::int32_t y = 90; y <= 110; ++y)
        for (std::int32_t x = 90; x <= 110; ++x)
            CHECK(WorldTestAccess::layer(f.w, {x, y}) == 0);
}

TEST_CASE("T-SMK-2: line of sight through a cloud") {
    Field f;
    WorldTestAccess::addCloud(f.w, SmokeSource::Grenade, {100, 100}, 0);
    f.runThrough(100); // age 100: full radius, d = 1
    const auto both = [&](CellXY a, CellXY b, double expected) {
        CAPTURE(a.y);
        CHECK(f.sight(a, b) == doctest::Approx(expected).epsilon(1e-4));
        CHECK(f.sight(a, b) == f.sight(b, a)); // symmetric, same bits
    };
    both({10, 100}, {190, 100}, 4.5);
    CHECK(f.sight({10, 100}, {190, 100}) >= 1); // blocked
    both({10, 104}, {190, 104}, 0.5);
    both({10, 103}, {190, 103}, 2.5);
    CHECK(f.sight({10, 105}, {190, 105}) == 0);
    // Without the layer the grid alone is clear: the smoke term is all of it.
    CHECK(losOpacity(&f.grid, *tables().combat, {10, 100}, {190, 100}) == 0);

    f.runThrough(1140); // d = 60 / 300 = 0.2
    both({10, 100}, {190, 100}, 0.9);
    Field g;
    WorldTestAccess::addCloud(g.w, SmokeSource::Grenade, {100, 100}, 0);
    g.runThrough(1130); // d = 7 / 30
    CHECK(g.sight({10, 100}, {190, 100}) == doctest::Approx(1.05).epsilon(1e-4));
    CHECK(g.sight({190, 100}, {10, 100}) >= 1);
}

TEST_CASE("T-SMK-3: inside a cloud and at its edge") {
    Field f;
    WorldTestAccess::addCloud(f.w, SmokeSource::Grenade, {100, 100}, 0);
    f.runThrough(100);
    CHECK(f.sight({100, 100}, {101, 100}) == doctest::Approx(0.5).epsilon(1e-4)); // (a) clear
    CHECK(f.sight({100, 100}, {102, 100}) == doctest::Approx(1.0).epsilon(1e-4)); // (b) blocked
    CHECK(f.sight({100, 100}, {100, 100}) == 0);                                  // (d)
    CHECK(f.sight({10, 100}, {96, 100}) == doctest::Approx(0.25).epsilon(1e-4));
    CHECK(f.sight({10, 100}, {97, 100}) == doctest::Approx(0.75).epsilon(1e-4));

    // (c) spotting: O (side 0) in the open at cell (10, 100), stationary unarmed T (side 1) at (96, 100):
    // R = 400 x 0.6 x 0.75 = 180 m >= 172 m, spotted. At (97, 100): R = 60 m < 174 m, never spotted.
    for (const std::int32_t tx : {96, 97}) {
        CAPTURE(tx);
        Field g;
        WorldTestAccess::addCloud(g.w, SmokeSource::Grenade, {100, 100}, 0);
        g.spawn(0, GameplayGrid::cellCentre(10, 100), Man);
        g.spawn(1, GameplayGrid::cellCentre(std::uint32_t(tx), 100), Man);
        g.runThrough(200);
        CHECK(g.w.spottedBy(0, 1) == (tx == 96));
    }
}

TEST_CASE("T-SMK-4: no fire through smoke, and fire again once it thins") {
    Field f;
    f.spawn(0, GameplayGrid::cellCentre(50, 100), Rifle1);  // O, soldier 0
    f.spawn(1, GameplayGrid::cellCentre(150, 100), Rifle1); // T, soldier 1
    WorldTestAccess::addCloud(f.w, SmokeSource::Grenade, {100, 100}, 1000);
    bool firedEarly = false;
    Tick firstAgain[2] = {kNeverTick, kNeverTick};
    while (f.w.tick() <= 2200) {
        const Tick t = f.w.tick();
        f.w.step();
        for (const auto& e : f.w.events()) {
            if (e.type != CombatEventType::Shot) continue;
            if (t < 1000) firedEarly = true;
            CAPTURE(t);
            CHECK_FALSE((t >= 1019 && t <= 2189)); // the row is blocked from age 19 until R reaches 200 m
            if (t >= 2190 && firstAgain[e.shooter] == kNeverTick) firstAgain[e.shooter] = t;
        }
        if (t == 2199) CHECK(WorldTestAccess::cloudCount(f.w) == 1);
        if (t == 2200) CHECK(WorldTestAccess::cloudCount(f.w) == 0); // removed in step 1b of tick 2,200
    }
    CHECK(firedEarly);
    CHECK(firstAgain[0] == 2190);
    CHECK(firstAgain[1] == 2190);
    CHECK(f.w.soldierAlive(0));
    CHECK(f.w.soldierAlive(1));
}

TEST_CASE("T-SMK-5: the Smoke order with a grenade") {
    Field f;
    const auto sq = f.spawn(0, {100, 100}, Rifle1);
    const Tick t = f.w.tick();
    f.smoke(0, sq, {129, 100});
    f.w.step();
    const CombatEvent* e = find(f.w, CombatEventType::SmokeLaunched);
    REQUIRE(e);
    CHECK(e->squad == sq);
    CHECK(e->shooter == 0);
    CHECK(e->smokeSource == SmokeSource::Grenade);
    CHECK(e->at.x == doctest::Approx(129));
    CHECK(f.w.squads()[sq].smokeCharges == 1);
    CHECK(f.w.squads()[sq].smokeReadyTick == t + 200);
    REQUIRE(f.w.smokeClouds().size() == 1);
    const SmokeCloudView c = f.w.smokeClouds()[0];
    CHECK(c.centre == CellXY{64, 50});
    CHECK(c.startTick == t + 20);
    CHECK(c.radius == 0); // waiting: listed, nothing drawn
    CHECK(c.density == 0);
    CHECK(f.w.smokeDensity({64, 50}) == 0);
    CHECK_FALSE(f.w.squads()[sq].moving); // nothing else about the squad changes
    f.runTo(t + 20);
    CHECK(f.w.smokeDensity({64, 50}) == 1);
    CHECK(coveredCells(f.w, 64, 50) == 1);
    checkLayerMatchesReadApi(f, 64, 50);

    f.runTo(t + 100);
    f.smoke(0, sq, {129, 100});
    f.w.step();
    CHECK(dropped(f.w)); // cooldown
    CHECK(f.w.squads()[sq].smokeCharges == 1);
    f.runTo(t + 200);
    f.smoke(0, sq, {129, 100});
    f.w.step();
    CHECK(find(f.w, CombatEventType::SmokeLaunched));
    CHECK(f.w.squads()[sq].smokeCharges == 0);
    f.runTo(t + 400);
    f.smoke(0, sq, {129, 100});
    f.w.step();
    CHECK(dropped(f.w)); // no charges
    CHECK(f.w.smokeClouds().size() == 2);

    SUBCASE("range, map, broken, pinned, no source, another player") {
        Field g;
        const auto a = g.spawn(0, {100, 100}, Rifle1);
        const auto order = [&](std::uint32_t squad, Vec2 p) {
            g.smoke(0, squad, p);
            g.w.step();
            return find(g.w, CombatEventType::SmokeLaunched) != nullptr;
        };
        CHECK_FALSE(order(a, {131, 100})); // 31 m
        CHECK(dropped(g.w));
        CHECK_FALSE(order(a, {100, -1})); // outside the map
        CHECK(dropped(g.w));
        CHECK_FALSE(order(a, {std::numeric_limits<Scalar>::quiet_NaN(), 100}));
        CHECK(dropped(g.w));
        WorldTestAccess::setBroken(g.w, a, true);
        CHECK_FALSE(order(a, {110, 100}));
        CHECK(dropped(g.w));
        WorldTestAccess::setBroken(g.w, a, false);
        WorldTestAccess::setSuppression(g.w, 0, 70, SuppressionState::Pinned, g.w.tick(), Vec2{300, 100});
        CHECK(order(a, {130, 100})); // pinned may throw (30 m: inclusive)
        const auto truck = g.spawn(0, {200, 100}, Truck);
        CHECK_FALSE(order(truck, {210, 100}));
        CHECK(dropped(g.w));
        // Another player's squad: ignored silently.
        const auto b = g.spawn(0, {300, 300}, Rifle1);
        g.smoke(1, b, {310, 300});
        g.w.step();
        CHECK(g.w.events().empty());
        CHECK(g.w.squads()[b].smokeCharges == 2);
    }
    SUBCASE("the thrower is the living member nearest P") {
        Field g;
        const auto p = g.spawn(0, {100, 100}, Pair, {{100, 140}});
        g.smoke(0, p, {100, 165});
        g.w.step();
        const CombatEvent* l = find(g.w, CombatEventType::SmokeLaunched);
        REQUIRE(l);
        CHECK(l->shooter == 1); // 25 m; the first member is 65 m away
        WorldTestAccess::kill(g.w, 1);
        g.runTo(g.w.tick() + 200);
        g.smoke(0, p, {100, 125}); // the dead member was nearer; the living one is 25 m away
        g.w.step();
        l = find(g.w, CombatEventType::SmokeLaunched);
        REQUIRE(l);
        CHECK(l->shooter == 0);
    }
}

TEST_CASE("T-SMK-6: vehicle dischargers") {
    Field f;
    const auto tank = f.spawn(0, {200, 200}, Mbt); // soldier 0
    f.spawn(1, {700, 200}, Man);                   // soldier 1, the enemy
    const Tick t = f.w.tick();
    f.smoke(0, tank, {300, 200});
    f.w.step();
    const CombatEvent* e = find(f.w, CombatEventType::SmokeLaunched);
    REQUIRE(e);
    CHECK(e->shooter == 0);
    CHECK(e->smokeSource == SmokeSource::Discharger);
    const auto clouds = f.w.smokeClouds();
    REQUIRE(clouds.size() == 3);
    const CellXY centres[] = {{115, 100}, {113, 107}, {113, 92}};
    for (std::size_t k = 0; k < 3; ++k) {
        CHECK(clouds[k].id == k);
        CHECK(clouds[k].centre == centres[k]);
        CHECK(clouds[k].startTick == t + 1);
        CHECK(clouds[k].source == SmokeSource::Discharger);
    }
    const CellXY enemy = cellOf({700, 200}), mbt = cellOf({200, 200});
    for (Tick k = t + 1; k <= t + 40; ++k) {
        CAPTURE(k);
        f.runThrough(k);
        if (k <= t + 9)
            CHECK(f.sight(enemy, mbt) == doctest::Approx(0.5).epsilon(1e-4));
        else
            CHECK(f.sight(enemy, mbt) >= 1);
    }
    f.runTo(t + 50);
    f.smoke(0, tank, {300, 200});
    f.w.step();
    CHECK(dropped(f.w)); // cooldown 100
    f.runTo(t + 100);
    f.smoke(0, tank, {300, 200});
    f.w.step();
    CHECK(find(f.w, CombatEventType::SmokeLaunched));
    f.runTo(t + 200);
    f.smoke(0, tank, {300, 200});
    f.w.step();
    CHECK(dropped(f.w)); // both salvos used
    CHECK(f.w.smokeClouds().size() == 6);

    Field g;
    const auto other = g.spawn(0, {200, 200}, Mbt);
    g.smoke(0, other, {200.5f, 200});
    g.w.step();
    CHECK(dropped(g.w)); // no direction
    CHECK(g.w.squads()[other].smokeCharges == 2);
}

TEST_CASE("T-SMK-9: the cap removes the lowest id; overlapping clouds take the max") {
    Field f;
    for (std::int32_t k = 0; k < 129; ++k)
        WorldTestAccess::addCloud(f.w, SmokeSource::Grenade, {k, 10}, 0);
    REQUIRE(WorldTestAccess::cloudCount(f.w) == 128);
    const auto clouds = f.w.smokeClouds();
    CHECK(clouds.front().id == 1);
    CHECK(clouds.back().id == 128);

    Field g;
    WorldTestAccess::addCloud(g.w, SmokeSource::Grenade, {100, 100}, 0);   // A: age 1,050 at tick 1,050
    WorldTestAccess::addCloud(g.w, SmokeSource::Grenade, {103, 100}, 950); // B: full
    g.runTo(1050);
    CHECK(g.w.smokeDensity({100, 100}) == 1); // max, not 1.5
    CHECK(g.w.smokeDensity({96, 100}) == doctest::Approx(0.5));
    CHECK(g.w.smokeDensity({107, 100}) == 1);
    checkLayerMatchesReadApi(g, 101, 100);
}

TEST_CASE("smoke: taking cover ignores smoke; a world without a grid keeps clouds but no layer") {
    // Smoke is not cover (6.6): the cover rank's hidden test reads the grid only.
    Field f;
    WorldTestAccess::addCloud(f.w, SmokeSource::Grenade, {100, 100}, 0);
    const auto sq = f.spawn(0, GameplayGrid::cellCentre(100, 100), Man);
    f.runThrough(100);
    WorldTestAccess::place(f.w, 0, GameplayGrid::cellCentre(100, 100));
    CHECK(f.sight({100, 100}, {150, 100}) >= 1);
    CHECK(losOpacity(&f.grid, *tables().combat, {100, 100}, {150, 100}) == 0);
    (void)sq;

    World w(WorldConfig{.seed = 1, .data = &tables()});
    w.submit({.tick = 0, .player = 0, .type = CommandType::SpawnSquad, .target = {0, 0}, .unitType = Rifle1});
    w.step();
    // Without a grid a point is still checked for being finite (#95: one onMap() rule for every order).
    w.submit({.tick = w.tick(),
              .player = 0,
              .type = CommandType::Smoke,
              .squad = 0,
              .target = {std::numeric_limits<Scalar>::quiet_NaN(), 0}});
    w.step();
    CHECK_FALSE(find(w, CombatEventType::SmokeLaunched));
    CHECK(find(w, CombatEventType::OrderDropped));
    CHECK(w.smokeClouds().empty());
    w.submit({.tick = w.tick(), .player = 0, .type = CommandType::Smoke, .squad = 0, .target = {-20, 0}});
    w.step();
    CHECK(find(w, CombatEventType::SmokeLaunched)); // any finite point without a grid
    CHECK(w.smokeClouds().size() == 1);
    w.stepN(50);
    CHECK(w.smokeDensity({-10, 0}) == 0); // no grid: smoke covers no cell
    w.stepN(1200);
    CHECK(w.smokeClouds().empty());
}

TEST_CASE("T-SMK-10: smoke is deterministic and in the state hash") {
    const auto run = [](bool withSmoke) {
        Field f; // commands only (no test placement), so the replay reproduces the run
        const std::pair<PlayerId, Vec2> spawns[] = {
            {0, {100, 100}}, {0, {150, 100}}, {1, {100, 300}}, {1, {150, 300}}};
        for (std::uint32_t k = 0; k < 4; ++k)
            f.w.submit({.tick = k,
                        .player = spawns[k].first,
                        .type = CommandType::SpawnSquad,
                        .target = spawns[k].second,
                        .unitType = k % 2 == 0 ? Rifle1 : Mbt});
        if (withSmoke) {
            f.w.submit(
                {.tick = 10, .player = 0, .type = CommandType::Smoke, .squad = 0, .target = {100, 125}});
            f.w.submit(
                {.tick = 12, .player = 0, .type = CommandType::Smoke, .squad = 1, .target = {150, 300}});
            f.w.submit(
                {.tick = 15, .player = 1, .type = CommandType::Smoke, .squad = 3, .target = {150, 100}});
        }
        f.runTo(600);
        CHECK(f.w.smokeClouds().size() == (withSmoke ? 7u : 0u)); // a grenade and two salvos were accepted
        return std::pair{f.w.stateHash(), f.w.replay()};
    };
    const auto [a, replay] = run(true);
    CHECK(a == run(true).first);
    CHECK(a != run(false).first);
    Field f;
    CHECK(World::fromReplay(replay, 600, WorldConfig{.data = &tables(), .grid = &f.grid}).stateHash() == a);

    // Every piece of smoke state moves the hash.
    Field g, h;
    const std::uint64_t before = g.w.stateHash();
    WorldTestAccess::addCloud(g.w, SmokeSource::Grenade, {10, 10}, 5);
    CHECK(g.w.stateHash() != before);
    WorldTestAccess::addCloud(h.w, SmokeSource::Grenade, {10, 11}, 5);
    CHECK(g.w.stateHash() != h.w.stateHash());
}
