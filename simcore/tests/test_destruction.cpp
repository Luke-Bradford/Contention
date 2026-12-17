// Destruction A (#612; docs/design/destruction.md): the `destruction` loader, the props' points (struck
// rounds, impacts), the destruction step (thresholds, flip, timers), the crush step, the state rows on the
// World's grid, the map "state" key, and the hash and snapshot of it. T-DESTR-1 to 7, 15 and 17 (prop parts);
// T-DESTR-16 is a reported soak (the PR body), not a test.
//
// Unless stated (destruction.md 15): grid G0, 64 x 64 cells (128 m) of open ground; car C0, a `vehicle`
// polygon [[50,50],[52,50],[52,54],[50,54]] = cells (25, 25), (25, 26). Shooters and targets are single
// 1,000,000 hp soldiers; "hook" is WorldTestAccess::addPropPoints / setPropState.

#include <doctest/doctest.h>

#include <algorithm>
#include <array>
#include <filesystem>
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
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

// The shipped data plus: test_dummy (one unarmed infantry soldier), test_rifle and test_hmg (one of them
// carrying rifle_556 / hmg_127). Every one has 1,000,000 hp. Both weapons fire once a tick (rate of fire
// 1,200 a minute) so a run of dozens of struck rounds is short.
DataTables makeTables() {
    DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    DataTables d = r.tables;
    // Nobody is suppressed or pinned: a pinned man shrinks out of sight and the shooter stops, so a run of
    // dozens of struck rounds would end early.
    d.combat->classes[static_cast<std::size_t>(UnitClass::Infantry)].suppressible = false;
    for (const char* id : {"rifle_556", "hmg_127"})
        d.weapons[*d.weaponIndex(id)].roundsPerMinute = 1200;
    UnitDef u = d.units[*d.unitIndex("adc_rifle_squad")];
    u.size = 1;
    u.hp = 1000000;
    u.weapons = {};
    u.id = "test_dummy";
    d.units.push_back(u);
    u.id = "test_rifle";
    u.weapons = {*d.weaponIndex("rifle_556")};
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

struct PropDef {
    std::string id;
    Feature type = Feature::Vehicle;
    std::vector<MapPoint> polygon;
    std::string state;
};

PropDef c0() {
    return {"c0", Feature::Vehicle, {{50, 50}, {52, 50}, {52, 54}, {50, 54}}, ""};
}

struct Rig {
    GameplayGrid grid;
    std::vector<MapProp> props;
    std::unique_ptr<World> world;
    WorldConfig config;
};

std::unique_ptr<Rig> rig(std::vector<PropDef> defs = {c0()}, const DataTables* data = &tables(),
                         const std::function<void(GameplayGrid&)>& dress = {}, bool giveProps = true) {
    auto g = GameplayGrid::create(64, 64);
    REQUIRE(g);
    if (dress) dress(*g);
    std::vector<MapProp> props;
    for (const PropDef& d : defs) {
        MapProp p;
        p.id = d.id;
        p.type = d.type;
        p.state = d.state;
        p.cells = polygonCells(d.polygon, 64);
        for (const CellXY c : p.cells)
            g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), d.type);
        props.push_back(std::move(p));
    }
    g->rebuildCosts(data->terrain);
    auto r = std::make_unique<Rig>(Rig{*g, std::move(props), nullptr, {}});
    r->config = {.seed = 7, .data = data, .grid = &r->grid};
    if (giveProps) r->config.props = &r->props;
    r->world = std::make_unique<World>(r->config);
    return r;
}

// A squad of one `unitType`, held (HoldFire) until fireAtWill(), at `at` exactly; returns its soldier index.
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

void fireAtWill(World& w, std::uint32_t squad) {
    w.submit({.tick = w.tick(),
              .player = w.squads()[squad].owner,
              .type = CommandType::SetFireMode,
              .squad = squad,
              .fireMode = FireMode::FireAtWill});
}

std::vector<CombatEvent> eventsOf(const World& w, CombatEventType t) {
    std::vector<CombatEvent> out;
    for (const CombatEvent& e : w.events())
        if (e.type == t) out.push_back(e);
    return out;
}

// The PropDamaged events of the last step as (prop, state).
std::vector<std::pair<std::uint32_t, std::int32_t>> damaged(const World& w) {
    std::vector<std::pair<std::uint32_t, std::int32_t>> out;
    for (const CombatEvent& e : w.events())
        if (e.type == CombatEventType::PropDamaged) out.emplace_back(e.prop, e.propState);
    return out;
}

// A firer for an impact: an unarmed player-1 soldier far from everything (the round lands through the real
// step 5b path, WorldTestAccess::queueRound).
std::uint32_t spawnFirer(World& w) {
    return spawn(w, 1, {120, 120}, unit("test_dummy"));
}

// One impact of `weapon` at `at` in a fresh C0 world; returns the world after the step it landed in.
std::unique_ptr<Rig> impactOnC0(const char* weaponId, Vec2 at) {
    auto r = rig();
    World& w = *r->world;
    const std::uint32_t f = spawnFirer(w);
    WorldTestAccess::queueRound(w, f, weapon(weaponId), at);
    w.step();
    return r;
}

bool hasError(const std::vector<std::string>& errors, const std::string& needle) {
    return std::any_of(errors.begin(), errors.end(),
                       [&](const std::string& e) { return e.find(needle) != std::string::npos; });
}

std::string readFile(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

bool sameRng(const World& a, const World& b) {
    const Rng ra = WorldTestAccess::rng(a), rb = WorldTestAccess::rng(b);
    return std::equal(ra.state(), ra.state() + 4, rb.state());
}

} // namespace

TEST_CASE("T-DESTR-1: the destruction block loads, and each bad shape fails naming its path") {
    const DataTables& d = tables();
    REQUIRE(d.combat);
    const DestructionRules& ds = d.combat->destruction;
    REQUIRE(ds.enabled);
    CHECK(ds.maxPoints == 10000);
    CHECK(ds.flipPoints == 100);
    CHECK(ds.crushMobility[static_cast<std::size_t>(Mobility::Tracked)]);
    CHECK_FALSE(ds.crushMobility[static_cast<std::size_t>(Mobility::Wheeled)]);
    const DestructionClassRules& car = ds.cls(DestructionClass::Vehicle);
    REQUIRE(car.states.size() == 6);
    CHECK(car.states[1].id == "shot_up");
    CHECK(car.states[1].points == 12);
    CHECK(car.states[2].timed);
    CHECK(car.states[2].then == 3);
    CHECK(car.flip == 4);
    CHECK(car.crush == 5);
    CHECK(car.states[1].slot == -1); // shot_up is as parked: no row of its own
    CHECK(car.states[2].slot >= 0);
    CHECK(ds.slotsUsed ==
          15); // 4 vehicle + 2 shed + 1 pile + 2 bales + 2 hedge + 2 wall + 2 tree (trunk) rows
    CHECK(rules().featureSight(destructionFeature(std::size_t(car.states[3].slot))).cover ==
          CoverClass::Heavy);

    const std::string good = readFile(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json");
    const auto load = [](const std::string& text) {
        DataLoadResult r;
        parseCombatRulesJson(text, "combat_rules.json", r);
        return r;
    };
    REQUIRE(load(good).ok());
    // `from` must occur once; the result is `good` with it replaced.
    const auto swap = [&](const std::string& from, const std::string& to) {
        std::string s = good;
        const auto at = s.find(from);
        REQUIRE(at != std::string::npos);
        REQUIRE(s.find(from, at + 1) == std::string::npos);
        s.replace(at, from.size(), to);
        return s;
    };
    const auto fails = [&](const std::string& text, const std::string& path) {
        const DataLoadResult r = load(text);
        CAPTURE(path);
        CHECK_FALSE(r.ok());
        CHECK(hasError(r.errors, path));
    };
    // A matrix row missing a column; an unknown column.
    fails(swap("\"rifle_556\":         {\"vehicle\": 1,   \"shed\": 0,",
               "\"rifle_556\":         {\"vehicle\": 1,"),
          "destruction.matrix.rifle_556: missing 'shed'");
    fails(swap("\"rifle_556\":         {\"vehicle\": 1,",
               "\"rifle_556\":         {\"grass\": 1, \"vehicle\": 1,"),
          "destruction.matrix.rifle_556: unknown class 'grass'");
    // A threshold that does not rise.
    fails(swap("{\"id\": \"burning\", \"points\": 60, \"lasts_s\": 120",
               "{\"id\": \"burning\", \"points\": 12, \"lasts_s\": 120"),
          "destruction.classes.vehicle.states[2].points");
    // A crush state, then a `then` state, that is not above.
    fails(swap("\"crush\": \"crushed\",", "\"crush\": \"parked\","), "destruction.classes.vehicle.crush");
    fails(swap("\"then\": \"husk\"", "\"then\": \"shot_up\""), "destruction.classes.vehicle.states[2].then");
    fails(swap("\"then\": \"husk\"", "\"then\": \"nowhere\""), "destruction.classes.vehicle.states[2].then");
    // lasts_s without then, and then without lasts_s.
    fails(swap("\"lasts_s\": 120, \"then\": \"husk\",", "\"lasts_s\": 120,"), "needs a 'then' state");
    fails(swap("\"lasts_s\": 120, \"then\": \"husk\",", "\"then\": \"husk\","), "'then' needs lasts_s");
    // An unknown class. Anchored on its first class: building_fire (#1036) has a "classes" key too.
    fails(swap("\"classes\": {\n      \"vehicle\": {",
               "\"classes\": {\"grass\": {\"states\": []},\n      \"vehicle\": {"),
          "destruction.classes: unknown class 'grass'");
    // A splash_cells key that is not an HE weapon.
    fails(swap("\"mortar_81\": 0, \"mortar_120\": 1,", "\"rifle_556\": 0, \"mortar_120\": 1,"),
          "destruction.splash_cells.rifle_556");
    // A key twice is a JSON parse error (json.h), so splash_cells and the matrix cannot hold duplicates.
    fails(swap("\"mortar_81\": 0, \"mortar_120\": 1,",
               "\"mortar_81\": 0, \"mortar_81\": 1, \"mortar_120\": 1,"),
          "invalid JSON");
    // A matrix row for every weapon that is not surface-to-air, none for an unknown id.
    {
        DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
        REQUIRE(r.ok());
        auto& m = r.tables.combat->destruction.matrix;
        m.erase(std::remove_if(m.begin(), m.end(), [](const auto& row) { return row.first == "gpmg_762"; }),
                m.end());
        m.emplace_back("no_such_weapon", std::array<std::int32_t, kDestructionClassCount>{});
        checkDestructionMatrix("combat_rules.json", r);
        CHECK(hasError(r.errors, "destruction.matrix.gpmg_762: missing"));
        CHECK(hasError(r.errors, "destruction.matrix.no_such_weapon: is not a weapons.csv id"));
        CHECK(r.errors.size() == 2); // the sam rows need none
    }
    // No block at all is fine, and the block is part of the data hash.
    const DataLoadResult none = load(swap("\"destruction\": {", "\"destruction_off\": {"));
    REQUIRE(none.ok());
    CHECK_FALSE(none.tables.combat->destruction.enabled);
    DataTables changed = d;
    CHECK(changed.contentHash() == d.contentHash());
    changed.combat->destruction.matrix[0].second[0] += 1;
    CHECK(changed.contentHash() != d.contentHash());
    changed = d;
    changed.combat->destruction.classes[0].states[2].row->mult[0] += 1;
    CHECK(changed.contentHash() != d.contentHash());
    changed = d;
    changed.combat->destruction = {};
    CHECK(changed.contentHash() != d.contentHash());
}

TEST_CASE("T-DESTR-1: tables without the block play, and hash, as before: no event, the same World hash") {
    DataTables off = tables();
    off.combat->destruction = {};
    auto withProps = rig({c0()}, &off), without = rig({c0()}, &off, {}, false);
    for (Rig* r : {withProps.get(), without.get()}) {
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::queueRound(w, f, weapon("howitzer_155"), {52, 52});
        w.step();
        CHECK(damaged(w).empty());
    }
    CHECK(withProps->world->propCount() == 0);
    CHECK(withProps->world->stateHash() == without->world->stateHash());
}

TEST_CASE("T-DESTR-2: struck rounds on a car: 12 shot_up, 60 burning, no cover after that") {
    for (const char* shooter : {"test_rifle", "test_hmg"}) {
        CAPTURE(shooter);
        const bool hmg = std::string(shooter) == "test_hmg";
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t target = spawn(w, 0, {49, 53}, unit("test_dummy"));
        const std::uint32_t q = spawn(w, 1, {101, 53}, unit(shooter));
        fireAtWill(w, q);
        // The rifle's rounds stop in the car (CoverHit); the HMG's (pen 3 above the cover's 2) go through
        // (a struck Hit). Either is one struck round.
        const std::int32_t per = hmg ? 7 : 1;
        std::int32_t struck = 0;
        std::vector<std::int32_t> stateTicks(3, -1);
        Tick burningTick = 0;
        for (int k = 0; k < 20000 && !(burningTick && w.tick() > burningTick + 300); ++k) {
            w.step();
            for (const CombatEvent& e : w.events()) {
                if ((e.type == CombatEventType::CoverHit || e.type == CombatEventType::Hit) &&
                    e.target == target && e.struck) {
                    ++struck;
                    CHECK(e.cell == CellXY{25, 26});
                    CHECK(w.propPoints(0) == struck * per); // the points are in when the event is
                    if (burningTick) FAIL("a struck round after the car burns");
                }
                if (e.type == CombatEventType::PropDamaged) {
                    CHECK(e.prop == 0);
                    stateTicks[std::size_t(e.propState)] = std::int32_t(struck);
                    if (e.propState == 2) burningTick = w.tick();
                }
            }
        }
        REQUIRE(burningTick != 0);
        // The event is in the tick of the round that crossed the threshold: 12 -> shot_up, 60 -> burning.
        CHECK(stateTicks[1] == (hmg ? 2 : 12));
        CHECK(stateTicks[2] == (hmg ? 9 : 60));
        CHECK(w.propPoints(0) == (hmg ? 63 : 60));
        CHECK(w.propState(0) == 2);
    }
}

TEST_CASE("T-DESTR-3: the struck cell is the first heavy cover cell; a vehicle target strikes nothing") {
    const auto dress = [](GameplayGrid& g) {
        for (std::uint32_t y = 20; y <= 30; ++y)
            g.setFeature(25, y, Feature::Wall);
    };
    PropDef car = c0();
    car.polygon = {{52, 50}, {54, 50}, {54, 54}, {52, 54}}; // cells (26, 25), (26, 26): behind the wall
    for (const char* shooter : {"test_rifle", "test_hmg"}) {
        CAPTURE(shooter);
        auto r = rig({car}, &tables(), dress);
        World& w = *r->world;
        const std::uint32_t target = spawn(w, 0, {49, 53}, unit("test_dummy"));
        const std::uint32_t q = spawn(w, 1, {101, 53}, unit(shooter));
        fireAtWill(w, q);
        int struck = 0;
        // 19 struck rounds: the HMG's 20th would hole the wall (20 points, #613) and the car behind it would
        // become the struck cell.
        for (int k = 0; k < 6000 && struck < 19; ++k) {
            w.step();
            for (const CombatEvent& e : w.events())
                if ((e.type == CombatEventType::CoverHit || e.type == CombatEventType::Hit) &&
                    e.target == target && e.struck && struck < 19) {
                    ++struck;
                    CHECK(e.cell == CellXY{25, 26}); // the wall, not the car behind it
                }
        }
        CHECK(struck == 19);
        CHECK(w.propPoints(0) == 0);
        CHECK(w.propState(0) == 0);
        // The wall cell takes the matrix's wall column per struck round: rifle 0, HMG 1.
        CHECK(w.cellPoints({25, 26}, DestructionClass::Wall) ==
              (std::string(shooter) == "test_hmg" ? 19 : 0));
    }
    {
        // A man standing inside the car's own cell: his own cell is the first cover cell, struck cell (25,
        // 25).
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t target = spawn(w, 0, {51, 51}, unit("test_dummy"));
        const std::uint32_t q = spawn(w, 1, {101, 51}, unit("test_rifle"));
        fireAtWill(w, q);
        int struck = 0;
        for (int k = 0; k < 6000 && struck < 5; ++k) {
            w.step();
            for (const CombatEvent& e : w.events())
                if (e.type == CombatEventType::CoverHit && e.target == target && e.struck) {
                    ++struck;
                    CHECK(e.cell == CellXY{25, 25});
                }
        }
        CHECK(struck == 5);
        CHECK(w.propPoints(0) == 5);
    }
    // An MBT target has no cover: nothing is struck, nothing gains points.
    auto r = rig();
    World& w = *r->world;
    spawn(w, 0, {49, 53}, unit("adc_mbt"));
    const std::uint32_t q = spawn(w, 1, {101, 53}, unit("test_hmg"));
    fireAtWill(w, q);
    int shots = 0;
    for (int k = 0; k < 600; ++k) {
        w.step();
        for (const CombatEvent& e : w.events()) {
            CHECK_FALSE(e.struck);
            shots += e.type == CombatEventType::Shot;
        }
    }
    CHECK(shots > 100);
    CHECK(w.propPoints(0) == 0);
}

TEST_CASE("T-DESTR-4: impacts on a car: points by distance, flip, one event, no random draw") {
    struct Row {
        const char* weapon;
        Vec2 at;
        std::int32_t points, state;
    };
    const std::vector<Row> rows = {
        {"mortar_81", {47.5, 52}, 30, 1},   {"mortar_81", {53, 55}, 60, 2},
        {"mortar_81", {54, 52}, 60, 2},     {"mortar_81", {55.5, 52}, 0, 0},
        {"howitzer_155", {55, 52}, 120, 4}, {"howitzer_155", {56.5, 52}, 60, 2},
        {"rocket_122", {54, 52}, 100, 4},   {"mortar_120", {54, 52}, 80, 2},
        {"cannon_120", {51, 52}, 60, 2},    {"agl_40", {52.4f, 52}, 60, 2},
        {"agl_40", {52.8f, 52}, 30, 1},     {"agl_40", {53, 52}, 30, 1}, // d = inner_m exactly: inclusive
        {"agl_40", {53.2f, 52}, 0, 0},
    };
    for (const Row& row : rows) {
        CAPTURE(row.weapon);
        CAPTURE(row.at.x);
        auto r = impactOnC0(row.weapon, row.at);
        CHECK(r->world->propPoints(0) == row.points);
        CHECK(r->world->propState(0) == row.state);
        CHECK(damaged(*r->world).size() == (row.state == 0 ? 0u : 1u));
    }
    {
        // Two impacts on one tick: one event, the highest state (3.3).
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::queueRound(w, f, weapon("mortar_81"), {47.5, 52});
        WorldTestAccess::queueRound(w, f, weapon("howitzer_155"), {55, 52});
        w.step();
        CHECK(damaged(w) == std::vector<std::pair<std::uint32_t, std::int32_t>>{{0, 4}});
    }
    {
        // 50 points, then 30: P 80, state 2, one event.
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::addPropPoints(w, 0, 50);
        WorldTestAccess::queueRound(w, f, weapon("mortar_81"), {47.5, 52});
        w.step();
        CHECK(w.propPoints(0) == 80);
        CHECK(w.propState(0) == 2);
        CHECK(damaged(w).size() == 1);
        // A burning car hit again: stays 2, no event.
        WorldTestAccess::queueRound(w, f, weapon("mortar_81"), {53, 55});
        w.step();
        CHECK(w.propState(0) == 2);
        CHECK(damaged(w).empty());
    }
    {
        // No random draw: the same impact 60 m from any prop leaves the generator where this one does.
        auto near = rig(), far = rig();
        for (auto& [r, at] : {std::pair{near.get(), Vec2{47.5, 52}}, std::pair{far.get(), Vec2{107.5, 52}}}) {
            const std::uint32_t f = spawnFirer(*r->world);
            WorldTestAccess::queueRound(*r->world, f, weapon("mortar_81"), at);
            r->world->step();
        }
        CHECK(near->world->propPoints(0) == 30);
        CHECK(far->world->propPoints(0) == 0);
        CHECK(sameRng(*near->world, *far->world));
    }
    {
        // A charge blast (engineers.md 6) is an impact too: the breach weapon's matrix row, its blast
        // numbers.
        auto r = rig();
        World& w = *r->world;
        const std::uint32_t f = spawnFirer(w);
        WorldTestAccess::setCharge(w, {25, 25}, f); // centred on (51, 51), inside the car
        w.step();
        CHECK(r->world->propPoints(0) == 60);
        CHECK(damaged(w) == std::vector<std::pair<std::uint32_t, std::int32_t>>{{0, 2}});
    }
    {
        // An impact off the map gives nothing anywhere.
        auto r = impactOnC0("howitzer_155", {-50, 52});
        CHECK(r->world->propPoints(0) == 0);
    }
}

TEST_CASE("T-DESTR-5: timers: burning lasts 120 s, burning bales 300 s") {
    {
        auto r = rig();
        World& w = *r->world;
        const Tick t = w.tick();
        WorldTestAccess::setPropState(w, 0, 2);
        while (w.tick() < t + 2400) {
            w.step();
            REQUIRE(w.propState(0) == 2);
        }
        w.step(); // the step of tick t + 2,400
        CHECK(w.propState(0) == 3);
        CHECK(damaged(w) == std::vector<std::pair<std::uint32_t, std::int32_t>>{{0, 3}});
        CHECK(w.propStateTick(0) == t + 2400);
    }
    {
        PropDef bales = c0();
        bales.type = Feature::Bales;
        auto r = rig({bales});
        World& w = *r->world;
        const Tick t = w.tick();
        WorldTestAccess::setPropState(w, 0, 1);
        while (w.tick() < t + 6000) {
            w.step();
            REQUIRE(w.propState(0) == 1);
        }
        w.step();
        CHECK(w.propState(0) == 3);
        // burnt: the cells read their terrain alone.
        CHECK(w.grid()->featureAt(25, 25) == Feature::None);
        CHECK(w.grid()->featureAt(25, 26) == Feature::None);
    }
}

TEST_CASE("T-DESTR-6: crushing: a tank leaves a crushed car; wheels and infantry crush nothing") {
    const auto drive = [](const char* unitId, PlayerId owner, Vec2 from, Vec2 to, int ticks, PropDef def) {
        auto r = rig({def});
        World& w = *r->world;
        const std::uint32_t i = spawn(w, owner, from, unit(unitId));
        w.submit({.tick = w.tick(), .player = owner, .type = CommandType::Move, .squad = i, .target = to});
        std::vector<std::pair<std::uint32_t, std::int32_t>> all;
        for (int k = 0; k < ticks; ++k) {
            w.step();
            for (const auto& e : damaged(w))
                all.push_back(e);
        }
        return std::pair{std::move(r), all};
    };
    using Events = std::vector<std::pair<std::uint32_t, std::int32_t>>;
    {
        auto [r, all] = drive("adc_mbt", 0, {51, 21}, {51, 51}, 1200, c0());
        CHECK(all == Events{{0, 5}});
        CHECK(r->world->propState(0) == 5);
        // The rows follow: crushed is not cover, a tank rolls on (29 / - / 22).
        const GameplayGrid& g = *r->world->grid();
        CHECK(g.costAt(25, 25, Mobility::Foot) == 29);
        CHECK_FALSE(g.passable(25, 25, Mobility::Wheeled));
        CHECK(g.costAt(25, 25, Mobility::Tracked) == 22);
    }
    {
        auto [r, all] = drive("adc_ltv", 0, {51, 21}, {51, 51}, 1500, c0());
        CHECK(all.empty());
        CHECK(r->world->propState(0) == 0);
        for (std::uint32_t k = 0; k < r->world->soldierCount(); ++k) {
            const Vec2 p = r->world->soldierPosition(k);
            CHECK_FALSE((p.x >= 50 && p.x < 52 && p.y >= 50 && p.y < 54)); // never entered a car cell
        }
    }
    {
        auto [r, all] = drive("test_dummy", 0, {51, 21}, {51, 57}, 1500, c0());
        CHECK(all.empty());
        CHECK(r->world->propState(0) == 0);
        CHECK(r->world->soldierPosition(0).y > 54); // he did walk through
    }
    {
        // A crusher that starts on a prop cell and does not change cell crushes nothing (4.1).
        auto r = rig();
        World& w = *r->world;
        spawn(w, 0, {51, 51}, unit("adc_mbt"));
        for (int k = 0; k < 60; ++k) {
            w.step();
            CHECK(damaged(w).empty());
        }
        CHECK(w.propState(0) == 0);
    }
    {
        PropDef bales = c0();
        bales.type = Feature::Bales;
        auto r = rig({bales});
        World& w = *r->world;
        WorldTestAccess::setPropState(w, 0, 1); // burning
        const std::uint32_t i = spawn(w, 0, {51, 21}, unit("adc_mbt"));
        w.submit({.tick = w.tick(), .player = 0, .type = CommandType::Move, .squad = i, .target = {51, 57}});
        Events all;
        for (int k = 0; k < 1200; ++k) {
            w.step();
            for (const auto& e : damaged(w))
                all.push_back(e);
        }
        CHECK(all == Events{{0, 2}}); // scattered
    }
}

TEST_CASE("T-DESTR-7: the rows of each state: sight, cover, concealment and costs") {
    // props.md 3's LOS grid: O (10, 50), T (110, 50), one vehicle cell at metres (60, 50) = cell (30, 25).
    const std::vector<MapPoint> one = {{60, 50}, {62, 50}, {62, 52}, {60, 52}};
    const auto prop = [&](Feature type) { return PropDef{"p", type, one, ""}; };
    const CellXY o{5, 25}, t{55, 25};
    struct VehicleRow {
        std::int32_t state;
        float opacity;
        CoverClass cover;
        float concealment;
        std::array<int, 3> cost; // 0 = impassable
    };
    const std::vector<VehicleRow> vehicle = {
        {0, 0.5f, CoverClass::Heavy, 0.3f, {38, 0, 45}}, {1, 0.5f, CoverClass::Heavy, 0.3f, {38, 0, 45}},
        {2, 0.5f, CoverClass::None, 0.3f, {115, 0, 45}}, {3, 0.3f, CoverClass::Heavy, 0.2f, {38, 0, 45}},
        {4, 1.0f, CoverClass::Heavy, 0.3f, {58, 0, 45}}, {5, 0.0f, CoverClass::None, 0.1f, {29, 0, 22}},
    };
    for (const VehicleRow& v : vehicle) {
        CAPTURE(v.state);
        auto r = rig({prop(Feature::Vehicle)});
        World& w = *r->world;
        WorldTestAccess::setPropState(w, 0, v.state);
        const GameplayGrid* g = w.grid();
        CHECK(losOpacity(g, rules(), o, t) == doctest::Approx(v.opacity));
        const CoverResult c = coverAgainst(g, rules(), {29, 25}, {35, 25}, true);
        CHECK(c.cover == v.cover);
        CHECK(c.concealment == doctest::Approx(v.concealment));
        for (std::size_t m = 0; m < kMobilityCount; ++m) {
            CAPTURE(m);
            CHECK(g->costAt(30, 25, static_cast<Mobility>(m)) == (m == 1 ? 0 : v.cost[m]));
        }
    }
    // flipped is a screen from the side but peeked past at the ends: at (108, 50) it adds nothing.
    {
        auto r = rig({PropDef{"p", Feature::Vehicle, {{108, 50}, {110, 50}, {110, 52}, {108, 52}}, ""}});
        WorldTestAccess::setPropState(*r->world, 0, 4);
        CHECK(losOpacity(r->world->grid(), rules(), o, {55, 25}) == doctest::Approx(0.0));
    }
    // two husk cells next to each other: 0.3 + 0.3.
    {
        auto r = rig({PropDef{"p", Feature::Vehicle, {{60, 50}, {64, 50}, {64, 52}, {60, 52}}, ""}});
        WorldTestAccess::setPropState(*r->world, 0, 3);
        CHECK(losOpacity(r->world->grid(), rules(), o, t) == doctest::Approx(0.6));
    }
    struct Other {
        Feature type;
        std::int32_t state;
        CoverClass cover;
        float concealment;
        std::array<int, 3> cost;
    };
    const std::vector<Other> others = {
        {Feature::Shed, 0, CoverClass::Light, 0.5f, {0, 0, 67}},
        {Feature::Shed, 1, CoverClass::Light, 0.4f, {0, 0, 67}},
        {Feature::Shed, 2, CoverClass::None, 0.1f, {29, 0, 22}},
        {Feature::Pile, 0, CoverClass::Heavy, 0.4f, {48, 0, 34}},
        {Feature::Pile, 1, CoverClass::Light, 0.2f, {29, 0, 22}},
        {Feature::Bales, 0, CoverClass::Light, 0.6f, {58, 0, 34}},
        {Feature::Bales, 1, CoverClass::None, 0.6f, {115, 0, 34}},
        {Feature::Bales, 2, CoverClass::None, 0.2f, {29, 0, 22}},
        {Feature::Bales, 3, CoverClass::None, 0.0f, {19, 26, 22}},
    };
    for (const Other& o2 : others) {
        CAPTURE(int(o2.type));
        CAPTURE(o2.state);
        auto r = rig({prop(o2.type)});
        WorldTestAccess::setPropState(*r->world, 0, o2.state);
        const GameplayGrid* g = r->world->grid();
        const CoverResult c = coverAgainst(g, rules(), {29, 25}, {35, 25}, true);
        CHECK(c.cover == o2.cover);
        CHECK(c.concealment == doctest::Approx(o2.concealment));
        for (std::size_t m = 0; m < kMobilityCount; ++m) {
            CAPTURE(m);
            CHECK(g->costAt(30, 25, static_cast<Mobility>(m)) == o2.cost[m]);
        }
    }
    // Elevated rays pass over a damaged car as over a parked one (props are low).
    {
        auto r = rig({prop(Feature::Vehicle)});
        WorldTestAccess::setPropState(*r->world, 0, 4);
        CHECK(losOpacity(r->world->grid(), rules(), o, t, {}, true) == doctest::Approx(0.0));
    }
}

TEST_CASE("T-DESTR-15: prop state is in the World hash and the snapshot, and two runs agree") {
    const auto run = [](bool snapshotMidway) {
        auto r = rig({c0(), PropDef{"shed", Feature::Shed, {{80, 80}, {82, 80}, {82, 82}, {80, 82}}, ""}});
        World* w = r->world.get();
        const std::uint32_t f = spawnFirer(*w);
        std::optional<World> loaded;
        for (int k = 0; k < 60; ++k) {
            if (k == 5) WorldTestAccess::queueRound(*w, f, weapon("mortar_81"), {47.5, 52});
            if (k == 20) WorldTestAccess::queueRound(*w, f, weapon("howitzer_155"), {81, 81});
            if (k == 30 && snapshotMidway) {
                loaded = World::loadSnapshot(w->saveSnapshot(), r->config);
                REQUIRE(loaded);
                CHECK(loaded->stateHash() == w->stateHash());
                w = &*loaded;
            }
            w->step();
        }
        return std::tuple{w->stateHash(), w->propState(0), w->propPoints(0), w->propState(1),
                          w->propPoints(1)};
    };
    const auto a = run(false), b = run(false), c = run(true);
    CHECK(a == b);
    CHECK(a == c);              // a world loaded from a snapshot steps on identically
    CHECK(std::get<1>(a) == 1); // car: 30 points, shot_up
    CHECK(std::get<3>(a) == 2); // shed: 60 points, flattened
    {
        // Each piece of state alone changes the hash, and survives a round trip with its rows.
        auto r = rig();
        World& w = *r->world;
        const std::uint64_t h0 = w.stateHash();
        WorldTestAccess::addPropPoints(w, 0, 5);
        const std::uint64_t h1 = w.stateHash();
        CHECK(h1 != h0);
        WorldTestAccess::setPropState(w, 0, 3);
        const std::uint64_t h2 = w.stateHash();
        CHECK(h2 != h1);
        // The tick a state was entered is hashed too.
        const std::uint64_t h3 = w.stateHash();
        WorldTestAccess::setPropStateTick(w, 0, 99);
        CHECK(w.stateHash() != h3);
        WorldTestAccess::setPropStateTick(w, 0, 0);
        CHECK(w.stateHash() == h3);
        w.step();
        auto copy = World::loadSnapshot(w.saveSnapshot(), r->config);
        REQUIRE(copy);
        CHECK(copy->stateHash() == w.stateHash());
        CHECK(copy->propState(0) == 3);
        CHECK(copy->propPoints(0) == 5);
        CHECK(copy->propStateTick(0) == w.propStateTick(0));
        CHECK(copy->grid()->featureAt(25, 25) == w.grid()->featureAt(25, 25));
        CHECK(copy->grid()->costAt(25, 25, Mobility::Foot) == w.grid()->costAt(25, 25, Mobility::Foot));
    }
}

TEST_CASE("destruction: a snapshot is refused under another set of props; fences alone are no props") {
    auto withProps = rig(), without = rig({c0()}, &tables(), {}, false);
    withProps->world->step();
    without->world->step();
    const auto saved = withProps->world->saveSnapshot();
    CHECK(World::loadSnapshot(saved, withProps->config));
    CHECK_FALSE(World::loadSnapshot(saved, without->config));
    CHECK_FALSE(World::loadSnapshot(without->world->saveSnapshot(), withProps->config));
    // A props list of fences only is no prop that wears: the fence is a line, and a line is a cell (#613).
    PropDef fence{"f", Feature::Fence, {{50, 50}, {52, 50}, {52, 54}, {50, 54}}, ""};
    auto fences = rig({fence});
    CHECK(fences->world->propCount() == 0);
    // Every World with the destruction rules owns its grid (a cell may change on any map): the map's own is
    // never written to.
    CHECK(fences->world->grid() != &fences->grid);
    CHECK(withProps->world->grid() != &withProps->grid);
}

TEST_CASE("T-DESTR-17: a map entry's starting state") {
    const std::string path = std::string(CONTENTION_DATA_DIR) + "/maps/greybox_01/map.json";
    const DestructionRules& ds = rules().destruction;
    const MapLoadResult m = loadMapFile(path, tables().terrain, &ds);
    REQUIRE(m.ok());
    const std::vector<MapProp>& props = m.map->props;
    // village_car_burnt and, since #811, the four road wrecks start in husk (map01-cover.md 3).
    const std::set<std::string> burntIds{"village_car_burnt", "hulk_road_s", "hulk_road_s2", "hulk_road_s3",
                                         "hulk_road_n"};
    std::set<std::uint32_t> burnt;
    std::uint32_t polygons = 0;
    for (const MapProp& p : props) {
        if (p.type == Feature::Fence) continue;
        if (burntIds.count(p.id)) {
            burnt.insert(polygons);
            CHECK(p.state == "husk");
        } else {
            CHECK(p.state.empty());
        }
        ++polygons;
    }
    REQUIRE(burnt.size() == burntIds.size());
    World w({.seed = 1, .data = &tables(), .grid = &m.map->grid, .props = &m.map->props});
    REQUIRE(w.propCount() == polygons);
    for (std::uint32_t p = 0; p < w.propCount(); ++p) {
        CHECK(w.propState(p) == (burnt.count(p) ? 3 : 0));
        CHECK(w.propPoints(p) == 0);
        CHECK(w.propStateTick(p) == 0);
    }
    w.step();
    CHECK(damaged(w).empty());
    // Cell (260, 229): heavy cover, concealment 0.2, opacity 0.3 (husk); the map's own grid still says
    // vehicle.
    const Feature f = w.grid()->featureAt(260, 229);
    CHECK(f != Feature::Vehicle);
    CHECK(rules().featureSight(f).cover == CoverClass::Heavy);
    CHECK(rules().featureSight(f).concealment == doctest::Approx(0.2));
    CHECK(rules().featureSight(f).opacity == doctest::Approx(0.3));
    CHECK(m.map->grid.featureAt(260, 229) == Feature::Vehicle);

    // A timed state, or an id the type does not have, is a load error naming the entry; without the rules
    // the id is kept as written.
    const std::string text = readFile(path);
    const auto with = [&](const std::string& state) {
        std::string s = text;
        const std::string from = "\"state\": \"husk\"";
        const auto at = s.find(from);
        REQUIRE(at != std::string::npos);
        s.replace(at, from.size(), "\"state\": \"" + state + "\"");
        return s;
    };
    for (const char* bad : {"burning", "nonesuch", "burnt"}) {
        CAPTURE(bad);
        const MapLoadResult r = parseMapJson(with(bad), "map.json", tables().terrain, &ds);
        CHECK_FALSE(r.ok());
        CHECK(hasError(r.errors, "village_car_burnt"));
    }
    CHECK(parseMapJson(with("burning"), "map.json", tables().terrain).ok());
    CHECK(parseMapJson(with("flipped"), "map.json", tables().terrain, &ds).ok());
}
