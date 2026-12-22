// The opponent commander AI (#207; docs/design/opponent-ai.md). T-AI-1 to T-AI-8 are the design's acceptance
// tests (section 13). Units, weapons and rules are the repository's data (rifle squad = edp_rifle_squad).
// Every run goes through Match::step, which also checks T-AI-4 (c): each Engage the commander sends targets a
// squad with a living member spotted by its player at the think tick.

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <tuple>
#include <vector>

#include "simcore/commander.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

// The repository's data plus one test-only row: "dummy", an unarmed 1-soldier infantry unit with 1,000 hp
// (T-AI-3's "generic 1-soldier squad with 1,000 hp": a generic spawn has 1 hp and would die to the first
// hit), and "test_dummy4", the same with 4 soldiers.
const DataTables& tables() {
    static const DataTables t = [] {
        DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
        REQUIRE(r.ok());
        UnitDef dummy;
        dummy.id = "test_dummy";
        dummy.faction = "adc";
        dummy.unitClass = UnitClass::Infantry;
        dummy.role = UnitRole::Rifle;
        dummy.size = 1;
        dummy.hp = 1000;
        dummy.speedRoadKmh = dummy.speedOffroadKmh = 5;
        r.tables.units.push_back(dummy);
        dummy.id = "test_dummy4"; // the same, 4 soldiers (T-AI-5's isolation)
        dummy.size = 4;
        r.tables.units.push_back(dummy);
        dummy.id = "test_team1"; // one unarmed man of a support team (T-AI-ENG-2: never a point's holder)
        dummy.size = 1;
        dummy.role = UnitRole::MachineGun;
        r.tables.units.push_back(dummy);
        return r.tables;
    }();
    return t;
}

// tables() with every vehicle_damage outcome row set to no_effect 100 (vehicles.md 8.9 "outcomes off").
// T-AI-4 uses it: edp_at_team's first weapon is atgm_light, a top-attack weapon, and since vehicle damage
// (#149) its first roof hit on the MBT has a 55% chance to knock it out before the tick-40 think the test
// is about. With outcomes off the hit only takes hp (10 - 8), as before #149.
const DataTables& outcomesOff() {
    static const DataTables t = [] {
        DataTables out = tables();
        for (auto& row : out.combat->vehicleDamage.outcomes) {
            row.fill(0);
            row[static_cast<std::size_t>(VehicleOutcome::NoEffect)] = 100;
        }
        return out;
    }();
    return t;
}

std::uint32_t unit(const char* id) {
    const auto u = tables().unitIndex(id);
    REQUIRE(u);
    return *u;
}

const AiLevel& normal() {
    const AiLevel* lv = tables().combat->ai.level();
    REQUIRE(lv);
    return *lv;
}

// opponent-ai.md 13: "open grid" = 256 x 256 cells (512 m), no features.
GameplayGrid openGrid() {
    auto g = GameplayGrid::create(256, 256);
    REQUIRE(g);
    g->rebuildCosts(tables().terrain);
    return *g;
}

VictoryConfig points(std::vector<VictoryPointConfig> ps) {
    VictoryConfig v;
    v.sideA = 0;
    v.sideB = 1;
    v.tickets = 300;
    v.captureTicks = 600;
    v.bleedTicks = 40;
    v.timeLimitTicks = 36000;
    v.points = std::move(ps);
    return v;
}

VictoryPointConfig point(const char* id, Vec2 at, std::optional<PlayerId> owner) {
    return {.id = id, .name = id, .centre = at, .radius = 20, .owner = owner};
}

Command spawn(PlayerId p, Vec2 at, std::uint32_t unitType, std::uint32_t count = 1, Tick tick = 0) {
    return {.tick = tick,
            .player = p,
            .type = CommandType::SpawnSquad,
            .target = at,
            .count = count,
            .unitType = unitType};
}

struct Logged {
    PlayerId player = 0;
    Tick think = 0; // the tick of the think that sent it
    Command cmd;
};

// A world plus commanders, stepped in the section 2 order. `log` has every command a commander sent.
struct Match {
    World world;
    std::vector<Commander> commanders;
    std::vector<Logged> log;
    std::vector<std::uint64_t> thinkHashes; // commanders[0].stateHash() after each of its thinks

    explicit Match(const WorldConfig& cfg) : world(cfg) {}

    void addCommander(PlayerId p, const AiLevel& level = normal()) {
        commanders.emplace_back(p, level, world.replay().seed);
    }

    void step() {
        for (Commander& c : commanders) {
            const std::size_t before = world.replay().commands.size();
            c.update(world);
            for (std::size_t k = before; k < world.replay().commands.size(); ++k) {
                const Command& cmd = world.replay().commands[k];
                log.push_back({c.player(), world.tick(), cmd});
                if (cmd.type == CommandType::Engage) { // T-AI-4 (c): never Engage the unseen
                    bool seen = false;
                    for (const auto m : world.squads()[cmd.targetSquad].members)
                        seen = seen || (world.soldierAlive(m) && world.spottedBy(c.player(), m));
                    CHECK_MESSAGE(seen, "Engage of an unseen squad at tick " << world.tick());
                }
            }
            if (&c == &commanders.front() && world.tick() % c.thinkTicks() == c.thinkOffset())
                thinkHashes.push_back(c.stateHash());
        }
        world.step();
    }
    void run(Tick until) {
        while (world.tick() < until)
            step();
    }
    std::vector<Logged> commandsFor(std::uint32_t squad) const {
        std::vector<Logged> out;
        for (const auto& l : log)
            if (l.cmd.squad == squad) out.push_back(l);
        return out;
    }
};

Vec2 centroid(const World& w, std::uint32_t s) {
    Vec2 sum{};
    int n = 0;
    for (const auto m : w.squads()[s].members)
        if (w.soldierAlive(m)) {
            sum = sum + w.soldierPosition(m);
            ++n;
        }
    return n ? sum * (Scalar(1) / Scalar(n)) : sum;
}

bool near(Vec2 a, Vec2 b, Scalar tol) {
    return length(a - b) <= tol;
}

// Map 01 with its demo scenario (T-AI-1, T-AI-2). Loaded once.
struct Map01 {
    MapLoadResult map;
    LoadedScenario scenario;
};
const Map01& map01() {
    static const Map01 m = [] {
        Map01 out;
        const std::string dir = std::string(CONTENTION_DATA_DIR) + "/maps/greybox_01/";
        out.map = loadMapFile(dir + "map.json", tables().terrain);
        REQUIRE(out.map.ok());
        auto sc = loadScenarioFile(dir + "scenario_demo.json", tables());
        REQUIRE(sc.ok());
        out.scenario = *sc.scenario;
        return out;
    }();
    return m;
}

WorldConfig map01Config(std::uint64_t seed) {
    return {.seed = seed,
            .data = &tables(),
            .grid = &map01().map.map->grid,
            .victory = &*map01().scenario.victory};
}

// `tables()` with the rules of #816 switched off: no `man_target`, cover rows as before it (T-AI-12 only).
// Also height in sight (#1323) and covered routes (#1364) off: see T-AI-12.
const DataTables& preFireAtMenTables() {
    static const DataTables t = [] {
        DataTables out = tables();
        REQUIRE(out.combat);
        out.combat->manTarget = ManTargetRules{};
        out.combat->heightSight.enabled = false;
        out.combat->coverUse = CoverUseRules{};
        out.combat->cover[std::size_t(CoverClass::Light)].hitMult = Scalar(0.7);
        out.combat->cover[std::size_t(CoverClass::Light)].suppMult = Scalar(0.8);
        out.combat->cover[std::size_t(CoverClass::Heavy)].hitMult = Scalar(0.6);
        out.combat->cover[std::size_t(CoverClass::Heavy)].suppMult = Scalar(0.5);
        return out;
    }();
    return t;
}

// The normal level with arcs.md 8 rule 5 (#1015, Support teams move careful) switched off (T-AI-12 only).
const AiLevel& preSupportCarefulLevel() {
    static const AiLevel lv = [] {
        AiLevel out = normal();
        out.supportCareful = false;
        return out;
    }();
    return lv;
}

// The demo scenario with commanders on `ai` (at `level`) and, if set, `passive` on HoldFire from tick 0
// (simcli --passive).
void setUpMap01(Match& m, std::vector<PlayerId> ai, std::optional<PlayerId> passive,
                const AiLevel& level = normal()) {
    const LoadedScenario& sc = map01().scenario;
    submitScenario(m.world, sc);
    if (passive)
        for (std::uint32_t k = 0; k < sc.forces.size(); ++k)
            if (sc.forces[k].player == *passive)
                m.world.submit({.tick = 0,
                                .player = *passive,
                                .type = CommandType::SetFireMode,
                                .squad = k,
                                .fireMode = FireMode::HoldFire});
    for (const PlayerId p : ai)
        m.addCommander(p, level);
}

} // namespace

TEST_CASE("ai: combat_rules.json ai loads the designed numbers and stays out of the content hash") {
    const AiRules& ai = tables().combat->ai;
    CHECK(ai.defaultLevel == "normal");
    REQUIRE(ai.levels.size() == 1);
    const AiLevel& n = normal();
    CHECK(n.thinkS == doctest::Approx(2.0));
    CHECK(n.reactionS == doctest::Approx(1.0));
    CHECK(n.homeGuardSquads == 1);
    CHECK(n.minSquadsEnemyPoint == 2);
    CHECK(n.stageM == doctest::Approx(150.0)); // #873: 200 -> 150 (slice re-tune, opponent-ai.md 14.8)
    CHECK(n.faceMinCos == doctest::Approx(0.7071));
    CHECK(n.assaultRatioCurve[0] == doctest::Approx(2.0));
    CHECK(n.threatCostCurve[0] == doctest::Approx(80.0));
    CHECK(n.dischargerAtM == doctest::Approx(400.0)); // #300: section 7's numbers, read from the data
    CHECK(n.dischargerBackM == doctest::Approx(100.0));
    CHECK(n.secondWaveMinSquads == 1); // #347: section 5.6's numbers
    CHECK(n.pressSpentMinMen == 2);
    CHECK(n.stalemateAfterS == doctest::Approx(600.0)); // #361: section 5.6's stalemate clock
    CHECK(n.rideMaxM == doctest::Approx(150.0));        // #401: transport.md 2's ai keys
    CHECK(n.rideMinM == doctest::Approx(200.0));
    CHECK(n.rideWaitS == doctest::Approx(90.0));
    CHECK(n.garrisonRoles == std::vector<UnitRole>{UnitRole::Rifle}); // #1061: section 5.7's keys
    CHECK(n.garrisonInCirclePct == 50);
    CHECK(n.garrisonLeaveState == 3);
    CHECK(ai.level("normal") == &n);
    CHECK(ai.level("nope") == nullptr);

    // Not in contentHash (opponent-ai.md 8): changing an ai number keeps the data hash.
    DataTables other = tables();
    other.combat->ai.levels[0].second.stageM = 50;
    CHECK(other.contentHash() == tables().contentHash());
    // ...but it is in Commander::stateHash.
    CHECK(Commander(1, other.combat->ai.levels[0].second, 1).stateHash() !=
          Commander(1, normal(), 1).stateHash());
    for (Scalar AiLevel::* f : {&AiLevel::dischargerAtM, &AiLevel::dischargerBackM, &AiLevel::stalemateAfterS,
                                &AiLevel::rideMaxM, &AiLevel::rideMinM, &AiLevel::rideWaitS}) {
        AiLevel lv = normal();
        lv.*f += 1;
        CHECK(Commander(1, lv, 1).stateHash() != Commander(1, normal(), 1).stateHash());
        CHECK_FALSE(Commander::loadSnapshot(Commander(1, normal(), 1).saveSnapshot(), lv));
    }
    {
        AiLevel lv = normal(); // #361: a save made under another stalemate clock refuses to load
        lv.stalemateAfterS = 0;
        CHECK_FALSE(Commander::loadSnapshot(Commander(1, normal(), 1).saveSnapshot(), lv));
    }
    // #1061: the garrison keys are level numbers too: in the hash, and a save under another refuses to load.
    for (const auto& change : std::vector<void (*)(AiLevel&)>{
             [](AiLevel& l) { l.garrisonRoles.clear(); },
             [](AiLevel& l) { l.garrisonRoles.push_back(UnitRole::Engineer); },
             [](AiLevel& l) { l.garrisonRoles = {UnitRole::Recon}; },
             [](AiLevel& l) { l.garrisonInCirclePct = 51; }, [](AiLevel& l) { l.garrisonLeaveState = 4; }}) {
        AiLevel lv = normal();
        change(lv);
        CHECK(Commander(1, lv, 1).stateHash() != Commander(1, normal(), 1).stateHash());
        CHECK_FALSE(Commander::loadSnapshot(Commander(1, normal(), 1).saveSnapshot(), lv));
    }
    for (std::int32_t AiLevel::* f : {&AiLevel::secondWaveMinSquads, &AiLevel::pressSpentMinMen}) {
        AiLevel lv = normal();
        lv.*f += 1;
        CHECK(Commander(1, lv, 1).stateHash() != Commander(1, normal(), 1).stateHash());
        // A save game made under one level refuses to load under the other (snapshot.h).
        CHECK_FALSE(Commander::loadSnapshot(Commander(1, normal(), 1).saveSnapshot(), lv));
    }
}

TEST_CASE("ai: a bad ai block is a load error") {
    DataLoadResult base = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(base.ok());
    std::string text;
    {
        std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
        std::ostringstream ss;
        ss << in.rdbuf();
        text = ss.str();
    }
    const auto withReplaced = [&](const std::string& from, const std::string& to) {
        std::string t = text;
        const auto at = t.find(from);
        REQUIRE(at != std::string::npos);
        t.replace(at, from.size(), to);
        DataLoadResult r;
        parseCombatRulesJson(t, "combat_rules.json", r);
        return r;
    };
    const auto hasError = [](const DataLoadResult& r, const std::string& e) {
        return std::any_of(r.errors.begin(), r.errors.end(),
                           [&](const std::string& x) { return x.find(e) != std::string::npos; });
    };
    CHECK(hasError(withReplaced("\"default_level\": \"normal\"", "\"default_level\": \"hard\""),
                   "ai.default_level: 'hard' is not an entry of ai.levels"));
    CHECK(hasError(withReplaced("\"think_s\": 2.0", "\"think_s\": 0.01"),
                   "ai.levels.normal.think_s: must be at least one tick"));
    CHECK(hasError(withReplaced("\"stage_m\": 150.0,", ""), "ai.levels.normal: missing 'stage_m'"));
    CHECK(hasError(withReplaced("\"discharger_at_m\": 400.0,", ""),
                   "ai.levels.normal: missing 'discharger_at_m'"));
    CHECK(hasError(withReplaced("\"discharger_back_m\": 100.0", "\"discharger_back_m\": -1"),
                   "ai.levels.normal.discharger_back_m: must be between 0 and 100000"));
    CHECK(hasError(withReplaced("\"assault_ratio\": [2.0, 1.0]", "\"assault_ratio\": [2.0]"),
                   "ai.aggression_curve.assault_ratio: must be two numbers"));
    CHECK(hasError(withReplaced("\"second_wave_min_squads\": 1", "\"second_wave_min_squads\": 0"),
                   "ai.levels.normal.second_wave_min_squads: must be between 1 and 10"));
    CHECK(hasError(withReplaced("\"second_wave_min_squads\": 1", "\"second_wave_min_squads\": 11"),
                   "ai.levels.normal.second_wave_min_squads: must be between 1 and 10"));
    CHECK(hasError(withReplaced("\"press_spent_min_men\": 2", "\"press_spent_min_men\": 101"),
                   "ai.levels.normal.press_spent_min_men: must be between 0 and 100"));
    CHECK(hasError(withReplaced("\"stalemate_after_s\": 600.0", "\"stalemate_after_s\": 3601"),
                   "ai.levels.normal.stalemate_after_s: must be between 0 and 3600 seconds"));
    CHECK(hasError(withReplaced("\"stalemate_after_s\": 600.0", "\"stalemate_after_s\": -1"),
                   "ai.levels.normal.stalemate_after_s: must be between 0 and 3600 seconds"));
    CHECK(hasError(withReplaced("\"stalemate_after_s\": 600.0", "\"x_stalemate_after_s\": 600.0"),
                   "ai.levels.normal: missing 'stalemate_after_s'"));
    CHECK(hasError(withReplaced("\"second_wave_min_squads\": 1,", ""),
                   "ai.levels.normal: missing 'second_wave_min_squads'"));
    // #401: the three ride keys (transport.md 2) are required and range-checked.
    CHECK(hasError(withReplaced("\"ride_max_m\": 150.0,", ""), "ai.levels.normal: missing 'ride_max_m'"));
    CHECK(hasError(withReplaced("\"ride_min_m\": 200.0,", ""), "ai.levels.normal: missing 'ride_min_m'"));
    CHECK(hasError(withReplaced("\"ride_wait_s\": 90.0", "\"x_ride_wait_s\": 90.0"),
                   "ai.levels.normal: missing 'ride_wait_s'"));
    CHECK(hasError(withReplaced("\"ride_max_m\": 150.0", "\"ride_max_m\": -1"),
                   "ai.levels.normal.ride_max_m: must be between 0 and 100000"));
    CHECK(hasError(withReplaced("\"ride_wait_s\": 90.0", "\"ride_wait_s\": 3601"),
                   "ai.levels.normal.ride_wait_s: must be between 0 and 3600 seconds"));
    // #1061: the garrison keys (opponent-ai.md 8): required; roles are line roles, each once; pct 0..100; the
    // leave state 1..4.
    const std::string roles = "\"garrison_roles\": [\"rifle\"]";
    CHECK(hasError(withReplaced(roles + ",", ""), "ai.levels.normal: missing 'garrison_roles'"));
    CHECK(hasError(withReplaced("\"garrison_in_circle_pct\": 50,", ""),
                   "ai.levels.normal: missing 'garrison_in_circle_pct'"));
    CHECK(hasError(withReplaced("\"garrison_leave_state\": 3", "\"x_garrison_leave_state\": 3"),
                   "ai.levels.normal: missing 'garrison_leave_state'"));
    CHECK(hasError(withReplaced(roles, "\"garrison_roles\": [\"mg\"]"),
                   "ai.levels.normal.garrison_roles: 'mg' is not a line role (rifle, recon, engineer)"));
    CHECK(hasError(withReplaced(roles, "\"garrison_roles\": [\"tank\"]"),
                   "ai.levels.normal.garrison_roles: 'tank' is not a line role"));
    CHECK(hasError(withReplaced(roles, "\"garrison_roles\": [3]"),
                   "ai.levels.normal.garrison_roles: '?' is not a line role"));
    CHECK(hasError(withReplaced(roles, "\"garrison_roles\": [\"rifle\", \"rifle\"]"),
                   "ai.levels.normal.garrison_roles: 'rifle' is listed twice"));
    CHECK(hasError(withReplaced(roles, "\"garrison_roles\": \"rifle\""),
                   "ai.levels.normal.garrison_roles: must be an array of unit roles"));
    CHECK(hasError(withReplaced("\"garrison_in_circle_pct\": 50", "\"garrison_in_circle_pct\": 101"),
                   "ai.levels.normal.garrison_in_circle_pct: must be between 0 and 100"));
    CHECK(hasError(withReplaced("\"garrison_in_circle_pct\": 50", "\"garrison_in_circle_pct\": -1"),
                   "ai.levels.normal.garrison_in_circle_pct: must be between 0 and 100"));
    CHECK(hasError(withReplaced("\"garrison_leave_state\": 3", "\"garrison_leave_state\": 0"),
                   "ai.levels.normal.garrison_leave_state: must be between 1 and 4"));
    CHECK(hasError(withReplaced("\"garrison_leave_state\": 3", "\"garrison_leave_state\": 5"),
                   "ai.levels.normal.garrison_leave_state: must be between 1 and 4"));
    { // every line role, an empty list and the range ends load
        for (const char* ok : {"[]", "[\"rifle\", \"recon\", \"engineer\"]"}) {
            const DataLoadResult r = withReplaced(roles, std::string("\"garrison_roles\": ") + ok);
            CHECK(r.errors.empty());
        }
        CHECK(withReplaced("\"garrison_in_circle_pct\": 50", "\"garrison_in_circle_pct\": 0").errors.empty());
        CHECK(
            withReplaced("\"garrison_in_circle_pct\": 50", "\"garrison_in_circle_pct\": 100").errors.empty());
        CHECK(withReplaced("\"garrison_leave_state\": 3", "\"garrison_leave_state\": 1").errors.empty());
        CHECK(withReplaced("\"garrison_leave_state\": 3", "\"garrison_leave_state\": 4").errors.empty());
        const DataLoadResult all = withReplaced(roles, "\"garrison_roles\": [\"engineer\", \"recon\"]");
        REQUIRE(all.tables.combat);
        CHECK(all.tables.combat->ai.levels[0].second.garrisonRoles ==
              std::vector<UnitRole>{UnitRole::Engineer, UnitRole::Recon}); // file order
    }
}

TEST_CASE("ai: cadence offsets and the seeded Rng") {
    const Commander a(0, normal(), 7), b(1, normal(), 7);
    CHECK(a.thinkTicks() == 40);
    CHECK(a.thinkOffset() == 0);
    CHECK(b.thinkOffset() == 20);
    CHECK(Commander(1, normal(), 7).stateHash() == b.stateHash());
    CHECK(Commander(1, normal(), 8).stateHash() != b.stateHash()); // the seed reaches the Rng
}

TEST_CASE("ai: T-AI-1 determinism and replay") {
    for (const bool aiVsAi : {false, true}) {
        CAPTURE(aiVsAi);
        const auto play = [&](std::uint64_t seed) {
            auto m = std::make_unique<Match>(map01Config(seed));
            setUpMap01(*m, aiVsAi ? std::vector<PlayerId>{0, 1} : std::vector<PlayerId>{1},
                       aiVsAi ? std::nullopt : std::optional<PlayerId>(0));
            m->run(6000);
            return m;
        };
        const auto a = play(1), b = play(1);
        REQUIRE(a->log.size() == b->log.size());
        CHECK(a->log.size() > 0);
        for (std::size_t k = 0; k < a->log.size(); ++k)
            CHECK(a->log[k].cmd == b->log[k].cmd);
        CHECK(a->world.stateHash() == b->world.stateHash());
        for (std::size_t c = 0; c < a->commanders.size(); ++c)
            CHECK(a->commanders[c].stateHash() == b->commanders[c].stateHash());
        // The replay alone, with no commander, gives the same World.
        const World r = World::fromReplay(a->world.replay(), 6000, map01Config(1));
        CHECK(r.stateHash() == a->world.stateHash());
    }
}

TEST_CASE("ai: T-AI-2 takes the village, keeps home (seeds 1-10)") {
    const VictoryConfig& vc = *map01().scenario.victory;
    std::uint32_t village = 0, ridge = 0;
    for (std::uint32_t p = 0; p < vc.points.size(); ++p) {
        if (vc.points[p].id == "village") village = p;
        if (vc.points[p].id == "ridge") ridge = p;
    }
    const std::uint32_t mbt = 13; // EDP's MBT (scenario order)
    std::string report;
    for (std::uint64_t seed = 1; seed <= 10; ++seed) {
        CAPTURE(seed);
        Match m(map01Config(seed));
        setUpMap01(m, {1}, 0);
        std::optional<Tick> captured;
        bool ridgeKept = true, standOff = true;
        while (m.world.tick() < 12000) {
            m.step();
            const auto vOwner = m.world.pointOwnerPlayer(village);
            if (!captured && vOwner && *vOwner == 1) captured = m.world.tick();
            const auto rOwner = m.world.pointOwnerPlayer(ridge);
            ridgeKept = ridgeKept && rOwner && *rOwner == 1;
            const Squad& tank = m.world.squads()[mbt];
            if (!(vOwner && *vOwner == 1) && tank.leader != kNoSoldier && m.world.soldierAlive(tank.leader))
                standOff = standOff &&
                           length(m.world.soldierPosition(tank.leader) - vc.points[village].centre) >= 149;
        }
        CHECK(captured);
        CHECK(ridgeKept);
        CHECK(standOff);
        bool guard = false;
        for (const auto& s : m.commanders[0].intent().squads)
            guard = guard ||
                    (s.job == AiJob::Guard && s.point == ridge &&
                     length(centroid(m.world, s.squad) - vc.points[ridge].centre) <= vc.points[ridge].radius);
        CHECK(guard);
        report += " " + std::to_string(seed) + ":" + (captured ? std::to_string(*captured) : "none");
    }
    MESSAGE("T-AI-2 village capture ticks (seed:tick):" << report);
}

namespace {

// 5.3: S = Q - stage_m u' for one of the flank draws f in {-flank, 0, +flank}, with u from G toward Q,
// clamped into the 512 m open grid's edge cell centres.
bool stageMatches(Vec2 s, Vec2 G, Vec2 Q) {
    const AiLevel& lv = normal();
    const Vec2 u = (Q - G) * (Scalar(1) / length(Q - G));
    const Vec2 v{-u.y, u.x};
    for (const Scalar f : {-lv.flank, Scalar(0), lv.flank}) {
        const Vec2 d = u + v * f;
        const Vec2 u2 = d * (Scalar(1) / length(d));
        Vec2 S = Q - u2 * lv.stageM;
        S.x = std::clamp(S.x, Scalar(1), Scalar(511));
        S.y = std::clamp(S.y, Scalar(1), Scalar(511));
        if (near(s, S, Scalar(0.01))) return true;
    }
    return false;
}

// T-AI-3 and T-AI-5: points H (100, 100) owner player 1 and N (400, 400) owner none.
VictoryConfig homeAndN() {
    return points({point("H", {100, 100}, PlayerId(1)), point("N", {400, 400}, std::nullopt)});
}

} // namespace

TEST_CASE("ai: T-AI-3 answers a threat to home") {
    const GameplayGrid grid = openGrid();
    const VictoryConfig vc = homeAndN();
    const std::uint32_t rifle = unit("edp_rifle_squad");
    for (const bool threat : {true, false}) {
        CAPTURE(threat);
        Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        m.world.submit(spawn(1, {100, 60}, rifle));
        m.world.submit(spawn(1, {140, 60}, rifle));
        m.world.submit(spawn(0, {10, 500}, kNoUnitType));
        if (threat) m.world.submit(spawn(0, {100, 100}, unit("test_dummy"), 1, 1000));
        m.addCommander(1);
        m.run(20);
        const Vec2 G = centroid(m.world, 1); // the group's centroid at the tick-20 think
        m.run(threat ? 1101 : 2000);

        const auto s0 = m.commandsFor(0), s1 = m.commandsFor(1);
        REQUIRE(!s0.empty());
        CHECK(s0[0].cmd.tick == 40);
        CHECK(s0[0].cmd.type == CommandType::Move);
        CHECK(s0[0].cmd.target == Vec2{100, 100});
        REQUIRE(!s1.empty());
        CHECK(s1[0].cmd.tick == 40);
        CHECK(s1[0].cmd.type == CommandType::Move);
        // Its stage point: Q - 200 u' for one of the three flank draws. The design's (278.5, 241.1),
        // (391.6, 200.2), (209.4, 339.6) take G at the spawn point (140, 60); the real G is the wedge's
        // centroid, a few metres behind the leader, so the points are recomputed from it.
        CHECK(stageMatches(s1[0].cmd.target, G, {400, 400}));
        if (threat) {
            for (const auto& l : s0)
                CHECK_FALSE((l.cmd.tick > 40 && l.cmd.tick <= 1100));
            const auto it =
                std::find_if(s1.begin(), s1.end(), [](const Logged& l) { return l.cmd.tick == 1040; });
            REQUIRE(it != s1.end());
            CHECK(it->cmd.type == CommandType::Move);
            CHECK(it->cmd.target == Vec2{100, 100});
            CHECK(it->cmd.pace == MovePace::Normal);
            CHECK(it->think == 1020);
        } else {
            for (const auto& l : s1)
                CHECK_FALSE(
                    (l.cmd.type == CommandType::Move && l.cmd.target == Vec2{100, 100} && l.cmd.tick < 2000));
        }
    }
}

namespace {

// T-AI-4: an AT team facing an MBT on HoldFire, with or without a row of buildings between them.
Match atTeam(const GameplayGrid& grid) {
    Match m({.seed = 1, .data = &outcomesOff(), .grid = &grid}); // unit indices are tables()'s
    m.world.submit(spawn(0, {100, 400}, unit("adc_mbt")));
    m.world.submit(spawn(1, {100, 100}, unit("edp_at_team")));
    m.world.submit({.tick = 0,
                    .player = 0,
                    .type = CommandType::SetFireMode,
                    .squad = 0,
                    .fireMode = FireMode::HoldFire});
    m.addCommander(1);
    return m;
}

} // namespace

TEST_CASE("ai: T-AI-4 AT fire control, never Engage the unseen") {
    SUBCASE("(a) the building row blocks the view: hold fire, no Engage") {
        GameplayGrid grid = openGrid();
        for (std::uint32_t x = 0; x < grid.width(); ++x)
            grid.setFeature(x, 125, Feature::Building);
        grid.rebuildCosts(tables().terrain);
        Match m = atTeam(grid);
        m.run(2000);
        REQUIRE(m.log.size() == 1);
        CHECK(m.log[0].cmd.tick == 40);
        CHECK(m.log[0].cmd.squad == 1);
        CHECK(m.log[0].cmd.type == CommandType::SetFireMode);
        CHECK(m.log[0].cmd.fireMode == FireMode::HoldFire);
    }
    SUBCASE("(b) in the open: Engage the MBT at tick 40") {
        const GameplayGrid grid = openGrid();
        Match m = atTeam(grid);
        m.run(2000);
        std::vector<Logged> at40;
        for (const auto& l : m.log)
            if (l.cmd.tick == 40) at40.push_back(l);
        REQUIRE(at40.size() == 1);
        CHECK(at40[0].cmd.squad == 1);
        CHECK(at40[0].cmd.type == CommandType::Engage);
        CHECK(at40[0].cmd.targetSquad == 0);
    }
}

TEST_CASE("ai: T-AI-5 knowledge firewall") {
    GameplayGrid grid = openGrid();
    for (std::uint32_t y = 196; y < 256; ++y)
        for (std::uint32_t x = 0; x < 60; ++x)
            grid.setTerrain(x, y, TerrainClass::Forest);
    grid.rebuildCosts(tables().terrain);
    const VictoryConfig vc = homeAndN();
    const std::uint32_t rifle = unit("edp_rifle_squad");
    const auto play = [&](std::optional<Vec2> hidden, std::uint32_t type = kNoUnitType) {
        auto m =
            std::make_unique<Match>(WorldConfig{.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        m->world.submit(spawn(0, {20, 500}, kNoUnitType));
        m->world.submit(spawn(1, {100, 60}, rifle));
        m->world.submit(spawn(1, {140, 60}, rifle));
        if (hidden) m->world.submit(spawn(0, *hidden, type, 4));
        m->addCommander(1);
        m->run(6000);
        return m;
    };
    const auto x = play(Vec2{40, 470}), y = play(Vec2{60, 450}), z = play(std::nullopt);
    CHECK(x->log.size() > 0);
    for (const auto* o : {y.get(), z.get()}) {
        REQUIRE(o->log.size() == x->log.size());
        for (std::size_t k = 0; k < x->log.size(); ++k)
            CHECK(o->log[k].cmd == x->log[k].cmd);
        CHECK(o->thinkHashes == x->thinkHashes);
    }
    // Isolation: a squad in the open is seen and changes the commander's state. Deviation from the spec's
    // wording: 4 generic 1-hp soldiers at (300, 300) are spotted and shot dead by squad 2 between two thinks,
    // so the commander never holds them as a contact (correctly: it reads only living spotted soldiers). The
    // isolation squad is 4 unarmed 1,000-hp soldiers instead, which live long enough to be remembered.
    const auto w = play(Vec2{300, 300}, unit("test_dummy4"));
    CHECK(w->thinkHashes != x->thinkHashes);
}

TEST_CASE("ai: T-AI-6 cadence, no churn") {
    const GameplayGrid grid = openGrid();
    const VictoryConfig vc = points({point("N", {100, 400}, std::nullopt)});
    Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
    m.world.submit(spawn(0, {480, 20}, kNoUnitType));
    m.world.submit(spawn(1, {100, 100}, unit("edp_rifle_squad")));
    m.addCommander(1);
    m.run(20);
    const Vec2 G = centroid(m.world, 1);
    m.run(6000);
    REQUIRE(m.log.size() == 2);
    for (const auto& l : m.log) {
        CHECK(l.cmd.squad == 1);
        CHECK(l.cmd.type == CommandType::Move);
        CHECK(l.cmd.tick % 40 == 0);
    }
    CHECK(m.log[0].cmd.tick == 40);
    // (100, 200), (214.7, 236.2) or the clamped (1, 236.2) for G at the spawn point; exact from the real G.
    CHECK(stageMatches(m.log[0].cmd.target, G, {100, 400}));
    CHECK(m.log[1].cmd.target == Vec2{100, 400});
    const auto owner = m.world.pointOwnerPlayer(0);
    CHECK((owner && *owner == 1));
}

TEST_CASE("ai: T-AI-13 the vehicle waits for its infantry") {
    const GameplayGrid grid = openGrid();
    const VictoryConfig vc = points({point("N", {100, 400}, std::nullopt)});
    const auto play = [&](bool infantry) {
        auto m =
            std::make_unique<Match>(WorldConfig{.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        m->world.submit(spawn(0, {500, 500}, kNoUnitType)); // squad 0: unarmed, never spotted (design notes)
        if (infantry) m->world.submit(spawn(1, {100, 100}, unit("edp_rifle_squad")));
        m->world.submit(spawn(1, {100, 60}, unit("edp_mbt")));
        m->addCommander(1);
        return m;
    };

    SUBCASE("holds until the first arrival, then one think later goes to S") {
        auto m = play(true);
        const std::uint32_t kInf = 1, kTank = 2;
        constexpr Tick kNever = UINT32_MAX;
        Tick k = kNever, captured = kNever;
        Vec2 S{};
        while (m->world.tick() < 6000) {
            m->step();
            const AiPlanIntent& p = m->commanders[0].intent().plan;
            if (k == kNever && p.firstArrival != kNever) {
                k = p.firstArrival;
                S = p.stage;
            }
            const auto owner = m->world.pointOwnerPlayer(0);
            if (captured == kNever && owner && *owner == 1) captured = m->world.tick();
        }
        REQUIRE(k != kNever);
        REQUIRE(captured != kNever);
        // (a) tick 40: the riflemen's stage Move, nothing for the tank.
        const auto inf = m->commandsFor(kInf);
        REQUIRE_FALSE(inf.empty());
        CHECK(inf[0].cmd.type == CommandType::Move);
        CHECK(inf[0].cmd.tick == 40);
        const auto tank = m->commandsFor(kTank);
        for (const auto& l : tank)
            CHECK(l.cmd.tick > 40);
        // (b) nothing before think k + 40, then a normal-pace Move to exactly S as it was at k.
        REQUIRE_FALSE(tank.empty());
        for (const auto& l : tank)
            CHECK(l.think >= k + 40);
        CHECK(tank[0].think == k + 40);
        CHECK(tank[0].cmd.type == CommandType::Move);
        CHECK(tank[0].cmd.pace == MovePace::Normal);
        CHECK(tank[0].cmd.target == S);
        CHECK(tank[0].cmd.tick == k + 60);
        // (c) at most one more: a Move to exactly N after N became player 1's.
        CHECK(tank.size() <= 2);
        if (tank.size() == 2) {
            CHECK(tank[1].cmd.type == CommandType::Move);
            CHECK(tank[1].cmd.target == Vec2{100, 400});
            CHECK(tank[1].think >= captured);
        }
    }
    SUBCASE("isolation: no infantry, no plan, no owned point -> the tank gets nothing") {
        auto m = play(false);
        m->run(6000);
        CHECK(m->commandsFor(1).empty()); // the tank is squad 1 here
    }
}

namespace {

// The squad's entry in the commander's read API (section 9), or nullptr.
const AiSquadIntent* intentOf(const Commander& c, std::uint32_t squad) {
    for (const auto& s : c.intent().squads)
        if (s.squad == squad) return &s;
    return nullptr;
}

// T-AI-14 and T-AI-15 hold points at a standing of behind or ahead, so the side with fewer points bleeds
// tickets from tick 0 (scenarios.md 4). The design's 300 tickets would end T-AI-14 (0 against 2 until N
// falls) near tick 6,800, before its 8,000-tick checks: these runs get 100,000 tickets. Nothing else reads
// tickets.
VictoryConfig manyTickets(std::vector<VictoryPointConfig> ps) {
    VictoryConfig v = points(std::move(ps));
    v.tickets = 100000;
    return v;
}

} // namespace

TEST_CASE("ai: T-AI-14 behind: the holder of a quiet point counter-attacks") {
    const GameplayGrid grid = openGrid();
    constexpr std::uint32_t kN = 0;
    constexpr Tick kNever = UINT32_MAX;
    struct Run {
        std::shared_ptr<VictoryConfig> vc; // outlives the World that points at it
        std::unique_ptr<Match> m;
        Tick k = kNever; // the first think at which N's owner is player 1
        Vec2 Gk{};       // squad 1's centroid at that think
        AiStanding standingAtK = AiStanding::Even;
        bool holdEveryThinkAfterK = true; // job Hold(N) at every think from k on
    };
    const auto play = [&](bool withE1, bool threat) {
        std::vector<VictoryPointConfig> ps = {point("N", {100, 400}, std::nullopt)};
        if (withE1) ps.push_back(point("E1", {450, 450}, PlayerId(0)));
        ps.push_back(point("E2", {40, 480}, PlayerId(0)));
        Run r;
        r.vc = std::make_shared<VictoryConfig>(manyTickets(ps));
        r.m = std::make_unique<Match>(
            WorldConfig{.seed = 1, .data = &tables(), .grid = &grid, .victory = r.vc.get()});
        Match& m = *r.m;
        m.world.submit(spawn(0, {480, 20}, kNoUnitType));
        m.world.submit(spawn(1, {100, 100}, unit("edp_rifle_squad")));
        if (threat) m.world.submit(spawn(0, {100, 505}, unit("test_dummy"))); // squad 2, after squad 1
        m.addCommander(1);
        m.step(); // tick 0: the spawns
        if (threat) WorldTestAccess::setHp(m.world, m.world.squads()[2].members[0], 1000000);
        const Commander& c = m.commanders[0];
        while (m.world.tick() < 8000) {
            const Tick t = m.world.tick();
            const bool think = t % c.thinkTicks() == c.thinkOffset();
            const auto owner = m.world.pointOwnerPlayer(kN);
            if (think && r.k == kNever && owner && *owner == 1) {
                r.k = t;
                r.Gk = centroid(m.world, 1);
            }
            m.step();
            if (think && r.k == t) r.standingAtK = c.intent().standing;
            if (think && r.k != kNever) {
                const AiSquadIntent* s = intentOf(c, 1);
                r.holdEveryThinkAfterK =
                    r.holdEveryThinkAfterK && s && s->job == AiJob::Hold && s->point == kN;
            }
        }
        return r;
    };
    const auto movesFrom = [](const Match& m, Tick from) {
        std::vector<Logged> out;
        for (const auto& l : m.commandsFor(1))
            if (l.think >= from && l.cmd.type == CommandType::Move) out.push_back(l);
        return out;
    };

    SUBCASE("(b) behind: no holder for quiet N, the group goes on to E2") {
        Run r = play(true, false);
        Match& m = *r.m;
        REQUIRE(r.k != kNever);
        // (b) at k: still behind (1 against 2), squad 1 stays Attack, the new target is E2 and squad 1 gets a
        // normal-pace Move to E2's stage point at think k, running at k + 20.
        CHECK(r.standingAtK == AiStanding::Behind);
        const auto after = movesFrom(m, r.k);
        REQUIRE_FALSE(after.empty());
        CHECK(after[0].think == r.k);
        CHECK(after[0].cmd.tick == r.k + 20);
        CHECK(after[0].cmd.pace == MovePace::Normal);
        CHECK(stageMatches(after[0].cmd.target, r.Gk, {40, 480}));
        CHECK_FALSE(r.holdEveryThinkAfterK);
    }
    SUBCASE("(a) the tick-20 think reads behind and goes for N, as T-AI-6") {
        const VictoryConfig vc =
            manyTickets({point("N", {100, 400}, std::nullopt), point("E1", {450, 450}, PlayerId(0)),
                         point("E2", {40, 480}, PlayerId(0))});
        Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        m.world.submit(spawn(0, {480, 20}, kNoUnitType));
        m.world.submit(spawn(1, {100, 100}, unit("edp_rifle_squad")));
        m.addCommander(1);
        m.run(20);
        const Vec2 G = centroid(m.world, 1);
        m.run(41);
        const Commander& c = m.commanders[0];
        CHECK(c.intent().standing == AiStanding::Behind);
        CHECK(c.intent().plan.target == kN);
        const AiSquadIntent* s = intentOf(c, 1);
        REQUIRE(s);
        CHECK(s->job == AiJob::Attack);
        REQUIRE(m.log.size() == 1);
        CHECK(m.log[0].cmd.tick == 40);
        CHECK(stageMatches(m.log[0].cmd.target, G, {100, 400}));
    }
    SUBCASE("isolation 1, even: without E1 squad 1 holds N and gets no Move after k") {
        Run r = play(false, false);
        REQUIRE(r.k != kNever);
        CHECK(r.standingAtK == AiStanding::Even);
        CHECK(r.holdEveryThinkAfterK);
        CHECK(movesFrom(*r.m, r.k).empty());
    }
    SUBCASE(
        "release (not in the design's list): a holder leaves its quiet point when the side falls behind") {
        // Rule 1's release needs a squad that is already a holder, which T-AI-14 (b) never makes (rule 3
        // names none). Points N (none), E2 (player 0) and E3 (480, 120) (none). Even at k (1 against 1):
        // squad 1 holds N. At tick 6,500 a player-0 dummy (squad 2) spawns on E3 and captures it 600 ticks
        // later, far from any player-1 soldier (≥ 400 m from N); from the first think that sees E3 owned by
        // player 0 it is behind (1 against 2), N is quiet, so squad 1 leaves Hold(N) and gets a Move to E2's
        // stage point.
        const VictoryConfig vc =
            manyTickets({point("N", {100, 400}, std::nullopt), point("E2", {40, 480}, PlayerId(0)),
                         point("E3", {480, 120}, std::nullopt)});
        Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        m.world.submit(spawn(0, {480, 20}, kNoUnitType));
        m.world.submit(spawn(1, {100, 100}, unit("edp_rifle_squad")));
        m.world.submit(spawn(0, {480, 120}, unit("test_dummy"), 1, 6500));
        m.addCommander(1);
        const Commander& c = m.commanders[0];
        Tick k = kNever, lost = kNever;
        Vec2 G{};
        bool held = true;
        while (m.world.tick() < 9000) {
            const Tick t = m.world.tick();
            const bool think = t % c.thinkTicks() == c.thinkOffset();
            const auto nOwner = m.world.pointOwnerPlayer(0), e3Owner = m.world.pointOwnerPlayer(2);
            if (think && k == kNever && nOwner && *nOwner == 1) k = t;
            if (think && lost == kNever && e3Owner && *e3Owner == 0) {
                lost = t;
                G = centroid(m.world, 1);
            }
            m.step();
            if (think && k != kNever && lost == kNever) {
                const AiSquadIntent* s = intentOf(c, 1);
                held = held && s && s->job == AiJob::Hold && s->point == 0;
            }
            if (think && t == lost) {
                CHECK(c.intent().standing == AiStanding::Behind);
                const AiSquadIntent* s = intentOf(c, 1);
                REQUIRE(s);
                CHECK(s->job == AiJob::Attack);
                CHECK(c.intent().plan.target == 1);
            }
        }
        REQUIRE(k != kNever);
        REQUIRE(lost != kNever);
        CHECK(k < 6500);
        CHECK(held);
        const auto after = movesFrom(m, k);
        REQUIRE_FALSE(after.empty());
        CHECK(after[0].think == lost);
        CHECK(stageMatches(after[0].cmd.target, G, {40, 480}));
    }
    SUBCASE("isolation 2, a threat near N keeps the holder") {
        Run r = play(true, true);
        REQUIRE(r.k != kNever);
        CHECK(r.standingAtK == AiStanding::Behind);
        CHECK(r.holdEveryThinkAfterK);
        CHECK(movesFrom(*r.m, r.k).empty());
    }
}

TEST_CASE("ai: T-AI-15 ahead: a spent squad presses") {
    const GameplayGrid grid = openGrid();
    const std::uint32_t rifle = unit("edp_rifle_squad");
    enum class Variant { Press, OneLiving, WithoutH2, H2Enemy };
    const auto play = [&](Variant var, const VictoryConfig& vc, Tick until) {
        auto m =
            std::make_unique<Match>(WorldConfig{.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        m->world.submit(spawn(0, {480, 20}, kNoUnitType));
        m->world.submit(spawn(1, {100, 100}, rifle));
        m->world.submit(spawn(1, {100, 400}, rifle));
        m->world.submit(spawn(1, {100, 230}, rifle));
        m->addCommander(1);
        m->step(); // tick 0: the spawns. The kills land before the first think (tick 20).
        const auto& members = m->world.squads()[3].members;
        REQUIRE(members.size() == 8);
        for (std::size_t i = var == Variant::OneLiving ? 1 : 2; i < members.size(); ++i)
            WorldTestAccess::kill(m->world, members[i]);
        m->run(until);
        return m;
    };
    const std::optional<PlayerId> mine = PlayerId(1), theirs = PlayerId(0);

    SUBCASE("ahead: squad 3 joins the group and goes for E") {
        const VictoryConfig vc = manyTickets(
            {point("H1", {100, 100}, mine), point("H2", {100, 400}, mine), point("E", {400, 400}, theirs)});
        auto m = play(Variant::Press, vc, 21); // through the tick-20 think
        const Commander& c = m->commanders[0];
        CHECK(c.intent().standing == AiStanding::Ahead);
        const AiSquadIntent *s1 = intentOf(c, 1), *s2 = intentOf(c, 2), *s3 = intentOf(c, 3);
        REQUIRE((s1 && s2 && s3));
        CHECK(s1->job == AiJob::Guard);
        CHECK(s1->point == 0);
        CHECK(s2->job == AiJob::Guard);
        CHECK(s2->point == 1);
        CHECK(s3->job == AiJob::Attack);
        CHECK(c.intent().plan.active);
        CHECK(c.intent().plan.target == 2);
        CHECK_FALSE(m->world.squads()[3].broken);
        const Vec2 G = centroid(m->world, 3); // measured: two living men, not the spawn point
        m->run(41);
        const auto cmds = m->commandsFor(3);
        REQUIRE(cmds.size() == 1);
        CHECK(cmds[0].cmd.tick == 40);
        CHECK(cmds[0].cmd.type == CommandType::Move);
        CHECK(cmds[0].cmd.pace == MovePace::Normal);
        CHECK(stageMatches(cmds[0].cmd.target, G, {400, 400}));
    }
    // Isolations: squad 3 stays Spent and walks to H1's centre, its nearest owned point, at tick 40.
    const auto spentToH1 = [&](Variant var, const VictoryConfig& vc, AiStanding expect) {
        auto m = play(var, vc, 1000);
        CHECK(m->commanders[0].intent().standing == expect);
        const AiSquadIntent* s3 = intentOf(m->commanders[0], 3);
        REQUIRE(s3);
        CHECK(s3->job == AiJob::Spent);
        std::vector<Logged> moves;
        for (const auto& l : m->commandsFor(3))
            if (l.cmd.type == CommandType::Move) moves.push_back(l);
        REQUIRE(moves.size() == 1);
        CHECK(moves[0].cmd.tick == 40);
        CHECK(moves[0].cmd.target == Vec2{100, 100});
    };
    SUBCASE("spent teams stay Spent (5.6 rule 3: line squads only)") {
        // Not in the design's list. Squad 3 is an MG team (3 men) with 1 living (spent: 1 <= 0.34 x 3), under
        // a level with press_spent_min_men 1, so only its class keeps it out of the group.
        const VictoryConfig vc = manyTickets(
            {point("H1", {100, 100}, mine), point("H2", {100, 400}, mine), point("E", {400, 400}, theirs)});
        AiLevel lv = normal();
        lv.pressSpentMinMen = 1;
        Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        m.world.submit(spawn(0, {480, 20}, kNoUnitType));
        m.world.submit(spawn(1, {100, 100}, rifle));
        m.world.submit(spawn(1, {100, 400}, rifle));
        m.world.submit(spawn(1, {100, 230}, unit("edp_mg_team")));
        m.addCommander(1, lv);
        m.step();
        const auto& members = m.world.squads()[3].members;
        REQUIRE(members.size() == 3);
        WorldTestAccess::kill(m.world, members[1]);
        WorldTestAccess::kill(m.world, members[2]);
        m.run(21);
        const Commander& c = m.commanders[0];
        CHECK(c.intent().standing == AiStanding::Ahead);
        const AiSquadIntent* s3 = intentOf(c, 3);
        REQUIRE(s3);
        CHECK(s3->job == AiJob::Spent);
        CHECK_FALSE(c.intent().plan.active);
    }
    SUBCASE("isolation 1: one man living is under press_spent_min_men") {
        const VictoryConfig vc = manyTickets(
            {point("H1", {100, 100}, mine), point("H2", {100, 400}, mine), point("E", {400, 400}, theirs)});
        spentToH1(Variant::OneLiving, vc, AiStanding::Ahead);
    }
    SUBCASE("isolation 2: without H2, even") {
        const VictoryConfig vc = manyTickets({point("H1", {100, 100}, mine), point("E", {400, 400}, theirs)});
        spentToH1(Variant::WithoutH2, vc, AiStanding::Even);
    }
    SUBCASE("isolation 3: H2 owned by player 0, behind: spent squads do not rejoin") {
        const VictoryConfig vc = manyTickets(
            {point("H1", {100, 100}, mine), point("H2", {100, 400}, theirs), point("E", {400, 400}, theirs)});
        spentToH1(Variant::H2Enemy, vc, AiStanding::Behind);
    }
}

TEST_CASE("ai: T-AI-16 stalemate: from 10:00 at 1-1 with a neutral point, holders and remnants go") {
    const GameplayGrid grid = openGrid();
    constexpr Tick kNever = UINT32_MAX, kEnd = 14000, kFirst = 12020; // player 1's first think >= 12,000
    const AiLevel never = [] {
        AiLevel lv = normal();
        lv.stalemateAfterS = 0;
        return lv;
    }();
    REQUIRE(normal().stalemateAfterS == Scalar(600)); // data: 600 s -> tick 12,000
    const auto movesOf = [](const Match& m, std::uint32_t squad, Tick from, Tick to) {
        std::vector<Logged> out;
        for (const auto& l : m.commandsFor(squad))
            if (l.think >= from && l.think < to && l.cmd.type == CommandType::Move) out.push_back(l);
        return out;
    };

    // (a, b) Holder. Points N (100, 400) none, M (400, 350) none (unless withoutM), E (450, 50) player 0.
    struct Holder {
        std::shared_ptr<VictoryConfig> vc; // outlives the World that points at it
        std::unique_ptr<Match> m;
        Tick k = kNever;            // the first think at which N's owner is player 1
        bool evenHoldBefore = true; // every think in [k, 12,000): even, Hold(N)
        bool holdFromK = true;      // every think in [k, kEnd): Hold(N)
        AiStanding standingAtFirst = AiStanding::Even;
        std::optional<AiSquadIntent> s1AtFirst; // squad 1 at the think at 12,020
        std::uint32_t targetAtFirst = UINT32_MAX;
        Vec2 G{}; // squad 1's centroid at the think at 12,020
    };
    const auto holder = [&](bool withoutM, bool threat, const AiLevel& lv) {
        std::vector<VictoryPointConfig> ps = {point("N", {100, 400}, std::nullopt)};
        if (!withoutM) ps.push_back(point("M", {400, 350}, std::nullopt));
        ps.push_back(point("E", {450, 50}, PlayerId(0)));
        Holder r;
        r.vc = std::make_shared<VictoryConfig>(manyTickets(ps));
        r.m = std::make_unique<Match>(
            WorldConfig{.seed = 1, .data = &tables(), .grid = &grid, .victory = r.vc.get()});
        Match& m = *r.m;
        m.world.submit(spawn(0, {480, 20}, kNoUnitType));
        m.world.submit(spawn(1, {100, 100}, unit("edp_rifle_squad")));
        if (threat) m.world.submit(spawn(0, {100, 505}, unit("test_dummy"))); // squad 2, after squad 1
        m.addCommander(1, lv);
        m.step(); // tick 0: the spawns
        if (threat) WorldTestAccess::setHp(m.world, m.world.squads()[2].members[0], 1000000);
        const Commander& c = m.commanders[0];
        while (m.world.tick() < kEnd) {
            const Tick t = m.world.tick();
            const bool think = t % c.thinkTicks() == c.thinkOffset();
            const auto owner = m.world.pointOwnerPlayer(0);
            if (think && r.k == kNever && owner && *owner == 1) r.k = t;
            if (think && t == kFirst) r.G = centroid(m.world, 1);
            m.step();
            if (!think || r.k == kNever) continue;
            const AiSquadIntent* s = intentOf(c, 1);
            const bool hold = s && s->job == AiJob::Hold && s->point == 0;
            r.holdFromK = r.holdFromK && hold;
            if (t < 12000)
                r.evenHoldBefore = r.evenHoldBefore && hold && c.intent().standing == AiStanding::Even;
            if (t == kFirst) {
                r.standingAtFirst = c.intent().standing;
                if (s) r.s1AtFirst = *s;
                if (c.intent().plan.active) r.targetAtFirst = c.intent().plan.target;
            }
        }
        // E is player 0's throughout: no player-1 position comes within 290 m of it (issue #361's note).
        const auto e = m.world.pointOwnerPlayer(withoutM ? 1 : 2);
        CHECK((e && *e == 0));
        return r;
    };

    SUBCASE("(a) the tick-20 think reads behind and goes for N, as T-AI-6") {
        const VictoryConfig vc =
            manyTickets({point("N", {100, 400}, std::nullopt), point("M", {400, 350}, std::nullopt),
                         point("E", {450, 50}, PlayerId(0))});
        Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        m.world.submit(spawn(0, {480, 20}, kNoUnitType));
        m.world.submit(spawn(1, {100, 100}, unit("edp_rifle_squad")));
        m.addCommander(1);
        m.run(20);
        const Vec2 G = centroid(m.world, 1);
        m.run(41);
        const Commander& c = m.commanders[0];
        CHECK(c.intent().standing == AiStanding::Behind);
        CHECK(c.intent().plan.target == 0);
        REQUIRE(m.log.size() == 1);
        CHECK(m.log[0].cmd.tick == 40);
        CHECK(stageMatches(m.log[0].cmd.target, G, {100, 400}));
    }
    SUBCASE("(a, b) even holder until 12,000, then stalemate: the holder goes for M") {
        Holder r = holder(false, false, normal());
        REQUIRE(r.k != kNever);
        CHECK(r.k <= 6000);
        // (a) from k to 11,980: even, Hold(N), no Move.
        CHECK(r.evenHoldBefore);
        CHECK(movesOf(*r.m, 1, r.k, 12000).empty());
        // (b) the think at 12,020: stalemate, Attack, target M, a normal-pace Move to M's stage point at
        // 12,040.
        CHECK(r.standingAtFirst == AiStanding::Stalemate);
        REQUIRE(r.s1AtFirst);
        CHECK(r.s1AtFirst->job == AiJob::Attack);
        CHECK(r.targetAtFirst == 1);
        const auto after = movesOf(*r.m, 1, 12000, kEnd);
        REQUIRE_FALSE(after.empty());
        CHECK(after[0].think == kFirst);
        CHECK(after[0].cmd.tick == kFirst + 20);
        CHECK(after[0].cmd.pace == MovePace::Normal);
        CHECK(stageMatches(after[0].cmd.target, r.G, {400, 350}));
        CHECK(length(after[0].cmd.target - Vec2{100, 400}) >= 104);
    }
    // Isolations: squad 1 keeps Hold(N) and gets no Move from k to 14,000.
    const auto keepsHold = [&](const Holder& r, AiStanding expect) {
        REQUIRE(r.k != kNever);
        CHECK(r.evenHoldBefore);
        CHECK(r.holdFromK);
        CHECK(r.standingAtFirst == expect);
        CHECK(movesOf(*r.m, 1, r.k, kEnd).empty());
    };
    SUBCASE("isolation 1: without M (no neutral point), even, never stalemate") {
        keepsHold(holder(true, false, normal()), AiStanding::Even);
    }
    SUBCASE("isolation 2: stalemate_after_s = 0, never") {
        keepsHold(holder(false, false, never), AiStanding::Even);
    }
    SUBCASE("isolation 3: a threat near N keeps the holder at stalemate") {
        keepsHold(holder(false, true, normal()), AiStanding::Stalemate);
    }

    // (c) Remnant. Points H1 (100, 100) player 1, H2 (100, 400) none, E (400, 400) player 0. Squad 2 has 2 of
    // 8 living (spent, rested, 2 >= press_spent_min_men).
    const VictoryConfig remnantVc =
        manyTickets({point("H1", {100, 100}, PlayerId(1)), point("H2", {100, 400}, std::nullopt),
                     point("E", {400, 400}, PlayerId(0))});
    struct Remnant {
        std::unique_ptr<Match> m;
        Vec2 G{}; // squad 2's centroid at the think at 12,020
        std::uint32_t targetAtFirst = UINT32_MAX;
    };
    const auto remnant = [&](const AiLevel& lv) {
        Remnant r;
        r.m = std::make_unique<Match>(
            WorldConfig{.seed = 1, .data = &tables(), .grid = &grid, .victory = &remnantVc});
        Match& m = *r.m;
        m.world.submit(spawn(0, {480, 20}, kNoUnitType));
        m.world.submit(spawn(1, {100, 100}, unit("edp_rifle_squad")));
        m.world.submit(spawn(1, {100, 230}, unit("edp_rifle_squad")));
        m.addCommander(1, lv);
        m.step(); // tick 0: the spawns. The kills land before the first think (tick 20).
        const auto& members = m.world.squads()[2].members;
        REQUIRE(members.size() == 8);
        for (std::size_t i = 2; i < members.size(); ++i)
            WorldTestAccess::kill(m.world, members[i]);
        m.run(21);
        const Commander& c = m.commanders[0];
        CHECK(c.intent().standing == AiStanding::Even); // 1 against 1, H2 neutral, before 12,000
        const AiSquadIntent *s1 = intentOf(c, 1), *s2 = intentOf(c, 2);
        REQUIRE((s1 && s2));
        CHECK(s1->job == AiJob::Guard);
        CHECK(s1->point == 0);
        CHECK(s2->job == AiJob::Spent);
        const bool on = lv.stalemateAfterS > 0;
        while (m.world.tick() < kEnd) {
            const Tick t = m.world.tick();
            if (t == kFirst) r.G = centroid(m.world, 2);
            m.step();
            if (t != kFirst) continue;
            CHECK(c.intent().standing == (on ? AiStanding::Stalemate : AiStanding::Even));
            const AiSquadIntent* s = intentOf(c, 2);
            REQUIRE(s);
            CHECK(s->job == (on ? AiJob::Attack : AiJob::Spent));
            if (c.intent().plan.active) r.targetAtFirst = c.intent().plan.target;
        }
        return r;
    };
    SUBCASE("(c) a rested remnant rejoins at stalemate and goes for H2") {
        Remnant r = remnant(normal());
        CHECK(r.targetAtFirst == 1); // H2 300 m, E 424.3 m from G
        const auto moves = movesOf(*r.m, 2, 0, kEnd);
        REQUIRE(moves.size() >= 2);
        CHECK(moves[0].cmd.tick == 40);
        CHECK(moves[0].cmd.target == Vec2{100, 100});
        CHECK(moves[1].think == kFirst); // no other Move before the think at 12,020
        CHECK(moves[1].cmd.tick == kFirst + 20);
        CHECK(moves[1].cmd.pace == MovePace::Normal);
        CHECK(stageMatches(moves[1].cmd.target, r.G, {100, 400}));
    }
    SUBCASE("(c) isolation: stalemate_after_s = 0, the only Move is the one at tick 40") {
        Remnant r = remnant(never);
        const auto moves = movesOf(*r.m, 2, 0, kEnd);
        REQUIRE(moves.size() == 1);
        CHECK(moves[0].cmd.tick == 40);
        CHECK(moves[0].cmd.target == Vec2{100, 100});
    }
}

TEST_CASE("ai: T-AI-7 pinned: fall back, except on a point") {
    const GameplayGrid grid = openGrid();
    const std::uint32_t rifle = unit("edp_rifle_squad");
    const auto pin = [](World& w, std::uint32_t squad) {
        for (const auto i : w.squads()[squad].members)
            WorldTestAccess::setSuppression(w, i, 70, SuppressionState::Pinned, 0, Vec2{200, 100});
    };
    SUBCASE("in the open: FallBack at tick 40, then rest") {
        const VictoryConfig vc = points({point("N", {400, 100}, std::nullopt)});
        Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        m.world.submit(spawn(0, {480, 480}, kNoUnitType));
        m.world.submit(spawn(1, {100, 100}, rifle));
        m.addCommander(1);
        m.step(); // tick 0: the spawns
        pin(m.world, 1);
        // No grenades (T-AI-10's "with 0 charges"): since S2 (#208) a rifle squad with smoke throws it first.
        WorldTestAccess::setSmokeCharges(m.world, 1, 0);
        std::optional<Tick> runEnd;
        bool ran = false;
        while (m.world.tick() < 3000) {
            m.step();
            const Squad& s = m.world.squads()[1];
            ran = ran || s.fallingBack;
            if (ran && !runEnd && !s.fallingBack) runEnd = m.world.tick();
        }
        const auto cmds = m.commandsFor(1);
        REQUIRE(!cmds.empty());
        CHECK(cmds[0].cmd.tick == 40);
        CHECK(cmds[0].cmd.type == CommandType::FallBack);
        for (const auto& l : cmds)
            if (l.cmd.tick == 40) CHECK(l.cmd.type == CommandType::FallBack);
        REQUIRE(runEnd);
        for (const auto& l : cmds)
            if (l.cmd.type == CommandType::Move) CHECK(l.cmd.tick >= *runEnd + 300);
        CHECK(std::any_of(cmds.begin(), cmds.end(),
                          [](const Logged& l) { return l.cmd.type == CommandType::Move; }));
    }
    SUBCASE("a guard on its home point stays") {
        const VictoryConfig vc = points({point("N", {400, 100}, PlayerId(1))});
        Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        m.world.submit(spawn(0, {480, 480}, kNoUnitType));
        m.world.submit(spawn(1, {400, 100}, rifle));
        m.addCommander(1);
        m.step();
        pin(m.world, 1);
        m.run(400);
        for (const auto& l : m.log)
            CHECK(l.cmd.type != CommandType::FallBack);
    }
}

TEST_CASE("ai: T-AI-8 Face on arrival") {
    const GameplayGrid grid = openGrid();
    for (const bool enemyHome : {true, false}) {
        CAPTURE(enemyHome);
        const VictoryConfig vc =
            points({point("H", {100, 100}, PlayerId(1)),
                    point("E", {400, 100}, enemyHome ? std::optional<PlayerId>(0) : std::nullopt)});
        Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        m.world.submit(spawn(0, {480, 480}, kNoUnitType));
        m.world.submit(spawn(1, {100, 140}, unit("edp_rifle_squad")));
        m.addCommander(1);
        m.run(4040);
        // Section 5.6: 1 point against 1, or 1 against none (theirs 0), is even.
        CHECK(m.commanders[0].intent().standing == AiStanding::Even);
        const auto cmds = m.commandsFor(1);
        REQUIRE(!cmds.empty());
        CHECK(cmds[0].cmd.tick == 40);
        CHECK(cmds[0].cmd.type == CommandType::Move);
        CHECK(cmds[0].cmd.target == Vec2{100, 100});
        if (enemyHome) {
            REQUIRE(cmds.size() == 2);
            CHECK(cmds[1].cmd.type == CommandType::Face);
            CHECK(cmds[1].cmd.target == Vec2{400, 100});
        } else {
            CHECK(cmds.size() == 1);
        }
    }
}

namespace {

std::vector<Logged> ofType(const std::vector<Logged>& log, CommandType t) {
    std::vector<Logged> out;
    for (const auto& l : log)
        if (l.cmd.type == t) out.push_back(l);
    return out;
}

const AiContact* contactOf(const Commander& c, std::uint32_t squad) {
    for (const auto& k : c.intent().contacts)
        if (k.squad == squad) return &k;
    return nullptr;
}

} // namespace

// T-AI-9 (opponent-ai.md 7, 13): mortar HE at the biggest fresh contact in range, never danger close.
TEST_CASE("ai: T-AI-9 mortar HE") {
    const GameplayGrid grid = openGrid();
    const std::uint32_t rifle = unit("edp_rifle_squad");
    const std::uint32_t mortar = unit("edp_mortar_team");
    // Squad 0 (player 0) at `enemy`, squad 1 the mortar at (100, 100), squad 2 (the observer, if any) at
    // `observer`. Both rifle squads hold fire so nobody dies and nothing moves.
    const auto setUp = [&](Match& m, Vec2 enemy, std::optional<Vec2> observer) {
        m.world.submit(spawn(0, enemy, rifle));
        m.world.submit(spawn(1, {100, 100}, mortar));
        if (observer) m.world.submit(spawn(1, *observer, rifle));
        m.world.submit({.tick = 0,
                        .player = 0,
                        .type = CommandType::SetFireMode,
                        .squad = 0,
                        .fireMode = FireMode::HoldFire});
        if (observer)
            m.world.submit({.tick = 0,
                            .player = 1,
                            .type = CommandType::SetFireMode,
                            .squad = 2,
                            .fireMode = FireMode::HoldFire});
        m.addCommander(1);
    };
    SUBCASE("an observer 200 m from the enemy: FireMission at the contact at tick 40") {
        Match m({.seed = 1, .data = &tables(), .grid = &grid});
        setUp(m, {100, 400}, Vec2{100, 200});
        m.run(21); // the think at tick 20
        const AiContact* c = contactOf(m.commanders[0], 0);
        REQUIRE(c);
        const Vec2 contact = c->pos;
        CHECK(near(contact, centroid(m.world, 0), 5));
        m.run(41);
        const auto fm = ofType(m.commandsFor(1), CommandType::FireMission);
        REQUIRE(!fm.empty());
        CHECK(fm[0].cmd.tick == 40);
        CHECK(fm[0].cmd.target == contact);
        CHECK(m.world.squads()[1].missionActive); // the world accepted it (no OrderDropped)
        // Only the mortar fires; nothing else from the commander to it.
        for (const auto& l : m.commandsFor(1))
            CHECK(l.cmd.type == CommandType::FireMission);
    }
    SUBCASE("the observer 40 m from the contact: danger close, no FireMission") {
        Match m({.seed = 1, .data = &tables(), .grid = &grid});
        setUp(m, {100, 400}, Vec2{100, 360});
        m.run(2000);
        CHECK(contactOf(m.commanders[0], 0)); // seen and in range, but 40 m < 60 + 28 m from own men
        CHECK(ofType(m.commandsFor(1), CommandType::FireMission).empty());
    }
    SUBCASE("a contact inside min_range_m: no FireMission") {
        // (250, 150) is 158 m from the tube (< 200 m) and 158 m from the observer (> 88 m, < 240 m spot).
        Match m({.seed = 1, .data = &tables(), .grid = &grid});
        setUp(m, {250, 150}, Vec2{100, 200});
        m.run(2000);
        CHECK(contactOf(m.commanders[0], 0));
        CHECK(ofType(m.commandsFor(1), CommandType::FireMission).empty());
    }
    SUBCASE("isolation: no observer, nobody sees the enemy, no FireMission") {
        Match m({.seed = 1, .data = &tables(), .grid = &grid});
        setUp(m, {100, 400}, std::nullopt);
        m.run(2000);
        CHECK(m.commanders[0].intent().contacts.empty());
        CHECK(ofType(m.log, CommandType::FireMission).empty());
    }
}

// Mortar smoke (opponent-ai.md 7, #208): at the think the plan goes Stage -> Assault, a smoke mission at the
// contact with the most men within threat_radius_m (150 m) of the target, and no HE that think. Open grid,
// point N at (100, 400); player 1 has a rifle squad at (100, 100) (the attack group, staged 200 m short of N)
// and an edp_mortar_team (mortar_120, which has a smoke.shells row) at (100, 60). Player 0's unarmed 1,000-hp
// dummies are spotted by the rifle squad from its stage point. Not one of the design's numbered tests.
TEST_CASE("ai: mortar smoke at Stage -> Assault") {
    const GameplayGrid grid = openGrid();
    const VictoryConfig vc = points({point("N", {100, 400}, std::nullopt)});
    const std::uint32_t dummy = unit("test_dummy"), dummy4 = unit("test_dummy4");
    constexpr Tick kNever = UINT32_MAX;
    struct Run {
        std::unique_ptr<Match> m;
        Tick assault = kNever;               // the think the plan went to Assault
        std::vector<AiContact> contactsThen; // the commander's contacts after that think
        bool smokeLaunched = false;          // a RoundLaunched event with the smoke shell
        bool tubeIdleThen = false;           // the mortar had no mission running at that think
        std::uint32_t mortar = 0;            // the mortar's squad index (after the enemies and the riflemen)
    };
    // `enemies`: player 0's squads (indices 0..n-1); then player 1's rifle squad (n) and mortar (n + 1).
    // `mortarTick`: the tick the mortar spawns (a late spawn keeps its tube idle until then).
    const auto play = [&](const DataTables& data, std::vector<std::pair<Vec2, std::uint32_t>> enemies,
                          Tick mortarTick = 0) {
        Run r;
        r.mortar = std::uint32_t(enemies.size()) + 1;
        r.m = std::make_unique<Match>(WorldConfig{.seed = 1, .data = &data, .grid = &grid, .victory = &vc});
        for (const auto& [at, type] : enemies)
            r.m->world.submit(spawn(0, at, type));
        r.m->world.submit(spawn(1, {100, 100}, unit("edp_rifle_squad")));
        r.m->world.submit(spawn(1, {100, 60}, unit("edp_mortar_team"), 1, mortarTick));
        // The riflemen hold fire so the dummies live to the assault (the commander sets no fire mode on an
        // Attack squad).
        r.m->world.submit({.tick = 0,
                           .player = 1,
                           .type = CommandType::SetFireMode,
                           .squad = std::uint32_t(enemies.size()),
                           .fireMode = FireMode::HoldFire});
        r.m->addCommander(1);
        while (r.m->world.tick() < 6000) {
            r.m->step();
            const Commander& c = r.m->commanders[0];
            if (r.assault == kNever && c.intent().plan.phase == AiPhase::Assault) {
                r.assault = r.m->world.tick() - 1; // step() ran the think, then the world step
                r.contactsThen = c.intent().contacts;
                // The think's commands run 20 ticks later, so this is the tube's state the think saw.
                r.tubeIdleThen = !r.m->world.squads()[r.mortar].missionActive;
            }
            for (const auto& e : r.m->world.events())
                r.smokeLaunched =
                    r.smokeLaunched || (e.type == CombatEventType::RoundLaunched && e.shell == Shell::Smoke);
        }
        return r;
    };
    const auto smokeMissions = [](const std::vector<Logged>& cmds) {
        std::vector<Logged> out;
        for (const auto& l : cmds)
            if (l.cmd.type == CommandType::FireMission && l.cmd.shell == Shell::Smoke) out.push_back(l);
        return out;
    };

    SUBCASE("smoke at the biggest contact near N, at the assault think only, and no HE that think") {
        // Squad 0 (1 man, 100 m from N) and squad 1 (4 men, 76 m from N): squad 1 has the most men.
        Run r = play(tables(), {{{100, 300}, dummy}, {{130, 330}, dummy4}});
        REQUIRE(r.assault != kNever);
        const auto cmds = r.m->commandsFor(r.mortar);
        const auto smoke = smokeMissions(cmds);
        REQUIRE(smoke.size() == 1);
        CHECK(smoke[0].think == r.assault);
        CHECK(smoke[0].cmd.tick == r.assault + 20); // reaction_s
        // Compare the counts the think saw (men = soldiers spotted, HE may have thinned them).
        const AiContact* small = nullptr;
        const AiContact* biggest = nullptr;
        for (const auto& c : r.contactsThen) {
            if (c.squad == 0) small = &c;
            if (c.squad == 1) biggest = &c;
        }
        REQUIRE(small);
        REQUIRE(biggest);
        CHECK(biggest->men > small->men); // squad 1 wins on men, not on its index
        CHECK(smoke[0].cmd.target == biggest->pos);
        for (const auto& l : cmds) // that think: the smoke mission only
            if (l.think == r.assault) CHECK(l.cmd.shell == Shell::Smoke);
        // The World took it: the mission ran with the smoke shell (it may have replaced a running HE
        // mission).
        CHECK(r.smokeLaunched);
    }
    SUBCASE("an idle tube at the assault think: the smoke mission only, no HE after it") {
        // The first subcase's layout (assault at the think at tick 60) with the mortar spawned at tick 41:
        // after the think at 40, so its first think is the assault think and no HE mission is running. An
        // HE mission sent after the smoke would go out too and replace it (indirect-fire.md 3.1).
        Run r = play(tables(), {{{100, 300}, dummy}, {{130, 330}, dummy4}}, 41);
        REQUIRE(r.assault != kNever);
        REQUIRE(r.tubeIdleThen);
        const auto cmds = r.m->commandsFor(r.mortar);
        const auto smoke = smokeMissions(cmds);
        REQUIRE(smoke.size() == 1);
        CHECK(smoke[0].think == r.assault);
        for (const auto& l : cmds)
            if (l.think == r.assault) CHECK(l.cmd.shell == Shell::Smoke);
        CHECK(r.smokeLaunched);
    }
    SUBCASE("isolation: the only contact is beyond threat_radius_m of N: no smoke") {
        // (260, 300) is 189 m from N; seen from the stage point.
        Run r = play(tables(), {{{260, 300}, dummy4}});
        REQUIRE(r.assault != kNever);
        REQUIRE_FALSE(r.contactsThen.empty());
        CHECK(smokeMissions(r.m->log).empty());
    }
    SUBCASE("isolation: a tube with no smoke.shells row sends no smoke") {
        static const DataTables noShells = [] {
            DataTables t = tables();
            t.combat->smoke.shells.clear();
            return t;
        }();
        Run r = play(noShells, {{{100, 300}, dummy}, {{130, 330}, dummy4}});
        REQUIRE(r.assault != kNever);
        CHECK(smokeMissions(r.m->log).empty());
    }
}

// T-AI-10 (opponent-ai.md 6.2, 7, 13): smoke grenades for pinned squads, vehicle dischargers.
TEST_CASE("ai: T-AI-10 smoke") {
    const GameplayGrid grid = openGrid();
    const std::uint32_t rifle = unit("edp_rifle_squad");
    const auto pin = [](World& w, std::uint32_t squad) {
        for (const auto i : w.squads()[squad].members)
            WorldTestAccess::setSuppression(w, i, 70, SuppressionState::Pinned, 0, Vec2{200, 100});
    };
    SUBCASE("pinned in the open with 2 grenades: Smoke at tick 40, FallBack at tick 80") {
        const VictoryConfig vc = points({point("N", {400, 100}, std::nullopt)});
        Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        m.world.submit(spawn(0, {480, 480}, kNoUnitType));
        m.world.submit(spawn(1, {100, 100}, rifle));
        m.addCommander(1);
        m.step();
        pin(m.world, 1);
        REQUIRE(m.world.squads()[1].smokeCharges == 2);
        m.run(20);
        const Vec2 c = centroid(m.world, 1); // the think at tick 20 reads this
        m.run(100);
        const auto cmds = m.commandsFor(1);
        REQUIRE(cmds.size() == 2);
        CHECK(cmds[0].cmd.tick == 40);
        CHECK(cmds[0].cmd.type == CommandType::Smoke);
        const Vec2 want = c + (Vec2{200, 100} - c) * (Scalar(20) / length(Vec2{200, 100} - c));
        CHECK(near(cmds[0].cmd.target, want, Scalar(0.001)));
        // The design's (120, 100) is worked from the spawn point; the wedge's centroid sits about 10 m behind
        // the leader (13 "Spawn point != G"), so the exact point is 20 m from the measured centroid.
        CHECK(near(cmds[0].cmd.target, {120, 100}, 10));
        CHECK(cmds[1].cmd.tick == 80);
        CHECK(cmds[1].cmd.type == CommandType::FallBack);
        CHECK(m.world.squads()[1].smokeCharges == 1); // the throw was accepted
    }
    SUBCASE("a guard pinned on its home point smokes and stays") {
        const VictoryConfig vc = points({point("N", {400, 100}, PlayerId(1))});
        Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        m.world.submit(spawn(0, {480, 480}, kNoUnitType));
        m.world.submit(spawn(1, {400, 100}, rifle));
        m.addCommander(1);
        m.step();
        pin(m.world, 1);
        m.run(400);
        const auto cmds = m.commandsFor(1);
        REQUIRE(!cmds.empty());
        CHECK(cmds[0].cmd.tick == 40);
        CHECK(cmds[0].cmd.type == CommandType::Smoke);
        CHECK(ofType(cmds, CommandType::FallBack).empty());
    }
    const std::uint32_t mbt = unit("edp_mbt");
    SUBCASE("an MBT whose hp drops between two thinks does not smoke (lead ruling: trigger (b) only)") {
        // The design's T-AI-10 expects Smoke + Move here (7, trigger (a)); the lead ruled on #208 that M1
        // dischargers fire only at a spotted AT soldier within 400 m (PR body). This pins the ruling.
        Match m({.seed = 1, .data = &tables(), .grid = &grid}); // the MBT is the only squad
        m.world.submit(spawn(1, {200, 200}, mbt));
        m.addCommander(1);
        m.run(81); // thinks at 20 and 60
        const Squad& sq = m.world.squads()[0];
        REQUIRE(sq.smokeSource == SmokeSource::Discharger);
        REQUIRE(sq.smokeCharges == 2);
        WorldTestAccess::setHp(m.world, sq.leader, m.world.soldierHp(sq.leader) - 1);
        m.run(400);
        CHECK(m.log.empty());
        CHECK(m.world.squads()[0].smokeCharges == 2);
    }
    // An AT team (player 0, holding fire) 200 m north of an MBT (player 1, the commander's), run to tick 400.
    // Returns the commands to the MBT, its leader's position and T (the nearest spotted AT soldier) at the
    // think at tick 20.
    struct AtRun {
        std::vector<Logged> cmds;
        Vec2 lead{};
        std::optional<Vec2> T;
    };
    const auto atTeam = [&](const AiLevel& level) {
        Match m({.seed = 1, .data = &tables(), .grid = &grid});
        m.world.submit(spawn(0, {200, 400}, unit("adc_at_team")));
        m.world.submit(spawn(1, {200, 200}, mbt));
        m.world.submit({.tick = 0,
                        .player = 0,
                        .type = CommandType::SetFireMode,
                        .squad = 0,
                        .fireMode = FireMode::HoldFire});
        m.addCommander(1, level);
        m.run(20);
        // T: the nearest spotted AT soldier at the think (ties: the lower index).
        AtRun r;
        r.lead = m.world.soldierPosition(m.world.squads()[1].leader);
        Scalar best = 0;
        for (const auto j : m.world.squads()[0].members) {
            if (!m.world.soldierAlive(j) || !m.world.spottedBy(1, j)) continue; // the MBT shoots from tick 0
            const Scalar d = lengthSq(m.world.soldierPosition(j) - r.lead);
            if (!r.T || d < best) {
                r.T = m.world.soldierPosition(j);
                best = d;
            }
        }
        m.run(400);
        r.cmds = m.commandsFor(1);
        return r;
    };
    SUBCASE("an MBT that spots an AT soldier within 400 m: Smoke at it and back off") {
        const AtRun r = atTeam(normal());
        REQUIRE(r.T); // seen by tick 20
        const auto& cmds = r.cmds;
        REQUIRE(cmds.size() >= 2);
        CHECK(cmds[0].cmd.tick == 40);
        CHECK(cmds[0].cmd.type == CommandType::Smoke);
        CHECK(cmds[0].cmd.target == *r.T);
        CHECK(cmds[1].cmd.type == CommandType::Move);
        CHECK(near(cmds[1].cmd.target, r.lead - (*r.T - r.lead) * (Scalar(100) / length(*r.T - r.lead)),
                   Scalar(0.001)));
    }
    // #300: the two numbers come from the level (combat_rules.json ai.levels), not from constants.
    SUBCASE("discharger_at_m 150 and the AT team at 200 m: no Smoke") {
        AiLevel lv = normal();
        lv.dischargerAtM = 150;
        const AtRun r = atTeam(lv);
        REQUIRE(r.T); // seen, but beyond 150 m
        CHECK(length(*r.T - r.lead) > 150);
        CHECK(ofType(r.cmds, CommandType::Smoke).empty());
    }
    SUBCASE("discharger_back_m 50: the Move goal is 50 m from the leader, straight away from T") {
        AiLevel lv = normal();
        lv.dischargerBackM = 50;
        const AtRun r = atTeam(lv);
        REQUIRE(r.T);
        REQUIRE(r.cmds.size() >= 2);
        CHECK(r.cmds[0].cmd.type == CommandType::Smoke);
        CHECK(r.cmds[1].cmd.type == CommandType::Move);
        CHECK(near(r.cmds[1].cmd.target, r.lead - (*r.T - r.lead) * (Scalar(50) / length(*r.T - r.lead)),
                   Scalar(0.001)));
        CHECK(length(r.cmds[1].cmd.target - r.lead) == doctest::Approx(50).epsilon(0.0001));
    }
}

// T-AI-12 (#242, opponent-ai.md 13 and 14): the AI vs AI balance soak. Map 01 demo, commanders on both
// players at level normal, seeds 1-40 (v2, #338; v1 ran 1-20, opponent-ai.md 14.5 says why), up to 36,000
// ticks each (a match stops once it has an outcome). The bounds are the design's and are not loosened to fit
// a change: a failure goes to the design lane (re-measure on 100 seeds, then re-tune stage_m, 14.2). The one
// exception is the lead's ruling on #274 for condition 4 (see its check below). About 26 s in Release on the
// home server (measured on #338; the spec's estimate was 50 s); CI builds and tests Release only, so no
// Debug-only label.
TEST_CASE("ai: T-AI-12 AI vs AI balance soak on map 01 (seeds 1-40)") {
    const VictoryConfig& vc = *map01().scenario.victory;
    std::optional<std::uint32_t> village;
    for (std::uint32_t p = 0; p < vc.points.size(); ++p)
        if (vc.points[p].id == "village") village = p;
    REQUIRE(village);

    constexpr std::uint64_t kSeeds = 40;
    constexpr Tick kLimit = 36000;
    static constexpr const char* kReason[] = {"none", "annihilation", "tickets", "time"};
    std::uint32_t wins[2] = {0, 0}, draws = 0, villageCaptured = 0, unfinished = 0, overShare = 0;
    std::string table;
    for (std::uint64_t seed = 1; seed <= kSeeds; ++seed) {
        CAPTURE(seed);
        // On the heap: a World is large, and forty on the stack in a row are not needed.
        // #821: this soak keeps the pre-#821 ruled formations (5 m ranks, no jitter; testFormations()). With
        // the shipped tight shapes (3 m, arrowhead, jitter) EDP wins 8 of 36 decided here (22 %, floor 35 %);
        // the shipped slice scenario stays at 52.3 % over seeds 1-600 (PR #821). #859 ruled (#873,
        // opponent-ai.md 14.8): the pin stays as this soak's set-up.
        // #816 (fire at men, combat.md 3.6): the same kind of pin. With the shipped rule and cover rows this
        // skirmish is ADC 32 / EDP 8 on these 40 seeds (simcli's demo AI v AI on seeds 1-400: 79.3% ADC, main
        // 64.1%), because ADC's squad is a man larger and slower fights let that edge add up (combat.md
        // 3.7). The cover rows are not the lever (the pre-#816 rows with the new `man_target` give 32 / 8; a
        // set that gives 28 / 12 fails T-MAN-5), so this soak runs with `man_target` off and the pre-#816
        // cover rows, which is main's balance (all 12 reference hashes equal under that data). The rule is
        // tested by T-MAN-1..5 and the slice, the scenario the design bounds at 40-60%, is measured at 50.4%
        // on seeds 1-1,800. #845 ruled (#873, opponent-ai.md 14.8): both pins stay; balance is judged on the
        // slice.
        // #1015 (arcs.md 8 rule 5, Support teams move careful): the same kind of pin again. With the rule
        // this skirmish is ADC 27 / EDP 11 / 2 draws on these 40 seeds (pinned: main's 16 / 22 / 2); simcli's
        // demo AI v AI on seeds 1-400 goes 74.4% -> 78.4% ADC. So this soak runs its Support teams at the old
        // normal pace (`supportCareful` off); the rule is tested by T-ARC-14 and the slice, measured with it
        // at 49.5% on seeds 1-1,800 (arcs.md 9.2). Tracked in #1026 (re-tune the demo or keep the pin).
        // #1323 (height in sight, height-sight.md): the same kind of pin. With the rule this skirmish is
        // ADC 29 / EDP 11 / 0 draws on these 40 seeds (EDP 27.5 %, floor 35 %): the fight crosses the
        // ridge's flanks, and who sees first on its convex slope changes. The pin (`heightSight.enabled`
        // off, in preFireAtMenTables) gives main's play exactly. The rule is tested by T-HLOS-1..9 and its
        // balance is judged on the slice (height-sight.md 9.3; seeds 1-1,800 in the PR body for #1323).
        // Tracked in #1026 with the pins above.
        // #1364 (covered routes, formations.md 14.2): the same kind of pin. With the rule this skirmish is
        // ADC 12 / EDP 28 / 0 draws on these 40 seeds (ADC 30 %, floor 35 %). The pin (no `cover_use`, in
        // preFireAtMenTables) gives main's 18 / 19 / 3, seed for seed. The rule is tested by T-USE-1..3 and
        // its balance is judged on the slice (seeds 1-1,800 in the PR body for #1364). Tracked in #1026 too.
        WorldConfig cfg = map01Config(seed);
        cfg.formations = &testFormations();
        cfg.data = &preFireAtMenTables();
        auto m = std::make_unique<Match>(cfg);
        setUpMap01(*m, {0, 1}, std::nullopt, preSupportCarefulLevel());
        std::vector<std::uint32_t> killsBySquad;
        std::uint32_t kills = 0, villageCaptures = 0, villageChanges = 0;
        while (m->world.tick() < kLimit && m->world.matchOutcome().state == MatchState::Running) {
            m->step();
            for (const auto& e : m->world.events()) {
                if (e.type == CombatEventType::Kill) {
                    const std::uint32_t s = m->world.soldierSquad(e.shooter);
                    if (killsBySquad.size() <= s) killsBySquad.resize(std::size_t(s) + 1, 0);
                    ++killsBySquad[s];
                    ++kills;
                }
                const bool villageEvent = (e.type == CombatEventType::PointCaptured ||
                                           e.type == CombatEventType::PointNeutralised) &&
                                          e.point == *village;
                villageChanges += villageEvent;
                villageCaptures += villageEvent && e.type == CombatEventType::PointCaptured;
            }
        }
        const MatchOutcome& o = m->world.matchOutcome();
        std::uint32_t top = 0, topSquad = 0;
        for (std::uint32_t s = 0; s < killsBySquad.size(); ++s)
            if (killsBySquad[s] > top) {
                top = killsBySquad[s];
                topSquad = s;
            }
        // Condition 4: a squad over 2/3 of the match's kills (integer form of top/kills > 2/3; a match with
        // no kills passes) is counted, and at most two such matches of the 40 are allowed (below).
        if (3 * top > 2 * kills) {
            ++overShare;
            MESSAGE("seed " << seed << ": squad " << topSquad << " has " << top << " of " << kills
                            << " kills");
        }
        unfinished += o.state == MatchState::Running;
        draws += o.state == MatchState::Draw;
        if (o.state == MatchState::Won) ++wins[o.winner == 0 ? 0 : 1];
        villageCaptured += villageCaptures > 0;

        char line[160];
        std::snprintf(line, sizeof line, "\n  seed %2llu: %-7s %-12s tick %5u village changes %u top %u/%u",
                      (unsigned long long)seed,
                      o.state == MatchState::Won    ? (o.winner == 0 ? "ADC" : "EDP")
                      : o.state == MatchState::Draw ? "draw"
                                                    : "running",
                      kReason[std::size_t(o.reason)],
                      o.state == MatchState::Running ? m->world.tick() : o.endTick, villageChanges, top,
                      kills);
        table += line;
    }
    MESSAGE("T-AI-12 (winner, reason, end tick, village owner changes, top squad kills / all kills):"
            << table << "\n  ADC " << wins[0] << ", EDP " << wins[1] << ", draws " << draws
            << "; village captured in " << villageCaptured);
    CHECK(unfinished == 0); // 1. every match has an outcome by tick 36,000
    // 2. each side wins at least 35% of the decided matches (draws left out): integer form of
    // wins / decided >= 7 / 20. A run with no decided match passes. Not loosened by #816: this soak runs
    // with fire at men and the new cover rows off (pinned above; #845, opponent-ai.md 14.8).
    const std::uint32_t decided = wins[0] + wins[1];
    CHECK(20 * wins[0] >= 7 * decided);
    CHECK(20 * wins[1] >= 7 * decided);
    CHECK(villageCaptured >= 16); // 3. the village is captured in at least 16 of 40
    // 4. at most 2 of the 40 matches have a squad over 2/3 of its kills, i.e. one match in 20. Lead ruling
    // on #274 (was: none): with the map 01 props, seed 13 crosses it on a 4-tick AT-vs-MG race (EDP's AT
    // team dies before its shot at ADC's MBT, which then takes 33 of 39 kills), not a systemic shift; the
    // real regressions measured so far (stage_m 150, #208 dischargers variant (a)) each fail 2 or more of 20
    // seeds, so one match in 20 still catches them.
    CHECK(overShare <= 2);
}

// ---- Transport: the AI rides line squads to the stage line (#401, transport.md 12, tests 15 T-AI-TRN)
// ------

namespace {

constexpr Tick kNoTick = UINT32_MAX;

// transport.md 15: open plain (no grid), one neutral point Q, AI player 1.
// - Squad 0: player 0's unarmed generic soldier far away (never spotted; keeps the match running).
// - Squad 1: an edp_apc (8 seats) at (500, 0).
// - Squad 2: an edp_rifle_squad (8 men) at `rider`, by default (500, -40): a 40 m walk, boarded in about 17
// s. The ride_wait_s cases below set the distance and the level explicitly.
struct Ride {
    static constexpr std::uint32_t kCarrier = 1, kRider = 2;
    VictoryConfig vc;
    std::unique_ptr<Match> m;
    Tick mounted = kNoTick, dismounted = kNoTick; // the step (tick) of the rider's event
    std::uint32_t mounts = 0;

    // One Match::step, noting the rider's Mounted / Dismounted.
    void step() {
        const Tick t = m->world.tick();
        m->step();
        for (const auto& e : m->world.events()) {
            if (e.squad != kRider) continue;
            if (e.type == CombatEventType::Mounted) {
                mounted = t;
                ++mounts;
            }
            if (e.type == CombatEventType::Dismounted) dismounted = t;
        }
    }
    void run(Tick until) {
        while (m->world.tick() < until)
            step();
    }
    MountState state() const { return m->world.squadMount(kRider).state; }
    Vec2 carrierPos() const { return m->world.soldierPosition(m->world.squads()[kCarrier].members.front()); }
    std::vector<Logged> sent(std::uint32_t squad, CommandType type) const {
        std::vector<Logged> out;
        for (const auto& l : m->commandsFor(squad))
            if (l.cmd.type == type) out.push_back(l);
        return out;
    }
};

std::unique_ptr<Ride> ride(Vec2 q, Vec2 rider = {500, -40}, const AiLevel& level = normal()) {
    auto r = std::make_unique<Ride>();
    r->vc = points({point("Q", q, std::nullopt)});
    r->m = std::make_unique<Match>(WorldConfig{.seed = 1, .data = &tables(), .victory = &r->vc});
    r->m->world.submit(spawn(0, {3000, 3000}, kNoUnitType));
    r->m->world.submit(spawn(1, {500, 0}, unit("edp_apc")));
    r->m->world.submit(spawn(1, rider, unit("edp_rifle_squad")));
    r->m->addCommander(1, level);
    return r;
}

} // namespace

TEST_CASE("ai: T-AI-TRN-1 the carrier picks up the line squad, rides to its stage goal and lets it out") {
    auto r = ride({500, 700});
    Match& m = *r->m;
    Tick halted = kNoTick, firstMoveThink = kNoTick;
    Vec2 rideGoal{};
    std::optional<Vec2> atDismount;
    std::vector<std::uint8_t> saved; // a snapshot mid-ride (Aboard, carrier driving)
    std::vector<std::uint8_t> savedAi, savedWorld;
    while (m.world.tick() < 6000) {
        const std::size_t before = m.log.size();
        r->step();
        for (std::size_t k = before; k < m.log.size(); ++k) {
            const Logged& l = m.log[k];
            if (l.cmd.squad != Ride::kCarrier) continue;
            if (l.cmd.type == CommandType::Move && firstMoveThink == kNoTick) {
                firstMoveThink = l.think;
                const AiSquadIntent* ri = intentOf(m.commanders[0], Ride::kRider);
                REQUIRE(ri);
                REQUIRE(ri->hasGoal);
                rideGoal = ri->goal; // the rider's stage goal (no point near it: no stand-off)
                CHECK(l.cmd.target == ri->goal);
                CHECK(l.cmd.pace == MovePace::Normal);
            }
            if (l.cmd.type == CommandType::Dismount && !atDismount) atDismount = r->carrierPos();
        }
        const Squad& c = m.world.squads()[Ride::kCarrier];
        if (firstMoveThink != kNoTick && halted == kNoTick && m.world.tick() > firstMoveThink + 21 &&
            !c.moving && !m.world.squadPathPending(Ride::kCarrier))
            halted = m.world.tick();
        if (savedWorld.empty() && r->state() == MountState::Aboard && c.moving) {
            savedWorld = m.world.saveSnapshot();
            savedAi = m.commanders[0].saveSnapshot();
        }
    }
    // First think (tick 20 for player 1): Mount, rider -> carrier, pace fast.
    const auto riderCmds = m.commandsFor(Ride::kRider);
    REQUIRE_FALSE(riderCmds.empty());
    CHECK(riderCmds[0].think == 20);
    CHECK(riderCmds[0].cmd.type == CommandType::Mount);
    CHECK(riderCmds[0].cmd.targetSquad == Ride::kCarrier);
    CHECK(riderCmds[0].cmd.pace == MovePace::Fast);
    REQUIRE(r->mounted != kNoTick);
    // The carrier gets nothing until Mounted; then the ride Move at the first think after it.
    for (const auto& l : m.commandsFor(Ride::kCarrier))
        CHECK(l.think > r->mounted);
    REQUIRE(firstMoveThink != kNoTick);
    CHECK(firstMoveThink < r->mounted + 1 + 40);
    CHECK(length(rideGoal - Vec2{500, -40}) >= 200);
    // Dismount once, to the carrier, at the first think after it halted at the ride goal.
    const auto dismounts = r->sent(Ride::kCarrier, CommandType::Dismount);
    REQUIRE(dismounts.size() == 1);
    REQUIRE(halted != kNoTick);
    CHECK(dismounts[0].think >= halted);
    CHECK(dismounts[0].think < halted + 40);
    REQUIRE(atDismount);
    CHECK(near(*atDismount, rideGoal, normal().reissueM));
    // The rider got nothing between the Mount and Dismounted, then a Move (its stage goal or slot).
    REQUIRE(r->dismounted != kNoTick);
    bool moved = false;
    for (std::size_t k = 1; k < riderCmds.size(); ++k) {
        CHECK(riderCmds[k].think > r->dismounted);
        moved = moved || riderCmds[k].cmd.type == CommandType::Move;
    }
    CHECK(moved);
    // One ride per carrier per match.
    CHECK(r->sent(Ride::kRider, CommandType::Mount).size() == 1);
    CHECK(r->mounts == 1);

    // transport.md 15 T-TRN-12 / T-SLICE: a save taken mid-ride loads and plays on to the same hashes.
    REQUIRE_FALSE(savedWorld.empty());
    auto w2 = World::loadSnapshot(savedWorld, WorldConfig{.seed = 1, .data = &tables(), .victory = &r->vc});
    REQUIRE(w2);
    auto c2 = Commander::loadSnapshot(savedAi, normal());
    REQUIRE(c2);
    while (w2->tick() < 6000) {
        c2->update(*w2);
        w2->step();
    }
    CHECK(w2->stateHash() == m.world.stateHash());
    CHECK(c2->stateHash() == m.commanders[0].stateHash());
}

TEST_CASE("ai: T-AI-TRN-2 a short walk is not worth the ride; ride_max_m 0 turns riding off") {
    SUBCASE("Q at (500, 250): the stage goal is under ride_min_m away, no Mount") {
        auto r = ride({500, 250});
        r->run(1200);
        CHECK(r->sent(Ride::kRider, CommandType::Mount).empty());
        CHECK_FALSE(r->sent(Ride::kRider, CommandType::Move).empty()); // it walks
    }
    SUBCASE("isolation: T-AI-TRN-1's set-up with ride_max_m 0") {
        AiLevel lv = normal();
        lv.rideMaxM = 0;
        auto r = ride({500, 700}, {500, -40}, lv);
        r->run(1200);
        CHECK(r->sent(Ride::kRider, CommandType::Mount).empty());
        CHECK_FALSE(r->sent(Ride::kRider, CommandType::Move).empty());
    }
    SUBCASE("a squad farther than ride_max_m from the carrier walks") {
        // (Walking north it later passes the carrier and may be paired then, as the rule says.)
        auto r = ride({500, 700}, {500, -200});
        r->run(60);
        const auto cmds = r->m->commandsFor(Ride::kRider);
        REQUIRE_FALSE(cmds.empty());
        CHECK(cmds[0].think == 20);
        CHECK(cmds[0].cmd.type == CommandType::Move);
    }
}

TEST_CASE("ai: T-AI-TRN-3 an enemy seen within careful_within_m of the carrier: get out now") {
    auto r = ride({500, 700});
    Match& m = *r->m;
    // Ride until the carrier is driving with the squad aboard, then put an enemy rifle squad (hold fire) 250
    // m east of it.
    r->run(1); // tick 0: the spawns (squads() is empty before)
    while (m.world.tick() < 4000 &&
           !(r->state() == MountState::Aboard && m.world.squads()[Ride::kCarrier].moving))
        r->step();
    REQUIRE(r->state() == MountState::Aboard);
    const Vec2 at = r->carrierPos() + Vec2{250, 0};
    const Tick t = m.world.tick();
    m.world.submit(spawn(0, at, unit("edp_rifle_squad"), 1, t));
    r->step(); // the spawn
    REQUIRE(m.world.squads().size() == 4);
    m.world.submit({.tick = t + 1,
                    .player = 0,
                    .type = CommandType::SetFireMode,
                    .squad = 3,
                    .fireMode = FireMode::HoldFire});
    Tick contact = kNoTick; // the first think that knows a fresh contact within 300 m of the carrier
    while (m.world.tick() < t + 2000 && r->sent(Ride::kCarrier, CommandType::Dismount).empty()) {
        const Tick now = m.world.tick();
        r->step();
        if (contact != kNoTick || now % 40 != 20) continue;
        for (const auto& c : m.commanders[0].intent().contacts)
            if (c.seen == now && length(c.pos - r->carrierPos()) <= normal().carefulWithinM) contact = now;
    }
    const auto d = r->sent(Ride::kCarrier, CommandType::Dismount);
    REQUIRE(d.size() == 1);
    REQUIRE(contact != kNoTick);
    CHECK(d[0].think == contact);
    // It got out short of the ride goal (the stage goal is 200 m from Q, far north).
    CHECK(r->carrierPos().y < 450);
}

TEST_CASE("ai: T-AI-TRN-4 a pinned rider falls back and the pair is released; a pinned squad is not paired") {
    const auto pin = [](World& w) {
        for (const auto i : w.squads()[Ride::kRider].members)
            WorldTestAccess::setSuppression(w, i, 70, SuppressionState::Pinned, 0, Vec2{500, 300});
        WorldTestAccess::setSmokeCharges(w, Ride::kRider, 0); // R2 falls back at once (no smoke first)
    };
    SUBCASE("pinned on the walk") {
        auto r = ride({500, 700});
        Match& m = *r->m;
        r->run(41); // tick 40: the Mount ran
        REQUIRE(r->state() == MountState::Approaching);
        pin(m.world);
        r->run(9000);
        const auto cmds = m.commandsFor(Ride::kRider);
        REQUIRE(cmds.size() >= 2);
        CHECK(cmds[0].cmd.type == CommandType::Mount);
        CHECK(cmds[1].cmd.type == CommandType::FallBack); // R2 at the next think
        CHECK(cmds[1].think == 60);
        // Released at the think after (state None): from then on R4 / R5 run for it again, and it walks.
        CHECK(std::any_of(cmds.begin(), cmds.end(),
                          [](const Logged& l) { return l.cmd.type == CommandType::Move; }));
        CHECK(r->sent(Ride::kRider, CommandType::Mount).size() == 1); // never paired again
        CHECK(r->mounts == 0);
        // The carrier follows 5.5 (waits for the first arrival, then drives to S).
        CHECK_FALSE(r->sent(Ride::kCarrier, CommandType::Move).empty());
    }
    SUBCASE("already pinned at the first think: not paired") {
        auto r = ride({500, 700});
        r->run(20); // the first think is at 20 (suppression decays: pin on the tick before)
        pin(r->m->world);
        r->run(400);
        // R2 falls it back at the first think; no Mount then (once rested it may be paired, as the rule
        // says).
        CHECK(r->m->commandsFor(Ride::kRider).front().cmd.type == CommandType::FallBack);
        for (const auto& l : r->sent(Ride::kRider, CommandType::Mount))
            CHECK(l.think > 20);
    }
}

TEST_CASE("ai: transport.md 12 release after ride_wait_s, immobilised and no-plan dismounts") {
    SUBCASE("ride_wait_s: a squad still Approaching after the wait is released, one inside it boards") {
        // 130 m from the carrier (inside ride_max_m 150): about 60 s on foot at fast pace. Fixture levels
        // with ride_wait_s 30 (released on the walk) and 120 (boards), whatever the data's value.
        AiLevel lv = normal();
        lv.rideWaitS = 30;
        auto r = ride({500, 700}, {500, -130}, lv);
        r->run(3000);
        const auto mounts = r->sent(Ride::kRider, CommandType::Mount);
        REQUIRE(mounts.size() == 1);
        CHECK(r->mounts == 0);
        // #455: the release think (the first at or after pairing + 600 ticks) sends it Stop, which cancels
        // the Mount, and R5 its stage Move.
        const auto stops = r->sent(Ride::kRider, CommandType::Stop);
        REQUIRE(stops.size() == 1);
        CHECK(stops[0].think >= mounts[0].think + 600);
        CHECK(stops[0].think < mounts[0].think + 640);
        bool walked = false;
        for (const auto& l : r->sent(Ride::kRider, CommandType::Move)) {
            CHECK(l.think >= mounts[0].think + 600);
            walked = true;
        }
        CHECK(walked);
        // The same with ride_wait_s 120: it boards and rides.
        lv.rideWaitS = 120;
        auto r2 = ride({500, 700}, {500, -130}, lv);
        r2->run(3000);
        CHECK(r2->mounts == 1);
    }
    SUBCASE("immobilised while boarding: Dismount at the first think it is aboard, never a Move") {
        // Immobilised before its ride Move, so the carrier is not "arrived at its ride goal" (no Move yet):
        // only the immobilised rule gets the squad out.
        auto r = ride({500, 700});
        Match& m = *r->m;
        r->run(1); // tick 0: the spawns (squads() is empty before)
        while (m.world.tick() < 4000 && r->state() != MountState::Boarding)
            r->step();
        REQUIRE(r->state() == MountState::Boarding);
        WorldTestAccess::setVehicleDamage(m.world, m.world.squads()[Ride::kCarrier].members.front(), true,
                                          false, 0);
        while (m.world.tick() < 4000 && r->sent(Ride::kCarrier, CommandType::Dismount).empty())
            r->step();
        REQUIRE(r->mounted != kNoTick);
        const auto d = r->sent(Ride::kCarrier, CommandType::Dismount);
        REQUIRE(d.size() == 1);
        CHECK(d[0].think > r->mounted);
        CHECK(d[0].think <= r->mounted + 40);
        CHECK(r->sent(Ride::kCarrier, CommandType::Move).empty());
    }
    SUBCASE("a rider with men aboard gets no R2: pinned while dismounting, no FallBack") {
        auto r = ride({500, 700});
        Match& m = *r->m;
        r->run(1);
        while (m.world.tick() < 6000 && r->state() != MountState::Dismounting)
            r->step();
        REQUIRE(r->state() == MountState::Dismounting);
        const Tick t = m.world.tick();
        for (const auto i : m.world.squads()[Ride::kRider].members)
            WorldTestAccess::setSuppression(m.world, i, 70, SuppressionState::Pinned, t, Vec2{500, 700});
        while (m.world.tick() < t + 2000 && r->dismounted == kNoTick)
            r->step();
        REQUIRE(r->dismounted != kNoTick);
        REQUIRE(r->dismounted > t + 40); // at least one think saw it pinned with men aboard
        for (const auto& l : m.commandsFor(Ride::kRider))
            if (l.think <= r->dismounted) CHECK(l.cmd.type != CommandType::FallBack);
    }
    SUBCASE("the plan goes to Assault during the ride: Dismount at that think") {
        // A second line squad (3), 200 m from the carrier (not paired), is put on its stage goal at once: it
        // arrives first, and regroup_s later the plan goes to Assault while the rider is still aboard.
        auto r = ride({500, 700});
        Match& m = *r->m;
        constexpr std::uint32_t kWalker = 3;
        m.world.submit(spawn(1, {300, -40}, unit("edp_rifle_squad")));
        r->run(41); // the think at 20 sent the walker its stage Move, which ran at 40
        const AiSquadIntent* wi = intentOf(m.commanders[0], kWalker);
        REQUIRE(wi);
        REQUIRE(wi->hasGoal);
        for (const auto i : m.world.squads()[kWalker].members)
            WorldTestAccess::place(m.world, i, wi->goal);
        Tick assault = kNoTick;
        MountState atAssault = MountState::None;
        while (m.world.tick() < 3000 && assault == kNoTick) {
            const Tick now = m.world.tick();
            const MountState before = r->state();
            r->step();
            if (m.commanders[0].intent().plan.phase == AiPhase::Assault) {
                assault = now;
                atAssault = before;
            }
        }
        REQUIRE(assault != kNoTick);
        REQUIRE(atAssault == MountState::Aboard);
        const auto d = r->sent(Ride::kCarrier, CommandType::Dismount);
        REQUIRE(d.size() == 1);
        CHECK(d[0].think == assault);
    }
    SUBCASE("the rider spent on the walk: released, and the carrier is never paired again") {
        auto r = ride({500, 700});
        Match& m = *r->m;
        r->run(41);
        REQUIRE(r->state() == MountState::Approaching);
        const auto& men = m.world.squads()[Ride::kRider].members;
        for (std::size_t k = 0; k < 6; ++k) // 2 of 8 left: spent (spent_frac 0.34)
            WorldTestAccess::kill(m.world, men[k]);
        r->run(2000);
        // Released at the next think (job Spent): #455's Stop cancels the Mount (it does not board) and the
        // carrier is never paired again.
        const auto stops = r->sent(Ride::kRider, CommandType::Stop);
        REQUIRE(stops.size() == 1);
        CHECK(stops[0].think == 60);
        CHECK(r->sent(Ride::kRider, CommandType::Mount).size() == 1);
        CHECK(r->mounts == 0);
        CHECK(r->state() == MountState::None);
    }
    SUBCASE("#455: a carrier paired while driving is stopped; a stopped one is sent nothing") {
        auto r = ride({500, 700});
        Match& m = *r->m;
        r->run(1);
        // The test plays player 1's hand: drive the carrier north from tick 1 (no AI order yet).
        m.world.submit({.tick = 1,
                        .player = 1,
                        .type = CommandType::Move,
                        .squad = Ride::kCarrier,
                        .target = {500, 400}});
        r->run(20);
        REQUIRE(m.world.soldierSpeed(m.world.squads()[Ride::kCarrier].members.front()) >
                tables().combat->transport.rampMaxSpeedMps);
        r->run(3000);
        const auto stops = r->sent(Ride::kCarrier, CommandType::Stop);
        REQUIRE(stops.size() == 1);
        CHECK(stops[0].think == 20);
        CHECK(r->sent(Ride::kRider, CommandType::Mount).front().think == 20);
        CHECK(r->mounts == 1); // it then boards
        // T-AI-TRN-1's carrier was stopped at pairing: no Stop there (its first order is the ride Move).
    }
}

// --- Engineers (engineers.md 11, 15; #449): R4b, an engineer squad of the attack breaches a held house.

namespace {

// A 512 m open grid with B0 of buildings.md 15 (cells x 50..59, y 50..55), player 1's point T on it (radius
// 20) and player 0's home H far to the north. Player 0 is the AI with one adc_combat_engineers squad (squad
// 0); player 1 is one unarmed 1,000 hp man standing in B0's slot (55, 55) (squad 1; put there by the test
// hook, so nobody has to walk in; squad 2 is a second such man far away, so player 1 outlives the first). The
// level is the shipped one with no home guard and one squad allowed to attack an enemy point, so the
// engineers attack T alone.
struct EngRig {
    GameplayGrid grid;
    std::vector<MapBuilding> buildings;
    VictoryConfig vc;
    std::unique_ptr<Match> m;
    std::uint32_t man = 0; // the soldier in B0
    Tick sent = kNeverTick, placed = kNeverTick, blast = kNeverTick, dropped = kNeverTick;
    Scalar distAtSend = 0;
    AiPhase phaseAtSend = AiPhase::None;

    static constexpr std::uint32_t kEngineers = 0;

    std::vector<Logged> breaches() const {
        std::vector<Logged> out;
        for (const auto& l : m->log)
            if (l.cmd.type == CommandType::Breach) out.push_back(l);
        return out;
    }
    // Steps to `until`; `before` runs ahead of every step.
    template <typename Before> void run(Tick until, Before&& before) {
        while (m->world.tick() < until) {
            before();
            const std::size_t logged = m->log.size();
            const Vec2 c = centroid(m->world, kEngineers);
            m->step();
            for (std::size_t k = logged; k < m->log.size(); ++k)
                if (m->log[k].cmd.type == CommandType::Breach && sent == kNeverTick) {
                    sent = m->log[k].think;
                    distAtSend = length(m->world.soldierPosition(man) - c);
                    phaseAtSend = m->commanders[0].intent().plan.phase;
                }
            const Tick t = m->world.tick() - 1;
            for (const CombatEvent& e : m->world.events()) {
                if (e.type == CombatEventType::ChargePlaced && placed == kNeverTick) placed = t;
                if (e.type == CombatEventType::Impact && blast == kNeverTick &&
                    e.weapon == *tables().weaponIndex("breach_charge"))
                    blast = t;
                if (e.type == CombatEventType::OrderDropped && e.order == CommandType::Breach &&
                    dropped == kNeverTick)
                    dropped = t;
            }
        }
    }
    void run(Tick until) {
        run(until, [] {});
    }
};

// `far`: T is centred on B0's south-west corner (100, 100) and the man holds the north-east slot (59, 55),
// 22 m from it: the house is on the point, he is outside its circle, and so is the ground east of him.
// `stageM` > 0 replaces the level's stage_m. `group`: instead of the opponent commander, a group commander
// (delegation.md) made on tick 1 with the engineers and Take(T).
std::unique_ptr<EngRig> engRig(Scalar breachMaxM, bool moat = false, Scalar reactionS = 0, bool far = false,
                               Scalar stageM = 0, bool group = false) {
    auto g = GameplayGrid::create(256, 256);
    REQUIRE(g);
    auto r = std::make_unique<EngRig>();
    r->buildings.push_back({.id = "b0",
                            .kind = "house",
                            .heightM = 7,
                            .polygon = {{100, 100}, {120, 100}, {120, 112}, {100, 112}}});
    for (const CellXY c : polygonCells(r->buildings[0].polygon, 256))
        g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    if (moat) // water (impassable, see-through) on every cell that touches B0: no wall of it has a free cell
        for (std::uint32_t y = 49; y <= 56; ++y)
            for (std::uint32_t x = 49; x <= 60; ++x)
                if (x == 49 || x == 60 || y == 49 || y == 56) g->setTerrain(x, y, TerrainClass::Water);
    g->rebuildCosts(tables().terrain);
    r->grid = *g;
    r->vc = points({point("H", {110, 400}, PlayerId(0)),
                    point("T", far ? Vec2{100, 100} : Vec2{110, 106}, PlayerId(1))});
    r->vc.tickets = 100000; // no ticket end inside the run
    AiLevel lv = normal();
    REQUIRE(lv.breachMaxM == Scalar(150)); // the shipped value (engineers.md 2.2)
    lv.homeGuardSquads = 0;
    lv.minSquadsEnemyPoint = 1; // one squad may attack T, which the man in B0 holds
    lv.breachMaxM = breachMaxM;
    if (reactionS > 0) lv.reactionS = reactionS;
    if (stageM > 0) lv.stageM = stageM;
    r->m = std::make_unique<Match>(WorldConfig{
        .seed = 1, .data = &tables(), .grid = &r->grid, .victory = &r->vc, .buildings = &r->buildings});
    Match& m = *r->m;
    m.world.submit(spawn(0, {110, 380}, unit("adc_combat_engineers")));
    m.world.submit(spawn(1, {111, 111}, unit("test_dummy")));
    m.world.submit(spawn(1, {480, 20}, unit("test_dummy"))); // far off and unseen: player 1 lives on
    if (!group) m.addCommander(0, lv);
    m.step();
    if (group)
        m.commanders.emplace_back(PlayerId(0), lv, m.world.replay().seed,
                                  AiGroupSpec{.number = 1,
                                              .made = m.world.tick(),
                                              .squads = {EngRig::kEngineers},
                                              .task = AiTask::Take,
                                              .point = 1,
                                              .g0 = centroid(m.world, EngRig::kEngineers)});
    r->man = m.world.squads()[1].members[0];
    WorldTestAccess::takeSlot(m.world, r->man, 0, far ? CellXY{59, 55} : CellXY{55, 55}, 0);
    return r;
}

} // namespace

TEST_CASE("ai: T-AI-ENG-1 in the assault the engineers breach the held house; nothing moves them meanwhile") {
    auto r = engRig(150);
    // The man dies with the blast (hook, on the tick after it), so the house is no longer held: otherwise
    // the squad, with charges left and no back-off after a success, would breach it again at once.
    bool saved = false;
    r->run(9000, [&] {
        if (r->blast != kNeverTick && r->m->world.soldierAlive(r->man))
            WorldTestAccess::kill(r->m->world, r->man);
        // While the Breach is out (breachSent, sentCharges): the commander saves, loads and hashes the same,
        // and that state is in its hash (a commander that never sent one hashes differently below).
        if (!saved && r->sent != kNeverTick && r->m->world.tick() == r->sent + 100) {
            saved = true;
            const Commander& c = r->m->commanders[0];
            const auto bytes = c.saveSnapshot();
            AiLevel lv = normal();
            lv.homeGuardSquads = 0;
            lv.minSquadsEnemyPoint = 1;
            const auto loaded = Commander::loadSnapshot(bytes, lv);
            REQUIRE(loaded);
            CHECK(loaded->stateHash() == c.stateHash());
            CHECK(loaded->saveSnapshot() == bytes);
            // The three memo fields are in the hash: change each in a copy of the commander (the engineers'
            // squad's memo; a commander that never sent a Breach has the defaults) and the hash moves.
            const std::uint32_t sq = EngRig::kEngineers;
            REQUIRE(loaded->stateHash() == c.stateHash());
            {
                auto d = *loaded;
                CommanderTestAccess::setBreachSent(d, sq, false);
                CHECK(d.stateHash() != c.stateHash());
            }
            {
                auto d = *loaded;
                CommanderTestAccess::setSentCharges(d, sq, 2);
                CHECK(d.stateHash() != c.stateHash());
            }
            {
                auto d = *loaded;
                CommanderTestAccess::setNoBreachUntil(d, sq, 12345);
                CHECK(d.stateHash() != c.stateHash());
            }
            lv.breachMaxM = 0; // another level: refused
            CHECK_FALSE(Commander::loadSnapshot(bytes, lv));
        }
    });
    CHECK(saved);
    REQUIRE(r->sent != kNeverTick);
    const auto sent = r->breaches();
    REQUIRE(!sent.empty());
    CHECK(sent[0].cmd.squad == EngRig::kEngineers);
    CHECK(sent[0].cmd.target == Vec2{111, 111}); // the centre of his cell (55, 55)
    CHECK(sent[0].cmd.pace == MovePace::Normal);
    CHECK(r->phaseAtSend == AiPhase::Assault);
    CHECK(r->distAtSend <= Scalar(150));
    REQUIRE(r->placed != kNeverTick);
    REQUIRE(r->blast == r->placed + 300);
    CHECK(r->dropped == kNeverTick);
    // From the Breach's think until the blast the commander sends the squad nothing; at the first think after
    // the blast, R5's Move.
    const Tick think = r->m->commanders[0].thinkTicks();
    bool movedAfter = false;
    for (const auto& l : r->m->commandsFor(EngRig::kEngineers)) {
        if (l.think > r->sent && l.think <= r->blast)
            FAIL("a command at think " << l.think << " during the breach");
        if (l.think > r->blast && !movedAfter) {
            movedAfter = true;
            CHECK(l.cmd.type == CommandType::Move);
            CHECK(l.think <= r->blast + think);
        }
    }
    CHECK(movedAfter);
    CHECK(r->m->world.buildingDamage(0) >= 30);

    SUBCASE("breach_max_m 30: the Breach waits until the man is within 30 m") {
        auto close = engRig(30);
        close->run(9000);
        REQUIRE(close->sent != kNeverTick);
        CHECK(close->distAtSend <= Scalar(30));
        CHECK(close->sent > r->sent);
    }
    SUBCASE("a reaction longer than a think: the commander waits for its Breach to run before it reads") {
        // reaction_s 3 (60 ticks) against think_s 2 (40): at the think after the one that sent the Breach,
        // the order has not run yet. Reading the squad then would book a failure and send R5's Move after it.
        auto slow = engRig(150, false, 3);
        slow->run(9000, [&] {
            if (slow->blast != kNeverTick && slow->m->world.soldierAlive(slow->man))
                WorldTestAccess::kill(slow->m->world, slow->man);
        });
        REQUIRE(slow->sent != kNeverTick);
        REQUIRE(slow->blast != kNeverTick);
        CHECK(slow->dropped == kNeverTick);
        CHECK(slow->breaches().size() == 1);
        for (const auto& l : slow->m->commandsFor(EngRig::kEngineers))
            if (l.think > slow->sent && l.think <= slow->blast)
                FAIL("a command at think " << l.think << " during the breach");
    }
    SUBCASE("staging within sight and reach of the house: still no Breach before the assault") {
        // stage_m 60: the man is spotted and inside breach_max_m while the squad walks to its stage point.
        auto near = engRig(150, false, 0, false, 60);
        Tick spotted = kNeverTick;
        bool thoughtInStage = false; // a full think passed with him spotted, in reach, and the plan in Stage
        near->run(9000, [&] {
            const World& w = near->m->world;
            if (spotted == kNeverTick && w.spottedBy(0, near->man) &&
                length(w.soldierPosition(near->man) - centroid(w, EngRig::kEngineers)) <= Scalar(150))
                spotted = w.tick();
            if (spotted != kNeverTick && w.tick() > spotted + near->m->commanders[0].thinkTicks() &&
                near->sent == kNeverTick && near->m->commanders[0].intent().plan.phase == AiPhase::Stage)
                thoughtInStage = true;
        });
        REQUIRE(near->sent != kNeverTick);
        REQUIRE(spotted != kNeverTick);
        CHECK(near->phaseAtSend == AiPhase::Assault);
        CHECK(thoughtInStage);
    }
    SUBCASE("a group commander (the player's own squads) never spends the player's charges") {
        // The same squad under Take(T): the same plan and assault, the man spotted and in reach, no Breach.
        auto own = engRig(150, false, 0, false, 0, true);
        bool assault = false, inReach = false;
        own->run(9000, [&] {
            const World& w = own->m->world;
            assault = assault || own->m->commanders[0].intent().plan.phase == AiPhase::Assault;
            inReach = inReach ||
                      (assault && w.spottedBy(0, own->man) &&
                       length(w.soldierPosition(own->man) - centroid(w, EngRig::kEngineers)) <= Scalar(150));
        });
        CHECK(assault);
        CHECK(inReach);
        CHECK(own->breaches().empty());
        CHECK(own->m->world.squadCharges(EngRig::kEngineers) == 3);
    }
    SUBCASE("breach_max_m 0: the AI never breaches") {
        auto off = engRig(0);
        off->run(9000);
        CHECK(off->breaches().empty());
        CHECK(off->m->world.squadCharges(EngRig::kEngineers) == 3);
    }
}

TEST_CASE("ai: T-AI-ENG-2 no friendly fire, and a failed breach is not tried again for regroup_s") {
    SUBCASE("a soldier of ours within outer_m of the target soldier: no Breach") {
        // A second squad of ours (one man of a support team, so it goes with the attack) held at `at` (the
        // commander orders him about; the hook puts him back every tick), east of the man in the house at
        // (119, 111) and outside T's circle (a squad standing on the point would hold it and there would be
        // no assault). 6 m from him is inside breach.outer_m (8): no Breach. The control, 12 m away, is
        // outside it: the Breach goes out.
        const auto breachesWithFriendAt = [](Vec2 at) {
            auto r = engRig(150, false, 0, true);
            Match& m = *r->m;
            m.world.submit(spawn(0, at, unit("test_team1"), 1, m.world.tick()));
            m.step();
            const std::uint32_t friendly = m.world.squads()[3].members[0];
            r->run(9000, [&] { WorldTestAccess::place(m.world, friendly, at); });
            return r->breaches().size();
        };
        CHECK(breachesWithFriendAt({125, 111}) == 0);
        CHECK(breachesWithFriendAt({131, 111}) >= 1);
    }
    SUBCASE("no free cell at any wall (refused): one Breach, OrderDropped, then none for 30 s") {
        auto r = engRig(150, true);
        r->run(12000);
        const auto sent = r->breaches();
        REQUIRE(sent.size() >= 2); // it does try again, later
        REQUIRE(r->dropped != kNeverTick);
        CHECK(r->dropped >= sent[0].cmd.tick);
        CHECK(r->placed == kNeverTick);
        const Tick regroup = 600; // regroup_s 30
        for (std::size_t k = 1; k < sent.size(); ++k) {
            CAPTURE(k);
            CHECK(sent[k].think >= sent[k - 1].think + regroup);
        }
        CHECK(r->m->world.squadCharges(EngRig::kEngineers) == 3);
    }
}

namespace {

// opponent-ai.md 13, "Garrisons" (#1061): "B at (x0, y0)-(x1, y1)" is one map building, kind house, height 7
// m, the axis-aligned rectangle with those corners, its cells Building and the grid's costs rebuilt
// (T-AI-ENG-1's rig), with combat rules and constructions as shipped: 60 cells (x 50..59, 6 rows), 28 facade
// cells, 2 floors, capacity 20. Slot cells and rule 6's k come from docs/research/50-ai-garrison-oracle.py.
// The commander is player 1 (thinks on 20 + 40k); the squad under test is squad 1. Tickets are 100,000
// (manyTickets): no run ends on tickets.
struct GRect {
    std::int32_t x0, y0, x1, y1;
};
constexpr GRect kBehindH{100, 92, 120, 104};    // T-AI-17 (a): behind H, its row 51 faces E
constexpr GRect kBetweenHE{100, 136, 120, 148}; // T-AI-17 (b): between H and E
constexpr GRect kFar{100, 200, 120, 212};       // T-AI-17 (c): 91 m from H, out of reach
constexpr GRect kPastH{100, 124, 120, 136};     // T-AI-21's B2: 4 m past H's centre toward E

struct GRig {
    GameplayGrid grid;
    std::vector<MapBuilding> buildings;
    VictoryConfig vc;
    std::unique_ptr<Match> m;
    std::uint32_t squad = 1;       // the squad whose garrison events are recorded
    std::vector<Tick> entered;     // ticks of its GarrisonEntered events
    std::vector<Tick> exited;      // ...and GarrisonExited
    Tick firstInside = kNeverTick; // the first think tick at which it is Entering or Garrisoned

    bool think() const { return m->world.tick() % 40 == 20; }
    // Steps to `until`; `before` runs ahead of every step (between steps: hooks act on the next tick).
    template <typename F> void run(Tick until, F&& before) {
        while (m->world.tick() < until) {
            before();
            if (think() && firstInside == kNeverTick && squad < m->world.squads().size()) {
                const GarrisonState g = m->world.squads()[squad].garrisonState;
                if (g == GarrisonState::Entering || g == GarrisonState::Garrisoned)
                    firstInside = m->world.tick();
            }
            m->step();
            const Tick t = m->world.tick() - 1;
            for (const CombatEvent& e : m->world.events()) {
                if (e.squad != squad) continue;
                if (e.type == CombatEventType::GarrisonEntered) entered.push_back(t);
                if (e.type == CombatEventType::GarrisonExited) exited.push_back(t);
            }
        }
    }
    void run(Tick until) {
        run(until, [] {});
    }
    std::vector<Logged> of(CommandType type) const {
        std::vector<Logged> out;
        for (const auto& l : m->commandsFor(squad))
            if (l.cmd.type == type) out.push_back(l);
        return out;
    }
};

std::unique_ptr<GRig> gRig(const std::vector<GRect>& houses, std::vector<VictoryPointConfig> pts) {
    auto g = GameplayGrid::create(256, 256);
    REQUIRE(g);
    auto r = std::make_unique<GRig>();
    for (std::size_t k = 0; k < houses.size(); ++k) {
        const GRect& h = houses[k];
        r->buildings.push_back({.id = "b" + std::to_string(k),
                                .kind = "house",
                                .heightM = 7,
                                .polygon = {{h.x0, h.y0}, {h.x1, h.y0}, {h.x1, h.y1}, {h.x0, h.y1}}});
        for (const CellXY c : polygonCells(r->buildings.back().polygon, 256))
            g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    }
    g->rebuildCosts(tables().terrain);
    r->grid = *g;
    r->vc = manyTickets(std::move(pts));
    r->m = std::make_unique<Match>(WorldConfig{
        .seed = 1, .data = &tables(), .grid = &r->grid, .victory = &r->vc, .buildings = &r->buildings});
    return r;
}

// T-AI-17's world: points H (110, 120) r 20 (player 1) and E (110, 400) r 20 (player 0); squad 0 a generic
// 1-soldier squad of player 0 at (480, 20) (368 m or more from H and every cell of B: never seen), squad 1 a
// `unitId` squad of player 1 at (150, 120). No contact all run, so T = E's centre, Tc = (55, 200).
std::unique_ptr<GRig> holderRig(const std::vector<GRect>& houses, const char* unitId = "edp_rifle_squad",
                                const AiLevel& level = normal()) {
    auto r = gRig(houses, {point("H", {110, 120}, PlayerId(1)), point("E", {110, 400}, PlayerId(0))});
    r->m->world.submit(spawn(0, {480, 20}, kNoUnitType));
    r->m->world.submit(spawn(1, {150, 120}, unit(unitId)));
    r->m->addCommander(1, level);
    return r;
}

// The first think of player 1 at or after tick t.
Tick thinkAtOrAfter(Tick t) {
    return t <= 20 ? 20 : 20 + (t - 20 + 39) / 40 * 40;
}

// The 8 slots (cell, floor) squad `s`'s living men hold, sorted.
std::vector<std::tuple<std::int32_t, std::int32_t, std::int32_t>> slotsOf(const World& w, std::uint32_t s) {
    std::vector<std::tuple<std::int32_t, std::int32_t, std::int32_t>> out;
    for (const auto m : w.squads()[s].members)
        if (w.soldierAlive(m))
            if (const auto slot = w.soldierSlot(m)) out.emplace_back(slot->cell.x, slot->cell.y, slot->floor);
    std::sort(out.begin(), out.end());
    return out;
}

// T-AI-17 (b)-(e) and the isolations: a Move to exactly H's centre at think 20 (running at 40) and no
// Garrison up to `until`.
void expectNoGarrison(GRig& r, Tick until) {
    r.run(until);
    const auto cmds = r.m->commandsFor(1);
    REQUIRE_FALSE(cmds.empty());
    CHECK(cmds[0].think == 20);
    CHECK(cmds[0].cmd.tick == 40);
    CHECK(cmds[0].cmd.type == CommandType::Move);
    CHECK(cmds[0].cmd.target == Vec2{110, 120});
    CHECK(r.of(CommandType::Garrison).empty());
    CHECK(r.entered.empty());
    const AiSquadIntent* s = intentOf(r.m->commanders[0], 1);
    REQUIRE(s);
    CHECK(s->building == kNoBuilding);
}

// T-AI-17 (a)'s Garrison at think 20 to `target` (the chosen building's first cell), the entry by 1,200, the
// one Face at the recorded T (E's centre) at the first think the squad is inside, and nothing else up to
// `until`, with intent() showing Guard(H) and `building`.
void expectGarrisonAndStay(GRig& r, Vec2 target, std::uint32_t building, Tick until) {
    r.run(until);
    const auto cmds = r.m->commandsFor(1);
    REQUIRE(cmds.size() == 2);
    CHECK(cmds[0].think == 20);
    CHECK(cmds[0].cmd.tick == 40);
    CHECK(cmds[0].cmd.type == CommandType::Garrison);
    CHECK(cmds[0].cmd.target == target);
    CHECK(cmds[0].cmd.pace == MovePace::Normal);
    REQUIRE_FALSE(r.entered.empty());
    CHECK(r.entered.front() <= 1200);
    REQUIRE(r.firstInside != kNeverTick);
    CHECK(cmds[1].think == r.firstInside);
    CHECK(cmds[1].cmd.type == CommandType::Face);
    CHECK(cmds[1].cmd.target == Vec2{110, 400});
    CHECK(r.exited.empty());
    const AiSquadIntent* s = intentOf(r.m->commanders[0], 1);
    REQUIRE(s);
    CHECK(s->job == AiJob::Guard);
    CHECK(s->point == 0);
    CHECK(s->building == building);
}

} // namespace

TEST_CASE("ai: T-AI-17 a holder garrisons a building behind its point, not one in front or out of reach") {
    SUBCASE("(a) B behind H: Garrison at think 20, in by 1,200 at the oracle's slots, one Face at T, then "
            "nothing; T-AI-18's isolation: still nothing at 12,000") {
        auto r = holderRig({kBehindH});
        r->run(1200);
        REQUIRE(r->m->world.squadGarrison(1).state == GarrisonState::Garrisoned);
        // The oracle's first 8 slots against Tc = (55, 200): (55, 51), (54, 51), (56, 51) on floors 1 and 0,
        // (53, 51) and (57, 51) on floor 1, all within 20 m of H.
        using S = std::tuple<std::int32_t, std::int32_t, std::int32_t>;
        std::vector<S> want = {{55, 51, 1}, {55, 51, 0}, {54, 51, 1}, {54, 51, 0},
                               {56, 51, 1}, {56, 51, 0}, {53, 51, 1}, {57, 51, 1}};
        std::sort(want.begin(), want.end());
        CHECK(slotsOf(r->m->world, 1) == want);
        for (const auto& [x, y, f] : want)
            CHECK(length(GameplayGrid::cellCentre(std::uint32_t(x), std::uint32_t(y)) - Vec2{110, 120}) <=
                  20);
        // The record is saved and hashed (snapshot version 32): a loaded commander hashes and saves the same,
        // and each field of the record, changed in a copy, moves the hash.
        const Commander& c = r->m->commanders[0];
        const auto bytes = c.saveSnapshot();
        const auto loaded = Commander::loadSnapshot(bytes, normal());
        REQUIRE(loaded);
        CHECK(loaded->stateHash() == c.stateHash());
        CHECK(loaded->saveSnapshot() == bytes);
        REQUIRE(intentOf(*loaded, 1));
        CHECK(intentOf(*loaded, 1)->building == 0);
        for (const auto& change : std::vector<void (*)(Commander&)>{
                 [](Commander& d) { CommanderTestAccess::setGarrisonBuilding(d, 1, 1); },
                 [](Commander& d) { CommanderTestAccess::setGarrisonPoint(d, 1, 1); },
                 [](Commander& d) { CommanderTestAccess::setGarrisonT(d, 1, {110, 401}); },
                 [](Commander& d) { CommanderTestAccess::setGarrisonEntered(d, 1, false); },
                 [](Commander& d) { CommanderTestAccess::setGarrisonFaced(d, 1, false); },
                 [](Commander& d) { CommanderTestAccess::setNoGarrisonUntil(d, 1, 12345); }}) {
            Commander d = *loaded;
            change(d);
            CHECK(d.stateHash() != c.stateHash());
            const auto back = Commander::loadSnapshot(d.saveSnapshot(), normal());
            REQUIRE(back);
            CHECK(back->stateHash() == d.stateHash());
        }
        // A record that is neither whole nor empty is refused on load.
        for (const auto& broken : std::vector<void (*)(Commander&)>{
                 [](Commander& d) { CommanderTestAccess::setGarrisonBuilding(d, 1, kNoBuilding); },
                 [](Commander& d) { CommanderTestAccess::setGarrisonPoint(d, 1, kNoPoint); },
                 [](Commander& d) {
                     CommanderTestAccess::setGarrisonBuilding(d, 1, kNoBuilding);
                     CommanderTestAccess::setGarrisonPoint(d, 1, kNoPoint);
                     CommanderTestAccess::setGarrisonFaced(d, 1, false);
                 },
                 [](Commander& d) {
                     CommanderTestAccess::setGarrisonBuilding(d, 1, kNoBuilding);
                     CommanderTestAccess::setGarrisonPoint(d, 1, kNoPoint);
                     CommanderTestAccess::setGarrisonEntered(d, 1, false);
                 },
                 [](Commander& d) { CommanderTestAccess::setGarrisonBuilding(d, 0, 0); }}) {
            Commander d = *loaded;
            broken(d);
            CHECK_FALSE(Commander::loadSnapshot(d.saveSnapshot(), normal()));
        }
        {
            Commander d = *loaded; // the whole record cleared loads
            CommanderTestAccess::setGarrisonBuilding(d, 1, kNoBuilding);
            CommanderTestAccess::setGarrisonPoint(d, 1, kNoPoint);
            CommanderTestAccess::setGarrisonEntered(d, 1, false);
            CommanderTestAccess::setGarrisonFaced(d, 1, false);
            CHECK(Commander::loadSnapshot(d.saveSnapshot(), normal()));
        }
        expectGarrisonAndStay(*r, {101, 93}, 0, 12000);
    }
    SUBCASE("(b) B between H and E: k = 0, a Move to H's centre, no Garrison") {
        auto r = holderRig({kBetweenHE});
        expectNoGarrison(*r, 4000);
    }
    SUBCASE("(c) B out of reach (91 m): as (b)") {
        auto r = holderRig({kFar});
        expectNoGarrison(*r, 4000);
    }
    SUBCASE("(d) an engineer squad (role not in garrison_roles): as (b)") {
        auto r = holderRig({kBehindH}, "edp_engineers");
        expectNoGarrison(*r, 4000);
    }
    SUBCASE("(e) garrison_roles []: as (b)") {
        AiLevel lv = normal();
        lv.garrisonRoles.clear();
        auto r = holderRig({kBehindH}, "edp_rifle_squad", lv);
        expectNoGarrison(*r, 4000);
    }
    SUBCASE("(not in the design's list) rule 1: a house too small for the squad (capacity 6 < 8): as (b)") {
        auto r = holderRig({{104, 96, 114, 104}});
        REQUIRE(r->m->world.buildingCapacity(0) < 8);
        REQUIRE_FALSE(r->m->world.buildingInfo(0).doors.empty());
        expectNoGarrison(*r, 4000);
    }
    SUBCASE("(not in the design's list) rule 5: an enemy soldier spotted on a cell of B: no Garrison") {
        auto r = holderRig({kBehindH});
        World& w = r->m->world;
        r->run(1);
        const std::uint32_t foe = w.squads()[0].members[0];
        WorldTestAccess::place(w, foe, {110, 98});
        WorldTestAccess::setHp(w, foe, 1000000);
        REQUIRE(w.buildingAt(cellOf(Vec2{110, 98})) == std::optional<std::uint32_t>(0));
        r->run(400, [&] { WorldTestAccess::forceSpotted(w, PlayerId(1), foe); });
        CHECK_FALSE(r->m->commandsFor(1).empty());
        CHECK(r->of(CommandType::Garrison).empty());
    }
    SUBCASE("(not in the design's list) rule 6 with a fallen half: the half on H's side fell, k < need") {
        // garrison_leave_state 4 lets a state-3 building be chosen; its slots then skip the facade cells of
        // the half that fell (World::buildSlotOrder). B's south half faces H; the north wall is beyond 20 m.
        AiLevel lv = normal();
        lv.garrisonLeaveState = 4;
        auto r = holderRig({kBehindH}, "edp_rifle_squad", lv);
        World& w = r->m->world;
        r->run(1);
        const BuildingInfo& info = w.buildingInfo(0);
        REQUIRE_FALSE(info.facadeHalf.empty());
        std::uint8_t south = 0; // the half of B's southernmost facade cell (the side facing H)
        std::int32_t maxY = -1;
        for (std::size_t k = 0; k < info.facade.size(); ++k)
            if (info.facade[k].y > maxY) {
                maxY = info.facade[k].y;
                south = info.facadeHalf[k];
            }
        REQUIRE(south != 0);
        WorldTestAccess::setFallenHalf(w, 0, south);
        expectNoGarrison(*r, 4000);
    }
    SUBCASE(
        "(not in the design's list) pinned inside B: no Smoke (the World refuses it there), no FallBack") {
        auto r = holderRig({kBehindH});
        World& w = r->m->world;
        r->run(1200);
        REQUIRE(w.squadGarrison(1).state == GarrisonState::Garrisoned);
        REQUIRE(w.squads()[1].smokeCharges > 0);
        const std::size_t before = r->m->commandsFor(1).size();
        REQUIRE(before == 2); // the Garrison and the Face
        r->run(2000, [&] {
            for (const auto i : w.squads()[1].members)
                if (w.soldierAlive(i))
                    WorldTestAccess::setSuppression(w, i, 70, SuppressionState::Pinned, w.tick(),
                                                    Vec2{110, 300});
        });
        CHECK(r->m->commandsFor(1).size() == before);
        CHECK(r->exited.empty());
    }
    SUBCASE(
        "(not in the design's list) pinned inside B with its men outside the point's circle: still stays") {
        // R2's "inside" alone keeps it: after the entry H's radius is cut to 10 m (a test device: the men's
        // slots, about 17 m from H's centre, are then outside the circle), and the men are held pinned.
        auto r = holderRig({kBehindH});
        World& w = r->m->world;
        r->run(1200);
        REQUIRE(w.squadGarrison(1).state == GarrisonState::Garrisoned);
        r->vc.points[0].radius = 10;
        REQUIRE(length(centroid(w, 1) - Vec2{110, 120}) > 10);
        const std::size_t before = r->m->commandsFor(1).size();
        r->run(2000, [&] {
            for (const auto i : w.squads()[1].members)
                if (w.soldierAlive(i))
                    WorldTestAccess::setSuppression(w, i, 70, SuppressionState::Pinned, w.tick(),
                                                    Vec2{110, 300});
        });
        CHECK(r->m->commandsFor(1).size() == before);
        CHECK(r->exited.empty());
    }
    SUBCASE(
        "(not in the design's list) a reaction longer than a think: no booking before the Garrison runs") {
        // reaction_s 3 (60 ticks) against think_s 2 (40): at think 60 the Garrison sent at 20 has not run.
        // Reading the squad then would book a refusal and send R5's Move.
        AiLevel lv = normal();
        lv.reactionS = 3;
        auto r = holderRig({kBehindH}, "edp_rifle_squad", lv);
        r->run(4000);
        const auto cmds = r->m->commandsFor(1);
        REQUIRE(cmds.size() == 2);
        CHECK(cmds[0].think == 20);
        CHECK(cmds[0].cmd.tick == 80);
        CHECK(cmds[0].cmd.type == CommandType::Garrison);
        CHECK(cmds[1].cmd.type == CommandType::Face);
        CHECK_FALSE(r->entered.empty());
    }
    SUBCASE("(not in the design's list) T: a fresh contact before a nearer remembered one") {
        // The commander starts at tick 401 (first think 420). Squad 0 is remembered at (110, 200), 80 m from
        // H, last seen at tick 100 (past fresh_s, within contact_memory_s); squad 2, a soldier of player 0 at
        // (300, 420), is spotted. T is squad 2's position: the Face after the entry goes there.
        auto r = gRig({kBehindH}, {point("H", {110, 120}, PlayerId(1)), point("E", {110, 400}, PlayerId(0))});
        Match& m = *r->m;
        m.world.submit(spawn(0, {480, 20}, kNoUnitType));
        m.world.submit(spawn(1, {150, 120}, unit("edp_rifle_squad")));
        m.world.submit(spawn(0, {300, 420}, kNoUnitType)); // squad 2
        const auto spot = [&] { // spotted for good, and never killed by squad 1's fire
            if (m.world.squads().size() < 3) return;
            const std::uint32_t foe = m.world.squads()[2].members[0];
            WorldTestAccess::forceSpotted(m.world, PlayerId(1), foe);
            if (m.world.tick() == 1) WorldTestAccess::setHp(m.world, foe, 1000000);
        };
        r->run(401, spot);
        m.addCommander(1);
        CommanderTestAccess::putContact(
            m.commanders[0], {.squad = 0, .pos = {110, 200}, .men = 1, .vehicle = false, .seen = 100});
        r->run(421, spot);
        const AiContact* fresh = contactOf(m.commanders[0], 2); // as of the think at 420
        REQUIRE(fresh);
        const Vec2 T = fresh->pos;
        CHECK(length(T - Vec2{110, 200}) > 100); // nowhere near the remembered one
        r->run(3000, spot);
        const auto cmds = m.commandsFor(1);
        REQUIRE(cmds.size() >= 2);
        CHECK(cmds[0].think == 420);
        CHECK(cmds[0].cmd.type == CommandType::Garrison);
        REQUIRE_FALSE(r->entered.empty());
        CHECK(cmds[1].cmd.type == CommandType::Face);
        CHECK(cmds[1].cmd.target == T);
    }
    SUBCASE("a group commander never garrisons (delegation.md 4.2; Hold(H) of the same squad)") {
        auto r = gRig({kBehindH}, {point("H", {110, 120}, PlayerId(1)), point("E", {110, 400}, PlayerId(0))});
        Match& m = *r->m;
        m.world.submit(spawn(0, {480, 20}, kNoUnitType));
        m.world.submit(spawn(1, {150, 120}, unit("edp_rifle_squad")));
        m.step();
        m.commanders.emplace_back(PlayerId(1), normal(), m.world.replay().seed,
                                  AiGroupSpec{.number = 1,
                                              .made = m.world.tick(),
                                              .squads = {1},
                                              .task = AiTask::Hold,
                                              .point = 0,
                                              .g0 = centroid(m.world, 1)});
        r->run(4000);
        CHECK_FALSE(m.commandsFor(1).empty());
        CHECK(r->of(CommandType::Garrison).empty());
        CHECK(r->entered.empty());
    }
}

TEST_CASE("ai: T-AI-18 driven out by fire at stage 2, back into the burnt shell when the fire is out") {
    auto r = holderRig({kBehindH});
    World& w = r->m->world;
    r->run(2000);
    REQUIRE(w.squadGarrison(1).state == GarrisonState::Garrisoned);
    const std::size_t before = r->m->commandsFor(1).size();
    REQUIRE(before == 2); // T-AI-17 (a)'s Garrison and Face
    WorldTestAccess::addFirePoints(w, 0, 60);
    Tick stage2 = kNeverTick, stage4 = kNeverTick;
    bool checkedShell = false;
    r->run(11700, [&] {
        const std::int32_t stage = w.buildingFireStage(0);
        if (stage >= 2 && stage2 == kNeverTick) stage2 = w.tick();
        if (stage == 4 && stage4 == kNeverTick) stage4 = w.tick();
        if (w.tick() == 11620) { // the think that sends the squad back in
            checkedShell = true;
            CHECK(w.buildingState(0) == 2);     // class shell's burnt_state
            CHECK(w.buildingFloors(0) == 1);    // one floor
            CHECK(w.buildingCapacity(0) == 10); // 60 x 4 x 1 / 24
        }
    });
    CHECK(checkedShell);
    // The fire reads stage 2 from tick 2,600 and stage 4 from 11,600 (read before each step: the stage of the
    // tick about to run).
    CHECK(stage2 == 2600);
    CHECK(stage4 == 11600);
    REQUIRE(r->exited.size() == 1);
    CHECK(r->exited[0] >= 2600);
    CHECK(r->exited[0] <= 2700);
    const auto cmds = r->m->commandsFor(1);
    REQUIRE(cmds.size() == before + 2);
    // Nothing while the World drives it out; at the first think after the exit, R5's Move to H's centre (B is
    // on fire: no building qualifies).
    CHECK(cmds[before].think == thinkAtOrAfter(r->exited[0] + 1));
    CHECK(cmds[before].cmd.type == CommandType::Move);
    CHECK(cmds[before].cmd.target == Vec2{110, 120});
    // No Garrison until think 11,620, then one to B again (it had entered: no wait), rule 6 on one floor k
    // = 8.
    CHECK(cmds[before + 1].think == 11620);
    CHECK(cmds[before + 1].cmd.type == CommandType::Garrison);
    CHECK(cmds[before + 1].cmd.target == Vec2{101, 93});
}

TEST_CASE(
    "ai: T-AI-18 (not in the design's list) driven out with another house on the point: straight in, no "
    "wait") {
    // T-AI-21's two houses: the squad takes B2 (index 1) at think 20. The fire is lit in B2; after the
    // drive-out B (index 0) still qualifies, and the squad had entered B2, so R4c's bookkeeping sets no wait:
    // the first think after the exit sends the Garrison to B, with no Move in between (research 50 section 4,
    // seed 33).
    auto r = holderRig({kBehindH, kPastH});
    World& w = r->m->world;
    r->run(2000);
    REQUIRE(w.squadGarrison(1).state == GarrisonState::Garrisoned);
    REQUIRE(w.squadGarrison(1).building == 1);
    WorldTestAccess::addFirePoints(w, 1, 60);
    r->run(3000);
    REQUIRE(r->exited.size() == 1);
    const auto cmds = r->m->commandsFor(1);
    REQUIRE(cmds.size() >= 3);
    CHECK(cmds[2].think == thinkAtOrAfter(r->exited[0] + 1));
    CHECK(cmds[2].cmd.type == CommandType::Garrison);
    CHECK(cmds[2].cmd.target == Vec2{101, 93});
    REQUIRE(intentOf(r->m->commanders[0], 1));
    CHECK(intentOf(r->m->commanders[0], 1)->building == 0);
}

TEST_CASE("ai: T-AI-19 leaves when its point no longer needs it") {
    // T-AI-14 isolation 2 plus B at (90, 370)-(110, 382), south of N.
    struct Think {
        Tick tick = 0;
        AiJob job = AiJob::None;
        std::uint32_t point = kNoPoint;
        AiStanding standing = AiStanding::Even;
    };
    struct Run {
        std::unique_ptr<GRig> r;
        Tick k = kNeverTick;       // the first think with N owned by player 1
        Tick t = kNeverTick;       // the first think after the kill with the contact no longer fresh
        Vec2 Gt{};                 // squad 1's centroid at t
        Vec2 Tk{};                 // the threat's contact position as of the think at k (the recorded T)
        std::vector<Think> thinks; // squad 1's job and the standing after each think
    };
    const auto play = [](bool kill) {
        Run run;
        run.r = gRig({{90, 370, 110, 382}},
                     {point("N", {100, 400}, std::nullopt), point("E1", {450, 450}, PlayerId(0)),
                      point("E2", {40, 480}, PlayerId(0))});
        GRig& r = *run.r;
        Match& m = *r.m;
        m.world.submit(spawn(0, {480, 20}, kNoUnitType));
        m.world.submit(spawn(1, {100, 100}, unit("edp_rifle_squad")));
        m.world.submit(spawn(0, {100, 505}, unit("test_dummy"))); // squad 2, the threat
        m.addCommander(1);
        m.step();
        const std::uint32_t threat = m.world.squads()[2].members[0];
        WorldTestAccess::setHp(m.world, threat, 1000000);
        const Commander& c = m.commanders[0];
        Tick seen = kNeverTick;
        r.run(12000, [&] {
            const World& w = m.world;
            if (run.k != kNeverTick && w.tick() == run.k + 1)
                if (const AiContact* ct = contactOf(c, 2)) run.Tk = ct->pos;
            if (w.tick() % 40 == 21) { // the think one tick ago
                const AiSquadIntent* s = intentOf(c, 1);
                run.thinks.push_back({.tick = w.tick() - 1,
                                      .job = s ? s->job : AiJob::None,
                                      .point = s ? s->point : kNoPoint,
                                      .standing = c.intent().standing});
            }
            if (r.think()) {
                const auto owner = w.pointOwnerPlayer(0);
                if (run.k == kNeverTick && owner && *owner == 1) run.k = w.tick();
                if (const AiContact* ct = contactOf(c, 2)) seen = ct->seen;
                if (kill && run.k != kNeverTick && run.t == kNeverTick && !w.soldierAlive(threat) &&
                    seen != kNeverTick && w.tick() - seen > 200) {
                    run.t = w.tick();
                    run.Gt = centroid(w, 1);
                }
            }
            if (kill && run.k != kNeverTick && w.tick() == run.k + 2000)
                WorldTestAccess::kill(m.world, threat);
        });
        return run;
    };
    SUBCASE(
        "the contact goes stale: released (behind), out by the stage Move; no Garrison while not a holder") {
        Run run = play(true);
        const Tick k = run.k, t = run.t;
        GRig& r = *run.r;
        REQUIRE(k != kNeverTick);
        REQUIRE(t != kNeverTick);
        const auto garrisons = r.of(CommandType::Garrison);
        REQUIRE_FALSE(garrisons.empty());
        CHECK(garrisons[0].think == k);
        CHECK(garrisons[0].cmd.target == Vec2{91, 371}); // B's first cell (45, 185)
        REQUIRE_FALSE(r.entered.empty());
        CHECK(r.entered.front() <= k + 1200);
        // Between k and t: no Move (it stays inside while the threat is fresh, then while it is remembered).
        const auto moves = r.of(CommandType::Move);
        for (const auto& l : moves)
            CHECK_FALSE((l.think >= k && l.think < t));
        // At t: behind and no fresh contact near N, so 5.6 rule 1 releases it; the Move to E2's stage point.
        std::optional<Logged> atT;
        for (const auto& l : moves)
            if (l.think == t) atT = l;
        REQUIRE(atT);
        CHECK(atT->cmd.pace == MovePace::Normal);
        CHECK(stageMatches(atT->cmd.target, run.Gt, {40, 480}));
        const auto at = [&](Tick tick) {
            const auto it = std::find_if(run.thinks.begin(), run.thinks.end(),
                                         [&](const Think& x) { return x.tick == tick; });
            REQUIRE(it != run.thinks.end());
            return *it;
        };
        CHECK(at(t).standing == AiStanding::Behind);
        CHECK(at(t).job == AiJob::Attack);
        REQUIRE_FALSE(r.exited.empty());
        CHECK(r.exited.front() <= t + 200);
        CHECK(r.exited.front() > t);
        // From the kill to tick 12,000 a Garrison goes out only at a think where squad 1 is Hold(N) again.
        // The design's "no Garrison to 12,000" does not hold on this geometry: the released squad neutralises
        // E2, the standing is then even (1 against 1, E2 neutral, before 10:00), and 5.1 rule 3 makes it N's
        // holder again, which may garrison B as any holder (seed 1: at think 7,700).
        for (const auto& g : garrisons) {
            if (g.think < k + 2000) continue;
            const Think x = at(g.think);
            CHECK(x.job == AiJob::Hold);
            CHECK(x.point == 0);
            CHECK(x.standing == AiStanding::Even);
            bool releasedBetween = false; // it was not a holder at some think between t and this Garrison
            for (const Think& y : run.thinks)
                releasedBetween =
                    releasedBetween || (y.tick >= t && y.tick < g.think && y.job != AiJob::Hold);
            CHECK(releasedBetween);
        }
        for (const Think& y : run.thinks)
            if (y.tick >= k + 2000 && y.job != AiJob::Hold)
                for (const auto& g : garrisons)
                    CHECK(g.think != y.tick);
    }
    SUBCASE("isolation: without the kill, nothing after its Garrison and its Face up to 12,000") {
        Run run = play(false);
        REQUIRE(run.k != kNeverTick);
        std::vector<Logged> after;
        for (const auto& l : run.r->m->commandsFor(1))
            if (l.think >= run.k) after.push_back(l);
        REQUIRE(after.size() == 2);
        CHECK(after[0].cmd.type == CommandType::Garrison);
        CHECK(after[0].think == run.k);
        CHECK(after[1].cmd.type == CommandType::Face);
        CHECK(after[1].cmd.target == run.Tk); // T: the fresh contact nearest N, recorded at k
        CHECK(run.Tk != Vec2{});
        CHECK(run.r->exited.empty());
    }
}

TEST_CASE("ai: T-AI-20 leaves a partly collapsed building; a damaged one is not chosen") {
    const std::uint32_t mortar = *tables().weaponIndex("mortar_81");
    SUBCASE("(a) state 3 at tick 2,000: out by R5's Move at think 2,020, no Garrison after") {
        auto r = holderRig({kBehindH});
        World& w = r->m->world;
        r->run(2000);
        REQUIRE(w.squadGarrison(1).state == GarrisonState::Garrisoned);
        REQUIRE(w.buildingStructure(0) == 240);
        WorldTestAccess::addBuildingDamage(w, 0, 168, w.squads()[0].members[0], mortar); // ceil(0.7 x 240)
        r->run(2001);
        CHECK(w.buildingState(0) == 3);
        std::uint32_t living = 0;
        for (const auto m : w.squads()[1].members)
            living += w.soldierAlive(m);
        MESSAGE("T-AI-20 (a): " << living << " of 8 survive the collapse roll (seed 1)");
        REQUIRE(living > 0);
        r->run(4000);
        const auto cmds = r->m->commandsFor(1);
        REQUIRE(cmds.size() >= 3);
        CHECK(cmds[2].think == 2020);
        CHECK(cmds[2].cmd.type == CommandType::Move);
        CHECK(cmds[2].cmd.target == Vec2{110, 120});
        REQUIRE_FALSE(r->exited.empty());
        CHECK(r->exited.front() <= 2200);
        for (std::size_t k = 3; k < cmds.size(); ++k) // nothing while it is Exiting (R4c step 2)
            CHECK(cmds[k].think > r->exited.front());
        CHECK(r->of(CommandType::Garrison).size() == 1); // B fails rule 2; no other building
    }
    SUBCASE("(a) isolation: garrison_leave_state 4: it stays") {
        AiLevel lv = normal();
        lv.garrisonLeaveState = 4;
        auto r = holderRig({kBehindH}, "edp_rifle_squad", lv);
        World& w = r->m->world;
        r->run(2000);
        WorldTestAccess::addBuildingDamage(w, 0, 168, w.squads()[0].members[0], mortar);
        r->run(4000);
        CHECK(w.buildingState(0) == 3);
        CHECK(r->m->commandsFor(1).size() == 2);
        CHECK(r->exited.empty());
    }
    const auto damagedAtStart = [&](const AiLevel& lv) {
        auto r = holderRig({kBehindH}, "edp_rifle_squad", lv);
        World& w = r->m->world;
        r->run(1); // tick 0's spawns; the points act in tick 1's damage step, long before the think at 20
        WorldTestAccess::addBuildingDamage(w, 0, 96, w.squads()[0].members[0], mortar); // 40 % of 240
        r->run(20);
        CHECK(w.buildingState(0) == 2); // structural: one floor, capacity 10, no collapse kill
        CHECK(w.buildingFloors(0) == 1);
        CHECK(w.buildingCapacity(0) == 10);
        return r;
    };
    SUBCASE("(b) rule 2 when choosing: state 2 with garrison_leave_state 2: no Garrison") {
        AiLevel lv = normal();
        lv.garrisonLeaveState = 2;
        auto r = damagedAtStart(lv);
        expectNoGarrison(*r, 4000);
    }
    SUBCASE("(b) isolation: the shipped 3: the Garrison at think 20 (one floor, k = 8)") {
        auto r = damagedAtStart(normal());
        r->run(41);
        const auto cmds = r->m->commandsFor(1);
        REQUIRE(cmds.size() == 1);
        CHECK(cmds[0].think == 20);
        CHECK(cmds[0].cmd.type == CommandType::Garrison);
        CHECK(cmds[0].cmd.target == Vec2{101, 93});
    }
}

TEST_CASE("ai: T-AI-21 the choice: the building with most windows on the point, not the lowest index") {
    SUBCASE("B and B2 qualify; B2 has all 28 facade cells within 20 m of H, B 10") {
        auto r = holderRig({kBehindH, kPastH});
        expectGarrisonAndStay(*r, {101, 125}, 1, 4000);
    }
    SUBCASE("isolation: without B2, T-AI-17 (a)") {
        auto r = holderRig({kBehindH});
        expectGarrisonAndStay(*r, {101, 93}, 0, 4000);
    }
    SUBCASE(
        "(not in the design's list) the World drops the approach to B2 (ruined): R5's Move, no Garrison for "
        "regroup_s, then B") {
        auto r = holderRig({kBehindH, kPastH});
        World& w = r->m->world;
        r->run(41); // the Garrison to B2 (think 20) ran at tick 40
        REQUIRE(w.squadGarrison(1).state == GarrisonState::Approaching);
        REQUIRE(w.buildingStructure(1) == 240);
        WorldTestAccess::addBuildingDamage(w, 1, 240, w.squads()[0].members[0],
                                           *tables().weaponIndex("mortar_81"));
        bool dropped = false;
        r->run(1400, [&] {
            for (const CombatEvent& e : w.events())
                dropped = dropped || (e.type == CombatEventType::OrderDropped && e.squad == 1);
        });
        REQUIRE(dropped);
        CHECK(r->entered.size() >= 1);
        const auto cmds = r->m->commandsFor(1);
        REQUIRE(cmds.size() >= 3);
        CHECK(cmds[0].think == 20);
        CHECK(cmds[0].cmd.target == Vec2{101, 125}); // B2
        // Think 60 books the drop (never entered): R5's Move to H, and no Garrison before 60 + 600.
        CHECK(cmds[1].think == 60);
        CHECK(cmds[1].cmd.type == CommandType::Move);
        CHECK(cmds[1].cmd.target == Vec2{110, 120});
        const auto garrisons = r->of(CommandType::Garrison);
        REQUIRE(garrisons.size() == 2);
        CHECK(garrisons[1].think == 660);
        CHECK(garrisons[1].cmd.target == Vec2{101, 93}); // B
    }
}

TEST_CASE("ai: T-AI-22 one squad per building, also within one think") {
    const auto setUp = [](bool both, const AiLevel& level = normal()) {
        VictoryPointConfig h1 = point("H1", {95, 120}, PlayerId(1)),
                           h2 = point("H2", {125, 120}, PlayerId(1));
        h1.radius = h2.radius = 25;
        auto r = gRig({kBehindH}, {h1, h2, point("E", {110, 400}, PlayerId(0))});
        r->m->world.submit(spawn(0, {480, 20}, kNoUnitType));
        if (both) r->m->world.submit(spawn(1, {95, 150}, unit("edp_rifle_squad")));
        r->m->world.submit(spawn(1, {125, 150}, unit("edp_rifle_squad")));
        r->m->addCommander(1, level);
        return r;
    };
    SUBCASE("squad 1 (Guard H1) takes B at think 20; squad 2 (Guard H2) gets the Move, then never B") {
        auto r = setUp(true);
        r->run(4000);
        const Commander& c = r->m->commanders[0];
        REQUIRE(intentOf(c, 1));
        REQUIRE(intentOf(c, 2));
        CHECK(intentOf(c, 1)->point == 0);
        CHECK(intentOf(c, 2)->point == 1);
        const auto one = r->m->commandsFor(1), two = r->m->commandsFor(2);
        REQUIRE_FALSE(one.empty());
        REQUIRE_FALSE(two.empty());
        CHECK(one[0].think == 20);
        CHECK(one[0].cmd.type == CommandType::Garrison);
        CHECK(one[0].cmd.target == Vec2{101, 93});
        CHECK(two[0].think == 20);
        CHECK(two[0].cmd.type == CommandType::Move);
        CHECK(two[0].cmd.target == Vec2{125, 120});
        for (const auto& l : two)
            CHECK(l.cmd.type != CommandType::Garrison);
        CHECK(intentOf(c, 1)->building == 0);
        CHECK(intentOf(c, 2)->building == kNoBuilding);
    }
    SUBCASE("isolation: without squad 1, the other squad is Guard(H1) and takes B (k = 7)") {
        auto r = setUp(false);
        r->run(41);
        const auto cmds = r->m->commandsFor(1);
        REQUIRE(cmds.size() == 1);
        CHECK(cmds[0].think == 20);
        CHECK(cmds[0].cmd.type == CommandType::Garrison);
        CHECK(cmds[0].cmd.target == Vec2{101, 93});
        REQUIRE(intentOf(r->m->commanders[0], 1));
        CHECK(intentOf(r->m->commanders[0], 1)->point == 0);
    }
    SUBCASE(
        "(not in the design's list) rule 4 by the World's state: squad 1 on its way into B with no record") {
        // A Garrison the commander did not send (as a test hook) puts squad 1 on its way into B at tick 1. At
        // think 20 squad 1 has no record, yet squad 2 must not pick B.
        auto r = setUp(true);
        r->run(1);
        r->m->world.submit(
            {.tick = 1, .player = 1, .type = CommandType::Garrison, .squad = 1, .target = {101, 93}});
        r->run(21);
        REQUIRE(r->m->world.squadGarrison(1).state == GarrisonState::Approaching);
        const auto two = r->m->commandsFor(2);
        REQUIRE_FALSE(two.empty());
        CHECK(two[0].think == 20);
        CHECK(two[0].cmd.type == CommandType::Move);
        CHECK(two[0].cmd.target == Vec2{125, 120});
    }
    SUBCASE(
        "(not in the design's list) squad 1 dies inside B (step 0): squad 2 takes B; it leaves at state 3 "
        "with R5's Move again") {
        auto r = setUp(true);
        World& w = r->m->world;
        r->run(2000);
        REQUIRE(w.squadGarrison(1).state == GarrisonState::Garrisoned);
        for (const auto i : w.squads()[1].members)
            if (w.soldierAlive(i)) WorldTestAccess::kill(w, i);
        r->squad = 2;
        r->run(5000);
        // The World keeps squad 1's last state (Garrisoned) after the last man dies; rule 4 skips it.
        CHECK(w.squadGarrison(1).state == GarrisonState::Garrisoned);
        REQUIRE(w.squadGarrison(2).state == GarrisonState::Garrisoned);
        REQUIRE(w.squadGarrison(2).building == 0);
        const Commander& c = r->m->commanders[0];
        REQUIRE(intentOf(c, 2));
        CHECK(intentOf(c, 2)->building == 0);
        const auto two = r->m->commandsFor(2);
        REQUIRE(two.size() >= 2);
        CHECK(two[0].cmd.type == CommandType::Move); // think 20: B is squad 1's
        const Vec2 goal = two[0].cmd.target;
        std::optional<Logged> in;
        for (const auto& l : two)
            if (l.cmd.type == CommandType::Garrison) in = l;
        REQUIRE(in);
        CHECK(in->think > 2000);
        CHECK(in->cmd.target == Vec2{101, 93});
        MESSAGE("squad 2: Move to (" << goal.x << ", " << goal.y << ") at 20, Garrison at " << in->think
                                     << ", point " << intentOf(c, 2)->point);
        // State 3: it leaves with R5's Move to its point's centre, though its last Move (think 20) went to
        // the same goal (4.3: the Garrison cleared it).
        const std::uint32_t mortar = *tables().weaponIndex("mortar_81");
        WorldTestAccess::addBuildingDamage(w, 0, 168, w.squads()[0].members[0], mortar);
        const std::size_t before = two.size();
        r->run(5100);
        const auto after = r->m->commandsFor(2);
        REQUIRE(after.size() > before);
        CHECK(after[before].think == 5020);
        CHECK(after[before].cmd.type == CommandType::Move);
        CHECK(after[before].cmd.target == goal);
    }
    SUBCASE("rule 6's share (not in the design's list): at garrison_in_circle_pct 100, k = 7 of 8 is short") {
        AiLevel lv = normal();
        lv.garrisonInCirclePct = 100;
        auto r = setUp(false, lv);
        r->run(2000);
        const auto cmds = r->m->commandsFor(1);
        REQUIRE_FALSE(cmds.empty());
        CHECK(cmds[0].think == 20);
        CHECK(cmds[0].cmd.type == CommandType::Move);
        CHECK(cmds[0].cmd.target == Vec2{95, 120});
        CHECK(r->of(CommandType::Garrison).empty());
    }
}

TEST_CASE("ai: T-AI-ENG-3 v2 AI vs AI on the slice: garrison invariants, seeds 1-20") {
    // Replaces v1's "no Breach" (nobody garrisoned then). At every think of each commander: each Garrison
    // goes to a rifle squad whose job is Guard or Hold, to a building with no living enemy soldier spotted by
    // that side on its cells (rule 5); no two of its squads share a `building` in intent(); two Garrisons to
    // one squad that stayed a holder of the same point and never entered in between are at least regroup_s
    // (600 ticks) apart. "Entered" is the commander's own rule 1 (opponent-ai.md 5.7): at one of its thinks
    // the squad was Entering, Garrisoned or Exiting (some men got in), not only a GarrisonEntered (all of
    // them in): a squad that got halfway in and was pushed out was not refused (#939: slice seed 13, squad 1,
    // Entering at 5,920, out at 6,128, its next Garrison at 6,160). Over the 20 seeds at least 3 have a
    // GarrisonEntered for a commander squad. Each match stops at its end.
    const std::string dir = std::string(CONTENTION_DATA_DIR) + "/maps/greybox_01/";
    const MapLoadResult map = loadMapFile(dir + "map.json", tables().terrain);
    REQUIRE(map.ok());
    const auto sc = loadScenarioFile(dir + "scenario_slice.json", tables());
    REQUIRE(sc.ok());
    const std::uint32_t rifleRole = static_cast<std::uint32_t>(UnitRole::Rifle);
    std::uint32_t seedsWithEntry = 0, entriesBySide[2] = {0, 0};
    std::string seedList;
    for (std::uint64_t seed = 1; seed <= 20; ++seed) {
        CAPTURE(seed);
        Match m({.seed = seed,
                 .data = &tables(),
                 .grid = &map.map->grid,
                 .victory = &*sc.scenario->victory,
                 .sides = &sc.scenario->sides,
                 .buildings = &map.map->buildings});
        submitScenario(m.world, *sc.scenario);
        m.addCommander(0);
        m.addCommander(1);
        struct Track {
            Tick last = kNeverTick; // think of the last Garrison
            std::uint32_t point = kNoPoint;
            bool entered = false, stayedHolder = true;
        };
        std::vector<Track> track;
        std::uint32_t entries[2] = {0, 0};
        while (m.world.tick() < 36000 && m.world.matchOutcome().state == MatchState::Running) {
            const std::size_t logged = m.log.size();
            const World& w = m.world;
            const Tick now = w.tick();
            // Rule 5 is read on the World the think saw (before the step).
            const std::vector<std::uint8_t> spottedOnBuilding = [&] {
                // per player 0 / 1: bit p set when a living soldier of the other side spotted by p stands on
                // b
                std::vector<std::uint8_t> out(w.buildingCount(), 0);
                for (std::uint32_t j = 0; j < w.soldierCount(); ++j) {
                    if (!w.soldierAlive(j)) continue;
                    const auto b = w.buildingAt(cellOf(w.soldierPosition(j)));
                    if (!b) continue;
                    for (PlayerId p = 0; p < 2; ++p)
                        if (w.soldierOwner(j) != p && w.spottedBy(p, j)) out[*b] |= std::uint8_t(1u << p);
                }
                return out;
            }();
            // Rule 1 reads the squad's state at the commander's think (the World before the step).
            for (const Commander& c : m.commanders) {
                if (now % c.thinkTicks() != c.thinkOffset()) continue;
                for (std::size_t q = 0; q < track.size(); ++q) {
                    const Squad& sq = w.squads()[q];
                    if (sq.owner == c.player() && sq.garrisonState != GarrisonState::None &&
                        sq.garrisonState != GarrisonState::Approaching)
                        track[q].entered = true;
                }
            }
            m.step();
            track.resize(m.world.squads().size());
            for (std::size_t k = logged; k < m.log.size(); ++k) {
                const Logged& l = m.log[k];
                if (l.cmd.type != CommandType::Garrison) continue;
                const Commander& c = m.commanders[l.player == 0 ? 0 : 1];
                const AiSquadIntent* s = intentOf(c, l.cmd.squad);
                REQUIRE(s);
                CHECK((s->job == AiJob::Guard || s->job == AiJob::Hold));
                const std::uint32_t type =
                    m.world.soldierUnitType(m.world.squads()[l.cmd.squad].members.front());
                REQUIRE(type < tables().units.size());
                CHECK(static_cast<std::uint32_t>(tables().units[type].role) == rifleRole);
                const auto b = m.world.buildingAt(cellOf(l.cmd.target));
                REQUIRE(b);
                CHECK(s->building == *b);
                CHECK((spottedOnBuilding[*b] & (1u << l.player)) == 0);
                Track& t = track[l.cmd.squad];
                if (t.last != kNeverTick && !t.entered && t.stayedHolder && t.point == s->point)
                    CHECK(l.think >= t.last + 600);
                t = {.last = l.think, .point = s->point, .entered = false, .stayedHolder = true};
            }
            for (const CombatEvent& e : m.world.events())
                if (e.type == CombatEventType::GarrisonEntered && e.squad < track.size()) {
                    track[e.squad].entered = true;
                    ++entries[m.world.squads()[e.squad].owner == 0 ? 0 : 1];
                }
            for (const Commander& c : m.commanders) {
                if (now % c.thinkTicks() != c.thinkOffset()) continue;
                std::vector<std::uint32_t> held;
                for (const AiSquadIntent& s : c.intent().squads) {
                    if (s.building != kNoBuilding) held.push_back(s.building);
                    if (s.squad < track.size() && track[s.squad].last != kNeverTick &&
                        !((s.job == AiJob::Guard || s.job == AiJob::Hold) && s.point == track[s.squad].point))
                        track[s.squad].stayedHolder = false;
                }
                std::sort(held.begin(), held.end());
                CHECK(std::adjacent_find(held.begin(), held.end()) == held.end());
            }
        }
        if (entries[0] + entries[1] > 0) {
            ++seedsWithEntry;
            seedList += " " + std::to_string(seed) + "(" + std::to_string(entries[0]) + "/" +
                        std::to_string(entries[1]) + ")";
        }
        entriesBySide[0] += entries[0];
        entriesBySide[1] += entries[1];
    }
    MESSAGE("T-AI-ENG-3 v2: seeds with an entry (ADC/EDP entries):"
            << seedList << "; total ADC " << entriesBySide[0] << ", EDP " << entriesBySide[1]);
    CHECK(seedsWithEntry >= 3);
}
