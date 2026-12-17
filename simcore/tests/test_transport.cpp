// Infantry transport (#400; docs/design/transport.md 4-11, tests 15): Mount, Dismount, the ramp step,
// passengers out of the fight, the carrier killed with men aboard, broken squads, garrisons, state. T-TRN-1
// .. 13 are the design's acceptance tests; the rest pin the order table (4.3) and edges this lane had to
// choose.
//
// Open plain, no grid, unless stated. "Carrier" is `test_carrier`: the shipped adc_apc (wheeled, apc class)
// with hp 1,000,000 and no weapon, given 9 seats in the test tables' transport.seats; placed exactly at
// (100, 100) facing (0, 1), so R = (100, 96). Riders are the shipped units (adc_rifle_squad is 9 men).

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <limits>
#include <map>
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

// Outcome rows of every facing set to 100 on one outcome (vehicles.md 8.9 "one outcome at 100").
void allOutcomes(DataTables& d, VehicleOutcome o) {
    for (auto& row : d.combat->vehicleDamage.outcomes) {
        row.fill(0);
        row[static_cast<std::size_t>(o)] = 100;
    }
}

// The shipped data plus the test units below. Outcomes off (no_effect 100) so carriers survive hits unless a
// test asks otherwise (variant()).
DataTables baseTables() {
    DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    DataTables d = r.tables;
    UnitDef c = d.units[*d.unitIndex("adc_apc")];
    c.hp = 1000000;
    c.weapons = {};
    for (const char* id : {"test_carrier", "test_carrier8", "test_carrier_noseats", "test_carrier_b"}) {
        c.id = id;
        d.units.push_back(c);
    }
    d.combat->transport.seats.emplace_back("test_carrier", 9);
    d.combat->transport.seats.emplace_back("test_carrier8", 8);
    d.combat->transport.seats.emplace_back("test_carrier_b", 9);
    // A rocket that always hits and fires every tick (accuracy 1, rof 1200): T-TRN-7's "at_rocket shooter at
    // its side" without waiting for the hit roll; its penetration (he 18 against the side's 4) always passes.
    WeaponDef rocket = d.weapons[*d.weaponIndex("at_rocket")];
    rocket.id = "test_rocket";
    rocket.roundsPerMinute = 1200;
    rocket.accuracyShort = rocket.accuracyLong = 1;
    d.weapons.push_back(rocket);
    UnitDef shooter = d.units[*d.unitIndex("adc_rifle_squad")];
    shooter.id = "test_rocketeer";
    shooter.size = 1;
    shooter.hp = 1000000;
    shooter.weapons = {static_cast<std::uint32_t>(d.weapons.size() - 1)};
    d.units.push_back(shooter);
    allOutcomes(d, VehicleOutcome::NoEffect);
    return d;
}

const DataTables& tables() {
    static const DataTables t = baseTables();
    return t;
}

// A copy of the tables with every outcome on `o` and the two bail_survive chances.
std::unique_ptr<DataTables> variant(VehicleOutcome o, Scalar knockedOut, Scalar brewedUp) {
    auto d = std::make_unique<DataTables>(tables());
    allOutcomes(*d, o);
    d->combat->vehicleDamage.bailSurviveKnockedOut = knockedOut;
    d->combat->vehicleDamage.bailSurviveBrewedUp = brewedUp;
    return d;
}

std::uint32_t unit(const DataTables& d, const char* id) {
    const auto u = d.unitIndex(id);
    REQUIRE(u);
    return *u;
}

// Spawns one squad of `id` for `p` at `at` now (one step), and returns its squad index.
std::uint32_t spawn(World& w, PlayerId p, const char* id, Vec2 at, Vec2 heading = {0, 1}) {
    Command c{.tick = w.tick(),
              .player = p,
              .type = CommandType::SpawnSquad,
              .target = at,
              .unitType = unit(*w.data(), id),
              .heading = heading};
    w.submit(c);
    w.step();
    return static_cast<std::uint32_t>(w.squads().size() - 1);
}

// The carrier squad's one soldier.
std::uint32_t hull(const World& w, std::uint32_t carrier) {
    return w.squads()[carrier].members[0];
}

void order(World& w, CommandType type, std::uint32_t squad, PlayerId p = 0, Vec2 at = {},
           std::uint32_t targetSquad = kNoSquad, MovePace pace = MovePace::Normal) {
    w.submit({.tick = w.tick(),
              .player = p,
              .type = type,
              .squad = squad,
              .target = at,
              .pace = pace,
              .targetSquad = targetSquad});
}

void mount(World& w, std::uint32_t squad, std::uint32_t carrier, MovePace pace = MovePace::Normal) {
    order(w, CommandType::Mount, squad, w.squads()[squad].owner, {}, carrier, pace);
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

std::uint32_t aboardCount(const World& w, std::uint32_t squad) {
    std::uint32_t n = 0;
    for (const auto m : w.squads()[squad].members)
        n += w.soldierAboard(m).has_value();
    return n;
}

// Steps until `type` for squad s (at most `limit` ticks); returns the tick it came on.
Tick runUntil(World& w, CombatEventType type, std::uint32_t s, std::uint32_t limit = 2000) {
    for (std::uint32_t k = 0; k < limit; ++k) {
        w.step();
        if (hadEvent(w, type, s)) return w.tick() - 1;
    }
    FAIL("event never came");
    return kNeverTick;
}

// The usual rig: carrier exactly at (100, 100) facing north, and a squad of `rider` placed with every man
// exactly at R = (100, 96) (so the ramp interval alone sets the boarding ticks), unless `walk`: then the
// squad stands at (100, 60).
struct Rig {
    std::unique_ptr<World> w;
    std::uint32_t carrier = 0, squad = 0;
};
Rig rig(const DataTables& d, const char* rider = "adc_rifle_squad", bool walk = false, std::uint64_t seed = 3,
        const char* carrierId = "test_carrier") {
    Rig r;
    r.w = std::make_unique<World>(WorldConfig{.seed = seed, .data = &d});
    World& w = *r.w;
    r.carrier = spawn(w, 0, carrierId, {100, 100});
    WorldTestAccess::place(w, hull(w, r.carrier), {100, 100});
    r.squad = spawn(w, 0, rider, walk ? Vec2{100, 60} : Vec2{100, 96});
    if (!walk)
        for (const auto m : w.squads()[r.squad].members)
            WorldTestAccess::place(w, m, {100, 96});
    return r;
}

// Mounts r.squad into r.carrier and runs to Mounted; returns the Mounted tick.
Tick mountAll(Rig& r) {
    mount(*r.w, r.squad, r.carrier);
    return runUntil(*r.w, CombatEventType::Mounted, r.squad);
}

// Board (or exit) ticks per member: the tick after whose step soldierAboard() changed.
struct RampLog {
    std::vector<Tick> board, exit;
};
void logRamp(const World& w, std::uint32_t squad, std::vector<bool>& was, RampLog& log) {
    const auto& ms = w.squads()[squad].members;
    for (std::size_t k = 0; k < ms.size(); ++k) {
        const bool now = w.soldierAboard(ms[k]).has_value();
        if (now && !was[k]) log.board.push_back(w.tick() - 1);
        if (!now && was[k]) log.exit.push_back(w.tick() - 1);
        was[k] = now;
    }
}

} // namespace

TEST_CASE("transport: combat_rules.json transport and bail_survive load and join the content hash") {
    DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    const TransportRules& t = r.tables.combat->transport;
    CHECK(t.seats.size() == 12);
    CHECK(t.seats.front() == std::pair<std::string, std::int32_t>{"adc_apc", 9});
    CHECK(t.rampOffsetM == doctest::Approx(4.0));
    CHECK(t.boardRadiusM == doctest::Approx(3.0));
    CHECK(t.rampMaxSpeedMps == doctest::Approx(0.5));
    CHECK(t.rampS == doctest::Approx(1.0));
    CHECK(t.intervalS == doctest::Approx(0.5));
    CHECK(r.tables.combat->vehicleDamage.bailSurviveKnockedOut == doctest::Approx(0.75));
    CHECK(r.tables.combat->vehicleDamage.bailSurviveBrewedUp == doctest::Approx(0.25));
    const std::uint64_t h = r.tables.contentHash();
    for (int k = 0; k < 4; ++k) {
        DataTables d = r.tables;
        if (k == 0) d.combat->transport.seats[0].second = 8;
        if (k == 1) d.combat->transport.intervalS = 1;
        if (k == 2) d.combat->vehicleDamage.bailSurviveBrewedUp = Scalar(0.5);
        if (k == 3) d.combat->transport.seats.pop_back();
        CAPTURE(k);
        CHECK(d.contentHash() != h);
    }
    World w({.seed = 1, .data = &r.tables});
    const std::uint32_t apc = spawn(w, 0, "adc_apc", {0, 0});
    const std::uint32_t ifv = spawn(w, 0, "dsa_ifv", {50, 0});
    const std::uint32_t mbt = spawn(w, 0, "adc_mbt", {100, 0});
    const std::uint32_t sq = spawn(w, 0, "adc_rifle_squad", {150, 0});
    CHECK(w.carrierSeats(apc) == 9);
    CHECK(w.carrierSeats(ifv) == 7);
    CHECK(w.carrierSeats(mbt) == 0);
    CHECK(w.carrierSeats(sq) == 0);
}

TEST_CASE("transport: a bad transport block is refused at load") {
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
    CHECK(load(good).ok());
    const auto swap = [&](const std::string& from, const std::string& to) {
        std::string s = good;
        const auto at = s.find(from);
        REQUIRE(at != std::string::npos);
        s.replace(at, from.size(), to);
        return s;
    };
    CHECK_FALSE(load(swap("\"interval_s\": 0.5", "\"interval_s\": 0")).ok());
    CHECK_FALSE(load(swap("\"ramp_offset_m\": 4.0", "\"ramp_offset_m\": 11")).ok());
    CHECK_FALSE(load(swap("\"adc_apc\": 9", "\"adc_apc\": 13")).ok());
    CHECK_FALSE(load(swap("\"board_radius_m\": 3.0,", "")).ok());
    CHECK_FALSE(
        load(swap("\"bail_survive\": {\"knocked_out\": 0.75", "\"bail_survive\": {\"knocked_out\": 1.5"))
            .ok());
}

TEST_CASE("T-TRN-1: boarding, one man per ramp interval, Mounted on the ninth, riding at the carrier") {
    SUBCASE("walking from 40 m (14.1)") {
        Rig r = rig(tables(), "adc_rifle_squad", true);
        World& w = *r.w;
        mount(w, r.squad, r.carrier);
        const Tick ordered = w.tick();
        w.step();
        CHECK(w.squadMount(r.squad).state == MountState::Approaching);
        CHECK(w.squadMount(r.squad).carrier == r.carrier);
        std::vector<bool> was(9, false);
        RampLog log;
        Tick mounted = kNeverTick;
        for (int k = 0; k < 1500 && mounted == kNeverTick; ++k) {
            w.step();
            logRamp(w, r.squad, was, log);
            if (hadEvent(w, CombatEventType::Mounted, r.squad)) mounted = w.tick() - 1;
        }
        REQUIRE(log.board.size() == 9);
        for (std::size_t k = 1; k < 9; ++k)
            CHECK(log.board[k] - log.board[k - 1] >= 10);
        CHECK(mounted == log.board.back());
        CHECK(mounted < log.board.front() + 600);
        // About 33 m at 2.2 m/s from the order (14.1): ~300 ticks.
        CHECK(log.board.front() > ordered + 220);
        CHECK(log.board.front() < ordered + 400);
        CHECK(w.squadMount(r.squad).state == MountState::Aboard);
        CHECK(w.carrierPassengers(r.carrier) == 9);
        const auto mounted_ = std::find_if(w.events().begin(), w.events().end(), [&](const CombatEvent& e) {
            return e.type == CombatEventType::Mounted;
        });
        REQUIRE(mounted_ != w.events().end());
        CHECK(mounted_->carrier == r.carrier);
        // Riding: every passenger stands where the carrier is, every later tick, while it drives.
        order(w, CommandType::Move, r.carrier, 0, {100, 300});
        for (int k = 0; k < 300; ++k) {
            w.step();
            for (const auto m : w.squads()[r.squad].members) {
                CHECK(w.soldierPosition(m).x == w.soldierPosition(hull(w, r.carrier)).x);
                CHECK(w.soldierPosition(m).y == w.soldierPosition(hull(w, r.carrier)).y);
            }
        }
        CHECK(w.soldierPosition(hull(w, r.carrier)).y > 150);
    }
    SUBCASE("men placed at R: boardings at t1, t1 + 10 ... t1 + 80") {
        Rig r = rig(tables());
        World& w = *r.w;
        mount(w, r.squad, r.carrier);
        const Tick t1 = w.tick();
        std::vector<bool> was(9, false);
        RampLog log;
        for (int k = 0; k < 100; ++k) {
            w.step();
            logRamp(w, r.squad, was, log);
        }
        REQUIRE(log.board.size() == 9);
        for (std::size_t k = 0; k < 9; ++k)
            CHECK(log.board[k] == t1 + 10 * k);
    }
}

TEST_CASE("T-TRN-2: seats (14.2)") {
    SUBCASE("a 9-man squad fills the Bulwark: 9/9") {
        Rig r = rig(tables());
        mountAll(r);
        CHECK(r.w->carrierPassengers(r.carrier) == 9);
        CHECK(r.w->carrierSeats(r.carrier) == 9);
    }
    SUBCASE("an MG team to a full carrier: accepted at the command, refused at the ramp") {
        Rig r = rig(tables());
        World& w = *r.w;
        mountAll(r);
        const std::uint32_t mg = spawn(w, 0, "adc_mg_team", {100, 96});
        for (const auto m : w.squads()[mg].members)
            WorldTestAccess::place(w, m, {100, 96});
        mount(w, mg, r.carrier);
        w.step(); // the command step: accepted (3 <= 9)
        CHECK_FALSE(dropped(w, mg, CommandType::Mount));
        bool refused = dropped(w, mg, CommandType::Mount);
        for (int k = 0; k < 40 && !refused; ++k) {
            w.step();
            refused = dropped(w, mg, CommandType::Mount);
        }
        CHECK(refused);
        CHECK(w.squadMount(mg).state == MountState::None);
        CHECK_FALSE(w.squads()[mg].moving);
        CHECK(aboardCount(w, mg) == 0);
    }
    SUBCASE("an MG team and an AT team share an empty carrier: 6/9, both Aboard, no refusal") {
        Rig r = rig(tables(), "adc_mg_team");
        World& w = *r.w;
        const std::uint32_t at = spawn(w, 0, "adc_at_team", {100, 96});
        for (const auto m : w.squads()[at].members)
            WorldTestAccess::place(w, m, {100, 96});
        mount(w, r.squad, r.carrier);
        mount(w, at, r.carrier);
        bool refused = false;
        for (int k = 0; k < 200; ++k) {
            w.step();
            refused =
                refused || dropped(w, r.squad, CommandType::Mount) || dropped(w, at, CommandType::Mount);
        }
        CHECK_FALSE(refused);
        CHECK(w.squadMount(r.squad).state == MountState::Aboard);
        CHECK(w.squadMount(at).state == MountState::Aboard);
        CHECK(w.carrierPassengers(r.carrier) == 6);
    }
    SUBCASE("a 9-man squad to an 8-seat carrier: refused at the command step") {
        Rig r = rig(tables(), "adc_rifle_squad", false, 3, "test_carrier8");
        World& w = *r.w;
        CHECK(w.carrierSeats(r.carrier) == 8);
        mount(w, r.squad, r.carrier);
        w.step();
        CHECK(dropped(w, r.squad, CommandType::Mount));
        CHECK(w.squadMount(r.squad).state == MountState::None);
    }
}

TEST_CASE("T-TRN-3: a moving carrier: no boarding above 0.5 m/s, walkers follow R, re-walk once") {
    SUBCASE("the carrier drives off on the third boarding") {
        Rig r = rig(tables());
        World& w = *r.w;
        mount(w, r.squad, r.carrier);
        std::vector<bool> was(9, false);
        RampLog log;
        bool moved = false;
        Tick mounted = kNeverTick;
        for (int k = 0; k < 3000 && mounted == kNeverTick; ++k) {
            w.step();
            const std::size_t before = log.board.size();
            logRamp(w, r.squad, was, log);
            // Every boarding this tick happened with the carrier stopped (its speed after this tick's
            // movement, which the ramp step reads).
            if (log.board.size() > before) CHECK(w.soldierSpeed(hull(w, r.carrier)) <= Scalar(0.5));
            if (!moved && log.board.size() == 3) {
                order(w, CommandType::Move, r.carrier, 0, {100, 300});
                moved = true;
            }
            if (hadEvent(w, CombatEventType::Mounted, r.squad)) mounted = w.tick() - 1;
        }
        REQUIRE(mounted != kNeverTick);
        CHECK(log.board.size() == 9);
        // The carrier drove off (no fourth boarding until it stopped) and the walkers followed its ramp.
        CHECK(w.soldierPosition(hull(w, r.carrier)).y > 290);
        CHECK(log.board[3] - log.board[2] > 100);
        // Boarding resumed on the tick the carrier stopped (with the interval long passed): the first tick
        // with speed <= 0.5 after the drive and a man within 3 m of R.
        CHECK(w.carrierPassengers(r.carrier) == 9);
    }
    SUBCASE("an Approaching squad whose carrier drove 100 m re-walks once and boards") {
        Rig r = rig(tables(), "adc_rifle_squad", true);
        World& w = *r.w;
        mount(w, r.squad, r.carrier);
        w.step();
        order(w, CommandType::Move, r.carrier, 0, {100, 200});
        const Tick mounted = runUntil(w, CombatEventType::Mounted, r.squad, 4000);
        CHECK(mounted != kNeverTick);
        CHECK(w.carrierPassengers(r.carrier) == 9);
        CHECK(w.soldierPosition(hull(w, r.carrier)).y > 190);
    }
}

TEST_CASE("T-TRN-4: aboard is out of the fight: never spotted, shot, hit, suppressed or counted") {
    // A victory point whose circle covers the path; an enemy MG team 100 m off the path, fire at will; ten
    // HE rounds on the carrier as it drives; enemies spawn after the squad is aboard.
    VictoryConfig v;
    v.points.push_back({.id = "p", .name = "p", .centre = {100, 130}, .radius = 40});
    const auto run = [&](bool ride) {
        auto w = std::make_unique<World>(WorldConfig{.seed = 5, .data = &tables(), .victory = &v});
        // Side B alive from the carrier's spawn tick (a side alone at a step end wins by annihilation).
        w->submit({.tick = 0,
                   .player = 1,
                   .type = CommandType::SpawnSquad,
                   .target = {1000, 1000},
                   .unitType = unit(tables(), "edp_mg_team"),
                   .heading = {0, 1}});
        const std::uint32_t carrier = spawn(*w, 0, "test_carrier", {100, 100});
        WorldTestAccess::place(*w, hull(*w, carrier), {100, 100});
        const std::uint32_t squad = spawn(*w, 0, "adc_rifle_squad", {100, 96});
        for (const auto m : w->squads()[squad].members)
            WorldTestAccess::place(*w, m, {100, 96});
        order(*w, CommandType::SetFireMode, squad); // FireAtWill: they could shoot if they were out
        if (ride) {
            mount(*w, squad, carrier);
            REQUIRE(runUntil(*w, CombatEventType::Mounted, squad) != kNeverTick);
            order(*w, CommandType::Move, carrier, 0, {100, 300});
        } else {
            WorldTestAccess::kill(*w, hull(*w, carrier)); // nothing else for the MG to shoot at
            order(*w, CommandType::Move, squad, 0, {100, 300});
        }
        // The MG team faces the squad's start (south-west): it fires only inside its 90-degree arc and once
        // set up (3 s, tick 62), and the squad is in sight only for the first seconds (arcs.md 5, #929).
        const std::uint32_t mg = spawn(*w, 1, "edp_mg_team", {200, 200}, {-0.70710678f, -0.70710678f});
        for (const auto m :
             w->squads()[mg].members) // the squad's rifles would kill the team in its 3 s of set-up
            WorldTestAccess::setHp(*w, m, Scalar(1e6));
        w->submit({.tick = w->tick(), .player = 1, .type = CommandType::SetFireMode, .squad = mg});
        const std::uint32_t tube = spawn(*w, 1, "edp_mortar_team", {700, 700});
        order(*w, CommandType::SetFireMode, tube, 1);
        struct Out {
            std::uint32_t shotsAt = 0, shotsBy = 0, spotted = 0, hits = 0, present = 0;
            Scalar maxSupp = 0;
        } o;
        const std::uint32_t mortar = *w->data()->weaponIndex("mortar_120");
        for (int k = 0; k < 900; ++k) {
            if (ride && k % 20 == 0 && k < 200)
                WorldTestAccess::queueRound(*w, w->squads()[tube].members[0], mortar,
                                            w->soldierPosition(hull(*w, carrier)));
            w->step();
            for (const CombatEvent& e : w->events()) {
                if (e.type == CombatEventType::Shot && e.target != kNoSoldier &&
                    w->soldierSquad(e.target) == squad)
                    ++o.shotsAt;
                if (e.type == CombatEventType::Shot && w->soldierSquad(e.shooter) == squad) ++o.shotsBy;
                if (e.type == CombatEventType::Hit && w->soldierSquad(e.target) == squad) ++o.hits;
            }
            for (const auto m : w->squads()[squad].members) {
                o.spotted += w->spottedBy(1, m);
                o.maxSupp = std::max(o.maxSupp, w->soldierSuppression(m));
            }
            o.present += w->pointStatus()[0].presentA;
        }
        (void)mg;
        return o;
    };
    const auto rode = run(true);
    CHECK(rode.shotsAt == 0);
    CHECK(rode.shotsBy == 0);
    CHECK(rode.spotted == 0);
    CHECK(rode.hits == 0);
    CHECK(rode.maxSupp == 0);
    CHECK(rode.present == 0);
    // Isolation: the same squad walking the same path is spotted, shot at and counted on the point.
    const auto walked = run(false);
    CHECK(walked.shotsAt > 0);
    CHECK(walked.spotted > 0);
    CHECK(walked.present > 0);
}

TEST_CASE("T-TRN-5: dismount timing (14.4)") {
    SUBCASE("stopped: first man out at t + 20 at R, then every 10 ticks, Dismounted at t + 100, halted") {
        Rig r = rig(tables());
        World& w = *r.w;
        mountAll(r);
        w.stepN(50);
        order(w, CommandType::Dismount, r.squad);
        const Tick t = w.tick();
        std::vector<bool> was(9, true);
        RampLog log;
        Tick done = kNeverTick;
        const std::uint32_t leader = w.squads()[r.squad].members[0];
        for (int k = 0; k < 150; ++k) {
            w.step();
            logRamp(w, r.squad, was, log);
            if (log.exit.size() == 1 && w.tick() - 1 == log.exit[0]) {
                CHECK(w.soldierPosition(leader).x == doctest::Approx(100));
                CHECK(w.soldierPosition(leader).y == doctest::Approx(96));
            }
            if (hadEvent(w, CombatEventType::Dismounted, r.squad)) done = w.tick() - 1;
        }
        REQUIRE(log.exit.size() == 9);
        for (std::size_t k = 0; k < 9; ++k)
            CHECK(log.exit[k] == t + 20 + 10 * k);
        CHECK(done == t + 100);
        CHECK(w.squadMount(r.squad).state == MountState::None);
        CHECK_FALSE(w.squads()[r.squad].moving);
    }
    SUBCASE("driving at full speed: the carrier brakes from t, the first man is out once it is stopped") {
        Rig r = rig(tables());
        World& w = *r.w;
        mountAll(r);
        order(w, CommandType::Move, r.carrier, 0, {100, 2000});
        w.stepN(300);
        const std::uint32_t k0 = hull(w, r.carrier);
        const Scalar top = w.soldierSpeed(k0);
        REQUIRE(top > 15);
        order(w, CommandType::Dismount, r.squad);
        const Tick t = w.tick();
        std::vector<bool> was(9, true);
        RampLog log;
        std::map<Tick, Scalar> speed;
        for (int k = 0; k < 200; ++k) {
            w.step();
            speed[w.tick() - 1] = w.soldierSpeed(k0);
            logRamp(w, r.squad, was, log);
        }
        // Braking from tick t (the Stop rest point): the speed falls every tick after it.
        CHECK(speed[t + 1] < speed[t]);
        CHECK(speed[t + 10] < speed[t + 1]);
        CHECK_FALSE(w.squads()[r.carrier].moving); // the dismount halted the driver
        REQUIRE(!log.exit.empty());
        Tick first = t + 20;
        while (speed[first] > Scalar(0.5))
            ++first;
        CHECK(log.exit[0] == first);
        CHECK(first > t + 20); // ~65 ticks of braking (14.4)
    }
}

TEST_CASE(
    "T-TRN-6: stored orders run when the leader is out (Move) or the last man is out (Garrison, Mount)") {
    SUBCASE("Move to a passenger squad") {
        Rig r = rig(tables());
        World& w = *r.w;
        mountAll(r);
        w.stepN(30);
        order(w, CommandType::Move, r.squad, 0, {160, 96});
        const Tick t = w.tick();
        const std::uint32_t leader = w.squads()[r.squad].members[0];
        w.stepN(21); // ticks t .. t + 20: the leader is out at t + 20, at R
        CHECK_FALSE(w.soldierAboard(leader));
        CHECK(w.soldierPosition(leader).x == doctest::Approx(100));
        CHECK(w.squads()[r.squad].moving);
        CHECK(w.tick() == t + 21);
        w.step(); // t + 21: he walks
        CHECK(w.soldierPosition(leader).x > Scalar(100));
        for (int k = 0; k < 2000 && w.squads()[r.squad].moving; ++k)
            w.step();
        CHECK_FALSE(w.squads()[r.squad].moving);
        CHECK(length(w.soldierPosition(leader) - Vec2{160, 96}) < Scalar(0.5));
        CHECK(w.squadMount(r.squad).state == MountState::None);
    }
    SUBCASE("Mount on another carrier: dismount, approach after Dismounted, Mounted there") {
        Rig r = rig(tables());
        World& w = *r.w;
        mountAll(r);
        const std::uint32_t other = spawn(w, 0, "test_carrier_b", {130, 100});
        mount(w, r.squad, other);
        const Tick out = runUntil(w, CombatEventType::Dismounted, r.squad);
        CHECK(w.squadMount(r.squad).state == MountState::Approaching);
        CHECK(w.squadMount(r.squad).carrier == other);
        CHECK(out != kNeverTick);
        runUntil(w, CombatEventType::Mounted, r.squad);
        CHECK(w.carrierPassengers(other) == 9);
        CHECK(w.carrierPassengers(r.carrier) == 0);
    }
}

TEST_CASE("T-TRN-6: a stored Garrison waits for Dismounted, then approaches and enters") {
    // A 128 x 128 grid with the garrison tests' building B0; the carrier south of it, facing north.
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    std::vector<MapBuilding> blds{{.id = "b",
                                   .kind = "house",
                                   .heightM = 7,
                                   .polygon = {{100, 100}, {120, 100}, {120, 112}, {100, 112}}}};
    for (const CellXY c : polygonCells(blds[0].polygon, 128))
        g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    g->rebuildCosts(openRules());
    World w({.seed = 3, .data = &tables(), .grid = &*g, .buildings = &blds});
    const std::uint32_t carrier = spawn(w, 0, "test_carrier", {111, 81});
    WorldTestAccess::place(w, hull(w, carrier), {111, 81});
    const std::uint32_t squad = spawn(w, 0, "adc_mg_team", {111, 77});
    for (const auto m : w.squads()[squad].members)
        WorldTestAccess::place(w, m, {111, 77});
    mount(w, squad, carrier);
    REQUIRE(runUntil(w, CombatEventType::Mounted, squad) != kNeverTick);
    order(w, CommandType::Garrison, squad, 0, {110, 106});
    bool approachedEarly = false;
    Tick out = kNeverTick;
    for (int k = 0; k < 200 && out == kNeverTick; ++k) {
        w.step();
        if (hadEvent(w, CombatEventType::Dismounted, squad))
            out = w.tick() - 1;
        else
            approachedEarly = approachedEarly || w.squadGarrison(squad).state != GarrisonState::None;
    }
    REQUIRE(out != kNeverTick);
    CHECK_FALSE(approachedEarly);
    CHECK(w.squadGarrison(squad).state == GarrisonState::Approaching);
    runUntil(w, CombatEventType::GarrisonEntered, squad);
    CHECK(w.squadGarrison(squad).state == GarrisonState::Garrisoned);
}

TEST_CASE("T-TRN-7: a carrier killed with men aboard") {
    // The carrier, its 9 passengers, and a rocketeer (player 1) 30 m east, spawned once they are aboard, told
    // to engage the carrier.
    struct Kill {
        std::unique_ptr<DataTables> d;
        Rig r;
        std::uint32_t shooter = 0;
        Tick tick = kNeverTick;
        std::vector<CombatEvent> events;
    };
    const auto run = [&](VehicleOutcome o, Scalar ko, Scalar bu, std::uint64_t seed, bool ride,
                         const char* carrierId = "test_carrier") {
        Kill k;
        k.d = variant(o, ko, bu);
        k.r = rig(*k.d, "adc_rifle_squad", false, seed, carrierId);
        World& w = *k.r.w;
        w.submit({.tick = w.tick(),
                  .player = 0,
                  .type = CommandType::SetFireMode,
                  .squad = k.r.squad,
                  .fireMode = FireMode::HoldFire});
        if (ride) mount(w, k.r.squad, k.r.carrier);
        w.stepN(100); // ride: Mounted at the 81st tick; otherwise the same ticks pass
        k.shooter = spawn(w, 1, "test_rocketeer", {130, 100});
        order(w, CommandType::Engage, k.shooter, 1, {}, k.r.carrier);
        for (int t = 0; t < 50 && k.tick == kNeverTick; ++t) {
            w.step();
            for (const CombatEvent& e : w.events())
                if (e.type == CombatEventType::Kill && e.target == hull(w, k.r.carrier)) {
                    k.tick = w.tick() - 1;
                    k.events = w.events();
                }
        }
        REQUIRE(k.tick != kNeverTick);
        return k;
    };
    const auto count = [](const std::vector<CombatEvent>& es, CombatEventType t) {
        return std::count_if(es.begin(), es.end(), [&](const CombatEvent& e) { return e.type == t; });
    };
    SUBCASE("knocked out, bail_survive 1.0: all nine out at R, falling back 50 m from the shooter") {
        Kill k = run(VehicleOutcome::KnockedOut, 1, 1, 3, true);
        World& w = *k.r.w;
        CHECK(count(k.events, CombatEventType::Kill) == 1);
        const auto ph = std::find_if(k.events.begin(), k.events.end(), [](const CombatEvent& e) {
            return e.type == CombatEventType::PassengersHit;
        });
        REQUIRE(ph != k.events.end());
        CHECK(ph->squad == k.r.squad);
        CHECK(ph->carrier == k.r.carrier);
        CHECK(ph->killed == 0);
        CHECK(ph->survived == 9);
        CHECK(w.squadMount(k.r.squad).state == MountState::None);
        const Squad& s = w.squads()[k.r.squad];
        CHECK(s.fallingBack);
        CHECK(s.moving);
        // 50 m (fallback_m) from the centroid R = (100, 96), directly away from the shooter at (130, 100).
        const Vec2 away = Vec2{100, 96} - w.soldierPosition(hull(w, k.shooter));
        const Vec2 expect = Vec2{100, 96} + away * (Scalar(50) / length(away));
        CHECK(length(s.destination - expect) < Scalar(0.01));
        for (const auto m : s.members) {
            CHECK_FALSE(w.soldierAboard(m));
            CHECK(w.soldierAlive(m));
        }
    }
    SUBCASE("knocked out, bail_survive 0.0: nine passenger Kills by the shooter, the squad is dead") {
        Kill k = run(VehicleOutcome::KnockedOut, 0, 0, 3, true);
        World& w = *k.r.w;
        std::uint32_t passengerKills = 0;
        for (const CombatEvent& e : k.events)
            if (e.type == CombatEventType::Kill && w.soldierSquad(e.target) == k.r.squad) {
                ++passengerKills;
                CHECK(e.shooter == hull(w, k.shooter));
            }
        CHECK(passengerKills == 9);
        for (const auto m : w.squads()[k.r.squad].members)
            CHECK_FALSE(w.soldierAlive(m));
    }
    SUBCASE("brewed up, 0.25: survival share over 4,000+ passenger draws") {
        std::uint32_t lived = 0, draws = 0;
        for (std::uint64_t seed = 1; draws < 4000; ++seed) {
            Kill k = run(VehicleOutcome::BrewedUp, 1, Scalar(0.25), seed, true);
            for (const CombatEvent& e : k.events)
                if (e.type == CombatEventType::PassengersHit) {
                    lived += e.survived;
                    draws += e.killed + e.survived;
                }
        }
        const double share = double(lived) / double(draws);
        CAPTURE(share);
        CHECK(std::abs(share - 0.25) <= 0.02);
    }
    SUBCASE("RNG: nine chance draws with men aboard; none with nobody aboard") {
        Kill full = run(VehicleOutcome::KnockedOut, Scalar(0.75), 0, 3, true);
        Kill empty = run(VehicleOutcome::KnockedOut, Scalar(0.75), 0, 3, false);
        Kill none = run(VehicleOutcome::KnockedOut, Scalar(0.75), 0, 3, false, "test_carrier_noseats");
        REQUIRE(full.tick == empty.tick);
        REQUIRE(none.tick == empty.tick);
        Rng advanced = WorldTestAccess::rng(*empty.r.w);
        for (int k = 0; k < 9; ++k)
            advanced.chance(Scalar(0.75));
        const Rng a = WorldTestAccess::rng(*full.r.w);
        CHECK(std::equal(a.state(), a.state() + 4, advanced.state()));
        // Nobody aboard: the same stream as a carrier type that has no seats at all (no transport rule runs).
        const Rng e = WorldTestAccess::rng(*empty.r.w), n = WorldTestAccess::rng(*none.r.w);
        CHECK(std::equal(e.state(), e.state() + 4, n.state()));
    }
}

TEST_CASE("T-TRN-8: the carrier dies as men board") {
    auto d = variant(VehicleOutcome::NoEffect, 0, 0);
    SUBCASE("killed on the tick the fourth man would board: three die, the fourth stays out") {
        Rig r = rig(*d);
        World& w = *r.w;
        const std::uint32_t enemy = spawn(w, 1, "test_rocketeer", {600, 600});
        w.submit({.tick = w.tick(),
                  .player = 1,
                  .type = CommandType::SetFireMode,
                  .squad = enemy,
                  .fireMode = FireMode::HoldFire});
        mount(w, r.squad, r.carrier);
        const Tick t1 = w.tick();
        while (w.tick() < t1 + 30)
            w.step();
        CHECK(aboardCount(w, r.squad) == 3);
        WorldTestAccess::queueDamage(w, hull(w, r.carrier), Scalar(2000000), hull(w, enemy));
        w.step(); // tick t1 + 30: the apply step kills the carrier before the ramp step
        CHECK_FALSE(w.soldierAlive(hull(w, r.carrier)));
        const auto ph = std::find_if(w.events().begin(), w.events().end(), [](const CombatEvent& e) {
            return e.type == CombatEventType::PassengersHit;
        });
        REQUIRE(ph != w.events().end());
        CHECK(ph->killed == 3);
        CHECK(ph->survived == 0);
        CHECK(aboardCount(w, r.squad) == 0);
        std::uint32_t living = 0;
        for (const auto m : w.squads()[r.squad].members)
            living += w.soldierAlive(m);
        CHECK(living == 6);
        CHECK(w.squads()[r.squad].fallingBack);
        CHECK(w.squadMount(r.squad).state == MountState::None);
    }
    SUBCASE("killed while the squad only approaches: OrderDropped (Mount), it halts") {
        Rig r = rig(*d, "adc_rifle_squad", true);
        World& w = *r.w;
        mount(w, r.squad, r.carrier);
        w.stepN(5);
        CHECK(w.squadMount(r.squad).state == MountState::Approaching);
        const std::uint32_t enemy = spawn(w, 1, "test_rocketeer", {600, 600});
        w.submit({.tick = w.tick(),
                  .player = 1,
                  .type = CommandType::SetFireMode,
                  .squad = enemy,
                  .fireMode = FireMode::HoldFire});
        WorldTestAccess::queueDamage(w, hull(w, r.carrier), Scalar(2000000), hull(w, enemy));
        w.step();
        CHECK(dropped(w, r.squad, CommandType::Mount));
        CHECK(w.squadMount(r.squad).state == MountState::None);
        CHECK_FALSE(w.squads()[r.squad].moving);
        CHECK_FALSE(hadEvent(w, CombatEventType::PassengersHit, r.squad));
    }
}

TEST_CASE("T-TRN-9: broken squads") {
    SUBCASE("Mount to a broken squad: OrderDropped") {
        Rig r = rig(tables());
        WorldTestAccess::setBroken(*r.w, r.squad, true);
        mount(*r.w, r.squad, r.carrier);
        r.w->step();
        CHECK(dropped(*r.w, r.squad, CommandType::Mount));
    }
    SUBCASE("breaking while Approaching: the mount is cancelled and the squad runs") {
        Rig r = rig(tables(), "adc_rifle_squad", true);
        World& w = *r.w;
        mount(w, r.squad, r.carrier);
        w.step();
        REQUIRE(w.squadMount(r.squad).state == MountState::Approaching);
        for (const auto m : w.squads()[r.squad].members)
            WorldTestAccess::setSuppression(w, m, 90, SuppressionState::Pinned, w.tick(), Vec2{100, 0});
        w.step();
        CHECK(w.squads()[r.squad].broken);
        CHECK(w.squadMount(r.squad).state == MountState::None);
        CHECK(w.squads()[r.squad].moving);
        CHECK(w.squads()[r.squad].destination.y >
              80); // away from the threat at (100, 0): the squad was at y 60
    }
    SUBCASE("breaking while Boarding: it keeps boarding and ends Aboard") {
        Rig r = rig(tables());
        World& w = *r.w;
        mount(w, r.squad, r.carrier);
        w.stepN(2);
        REQUIRE(w.squadMount(r.squad).state == MountState::Boarding);
        for (const auto m : w.squads()[r.squad].members)
            WorldTestAccess::setSuppression(w, m, 90, SuppressionState::Pinned, w.tick(), Vec2{100, 0});
        w.step();
        CHECK(w.squads()[r.squad].broken);
        CHECK_FALSE(w.squads()[r.squad].moving);
        CHECK(w.squadMount(r.squad).state == MountState::Boarding);
        runUntil(w, CombatEventType::Mounted, r.squad);
        CHECK(w.carrierPassengers(r.carrier) == 9);
        // It rallies aboard: no rally halt moves anyone out.
        for (int k = 0; k < 3000 && w.squads()[r.squad].broken; ++k)
            w.step();
        CHECK_FALSE(w.squads()[r.squad].broken);
        CHECK(w.squadMount(r.squad).state == MountState::Aboard);
    }
}

TEST_CASE("T-TRN-10 and T-TRN-13: garrison interplay and the ramp point on map 01") {
    const DataTables& d = tables();
    const std::string dir = std::string(CONTENTION_DATA_DIR) + "/maps/greybox_01/";
    const MapLoadResult map = loadMapFile(dir + "map.json", d.terrain);
    REQUIRE(map.ok());
    const LoadedMap& m = *map.map;
    const WorldConfig cfg{.seed = 4, .data = &d, .grid = &m.grid, .buildings = &m.buildings};
    SUBCASE("T-TRN-10: garrisoned squad -> Mount: exits, approaches, boards; Garrison from aboard: enters") {
        World w(cfg);
        const std::uint32_t carrier = spawn(w, 0, "test_carrier", {487, 400});
        const Vec2 r = w.soldierPosition(hull(w, carrier)) - Vec2{0, 4};
        REQUIRE_FALSE(w.buildingAt(cellOf(r)));
        const std::uint32_t squad = spawn(w, 0, "adc_mg_team", {487, 448});
        order(w, CommandType::Garrison, squad, 0, {487, 466});
        REQUIRE(runUntil(w, CombatEventType::GarrisonEntered, squad, 3000) != kNeverTick);
        mount(w, squad, carrier);
        REQUIRE(runUntil(w, CombatEventType::GarrisonExited, squad, 3000) != kNeverTick);
        CHECK(w.squadMount(squad).state == MountState::Approaching);
        REQUIRE(runUntil(w, CombatEventType::Mounted, squad, 3000) != kNeverTick);
        CHECK(w.carrierPassengers(carrier) == 3);
        order(w, CommandType::Garrison, squad, 0, {487, 466});
        REQUIRE(runUntil(w, CombatEventType::Dismounted, squad, 3000) != kNeverTick);
        REQUIRE(runUntil(w, CombatEventType::GarrisonEntered, squad, 3000) != kNeverTick);
        // A vehicle squad sent Mount: refused (4.1 rule 2).
        const std::uint32_t tank = spawn(w, 0, "adc_mbt", {520, 400});
        mount(w, tank, carrier);
        w.step();
        CHECK(dropped(w, tank, CommandType::Mount));
    }
    SUBCASE("T-TRN-13: a carrier whose rear is against a building: men get in and out at pos(c)") {
        World w(cfg);
        // Facing east just east of village_house_1 (x 476..498): pos - h x 4 = (497, 466) is a building cell.
        const std::uint32_t carrier = spawn(w, 0, "test_carrier", {501, 466}, {1, 0});
        WorldTestAccess::place(w, hull(w, carrier), {501, 466});
        REQUIRE(w.buildingAt(cellOf({497, 466})));
        REQUIRE_FALSE(w.buildingAt(cellOf({501, 466})));
        const std::uint32_t squad = spawn(w, 0, "adc_mg_team", {512, 466});
        mount(w, squad, carrier);
        REQUIRE(runUntil(w, CombatEventType::Mounted, squad, 3000) != kNeverTick);
        order(w, CommandType::Dismount, squad);
        std::vector<bool> was(3, true);
        RampLog log;
        const Vec2 pos = w.soldierPosition(hull(w, carrier));
        const auto& members = w.squads()[squad].members;
        for (int k = 0; k < 60; ++k) {
            w.step();
            // Each man out this tick stands at pos(c) itself (R would be inside the building), off the
            // building.
            for (std::size_t e = 0; e < members.size(); ++e)
                if (was[e] && !w.soldierAboard(members[e])) {
                    CHECK(w.soldierPosition(members[e]).x == pos.x);
                    CHECK(w.soldierPosition(members[e]).y == pos.y);
                    CHECK_FALSE(w.buildingAt(cellOf(w.soldierPosition(members[e]))));
                }
            logRamp(w, squad, was, log);
        }
        REQUIRE(log.exit.size() == 3);
        for (const auto mm : members)
            CHECK_FALSE(w.buildingAt(cellOf(w.soldierPosition(mm))));
    }
}

TEST_CASE("T-TRN-11: an immobilised carrier lets them out at once and drops a Move") {
    Rig r = rig(tables());
    World& w = *r.w;
    mountAll(r);
    WorldTestAccess::setVehicleDamage(w, hull(w, r.carrier), true, false, 0);
    order(w, CommandType::Move, r.carrier, 0, {100, 300});
    w.step();
    CHECK(dropped(w, r.carrier, CommandType::Move));
    w.stepN(30);
    order(w, CommandType::Dismount, r.carrier);
    const Tick t = w.tick();
    std::vector<bool> was(9, true);
    RampLog log;
    for (int k = 0; k < 120; ++k) {
        w.step();
        logRamp(w, r.squad, was, log);
    }
    REQUIRE(log.exit.size() == 9);
    CHECK(log.exit[0] == t + 20);
    CHECK(log.exit[8] == t + 100);
}

TEST_CASE("T-TRN-12: state: hashed, saved, replayed") {
    SUBCASE("aboard hashes differently from standing at the carrier's position") {
        Rig r = rig(tables());
        mountAll(r);
        const auto bytes = r.w->saveSnapshot();
        auto copy = World::loadSnapshot(bytes, WorldConfig{.seed = 3, .data = &tables()});
        REQUIRE(copy);
        CHECK(copy->stateHash() == r.w->stateHash());
        for (const auto m : copy->squads()[r.squad].members)
            WorldTestAccess::unboard(*copy, m);
        CHECK(copy->stateHash() != r.w->stateHash());
    }
    SUBCASE("snapshots mid-boarding, mid-ride and mid-dismount round-trip; ") {
        const auto script = [](World& w, std::uint32_t carrier, std::uint32_t squad) {
            // Mount at once, ride north at tick 120, Dismount at 260, Move at 400, FallBack at 460.
            const Tick at = w.tick();
            w.submit({.tick = at,
                      .player = 0,
                      .type = CommandType::Mount,
                      .squad = squad,
                      .pace = MovePace::Fast,
                      .targetSquad = carrier});
            w.submit({.tick = at + 120,
                      .player = 0,
                      .type = CommandType::Move,
                      .squad = carrier,
                      .target = {100, 260}});
            w.submit({.tick = at + 260, .player = 0, .type = CommandType::Dismount, .squad = squad});
            w.submit({.tick = at + 400,
                      .player = 0,
                      .type = CommandType::Move,
                      .squad = squad,
                      .target = {140, 240}});
            w.submit({.tick = at + 460, .player = 0, .type = CommandType::Stop, .squad = squad});
        };
        const WorldConfig cfg{.seed = 3, .data = &tables()};
        Rig r = rig(tables());
        script(*r.w, r.carrier, r.squad);
        const Tick start = r.w->tick();
        std::map<Tick, std::vector<std::uint8_t>> saves;
        for (const Tick at : {start + 40, start + 200, start + 300})
            saves[at] = {};
        while (r.w->tick() < start + 600) {
            if (saves.count(r.w->tick())) saves[r.w->tick()] = r.w->saveSnapshot();
            const MountState st = r.w->squadMount(r.squad).state;
            if (r.w->tick() == start + 40) CHECK(st == MountState::Boarding);
            if (r.w->tick() == start + 200) CHECK(st == MountState::Aboard);
            if (r.w->tick() == start + 300) CHECK(st == MountState::Dismounting);
            r.w->step();
        }
        const std::uint64_t final = r.w->stateHash();
        for (auto& [at, bytes] : saves) {
            CAPTURE(at);
            auto loaded = World::loadSnapshot(bytes, cfg);
            REQUIRE(loaded);
            while (loaded->tick() < start + 600)
                loaded->step();
            CHECK(loaded->stateHash() == final);
        }
    }
    SUBCASE("fromReplay reproduces a mount, ride and dismount built from commands only") {
        // The rig places men by hand (not a command), so the replay run spawns them where they stand.
        const WorldConfig cfg{.seed = 3, .data = &tables()};
        World w(cfg);
        const std::uint32_t carrier = spawn(w, 0, "test_carrier", {100, 100});
        const std::uint32_t squad = spawn(w, 0, "adc_rifle_squad", {100, 85});
        const Tick at = w.tick();
        w.submit(
            {.tick = at, .player = 0, .type = CommandType::Mount, .squad = squad, .targetSquad = carrier});
        w.submit({.tick = at + 600,
                  .player = 0,
                  .type = CommandType::Move,
                  .squad = carrier,
                  .target = {100, 260}});
        w.submit({.tick = at + 900, .player = 0, .type = CommandType::Dismount, .squad = squad});
        w.submit({.tick = at + 1100,
                  .player = 0,
                  .type = CommandType::Move,
                  .squad = squad,
                  .target = {140, 240}});
        bool mounted = false, dismounted = false;
        while (w.tick() < at + 1300) {
            w.step();
            mounted = mounted || hadEvent(w, CombatEventType::Mounted, squad);
            dismounted = dismounted || hadEvent(w, CombatEventType::Dismounted, squad);
        }
        CHECK(mounted);
        CHECK(dismounted);
        const World replayed = World::fromReplay(w.replay(), w.tick(), cfg);
        CHECK(replayed.stateHash() == w.stateHash());
    }
}

TEST_CASE("transport: the order table of 4.3 and 4.2's refusals") {
    SUBCASE("Dismount to a squad with no mount state, or to a carrier nobody rides: OrderDropped") {
        Rig r = rig(tables());
        World& w = *r.w;
        order(w, CommandType::Dismount, r.squad);
        order(w, CommandType::Dismount, r.carrier);
        w.step();
        CHECK(dropped(w, r.squad, CommandType::Dismount));
        CHECK(dropped(w, r.carrier, CommandType::Dismount));
    }
    SUBCASE(
        "aboard: Stop has no effect; Engage, Face, Smoke and FireMission are dropped; SetFireMode stored") {
        Rig r = rig(tables());
        World& w = *r.w;
        mountAll(r);
        const std::uint32_t enemy = spawn(w, 1, "adc_mg_team", {900, 900});
        order(w, CommandType::Stop, r.squad);
        w.step();
        CHECK(w.events().empty());
        CHECK(w.squadMount(r.squad).state == MountState::Aboard);
        for (const CommandType t :
             {CommandType::Engage, CommandType::Face, CommandType::Smoke, CommandType::FireMission}) {
            order(w, t, r.squad, 0, {100, 200}, enemy);
            w.step();
            CAPTURE(static_cast<int>(t));
            CHECK(dropped(w, r.squad, t));
        }
        w.submit({.tick = w.tick(),
                  .player = 0,
                  .type = CommandType::SetFireMode,
                  .squad = r.squad,
                  .fireMode = FireMode::HoldFire});
        w.step();
        CHECK(w.squads()[r.squad].fireMode == FireMode::HoldFire);
        CHECK(w.squadMount(r.squad).state == MountState::Aboard);
    }
    SUBCASE("a Move to a point that is not finite is dropped: no dismount, no mount cancelled (#95)") {
        const Scalar nan = std::numeric_limits<Scalar>::quiet_NaN();
        {
            Rig r = rig(tables());
            World& w = *r.w;
            mountAll(r);
            order(w, CommandType::Move, r.squad, 0, {nan, 200});
            w.step();
            CHECK(dropped(w, r.squad, CommandType::Move));
            CHECK(w.squadMount(r.squad).state == MountState::Aboard);
        }
        Rig r = rig(tables(), "adc_rifle_squad", true);
        World& w = *r.w;
        mount(w, r.squad, r.carrier);
        w.step();
        REQUIRE(w.squadMount(r.squad).state == MountState::Approaching);
        order(w, CommandType::Move, r.squad, 0, {200, nan});
        w.step();
        CHECK(dropped(w, r.squad, CommandType::Move));
        CHECK(w.squadMount(r.squad).state == MountState::Approaching);
    }
    SUBCASE("Approaching: Move cancels the mount and runs as built; Stop cancels and halts") {
        Rig r = rig(tables(), "adc_rifle_squad", true);
        World& w = *r.w;
        mount(w, r.squad, r.carrier);
        w.step();
        order(w, CommandType::Move, r.squad, 0, {0, 0});
        w.step();
        CHECK(w.squadMount(r.squad).state == MountState::None);
        CHECK(w.squads()[r.squad].destination.x == doctest::Approx(0));
        mount(w, r.squad, r.carrier);
        w.step();
        CHECK(w.squadMount(r.squad).state == MountState::Approaching);
        order(w, CommandType::Stop, r.squad);
        w.step();
        CHECK(w.squadMount(r.squad).state == MountState::None);
        CHECK_FALSE(w.squads()[r.squad].moving);
    }
    SUBCASE("Dismount to the carrier: every squad aboard dismounts; the carrier halts with its focus") {
        Rig r = rig(tables(), "adc_mg_team");
        World& w = *r.w;
        const std::uint32_t at = spawn(w, 0, "adc_at_team", {100, 96});
        for (const auto m : w.squads()[at].members)
            WorldTestAccess::place(w, m, {100, 96});
        mount(w, r.squad, r.carrier);
        mount(w, at, r.carrier);
        w.stepN(100);
        REQUIRE(w.carrierPassengers(r.carrier) == 6);
        order(w, CommandType::Move, r.carrier, 0, {100, 400});
        w.stepN(100);
        order(w, CommandType::Dismount, r.carrier);
        w.step();
        CHECK(w.squadMount(r.squad).state == MountState::Dismounting);
        CHECK(w.squadMount(at).state == MountState::Dismounting);
        CHECK_FALSE(w.squads()[r.carrier].moving);
        // The lower squad index empties first, one man per carrier per interval.
        runUntil(w, CombatEventType::Dismounted, r.squad, 400);
        CHECK(aboardCount(w, at) == 3);
        runUntil(w, CombatEventType::Dismounted, at, 400);
        CHECK(w.carrierPassengers(r.carrier) == 0);
    }
    SUBCASE("Mount refusals: not a carrier, another player's carrier, a dead carrier") {
        Rig r = rig(tables());
        World& w = *r.w;
        const std::uint32_t theirs = spawn(w, 1, "test_carrier", {300, 300});
        const std::uint32_t other = spawn(w, 0, "adc_mg_team", {200, 200});
        mount(w, r.squad, other);
        w.step();
        CHECK(dropped(w, r.squad, CommandType::Mount));
        mount(w, r.squad, theirs);
        w.step();
        CHECK(dropped(w, r.squad, CommandType::Mount));
        WorldTestAccess::kill(w, hull(w, r.carrier));
        mount(w, r.squad, r.carrier);
        w.step();
        CHECK(dropped(w, r.squad, CommandType::Mount));
    }
}
