// Destruction B (#613; docs/design/destruction.md 3.3, 5-7, 12, 13, 15): walls, hedges and fences, woods and
// craters per cell: points from impacts (with splash) and struck rounds, the destruction step, the crush
// step, the rows on the World's grid (feature, forest state, crater), the engineers' gaps, the cell damage
// table in the hash and the snapshot. T-DESTR-8 to 11, 15 (cell parts); T-DESTR-14 and 16 are the buildings'
// (#614) and the soak (the PR body).
//
// Unless stated: grid G0, 64 x 64 cells (128 m) of open ground. Impacts land through the real step 5b path
// (WorldTestAccess::queueRound) from an unarmed player-1 firer far away. "hook" = WorldTestAccess.

#include <doctest/doctest.h>

#include <algorithm>
#include <functional>
#include <memory>
#include <set>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

// The shipped data plus test_dummy (one unarmed soldier, 1,000,000 hp) and test_hmg (the same carrying
// hmg_127, firing once a tick, never suppressed).
DataTables makeTables() {
    DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    DataTables d = r.tables;
    d.combat->classes[static_cast<std::size_t>(UnitClass::Infantry)].suppressible = false;
    d.weapons[*d.weaponIndex("hmg_127")].roundsPerMinute = 1200;
    UnitDef u = d.units[*d.unitIndex("adc_rifle_squad")];
    u.size = 1;
    u.hp = 1000000;
    u.weapons = {};
    u.id = "test_dummy";
    d.units.push_back(u);
    u.id = "test_hmg";
    u.weapons = {*d.weaponIndex("hmg_127")};
    d.units.push_back(u);
    return d;
}

const DataTables& tables() {
    static const DataTables t = makeTables();
    return t;
}

const CombatRules& rules() {
    return *tables().combat;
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

using Dress = std::function<void(GameplayGrid&)>;

struct Rig {
    GameplayGrid grid;
    std::vector<MapBuilding> buildings;
    std::vector<MapProp> props;
    std::unique_ptr<World> world;
    WorldConfig config;
    std::uint32_t firer = kNoSoldier;
};

std::unique_ptr<Rig> rig(const Dress& dress = {}, const DataTables* data = &tables(),
                         std::vector<MapBuilding> buildings = {}) {
    auto g = GameplayGrid::create(64, 64);
    REQUIRE(g);
    if (dress) dress(*g);
    g->rebuildCosts(data->terrain);
    auto r = std::make_unique<Rig>(Rig{*g, std::move(buildings), {}, nullptr, {}});
    r->config = {.seed = 7, .data = data, .grid = &r->grid, .buildings = &r->buildings};
    r->world = std::make_unique<World>(r->config);
    return r;
}

std::uint32_t spawn(World& w, PlayerId p, Vec2 at, std::uint32_t unitType) {
    const auto i = static_cast<std::uint32_t>(w.soldierCount());
    w.submit(
        {.tick = w.tick(), .player = p, .type = CommandType::SpawnSquad, .target = at, .unitType = unitType});
    w.submit({.tick = w.tick(),
              .player = p,
              .type = CommandType::SetFireMode,
              .squad = i,
              .fireMode = FireMode::HoldFire});
    w.step();
    REQUIRE(w.soldierCount() == i + 1);
    WorldTestAccess::place(w, i, at);
    return i;
}

// One impact of `weaponId` at `at`; the step it lands in is run. The firer is made on the first call.
void impact(Rig& r, const char* weaponId, Vec2 at) {
    if (r.firer == kNoSoldier) r.firer = spawn(*r.world, 1, {120, 120}, unit("test_dummy"));
    WorldTestAccess::queueRound(*r.world, r.firer, weapon(weaponId), at);
    r.world->step();
}

// The CellDamaged events of the last step of class `cls` as (cell, state).
using CellEvents = std::vector<std::pair<CellXY, std::int32_t>>;
CellEvents cellEvents(const World& w, DestructionClass cls) {
    CellEvents out;
    for (const CombatEvent& e : w.events())
        if (e.type == CombatEventType::CellDamaged && e.cellClass == cls)
            out.emplace_back(e.cell, e.cellState);
    return out;
}

void column(GameplayGrid& g, std::uint32_t x, std::uint32_t y0, std::uint32_t y1, Feature f) {
    for (std::uint32_t y = y0; y <= y1; ++y)
        g.setFeature(x, y, f);
}

// T-DESTR-8's lines: a wall in column 30, a hedge in column 40 and a fence in column 50, rows 10..40.
void lines(GameplayGrid& g) {
    column(g, 30, 10, 40, Feature::Wall);
    column(g, 40, 10, 40, Feature::Hedge);
    column(g, 50, 10, 40, Feature::Fence);
}

void forest(GameplayGrid& g, std::uint32_t x0, std::uint32_t x1, std::uint32_t y0, std::uint32_t y1) {
    for (std::uint32_t y = y0; y <= y1; ++y)
        for (std::uint32_t x = x0; x <= x1; ++x)
            g.setTerrain(x, y, TerrainClass::Forest);
}

struct Costs {
    Cost foot, wheeled, tracked;
    bool operator==(const Costs&) const = default;
};
Costs costs(const World& w, CellXY c) {
    const GameplayGrid& g = *w.grid();
    return {g.costAt(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Foot),
            g.costAt(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Wheeled),
            g.costAt(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Tracked)};
}

constexpr Cost kNo = kImpassable;
constexpr auto kWall = DestructionClass::Wall;
constexpr auto kHedge = DestructionClass::Hedge;
constexpr auto kFence = DestructionClass::Fence;
constexpr auto kForest = DestructionClass::Forest;
constexpr auto kGround = DestructionClass::Ground;

} // namespace

namespace doctest {
template <> struct StringMaker<Costs> {
    static String convert(const Costs& c) {
        return String(std::to_string(int(c.foot)).c_str()) + "/" + std::to_string(int(c.wheeled)).c_str() +
               "/" + std::to_string(int(c.tracked)).c_str();
    }
};
} // namespace doctest

TEST_CASE(
    "destruction cells: the grid layers allocate on the first state and leave every cost alone before") {
    auto g = GameplayGrid::create(32, 32);
    REQUIRE(g);
    g->rebuildCosts(tables().terrain);
    CHECK_FALSE(g->hasCellStates());
    g->setForestState(3, 3, 0); // zero allocates nothing
    g->setCraterState(3, 3, 0);
    CHECK_FALSE(g->hasCellStates());
    CHECK(g->forestStateAt(3, 3) == 0);
    g->setCraterState(3, 3, 2);
    CHECK(g->hasCellStates());
    CHECK(g->craterStateAt(3, 3) == 2);
    CHECK(g->craterStateAt(4, 3) == 0);
    CHECK(g->forestStateAt(3, 3) == 0);
    const GameplayGrid copy = *g;
    CHECK(copy.craterStateAt(3, 3) == 2); // a World's own copy keeps them
}

TEST_CASE("T-DESTR-8: lines under HE: points, splash, states, one event per cell") {
    {
        auto r = rig(lines);
        World& w = *r->world;
        impact(*r, "cannon_120", {61, 51}); // cell (30, 25): wall +20 = holed
        CHECK(w.cellPoints({30, 25}, kWall) == 20);
        CHECK(w.cellState({30, 25}, kWall) == 1);
        CHECK(cellEvents(w, kWall) == CellEvents{{{30, 25}, 1}});
        CHECK(cellEvents(w, kGround).empty()); // its crater waits under the wall: no event
        CHECK(w.cellState({30, 25}, kGround) == 1);
        CHECK(w.grid()->craterStateAt(30, 25) == 0);
        // holed: light cover, concealment 0.3
        const FeatureSight& fs = rules().featureSight(w.grid()->featureAt(30, 25));
        CHECK(fs.cover == CoverClass::Light);
        CHECK(fs.concealment == doctest::Approx(0.3));
    }
    {
        auto r = rig(lines);
        impact(*r, "cannon_120", {63, 51}); // cell (31, 25) is not a wall cell, and splash is 0
        CHECK(r->world->cellPoints({30, 25}, kWall) == 0);
        CHECK(cellEvents(*r->world, kWall).empty());
        CHECK(r->world->grid()->featureAt(30, 25) == Feature::Wall);
    }
    {
        auto r = rig(lines);
        World& w = *r->world;
        impact(*r, "mortar_81", {61, 51});
        CHECK(w.cellPoints({30, 25}, kWall) == 8);
        CHECK(cellEvents(w, kWall).empty());
        impact(*r, "mortar_81", {61, 51});
        CHECK(w.cellPoints({30, 25}, kWall) == 16);
        CHECK(cellEvents(w, kWall).empty());
        impact(*r, "mortar_81", {61, 51});
        CHECK(w.cellPoints({30, 25}, kWall) == 24);
        CHECK(cellEvents(w, kWall) == CellEvents{{{30, 25}, 1}}); // holed on the third
    }
    {
        // 155 mm at (63, 51) (cell (31, 25)): the wall cells within 2 cells, (30, 23..27), get 45 / 2 = 22.
        auto r = rig(lines);
        World& w = *r->world;
        impact(*r, "howitzer_155", {63, 51});
        CHECK(cellEvents(w, kWall) ==
              CellEvents{{{30, 23}, 1}, {{30, 24}, 1}, {{30, 25}, 1}, {{30, 26}, 1}, {{30, 27}, 1}});
        impact(*r, "howitzer_155", {61, 51}); // cell (30, 25) itself
        CHECK(w.cellPoints({30, 25}, kWall) == 67);
        CHECK(w.cellState({30, 25}, kWall) == 2); // rubble
        for (std::int32_t y : {23, 24, 26, 27}) {
            CHECK(w.cellPoints({30, y}, kWall) == 44);
            CHECK(w.cellState({30, y}, kWall) == 1);
        }
        CHECK(w.cellPoints({30, 22}, kWall) == 0);
        CHECK(w.cellPoints({30, 28}, kWall) == 0);
    }
    {
        auto r = rig(lines);
        World& w = *r->world;
        impact(*r, "cannon_120", {81, 51});
        CHECK(w.cellState({40, 25}, kHedge) == 1); // thinned
        auto s = rig(lines);
        World& v = *s->world;
        impact(*s, "howitzer_155", {81, 51});
        CHECK(cellEvents(v, kHedge) ==
              CellEvents{{{40, 23}, 1}, {{40, 24}, 1}, {{40, 25}, 1}, {{40, 26}, 1}, {{40, 27}, 1}});
        impact(*s, "howitzer_155", {81, 51});
        CHECK(v.cellPoints({40, 25}, kHedge) == 90);
        CHECK(v.cellState({40, 25}, kHedge) == 2);   // gapped
        CHECK(v.cellPoints({40, 24}, kHedge) == 44); // the ring: 22 twice, still thinned
        CHECK(v.cellState({40, 24}, kHedge) == 1);
    }
    {
        auto r = rig(lines);
        World& w = *r->world;
        impact(*r, "agl_40", {101, 51}); // fence cell (50, 25): +10 = down = gone
        CHECK(cellEvents(w, kFence) == CellEvents{{{50, 25}, 1}});
        CHECK(w.grid()->featureAt(50, 25) == Feature::None);
        auto s = rig(lines);
        impact(*s, "mortar_120", {103, 51}); // cell (51, 25) is open: the fence cells get 10 / 2 = 5 < 10
        CHECK(s->world->cellPoints({50, 25}, kFence) == 5);
        CHECK(s->world->cellState({50, 25}, kFence) == 0);
        CHECK(s->world->grid()->featureAt(50, 25) == Feature::Fence);
    }
    {
        // An impact off the grid gives no points anywhere; a gone cell takes no more line points.
        auto r = rig(lines);
        World& w = *r->world;
        impact(*r, "howitzer_155", {-30, 51});
        impact(*r, "howitzer_155", {500, 51});
        CHECK(w.cellDamages().empty());
        impact(*r, "agl_40", {101, 51});
        REQUIRE(w.cellState({50, 25}, kFence) == 1);
        impact(*r, "agl_40", {101, 51});
        CHECK(w.cellPoints({50, 25}, kFence) == 10);
        CHECK(cellEvents(w, kFence).empty());
    }
}

TEST_CASE("T-DESTR-8: the rows of each line state: costs, cover, sight, elevated rays") {
    auto r = rig(lines);
    World& w = *r->world;
    const auto setState = [&](CellXY c, DestructionClass cls, std::int32_t s) {
        WorldTestAccess::setCellState(w, c, cls, s);
    };
    CHECK(costs(w, {30, 25}) == Costs{58, kNo, 56}); // the wall as built (destruction.md 14.3)
    setState({30, 25}, kWall, 1);
    CHECK(costs(w, {30, 25}) == Costs{38, kNo, 45}); // holed
    CHECK(rules().featureSight(w.grid()->featureAt(30, 25)).cover == CoverClass::Light);
    setState({30, 25}, kWall, 2);
    CHECK(costs(w, {30, 25}) == Costs{29, kNo, 34}); // rubble
    const FeatureSight rubble = rules().featureSight(w.grid()->featureAt(30, 25));
    CHECK(rubble.cover == CoverClass::Light);
    CHECK(rubble.concealment == doctest::Approx(0.2));

    // The hedge cell at (40, 25) alone is the only line cell on row 25 of its column, so a ray along the row
    // crosses exactly it: thinned 0.5 (clear), not near an end; an elevated ray sees over it.
    const CellXY a{20, 25}, b{60, 25};
    CHECK(losOpacity(w.grid(), rules(), a, b) >= Scalar(1) - Scalar(0.0001)); // the hedge is 1.0: blocked
    setState({40, 25}, kHedge, 1);
    CHECK(costs(w, {40, 25}) == Costs{58, kNo, 45}); // thinned
    CHECK(rules().featureSight(w.grid()->featureAt(40, 25)).cover == CoverClass::Light);
    CHECK(rules().featureSight(w.grid()->featureAt(40, 25)).concealment == doctest::Approx(0.4));
    CHECK(losOpacity(w.grid(), rules(), a, b) == doctest::Approx(0.5));
    CHECK(losOpacity(w.grid(), rules(), a, b, {}, true) == Scalar(0));
    setState({40, 25}, kHedge, 2);
    CHECK(costs(w, {40, 25}) == Costs{29, kNo, 27}); // gapped
    CHECK(rules().featureSight(w.grid()->featureAt(40, 25)).cover == CoverClass::None);
    CHECK(rules().featureSight(w.grid()->featureAt(40, 25)).concealment == doctest::Approx(0.2));
    CHECK(losOpacity(w.grid(), rules(), a, b) == Scalar(0));
    // a gone fence cell: open ground, tight for wheels between its fence neighbours (26 x 8)
    setState({50, 25}, kFence, 1);
    CHECK(w.grid()->featureAt(50, 25) == Feature::None);
    CHECK(costs(w, {50, 25}) == Costs{19, 208, 22});
}

TEST_CASE("T-DESTR-3: struck rounds wear a wall: 20 HMG rounds hole it, the rifle does nothing") {
    const auto run = [](const char* shooter) {
        auto r = rig([](GameplayGrid& g) { column(g, 25, 20, 30, Feature::Wall); });
        World& w = *r->world;
        const std::uint32_t target = spawn(w, 0, {49, 53}, unit("test_dummy"));
        const std::uint32_t q = spawn(w, 1, {101, 53}, unit(shooter));
        w.submit({.tick = w.tick(),
                  .player = 1,
                  .type = CommandType::SetFireMode,
                  .squad = w.soldierSquad(q),
                  .fireMode = FireMode::FireAtWill});
        (void)target;
        Tick holed = kNeverTick;
        for (int k = 0; k < 4000 && holed == kNeverTick; ++k) {
            w.step();
            if (!cellEvents(w, kWall).empty()) holed = w.tick();
        }
        return std::pair{std::move(r), holed};
    };
    auto [hmg, holed] = run("test_hmg");
    REQUIRE(holed != kNeverTick);
    CHECK(hmg->world->cellPoints({25, 26}, kWall) == 20); // one point per struck round, holed at the 20th
    CHECK(hmg->world->cellState({25, 26}, kWall) == 1);
    CHECK(hmg->world->cellPoints({25, 25}, kWall) == 0); // only the struck cell
    CHECK(rules().featureSight(hmg->world->grid()->featureAt(25, 26)).cover == CoverClass::Light);
}

TEST_CASE("T-DESTR-9: a tank crossing a wall leaves a 3-cell lane; infantry and wheels leave none") {
    const auto drive = [](const char* unitId, std::int32_t holedFirst) {
        auto r = rig(lines);
        World& w = *r->world;
        if (holedFirst) WorldTestAccess::setCellState(w, {30, 15}, kWall, holedFirst);
        const std::uint32_t i = spawn(w, 0, {51, 31}, unit(unitId));
        w.submit({.tick = w.tick(), .player = 0, .type = CommandType::Move, .squad = i, .target = {71, 31}});
        CellEvents all;
        std::vector<Tick> ticks;
        for (int k = 0; k < 1500; ++k) {
            w.step();
            for (const auto& e : cellEvents(w, kWall)) {
                all.push_back(e);
                ticks.push_back(w.tick());
            }
        }
        return std::tuple{std::move(r), all, ticks};
    };
    const std::int32_t gone = 3; // wall states: intact, holed, rubble, then the one past the last
    for (std::int32_t before : {0, 1, 2}) {
        CAPTURE(before);
        auto [r, all, ticks] = drive("adc_mbt", before);
        CHECK(r->world->cellGoneState(kWall) == gone);
        CHECK(all == CellEvents{{{30, 14}, gone}, {{30, 15}, gone}, {{30, 16}, gone}});
        CHECK(ticks.front() == ticks.back()); // all on the tick the position entered the wall cell
        const World& w = *r->world;
        for (std::int32_t y : {14, 15, 16})
            CHECK(w.grid()->featureAt(30, std::uint32_t(y)) == Feature::None);
        CHECK(w.grid()->featureAt(30, 13) == Feature::Wall);
        CHECK(w.grid()->featureAt(30, 17) == Feature::Wall);
        CHECK(costs(w, {30, 15}) == Costs{19, 26, 22});
        CHECK(costs(w, {30, 14}) ==
              Costs{19, 208, 22}); // the two end cells border the wall: tight for wheels
        CHECK(costs(w, {30, 16}) == Costs{19, 208, 22});
    }
    {
        auto [r, all, ticks] = drive("test_dummy", 0);
        CHECK(all.empty());
        CHECK(r->world->grid()->featureAt(30, 15) == Feature::Wall);
        CHECK(r->world->soldierPosition(0).x > 62); // he did cross
    }
    {
        auto [r, all, ticks] = drive("adc_ltv", 0);
        CHECK(all.empty()); // wheels never enter a wall cell
        CHECK(r->world->grid()->featureAt(30, 15) == Feature::Wall);
    }
}

TEST_CASE("T-DESTR-9: a gone cell takes no more points, from a blast or the hook, and keeps no wall") {
    auto r = rig(lines);
    World& w = *r->world;
    const std::uint32_t i = spawn(w, 0, {51, 31}, unit("adc_mbt"));
    w.submit({.tick = w.tick(), .player = 0, .type = CommandType::Move, .squad = i, .target = {71, 31}});
    for (int k = 0; k < 1500; ++k)
        w.step();
    REQUIRE(w.cellState({30, 15}, kWall) == w.cellGoneState(kWall));
    const std::int32_t p = w.cellPoints({30, 15}, kWall);
    WorldTestAccess::addCellPoints(w, {30, 15}, kWall, 500);
    impact(*r, "howitzer_155", {61, 31});
    CHECK(w.cellPoints({30, 15}, kWall) == p);
    CHECK(w.cellState({30, 15}, kWall) == w.cellGoneState(kWall));
    CHECK(w.grid()->featureAt(30, 15) == Feature::None);
    // the 155's crater shows in the lane: ground state 2 on a cell with no feature left
    CHECK(w.cellState({30, 15}, kGround) == 2);
    CHECK(w.grid()->craterStateAt(30, 15) == 2);
}

TEST_CASE(
    "T-DESTR-9: a breach charge is accepted on a damaged wall; the gap takes its cells and stays a gap") {
    const Dress wallLine = [](GameplayGrid& g) {
        for (std::uint32_t x = 45; x <= 55; ++x)
            g.setFeature(x, 50, Feature::Wall);
    };
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    wallLine(*g);
    g->rebuildCosts(tables().terrain);
    GameplayGrid grid = *g;
    WorldConfig config{.seed = 7, .data = &tables(), .grid = &grid};
    World w(config);
    // engineers walk to the wall; the aim cell is a holed wall cell
    WorldTestAccess::setCellState(w, {50, 50}, kWall, 1);
    w.submit({.tick = 0,
              .player = 0,
              .type = CommandType::SpawnSquad,
              .target = {101, 70},
              .unitType = unit("adc_combat_engineers")});
    w.step();
    const auto squad = static_cast<std::uint32_t>(w.squads().size() - 1);
    w.submit(
        {.tick = w.tick(), .player = 0, .type = CommandType::Breach, .squad = squad, .target = {101, 101}});
    w.step();
    bool dropped = false;
    for (const CombatEvent& e : w.events())
        dropped |= e.type == CombatEventType::OrderDropped && e.order == CommandType::Breach;
    CHECK_FALSE(dropped);
    CHECK(w.squadBreach(squad).state != BreachState::None);

    // A holed wall cell is still breachable, a gone one and open ground are not.
    CHECK(w.isBreachableCell({50, 50}));
    CHECK(w.isBreachableCell({49, 50}));
    CHECK_FALSE(w.isBreachableCell({50, 51}));
    // The blast itself: a charge hooked at (50, 50): the gap takes the holed cell and its two neighbours.
    const std::uint32_t firer = w.squads()[squad].members[0];
    WorldTestAccess::setCharge(w, {50, 50}, firer);
    w.step();
    const CombatEvent* breached = nullptr;
    for (const CombatEvent& e : w.events())
        if (e.type == CombatEventType::Breached) breached = &e;
    REQUIRE(breached);
    CHECK(breached->cells == 3);
    for (std::int32_t x : {49, 50, 51}) {
        CHECK(w.grid()->featureAt(std::uint32_t(x), 50) == Feature::None);
        CHECK(w.cellState({x, 50}, kWall) == w.cellGoneState(kWall));
    }
    CHECK(w.grid()->featureAt(48, 50) == Feature::Wall);
    CHECK_FALSE(w.isBreachableCell({50, 50})); // gone
    CHECK(w.isBreachableCell({48, 50}));
    // A later hit gives the gap no wall back.
    WorldTestAccess::addCellPoints(w, {50, 50}, kWall, 100);
    w.step();
    CHECK(w.grid()->featureAt(50, 50) == Feature::None);
    // and the charge's own crater shows in the open gap (breach_charge ground 8)
    CHECK(w.cellState({50, 50}, kGround) == 1);
    CHECK(w.grid()->craterStateAt(50, 50) == 1);
}

TEST_CASE("T-DESTR-10: woods: stripped and felled cells, sight and costs, a tank strips what it enters") {
    const Dress wood = [](GameplayGrid& g) { forest(g, 20, 44, 20, 30); };
    {
        auto r = rig(wood);
        World& w = *r->world;
        impact(*r, "mortar_81", {65, 51}); // cell (32, 25)
        CHECK(w.cellPoints({32, 25}, kForest) == 10);
        CHECK(cellEvents(w, kForest).empty());
        impact(*r, "mortar_81", {65, 51});
        CHECK(cellEvents(w, kForest) == CellEvents{{{32, 25}, 1}});
    }
    {
        auto r = rig(wood);
        impact(*r, "cannon_120", {65, 51});
        CHECK(cellEvents(*r->world, kForest) == CellEvents{{{32, 25}, 1}});
    }
    {
        auto r = rig(wood);
        impact(*r, "agl_40", {65, 51});
        CHECK(r->world->cellPoints({32, 25}, kForest) == 4);
        CHECK(cellEvents(*r->world, kForest).empty());
    }
    {
        // Cell (20, 25): x 18..19 are open, so 15 cells (x 20..22, y 23..27) are stripped by the ring's 30.
        auto r = rig(wood);
        impact(*r, "howitzer_155", {41, 51});
        const CellEvents ev = cellEvents(*r->world, kForest);
        CHECK(ev.size() == 15);
        std::set<std::pair<int, int>> got;
        for (const auto& e : ev) {
            got.emplace(e.first.x, e.first.y);
            CHECK(e.second == 1);
        }
        std::set<std::pair<int, int>> want;
        for (int y = 23; y <= 27; ++y)
            for (int x = 20; x <= 22; ++x)
                want.emplace(x, y);
        CHECK(got == want);
    }
    {
        // Sight along row 25 through the whole wood, then through a stripped patch (5 cells of its row).
        auto r = rig(wood);
        World& w = *r->world;
        const CellXY a{19, 25}, b{45, 25};
        CHECK(losOpacity(w.grid(), rules(), a, b) >= Scalar(1));
        impact(*r, "howitzer_155", {65, 51});
        CHECK(losOpacity(w.grid(), rules(), a, b) == doctest::Approx(0.9).epsilon(0.01));
        // Two 155s: the centre is felled (heavy cover, 48 / - / 64), the rest of its 5 x 5 stripped (60).
        CHECK(w.cellPoints({32, 25}, kForest) == 60);
        CHECK(w.cellState({32, 25}, kForest) == 1);
        impact(*r, "howitzer_155", {65, 51});
        CHECK(w.cellPoints({32, 25}, kForest) == 120);
        CHECK(w.cellState({32, 25}, kForest) == 2);
        CHECK(cellTerrainSight(w.grid(), rules(), {32, 25}).cover == CoverClass::Heavy);
        CHECK(cellTerrainSight(w.grid(), rules(), {32, 25}).concealment == doctest::Approx(0.3));
        CHECK(w.cellPoints({31, 25}, kForest) == 60);
        CHECK(w.cellState({31, 25}, kForest) == 1);
        CHECK(cellTerrainSight(w.grid(), rules(), {31, 25}).opacityPerM == doctest::Approx(0.01));
        CHECK(cellTerrainSight(w.grid(), rules(), {33, 25}).opacityPerM == doctest::Approx(0.01));
        CHECK(cellTerrainSight(w.grid(), rules(), {36, 25}).opacityPerM ==
              doctest::Approx(0.02)); // untouched
        // The two 155s also cratered the cells (45 + 45 and 22 + 22 points: crater_large both), and a crater
        // combines with the row: forest row x crater multipliers (destruction.md 6): felled 4.5 / - / 5.2 x
        // 16, stripped 3.3 / - / 4.5 x 16... foot 3.0 x 1.5, tracked 4.0 x 1.3 for the centre.
        CHECK(w.cellState({32, 25}, kGround) == 2);
        CHECK(costs(w, {32, 25}) == Costs{72, kNo, 83});
        CHECK(cellTerrainSight(w.grid(), rules(), {31, 25}).cover == CoverClass::Heavy); // its crater's
    }
    {
        // The rows alone (no crater under them): felled 48 / - / 64, heavy / 0.3; stripped 35 / - / 48,
        // light.
        auto r = rig(wood);
        World& w = *r->world;
        WorldTestAccess::setCellState(w, {32, 25}, kForest, 2);
        WorldTestAccess::setCellState(w, {31, 25}, kForest, 1);
        CHECK(costs(w, {32, 25}) == Costs{48, kNo, 64});
        CHECK(costs(w, {31, 25}) == Costs{35, kNo, 48});
        CHECK(cellTerrainSight(w.grid(), rules(), {32, 25}).cover == CoverClass::Heavy);
        CHECK(cellTerrainSight(w.grid(), rules(), {31, 25}).cover == CoverClass::Light);
        CHECK(cellTerrainSight(w.grid(), rules(), {31, 25}).concealment == doctest::Approx(0.3));
    }
    {
        // A tank strips exactly the cells its position enters (the wood is a full-width band: no way round).
        auto r = rig([](GameplayGrid& g) { forest(g, 20, 44, 0, 63); });
        World& w = *r->world;
        const std::uint32_t i = spawn(w, 0, {30, 51}, unit("adc_mbt"));
        w.submit({.tick = w.tick(), .player = 0, .type = CommandType::Move, .squad = i, .target = {100, 51}});
        std::set<std::pair<int, int>> entered;
        CellXY last = cellOf(w.soldierPosition(i));
        for (int k = 0; k < 2400; ++k) {
            w.step();
            const CellXY now = cellOf(w.soldierPosition(i));
            if (now != last &&
                w.grid()->terrainAt(std::uint32_t(now.x), std::uint32_t(now.y)) == TerrainClass::Forest)
                entered.emplace(now.x, now.y);
            last = now;
        }
        std::set<std::pair<int, int>> stripped;
        for (const CellDamage& e : w.cellDamages())
            if (e.cls == kForest && e.state == 1) stripped.emplace(int(e.cell % 64), int(e.cell / 64));
        CHECK(entered.size() >= 20);
        CHECK(stripped == entered);
    }
}

TEST_CASE("T-DESTR-11: craters: cover, concealment and costs; water, buildings and feature cells show none") {
    {
        auto r = rig();
        World& w = *r->world;
        impact(*r, "mortar_81", {11, 11}); // cell (5, 5)
        CHECK(cellEvents(w, kGround) == CellEvents{{{5, 5}, 1}});
        const CoverResult in = coverAgainst(w.grid(), rules(), {5, 5}, {12, 5}, true);
        CHECK(in.cover == CoverClass::Light);
        CHECK(in.concealment == doctest::Approx(0.2));
        CHECK(costs(w, {5, 5}) == Costs{23, 38, 25});
        // A man beside it (not in it) gets nothing from it, even with the crater on his ray.
        const CoverResult beside = coverAgainst(w.grid(), rules(), {6, 5}, {0, 5}, true);
        CHECK(beside.cover == CoverClass::None);
    }
    {
        auto r = rig();
        World& w = *r->world;
        impact(*r, "howitzer_155", {11, 11});
        CHECK(w.cellState({5, 5}, kGround) == 2);
        CHECK(coverAgainst(w.grid(), rules(), {5, 5}, {12, 5}, true).cover == CoverClass::Heavy);
        CHECK(coverAgainst(w.grid(), rules(), {5, 5}, {12, 5}, true).concealment == doctest::Approx(0.3));
        CHECK(costs(w, {5, 5}) == Costs{29, 77, 29});
        const CellEvents ev = cellEvents(w, kGround);
        CHECK(ev.size() == 25);
        std::int32_t small = 0;
        for (const auto& e : ev)
            small += e.second == 1 && w.cellPoints(e.first, kGround) == 22;
        CHECK(small == 24); // the ring of 24 cells within 2: 45 / 2 = 22 >= 8
    }
    {
        auto r = rig([](GameplayGrid& g) { g.setTerrain(5, 5, TerrainClass::Road); });
        World& w = *r->world;
        const Costs before = costs(w, {5, 5});
        impact(*r, "howitzer_155", {11, 11});
        CHECK(before != costs(w, {5, 5}));
        CHECK(costs(w, {5, 5}) == Costs{24, 48, 21}); // 1.0 x 1.5 x 16, x 3.0, x 1.3
    }
    {
        auto r = rig([](GameplayGrid& g) { g.setTerrain(5, 5, TerrainClass::Water); });
        World& w = *r->world;
        const Costs before = costs(w, {5, 5});
        impact(*r, "mortar_81", {11, 11});
        CHECK(w.cellPoints({5, 5}, kGround) == 8); // recorded
        CHECK(w.cellState({5, 5}, kGround) == 1);
        CHECK(w.grid()->craterStateAt(5, 5) == 0); // shown nowhere
        CHECK(costs(w, {5, 5}) == before);
        CHECK(cellEvents(w, kGround).empty());
    }
    {
        // A building cell that the grid holds no feature for: only the building table says it is one.
        MapBuilding b{
            .id = "b", .kind = "house", .heightM = 7, .polygon = {{8, 8}, {16, 8}, {16, 16}, {8, 16}}};
        auto r = rig({}, &tables(), {b});
        World& w = *r->world;
        REQUIRE(w.buildingCount() == 1);
        REQUIRE(w.grid()->featureAt(5, 5) == Feature::None);
        impact(*r, "mortar_81", {11, 11});
        REQUIRE(w.cellPoints({5, 5}, kGround) == 8);
        CHECK(w.grid()->craterStateAt(5, 5) == 0);
        CHECK(cellEvents(w, kGround).empty());
        // the same impact, away from the building, does show
        impact(*r, "mortar_81", {41, 41});
        CHECK(w.grid()->craterStateAt(20, 20) == 1);
    }
    {
        // A prop cell records the points and keeps its row; the crater shows once the prop is gone (burnt
        // bales read the terrain alone).
        MapProp bales;
        bales.id = "p";
        bales.type = Feature::Bales;
        bales.cells = {{5, 5}};
        auto g = GameplayGrid::create(64, 64);
        REQUIRE(g);
        g->setFeature(5, 5, Feature::Bales);
        g->rebuildCosts(tables().terrain);
        GameplayGrid grid = *g;
        std::vector<MapProp> props{bales};
        World w({.seed = 7, .data = &tables(), .grid = &grid, .props = &props});
        WorldTestAccess::addCellPoints(w, {5, 5}, kGround, 8);
        w.step();
        CHECK(w.cellState({5, 5}, kGround) == 1);
        CHECK(w.grid()->craterStateAt(5, 5) == 0);
        CHECK(w.grid()->featureAt(5, 5) == Feature::Bales);
        WorldTestAccess::setPropState(w, 0, 3); // burnt: gone
        CHECK(w.grid()->featureAt(5, 5) == Feature::None);
        CHECK(w.grid()->craterStateAt(5, 5) == 1);
        CHECK(costs(w, {5, 5}) == Costs{23, 38, 25});
    }
}

TEST_CASE("T-DESTR-11: a ground hit on a ruin cell leaves the ruin's costs and shows no crater") {
    // The cell damage step rebuilds the costs of a cell whose ground state rose; a ruin cell (buildings.md
    // 19.7: foot 3.0, tracked 3.0, wheels never) must keep the ruin row's numbers, not open ground's.
    MapBuilding b{.id = "b", .kind = "house", .heightM = 7, .polygon = {{8, 8}, {16, 8}, {16, 16}, {8, 16}}};
    const Dress dress = [&](GameplayGrid& g) {
        for (const CellXY c : polygonCells(b.polygon, 64))
            g.setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    };
    auto r = rig(dress, &tables(), {b});
    World& w = *r->world;
    const std::uint32_t firer = spawn(w, 1, {120, 120}, unit("test_dummy"));
    WorldTestAccess::addBuildingDamage(w, 0, 100000, firer, weapon("howitzer_155"));
    w.step();
    REQUIRE(w.buildingState(0) == 4);
    REQUIRE(w.grid()->featureAt(5, 5) == Feature::Ruin);
    const Costs before = costs(w, {5, 5});
    CHECK(before == Costs{58, kNo, 67}); // the ruin row on this ground (open ground alone is 19 / 26 / 22)
    impact(*r, "mortar_81", {11, 11});
    REQUIRE(w.cellPoints({5, 5}, kGround) == 8);
    CHECK(costs(w, {5, 5}) == before);
    CHECK(w.grid()->craterStateAt(5, 5) == 0);
    CHECK(w.grid()->featureAt(5, 5) == Feature::Ruin);
}

TEST_CASE("T-DESTR-11: the ruin row is in the cell rules of a World that has props but no cell rules") {
    // A class list with no fence states leaves the cell rules off (initCells) while the props still work; any
    // settleCell on a ruin cell then still rebuilds it with the ruin row.
    DataTables noFence = tables();
    noFence.combat->destruction.classes[static_cast<std::size_t>(DestructionClass::Fence)].states.clear();
    MapBuilding b{.id = "b", .kind = "house", .heightM = 7, .polygon = {{8, 8}, {16, 8}, {16, 16}, {8, 16}}};
    const Dress dress = [&](GameplayGrid& g) {
        for (const CellXY c : polygonCells(b.polygon, 64))
            g.setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    };
    auto r = rig(dress, &noFence, {b});
    World& w = *r->world;
    REQUIRE_FALSE(WorldTestAccess::cellsOn(w));
    const std::uint32_t firer = spawn(w, 1, {120, 120}, unit("test_dummy"));
    WorldTestAccess::addBuildingDamage(w, 0, 100000, firer, weapon("howitzer_155"));
    w.step();
    REQUIRE(w.buildingState(0) == 4);
    const Costs before = costs(w, {5, 5});
    CHECK(before == Costs{58, kNo, 67});
    WorldTestAccess::settleCell(w, {5, 5});
    CHECK(costs(w, {5, 5}) == before);
}

TEST_CASE("T-DESTR-15: a charge's gap is entered in the table even past the cap; the World owns its grid") {
    DataTables small = tables();
    small.combat->destruction.maxCellsDamaged = 1;
    auto r = rig(lines, &small);
    World& w = *r->world;
    const std::uint32_t firer = spawn(w, 1, {120, 120}, unit("test_dummy"));
    WorldTestAccess::setCharge(w, {30, 25}, firer);
    w.step();
    // The blast's own ground points took the one entry the cap allows; the gap cells (30, 24..26) are forced.
    for (std::int32_t y : {24, 25, 26}) {
        CHECK(w.cellState({30, y}, kWall) == w.cellGoneState(kWall));
        CHECK(w.grid()->featureAt(30, std::uint32_t(y)) == Feature::None);
    }
    CHECK(w.cellDamages().size() > 1);
    CHECK(w.cellPoints({30, 23}, kGround) == 0); // no other new cell took points
    // Ownership: with breaching off, only the destruction rules make the World own its grid.
    DataTables noBreach = tables();
    noBreach.combat->breach = {};
    auto s = rig(lines, &noBreach);
    CHECK(s->world->grid() != &s->grid);
    impact(*s, "cannon_120", {61, 51});
    CHECK(s->world->cellState({30, 25}, kWall) == 1);
    CHECK(s->grid.featureAt(30, 25) == Feature::Wall); // the map's own grid is never written
}

TEST_CASE("T-DESTR-15: the cell damage table: the cap, sorted order, the hash, two runs") {
    {
        // The cap: past max_cells_damaged no new cell takes points.
        DataTables small = tables();
        small.combat->destruction.maxCellsDamaged = 4;
        auto r = rig({}, &small);
        impact(*r, "howitzer_155", {11, 11});
        // The 5 x 5 cells are scanned row by row from (3, 3): the first four take the table, the rest
        // nothing.
        CHECK(r->world->cellDamages().size() == 4);
        CHECK(r->world->cellPoints({3, 3}, kGround) == 22);
        CHECK(r->world->cellPoints({6, 3}, kGround) == 22);
        CHECK(r->world->cellPoints({7, 3}, kGround) == 0);
        CHECK(r->world->cellPoints({5, 5}, kGround) == 0);
    }
    {
        // The table is sorted whatever the order the impacts came in, and so is the hash. Without blast dust:
        // its clouds take ids in landing order (weather.md 5.1, #939), which the cloud hash rightly sees.
        DataTables noDust = tables();
        noDust.combat->blastDust = {};
        auto a = rig(lines, &noDust), b = rig(lines, &noDust);
        const std::uint32_t fa = spawn(*a->world, 1, {120, 120}, unit("test_dummy"));
        const std::uint32_t fb = spawn(*b->world, 1, {120, 120}, unit("test_dummy"));
        WorldTestAccess::queueRound(*a->world, fa, weapon("howitzer_155"), {61, 51});
        WorldTestAccess::queueRound(*a->world, fa, weapon("mortar_120"), {41, 21});
        WorldTestAccess::queueRound(*b->world, fb, weapon("mortar_120"), {41, 21});
        WorldTestAccess::queueRound(*b->world, fb, weapon("howitzer_155"), {61, 51});
        a->world->step();
        b->world->step();
        const auto& t = a->world->cellDamages();
        REQUIRE(t.size() > 10);
        CHECK(std::is_sorted(t.begin(), t.end(), [](const CellDamage& x, const CellDamage& y) {
            return x.cell != y.cell ? x.cell < y.cell : x.cls < y.cls;
        }));
        CHECK(a->world->stateHash() == b->world->stateHash());
    }
    {
        // Each of a cell's points, a cell's state and a gone cell moves the hash on its tick.
        auto a = rig(lines), b = rig(lines);
        CHECK(a->world->stateHash() == b->world->stateHash());
        a->world->step();
        b->world->step();
        REQUIRE(a->world->stateHash() == b->world->stateHash());
        WorldTestAccess::addCellPoints(*a->world, {30, 25}, kWall, 5);
        a->world->step();
        b->world->step();
        CHECK(a->world->stateHash() != b->world->stateHash());
        const std::uint64_t h5 = a->world->stateHash();
        auto c = rig(lines);
        c->world->step();
        WorldTestAccess::addCellPoints(*c->world, {30, 25}, kWall, 6);
        c->world->step();
        CHECK(c->world->stateHash() != h5); // the points themselves
        auto d = rig(lines), e = rig(lines);
        d->world->step();
        e->world->step();
        WorldTestAccess::setCellState(*d->world, {30, 25}, kWall, 1);
        WorldTestAccess::setCellState(*e->world, {30, 25}, kWall, 2);
        d->world->step();
        e->world->step();
        CHECK(d->world->stateHash() != e->world->stateHash()); // the state (the points differ too, 20 / 60)
        // The same points on a different cell.
        auto f = rig(lines), g = rig(lines);
        f->world->step();
        g->world->step();
        WorldTestAccess::addCellPoints(*f->world, {30, 25}, kWall, 5);
        WorldTestAccess::addCellPoints(*g->world, {30, 26}, kWall, 5);
        f->world->step();
        g->world->step();
        CHECK(f->world->stateHash() != g->world->stateHash());
    }
    {
        // No cell damaged: the hash is what a world with no destruction rules at all would have had, plus
        // nothing: a run with no impact keeps its hash.
        DataTables off = tables();
        off.combat->destruction = {};
        auto a = rig(lines), b = rig(lines, &off);
        a->world->step();
        b->world->step();
        CHECK(a->world->cellDamages().empty());
        CHECK(WorldTestAccess::cellsOn(*a->world));
        CHECK(!WorldTestAccess::cellsOn(*b->world));
    }
}

TEST_CASE("T-DESTR-15: cells survive a snapshot, mid-battle, and the copy steps on identically") {
    auto r = rig([](GameplayGrid& g) {
        lines(g);
        forest(g, 20, 44, 20, 30);
    });
    World& w = *r->world;
    impact(*r, "howitzer_155", {63, 51}); // wall holed and rubble
    impact(*r, "howitzer_155", {65, 51}); // wood
    impact(*r, "mortar_81", {11, 11});    // a crater
    impact(*r, "agl_40", {101, 51});      // a fence down
    const std::uint32_t tank = spawn(w, 0, {51, 31}, unit("adc_mbt"));
    w.submit({.tick = w.tick(),
              .player = 0,
              .type = CommandType::Move,
              .squad = w.soldierSquad(tank),
              .target = {71, 31}});
    for (int k = 0; k < 400; ++k)
        w.step();
    REQUIRE(w.cellDamages().size() > 20);
    REQUIRE(w.cellState({30, 15}, kWall) == w.cellGoneState(kWall)); // the tank's lane
    const auto saved = w.saveSnapshot();
    auto copy = World::loadSnapshot(saved, r->config);
    REQUIRE(copy);
    CHECK(copy->stateHash() == w.stateHash());
    CHECK(copy->grid()->contentHash() == w.grid()->contentHash());
    CHECK(copy->grid()->forestStateAt(32, 25) == w.grid()->forestStateAt(32, 25));
    CHECK(copy->grid()->craterStateAt(5, 5) == w.grid()->craterStateAt(5, 5));
    REQUIRE(copy->cellDamages().size() == w.cellDamages().size());
    for (std::size_t k = 0; k < w.cellDamages().size(); ++k) {
        const CellDamage &x = w.cellDamages()[k], &y = copy->cellDamages()[k];
        CHECK((x.cell == y.cell && x.cls == y.cls && x.state == y.state && x.points == y.points));
    }
    for (int k = 0; k < 200; ++k) {
        w.step();
        copy->step();
        REQUIRE(copy->stateHash() == w.stateHash());
    }
}

TEST_CASE("T-DESTR-15: a snapshot's cell block is checked: a flag that disagrees, a table that cannot be") {
    auto r = rig(lines);
    World& w = *r->world;
    impact(*r, "cannon_120", {61, 51});
    REQUIRE(World::loadSnapshot(w.saveSnapshot(), r->config));
    // The flag. A save made as if the cell rules were off is refused where they are on (the data hash and the
    // grid hash cannot tell these two apart: only the flag can).
    WorldTestAccess::setCellsOn(w, false);
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), r->config));
    WorldTestAccess::setCellsOn(w, true);
    CHECK(World::loadSnapshot(w.saveSnapshot(), r->config));
    // Tables that cannot be: each hand-made entry is refused.
    const auto refused = [&](const std::function<void(std::vector<CellDamage>&)>& edit) {
        auto s = rig(lines);
        impact(*s, "cannon_120", {61, 51});
        edit(WorldTestAccess::cellTable(*s->world));
        return !World::loadSnapshot(s->world->saveSnapshot(), s->config);
    };
    const std::uint32_t wallCell = 25 * 64 + 30, openCell = 25 * 64 + 10;
    CHECK(refused([&](auto& t) { t.push_back({wallCell + 1, kWall, 0, 1}); })); // not a wall cell
    CHECK(refused([&](auto& t) { t.push_back({openCell, kForest, 0, 1}); }));   // not forest terrain
    CHECK(refused([&](auto& t) { t.insert(t.begin(), t.back()); }));            // out of order
    CHECK(refused([&](auto& t) { t.push_back(t.back()); }));                    // a duplicate
    CHECK(refused([&](auto& t) { t[0].state = 9; }));                           // past the class's states
    CHECK(refused([&](auto& t) { t[0].points = -1; }));
    CHECK(refused([&](auto& t) { t[0].points = 1000000; }));                 // over max_points
    CHECK(refused([&](auto& t) { t.push_back({64 * 64, kGround, 0, 1}); })); // off the grid
    CHECK_FALSE(
        refused([&](auto& t) { t.push_back({wallCell + 64, kWall, 1, 20}); })); // a real wall cell: fine
}

TEST_CASE("destruction cells: the Fence / Hedge / Wall entry state can be read back through the API") {
    auto r = rig(lines);
    World& w = *r->world;
    CHECK(w.cellState({30, 25}, kWall) == 0);
    CHECK(w.cellPoints({30, 25}, kWall) == 0);
    CHECK(w.cellState({-1, 3}, kWall) == 0);
    CHECK(w.cellState({999, 3}, kGround) == 0);
    CHECK(w.cellGoneState(kFence) == 1); // fence: `down` is its gone state
    CHECK(w.cellGoneState(kHedge) == 3); // hedge, wall: one past the last state
    CHECK(w.cellGoneState(kWall) == 3);
}
