// Win condition, control mode (#128): the T-SCN tests of docs/design/scenarios.md section 11.
#include <doctest/doctest.h>

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

#include "simcore/data.h"
#include "simcore/map.h"
#include "simcore/victory.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const DataTables& realData() {
    static const DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    return r.tables;
}

// scenarios.md 11: one point at (100, 100) radius 10, C = 600, bleed 40, tickets 300, limit 36,000.
VictoryConfig baseConfig() {
    VictoryConfig v;
    v.sideA = 0;
    v.sideB = 1;
    v.tickets = 300;
    v.captureTicks = 600;
    v.bleedTicks = 40;
    v.timeLimitTicks = 36000;
    v.points.push_back({.id = "p0", .name = "P0", .centre = {100, 100}, .radius = 10, .owner = std::nullopt});
    return v;
}

// Three points in a row (T-SCN-5, 7), starting owners as given.
VictoryConfig threePoints(std::optional<PlayerId> o0, std::optional<PlayerId> o1,
                          std::optional<PlayerId> o2) {
    VictoryConfig v = baseConfig();
    v.points.clear();
    const std::optional<PlayerId> owners[] = {o0, o1, o2};
    for (int i = 0; i < 3; ++i)
        v.points.push_back({.id = "p" + std::to_string(i),
                            .name = "P",
                            .centre = {Scalar(100 + 100 * i), 100},
                            .radius = 10,
                            .owner = owners[i]});
    return v;
}

// A generic one-soldier squad (counts as on foot), spawned on tick 0. Returns its squad index (= soldier
// index: every squad here has one soldier).
std::uint32_t spawn(World& w, PlayerId player, Vec2 at) {
    Command c;
    c.player = player;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.count = 1;
    w.submit(c);
    return static_cast<std::uint32_t>(w.replay().commands.size() - 1); // spawns only, in order
}

// The far soldiers of scenarios.md 11, so no one is annihilated. Squads 0 (A) and 1 (B).
void farSoldiers(World& w) {
    spawn(w, 0, {400, 400});
    spawn(w, 1, {450, 450});
}

std::size_t countEvents(const World& w, CombatEventType t) {
    return static_cast<std::size_t>(std::count_if(w.events().begin(), w.events().end(),
                                                  [t](const CombatEvent& e) { return e.type == t; }));
}

// Steps until tick() == n, counting events of type t on the way.
std::size_t stepTo(World& w, Tick n, CombatEventType t) {
    std::size_t seen = 0;
    while (w.tick() < n) {
        w.step();
        seen += countEvents(w, t);
    }
    return seen;
}

std::string readText(const std::filesystem::path& p) {
    std::ifstream in(p, std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

bool hasError(const std::vector<std::string>& errors, const std::string& needle) {
    return std::any_of(errors.begin(), errors.end(),
                       [&](const std::string& e) { return e.find(needle) != std::string::npos; });
}

} // namespace

TEST_CASE("T-SCN-1: one soldier captures a neutral point in C ticks") {
    const VictoryConfig v = baseConfig();
    World w({.seed = 1, .victory = &v, .formations = &testFormations()});
    farSoldiers(w);
    spawn(w, 0, {100, 100});
    CHECK(stepTo(w, 599, CombatEventType::PointCaptured) == 0);
    CHECK(w.pointStatus()[0].meter == 599);
    CHECK(w.pointStatus()[0].owner == PointOwner::None);
    CHECK(w.pointStatus()[0].presentA == 1);
    CHECK(w.pointStatus()[0].presentB == 0);
    w.step();
    CHECK(w.pointStatus()[0].meter == 600);
    CHECK(w.pointStatus()[0].owner == PointOwner::A);
    CHECK(w.pointOwnerPlayer(0) == std::optional<PlayerId>(0));
    REQUIRE(countEvents(w, CombatEventType::PointCaptured) == 1);
    const auto e = std::find_if(w.events().begin(), w.events().end(), [](const CombatEvent& x) {
        return x.type == CombatEventType::PointCaptured;
    });
    CHECK(e->point == 0);
    CHECK(e->player == 0);
    // Held at the full meter: no more events.
    CHECK(stepTo(w, 700, CombatEventType::PointCaptured) == 0);
    CHECK(w.pointStatus()[0].meter == 600);
}

TEST_CASE("T-SCN-2: neutralise, then capture") {
    VictoryConfig v = baseConfig();
    v.points[0].owner = 1;
    World w({.seed = 1, .victory = &v, .formations = &testFormations()});
    CHECK(w.pointStatus()[0].meter == -600);
    CHECK(w.pointStatus()[0].owner == PointOwner::B);
    farSoldiers(w);
    spawn(w, 0, {100, 100});
    CHECK(stepTo(w, 599, CombatEventType::PointNeutralised) == 0);
    w.step();
    CHECK(w.pointStatus()[0].meter == 0);
    CHECK(w.pointStatus()[0].owner == PointOwner::None);
    REQUIRE(countEvents(w, CombatEventType::PointNeutralised) == 1);
    const auto e = std::find_if(w.events().begin(), w.events().end(), [](const CombatEvent& x) {
        return x.type == CombatEventType::PointNeutralised;
    });
    CHECK(e->player == 1); // the previous owner
    CHECK(stepTo(w, 1199, CombatEventType::PointCaptured) == 0);
    CHECK(w.pointStatus()[0].owner == PointOwner::None);
    w.step();
    CHECK(w.pointStatus()[0].owner == PointOwner::A);
    CHECK(countEvents(w, CombatEventType::PointCaptured) == 1);
}

TEST_CASE("T-SCN-3: who counts") {
    const VictoryConfig v = baseConfig();

    SUBCASE("an enemy present contests; killing it frees the meter") {
        World w({.seed = 1, .victory = &v, .formations = &testFormations()});
        farSoldiers(w);
        spawn(w, 0, {100, 100});
        const std::uint32_t enemy = spawn(w, 1, {105, 100});
        w.stepN(200);
        CHECK(w.pointStatus()[0].meter == 0);
        CHECK(w.pointStatus()[0].presentA == 1);
        CHECK(w.pointStatus()[0].presentB == 1);
        WorldTestAccess::kill(w, enemy);
        w.step();
        CHECK(w.pointStatus()[0].meter == 1);
        CHECK(w.pointStatus()[0].presentB == 0);
    }
    SUBCASE("a vehicle alone does not count") {
        const DataTables& data = realData();
        const auto mbt = data.unitIndex("adc_mbt");
        REQUIRE(mbt);
        World w({.seed = 1, .data = &data, .victory = &v});
        spawn(w, 0, {400, 400});
        spawn(w, 1, {4000, 4000}); // out of the tank's reach
        Command c;
        c.player = 0;
        c.type = CommandType::SpawnSquad;
        c.target = {100, 100};
        c.unitType = *mbt;
        w.submit(c);
        w.stepN(100);
        REQUIRE(w.soldierCount() == 3);
        CHECK(w.soldierIsVehicle(2));
        CHECK(w.pointStatus()[0].presentA == 0);
        CHECK(w.pointStatus()[0].meter == 0);
    }
    SUBCASE("on the circle counts, just outside does not, the dead do not") {
        World w({.seed = 1, .victory = &v, .formations = &testFormations()});
        farSoldiers(w);
        const std::uint32_t s = spawn(w, 0, {300, 300});
        w.step();
        CHECK(w.pointStatus()[0].presentA == 0);
        WorldTestAccess::place(w, s, {110, 100}); // distance 10 = radius
        w.step();
        CHECK(w.pointStatus()[0].presentA == 1);
        CHECK(w.pointStatus()[0].meter == 1);
        WorldTestAccess::place(w, s, {Scalar(110.01), 100});
        w.step();
        CHECK(w.pointStatus()[0].presentA == 0);
        CHECK(w.pointStatus()[0].meter == 0); // decays home
        WorldTestAccess::place(w, s, {100, 100});
        WorldTestAccess::kill(w, s);
        w.step();
        CHECK(w.pointStatus()[0].presentA == 0);
    }
    SUBCASE("broken does not count; pinned does") {
        World w({.seed = 1, .victory = &v, .formations = &testFormations()});
        farSoldiers(w);
        const std::uint32_t s = spawn(w, 0, {100, 100});
        w.step();
        CHECK(w.pointStatus()[0].presentA == 1);
        WorldTestAccess::setBroken(w, s, true);
        w.step();
        CHECK(w.pointStatus()[0].presentA == 0);
        WorldTestAccess::setBroken(w, s, false);
        w.step();
        CHECK(w.pointStatus()[0].presentA == 1);

        // Pinned needs the combat rules (a world without them never suppresses, and rallies nothing).
        const DataTables& data = realData();
        World p({.seed = 1, .data = &data, .victory = &v});
        farSoldiers(p);
        Command
            two; // a two-soldier squad (squad 2, soldiers 2 and 3): one pinned keeps the mean below broken
        two.player = 0;
        two.type = CommandType::SpawnSquad;
        two.target = {100, 100};
        two.count = 2;
        p.submit(two);
        p.step();
        REQUIRE(p.pointStatus()[0].presentA == 2);
        WorldTestAccess::setSuppression(p, 2, 70, SuppressionState::Pinned, p.tick(), Vec2{0, 0});
        WorldTestAccess::kill(p, 3);
        p.step();
        REQUIRE(p.soldierSuppressionState(2) == SuppressionState::Pinned);
        REQUIRE_FALSE(p.squads()[2].broken);
        CHECK(p.pointStatus()[0].presentA == 1);
    }
    SUBCASE("a third player's soldiers never count") {
        World w({.seed = 1, .victory = &v, .formations = &testFormations()});
        farSoldiers(w);
        spawn(w, 2, {100, 100});
        w.stepN(10);
        CHECK(w.pointStatus()[0].presentA == 0);
        CHECK(w.pointStatus()[0].presentB == 0);
        CHECK(w.pointStatus()[0].meter == 0);
    }
}

TEST_CASE("T-SCN-4: an empty point decays toward home") {
    SUBCASE("half-captured neutral point runs back to 0") {
        const VictoryConfig v = baseConfig();
        World w({.seed = 1, .victory = &v, .formations = &testFormations()});
        farSoldiers(w);
        const std::uint32_t s = spawn(w, 0, {100, 100});
        w.stepN(300);
        CHECK(w.pointStatus()[0].meter == 300);
        WorldTestAccess::kill(w, s);
        w.stepN(299);
        CHECK(w.pointStatus()[0].meter == 1);
        w.step();
        CHECK(w.pointStatus()[0].meter == 0);
        w.stepN(100);
        CHECK(w.pointStatus()[0].meter == 0);
        CHECK(w.pointStatus()[0].owner == PointOwner::None);
    }
    SUBCASE("an owner pushed partway keeps the point and refills") {
        VictoryConfig v = baseConfig();
        v.points[0].owner = 0;
        World w({.seed = 1, .victory = &v, .formations = &testFormations()});
        farSoldiers(w);
        const std::uint32_t s = spawn(w, 1, {100, 100});
        for (int i = 0; i < 400; ++i) {
            w.step();
            REQUIRE(w.pointStatus()[0].owner == PointOwner::A);
        }
        CHECK(w.pointStatus()[0].meter == 200);
        WorldTestAccess::kill(w, s);
        for (int i = 0; i < 400; ++i) {
            w.step();
            REQUIRE(w.pointStatus()[0].owner == PointOwner::A);
        }
        CHECK(w.pointStatus()[0].meter == 600);
    }
}

TEST_CASE("T-SCN-5: tickets bleed by the difference in points held") {
    SUBCASE("A, A, B: B bleeds 1 per 40 ticks, out at 12,000") {
        const VictoryConfig v = threePoints(0, 0, 1);
        World w({.seed = 1, .victory = &v, .formations = &testFormations()});
        farSoldiers(w);
        w.stepN(39);
        CHECK(w.sideTickets(1) == 300);
        w.step();
        CHECK(w.sideTickets(1) == 299);
        CHECK(w.sideTickets(0) == 300);
        CHECK(stepTo(w, 11999, CombatEventType::MatchEnded) == 0);
        CHECK(w.sideTickets(1) == 1);
        CHECK(w.matchOutcome().state == MatchState::Running);
        w.step();
        CHECK(w.sideTickets(1) == 0);
        CHECK(w.matchOutcome().state == MatchState::Won);
        CHECK(w.matchOutcome().winner == 0);
        CHECK(w.matchOutcome().reason == MatchEndReason::Tickets);
        CHECK(w.matchOutcome().endTick == 12000);
        CHECK(countEvents(w, CombatEventType::MatchEnded) == 1);
        CHECK(w.ticksRemaining() == 0);
    }
    SUBCASE("A, A, A: B out at 4,000") {
        const VictoryConfig v = threePoints(0, 0, 0);
        World w({.seed = 1, .victory = &v, .formations = &testFormations()});
        farSoldiers(w);
        w.stepN(3999);
        CHECK(w.sideTickets(1) == 3);
        w.step();
        CHECK(w.sideTickets(1) == 0);
        CHECK(w.matchOutcome().state == MatchState::Won);
    }
    SUBCASE("A, B, none: no one bleeds") {
        const VictoryConfig v = threePoints(0, 1, std::nullopt);
        World w({.seed = 1, .victory = &v, .formations = &testFormations()});
        farSoldiers(w);
        w.stepN(1000);
        CHECK(w.sideTickets(0) == 300);
        CHECK(w.sideTickets(1) == 300);
        CHECK(w.ticksRemaining() == 35000);
    }
}

TEST_CASE("T-SCN-6: annihilation") {
    const VictoryConfig v = baseConfig();
    SUBCASE("B's last soldiers die on the same step") {
        World w({.seed = 1, .victory = &v, .formations = &testFormations()});
        farSoldiers(w);
        const std::uint32_t b2 = spawn(w, 1, {300, 300});
        w.stepN(10);
        WorldTestAccess::kill(w, 1);
        WorldTestAccess::kill(w, b2);
        w.step();
        CHECK(w.matchOutcome().state == MatchState::Won);
        CHECK(w.matchOutcome().winner == 0);
        CHECK(w.matchOutcome().reason == MatchEndReason::Annihilation);
        CHECK(w.matchOutcome().endTick == 11);
        CHECK(countEvents(w, CombatEventType::MatchEnded) == 1);
    }
    SUBCASE("both sides' last soldiers on the same step: draw") {
        World w({.seed = 1, .victory = &v, .formations = &testFormations()});
        farSoldiers(w);
        w.stepN(10);
        WorldTestAccess::kill(w, 0);
        WorldTestAccess::kill(w, 1);
        w.step();
        CHECK(w.matchOutcome().state == MatchState::Draw);
        CHECK(w.matchOutcome().reason == MatchEndReason::Annihilation);
    }
    SUBCASE("a vehicle keeps its side alive") {
        const DataTables& data = realData();
        const auto mbt = data.unitIndex("edp_mbt");
        REQUIRE(mbt);
        World w({.seed = 1, .data = &data, .victory = &v});
        spawn(w, 0, {4000, 4000}); // out of the tank's reach
        Command c;
        c.player = 1;
        c.type = CommandType::SpawnSquad;
        c.target = {100, 300};
        c.unitType = *mbt;
        w.submit(c);
        w.stepN(50);
        CHECK(w.matchOutcome().state == MatchState::Running);
    }
}

TEST_CASE("T-SCN-7: time limit") {
    SUBCASE("A, A, B: more tickets wins at the limit") {
        VictoryConfig v = threePoints(0, 0, 1);
        v.timeLimitTicks = 2000;
        World w({.seed = 1, .victory = &v, .formations = &testFormations()});
        farSoldiers(w);
        w.stepN(1999);
        CHECK(w.matchOutcome().state == MatchState::Running);
        CHECK(w.ticksRemaining() == 1);
        w.step();
        CHECK(w.sideTickets(1) == 250);
        CHECK(w.sideTickets(0) == 300);
        CHECK(w.matchOutcome().state == MatchState::Won);
        CHECK(w.matchOutcome().winner == 0);
        CHECK(w.matchOutcome().reason == MatchEndReason::Time);
    }
    SUBCASE("A, B: equal tickets draw") {
        VictoryConfig v = threePoints(0, 1, std::nullopt);
        v.points.pop_back();
        v.timeLimitTicks = 2000;
        World w({.seed = 1, .victory = &v, .formations = &testFormations()});
        farSoldiers(w);
        w.stepN(1999);
        CHECK(w.matchOutcome().state == MatchState::Running);
        w.step();
        CHECK(w.matchOutcome().state == MatchState::Draw);
        CHECK(w.matchOutcome().reason == MatchEndReason::Time);
    }
}

TEST_CASE("T-SCN-8: frozen after the end; hash; replay") {
    const VictoryConfig v = threePoints(0, 0, 1);
    World w({.seed = 1, .victory = &v, .formations = &testFormations()});
    farSoldiers(w);
    spawn(w, 1, {300, 100}); // B on its own point: keeps pushing a full meter (no change)
    w.stepN(12000);
    REQUIRE(w.matchOutcome().state == MatchState::Won);
    std::vector<PointStatus> before(w.pointStatus().begin(), w.pointStatus().end());
    const std::uint32_t t0 = w.sideTickets(0), t1 = w.sideTickets(1);
    const MatchOutcome outcome = w.matchOutcome();
    // B walks toward A's first point: movement keeps stepping after the end.
    Command move;
    move.tick = w.tick();
    move.player = 1;
    move.squad = 2;
    move.type = CommandType::Move;
    move.target = {100, 100};
    w.submit(move);
    const Vec2 start = w.soldierPosition(2);
    for (int i = 0; i < 200; ++i) {
        w.step();
        for (const CombatEvent& e : w.events())
            CHECK((e.type != CombatEventType::PointCaptured && e.type != CombatEventType::PointNeutralised &&
                   e.type != CombatEventType::MatchEnded));
    }
    CHECK(w.soldierPosition(2).x < start.x - Scalar(10)); // still moving (1.6 m/s for 10 s)
    for (std::size_t p = 0; p < before.size(); ++p) {
        CHECK(w.pointStatus()[p].meter == before[p].meter);
        CHECK(w.pointStatus()[p].owner == before[p].owner);
    }
    CHECK(w.sideTickets(0) == t0);
    CHECK(w.sideTickets(1) == t1);
    CHECK(w.matchOutcome().state == outcome.state);
    CHECK(w.matchOutcome().endTick == outcome.endTick);

    // The meter alone changes the hash.
    World a({.seed = 1, .victory = &v, .formations = &testFormations()}),
        b({.seed = 1, .victory = &v, .formations = &testFormations()});
    farSoldiers(a);
    farSoldiers(b);
    a.stepN(5);
    b.stepN(5);
    REQUIRE(a.stateHash() == b.stateHash());
    WorldTestAccess::setMeter(b, 2, -599);
    CHECK(a.stateHash() != b.stateHash());

    // Same commands, same hash; a victory config changes the hash, its absence keeps the old one.
    const auto run = [&](const VictoryConfig* cfg) {
        World r({.seed = 7, .victory = cfg, .formations = &testFormations()});
        farSoldiers(r);
        spawn(r, 0, {200, 100});
        r.stepN(1500);
        return r.stateHash();
    };
    CHECK(run(&v) == run(&v));
    CHECK(run(&v) != run(nullptr));
    World sandbox({.seed = 1, .formations = &testFormations()});
    CHECK(sandbox.pointStatus().empty());
    CHECK(sandbox.victory() == nullptr);
    CHECK(sandbox.ticksRemaining() == 0);
    sandbox.step();
    CHECK(sandbox.matchOutcome().state == MatchState::Running); // no soldiers, but no win condition
}

TEST_CASE("T-SCN-9: map 01's victory block loads; bad blocks fail the load") {
    const DataTables& data = realData();
    const auto file = std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/scenario_demo.json";
    const auto r = loadScenarioFile(file, data);
    for (const auto& e : r.errors)
        MESSAGE(e);
    REQUIRE(r.ok());
    REQUIRE(r.scenario->victory);
    const VictoryConfig& v = *r.scenario->victory;
    CHECK(v.sideA == 0);
    CHECK(v.sideB == 1);
    CHECK(v.tickets == 300);
    CHECK(v.captureTicks == 600);
    CHECK(v.bleedTicks == 40);
    CHECK(v.timeLimitTicks == 36000);
    REQUIRE(v.points.size() == 3);
    CHECK(v.points[0].id == "farm");
    CHECK(v.points[0].name == "Farm");
    CHECK(v.points[0].centre == Vec2{206, 385});
    CHECK(v.points[0].radius == 30);
    CHECK(v.points[1].id == "village");
    CHECK(v.points[2].id == "ridge");

    World w({.seed = 1, .data = &data, .victory = &v});
    CHECK(w.sideTickets(0) == 300);
    CHECK(w.sideTickets(1) == 300);
    CHECK(w.pointOwnerPlayer(0) == std::optional<PlayerId>(0));
    CHECK(w.pointStatus()[0].meter == 600);
    CHECK_FALSE(w.pointOwnerPlayer(1).has_value());
    CHECK(w.pointStatus()[1].meter == 0);
    CHECK(w.pointOwnerPlayer(2) == std::optional<PlayerId>(1));
    CHECK(w.pointStatus()[2].meter == -600);
    CHECK(w.ticksRemaining() == 36000);

    const std::string text = readText(file);
    const auto replaced = [&](const std::string& from, const std::string& to) {
        std::string s = text;
        const auto at = s.find(from);
        REQUIRE(at != std::string::npos);
        s.replace(at, from.size(), to);
        return s;
    };
    const auto fails = [&](const std::string& s, const std::string& needle) {
        const auto bad = parseScenarioJson(s, "bad.json", data);
        CHECK_FALSE(bad.ok());
        CHECK_FALSE(bad.scenario.has_value());
        CHECK(hasError(bad.errors, needle));
    };
    SUBCASE("three sides") {
        fails(
            replaced(R"("sides": [)",
                     R"("sides": [{"player": 2, "faction": "psa", "start_zone": [[0, 0], [9, 0], [9, 9]]},)"),
            "exactly two sides");
    }
    SUBCASE("an owner that is not a side's player") {
        fails(replaced(R"("radius_m": 30, "owner": 1})", R"("radius_m": 30, "owner": 5})"),
              "not one of the two sides");
    }
    SUBCASE("a mode other than control") {
        fails(replaced(R"("mode": "control")", R"("mode": "assault")"), "victory.mode");
    }
    SUBCASE("out-of-range numbers and duplicate ids") {
        fails(replaced(R"("capture_s": 30)", R"("capture_s": 0)"), "victory.capture_s");
        fails(replaced(R"("bleed_interval_s": 2)", R"("bleed_interval_s": 2.5)"), "victory.bleed_interval_s");
        fails(replaced(R"({"id": "village")", R"({"id": "farm")"), "listed twice");
        fails(replaced(R"("victory": {)", R"("victory": null, "unused": {)"), "victory: must be an object");
    }
    SUBCASE("without the victory block: no win condition") {
        std::string s = text;
        const auto from = s.find(R"("victory")");
        const auto to = s.find(R"("forces")");
        REQUIRE(from != std::string::npos);
        REQUIRE(to != std::string::npos);
        s.erase(from, to - from);
        const auto plain = parseScenarioJson(s, "plain.json", data);
        for (const auto& e : plain.errors)
            MESSAGE(e);
        REQUIRE(plain.ok());
        CHECK_FALSE(plain.scenario->victory.has_value());
        CHECK(plain.scenario->forces.size() == 14);
    }
}
