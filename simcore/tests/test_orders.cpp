// Player orders (#115; docs/design/orders.md). T-ORD-* are the design's acceptance tests (section 10). Unit
// and weapon rows are written here; the rules are the repository's combat_rules.json. S1 (#118): move paces.
// S2 (#119): fire modes, Engage and OrderDropped. S3 (#120): Face and Fall back. S4 (#121): broken squads and
// orders (rule B).

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <fstream>
#include <limits>
#include <optional>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "rifle_556,Test Rifle,small_arms,400,60,0.5,0.5,1,0,0,1\n";

// orders.md 10: a "soldier" is a rifle infantry soldier with 1,000 hp, so hits do not matter.
const char* kUnits = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                     "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
                     "soldier,a,Soldier,infantry,rifle,1,1000,6,5,0,0,0,0,rifle_556,1,x,foot\n" // 0
                     "dummy,a,Dummy,infantry,rifle,1,1000,6,5,0,0,0,0,,1,x,foot\n"              // 1: unarmed
                     "tank,a,Tank,mbt,mbt,1,1000,65,36,22,8,4,2,,1,x,tracked\n"                 // 2: 10 m/s
                     "squad4,a,Squad,infantry,rifle,4,1000,6,5,0,0,0,0,rifle_556,1,x,foot\n" // 3: 4 soldiers
                     "frail,a,Frail,infantry,rifle,1,1,6,5,0,0,0,0,,1,x,foot\n"           // 4: unarmed, 1 hp
                     "truck,a,Truck,truck,logistics,1,1000,90,54,0,0,0,0,,1,x,wheeled\n"; // 5: wheeled
enum : std::uint32_t { SoldierT, DummyT, TankT, Squad4T, FrailT, TruckT };

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

DataTables makeTables() {
    DataLoadResult r;
    parseTestFormations(r);
    parseWeaponsCsv(kWeapons, "w", r);
    parseUnitsCsv(kUnits, "u", r);
    parseTestMobility(r);
    parseCombatRulesJson(repoCombatRules(), "combat_rules.json", r);
    REQUIRE(r.ok());
    return r.tables;
}

const DataTables& tables() {
    static const DataTables t = makeTables();
    return t;
}

// orders.md 10: an open 256 x 256 grid (512 m).
const GameplayGrid& openGrid() {
    static const GameplayGrid g = [] {
        auto grid = GameplayGrid::create(256, 256);
        REQUIRE(grid);
        grid->rebuildCosts(openRules());
        return *grid;
    }();
    return g;
}

Command spawn(PlayerId p, Vec2 at, std::uint32_t unitType) {
    Command c;
    c.player = p;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.unitType = unitType;
    return c;
}

Command move(PlayerId p, std::uint32_t squad, Tick tick, Vec2 to, MovePace pace) {
    Command c;
    c.tick = tick;
    c.player = p;
    c.type = CommandType::Move;
    c.squad = squad;
    c.target = to;
    c.pace = pace;
    return c;
}

Command setFireMode(PlayerId p, std::uint32_t squad, Tick tick, FireMode mode) {
    Command c;
    c.tick = tick;
    c.player = p;
    c.type = CommandType::SetFireMode;
    c.squad = squad;
    c.fireMode = mode;
    return c;
}

Command engage(PlayerId p, std::uint32_t squad, Tick tick, std::uint32_t targetSquad) {
    Command c;
    c.tick = tick;
    c.player = p;
    c.type = CommandType::Engage;
    c.squad = squad;
    c.targetSquad = targetSquad;
    return c;
}

Command face(PlayerId p, std::uint32_t squad, Tick tick, Vec2 at) {
    Command c;
    c.tick = tick;
    c.player = p;
    c.type = CommandType::Face;
    c.squad = squad;
    c.target = at;
    return c;
}

Command fallBack(PlayerId p, std::uint32_t squad, Tick tick) {
    Command c;
    c.tick = tick;
    c.player = p;
    c.type = CommandType::FallBack;
    c.squad = squad;
    return c;
}

Command stop(PlayerId p, std::uint32_t squad, Tick tick) {
    Command c;
    c.tick = tick;
    c.player = p;
    c.type = CommandType::Stop;
    c.squad = squad;
    return c;
}

// `who` is the squad for squad events (ContactHalt, OrderDropped) and the shooter otherwise.
int count(const World& w, CombatEventType type, std::uint32_t who = kNoSoldier) {
    int n = 0;
    for (const auto& e : w.events())
        if (e.type == type) {
            const bool squadEvent =
                type == CombatEventType::ContactHalt || type == CombatEventType::OrderDropped;
            n += who == kNoSoldier || (squadEvent ? e.squad : e.shooter) == who;
        }
    return n;
}

bool inSquad(const World& w, std::uint32_t squad, std::uint32_t soldier) {
    const auto& m = w.squads()[squad].members;
    return std::find(m.begin(), m.end(), soldier) != m.end();
}

// The Shot events of the last step fired by members of `squad`.
std::vector<CombatEvent> shotsBy(const World& w, std::uint32_t squad) {
    std::vector<CombatEvent> out;
    for (const auto& e : w.events())
        if (e.type == CombatEventType::Shot && inSquad(w, squad, e.shooter)) out.push_back(e);
    return out;
}

// One-soldier squads (index = squad = soldier), spawned on tick 0 and then put at their exact positions
// (spawns jitter by up to 1 m). After this the world is at tick 1.
World makeWorld(std::initializer_list<std::tuple<PlayerId, Vec2, std::uint32_t>> units) {
    World w({.seed = 1, .data = &tables(), .grid = &openGrid()});
    for (const auto& [p, at, type] : units)
        w.submit(spawn(p, at, type));
    w.step();
    std::uint32_t i = 0;
    for (const auto& [p, at, type] : units)
        WorldTestAccess::place(w, i++, at);
    return w;
}

// Steps until squad 0's move ends; returns how many ticks it took (0 if it never ends within `limit`).
int ticksToArrive(World& w, int limit) {
    for (int n = 1; n <= limit; ++n) {
        w.step();
        if (!w.squads()[0].moving) return n;
    }
    return 0;
}

} // namespace

TEST_CASE("orders: the pace rows load from combat_rules.json and are in the content hash") {
    const CombatRules& c = *tables().combat;
    const PaceRule& normal = c.pace(MovePace::Normal);
    const PaceRule& fast = c.pace(MovePace::Fast);
    const PaceRule& careful = c.pace(MovePace::Careful);
    CHECK(normal.speedMult == Scalar(1.0));
    CHECK(normal.postureMult == Scalar(1.0));
    CHECK(normal.fireOnMove);
    CHECK_FALSE(normal.haltOnContact);
    CHECK(fast.speedMult == Scalar(1.5));
    CHECK(fast.postureMult == Scalar(1.2));
    CHECK_FALSE(fast.fireOnMove);
    CHECK_FALSE(fast.haltOnContact);
    CHECK(careful.speedMult == Scalar(0.5));
    CHECK(careful.postureMult == Scalar(0.6));
    CHECK(careful.fireOnMove);
    CHECK(careful.haltOnContact);

    DataTables changed = tables();
    changed.combat->paces[static_cast<std::size_t>(MovePace::Careful)].haltOnContact = false;
    CHECK(changed.contentHash() != tables().contentHash());
    changed = tables();
    changed.combat->paces[static_cast<std::size_t>(MovePace::Fast)].speedMult = Scalar(1.4);
    CHECK(changed.contentHash() != tables().contentHash());
}

TEST_CASE("orders: a missing or malformed pace row is a load error") {
    std::string text = repoCombatRules();
    const auto at = text.find("\"careful\"");
    REQUIRE(at != std::string::npos);
    std::string renamed = text;
    renamed.replace(at, 9, "\"carefull\"");
    DataLoadResult r;
    parseTestFormations(r);
    parseCombatRulesJson(renamed, "combat_rules.json", r);
    CHECK_FALSE(r.ok());
    CHECK_FALSE(r.tables.combat);

    std::string badBool = text;
    const auto f = badBool.find("\"fire_on_move\": true");
    REQUIRE(f != std::string::npos);
    badBool.replace(f, 20, "\"fire_on_move\": 1");
    DataLoadResult r2;
    parseTestFormations(r2);
    parseCombatRulesJson(badBool, "combat_rules.json", r2);
    CHECK_FALSE(r2.ok());
}

TEST_CASE("orders: T-ORD-1 pace speed, infantry") {
    for (const auto& [pace, expected] : {std::pair{MovePace::Normal, 907}, std::pair{MovePace::Fast, 605},
                                         std::pair{MovePace::Careful, 1814}}) {
        CAPTURE(static_cast<int>(pace));
        // orders.md 10 says (10, 50) to (110, 50); on a grid the A* path's first waypoint is the next cell's
        // centre (#143), which would add a 0.4 m dog-leg. Cell centres one metre on keep the walk straight.
        World w = makeWorld({{0, {11, 51}, DummyT}});
        w.submit(move(0, 0, w.tick(), {111, 51}, pace));
        const int ticks = ticksToArrive(w, 3000);
        CHECK(ticks >= expected - 1);
        CHECK(ticks <= expected + 1);
        CHECK(w.squads()[0].pace == pace);
    }
}

TEST_CASE("orders: T-PACE-1 walk_mps loads, is hashed and checked; a World without combat rules keeps 1.6") {
    CHECK(tables().combat->walkMps == Scalar(2.2));
    DataTables changed = tables();
    changed.combat->walkMps = Scalar(2.3);
    CHECK(changed.contentHash() != tables().contentHash());

    for (const char* bad : {"\"walk_mps\": 0.0", "\"walk_mps\": \"2.2\""}) {
        std::string text = repoCombatRules();
        const std::string_view good = "\"walk_mps\": 2.2";
        const auto at = text.find(good);
        REQUIRE(at != std::string::npos);
        text.replace(at, good.size(), bad);
        DataLoadResult r;
        parseTestFormations(r);
        parseCombatRulesJson(text, "combat_rules.json", r);
        CHECK_FALSE(r.ok());
    }
    {
        std::string text = repoCombatRules();
        const std::string_view line = "\"walk_mps\": 2.2,";
        const auto at = text.find(line);
        REQUIRE(at != std::string::npos);
        text.erase(at, line.size());
        DataLoadResult r;
        parseTestFormations(r);
        parseCombatRulesJson(text, "combat_rules.json", r);
        CHECK_FALSE(r.ok()); // required
    }
    // Without combat rules (no data) the 1.6 m/s of WorldConfig applies: 1,247 ticks for 100 m.
    World w({.seed = 1, .formations = &testFormations()});
    Command sp;
    sp.type = CommandType::SpawnSquad;
    sp.target = {10, 50};
    sp.count = 1;
    w.submit(sp);
    w.step();
    WorldTestAccess::place(w, 0, {10, 50});
    w.submit(move(0, 0, w.tick(), {110, 50}, MovePace::Normal));
    const int ticks = ticksToArrive(w, 3000);
    CHECK(ticks >= 1246);
    CHECK(ticks <= 1248);
}

TEST_CASE("orders: T-ORD-1 pace speed, tracked vehicle") {
    const Scalar maxSpeed = Scalar(36) / Scalar(3.6); // speed_offroad_kmh
    for (const auto& [pace, cap] :
         {std::pair{MovePace::Careful, Scalar(0.5)}, std::pair{MovePace::Fast, Scalar(1)},
          std::pair{MovePace::Normal, Scalar(1)}}) {
        CAPTURE(static_cast<int>(pace));
        World w = makeWorld({{0, {20, 100}, TankT}});
        w.submit(move(0, 0, w.tick(), {320, 100}, pace));
        Scalar top = 0;
        int n = 0;
        for (; n < 2000 && (n == 0 || w.squads()[0].moving); ++n) {
            w.step();
            top = std::max(top, w.soldierSpeed(0));
            CHECK(w.soldierSpeed(0) <= maxSpeed * cap + Scalar(1e-4));
        }
        CHECK_FALSE(w.squads()[0].moving);
        CHECK(top > maxSpeed * cap * Scalar(0.95)); // it did reach its paced top speed on 300 m
    }
}

TEST_CASE("orders: T-ORD-2 pace changes how far a mover is seen") {
    struct Case {
        MovePace pace;
        Scalar x;
        bool spotted;
    };
    for (const Case& c : {Case{MovePace::Careful, 300, false}, Case{MovePace::Normal, 300, true},
                          Case{MovePace::Fast, 450, true}, Case{MovePace::Normal, 450, false}}) {
        CAPTURE(static_cast<int>(c.pace));
        CAPTURE(c.x);
        World w = makeWorld({{0, {0, 0}, DummyT}, {1, {c.x, 0}, DummyT}});
        w.submit(move(1, 1, w.tick(), {c.x, 100}, c.pace));
        w.stepN(5 - w.tick()); // through tick 4: tick 0 saw both standing, out of range
        CHECK(w.spottedUntil(0, 1) == kNeverTick);
        w.step(); // tick 5 sees tick 4's movement
        if (c.spotted) {
            CHECK(w.spottedUntil(0, 1) == 5 + 60);
        } else {
            w.stepN(200 - w.tick());
            CHECK(w.spottedUntil(0, 1) == kNeverTick);
        }
    }
}

TEST_CASE("orders: T-ORD-3 fast holds fire while moving") {
    for (const MovePace pace : {MovePace::Fast, MovePace::Normal}) {
        CAPTURE(static_cast<int>(pace));
        World w = makeWorld({{0, {0, 0}, SoldierT}, {1, {0, 100}, DummyT}});
        w.submit(move(0, 0, w.tick(), {200, 0}, pace));
        int shotsMoving = 0;
        Tick ended = kNeverTick;
        for (int n = 0; n < 4000 && ended == kNeverTick; ++n) {
            w.step();
            shotsMoving += count(w, CombatEventType::Shot, 0);
            if (pace == MovePace::Fast) CHECK(w.soldierTarget(0) == kNoTarget); // drops it, picks none
            if (!w.squads()[0].moving) ended = w.tick() - 1;
        }
        REQUIRE(ended != kNeverTick);
        if (pace == MovePace::Normal) {
            CHECK(shotsMoving > 0);
            continue;
        }
        CHECK(shotsMoving == 0);
        w.step(); // the tick after the move ended
        CHECK(count(w, CombatEventType::Shot, 0) == 1);
        CHECK(w.soldierTarget(0) == 1);
    }
}

TEST_CASE("orders: T-ORD-4 careful halts on contact") {
    {
        World w = makeWorld({{0, {0, 0}, SoldierT}, {1, {300, 0}, DummyT}});
        w.submit(move(0, 0, w.tick(), {200, 0}, MovePace::Careful));
        int halts = 0;
        Tick haltTick = kNeverTick;
        for (int n = 0; n < 3000 && (n == 0 || w.squads()[0].moving); ++n) {
            w.step();
            const int h = count(w, CombatEventType::ContactHalt, 0);
            halts += h;
            if (h) {
                haltTick = w.tick() - 1;
                CHECK(haltTick % 5 == 0); // contact comes with spotting, every 5 ticks
                CHECK(w.spottedBy(0, 1));
            }
        }
        CHECK_FALSE(w.squads()[0].moving);
        CHECK(halts == 1);
        REQUIRE(haltTick != kNeverTick);
        const Vec2 at = w.soldierPosition(0);
        const Scalar d = length(w.soldierPosition(1) - at);
        CHECK(d >= Scalar(239.75));
        CHECK(d <= Scalar(240.01));
        for (int n = 0; n < 100; ++n) {
            w.step();
            CHECK(count(w, CombatEventType::ContactHalt) == 0);
        }
        CHECK(w.soldierPosition(0) == at);
        CHECK(w.squads()[0].pace == MovePace::Careful); // halting keeps the pace
    }
    {
        // Normal pace: no halt, A walks all the way (shooting B on the way) and no ContactHalt goes out.
        World w = makeWorld({{0, {0, 0}, SoldierT}, {1, {300, 0}, DummyT}});
        w.submit(move(0, 0, w.tick(), {200, 0}, MovePace::Normal));
        int halts = 0;
        for (int n = 0; n < 3000 && (n == 0 || w.squads()[0].moving); ++n) {
            w.step();
            halts += count(w, CombatEventType::ContactHalt);
        }
        CHECK(halts == 0);
        CHECK_FALSE(w.squads()[0].moving);
        // (200, 0) is clamped into the map's edge cell centres: (200, 1).
        CHECK(w.squads()[0].destination == Vec2{200, 1});
        CHECK(length(w.soldierPosition(0) - w.squads()[0].destination) <= Scalar(0.25));
    }
}

TEST_CASE("orders: a careful move ordered in contact halts the same tick") {
    World w = makeWorld({{0, {0, 0}, SoldierT}, {1, {100, 0}, DummyT}});
    w.stepN(10 - w.tick()); // B (100 m, stationary R = 240) is spotted on tick 5
    REQUIRE(w.spottedBy(0, 1));
    w.submit(move(0, 0, w.tick(), {0, 200}, MovePace::Careful));
    w.step();
    CHECK(count(w, CombatEventType::ContactHalt, 0) == 1);
    CHECK_FALSE(w.squads()[0].moving);
}

TEST_CASE("orders: ContactHalt is not sent for Stop or arrival, and an unarmed squad has no contact") {
    World w = makeWorld({{0, {0, 0}, DummyT}, {1, {100, 0}, DummyT}});
    w.submit(move(0, 0, w.tick(), {0, 20}, MovePace::Careful)); // unarmed: never in contact
    int halts = 0;
    for (int n = 0; n < 1000 && (n == 0 || w.squads()[0].moving); ++n) {
        w.step();
        halts += count(w, CombatEventType::ContactHalt);
    }
    CHECK_FALSE(w.squads()[0].moving); // arrived
    w.submit(move(0, 0, w.tick(), {0, 40}, MovePace::Careful));
    w.stepN(5);
    Command stop;
    stop.tick = w.tick();
    stop.type = CommandType::Stop;
    w.submit(stop);
    w.step();
    halts += count(w, CombatEventType::ContactHalt);
    CHECK_FALSE(w.squads()[0].moving);
    CHECK(halts == 0);
}

TEST_CASE("orders: a Move with an out-of-range pace is ignored") {
    World w = makeWorld({{0, {10, 50}, DummyT}});
    const std::uint64_t before = w.stateHash();
    w.submit(move(0, 0, w.tick(), {110, 50}, static_cast<MovePace>(7)));
    w.step();
    CHECK_FALSE(w.squads()[0].moving);
    CHECK(w.squads()[0].pace == MovePace::Normal);
    CHECK(w.soldierPosition(0) == Vec2{10, 50});
    CHECK(before != w.stateHash()); // the tick moved on, nothing else: compare with a twin that got nothing
    World twin = makeWorld({{0, {10, 50}, DummyT}});
    twin.step();
    CHECK(twin.stateHash() == w.stateHash());
}

TEST_CASE("orders: pace is state: in the hash") {
    World a = makeWorld({{0, {10, 50}, DummyT}});
    World b = makeWorld({{0, {10, 50}, DummyT}});
    a.submit(move(0, 0, a.tick(), {10, 50.1}, MovePace::Normal));
    b.submit(move(0, 0, b.tick(), {10, 50.1}, MovePace::Careful));
    a.step();
    b.step();
    CHECK(a.stateHash() != b.stateHash());
}

TEST_CASE("orders: a replay with every pace and a contact halt reproduces the match") {
    // Commands only (no test set-up), so the command log is the whole match.
    const WorldConfig cfg{.seed = 7, .data = &tables(), .grid = &openGrid()};
    World w(cfg);
    w.submit(spawn(0, {20, 20}, SoldierT)); // squad 0: careful toward squad 2, halts on contact
    w.submit(spawn(0, {20, 60}, DummyT));   // squad 1: fast, then normal
    w.submit(spawn(1, {300, 20}, DummyT));  // squad 2: stationary target
    w.submit(move(0, 0, 1, {250, 20}, MovePace::Careful));
    w.submit(move(0, 1, 1, {120, 60}, MovePace::Fast));
    w.submit(move(0, 1, 300, {120, 120}, MovePace::Normal));
    w.submit(move(0, 1, 301, {0, 0}, static_cast<MovePace>(9))); // ignored, recorded all the same
    int halts = 0;
    for (int n = 0; n < 1500; ++n) {
        w.step();
        halts += count(w, CombatEventType::ContactHalt, 0);
    }
    REQUIRE(halts == 1);
    const World r = World::fromReplay(w.replay(), w.tick(), cfg);
    CHECK(r.stateHash() == w.stateHash());
    CHECK(r.squads()[0].pace == MovePace::Careful);
    CHECK(r.squads()[1].pace == MovePace::Normal);
}

// Lead ruling (#118, #121): pace is sticky; a broken squad moves by the Fast pace rule (3.3 m/s, never halts
// on contact) whatever its ordered pace, and the ordered pace is kept for after the rally.
TEST_CASE("orders: a squad that breaks on a careful move runs fast and keeps its pace") {
    World w = makeWorld({{0, {100, 100}, SoldierT}, {1, {100, 500}, DummyT}});
    // A careful move is under way (B is out of sight, so no contact halt); then B appears 100 m away and the
    // squad breaks (the test hook flips the flag, no run is started).
    w.submit(move(0, 0, w.tick(), {100, 250}, MovePace::Careful));
    w.step();
    REQUIRE(w.squads()[0].moving);
    WorldTestAccess::place(w, 1, {100, 200});
    WorldTestAccess::setSuppression(w, 0, Scalar(85), SuppressionState::Pinned, w.tick(), Vec2{100, 300});
    WorldTestAccess::setBroken(w, 0, true);
    for (int n = 0; n < 60 && !w.spottedBy(0, 1); ++n)
        w.step();
    REQUIRE(w.spottedBy(0, 1)); // in contact now (a careful squad would have halted)
    REQUIRE(w.squads()[0].broken);
    REQUIRE(w.squads()[0].moving);
    CHECK(w.squads()[0].pace == MovePace::Careful);
    CHECK(count(w, CombatEventType::ContactHalt) == 0);
    int halts = 0;
    for (int n = 0; n < 10; ++n) {
        const Vec2 was = w.soldierPosition(0);
        w.step();
        halts += count(w, CombatEventType::ContactHalt);
        CHECK(length(w.soldierPosition(0) - was) ==
              doctest::Approx(3.3 / 20).epsilon(1e-4)); // fast, not careful (0.055) or normal (0.11)
    }
    CHECK(halts == 0);
    CHECK(w.squads()[0].pace == MovePace::Careful);
}

// ---- S2 (#119): fire control, orders.md 4 ----

namespace {

// T-ORD-5/6: two 4-soldier squads 150 m apart, spawned on tick 0 (a new world steps from tick 0).
// `aFirst`: A is squad 0 (lower soldier indices) or squad 1.
struct TwoSquads {
    World w;
    std::uint32_t a, b;
};

TwoSquads twoSquads(bool aFirst, FireMode aMode, FireMode bMode) {
    TwoSquads s{World({.seed = 3, .data = &tables(), .grid = &openGrid()}), aFirst ? 0u : 1u,
                aFirst ? 1u : 0u};
    const Command sa = spawn(0, {100, 100}, Squad4T), sb = spawn(1, {100, 250}, Squad4T);
    s.w.submit(aFirst ? sa : sb);
    s.w.submit(aFirst ? sb : sa);
    s.w.submit(setFireMode(0, s.a, 0, aMode));
    s.w.submit(setFireMode(1, s.b, 0, bMode));
    return s;
}

} // namespace

TEST_CASE("orders: return_fire_s loads from combat_rules.json and is in the content hash") {
    CHECK(tables().combat->returnFireS == Scalar(5.0));
    DataTables changed = tables();
    changed.combat->returnFireS = Scalar(6);
    CHECK(changed.contentHash() != tables().contentHash());

    std::string text = repoCombatRules();
    const auto at = text.find("\"return_fire_s\": 5.0");
    REQUIRE(at != std::string::npos);
    text.replace(at, 20, "\"return_fire_s\": \"5\"");
    DataLoadResult r;
    parseTestFormations(r);
    parseCombatRulesJson(text, "combat_rules.json", r);
    CHECK_FALSE(r.ok());
}

TEST_CASE("orders: T-ORD-5 hold fire") {
    TwoSquads s = twoSquads(true, FireMode::HoldFire, FireMode::FireAtWill);
    int aShots = 0, bShots = 0;
    for (int n = 0; n < 400; ++n) {
        s.w.step();
        aShots += int(shotsBy(s.w, s.a).size());
        bShots += int(shotsBy(s.w, s.b).size());
        for (const auto m : s.w.squads()[s.a].members)
            CHECK(s.w.soldierTarget(m) == kNoTarget); // picks none
    }
    CHECK(aShots == 0);
    CHECK(bShots > 0);
    CHECK(s.w.squads()[s.a].fireMode == FireMode::HoldFire);
}

TEST_CASE("orders: T-ORD-6 return fire answers only fire at this squad") {
    // Both spawn orders: lastShotSquad is read as of the start of the tick, so A answers exactly one tick
    // after B's first shot whether A's soldiers come before or after B's in index order.
    for (const bool aFirst : {true, false}) {
        CAPTURE(aFirst);
        TwoSquads s = twoSquads(aFirst, FireMode::ReturnFire, FireMode::HoldFire);
        World& w = s.w;
        w.submit(setFireMode(1, s.b, 200, FireMode::FireAtWill));
        w.submit(setFireMode(1, s.b, 400, FireMode::HoldFire));
        Tick aFirstShot = kNeverTick, bFirstShot = kNeverTick, aLastShot = kNeverTick;
        int aShots = 0;
        while (w.tick() < 800) {
            // The record A's shots must match, as it stood at the start of this tick.
            std::vector<std::uint32_t> lastSquad;
            std::vector<Tick> lastTick;
            for (std::uint32_t i = 0; i < w.soldierCount(); ++i) {
                lastSquad.push_back(w.soldierLastShotSquad(i));
                lastTick.push_back(w.soldierLastShotTick(i));
            }
            const Tick now = w.tick();
            w.step();
            if (!shotsBy(w, s.b).empty() && bFirstShot == kNeverTick) bFirstShot = now;
            for (const auto& e : shotsBy(w, s.a)) {
                ++aShots;
                if (aFirstShot == kNeverTick) aFirstShot = now;
                aLastShot = now;
                REQUIRE(inSquad(w, s.b, e.target));
                CHECK(lastSquad[e.target] == s.a);
                CHECK(lastTick[e.target] != kNeverTick);
                CHECK(now - lastTick[e.target] <= 100);
            }
            if (now < 200) CHECK(aShots == 0);
        }
        REQUIRE(bFirstShot != kNeverTick);
        REQUIRE(aFirstShot != kNeverTick);
        CHECK(bFirstShot == 200);
        CHECK(aFirstShot == bFirstShot + 1);
        CHECK(aLastShot <= 520);
        // The record: B's soldiers last shot at A.
        for (const auto m : w.squads()[s.b].members)
            if (w.soldierLastShotTick(m) != kNeverTick) CHECK(w.soldierLastShotSquad(m) == s.a);
    }
}

TEST_CASE("orders: T-ORD-6 return fire is per squad") {
    // A (return fire) and C (fire at will) are player 0, C 20 m east of A; B engages C only.
    World w({.seed = 5, .data = &tables(), .grid = &openGrid()});
    w.submit(spawn(0, {100, 100}, Squad4T)); // A = 0
    w.submit(spawn(0, {120, 100}, Squad4T)); // C = 1
    w.submit(spawn(1, {100, 250}, Squad4T)); // B = 2
    w.submit(setFireMode(0, 0, 0, FireMode::ReturnFire));
    w.submit(engage(1, 2, 0, 1));
    int aShots = 0, bShots = 0;
    for (int n = 0; n < 400; ++n) {
        w.step();
        aShots += int(shotsBy(w, 0).size());
        for (const auto& e : shotsBy(w, 2)) {
            ++bShots;
            CHECK(inSquad(w, 1, e.target)); // B's focus
        }
    }
    CHECK(bShots > 0);
    CHECK(aShots == 0);
}

TEST_CASE("orders: T-ORD-7 engage") {
    // A at (0, 0); enemy one-soldier squads B at (100, 0) and C at (0, 200) with 1 hp, unarmed, spotted.
    World w = makeWorld({{0, {0, 0}, SoldierT}, {1, {100, 0}, DummyT}, {1, {0, 200}, FrailT}});
    while (w.tick() < 100) {
        w.step();
        for (const auto& e : shotsBy(w, 0))
            CHECK(e.target == 1); // nearest
    }
    REQUIRE(w.spottedBy(0, 2));
    REQUIRE(w.soldierTarget(0) == 1);
    w.submit(engage(0, 0, 100, 2));
    w.step();
    CHECK(w.squads()[0].focusSquad == 2);
    CHECK(w.squads()[0].fireMode == FireMode::FireAtWill);
    // From A's next ready tick every shot is at C, until C dies (it does on its first hit).
    int atC = 0;
    for (int n = 0; n < 2000 && w.soldierAlive(2); ++n) {
        w.step();
        for (const auto& e : shotsBy(w, 0)) {
            CHECK(e.target == 2);
            ++atC;
        }
    }
    REQUIRE_FALSE(w.soldierAlive(2));
    CHECK(atC > 0);
    // C died in the last step's damage; the focus is cleared in the next step's targeting, and A goes back
    // to B.
    int atB = 0;
    for (int n = 0; n < 40; ++n) {
        w.step();
        CHECK(w.squads()[0].focusSquad == kNoSquad);
        for (const auto& e : shotsBy(w, 0)) {
            CHECK(e.target == 1);
            ++atB;
        }
    }
    CHECK(atB > 0);

    // Invalid targets: A's own squad, a squad that does not exist, the dead C. Each is dropped with
    // OrderDropped and changes nothing (the fire mode stays ReturnFire, no focus).
    w.submit(setFireMode(0, 0, w.tick(), FireMode::ReturnFire));
    w.step();
    for (const std::uint32_t bad : {0u, 99u, 2u, kNoSquad}) {
        CAPTURE(bad);
        w.submit(engage(0, 0, w.tick(), bad));
        w.step();
        CHECK(count(w, CombatEventType::OrderDropped, 0) == 1);
        for (const auto& e : w.events())
            if (e.type == CombatEventType::OrderDropped) CHECK(e.order == CommandType::Engage);
        CHECK(w.squads()[0].focusSquad == kNoSquad);
        CHECK(w.squads()[0].fireMode == FireMode::ReturnFire);
    }
}

TEST_CASE("orders: T-ORD-7 engage sets fire at will") {
    World w = makeWorld({{0, {0, 0}, SoldierT}, {1, {100, 0}, DummyT}});
    w.submit(setFireMode(0, 0, w.tick(), FireMode::HoldFire));
    int shots = 0;
    for (int n = 0; n < 60; ++n) {
        w.step();
        shots += count(w, CombatEventType::Shot, 0);
    }
    REQUIRE(shots == 0);
    w.submit(engage(0, 0, w.tick(), 1));
    w.step();
    CHECK(count(w, CombatEventType::Shot, 0) == 1); // cooldown 0 all along: fires on the same tick
    CHECK(w.squads()[0].fireMode == FireMode::FireAtWill);
    CHECK(w.squads()[0].focusSquad == 1);
}

TEST_CASE("orders: a focus out of reach is kept; the nearest allowed target is shot meanwhile") {
    // C at 450 m is out of range and unspotted: Engage is accepted and A keeps shooting B.
    World w = makeWorld({{0, {0, 0}, SoldierT}, {1, {100, 0}, DummyT}, {1, {0, 450}, DummyT}});
    REQUIRE_FALSE(w.spottedBy(0, 2));
    w.submit(engage(0, 0, w.tick(), 2));
    int shots = 0;
    for (int n = 0; n < 60; ++n) {
        w.step();
        CHECK(count(w, CombatEventType::OrderDropped) == 0);
        for (const auto& e : shotsBy(w, 0)) {
            CHECK(e.target == 1);
            ++shots;
        }
        CHECK(w.squads()[0].focusSquad == 2);
    }
    CHECK(shots > 0);
}

TEST_CASE("orders: SetFireMode and Move keep the focus; Stop and breaking clear it") {
    World w = makeWorld({{0, {0, 0}, SoldierT}, {1, {100, 0}, DummyT}, {1, {0, 200}, DummyT}});
    w.submit(engage(0, 0, w.tick(), 2));
    w.step();
    REQUIRE(w.squads()[0].focusSquad == 2);

    // Hold fire pauses the focus: no shots, focus kept. Fire at will resumes on C.
    w.submit(setFireMode(0, 0, w.tick(), FireMode::HoldFire));
    for (int n = 0; n < 40; ++n) {
        w.step();
        CHECK(count(w, CombatEventType::Shot, 0) == 0);
    }
    CHECK(w.squads()[0].focusSquad == 2);
    w.submit(setFireMode(0, 0, w.tick(), FireMode::FireAtWill));
    w.step();
    REQUIRE(count(w, CombatEventType::Shot, 0) == 1);
    CHECK(w.soldierTarget(0) == 2);

    w.submit(move(0, 0, w.tick(), {0, 20}, MovePace::Normal));
    w.step();
    CHECK(w.squads()[0].focusSquad == 2);

    w.submit(stop(0, 0, w.tick()));
    w.step();
    CHECK(w.squads()[0].focusSquad == kNoSquad);

    w.submit(engage(0, 0, w.tick(), 2));
    w.step();
    REQUIRE(w.squads()[0].focusSquad == 2);
    WorldTestAccess::setSuppression(w, 0, Scalar(85), SuppressionState::Pinned, w.tick(), Vec2{0, 200});
    w.step();
    REQUIRE(w.squads()[0].broken);
    CHECK(w.squads()[0].focusSquad == kNoSquad);
}

// Lead ruling (#119): only the player's Stop clears the focus; a contact halt (orders.md 3 rule 4) keeps it.
TEST_CASE("orders: a contact halt keeps the focus") {
    World w = makeWorld({{0, {0, 0}, SoldierT}, {1, {300, 0}, DummyT}});
    w.submit(engage(0, 0, w.tick(), 1));
    w.submit(move(0, 0, w.tick(), {200, 0}, MovePace::Careful));
    int halts = 0;
    for (int n = 0; n < 2000 && halts == 0; ++n) {
        w.step();
        halts += count(w, CombatEventType::ContactHalt, 0);
    }
    REQUIRE(halts == 1);
    CHECK_FALSE(w.squads()[0].moving);
    CHECK(w.squads()[0].focusSquad == 1);
}

TEST_CASE("orders: T-ORD-11 fire orders for another player's squad, and out-of-range values, are ignored") {
    World w = makeWorld({{0, {0, 0}, SoldierT}, {1, {100, 0}, DummyT}, {1, {0, 200}, DummyT}});
    World twin = makeWorld({{0, {0, 0}, SoldierT}, {1, {100, 0}, DummyT}, {1, {0, 200}, DummyT}});
    // Player 1 orders player 0's squad (valid and invalid targets alike); player 0 sends bad enum values.
    w.submit(setFireMode(1, 0, w.tick(), FireMode::HoldFire));
    w.submit(engage(1, 0, w.tick(), 1));
    w.submit(engage(1, 0, w.tick(), 99));
    w.submit(face(1, 0, w.tick(), {0, 50}));
    w.submit(fallBack(1, 0, w.tick()));
    w.submit(setFireMode(0, 0, w.tick(), static_cast<FireMode>(9)));
    Command badType = stop(0, 0, w.tick());
    badType.type = static_cast<CommandType>(42);
    w.submit(badType);
    for (int n = 0; n < 60; ++n) {
        w.step();
        twin.step();
        CHECK(count(w, CombatEventType::OrderDropped) == 0);
        CHECK(w.stateHash() == twin.stateHash());
    }
    CHECK(w.squads()[0].fireMode == FireMode::FireAtWill);
    CHECK(w.squads()[0].focusSquad == kNoSquad);
}

TEST_CASE("orders: fire mode and focus are state: in the hash") {
    World a = makeWorld({{0, {0, 0}, DummyT}, {1, {300, 0}, DummyT}});
    World b = makeWorld({{0, {0, 0}, DummyT}, {1, {300, 0}, DummyT}});
    World c = makeWorld({{0, {0, 0}, DummyT}, {1, {300, 0}, DummyT}});
    b.submit(setFireMode(0, 0, b.tick(), FireMode::ReturnFire));
    c.submit(engage(0, 0, c.tick(), 1)); // fire mode stays FireAtWill, as in a: only the focus differs
    a.step();
    b.step();
    c.step();
    CHECK(a.stateHash() != b.stateHash());
    CHECK(a.stateHash() != c.stateHash());
}

TEST_CASE("orders: T-ORD-11 a replay with every command type reproduces the match") {
    // Commands only (no test set-up), so the command log is the whole match.
    const WorldConfig cfg{.seed = 11, .data = &tables(), .grid = &openGrid()};
    World w(cfg);
    w.submit(spawn(0, {100, 100}, Squad4T));  // 0
    w.submit(spawn(0, {140, 100}, Squad4T));  // 1
    w.submit(spawn(1, {100, 250}, Squad4T));  // 2
    w.submit(spawn(1, {200, 250}, SoldierT)); // 3
    w.submit(setFireMode(0, 0, 0, FireMode::ReturnFire));
    w.submit(setFireMode(1, 2, 0, FireMode::HoldFire));
    w.submit(engage(0, 1, 50, 3));
    w.submit(engage(0, 1, 60, 1)); // dropped: own squad
    w.submit(setFireMode(1, 2, 150, FireMode::FireAtWill));
    w.submit(move(0, 0, 200, {100, 60}, MovePace::Fast));
    w.submit(stop(0, 1, 300));
    w.submit(engage(1, 3, 320, 0));
    // S3 (#120): Face (infantry, tracked, and a wheeled one that is dropped) and Fall back.
    w.submit(spawn(0, {300, 100}, TankT));  // 4
    w.submit(spawn(0, {300, 160}, TruckT)); // 5
    w.submit(face(0, 4, 100, {400, 100}));
    w.submit(face(0, 5, 110, {400, 160})); // dropped: wheeled
    w.submit(face(0, 1, 350, {200, 100}));
    w.submit(fallBack(0, 0, 400));
    w.submit(fallBack(0, 1, 450));
    w.submit(stop(0, 1, 500));
    int dropped = 0, shots = 0;
    for (int n = 0; n < 600; ++n) {
        w.step();
        dropped += count(w, CombatEventType::OrderDropped);
        shots += count(w, CombatEventType::Shot);
    }
    CHECK(dropped == 2);
    CHECK(shots > 0);
    const World r = World::fromReplay(w.replay(), w.tick(), cfg);
    CHECK(r.stateHash() == w.stateHash());
    CHECK(r.squads()[0].fireMode == FireMode::ReturnFire);
    for (std::uint32_t s = 0; s < 6; ++s) {
        CHECK(r.squads()[s].fireMode == w.squads()[s].fireMode);
        CHECK(r.squads()[s].focusSquad == w.squads()[s].focusSquad);
        CHECK(r.squads()[s].fallingBack == w.squads()[s].fallingBack);
        CHECK(r.squads()[s].heading == w.squads()[s].heading);
    }
    // The tank turned to face (400, 100) from where it spawned (jittered), so about east.
    CHECK(w.soldierHeading(w.squads()[4].members[0]).x > Scalar(0.999));
}

// ---- S3 (#120): Face (orders.md 5) ----

namespace {

// Angle in radians between soldier i's heading and the bearing from it to `p`.
double angleTo(const World& w, std::uint32_t i, Vec2 p) {
    const Vec2 h = w.soldierHeading(i);
    const Vec2 d = p - w.soldierPosition(i);
    return std::abs(std::atan2(double(h.x) * d.y - double(h.y) * d.x, double(h.x) * d.x + double(h.y) * d.y));
}

} // namespace

TEST_CASE("orders: T-ORD-8 face, infantry line squad") {
    // A 5-man generic squad marches north in line to (101, 101) (a cell centre, so the A* path is straight),
    // then everyone is put exactly on the line's slots for a north heading.
    World w({.seed = 1, .data = &tables(), .grid = &openGrid()});
    Command sp;
    sp.type = CommandType::SpawnSquad;
    sp.target = {101, 81};
    sp.count = 5;
    w.submit(sp);
    Command mv = move(0, 0, 0, {101, 101}, MovePace::Normal);
    mv.formation = Formation::Line;
    w.submit(mv);
    w.step();
    for (int n = 0; n < 1000 && w.squads()[0].moving; ++n)
        w.step();
    REQUIRE_FALSE(w.squads()[0].moving);
    REQUIRE(w.squads()[0].heading.y > Scalar(0.999));
    const Vec2 northSlots[5] = {{101, 101}, {106, 101}, {96, 101}, {111, 101}, {91, 101}};
    for (std::uint32_t i = 0; i < 5; ++i)
        WorldTestAccess::place(w, i, northSlots[i]);

    w.submit(face(0, 0, w.tick(), {201, 101}));
    w.step();
    CHECK(count(w, CombatEventType::OrderDropped) == 0);
    CHECK(w.squads()[0].heading == Vec2{1, 0});
    const Vec2 eastSlots[5] = {{101, 101}, {101, 96}, {101, 106}, {101, 91}, {101, 111}};
    // T-ORD-8 says 200 ticks, but every follower is ahead of its new slot along the new heading, so the built
    // formation pace eases it off to 0.75 x 1.6 m/s (formations.md 4.3): the farthest man walks 14.1 m in
    // ~236 ticks. 250 tests the intent (reported to design to fix the number).
    for (int n = 0; n < 250 && w.squads()[0].moving; ++n) {
        w.step();
        CHECK(length(w.soldierPosition(0) - eastSlots[0]) <= Scalar(1e-4));
        CHECK(w.squads()[0].heading == Vec2{1, 0});
    }
    CHECK_FALSE(w.squads()[0].moving);
    for (std::uint32_t i = 0; i < 5; ++i) {
        CAPTURE(i);
        CHECK(length(w.soldierPosition(i) - eastSlots[i]) <= Scalar(0.25));
    }
    // The halt at the end of the turn takes cover against the new facing: Q is guessed 100 m east.
    REQUIRE(w.squadCoverThreat(0).has_value());
    CHECK(w.squadCoverThreat(0)->x > Scalar(190));

    // A point within arriveRadius of the leader: OrderDropped, nothing changes.
    w.submit(face(0, 0, w.tick(), {101, Scalar(101.1)}));
    w.step();
    CHECK(count(w, CombatEventType::OrderDropped, 0) == 1);
    for (const auto& e : w.events())
        if (e.type == CombatEventType::OrderDropped) CHECK(e.order == CommandType::Face);
    CHECK(w.squads()[0].heading == Vec2{1, 0});
    CHECK_FALSE(w.squads()[0].moving);
    for (std::uint32_t i = 0; i < 5; ++i)
        CHECK(length(w.soldierPosition(i) - eastSlots[i]) <= Scalar(0.25));
}

TEST_CASE("orders: T-ORD-8 face, a tracked vehicle pivots in place and a wheeled one refuses") {
    World w = makeWorld({{0, {101, 101}, TankT}, {0, {201, 201}, TruckT}});
    REQUIRE(w.soldierHeading(0) == Vec2{0, 1});
    const Vec2 start = w.soldierPosition(0);
    const Vec2 east{301, 101}; // 90 degrees to its right
    w.submit(face(0, 0, w.tick(), east));
    const Scalar turnRate = tables().chassis[static_cast<std::size_t>(Mobility::Tracked)].turnRate;
    const int limit = int(std::ceil(1.5707963 / double(turnRate) * 20)) + 1;
    int took = 0;
    for (int n = 1; n <= limit + 20 && took == 0; ++n) {
        w.step();
        if (angleTo(w, 0, east) <= 1e-3) took = n;
    }
    CAPTURE(limit);
    REQUIRE(took > 0);
    CHECK(took <= limit);
    CHECK(took >= limit - 2);
    CHECK(length(w.soldierPosition(0) - start) < Scalar(0.05));
    CHECK(w.squads()[0].heading == Vec2{1, 0});
    // Done: it holds that heading and does not steer back to its old rest point.
    const Vec2 faced = w.soldierHeading(0);
    for (int n = 0; n < 100; ++n)
        w.step();
    CHECK(w.soldierHeading(0) == faced);
    CHECK(length(w.soldierPosition(0) - start) < Scalar(0.05));

    // Wheeled: OrderDropped, heading unchanged.
    w.submit(face(0, 1, w.tick(), {201, 301}));
    w.submit(face(0, 1, w.tick(), {301, 201}));
    w.step();
    CHECK(count(w, CombatEventType::OrderDropped, 1) == 2);
    CHECK(w.soldierHeading(1) == Vec2{0, 1});
}

TEST_CASE("orders: Stop ends a pivot; a Move after Face drives normally") {
    World w = makeWorld({{0, {101, 101}, TankT}});
    w.submit(face(0, 0, w.tick(), {301, 101}));
    for (int n = 0; n < 10; ++n)
        w.step();
    const Vec2 part = w.soldierHeading(0);
    REQUIRE(part.x > Scalar(0.1));
    REQUIRE(part.x < Scalar(0.9));
    w.submit(stop(0, 0, w.tick()));
    for (int n = 0; n < 40; ++n)
        w.step();
    CHECK(w.soldierHeading(0) == part);

    w.submit(face(0, 0, w.tick(), {301, 101}));
    w.step();
    w.submit(move(0, 0, w.tick(), {101, 201}, MovePace::Normal));
    for (int n = 0; n < 1200 && (n == 0 || w.squads()[0].moving); ++n)
        w.step();
    CHECK_FALSE(w.squads()[0].moving);
    CHECK(length(w.soldierPosition(0) - Vec2{101, 201}) < Scalar(2));
}

TEST_CASE("orders: Face halts a moving squad where it stands") {
    World w = makeWorld({{0, {101, 101}, DummyT}});
    w.submit(move(0, 0, w.tick(), {101, 201}, MovePace::Normal));
    for (int n = 0; n < 40; ++n)
        w.step();
    REQUIRE(w.squads()[0].moving);
    const Vec2 at = w.soldierPosition(0);
    w.submit(face(0, 0, w.tick(), at + Vec2{-50, 0}));
    w.step();
    CHECK_FALSE(w.squads()[0].moving); // a one-man squad is on its slot at once
    CHECK(w.soldierPosition(0) == at);
    CHECK(w.squads()[0].heading == Vec2{-1, 0});
    CHECK(w.squads()[0].destination == at);
}

TEST_CASE("orders: Face at a point off the map or not finite is dropped") {
    World w = makeWorld({{0, {101, 101}, DummyT}});
    const Scalar inf = std::numeric_limits<Scalar>::infinity();
    const Scalar nan = std::numeric_limits<Scalar>::quiet_NaN();
    for (const Vec2 p : {Vec2{-5, 101}, Vec2{101, 512}, Vec2{inf, 101}, Vec2{101, nan}}) {
        CAPTURE(p.x);
        CAPTURE(p.y);
        w.submit(face(0, 0, w.tick(), p));
        w.step();
        CHECK(count(w, CombatEventType::OrderDropped, 0) == 1);
        CHECK(w.squads()[0].heading == Vec2{0, 1});
        CHECK_FALSE(w.squads()[0].moving);
    }
}

// ---- S3 (#120): Fall back (orders.md 6) ----

namespace {

// T-ORD-9's squad A: four rifle soldiers (0-3) with centroid (100, 100), heading north, and optionally an
// enemy unarmed soldier (4) at (100, 200). After this the world is at tick 1.
World makeFallBackWorld(bool enemy) {
    World w({.seed = 1, .data = &tables(), .grid = &openGrid()});
    w.submit(spawn(0, {100, 100}, Squad4T));
    if (enemy) w.submit(spawn(1, {100, 200}, DummyT));
    w.step();
    const Vec2 at[5] = {{95, 100}, {105, 100}, {100, 95}, {100, 105}, {100, 200}};
    for (std::uint32_t i = 0; i < (enemy ? 5u : 4u); ++i)
        WorldTestAccess::place(w, i, at[i]);
    return w;
}

Vec2 centroid(const World& w, std::uint32_t squad) {
    Vec2 sum{};
    Scalar n = 0;
    for (const auto m : w.squads()[squad].members)
        if (w.soldierAlive(m)) {
            sum = sum + w.soldierPosition(m);
            n += 1;
        }
    return sum * (Scalar(1) / n);
}

} // namespace

TEST_CASE("orders: T-ORD-9 fall back") {
    World w = makeFallBackWorld(true);
    w.step(); // the enemy is spotted
    REQUIRE(w.spottedBy(0, 4));
    w.submit(engage(0, 0, w.tick(), 1));
    w.submit(fallBack(0, 0, w.tick()));
    w.step();
    const Squad& a = w.squads()[0];
    CHECK(a.destination == Vec2{100, 50});
    CHECK(a.pace == MovePace::Fast);
    CHECK(a.fallingBack);
    CHECK(a.moving);
    CHECK(a.focusSquad == kNoSquad);
    CHECK(a.fireMode == FireMode::FireAtWill);
    CHECK(shotsBy(w, 0).empty());
    int ticks = 0;
    while (w.squads()[0].fallingBack && ticks < 1000) {
        w.step();
        ++ticks;
        CHECK(shotsBy(w, 0).empty());
    }
    REQUIRE_FALSE(w.squads()[0].fallingBack);
    CHECK_FALSE(w.squads()[0].moving);
    CHECK(length(w.soldierPosition(0) - Vec2{100, 50}) < Scalar(5)); // the leader's wedge point
    // ~50 m at 3.3 m/s is ~303 ticks; formation followers take a little longer.
    CHECK(ticks > 300);
    CHECK(ticks < 420);
    w.step();
    CHECK_FALSE(shotsBy(w, 0).empty()); // fights again the tick after
}

TEST_CASE("orders: T-ORD-9 fall back with no enemy spotted runs against the heading") {
    World w = makeFallBackWorld(false);
    w.submit(fallBack(0, 0, w.tick()));
    w.step();
    CHECK(w.squads()[0].destination == Vec2{100, 50});
    CHECK(w.squads()[0].fallingBack);
}

TEST_CASE("orders: T-ORD-9 FallBack again recomputes; Stop and Move end the run") {
    World w = makeFallBackWorld(true);
    w.step();
    w.submit(fallBack(0, 0, w.tick()));
    for (int n = 0; n < 100; ++n)
        w.step();
    REQUIRE(w.squads()[0].fallingBack);
    // Push the threat sideways so the recomputed run points somewhere new.
    WorldTestAccess::place(w, 4, {200, 100});
    for (int n = 0; n < 6; ++n) // spotting refreshes every 5 ticks
        w.step();
    REQUIRE(w.spottedBy(0, 4));
    const Vec2 c = centroid(w, 0);
    w.submit(fallBack(0, 0, w.tick()));
    w.step();
    const Vec2 away = c - Vec2{200, 100};
    const Vec2 expect = c + away * (Scalar(50) / length(away));
    CHECK(w.squads()[0].destination.x == doctest::Approx(expect.x).epsilon(1e-5));
    CHECK(w.squads()[0].destination.y == doctest::Approx(expect.y).epsilon(1e-5));
    CHECK(w.squads()[0].fallingBack);

    w.submit(stop(0, 0, w.tick()));
    w.step();
    CHECK_FALSE(w.squads()[0].moving);
    CHECK_FALSE(w.squads()[0].fallingBack);

    w.submit(fallBack(0, 0, w.tick()));
    w.step();
    REQUIRE(w.squads()[0].fallingBack);
    w.submit(move(0, 0, w.tick(), {100, 150}, MovePace::Normal));
    w.step();
    CHECK(w.squads()[0].moving);
    CHECK_FALSE(w.squads()[0].fallingBack);
    CHECK(w.squads()[0].pace == MovePace::Normal);

    w.submit(fallBack(0, 0, w.tick()));
    w.step();
    REQUIRE(w.squads()[0].fallingBack);
    w.submit(face(0, 0, w.tick(), w.soldierPosition(0) + Vec2{0, 50}));
    w.step();
    CHECK_FALSE(w.squads()[0].fallingBack);
}

TEST_CASE("orders: a pinned soldier falling back runs at the fast pace") {
    // One unarmed soldier at a cell centre, pinned (value 70: pinned, not broken). Fall back (no enemy) runs
    // south at 2.2 x 1.5 = 3.3 m/s; a fast Move instead crawls at 3.3 x 0.2.
    for (const bool fallingBack : {true, false}) {
        CAPTURE(fallingBack);
        World w = makeWorld({{0, {101, 101}, DummyT}});
        WorldTestAccess::setSuppression(w, 0, Scalar(70), SuppressionState::Pinned, w.tick(), std::nullopt);
        w.submit(fallingBack ? fallBack(0, 0, w.tick()) : move(0, 0, w.tick(), {101, 51}, MovePace::Fast));
        for (int n = 0; n < 5; ++n)
            w.step();
        REQUIRE(w.soldierSuppressionState(0) == SuppressionState::Pinned);
        const Vec2 was = w.soldierPosition(0);
        w.step();
        const Scalar step = length(w.soldierPosition(0) - was);
        CHECK(step == doctest::Approx(fallingBack ? 0.165 : 0.033).epsilon(1e-3));
    }
}

TEST_CASE("orders: FallBack without combat rules is dropped") {
    World w({.seed = 1, .formations = &testFormations()});
    Command sp;
    sp.type = CommandType::SpawnSquad;
    sp.target = {100, 100};
    sp.count = 3;
    w.submit(sp);
    w.submit(fallBack(0, 0, 1));
    w.step();
    w.step();
    CHECK(count(w, CombatEventType::OrderDropped, 0) == 1);
    CHECK_FALSE(w.squads()[0].moving);
    CHECK_FALSE(w.squads()[0].fallingBack);
}

TEST_CASE("orders: fallingBack is state: in the hash") {
    // Same destination, pace and formation: only fallingBack differs.
    World a = makeWorld({{0, {101, 101}, DummyT}});
    World b = makeWorld({{0, {101, 101}, DummyT}});
    a.submit(fallBack(0, 0, a.tick()));
    b.submit(move(0, 0, b.tick(), {101, 51}, MovePace::Fast));
    a.step();
    b.step();
    REQUIRE(a.squads()[0].destination == b.squads()[0].destination);
    CHECK(a.stateHash() != b.stateHash());
}

// ---- S4 (#121): broken squads and player orders, orders.md 6.2 rule B ----

namespace {

// T-SUP-3's squad: four men (squad 0, soldiers 0-3) at a cell centre, an unarmed enemy 50 m east (squad 1,
// spotted, in range), every man at 85 and pinned with `threat` as lastThreat (nullopt: none). One step
// breaks it; with a threat it starts running at once. After this the world is at tick 2.
struct BrokenSquad {
    World w;
    Vec2 home;
    explicit BrokenSquad(std::optional<Vec2> threat = std::nullopt, bool withThreat = true)
        : w({.seed = 121, .data = &tables(), .grid = &openGrid()}), home(GameplayGrid::cellCentre(128, 128)) {
        w.submit(spawn(0, home, Squad4T));
        w.submit(spawn(1, home + Vec2{50, 0}, DummyT));
        w.step();
        const std::optional<Vec2> t =
            withThreat ? std::optional<Vec2>(threat.value_or(home + Vec2{100, 0})) : std::nullopt;
        for (std::uint32_t i = 0; i < 4; ++i)
            WorldTestAccess::setSuppression(w, i, 85, SuppressionState::Pinned, w.tick(), t);
        w.step();
    }
    Vec2 centroid() const {
        Vec2 sum{};
        for (std::uint32_t i = 0; i < 4; ++i)
            sum = sum + w.soldierPosition(i);
        return sum * Scalar(0.25);
    }
    // The leader's distance moved by the next step.
    Scalar leaderStep() {
        const Vec2 was = w.soldierPosition(w.squads()[0].leader);
        w.step();
        return length(w.soldierPosition(w.squads()[0].leader) - was);
    }
};

// SquadRallied for squad 0 in the last step (`count()` reads other events' squad from the shooter).
bool rallyEvent(const World& w) {
    return std::any_of(w.events().begin(), w.events().end(), [](const CombatEvent& e) {
        return e.type == CombatEventType::SquadRallied && e.squad == 0;
    });
}

bool firedBy(const World& w, std::uint32_t squad) {
    return !shotsBy(w, squad).empty();
}

} // namespace

TEST_CASE("orders: T-ORD-10 a broken squad runs, accepts what keeps it running and drops the rest") {
    BrokenSquad b;
    World& w = b.w;
    REQUIRE(w.squads()[0].broken);
    REQUIRE(w.squads()[0].hasRunFrom);
    // The break itself is the run: fast (the pace rule), no fire, fallingBack, the ordered pace untouched.
    CHECK(w.squads()[0].moving);
    CHECK(w.squads()[0].fallingBack);
    CHECK(w.squads()[0].pace == MovePace::Normal);
    // Every member is pinned, yet the leader moves 0.165 m a tick (3.3 m/s).
    CHECK(w.soldierSuppressionState(0) == SuppressionState::Pinned);
    CHECK(b.leaderStep() == doctest::Approx(3.3 / 20).epsilon(1e-3));

    const Vec2 c = b.centroid();
    const Vec2 runFrom = w.squads()[0].runFrom;
    const Vec2 towards = (runFrom - c) * (Scalar(1) / length(runFrom - c));

    SUBCASE("a Move toward the threat is dropped and changes nothing") {
        const Vec2 dest = w.squads()[0].destination;
        w.submit(move(0, 0, w.tick(), c + Vec2{30, 0}, MovePace::Normal)); // 30 m east: toward
        w.step();
        CHECK(count(w, CombatEventType::OrderDropped, 0) == 1);
        CHECK(w.squads()[0].destination == dest);
        CHECK(w.squads()[0].pace == MovePace::Normal);
        CHECK(w.squads()[0].fallingBack);
    }
    SUBCASE("one metre closer to the threat is dropped, one metre further is a run") {
        w.submit(move(0, 0, w.tick(), c + towards, MovePace::Normal));
        w.step();
        CHECK(count(w, CombatEventType::OrderDropped, 0) == 1);
        const Vec2 c2 = b.centroid();
        w.submit(move(0, 0, w.tick(), c2 - (runFrom - c2) * (Scalar(1) / length(runFrom - c2)) * Scalar(40),
                      MovePace::Careful));
        w.step();
        CHECK(count(w, CombatEventType::OrderDropped, 0) == 0);
    }
    SUBCASE("a Move away is accepted as a run: fast whatever it said, still no Shot") {
        for (const MovePace asked : {MovePace::Careful, MovePace::Normal, MovePace::Fast}) {
            CAPTURE(int(asked));
            w.submit(move(0, 0, w.tick(), b.centroid() + Vec2{-100, 0}, asked));
            w.step();
            CHECK(count(w, CombatEventType::OrderDropped, 0) == 0);
            CHECK(w.squads()[0].pace == MovePace::Fast);
            CHECK(w.squads()[0].fallingBack);
            CHECK(w.squads()[0].moving);
            CHECK_FALSE(firedBy(w, 0));
            CHECK(b.leaderStep() == doctest::Approx(3.3 / 20).epsilon(1e-3));
        }
    }
    SUBCASE("Stop, Engage and Face are dropped, one OrderDropped each") {
        const Vec2 dest = w.squads()[0].destination;
        w.submit(stop(0, 0, w.tick()));
        w.step();
        CHECK(count(w, CombatEventType::OrderDropped, 0) == 1);
        CHECK(w.squads()[0].moving);
        CHECK(w.squads()[0].fallingBack);
        w.submit(engage(0, 0, w.tick(), 1));
        w.step();
        CHECK(count(w, CombatEventType::OrderDropped, 0) == 1);
        CHECK(w.squads()[0].focusSquad == kNoSquad);
        w.submit(face(0, 0, w.tick(), c + Vec2{0, 40}));
        w.step();
        CHECK(count(w, CombatEventType::OrderDropped, 0) == 1);
        CHECK(w.squads()[0].moving);
        CHECK(w.squads()[0].destination == dest);
    }
    SUBCASE("FallBack is accepted while broken") {
        w.submit(fallBack(0, 0, w.tick()));
        w.step();
        CHECK(count(w, CombatEventType::OrderDropped, 0) == 0);
        CHECK(w.squads()[0].destination.x < b.centroid().x - 45);
        CHECK(w.squads()[0].fallingBack);
    }
    SUBCASE("SetFireMode HoldFire is stored: after the rally the squad fires nothing") {
        BrokenSquad twin;
        w.submit(setFireMode(0, 0, w.tick(), FireMode::HoldFire));
        w.step();
        twin.w.step();
        CHECK(count(w, CombatEventType::OrderDropped, 0) == 0);
        CHECK(w.squads()[0].fireMode == FireMode::HoldFire);
        bool rallied = false, twinRallied = false, twinFired = false;
        for (int n = 0; n < 700; ++n) {
            w.step();
            twin.w.step();
            if (rallied) CHECK_FALSE(firedBy(w, 0));
            if (twinRallied) twinFired = twinFired || firedBy(twin.w, 0);
            rallied = rallied || rallyEvent(w);
            twinRallied = twinRallied || rallyEvent(twin.w);
        }
        REQUIRE(rallied);
        CHECK(twinFired); // the control, with no HoldFire: a target in range is shot at after the rally
    }
    SUBCASE("on the rally the run ends: fallingBack and runFrom are cleared") {
        bool rallied = false;
        for (int n = 0; n < 700 && !rallied; ++n) {
            w.step();
            rallied = rallyEvent(w);
        }
        REQUIRE(rallied);
        CHECK_FALSE(w.squads()[0].broken);
        CHECK_FALSE(w.squads()[0].fallingBack);
        CHECK_FALSE(w.squads()[0].hasRunFrom);
        CHECK_FALSE(w.squads()[0].moving);
        // ... and the orders work again.
        w.submit(stop(0, 0, w.tick()));
        w.step();
        CHECK(count(w, CombatEventType::OrderDropped, 0) == 0);
    }
}

TEST_CASE("orders: a broken squad's FallBack runs from runFrom, not from the nearest enemy") {
    // runFrom is 100 m north (y smaller), the enemy 50 m east: away from runFrom is south, from the enemy
    // west.
    const Vec2 home = GameplayGrid::cellCentre(128, 128);
    BrokenSquad b(home + Vec2{0, -100});
    World& w = b.w;
    REQUIRE(w.squads()[0].broken);
    REQUIRE(w.squads()[0].hasRunFrom);
    // A man now more suppressed than the rest, with a lastThreat 100 m east: rule 1 alone would run west, but
    // while broken the runFrom comes first (6.2).
    WorldTestAccess::setSuppression(w, 3, Scalar(99), SuppressionState::Pinned, w.tick(),
                                    home + Vec2{100, 0});
    w.submit(fallBack(0, 0, w.tick()));
    w.step();
    CHECK(count(w, CombatEventType::OrderDropped, 0) == 0);
    const Vec2 c = b.centroid();
    CHECK(w.squads()[0].destination.y > c.y + 45);
    CHECK(std::abs(w.squads()[0].destination.x - c.x) < 4);
}

TEST_CASE("orders: T-ORD-10 a broken squad with no threat accepts any Move, as a run") {
    BrokenSquad b(std::nullopt, false);
    World& w = b.w;
    REQUIRE(w.squads()[0].broken);
    CHECK_FALSE(w.squads()[0].hasRunFrom);
    CHECK_FALSE(w.squads()[0].moving); // no threat, no run: it goes to ground
    CHECK_FALSE(w.squads()[0].fallingBack);
    w.submit(move(0, 0, w.tick(), b.centroid() + Vec2{30, 0}, MovePace::Careful));
    w.step();
    CHECK(count(w, CombatEventType::OrderDropped, 0) == 0);
    CHECK(w.squads()[0].moving);
    CHECK(w.squads()[0].fallingBack);
    CHECK(w.squads()[0].pace == MovePace::Fast);
    CHECK(b.leaderStep() == doctest::Approx(3.3 / 20).epsilon(1e-3));
    // Stop still goes by the filter.
    w.submit(stop(0, 0, w.tick()));
    w.step();
    CHECK(count(w, CombatEventType::OrderDropped, 0) == 1);
}

TEST_CASE("orders: the broken filter is silent where the order is silent, and does not touch others") {
    BrokenSquad b;
    World& w = b.w;
    REQUIRE(w.squads()[0].broken);
    // Another player's orders to the broken squad: silently ignored, as T-ORD-11.
    Command c = stop(1, 0, w.tick());
    w.submit(c);
    c = move(1, 0, w.tick(), b.centroid() + Vec2{30, 0}, MovePace::Normal);
    w.submit(c);
    // An out-of-range pace is ignored silently, toward the threat or not.
    w.submit(move(0, 0, w.tick(), b.centroid() + Vec2{30, 0}, static_cast<MovePace>(7)));
    // A point that cannot be used is refused by the Move rule, once.
    w.submit(move(0, 0, w.tick(), {std::numeric_limits<Scalar>::quiet_NaN(), 50}, MovePace::Normal));
    w.step();
    CHECK(count(w, CombatEventType::OrderDropped) == 1);
    CHECK(w.squads()[0].fallingBack);
    // The enemy squad (not broken) takes Stop as ever.
    w.submit(stop(1, 1, w.tick()));
    w.step();
    CHECK(count(w, CombatEventType::OrderDropped) == 0);
}

TEST_CASE("orders: FallBack uses the most suppressed member's lastThreat (threat rule 1)") {
    // Not broken: one pinned man (70) whose lastThreat is east; the enemy is north. Rule 1 beats rule 2.
    World w = makeWorld({{0, {100, 100}, SoldierT}, {1, {100, 180}, DummyT}});
    REQUIRE(w.spottedBy(0, 1));
    WorldTestAccess::setSuppression(w, 0, Scalar(70), SuppressionState::Pinned, w.tick(), Vec2{200, 100});
    w.submit(fallBack(0, 0, w.tick()));
    w.step();
    CHECK(count(w, CombatEventType::OrderDropped, 0) == 0);
    CHECK(w.squads()[0].destination.x == doctest::Approx(50).epsilon(0.05));
    CHECK(w.squads()[0].destination.y == doctest::Approx(100).epsilon(0.05));
}

TEST_CASE("orders: threat rule 1 picks the highest value that has a lastThreat, ties to the lower index") {
    // Four men, none broken (all under 80). Man 3 is the most suppressed but has no lastThreat; man 2 (65)
    // has one 100 m west; men 0 and 1 (60, tied) have one 100 m east. The enemy is north. Rule 1: man 2's
    // threat, so the squad runs east.
    World w = makeWorld({{0, {100, 100}, Squad4T}, {1, {100, 180}, DummyT}});
    REQUIRE(w.squads()[0].members.size() == 4);
    const Vec2 c = [&] {
        Vec2 sum{};
        for (std::uint32_t i = 0; i < 4; ++i)
            sum = sum + w.soldierPosition(i);
        return sum * Scalar(0.25);
    }();
    WorldTestAccess::setSuppression(w, 0, Scalar(60), SuppressionState::Suppressed, w.tick(),
                                    c + Vec2{100, 0});
    WorldTestAccess::setSuppression(w, 1, Scalar(60), SuppressionState::Suppressed, w.tick(),
                                    c + Vec2{100, 0});
    WorldTestAccess::setSuppression(w, 2, Scalar(65), SuppressionState::Pinned, w.tick(), c + Vec2{-100, 0});
    WorldTestAccess::setSuppression(w, 3, Scalar(70), SuppressionState::Pinned, w.tick(), std::nullopt);
    w.submit(fallBack(0, 0, w.tick()));
    w.step();
    CHECK(count(w, CombatEventType::OrderDropped, 0) == 0);
    CHECK(w.squads()[0].destination.x > c.x + 45);
    CHECK(std::abs(w.squads()[0].destination.y - c.y) < 4);
}

// ---- #95: a Move's target is checked where the command enters the sim ----

namespace {

const Scalar kInf = std::numeric_limits<Scalar>::infinity();
const Scalar kNan = std::numeric_limits<Scalar>::quiet_NaN();

Command moveIn(std::uint32_t squad, Tick tick, Vec2 to, MovePace pace, Formation formation) {
    Command c = move(0, squad, tick, to, pace);
    c.formation = formation;
    return c;
}

// The four-man squad of T-ORD-9 walking a careful line to (100, 130), with or without a grid.
World walkingSquad(bool grid) {
    World w({.seed = 1, .data = &tables(), .grid = grid ? &openGrid() : nullptr});
    w.submit(spawn(0, {100, 100}, Squad4T));
    w.step();
    w.submit(moveIn(0, w.tick(), {100, 130}, MovePace::Careful, Formation::Line));
    w.step();
    return w;
}

} // namespace

TEST_CASE("orders: a Move to a point that is not finite is dropped and changes nothing") {
    for (const bool grid : {true, false})
        for (const Vec2 p :
             {Vec2{kNan, 50}, Vec2{50, kNan}, Vec2{kInf, 50}, Vec2{50, -kInf}, Vec2{kNan, kNan}}) {
            CAPTURE(grid);
            CAPTURE(p.x);
            CAPTURE(p.y);
            World w = walkingSquad(grid);
            World twin = walkingSquad(grid); // gets no second order
            REQUIRE(w.squads()[0].moving);
            w.submit(moveIn(0, w.tick(), p, MovePace::Fast, Formation::Column));
            w.step();
            twin.step();
            CHECK(count(w, CombatEventType::OrderDropped, 0) == 1);
            CHECK(w.events().back().order == CommandType::Move);
            CHECK(w.squads()[0].moving);
            CHECK(w.squads()[0].pace == MovePace::Careful);
            CHECK(w.squads()[0].formation == Formation::Line);
            CHECK(w.squads()[0].destination == twin.squads()[0].destination);
            CHECK(w.stateHash() == twin.stateHash());
            // The squad still arrives where its first order sent it: nothing non-finite got into its state.
            for (int n = 0; n < 20000 && w.squads()[0].moving; ++n) {
                w.step();
                twin.step();
            }
            CHECK_FALSE(w.squads()[0].moving);
            CHECK(w.stateHash() == twin.stateHash());
        }
}

TEST_CASE("orders: a Move so far off that its squared distance from the leader overflows is dropped") {
    // 3e30 is finite, and (3e30)^2 is not: assignSlots() would turn the formation to a zero-length direction.
    for (const bool grid : {true, false})
        for (const Vec2 p : {Vec2{Scalar(3e30), 50}, Vec2{50, Scalar(-3e30)}}) {
            CAPTURE(grid);
            CAPTURE(p.x);
            World w = walkingSquad(grid);
            World twin = walkingSquad(grid);
            w.submit(moveIn(0, w.tick(), p, MovePace::Fast, Formation::Column));
            w.step();
            twin.step();
            CHECK(count(w, CombatEventType::OrderDropped, 0) == 1);
            CHECK(lengthSq(w.squads()[0].heading) == doctest::Approx(1));
            CHECK(w.stateHash() == twin.stateHash());
        }
}

TEST_CASE("orders: a Move to a finite point off the map is not dropped: it is clamped into the map") {
    // Kept from #143 (lead ruling on #95): a group move's spread near an edge relies on it.
    const std::pair<Vec2, Vec2> cases[] = {{{-50, 100}, {1, 100}},
                                           {{100, -0.5f}, {100, 1}},
                                           {{600, 700}, {511, 511}},
                                           {{100, 512}, {100, 511}},
                                           {{Scalar(-1e9), 100}, {1, 100}}};
    for (const auto& [to, want] : cases) {
        CAPTURE(to.x);
        CAPTURE(to.y);
        World w = makeWorld({{0, {101, 101}, DummyT}});
        w.submit(move(0, 0, w.tick(), to, MovePace::Normal));
        w.step();
        CHECK(count(w, CombatEventType::OrderDropped) == 0);
        CHECK(count(w, CombatEventType::MoveFailed) == 0);
        CHECK(w.squads()[0].moving);
        CHECK(w.squads()[0].destination == want);
    }
}

TEST_CASE("orders: a refused Move to a squad with no living member is silent and changes nothing") {
    World w = makeWorld({{0, {101, 101}, FrailT}, {0, {201, 201}, DummyT}});
    World twin = makeWorld({{0, {101, 101}, FrailT}, {0, {201, 201}, DummyT}});
    for (World* v : {&w, &twin})
        WorldTestAccess::kill(*v, 0);
    w.submit(move(0, 0, w.tick(), {kNan, 50}, MovePace::Normal));
    w.step();
    twin.step();
    CHECK(w.events().empty());
    CHECK_FALSE(w.squads()[0].moving);
    CHECK(w.stateHash() == twin.stateHash());
}

TEST_CASE("orders: a refused Move for another player's squad, or with a bad pace, is still silent") {
    World w = makeWorld({{0, {101, 101}, DummyT}});
    Command other = move(1, 0, w.tick(), {kNan, 50}, MovePace::Normal);
    w.submit(other);
    w.submit(move(0, 0, w.tick(), {kNan, 50}, static_cast<MovePace>(7)));
    w.step();
    CHECK(w.events().empty());
    CHECK_FALSE(w.squads()[0].moving);
}

TEST_CASE("orders: a SpawnSquad whose centre is not finite is ignored") {
    for (const bool typed : {true, false})
        for (const Vec2 p : {Vec2{kNan, 50}, Vec2{50, kInf}}) {
            CAPTURE(typed);
            CAPTURE(p.x);
            World w({.seed = 1, .data = &tables(), .grid = &openGrid()});
            World twin({.seed = 1, .data = &tables(), .grid = &openGrid()});
            Command c = spawn(0, p, typed ? std::uint32_t(Squad4T) : kNoUnitType);
            c.count = 4;
            w.submit(c);
            w.submit(spawn(0, {100, 100}, DummyT)); // a good spawn after it still runs, as squad 0
            twin.submit(spawn(0, {100, 100}, DummyT));
            w.step();
            twin.step();
            CHECK(w.squads().size() == 1);
            CHECK(w.soldierCount() == 1);
            CHECK(w.stateHash() == twin.stateHash());
        }
}

// ---- #910: a Move's final heading (orders.md 5.1) ----

namespace {

Command moveFacing(PlayerId p, std::uint32_t squad, Tick tick, Vec2 to, Vec2 heading) {
    Command c = move(p, squad, tick, to, MovePace::Normal);
    c.finalHeading = heading;
    return c;
}

// Steps until squad 0's move ends (at most 2000 ticks) and returns how many it took; REQUIREs it ended.
int runUntilHalt(World& w) {
    const int n = ticksToArrive(w, 2000);
    REQUIRE(n > 0);
    return n;
}

Scalar headingError(const World& w, std::uint32_t squad, Vec2 want) {
    return length(w.squads()[squad].heading - want);
}

} // namespace

TEST_CASE("orders: #910 an infantry squad arrives facing the final heading, in every formation") {
    for (const Formation f : {Formation::Line, Formation::Wedge, Formation::Column}) {
        CAPTURE(static_cast<int>(f));
        World w = makeWorld({{0, {101, 101}, Squad4T}});
        Command c = moveFacing(0, 0, w.tick(), {101, 161}, {1, 0}); // walks north, ends facing east
        c.formation = f;
        w.submit(c);
        runUntilHalt(w);
        CHECK(headingError(w, 0, {1, 0}) < Scalar(0.02));
        // The men stand in the formation's slots round the leader for that heading: nobody is far from him.
        const Vec2 lead = w.soldierPosition(w.squads()[0].leader);
        for (const auto m : w.squads()[0].members)
            CHECK(length(w.soldierPosition(m) - lead) < Scalar(16));
    }
    // Isolation: the same move without a heading ends facing the way it walked.
    World w = makeWorld({{0, {101, 101}, Squad4T}});
    w.submit(move(0, 0, w.tick(), {101, 161}, MovePace::Normal));
    runUntilHalt(w);
    CHECK(headingError(w, 0, {0, 1}) < Scalar(0.02));
}

TEST_CASE("orders: #910 the final heading is normalised; zero, tiny and non-finite ones mean none") {
    const Vec2 bad[] = {{0, 0}, {1e-9f, 0}, {kNan, 1}, {1, kInf}};
    for (const Vec2 h : bad) {
        CAPTURE(h.x);
        World w = makeWorld({{0, {101, 101}, Squad4T}});
        w.submit(moveFacing(0, 0, w.tick(), {101, 161}, h));
        w.step();
        CHECK_FALSE(w.squads()[0].hasFinalHeading);
        CHECK(w.squads()[0].moving); // the Move itself still runs
        runUntilHalt(w);
        CHECK(headingError(w, 0, {0, 1}) < Scalar(0.02));
    }
    World w = makeWorld({{0, {101, 101}, Squad4T}});
    w.submit(moveFacing(0, 0, w.tick(), {101, 161}, {0, -50})); // any length: south
    w.step();
    REQUIRE(w.squads()[0].hasFinalHeading);
    CHECK(w.squads()[0].finalHeading == Vec2{0, -1});
    runUntilHalt(w);
    CHECK(headingError(w, 0, {0, -1}) < Scalar(0.02));
}

TEST_CASE("orders: #910 Q at the halt comes from the final heading, ahead of the start-zone guess") {
    // Player 1's zone is the north band, so the zone guess (rule 3) is north; the player asked for east.
    const std::vector<ScenarioSide> sides = {
        {.player = 0, .faction = "test", .startZone = {{0, 0}, {256, 0}, {256, 40}, {0, 40}}},
        {.player = 1, .faction = "test", .startZone = {{0, 440}, {512, 440}, {512, 512}, {0, 512}}}};
    const auto run = [&](bool withHeading) {
        World w({.seed = 1, .data = &tables(), .grid = &openGrid(), .sides = &sides});
        w.submit(spawn(0, {101, 101}, Squad4T));
        w.step();
        w.submit(withHeading ? moveFacing(0, 0, w.tick(), {101, 161}, {1, 0})
                             : move(0, 0, w.tick(), {101, 161}, MovePace::Normal));
        runUntilHalt(w);
        for (int n = 0; n < 20; ++n)
            w.step();
        return w;
    };
    const Scalar ahead = tables().combat->takeCoverGuessAheadM;
    const World a = run(true);
    REQUIRE(a.squadCoverThreat(0));
    Vec2 sum{};
    for (const auto m : a.squads()[0].members)
        sum = sum + a.soldierPosition(m);
    const Vec2 centroid = sum * Scalar(0.25);
    // Q lies due east of the squad, guess_ahead_m away (the centroid has moved a little since the halt).
    CHECK(std::abs(a.squadCoverThreat(0)->y - centroid.y) < Scalar(1.5));
    CHECK(a.squadCoverThreat(0)->x - centroid.x == doctest::Approx(double(ahead)).epsilon(0.03));
    // Isolation: without it the zone guess points north.
    const World b = run(false);
    REQUIRE(b.squadCoverThreat(0));
    CHECK(b.squadCoverThreat(0)->y > 100 + 161 - 10);
    CHECK(b.stateHash() != a.stateHash());
}

TEST_CASE("orders: #910 a seen threat beats the final heading for Q") {
    const auto run = [&](bool withHeading) {
        World w({.seed = 1, .data = &tables(), .grid = &openGrid()});
        w.submit(spawn(0, {101, 101}, Squad4T));
        w.submit(spawn(1, {60, 190}, DummyT)); // a spotted enemy north-west of the halt
        w.step();
        w.submit(withHeading ? moveFacing(0, 0, w.tick(), {101, 161}, {1, 0})
                             : move(0, 0, w.tick(), {101, 161}, MovePace::Normal));
        runUntilHalt(w);
        for (int n = 0; n < 2; ++n)
            w.step();
        return w;
    };
    const World a = run(true);
    const World b = run(false);
    REQUIRE(a.squadCoverThreat(0));
    REQUIRE(b.squadCoverThreat(0));
    // Rule 2: Q is where the spotted enemy (soldier 4) stands, not 100 m east of the squad (rule 2a) or
    // 100 m north of it (rule 5).
    CHECK(length(*a.squadCoverThreat(0) - a.soldierPosition(4)) < Scalar(2));
    CHECK(length(*b.squadCoverThreat(0) - b.soldierPosition(4)) < Scalar(2));
}

TEST_CASE("orders: #910 Stop, Face, a later Move and FallBack clear the final heading") {
    const auto after = [&](auto&& order) {
        World w = makeWorld({{0, {101, 101}, Squad4T}});
        w.submit(moveFacing(0, 0, w.tick(), {101, 161}, {1, 0}));
        for (int n = 0; n < 20; ++n)
            w.step();
        REQUIRE(w.squads()[0].hasFinalHeading);
        order(w);
        w.step();
        return w.squads()[0].hasFinalHeading;
    };
    CHECK_FALSE(after([](World& w) {
        Command c;
        c.type = CommandType::Stop;
        c.tick = w.tick();
        w.submit(c);
    }));
    CHECK_FALSE(after([](World& w) { w.submit(face(0, 0, w.tick(), {101, 200})); }));
    CHECK_FALSE(after([](World& w) { w.submit(move(0, 0, w.tick(), {150, 150}, MovePace::Normal)); }));
    CHECK_FALSE(after([](World& w) {
        Command c;
        c.type = CommandType::FallBack;
        c.tick = w.tick();
        w.submit(c);
    }));
    // A new Move with its own heading replaces it.
    World w = makeWorld({{0, {101, 101}, Squad4T}});
    w.submit(moveFacing(0, 0, w.tick(), {101, 161}, {1, 0}));
    w.step();
    w.submit(moveFacing(0, 0, w.tick(), {140, 161}, {0, -1}));
    w.step();
    CHECK(w.squads()[0].finalHeading == Vec2{0, -1});
}

TEST_CASE(
    "orders: #910 a tracked vehicle pivots to the final heading on arrival; a wheeled one keeps its own") {
    World w = makeWorld({{0, {101, 101}, TankT}, {0, {201, 201}, TruckT}});
    w.submit(moveFacing(0, 0, w.tick(), {101, 161}, {1, 0}));
    w.submit(moveFacing(0, 1, w.tick(), {201, 261}, {1, 0}));
    w.step(); // the orders run
    for (int n = 0; n < 2000 && (w.squads()[0].moving || w.squads()[1].moving); ++n)
        w.step();
    REQUIRE_FALSE(w.squads()[0].moving);
    REQUIRE_FALSE(w.squads()[1].moving);
    for (int n = 0; n < 200; ++n) // the pivot takes a moment after the hull has stopped
        w.step();
    CHECK(length(w.soldierHeading(0) - Vec2{1, 0}) < Scalar(0.01));
    CHECK(w.soldierHeading(1).y > Scalar(0.9)); // still pointing the way it drove
    CHECK(length(w.soldierPosition(0) - Vec2{101, 161}) < Scalar(6));
}

TEST_CASE("orders: #910 a replay with final headings reproduces the match, and a snapshot carries them") {
    const WorldConfig cfg{.seed = 11, .data = &tables(), .grid = &openGrid()};
    World w(cfg);
    w.submit(spawn(0, {60, 60}, Squad4T));
    w.submit(spawn(0, {80, 60}, Squad4T));
    w.submit(spawn(0, {100, 60}, TankT));
    w.submit(moveFacing(0, 0, 2, {60, 120}, {1, 0}));
    w.submit(moveFacing(0, 1, 2, {80, 120}, {1, 0}));
    w.submit(moveFacing(0, 2, 2, {100, 120}, {-1, 1}));
    w.submit(move(0, 1, 400, {80, 90}, MovePace::Normal)); // squad 1: a later Move clears it
    w.stepN(150);
    const auto bytes = w.saveSnapshot(); // mid-run: finalHeading is live on squads 0 and 2
    const auto loaded = World::loadSnapshot(bytes, cfg);
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == w.stateHash());
    CHECK(loaded->squads()[0].hasFinalHeading);
    CHECK(loaded->squads()[0].finalHeading == w.squads()[0].finalHeading);
    CHECK(loaded->replay().commands == w.replay().commands);
    w.stepN(1350);
    const World r = World::fromReplay(w.replay(), w.tick(), cfg);
    CHECK(r.stateHash() == w.stateHash());
    CHECK(headingError(w, 0, {1, 0}) < Scalar(0.02));
    CHECK_FALSE(w.squads()[1].hasFinalHeading);
    CHECK(w.replay().commands[3].finalHeading == Vec2{1, 0});
}

TEST_CASE("orders: #910 a World that never sets a final heading keeps its hash") {
    // The field is hashed only when set: a Move with an unusable heading hashes as a Move without.
    const auto run = [&](Vec2 h) {
        World w = makeWorld({{0, {101, 101}, Squad4T}});
        w.submit(moveFacing(0, 0, w.tick(), {101, 161}, h));
        w.stepN(300);
        return w.stateHash();
    };
    World plain = makeWorld({{0, {101, 101}, Squad4T}});
    plain.submit(move(0, 0, plain.tick(), {101, 161}, MovePace::Normal));
    plain.stepN(300);
    CHECK(run({0, 0}) == plain.stateHash());
    CHECK(run({1, 0}) != plain.stateHash());
}

TEST_CASE("orders: #910 a Move that fails to find a path keeps no final heading") {
    // A closed ring of building cells round (60, 60) cells: the squad outside cannot get in (as pathmove's
    // "no way in"), so the Move halts with MoveFailed and the heading it carried is gone with the move.
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    for (std::uint32_t i = 40; i <= 80; ++i)
        for (const auto [x, y] : {std::pair{i, 40u}, {i, 80u}, {40u, i}, {80u, i}})
            g->setFeature(x, y, Feature::Building);
    TerrainRules rules = openRules();
    rules.featureMultiplier[static_cast<std::size_t>(Feature::Building)].fill(Scalar(0));
    g->rebuildCosts(rules);
    World w({.seed = 6, .data = &tables(), .grid = &*g});
    w.submit(spawn(0, GameplayGrid::cellCentre(100, 60), Squad4T));
    w.step();
    w.submit(moveFacing(0, 0, w.tick(), GameplayGrid::cellCentre(60, 60), {1, 0}));
    bool failed = false;
    for (int n = 0; n < 40 && !failed; ++n) {
        w.step();
        for (const auto& e : w.events())
            failed |= e.type == CombatEventType::MoveFailed && e.squad == 0;
    }
    REQUIRE(failed);
    CHECK_FALSE(w.squads()[0].moving);
    CHECK_FALSE(w.squads()[0].hasFinalHeading);
}
