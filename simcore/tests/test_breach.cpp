// Engineers' breaching charges (#448; docs/design/engineers.md 3-8, 10, 12; tests 15): the Breach order,
// where the charge goes, placing, the charge and its blast, the gap, the charge carrier's rifle, state and
// saves. T-ENG-1 .. 12 are the design's acceptance tests; the rest pin the order table (4.1), the halts that
// drop an approach (4), the hash gates and the loader.
//
// Unless stated (engineers.md 15): a 128 x 128 grid (256 m), open terrain, costs from the shipped terrain
// rules (the gap numbers of section 7 are theirs); a wall on cells (45..55, 50); one adc_combat_engineers
// squad (8 men, player 0, 3 charges) spawned at (101, 70) facing north. "Hook A" is
// WorldTestAccess::setCharge: a charge on A that goes off in step 5 of the next step through the same blast
// and gap code as a placed one. Squads exist from the first step on, so "the order on tick 0" is given on
// tick 1.

#include <doctest/doctest.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <functional>
#include <limits>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/rng.h"
#include "simcore/snapshot.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

// The shipped data plus test_dummy: one unarmed infantry soldier with 1,000,000 hp (a target that survives
// every trial; its class, posture and cover are a generic soldier's). `breach` false drops the breach block,
// which is the data as it was before #448.
DataTables makeTables(bool breach, bool destruction = false) {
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
    if (!breach) d.combat->breach = {};
    // The gap costs, grid ownership and hashes pinned here are those of bare ground: with the destruction
    // rules a charge also leaves a crater (breach_charge ground 8) and every World owns its grid. The two
    // together are tested in test_destruction_cells.cpp ("T-DESTR-9: a breach charge is accepted on a damaged
    // wall").
    // A building takes its points from destruction.matrix[W].building (#614): the building tests keep the
    // block.
    if (!destruction) d.combat->destruction = {};
    return d;
}

const DataTables& tables() {
    static const DataTables t = makeTables(true);
    return t;
}

const DataTables& buildingTables() {
    static const DataTables t = makeTables(true, true);
    return t;
}

const DataTables& noBreachTables() {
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

const CombatRules& rules() {
    return *tables().combat;
}

void line(GameplayGrid& g, std::uint32_t x0, std::uint32_t x1, std::uint32_t y, Feature f) {
    for (std::uint32_t x = x0; x <= x1; ++x)
        g.setFeature(x, y, f);
}

void wall(GameplayGrid& g) {
    line(g, 45, 55, 50, Feature::Wall);
}

// B0 of buildings.md 15: cells x 50..59, y 50..55, 2 floors, SP 120 (states at 18 / 48 / 84 / 120).
MapBuilding b0() {
    return {.id = "b0",
            .kind = "house",
            .heightM = 7,
            .polygon = {{100, 100}, {120, 100}, {120, 112}, {100, 112}}};
}

struct Rig {
    GameplayGrid grid;
    std::vector<MapBuilding> buildings;
    std::unique_ptr<World> world;
    WorldConfig config;
};

struct RigOptions {
    std::function<void(GameplayGrid&)> dress = wall;
    bool building = false;
    const DataTables* data = &tables();
    std::uint64_t seed = 7;
};

std::unique_ptr<Rig> rig(RigOptions o = {}) {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    std::vector<MapBuilding> buildings;
    if (o.building) buildings.push_back(b0());
    for (const MapBuilding& b : buildings)
        for (const CellXY c : polygonCells(b.polygon, 128))
            g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    if (o.dress) o.dress(*g);
    g->rebuildCosts(o.data->terrain);
    auto r = std::make_unique<Rig>(Rig{*g, std::move(buildings), nullptr, {}});
    r->config = {.seed = o.seed, .data = o.data, .grid = &r->grid, .buildings = &r->buildings};
    r->world = std::make_unique<World>(r->config);
    return r;
}

// Spawns a typed squad for `p` and steps once (squads exist after their spawn tick); returns its index.
std::uint32_t spawn(World& w, PlayerId p, const char* id, Vec2 at) {
    w.submit(
        {.tick = w.tick(), .player = p, .type = CommandType::SpawnSquad, .target = at, .unitType = unit(id)});
    w.step();
    return static_cast<std::uint32_t>(w.squads().size() - 1);
}

std::uint32_t engineers(World& w, Vec2 at = {101, 70}) {
    return spawn(w, 0, "adc_combat_engineers", at);
}

// One test_dummy for `p`, placed exactly at `at`; returns the soldier index.
std::uint32_t dummy(World& w, PlayerId p, Vec2 at) {
    const std::uint32_t s = spawn(w, p, "test_dummy", at);
    const std::uint32_t i = w.squads()[s].members[0];
    WorldTestAccess::place(w, i, at);
    return i;
}

Command order(CommandType type, std::uint32_t squad, Vec2 at, Tick t, MovePace pace = MovePace::Normal) {
    return {.tick = t, .player = 0, .type = type, .squad = squad, .target = at, .pace = pace};
}

void breach(World& w, std::uint32_t squad, Vec2 at, MovePace pace = MovePace::Normal) {
    w.submit(order(CommandType::Breach, squad, at, w.tick(), pace));
}

const CombatEvent* find(const World& w, CombatEventType type) {
    for (const CombatEvent& e : w.events())
        if (e.type == type) return &e;
    return nullptr;
}

std::uint32_t count(const World& w, CombatEventType type) {
    return static_cast<std::uint32_t>(std::count_if(w.events().begin(), w.events().end(),
                                                    [&](const CombatEvent& e) { return e.type == type; }));
}

bool dropped(const World& w, std::uint32_t squad, CommandType type = CommandType::Breach) {
    return std::any_of(w.events().begin(), w.events().end(), [&](const CombatEvent& e) {
        return e.type == CombatEventType::OrderDropped && e.squad == squad && e.order == type;
    });
}

bool within(const World& w, std::uint32_t i, Vec2 p, Scalar r) {
    return w.soldierAlive(i) && lengthSq(w.soldierPosition(i) - p) <= r * r;
}

// The first living member within `r` of `p` in member order, else the nearest living one (engineers.md 5).
std::uint32_t expectedPlacer(const World& w, std::uint32_t s, Vec2 p, Scalar r) {
    std::uint32_t near = kNoSoldier;
    for (const auto m : w.squads()[s].members) {
        if (!w.soldierAlive(m)) continue;
        if (within(w, m, p, r)) return m;
        if (near == kNoSoldier || lengthSq(w.soldierPosition(m) - p) < lengthSq(w.soldierPosition(near) - p))
            near = m;
    }
    return near;
}

void pin(World& w, std::uint32_t i) {
    WorldTestAccess::setSuppression(w, i, 70, SuppressionState::Pinned, w.tick(), std::nullopt);
}

void calm(World& w, std::uint32_t i) {
    WorldTestAccess::setSuppression(w, i, 0, SuppressionState::None, kNeverTick, std::nullopt);
}

// What a breach did, by the tick of the step it happened in (kNeverTick: never).
struct Trace {
    Tick placing = kNeverTick; // t0: the first tick the squad was Placing
    Tick placed = kNeverTick;  // ChargePlaced
    Tick blast = kNeverTick;   // Impact with the breach weapon
    Tick breached = kNeverTick;
    Tick dropped = kNeverTick; // OrderDropped (squad, Breach)
    CombatEvent placedEvent{}, blastEvent{}, breachedEvent{};
    std::uint32_t placer = kNoSoldier; // the first placer
    std::uint32_t ownHits = 0;         // Hit events on player 0
};

// Steps `w` to tick `until`, calling before(tick, trace) ahead of every step.
template <typename Before> Trace drive(World& w, std::uint32_t s, Tick until, Before&& before) {
    Trace tr;
    while (w.tick() < until) {
        const Tick t = w.tick();
        before(t, tr);
        w.step();
        if (tr.placing == kNeverTick && w.squadBreach(s).state == BreachState::Placing) {
            tr.placing = t;
            tr.placer = w.squads()[s].breachPlacer;
        }
        for (const CombatEvent& e : w.events()) {
            if (e.type == CombatEventType::ChargePlaced && tr.placed == kNeverTick) {
                tr.placed = t;
                tr.placedEvent = e;
            } else if (e.type == CombatEventType::Impact && e.weapon == weapon("breach_charge") &&
                       tr.blast == kNeverTick) {
                tr.blast = t;
                tr.blastEvent = e;
            } else if (e.type == CombatEventType::Breached && tr.breached == kNeverTick) {
                tr.breached = t;
                tr.breachedEvent = e;
            } else if (e.type == CombatEventType::OrderDropped && e.squad == s &&
                       e.order == CommandType::Breach && tr.dropped == kNeverTick) {
                tr.dropped = t;
            } else if (e.type == CombatEventType::Hit && w.soldierOwner(e.target) == 0) {
                ++tr.ownHits;
            }
        }
    }
    return tr;
}

Trace drive(World& w, std::uint32_t s, Tick until) {
    return drive(w, s, until, [](Tick, const Trace&) {});
}

const Vec2 kP{101, 99}; // the centre of P = (50, 49) for the default order at (101, 101)
const Scalar kReach = Scalar(2.5);

} // namespace

TEST_CASE("breach: combat_rules.json breach loads, joins the content hash, and he.not_yet is empty") {
    DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    const BreachRules& b = r.tables.combat->breach;
    CHECK(b.enabled);
    CHECK(b.weapon == "breach_charge");
    CHECK(b.charges == 3);
    CHECK(b.reachM == doctest::Approx(2.5));
    CHECK(b.placeS == doctest::Approx(15.0));
    CHECK(b.fuseS == doctest::Approx(15.0));
    CHECK(b.giveUpS == doctest::Approx(45.0));
    CHECK(b.standoffM == doctest::Approx(20.0));
    CHECK(b.gapHalfCells == 1);
    CHECK(b.innerM == doctest::Approx(2.0));
    CHECK(b.outerM == doctest::Approx(8.0));
    CHECK(b.suppRadiusM == doctest::Approx(25.0));
    CHECK(b.vehicleHitM == doctest::Approx(1.0));
    // engineers.md 2.1: the charge has its rules now; #850: the hand grenade's numbers are
    // destruction_v2.grenade, so it is the one he weapon that has no he.weapons row (validate.py asks for a
    // row or a not_yet entry for every kind-he weapon).
    CHECK(r.tables.combat->he.notYet == std::vector<std::string>{"frag_grenade"});
    const std::uint64_t h = r.tables.contentHash();
    for (int k = 0; k < 13; ++k) {
        DataTables d = r.tables;
        BreachRules& e = d.combat->breach;
        const std::array<Scalar*, 9> numbers{&e.reachM,  &e.placeS,      &e.fuseS,
                                             &e.giveUpS, &e.standoffM,   &e.innerM,
                                             &e.outerM,  &e.suppRadiusM, &e.vehicleHitM};
        if (k < 9) *numbers[std::size_t(k)] += 1;
        if (k == 9) e.charges = 4;
        if (k == 10) e.gapHalfCells = 2;
        if (k == 11) e.weapon = "mortar_81";
        if (k == 12) e = {};
        CAPTURE(k);
        CHECK(d.contentHash() != h);
    }
}

TEST_CASE("breach: a bad breach block is refused at load; no block at all is fine") {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    const std::string good = ss.str();
    const auto load = [](const std::string& text) {
        DataLoadResult r;
        parseCombatRulesJson(text, "combat_rules.json", r);
        return r;
    };
    CHECK(load(good).ok());
    const auto swap = [&](const std::string& from, const std::string& to) {
        std::string s = good;
        const auto at = s.find(from);
        REQUIRE(at != std::string::npos);
        s.replace(at, from.size(), to);
        return s;
    };
    CHECK_FALSE(load(swap("\"charges\": 3", "\"charges\": 0")).ok());
    CHECK_FALSE(load(swap("\"charges\": 3", "\"charges\": 11")).ok());
    CHECK_FALSE(load(swap("\"reach_m\": 2.5", "\"reach_m\": 0.5")).ok());
    CHECK_FALSE(load(swap("\"place_s\": 15.0", "\"place_s\": 0")).ok());
    CHECK_FALSE(load(swap("\"fuse_s\": 15.0", "\"fuse_s\": 121")).ok());
    CHECK_FALSE(load(swap("\"give_up_s\": 45.0", "\"give_up_s\": 0")).ok());
    CHECK_FALSE(load(swap("\"standoff_m\": 20.0", "\"standoff_m\": 101")).ok());
    CHECK_FALSE(load(swap("\"gap_half_cells\": 1", "\"gap_half_cells\": 4")).ok());
    CHECK_FALSE(load(swap("\"outer_m\": 8.0", "\"outer_m\": 0")).ok());
    CHECK_FALSE(load(swap("\"inner_m\": 2.0", "\"inner_m\": 8.0")).ok()); // inner < outer
    CHECK_FALSE(load(swap("\"fuse_s\": 15.0,", "")).ok());                // a key missing
    CHECK_FALSE(load(swap("\"weapon\": \"breach_charge\"", "\"weapon\": 3")).ok());
    CHECK_FALSE(load(swap("\"breach\": {", "\"breach\": 1, \"x\": {")).ok());
    // The destruction block names the breach weapon in splash_cells (destruction.md 3.1), so it goes too.
    std::string noBreach = swap("\"breach\": {", "\"breach_off\": {");
    noBreach.replace(noBreach.find("\"destruction\": {"), 16, "\"destruction_off\": {");
    DataLoadResult none = load(noBreach);
    REQUIRE(none.ok());
    CHECK_FALSE(none.tables.combat->breach.enabled);
}

TEST_CASE("T-ENG-1: refusals, and where an accepted charge goes") {
    // Each refusal: OrderDropped (squad, Breach), and the world is the one that got no order at all.
    const auto refused = [](const char* id, Vec2 at,
                            const std::function<void(World&, std::uint32_t)>& prepare) {
        auto a = rig(), b = rig();
        std::uint32_t s = 0;
        for (Rig* r : {a.get(), b.get()}) {
            s = spawn(*r->world, 0, id, {101, 70});
            if (prepare) prepare(*r->world, s);
        }
        breach(*a->world, s, at);
        a->world->step();
        b->world->step();
        CHECK(dropped(*a->world, s));
        CHECK(a->world->squadBreach(s).state == BreachState::None);
        CHECK(a->world->stateHash() == b->world->stateHash());
    };
    SUBCASE("not an engineer squad") {
        refused("adc_rifle_squad", {101, 101}, nullptr);
    }
    SUBCASE("no charges left") {
        refused("adc_combat_engineers", {101, 101},
                [](World& w, std::uint32_t s) { WorldTestAccess::setBreachCharges(w, s, 0); });
    }
    SUBCASE("broken") {
        refused("adc_combat_engineers", {101, 101},
                [](World& w, std::uint32_t s) { WorldTestAccess::setBroken(w, s, true); });
    }
    SUBCASE("an open cell, a point off the map, a point that is not finite") {
        refused("adc_combat_engineers", {101, 81}, nullptr);
        refused("adc_combat_engineers", {101, 300}, nullptr);
        refused("adc_combat_engineers", {101, std::numeric_limits<Scalar>::quiet_NaN()}, nullptr);
    }
    SUBCASE("a wall cell whose four neighbours are all wall or building cells") {
        auto r = rig({.dress = [](GameplayGrid& g) {
            line(g, 49, 51, 49, Feature::Wall);
            line(g, 49, 51, 50, Feature::Wall);
            line(g, 49, 51, 51, Feature::Wall);
        }});
        World& w = *r->world;
        const std::uint32_t s = engineers(w);
        breach(w, s, {101, 101}); // (50, 50): walled in on all four sides
        w.step();
        CHECK(dropped(w, s));
        CHECK(w.squadBreach(s).state == BreachState::None);
        breach(w, s, {101, 99}); // (50, 49) has the open cell (50, 48) to its south
        w.step();
        CHECK_FALSE(dropped(w, s));
        CHECK(w.squadBreach(s).aim == CellXY{50, 49});
        CHECK(w.squadBreach(s).placing == CellXY{50, 48});
    }
    SUBCASE("no grid") {
        World w({.seed = 7, .data = &tables()});
        const std::uint32_t s = engineers(w);
        CHECK(w.squadCharges(s) == 3);
        breach(w, s, {101, 101});
        w.step();
        CHECK(dropped(w, s));
    }
    SUBCASE("a ruined building, and a squad with a member inside a building") {
        auto r = rig({.dress = nullptr, .building = true});
        World& w = *r->world;
        const std::uint32_t s = engineers(w, {111, 140});
        // Garrison B0; once the first man is in (Entering), a Breach is refused: get out first.
        w.submit(order(CommandType::Garrison, s, {111, 111}, w.tick()));
        for (int k = 0; k < 1500 && w.squadGarrison(s).state != GarrisonState::Entering; ++k)
            w.step();
        REQUIRE(w.squadGarrison(s).state == GarrisonState::Entering);
        breach(w, s, {111, 111});
        w.step();
        CHECK(dropped(w, s));
        CHECK(w.squadBreach(s).state == BreachState::None);
        CHECK(w.squadGarrison(s).state != GarrisonState::None); // the garrison goes on
        // Ruined (hook: 120 points, the damage step of the next tick): its cells are not breachable. The
        // squad is put out by the ruin and may ask again.
        WorldTestAccess::addBuildingDamage(w, 0, 120, w.squads()[s].members[0], weapon("mortar_81"));
        w.step();
        REQUIRE(w.buildingState(0) == 4);
        REQUIRE(w.squadGarrison(s).state == GarrisonState::None);
        breach(w, s, {111, 111});
        w.step();
        CHECK(dropped(w, s));
    }
    SUBCASE("accepted: A = (50, 50), P = (50, 49), S = (101, 79), Approaching") {
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t s = engineers(w);
        CHECK(w.squadCharges(s) == 3);
        breach(w, s, {101, 101});
        w.step();
        CHECK_FALSE(dropped(w, s));
        const SquadBreach b = w.squadBreach(s);
        CHECK(b.state == BreachState::Approaching);
        CHECK(b.aim == CellXY{50, 50});
        CHECK(b.placing == CellXY{50, 49});
        CHECK(b.progress == 0);
        CHECK(b.placeTicks == 300);
        CHECK(w.squads()[s].breachS == Vec2{101, 79});
        CHECK(w.squads()[s].destination == kP);
        CHECK(w.squads()[s].moving);
        CHECK(w.squadCharges(s) == 3);
    }
    SUBCASE("the stand point steps in from a building and from the map edge") {
        // A wall south of B0 (row 44), the squad north of B0: P is the wall's north side, centre (111, 91),
        // u = (0, 1). k = 20 .. 9 land on y 111 .. 100, cells y 55 .. 50: B0. k = 8: (111, 99), cell y 49.
        auto r =
            rig({.dress = [](GameplayGrid& g) { line(g, 50, 59, 44, Feature::Wall); }, .building = true});
        World& w = *r->world;
        const std::uint32_t s = engineers(w, {111, 140});
        breach(w, s, {111, 89});
        w.step();
        REQUIRE(w.squadBreach(s).state == BreachState::Approaching);
        CHECK(w.squadBreach(s).aim == CellXY{55, 44});
        CHECK(w.squadBreach(s).placing == CellXY{55, 45});
        CHECK(w.squads()[s].breachS == Vec2{111, 99});
        // The same on a map whose building cells can be walked on (a table with the building feature's foot
        // multiplier at 1): S is still no building cell. The two conditions of 3.3 are separate.
        DataTables walkable = tables();
        walkable.terrain.featureMultiplier[static_cast<std::size_t>(Feature::Building)].fill(Scalar(1));
        auto p = rig({.dress = [](GameplayGrid& g) { line(g, 50, 59, 44, Feature::Wall); },
                      .building = true,
                      .data = &walkable});
        World& u = *p->world;
        REQUIRE(u.grid()->passable(55, 52, Mobility::Foot));
        const std::uint32_t t = engineers(u, {111, 140});
        breach(u, t, {111, 89});
        u.step();
        REQUIRE(u.squadBreach(t).state == BreachState::Approaching);
        CHECK(u.squads()[t].breachS == Vec2{111, 99});
        // The map's north edge (y 256): a wall on row 124, the whole squad standing at (101, 253). P is the
        // far side, centre (101, 251), u = (0, 1); k = 20 .. 5 are off the map, k = 4 is (101, 255).
        auto e = rig({.dress = [](GameplayGrid& g) { line(g, 45, 55, 124, Feature::Wall); }});
        World& v = *e->world;
        const std::uint32_t q = engineers(v, {101, 200});
        for (const auto m : v.squads()[q].members)
            WorldTestAccess::place(v, m, {101, 253});
        breach(v, q, {101, 249});
        v.step();
        REQUIRE(v.squadBreach(q).state != BreachState::None);
        CHECK(v.squadBreach(q).aim == CellXY{50, 124});
        CHECK(v.squadBreach(q).placing == CellXY{50, 125});
        CHECK(v.squads()[q].breachS == Vec2{101, 255});
    }
}

TEST_CASE("T-ENG-2: placing and timing, the blast and the gap") {
    auto r = rig();
    World& w = *r->world;
    const std::uint32_t s = engineers(w);
    breach(w, s, {101, 101});
    // t0 by the rule: the first tick a member is within 2.5 m of P's centre.
    Tick reached = kNeverTick;
    const Trace tr = drive(w, s, 1400, [&](Tick, const Trace&) {});
    {
        auto again = rig();
        World& v = *again->world;
        const std::uint32_t q = engineers(v);
        breach(v, q, {101, 101});
        while (reached == kNeverTick && v.tick() < 1400) {
            const Tick t = v.tick();
            v.step();
            for (const auto m : v.squads()[q].members)
                if (within(v, m, kP, kReach)) reached = t;
            if (reached == kNeverTick) CHECK(v.squadBreach(q).state == BreachState::Approaching);
        }
    }
    REQUIRE(reached != kNeverTick);
    const Tick t0 = tr.placing;
    CHECK(t0 == reached);
    REQUIRE(tr.placed == t0 + 299);
    CHECK(tr.placedEvent.squad == s);
    CHECK(tr.placedEvent.cell == CellXY{50, 50});
    CHECK(tr.placedEvent.blastTick == t0 + 599);
    CHECK(tr.placedEvent.shooter == tr.placer);
    REQUIRE(tr.blast == t0 + 599);
    CHECK(tr.blastEvent.at == Vec2{101, 101});
    CHECK(tr.blastEvent.shooter == tr.placer);
    CHECK_FALSE(tr.blastEvent.indirect);
    REQUIRE(tr.breached == t0 + 599);
    CHECK(tr.breachedEvent.cell == CellXY{50, 50});
    CHECK(tr.breachedEvent.cells == 3);
    CHECK(tr.dropped == kNeverTick);
    CHECK(tr.ownHits == 0); // everyone ran back: 8 m or more from the blast
    CHECK(w.squadCharges(s) == 2);
    CHECK(w.squadBreach(s).state == BreachState::None);
    CHECK(w.charges().empty());
    // The gap: open ground of its terrain class; the wall beside it stands.
    const GameplayGrid& g = *w.grid();
    for (std::uint32_t x = 49; x <= 51; ++x) {
        CAPTURE(x);
        CHECK(g.featureAt(x, 50) == Feature::None);
        CHECK(g.costAt(x, 50, Mobility::Foot) == 19);
        // vehicles.md 9.3 (#161): the gap's two end cells are next to the wall that still stands, which
        // wheels cannot pass, so they are tight for wheels (26 x 8); the middle cell is not. Tracks pass
        // walls, so nothing here is tight for them.
        CHECK(g.costAt(x, 50, Mobility::Wheeled) == (x == 50 ? 26 : 208));
        CHECK(g.costAt(x, 50, Mobility::Tracked) == 22);
        CHECK(w.isBreachedCell({std::int32_t(x), 50}));
    }
    for (std::uint32_t x : {48u, 52u}) {
        CHECK(g.featureAt(x, 50) == Feature::Wall);
        CHECK(g.costAt(x, 50, Mobility::Foot) == 58);
        CHECK(g.costAt(x, 50, Mobility::Wheeled) == kImpassable);
        CHECK_FALSE(w.isBreachedCell({std::int32_t(x), 50}));
    }
    REQUIRE(w.breaches().size() == 1);
    CHECK(w.breaches()[0] == BreachGap{{50, 50}, {{49, 50}, {50, 50}, {51, 50}}});
    // The World owns its grid (engineers.md 7): the caller's still has the wall.
    CHECK(r->grid.featureAt(50, 50) == Feature::Wall);

    SUBCASE("after placing the squad runs back to S at the fast pace") {
        auto a = rig();
        World& v = *a->world;
        const std::uint32_t q = engineers(v);
        breach(v, q, {101, 101});
        const Trace t = drive(v, q, tr.placed + 1);
        REQUIRE(t.placed == tr.placed);
        CHECK(v.squads()[q].destination == Vec2{101, 79});
        CHECK(v.squads()[q].pace == MovePace::Fast);
        CHECK(v.squads()[q].moving);
        CHECK(v.squadCharges(q) == 2);
        REQUIRE(v.charges().size() == 1);
        CHECK(v.charges()[0] == PlacedCharge{{50, 50}, kNoBuilding, 0, t.placer, q, t0 + 599});
        for (const auto m : v.squads()[q].members)
            CHECK_FALSE(v.soldierCoverCell(m).has_value()); // as any move
    }
}

// #1256 (crossing.md 5.3): nothing moves a bearer but his carry, and the placer's walk is engineers.md 5's,
// so a squad with carry on never sends its placer to a wounded man; the nearest other fit man goes.
TEST_CASE("T-ENG-2: the placer is never sent to carry a wounded man (#1256)") {
    auto r = rig();
    World& w = *r->world;
    const std::uint32_t s = engineers(w);
    const std::vector<std::uint32_t> ms = w.squads()[s].members;
    REQUIRE(ms.size() >= 4);
    WorldTestAccess::place(w, ms[2], {101, 97}); // 2 m from P's centre: the first member within reach
    WorldTestAccess::place(w, ms[1], {101, 90});
    breach(w, s, {101, 101});
    while (w.squadBreach(s).state != BreachState::Placing && w.tick() < 400)
        w.step();
    REQUIRE(w.squadBreach(s).state == BreachState::Placing);
    REQUIRE(w.squads()[s].breachPlacer == ms[2]);
    WorldTestAccess::place(w, ms[3], {102, 97}); // beside the placer, 7 m from member 1
    WorldTestAccess::wound(w, ms[3]);
    w.submit({.tick = w.tick(), .player = 0, .type = CommandType::SetCarry, .squad = s, .on = true});
    w.stepN(kTicksPerSecond + 1);
    CHECK(w.soldierCarriedBy(ms[3]) == ms[1]);
    CHECK(w.soldierBearing(ms[2]) == kNoSoldier);
    CHECK(w.squads()[s].breachPlacer == ms[2]);
    CHECK(w.squadBreach(s).state == BreachState::Placing);
}

TEST_CASE("T-ENG-3: a pinned placer, a lost placer, and a Move that cancels") {
    SUBCASE("pinned for 40 ticks: placed 40 ticks later") {
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t s = engineers(w);
        breach(w, s, {101, 101});
        const Trace tr = drive(w, s, 1400, [&](Tick t, const Trace& so) {
            if (so.placing == kNeverTick) return;
            if (t >= so.placing + 100 && t <= so.placing + 139) pin(w, so.placer);
            if (t == so.placing + 140) calm(w, so.placer);
        });
        REQUIRE(tr.placing != kNeverTick);
        CHECK(tr.placed == tr.placing + 339);
        CHECK(tr.blast == tr.placing + 639);
    }
    SUBCASE("the placer is killed: progress restarts with the nearest living member") {
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t s = engineers(w);
        breach(w, s, {101, 101});
        std::uint32_t second = kNoSoldier;
        Tick reached = kNeverTick; // the first tick the new placer is within reach
        const Trace tr = drive(w, s, 1800, [&](Tick t, const Trace& so) {
            if (so.placing == kNeverTick) return;
            if (t == so.placing + 150) {
                CHECK(w.squadBreach(s).progress == 150);
                WorldTestAccess::kill(w, so.placer);
            }
            if (t == so.placing + 151) {
                // The step of t0 + 150 picked him from the positions it ended with.
                second = w.squads()[s].breachPlacer;
                CHECK(second != so.placer);
                CHECK(second == expectedPlacer(w, s, kP, kReach));
                CHECK(w.squadBreach(s).progress <= 1);
            }
            if (t > so.placing + 150 && reached == kNeverTick && so.placed == kNeverTick) {
                CHECK(w.squadCharges(s) == 3);
                // Positions now are those the previous step's breach step saw.
                if (second != kNoSoldier && within(w, second, kP, kReach)) reached = t - 1;
            }
        });
        REQUIRE(second != kNoSoldier);
        REQUIRE(reached != kNeverTick);
        CHECK(tr.placed == reached + 299);
        CHECK(tr.placedEvent.shooter == second);
        CHECK(w.squadCharges(s) == 2);
    }
    SUBCASE("a Move cancels: no charge placed, none spent, no event") {
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t s = engineers(w);
        breach(w, s, {101, 101});
        const Trace tr = drive(w, s, 1800, [&](Tick t, const Trace& so) {
            if (so.placing != kNeverTick && t == so.placing + 200)
                w.submit(order(CommandType::Move, s, {101, 60}, t));
            if (so.placing != kNeverTick && t == so.placing + 201) {
                CHECK(w.squadBreach(s).state == BreachState::None);
                CHECK(w.squadBreach(s).progress == 0);
                CHECK(w.squads()[s].breachPlacer == kNoSoldier);
            }
        });
        REQUIRE(tr.placing != kNeverTick);
        CHECK(tr.placed == kNeverTick);
        CHECK(tr.blast == kNeverTick);
        CHECK(tr.dropped == kNeverTick);
        CHECK(w.squadCharges(s) == 3);
        CHECK(w.grid()->featureAt(50, 50) == Feature::Wall);
    }
    SUBCASE("a Move to a point that is not finite is dropped and does not cancel: placed on time (#95)") {
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t s = engineers(w);
        breach(w, s, {101, 101});
        bool moveDropped = false;
        const Trace tr = drive(w, s, 1800, [&](Tick t, const Trace& so) {
            if (so.placing != kNeverTick && t == so.placing + 200)
                w.submit(order(CommandType::Move, s, {std::numeric_limits<Scalar>::infinity(), 60}, t));
            if (so.placing != kNeverTick && t == so.placing + 201) {
                for (const auto& e : w.events())
                    moveDropped |= e.type == CombatEventType::OrderDropped && e.squad == s &&
                                   e.order == CommandType::Move;
                CHECK(w.squadBreach(s).state == BreachState::Placing);
            }
        });
        REQUIRE(tr.placing != kNeverTick);
        CHECK(moveDropped);
        CHECK(tr.placed == tr.placing + 299); // as with no order at all (T-ENG-1)
        CHECK(w.squadCharges(s) == 2);
    }
}

TEST_CASE("T-ENG-4: a placer pinned from the start: the squad gives up after give_up_s") {
    auto r = rig();
    World& w = *r->world;
    const std::uint32_t s = engineers(w);
    breach(w, s, {101, 101});
    const Trace tr = drive(w, s, 1800, [&](Tick, const Trace& so) {
        if (so.placing != kNeverTick && so.dropped == kNeverTick) pin(w, so.placer);
    });
    REQUIRE(tr.placing != kNeverTick);
    CHECK(tr.dropped == tr.placing + 900);
    CHECK(tr.placed == kNeverTick);
    CHECK(w.squadCharges(s) == 3);
    CHECK(w.squadBreach(s).state == BreachState::None);
    CHECK_FALSE(w.squads()[s].moving);
    // It took cover where it halted (a Stop's halt), the former placer too.
    CHECK(w.soldierCoverCell(tr.placer).has_value());
}

TEST_CASE("T-ENG-5: the charge outlives its squad") {
    auto r = rig();
    World& w = *r->world;
    const std::uint32_t s = engineers(w);
    breach(w, s, {101, 101});
    const Trace tr = drive(w, s, 1400, [&](Tick t, const Trace& so) {
        if (so.placed != kNeverTick && t == so.placed + 1)
            for (const auto m : w.squads()[s].members)
                WorldTestAccess::kill(w, m);
    });
    REQUIRE(tr.placed != kNeverTick);
    CHECK(tr.blast == tr.placed + 300);
    CHECK(tr.breached == tr.placed + 300);
    CHECK(tr.blastEvent.shooter == tr.placer); // the dead placer keeps the credit
    CHECK_FALSE(w.soldierAlive(tr.placer));
    CHECK(w.grid()->featureAt(50, 50) == Feature::None);
}

TEST_CASE("T-ENG-6: the blast's hit rates, suppression and lastThreat") {
    const std::uint32_t trials = 20000;
    // The blast suppresses the target every trial, so with the under-fire search (formations.md 13.4, #823)
    // he would walk off his cell: the rule is off here, as the rates are those of a man who stays where he
    // is.
    static const DataTables stayingPut = [] {
        DataTables d = makeTables(true);
        d.combat->takeCoverUnderFireRadiusCells = 0;
        return d;
    }();
    // The target 6 m north of I = (101, 101); no wall cell within 2 cells of him on the ray.
    const auto rate = [&](bool pinned) {
        auto r = rig({.data = &stayingPut});
        World& w = *r->world;
        const std::uint32_t firer = dummy(w, 0, {21, 21});
        const std::uint32_t j = dummy(w, 1, {101, 107});
        w.stepN(3); // halted: he did not move in the previous tick
        std::uint32_t hits = 0;
        for (std::uint32_t k = 0; k < trials; ++k) {
            if (pinned)
                pin(w, j);
            else
                calm(w, j);
            WorldTestAccess::setCharge(w, {50, 50}, firer);
            w.step();
            for (const CombatEvent& e : w.events())
                hits += e.type == CombatEventType::Hit && e.target == j && e.shooter == firer &&
                        e.weapon == weapon("breach_charge");
        }
        return double(hits) / trials;
    };
    CHECK(std::abs(rate(false) - 2.0 / 6 * 0.6) < 0.01); // halted: 0.200
    CHECK(std::abs(rate(true) - 2.0 / 6 * 0.35) < 0.01); // pinned: 0.117

    SUBCASE("suppression 10 x (1 - 6/25) = 7.6 with lastThreat = I") {
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t firer = dummy(w, 0, {21, 21});
        const std::uint32_t j = dummy(w, 1, {101, 107});
        w.stepN(3);
        WorldTestAccess::setCharge(w, {50, 50}, firer);
        w.step();
        CHECK(w.soldierSuppression(j) == doctest::Approx(7.6));
        REQUIRE(w.soldierLastThreat(j).has_value());
        CHECK(*w.soldierLastThreat(j) == Vec2{101, 101});
        CHECK(w.soldierSuppression(firer) == 0); // far outside supp_radius_m
    }
    SUBCASE("d = 16: beyond outer_m, no draw") {
        auto a = rig(), b = rig();
        std::uint32_t firer = 0, j = 0;
        for (Rig* r : {a.get(), b.get()}) {
            firer = dummy(*r->world, 0, {21, 21});
            j = dummy(*r->world, 1, {101, 117});
            r->world->stepN(3);
        }
        WorldTestAccess::setCharge(*a->world, {50, 50}, firer);
        a->world->step();
        b->world->step(); // the control: nothing queued
        CHECK(count(*a->world, CombatEventType::Impact) == 1);
        CHECK(count(*a->world, CombatEventType::Hit) == 0);
        const Rng ra = WorldTestAccess::rng(*a->world), rb = WorldTestAccess::rng(*b->world);
        CHECK(std::equal(ra.state(), ra.state() + 4, rb.state()));
        CHECK(a->world->soldierSuppression(j) == doctest::Approx(10.0 * (1 - 16.0 / 25)));
    }
}

TEST_CASE("T-ENG-7: sight and cover through a gap in a hedge") {
    auto r = rig({.dress = [](GameplayGrid& g) { line(g, 40, 60, 50, Feature::Hedge); }});
    World& w = *r->world;
    const std::uint32_t firer = dummy(w, 0, {21, 21});
    const CellXY south{50, 35}, north{50, 65}; // (101, 70) and (101, 130)
    CHECK(losOpacity(w.grid(), rules(), south, north) >= Scalar(1));
    CHECK(coverAgainst(w.grid(), rules(), {50, 51}, south, true).cover == CoverClass::Light);
    WorldTestAccess::setCharge(w, {50, 50}, firer);
    w.step();
    REQUIRE(count(w, CombatEventType::Breached) == 1);
    CHECK(losOpacity(w.grid(), rules(), south, north) == Scalar(0));
    CHECK(losOpacity(w.grid(), rules(), {47, 35}, {47, 65}) >= Scalar(1)); // (47, 50) is still hedge
    CHECK(coverAgainst(w.grid(), rules(), {50, 51}, south, true).cover == CoverClass::None);
    // hedge on open: foot 77 -> 19, wheeled impassable -> 26, tracked 45 -> 22
    CHECK(w.grid()->costAt(50, 50, Mobility::Foot) == 19);
    CHECK(w.grid()->costAt(50, 50, Mobility::Wheeled) == 26);
    CHECK(w.grid()->costAt(50, 50, Mobility::Tracked) == 22);
    CHECK(w.grid()->costAt(47, 50, Mobility::Foot) == 77);
    CHECK(w.grid()->costAt(47, 50, Mobility::Wheeled) == kImpassable);
    CHECK(w.grid()->costAt(47, 50, Mobility::Tracked) == 45);
}

TEST_CASE("T-ENG-8: wheels through the gap") {
    auto r = rig({.dress = [](GameplayGrid& g) { line(g, 0, 127, 50, Feature::Wall); }});
    World& w = *r->world;
    const std::uint32_t firer = dummy(w, 0, {21, 21});
    const std::uint32_t ltv = spawn(w, 0, "adc_ltv", {101, 70});
    const std::uint32_t k = w.squads()[ltv].members[0];
    const auto failed = [&](std::uint32_t ticks) {
        for (std::uint32_t n = 0; n < ticks; ++n) {
            w.step();
            for (const CombatEvent& e : w.events())
                if (e.type == CombatEventType::MoveFailed && e.squad == ltv) return true;
        }
        return false;
    };
    w.submit(order(CommandType::Move, ltv, {101, 130}, w.tick()));
    REQUIRE(failed(40)); // the wall spans the map: no way round for wheels
    WorldTestAccess::setCharge(w, {50, 50}, firer);
    w.step(); // tick t: the blast and the gap
    REQUIRE(count(w, CombatEventType::Breached) == 1);
    w.submit(order(CommandType::Move, ltv, {101, 130}, w.tick())); // tick t + 1
    CHECK_FALSE(failed(40));                                       // the pathfinder saw the gap
    CHECK_FALSE(w.squadPath(ltv).empty());
    // It drives through the gap: the row of the wall is crossed on a gap cell.
    bool crossed = false;
    for (int n = 0; n < 1200 && w.soldierPosition(k).y < 110; ++n) {
        w.step();
        const CellXY c = cellOf(w.soldierPosition(k));
        if (c.y == 50) {
            crossed = true;
            CHECK(w.isBreachedCell(c));
        }
    }
    CHECK(crossed);
    CHECK(w.soldierPosition(k).y >= 110);
}

TEST_CASE("T-ENG-9: the gap's shape") {
    SUBCASE("the end of a wall: 2 cells") {
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t firer = dummy(w, 0, {21, 21});
        WorldTestAccess::setCharge(w, {55, 50}, firer);
        w.step();
        REQUIRE(w.breaches().size() == 1);
        CHECK(w.breaches()[0] == BreachGap{{55, 50}, {{54, 50}, {55, 50}}});
        CHECK(find(w, CombatEventType::Breached)->cells == 2);
    }
    SUBCASE("an L: 4 cells; a second charge on the gap: the blast, no Breached, no change") {
        auto r = rig({.dress = [](GameplayGrid& g) {
            wall(g);
            for (std::uint32_t y = 51; y <= 55; ++y)
                g.setFeature(50, y, Feature::Wall);
        }});
        World& w = *r->world;
        const std::uint32_t firer = dummy(w, 0, {21, 21});
        WorldTestAccess::setCharge(w, {50, 50}, firer);
        w.step();
        REQUIRE(w.breaches().size() == 1);
        CHECK(w.breaches()[0] == BreachGap{{50, 50}, {{49, 50}, {50, 50}, {51, 50}, {50, 51}}});
        CHECK(w.grid()->featureAt(50, 52) == Feature::Wall);
        const std::uint64_t gridBefore = w.grid()->contentHash();
        WorldTestAccess::setCharge(w, {50, 50}, firer);
        w.step();
        CHECK(count(w, CombatEventType::Impact) == 1);
        CHECK(count(w, CombatEventType::Breached) == 0);
        CHECK(w.breaches().size() == 1);
        CHECK(w.grid()->contentHash() == gridBefore);
    }
    SUBCASE("two charges on one tick: list order, the second takes what is left") {
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t firer = dummy(w, 0, {21, 21});
        WorldTestAccess::setCharge(w, {50, 50}, firer);
        WorldTestAccess::setCharge(w, {51, 50}, firer);
        w.step();
        REQUIRE(w.breaches().size() == 2);
        CHECK(w.breaches()[0] == BreachGap{{50, 50}, {{49, 50}, {50, 50}, {51, 50}}});
        CHECK(w.breaches()[1] == BreachGap{{51, 50}, {{52, 50}}});
        CHECK(count(w, CombatEventType::Impact) == 2);
    }
    SUBCASE("the gap opens after the apply step and the building damage step (10 step 6)") {
        // One tick, two charges: one on a wall (row 40), one on B0. Eight one-hit-point men stand on the wall
        // charge. The tick's events: Kill and BuildingDamaged before Breached.
        auto r =
            rig({.dress = [](GameplayGrid& g) { line(g, 45, 55, 40, Feature::Wall); }, .building = true});
        World& w = *r->world;
        const std::uint32_t firer = dummy(w, 0, {21, 21});
        w.submit({.tick = w.tick(),
                  .player = 1,
                  .type = CommandType::SpawnSquad,
                  .target = {101, 83},
                  .count = 8});
        w.stepN(3);
        std::size_t kill = 0, damaged = 0, breached = 0;
        for (int k = 0; k < 40 && !(kill && breached); ++k) { // a fresh wall cell each time, until a man dies
            const std::int32_t x = 46 + k % 9;                // 46 .. 54
            if (w.isBreachedCell({x, 40})) continue;
            WorldTestAccess::setCharge(w, {x, 40}, firer);
            WorldTestAccess::setCharge(w, {55, 55}, firer);
            w.step();
            kill = damaged = breached = 0;
            for (std::size_t e = 0; e < w.events().size(); ++e) {
                const CombatEventType type = w.events()[e].type;
                if (type == CombatEventType::Kill && !kill) kill = e + 1;
                if (type == CombatEventType::BuildingDamaged) damaged = e + 1;
                if (type == CombatEventType::Breached) breached = e + 1;
            }
            if (damaged && breached) CHECK(damaged < breached);
        }
        REQUIRE(kill);
        REQUIRE(breached);
        CHECK(kill < breached);
    }
    SUBCASE("the map edge clips the gap") {
        auto r = rig({.dress = [](GameplayGrid& g) { line(g, 0, 3, 50, Feature::Hedge); }});
        World& w = *r->world;
        const std::uint32_t firer = dummy(w, 0, {21, 21});
        WorldTestAccess::setCharge(w, {0, 50}, firer);
        w.step();
        REQUIRE(w.breaches().size() == 1);
        CHECK(w.breaches()[0] == BreachGap{{0, 50}, {{0, 50}, {1, 50}}});
    }
}

TEST_CASE("T-ENG-10: a charge on a building") {
    SUBCASE("the order, the blast, 60 points (matrix), no gap") {
        // A wall cell diagonal to A = (55, 55): a charge on a wall there would take it; one on a house
        // blows no gap, so it stands.
        auto r = rig({.dress = [](GameplayGrid& g) { g.setFeature(54, 56, Feature::Wall); },
                      .building = true,
                      .data = &buildingTables()});
        World& w = *r->world;
        const std::uint32_t man = dummy(w, 1, {111, 111});
        WorldTestAccess::takeSlot(w, man, 0, {55, 55}, 1);
        const std::uint32_t s = engineers(w, {111, 140});
        w.submit({.tick = w.tick(),
                  .player = 0,
                  .type = CommandType::SetFireMode,
                  .squad = s,
                  .fireMode = FireMode::HoldFire});
        breach(w, s, {111, 111});
        w.step();
        REQUIRE(w.squadBreach(s).state == BreachState::Approaching);
        CHECK(w.squadBreach(s).aim == CellXY{55, 55});
        CHECK(w.squadBreach(s).placing == CellXY{55, 56});
        CHECK(w.squads()[s].breachS == Vec2{111, 133});
        const std::uint64_t gridBefore = w.grid()->contentHash();
        std::vector<std::pair<std::uint32_t, std::int32_t>> damaged;
        Tick damagedAt = kNeverTick;
        const Trace tr = drive(w, s, 1500, [&](Tick t, const Trace&) {
            for (const CombatEvent& e : w.events())
                if (e.type == CombatEventType::BuildingDamaged) {
                    damaged.emplace_back(e.building, e.buildingState);
                    damagedAt = t - 1;
                }
        });
        REQUIRE(tr.blast != kNeverTick);
        CHECK(tr.blastEvent.at == Vec2{111, 111});
        CHECK(tr.breached == kNeverTick);
        CHECK(w.breaches().empty());
        CHECK(w.grid()->contentHash() == gridBefore);
        CHECK(w.buildingDamage(0) == 60); // destruction.md 3.2: breach_charge.building 60 (was 30 in #448)
        CHECK(w.buildingState(0) == 2);
        CHECK(damaged == std::vector<std::pair<std::uint32_t, std::int32_t>>{{0, 2}});
        CHECK(damagedAt == tr.blast);
        REQUIRE(w.charges().empty());
        // A second charge (hook): D 120 = SP, state 4 (state 3 skipped, destruction.md 8.5).
        WorldTestAccess::setCharge(w, {55, 55}, tr.placer);
        w.step();
        CHECK(w.buildingDamage(0) == 120);
        CHECK(w.buildingState(0) == 4);
    }
    SUBCASE("a corner: the placing cell nearest the centroid's cell") {
        auto r = rig({.dress = nullptr, .building = true});
        World& w = *r->world;
        const std::uint32_t s = engineers(w, {111, 140});
        breach(w, s, {101, 101});
        w.step();
        CHECK(w.squadBreach(s).aim == CellXY{50, 50});
        CHECK(w.squadBreach(s).placing == CellXY{49, 50});
    }
    SUBCASE("a click inside the house goes to the nearest facade cell") {
        auto r = rig({.dress = nullptr, .building = true});
        World& w = *r->world;
        const std::uint32_t s = engineers(w, {111, 140});
        breach(w, s, {111, 107}); // cell (55, 53), interior: 2 rows from the north face, 3 from the south
        w.step();
        CHECK(w.squadBreach(s).aim == CellXY{55, 55});
        CHECK(w.squadBreach(s).placing == CellXY{55, 56});
    }
    SUBCASE("a charge on a house ruined before the blast: the blast, no points, no gap") {
        auto r = rig({.dress = nullptr, .building = true});
        World& w = *r->world;
        const std::uint32_t firer = dummy(w, 0, {21, 21});
        WorldTestAccess::addBuildingDamage(w, 0, 120, firer, weapon("mortar_81"));
        w.step();
        REQUIRE(w.buildingState(0) == 4);
        CHECK(w.buildingDamage(0) == 120);
        WorldTestAccess::setCharge(w, {55, 55}, firer); // a ruin still owns its cells: the charge is b 0's
        REQUIRE(w.charges().back().building == 0);
        w.step();
        CHECK(count(w, CombatEventType::Impact) == 1);
        CHECK(count(w, CombatEventType::Breached) == 0);
        CHECK(w.buildingDamage(0) == 120);
        CHECK(w.grid()->featureAt(55, 55) == Feature::Ruin);
    }
    SUBCASE("the man inside, at d = 0: hit with 0.6 (he_inside of an intact house)") {
        const std::uint32_t trials = 20000;
        auto g = GameplayGrid::create(128, 128);
        REQUIRE(g);
        const std::vector<MapBuilding> buildings{b0()};
        for (const CellXY c : polygonCells(buildings[0].polygon, 128))
            g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
        g->rebuildCosts(tables().terrain);
        std::uint32_t hits = 0;
        for (std::uint32_t k = 0; k < trials; ++k) { // a fresh house each time: every charge damages it
            World w({.seed = k, .data = &tables(), .grid = &*g, .buildings = &buildings});
            const std::uint32_t firer = dummy(w, 0, {21, 21});
            const std::uint32_t man = dummy(w, 1, {111, 111});
            WorldTestAccess::takeSlot(w, man, 0, {55, 55}, 1);
            WorldTestAccess::setCharge(w, {55, 55}, firer);
            w.step();
            for (const CombatEvent& e : w.events())
                hits += e.type == CombatEventType::Hit && e.target == man;
        }
        CHECK(std::abs(double(hits) / trials - 0.6) < 0.01);
    }
}

TEST_CASE("T-ENG-11: the charge carrier fires the unit's first weapon") {
    const auto shotsOfLast = [](const DataTables& data, std::uint32_t& carried) {
        World w({.seed = 3, .data = &data});
        w.submit({.tick = 0,
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = {100, 100},
                  .unitType = *data.unitIndex("adc_combat_engineers")});
        w.submit({.tick = 0,
                  .player = 1,
                  .type = CommandType::SpawnSquad,
                  .target = {100, 150},
                  .unitType = *data.unitIndex("test_dummy")});
        w.step();
        const std::uint32_t last = w.squads()[0].members.back();
        carried = w.soldierWeapon(last);
        std::uint32_t shots = 0;
        for (int k = 0; k < 400; ++k) {
            w.step();
            for (const CombatEvent& e : w.events())
                if (e.type == CombatEventType::Shot && e.shooter == last) {
                    ++shots;
                    CHECK(e.weapon == *data.weaponIndex("rifle_556"));
                }
        }
        return shots;
    };
    std::uint32_t carried = kNoWeapon;
    CHECK(shotsOfLast(tables(), carried) > 0);
    CHECK(carried == weapon("rifle_556"));
    // Without the breach block (the data before #448) he carries the charge and never fires: the first-weapon
    // rule as it was.
    CHECK(shotsOfLast(noBreachTables(), carried) == 0);
    CHECK(carried == weapon("breach_charge"));
}

TEST_CASE("T-ENG-12: determinism, saves and replay") {
    struct Run {
        std::unique_ptr<Rig> rig;
        std::uint32_t squad = 0;
    };
    const auto start = [] {
        Run r{rig(), 0};
        World& w = *r.rig->world;
        w.submit({.tick = 0,
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = {101, 70},
                  .unitType = unit("adc_combat_engineers")});
        w.submit({.tick = 0,
                  .player = 1,
                  .type = CommandType::SpawnSquad,
                  .target = {101, 131},
                  .unitType = unit("edp_rifle_squad"),
                  .heading = {0, -1}});
        w.submit({.tick = 1,
                  .player = 1,
                  .type = CommandType::SetFireMode,
                  .squad = 1,
                  .fireMode = FireMode::HoldFire});
        w.submit({.tick = 1, .player = 0, .type = CommandType::Breach, .squad = 0, .target = {101, 101}});
        return r;
    };
    Run probe = start(); // finds the ticks; the runs below all stop at `end`
    const Trace tr = drive(*probe.rig->world, 0, 1500);
    REQUIRE(tr.placed != kNeverTick);
    REQUIRE(tr.breached == tr.placed + 300);
    const Tick end = tr.breached + 200;
    REQUIRE(end < 1500);
    Run a = start();
    World& w = *a.rig->world;
    while (w.tick() < end)
        w.step();
    const std::uint64_t hash = w.stateHash();
    CHECK(w.breaches().size() == 1);

    Run b = start();
    std::vector<std::uint8_t> fused, gapped; // between ChargePlaced and the blast; after the gap
    while (b.rig->world->tick() < end) {
        if (b.rig->world->tick() == tr.placed + 50) fused = b.rig->world->saveSnapshot();
        if (b.rig->world->tick() == tr.breached + 20) gapped = b.rig->world->saveSnapshot();
        b.rig->world->step();
    }
    CHECK(b.rig->world->stateHash() == hash);

    for (const auto* bytes : {&fused, &gapped}) {
        auto fresh = rig(); // the map as built: the load re-applies the gap to the World's own grid
        std::optional<World> loaded = World::loadSnapshot(*bytes, fresh->config);
        REQUIRE(loaded);
        const bool afterGap = bytes == &gapped;
        CHECK(loaded->charges().size() == (afterGap ? 0u : 1u));
        CHECK(loaded->breaches().size() == (afterGap ? 1u : 0u));
        CHECK(loaded->isBreachedCell({50, 50}) == afterGap);
        CHECK(loaded->grid()->featureAt(50, 50) == (afterGap ? Feature::None : Feature::Wall));
        CHECK(loaded->grid()->costAt(50, 50, Mobility::Wheeled) == (afterGap ? 26 : kImpassable));
        Run c = start(); // the live run at the save's tick
        while (c.rig->world->tick() < loaded->tick())
            c.rig->world->step();
        CHECK(loaded->squads() == c.rig->world->squads());
        CHECK(loaded->stateHash() == c.rig->world->stateHash());
        CHECK(loaded->saveSnapshot() == *bytes);
        while (loaded->tick() < end)
            loaded->step();
        CHECK(loaded->stateHash() == hash);
        CHECK(fresh->grid.featureAt(50, 50) == Feature::Wall);
    }

    auto fresh = rig();
    const World replayed = World::fromReplay(w.replay(), end, fresh->config);
    CHECK(replayed.stateHash() == hash);
    CHECK(replayed.breaches() == w.breaches());
}

TEST_CASE(
    "breach: a snapshot whose gap is not on a wall or hedge, or whose placer is not a member, is refused") {
    auto r = rig();
    World& w = *r->world;
    const std::uint32_t firer = dummy(w, 0, {21, 21});
    WorldTestAccess::setCharge(w, {50, 50}, firer);
    w.step();
    REQUIRE(w.breaches().size() == 1);
    const std::vector<std::uint8_t> bytes = w.saveSnapshot();
    REQUIRE(World::loadSnapshot(bytes, r->config));
    // The same save against a map with no wall there: the grid hash already differs.
    auto bare = rig({.dress = nullptr});
    CHECK_FALSE(World::loadSnapshot(bytes, bare->config));
    // Without the breach rules: another data hash.
    auto off = rig({.data = &noBreachTables()});
    CHECK_FALSE(World::loadSnapshot(bytes, off->config));
    // A gap cell moved onto open ground (the cell (49, 50) -> (49, 60)): find its bytes and patch them.
    std::vector<std::uint8_t> bad = bytes;
    const std::array<std::uint8_t, 8> cell{49, 0, 0, 0, 50, 0, 0, 0};
    const auto at = std::find_end(bad.begin(), bad.end(), cell.begin(), cell.end());
    REQUIRE(at != bad.end());
    *(at + 4) = 60;
    CHECK_FALSE(World::loadSnapshot(bad, r->config));
}

TEST_CASE("breach: state joins the hash with the breach rules only") {
    const auto hashes = [](const DataTables& data) {
        auto r = rig({.data = &data});
        World& w = *r->world;
        w.submit({.tick = 0,
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = {101, 70},
                  .unitType = *data.unitIndex("adc_rifle_squad")});
        w.step();
        const std::uint64_t before = w.stateHash();
        WorldTestAccess::setBreachCharges(w, 0, 2);
        return std::pair{before, w.stateHash()};
    };
    const auto on = hashes(tables()), off = hashes(noBreachTables());
    CHECK(on.first != on.second);
    CHECK(off.first == off.second);
    CHECK(on.first != off.first); // the data hash
    // A charge in the list and a gap both move the hash.
    auto r = rig();
    World& w = *r->world;
    const std::uint32_t firer = dummy(w, 0, {21, 21});
    auto twin = rig();
    dummy(*twin->world, 0, {21, 21});
    REQUIRE(w.stateHash() == twin->world->stateHash());
    WorldTestAccess::setCharge(w, {70, 70}, firer); // open ground far from everyone: a blast, nothing else
    CHECK(w.stateHash() != twin->world->stateHash());
    w.step();
    twin->world->step();
    CHECK(w.stateHash() == twin->world->stateHash()); // the charge is gone, no gap, nobody near, no draw
    WorldTestAccess::setCharge(w, {50, 50}, firer);
    w.step();
    twin->world->step();
    CHECK(w.breaches().size() == 1);
    CHECK(w.stateHash() != twin->world->stateHash());
}

TEST_CASE("breach: without the block there are no engineer squads and the grid is shared as before") {
    // Nor hulks (#1335, wrecks.md 7): with that block enabled every World owns its grid. A copy of the tables
    // (the rules by value), so the shared ones keep the block.
    DataTables noHulks = noBreachTables();
    noHulks.combat->hulks.enabled = false;
    REQUIRE(noBreachTables().combat->hulks.enabled);
    auto r = rig({.data = &noHulks});
    World& w = *r->world;
    const std::uint32_t s = spawn(w, 0, "adc_combat_engineers", {101, 70});
    CHECK(w.squadCharges(s) == 0);
    CHECK(w.squadBreach(s).placeTicks == 0);
    CHECK(w.grid() == &r->grid); // no buildings, no breach rules: no copy
    breach(w, s, {101, 101});
    w.step();
    CHECK(dropped(w, s));
    auto own = rig();
    CHECK(own->world->grid() != &own->grid);
}

TEST_CASE("breach: orders to a squad with a breach state (engineers.md 4.1)") {
    // Each case: an accepted Breach, the order on the next tick, then the state.
    struct Case {
        const char* name;
        Command cmd;
        bool cancels;
    };
    const std::vector<Case> cases{
        {"Move", {.type = CommandType::Move, .target = {101, 60}}, true},
        {"FallBack", {.type = CommandType::FallBack}, true},
        {"Stop", {.type = CommandType::Stop}, true},
        {"Face", {.type = CommandType::Face, .target = {150, 70}}, true},
        {"Garrison (refused: no building there)", {.type = CommandType::Garrison, .target = {101, 60}}, true},
        {"Mount (refused: no carrier)", {.type = CommandType::Mount, .targetSquad = 99}, true},
        {"Breach (refused: open ground)", {.type = CommandType::Breach, .target = {101, 81}}, true},
        {"Move with a pace out of range (ignored)",
         {.type = CommandType::Move, .target = {101, 60}, .pace = static_cast<MovePace>(9)},
         false},
        {"SetFireMode", {.type = CommandType::SetFireMode, .fireMode = FireMode::HoldFire}, false},
        {"Engage (refused: no such squad)", {.type = CommandType::Engage, .targetSquad = 99}, false},
        {"Smoke", {.type = CommandType::Smoke, .target = {101, 90}}, false},
        {"Dismount (refused: not mounted)", {.type = CommandType::Dismount}, false},
        {"FireMission (refused: no tube)", {.type = CommandType::FireMission, .target = {101, 200}}, false},
    };
    for (const Case& c : cases) {
        CAPTURE(c.name);
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t s = engineers(w);
        breach(w, s, {101, 101});
        w.stepN(5);
        REQUIRE(w.squadBreach(s).state == BreachState::Approaching);
        Command cmd = c.cmd;
        cmd.tick = w.tick();
        cmd.player = 0;
        cmd.squad = s;
        w.submit(cmd);
        w.step();
        CHECK((w.squadBreach(s).state == BreachState::None) == c.cancels);
        // 4.1: cancelling makes no event; only the refused new Breach reports itself.
        CHECK(dropped(w, s, CommandType::Breach) == (c.cmd.type == CommandType::Breach));
        CHECK(w.squadCharges(s) == 3);
    }
    SUBCASE("a new Breach replaces the old one: its progress is lost") {
        auto r = rig({.dress = [](GameplayGrid& g) {
            wall(g);
            line(g, 45, 55, 20, Feature::Wall);
        }});
        World& w = *r->world;
        const std::uint32_t s = engineers(w);
        breach(w, s, {101, 101});
        const Trace tr = drive(w, s, 2600, [&](Tick t, const Trace& so) {
            if (so.placing != kNeverTick && t == so.placing + 100) breach(w, s, {101, 41});
            if (so.placing != kNeverTick && t == so.placing + 101) {
                CHECK(w.squadBreach(s).state == BreachState::Approaching);
                CHECK(w.squadBreach(s).aim == CellXY{50, 20});
                CHECK(w.squadBreach(s).placing == CellXY{50, 21}); // the squad is north of this wall
                CHECK(w.squadBreach(s).progress == 0);
            }
        });
        REQUIRE(tr.placed != kNeverTick);
        CHECK(tr.placedEvent.cell == CellXY{50, 20});
        CHECK(tr.breachedEvent.cell == CellXY{50, 20});
        CHECK(w.squadCharges(s) == 2);
        CHECK(w.grid()->featureAt(50, 50) == Feature::Wall);
    }
    SUBCASE("an accepted Breach cancels a garrison approach, and a Garrison cancels a breach") {
        auto r = rig({.dress = nullptr, .building = true});
        World& w = *r->world;
        const std::uint32_t s = engineers(w, {111, 140});
        w.submit(order(CommandType::Garrison, s, {111, 111}, w.tick()));
        w.stepN(3);
        REQUIRE(w.squadGarrison(s).state == GarrisonState::Approaching);
        breach(w, s, {111, 111});
        w.step();
        CHECK(w.squadGarrison(s).state == GarrisonState::None);
        CHECK(w.squadBreach(s).state == BreachState::Approaching);
        CHECK_FALSE(dropped(w, s, CommandType::Garrison));
        w.submit(order(CommandType::Garrison, s, {111, 111}, w.tick()));
        w.step();
        CHECK(w.squadBreach(s).state == BreachState::None);
        CHECK(w.squadGarrison(s).state == GarrisonState::Approaching);
    }
}

TEST_CASE("breach: a failed path, a contact halt and breaking end the breach") {
    SUBCASE("no way to P: OrderDropped (Breach) with the MoveFailed, state None, no charge spent") {
        // A wall cell in a pocket closed by impassable cells (the building feature, no building): its only
        // free neighbour is inside the pocket.
        auto r = rig({.dress = [](GameplayGrid& g) {
            for (std::uint32_t y = 48; y <= 52; ++y)
                for (std::uint32_t x = 48; x <= 52; ++x)
                    if (x == 48 || x == 52 || y == 48 || y == 52) g.setFeature(x, y, Feature::Building);
            g.setFeature(50, 50, Feature::Wall);
        }});
        World& w = *r->world;
        const std::uint32_t s = engineers(w);
        breach(w, s, {101, 101});
        bool failed = false, droppedBreach = false;
        for (int k = 0; k < 60 && !failed; ++k) {
            w.step();
            failed = count(w, CombatEventType::MoveFailed) > 0;
            droppedBreach = dropped(w, s);
            if (!failed) CHECK(w.squadBreach(s).state == BreachState::Approaching);
        }
        REQUIRE(failed);
        CHECK(droppedBreach);
        CHECK(w.squadBreach(s).state == BreachState::None);
        CHECK(w.squadCharges(s) == 3);
    }
    SUBCASE("a careful approach that halts on contact drops the breach") {
        auto r = rig();
        World& w = *r->world;
        w.submit({.tick = 0,
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = {101, 70},
                  .unitType = unit("adc_combat_engineers")});
        w.submit({.tick = 0,
                  .player = 1,
                  .type = CommandType::SpawnSquad,
                  .target = {101, 130},
                  .unitType = unit("test_dummy"),
                  .heading = {0, -1}});
        w.submit({.tick = 1,
                  .player = 0,
                  .type = CommandType::Breach,
                  .squad = 0,
                  .target = {101, 101},
                  .pace = MovePace::Careful});
        bool halted = false;
        for (int k = 0; k < 200 && !halted; ++k) {
            w.step();
            halted = count(w, CombatEventType::ContactHalt) > 0;
            if (halted) CHECK(dropped(w, 0));
        }
        REQUIRE(halted);
        CHECK(w.squadBreach(0).state == BreachState::None);
        CHECK(w.squadCharges(0) == 3);
    }
    SUBCASE("breaking while Placing cancels it for good: no event, no restart after the rally") {
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t s = engineers(w);
        breach(w, s, {101, 101});
        bool broke = false;
        const Trace tr = drive(w, s, 3000, [&](Tick t, const Trace& so) {
            if (so.placing != kNeverTick && t == so.placing + 50)
                for (const auto m : w.squads()[s].members)
                    WorldTestAccess::setSuppression(w, m, 100, SuppressionState::Pinned, t, std::nullopt);
            if (so.placing != kNeverTick && t == so.placing + 51) {
                broke = w.squads()[s].broken;
                CHECK(w.squadBreach(s).state == BreachState::None);
            }
        });
        REQUIRE(tr.placing != kNeverTick);
        CHECK(broke);
        CHECK_FALSE(w.squads()[s].broken); // rallied by the end
        CHECK(tr.dropped == kNeverTick);
        CHECK(tr.placed == kNeverTick);
        CHECK(w.squadBreach(s).state == BreachState::None);
        CHECK(w.squadCharges(s) == 3);
    }
}

TEST_CASE("breach: the placer is no cover seeker and does not hold the squad's move open") {
    auto r = rig();
    World& w = *r->world;
    const std::uint32_t s = engineers(w);
    breach(w, s, {101, 101});
    Tick haltedAt = kNeverTick;
    const Trace tr = drive(w, s, 1400, [&](Tick t, const Trace& so) {
        if (so.placing == kNeverTick || so.placed != kNeverTick) return;
        if (haltedAt == kNeverTick && !w.squads()[s].moving) haltedAt = t;
        CHECK_FALSE(w.soldierCoverCell(so.placer).has_value());
        if (t > so.placing + 100) CHECK(within(w, so.placer, kP, kReach));
    });
    REQUIRE(tr.placed != kNeverTick);
    REQUIRE(haltedAt != kNeverTick);
    CHECK(haltedAt < tr.placed); // the rest halted (and took cover) while he worked
}

TEST_CASE("breach: a placer who is not the leader walks at walk_mps and does not hold the move open") {
    // A fast approach. On the first Placing tick the leader (the placer) is killed and the last member is
    // put 2.4 m south of P's centre: within reach, so he is the new placer, and not the new leader (the
    // lowest living index), whose squad is still on its way.
    auto r = rig();
    World& w = *r->world;
    const std::uint32_t s = engineers(w);
    breach(w, s, {101, 101}, MovePace::Fast);
    while (w.squadBreach(s).state != BreachState::Placing && w.tick() < 1400)
        w.step();
    REQUIRE(w.squadBreach(s).state == BreachState::Placing);
    const Squad& q = w.squads()[s];
    const std::uint32_t leader = q.leader, last = q.members.back();
    REQUIRE(q.breachPlacer == leader);
    REQUIRE(q.moving);
    const Vec2 hold{101, Scalar(96.6)};
    WorldTestAccess::place(w, last, hold);
    WorldTestAccess::kill(w, leader);
    w.step(); // the new leader asks for a path (everyone holds); the breach step picks the man within reach
    REQUIRE(q.breachPlacer == last);
    REQUIRE(q.leader != last);
    REQUIRE(q.moving);
    CHECK(q.pace == MovePace::Fast);
    CHECK(w.soldierPosition(last) == hold);
    // One tick's walk toward P: walk_mps x 1 tick = 0.11 m, not the squad's fast pace (x 1.5).
    w.step();
    REQUIRE(q.moving);
    CHECK(length(w.soldierPosition(last) - hold) == doctest::Approx(2.2 / 20).epsilon(0.001));
    // Held 2.4 m short of P (his position put back every tick; his goal stays P's centre, so he is never at
    // it) and pinned (so he places nothing): the rest still arrive and halt.
    bool halted = false;
    for (int k = 0; k < 500 && !halted; ++k) {
        WorldTestAccess::setPosition(w, last, hold);
        pin(w, last);
        w.step();
        CHECK(w.soldierGoal(last) == kP);
        halted = !q.moving;
    }
    CHECK(halted);
    CHECK(q.breachState == BreachState::Placing);
    CHECK(q.breachPlacer == last);
}

TEST_CASE("breach: the placer is the first member within reach in member order, not the nearest") {
    auto r = rig();
    World& w = *r->world;
    const std::uint32_t s = engineers(w);
    breach(w, s, {101, 101});
    w.step();
    REQUIRE(w.squadBreach(s).state == BreachState::Approaching);
    const std::vector<std::uint32_t>& members = w.squads()[s].members;
    WorldTestAccess::place(w, members[3], {101, 97});   // 2 m from P's centre: within reach
    WorldTestAccess::place(w, members[5], {101, 98.5}); // 0.5 m: nearer, later in member order
    w.step();
    REQUIRE(w.squadBreach(s).state == BreachState::Placing);
    CHECK(w.squads()[s].breachPlacer == members[3]);
    CHECK(w.squadBreach(s).progress == 1); // he works on the tick he starts (14.5)
}

TEST_CASE("breach: a kill by the blast names the charge, not the placer's rifle") {
    auto r = rig();
    World& w = *r->world;
    const std::uint32_t s = engineers(w, {21, 21});
    const std::uint32_t firer = w.squads()[s].members[0];
    REQUIRE(w.soldierWeapon(firer) == weapon("rifle_556"));
    w.submit({.tick = w.tick(),
              .player = 0,
              .type = CommandType::SetFireMode,
              .squad = s,
              .fireMode = FireMode::HoldFire}); // so the only kills are the blast's
    // Eight generic one-hit-point soldiers on the charge.
    w.submit(
        {.tick = w.tick(), .player = 1, .type = CommandType::SpawnSquad, .target = {101, 103}, .count = 8});
    w.step();
    w.stepN(2);
    // The first charge has the wall as their cover (its own cell is on every ray to it); later ones do not.
    std::uint32_t kills = 0;
    for (int k = 0; k < 20 && kills == 0; ++k) {
        WorldTestAccess::setCharge(w, {50, 50}, firer);
        w.step();
        for (const CombatEvent& e : w.events())
            if (e.type == CombatEventType::Kill) {
                ++kills;
                CHECK(e.shooter == firer);
                CHECK(e.weapon == weapon("breach_charge"));
            }
    }
    CHECK(kills > 0);
}

TEST_CASE("breach: a wedge uses a vertical cut in both directions and spreads out beyond it") {
    auto r = rig({.dress = [](GameplayGrid& g) {
        for (std::uint32_t y = 0; y < g.height(); ++y)
            g.setFeature(50, y, Feature::Wall);
    }});
    World& w = *r->world;
    const auto s = engineers(w, {135, 101});
    breach(w, s, {101, 101});
    w.stepN(1400);
    REQUIRE(w.breaches().size() == 1);
    for (int sign : {-1, 1}) {
        CAPTURE(sign);
        const Vec2 end{101 + Scalar(sign) * 34, 101};
        w.submit(order(CommandType::Move, s, end, w.tick(), MovePace::Fast));
        unsigned misses = 0;
        for (int t = 0; t < 900; ++t) {
            w.step();
            for (auto m : w.squads()[s].members) {
                const CellXY cell = cellOf(w.soldierPosition(m));
                if (cell.x == 50 && !w.isBreachedCell(cell)) ++misses;
            }
            if (!w.squads()[s].moving) break;
        }
        CHECK(misses == 0);
        CHECK_FALSE(w.squads()[s].moving);
        bool fannedOut = false;
        for (auto m : w.squads()[s].members) {
            const Vec2 p = w.soldierPosition(m);
            CHECK((p.x - 101) * sign > 0);
            if (p.y < 97 || p.y > 105) fannedOut = true;
        }
        CHECK(fannedOut);
    }
}

TEST_CASE("breach: a rear rank can stay on the approach side and an elbow is not a straight cut") {
    bool corner = false;
    SUBCASE("short order") {}
    SUBCASE("elbow") {
        corner = true;
    }
    auto r = rig({.dress = [corner](GameplayGrid& g) {
        for (std::uint32_t x = 0; x < g.width(); ++x)
            g.setFeature(x, 50, Feature::Wall);
        if (corner) g.setFeature(51, 51, Feature::Wall);
    }});
    World& w = *r->world;
    const auto s = engineers(w);
    breach(w, s, {101, 101});
    w.stepN(1400);
    REQUIRE(w.breaches().size() == 1);
    REQUIRE(w.breaches().front().cells.size() == (corner ? 4 : 3));
    const Vec2 end{101, corner ? 135.f : 107.f};
    w.submit(order(CommandType::Move, s, end, w.tick(), MovePace::Fast));
    bool wide = false;
    for (int t = 0; t < 900; ++t) {
        w.step();
        for (auto m : w.squads()[s].members) {
            const CellXY c = cellOf(w.soldierPosition(m));
            if (c.y == 50 && !w.isBreachedCell(c)) wide = true;
        }
        if (!w.squads()[s].moving) break;
    }
    CHECK_FALSE(w.squads()[s].moving);
    CHECK(w.soldierPosition(w.squads()[s].leader).y > 102);
    if (corner) {
        CHECK(wide);
    } else {
        const auto& men = w.squads()[s].members;
        CHECK(std::any_of(men.begin(), men.end(), [&](auto m) { return w.soldierPosition(m).y < 100; }));
        for (auto m : men) {
            const auto c = cellOf(w.soldierPosition(m));
            const Vec2 at = w.soldierPosition(m), goal = w.soldierGoal(m);
            INFO("man " << m << " at " << at.x << "," << at.y << " goal " << goal.x << "," << goal.y);
            CHECK(featureOfCell(w.grid(), c) != Feature::Wall);
        }
    }
}
