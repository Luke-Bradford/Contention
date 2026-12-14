// Destruction v2, the ram (#849; docs/design/destruction-v2.md 8, 13 case 5, 14): the Ram order and its five
// refusals, the move to the approach cell A, the queued hit of the next tick's step 5 (which lands even if
// the tank dies), the points it gives, the hash and snapshot of the ram state, and replay. T-DV2-10, T-DV2-13
// with a ram, and map 01's case 5.
//
// B0 as in test_sections.cpp (destruction-v2.md 14): a 128 x 128 open grid, the polygon
// [[100,100],[120,100],[120,112],[100,112]] height 7, cells x 50..59, y 50..55, 2 floors, SP 120. Face 2 is
// the north wall (y 112), 9 bays (58, 55) to (50, 55): (55, 55) is bay 3, its approach cell A is (55, 56)
// (centre (111, 113)).

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <memory>
#include <optional>
#include <string>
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
    UnitDef u = d.units[*d.unitIndex("adc_rifle_squad")];
    u.id = "test_dummy";
    u.size = 1;
    u.hp = 1000000;
    u.weapons = {};
    d.units.push_back(u);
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

MapBuilding b0(std::optional<MapConstruction> construction = std::nullopt,
               std::vector<MapPoint> polygon = {}) {
    if (polygon.empty()) polygon = {{100, 100}, {120, 100}, {120, 112}, {100, 112}};
    return {.id = "b0",
            .kind = "house",
            .heightM = 7,
            .polygon = std::move(polygon),
            .construction = std::move(construction)};
}

struct Rig {
    GameplayGrid grid;
    std::vector<MapBuilding> buildings;
    std::vector<std::int32_t> damage;
    std::unique_ptr<World> world;
    WorldConfig config;
};

struct RigOptions {
    std::vector<std::int32_t> damage;
    const DataTables* data = &tables();
    std::vector<CellXY> water;                   // impassable cells outside B0
    std::vector<CellXY> walls;                   // wall cells outside B0
    std::optional<MapConstruction> construction; // B0's walls
    std::vector<MapPoint> polygon;               // B0's outline instead of the rectangle
};

std::unique_ptr<Rig> rig(RigOptions o = {}) {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    std::vector<MapBuilding> buildings{b0(o.construction, o.polygon)};
    for (const CellXY c : polygonCells(buildings[0].polygon, 128))
        g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    for (const CellXY c : o.walls)
        g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Wall);
    for (const CellXY c : o.water)
        g->setTerrain(std::uint32_t(c.x), std::uint32_t(c.y), TerrainClass::Water);
    TerrainRules terrain = openRules();
    if (!o.water.empty()) terrain.multiplier[std::size_t(TerrainClass::Water)].fill(Scalar(0));
    g->rebuildCosts(terrain);
    auto r = std::make_unique<Rig>(Rig{*g, std::move(buildings), std::move(o.damage), nullptr, {}});
    r->config = {.seed = 7, .data = o.data, .grid = &r->grid, .buildings = &r->buildings};
    if (!r->damage.empty()) r->config.buildingDamage = &r->damage;
    r->world = std::make_unique<World>(r->config);
    return r;
}

// A squad of `unitId` for `player` at `at`, on hold fire (nothing here shoots), spawned and stepped once;
// returns its squad index.
std::uint32_t spawn(World& w, const char* unitId, PlayerId player, Vec2 at) {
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
    return si;
}

struct Scene {
    std::unique_ptr<Rig> rig;
    World* w = nullptr;
    std::uint32_t tank = 0;    // the MBT's squad
    std::uint32_t tankMan = 0; // and its soldier
};

Scene scene(RigOptions o = {}, const char* tankUnit = "adc_mbt") {
    Scene s;
    s.rig = rig(std::move(o));
    s.w = s.rig->world.get();
    s.tank = spawn(*s.w, tankUnit, 0, {111, 141});
    s.tankMan = s.w->squads()[s.tank].members[0];
    return s;
}

void ram(World& w, std::uint32_t squad, Vec2 target, PlayerId player = 0) {
    w.submit(
        {.tick = w.tick(), .player = player, .type = CommandType::Ram, .squad = squad, .target = target});
}

std::vector<CombatEvent> eventsOf(const World& w, CombatEventType t) {
    std::vector<CombatEvent> out;
    for (const CombatEvent& e : w.events())
        if (e.type == t) out.push_back(e);
    return out;
}

std::uint32_t sectionIdx(const World& w, CellXY c, std::int32_t k) {
    const BuildingInfo& info = w.buildingInfo(0);
    const std::uint32_t rank = facadeRank(info, c);
    REQUIRE(rank != kNoFace);
    return rank * std::uint32_t(info.floors) + std::uint32_t(k);
}

// Steps until the squad's ram is Landing (the tank reached A), at most `guard` ticks; true if it did.
bool stepToLanding(World& w, std::uint32_t squad, int guard = 1200) {
    for (int k = 0; k < guard; ++k) {
        w.step();
        if (w.squadRam(squad).state == RamState::Landing) return true;
        if (w.squadRam(squad).state == RamState::None) return false;
    }
    return false;
}

// One refused Ram: an OrderDropped for the Ram command, no ram state, the squad does not move.
void checkRefused(Scene& s, Vec2 target) {
    World& w = *s.w;
    ram(w, s.tank, target);
    w.step();
    const auto dropped = eventsOf(w, CombatEventType::OrderDropped);
    REQUIRE(dropped.size() == 1);
    CHECK(dropped[0].order == CommandType::Ram);
    CHECK(dropped[0].squad == s.tank);
    CHECK(w.squadRam(s.tank).state == RamState::None);
    CHECK(w.squadRam(s.tank).building == kNoBuilding);
    CHECK_FALSE(w.squads()[s.tank].moving);
}

} // namespace

TEST_CASE("T-DV2-10: a tank rams B0's north wall: three bays breached, the bays above holed, D 40") {
    Scene s = scene();
    World& w = *s.w;
    // Men on the three bays' ground slots (20 on the middle one to see the breach roll's two outcomes) and on
    // the upper storey above it.
    std::vector<std::uint32_t> mid;
    for (int k = 0; k < 20; ++k) {
        w.submit({.tick = w.tick(),
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = {111, 150},
                  .count = 0,
                  .unitType = unit("test_dummy")});
        w.step();
        const auto i = std::uint32_t(w.soldierCount() - 1);
        WorldTestAccess::takeSlot(w, i, 0, {55, 55}, 0);
        mid.push_back(i);
    }
    ram(w, s.tank, {111, 110.5}); // cell (55, 55)
    w.step();
    const SquadRam r = w.squadRam(s.tank);
    CHECK(r.state == RamState::Approaching);
    CHECK(r.building == 0);
    CHECK(r.bay == CellXY{55, 55});
    CHECK(r.approach == CellXY{55, 56});
    CHECK(w.squads()[s.tank].moving);
    // Nothing has hit while the tank drives.
    CHECK(w.buildingDamage(0) == 0);
    REQUIRE(stepToLanding(w, s.tank));
    // The tank is within reach_m (1.5 m) of A's centre, halted, and the ram is queued: still nothing hit.
    const Vec2 a{111, 113};
    CHECK(lengthSq(w.soldierPosition(s.tankMan) - a) <= Scalar(1.5 * 1.5));
    CHECK_FALSE(w.squads()[s.tank].moving);
    CHECK(w.buildingDamage(0) == 0);
    CHECK(w.sectionAt(0, sectionIdx(w, {55, 55}, 0)).points == 0);
    w.step(); // step 5 of the next tick
    CHECK(w.squadRam(s.tank).state == RamState::None);
    CHECK(w.squadRam(s.tank).building == kNoBuilding);
    const auto rammed = eventsOf(w, CombatEventType::BuildingRammed);
    REQUIRE(rammed.size() == 1);
    CHECK(rammed[0].shooter == s.tankMan);
    CHECK(rammed[0].building == 0);
    CHECK(rammed[0].cell == CellXY{55, 55});
    // Bays 2, 3, 4 of face 2 = (56, 55), (55, 55), (54, 55): storey 0 +40 breached, storey 1 +20 holed.
    for (const CellXY c : {CellXY{56, 55}, CellXY{55, 55}, CellXY{54, 55}}) {
        const auto g = w.sectionAt(0, sectionIdx(w, c, 0)), u = w.sectionAt(0, sectionIdx(w, c, 1));
        CHECK(g.points == 40);
        CHECK(g.state == 2);
        CHECK(g.face == 2);
        CHECK(g.u == 10);
        CHECK(u.points == 20);
        CHECK(u.state == 1);
    }
    for (const CellXY c : {CellXY{57, 55}, CellXY{53, 55}}) // the bays beyond: untouched
        for (const std::int32_t k : {0, 1})
            CHECK(w.sectionAt(0, sectionIdx(w, c, k)).points == 0);
    CHECK(w.buildingDamage(0) == 40);
    CHECK(w.buildingState(0) == 1);
    CHECK(w.floorPoints(0, 0) == 40);
    CHECK(w.floorPoints(0, 1) == 0);
    // The face of c_t (face 2, the north wall) takes the points once; no other face does.
    CHECK(w.buildingFacePoints(0, 2) == 40);
    for (const std::uint32_t f : {0u, 1u, 3u})
        CHECK(w.buildingFacePoints(0, f) == 0);
    // One BuildingHit per section given points (three bays, two storeys), wall hits of the blast column; one
    // SectionDamaged per section that rose (three breached, three holed); the face's points are D's.
    const auto hits = eventsOf(w, CombatEventType::BuildingHit);
    CHECK(hits.size() == 6);
    std::int32_t given = 0;
    for (const CombatEvent& e : hits) {
        CHECK(e.sectionKind == HitKind::Wall);
        CHECK(e.hitGroup == WallGroup::Blast);
        CHECK(e.face == 2);
        given += e.points;
    }
    CHECK(given == 3 * 40 + 3 * 20);
    CHECK(eventsOf(w, CombatEventType::SectionDamaged).size() == 6);
    // The breach roll of 5.1 for the men on the middle slot: each was killed or gained exactly 30.
    long killed = 0, shaken = 0;
    for (const std::uint32_t i : mid) {
        if (w.soldierHp(i) <= 0)
            ++killed;
        else if (w.soldierSuppression(i) == Scalar(30))
            ++shaken;
    }
    CHECK(killed + shaken == 20);
    CHECK(killed > 0);
    CHECK(shaken > 0);
    // The breach doors of 5.2 now include A; the tank stays outside and the building cells stay impassable.
    const std::vector<CellXY> doors = w.breachDoors(0);
    CHECK(std::find(doors.begin(), doors.end(), CellXY{55, 56}) != doors.end());
    CHECK(lengthSq(w.soldierPosition(s.tankMan) - a) <= Scalar(1.5 * 1.5));
    CHECK(w.soldierPosition(s.tankMan).y >= Scalar(112)); // outside the north wall (y 112), not inside B0
    // The tank is not damaged, and rams once: ten more ticks change nothing.
    CHECK(w.soldierHp(s.tankMan) > 0);
    w.stepN(10);
    CHECK(w.buildingDamage(0) == 40);
}

TEST_CASE("T-DV2-10: a bay at the end of a face loses the bays that are not there") {
    // Bay (58, 55) is bay 0 of face 2 (the corner (59, 55) belongs to face 1): bay -1 does not exist, so two
    // bays are hit, (58, 55) and (57, 55).
    Scene s = scene();
    World& w = *s.w;
    ram(w, s.tank, {117, 110.5});
    w.step();
    CHECK(w.squadRam(s.tank).bay == CellXY{58, 55});
    CHECK(w.squadRam(s.tank).approach == CellXY{58, 56});
    REQUIRE(stepToLanding(w, s.tank));
    w.step();
    CHECK(w.sectionAt(0, sectionIdx(w, {58, 55}, 0)).points == 40);
    CHECK(w.sectionAt(0, sectionIdx(w, {57, 55}, 0)).points == 40);
    CHECK(w.sectionAt(0, sectionIdx(w, {56, 55}, 0)).points == 0);
    CHECK(w.sectionAt(0, sectionIdx(w, {59, 55}, 0)).points == 0); // the corner, face 1
    CHECK(w.buildingDamage(0) == 40);
    CHECK(eventsOf(w, CombatEventType::BuildingHit).size() == 4);
}

TEST_CASE("T-DV2-10: a point inside the house gives the nearest facade cell (ties y, then x)") {
    // (111, 108) is cell (55, 54), inside: the facade cell (55, 55) (centre (111, 111), 9 away) is nearer
    // than (55, 50) (centre (111, 101), 49) or (59, 54) (centre (119, 109), 65).
    Scene s = scene();
    ram(*s.w, s.tank, {111, 108});
    s.w->step();
    CHECK(s.w->squadRam(s.tank).bay == CellXY{55, 55});
    CHECK(s.w->squadRam(s.tank).approach == CellXY{55, 56});
}

TEST_CASE("T-DV2-10: a 45 degree face: the approach axis tie goes to the lower y, then the lower x") {
    // The edge (120, 110) -> (110, 120) has the outward normal (1, 1) / sqrt 2: east and south tie.
    Scene s = scene({.polygon = {{100, 100}, {120, 100}, {120, 110}, {110, 120}, {100, 120}}});
    World& w = *s.w;
    const BuildingInfo& info = w.buildingInfo(0);
    std::optional<CellXY> diag;
    for (std::size_t k = 0; k < info.facade.size() && !diag; ++k) {
        const std::uint32_t f = info.facadeFace[k];
        if (f == kNoFace || std::abs(info.faceNormal[f].x - info.faceNormal[f].y) > Scalar(1e-3) ||
            info.faceNormal[f].x < Scalar(0.5))
            continue;
        const CellXY c = info.facade[k];
        const auto isDoor = [&](CellXY d) {
            return std::find(info.doors.begin(), info.doors.end(), d) != info.doors.end();
        };
        if (isDoor({c.x + 1, c.y}) && isDoor({c.x, c.y + 1})) diag = c;
    }
    REQUIRE(diag);
    ram(w, s.tank, {Scalar(diag->x * 2 + 1), Scalar(diag->y * 2 + 1)});
    w.step();
    REQUIRE(w.squadRam(s.tank).state == RamState::Approaching);
    CHECK(w.squadRam(s.tank).bay == *diag);
    CHECK(w.squadRam(s.tank).approach == CellXY{diag->x + 1, diag->y}); // east, not south
}

TEST_CASE("T-DV2-10: a move to A that fails inside the order drops the ram at once") {
    // A = (55, 56) is surrounded by impassable water on its three open sides and the house cells next to it
    // (this rig's grid lets vehicles through building cells, as it has no destruction costs), so the tank has
    // no way to its centre.
    Scene s = scene({.water = {{54, 56}, {56, 56}, {55, 57}, {54, 55}, {55, 55}, {56, 55}}});
    World& w = *s.w;
    ram(w, s.tank, {111, 110.5});
    long dropped = 0;
    for (int k = 0; k < 60; ++k) { // the order is applied on the first step; a failed path may take a few
        w.step();
        dropped += long(eventsOf(w, CombatEventType::OrderDropped).size());
        if (w.squadRam(s.tank).state == RamState::None) break;
    }
    CHECK(w.squadRam(s.tank).state == RamState::None);
    CHECK(dropped == 1);
    CHECK(w.buildingDamage(0) == 0);
}

TEST_CASE("T-DV2-10: the east wall: the approach cell is the neighbour along the face's outward normal") {
    Scene s = scene();
    World& w = *s.w;
    ram(w, s.tank, {119, 105}); // cell (59, 52), face 1 (east)
    w.step();
    CHECK(w.squadRam(s.tank).bay == CellXY{59, 52});
    CHECK(w.squadRam(s.tank).approach == CellXY{60, 52});
}

TEST_CASE("T-DV2-10: refusals: a target off every building, a ruin, a wheeled or light vehicle, infantry, a "
          "thick wall, a bay with no approach cell") {
    { // 1: the target is not a cell of a building
        Scene s = scene();
        checkRefused(s, {111, 130});
    }
    { // 2: a ruin: drive over it
        Scene s = scene({.damage = {120}});
        REQUIRE(s.w->buildingState(0) == 4);
        checkRefused(s, {111, 110.5});
    }
    for (const char* id : {"adc_apc", "adc_ifv", "adc_ltv"}) { // 3: not a class of ram.classes (mbt)
        CAPTURE(id);
        Scene s = scene({}, id);
        checkRefused(s, {111, 110.5});
    }
    { // 3: an infantry squad
        Scene s = scene({}, "adc_rifle_squad");
        checkRefused(s, {111, 110.5});
    }
    { // 3: a dead tank (the squad has no living member: nobody to show the event at, silent)
        Scene s = scene();
        WorldTestAccess::kill(*s.w, s.tankMan);
        ram(*s.w, s.tank, {111, 110.5});
        s.w->step();
        CHECK(s.w->squadRam(s.tank).state == RamState::None);
        CHECK(eventsOf(*s.w, CombatEventType::OrderDropped).empty());
    }
    { // 4: the structure wall is 60 cm thick (brick_600, max_wall_cm 40)
        Scene s = scene({.construction = MapConstruction{.walls = "brick_600"}});
        REQUIRE(tables().constructions);
        checkRefused(s, {111, 110.5});
    }
    { // 5: the bay's outside neighbour is a wall cell, so it is no door cell
        Scene s = scene({.walls = {{55, 56}}});
        checkRefused(s, {111, 110.5});
        // The next bay along still has one.
        ram(*s.w, s.tank, {113, 110.5});
        s.w->step();
        CHECK(s.w->squadRam(s.tank).state == RamState::Approaching);
    }
}

TEST_CASE(
    "T-DV2-10: max_wall_cm is a limit on the structure wall's thickness_cm: 38 passes at 38, fails at 37") {
    REQUIRE(tables().constructions);
    const auto thick = tables().constructions->wallIndex("brick_380");
    REQUIRE(thick);
    REQUIRE(tables().constructions->walls[*thick].thicknessCm == 38);
    for (const std::int32_t limit : {37, 38}) {
        CAPTURE(limit);
        DataTables d = tables();
        d.combat->destructionV2.ram.maxWallCm = limit;
        Scene s = scene({.data = &d});
        ram(*s.w, s.tank, {111, 110.5});
        s.w->step();
        CHECK((s.w->squadRam(s.tank).state == RamState::Approaching) == (limit == 38));
    }
}

TEST_CASE("T-DV2-10: without constructions.json every wall is accepted, and the blast column is 100 %") {
    DataTables d = tables();
    d.constructions.reset();
    Scene s = scene({.data = &d});
    ram(*s.w, s.tank, {111, 110.5});
    s.w->step();
    REQUIRE(s.w->squadRam(s.tank).state == RamState::Approaching);
    REQUIRE(stepToLanding(*s.w, s.tank));
    s.w->step();
    CHECK(s.w->buildingDamage(0) == 40);
}

TEST_CASE("T-DV2-10: the points are floor(points x blast pct / 100) of the structure wall") {
    // brick_250's blast column is 125 (rear wings and barns, constructions.json): 40 x 125 / 100 = 50.
    Scene s = scene({.construction = MapConstruction{.walls = "brick_250"}});
    World& w = *s.w;
    ram(w, s.tank, {111, 110.5});
    w.step();
    REQUIRE(w.squadRam(s.tank).state == RamState::Approaching);
    REQUIRE(stepToLanding(w, s.tank));
    w.step();
    CHECK(w.sectionAt(0, sectionIdx(w, {55, 55}, 0)).points == 50);
    CHECK(w.sectionAt(0, sectionIdx(w, {55, 55}, 1)).points == 25); // floor(50 x 50 / 100)
    CHECK(w.buildingDamage(0) == 50);
}

TEST_CASE("T-DV2-10: a house that is a ruin by the time the ram lands takes nothing and sees no event") {
    Scene s = scene();
    World& w = *s.w;
    ram(w, s.tank, {111, 110.5});
    w.stepN(3);
    REQUIRE(w.squadRam(s.tank).state == RamState::Approaching);
    // Another hit ruins B0 on the way (the order is not cancelled by it: the tank still drives to A).
    WorldTestAccess::addBuildingDamage(w, 0, 500, s.tankMan, kNoWeapon);
    w.step();
    REQUIRE(w.buildingState(0) == 4);
    REQUIRE(w.squadRam(s.tank).state == RamState::Approaching);
    REQUIRE(stepToLanding(w, s.tank));
    w.step();
    CHECK(w.squadRam(s.tank).state == RamState::None);
    CHECK(eventsOf(w, CombatEventType::BuildingRammed).empty());
    CHECK(eventsOf(w, CombatEventType::BuildingHit).empty());
    for (std::uint32_t i = 0; i < w.sectionCount(0); ++i)
        CHECK(w.sectionAt(0, i).points == 0);
}

TEST_CASE("T-DV2-10: a tank killed after it queued still hits; one killed on the way hits nothing") {
    { // queued, then killed before the next tick's step 5
        Scene s = scene();
        World& w = *s.w;
        ram(w, s.tank, {111, 110.5});
        w.step();
        REQUIRE(stepToLanding(w, s.tank));
        WorldTestAccess::kill(w, s.tankMan);
        w.step();
        CHECK(eventsOf(w, CombatEventType::BuildingRammed).size() == 1);
        CHECK(w.buildingDamage(0) == 40);
        CHECK(w.sectionAt(0, sectionIdx(w, {55, 55}, 0)).state == 2);
    }
    { // killed on the way: the order is lost, nothing hits, no OrderDropped (nobody to show it at)
        Scene s = scene();
        World& w = *s.w;
        ram(w, s.tank, {111, 110.5});
        w.stepN(5);
        REQUIRE(w.squadRam(s.tank).state == RamState::Approaching);
        WorldTestAccess::kill(w, s.tankMan);
        w.stepN(3);
        CHECK(w.squadRam(s.tank).state == RamState::None);
        CHECK(w.buildingDamage(0) == 0);
        CHECK(eventsOf(w, CombatEventType::BuildingRammed).empty());
    }
}

TEST_CASE("T-DV2-10: a later order cancels a ram being driven with no event; a queued ram is not recalled") {
    { // Stop on the way
        Scene s = scene();
        World& w = *s.w;
        ram(w, s.tank, {111, 110.5});
        w.stepN(3);
        REQUIRE(w.squadRam(s.tank).state == RamState::Approaching);
        w.submit({.tick = w.tick(), .player = 0, .type = CommandType::Stop, .squad = s.tank});
        w.step();
        CHECK(w.squadRam(s.tank).state == RamState::None);
        CHECK(eventsOf(w, CombatEventType::OrderDropped).empty());
        w.stepN(400);
        CHECK(w.buildingDamage(0) == 0);
    }
    { // Move on the way
        Scene s = scene();
        World& w = *s.w;
        ram(w, s.tank, {111, 110.5});
        w.stepN(3);
        w.submit(
            {.tick = w.tick(), .player = 0, .type = CommandType::Move, .squad = s.tank, .target = {60, 140}});
        w.step();
        CHECK(w.squadRam(s.tank).state == RamState::None);
        CHECK(eventsOf(w, CombatEventType::OrderDropped).empty());
    }
    { // a second Ram replaces the first
        Scene s = scene();
        World& w = *s.w;
        ram(w, s.tank, {111, 110.5});
        w.stepN(3);
        ram(w, s.tank, {117, 110.5});
        w.step();
        CHECK(w.squadRam(s.tank).state == RamState::Approaching);
        CHECK(w.squadRam(s.tank).bay == CellXY{58, 55});
    }
    { // a Stop on the tick the ram is queued does not recall it
        Scene s = scene();
        World& w = *s.w;
        ram(w, s.tank, {111, 110.5});
        w.step();
        REQUIRE(stepToLanding(w, s.tank));
        w.submit({.tick = w.tick(), .player = 0, .type = CommandType::Stop, .squad = s.tank});
        w.step();
        CHECK(eventsOf(w, CombatEventType::BuildingRammed).size() == 1);
        CHECK(w.buildingDamage(0) == 40);
    }
    { // another player's order is ignored
        Scene s = scene();
        ram(*s.w, s.tank, {111, 110.5}, 1);
        s.w->step();
        CHECK(s.w->squadRam(s.tank).state == RamState::None);
        CHECK(eventsOf(*s.w, CombatEventType::OrderDropped).empty());
    }
}

TEST_CASE("T-DV2-10: a ram whose move fails or stops short is dropped") {
    Scene s = scene();
    World& w = *s.w;
    ram(w, s.tank, {111, 110.5});
    w.stepN(3);
    REQUIRE(w.squadRam(s.tank).state == RamState::Approaching);
    WorldTestAccess::haltSquad(w, s.tank); // a halt that is no order (MoveFailed, a contact halt)
    CHECK(w.squadRam(s.tank).state == RamState::None);
    const auto dropped = eventsOf(w, CombatEventType::OrderDropped);
    REQUIRE(dropped.size() == 1);
    CHECK(dropped[0].order == CommandType::Ram);
}

TEST_CASE("T-DV2-12: the ram state is in the hash and the snapshot, and a bad one is refused") {
    Scene s = scene();
    World& w = *s.w;
    const std::uint64_t idle = w.stateHash();
    ram(w, s.tank, {111, 110.5});
    w.step();
    REQUIRE(w.squadRam(s.tank).state == RamState::Approaching);
    CHECK(w.stateHash() != idle);
    // Round trip while driving, and while queued.
    {
        const auto loaded = World::loadSnapshot(w.saveSnapshot(), s.rig->config);
        REQUIRE(loaded.has_value());
        CHECK(loaded->stateHash() == w.stateHash());
        CHECK(loaded->squadRam(s.tank).state == RamState::Approaching);
        CHECK(loaded->squadRam(s.tank).approach == CellXY{55, 56});
    }
    REQUIRE(stepToLanding(w, s.tank));
    {
        auto loaded = World::loadSnapshot(w.saveSnapshot(), s.rig->config);
        REQUIRE(loaded.has_value());
        CHECK(loaded->stateHash() == w.stateHash());
        CHECK(loaded->squadRam(s.tank).state == RamState::Landing);
        // The loaded World finishes the ram exactly as the original.
        loaded->step();
        w.step();
        CHECK(loaded->stateHash() == w.stateHash());
        CHECK(loaded->buildingDamage(0) == 40);
    }
}

TEST_CASE("T-DV2-12: a snapshot with a ram on no building bay or no door cell is refused") {
    Scene s = scene();
    World& w = *s.w;
    ram(w, s.tank, {111, 110.5});
    w.step();
    REQUIRE(w.squadRam(s.tank).state == RamState::Approaching);
    const std::vector<std::uint8_t> good = w.saveSnapshot();
    REQUIRE(World::loadSnapshot(good, s.rig->config).has_value());
    // The ram block is the last of the sections' block; find it by the known bytes of the state it holds:
    // state 1, building 0, bay (55, 55), approach (55, 56), each cell two i32.
    const auto cell = [](std::int32_t x, std::int32_t y) {
        std::vector<std::uint8_t> out;
        for (const std::int32_t v : {x, y})
            for (int k = 0; k < 4; ++k)
                out.push_back(std::uint8_t((std::uint32_t(v) >> (8 * k)) & 0xFF));
        return out;
    };
    std::vector<std::uint8_t> needle{1, 0, 0, 0, 0};
    for (const auto& c : {cell(55, 55), cell(55, 56)})
        needle.insert(needle.end(), c.begin(), c.end());
    const auto at = std::search(good.begin(), good.end(), needle.begin(), needle.end());
    REQUIRE(at != good.end());
    const auto off = std::size_t(at - good.begin());
    // The ram block of one squad, from the state byte `off`: state u8 | building u32 | bay x, y (i32 each) |
    // approach x, y (i32 each).
    constexpr std::size_t kBuildingAt = 1, kBayYAt = 9, kApproachYAt = 17;
    const auto patched = [&](std::size_t pos, std::int32_t v) {
        std::vector<std::uint8_t> bad = good;
        for (int k = 0; k < 4; ++k)
            bad[pos + std::size_t(k)] = std::uint8_t((std::uint32_t(v) >> (8 * k)) & 0xFF);
        return bad;
    };
    CHECK_FALSE(World::loadSnapshot(patched(off + kApproachYAt, 60), s.rig->config)
                    .has_value()); // A (55, 60): no door cell of B0
    CHECK_FALSE(
        World::loadSnapshot(patched(off + kBayYAt, 40), s.rig->config).has_value()); // bay (55, 40): no
    CHECK_FALSE(World::loadSnapshot(patched(off + kBuildingAt, 7), s.rig->config).has_value()); // building 7
    { // a state byte the enum lacks (3), and state None with a building still set
        for (const std::uint8_t state : {std::uint8_t(3), std::uint8_t(0)}) {
            std::vector<std::uint8_t> bad = good;
            bad[off] = state;
            CHECK_FALSE(World::loadSnapshot(bad, s.rig->config).has_value());
        }
    }
}

TEST_CASE("T-DV2-13: a replay with mortars, a tank ram and a Garrison matches, twice, and by replay") {
    const auto setup = [](Rig& r) {
        World& w = *r.world;
        w.submit({.tick = 0,
                  .player = 1,
                  .type = CommandType::SpawnSquad,
                  .target = {111, 20},
                  .count = 0,
                  .unitType = unit("psa_mortar_team")});
        w.submit({.tick = 0, .player = 0, .type = CommandType::SpawnSquad, .target = {40, 126}, .count = 6});
        w.submit({.tick = 0,
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = {111, 141},
                  .count = 0,
                  .unitType = unit("adc_mbt")});
        w.step();
        w.submit({.tick = 1, .player = 0, .type = CommandType::Garrison, .squad = 1, .target = {110, 106}});
        w.submit({.tick = 1, .player = 0, .type = CommandType::Ram, .squad = 2, .target = {111, 110.5}});
        w.submit(
            {.tick = 1, .player = 1, .type = CommandType::FireMission, .squad = 0, .target = {111, 107}});
    };
    const auto run = [&] {
        auto r = rig();
        setup(*r);
        r->world->stepN(1800);
        return std::make_tuple(r->world->stateHash(), r->world->buildingDamage(0),
                               r->world->floorsStanding(0));
    };
    const auto a = run(), b = run();
    CHECK(a == b);
    CHECK(std::get<1>(a) > 0);
    auto r1 = rig(), r2 = rig();
    setup(*r1);
    setup(*r2);
    r1->world->stepN(2400);
    const World replayed = World::fromReplay(r1->world->replay(), r1->world->tick(), r2->config);
    CHECK(replayed.stateHash() == r1->world->stateHash());
}

TEST_CASE(
    "T-DV2-13 case 5, map 01: an MBT rams village_house_1's road side: bays (248, 232) and (248, 233)") {
    const DataLoadResult data = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(data.ok());
    const MapLoadResult map = loadMapFile(
        std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/map.json", data.tables.terrain,
        &data.tables.combat->destruction, data.tables.constructions ? &*data.tables.constructions : nullptr);
    REQUIRE(map.ok());
    GameplayGrid grid = map.map->grid;
    World w({.seed = 1, .data = &data.tables, .grid = &grid, .buildings = &map.map->buildings});
    REQUIRE(w.sectionsOn());
    std::uint32_t b = UINT32_MAX;
    for (std::uint32_t k = 0; k < map.map->buildings.size(); ++k)
        if (map.map->buildings[k].id == "village_house_1") b = k;
    REQUIRE(b != UINT32_MAX);
    // The MBT of the ADC, 20 m east of the house on the road, on hold fire.
    w.submit({.tick = 0,
              .player = 0,
              .type = CommandType::SpawnSquad,
              .target = {521, 465},
              .count = 0,
              .unitType = *data.tables.unitIndex("adc_mbt")});
    w.step();
    w.submit({.tick = 1,
              .player = 0,
              .type = CommandType::SetFireMode,
              .squad = 0,
              .fireMode = FireMode::HoldFire});
    w.submit({.tick = 1, .player = 0, .type = CommandType::Ram, .squad = 0, .target = {497.5F, 465}});
    w.step();
    REQUIRE(w.squadRam(0).state == RamState::Approaching);
    CHECK(w.squadRam(0).building == b);
    CHECK(w.squadRam(0).bay == CellXY{248, 232});
    CHECK(w.squadRam(0).approach == CellXY{249, 232});
    const std::uint32_t tank = w.squads()[0].members[0];
    int guard = 0;
    while (w.squadRam(0).state == RamState::Approaching && ++guard < 1200)
        w.step();
    REQUIRE(w.squadRam(0).state == RamState::Landing);
    CHECK(lengthSq(w.soldierPosition(tank) - Vec2{499, 465}) <= Scalar(1.5 * 1.5));
    w.step();
    const BuildingInfo& info = w.buildingInfo(b);
    const auto idx = [&](CellXY c, std::int32_t k) {
        return facadeRank(info, c) * std::uint32_t(info.floors) + std::uint32_t(k);
    };
    // Bays (248, 232) and (248, 233), storey 0 breached; (248, 231) is the corner of face 0, (248, 234) is
    // bay 2 of face 1: +/- 1 bay of bay 0 gives bay 1 only, and bay 2 is two away.
    CHECK(w.sectionAt(b, idx({248, 232}, 0)).state == 2);
    CHECK(w.sectionAt(b, idx({248, 233}, 0)).state == 2);
    CHECK(w.sectionAt(b, idx({248, 232}, 1)).state == 1);
    CHECK(w.sectionAt(b, idx({248, 233}, 1)).state == 1);
    CHECK(w.sectionAt(b, idx({248, 234}, 0)).points == 0);
    CHECK(w.sectionAt(b, idx({248, 231}, 0)).points == 0);
    CHECK(w.buildingDamage(b) == 40);
    CHECK(w.buildingState(b) == 1); // light
    const std::vector<CellXY> doors = w.breachDoors(b);
    CHECK(std::find(doors.begin(), doors.end(), CellXY{249, 232}) != doors.end());
    CHECK(std::find(doors.begin(), doors.end(), CellXY{249, 233}) != doors.end());
}
