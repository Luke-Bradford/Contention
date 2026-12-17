// Player-side delegation (#317; docs/design/delegation.md). T-DEL-1 to T-DEL-7 are the design's acceptance
// tests (section 13). The delegating player is player 0 (thinks on ticks 40k; its held commands reach the
// World on 40k + 20). Units, weapons and rules are the repository's data (rifle squad = edp_rifle_squad, 8
// men).
//
// Timing deviation from section 13's wording: squads spawned "at tick 0" exist only after tick 0's step (the
// SpawnSquad commands run in it), so no hand-over can name them before the first update. Every hand-over
// "at tick 0" below is made at tick 1 instead, and player 0's first think is then at tick 40, not 0: each
// command the design puts at tick 20 runs at tick 60 here, and T-DEL-2's release at tick 10 is at tick 50.

#include <doctest/doctest.h>

#include <algorithm>
#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "simcore/commander.h"
#include "simcore/data.h"
#include "simcore/delegation.h"
#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/scenario.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

// The repository's data plus "test_dummy4" (4 unarmed 1,000-hp soldiers, as test_commander.cpp's: a hidden
// squad that lives long enough to be remembered).
const DataTables& tables() {
    static const DataTables t = [] {
        DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
        REQUIRE(r.ok());
        UnitDef dummy;
        dummy.id = "test_dummy4";
        dummy.faction = "edp";
        dummy.unitClass = UnitClass::Infantry;
        dummy.role = UnitRole::Rifle;
        dummy.size = 4;
        dummy.hp = 1000;
        dummy.speedRoadKmh = dummy.speedOffroadKmh = 5;
        r.tables.units.push_back(dummy);
        return r.tables;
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

Command spawn(PlayerId p, Vec2 at, std::uint32_t unitType, std::uint32_t count = 1) {
    return {.tick = 0,
            .player = p,
            .type = CommandType::SpawnSquad,
            .target = at,
            .count = count,
            .unitType = unitType};
}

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

// One of the three flank draws' stage points for G and Q (opponent-ai.md 5.3; test_commander's helper).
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

struct Logged {
    Tick at = 0; // the tick the command reached the World
    Command cmd;
};

// A world, player 0's Delegation and any opponent commanders, stepped in section 3.1's order. `log` has
// every command the Delegation gave the World; `delHashes` its stateHash after each of player 0's thinks.
struct Match {
    World world;
    Delegation del;
    std::vector<Commander> opponents;
    std::vector<Logged> log;
    std::vector<DelegationEvent> events;
    std::vector<std::uint64_t> delHashes;

    explicit Match(const WorldConfig& cfg) : world(cfg), del(0, normal(), cfg.seed) {}

    void step() {
        for (Commander& c : opponents)
            c.update(world);
        const std::size_t before = world.replay().commands.size();
        del.update(world);
        for (std::size_t k = before; k < world.replay().commands.size(); ++k)
            log.push_back({world.tick(), world.replay().commands[k]});
        events.insert(events.end(), del.events().begin(), del.events().end());
        if (world.tick() % 40 == 0) delHashes.push_back(del.stateHash());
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
    // Every non-spawn command for `squad` in the World's replay (the Delegation's and the host's).
    std::vector<Command> replayFor(std::uint32_t squad) const {
        std::vector<Command> out;
        for (const auto& c : world.replay().commands)
            if (c.type != CommandType::SpawnSquad && c.squad == squad) out.push_back(c);
        return out;
    }
    // Section 3.1 step 1: a human order to a delegated squad releases it first.
    void order(Command c) {
        del.release(c.squad);
        world.submit(c);
    }
};

std::uint32_t handOver(Match& m, std::vector<std::uint32_t> squads, std::uint32_t point) {
    return m.del.handOver(m.world, squads, point);
}

// T-DEL-1 and T-DEL-2's setup: N (100, 400) owner none; squad 0 rifle (player 0) at (100, 100), squad 1 rifle
// (player 0) at (300, 100), squad 2 a generic 1-soldier squad (player 1) at (480, 480).
std::unique_ptr<Match> takeSetup(const GameplayGrid& grid, const VictoryConfig& vc) {
    auto m =
        std::make_unique<Match>(WorldConfig{.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
    m->world.submit(spawn(0, {100, 100}, unit("edp_rifle_squad")));
    m->world.submit(spawn(0, {300, 100}, unit("edp_rifle_squad")));
    m->world.submit(spawn(1, {480, 480}, kNoUnitType));
    m->step(); // tick 0: the spawns
    return m;
}

// Map 01 with its demo scenario. Loaded once.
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
            .victory = &*map01().scenario.victory,
            .sides = &map01().scenario.sides,
            .buildings = &map01().map.map->buildings};
}

std::uint32_t pointIndex(const char* id) {
    const auto& ps = map01().scenario.victory->points;
    for (std::uint32_t p = 0; p < ps.size(); ++p)
        if (ps[p].id == id) return p;
    FAIL("no point " << id);
    return 0;
}

} // namespace

TEST_CASE("delegation: the group seed (3.2)") {
    const AiGroupSpec a{.number = 1, .made = 1, .squads = {0}, .task = AiTask::Take, .point = 0};
    AiGroupSpec b = a;
    b.number = 2;
    AiGroupSpec c = a;
    c.made = 41;
    const Commander ca(0, normal(), 7, a);
    CHECK(Commander(0, normal(), 7, a).stateHash() == ca.stateHash());
    CHECK(Commander(0, normal(), 7, b).stateHash() != ca.stateHash());
    CHECK(Commander(0, normal(), 7, c).stateHash() != ca.stateHash());
    CHECK(Commander(0, normal(), 8, a).stateHash() != ca.stateHash());
    // seed ^ (C2 x (t0 x 16 + g)) on top of the opponent seed: g = 0, t0 = 0 is the opponent commander's Rng.
    const Commander opp(0, normal(), 7);
    const AiGroupSpec z{.number = 0, .made = 0};
    CHECK(Commander(0, normal(), 7, z).stateHash() == opp.stateHash());
    // The formula itself, for P = 0, g = 1, t0 = 1 and for P = 1, g = 2, t0 = 41.
    const auto same = [](const Rng& x, const Rng& y) {
        return std::equal(x.state(), x.state() + 4, y.state());
    };
    CHECK(same(ca.rng(), Rng(7 ^ 0x9E3779B97F4A7C15ull ^ (0xD1B54A32D192ED03ull * 17))));
    AiGroupSpec d = a;
    d.number = 2;
    d.made = 41;
    CHECK(same(Commander(1, normal(), 7, d).rng(),
               Rng(7 ^ (0x9E3779B97F4A7C15ull * 2) ^ (0xD1B54A32D192ED03ull * (41 * 16 + 2)))));
}

TEST_CASE("delegation: T-DEL-1 Take, then Hold, no churn") {
    const GameplayGrid grid = openGrid();
    const VictoryConfig vc = points({point("N", {100, 400}, std::nullopt)});
    auto m = takeSetup(grid, vc);
    REQUIRE(handOver(*m, {0}, 0) == 1);
    REQUIRE(m->del.groups().size() == 1);
    CHECK(m->del.groups()[0].task == AiTask::Take);
    CHECK(m->del.groupOf(0) == 1);
    CHECK(m->del.groupOf(1) == 0);
    m->run(40);
    const Vec2 G = centroid(m->world, 0); // the group's centroid at the tick-40 think
    Vec2 planDir{};
    while (m->world.tick() < 6000) {
        m->step();
        const auto gs = m->del.groups();
        if (!gs.empty() && gs[0].intent->plan.active) planDir = gs[0].intent->plan.dir;
    }
    const auto cmds = m->replayFor(0);
    REQUIRE(cmds.size() == 2);
    for (const auto& c : cmds) {
        CHECK(c.type == CommandType::Move);
        CHECK(c.tick % 40 == 20);
    }
    CHECK(cmds[0].tick == 60);
    CHECK(stageMatches(cmds[0].target, G, {100, 400}));
    CHECK(cmds[1].target == Vec2{100, 400});
    CHECK(m->replayFor(1).empty());
    // Each held command reached the World on its own tick (3.3).
    for (const auto& l : m->log)
        CHECK(l.at == l.cmd.tick);
    const auto owner = m->world.pointOwnerPlayer(0);
    REQUIRE((owner && *owner == 0));
    const auto gs = m->del.groups();
    REQUIRE(gs.size() == 1);
    CHECK(gs[0].task == AiTask::Hold);
    CHECK(gs[0].point == 0);
    CHECK(gs[0].hasHoldDir);
    CHECK(gs[0].holdDir == planDir);
    REQUIRE(m->events.size() == 1);
    CHECK(m->events[0].type == DelegationEvent::Type::TakeDone);
    CHECK(m->events[0].group == 1);
    CHECK(m->events[0].point == 0);
}

TEST_CASE("delegation: T-DEL-2 take back cancels held commands") {
    const GameplayGrid grid = openGrid();
    const VictoryConfig vc = points({point("N", {100, 400}, std::nullopt)});
    SUBCASE("(a) release before the held Move runs") {
        auto m = takeSetup(grid, vc);
        const Vec2 start = m->world.soldierPosition(m->world.squads()[0].leader);
        REQUIRE(handOver(*m, {0}, 0) == 1);
        m->run(50);
        REQUIRE(m->del.groups()[0].intent->squads.size() == 1); // the think at 40 decided a Move
        m->del.release(0);
        CHECK(m->del.groups().empty());
        CHECK(m->del.groupOf(0) == 0);
        m->run(2000);
        CHECK(m->replayFor(0).empty());
        CHECK(near(m->world.soldierPosition(m->world.squads()[0].leader), start, 1));
        CHECK(m->del.groups().empty());
    }
    SUBCASE("(a2) in a group of two, the released squad's held Move is discarded, the other's runs") {
        auto m = takeSetup(grid, vc);
        REQUIRE(handOver(*m, {0, 1}, 0) == 1);
        m->run(50);
        m->del.release(0);
        REQUIRE(m->del.groups().size() == 1);
        CHECK(m->del.groups()[0].squads == std::vector<std::uint32_t>{1});
        m->run(61);
        CHECK(m->replayFor(0).empty());
        const auto other = m->replayFor(1);
        REQUIRE(other.size() == 1);
        CHECK(other[0].tick == 60);
    }
    SUBCASE("(b) a player order releases, then runs alone") {
        auto m = takeSetup(grid, vc);
        REQUIRE(handOver(*m, {0}, 0) == 1);
        m->run(50);
        m->order({.tick = 52, .player = 0, .type = CommandType::Move, .squad = 0, .target = {300, 300}});
        m->run(2000);
        const auto cmds = m->replayFor(0);
        REQUIRE(cmds.size() == 1);
        CHECK(cmds[0].tick == 52);
        CHECK(cmds[0].target == Vec2{300, 300});
    }
    SUBCASE("isolation: without either, the tick-60 Move is in the replay") {
        auto m = takeSetup(grid, vc);
        REQUIRE(handOver(*m, {0}, 0) == 1);
        m->run(61);
        const auto cmds = m->replayFor(0);
        REQUIRE(cmds.size() == 1);
        CHECK(cmds[0].tick == 60);
        CHECK(cmds[0].type == CommandType::Move);
    }
}

// arcs.md 8 rule 5 (#1015): every Move a commander sends a Support team is careful, in a Hold group too
// (Commander::holdGoals); the group's line squad keeps the normal pace.
TEST_CASE("delegation: a Hold group's Support team moves careful, its line squad normal") {
    const GameplayGrid grid = openGrid();
    const VictoryConfig vc =
        points({point("H", {100, 100}, PlayerId(0)), point("E", {100, 400}, PlayerId(1))});
    Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
    m.world.submit(spawn(0, {300, 60}, unit("edp_rifle_squad"))); // 0: Hold
    m.world.submit(spawn(0, {300, 120}, unit("edp_mg_team")));    // 1: Support
    m.world.submit(spawn(1, {480, 480}, kNoUnitType));
    m.step();
    REQUIRE(handOver(m, {0, 1}, 0) == 1);
    CHECK(m.del.groups()[0].task == AiTask::Hold);
    m.run(200);
    for (const std::uint32_t s : {0u, 1u}) {
        CAPTURE(s);
        std::vector<Command> moves;
        for (const auto& l : m.commandsFor(s))
            if (l.cmd.type == CommandType::Move) moves.push_back(l.cmd);
        REQUIRE_FALSE(moves.empty());
        for (const Command& c : moves)
            CHECK(c.pace == (s == 1 ? MovePace::Careful : MovePace::Normal));
    }
}

TEST_CASE("delegation: T-DEL-3 Hold slots, sorted") {
    const GameplayGrid grid = openGrid();
    const VictoryConfig vc =
        points({point("H", {100, 100}, PlayerId(0)), point("E", {100, 400}, PlayerId(1))});
    Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
    for (const Vec2 at : {Vec2{60, 60}, Vec2{100, 60}, Vec2{140, 60}})
        m.world.submit(spawn(0, at, unit("edp_rifle_squad")));
    m.world.submit(spawn(1, {480, 480}, kNoUnitType));
    m.step();
    REQUIRE(handOver(m, {0, 1, 2}, 0) == 1);
    CHECK(m.del.groups()[0].task == AiTask::Hold);
    CHECK_FALSE(m.del.groups()[0].hasHoldDir); // fixed at the first think
    m.run(61);
    const auto gs = m.del.groups();
    REQUIRE(gs.size() == 1);
    CHECK(gs[0].holdDir == Vec2{0, 1}); // toward E
    REQUIRE(m.log.size() == 3);
    const Vec2 slots[] = {{90, 100}, {100, 100}, {110, 100}};
    for (std::uint32_t k = 0; k < 3; ++k) {
        CHECK(m.log[k].cmd.squad == k);
        CHECK(m.log[k].cmd.tick == 60);
        CHECK(m.log[k].cmd.type == CommandType::Move);
        CHECK(m.log[k].cmd.target == slots[k]);
    }
    m.run(4000);
    for (std::uint32_t s = 0; s < 3; ++s) {
        const auto cmds = m.commandsFor(s);
        CHECK(cmds.size() <= 2);
        for (std::size_t k = 1; k < cmds.size(); ++k)
            CHECK(cmds[k].cmd.type == CommandType::Face);
    }
}

TEST_CASE("delegation: T-DEL-4 vehicle and garrison in Hold") {
    SUBCASE("(a) the vehicle goes 150 m behind the point, clamped into the map") {
        const GameplayGrid grid = openGrid();
        const VictoryConfig vc =
            points({point("H", {100, 100}, PlayerId(0)), point("E", {100, 400}, PlayerId(1))});
        Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        for (const Vec2 at : {Vec2{60, 60}, Vec2{100, 60}, Vec2{140, 60}})
            m.world.submit(spawn(0, at, unit("edp_rifle_squad")));
        m.world.submit(spawn(1, {480, 480}, kNoUnitType));
        m.world.submit(spawn(0, {100, 20}, unit("adc_mbt")));
        m.step();
        REQUIRE(handOver(m, {0, 1, 2, 4}, 0) == 1);
        m.run(61);
        const auto tank = m.commandsFor(4);
        REQUIRE(tank.size() == 1);
        CHECK(tank[0].cmd.tick == 60);
        CHECK(tank[0].cmd.type == CommandType::Move);
        CHECK(tank[0].cmd.target == Vec2{100, 1});
    }
    // Map 01's demo forces and points, EDP on hold fire; an extra ADC rifle squad (index 14) at the farm.
    const std::uint32_t farm = pointIndex("farm");
    const auto farmMatch = [&] {
        auto m = std::make_unique<Match>(map01Config(1));
        const LoadedScenario& sc = map01().scenario;
        submitScenario(m->world, sc);
        for (std::uint32_t k = 0; k < sc.forces.size(); ++k)
            if (sc.forces[k].player == 1)
                m->world.submit({.player = 1,
                                 .type = CommandType::SetFireMode,
                                 .squad = k,
                                 .fireMode = FireMode::HoldFire});
        m->world.submit(spawn(0, {186, 385}, unit("adc_rifle_squad")));
        return m;
    };
    const std::uint32_t extra = std::uint32_t(map01().scenario.forces.size());
    SUBCASE("(b) a garrisoned holder stays in its building") {
        Vec2 house{};
        bool found = false;
        for (const MapBuilding& b : map01().map.map->buildings)
            if (b.id == "farmhouse") {
                for (const MapPoint& p : b.polygon)
                    house = house + Vec2{Scalar(p.x), Scalar(p.y)};
                house = house * (Scalar(1) / Scalar(b.polygon.size()));
                found = true;
            }
        REQUIRE(found);
        auto m = farmMatch();
        m->world.submit({.player = 0, .type = CommandType::Garrison, .squad = extra, .target = house});
        m->step();
        while (m->world.squads()[extra].garrisonState != GarrisonState::Garrisoned && m->world.tick() < 4000)
            m->step();
        REQUIRE(m->world.squads()[extra].garrisonState == GarrisonState::Garrisoned);
        REQUIRE(handOver(*m, {extra}, farm) == 1);
        CHECK(m->del.groups()[0].task == AiTask::Hold);
        const Tick from = m->world.tick();
        m->run(from + 2000);
        CHECK(m->commandsFor(extra).empty());
        CHECK(m->world.squads()[extra].garrisonState == GarrisonState::Garrisoned);
    }
    SUBCASE("isolation: the same squad in the open is sent to the farm's centre") {
        auto m = farmMatch();
        m->step();
        REQUIRE(handOver(*m, {extra}, farm) == 1);
        m->run(2001);
        const auto cmds = m->commandsFor(extra);
        REQUIRE_FALSE(cmds.empty());
        CHECK(cmds[0].cmd.type == CommandType::Move);
        CHECK(cmds[0].cmd.target == Vec2{206, 385}); // one holder: offset 0
    }
}

TEST_CASE("delegation: T-DEL-5 Take fails") {
    const GameplayGrid grid = openGrid();
    for (const bool home : {true, false}) {
        CAPTURE(home);
        const VictoryConfig vc =
            points({point("H", {100, 100}, home ? std::optional<PlayerId>(0) : std::nullopt),
                    point("N", {100, 400}, std::nullopt)});
        Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
        m.world.submit(spawn(0, {100, 140}, unit("edp_rifle_squad")));
        m.world.submit(spawn(1, {480, 480}, kNoUnitType));
        m.step();
        REQUIRE(handOver(m, {0}, 1) == 1);
        m.run(200);
        const auto& members = m.world.squads()[0].members;
        REQUIRE(members.size() == 8);
        for (std::size_t k = 0; k < 6; ++k)
            WorldTestAccess::kill(m.world, members[k]); // 2 / 8 = 0.25 <= spent_frac 0.34
        m.step();                                       // the think at 200
        REQUIRE(m.events.size() == 1);
        CHECK(m.events[0].type == DelegationEvent::Type::TakeFailed);
        CHECK(m.events[0].group == 1);
        CHECK(m.events[0].point == 1);
        if (home) {
            CHECK(m.events[0].fallback == 0);
            REQUIRE(m.del.groups().size() == 1);
            CHECK(m.del.groups()[0].task == AiTask::Hold);
            CHECK(m.del.groups()[0].point == 0);
            m.run(221);
            const auto cmds = m.commandsFor(0);
            const auto it =
                std::find_if(cmds.begin(), cmds.end(), [](const Logged& l) { return l.cmd.tick == 220; });
            REQUIRE(it != cmds.end());
            CHECK(it->cmd.type == CommandType::Move);
            CHECK(it->cmd.target == Vec2{100, 100});
        } else {
            CHECK(m.events[0].fallback == kNoPoint);
            CHECK(m.del.groups().empty());
            CHECK(m.del.groupOf(0) == 0);
            m.run(2000);
            for (const auto& c : m.replayFor(0))
                CHECK(c.tick <= 200);
        }
    }
}

TEST_CASE("delegation: T-DEL-6 refusals and membership") {
    const GameplayGrid grid = openGrid();
    const VictoryConfig vc =
        points({point("N", {100, 400}, std::nullopt), point("H", {300, 100}, PlayerId(0))});
    Match m({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
    for (std::uint32_t k = 0; k < 10; ++k) // squads 0-9: rifle squads
        m.world.submit(spawn(0, {Scalar(20 + 40 * k), 60}, unit("edp_rifle_squad")));
    m.world.submit(spawn(0, {200, 20}, unit("edp_mg_team")));   // 10
    m.world.submit(spawn(0, {240, 20}, unit("edp_logistics"))); // 11: kind Idle (unarmed truck)
    m.world.submit(spawn(1, {480, 480}, kNoUnitType));          // 12: player 1's
    m.step();

    CHECK(handOver(m, {10}, 0) == 0); // a Take with no line squad
    CHECK(m.del.lastRefusal() == HandOverRefusal::NoRifleSquad);
    CHECK(handOver(m, {10}, 1) == 1); // ... a Hold needs none
    CHECK(m.del.groups()[0].task == AiTask::Hold);
    m.del.release(10);
    CHECK(m.del.groups().empty());
    CHECK(handOver(m, {}, 0) == 0);
    CHECK(m.del.lastRefusal() == HandOverRefusal::NoSquads);
    CHECK(handOver(m, {11, 12}, 0) == 0); // Idle and another player's squad: left out, nothing left
    CHECK(m.del.lastRefusal() == HandOverRefusal::NoSquads);
    CHECK(handOver(m, {0}, 7) == 0);
    CHECK(m.del.lastRefusal() == HandOverRefusal::BadPoint);

    // The Idle squad is left out of a group without comment.
    REQUIRE(handOver(m, {0, 11}, 0) == 1);
    CHECK(m.del.lastRefusal() == HandOverRefusal::None);
    CHECK(m.del.groups()[0].squads == std::vector<std::uint32_t>{0});
    CHECK(m.del.groupOf(11) == 0);
    // Nine groups, then a 10th is refused and changes nothing.
    for (std::uint32_t k = 1; k < 9; ++k)
        REQUIRE(handOver(m, {k}, 0) == k + 1);
    const std::uint64_t nine = m.del.stateHash();
    CHECK(handOver(m, {9}, 0) == 0);
    CHECK(m.del.lastRefusal() == HandOverRefusal::NoFreeGroup);
    CHECK(m.del.stateHash() == nine);
    // A request that empties a group frees its number first (section 2 rule 1).
    CHECK(handOver(m, {4, 9}, 0) == 5);
    CHECK(m.del.groupOf(4) == 5);
    CHECK(m.del.groupOf(9) == 5);
    // Moving a squad from group 1 to group 2 empties and dissolves group 1; its number is free again.
    REQUIRE(handOver(m, {0, 1}, 0) == 1); // group 2 ({1}) is emptied too, group 1 ({0}) re-made as 1
    CHECK(m.del.groups().size() == 8);
    m.del.release(2); // group 3's only squad: dissolved
    CHECK(m.del.groups().size() == 7);
    CHECK(handOver(m, {10, 0}, 0) == 2); // squad 0 leaves group 1 ({0, 1} -> {1}); group 1 stays
    CHECK(m.del.groupOf(0) == 2);
    CHECK(m.del.groupOf(1) == 1);
    CHECK(m.del.groupOf(10) == 2);
}

TEST_CASE("delegation: a group whose squads all die is destroyed") {
    const GameplayGrid grid = openGrid();
    const VictoryConfig vc = points({point("N", {100, 400}, std::nullopt)});
    auto m = takeSetup(grid, vc);
    REQUIRE(handOver(*m, {0}, 0) == 1);
    m->run(50); // a Move is held for tick 60
    for (const auto i : m->world.squads()[0].members)
        WorldTestAccess::kill(m->world, i);
    m->step();
    REQUIRE(m->events.size() == 1);
    CHECK(m->events[0].type == DelegationEvent::Type::GroupDestroyed);
    CHECK(m->events[0].group == 1);
    CHECK(m->del.groups().empty());
    m->run(100);
    CHECK(m->replayFor(0).empty()); // the held Move was discarded unsent
}

TEST_CASE("delegation: T-DEL-7 determinism, no cheating") {
    SUBCASE("(a) map 01: A1 takes the village against the EDP commander") {
        const auto play = [] {
            auto m = std::make_unique<Match>(map01Config(1));
            submitScenario(m->world, map01().scenario);
            m->opponents.emplace_back(1, normal(), 1);
            m->step();
            const std::uint32_t g = handOver(*m, {1, 2, 4, 6}, pointIndex("village"));
            REQUIRE(g == 1);
            m->run(6000);
            return m;
        };
        const auto a = play(), b = play();
        CHECK(a->log.size() > 0);
        CHECK(a->world.replay().commands == b->world.replay().commands);
        CHECK(a->world.stateHash() == b->world.stateHash());
        CHECK(a->del.stateHash() == b->del.stateHash());
        CHECK(a->opponents[0].stateHash() == b->opponents[0].stateHash());
        // No command for the squads the player kept.
        for (const std::uint32_t s : {0u, 3u, 5u})
            CHECK(a->replayFor(s).empty());
        // The replay alone, with no commander and no Delegation, gives the same World.
        const World r = World::fromReplay(a->world.replay(), 6000, map01Config(1));
        CHECK(r.stateHash() == a->world.stateHash());
    }
    SUBCASE("(b) T-AI-5's knowledge firewall, roles swapped") {
        GameplayGrid grid = openGrid();
        for (std::uint32_t y = 196; y < 256; ++y)
            for (std::uint32_t x = 0; x < 60; ++x)
                grid.setTerrain(x, y, TerrainClass::Forest);
        grid.rebuildCosts(tables().terrain);
        const VictoryConfig vc =
            points({point("H", {100, 100}, PlayerId(0)), point("N", {400, 400}, std::nullopt)});
        const std::uint32_t rifle = unit("edp_rifle_squad");
        const auto play = [&](std::optional<Vec2> hidden, std::uint32_t type = kNoUnitType) {
            auto m = std::make_unique<Match>(
                WorldConfig{.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
            m->world.submit(spawn(1, {20, 500}, kNoUnitType));
            m->world.submit(spawn(0, {100, 60}, rifle));
            m->world.submit(spawn(0, {140, 60}, rifle));
            if (hidden) m->world.submit(spawn(1, *hidden, type, 4));
            m->step();
            REQUIRE(handOver(*m, {1, 2}, 1) == 1);
            m->run(6000);
            return m;
        };
        const auto x = play(Vec2{40, 470}), y = play(Vec2{60, 450}), z = play(std::nullopt);
        CHECK(x->log.size() > 0);
        for (const auto* o : {y.get(), z.get()}) {
            REQUIRE(o->log.size() == x->log.size());
            for (std::size_t k = 0; k < x->log.size(); ++k)
                CHECK(o->log[k].cmd == x->log[k].cmd);
            CHECK(o->delHashes == x->delHashes);
        }
        // Isolation: a squad in the open is seen and changes the group's state.
        const auto w = play(Vec2{300, 300}, unit("test_dummy4"));
        CHECK(w->delHashes != x->delHashes);
    }
}

TEST_CASE("delegation: the opponent commander is unchanged by group mode") {
    // An opponent commander never holds commands and has no group fields (its hash and replay are as before:
    // the reference runs prove it; this pins the mechanism).
    const GameplayGrid grid = openGrid();
    const VictoryConfig vc = points({point("N", {100, 400}, std::nullopt)});
    World w({.seed = 1, .data = &tables(), .grid = &grid, .victory = &vc});
    w.submit(spawn(0, {480, 20}, kNoUnitType));
    w.submit(spawn(1, {100, 100}, unit("edp_rifle_squad")));
    Commander c(1, normal(), 1);
    while (w.tick() < 41) {
        c.update(w);
        w.step();
    }
    CHECK(c.number() == 0);
    CHECK(c.outbox().empty());
    CHECK(c.task() == AiTask::None);
    REQUIRE(c.commandsIssued() == 1);
    CHECK(w.replay().commands.back().tick == 40); // submitted at the think at 20 for 40
}
