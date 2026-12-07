// Player orders (#115; docs/design/orders.md). T-ORD-* are the design's acceptance tests (section 10). Unit
// and weapon rows are written here; the rules are the repository's combat_rules.json. S1 (#118): move paces.

#include <doctest/doctest.h>

#include <fstream>
#include <sstream>
#include <string>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "rifle_556,Test Rifle,small_arms,400,60,0.5,0.5,1,0,0,1\n";

// orders.md 10: a "soldier" is a rifle infantry soldier with 1,000 hp, so hits do not matter.
const char* kUnits = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                     "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class\n"
                     "soldier,a,Soldier,infantry,rifle,1,1000,6,5,0,0,0,0,rifle_556,1,x\n" // 0
                     "dummy,a,Dummy,infantry,rifle,1,1000,6,5,0,0,0,0,,1,x\n"              // 1: unarmed
                     "tank,a,Tank,mbt,mbt,1,1000,65,36,22,8,4,2,,1,x\n";                   // 2: 10 m/s
enum : std::uint32_t { SoldierT, DummyT, TankT };

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

DataTables makeTables() {
    DataLoadResult r;
    parseWeaponsCsv(kWeapons, "w", r);
    parseUnitsCsv(kUnits, "u", r);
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

int count(const World& w, CombatEventType type, std::uint32_t who = kNoSoldier) {
    int n = 0;
    for (const auto& e : w.events())
        if (e.type == type)
            n += who == kNoSoldier || (type == CombatEventType::ContactHalt ? e.squad : e.shooter) == who;
    return n;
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
    parseCombatRulesJson(renamed, "combat_rules.json", r);
    CHECK_FALSE(r.ok());
    CHECK_FALSE(r.tables.combat);

    std::string badBool = text;
    const auto f = badBool.find("\"fire_on_move\": true");
    REQUIRE(f != std::string::npos);
    badBool.replace(f, 20, "\"fire_on_move\": 1");
    DataLoadResult r2;
    parseCombatRulesJson(badBool, "combat_rules.json", r2);
    CHECK_FALSE(r2.ok());
}

TEST_CASE("orders: T-ORD-1 pace speed, infantry") {
    for (const auto& [pace, expected] : {std::pair{MovePace::Normal, 1247}, std::pair{MovePace::Fast, 832},
                                         std::pair{MovePace::Careful, 2494}}) {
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

// Lead ruling (#118): pace is sticky; a broken squad runs at Normal (1.6 m/s, never halts on contact) until
// #121 makes the run Fast, and the ordered pace is kept for after the rally.
TEST_CASE("orders: a squad that breaks on a careful move runs at normal pace and keeps its pace") {
    // B, 200 m north, is spotted from tick 0 (stationary R = 240): A is in contact throughout.
    World w = makeWorld({{0, {100, 100}, SoldierT}, {1, {100, 300}, DummyT}});
    REQUIRE(w.spottedBy(0, 1));
    // A broken squad (already running) given a careful move: it keeps moving, at normal speed, no halt.
    WorldTestAccess::setSuppression(w, 0, Scalar(85), SuppressionState::Pinned, w.tick(), Vec2{100, 300});
    WorldTestAccess::setBroken(w, 0, true);
    w.submit(move(0, 0, w.tick(), {100, 250}, MovePace::Careful));
    w.step();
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
              doctest::Approx(1.6 / 20).epsilon(1e-4)); // normal, not 0.04
    }
    CHECK(halts == 0);
}
