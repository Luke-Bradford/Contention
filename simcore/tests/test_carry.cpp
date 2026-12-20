// Casualty carry (#1256; docs/design/crossing.md 5.1-5.5, tests 12 T-CARRY-1 .. 7): a squad spawned with
// wounded has carry on; one fit man (never the leader) fetches each wounded man, lifts him for pickup_s and
// carries him at carry_mps; carried wounded board a carrier with their bearers and take a seat each; a
// carrier killed with wounded aboard loses them first, with no draw.
//
// Open 256 x 256 grid (512 m), the shipped data (casevac: carry_mps 1.2, pickup_s 2, reach_m 25). The
// casualty squad is an adc_rifle_squad (9 men) spawned at (101, 101) with `wounded` 4 unless stated: members
// 5-8 are wounded, the leader (member 0) and members 1-4 are fit. Nothing hostile is on the map unless
// stated. T-CARRY-6's drag half is in test_takecover.cpp (it reuses the drag rig there); T-CARRY-7 is in
// test_slice.cpp (the slice AI run).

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
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/rng.h"
#include "simcore/snapshot.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const DataTables& tables() {
    static const DataTables t = [] {
        DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
        REQUIRE(r.ok());
        return r.tables;
    }();
    return t;
}

const GameplayGrid& openGrid() {
    static const GameplayGrid g = [] {
        auto grid = GameplayGrid::create(256, 256);
        REQUIRE(grid);
        for (std::uint32_t y = 0; y < 256; ++y)
            for (std::uint32_t x = 0; x < 256; ++x)
                grid->setTerrain(x, y, TerrainClass::Open);
        grid->rebuildCosts(openRules());
        return *grid;
    }();
    return g;
}

WorldConfig config(const DataTables& d = tables(), std::uint64_t seed = 1256) {
    return {.seed = seed, .data = &d, .grid = &openGrid()};
}

std::uint32_t unit(const char* id) {
    const auto u = tables().unitIndex(id);
    REQUIRE(u);
    return *u;
}

Command spawnCmd(const World& w, PlayerId p, const char* id, Vec2 at, std::uint32_t wounded = 0) {
    return {.tick = w.tick(),
            .player = p,
            .type = CommandType::SpawnSquad,
            .target = at,
            .unitType = unit(id),
            .heading = {0, 1},
            .wounded = wounded};
}

// Spawns one squad now (one step) and returns its index.
std::uint32_t spawn(World& w, PlayerId p, const char* id, Vec2 at, std::uint32_t wounded = 0) {
    w.submit(spawnCmd(w, p, id, at, wounded));
    w.step();
    return static_cast<std::uint32_t>(w.squads().size() - 1);
}

void order(World& w, CommandType type, std::uint32_t squad, Vec2 at = {},
           std::uint32_t targetSquad = kNoSquad, PlayerId p = 0) {
    w.submit({.tick = w.tick(),
              .player = p,
              .type = type,
              .squad = squad,
              .target = at,
              .targetSquad = targetSquad});
}

void setCarry(World& w, std::uint32_t squad, bool on) {
    w.submit({.tick = w.tick(), .player = 0, .type = CommandType::SetCarry, .squad = squad, .on = on});
}

int countEvents(const World& w, CombatEventType t, std::uint32_t survived = UINT32_MAX) {
    int n = 0;
    for (const CombatEvent& e : w.events())
        n += e.type == t && (survived == UINT32_MAX || e.survived == survived);
    return n;
}

bool droppedMount(const World& w, std::uint32_t squad) {
    return std::any_of(w.events().begin(), w.events().end(), [&](const CombatEvent& e) {
        return e.type == CombatEventType::OrderDropped && e.squad == squad && e.order == CommandType::Mount;
    });
}

std::vector<std::uint32_t> woundedOf(const World& w, std::uint32_t squad) {
    std::vector<std::uint32_t> out;
    for (const auto m : w.squads()[squad].members)
        if (w.soldierWounded(m)) out.push_back(m);
    return out;
}

bool allCarrying(const World& w, std::uint32_t squad) {
    for (const auto m : woundedOf(w, squad)) {
        if (w.soldierAboard(m)) continue;
        const std::uint32_t d = w.soldierCarriedBy(m);
        if (d == kNoSoldier || w.soldierCarryPhase(d) != CarryPhase::Carrying) return false;
    }
    return true;
}

void runUntilCarrying(World& w, std::uint32_t squad) {
    while (!allCarrying(w, squad)) {
        REQUIRE(w.tick() < 1200);
        w.step();
    }
}

// Every carried man stands exactly on his bearer, and no fetching or lifting bearer is aboard.
void checkCarried(const World& w) {
    for (std::uint32_t i = 0; i < w.soldierCount(); ++i) {
        const std::uint32_t d = w.soldierCarriedBy(i);
        if (d != kNoSoldier && w.soldierCarryPhase(d) == CarryPhase::Carrying) {
            CHECK(w.soldierPosition(i).x == w.soldierPosition(d).x);
            CHECK(w.soldierPosition(i).y == w.soldierPosition(d).y);
        }
        if (w.soldierAboard(i)) CHECK(w.soldierCarryPhase(i) == CarryPhase::None);
    }
}

std::uint32_t aboardOf(const World& w, std::uint32_t squad, bool wounded) {
    std::uint32_t n = 0;
    for (const auto m : w.squads()[squad].members)
        n += w.soldierAboard(m).has_value() && w.soldierWounded(m) == wounded;
    return n;
}

// The carrier: the shipped adc_apc (9 seats) spawned at (101, 131) facing north, so R is about (101, 127).
// Not placed by hand, so a replay of the commands rebuilds it.
std::uint32_t carrier(World& w) {
    return spawn(w, 0, "adc_apc", {101, 131});
}

Tick runUntilMounted(World& w, std::uint32_t squad) {
    for (int k = 0; k < 3000; ++k) {
        w.step();
        checkCarried(w);
        for (const CombatEvent& e : w.events())
            if (e.type == CombatEventType::Mounted && e.squad == squad) return w.tick() - 1;
    }
    FAIL("never mounted");
    return kNeverTick;
}

// The casualty squad (4 wounded) carried into the carrier: Mount once every wounded man is carried.
struct Loaded {
    std::unique_ptr<World> w;
    std::uint32_t squad = 0, apc = 0;
    int carryEndedBoarded = 0;
};
Loaded loaded() {
    Loaded l;
    l.w = std::make_unique<World>(config());
    World& w = *l.w;
    l.squad = spawn(w, 0, "adc_rifle_squad", {101, 101}, 4);
    l.apc = carrier(w);
    runUntilCarrying(w, l.squad);
    order(w, CommandType::Mount, l.squad, {}, l.apc);
    for (int k = 0; k < 3000; ++k) {
        w.step();
        checkCarried(w);
        l.carryEndedBoarded += countEvents(w, CombatEventType::CarryEnded, 1);
        if (w.squadMount(l.squad).state == MountState::Aboard) break;
    }
    REQUIRE(w.squadMount(l.squad).state == MountState::Aboard);
    return l;
}

} // namespace

TEST_CASE("carry: combat_rules.json casevac loads, is checked, and stays out of the content hash") {
    const CasevacRules& k = tables().combat->casevac;
    CHECK(k.enabled);
    CHECK(k.carryMps == doctest::Approx(1.2));
    CHECK(k.pickupS == doctest::Approx(2));
    CHECK(k.reachM == doctest::Approx(25));
    // Deliberately not in contentHash() (data.h CasevacRules): the block shipped before the sim read it.
    DataTables d = tables();
    d.combat->casevac.carryMps = Scalar(1.5);
    CHECK(d.contentHash() == tables().contentHash());

    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    const std::string good = ss.str();
    const auto load = [](const std::string& text) {
        DataLoadResult r;
        parseTestFormations(r);
        parseCombatRulesJson(text, "combat_rules.json", r);
        return r;
    };
    const auto swap = [&](const std::string& from, const std::string& to) {
        std::string s = good;
        const auto at = s.find(from);
        REQUIRE(at != std::string::npos);
        s.replace(at, from.size(), to);
        return s;
    };
    CHECK(load(good).ok());
    CHECK(load(swap("\"carry_mps\": 1.2", "\"carry_mps\": 2")).ok());
    CHECK(load(swap("\"pickup_s\": 2", "\"pickup_s\": 0")).ok());
    CHECK(load(swap("\"reach_m\": 25", "\"reach_m\": 50")).ok());
    CHECK_FALSE(load(swap("\"carry_mps\": 1.2", "\"carry_mps\": 0")).ok());
    CHECK_FALSE(load(swap("\"carry_mps\": 1.2", "\"carry_mps\": 2.5")).ok());
    CHECK_FALSE(load(swap("\"pickup_s\": 2", "\"pickup_s\": -1")).ok());
    CHECK_FALSE(load(swap("\"pickup_s\": 2", "\"pickup_s\": 11")).ok());
    CHECK_FALSE(load(swap("\"reach_m\": 25", "\"reach_m\": 0")).ok());
    CHECK_FALSE(load(swap("\"reach_m\": 25", "\"reach_m\": 51")).ok());
    CHECK_FALSE(load(swap("\"pickup_s\": 2,", "")).ok());
    CHECK_FALSE(load(swap("\"pickup_s\": 2,", "\"pickup_s\": 2, \"stretcher\": 1,")).ok());
    CHECK_FALSE(load(swap("\"casevac\": {", "\"casevac\": 3, \"casevac_was\": {")).ok());
    // Absent: nobody ever carries (5.1), though SetCarry is still stored.
    const DataLoadResult none = load(swap("\"casevac\": {", "\"casevac_off\": {"));
    REQUIRE(none.ok());
    CHECK_FALSE(none.tables.combat->casevac.enabled);
}

TEST_CASE("T-CARRY-1: a squad spawned with 4 wounded has carry on and four bearers, never the leader") {
    World w(config());
    const std::uint32_t sq = spawn(w, 0, "adc_rifle_squad", {101, 101}, 4);
    // 5.1: no Kill, no Wounded event, no casualty points for the spawn.
    CHECK(countEvents(w, CombatEventType::Kill) == 0);
    CHECK(countEvents(w, CombatEventType::Wounded) == 0);
    const std::vector<std::uint32_t> ms = w.squads()[sq].members;
    REQUIRE(ms.size() == 9);
    CHECK(w.squadCarry(sq));
    for (std::size_t k = 0; k < ms.size(); ++k) {
        CAPTURE(k);
        CHECK(w.soldierWounded(ms[k]) == (k >= 5));
        CHECK(w.soldierAlive(ms[k]) == (k < 5));
        CHECK(w.soldierSuppression(ms[k]) == doctest::Approx(0));
    }
    const auto check = [&] {
        std::set<std::uint32_t> bearers;
        for (std::size_t k = 5; k < 9; ++k) {
            const std::uint32_t d = w.soldierCarriedBy(ms[k]);
            REQUIRE(d != kNoSoldier);
            CHECK(d != ms[0]); // never the leader
            CHECK(w.soldierAlive(d));
            CHECK(w.soldierBearing(d) == ms[k]);
            CHECK(length(w.soldierPosition(d) - w.soldierPosition(ms[k])) <= Scalar(25));
            bearers.insert(d);
        }
        CHECK(bearers.size() == 4); // four of five fit men: no min_fighters limit (drills keeps 2)
        CHECK(w.soldierBearing(ms[0]) == kNoSoldier);
    };
    check(); // 5.1: spawned on tick 0, so the first assignment ran in the spawn step
    w.stepN(39);
    CHECK(w.tick() == 40);
    check();
    SUBCASE("a wounded count the squad cannot have wounds nobody; the squad still spawns") {
        for (const std::uint32_t n : {9u, 12u}) {
            World v(config());
            const std::uint32_t s = spawn(v, 0, "adc_rifle_squad", {101, 101}, n);
            CHECK(v.squads()[s].members.size() == 9);
            CHECK(woundedOf(v, s).empty());
            CHECK_FALSE(v.squadCarry(s));
        }
        World v(config());
        const std::uint32_t apc = spawn(v, 0, "adc_mbt", {101, 101}, 1); // a one-man vehicle squad: 1 >= size
        CHECK(woundedOf(v, apc).empty());
        // A squad of a class that takes no cover (three tanks, by data) cannot spawn a wounded man.
        DataTables three = tables();
        three.units[unit("adc_mbt")].size = 3;
        World p(config(three));
        const std::uint32_t tanks = spawn(p, 0, "adc_mbt", {101, 101}, 1);
        CHECK(p.squads()[tanks].members.size() == 3);
        CHECK(woundedOf(p, tanks).empty());
        CHECK_FALSE(p.squadCarry(tanks));
        World g(config());
        g.submit({.tick = 0,
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = {101, 101},
                  .count = 4,
                  .wounded = 1}); // a generic squad (infantry by default) can spawn wounded too
        g.step();
        CHECK(woundedOf(g, 0) == std::vector<std::uint32_t>{3});
    }
}

TEST_CASE(
    "carry: who is sent (5.3): nearest free fit seeker within reach_m, never the leader or a pinned man") {
    World w(config());
    w.submit(spawnCmd(w, 0, "adc_rifle_squad", {101, 101}, 2)); // members 7 and 8 wounded
    setCarry(w, 0, false);                                      // so nobody is sent on tick 0
    w.step();
    const std::vector<std::uint32_t> ms = w.squads()[0].members;
    CHECK(w.soldierCarriedBy(ms[7]) == kNoSoldier);
    w.stepN(18); // tick 19
    // W7 at (101, 101): the leader beside him (excluded), member 1 pinned at 9 m, members 2 and 3 tied at 11
    // m (the lower index goes); W8 at (141, 101): members 4-6 at 10 m from him (member 4), 2 and 3 out of
    // reach.
    const Vec2 at[9] = {{102, 101}, {110, 101}, {112, 101}, {90, 101}, {151, 101},
                        {151, 101}, {151, 101}, {101, 101}, {141, 101}};
    for (std::uint32_t k = 0; k < 9; ++k)
        WorldTestAccess::place(w, ms[k], at[k]);
    WorldTestAccess::setSuppression(w, ms[1], 70, SuppressionState::Pinned, w.tick(), std::nullopt);
    setCarry(w, 0, true);
    w.step(); // tick 19: carry on, no assignment (not a whole second)
    CHECK(w.soldierCarriedBy(ms[7]) == kNoSoldier);
    w.step(); // tick 20
    CHECK(w.soldierCarriedBy(ms[7]) == ms[2]);
    CHECK(w.soldierCarriedBy(ms[8]) == ms[4]);
    CHECK(w.soldierCarryPhase(ms[2]) == CarryPhase::Fetching);
    SUBCASE("nobody within reach_m: the man waits") {
        World v(config());
        v.submit(spawnCmd(v, 0, "adc_rifle_squad", {101, 101}, 1));
        setCarry(v, 0, false);
        v.step();
        const std::vector<std::uint32_t> vs = v.squads()[0].members;
        WorldTestAccess::place(v, vs[8], {101, 101});
        for (std::uint32_t k = 1; k < 8; ++k)
            WorldTestAccess::place(v, vs[k], {126.5f, 101}); // 25.5 m
        setCarry(v, 0, true);
        v.stepN(40);
        CHECK(v.soldierCarriedBy(vs[8]) == kNoSoldier);
        WorldTestAccess::place(v, vs[1], {126, 101}); // exactly 25 m: in reach
        v.stepN(20);
        CHECK(v.soldierCarriedBy(vs[8]) == vs[1]);
    }
    SUBCASE("a man of a class that takes no cover is no seeker, so never sent") {
        DataTables d = tables();
        d.combat->classes[static_cast<std::size_t>(UnitClass::Infantry)].usesCover = false;
        World v(config(d));
        const std::uint32_t s = spawn(v, 0, "adc_rifle_squad", {101, 101});
        const std::uint32_t man = v.squads()[s].members[8];
        WorldTestAccess::wound(v, man);
        setCarry(v, s, true);
        v.stepN(40);
        CHECK(v.soldierWounded(man));
        CHECK(v.soldierCarriedBy(man) == kNoSoldier);
    }
}

TEST_CASE("carry: SetCarry is obeyed for the squad's owner only") {
    World w(config());
    const std::uint32_t sq = spawn(w, 0, "adc_rifle_squad", {101, 101});
    w.submit({.tick = w.tick(), .player = 1, .type = CommandType::SetCarry, .squad = sq, .on = true});
    w.step();
    CHECK_FALSE(w.squadCarry(sq));
    setCarry(w, sq, true);
    w.step();
    CHECK(w.squadCarry(sq));
}

TEST_CASE("carry: W stops crawling once he has a bearer and stays where he is dropped") {
    World w(config());
    w.submit(spawnCmd(w, 0, "adc_rifle_squad", {101, 101}, 1)); // member 8 wounded
    setCarry(w, 0, false);
    w.step();
    const std::vector<std::uint32_t> ms = w.squads()[0].members;
    w.stepN(18); // tick 19
    for (std::uint32_t k = 0; k < 8; ++k)
        WorldTestAccess::place(w, ms[k], {141, Scalar(101 + k)}); // 40 m off: out of reach
    WorldTestAccess::place(w, ms[1], {121, 101});                 // 20 m: the one sent
    WorldTestAccess::place(w, ms[8], {101, 101});
    WorldTestAccess::setGoal(w, ms[8], {101, 121}); // a crawl under way, 20 m north
    setCarry(w, 0, true);
    w.step(); // tick 19: no assignment yet, he crawls
    CHECK(w.soldierPosition(ms[8]).y > Scalar(101));
    w.step(); // tick 20: member 1 is sent
    REQUIRE(w.soldierCarriedBy(ms[8]) == ms[1]);
    const Vec2 lying = w.soldierPosition(ms[8]);
    for (int k = 0; k < 40; ++k) {
        w.step();
        CHECK(w.soldierCarryPhase(ms[1]) == CarryPhase::Fetching);
        CHECK(w.soldierPosition(ms[8]) == lying); // no crawl while he has a bearer
    }
    setCarry(w, 0, false);
    w.step();
    CHECK(countEvents(w, CombatEventType::CarryEnded, 0) == 1);
    for (int k = 0; k < 100; ++k) {
        w.step();
        CHECK(w.soldierPosition(ms[8]) == lying); // dropped: he stays, the old crawl is not taken up
    }
}

TEST_CASE("T-CARRY-2: the lift holds the bearer for pickup_s, then the carry caps the squad at carry_mps") {
    SUBCASE("lift: CarryStarted 40 steps after he reaches his man, unmoved by a Move order") {
        World w(config());
        const std::uint32_t sq = spawn(w, 0, "adc_rifle_squad", {101, 101}, 4);
        const std::uint32_t man = w.squads()[sq].members[5];
        const std::uint32_t d = w.soldierCarriedBy(man);
        REQUIRE(d != kNoSoldier);
        const std::uint32_t leader = w.squads()[sq].leader;
        Tick t = kNeverTick, started = kNeverTick;
        Vec2 at{};
        bool ordered = false;
        while (w.tick() < 400 && started == kNeverTick) {
            if (t != kNeverTick && w.tick() == t + 5) {
                order(w, CommandType::Move, sq, {61, 101});
                ordered = true;
            }
            const Vec2 leaderWas = w.soldierPosition(leader);
            w.step();
            const Tick now = w.tick() - 1;
            for (const CombatEvent& e : w.events())
                if (e.type == CombatEventType::CarryStarted && e.shooter == d) {
                    CHECK(e.target == man);
                    started = now;
                }
            if (t == kNeverTick && w.soldierCarryPhase(d) == CarryPhase::Lifting) {
                t = now;
                at = w.soldierPosition(d);
                CHECK(length(at - w.soldierPosition(man)) <= WorldConfig{}.arriveRadius);
            } else if (t != kNeverTick && now <= t + 40) {
                CAPTURE(now);
                CHECK(w.soldierPosition(d).x == at.x);
                CHECK(w.soldierPosition(d).y == at.y);
            }
            // 5.4: while a bearer is at work the leader walks at most carry_mps.
            CHECK(length(w.soldierPosition(leader) - leaderWas) <= Scalar(1.2) * kTickSeconds + Scalar(1e-4));
        }
        REQUIRE(t != kNeverTick);
        CHECK(ordered);
        CHECK(started == t + 40);
        CHECK(w.squads()[sq].moving);
    }
    SUBCASE("carry: Move 200 m east, the leader advances 120 m +- 2 in 100 s, the carried on their bearers") {
        World w(config());
        const std::uint32_t sq = spawn(w, 0, "adc_rifle_squad", {101, 101}, 4);
        runUntilCarrying(w, sq);
        const std::uint32_t leader = w.squads()[sq].leader;
        const Vec2 from = w.soldierPosition(leader);
        order(w, CommandType::Move, sq, from + Vec2{200, 0});
        std::vector<Vec2> was(w.soldierCount());
        for (int k = 0; k < 2000; ++k) {
            for (std::uint32_t i = 0; i < w.soldierCount(); ++i)
                was[i] = w.soldierPosition(i);
            w.step();
            checkCarried(w);
            // 5.4: a carrying bearer never steps faster than carry_mps (a follower's catch-up included).
            for (const auto m : woundedOf(w, sq)) {
                const std::uint32_t d = w.soldierCarriedBy(m);
                REQUIRE(d != kNoSoldier);
                CHECK(length(w.soldierPosition(d) - was[d]) <= Scalar(1.2) * kTickSeconds + Scalar(1e-4));
            }
        }
        const Scalar advanced = w.soldierPosition(leader).x - from.x;
        CAPTURE(advanced);
        CHECK(std::abs(advanced - Scalar(120)) <= Scalar(2));
        for (const auto m : woundedOf(w, sq)) {
            const std::uint32_t d = w.soldierCarriedBy(m);
            REQUIRE(d != kNoSoldier);
            CHECK(w.soldierPosition(m).x - from.x > Scalar(100)); // they came along
        }
    }
    SUBCASE("fetch: a fast Move does not pull the bearer off his man; he walks at walk x speed_mult") {
        World w(config());
        w.submit(spawnCmd(w, 0, "adc_rifle_squad", {101, 101}, 1)); // member 8 wounded
        setCarry(w, 0, false);
        w.step();
        const std::vector<std::uint32_t> ms = w.squads()[0].members;
        w.stepN(18); // tick 19
        for (std::uint32_t k = 0; k < 8; ++k)
            WorldTestAccess::place(w, ms[k], {101, Scalar(101 + k)}); // 40 m from W: out of reach
        WorldTestAccess::place(w, ms[4], {121, 101});                 // 20 m: the one sent
        WorldTestAccess::place(w, ms[8], {141, 101});
        setCarry(w, 0, true);
        w.submit({.tick = w.tick(),
                  .player = 0,
                  .type = CommandType::Move,
                  .squad = 0,
                  .target = {101, 201},
                  .pace = MovePace::Fast});
        w.stepN(2); // tick 20: member 4 is sent
        REQUIRE(w.soldierCarriedBy(ms[8]) == ms[4]);
        REQUIRE(w.squads()[0].moving);
        // Suppressed (speed_mult 0.75): walk_mps x 0.75 a step, no fast pace, no follower factor.
        const Scalar step =
            tables().combat->walkMps * kTickSeconds * tables().combat->suppression.suppressed.speedMult;
        for (int k = 0; k < 100; ++k) {
            WorldTestAccess::setSuppression(w, ms[4], 30, SuppressionState::Suppressed, w.tick(),
                                            std::nullopt);
            const Scalar before = length(w.soldierPosition(ms[4]) - w.soldierPosition(ms[8]));
            w.step();
            REQUIRE(w.soldierCarryPhase(ms[4]) == CarryPhase::Fetching);
            const Scalar after = length(w.soldierPosition(ms[4]) - w.soldierPosition(ms[8]));
            CHECK(before - after == doctest::Approx(step).epsilon(1e-3));
        }
    }
}

TEST_CASE("carry: a bearer picks no target and takes no cover cell") {
    World w(config());
    const std::uint32_t sq = spawn(w, 0, "adc_rifle_squad", {101, 101}, 4);
    // An enemy 150 m north that never fires back and never dies, spotted by everyone.
    const std::uint32_t foe = 1;
    w.submit(spawnCmd(w, 1, "adc_rifle_squad", {101, 251}));
    w.submit({.tick = w.tick(),
              .player = 1,
              .type = CommandType::SetFireMode,
              .squad = foe,
              .fireMode = FireMode::HoldFire});
    w.step();
    for (const auto m : w.squads()[foe].members)
        WorldTestAccess::setHp(w, m, 1000000);
    bool someoneAimed = false;
    for (int k = 0; k < 200; ++k) {
        for (const auto m : w.squads()[foe].members)
            WorldTestAccess::forceSpotted(w, 0, m);
        w.step();
        for (const auto m : w.squads()[sq].members) {
            if (!w.soldierAlive(m)) continue;
            if (w.soldierBearing(m) != kNoSoldier) {
                CHECK(w.soldierTarget(m) == kNoTarget);
                CHECK_FALSE(w.soldierCoverCell(m));
            } else {
                someoneAimed = someoneAimed || w.soldierTarget(m) != kNoTarget;
            }
        }
    }
    CHECK(someoneAimed); // the rule, not the set-up, keeps the bearers' targets empty
}

TEST_CASE("carry: a man aiming when he is sent drops his target in that step") {
    World w(config());
    w.submit(spawnCmd(w, 0, "adc_rifle_squad", {101, 101}, 4));
    setCarry(w, 0, false);
    const std::uint32_t foe = 1;
    w.submit(spawnCmd(w, 1, "adc_rifle_squad", {101, 251}));
    w.submit({.tick = w.tick(),
              .player = 1,
              .type = CommandType::SetFireMode,
              .squad = foe,
              .fireMode = FireMode::HoldFire});
    w.step();
    for (const auto m : w.squads()[foe].members)
        WorldTestAccess::setHp(w, m, 1000000);
    const std::vector<std::uint32_t> ms = w.squads()[0].members;
    const auto spot = [&] {
        for (const auto m : w.squads()[foe].members)
            WorldTestAccess::forceSpotted(w, 0, m);
    };
    // Every fit man but the leader aims (the bearers-to-be among them), on a tick before a whole second.
    bool aiming = false;
    for (int k = 0; k < 400 && !aiming; ++k) {
        spot();
        w.step();
        aiming = w.tick() % kTicksPerSecond == 0;
        for (std::uint32_t j = 1; j < 5; ++j)
            aiming = aiming && w.soldierTarget(ms[j]) != kNoTarget;
    }
    REQUIRE(aiming);
    spot();
    setCarry(w, 0, true);
    w.step(); // a whole second: the four are sent after this step's targets were picked
    for (std::uint32_t j = 5; j < 9; ++j) {
        const std::uint32_t d = w.soldierCarriedBy(ms[j]);
        REQUIRE(d != kNoSoldier);
        CHECK(w.soldierTarget(d) == kNoTarget);
    }
}

TEST_CASE("carry: the ramp never boards a lifting bearer; he boards with his man once he carries") {
    World w(config());
    w.submit(spawnCmd(w, 0, "adc_rifle_squad", {101, 101}, 1)); // member 8 wounded
    setCarry(w, 0, false);
    w.step();
    const std::vector<std::uint32_t> ms = w.squads()[0].members;
    const std::uint32_t apc = carrier(w); // R about (101, 127), board_radius_m 3
    // Everybody at the ramp; member 1 has just started to lift W.
    for (const auto m : ms)
        WorldTestAccess::place(w, m, {101, 126});
    WorldTestAccess::link(w, ms[1], ms[8], CarryPhase::Lifting, w.tick());
    setCarry(w, 0, true);
    order(w, CommandType::Mount, 0, {}, apc);
    const Tick lifted = w.tick() + 40;
    bool boardedEarly = false;
    for (int k = 0; k < 600 && w.squadMount(0).state != MountState::Aboard; ++k) {
        w.step();
        checkCarried(w);
        boardedEarly = boardedEarly || (w.soldierAboard(ms[1]) && w.tick() <= lifted);
    }
    REQUIRE(w.squadMount(0).state == MountState::Aboard);
    CHECK_FALSE(boardedEarly);
    CHECK(w.soldierAboard(ms[8]) == std::optional<std::uint32_t>(apc));
    CHECK(w.carrierPassengers(apc) == 9);
}

TEST_CASE("carry: Mount's seat test counts the wounded with a bearer (transport.md 4.1 rule 3)") {
    DataTables d = tables();
    for (auto& [id, n] : d.combat->transport.seats)
        if (id == "adc_apc") n = 8;
    World w(config(d));
    const std::uint32_t sq = spawn(w, 0, "adc_rifle_squad", {101, 101}, 4);
    const std::uint32_t apc = carrier(w);
    REQUIRE(w.carrierSeats(apc) == 8);
    order(w, CommandType::Mount, sq, {}, apc);
    w.step();
    CHECK(droppedMount(w, sq)); // 5 + 4 fetching or carrying > 8
    setCarry(w, sq, false);
    w.step();
    order(w, CommandType::Mount, sq, {}, apc);
    w.step();
    CHECK_FALSE(droppedMount(w, sq)); // the wounded without a bearer stay behind: 5 <= 8
}

TEST_CASE("carry: the first-boarding check counts another boarding squad's carried wounded (5.5)") {
    World w(config());
    const std::uint32_t sq = spawn(w, 0, "adc_rifle_squad", {101, 101}, 4);
    const std::uint32_t apc = carrier(w);
    runUntilCarrying(w, sq);
    order(w, CommandType::Mount, sq, {}, apc);
    for (int k = 0; k < 3000 && w.squadMount(sq).state != MountState::Boarding; ++k)
        w.step();
    REQUIRE(w.squadMount(sq).state == MountState::Boarding);
    // The AT team waits at the ramp. Its first boarding: aboard + the casualty squad's fit men not aboard +
    // its four carried wounded + 3 > 9. Without the wounded it would be 5 + 3 <= 9.
    const std::uint32_t at = spawn(w, 0, "adc_at_team", {101, 125});
    order(w, CommandType::Mount, at, {}, apc);
    bool refused = false;
    std::uint32_t woundedAboard = 0;
    for (int k = 0; k < 2000 && !refused; ++k) {
        w.step();
        refused = droppedMount(w, at);
        if (refused) woundedAboard = aboardOf(w, sq, true);
    }
    CHECK(refused);
    CHECK(woundedAboard < 2); // the set-up: with two aboard even the old count would refuse
    CHECK(aboardOf(w, at, false) == 0);
}

TEST_CASE("T-CARRY-3: carried wounded take a seat each and board with their bearers") {
    SUBCASE("5 riders and 4 wounded aboard, four CarryEnded; then an AT team is refused at the ramp") {
        Loaded l = loaded();
        World& w = *l.w;
        CHECK(l.carryEndedBoarded == 4);
        CHECK(aboardOf(w, l.squad, false) == 5);
        CHECK(aboardOf(w, l.squad, true) == 4);
        CHECK(w.carrierPassengers(l.apc) == 9);
        for (const auto m : w.squads()[l.squad].members)
            CHECK(w.soldierCarriedBy(m) == kNoSoldier);
        const std::uint32_t at = spawn(w, 0, "adc_at_team", {101, 111});
        order(w, CommandType::Mount, at, {}, l.apc);
        w.step();
        CHECK_FALSE(droppedMount(w, at)); // 3 <= 9: accepted at the command step
        CHECK(w.squadMount(at).state == MountState::Approaching);
        bool refused = false;
        for (int k = 0; k < 2000 && !refused; ++k) {
            w.step();
            refused = droppedMount(w, at);
        }
        CHECK(refused); // 9 aboard + 3 > 9 at the first boarding
        CHECK(aboardOf(w, at, false) == 0);
        CHECK(w.carrierPassengers(l.apc) == 9);
    }
    SUBCASE("the reverse: the AT team aboard first, the casualty squad is refused at the ramp (3 + 9 > 9)") {
        World w(config());
        const std::uint32_t sq = spawn(w, 0, "adc_rifle_squad", {101, 101}, 4);
        const std::uint32_t apc = carrier(w);
        const std::uint32_t at = spawn(w, 0, "adc_at_team", {101, 116});
        order(w, CommandType::Mount, at, {}, apc);
        runUntilMounted(w, at);
        runUntilCarrying(w, sq);
        order(w, CommandType::Mount, sq, {}, apc);
        w.step();
        CHECK_FALSE(droppedMount(w, sq)); // 5 + 4 = 9 <= 9
        bool refused = false;
        for (int k = 0; k < 3000 && !refused; ++k) {
            w.step();
            checkCarried(w);
            refused = droppedMount(w, sq);
        }
        CHECK(refused);
        CHECK(aboardOf(w, sq, false) + aboardOf(w, sq, true) == 0);
        CHECK(w.carrierPassengers(apc) == 3);
        CHECK(allCarrying(w, sq)); // the refusal halts the squad; nobody drops his man
    }
    SUBCASE("carry off: the 5 fit men board, the 4 wounded stay on the ground, then the AT team boards") {
        World w(config());
        w.submit(spawnCmd(w, 0, "adc_rifle_squad", {101, 101}, 4));
        setCarry(w, 0, false);
        w.step();
        const std::uint32_t sq = 0;
        const std::uint32_t apc = carrier(w);
        std::vector<Vec2> lying;
        for (const auto m : woundedOf(w, sq))
            lying.push_back(w.soldierPosition(m));
        order(w, CommandType::Mount, sq, {}, apc);
        runUntilMounted(w, sq);
        CHECK(aboardOf(w, sq, false) == 5);
        CHECK(aboardOf(w, sq, true) == 0);
        CHECK(w.carrierPassengers(apc) == 5);
        const std::vector<std::uint32_t> wd = woundedOf(w, sq);
        for (std::size_t k = 0; k < wd.size(); ++k)
            CHECK(length(w.soldierPosition(wd[k]) - lying[k]) == doctest::Approx(0));
        const std::uint32_t at = spawn(w, 0, "adc_at_team", {101, 116});
        order(w, CommandType::Mount, at, {}, apc);
        runUntilMounted(w, at);
        CHECK(w.carrierPassengers(apc) == 8);
    }
}

TEST_CASE("carry: wounded stay aboard on Dismount and ride the carrier") {
    Loaded l = loaded();
    World& w = *l.w;
    order(w, CommandType::Dismount, l.squad);
    bool out = false;
    for (int k = 0; k < 600 && !out; ++k) {
        w.step();
        for (const CombatEvent& e : w.events())
            out = out || (e.type == CombatEventType::Dismounted && e.squad == l.squad);
    }
    REQUIRE(out);
    CHECK(w.squadMount(l.squad).state == MountState::None);
    CHECK(aboardOf(w, l.squad, false) == 0);
    CHECK(aboardOf(w, l.squad, true) == 4);
    CHECK(w.carrierPassengers(l.apc) == 4);
    // The carrier drives off: its wounded ride at its position; nobody carries or drags them, even after the
    // squad turns carry off and sits quiet (the drag skips a man aboard).
    setCarry(w, l.squad, false);
    order(w, CommandType::Move, l.apc, {101, 201});
    for (int k = 0; k < 600; ++k) {
        w.step();
        const Vec2 hull = w.soldierPosition(w.squads()[l.apc].members[0]);
        for (const auto m : woundedOf(w, l.squad)) {
            CHECK(w.soldierAboard(m) == std::optional<std::uint32_t>(l.apc));
            CHECK(w.soldierPosition(m).x == hull.x);
            CHECK(w.soldierPosition(m).y == hull.y);
            CHECK(w.soldierDraggedBy(m) == kNoSoldier);
            CHECK(w.soldierCarriedBy(m) == kNoSoldier);
        }
    }
    CHECK(w.soldierPosition(w.squads()[l.apc].members[0]).y > Scalar(150));
}

TEST_CASE("T-CARRY-4: a carrier killed with wounded aboard loses them first, with no draw") {
    Loaded l = loaded();
    World& w = *l.w;
    const std::vector<std::uint32_t> wd = woundedOf(w, l.squad);
    REQUIRE(wd.size() == 4);
    const std::uint32_t hull = w.squads()[l.apc].members[0];
    const Vec2 ramp =
        w.soldierPosition(hull) - w.soldierHeading(hull) * tables().combat->transport.rampOffsetM;
    const Rng before = WorldTestAccess::rng(w);
    WorldTestAccess::carrierKilled(w, hull, VehicleOutcome::KnockedOut);
    const std::vector<CombatEvent> es = w.events();
    // Four WoundedLost (carrier = the APC) before anything else, in soldier index order.
    REQUIRE(es.size() >= 4);
    for (std::size_t k = 0; k < 4; ++k) {
        CHECK(es[k].type == CombatEventType::WoundedLost);
        CHECK(es[k].target == wd[k]);
        CHECK(es[k].carrier == l.apc);
    }
    // Exactly five passenger draws: the stream of a carrier with 5 riders and no wounded.
    Rng advanced = before;
    for (int k = 0; k < 5; ++k)
        advanced.chance(tables().combat->vehicleDamage.bailSurviveKnockedOut);
    const Rng after = WorldTestAccess::rng(w);
    CHECK(std::equal(after.state(), after.state() + 4, advanced.state()));
    const auto hit = std::find_if(
        es.begin(), es.end(), [](const CombatEvent& e) { return e.type == CombatEventType::PassengersHit; });
    REQUIRE(hit != es.end());
    CHECK(hit->killed + hit->survived == 5);
    // Casualty points: only the riders who failed their draw are this tick's deaths (with the carrier's own,
    // which the apply step adds); the lost wounded were casualties already.
    const std::vector<std::uint32_t>& deaths = WorldTestAccess::deaths(w);
    CHECK(deaths.size() == hit->killed);
    for (const auto m : wd) {
        CHECK(std::find(deaths.begin(), deaths.end(), m) == deaths.end());
        CHECK_FALSE(w.soldierWounded(m)); // a plain casualty now
        CHECK_FALSE(w.soldierAboard(m));
        CHECK_FALSE(w.soldierAlive(m));
        CHECK(length(w.soldierPosition(m) - ramp) < Scalar(1e-3));
    }
    CHECK(w.carrierPassengers(l.apc) == 0);
    SUBCASE("only wounded aboard (the riders got out): four lost, no draw at all") {
        Loaded e = loaded();
        World& v = *e.w;
        order(v, CommandType::Dismount, e.squad);
        v.stepN(200);
        REQUIRE(v.carrierPassengers(e.apc) == 4);
        const Rng b = WorldTestAccess::rng(v);
        WorldTestAccess::carrierKilled(v, v.squads()[e.apc].members[0], VehicleOutcome::BrewedUp);
        const Rng a = WorldTestAccess::rng(v);
        CHECK(std::equal(a.state(), a.state() + 4, b.state())); // four lost, no draw at all
        CHECK(countEvents(v, CombatEventType::WoundedLost) == 4);
        CHECK(countEvents(v, CombatEventType::PassengersHit) == 0);
    }
}

TEST_CASE(
    "T-CARRY-5: a carrying bearer killed drops his man there; the next second another fit man takes him") {
    World w(config());
    const std::uint32_t sq = spawn(w, 0, "adc_rifle_squad", {101, 101}, 3); // 5 fit men besides the leader
    runUntilCarrying(w, sq);
    while (w.tick() % kTicksPerSecond != 5)
        w.step();
    const std::uint32_t man = woundedOf(w, sq)[0];
    const std::uint32_t d = w.soldierCarriedBy(man);
    REQUIRE(d != kNoSoldier);
    std::set<std::uint32_t> busy;
    for (const auto m : woundedOf(w, sq))
        busy.insert(w.soldierCarriedBy(m));
    const Vec2 there = w.soldierPosition(d);
    WorldTestAccess::kill(w, d);
    w.step();
    CHECK(countEvents(w, CombatEventType::CarryEnded) == 1);
    for (const CombatEvent& e : w.events())
        if (e.type == CombatEventType::CarryEnded) {
            CHECK(e.shooter == d);
            CHECK(e.target == man);
            CHECK(e.survived == 0);
        }
    CHECK(w.soldierCarriedBy(man) == kNoSoldier);
    CHECK(w.soldierBearing(d) == kNoSoldier);
    CHECK(w.soldierPosition(man).x == there.x);
    CHECK(w.soldierPosition(man).y == there.y);
    while (w.tick() % kTicksPerSecond != 0)
        w.step();
    w.step(); // the assignment second
    const std::uint32_t e = w.soldierCarriedBy(man);
    REQUIRE(e != kNoSoldier);
    CHECK(e != d);
    CHECK(e != w.squads()[sq].leader);
    CHECK(busy.count(e) == 0); // a free man, not another bearer
    CHECK(w.soldierAlive(e));
}

TEST_CASE("T-CARRY-6: SetCarry off drops every carry on that step and lifts the leader's cap") {
    World w(config());
    const std::uint32_t sq = spawn(w, 0, "adc_rifle_squad", {101, 101}, 4);
    runUntilCarrying(w, sq);
    const std::uint32_t leader = w.squads()[sq].leader;
    order(w, CommandType::Move, sq, w.soldierPosition(leader) + Vec2{200, 0});
    w.stepN(200);
    setCarry(w, sq, false);
    w.step();
    CHECK(countEvents(w, CombatEventType::CarryEnded, 0) == 4);
    CHECK_FALSE(w.squadCarry(sq));
    std::vector<Vec2> lying;
    for (const auto m : woundedOf(w, sq)) {
        CHECK(w.soldierCarriedBy(m) == kNoSoldier);
        lying.push_back(w.soldierPosition(m));
    }
    const Vec2 was = w.soldierPosition(leader);
    w.stepN(20);
    CHECK(length(w.soldierPosition(leader) - was) > Scalar(1.6)); // the walk again, not 1.2 m a second
    const std::vector<std::uint32_t> wd = woundedOf(w, sq);
    for (std::size_t k = 0; k < wd.size(); ++k) {
        CHECK(w.soldierPosition(wd[k]).x == lying[k].x); // left behind where dropped
        CHECK(w.soldierPosition(wd[k]).y == lying[k].y);
    }
    SUBCASE("on again: nobody is sent while the squad is on the move and its men out of reach") {
        w.stepN(400);
        setCarry(w, sq, true);
        w.stepN(40);
        for (const auto m : woundedOf(w, sq))
            CHECK(w.soldierCarriedBy(m) == kNoSoldier); // 25 m behind and more: they wait
    }
}

TEST_CASE("carry: drops on pinned, broken and garrison; no carry without a casevac block") {
    const auto ready = [](World& w) {
        const std::uint32_t sq = spawn(w, 0, "adc_rifle_squad", {101, 101}, 4);
        runUntilCarrying(w, sq);
        return sq;
    };
    SUBCASE("pinned: that bearer drops; the others carry on") {
        World w(config());
        const std::uint32_t sq = ready(w);
        const std::uint32_t man = woundedOf(w, sq)[0];
        const std::uint32_t d = w.soldierCarriedBy(man);
        WorldTestAccess::setSuppression(w, d, 70, SuppressionState::Pinned, w.tick(), std::nullopt);
        w.step();
        CHECK(countEvents(w, CombatEventType::CarryEnded, 0) == 1);
        CHECK(w.soldierCarriedBy(man) == kNoSoldier);
        CHECK(allCarrying(w, sq) == false);
    }
    // The drop check and the assignment alone, on a whole second (so the assignment runs too): a step's
    // suppression pass would rally a squad broken by hand at once.
    const auto onSecond = [](World& w) {
        while (w.tick() % kTicksPerSecond != 0)
            w.step();
    };
    SUBCASE("broken: every carry drops, and nobody is sent while broken") {
        World w(config());
        const std::uint32_t sq = ready(w);
        onSecond(w);
        WorldTestAccess::setBroken(w, sq, true);
        WorldTestAccess::updateCarries(w);
        CHECK(countEvents(w, CombatEventType::CarryEnded, 0) == 4);
        CHECK(woundedOf(w, sq).size() == 4);
        for (const auto m : woundedOf(w, sq))
            CHECK(w.soldierCarriedBy(m) == kNoSoldier);
    }
    SUBCASE("ordered to garrison: every carry drops, and nobody is sent while garrisoning") {
        World w(config());
        const std::uint32_t sq = ready(w);
        WorldTestAccess::setGarrisonState(w, sq, GarrisonState::Approaching); // as a Garrison order does
        w.step();
        CHECK(countEvents(w, CombatEventType::CarryEnded, 0) == 4);
        onSecond(w);
        WorldTestAccess::setGarrisonState(w, sq, GarrisonState::Approaching);
        WorldTestAccess::updateCarries(w);
        for (const auto m : woundedOf(w, sq))
            CHECK(w.soldierCarriedBy(m) == kNoSoldier);
    }
    SUBCASE("mounting: nobody is sent while the mount state is not None") {
        World w(config());
        w.submit(spawnCmd(w, 0, "adc_rifle_squad", {101, 101}, 4));
        setCarry(w, 0, false);
        w.step();
        const std::uint32_t apc = carrier(w);
        order(w, CommandType::Mount, 0, {}, apc);
        w.step();
        setCarry(w, 0, true);
        for (int k = 0; k < 600; ++k) {
            w.step();
            REQUIRE(w.squadMount(0).state != MountState::None);
            for (const auto m : woundedOf(w, 0))
                CHECK(w.soldierCarriedBy(m) == kNoSoldier);
        }
        CHECK(w.squadMount(0).state == MountState::Aboard); // the five fit men
    }
    SUBCASE("no casevac block: SetCarry is stored, nobody is ever sent") {
        DataTables d = tables();
        d.combat->casevac = {};
        World w(config(d));
        const std::uint32_t sq = spawn(w, 0, "adc_rifle_squad", {101, 101}, 4);
        CHECK(w.squadCarry(sq));
        setCarry(w, sq, false);
        w.step();
        CHECK_FALSE(w.squadCarry(sq));
        setCarry(w, sq, true);
        w.stepN(100);
        CHECK(w.squadCarry(sq));
        for (const auto m : woundedOf(w, sq))
            CHECK(w.soldierCarriedBy(m) == kNoSoldier);
    }
}

TEST_CASE("carry: hashed, saved and replayed") {
    SUBCASE("the hash: carry flag, link and casevac numbers only while used") {
        World a(config()), b(config());
        spawn(a, 0, "adc_rifle_squad", {101, 101});
        spawn(b, 0, "adc_rifle_squad", {101, 101});
        REQUIRE(a.stateHash() == b.stateHash());
        setCarry(b, 0, true); // no wounded: only the flag differs
        a.step();
        b.step();
        CHECK(a.stateHash() != b.stateHash());
        // Which squad has it.
        World a2(config()), b2(config());
        for (World* x : {&a2, &b2}) {
            spawn(*x, 0, "adc_rifle_squad", {101, 101});
            spawn(*x, 0, "adc_rifle_squad", {141, 101});
        }
        setCarry(a2, 0, true);
        setCarry(b2, 1, true);
        a2.step();
        b2.step();
        CHECK(a2.stateHash() != b2.stateHash());
        // The casevac numbers count only while a squad has carry on; each of the three.
        for (int field = 0; field < 3; ++field) {
            CAPTURE(field);
            DataTables other = tables();
            CasevacRules& k = other.combat->casevac;
            (field == 0 ? k.carryMps : field == 1 ? k.pickupS : k.reachM) += Scalar(0.5);
            World c(config()), e(config(other));
            spawn(c, 0, "adc_rifle_squad", {101, 101});
            spawn(e, 0, "adc_rifle_squad", {101, 101});
            CHECK(c.stateHash() == e.stateHash());
            setCarry(c, 0, true);
            setCarry(e, 0, true);
            c.step();
            e.step();
            CHECK(c.stateHash() != e.stateHash());
        }
        // Each part of a link alone: its phase, its lift tick, the man it is to.
        World f(config()), g(config());
        spawn(f, 0, "adc_rifle_squad", {101, 101}, 4);
        spawn(g, 0, "adc_rifle_squad", {101, 101}, 4);
        const std::uint32_t man = woundedOf(f, 0)[0], other = woundedOf(f, 0)[1];
        const std::uint32_t d = f.soldierCarriedBy(man);
        REQUIRE(f.stateHash() == g.stateHash());
        WorldTestAccess::setBearing(g, d, man, CarryPhase::Lifting, 0);
        CHECK(f.stateHash() != g.stateHash());
        WorldTestAccess::setBearing(f, d, man, CarryPhase::Lifting, 1);
        CHECK(f.stateHash() != g.stateHash());
        WorldTestAccess::setBearing(f, d, man, CarryPhase::Lifting, 0);
        REQUIRE(f.stateHash() == g.stateHash());
        WorldTestAccess::setBearing(g, d, other, CarryPhase::Lifting, 0);
        CHECK(f.stateHash() != g.stateHash());
    }
    SUBCASE("snapshots mid-fetch, mid-lift, mid-carry, aboard and after the dismount round-trip") {
        World w(config());
        const std::uint32_t sq = spawn(w, 0, "adc_rifle_squad", {101, 101}, 4);
        const std::uint32_t apc = carrier(w);
        std::vector<std::vector<std::uint8_t>> saves;
        saves.push_back(w.saveSnapshot()); // fetching
        bool lift = false, carry = false;
        while (!allCarrying(w, sq)) {
            w.step();
            for (const auto m : woundedOf(w, sq)) {
                const std::uint32_t d = w.soldierCarriedBy(m);
                if (d == kNoSoldier) continue;
                if (!lift && w.soldierCarryPhase(d) == CarryPhase::Lifting) {
                    lift = true;
                    saves.push_back(w.saveSnapshot());
                }
                if (!carry && w.soldierCarryPhase(d) == CarryPhase::Carrying) {
                    carry = true;
                    saves.push_back(w.saveSnapshot());
                }
            }
        }
        REQUIRE((lift && carry));
        order(w, CommandType::Mount, sq, {}, apc);
        runUntilMounted(w, sq);
        saves.push_back(w.saveSnapshot()); // the wounded aboard with their squad
        order(w, CommandType::Dismount, sq);
        w.stepN(200);
        REQUIRE(w.squadMount(sq).state == MountState::None);
        REQUIRE(w.carrierPassengers(apc) == 4);
        saves.push_back(w.saveSnapshot()); // the wounded aboard, their squad not mounted
        order(w, CommandType::Move, apc, {101, 201});
        const Tick end = w.tick() + 300;
        while (w.tick() < end)
            w.step();
        for (const auto& bytes : saves) {
            auto copy = World::loadSnapshot(bytes, config());
            REQUIRE(copy);
            // The orders given after the save (each was given just before a step, so none was pending at it).
            for (const Command& c : w.replay().commands)
                if (c.tick >= copy->tick()) copy->submit(c);
            while (copy->tick() < end)
                copy->step();
            CHECK(copy->stateHash() == w.stateHash());
        }
        // The same commands from the replay alone (Command::wounded included) rebuild the same World.
        const World replayed = World::fromReplay(w.replay(), w.tick(), config());
        CHECK(replayed.stateHash() == w.stateHash());
        // A save loads only under the same casevac numbers (they are not in the data hash).
        DataTables slow = tables();
        slow.combat->casevac.pickupS = 3;
        CHECK_FALSE(World::loadSnapshot(saves[0], config(slow)));
    }
    SUBCASE("a save whose carry links cannot be is refused") {
        const auto refused = [](const std::function<void(World&, std::uint32_t, std::uint32_t)>& edit,
                                const DataTables& d = tables()) {
            World w(config(d));
            spawn(w, 0, "adc_rifle_squad", {101, 101}, 4);
            spawn(w, 0, "adc_rifle_squad", {151, 101}, 1);
            carrier(w); // squad 2
            const std::uint32_t man = woundedOf(w, 0)[0];
            edit(w, man, w.squads()[0].members[0]); // the leader, never a bearer
            return !World::loadSnapshot(w.saveSnapshot(), config(d)).has_value();
        };
        CHECK_FALSE(refused([](World&, std::uint32_t, std::uint32_t) {})); // the control loads
        // A link with no phase, a phase with no link, a phase out of range.
        CHECK(refused([](World& w, std::uint32_t man, std::uint32_t) {
            const std::uint32_t d = w.soldierCarriedBy(man);
            WorldTestAccess::setBearing(w, d, man, CarryPhase::None, 0);
        }));
        CHECK(refused([](World& w, std::uint32_t, std::uint32_t) {
            WorldTestAccess::setBearing(w, w.squads()[0].members[0], kNoSoldier, CarryPhase::Fetching, 0);
        }));
        CHECK(refused([](World& w, std::uint32_t man, std::uint32_t) {
            const std::uint32_t d = w.soldierCarriedBy(man);
            WorldTestAccess::setBearing(w, d, man, static_cast<CarryPhase>(4), 0);
        }));
        // A lift tick in the future, or set while fetching.
        CHECK(refused([](World& w, std::uint32_t man, std::uint32_t) {
            const std::uint32_t d = w.soldierCarriedBy(man);
            WorldTestAccess::setBearing(w, d, man, CarryPhase::Lifting, w.tick() + 1);
        }));
        CHECK(refused([](World& w, std::uint32_t man, std::uint32_t) {
            const std::uint32_t d = w.soldierCarriedBy(man);
            WorldTestAccess::setBearing(w, d, man, CarryPhase::Fetching, 1);
        }));
        // To a man who is not wounded, of another squad, aboard; from a dead man or a dragger; twice.
        CHECK(refused([](World& w, std::uint32_t man, std::uint32_t) {
            const std::uint32_t d = w.soldierCarriedBy(man);
            WorldTestAccess::setBearing(w, d, w.squads()[0].members[0], CarryPhase::Fetching, 0);
        }));
        CHECK(refused([](World& w, std::uint32_t man, std::uint32_t) {
            const std::uint32_t d = w.soldierCarriedBy(man);
            WorldTestAccess::setBearing(w, d, woundedOf(w, 1)[0], CarryPhase::Fetching, 0);
        }));
        CHECK(refused([](World& w, std::uint32_t man, std::uint32_t) {
            WorldTestAccess::setAboard(w, man, 2); // squad 2, the carrier: allowed for a wounded man alone
        }));
        CHECK_FALSE(refused([](World& w, std::uint32_t man, std::uint32_t) {
            const std::uint32_t d = w.soldierCarriedBy(man);
            WorldTestAccess::setBearing(w, d, kNoSoldier, CarryPhase::None, 0);
            WorldTestAccess::setAboard(w, man, 2);
        }));
        CHECK(refused([](World& w, std::uint32_t man, std::uint32_t) {
            WorldTestAccess::setHp(w, w.soldierCarriedBy(man), 0);
        }));
        CHECK(refused([](World& w, std::uint32_t man, std::uint32_t) {
            const std::uint32_t d = w.soldierCarriedBy(man);
            WorldTestAccess::setDragging(w, d, woundedOf(w, 0)[1]);
            WorldTestAccess::setBearing(w, w.soldierCarriedBy(woundedOf(w, 0)[1]), kNoSoldier,
                                        CarryPhase::None, 0);
        }));
        CHECK(refused([](World& w, std::uint32_t man, std::uint32_t free) {
            WorldTestAccess::setBearing(w, free, man, CarryPhase::Fetching, 0);
        }));
        // A link to a soldier that does not exist.
        CHECK(refused([](World& w, std::uint32_t man, std::uint32_t) {
            WorldTestAccess::setBearing(w, w.soldierCarriedBy(man), w.soldierCount(), CarryPhase::Fetching,
                                        0);
        }));
        // A man carried and dragged at once (the leader drags him); the same drag of a man not carried loads.
        CHECK(refused([](World& w, std::uint32_t man, std::uint32_t free) {
            WorldTestAccess::setDragging(w, free, man);
        }));
        CHECK_FALSE(refused([](World& w, std::uint32_t man, std::uint32_t free) {
            WorldTestAccess::setBearing(w, w.soldierCarriedBy(man), kNoSoldier, CarryPhase::None, 0);
            WorldTestAccess::setDragging(w, free, man);
        }));
        // A link in a world with no casevac block.
        DataTables none = tables();
        none.combat->casevac = {};
        CHECK(refused(
            [](World& w, std::uint32_t man, std::uint32_t free) {
                WorldTestAccess::setBearing(w, free, man, CarryPhase::Fetching, 0);
            },
            none));
    }
}
