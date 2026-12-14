// Destruction v2, hand grenades through windows (#850; docs/design/destruction-v2.md 7.2, 11.2, 12, 14):
// who throws and when (distance limits, storeys, cooldown, count), the one draw (in the window or off the
// frame), the landing `delay_s` later (a room blast on one storey, or an ordinary blast 0.5 m outside the
// wall line, or an ordinary blast at P for a building that is a ruin by then), that it gives no points, the
// hash and snapshot of the grenade state, and replay. T-DV2-9 and T-DV2-13 with grenades.
//
// B0 as in test_sections.cpp (destruction-v2.md 14): a 128 x 128 open grid, the polygon
// [[100,100],[120,100],[120,112],[100,112]] height 7, cells x 50..59, y 50..55, 2 floors, SP 120. Face 2 is
// the north wall (y 112): (55, 55) is a bay of it, its slot centre (111, 111), the wall line y = 112.

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <tuple>
#include <vector>

#include "simcore/building.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/snapshot.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

DataTables makeTables() {
    DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    DataTables d = r.tables;
    applyFixtureBuildingRules(d);
    UnitDef base = d.units[*d.unitIndex("adc_rifle_squad")];
    // A one-man rifle squad that does not die, one that does (hp 1: any hit kills), and a man with no weapon
    // that does not die.
    UnitDef rifle = base;
    rifle.id = "test_rifle";
    rifle.size = 1;
    rifle.hp = 1000000;
    rifle.weapons = {*d.weaponIndex("rifle_556")};
    d.units.push_back(rifle);
    UnitDef dummy = base;
    dummy.id = "test_dummy";
    dummy.size = 1;
    dummy.hp = 1000000;
    dummy.weapons = {};
    d.units.push_back(dummy);
    UnitDef frail = dummy;
    frail.id = "test_man";
    frail.hp = 1;
    d.units.push_back(frail);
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

std::uint32_t weaponId(const char* id) {
    const auto w = tables().weaponIndex(id);
    REQUIRE(w);
    return *w;
}

const DestructionV2Rules::Grenade& rules() {
    return tables().combat->destructionV2.grenade;
}

struct Rig {
    GameplayGrid grid;
    std::vector<MapBuilding> buildings;
    std::unique_ptr<World> world;
    WorldConfig config;
};

struct RigOptions {
    std::uint64_t seed = 7;
    Scalar heightM = 7;
    const DataTables* data = &tables();
};

std::unique_ptr<Rig> rig(RigOptions o = {}) {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    std::vector<MapBuilding> buildings{{.id = "b0",
                                        .kind = "house",
                                        .heightM = o.heightM,
                                        .polygon = {{100, 100}, {120, 100}, {120, 112}, {100, 112}}}};
    for (const CellXY c : polygonCells(buildings[0].polygon, 128))
        g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    g->rebuildCosts(openRules());
    auto r = std::make_unique<Rig>(Rig{*g, std::move(buildings), nullptr, {}});
    r->config = {.seed = o.seed, .data = o.data, .grid = &r->grid, .buildings = &r->buildings};
    r->world = std::make_unique<World>(r->config);
    return r;
}

// A one-man squad of `unitId` for `player` at `at`, on hold fire, spawned and stepped; returns its soldier.
std::uint32_t spawnMan(World& w, const char* unitId, PlayerId player, Vec2 at) {
    w.submit({.tick = w.tick(),
              .player = player,
              .type = CommandType::SpawnSquad,
              .target = at,
              .count = 0,
              .unitType = unit(unitId)});
    w.step();
    const auto si = std::uint32_t(w.squads().size() - 1);
    w.submit({.tick = w.tick(),
              .player = player,
              .type = CommandType::SetFireMode,
              .squad = si,
              .fireMode = FireMode::HoldFire});
    w.step();
    return w.squads()[si].members[0];
}

void fireAtWill(World& w, std::uint32_t soldier) {
    w.submit({.tick = w.tick(),
              .player = w.soldierOwner(soldier),
              .type = CommandType::SetFireMode,
              .squad = w.soldierSquad(soldier),
              .fireMode = FireMode::FireAtWill});
}

std::vector<CombatEvent> eventsOf(const World& w, CombatEventType t) {
    std::vector<CombatEvent> out;
    for (const CombatEvent& e : w.events())
        if (e.type == t) out.push_back(e);
    return out;
}

// One thrower of the rifle unit at `at` (player 0), one man C of `targetUnit` (player 1) on slot `cell`,
// `floor` of B0. Both are placed exactly, the thrower is on hold fire until go().
struct Scene {
    std::unique_ptr<Rig> rig;
    World* w = nullptr;
    std::uint32_t thrower = 0, target = 0, squad = 0;
    void go() { fireAtWill(*w, thrower); }
};

Scene scene(Vec2 at = {111, 121}, std::int32_t floor = 0, RigOptions o = {}, CellXY cell = {55, 55},
            const char* throwerUnit = "test_rifle") {
    Scene s;
    s.rig = rig(o);
    s.w = s.rig->world.get();
    s.target = spawnMan(*s.w, "test_dummy", 1, {111, 150});
    WorldTestAccess::takeSlot(*s.w, s.target, 0, cell, floor);
    s.thrower = spawnMan(*s.w, throwerUnit, 0, at);
    WorldTestAccess::place(*s.w, s.thrower, at);
    s.squad = s.w->soldierSquad(s.thrower);
    return s;
}

// What the thrower did first: threw a grenade, or fired a shot, within `guard` ticks; neither if still
// holding. `tick` is the tick of the step it happened in.
struct First {
    bool threw = false, shot = false;
    Tick tick = 0;
    CombatEvent throwEvent;
};

First stepToFirst(Scene& s, int guard = 400) {
    s.go();
    for (int k = 0; k < guard; ++k) {
        s.w->step();
        for (const CombatEvent& e : s.w->events()) {
            if (e.type == CombatEventType::GrenadeThrown && e.shooter == s.thrower)
                return {true, false, e.tick, e};
            if (e.type == CombatEventType::Shot && e.shooter == s.thrower) return {false, true, e.tick, {}};
        }
    }
    return {};
}

// Runs `ticks` steps counting the GrenadeThrown events of the thrower and noting their ticks.
std::vector<Tick> throwTicks(Scene& s, int ticks, bool* shotAfter = nullptr, std::size_t afterCount = 0) {
    std::vector<Tick> out;
    s.go();
    for (int k = 0; k < ticks; ++k) {
        s.w->step();
        for (const CombatEvent& e : s.w->events()) {
            if (e.type == CombatEventType::GrenadeThrown && e.shooter == s.thrower) out.push_back(e.tick);
            if (shotAfter && e.type == CombatEventType::Shot && e.shooter == s.thrower &&
                out.size() >= afterCount)
                *shotAfter = true;
        }
    }
    return out;
}

constexpr Vec2 kSlot{111, 111};       // the centre of cell (55, 55)
constexpr Vec2 kOutPoint{111, 112.5}; // 0.5 m outside the wall line of face 2

// `n` frail men of `player` placed on slot (cell, floor) of B0, or (when `outside`) on open ground at `at`.
std::vector<std::uint32_t> crowd(World& w, int n, PlayerId player, CellXY cell, std::int32_t floor,
                                 const char* unitId = "test_man") {
    std::vector<std::uint32_t> out;
    for (int k = 0; k < n; ++k)
        w.submit({.tick = w.tick(),
                  .player = player,
                  .type = CommandType::SpawnSquad,
                  .target = {111, 150},
                  .count = 0,
                  .unitType = unit(unitId)});
    const std::size_t first = w.soldierCount();
    w.step();
    for (std::size_t i = first; i < w.soldierCount(); ++i) {
        WorldTestAccess::takeSlot(w, std::uint32_t(i), 0, cell, floor);
        out.push_back(std::uint32_t(i));
    }
    return out;
}

std::vector<std::uint32_t> crowdOutside(World& w, int n, PlayerId player, Vec2 at,
                                        const char* unitId = "test_man") {
    std::vector<std::uint32_t> out;
    for (int k = 0; k < n; ++k)
        w.submit({.tick = w.tick(),
                  .player = player,
                  .type = CommandType::SpawnSquad,
                  .target = {111, 150},
                  .count = 0,
                  .unitType = unit(unitId)});
    const std::size_t first = w.soldierCount();
    w.step();
    for (std::size_t i = first; i < w.soldierCount(); ++i) {
        WorldTestAccess::place(w, std::uint32_t(i), at);
        out.push_back(std::uint32_t(i));
    }
    return out;
}

double deadShare(const World& w, const std::vector<std::uint32_t>& men) {
    int dead = 0;
    for (const std::uint32_t i : men)
        if (!w.soldierAlive(i)) ++dead;
    return double(dead) / double(men.size());
}

// A scene's first throw, one seed: `in` of the GrenadeThrown event, or nullopt if he did not throw.
std::optional<bool> firstThrowIn(std::uint64_t seed, std::int32_t floor) {
    Scene s = scene({111, 121}, floor, {.seed = seed});
    const First f = stepToFirst(s);
    if (!f.threw) return std::nullopt;
    return f.throwEvent.interior;
}

} // namespace

TEST_CASE("T-DV2-9: a rifleman 10 m from a man in a ground-floor window throws instead of firing") {
    Scene s = scene();
    World& w = *s.w;
    REQUIRE(w.sectionsOn());
    CHECK(w.grenadesLeft(s.squad) == 4); // per_squad
    const First f = stepToFirst(s);
    REQUIRE(f.threw);
    const CombatEvent& e = f.throwEvent;
    CHECK(e.shooter == s.thrower);
    CHECK(e.target == s.target);
    CHECK(e.building == 0);
    CHECK(e.cell == CellXY{55, 55});
    CHECK(e.storey == 0);
    CHECK(e.weapon == weaponId("frag_grenade"));
    // Instead of firing: no Shot from him in that step, his grenades are 3, he may throw again in 200 ticks,
    // and the grenade is in the air for 40 ticks.
    for (const CombatEvent& ev : w.events())
        CHECK_FALSE((ev.type == CombatEventType::Shot && ev.shooter == s.thrower));
    CHECK(w.grenadesLeft(s.squad) == 3);
    CHECK(w.soldierGrenadeReadyTick(s.thrower) == f.tick + 200);
    REQUIRE(w.grenadesInFlight().size() == 1);
    CHECK(w.grenadesInFlight()[0].thrower == s.thrower);
    CHECK(w.grenadesInFlight()[0].landTick == f.tick + 40);
    CHECK(w.grenadesInFlight()[0].in == e.interior);
    // His weapon cooldown is set as for a shot (the rifle's, 20 ticks): his next action is a shot.
    CHECK(WorldTestAccess::cooldown(w, s.thrower) > 0);
    CHECK(w.soldierLastShotTick(s.thrower) == f.tick); // throwing reveals him, as a shot does
}

TEST_CASE("T-DV2-9: it lands 40 ticks later: in at the slot centre (interior), out 0.5 m outside the wall") {
    std::optional<std::uint64_t> seedIn, seedOut;
    for (std::uint64_t seed = 1; seed < 60 && !(seedIn && seedOut); ++seed) {
        const auto in = firstThrowIn(seed, 0);
        REQUIRE(in.has_value());
        (*in ? seedIn : seedOut) = seed;
    }
    REQUIRE(seedIn);
    REQUIRE(seedOut);
    for (const bool in : {true, false}) {
        Scene s = scene({111, 121}, 0, {.seed = in ? *seedIn : *seedOut});
        const First f = stepToFirst(s);
        REQUIRE(f.threw);
        REQUIRE(f.throwEvent.interior == in);
        CHECK(f.throwEvent.at == (in ? kSlot : kOutPoint));
        // 39 steps later nothing has landed (the landing tick is f.tick + 40).
        for (int k = 0; k < 39; ++k) {
            s.w->step();
            for (const CombatEvent& e : s.w->events())
                CHECK_FALSE((e.type == CombatEventType::Impact && e.shooter == s.thrower &&
                             e.weapon == weaponId("frag_grenade")));
        }
        s.w->step();
        std::vector<CombatEvent> impacts;
        for (const CombatEvent& e : s.w->events())
            if (e.type == CombatEventType::Impact && e.weapon == weaponId("frag_grenade"))
                impacts.push_back(e);
        REQUIRE(impacts.size() == 1);
        CHECK(impacts[0].tick == f.tick + 40);
        CHECK(impacts[0].shooter == s.thrower);
        CHECK(impacts[0].at == (in ? kSlot : kOutPoint));
        CHECK(impacts[0].interior == in);
        CHECK_FALSE(impacts[0].indirect);
        CHECK(s.w->grenadesInFlight().empty());
    }
}

TEST_CASE("T-DV2-9: the draw: 0.7 of the throws at storey 0 go in, 0.4 at storey 1") {
    for (const std::int32_t floor : {0, 1}) {
        int in = 0, n = 300;
        for (std::uint64_t seed = 1; seed <= std::uint64_t(n); ++seed) {
            const auto r = firstThrowIn(seed, floor);
            REQUIRE(r.has_value());
            if (*r) ++in;
        }
        const double rate = double(in) / n, p = rules().inWindow[std::size_t(floor)];
        INFO("storey " << floor << " in " << in << " of " << n);
        CHECK(p == doctest::Approx(floor == 0 ? 0.7 : 0.4));
        CHECK(std::abs(rate - p) < 0.09); // 4 sigma of 300 draws
    }
}

TEST_CASE(
    "T-DV2-9: a room blast hits the men of its storey by f(d) x 0.9 and nobody else; nothing is damaged") {
    Scene s = scene();
    World& w = *s.w;
    std::vector<std::vector<std::uint32_t>> rows;
    for (const CellXY c : {CellXY{55, 55}, CellXY{53, 55}, CellXY{51, 55}, CellXY{50, 55}})
        rows.push_back(crowd(w, 600, 1, c, 0));
    const auto upstairs = crowd(w, 300, 1, {55, 55}, 1);
    const auto outside = crowdOutside(w, 300, 1, {111, 113}); // 2 m from P, outside the wall
    const std::int32_t damage = w.buildingDamage(0);
    std::vector<std::int32_t> sections;
    for (std::uint32_t i = 0; i < w.sectionCount(0); ++i)
        sections.push_back(w.sectionAt(0, i).points);
    const std::int32_t fp0 = w.floorPoints(0, 0), fp1 = w.floorPoints(0, 1);
    WorldTestAccess::addGrenade(w, s.thrower, 0, kSlot, 0, true, w.tick());
    w.step();
    // d = 0, 4, 8, 10 m: f = 1, 6/7, 2/7, 0; x room_exposure 0.9.
    const double expect[] = {0.9, 0.9 * 6.0 / 7.0, 0.9 * 2.0 / 7.0, 0.0};
    for (std::size_t k = 0; k < rows.size(); ++k) {
        INFO("row " << k);
        CHECK(std::abs(deadShare(w, rows[k]) - expect[k]) < 0.06);
    }
    CHECK(deadShare(w, rows[3]) == 0.0);
    CHECK(deadShare(w, upstairs) == 0.0);
    CHECK(deadShare(w, outside) == 0.0);
    // No points to anything: D, every section, the storeys, every face are as they were.
    CHECK(w.buildingDamage(0) == damage);
    for (std::uint32_t i = 0; i < w.sectionCount(0); ++i)
        CHECK(w.sectionAt(0, i).points == sections[i]);
    CHECK(w.floorPoints(0, 0) == fp0);
    CHECK(w.floorPoints(0, 1) == fp1);
    CHECK(w.buildingState(0) == 0);
    const auto impacts = eventsOf(w, CombatEventType::Impact);
    REQUIRE(impacts.size() == 1);
    CHECK(impacts[0].interior);
    CHECK(impacts[0].at == kSlot);
}

TEST_CASE("T-DV2-9: the room blast's suppression: weapon x (1 - d / 15 m) on its storey, none elsewhere") {
    Scene s = scene();
    World& w = *s.w;
    // Men who do not die (so no one is suppressed by a casualty): one on each of the room's cells, one
    // upstairs on the same cell, one outside 2 m from P.
    const auto at0 = crowd(w, 1, 1, {55, 55}, 0, "test_dummy");
    const auto at4 = crowd(w, 1, 1, {53, 55}, 0, "test_dummy");
    const auto at10 = crowd(w, 1, 1, {50, 55}, 0, "test_dummy");
    const auto upstairs = crowd(w, 1, 1, {55, 55}, 1, "test_dummy");
    const auto outside = crowdOutside(w, 1, 1, {111, 113}, "test_dummy");
    for (const auto& g : {at0, at4, at10, upstairs, outside})
        REQUIRE(w.soldierSuppression(g[0]) == 0);
    const Scalar supp = Scalar(tables().weapons[weaponId("frag_grenade")].suppression);
    WorldTestAccess::addGrenade(w, s.thrower, 0, kSlot, 0, true, w.tick());
    w.step();
    CHECK(w.soldierSuppression(at0[0]) == doctest::Approx(double(supp)));
    CHECK(w.soldierSuppression(at4[0]) == doctest::Approx(double(supp * (1 - 4.0f / 15.0f))));
    CHECK(w.soldierSuppression(at10[0]) == doctest::Approx(double(supp * (1 - 10.0f / 15.0f))));
    CHECK(w.soldierSuppression(upstairs[0]) == 0);
    CHECK(w.soldierSuppression(outside[0]) == 0);
}

TEST_CASE("T-DV2-9: the room blast has no friend: the thrower's own men in the room are hit too") {
    Scene s = scene();
    World& w = *s.w;
    const auto own = crowd(w, 200, 0, {55, 55}, 0);
    WorldTestAccess::addGrenade(w, s.thrower, 0, kSlot, 0, true, w.tick());
    w.step();
    CHECK(deadShare(w, own) > 0.8);
}

TEST_CASE("T-DV2-9: a grenade that misses the window is an ordinary blast outside: the room mostly lives") {
    Scene s = scene();
    World& w = *s.w;
    const auto room = crowd(w, 600, 1, {55, 55}, 0);
    WorldTestAccess::addGrenade(w, s.thrower, 0, kOutPoint, 0, false, w.tick());
    w.step();
    // he_exposure.outside (0.15) at 1.5 m (inside inner_m 3): p = 0.15, not the room's 0.9.
    const double outside = tables().combat->garrison.heExposureOutside;
    CHECK(std::abs(deadShare(w, room) - outside) < 0.06);
    const auto impacts = eventsOf(w, CombatEventType::Impact);
    REQUIRE(impacts.size() == 1);
    CHECK_FALSE(impacts[0].interior);
    CHECK(impacts[0].at == kOutPoint);
    CHECK(w.buildingDamage(0) == 0);
}

TEST_CASE("T-DV2-9: a building ruined before the landing: an ordinary blast at P, not a room blast") {
    Scene s = scene();
    World& w = *s.w;
    const auto room = crowd(w, 300, 1, {55, 55}, 0);
    WorldTestAccess::addGrenade(w, s.thrower, 0, kSlot, 0, true, w.tick() + 3);
    WorldTestAccess::addBuildingDamage(w, 0, 100000, s.thrower, weaponId("mortar_81"));
    int impacts = 0;
    for (int k = 0; k < 4; ++k) {
        w.step();
        for (const CombatEvent& e : w.events())
            if (e.type == CombatEventType::Impact && e.weapon == weaponId("frag_grenade")) {
                ++impacts;
                CHECK_FALSE(e.interior);
                CHECK(e.at == kSlot);
            }
    }
    CHECK(w.buildingState(0) == int(BuildingDamageState::Ruined)); // the ruin came before the landing
    CHECK(impacts == 1);
    CHECK(w.grenadesInFlight().empty());
    (void)room;
}

TEST_CASE("T-DV2-9: range limits: 10 m and 25 m throw, 9 m and 26 m fire") {
    for (const auto& [dist, throws] :
         {std::pair<float, bool>{9, false}, {10, true}, {25, true}, {26, false}}) {
        INFO("distance " << dist);
        Scene s = scene({111, 111 + dist});
        const First f = stepToFirst(s);
        CHECK(f.threw == throws);
        CHECK(f.shot == !throws);
        if (!throws) {
            // and he does not throw on the following ticks either (the rifle fires at 9 m and at 26 m)
            for (int k = 0; k < 60; ++k) {
                s.w->step();
                CHECK(eventsOf(*s.w, CombatEventType::GrenadeThrown).empty());
            }
            CHECK(s.w->grenadesLeft(s.squad) == 4);
        }
    }
}

TEST_CASE("T-DV2-9: storeys: storey 1 is thrown at, storey 2 of a three-storey house is not") {
    {
        Scene s = scene({111, 121}, 1);
        const First f = stepToFirst(s);
        REQUIRE(f.threw);
        CHECK(f.throwEvent.storey == 1);
    }
    {
        Scene s = scene({111, 121}, 2, {.heightM = 11});
        REQUIRE(s.w->buildingInfo(0).floors == 3);
        const First f = stepToFirst(s);
        CHECK_FALSE(f.threw);
        CHECK(f.shot);
    }
}

TEST_CASE("T-DV2-9: four grenades, 200 ticks apart at the least, then he fires") {
    Scene s = scene();
    bool shotAfter = false;
    const std::vector<Tick> ticks = throwTicks(s, 1500, &shotAfter, 4);
    REQUIRE(ticks.size() == 4);
    for (std::size_t k = 1; k < ticks.size(); ++k)
        CHECK(ticks[k] - ticks[k - 1] >= 200);
    CHECK(s.w->grenadesLeft(s.squad) == 0);
    CHECK(shotAfter); // after the fourth he fires at the man in the window
    // No fifth throw in a longer run.
    CHECK(throwTicks(s, 600).empty());
}

TEST_CASE("T-DV2-9: not thrown: pinned, inside a building, not a carrier class, target outside, v2 off") {
    SUBCASE("pinned") {
        Scene s = scene();
        WorldTestAccess::setSuppression(*s.w, s.thrower, Scalar(70), SuppressionState::Pinned, s.w->tick(),
                                        std::nullopt);
        const First f = stepToFirst(s, 100);
        CHECK_FALSE(f.threw);
        CHECK(s.w->grenadesLeft(s.squad) == 4);
    }
    SUBCASE("the thrower is inside a building") {
        Scene s = scene();
        WorldTestAccess::takeSlot(*s.w, s.thrower, 0, {50, 55},
                                  0); // another slot of B0, 10 m from the target
        const First f = stepToFirst(s, 100);
        CHECK_FALSE(f.threw);
        CHECK(s.w->grenadesLeft(s.squad) == 4);
    }
    SUBCASE("a tank is not a carrier") {
        Scene s = scene({111, 121}, 0, {}, {55, 55}, "adc_mbt");
        CHECK(s.w->grenadesLeft(s.squad) == 0);
        const First f = stepToFirst(s, 100);
        CHECK_FALSE(f.threw);
    }
    SUBCASE("the target is in the open") {
        Scene s = scene();
        WorldTestAccess::kill(*s.w, s.target); // the man in the window dies; another stands in the open
        const std::uint32_t open = spawnMan(*s.w, "test_dummy", 1, {111, 113});
        WorldTestAccess::place(*s.w, open, {111, 113});
        const First f = stepToFirst(s, 100);
        CHECK_FALSE(f.threw);
    }
    SUBCASE("a world without the destruction_v2 block") {
        DataTables off = tables();
        off.combat->destructionV2 = {};
        Scene s = scene({111, 121}, 0, {.data = &off});
        CHECK_FALSE(s.w->sectionsOn());
        CHECK(s.w->grenadesLeft(s.squad) == 0);
        const First f = stepToFirst(s, 100);
        CHECK_FALSE(f.threw);
    }
}

TEST_CASE("T-DV2-9: each condition of the throw, one at a time, called as step 4 calls it") {
    // The control: everything holds, so he throws (and a second call, with his grenade in the air and the
    // cooldown running, does not).
    {
        Scene s = scene();
        CHECK(WorldTestAccess::throwGrenade(*s.w, s.thrower, s.target));
        CHECK(s.w->grenadesLeft(s.squad) == 3);
        CHECK_FALSE(WorldTestAccess::throwGrenade(*s.w, s.thrower, s.target)); // not ready for 200 ticks
    }
    const auto refused = [](auto mutate) {
        Scene s = scene();
        mutate(s);
        return !WorldTestAccess::throwGrenade(*s.w, s.thrower, s.target) && s.w->grenadesInFlight().empty();
    };
    CHECK(refused([](Scene& s) { WorldTestAccess::setGrenades(*s.w, s.squad, 0); }));
    CHECK(refused([](Scene& s) { WorldTestAccess::setGrenadeReady(*s.w, s.thrower, s.w->tick() + 1); }));
    CHECK(refused([](Scene& s) { WorldTestAccess::setBroken(*s.w, s.squad, true); }));
    CHECK(refused([](Scene& s) {
        WorldTestAccess::setSuppression(*s.w, s.thrower, Scalar(70), SuppressionState::Pinned, s.w->tick(),
                                        std::nullopt);
    }));
    CHECK(refused([](Scene& s) { WorldTestAccess::takeSlot(*s.w, s.thrower, 0, {50, 55}, 0); })); // inside B0
    CHECK(refused([](Scene& s) { WorldTestAccess::place(*s.w, s.thrower, {111, 120.9F}); }));     // 9.9 m
    CHECK(refused([](Scene& s) { WorldTestAccess::place(*s.w, s.thrower, {111, 136.1F}); }));     // 25.1 m
    CHECK(refused([](Scene& s) { WorldTestAccess::takeSlot(*s.w, s.target, 0, {55, 55}, 2); }));  // storey 2
    {
        // A man in the open, 10 m away, is no target for a grenade.
        Scene s = scene();
        const std::uint32_t open = spawnMan(*s.w, "test_dummy", 1, {111, 113});
        WorldTestAccess::place(*s.w, open, {111, 111});
        CHECK_FALSE(WorldTestAccess::throwGrenade(*s.w, s.thrower, open));
        CHECK(s.w->grenadesLeft(s.squad) == 4);
    }
}

TEST_CASE("T-DV2-9: who carries: infantry and engineer squads 4, a tank and a generic squad none") {
    auto r = rig();
    World& w = *r->world;
    for (const char* id : {"adc_rifle_squad", "adc_combat_engineers", "adc_mbt", "adc_mg_team"})
        w.submit({.tick = 0,
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = {30, 30},
                  .count = 0,
                  .unitType = unit(id)});
    w.submit({.tick = 0, .player = 0, .type = CommandType::SpawnSquad, .target = {60, 30}, .count = 3});
    w.step();
    REQUIRE(w.squads().size() == 5);
    CHECK(w.grenadesLeft(0) == 4);
    CHECK(w.grenadesLeft(1) == 4);
    CHECK(w.grenadesLeft(2) == 0);
    CHECK(w.grenadesLeft(3) == 4); // an MG team is infantry
    CHECK(w.grenadesLeft(4) == 0);
}

TEST_CASE("T-DV2-12: the grenade state is in the hash and the snapshot, and a bad one is refused") {
    Scene a = scene(), b = scene();
    REQUIRE(a.w->stateHash() == b.w->stateHash());
    SUBCASE("hash") {
        WorldTestAccess::setGrenades(*a.w, a.squad, 2);
        CHECK(a.w->stateHash() != b.w->stateHash());
        WorldTestAccess::setGrenades(*a.w, a.squad, 4);
        CHECK(a.w->stateHash() == b.w->stateHash());
        WorldTestAccess::setGrenadeReady(*a.w, a.thrower, 50);
        CHECK(a.w->stateHash() != b.w->stateHash());
        WorldTestAccess::setGrenadeReady(*a.w, a.thrower, 0);
        CHECK(a.w->stateHash() == b.w->stateHash());
        WorldTestAccess::addGrenade(*a.w, a.thrower, 0, kSlot, 0, true, a.w->tick() + 5);
        const std::uint64_t one = a.w->stateHash();
        CHECK(one != b.w->stateHash());
        WorldTestAccess::addGrenade(*b.w, b.thrower, 0, kSlot, 0, false, b.w->tick() + 5);
        CHECK(one != b.w->stateHash()); // `in` is state
        auto c = scene();
        WorldTestAccess::addGrenade(*c.w, c.thrower, 0, kSlot, 0, true, c.w->tick() + 6);
        CHECK(one != c.w->stateHash()); // and so is the landing tick
    }
    SUBCASE("round trip with a grenade in the air") {
        const First f = stepToFirst(a);
        REQUIRE(f.threw);
        REQUIRE(a.w->grenadesInFlight().size() == 1);
        auto loaded = World::loadSnapshot(a.w->saveSnapshot(), a.rig->config);
        REQUIRE(loaded.has_value());
        CHECK(loaded->stateHash() == a.w->stateHash());
        CHECK(loaded->grenadesInFlight() == a.w->grenadesInFlight());
        CHECK(loaded->grenadesLeft(a.squad) == 3);
        CHECK(loaded->soldierGrenadeReadyTick(a.thrower) == f.tick + 200);
        // and it lands the same way from the loaded world
        for (int k = 0; k < 60; ++k) {
            a.w->step();
            loaded->step();
            REQUIRE(loaded->stateHash() == a.w->stateHash());
        }
    }
    SUBCASE("refused") {
        const auto refused = [&](auto mutate) {
            Scene s = scene();
            mutate(s);
            return !World::loadSnapshot(s.w->saveSnapshot(), s.rig->config).has_value();
        };
        const auto flight = [](Scene& s, Vec2 at, std::int32_t storey, bool in, Tick land) {
            WorldTestAccess::addGrenade(*s.w, s.thrower, 0, at, storey, in, land);
        };
        // a good one loads
        CHECK_FALSE(refused([&](Scene& s) { flight(s, kSlot, 0, true, s.w->tick() + 5); }));
        CHECK_FALSE(refused([&](Scene& s) { flight(s, kOutPoint, 1, false, s.w->tick() + 40); }));
        CHECK(refused([&](Scene& s) { WorldTestAccess::setGrenades(*s.w, s.squad, 5); })); // > per_squad
        CHECK(refused([&](Scene& s) { WorldTestAccess::setGrenadeReady(*s.w, s.thrower, 5000); })); // too far
        CHECK(refused([&](Scene& s) { flight(s, kSlot, 0, true, s.w->tick() + 41); })); // lands too late
        CHECK(refused([&](Scene& s) { flight(s, kSlot, 0, true, s.w->tick() - 1); }));  // was due already
        CHECK(refused([&](Scene& s) { flight(s, kSlot, 2, true, s.w->tick() + 5); }));  // storey
        CHECK(refused([&](Scene& s) { flight(s, kSlot, -1, true, s.w->tick() + 5); }));
        CHECK(refused([&](Scene& s) { flight(s, {-5, 3}, 0, false, s.w->tick() + 5); }));   // off map
        CHECK(refused([&](Scene& s) { flight(s, {111, 130}, 0, true, s.w->tick() + 5); })); // `in`, not in B0
        CHECK(refused([&](Scene& s) {
            flight(s, kSlot, 0, true, s.w->tick() + 5);
            flight(s, kSlot, 0, true, s.w->tick() + 6); // the same thrower twice
        }));
        CHECK(refused([&](Scene& s) {
            WorldTestAccess::addGrenade(*s.w, 9999, 0, kSlot, 0, true, s.w->tick() + 5); // no such man
        }));
        CHECK(refused([&](Scene& s) {
            WorldTestAccess::addGrenade(*s.w, s.thrower, 7, kSlot, 0, true, s.w->tick() + 5); // no building 7
        }));
    }
}

TEST_CASE("T-DV2-13: a replay with a garrison and grenades thrown at it matches, twice, and by replay") {
    const auto setup = [](Rig& r) {
        World& w = *r.world;
        w.submit({.tick = 0, .player = 1, .type = CommandType::SpawnSquad, .target = {111, 90}, .count = 6});
        w.submit({.tick = 0,
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = {111, 134},
                  .count = 0,
                  .unitType = unit("adc_rifle_squad")});
        w.step();
        w.submit({.tick = 1, .player = 1, .type = CommandType::Garrison, .squad = 0, .target = {110, 106}});
    };
    int thrown = 0;
    const auto run = [&](bool count) {
        auto r = rig();
        setup(*r);
        for (int k = 0; k < 1500; ++k) {
            r->world->step();
            if (count) thrown += int(eventsOf(*r->world, CombatEventType::GrenadeThrown).size());
        }
        return std::make_tuple(r->world->stateHash(), r->world->buildingDamage(0), r->world->tick());
    };
    const auto a = run(true), b = run(false);
    CHECK(a == b);
    CHECK(thrown > 0); // the run really threw grenades
    auto r1 = rig(), r2 = rig();
    setup(*r1);
    setup(*r2);
    r1->world->stepN(1500);
    const World replayed = World::fromReplay(r1->world->replay(), r1->world->tick(), r2->config);
    CHECK(replayed.stateHash() == r1->world->stateHash());
}
