// Garrisons S2 (#226; docs/design/buildings.md 4-6, 9-12, 15-16): the Garrison order, the door step, slots,
// reslots, orders while inside, the exit and breaking inside. T-BLD-2 and 7-12 are the design's acceptance
// tests; the rest pin the edges this lane had to choose (16, and the notes in garrison.cpp).
//
// Unless stated (buildings.md 15): a 128 x 128 grid (256 m), open terrain, building B0 = the polygon
// [[100,100],[120,100],[120,112],[100,112]] height 7 (cells x 50..59, y 50..55, 2 floors, capacity 12, 28
// facade cells, 32 doors), generic infantry of player 0, combat rules as shipped.

#include <doctest/doctest.h>

#include <algorithm>
#include <functional>
#include <limits>
#include <memory>
#include <optional>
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

// The shipped data plus `test_rifleman`: one infantry soldier with a rifle_556 (T-BLD-10's "the man of
// T-BLD-2 armed with rifle_556").
const DataTables& tables() {
    static const DataTables t = [] {
        DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
        REQUIRE(r.ok());
        DataTables d = r.tables;
        applyFixtureBuildingRules(d);
        UnitDef u = d.units[*d.unitIndex("adc_rifle_squad")];
        u.id = "test_rifleman";
        u.size = 1;
        u.weapons = {*d.weaponIndex("rifle_556")};
        d.units.push_back(u);
        // S3 (#227): T-BLD-5/6's "target 1,000 hp, unarmed", and shooters whose weapons copy rifle_556 and
        // hmg_127 but fire once a tick, so 20,000 trials take 20,000 ticks.
        UnitDef dummy = u;
        dummy.id = "test_dummy";
        dummy.hp = 1000000; // survives 20,000 trials
        dummy.weapons = {};
        d.units.push_back(dummy);
        dummy.id = "test_dummy_pair"; // two of them in one squad
        dummy.size = 2;
        d.units.push_back(dummy);
        for (const char* base : {"rifle_556", "hmg_127"}) {
            WeaponDef fast = d.weapons[*d.weaponIndex(base)];
            fast.id = std::string("fast_") + base;
            fast.roundsPerMinute = 1200;
            d.weapons.push_back(fast);
            UnitDef shooter = u;
            shooter.id = std::string("test_fast_") + base;
            shooter.weapons = {static_cast<std::uint32_t>(d.weapons.size() - 1)};
            d.units.push_back(shooter);
        }
        return d;
    }();
    return t;
}

std::uint32_t unit(const char* id) {
    const auto u = tables().unitIndex(id);
    REQUIRE(u);
    return *u;
}

MapBuilding building(std::vector<MapPoint> polygon, Scalar heightM) {
    return {.id = "b", .kind = "house", .heightM = heightM, .polygon = std::move(polygon)};
}

MapBuilding b0() {
    return building({{100, 100}, {120, 100}, {120, 112}, {100, 112}}, 7);
}

// A grid with the buildings marked as the map loader marks them, its World and the inputs the World points
// at.
struct Rig {
    GameplayGrid grid;
    std::vector<MapBuilding> buildings;
    std::unique_ptr<World> world;
    WorldConfig config;
};

// `dress` adds other features (S3's hedges) before the costs are built.
std::unique_ptr<Rig> rig(std::vector<MapBuilding> buildings = {b0()}, std::uint32_t size = 128,
                         const std::function<void(GameplayGrid&)>& dress = {}) {
    auto g = GameplayGrid::create(size, size);
    REQUIRE(g);
    for (const MapBuilding& b : buildings)
        for (const CellXY c : polygonCells(b.polygon, size))
            g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    if (dress) dress(*g);
    g->rebuildCosts(openRules());
    auto r = std::make_unique<Rig>(Rig{*g, std::move(buildings), nullptr, {}});
    r->config = {.seed = 7, .data = &tables(), .grid = &r->grid, .buildings = &r->buildings};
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

// Steps until squad s is Garrisoned (at most `limit` ticks); returns the tick its GarrisonEntered came on.
Tick runUntilGarrisoned(World& w, std::uint32_t s, std::uint32_t limit = 1000) {
    for (std::uint32_t k = 0; k < limit; ++k) {
        w.step();
        if (hadEvent(w, CombatEventType::GarrisonEntered, s)) return w.tick() - 1;
    }
    FAIL("squad never garrisoned");
    return kNeverTick;
}

// T-BLD-2's one-man squad (generic, or `unitType`), placed exactly at (111, 79) and ordered in on tick 1.
// Returns its entry tick g.
Tick garrisonOneMan(World& w, std::uint32_t unitType = kNoUnitType) {
    w.submit(spawn(0, {111, 79}, 1, w.tick(), unitType));
    w.step();
    const auto i = static_cast<std::uint32_t>(w.soldierCount() - 1);
    WorldTestAccess::place(w, i, {111, 79});
    w.submit(order(CommandType::Garrison, w.soldierSquad(i), {110, 106}, w.tick()));
    return runUntilGarrisoned(w, w.soldierSquad(i));
}

// buildings.md 6.2's slot order of B0 against Qc, computed independently of the World.
std::vector<SoldierSlot> slotOrderB0(const World& w, CellXY qc) {
    std::vector<SoldierSlot> out;
    for (const CellXY c : w.buildingInfo(0).facade)
        for (std::int32_t f = 0; f < 2; ++f)
            out.push_back({0, c, f});
    std::sort(out.begin(), out.end(), [&](const SoldierSlot& a, const SoldierSlot& b) {
        const auto d = [&](CellXY c) { return (c.x - qc.x) * (c.x - qc.x) + (c.y - qc.y) * (c.y - qc.y); };
        if (d(a.cell) != d(b.cell)) return d(a.cell) < d(b.cell);
        if (a.floor != b.floor) return a.floor > b.floor;
        if (a.cell.y != b.cell.y) return a.cell.y < b.cell.y;
        return a.cell.x < b.cell.x;
    });
    return out;
}

bool sameSlot(const std::optional<SoldierSlot>& s, std::uint32_t b, CellXY c, std::int32_t floor) {
    return s && s->building == b && s->cell == c && s->floor == floor;
}

} // namespace

TEST_CASE("T-BLD-2: one man enters on tick 163 at the north window upstairs") {
    auto r = rig();
    World& w = *r->world;
    REQUIRE(w.buildingCapacity(0) == 12);
    w.submit(spawn(0, {111, 79}, 1));
    w.step();
    WorldTestAccess::place(w, 0, {111, 79});
    w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
    w.step();
    CHECK(w.squadGarrison(0).state == GarrisonState::Approaching);
    CHECK(w.squadGarrison(0).building == 0);
    CHECK(w.squadGarrison(0).door == CellXY{55, 49});
    const Tick g = runUntilGarrisoned(w, 0);
    CHECK(g >= 1 + 163 - 2); // 224 ticks at 1.6 m/s (#822: 2.2 m/s)
    CHECK(g <= 1 + 163 + 2);
    CHECK(sameSlot(w.soldierSlot(0), 0, {55, 55}, 1));
    CHECK(w.soldierPosition(0).x == doctest::Approx(111));
    CHECK(w.soldierPosition(0).y == doctest::Approx(111));
    CHECK(w.squadGarrison(0).state == GarrisonState::Garrisoned);
    CHECK(w.buildingOccupants(0) == 1);
    CHECK(w.buildingOwner(0) == std::optional<PlayerId>(0));
    REQUIRE(w.squadCoverThreat(0));
    CHECK(cellOf(*w.squadCoverThreat(0)) == CellXY{55, 98}); // rule 4: (111, ~97) + (0, 1) x 100
    CHECK_FALSE(w.squads()[0].moving);
    CHECK_FALSE(w.soldierCoverCell(0));
    // Inside, he does not move.
    w.stepN(50);
    CHECK(w.soldierPosition(0).y == doctest::Approx(111));
}

TEST_CASE("T-BLD-2: a 4-man squad enters one per door interval, leader first, into the first four slots") {
    auto r = rig();
    World& w = *r->world;
    w.submit(spawn(0, {111, 79}, 4));
    w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
    std::vector<Tick> entered(4, kNeverTick);
    Tick garrisoned = kNeverTick;
    for (int k = 0; k < 1000 && garrisoned == kNeverTick; ++k) {
        w.step();
        for (std::uint32_t i = 0; i < 4; ++i) {
            if (entered[i] == kNeverTick && w.soldierSlot(i)) entered[i] = w.tick() - 1;
            CHECK_FALSE(w.soldierCoverCell(i)); // nobody takes cover: the first entry ends the move, no halt
        }
        if (hadEvent(w, CombatEventType::GarrisonEntered, 0)) garrisoned = w.tick() - 1;
    }
    REQUIRE(garrisoned != kNeverTick);
    std::vector<Tick> sorted = entered;
    std::sort(sorted.begin(), sorted.end());
    CHECK(entered[0] == sorted[0]); // the leader first
    for (std::size_t k = 1; k < 4; ++k)
        CHECK(sorted[k] >= sorted[k - 1] + 10);
    CHECK(garrisoned == sorted[3]);
    // The four slots are the first four of the slot order for the stored Q: two north-facade cells on y = 55,
    // upper floor before ground floor in each.
    REQUIRE(w.squadCoverThreat(0));
    const auto order4 = slotOrderB0(w, cellOf(*w.squadCoverThreat(0)));
    for (std::uint32_t k = 0; k < 4; ++k) {
        CHECK(order4[k].cell.y == 55);
        bool held = false;
        for (std::uint32_t i = 0; i < 4; ++i)
            held = held || sameSlot(w.soldierSlot(i), 0, order4[k].cell, order4[k].floor);
        CHECK(held);
    }
    CHECK(w.buildingOccupants(0) == 4);
}

TEST_CASE("T-BLD-7: room at the door, enemy inside, and the refusals at once") {
    auto r = rig({b0(), building({{10, 10}, {14, 10}, {14, 14}, {10, 14}}, 3)});
    World& w = *r->world;
    REQUIRE(w.buildingCapacity(1) == 0);
    w.submit(spawn(0, {111, 79}, 9));
    w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
    runUntilGarrisoned(w, 0);
    REQUIRE(w.buildingOccupants(0) == 9);

    SUBCASE("a 4-man squad is dropped at the door (9 + 4 > 12), halts and takes cover outside") {
        w.submit(spawn(0, {111, 79}, 4, w.tick()));
        w.step();
        w.submit(order(CommandType::Garrison, 1, {110, 106}, w.tick()));
        w.step();
        CHECK_FALSE(dropped(w, 1, CommandType::Garrison)); // accepted: room is found out at the door
        CHECK(w.squadGarrison(1).state == GarrisonState::Approaching);
        bool atDoor = false;
        for (int k = 0; k < 600 && !atDoor; ++k) {
            w.step();
            atDoor = dropped(w, 1, CommandType::Garrison);
        }
        REQUIRE(atDoor);
        CHECK(w.squadGarrison(1).state == GarrisonState::None);
        CHECK_FALSE(w.squads()[1].moving);
        for (const auto m : w.squads()[1].members) {
            CHECK_FALSE(w.soldierSlot(m));
            CHECK(w.soldierCoverCell(m)); // a halt as a Stop: every seeker takes a cover cell
        }
        CHECK(w.buildingOccupants(0) == 9);
    }
    SUBCASE("a 3-man squad fits (12); an enemy man is dropped at the door") {
        w.submit(spawn(0, {111, 79}, 3, w.tick()));
        w.submit(spawn(1, {111, 133}, 1, w.tick()));
        w.step();
        w.submit(order(CommandType::Garrison, 1, {110, 106}, w.tick()));
        w.submit(order(CommandType::Garrison, 2, {110, 106}, w.tick(), 1));
        bool enemyDropped = false, entered = false;
        for (int k = 0; k < 800 && !(enemyDropped && entered); ++k) {
            w.step();
            enemyDropped = enemyDropped || dropped(w, 2, CommandType::Garrison);
            entered = entered || hadEvent(w, CombatEventType::GarrisonEntered, 1);
        }
        CHECK(entered);
        CHECK(enemyDropped);
        CHECK(w.buildingOccupants(0) == 12);
        CHECK(w.buildingOwner(0) == std::optional<PlayerId>(0));
        CHECK(w.squadGarrison(2).state == GarrisonState::None);
    }
    SUBCASE("refused at the command step") {
        const std::uint32_t mbt = unit("adc_mbt");
        w.submit(spawn(0, {60, 60}, 3, w.tick()));      // squad 1: broken below
        w.submit(spawn(0, {80, 60}, 1, w.tick(), mbt)); // squad 2: a tank
        w.submit(spawn(0, {40, 60}, 2, w.tick()));      // squad 3: plain
        w.step();
        WorldTestAccess::setBroken(w, 1, true);
        const Tick t = w.tick();
        w.submit(order(CommandType::Garrison, 3, {50, 50}, t));   // 1: not a building cell
        w.submit(order(CommandType::Garrison, 3, {11, 11}, t));   // 2: capacity 0
        w.submit(order(CommandType::Garrison, 2, {110, 106}, t)); // 3: a vehicle
        w.submit(order(CommandType::Garrison, 1, {110, 106}, t)); // 4: broken
        w.submit(order(CommandType::Garrison, 0, {118, 110}, t)); // 5: already inside B0
        w.step();
        std::uint32_t drops3 = 0;
        for (const CombatEvent& e : w.events())
            drops3 +=
                e.type == CombatEventType::OrderDropped && e.squad == 3 && e.order == CommandType::Garrison;
        CHECK(drops3 == 2);
        CHECK(dropped(w, 2, CommandType::Garrison));
        CHECK(dropped(w, 1, CommandType::Garrison));
        CHECK(dropped(w, 0, CommandType::Garrison));
        CHECK(w.squadGarrison(0).state == GarrisonState::Garrisoned);
        for (std::uint32_t s = 1; s <= 3; ++s)
            CHECK(w.squadGarrison(s).state == GarrisonState::None);
    }
}

TEST_CASE("T-BLD-7: two squads reaching two doors of an empty B0 on the same tick: the lower index enters") {
    auto r = rig();
    World& w = *r->world;
    w.submit(spawn(0, {111, 79}, 7));
    w.submit(spawn(0, {111, 133}, 6));
    w.step();
    // Each squad stacked on one point, the same distance from its door (19.96 m: clear of the 2 m boundary).
    for (const auto m : w.squads()[0].members)
        WorldTestAccess::place(w, m, {111, Scalar(79.04)});
    for (const auto m : w.squads()[1].members)
        WorldTestAccess::place(w, m, {111, Scalar(132.96)});
    w.submit(order(CommandType::Garrison, 0, {110, 106}, w.tick()));
    w.submit(order(CommandType::Garrison, 1, {110, 106}, w.tick()));
    w.step();
    CHECK(w.squadGarrison(0).door == CellXY{55, 49});
    CHECK(w.squadGarrison(1).door == CellXY{55, 56});
    Tick firstIn = kNeverTick, drop = kNeverTick;
    for (int k = 0; k < 600 && (firstIn == kNeverTick || drop == kNeverTick); ++k) {
        w.step();
        if (firstIn == kNeverTick && w.buildingOccupants(0) > 0) firstIn = w.tick() - 1;
        if (dropped(w, 1, CommandType::Garrison)) drop = w.tick() - 1;
    }
    REQUIRE(firstIn != kNeverTick);
    CHECK(drop == firstIn); // 1 in + 6 outside of squad 0 + 6 > 12
    CHECK(w.squadGarrison(0).state == GarrisonState::Entering);
    CHECK(w.squadGarrison(1).state == GarrisonState::None);
}

TEST_CASE("T-BLD-8: exiting one man at a time through the door nearest the order's point") {
    SUBCASE("one man: out, GarrisonExited and state None the same tick; walks from the next") {
        auto r = rig();
        World& w = *r->world;
        garrisonOneMan(w);
        w.stepN(20);
        const Tick t = w.tick();
        w.submit(order(CommandType::Move, 0, {111, 141}, t));
        w.step();
        CHECK(hadEvent(w, CombatEventType::GarrisonExited, 0));
        CHECK(w.squadGarrison(0).state == GarrisonState::None);
        CHECK(w.squadGarrison(0).door == CellXY{55, 56});
        CHECK_FALSE(w.soldierSlot(0));
        CHECK(w.soldierPosition(0).x == doctest::Approx(111));
        CHECK(w.soldierPosition(0).y == doctest::Approx(113));
        CHECK(w.buildingOccupants(0) == 0);
        CHECK_FALSE(w.buildingOwner(0));
        w.step();
        CHECK(w.soldierPosition(0).y > Scalar(113));
    }
    SUBCASE("four men: out at t, t + 10, t + 20, t + 30, leader first; the leader moves meanwhile") {
        auto r = rig();
        World& w = *r->world;
        w.submit(spawn(0, {111, 79}, 4));
        w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
        runUntilGarrisoned(w, 0);
        w.stepN(20); // past the last entry's door interval (one man per interval, in or out)
        const Tick t = w.tick();
        w.submit(order(CommandType::Move, 0, {111, 141}, t));
        std::vector<Tick> out(4, kNeverTick);
        Tick exited = kNeverTick;
        Scalar leaderY = 0;
        for (int k = 0; k < 60; ++k) {
            w.step();
            const Tick now = w.tick() - 1;
            for (std::uint32_t i = 0; i < 4; ++i)
                if (out[i] == kNeverTick && !w.soldierSlot(i)) out[i] = now;
            if (hadEvent(w, CombatEventType::GarrisonExited, 0)) exited = now;
            if (now == t) {
                CHECK(w.squadGarrison(0).state == GarrisonState::Exiting);
                CHECK(w.squadGarrison(0).door == CellXY{55, 56});
                leaderY = w.soldierPosition(0).y;
                CHECK(leaderY == doctest::Approx(113));
            }
            if (now == t + 5) CHECK(w.soldierPosition(0).y > leaderY); // walking while the others wait
        }
        CHECK(out[0] == t);
        CHECK(out[1] == t + 10);
        CHECK(out[2] == t + 20);
        CHECK(out[3] == t + 30);
        CHECK(exited == t + 30);
        CHECK(w.squadGarrison(0).state == GarrisonState::None);
    }
    SUBCASE("Stop to a garrisoned squad: nothing changes, no event") {
        auto a = rig();
        auto b = rig();
        garrisonOneMan(*a->world);
        garrisonOneMan(*b->world);
        a->world->submit(order(CommandType::Stop, 0, {}, a->world->tick()));
        a->world->step();
        b->world->step();
        CHECK(a->world->events().empty());
        CHECK(a->world->stateHash() == b->world->stateHash());
    }
}

TEST_CASE("T-BLD-9: a squad that breaks inside runs out through the door toward its fall-back") {
    auto r = rig();
    World& w = *r->world;
    w.submit(spawn(0, {111, 79}, 4));
    // Fast: the shortest way in, so the men take the windows this test is laid out for (a normal approach
    // keeps beside the house and fills others, formations.md 14.2, #1364).
    Command enter = order(CommandType::Garrison, 0, {110, 106}, 1);
    enter.pace = MovePace::Fast;
    w.submit(enter);
    runUntilGarrisoned(w, 0);
    w.stepN(20);

    SUBCASE("broken: exit with the fall-back stored, leader first, no shots, then south") {
        Vec2 sum{};
        for (std::uint32_t i = 0; i < 4; ++i) {
            CHECK(w.soldierSlot(i)->cell.y == 55);
            sum = sum + w.soldierPosition(i);
            WorldTestAccess::setSuppression(w, i, 85, SuppressionState::Pinned, w.tick(), Vec2{111, 211});
        }
        const Vec2 c = sum * Scalar(0.25);
        CHECK(c.y == doctest::Approx(111));
        const Vec2 away = c - Vec2{111, 211};
        const Vec2 f = c + away * (Scalar(50) / length(away));
        const Tick t = w.tick();
        std::vector<Tick> out(4, kNeverTick);
        for (int k = 0; k < 60; ++k) {
            w.step();
            const Tick now = w.tick() - 1;
            if (now == t) {
                CHECK(hadEvent(w, CombatEventType::SquadBroken, 0));
                CHECK(w.squadGarrison(0).door == CellXY{cellOf(f).x, 49});
            }
            for (const CombatEvent& e : w.events())
                CHECK(e.type != CombatEventType::Shot);
            for (std::uint32_t i = 0; i < 4; ++i)
                if (out[i] == kNeverTick && !w.soldierSlot(i)) {
                    out[i] = now;
                    const Vec2 x = GameplayGrid::cellCentre(std::uint32_t(cellOf(f).x), 49);
                    CHECK(w.soldierPosition(i).x == doctest::Approx(x.x));
                    CHECK(w.soldierPosition(i).y == doctest::Approx(x.y));
                }
        }
        CHECK(c.x >= Scalar(108));
        CHECK(c.x <= Scalar(116));
        CHECK(out[0] == t);
        CHECK(out[1] == t + 10);
        CHECK(out[2] == t + 20);
        CHECK(out[3] == t + 30);
        CHECK(w.squadGarrison(0).state == GarrisonState::None);
        CHECK(w.soldierPosition(0).y < Scalar(95)); // running south
        CHECK(w.squads()[0].fallingBack);           // orders.md 6.2: the stored Run is a run (#121)
    }
    SUBCASE("pinned but not broken stays inside") {
        for (std::uint32_t i = 0; i < 4; ++i)
            WorldTestAccess::setSuppression(w, i, 70, SuppressionState::Pinned, w.tick(), Vec2{111, 211});
        w.stepN(100);
        CHECK(w.squadGarrison(0).state == GarrisonState::Garrisoned);
        CHECK(w.buildingOccupants(0) == 4);
    }
}

TEST_CASE("garrison: a broken garrison with no threat is ordered out with a Move: a run, fast, fallingBack") {
    // orders.md 6.2 rule B (#121), buildings.md 9: no lastThreat, so the break gives no run and the squad
    // stays; the player's Move is stored as a run (not as the plain Move), whatever pace it asked for.
    auto r = rig();
    World& w = *r->world;
    w.submit(spawn(0, {111, 79}, 4));
    w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
    runUntilGarrisoned(w, 0);
    w.stepN(20);
    for (std::uint32_t i = 0; i < 4; ++i)
        WorldTestAccess::setSuppression(w, i, 85, SuppressionState::Pinned, w.tick(), std::nullopt);
    w.step();
    REQUIRE(w.squads()[0].broken);
    REQUIRE_FALSE(w.squads()[0].hasRunFrom);
    CHECK(w.squadGarrison(0).state == GarrisonState::Garrisoned); // no run, no exit
    Command out = order(CommandType::Move, 0, {111, 20}, w.tick());
    out.pace = MovePace::Careful;
    w.submit(out);
    bool ran = false;
    for (int k = 0; k < 400 && !ran; ++k) {
        w.step();
        for (const CombatEvent& e : w.events()) {
            CHECK(e.type != CombatEventType::Shot);
            CHECK(e.type != CombatEventType::OrderDropped);
        }
        ran = !w.soldierSlot(0) && w.squads()[0].moving;
    }
    REQUIRE(ran);
    CHECK(w.squads()[0].fallingBack);
    CHECK(w.squads()[0].pace == MovePace::Fast);
    const Vec2 was = w.soldierPosition(0);
    w.step();
    CHECK(length(w.soldierPosition(0) - was) == doctest::Approx(3.3 / 20).epsilon(1e-2));
}

TEST_CASE("T-BLD-10: the garrison reslots toward a spotted enemy, holds fire while moving, and Faces") {
    auto r = rig();
    World& w = *r->world;
    const Tick g = garrisonOneMan(w, unit("test_rifleman"));
    REQUIRE(sameSlot(w.soldierSlot(0), 0, {55, 55}, 1));
    // g + 1: an unarmed friendly spotter and an unarmed enemy, 20 m apart, south of the house.
    while (w.tick() < g + 1)
        w.step();
    w.submit(spawn(0, {91, 61}, 1, w.tick()));
    w.submit(spawn(1, {111, 61}, 1, w.tick()));
    w.step();
    WorldTestAccess::place(w, 1, {91, 61});
    WorldTestAccess::place(w, 2, {111, 61});
    Tick firstShot = kNeverTick;
    while (w.tick() <= g + 100) {
        w.step();
        for (const CombatEvent& e : w.events())
            if (e.type == CombatEventType::Shot && e.shooter == 0 && firstShot == kNeverTick)
                firstShot = w.tick() - 1;
    }
    CHECK(firstShot == kNeverTick); // the house hides the enemy from the north window
    REQUIRE(w.squadCoverThreat(0));
    CHECK(w.squadCoverThreat(0)->x == doctest::Approx(111));
    CHECK(w.squadCoverThreat(0)->y == doctest::Approx(61));
    CHECK(sameSlot(w.soldierSlot(0), 0, {55, 50}, 1));
    CHECK(w.soldierPosition(0).y == doctest::Approx(101));
    while (w.tick() <= g + 200) {
        w.step();
        for (const CombatEvent& e : w.events())
            if (e.type == CombatEventType::Shot && e.shooter == 0 && firstShot == kNeverTick)
                firstShot = w.tick() - 1;
    }
    REQUIRE(firstShot != kNeverTick);
    CHECK(firstShot >= g + 140);                       // reslot_hold_s: 40 ticks without firing
    CHECK(sameSlot(w.soldierSlot(0), 0, {55, 50}, 1)); // same Q at g + 200: nobody moves
    while (w.tick() < g + 250)
        w.step();
    w.submit(order(CommandType::Face, 0, {111, 211}, w.tick()));
    w.step();
    CHECK(sameSlot(w.soldierSlot(0), 0, {55, 55}, 1));
    CHECK(w.squadGarrison(0).state == GarrisonState::Garrisoned);
}

TEST_CASE("T-BLD-11: orders a garrison refuses, hold fire, and a World without a grid") {
    SUBCASE("a garrisoned mortar section: FireMission, Smoke and Garrison to B0 again are dropped") {
        auto r = rig();
        World& w = *r->world;
        w.submit(spawn(0, {111, 79}, 0, 0, unit("adc_guided_mortar")));
        w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
        runUntilGarrisoned(w, 0);
        const Tick t = w.tick();
        w.submit(order(CommandType::FireMission, 0, {111, 240}, t));
        w.submit(order(CommandType::Smoke, 0, {111, 130}, t));
        w.submit(order(CommandType::Garrison, 0, {110, 106}, t));
        w.step();
        CHECK(dropped(w, 0, CommandType::FireMission));
        CHECK(dropped(w, 0, CommandType::Smoke));
        CHECK(dropped(w, 0, CommandType::Garrison));
        CHECK_FALSE(w.squads()[0].missionActive);
        CHECK(w.squadGarrison(0).state == GarrisonState::Garrisoned);
    }
    SUBCASE("SetFireMode HoldFire: no Shot from the garrison (and shots without it)") {
        for (const bool hold : {false, true}) {
            auto r = rig();
            World& w = *r->world;
            garrisonOneMan(w, unit("test_rifleman"));
            if (hold)
                w.submit({.tick = w.tick(),
                          .type = CommandType::SetFireMode,
                          .squad = 0,
                          .fireMode = FireMode::HoldFire});
            w.submit(spawn(1, {111, 141}, 1, w.tick()));
            w.step();
            WorldTestAccess::place(w, 1, {111, 141});
            std::uint32_t shots = 0;
            for (int k = 0; k < 200; ++k) {
                w.step();
                for (const CombatEvent& e : w.events())
                    shots += e.type == CombatEventType::Shot && e.shooter == 0;
            }
            CHECK((shots > 0) == !hold);
        }
    }
    SUBCASE("no grid: every Garrison is dropped") {
        World w({.seed = 3, .data = &tables()});
        w.submit(spawn(0, {111, 79}, 2));
        w.submit(order(CommandType::Garrison, 0, {110, 106}, 0));
        w.step();
        CHECK(dropped(w, 0, CommandType::Garrison));
        CHECK(w.squadGarrison(0).state == GarrisonState::None);
    }
}

namespace {
// T-BLD-12's battle: a rifle squad garrisons B0; the enemy attacks with a rifle squad, an HMG vehicle and a
// mortar section shelling the house. B0 sits at its usual place on a 512 x 512 grid so the mortar is past its
// minimum range.
void submitHouseBattle(World& w) {
    w.submit(spawn(0, {111, 79}, 0, 0, unit("adc_rifle_squad")));
    w.submit(spawn(1, {111, 330}, 0, 0, unit("edp_rifle_squad")));
    w.submit(spawn(1, {150, 360}, 0, 0, unit("edp_ltv")));
    w.submit(spawn(1, {111, 600}, 0, 0, unit("edp_mortar_team")));
    w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
    w.submit(order(CommandType::Move, 1, {111, 220}, 400, 1));
    w.submit(order(CommandType::Move, 2, {150, 250}, 400, 1));
    w.submit(order(CommandType::FireMission, 3, {110, 106}, 500, 1));
}
} // namespace

TEST_CASE("T-BLD-12: a garrison battle is deterministic and replays") {
    auto a = rig({b0()}, 512);
    auto b = rig({b0()}, 512);
    submitHouseBattle(*a->world);
    submitHouseBattle(*b->world);
    bool entered = false;
    std::uint32_t shotsAtHouse = 0;
    for (int k = 0; k < 2400; ++k) {
        a->world->step();
        b->world->step();
        entered = entered || hadEvent(*a->world, CombatEventType::GarrisonEntered, 0);
        for (const CombatEvent& e : a->world->events())
            shotsAtHouse += e.type == CombatEventType::Shot && a->world->soldierSquad(e.shooter) != 0 &&
                            a->world->soldierSlot(e.target).has_value();
        if (k % 200 == 0) REQUIRE(a->world->stateHash() == b->world->stateHash());
    }
    CHECK(entered);
    CHECK(shotsAtHouse > 0);
    CHECK(a->world->stateHash() == b->world->stateHash());
    const World replayed = World::fromReplay(a->world->replay(), a->world->tick(), a->config);
    CHECK(replayed.stateHash() == a->world->stateHash());
}

TEST_CASE("garrison: Approaching ends on a Move, a halt or a break; garrison state is hashed") {
    auto r = rig();
    World& w = *r->world;
    w.submit(spawn(0, {111, 79}, 3));
    w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
    w.stepN(5);
    REQUIRE(w.squadGarrison(0).state == GarrisonState::Approaching);
    SUBCASE("Move") {
        w.submit(order(CommandType::Move, 0, {60, 60}, w.tick()));
        w.step();
        CHECK(w.squadGarrison(0).state == GarrisonState::None);
        CHECK(w.squadGarrison(0).building == kNoBuilding);
    }
    SUBCASE("a Move to a point that is not finite is dropped: the approach goes on (#95)") {
        w.submit(order(CommandType::Move, 0, {std::numeric_limits<Scalar>::quiet_NaN(), 60}, w.tick()));
        w.step();
        CHECK(dropped(w, 0, CommandType::Move));
        CHECK(w.squadGarrison(0).state == GarrisonState::Approaching);
        CHECK(runUntilGarrisoned(w, 0) != kNeverTick);
    }
    SUBCASE("Stop") {
        w.submit(order(CommandType::Stop, 0, {}, w.tick()));
        w.step();
        CHECK(w.squadGarrison(0).state == GarrisonState::None);
    }
    SUBCASE("break: the built fall-back runs") {
        for (const auto m : w.squads()[0].members)
            WorldTestAccess::setSuppression(w, m, 85, SuppressionState::Pinned, w.tick(), Vec2{111, 211});
        w.step();
        CHECK(w.squads()[0].broken);
        CHECK(w.squadGarrison(0).state == GarrisonState::None);
        CHECK(w.squads()[0].moving);
    }
    SUBCASE("the garrison state is in the state hash") {
        auto other = rig();
        World& v = *other->world;
        v.submit(spawn(0, {111, 79}, 3));
        v.stepN(6);
        w.step();
        // Same squad, same tick, one with the order: the hashes differ (the move alone differs too, so this
        // is a smoke test; the exact fields are listed in World::stateHash()).
        CHECK(v.stateHash() != w.stateHash());
    }
}

TEST_CASE("garrison: Garrison to another building exits first, then approaches and enters it") {
    auto r = rig({b0(), building({{100, 140}, {120, 140}, {120, 152}, {100, 152}}, 7)});
    World& w = *r->world;
    garrisonOneMan(w);
    w.stepN(20);
    w.submit(order(CommandType::Garrison, 0, {110, 146}, w.tick()));
    w.step();
    CHECK(hadEvent(w, CombatEventType::GarrisonExited, 0));
    CHECK(w.soldierPosition(0).y == doctest::Approx(113)); // out through X = (55, 56), nearest the target
    CHECK(w.squadGarrison(0).state == GarrisonState::Approaching);
    CHECK(w.squadGarrison(0).building == 1);
    CHECK(w.squadGarrison(0).door == CellXY{55, 69}); // D: B1's door nearest the centroid
    runUntilGarrisoned(w, 0);
    CHECK(w.soldierSlot(0)->building == 1);
    CHECK(w.buildingOccupants(0) == 0);
    CHECK(w.buildingOccupants(1) == 1);
}

TEST_CASE("garrison: a straggler with a building between him and the door follows the approach path in") {
    // B1 (cells x 52..58, y 40..42) lies between the spawn and B0's south door (55, 49): the approach goes
    // round it. After the first entry the second man is put just south of B1, where the straight walk to D is
    // blocked; he must still get in (breadcrumbs, #143 rule a) instead of pushing at B1's wall for ever.
    auto r = rig({b0(), building({{104, 80}, {118, 80}, {118, 86}, {104, 86}}, 7)});
    World& w = *r->world;
    w.submit(spawn(0, {111, 60}, 2));
    w.step();
    for (const auto m : w.squads()[0].members)
        WorldTestAccess::place(w, m, {111, 60});
    w.submit(order(CommandType::Garrison, 0, {110, 106}, w.tick()));
    bool placed = false, garrisoned = false;
    for (int k = 0; k < 1500 && !garrisoned; ++k) {
        w.step();
        if (!placed && w.buildingOccupants(0) == 1) {
            const std::uint32_t out = w.soldierSlot(0) ? 1 : 0;
            WorldTestAccess::place(w, out, {111, 75});
            placed = true;
        }
        garrisoned = hadEvent(w, CombatEventType::GarrisonEntered, 0);
    }
    CHECK(placed);
    CHECK(garrisoned);
    CHECK(w.buildingOccupants(0) == 2);
    CHECK(w.squadPath(0).empty());
}

TEST_CASE("garrison: Face while exiting is dropped; a Stop while exiting halts by the door once out") {
    auto r = rig();
    World& w = *r->world;
    w.submit(spawn(0, {111, 79}, 3));
    w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
    runUntilGarrisoned(w, 0);
    w.submit(order(CommandType::Move, 0, {111, 30}, w.tick()));
    w.step();
    REQUIRE(w.squadGarrison(0).state == GarrisonState::Exiting);
    w.submit(order(CommandType::Face, 0, {111, 211}, w.tick()));
    w.submit(order(CommandType::Stop, 0, {}, w.tick()));
    w.step();
    CHECK(dropped(w, 0, CommandType::Face));
    CHECK_FALSE(w.squads()[0].moving); // the leader, already out, halts
    bool exited = false;
    for (int k = 0; k < 40 && !exited; ++k) {
        w.step();
        exited = hadEvent(w, CombatEventType::GarrisonExited, 0);
    }
    REQUIRE(exited);
    CHECK_FALSE(w.squads()[0].moving);
    for (const auto m : w.squads()[0].members)
        CHECK(w.soldierCoverCell(m)); // the halt once out: take cover
}

TEST_CASE("garrison: after a death the survivors keep their windows unless a better one freed up") {
    for (const bool killBest : {false, true}) {
        auto r = rig();
        World& w = *r->world;
        w.submit(spawn(0, {111, 79}, 3));
        w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
        runUntilGarrisoned(w, 0);
        // Members by their slot's place in the slot order (6.2) for the stored Q: best first.
        const auto order = slotOrderB0(w, cellOf(*w.squadCoverThreat(0)));
        const auto rank = [&](std::uint32_t m) {
            const auto s = w.soldierSlot(m);
            for (std::size_t k = 0; k < order.size(); ++k)
                if (order[k].cell == s->cell && order[k].floor == s->floor) return k;
            return order.size();
        };
        std::vector<std::uint32_t> byRank = {0, 1, 2};
        std::sort(byRank.begin(), byRank.end(), [&](auto a, auto b) { return rank(a) < rank(b); });
        const auto best = w.soldierSlot(byRank[0]), mid = w.soldierSlot(byRank[1]),
                   worst = w.soldierSlot(byRank[2]);
        WorldTestAccess::kill(w, killBest ? byRank[0] : byRank[2]);
        CHECK(w.buildingOccupants(0) == 2);
        w.stepN(250);   // two reslots with the same Q
        if (killBest) { // the man in the worst window takes the freed best one; the middle keeps his
            CHECK(sameSlot(w.soldierSlot(byRank[1]), 0, mid->cell, mid->floor));
            CHECK(sameSlot(w.soldierSlot(byRank[2]), 0, best->cell, best->floor));
        } else {
            CHECK(sameSlot(w.soldierSlot(byRank[0]), 0, best->cell, best->floor));
            CHECK(sameSlot(w.soldierSlot(byRank[1]), 0, mid->cell, mid->floor));
        }
        CHECK(worst);
    }
}

// --- S3 (#227): fighting from inside (buildings.md 7-8). T-BLD-3 to 6, then the paths the design names but
// does not pin with a number (near-miss, recovery, fire-mission "observed").

namespace {

const CombatRules& rules() {
    REQUIRE(tables().combat);
    return *tables().combat;
}

// T-BLD-4's hedge cells (x, 60) for x = 40..70.
void hedgeRow(GameplayGrid& g) {
    for (std::uint32_t x = 40; x <= 70; ++x)
        g.setFeature(x, 60, Feature::Hedge);
}

std::uint32_t weaponIndexOf(const char* id) {
    for (std::uint32_t k = 0; k < tables().weapons.size(); ++k)
        if (tables().weapons[k].id == id) return k;
    FAIL("no weapon " << id);
    return 0;
}

// Resets soldier i to no suppression, so a long trial never pins, breaks or empties the house.
void calm(World& w, std::uint32_t i) {
    WorldTestAccess::setSuppression(w, i, 0, SuppressionState::None, kNeverTick, std::nullopt);
}

struct ShotTally {
    long shots = 0, hits = 0, coverHits = 0;
};

// T-BLD-5: an enemy shooter of `shooterType` at (111, 115), 4 m north of the man of T-BLD-2 (a test_dummy at
// (111, 111), floor 1), until `shots` shots. Both are held in place and the target calm, every tick.
ShotTally shootAtGarrison(const char* shooterType, long shots, Scalar* firstShotPoints = nullptr) {
    auto r = rig();
    World& w = *r->world;
    garrisonOneMan(w, unit("test_dummy"));
    REQUIRE(sameSlot(w.soldierSlot(0), 0, {55, 55}, 1));
    w.submit(spawn(1, {111, 115}, 1, w.tick(), unit(shooterType)));
    w.step();
    const Scalar hp0 = w.soldierHp(0);
    ShotTally t;
    for (long k = 0; k < 10 * shots && t.shots < shots; ++k) {
        WorldTestAccess::place(w, 1, {111, 115});
        calm(w, 0);
        w.step();
        long tickShots = 0;
        for (const CombatEvent& e : w.events()) {
            if (e.shooter != 1) continue;
            tickShots += e.type == CombatEventType::Shot;
            t.hits += e.type == CombatEventType::Hit;
            t.coverHits += e.type == CombatEventType::CoverHit;
        }
        if (firstShotPoints && t.shots == 0 && tickShots == 1) *firstShotPoints = w.soldierSuppression(0);
        t.shots += tickShots;
    }
    REQUIRE(t.shots >= shots);
    REQUIRE(w.soldierSlot(0)); // still at his window
    // No CoverHit does damage: the hp lost is the Hits' damage exactly.
    const Scalar damage = tables().weapons[w.soldierWeapon(1)].damage;
    CHECK(double(hp0 - w.soldierHp(0)) == doctest::Approx(double(t.hits) * damage));
    return t;
}

} // namespace

TEST_CASE("T-BLD-3: a man at a window sees only out of the walls his cell faces") {
    auto r = rig();
    const auto los = [&](CellXY a, CellXY b) { return losOpacity(&r->grid, rules(), a, b); };
    CHECK(los({55, 55}, {55, 75}) == 0);
    CHECK(los({55, 55}, {55, 40}) >= 1); // cells (55, 54..50) are B0
    CHECK(los({55, 55}, {75, 55}) >= 1);
    CHECK(los({59, 55}, {75, 55}) == 0); // the corner sees two sides
    CHECK(los({59, 55}, {59, 75}) == 0);
    for (const auto& [a, b] : {std::pair<CellXY, CellXY>{{55, 55}, {55, 75}},
                               {{55, 55}, {55, 40}},
                               {{55, 55}, {75, 55}},
                               {{59, 55}, {75, 55}},
                               {{59, 55}, {59, 75}}})
        CHECK(los(a, b) == los(b, a));
}

TEST_CASE("T-BLD-4: an elevated soldier sees over the hedge, and is seen over it") {
    SUBCASE("the ray") {
        auto r = rig({b0()}, 128, hedgeRow);
        const CombatRules& c = rules();
        CHECK(losOpacity(&r->grid, c, {55, 55}, {55, 70}) >= 1); // hedge 5 cells from A, 10 from B
        CHECK(losOpacity(&r->grid, c, {55, 55}, {55, 70}, {}, true) == 0);
        CHECK(losOpacity(&r->grid, c, {55, 70}, {55, 55}, {}, true) == 0);
        // Only low features: the house itself still blocks an elevated ray.
        CHECK(losOpacity(&r->grid, c, {55, 55}, {55, 40}, {}, true) >= 1);
    }
    // After T-BLD-2, an enemy stationary in the open at (111, 141), cell (55, 70).
    const auto spotting = [](Scalar heightM, Vec2 enemyAt, Tick& firstSeen, Tick& firstSeenBy,
                             bool hedges = true) {
        auto r = rig({building({{100, 100}, {120, 100}, {120, 112}, {100, 112}}, heightM)}, 256,
                     hedges ? hedgeRow : std::function<void(GameplayGrid&)>{});
        World& w = *r->world;
        garrisonOneMan(w);
        w.submit(spawn(1, enemyAt, 1, w.tick()));
        w.step();
        const Tick start = w.tick();
        firstSeen = firstSeenBy = kNeverTick;
        for (int k = 0; k < 200; ++k) {
            WorldTestAccess::place(w, 1, enemyAt);
            WorldTestAccess::setMoved(w, 1, false);
            w.step();
            if (firstSeen == kNeverTick && w.spottedBy(0, 1)) firstSeen = w.tick() - 1 - start;
            if (firstSeenBy == kNeverTick && w.spottedBy(1, 0)) firstSeenBy = w.tick() - 1 - start;
        }
        return w.soldierSlot(0);
    };
    const Tick every = rules().spotEveryTicks;
    Tick seen = 0, seenBy = 0;
    SUBCASE("upstairs: both spot at the first spotting tick (R 288 m and 120 m >= 30 m)") {
        const auto slot = spotting(7, {111, 141}, seen, seenBy);
        REQUIRE(sameSlot(slot, 0, {55, 55}, 1));
        CHECK(seen < every);
        CHECK(seenBy < every);
    }
    SUBCASE("height 3.5 m: one floor, he is on the ground floor, and neither ever spots the other") {
        const auto slot = spotting(3.5, {111, 141}, seen, seenBy);
        REQUIRE(sameSlot(slot, 0, {55, 55}, 0));
        CHECK(seen == kNeverTick);
        CHECK(seenBy == kNeverTick);
    }
    SUBCASE("no hedge, 260 m out: upstairs spots (400 x 1.2 x 0.6 = 288), the ground floor does not (240)") {
        spotting(7, {111, 371}, seen, seenBy, false);
        CHECK(seen < every);
        spotting(3.5, {111, 371}, seen, seenBy, false);
        CHECK(seen == kNeverTick);
    }
}

TEST_CASE("T-BLD-5: the garrison cover row in the hit and block rolls") {
    SUBCASE("rifle_556: hits 0.3473 x 0.4, 60% of them stopped by the wall, 0.4 points a shot") {
        Scalar firstPoints = -1;
        const ShotTally t = shootAtGarrison("test_fast_rifle_556", 20000, &firstPoints);
        CHECK(double(t.hits + t.coverHits) / double(t.shots) ==
              doctest::Approx(0.3473 * 0.4).epsilon(0.01 / 0.139));
        CHECK(double(t.coverHits) / double(t.hits + t.coverHits) == doctest::Approx(0.6).epsilon(0.02 / 0.6));
        CHECK(firstPoints == doctest::Approx(1 * 0.4));
    }
    SUBCASE("hmg_127 (pen 3 > block_pen 2): no CoverHit, hits 0.2196 x 0.4") {
        const ShotTally t = shootAtGarrison("test_fast_hmg_127", 20000);
        CHECK(t.coverHits == 0);
        CHECK(double(t.hits) / double(t.shots) == doctest::Approx(0.2196 * 0.4).epsilon(0.01 / 0.0878));
    }
}

TEST_CASE("T-BLD-6: HE against a garrison: exposure inside and outside his building, no posture") {
    auto r = rig({b0(), building({{100, 120}, {120, 120}, {120, 130}, {100, 130}}, 7)});
    World& w = *r->world;
    garrisonOneMan(w, unit("test_dummy"));
    REQUIRE(sameSlot(w.soldierSlot(0), 0, {55, 55}, 1));
    w.submit(spawn(1, {240, 240}, 1, w.tick(), unit("psa_mortar_team")));
    w.step();
    const std::uint32_t firer = 1;
    const std::uint32_t mortar = weaponIndexOf("mortar_81");
    const auto p = [&](Vec2 at) { return WorldTestAccess::blastChance(w, 0, mortar, at); };
    // In B0, d = 4: 14/15 x 0.6; a mortar bomb is a roof hit (destruction-v2.md 7.1): on an intact roof cell
    // the man on the top storey takes x 0.5 (the data's destruction_v2 block, T-DV2-5).
    CHECK(p({111, 107}) == doctest::Approx(0.28).epsilon(1e-4));
    CHECK(p({111, 117}) == doctest::Approx(0.12).epsilon(1e-4)); // outside, d = 6: 0.8 x 0.15
    CHECK(p({111, 123}) == doctest::Approx(0.06).epsilon(1e-4)); // in B1, not his: 6/15 x 0.15
    WorldTestAccess::setSuppression(w, 0, 70, SuppressionState::Pinned, w.tick(), std::nullopt);
    CHECK(p({111, 107}) == doctest::Approx(0.28).epsilon(1e-4)); // no posture factor
    WorldTestAccess::setMoved(w, 0, true);
    CHECK(p({111, 117}) == doctest::Approx(0.12).epsilon(1e-4));

    const auto pointsFrom = [&](Vec2 at) {
        calm(w, 0);
        WorldTestAccess::queueRound(w, firer, mortar, at);
        w.step();
        REQUIRE(hadEvent(w, CombatEventType::Impact, w.soldierSquad(firer)));
        return w.soldierSuppression(0);
    };
    CHECK(pointsFrom({111, 107}) == doctest::Approx(8.85715).epsilon(1e-4 / 8.85715)); // m = s(k) = 0.5 (7.1)
    CHECK(pointsFrom({111, 117}) == doctest::Approx(6.6286).epsilon(1e-4 / 6.6286));   // m = 0.4
    REQUIRE(w.soldierLastThreat(0));
    CHECK(*w.soldierLastThreat(0) == Vec2{111, 117});

    calm(w, 0);
    for (int k = 0; k < 20000; ++k)
        WorldTestAccess::queueRound(w, firer, mortar, {111, 107});
    w.step();
    long hits = 0, impacts = 0;
    for (const CombatEvent& e : w.events()) {
        hits += e.type == CombatEventType::Hit && e.target == 0;
        impacts += e.type == CombatEventType::Impact;
    }
    REQUIRE(impacts == 20000);
    // The first bomb above holed roof cell (55, 53), so these 20,000 burst inside: base 1, the v1 rate (7.1).
    CHECK(double(hits) / 20000.0 == doctest::Approx(0.56).epsilon(0.01 / 0.56));
}

TEST_CASE("garrison S3: near-miss suppression and recovery use the garrison row") {
    auto r = rig();
    World& w = *r->world;
    // Two dummies of one squad in the house; a fast rifle shooter 4 m north fires at one of them.
    w.submit(spawn(0, {111, 79}, 0, 0, unit("test_dummy_pair")));
    w.submit(order(CommandType::Garrison, 0, {110, 106}, 1));
    runUntilGarrisoned(w, 0);
    REQUIRE(w.soldierSlot(0));
    REQUIRE(w.soldierSlot(1));
    const Vec2 at = w.soldierPosition(0) + Vec2{0, 4}; // north of their (north-facade) window
    w.submit(spawn(1, at, 1, w.tick(), unit("test_fast_rifle_556")));
    w.step();
    const SuppressionRules& sr = rules().suppression;
    const GarrisonRules& g = rules().garrison;
    bool checked = false;
    for (int k = 0; k < 400 && !checked; ++k) {
        WorldTestAccess::place(w, 2, at);
        calm(w, 0);
        calm(w, 1);
        w.step();
        std::uint32_t target = kNoSoldier;
        int shots = 0;
        for (const CombatEvent& e : w.events())
            if (e.type == CombatEventType::Shot && e.shooter == 2) {
                ++shots;
                target = e.target;
            }
        if (shots != 1) continue;
        const std::uint32_t other = 1 - target;
        const Scalar d = length(w.soldierPosition(other) - w.soldierPosition(target));
        if (!(d < sr.nearMissRadiusM)) continue;
        const Scalar want = Scalar(1) * sr.nearMissFrac * (1 - d / sr.nearMissRadiusM) * g.cover.suppMult;
        CHECK(w.soldierSuppression(other) == doctest::Approx(double(want)));
        checked = true;
    }
    CHECK(checked);

    // Recovery: after quiet_s, decay_per_s x garrison recovery_mult a second, whatever the threat.
    w.submit({.tick = w.tick(),
              .player = 1,
              .type = CommandType::SetFireMode,
              .squad = 1,
              .fireMode = FireMode::HoldFire});
    w.step();
    WorldTestAccess::setSuppression(w, 0, 30, SuppressionState::Suppressed, w.tick() - 1000, Vec2{111, 211});
    const Scalar before = w.soldierSuppression(0);
    w.step();
    const Scalar perTick = sr.decayPerS * g.cover.recoveryMult * sr.rallyMult / Scalar(kTicksPerSecond);
    CHECK(double(before - w.soldierSuppression(0)) == doctest::Approx(double(perTick)));
}

TEST_CASE(
    "garrison S3: an elevated observer counts for a fire mission out to spot_range_m x 1.2, over hedges") {
    const auto observedFrom = [](Scalar heightM, Vec2 p) {
        auto r = rig({building({{100, 100}, {120, 100}, {120, 112}, {100, 112}}, heightM)}, 512, hedgeRow);
        World& w = *r->world;
        garrisonOneMan(w);
        return WorldTestAccess::observed(w, 0, p);
    };
    const Scalar spot = rules().classSight(UnitClass::Infantry).spotRangeM;
    const Vec2 far{111, 111 + spot * Scalar(1.1)}; // beyond spot_range_m, within x 1.2
    CHECK(observedFrom(7, far));
    CHECK_FALSE(observedFrom(3.5, far));
    CHECK(observedFrom(7, {111, 141})); // over the hedge
    CHECK_FALSE(observedFrom(3.5, {111, 141}));
}
