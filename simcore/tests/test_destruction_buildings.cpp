// Destruction C (#614; docs/design/destruction.md 3.2, 3.3, 8, 12, 13, 15): the damage matrix as the source
// of a building's points, struck rounds on a garrison, faces, holed faces, the half that falls, and the hash
// and snapshot of the new state. T-DESTR-12 to 15 (building parts).
//
// Unless stated (buildings.md 15): a 128 x 128 grid of open terrain, building B0 = the polygon
// [[100,100],[120,100],[120,112],[100,112]] height 7 (cells x 50..59, y 50..55, 2 floors, SP 120, states at
// D = 18 / 48 / 84 / 120), combat rules as shipped. Faces: 0 south (y 100), 1 east (x 120), 2 north (y 112),
// 3 west (x 100); the split line is y = 106 (the box is 20 wide, 12 high), so face 0 is in the low half, face
// 2 in the high half, faces 1 and 3 on the line. 14 facade cells lie in each half.

#include <doctest/doctest.h>

#include <algorithm>
#include <array>
#include <functional>
#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "simcore/building.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

DataTables makeTables() {
    DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    DataTables d = r.tables;
    // Written before map 01 moved to 24 m2 per soldier and 2 points per cell-floor (#667/#676): these
    // fixtures keep the numbers their expectations were derived with.
    d.combat->garrison.m2PerSoldier = 40;
    d.combat->buildingDamage.pointsPerCellFloor = 1;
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

std::uint32_t weapon(const char* id) {
    const auto w = tables().weaponIndex(id);
    REQUIRE(w);
    return *w;
}

const CombatRules& rules() {
    return *tables().combat;
}

// matrix[W].building, read from the loaded rules (not a literal).
std::int32_t matrixBuilding(const char* id) {
    for (const auto& [name, row] : rules().destruction.matrix)
        if (name == id) return row[static_cast<std::size_t>(DestructionClass::Building)];
    FAIL("no matrix row");
    return -1;
}

MapBuilding b0() {
    return {.id = "b0",
            .kind = "house",
            .heightM = 7,
            .polygon = {{100, 100}, {120, 100}, {120, 112}, {100, 112}}};
}

struct Rig {
    GameplayGrid grid;
    std::vector<MapBuilding> buildings;
    std::vector<std::int32_t> damage;
    std::unique_ptr<World> world;
    WorldConfig config;
};

struct RigOptions {
    std::vector<std::int32_t> damage; // WorldConfig::buildingDamage (empty: none)
    const DataTables* data = &tables();
};

std::unique_ptr<Rig> rig(RigOptions o = {}) {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    std::vector<MapBuilding> buildings{b0()};
    for (const CellXY c : polygonCells(buildings[0].polygon, 128))
        g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    g->rebuildCosts(openRules());
    auto r = std::make_unique<Rig>(Rig{*g, std::move(buildings), std::move(o.damage), nullptr, {}});
    r->config = {.seed = 7, .data = o.data, .grid = &r->grid, .buildings = &r->buildings};
    if (!r->damage.empty()) r->config.buildingDamage = &r->damage;
    r->world = std::make_unique<World>(r->config);
    return r;
}

// A test_dummy of `player` at `at`, spawned and stepped; returns its soldier index.
std::uint32_t dummy(World& w, PlayerId player, Vec2 at) {
    w.submit({.tick = w.tick(),
              .player = player,
              .type = CommandType::SpawnSquad,
              .target = at,
              .count = 0,
              .unitType = unit("test_dummy")});
    w.step();
    return static_cast<std::uint32_t>(w.soldierCount() - 1);
}

// The player-1 firer far from B0 and a player-0 man put straight into a slot of B0.
struct Scene {
    std::unique_ptr<Rig> rig;
    World* w = nullptr;
    std::uint32_t firer = 0;
};

Scene scene(RigOptions o = {}) {
    Scene s;
    s.rig = rig(std::move(o));
    s.w = s.rig->world.get();
    s.firer = dummy(*s.w, 1, {240, 240});
    return s;
}

std::uint32_t manAt(World& w, CellXY cell, std::int32_t floor) {
    const std::uint32_t i = dummy(w, 0, {111, 150});
    WorldTestAccess::takeSlot(w, i, 0, cell, floor);
    return i;
}

std::vector<std::pair<std::uint32_t, std::uint32_t>> holedEvents(const World& w) {
    std::vector<std::pair<std::uint32_t, std::uint32_t>> out;
    for (const CombatEvent& e : w.events())
        if (e.type == CombatEventType::BuildingFaceHoled) out.emplace_back(e.building, e.face);
    return out;
}

std::vector<std::pair<std::uint32_t, std::int32_t>> damaged(const World& w) {
    std::vector<std::pair<std::uint32_t, std::int32_t>> out;
    for (const CombatEvent& e : w.events())
        if (e.type == CombatEventType::BuildingDamaged) out.emplace_back(e.building, e.buildingState);
    return out;
}

void impact(Scene& s, const char* id, Vec2 at) {
    WorldTestAccess::queueRound(*s.w, s.firer, weapon(id), at);
    s.w->step();
}

bool sameCover(const CoverEffect& a, const CoverEffect& b) {
    return a.hitMult == b.hitMult && a.blockChance == b.blockChance && a.blockPen == b.blockPen &&
           a.suppMult == b.suppMult && a.recoveryMult == b.recoveryMult;
}

// A squad of `count` generic men walks in from the south and garrisons B0; returns its squad index.
std::uint32_t garrisonSquad(World& w, std::uint32_t count) {
    w.submit({.tick = w.tick(),
              .player = 0,
              .type = CommandType::SpawnSquad,
              .target = {111, 79},
              .count = count});
    w.step();
    const auto squad = static_cast<std::uint32_t>(w.squads().size() - 1);
    w.submit(
        {.tick = w.tick(), .player = 0, .type = CommandType::Garrison, .squad = squad, .target = {110, 106}});
    for (int k = 0; k < 1500; ++k) {
        w.step();
        if (w.squadGarrison(squad).state == GarrisonState::Garrisoned) return squad;
    }
    FAIL("squad never garrisoned");
    return squad;
}

} // namespace

TEST_CASE("T-DESTR-12: faces, their cells and their halves") {
    auto r = rig();
    const BuildingInfo& info = r->world->buildingInfo(0);
    REQUIRE(info.faces.size() == 4);
    CHECK(info.faces[0].a == Vec2{100, 100});
    CHECK(info.faces[0].b == Vec2{120, 100});
    CHECK(info.faces[3].a == Vec2{100, 112});
    CHECK(info.faces[3].b == Vec2{100, 100}); // the last face closes the polygon
    REQUIRE(info.facade.size() == 28);
    // Each facade cell belongs to the face nearest its centre; a tie goes to the lower index.
    std::array<int, 4> perFace{};
    for (std::size_t k = 0; k < info.facade.size(); ++k)
        ++perFace[info.facadeFace[k]];
    CHECK(perFace == std::array<int, 4>{10, 5, 9, 4});
    CHECK(faceOfFacadeCell(info, {50, 50}) == 0); // 1 m from the south and west edges: the lower index
    CHECK(faceOfFacadeCell(info, {59, 55}) == 1);
    CHECK(faceOfFacadeCell(info, {50, 55}) == 2);
    CHECK(faceOfFacadeCell(info, {50, 53}) == 3);
    CHECK(faceOfFacadeCell(info, {55, 52}) == kNoFace); // not a facade cell
    // The halves: width 20 >= height 12 splits y at 106.
    CHECK(info.faceHalf == std::vector<std::uint8_t>{kHalfLow, kHalfNeither, kHalfHigh, kHalfNeither});
    int low = 0, high = 0;
    for (const std::uint8_t h : info.facadeHalf) {
        low += h == kHalfLow;
        high += h == kHalfHigh;
    }
    CHECK(low == 14);
    CHECK(high == 14);
    // The same box 12 wide and 20 high splits x: a tall building's west face is low, its east face high.
    MapBuilding tall{
        .id = "t", .kind = "house", .heightM = 7, .polygon = {{10, 10}, {22, 10}, {22, 30}, {10, 30}}};
    auto g = GameplayGrid::create(64, 64);
    REQUIRE(g);
    const std::vector<MapBuilding> list{tall};
    const BuildingTable table = BuildingTable::build(list, *g, nullptr);
    CHECK(table[0].faceHalf == std::vector<std::uint8_t>{kHalfNeither, kHalfHigh, kHalfNeither, kHalfLow});
    // A square splits y (width >= height).
    MapBuilding square{
        .id = "q", .kind = "house", .heightM = 7, .polygon = {{10, 10}, {22, 10}, {22, 22}, {10, 22}}};
    const std::vector<MapBuilding> list3{square};
    CHECK(BuildingTable::build(list3, *g, nullptr)[0].faceHalf ==
          std::vector<std::uint8_t>{kHalfLow, kHalfNeither, kHalfHigh, kHalfNeither});
    // A polygon that repeats its first vertex at the end has the same faces (no zero-length one).
    MapBuilding closed{.id = "c",
                       .kind = "house",
                       .heightM = 7,
                       .polygon = {{10, 10}, {22, 10}, {22, 22}, {10, 22}, {10, 10}}};
    const std::vector<MapBuilding> list4{closed};
    CHECK(BuildingTable::build(list4, *g, nullptr)[0].faces.size() == 4);
    // A building with no polygon has no faces.
    MapBuilding none{.id = "n", .kind = "house", .heightM = 7, .polygon = {}};
    const std::vector<MapBuilding> list2{none};
    CHECK(BuildingTable::build(list2, *g, nullptr)[0].faces.empty());
}

TEST_CASE("T-DESTR-12: impacts give D and the nearest face; a face over 20 is holed from the next tick") {
    Scene s = scene();
    World& w = *s.w;
    const std::int32_t mortar = matrixBuilding("mortar_81");
    REQUIRE(mortar == 8);
    const std::uint32_t north = manAt(w, {55, 55}, 1); // a slot of face 2
    const std::uint32_t south = manAt(w, {55, 50}, 0); // a slot of face 0
    const CellXY threat{55, 70};
    const CoverEffect garrisonRow = rules().garrison.cover;
    const CoverEffect structural = *rules().buildingDamage.state(2).cover;
    impact(s, "mortar_81", {111, 107}); // cell (55, 53): north is 5 m away, south 7 m
    CHECK(w.buildingDamage(0) == 8);
    CHECK(w.buildingFacePoints(0, 2) == 8);
    CHECK(w.buildingFacePoints(0, 0) == 0);
    CHECK(holedEvents(w).empty());
    impact(s, "mortar_81", {111, 107});
    CHECK(w.buildingFacePoints(0, 2) == 16);
    CHECK_FALSE(w.buildingFaceHoled(0, 2));
    impact(s, "mortar_81", {111, 107}); // 24 >= 20: holed in this tick's damage step
    CHECK(w.buildingDamage(0) == 24);
    CHECK(w.buildingState(0) == 1);
    CHECK(w.buildingFacePoints(0, 2) == 24);
    CHECK(w.buildingFaceHoled(0, 2));
    CHECK(holedEvents(w) == std::vector<std::pair<std::uint32_t, std::uint32_t>>{{0, 2}});
    // The man on face 2's cell reads the state-2 row although the house is in state 1; the south man does
    // not.
    CHECK(sameCover(WorldTestAccess::coverOf(w, north, threat), structural));
    CHECK(WorldTestAccess::heInsideOf(w, north) == *rules().buildingDamage.state(2).heInside);
    CHECK(sameCover(WorldTestAccess::coverOf(w, south, threat), garrisonRow));
    CHECK(WorldTestAccess::heInsideOf(w, south) == rules().garrison.heExposureInside);
    // The event comes once.
    w.step();
    CHECK(holedEvents(w).empty());
    // An impact at the south edge: face 0.
    impact(s, "mortar_81", {111, 101});
    CHECK(w.buildingFacePoints(0, 0) == 8);
    CHECK(w.buildingFacePoints(0, 1) == 0);
    CHECK(w.buildingFacePoints(0, 3) == 0);
}

TEST_CASE("T-DESTR-12: a face holed after the round: the round that holes it met the old row") {
    // 19 points do not hole; the 20th does, and a round resolved in that same tick still reads the old row.
    Scene s = scene();
    World& w = *s.w;
    const std::uint32_t north = manAt(w, {55, 55}, 1);
    WorldTestAccess::addFacePoints(w, 0, 2, 19);
    w.step();
    CHECK_FALSE(w.buildingFaceHoled(0, 2));
    CHECK(sameCover(WorldTestAccess::coverOf(w, north, {55, 70}), rules().garrison.cover));
    WorldTestAccess::addFacePoints(w, 0, 2, 1);
    CHECK(sameCover(WorldTestAccess::coverOf(w, north, {55, 70}), rules().garrison.cover)); // not yet stepped
    w.step();
    CHECK(w.buildingFaceHoled(0, 2));
    CHECK(sameCover(WorldTestAccess::coverOf(w, north, {55, 70}), *rules().buildingDamage.state(2).cover));
    CHECK(w.buildingDamage(0) == 0); // faces are not capped by, and do not feed, D
    CHECK(w.buildingState(0) == 0);
}

TEST_CASE("T-DESTR-12: struck rounds on a garrisoned man wear the building and his face") {
    Scene s = scene();
    World& w = *s.w;
    const std::uint32_t north = manAt(w, {55, 55}, 1); // face 2
    const std::uint32_t south = manAt(w, {55, 50}, 0); // face 0
    // Rifles and the GPMG give 0: D, the faces and the state do not move.
    for (const char* id : {"rifle_556", "gpmg_762"}) {
        REQUIRE(matrixBuilding(id) == 0);
        WorldTestAccess::strikeGarrison(w, s.firer, north, weapon(id));
        w.step();
    }
    CHECK(w.buildingDamage(0) == 0);
    CHECK(w.buildingFacePoints(0, 2) == 0);
    // The HMG: +1 to D and to his face; the autocannon more; a missile the most.
    const char* ids[] = {"hmg_127", "autocannon_30", "atgm_heavy"};
    std::int32_t d = 0, f2 = 0, f0 = 0;
    for (const char* id : ids) {
        const std::int32_t p = matrixBuilding(id);
        REQUIRE(p > 0);
        WorldTestAccess::strikeGarrison(w, s.firer, north, weapon(id));
        w.step();
        d += p;
        f2 += p;
        CAPTURE(id);
        CHECK(w.buildingDamage(0) == d);
        CHECK(w.buildingFacePoints(0, 2) == f2);
        WorldTestAccess::strikeGarrison(w, s.firer, south, weapon(id));
        w.step();
        d += p;
        f0 += p;
        CHECK(w.buildingDamage(0) == d);
        CHECK(w.buildingFacePoints(0, 0) == f0);
    }
    CHECK(matrixBuilding("hmg_127") == 1);
    // A man not garrisoned: nothing for the building.
    const std::uint32_t outside = dummy(w, 0, {111, 150});
    const std::int32_t before = w.buildingDamage(0);
    WorldTestAccess::strikeGarrison(w, s.firer, outside, weapon("atgm_heavy"));
    w.step();
    CHECK(w.buildingDamage(0) == before);
}

TEST_CASE(
    "T-DESTR-12: impacts take the matrix's building column; without the matrix a building takes nothing") {
    SUBCASE("each HE weapon gives its matrix points to D and one face") {
        for (const char* id :
             {"mortar_81", "mortar_120", "howitzer_155", "cannon_120", "rocket_122", "agl_40"}) {
            Scene s = scene();
            CAPTURE(id);
            impact(s, id, {111, 107});
            const std::int32_t p = matrixBuilding(id);
            CHECK(s.w->buildingDamage(0) == std::min(p, 120));
            std::int32_t onFaces = 0;
            for (std::uint32_t f = 0; f < 4; ++f)
                onFaces += s.w->buildingFacePoints(0, f);
            CHECK(onFaces == p);
        }
    }
    SUBCASE("a face is capped at max_points, though it may pass SP") {
        DataTables d = tables();
        d.combat->destruction.maxPoints = 300; // above SP (120): a face may hold more than the building
        for (auto& [id, row] : d.combat->destruction.matrix)
            if (id == "howitzer_155") row[static_cast<std::size_t>(DestructionClass::Building)] = 200;
        Scene s = scene({.data = &d});
        impact(s, "howitzer_155", {111, 107});
        CHECK(s.w->buildingFacePoints(0, 2) == 200);
        CHECK(s.w->buildingState(0) == 4);
        impact(s, "howitzer_155", {111, 107});
        CHECK(s.w->buildingFacePoints(0, 2) == 200); // a ruin takes no more
        auto r = rig({.data = &d});
        World& w = *r->world;
        const std::uint32_t firer = dummy(w, 1, {240, 240});
        WorldTestAccess::addBuildingDamage(w, 0, 10, firer, weapon("mortar_81"), 2);
        WorldTestAccess::addBuildingDamage(w, 0, 150, firer, weapon("mortar_81"), 2);
        CHECK(w.buildingFacePoints(0, 2) == 160);
        WorldTestAccess::addBuildingDamage(w, 0, 200, firer, weapon("mortar_81"), 2);
        CHECK(w.buildingFacePoints(0, 2) == 300); // the cap
    }
    SUBCASE("the matrix is the one source: a copy with another number gives that number") {
        DataTables d = tables();
        for (auto& [id, row] : d.combat->destruction.matrix)
            if (id == "mortar_81") row[static_cast<std::size_t>(DestructionClass::Building)] = 5;
        Scene s = scene({.data = &d});
        impact(s, "mortar_81", {111, 107});
        CHECK(s.w->buildingDamage(0) == 5);
        CHECK(s.w->buildingFacePoints(0, 2) == 5);
    }
    SUBCASE("tables without the destruction block: no points, hand points still count") {
        DataTables d = tables();
        d.combat->destruction = {};
        Scene s = scene({.data = &d});
        impact(s, "howitzer_155", {111, 107});
        CHECK(s.w->buildingDamage(0) == 0);
        CHECK(s.w->buildingFacePoints(0, 2) == 0);
        WorldTestAccess::addBuildingDamage(*s.w, 0, 48, s.firer, weapon("mortar_81"));
        s.w->step();
        CHECK(s.w->buildingState(0) == 2);
    }
}

TEST_CASE("T-DESTR-13: the half that falls") {
    const std::uint32_t mortar = weapon("mortar_81");
    SUBCASE("face 2 at 40 and face 0 at 20, then D to 84: the high half falls; its men are reslotted") {
        Scene s = scene();
        World& w = *s.w;
        const std::uint32_t squad = garrisonSquad(w, 1);
        const std::uint32_t man = w.squads()[squad].members[0];
        REQUIRE(w.soldierSlot(man));
        WorldTestAccess::addFacePoints(w, 0, 2, 40);
        WorldTestAccess::addFacePoints(w, 0, 0, 20);
        WorldTestAccess::addBuildingDamage(w, 0, 84, s.firer, mortar);
        w.step();
        REQUIRE(w.buildingState(0) == 3);
        CHECK(w.buildingFallenHalf(0) == kHalfHigh);
        CHECK(damaged(w) == std::vector<std::pair<std::uint32_t, std::int32_t>>{{0, 3}});
        CHECK(w.buildingFloors(0) == 1);
        CHECK(w.buildingCapacity(0) == 3);
        // He now holds a slot on a low-half facade cell (centre y < 106, cell y <= 52), ground floor.
        REQUIRE(w.soldierSlot(man));
        CHECK(w.soldierSlot(man)->cell.y <= 52);
        CHECK(w.soldierSlot(man)->floor == 0);
        CHECK(WorldTestAccess::cooldown(w, man) > 0);
    }
    SUBCASE("faces equal: the low half falls; a squad that enters afterwards gets no slot in it") {
        Scene s = scene();
        World& w = *s.w;
        WorldTestAccess::addBuildingDamage(w, 0, 84, s.firer, mortar); // no face points at all
        w.step();
        REQUIRE(w.buildingState(0) == 3);
        CHECK(w.buildingFallenHalf(0) == kHalfLow);
        // Q is south, so every nearest slot is in the low half: the entry takes the high half's cells only.
        const std::uint32_t squad = garrisonSquad(w, 3);
        for (const auto m : w.squads()[squad].members) {
            REQUIRE(w.soldierSlot(m));
            CAPTURE(w.soldierSlot(m)->cell.x);
            CHECK(w.soldierSlot(m)->cell.y >= 53);
            CHECK(w.soldierSlot(m)->floor == 0);
        }
    }
    SUBCASE("a tie on the face sums: the low half; the high half needs strictly more") {
        Scene s = scene();
        World& w = *s.w;
        WorldTestAccess::addFacePoints(w, 0, 0, 30);
        WorldTestAccess::addFacePoints(w, 0, 2, 30);
        WorldTestAccess::addFacePoints(w, 0, 1, 90); // on the line: neither half
        WorldTestAccess::addBuildingDamage(w, 0, 84, s.firer, mortar);
        w.step();
        CHECK(w.buildingFallenHalf(0) == kHalfLow);
    }
    SUBCASE("one point more on the high half is enough") {
        Scene s = scene();
        World& w = *s.w;
        WorldTestAccess::addFacePoints(w, 0, 0, 30);
        WorldTestAccess::addFacePoints(w, 0, 2, 31);
        WorldTestAccess::addBuildingDamage(w, 0, 84, s.firer, mortar);
        w.step();
        CHECK(w.buildingFallenHalf(0) == kHalfHigh);
    }
    SUBCASE("no half falls below state 3 or when state 3 is skipped; a ruin keeps the half") {
        Scene s = scene();
        World& w = *s.w;
        WorldTestAccess::addBuildingDamage(w, 0, 48, s.firer, mortar);
        w.step();
        CHECK(w.buildingFallenHalf(0) == 0);
        WorldTestAccess::addBuildingDamage(w, 0, 36, s.firer, mortar); // 84
        w.step();
        CHECK(w.buildingFallenHalf(0) == kHalfLow);
        WorldTestAccess::addBuildingDamage(w, 0, 36, s.firer, mortar); // 120: the ruin
        w.step();
        REQUIRE(w.buildingState(0) == 4);
        CHECK(w.buildingFallenHalf(0) == kHalfLow);
        Scene t = scene();
        WorldTestAccess::addBuildingDamage(*t.w, 0, 120, t.firer, mortar); // 0 -> 4
        t.w->step();
        REQUIRE(t.w->buildingState(0) == 4);
        CHECK(t.w->buildingFallenHalf(0) == 0);
    }
    SUBCASE("a ruined building takes no more points, and its faces keep theirs") {
        Scene s = scene();
        World& w = *s.w;
        impact(s, "howitzer_155", {111, 107});
        impact(s, "howitzer_155", {111, 107});
        impact(s, "howitzer_155", {111, 107});
        REQUIRE(w.buildingState(0) == 4);
        const std::int32_t face = w.buildingFacePoints(0, 2);
        CHECK(face == 135); // three hits: not capped by SP
        impact(s, "howitzer_155", {111, 107});
        CHECK(w.buildingFacePoints(0, 2) == face);
        CHECK(w.buildingDamage(0) == 120);
    }
    SUBCASE("a building loaded in state 3 has its low half fallen and no face points") {
        auto r = rig({.damage = {84}});
        World& w = *r->world;
        REQUIRE(w.buildingState(0) == 3);
        CHECK(w.buildingFallenHalf(0) == kHalfLow);
        for (std::uint32_t f = 0; f < 4; ++f)
            CHECK(w.buildingFacePoints(0, f) == 0);
        auto r2 = rig({.damage = {48}});
        CHECK(r2->world->buildingFallenHalf(0) == 0);
    }
}

TEST_CASE("T-DESTR-14: demolition, by charges and by tank rounds") {
    SUBCASE("breach charges: 60 each: state 2 after one, the ruin after two (state 3 skipped)") {
        Scene s = scene();
        World& w = *s.w;
        REQUIRE(matrixBuilding("breach_charge") == 60);
        WorldTestAccess::setCharge(w, {55, 55}, s.firer);
        w.step();
        CHECK(w.buildingDamage(0) == 60);
        CHECK(w.buildingState(0) == 2);
        WorldTestAccess::setCharge(w, {55, 55}, s.firer);
        w.step();
        CHECK(w.buildingDamage(0) == 120);
        CHECK(w.buildingState(0) == 4);
        CHECK(damaged(w) == std::vector<std::pair<std::uint32_t, std::int32_t>>{{0, 4}});
        CHECK(w.buildingFallenHalf(0) == 0);
        // The charge's blast gave its nearest face the same 60 each.
        CHECK(w.buildingFacePoints(0, 2) == 120);
    }
    SUBCASE("cannon_120 HE: states 1, 2, 3, 4 after 1, 3, 5, 6 rounds (20, 60, 100, 120)") {
        Scene s = scene();
        World& w = *s.w;
        const std::array<std::int32_t, 6> wantState = {1, 1, 2, 2, 3, 4};
        for (std::size_t k = 1; k <= 6; ++k) {
            impact(s, "cannon_120", {111, 107});
            CAPTURE(k);
            CHECK(w.buildingDamage(0) == std::min<std::int32_t>(20 * std::int32_t(k), 120));
            CHECK(w.buildingState(0) == wantState[k - 1]);
        }
        // Five rounds in, the building is in state 3 and the face that took the fire is the one that fell.
        CHECK(w.buildingFallenHalf(0) == kHalfHigh);
    }
}

TEST_CASE("T-DESTR-15: faces and the fallen half are in the hash and the snapshot") {
    const std::uint32_t mortar = weapon("mortar_81");
    SUBCASE("a face point changes the hash; so does the fallen half at equal D and faces' sum") {
        Scene a = scene(), b = scene();
        REQUIRE(a.w->stateHash() == b.w->stateHash());
        WorldTestAccess::addFacePoints(*a.w, 0, 2, 5);
        a.w->step();
        b.w->step();
        CHECK(a.w->stateHash() != b.w->stateHash());
        // Same D (84) and same face sum (30), a different half falls.
        Scene c = scene(), d = scene();
        WorldTestAccess::addFacePoints(*c.w, 0, 0, 30); // low faces hold more: the low half falls
        WorldTestAccess::addFacePoints(*d.w, 0, 2, 30); // the high half falls
        WorldTestAccess::addBuildingDamage(*c.w, 0, 84, c.firer, mortar);
        WorldTestAccess::addBuildingDamage(*d.w, 0, 84, d.firer, mortar);
        c.w->step();
        d.w->step();
        REQUIRE(c.w->buildingFallenHalf(0) == kHalfLow);
        REQUIRE(d.w->buildingFallenHalf(0) == kHalfHigh);
        CHECK(c.w->stateHash() != d.w->stateHash());
    }
    SUBCASE("the fallen half alone changes the hash") {
        Scene a = scene(), b = scene();
        WorldTestAccess::addBuildingDamage(*a.w, 0, 84, a.firer, mortar);
        WorldTestAccess::addBuildingDamage(*b.w, 0, 84, b.firer, mortar);
        a.w->step();
        b.w->step();
        REQUIRE(a.w->stateHash() == b.w->stateHash());
        WorldTestAccess::setFallenHalf(*b.w, 0, kHalfHigh);
        CHECK(a.w->stateHash() != b.w->stateHash());
    }
    SUBCASE("a struck round worth 0 points does not become the lastDamager (the collapse kills credit the "
            "real one)") {
        Scene s = scene();
        World& w = *s.w;
        const std::uint32_t second = dummy(w, 1, {240, 230});
        std::vector<std::uint32_t> men;
        for (int k = 0; k < 40; ++k)
            men.push_back(manAt(w, {55, 55}, 1));
        WorldTestAccess::addBuildingDamage(w, 0, 84, s.firer, mortar);           // state 3: collapse_kill 0.2
        WorldTestAccess::strikeGarrison(w, second, men[0], weapon("rifle_556")); // 0 points
        w.step();
        REQUIRE(w.buildingState(0) == 3);
        int kills = 0;
        for (const CombatEvent& e : w.events())
            if (e.type == CombatEventType::Kill) {
                ++kills;
                CHECK(e.shooter == s.firer);
            }
        CHECK(kills > 0);
    }
    SUBCASE("a snapshot round trip keeps faces, the holed flags and the half, and steps on identically") {
        Scene s = scene();
        World& w = *s.w;
        const std::uint32_t squad = garrisonSquad(w, 2);
        (void)squad;
        impact(s, "cannon_120", {111, 107});
        impact(s, "cannon_120", {111, 107});
        impact(s, "cannon_120", {111, 101});
        impact(s, "cannon_120", {111, 107});
        impact(s, "cannon_120", {111, 107});
        REQUIRE(w.buildingState(0) == 3);
        REQUIRE(w.buildingFaceHoled(0, 2));
        auto loaded = World::loadSnapshot(w.saveSnapshot(), s.rig->config);
        REQUIRE(loaded);
        CHECK(loaded->stateHash() == w.stateHash());
        for (std::uint32_t f = 0; f < 4; ++f) {
            CAPTURE(f);
            CHECK(loaded->buildingFacePoints(0, f) == w.buildingFacePoints(0, f));
            CHECK(loaded->buildingFaceHoled(0, f) == w.buildingFaceHoled(0, f));
        }
        CHECK(loaded->buildingFallenHalf(0) == w.buildingFallenHalf(0));
        for (int k = 0; k < 200; ++k) {
            w.step();
            loaded->step();
        }
        CHECK(loaded->stateHash() == w.stateHash());
    }
    SUBCASE("a snapshot that names a half for a building below state 3 is refused; one in state 3 with none "
            "too") {
        Scene s = scene();
        s.w->step();
        CHECK(World::loadSnapshot(s.w->saveSnapshot(), s.rig->config));
        WorldTestAccess::setFallenHalf(*s.w, 0, kHalfHigh); // state 0 with a fallen half
        CHECK_FALSE(World::loadSnapshot(s.w->saveSnapshot(), s.rig->config));
        Scene t = scene();
        WorldTestAccess::addBuildingDamage(*t.w, 0, 84, t.firer, mortar);
        t.w->step();
        REQUIRE(t.w->buildingState(0) == 3);
        CHECK(World::loadSnapshot(t.w->saveSnapshot(), t.rig->config));
        WorldTestAccess::setFallenHalf(*t.w, 0, 0); // state 3 with no fallen half
        CHECK_FALSE(World::loadSnapshot(t.w->saveSnapshot(), t.rig->config));
    }
}
