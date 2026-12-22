// Vehicle wrecks (#1335, docs/design/wrecks.md): T-HULK-1..11 (14), the hulks block's loader (10) and the
// snapshot's refusals (8.2). The rules are the repository's data (map 01's tables) on a 128 x 128 grid of
// open terrain, with test units copied from data/units.csv rows: unarmed vehicles and soldiers with 1,000,000
// hp (a target that must survive, as T-VDM), and one-weapon soldiers to shoot. No crew survives a kill here
// (an armed crew bailing out would join the fight, vehicles.md 8.6). A kill is a real shot where a test says
// so (T-HULK-2), otherwise an outcome mark applied by the next step's apply step
// (WorldTestAccess::markVehicle): the "kill tick" is that step's tick.

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <functional>
#include <memory>
#include <optional>
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/path.h"
#include "simcore/rng.h"
#include "simcore/snapshot.h"
#include "simcore/vehicle.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

DataTables makeTables() {
    DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    DataTables d = r.tables;
    REQUIRE(d.combat);
    REQUIRE(d.combat->hulks.enabled);
    d.combat->vehicleDamage.bailSurviveKnockedOut = 0;
    d.combat->vehicleDamage.bailSurviveBrewedUp = 0;
    const auto weapon = [&](const char* id) {
        const auto k = d.weaponIndex(id);
        REQUIRE(k);
        return *k;
    };
    const auto add = [&](const char* from, const char* id, std::uint32_t size,
                         std::vector<std::uint32_t> weapons) {
        const auto k = d.unitIndex(from);
        REQUIRE(k);
        UnitDef u = d.units[*k];
        u.id = id;
        u.size = size;
        u.hp = 1000000;
        u.weapons = std::move(weapons);
        d.units.push_back(u);
    };
    add("adc_mbt", "t_mbt", 1, {});                              // side armour 8
    add("adc_ltv", "t_ltv", 1, {});                              // side armour 1 (T-HULK-4's isolation)
    add("adc_rifle_squad", "t_dummy", 1, {});                    // a man who never fires
    add("adc_rifle_squad", "t_section", 3, {});                  // T-HULK-7's squad
    add("adc_rifle_squad", "t_rifle", 1, {weapon("rifle_556")}); // T-HULK-4's shooters
    add("adc_rifle_squad", "t_hmg", 1, {weapon("hmg_127")});
    add("adc_rifle_squad", "t_gun", 1, {weapon("cannon_120")}); // T-HULK-2's killer
    return d;
}

const DataTables& baseTables() {
    static const DataTables t = makeTables();
    return t;
}

std::uint32_t unit(const char* id) {
    const auto k = baseTables().unitIndex(id);
    REQUIRE(k);
    return *k;
}

// A copy of the tables (the rules by value: a deep copy), changed by `edit`.
std::unique_ptr<DataTables> tables(const std::function<void(DataTables&)>& edit = {}) {
    auto t = std::make_unique<DataTables>(baseTables());
    if (edit) edit(*t);
    return t;
}

// Every outcome row at `o` 100 (as T-VDM).
void forceOutcome(DataTables& t, VehicleOutcome o) {
    for (auto& row : t.combat->vehicleDamage.outcomes) {
        row.fill(0);
        row[static_cast<std::size_t>(o)] = 100;
    }
}

using Dress = std::function<void(GameplayGrid&)>;

struct Rig {
    std::unique_ptr<DataTables> data;
    std::optional<GameplayGrid> grid;
    std::vector<ScenarioSide> sides;
    std::vector<MapBuilding> buildings;
    WorldConfig config;
    std::optional<World> w;
};

std::unique_ptr<Rig> rig(std::unique_ptr<DataTables> data, const Dress& dress = {},
                         std::vector<ScenarioSide> sides = {}, std::uint32_t height = 128,
                         std::vector<MapBuilding> buildings = {}) {
    auto r = std::make_unique<Rig>();
    r->data = std::move(data);
    r->grid = GameplayGrid::create(128, height);
    REQUIRE(r->grid);
    if (dress) dress(*r->grid);
    r->grid->rebuildCosts(r->data->terrain);
    r->sides = std::move(sides);
    r->buildings = std::move(buildings);
    r->config = {.seed = 7,
                 .data = r->data.get(),
                 .grid = &*r->grid,
                 .sides = r->sides.empty() ? nullptr : &r->sides,
                 .buildings = &r->buildings};
    r->w.emplace(r->config);
    return r;
}

// Spawns a squad of `unitType` (every member put exactly on `at`, facing `heading`) and steps once; returns
// its first soldier. `hold`: the squad holds its fire.
std::uint32_t spawn(World& w, PlayerId p, Vec2 at, std::uint32_t unitType, Vec2 heading = {0, 1},
                    bool hold = true) {
    const auto first = static_cast<std::uint32_t>(w.soldierCount());
    const auto squad = static_cast<std::uint32_t>(w.squads().size());
    w.submit(
        {.tick = w.tick(), .player = p, .type = CommandType::SpawnSquad, .target = at, .unitType = unitType});
    if (hold)
        w.submit({.tick = w.tick(),
                  .player = p,
                  .type = CommandType::SetFireMode,
                  .squad = squad,
                  .fireMode = FireMode::HoldFire});
    w.step();
    REQUIRE(w.squads().size() == squad + 1);
    for (auto i = first; i < w.soldierCount(); ++i) {
        WorldTestAccess::place(w, i, at);
        WorldTestAccess::setHeading(w, i, heading);
    }
    return first;
}

std::uint32_t squadOf(const World& w, std::uint32_t soldier) {
    for (std::uint32_t s = 0; s < w.squads().size(); ++s)
        for (const std::uint32_t m : w.squads()[s].members)
            if (m == soldier) return s;
    FAIL("no squad");
    return 0;
}

// Marks vehicle v with outcome o and runs the step whose apply step applies it; returns that step's tick.
Tick mark(World& w, std::uint32_t v, VehicleOutcome o) {
    WorldTestAccess::markVehicle(w, v, o);
    const Tick t = w.tick();
    w.step();
    return t;
}

// The last step's events of `type`.
std::vector<CombatEvent> eventsOf(const World& w, CombatEventType type) {
    std::vector<CombatEvent> out;
    for (const CombatEvent& e : w.events())
        if (e.type == type) out.push_back(e);
    return out;
}

Feature featureAt(const World& w, CellXY c) {
    return w.grid()->featureAt(std::uint32_t(c.x), std::uint32_t(c.y));
}

// Every cell of the World's grid whose feature is not None.
std::vector<CellXY> featuredCells(const World& w) {
    std::vector<CellXY> out;
    const GameplayGrid& g = *w.grid();
    for (std::uint32_t y = 0; y < g.height(); ++y)
        for (std::uint32_t x = 0; x < g.width(); ++x)
            if (g.featureAt(x, y) != Feature::None) out.push_back({std::int32_t(x), std::int32_t(y)});
    return out;
}

// A cell's costs as a map cell of feature f on open terrain gets them from the same tables (the reference).
Cost mapCost(const DataTables& t, Feature f, Mobility m) {
    auto g = GameplayGrid::create(kChunkCells, kChunkCells);
    REQUIRE(g);
    g->setFeature(3, 3, f);
    g->rebuildCosts(t.terrain);
    return g->costAt(3, 3, m);
}

std::vector<SmokeCloud> fireClouds(const World& w) {
    std::vector<SmokeCloud> out;
    for (const SmokeCloud& c : WorldTestAccess::clouds(w))
        if (c.source == SmokeSource::Fire) out.push_back(c);
    return out;
}

// The centre of cell c in metres.
Vec2 cellCentre(CellXY c) {
    return GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y));
}

// |x - expected| <= tolerance (doctest::Approx is relative to 1 + |x|, too loose for small rates).
bool near(double x, double expected, double tolerance) {
    return std::fabs(x - expected) <= tolerance;
}

using Cells = std::vector<CellXY>;
const Cells kE1{{49, 50}, {50, 50}, {51, 50}}; // 3.3 E1: an mbt at (101, 101) heading east
constexpr Vec2 kP{101, 101}, kEast{1, 0}, kNorth{0, 1};

ScenarioSide zoneSide(PlayerId player, std::int64_t x0, std::int64_t y0, std::int64_t x1, std::int64_t y1) {
    return {.player = player, .faction = "test", .startZone = {{x0, y0}, {x1, y0}, {x1, y1}, {x0, y1}}};
}

} // namespace

TEST_CASE("hulks: T-HULK-1 the footprint (3.3 E1-E6) and the 5 x 5 block") {
    const auto inGrid = [](CellXY c) { return c.x >= 0 && c.y >= 0 && c.x < 128 && c.y < 128; };
    const Scalar mbtL = 7.6f, mbtW = 3.6f;
    CHECK(hulkFootprint({101, 101}, kEast, mbtL, mbtW, inGrid) == Cells{{49, 50}, {50, 50}, {51, 50}}); // E1
    CHECK(hulkFootprint({100, 100}, kEast, mbtL, mbtW, inGrid) ==
          Cells{{48, 49}, {49, 49}, {50, 49}, {51, 49}, {48, 50}, {49, 50}, {50, 50}, {51, 50}}); // E2
    CHECK(hulkFootprint({101, 101}, {0.70710677f, 0.70710677f}, mbtL, mbtW, inGrid) ==
          Cells{{49, 49}, {50, 49}, {49, 50}, {50, 50}, {51, 50}, {50, 51}, {51, 51}});                  // E3
    CHECK(hulkFootprint({101, 101}, kNorth, 6.0f, 2.5f, inGrid) == Cells{{50, 49}, {50, 50}, {50, 51}}); // E4
    const auto noWall = [&](CellXY c) { return inGrid(c) && !(c == CellXY{49, 50}); };
    CHECK(hulkFootprint({100.5f, 101.3f}, kEast, mbtL, mbtW, noWall) ==
          Cells{{48, 50}, {50, 50}, {51, 50}, {48, 51}, {49, 51}, {50, 51}, {51, 51}});                 // E5
    CHECK(hulkFootprint({101, 101}, kEast, 6.8f, 3.2f, inGrid) == Cells{{49, 50}, {50, 50}, {51, 50}}); // E6
    // Its own cell is in whatever the size (3.1), and a cell canTake refuses is never in.
    CHECK(hulkFootprint({100.2f, 100.3f}, kEast, 0.1f, 0.1f, inGrid) == Cells{{50, 50}}); // no centre inside
    // Inclusive (3.1 "<="): a 4 x 2 m hull on a cell centre reaches the next centres along it exactly (2.0 m,
    // binary-exact), and the rows beside it are 2.0 m across, past its 1.0 m half width.
    CHECK(hulkFootprint({101, 101}, kEast, 4.0f, 2.0f, inGrid) == Cells{{49, 50}, {50, 50}, {51, 50}});
    CHECK(hulkFootprint({101, 101}, kNorth, 4.0f, 4.0f, inGrid) ==
          Cells{{49, 49}, {50, 49}, {51, 49}, {49, 50}, {50, 50}, {51, 50}, {49, 51}, {50, 51}, {51, 51}});
    CHECK(hulkFootprint({101, 101}, kEast, mbtL, mbtW, [](CellXY) { return false; }).empty());
    // At the largest hull (8 x 4 m), 1,000 positions and headings (fixed seed): every cell whose centre is
    // clearly inside the rectangle (by 0.01 m, so no rounding in this unit's own arithmetic decides it) in a
    // 9 x 9 block is within Chebyshev 2 of cell(P) and in the footprint (the 5 x 5 block misses no cell), and
    // every footprint cell is within Chebyshev 2.
    Rng rng(1335);
    int clearlyInside = 0;
    for (int k = 0; k < 1000; ++k) {
        const Vec2 p{Scalar(20) + rng.unit() * Scalar(200), Scalar(20) + rng.unit() * Scalar(200)};
        Vec2 h{rng.unit() * 2 - 1, rng.unit() * 2 - 1};
        const Scalar len = std::sqrt(h.x * h.x + h.y * h.y);
        if (len < Scalar(0.1)) continue;
        h = {h.x / len, h.y / len};
        const Cells got = hulkFootprint(p, h, 8, 4, inGrid);
        const CellXY cp = cellOf(p);
        for (const CellXY c : got)
            CHECK(chebyshev(c, cp) <= 2);
        for (std::int32_t dy = -4; dy <= 4; ++dy)
            for (std::int32_t dx = -4; dx <= 4; ++dx) {
                const CellXY c{cp.x + dx, cp.y + dy};
                const Scalar ddx = Scalar(2 * c.x + 1) - p.x, ddy = Scalar(2 * c.y + 1) - p.y;
                const Scalar along = h.x * ddx + h.y * ddy, across = h.x * ddy - h.y * ddx;
                if (std::fabs(along) > Scalar(3.99) || std::fabs(across) > Scalar(1.99)) continue;
                ++clearlyInside;
                CHECK(chebyshev(c, cp) <= 2);
                CHECK(std::find(got.begin(), got.end(), c) != got.end());
            }
    }
    CHECK(clearlyInside > 5000); // about 8 cells a hull
}

TEST_CASE("hulks: T-HULK-2 a hulk is placed on the death tick") {
    struct Run {
        std::unique_ptr<Rig> r;
        std::uint32_t v = 0;
        Tick killTick = 0;
    };
    const auto run = [](bool enabled) {
        Run out;
        out.r = rig(tables([&](DataTables& t) {
            forceOutcome(t, VehicleOutcome::KnockedOut);
            t.combat->hulks.enabled = enabled;
        }));
        World& w = *out.r->w;
        out.v = spawn(w, 0, kP, unit("t_mbt"), kEast);
        spawn(w, 1, {101, 201}, unit("t_gun"), {0, -1}, false); // 100 m north: the side
        for (int guard = 0; guard < 3000; ++guard) {
            const Tick t = w.tick();
            w.step();
            if (!eventsOf(w, CombatEventType::Kill).empty()) {
                out.killTick = t;
                break;
            }
        }
        REQUIRE(out.killTick > 0);
        REQUIRE(eventsOf(w, CombatEventType::Kill)[0].target == out.v);
        return out;
    };
    Run on = run(true);
    World& w = *on.r->w;
    CHECK(featuredCells(w) == kE1); // nothing else changed
    const Cost open = w.grid()->costAt(10, 10, Mobility::Foot);
    for (const CellXY c : kE1) {
        CAPTURE(c.x);
        CHECK(featureAt(w, c) == Feature::Hulk);
        CHECK_FALSE(w.grid()->passable(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Tracked));
        CHECK_FALSE(w.grid()->passable(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Wheeled));
        CHECK(w.grid()->costAt(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Foot) ==
              mapCost(*on.r->data, Feature::Hulk, Mobility::Foot));
        CHECK(near(double(w.grid()->costAt(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Foot)) /
                       double(open),
                   2.0, 0.1)); // open x 2.0 (features.csv hulk), give or take the cost's rounding
        CHECK(w.hulkAt(c) == on.v);
    }
    CHECK(w.hulkAt({52, 50}) == kNoSoldier);
    CHECK(w.hulkAt({-1, 0}) == kNoSoldier);
    const auto placed = eventsOf(w, CombatEventType::HulkPlaced);
    REQUIRE(placed.size() == 1);
    CHECK(placed[0].target == on.v);
    CHECK(placed[0].hulkStage == HulkStage::Cold);
    CHECK(placed[0].cells == 3);
    CHECK(eventsOf(w, CombatEventType::HulkStage).empty());
    REQUIRE(w.hulks().size() == 1);
    CHECK(w.hulks()[0] ==
          Hulk{.vehicle = on.v, .stage = HulkStage::Cold, .stageTick = on.killTick, .cells = kE1});
    CHECK(w.hulksOn());

    // Off: the same kill on the same tick, no hulk, no cell; the state hash differs (the content hash at
    // least).
    Run off = run(false);
    CHECK(off.killTick == on.killTick);
    CHECK_FALSE(off.r->w->hulksOn());
    CHECK(off.r->w->hulks().empty());
    CHECK(featuredCells(*off.r->w).empty());
    CHECK(eventsOf(*off.r->w, CombatEventType::HulkPlaced).empty());
    CHECK(off.r->w->stateHash() != w.stateHash());

    // A snapshot saved the tick after and reloaded ends on the same hash (the simcli_snapshot_* pattern).
    w.step();
    std::optional<World> loaded = World::loadSnapshot(w.saveSnapshot(), on.r->config);
    REQUIRE(loaded);
    CHECK(loaded->hulks() == w.hulks());
    CHECK(loaded->stateHash() == w.stateHash());
    w.stepN(200);
    loaded->stepN(200);
    CHECK(loaded->stateHash() == w.stateHash());
}

TEST_CASE("hulks: T-HULK-3 a cold hulk's cover and sight") {
    auto r = rig(tables());
    World& w = *r->w;
    const CombatRules& rules = *r->data->combat;
    const auto v = spawn(w, 0, kP, unit("t_mbt"), kEast);
    const auto cover = [&](CellXY t, CellXY s) { return coverAgainst(w.grid(), rules, t, s, true).cover; };
    const auto opacity = [&](CellXY a, CellXY b) { return losOpacity(w.grid(), rules, a, b); };
    // Isolation: before the kill.
    CHECK(cover({50, 51}, {50, 0}) == CoverClass::None);
    CHECK(opacity({50, 10}, {50, 60}) == 0);
    mark(w, v, VehicleOutcome::KnockedOut);
    REQUIRE(w.hulks().size() == 1);
    REQUIRE(w.hulks()[0].cells == kE1);
    CHECK(cover({50, 51}, {50, 0}) == CoverClass::Heavy);  // the hull between them
    CHECK(cover({50, 51}, {50, 100}) == CoverClass::None); // the hull behind him
    CHECK(opacity({50, 10}, {50, 60}) >= 1);               // (50, 50): 40 and 10 cells from the ends
    CHECK(opacity({50, 10}, {50, 51}) == 0);               // 1 cell from T: peek
}

namespace {

// T-HULK-4: the hit rate of `shooterUnit` at T behind a hulk of `hulkUnit` (E1's cells). 100,000 shots, not
// the design's 20,000: at 20,000 the CoverHit share's standard error (0.012 for the rifle) is too near the
// design's +- 0.02 for a fixed seed to say much; at 100,000 it is 0.0055.
constexpr int kStopShots = 100000;
struct StopRates {
    int shots = 0, hits = 0, coverHits = 0;
    double hitRate() const { return double(hits + coverHits) / shots; }
    double coverShare() const { return double(coverHits) / (hits + coverHits); }
};

StopRates stopRates(const char* shooterUnit, const char* hulkUnit, bool stopNone) {
    auto r = rig(tables([&](DataTables& t) {
        if (stopNone) t.combat->hulks.stopArmour.reset();
        // T's suppression stays 0 (his posture stays stationary); a shot a tick (the rate changes no hit).
        t.combat->classes[static_cast<std::size_t>(UnitClass::Infantry)].suppressible = false;
        t.weapons[*t.weaponIndex("rifle_556")].roundsPerMinute = 1200;
        t.weapons[*t.weaponIndex("hmg_127")].roundsPerMinute = 1200;
    }));
    World& w = *r->w;
    const auto v = spawn(w, 0, kP, unit(hulkUnit), kEast);
    mark(w, v, VehicleOutcome::KnockedOut);
    REQUIRE(w.hulks().size() == 1);
    REQUIRE(w.hulks()[0].cells == kE1);
    const auto t = spawn(w, 0, {101, 103}, unit("t_dummy"), {0, -1});        // cell (50, 51)
    const auto s = spawn(w, 1, {101, 97}, unit(shooterUnit), kNorth, false); // cell (50, 48), 6 m south
    StopRates out;
    for (int guard = 0; guard < 400000 && out.shots < kStopShots; ++guard) {
        w.step();
        for (const CombatEvent& e : w.events()) {
            if (e.shooter != s || e.target != t) continue;
            out.shots += e.type == CombatEventType::Shot ? 1 : 0;
            out.hits += e.type == CombatEventType::Hit ? 1 : 0;
            out.coverHits += e.type == CombatEventType::CoverHit ? 1 : 0;
        }
    }
    REQUIRE(out.shots >= kStopShots);
    return out;
}

} // namespace

TEST_CASE("hulks: T-HULK-4 the hull's armour stops a struck round (4.2)") {
    const StopRates rifle = stopRates("t_rifle", "t_mbt", false);
    CAPTURE(rifle.hitRate());
    CAPTURE(rifle.coverShare());
    CHECK(near(rifle.hitRate(), 0.0829, 0.01));
    CHECK(near(rifle.coverShare(), 0.5, 0.02));
    // hmg_127 (pen 3): above the heavy row's block_pen 2, at or under the mbt's side armour 8.
    const StopRates hmg = stopRates("t_hmg", "t_mbt", false);
    CAPTURE(hmg.hitRate());
    CAPTURE(hmg.coverShare());
    CHECK(near(hmg.hitRate(), 0.0526, 0.01));
    CHECK(near(hmg.coverShare(), 0.5, 0.02));
    // Isolation: stop_armour none, or an ltv hulk (side 1) in the same cells: the heavy row's 2 alone.
    const StopRates none = stopRates("t_hmg", "t_mbt", true);
    CHECK(none.hits > 0);
    CHECK(none.coverHits == 0);
    const StopRates ltv = stopRates("t_hmg", "t_ltv", false);
    CHECK(ltv.hits > 0);
    CHECK(ltv.coverHits == 0);
}

TEST_CASE("hulks: 4.2 the stop value is the larger of the heavy row's block_pen and the hull's armour") {
    for (const bool none : {false, true}) {
        CAPTURE(none);
        auto r = rig(tables([&](DataTables& t) {
            if (none) t.combat->hulks.stopArmour.reset();
        }));
        World& w = *r->w;
        const DataTables& d = *r->data;
        const std::int32_t heavy = d.combat->cover[static_cast<std::size_t>(CoverClass::Heavy)].blockPen;
        const std::int32_t mbt = d.units[unit("t_mbt")].armour[ArmourSide];
        const std::int32_t ltv = d.units[unit("t_ltv")].armour[ArmourSide];
        REQUIRE(mbt > heavy);
        REQUIRE(ltv < heavy);
        const auto a = spawn(w, 0, kP, unit("t_mbt"), kEast);
        const auto b = spawn(w, 0, {161, 161}, unit("t_ltv"), kEast);
        WorldTestAccess::markVehicle(w, a, VehicleOutcome::KnockedOut);
        mark(w, b, VehicleOutcome::KnockedOut);
        REQUIRE(w.hulks().size() == 2);
        CHECK(WorldTestAccess::hulkStopPen(w, 0) == (none ? heavy : mbt));
        CHECK(WorldTestAccess::hulkStopPen(w, 1) == heavy); // the floor
    }
}

TEST_CASE("hulks: 8.1 without the destruction rules a hulk cell is written from the data's terrain rules") {
    auto r = rig(tables([](DataTables& t) {
        t.combat->destruction = {};
        t.combat->destructionV2 = {};
        t.combat->breach = {}; // so the hulks block alone makes the World own its grid (7)
        t.combat->hulks.burnS = 1;
    }));
    World& w = *r->w;
    REQUIRE_FALSE(WorldTestAccess::cellsOn(w));
    const auto v = spawn(w, 0, kP, unit("t_mbt"), kEast);
    const auto isWritten = [&](const World& x, Feature f) {
        for (const CellXY c : kE1) {
            CHECK(featureAt(x, c) == f);
            for (const Mobility m : {Mobility::Foot, Mobility::Wheeled, Mobility::Tracked})
                CHECK(x.grid()->costAt(std::uint32_t(c.x), std::uint32_t(c.y), m) == mapCost(*r->data, f, m));
        }
    };
    const Tick kill = mark(w, v, VehicleOutcome::BrewedUp);
    isWritten(w, Feature::BurningHulk);
    std::optional<World> loaded = World::loadSnapshot(w.saveSnapshot(), r->config);
    REQUIRE(loaded);
    isWritten(*loaded, Feature::BurningHulk);
    while (w.tick() <= kill + w.hulkBurnTicks())
        w.step();
    isWritten(w, Feature::Hulk);
    CHECK(featuredCells(*r->w) == kE1);
    // Two kills in one tick on the same cells: the lower index takes them, here too (13).
    const auto a = spawn(w, 0, {161, 161}, unit("t_mbt"), kEast);
    const auto b = spawn(w, 0, {161, 161}, unit("t_mbt"), kEast);
    WorldTestAccess::markVehicle(w, a, VehicleOutcome::KnockedOut);
    mark(w, b, VehicleOutcome::KnockedOut);
    REQUIRE(w.hulks().size() == 3);
    CHECK(w.hulks()[1].vehicle == a);
    CHECK(w.hulks()[1].cells == Cells{{79, 80}, {80, 80}, {81, 80}});
    CHECK(w.hulks()[2].vehicle == b);
    CHECK(w.hulks()[2].cells.empty());
    // The grid the World was given is not the one it writes (7).
    CHECK(r->grid->featureAt(50, 50) == Feature::None);
}

TEST_CASE("hulks: T-HULK-5 a burning hulk: row, fire cloud, cooling") {
    auto r = rig(tables());
    World& w = *r->w;
    const CombatRules& rules = *r->data->combat;
    const auto v = spawn(w, 0, kP, unit("t_mbt"), kEast);
    REQUIRE(fireClouds(w).empty());
    const Tick kill = mark(w, v, VehicleOutcome::BrewedUp);
    REQUIRE(eventsOf(w, CombatEventType::Kill).size() == 1);
    CHECK(featuredCells(w) == kE1);
    const Cost open = w.grid()->costAt(10, 10, Mobility::Foot);
    for (const CellXY c : kE1) {
        CHECK(featureAt(w, c) == Feature::BurningHulk);
        CHECK(w.grid()->costAt(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Foot) ==
              mapCost(*r->data, Feature::BurningHulk, Mobility::Foot));
        CHECK(near(double(w.grid()->costAt(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Foot)) /
                       double(open),
                   6.0, 0.1)); // open x 6.0 (burning.row.mult_foot), give or take the cost's rounding
        CHECK_FALSE(w.grid()->passable(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Tracked));
        CHECK_FALSE(w.grid()->passable(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Wheeled));
    }
    CHECK(coverAgainst(w.grid(), rules, {50, 51}, {50, 0}, true).cover == CoverClass::None);
    CHECK(coverAgainst(w.grid(), rules, {50, 51}, {50, 0}, true).concealment == Scalar(0.3));
    // Opaque at ground level (opacity 1.0), low from upstairs (4.3: as a cold hulk).
    CHECK(losOpacity(w.grid(), rules, {50, 10}, {50, 60}) >= 1);
    CHECK(losOpacity(w.grid(), rules, {50, 10}, {50, 60}, {}, true) == 0);
    const auto placed = eventsOf(w, CombatEventType::HulkPlaced);
    REQUIRE(placed.size() == 1);
    CHECK(placed[0].target == v);
    CHECK(placed[0].hulkStage == HulkStage::Burning);
    CHECK(placed[0].cells == 3);
    CHECK(w.hulkBurnTicks() == 3600);
    const auto clouds = fireClouds(w);
    REQUIRE(clouds.size() == 1);
    CHECK(clouds[0].centre == CellXY{50, 50});
    CHECK(clouds[0].rc == 4);
    CHECK(clouds[0].startTick == kill + 1);
    CHECK(clouds[0].lifeTicks == 3600);
    CHECK(clouds[0].buildTicks == 400);
    CHECK(clouds[0].fadeTicks == 600);
    // A snapshot in the burn carries the stage and the cloud.
    w.stepN(100);
    {
        std::optional<World> loaded = World::loadSnapshot(w.saveSnapshot(), r->config);
        REQUIRE(loaded);
        CHECK(loaded->stateHash() == w.stateHash());
        loaded->stepN(3600);
        World copy = *World::loadSnapshot(w.saveSnapshot(), r->config);
        copy.stepN(3600);
        CHECK(copy.stateHash() == loaded->stateHash());
    }
    while (w.tick() < kill + 3599)
        w.step();
    w.step(); // tick kill + 3,599
    for (const CellXY c : kE1)
        CHECK(featureAt(w, c) == Feature::BurningHulk);
    CHECK(eventsOf(w, CombatEventType::HulkStage).empty());
    w.step(); // tick kill + 3,600
    for (const CellXY c : kE1) {
        CHECK(featureAt(w, c) == Feature::Hulk);
        CHECK(w.grid()->costAt(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Foot) ==
              mapCost(*r->data, Feature::Hulk, Mobility::Foot));
    }
    const auto cooled = eventsOf(w, CombatEventType::HulkStage);
    REQUIRE(cooled.size() == 1);
    CHECK(cooled[0].target == v);
    CHECK(cooled[0].hulkStage == HulkStage::Cold);
    CHECK(w.hulks()[0].stage == HulkStage::Cold);
    CHECK(w.hulks()[0].stageTick == kill + 3600);
    CHECK(fireClouds(w).size() == 1); // present after step 1b of kill + 3,600
    CHECK(coverAgainst(w.grid(), rules, {50, 51}, {50, 0}, true).cover == CoverClass::Heavy);
    w.step(); // tick kill + 3,601
    CHECK(fireClouds(w).empty());
    CHECK(eventsOf(w, CombatEventType::HulkStage).empty());
}

TEST_CASE("hulks: T-HULK-6 heat cells rank 0 for taking cover") {
    const auto walls = [](GameplayGrid& g) {
        g.setFeature(50, 52, Feature::Wall);
        g.setFeature(50, 54, Feature::Wall);
        // The heat zone's west edge (x 47) and the column outside it (x 46), each with a wall two cells
        // north.
        g.setFeature(47, 53, Feature::Wall);
        g.setFeature(46, 53, Feature::Wall);
    };
    const CellXY q{50, 100};
    for (const bool heat : {true, false}) {
        CAPTURE(heat);
        auto r = rig(tables([&](DataTables& t) {
                         if (!heat) t.combat->hulks.heatCells = 0;
                     }),
                     walls);
        World& w = *r->w;
        const auto v = spawn(w, 0, kP, unit("t_mbt"), kEast);
        CHECK(WorldTestAccess::coverRank(w, {50, 51}, q) == 2); // before: the wall (50, 52) in reach
        const Tick kill = mark(w, v, VehicleOutcome::BrewedUp);
        REQUIRE(featureAt(w, {50, 50}) == Feature::BurningHulk);
        CHECK(WorldTestAccess::coverRank(w, {50, 51}, q) == (heat ? 0u : 2u));
        CHECK(WorldTestAccess::coverRank(w, {50, 53}, q) == 2); // the wall (50, 54); not a heat cell
        if (heat) {
            // The heat cells are x 47-53, y 48-52 (Chebyshev 2 of the hull's cells, inclusive): the
            // wall-backed cell on the edge ranks 0, the wall-backed one just outside ranks 2.
            const auto hide = [&](CellXY c) { return WorldTestAccess::coverRank(w, c, {c.x, 100}); };
            CHECK(hide({47, 51}) == 0);
            CHECK(hide({46, 51}) == 2);
        } else {
            CHECK(WorldTestAccess::coverRank(w, {47, 51}, {47, 100}) == 2);
        }
        while (w.tick() <= kill + 3600)
            w.step();
        REQUIRE(featureAt(w, {50, 50}) == Feature::Hulk);
        CHECK(WorldTestAccess::coverRank(w, {50, 51}, q) == 2); // cold: no heat
    }
}

TEST_CASE("hulks: T-HULK-7 a brew-up evicts a halted squad from the heat") {
    for (const VehicleOutcome fate : {VehicleOutcome::BrewedUp, VehicleOutcome::KnockedOut}) {
        CAPTURE(static_cast<int>(fate));
        auto r = rig(tables());
        World& w = *r->w;
        // An enemy vehicle: the death of one of their own would give the men casualty suppression, and the
        // under-fire re-take (formations.md 13.4) would move them whether the hulk step evicts or not.
        const auto v = spawn(w, 1, kP, unit("t_mbt"), kEast);
        const auto first = spawn(w, 0, {101, 105}, unit("t_section"));
        const std::uint32_t squad = squadOf(w, first);
        REQUIRE(w.squads()[squad].members.size() == 3);
        const Cells start{{49, 52}, {50, 52}, {51, 52}};
        for (std::uint32_t k = 0; k < 3; ++k) {
            WorldTestAccess::place(w, first + k, cellCentre(start[k]));
            WorldTestAccess::setCover(w, first + k, start[k]);
        }
        w.step();
        REQUIRE_FALSE(w.squads()[squad].moving);
        for (std::uint32_t k = 0; k < 3; ++k)
            REQUIRE(w.soldierCoverCell(first + k) == start[k]);
        // Q at cell (50, 0) by rule 1: a member's threat there, his suppression above 0. Suppressed on the
        // tick before the kill tick, so the kill tick's step does not count him shot at (formations.md 13.4's
        // re-take, `lastSuppressedTick_[m] == tick_`, would move the squad too and hide the eviction).
        WorldTestAccess::setSuppression(w, first, Scalar(0.5), SuppressionState::Suppressed, w.tick() - 1,
                                        cellCentre({50, 0}));
        mark(w, v, fate);
        std::set<std::pair<std::int32_t, std::int32_t>> got;
        for (std::uint32_t k = 0; k < 3; ++k) {
            const auto c = w.soldierCoverCell(first + k);
            REQUIRE(c);
            got.insert({c->x, c->y});
        }
        if (fate == VehicleOutcome::BrewedUp)
            CHECK(got == std::set<std::pair<std::int32_t, std::int32_t>>{{49, 53}, {50, 53}, {51, 53}});
        else
            CHECK(got == std::set<std::pair<std::int32_t, std::int32_t>>{{49, 52}, {50, 52}, {51, 52}});
    }
}

TEST_CASE("hulks: 5.4 item 2: which squads the hulk step evicts") {
    // The hulk step alone (WorldTestAccess::hulkStep). takeCover() records the squad's cover threat, so
    // `hasCoverThreat`, cleared before the step, says whether it ran for the squad.
    using Setup = std::function<void(World&, std::uint32_t squad, std::uint32_t first)>;
    const auto evicts = [](const char* unitId, CellXY at, const Setup& setup,
                           VehicleOutcome fate = VehicleOutcome::BrewedUp) {
        auto r = rig(tables());
        World& w = *r->w;
        const auto v = spawn(w, 1, kP, unit("t_mbt"), kEast);
        const auto first = spawn(w, 0, cellCentre(at), unit(unitId));
        const std::uint32_t squad = squadOf(w, first);
        if (setup) setup(w, squad, first);
        WorldTestAccess::squad(w, squad).hasCoverThreat = false;
        WorldTestAccess::hulkStep(w, v, fate);
        REQUIRE(w.hulks().back().cells == kE1);
        return WorldTestAccess::squad(w, squad).hasCoverThreat;
    };
    const CellXY hot{50, 52}, cool{50, 53}; // the heat cells are y 48-52
    CHECK(evicts("t_section", hot, {}));
    CHECK_FALSE(evicts("t_section", cool, {}));
    CHECK_FALSE(evicts("t_section", hot, {}, VehicleOutcome::KnockedOut)); // a cold hulk has no heat
    CHECK_FALSE(evicts("t_section", hot, [](World& w, std::uint32_t s, std::uint32_t) {
        WorldTestAccess::setMoving(w, s, true);
    }));
    CHECK_FALSE(evicts("t_section", hot, [](World& w, std::uint32_t s, std::uint32_t) {
        WorldTestAccess::setBroken(w, s, true);
    }));
    CHECK_FALSE(evicts("t_section", hot, [](World& w, std::uint32_t s, std::uint32_t) {
        WorldTestAccess::setGarrisonState(w, s, GarrisonState::Entering);
    }));
    CHECK_FALSE(evicts("t_section", hot, [](World& w, std::uint32_t s, std::uint32_t) {
        WorldTestAccess::setMountState(w, s, MountState::Dismounting);
    }));
    CHECK_FALSE(evicts("t_ltv", hot, {})); // a vehicle's class uses no cover
    // One man in the heat is enough, if he lives.
    for (const bool dead : {false, true}) {
        CAPTURE(dead);
        CHECK(evicts("t_section", cool, [&](World& w, std::uint32_t, std::uint32_t first) {
                  WorldTestAccess::place(w, first, cellCentre({50, 52}));
                  if (dead) WorldTestAccess::kill(w, first);
              }) == !dead);
    }
    // Only a hulk that began burning in this step evicts: not one already burning.
    CHECK_FALSE(evicts("t_section", {80, 80}, [](World& w, std::uint32_t, std::uint32_t first) {
        const auto old = spawn(w, 1, cellCentre({80, 78}), unit("t_mbt"), kEast);
        WorldTestAccess::hulkStep(w, old, VehicleOutcome::BrewedUp);
        REQUIRE(w.hulkAt({80, 78}) == old);
        for (std::uint32_t k = 0; k < 3; ++k)
            WorldTestAccess::place(w, first + k, cellCentre({80, 80}));
    }));
}

TEST_CASE("hulks: 5.4 a moving squad in the heat is not evicted") {
    auto r = rig(tables());
    World& w = *r->w;
    const auto v = spawn(w, 0, kP, unit("t_mbt"), kEast);
    const auto m = spawn(w, 0, {81, 105}, unit("t_dummy"), kEast); // row y 52: inside the heat (x 47-53)
    const std::uint32_t squad = squadOf(w, m);
    w.submit(
        {.tick = w.tick(), .player = 0, .type = CommandType::Move, .squad = squad, .target = {161, 105}});
    for (int guard = 0; guard < 2000 && cellOf(w.soldierPosition(m)).x < 49; ++guard)
        w.step();
    REQUIRE(cellOf(w.soldierPosition(m)) == CellXY{49, 52});
    REQUIRE(w.squads()[squad].moving);
    REQUIRE_FALSE(w.soldierCoverCell(m));
    mark(w, v, VehicleOutcome::BrewedUp);
    REQUIRE(w.hulks().size() == 1);
    CHECK(w.squads()[squad].moving);
    CHECK_FALSE(w.soldierCoverCell(m));
}

TEST_CASE("hulks: 8.1 the path finder's costs follow the hulk cells (a save and its load step on alike)") {
    // Marsh everywhere (foot 3.0) but E1's cells, road (foot 1.0): the cheapest foot cell of the map is under
    // the hulk. Burning (road x 6.0) the cheapest is marsh; cold (road x 2.0) it is the hulk; the path
    // finder's heuristic reads that minimum, so a World that did not rescan would plan differently from its
    // own save.
    const auto dress = [](GameplayGrid& g) {
        for (std::uint32_t y = 0; y < g.height(); ++y)
            for (std::uint32_t x = 0; x < g.width(); ++x)
                g.setTerrain(x, y, TerrainClass::Marsh);
        for (const CellXY c : kE1)
            g.setTerrain(std::uint32_t(c.x), std::uint32_t(c.y), TerrainClass::Road);
    };
    auto r = rig(tables([](DataTables& t) { t.combat->hulks.burnS = 1; }), dress);
    World& w = *r->w;
    const auto v = spawn(w, 0, kP, unit("t_mbt"), kEast);
    const auto m = spawn(w, 0, {11, 11}, unit("t_dummy"));
    const std::uint32_t squad = squadOf(w, m);
    const auto saveLoadAlike = [&](Vec2 to) {
        w.submit({.tick = w.tick(), .player = 0, .type = CommandType::Move, .squad = squad, .target = to});
        w.step();
        std::optional<World> loaded = World::loadSnapshot(w.saveSnapshot(), r->config);
        REQUIRE(loaded);
        for (int k = 0; k < 200; ++k) {
            w.step();
            loaded->step();
        }
        return loaded->stateHash() == w.stateHash();
    };
    // The World's finder searches like one built on the grid as it is now (the same nodes expanded).
    const auto likeFresh = [](const World& x) {
        const PathRequest req{.start = {5, 5}, .goal = {120, 60}, .mobility = Mobility::Foot};
        Pathfinder own = WorldTestAccess::pathFinder(x), fresh(*x.grid());
        return own.find(req).expansions == fresh.find(req).expansions;
    };
    const Tick kill = mark(w, v, VehicleOutcome::BrewedUp);
    REQUIRE(featureAt(w, {50, 50}) == Feature::BurningHulk);
    CHECK(likeFresh(w));
    {
        std::optional<World> loaded = World::loadSnapshot(w.saveSnapshot(), r->config);
        REQUIRE(loaded);
        CHECK(likeFresh(*loaded));
    }
    CHECK(saveLoadAlike({241, 241}));
    while (w.tick() <= kill + w.hulkBurnTicks())
        w.step();
    REQUIRE(featureAt(w, {50, 50}) == Feature::Hulk);
    CHECK(likeFresh(w));
    CHECK(saveLoadAlike({11, 11}));
}

TEST_CASE("hulks: T-HULK-8 an immobilised vehicle's hulk") {
    for (const bool immobilised : {true, false}) {
        CAPTURE(immobilised);
        auto r = rig(tables([&](DataTables& t) { t.combat->hulks.immobilised = immobilised; }), {}, {}, 512);
        World& w = *r->w;
        const auto v = spawn(w, 0, kP, unit("t_mbt"), kEast);
        mark(w, v, VehicleOutcome::Mobility);
        CHECK(w.soldierHp(v) > 0);
        if (!immobilised) {
            CHECK(w.hulks().empty());
            CHECK(featuredCells(w).empty());
            CHECK(eventsOf(w, CombatEventType::HulkPlaced).empty());
            continue;
        }
        REQUIRE(w.hulks().size() == 1);
        CHECK(w.hulks()[0].vehicle == v);
        CHECK(w.hulks()[0].stage == HulkStage::Cold);
        CHECK(featuredCells(w) == kE1);
        for (const CellXY c : kE1)
            CHECK(featureAt(w, c) == Feature::Hulk);
        REQUIRE(eventsOf(w, CombatEventType::HulkPlaced).size() == 1);
        // Spotting (4.5): an observer due north at 0.85 x R0 (R0: eye x signature, open ground).
        const auto o = spawn(w, 1, {101, 900}, unit("t_dummy"), {0, -1});
        const Scalar r0 = WorldTestAccess::openSpotRange(w, o, v);
        REQUIRE(r0 * Scalar(0.85) < Scalar(900));
        WorldTestAccess::place(w, o, {101, Scalar(101) + r0 * Scalar(0.85)});
        CHECK(WorldTestAccess::spotsNow(w, o, v)); // its own hulk does not conceal it
        WorldTestAccess::place(w, o, {101, Scalar(101) + r0 * Scalar(1.01)});
        CHECK_FALSE(WorldTestAccess::spotsNow(w, o, v)); // R0 is the edge
        WorldTestAccess::place(w, o, {101, Scalar(101) + r0 * Scalar(0.85)});
        // A second vehicle's hulk at (49-51, 52): its concealment 0.3 counts (0.85 > 0.7).
        const auto v2 = spawn(w, 0, {101, 105}, unit("t_mbt"), kEast);
        mark(w, v2, VehicleOutcome::KnockedOut);
        REQUIRE(w.hulks().size() == 2);
        REQUIRE(w.hulks()[1].cells == Cells{{49, 52}, {50, 52}, {51, 52}});
        CHECK_FALSE(WorldTestAccess::spotsNow(w, o, v));
        WorldTestAccess::place(w, o, {101, Scalar(101) + r0 * Scalar(0.65)});
        CHECK(WorldTestAccess::spotsNow(w, o, v));
        // Brewed up later: the same hulk turns burning on its kill tick (2 item 2), with a fire cloud.
        mark(w, v, VehicleOutcome::BrewedUp);
        CHECK(w.soldierHp(v) <= 0);
        REQUIRE(w.hulks().size() == 2);
        CHECK(w.hulks()[0].stage == HulkStage::Burning);
        for (const CellXY c : kE1)
            CHECK(featureAt(w, c) == Feature::BurningHulk);
        CHECK(eventsOf(w, CombatEventType::HulkPlaced).empty());
        const auto lit = eventsOf(w, CombatEventType::HulkStage);
        REQUIRE(lit.size() == 1);
        CHECK(lit[0].target == v);
        CHECK(lit[0].hulkStage == HulkStage::Burning);
        CHECK(fireClouds(w).size() == 1);
    }
}

TEST_CASE("hulks: 2 and 13 an immobilised vehicle that later dies, or dies and is immobilised in one tick") {
    auto r = rig(tables());
    World& w = *r->w;
    // knocked_out after mobility: the hulk is kept, nothing changes, no event.
    const auto a = spawn(w, 0, kP, unit("t_mbt"), kEast);
    mark(w, a, VehicleOutcome::Mobility);
    REQUIRE(w.hulks().size() == 1);
    const Hulk before = w.hulks()[0];
    mark(w, a, VehicleOutcome::KnockedOut);
    CHECK(w.soldierHp(a) <= 0);
    CHECK(w.hulks().size() == 1);
    CHECK(w.hulks()[0] == before);
    CHECK(eventsOf(w, CombatEventType::HulkPlaced).empty());
    CHECK(eventsOf(w, CombatEventType::HulkStage).empty());
    // Mobility and brewed_up in one tick: it dies, one hulk, burning.
    const auto b = spawn(w, 0, {161, 161}, unit("t_mbt"), kEast);
    WorldTestAccess::markVehicle(w, b, VehicleOutcome::Mobility);
    mark(w, b, VehicleOutcome::BrewedUp);
    REQUIRE(w.hulks().size() == 2);
    CHECK(w.hulks()[1].vehicle == b);
    CHECK(w.hulks()[1].stage == HulkStage::Burning);
    REQUIRE(eventsOf(w, CombatEventType::HulkPlaced).size() == 1);
    CHECK(eventsOf(w, CombatEventType::HulkStage).empty());
    // A vehicle killed on another hulk's cells with nothing free round it keeps a record with no cells (13);
    // a brew-up still makes its cloud. Two kills in one tick: the lower index takes the shared cells.
    const auto c = spawn(w, 0, {100, 100}, unit("t_mbt"), kEast); // E2 over a's cells
    const auto d = spawn(w, 0, {100, 100}, unit("t_mbt"), kEast);
    WorldTestAccess::markVehicle(w, c, VehicleOutcome::KnockedOut);
    mark(w, d, VehicleOutcome::BrewedUp);
    REQUIRE(w.hulks().size() == 4);
    CHECK(w.hulks()[2].vehicle == c);
    CHECK(w.hulks()[2].cells == Cells{{48, 49}, {49, 49}, {50, 49}, {51, 49}, {48, 50}});
    CHECK(w.hulks()[3].vehicle == d);
    CHECK(w.hulks()[3].cells.empty());
    CHECK(w.hulks()[3].stage == HulkStage::Burning);
    CHECK(fireClouds(w).size() == 2);
    CHECK(eventsOf(w, CombatEventType::HulkPlaced).size() == 2);
}

TEST_CASE("hulks: 3.2, 8.3 and 13: the cells that take a hulk, and a hulk cell under the cell rules") {
    // E2's block (x 48-51, y 49-50) with a wall at (48, 49), water at (49, 49), a building's cell with no
    // feature at (50, 49) (a breach gap's None cell inside a facade) and a fence at (51, 49), crushed (gone)
    // before the kill: the first three are skipped, the gone fence cell takes the hulk (its line state stays
    // under it).
    MapBuilding b{
        .id = "b", .kind = "house", .heightM = 7, .polygon = {{100, 98}, {102, 98}, {102, 100}, {100, 100}}};
    REQUIRE(polygonCells(b.polygon, 128) == Cells{{50, 49}});
    const auto dress = [](GameplayGrid& g) {
        g.setFeature(48, 49, Feature::Wall);
        g.setTerrain(49, 49, TerrainClass::Water);
        g.setFeature(51, 49, Feature::Fence);
    };
    auto r = rig(tables(), dress, {}, 128, {b});
    World& w = *r->w;
    REQUIRE(WorldTestAccess::cellsOn(w));
    WorldTestAccess::setCellState(w, {51, 49}, DestructionClass::Fence, 1);
    WorldTestAccess::settleCell(w, {51, 49});
    REQUIRE(featureAt(w, {51, 49}) == Feature::None);
    REQUIRE(featureAt(w, {50, 49}) == Feature::None);
    const auto v = spawn(w, 0, {100, 100}, unit("t_mbt"), kEast);
    mark(w, v, VehicleOutcome::KnockedOut);
    REQUIRE(w.hulks().size() == 1);
    CHECK(w.hulks()[0].cells == Cells{{51, 49}, {48, 50}, {49, 50}, {50, 50}, {51, 50}});
    CHECK(featureAt(w, {48, 49}) == Feature::Wall);
    CHECK(featureAt(w, {49, 49}) == Feature::None);
    CHECK(featureAt(w, {50, 49}) == Feature::None);
    CHECK(featureAt(w, {51, 49}) == Feature::Hulk);
    const auto entry = [&](CellXY c, DestructionClass cls) {
        const std::uint32_t at = std::uint32_t(c.y) * 128 + std::uint32_t(c.x);
        for (const CellDamage& e : WorldTestAccess::cellTable(w))
            if (e.cell == at && e.cls == cls) return std::optional<std::int32_t>(e.state);
        return std::optional<std::int32_t>();
    };
    CHECK(entry({51, 49}, DestructionClass::Fence) == 1); // the gone fence, under the hulk
    // 8.3: settling a hulk cell keeps the hulk (the line state is read only on a cell no hulk owns).
    WorldTestAccess::settleCell(w, {51, 49});
    CHECK(featureAt(w, {51, 49}) == Feature::Hulk);
    // 13: a hulk cell takes no destruction points.
    WorldTestAccess::addCellPoints(w, {50, 50}, DestructionClass::Ground, 100000);
    WorldTestAccess::addCellPoints(w, {51, 49}, DestructionClass::Fence, 100000);
    w.step();
    CHECK_FALSE(entry({50, 50}, DestructionClass::Ground));
    CHECK(entry({51, 49}, DestructionClass::Fence) == 1);
    CHECK(featureAt(w, {50, 50}) == Feature::Hulk);
    CHECK(eventsOf(w, CombatEventType::CellDamaged).empty());
    // Off the hulk the same points do make a crater entry (the check above is not vacuous).
    WorldTestAccess::addCellPoints(w, {60, 60}, DestructionClass::Ground, 100000);
    w.step();
    CHECK(entry({60, 60}, DestructionClass::Ground));
}

TEST_CASE("hulks: 13 a struck round on a hulk cell gives a gone prop under it no points") {
    // Burnt bales leave their cell with no feature (`{"id": "burnt", "gone": true}`), so a hulk may lie on
    // it.
    const std::vector<MapProp> props{
        {.id = "b", .type = Feature::Bales, .asset = "x", .state = "burnt", .cells = {{50, 50}}}};
    auto data = tables();
    auto grid = GameplayGrid::create(128, 128);
    REQUIRE(grid);
    grid->setFeature(50, 50, Feature::Bales);
    grid->rebuildCosts(data->terrain);
    World w({.seed = 7, .data = data.get(), .grid = &*grid, .props = &props});
    REQUIRE(w.propCount() == 1);
    REQUIRE(featureAt(w, {50, 50}) == Feature::None);
    const auto gun = data->weaponIndex("cannon_120");
    REQUIRE(gun);
    WorldTestAccess::addStruckPoints(w, *gun, {50, 50});
    const std::int32_t before = w.propPoints(0);
    REQUIRE(before > 0); // without a hulk the round counts (the check below is not vacuous)
    const auto v = spawn(w, 0, kP, unit("t_mbt"), kEast);
    mark(w, v, VehicleOutcome::KnockedOut);
    REQUIRE(w.hulkAt({50, 50}) == v);
    WorldTestAccess::addStruckPoints(w, *gun, {50, 50});
    CHECK(w.propPoints(0) == before);
}

TEST_CASE("hulks: T-HULK-9 a squad takes cover behind a hulk") {
    for (const bool enabled : {true, false}) {
        CAPTURE(enabled);
        auto r = rig(tables([&](DataTables& t) { t.combat->hulks.enabled = enabled; }), {},
                     {zoneSide(1, 0, 120, 256, 256)}); // every cell with y >= 60
        World& w = *r->w;
        const auto v = spawn(w, 0, kP, unit("t_mbt"), kEast);
        mark(w, v, VehicleOutcome::KnockedOut);
        REQUIRE(w.hulks().size() == (enabled ? 1u : 0u));
        const auto m = spawn(w, 0, cellCentre({47, 47}), unit("t_dummy"));
        const std::uint32_t squad = squadOf(w, m);
        w.stepN(5);
        WorldTestAccess::place(w, m, cellCentre({47, 47}));
        w.submit({.tick = w.tick(), .player = 0, .type = CommandType::Stop, .squad = squad});
        std::set<std::pair<std::int32_t, std::int32_t>> visited;
        for (int k = 0; k < 400; ++k) {
            w.step();
            const CellXY c = cellOf(w.soldierPosition(m));
            visited.insert({c.x, c.y});
            if (const auto cc = w.soldierCoverCell(m)) CHECK(w.hulkAt(*cc) == kNoSoldier);
        }
        if (enabled) {
            REQUIRE(w.soldierCoverCell(m));
            CHECK(*w.soldierCoverCell(m) == CellXY{49, 47});
            CHECK(cellOf(w.soldierPosition(m)) == CellXY{49, 47});
            CHECK(visited == std::set<std::pair<std::int32_t, std::int32_t>>{{47, 47}, {48, 47}, {49, 47}});
        } else {
            CHECK(cellOf(w.soldierPosition(m)) == CellXY{47, 47}); // rank 0 everywhere in reach: he stays
        }
    }
}

TEST_CASE("hulks: T-HULK-10 vehicles route round a hulk and drive out of one") {
    auto r = rig(tables());
    World& w = *r->w;
    const auto a = spawn(w, 0, {100, 100}, unit("t_mbt"), kEast);  // E2: x 48-51, y 49-50
    const auto b = spawn(w, 0, {103, 101}, unit("t_mbt"), kNorth); // cell (51, 50), inside the footprint
    const auto m = spawn(w, 0, {101, 81}, unit("t_mbt"), kNorth);  // cell (50, 40)
    mark(w, a, VehicleOutcome::KnockedOut);
    REQUIRE(w.hulks().size() == 1);
    REQUIRE(w.hulks()[0].cells.size() == 8);
    REQUIRE(w.hulkAt(cellOf(w.soldierPosition(b))) == a);
    // A Move whose straight path crosses the hulk routes round it.
    w.submit({.tick = w.tick(),
              .player = 0,
              .type = CommandType::Move,
              .squad = squadOf(w, m),
              .target = {101, 121}});
    // The vehicle standing in a footprint cell drives out on its next Move.
    w.submit({.tick = w.tick(),
              .player = 0,
              .type = CommandType::Move,
              .squad = squadOf(w, b),
              .target = {103, 141}});
    bool mEntered = false;
    for (int k = 0; k < 2400; ++k) {
        w.step();
        mEntered = mEntered || w.hulkAt(cellOf(w.soldierPosition(m))) != kNoSoldier;
    }
    CHECK_FALSE(mEntered);
    CHECK(length(w.soldierPosition(m) - Vec2{101, 121}) < 4);
    CHECK(length(w.soldierPosition(b) - Vec2{103, 141}) < 4);
}

TEST_CASE("hulks: 6 a tracked vehicle whose route a new hulk crosses plans again") {
    auto r = rig(tables());
    World& w = *r->w;
    const auto a = spawn(w, 0, {100, 100}, unit("t_mbt"), kEast); // E2 once killed
    const auto m = spawn(w, 0, {101, 41}, unit("t_mbt"), kNorth); // cell (50, 20)
    w.submit({.tick = w.tick(),
              .player = 0,
              .type = CommandType::Move,
              .squad = squadOf(w, m),
              .target = {101, 161}});
    w.stepN(100);
    REQUIRE(w.squads()[squadOf(w, m)].moving);
    REQUIRE(w.soldierPosition(m).y < 90); // still short of the hulk's cells (y 98-102 m)
    mark(w, a, VehicleOutcome::KnockedOut);
    REQUIRE(w.hulks().size() == 1);
    bool entered = false, failed = false;
    for (int k = 0; k < 3000; ++k) {
        w.step();
        entered = entered || w.hulkAt(cellOf(w.soldierPosition(m))) != kNoSoldier;
        failed = failed || !eventsOf(w, CombatEventType::MoveFailed).empty();
    }
    CHECK_FALSE(entered);
    CHECK_FALSE(failed);
    CHECK(length(w.soldierPosition(m) - Vec2{101, 161}) < 4);
}

TEST_CASE("hulks: 6 a tracked leader's route is checked with his own mobility") {
    // A hedge across the map: tracks cross it, wheels cannot. A hulk far from the route leaves it as it is.
    auto r = rig(tables(), [](GameplayGrid& g) {
        for (std::uint32_t x = 0; x < g.width(); ++x)
            g.setFeature(x, 60, Feature::Hedge);
    });
    World& w = *r->w;
    const auto a = spawn(w, 1, {201, 41}, unit("t_mbt"), kEast);
    const auto m = spawn(w, 0, {101, 41}, unit("t_mbt"), kNorth);
    const std::uint32_t squad = squadOf(w, m);
    w.submit(
        {.tick = w.tick(), .player = 0, .type = CommandType::Move, .squad = squad, .target = {101, 201}});
    w.stepN(40);
    REQUIRE(w.squads()[squad].moving);
    REQUIRE(w.squads()[squad].pathTicket == 0);
    REQUIRE_FALSE(w.squads()[squad].path.empty());
    REQUIRE(w.soldierPosition(m).y < 110); // the hedge (y 120-122 m) is still ahead
    const std::vector<Vec2> path = w.squads()[squad].path;
    WorldTestAccess::hulkStep(w, a, VehicleOutcome::KnockedOut);
    REQUIRE(w.hulks().size() == 1);
    CHECK(w.squads()[squad].pathTicket == 0); // not planned again
    CHECK(w.squads()[squad].path == path);
}

TEST_CASE("hulks: 2 without the vehicle damage rules hulks are off") {
    auto r = rig(tables([](DataTables& t) { t.combat->vehicleDamage.enabled = false; }));
    CHECK_FALSE(r->w->hulksOn());
    CHECK(r->w->hulkBurnTicks() == 0);
}

TEST_CASE("hulks: T-HULK-11 off: the same fight with the block disabled or absent") {
    enum class Mode { On, Off, Absent };
    struct Out {
        std::vector<std::pair<Tick, std::uint32_t>> kills;
        std::vector<Vec2> pos;
        std::vector<Scalar> hp;
        std::uint64_t hash = 0;
        std::size_t hulks = 0;
        int placed = 0;
        std::size_t featured = 0;
    };
    const auto run = [](Mode mode) {
        auto r = rig(tables([&](DataTables& t) {
            if (mode == Mode::Off) t.combat->hulks.enabled = false;
            if (mode == Mode::Absent) t.combat->hulks = HulkRules{};
        }));
        World& w = *r->w;
        const DataTables& d = *r->data;
        // Two armed tanks and an IFV a side, 120 m apart, firing at will.
        spawn(w, 0, {91, 61}, *d.unitIndex("adc_mbt"), kNorth, false);
        spawn(w, 0, {111, 61}, *d.unitIndex("adc_mbt"), kNorth, false);
        spawn(w, 0, {101, 55}, *d.unitIndex("adc_ifv"), kNorth, false);
        spawn(w, 1, {91, 181}, *d.unitIndex("edp_mbt"), {0, -1}, false);
        spawn(w, 1, {111, 181}, *d.unitIndex("edp_mbt"), {0, -1}, false);
        Out out;
        for (int k = 0; k < 2400; ++k) {
            const Tick t = w.tick();
            w.step();
            for (const CombatEvent& e : w.events()) {
                if (e.type == CombatEventType::Kill) out.kills.emplace_back(t, e.target);
                out.placed += e.type == CombatEventType::HulkPlaced ? 1 : 0;
            }
        }
        for (std::uint32_t i = 0; i < w.soldierCount(); ++i) {
            out.pos.push_back(w.soldierPosition(i));
            out.hp.push_back(w.soldierHp(i));
        }
        out.hash = w.stateHash();
        out.hulks = w.hulks().size();
        out.featured = featuredCells(w).size();
        return out;
    };
    const Out on = run(Mode::On), off = run(Mode::Off), absent = run(Mode::Absent);
    REQUIRE(on.kills.size() >= 2); // the scenario kills vehicles: with the block on, they lay hulks
    CHECK(on.placed >= 2);
    CHECK(on.hulks >= 2);
    for (const Out* o : {&off, &absent}) {
        CHECK(o->placed == 0);
        CHECK(o->hulks == 0);
        CHECK(o->featured == 0);
    }
    CHECK(off.kills == absent.kills);
    CHECK(off.pos == absent.pos);
    CHECK(off.hp == absent.hp);
    CHECK(off.hash != absent.hash); // the content hash only
}

// ---- The loader (10) ----

namespace {

std::string readFile(const char* name) {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/" + name, std::ios::binary);
    REQUIRE(in);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

DataLoadResult load(const std::string& rules) {
    DataLoadResult r;
    parseTestFormations(r);
    parseWeaponsCsv(readFile("weapons.csv"), "weapons.csv", r);
    parseUnitsCsv(readFile("units.csv"), "units.csv", r);
    parseTestMobility(r);
    parseCombatRulesJson(rules, "combat_rules.json", r);
    return r;
}

// [start, end) of the hulks block's value (its doc has no braces).
std::pair<std::size_t, std::size_t> hulksSpan(const std::string& text) {
    const std::size_t k = text.find("\"hulks\"");
    REQUIRE(k != std::string::npos);
    const std::size_t open = text.find('{', k);
    int depth = 0;
    for (std::size_t i = open; i < text.size(); ++i) {
        if (text[i] == '{') ++depth;
        if (text[i] == '}' && --depth == 0) return {open, i + 1};
    }
    FAIL("unbalanced block");
    return {0, 0};
}

std::string withBlock(const std::string& text, const std::string& block) {
    const auto [a, b] = hulksSpan(text);
    return text.substr(0, a) + block + text.substr(b);
}

std::string withoutBlock(const std::string& text) {
    const std::size_t k = text.find("\"hulks\"");
    const std::size_t comma = text.rfind(',', k);
    const auto [a, b] = hulksSpan(text);
    return text.substr(0, comma) + text.substr(b);
}

const char* kBlock = R"({"doc": "x", "enabled": true, "immobilised": true,
    "footprint_m": {"mbt": {"length_m": 7.6, "width_m": 3.6}, "ifv": {"length_m": 6.8, "width_m": 3.2},
                    "apc": {"length_m": 7.4, "width_m": 2.9}, "truck": {"length_m": 6.0, "width_m": 2.5},
                    "artillery": {"length_m": 7.2, "width_m": 3.4}, "aa": {"length_m": 7.4, "width_m": 3.3}},
    "stop_armour": "side",
    "burning": {"burn_s": 180, "heat_cells": 2,
                "row": {"cover": "none", "concealment": 0.3, "opacity": 1.0, "peek": true,
                        "mult_foot": 6.0, "mult_wheeled": 0, "mult_tracked": 0},
                "smoke": {"radius_m": 8, "build_s": 20, "fade_s": 30}}})";

std::string replaced(std::string s, const std::string& from, const std::string& to) {
    const std::size_t at = s.find(from);
    REQUIRE(at != std::string::npos);
    return s.replace(at, from.size(), to);
}

} // namespace

TEST_CASE("hulks: the loader reads the block, hashes it only when present, refuses a bad one") {
    const std::string repo = readFile("combat_rules.json");
    const DataLoadResult shipped = load(repo);
    REQUIRE(shipped.ok());
    const HulkRules& h = shipped.tables.combat->hulks;
    CHECK(h.present);
    CHECK(h.enabled);
    CHECK(h.immobilised);
    CHECK(h.footprintOf(UnitClass::Mbt).lengthM == Scalar(7.6));
    CHECK(h.footprintOf(UnitClass::Mbt).widthM == Scalar(3.6));
    CHECK(h.footprintOf(UnitClass::Truck).lengthM == Scalar(6.0));
    CHECK(h.footprintOf(UnitClass::AirDefence).widthM == Scalar(3.3));
    REQUIRE(h.stopArmour);
    CHECK(*h.stopArmour == ArmourSide);
    CHECK(h.burnS == 180);
    CHECK(h.heatCells == 2);
    CHECK(h.smokeRadiusM == 8);
    CHECK(h.smokeBuildS == 20);
    CHECK(h.smokeFadeS == 30);
    // The burning row joins the feature rows (5.1).
    const FeatureSight& row = shipped.tables.combat->features[static_cast<std::size_t>(Feature::BurningHulk)];
    CHECK(row.cover == CoverClass::None);
    CHECK(row.concealment == Scalar(0.3));
    CHECK(row.opacity == Scalar(1.0));
    CHECK(row.peek);
    const auto& mult =
        shipped.tables.terrain.featureMultiplier[static_cast<std::size_t>(Feature::BurningHulk)];
    CHECK(mult[static_cast<std::size_t>(Mobility::Foot)] == Scalar(6.0));
    CHECK(mult[static_cast<std::size_t>(Mobility::Wheeled)] == Scalar(0));
    CHECK(mult[static_cast<std::size_t>(Mobility::Tracked)] == Scalar(0));

    // The test block is the shipped one.
    const DataLoadResult same = load(withBlock(repo, kBlock));
    REQUIRE(same.ok());
    CHECK(same.tables.contentHash() == shipped.tables.contentHash());
    // stop_armour none: no armour floor.
    const DataLoadResult none = load(withBlock(repo, replaced(kBlock, "\"side\"", "\"none\"")));
    REQUIRE(none.ok());
    CHECK_FALSE(none.tables.combat->hulks.stopArmour);
    CHECK(none.tables.contentHash() != shipped.tables.contentHash());
    // Absent: nothing read, nothing hashed; enabled false: read and hashed.
    const DataLoadResult absent = load(withoutBlock(repo));
    REQUIRE(absent.ok());
    CHECK_FALSE(absent.tables.combat->hulks.present);
    CHECK_FALSE(absent.tables.combat->hulks.enabled);
    const DataLoadResult off =
        load(withBlock(repo, replaced(kBlock, "\"enabled\": true", "\"enabled\": false")));
    REQUIRE(off.ok());
    CHECK_FALSE(off.tables.combat->hulks.enabled);
    CHECK(absent.tables.contentHash() != shipped.tables.contentHash());
    CHECK(off.tables.contentHash() != shipped.tables.contentHash());
    CHECK(off.tables.contentHash() != absent.tables.contentHash());
    // Without the block the BurningHulk rows are not hashed (5.1), so such data keeps its content hash.
    DataTables rows = absent.tables;
    rows.combat->features[static_cast<std::size_t>(Feature::BurningHulk)].opacity = Scalar(0.7);
    rows.terrain.featureMultiplier[static_cast<std::size_t>(Feature::BurningHulk)].fill(Scalar(3));
    CHECK(rows.contentHash() == absent.tables.contentHash());
    // Every value moves the hash.
    for (const auto& [from, to] :
         {std::pair<std::string, std::string>{"\"immobilised\": true", "\"immobilised\": false"},
          {"\"length_m\": 7.6", "\"length_m\": 7.7"},
          {"\"width_m\": 3.3", "\"width_m\": 3.4"},
          {"\"side\"", "\"rear\""},
          {"\"burn_s\": 180", "\"burn_s\": 181"},
          {"\"heat_cells\": 2", "\"heat_cells\": 3"},
          {"\"concealment\": 0.3", "\"concealment\": 0.4"},
          {"\"opacity\": 1.0", "\"opacity\": 0.9"},
          {"\"peek\": true", "\"peek\": false"},
          {"\"cover\": \"none\"", "\"cover\": \"light\""},
          {"\"mult_foot\": 6.0", "\"mult_foot\": 5.0"},
          {"\"mult_wheeled\": 0", "\"mult_wheeled\": 1"},
          {"\"mult_tracked\": 0", "\"mult_tracked\": 1"},
          {"\"radius_m\": 8", "\"radius_m\": 10"},
          {"\"build_s\": 20", "\"build_s\": 21"},
          {"\"fade_s\": 30", "\"fade_s\": 31"}}) {
        CAPTURE(to);
        const DataLoadResult moved = load(withBlock(repo, replaced(kBlock, from, to)));
        REQUIRE(moved.ok());
        CHECK(moved.tables.contentHash() != shipped.tables.contentHash());
    }

    // Refused: each with its path.
    for (const auto& [from, to, path] :
         {std::tuple<std::string, std::string, std::string>{"\"doc\": \"x\",",
                                                            "\"doc\": \"x\", \"extra\": 1,", "hulks"},
          {"\"immobilised\": true,", "", "hulks"},
          {"\"enabled\": true", "\"enabled\": 1", "hulks.enabled"},
          {"\"doc\": \"x\"", "\"doc\": 1", "hulks.doc"},
          {"\"aa\": {\"length_m\": 7.4, \"width_m\": 3.3}",
           "\"aa\": {\"length_m\": 7.4, \"width_m\": 3.3, \"h\": 1}", "hulks.footprint_m.aa"},
          {", \"aa\": {\"length_m\": 7.4, \"width_m\": 3.3}", "", "hulks.footprint_m"},
          {"\"aa\": {", "\"helicopter\": {", "hulks.footprint_m"},
          {"\"length_m\": 7.6", "\"length_m\": 0", "hulks.footprint_m.mbt.length_m"},
          {"\"length_m\": 7.6", "\"length_m\": 8.5", "hulks.footprint_m.mbt.length_m"},
          {"\"width_m\": 3.6", "\"width_m\": 4.1", "hulks.footprint_m.mbt.width_m"},
          {"\"width_m\": 3.6", "\"width_m\": -1", "hulks.footprint_m.mbt.width_m"},
          {"\"side\"", "\"hull\"", "hulks.stop_armour"},
          {"\"burn_s\": 180", "\"burn_s\": 0", "hulks.burning.burn_s"},
          {"\"burn_s\": 180", "\"burn_s\": 3601", "hulks.burning.burn_s"},
          {"\"burn_s\": 180", "\"burn_s\": 1.5", "hulks.burning.burn_s"},
          {"\"heat_cells\": 2", "\"heat_cells\": 5", "hulks.burning.heat_cells"},
          {"\"heat_cells\": 2", "\"heat_cells\": -1", "hulks.burning.heat_cells"},
          {"\"heat_cells\": 2,", "", "hulks.burning"},
          {"\"cover\": \"none\"", "\"cover\": \"hard\"", "hulks.burning.row.cover"},
          {"\"concealment\": 0.3", "\"concealment\": 1.5", "hulks.burning.row.concealment"},
          {"\"opacity\": 1.0", "\"opacity\": -0.1", "hulks.burning.row.opacity"},
          {"\"peek\": true", "\"peek\": 1", "hulks.burning.row.peek"},
          {"\"mult_foot\": 6.0", "\"mult_foot\": 16", "hulks.burning.row.mult_foot"},
          {"\"mult_tracked\": 0", "\"mult_tracked\": 0, \"mult_air\": 0", "hulks.burning.row"},
          {"\"radius_m\": 8", "\"radius_m\": 7", "hulks.burning.smoke.radius_m"},
          {"\"radius_m\": 8", "\"radius_m\": 0", "hulks.burning.smoke.radius_m"},
          {"\"radius_m\": 8", "\"radius_m\": 42", "hulks.burning.smoke.radius_m"},
          {"\"build_s\": 20", "\"build_s\": 0", "hulks.burning.smoke.build_s"},
          {"\"fade_s\": 30", "\"fade_s\": 601", "hulks.burning.smoke.fade_s"},
          {"\"fade_s\": 30", "\"fade_s\": 30, \"x\": 1", "hulks.burning.smoke"}}) {
        CAPTURE(to);
        const DataLoadResult bad = load(withBlock(repo, replaced(kBlock, from, to)));
        CHECK_FALSE(bad.ok());
        bool named = false;
        for (const std::string& e : bad.errors)
            named = named || e.find(path) != std::string::npos;
        CHECK(named);
    }
    CHECK_FALSE(load(withBlock(repo, "[]")).ok());
}

// ---- The snapshot (8.2) ----

TEST_CASE("hulks: the snapshot carries the hulk list and refuses a bad one") {
    auto r = rig(tables());
    World& w = *r->w;
    w.stepN(3700); // so a stage tick more than burn_s back is a tick of this match
    const auto a = spawn(w, 0, kP, unit("t_mbt"), kEast);
    const auto b = spawn(w, 0, {161, 161}, unit("t_mbt"), kEast);
    const auto man = spawn(w, 0, {201, 201}, unit("t_dummy"));
    mark(w, a, VehicleOutcome::BrewedUp);
    mark(w, b, VehicleOutcome::KnockedOut);
    REQUIRE(w.hulks().size() == 2);
    w.step();
    const auto loads = [&](World& from) {
        return World::loadSnapshot(from.saveSnapshot(), r->config).has_value();
    };
    CHECK(loads(w));
    {
        std::optional<World> l = World::loadSnapshot(w.saveSnapshot(), r->config);
        REQUIRE(l);
        CHECK(l->hulks() == w.hulks());
        CHECK(featuredCells(*l) == featuredCells(w));
        for (const CellXY c : kE1)
            CHECK(l->hulkAt(c) == a);
        CHECK(l->stateHash() == w.stateHash());
    }
    // A blob with hulks under a config with the block off: refused (the data fingerprint differs first).
    {
        auto offData = tables([](DataTables& t) { t.combat->hulks.enabled = false; });
        WorldConfig offConfig = r->config;
        offConfig.data = offData.get();
        CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), offConfig).has_value());
    }
    // The hulk list is in the state hash: a World that differs only in it hashes differently.
    {
        World copy = *World::loadSnapshot(w.saveSnapshot(), r->config);
        REQUIRE(copy.stateHash() == w.stateHash());
        WorldTestAccess::hulkList(copy)[1].stageTick -= 1;
        CHECK(copy.stateHash() != w.stateHash());
        copy = *World::loadSnapshot(w.saveSnapshot(), r->config);
        WorldTestAccess::hulkList(copy)[1].cells.pop_back();
        CHECK(copy.stateHash() != w.stateHash());
        copy = *World::loadSnapshot(w.saveSnapshot(), r->config);
        WorldTestAccess::hulkList(copy)[1].stage = HulkStage::Burning;
        CHECK(copy.stateHash() != w.stateHash());
        copy = *World::loadSnapshot(w.saveSnapshot(), r->config);
        WorldTestAccess::hulkList(copy)[1].vehicle = man;
        CHECK(copy.stateHash() != w.stateHash());
    }
    // Each check, on a copy of the World with one bad value.
    const auto refused = [&](const std::function<void(std::vector<Hulk>&)>& spoil) {
        World copy = *World::loadSnapshot(w.saveSnapshot(), r->config);
        spoil(WorldTestAccess::hulkList(copy));
        return !loads(copy);
    };
    const auto n = static_cast<std::uint32_t>(w.soldierCount());
    CHECK(refused([&](auto& l) { l[1].vehicle = n; }));                       // not a soldier
    CHECK(refused([&](auto& l) { l[1].vehicle = man; }));                     // not a vehicle
    CHECK(refused([&](auto& l) { l[1].vehicle = a; }));                       // listed twice
    CHECK(refused([&](auto& l) { l[1].stage = static_cast<HulkStage>(2); })); // no such stage
    CHECK(refused([&](auto& l) { l[1].stageTick = w.tick() + 1; }));          // after the saved tick
    CHECK(refused([&](auto& l) { l[0].stageTick = w.tick() - 3601; }));       // burning longer than burn_s
    CHECK_FALSE(refused([&](auto& l) { l[0].stageTick = w.tick() - 3600; })); // the last tick of the burn
    const auto freeCells = [](std::int32_t count) {
        Cells c;
        for (std::int32_t i = 0; i < count; ++i)
            c.push_back({80 + i % 6, 80 + i / 6});
        return c;
    };
    CHECK(refused([&](auto& l) { l[1].cells = freeCells(26); }));           // more than 25 cells
    CHECK_FALSE(refused([&](auto& l) { l[1].cells = freeCells(25); }));     // 25 free cells load
    CHECK(refused([&](auto& l) { l[1].cells.push_back({128, 0}); }));       // off the grid
    CHECK(refused([&](auto& l) { l[1].cells.push_back({-1, 0}); }));        // off the grid
    CHECK(refused([&](auto& l) { l[1].cells.push_back(l[0].cells[0]); }));  // an earlier hulk's cell
    CHECK(refused([&](auto& l) { l[1].cells.push_back(l[1].cells[0]); }));  // its own cell twice
    CHECK_FALSE(refused([&](auto& l) { l[1].cells.push_back({90, 90}); })); // a free cell is fine
}
