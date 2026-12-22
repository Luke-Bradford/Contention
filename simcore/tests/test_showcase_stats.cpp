// simcli --showcase-stats (#1353, docs/design/showcase.md 4): each counter's rule and its limits, on frames
// made by hand, and the reading of a World. The ctest simcli_showcase_stats runs the showcase scenario
// itself through simcli and checks that the flag leaves the final hash alone.

#include <doctest/doctest.h>

#include <cstddef>
#include <cstdint>
#include <initializer_list>
#include <string>
#include <vector>

#include "showcase_stats.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/scenario.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;
using simcli::ShowcaseFrame;
using simcli::ShowcaseSoldier;
using simcli::ShowcaseSquad;
using simcli::ShowcaseStats;

namespace {

// Soldiers 0 and 1 lead the attacker's squads 0 and 1 (four living men each, as the squad rows say), 2 is a
// defender on foot, 3 a defender's vehicle. Everybody is 500 m or more from the vehicle.
struct Rig {
    ShowcaseStats stats{PlayerId(0)};
    std::vector<ShowcaseSoldier> soldiers{{.at = {0, 0}, .attacker = true, .alive = true},
                                          {.at = {0, 10}, .attacker = true, .alive = true},
                                          {.at = {0, 20}, .alive = true},
                                          {.at = {500, 0}, .alive = true, .vehicle = true}};
    std::vector<ShowcaseSquad> squads{{.counted = true, .moving = true, .leader = 0, .living = 4},
                                      {.counted = true, .moving = true, .leader = 1, .living = 4}};

    void step(Tick tick, std::initializer_list<CombatEvent> events = {}) {
        const std::vector<CombatEvent> list(events);
        stats.add({.tick = tick, .events = list, .soldiers = soldiers, .squads = squads});
    }
    // The value after `field` in the line.
    std::string get(const std::string& field) const {
        const std::string line = " " + stats.line() + " ";
        const std::size_t at = line.find(" " + field + " ");
        REQUIRE(at != std::string::npos);
        const std::size_t from = at + field.size() + 2;
        return line.substr(from, line.find(' ', from) - from);
    }
};

CombatEvent section(std::int32_t state) {
    return {.type = CombatEventType::SectionDamaged, .sectionState = state};
}
CombatEvent building(std::int32_t state) {
    return {.type = CombatEventType::BuildingDamaged, .buildingState = state};
}
CombatEvent vehicle(VehicleOutcome outcome) {
    return {.type = CombatEventType::VehicleDamaged, .target = 3, .outcome = outcome};
}
CombatEvent shot(std::uint32_t shooter) {
    return {.type = CombatEventType::Shot, .shooter = shooter};
}
const CombatEvent kEnd{.type = CombatEventType::MatchEnded};

} // namespace

TEST_CASE("showcase-stats: the line of a run in which nothing happened") {
    CHECK(
        ShowcaseStats(PlayerId(3)).line() ==
        "showcase hole -1 storey -1 ko -1 fire -1 both_windows 0 cover -1 cover2 -1 cover_squads 0 smoke -1 "
        "wreck_men 0 attacker 3");
}

TEST_CASE("showcase-stats: hole and storey") {
    Rig r;
    r.step(5, {section(0), building(1)});
    CHECK(r.get("hole") == "-1");
    CHECK(r.get("storey") == "-1");
    r.step(6, {section(1)});
    r.step(7, {section(2), building(2)}); // structural: the upper storey is off without a FloorLost
    r.step(8, {{.type = CombatEventType::FloorLost}});
    CHECK(r.get("hole") == "6");
    CHECK(r.get("storey") == "7");
    Rig floor;
    floor.step(9, {{.type = CombatEventType::FloorLost}});
    CHECK(floor.get("storey") == "9");
}

TEST_CASE("showcase-stats: a knock-out is a death fate, and its men are counted within 20 m at samples") {
    Rig r;
    r.step(10, {vehicle(VehicleOutcome::Mobility), vehicle(VehicleOutcome::Shaken)});
    CHECK(r.get("ko") == "-1");
    r.soldiers[3].at = {600, 0};
    r.step(11, {vehicle(VehicleOutcome::KnockedOut)});
    CHECK(r.get("ko") == "11");
    r.soldiers[3] = {.at = {900, 0}, .alive = true, .vehicle = true}; // the wreck stays at (600, 0)
    r.soldiers[0].at = {600, 5};
    r.step(12); // no sample
    r.soldiers[0].at = {600, 20.5F};
    r.soldiers[1].at = {620, 0}; // exactly 20 m: inside
    r.soldiers[2] = {.at = {600, 1}, .alive = false};
    r.soldiers.push_back({.at = {600, 2}, .alive = true, .vehicle = true});
    r.step(20);
    CHECK(r.get("wreck_men") == "1");
    r.step(40); // the same man again
    CHECK(r.get("wreck_men") == "1");
    r.soldiers[2].alive = true;
    r.step(60); // the other side's man counts too
    CHECK(r.get("wreck_men") == "2");

    Rig brewed; // a wreck made on a sample tick is already one at that sample
    brewed.soldiers[2].at = {500, 3};
    brewed.step(20, {vehicle(VehicleOutcome::BrewedUp)});
    CHECK(brewed.get("ko") == "20");
    CHECK(brewed.get("wreck_men") == "1");
}

TEST_CASE("showcase-stats: fire both ways is counted per 10 s window") {
    Rig r;
    r.step(199, {shot(0)}); // window 0: the attacker only
    r.step(200, {shot(2)}); // window 1: the other side only
    r.step(400);
    CHECK(r.get("both_windows") == "0");
    CHECK(r.get("fire") == "-1");
    r.step(405, {shot(3)});
    r.step(420);
    CHECK(r.get("fire") == "-1");
    r.step(425, {shot(1)});
    CHECK(r.get("both_windows") == "1");
    CHECK(r.get("fire") == "-1"); // read at the next sample
    r.step(440);
    r.step(599, {shot(0), shot(2)});
    r.step(600, {shot(0), shot(2)}); // window 3
    CHECK(r.get("fire") == "440");
    CHECK(r.get("both_windows") == "2");

    Rig edge; // the sample on a window's last boundary reads the window that just ended
    edge.step(190, {shot(0), shot(2)});
    edge.step(200);
    CHECK(edge.get("fire") == "200");
}

TEST_CASE("showcase-stats: a squad arrives in cover after 100 m, halted, half its men in cover") {
    Rig r;
    r.step(20); // the first sample only sets where the leader is
    r.soldiers[0].at = {0, 99};
    r.squads[0].moving = false;
    r.squads[0].inCover = 4;
    r.step(40);
    CHECK(r.get("cover") == "-1"); // 99 m
    r.soldiers[0].at = {0, 98};    // 100 m in total, there and back
    r.squads[0].moving = true;
    r.step(60);
    CHECK(r.get("cover") == "-1"); // still moving
    r.squads[0].moving = false;
    r.squads[0].inCover = 1;
    r.step(80);
    CHECK(r.get("cover") == "-1"); // one of four in cover
    r.squads[0].inCover = 2;
    r.step(90); // no sample
    CHECK(r.get("cover") == "-1");
    r.step(100);
    CHECK(r.get("cover") == "100");
    CHECK(r.get("cover2") == "-1");
    CHECK(r.get("cover_squads") == "1");
    r.step(120); // the same squad does not arrive twice
    CHECK(r.get("cover_squads") == "1");

    r.soldiers[1].at = {150, 10};
    r.squads[1] = {.counted = false, .moving = false, .leader = 1, .living = 4, .inCover = 4};
    r.step(140);
    CHECK(r.get("cover_squads") == "1"); // not one of the attacker's infantry squads
    r.squads[1].counted = true;
    r.step(160); // 150 m in one go, from the last sample that counted it
    CHECK(r.get("cover") == "100");
    CHECK(r.get("cover2") == "160");
    CHECK(r.get("cover_squads") == "2");

    Rig dead; // a squad with no living man (and no leader) never arrives
    dead.step(20);
    dead.soldiers[0].at = {0, 200};
    dead.squads[0] = {.counted = true, .moving = false, .leader = 0, .living = 0};
    dead.squads[1] = {.counted = true, .moving = false, .leader = kNoSoldier, .living = 0};
    dead.step(40);
    CHECK(dead.get("cover_squads") == "0");
}

TEST_CASE("showcase-stats: smoke is a launch or a smoke round's impact") {
    Rig r;
    r.step(30, {{.type = CombatEventType::Impact, .shell = Shell::HE}});
    CHECK(r.get("smoke") == "-1");
    r.step(31, {{.type = CombatEventType::Impact, .shell = Shell::Smoke}});
    r.step(32, {{.type = CombatEventType::SmokeLaunched}});
    CHECK(r.get("smoke") == "31");
    Rig launch;
    launch.step(33, {{.type = CombatEventType::SmokeLaunched}});
    CHECK(launch.get("smoke") == "33");
}

TEST_CASE("showcase-stats: counting stops after the step that ends the match, which still counts") {
    Rig r;
    r.soldiers[2].at = {500, 3};
    r.step(20, {kEnd, section(1), vehicle(VehicleOutcome::KnockedOut), shot(0), shot(2)});
    r.step(40, {building(2), {.type = CombatEventType::SmokeLaunched}});
    CHECK(
        r.stats.line() ==
        "showcase hole 20 storey -1 ko 20 fire 20 both_windows 1 cover -1 cover2 -1 cover_squads 0 smoke -1 "
        "wreck_men 1 attacker 0");
}

TEST_CASE("showcase-stats: afterStep reads the World's shots and knock-outs, and changes nothing") {
    const DataLoadResult data = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(data.ok());
    const auto run = [&](ShowcaseStats* stats, std::size_t& kills) {
        World w({.seed = 1, .data = &data.tables});
        REQUIRE(submitDemoSkirmish(w, data.tables));
        kills = 0;
        while (w.tick() < 1300) {
            w.step();
            for (const CombatEvent& e : w.events())
                kills += e.type == CombatEventType::VehicleDamaged &&
                         (e.outcome == VehicleOutcome::KnockedOut || e.outcome == VehicleOutcome::BrewedUp);
            if (stats) stats->afterStep(w, data.tables);
        }
        return w.stateHash();
    };
    ShowcaseStats stats(PlayerId(1));
    std::size_t kills = 0;
    const std::uint64_t with = run(&stats, kills);
    CHECK(with == run(nullptr, kills));
    const std::string line = stats.line();
    CAPTURE(line);
    CHECK(line.find(" fire -1 ") == std::string::npos);
    CHECK((line.find(" ko -1 ") == std::string::npos) == (kills > 0));
    CHECK(line.ends_with(" attacker 1"));
}

TEST_CASE("showcase-stats: read takes the attacker's infantry squads and their living men in cover") {
    const DataLoadResult data = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(data.ok());
    // Built-up ground everywhere (256 m square): light cover, rank 1, wherever a squad halts.
    auto grid = GameplayGrid::create(128, 128);
    REQUIRE(grid);
    for (std::uint32_t y = 0; y < 128; ++y)
        for (std::uint32_t x = 0; x < 128; ++x)
            grid->setTerrain(x, y, TerrainClass::Urban);
    grid->rebuildCosts(data.tables.terrain);
    World w({.seed = 1, .data = &data.tables, .grid = &*grid});
    const char* const units[] = {"adc_rifle_squad", "adc_mg_team", "edp_rifle_squad"};
    for (std::uint32_t k = 0; k < 3; ++k) {
        const auto unit = data.tables.unitIndex(units[k]);
        REQUIRE(unit);
        const PlayerId player = k < 2 ? 0 : 1;
        const Vec2 at{Scalar(41 + 60 * k), 41};
        w.submit({.player = player, .type = CommandType::SpawnSquad, .target = at, .unitType = *unit});
        w.submit(
            {.player = player, .type = CommandType::SetFireMode, .squad = k, .fireMode = FireMode::HoldFire});
        if (k == 0)
            w.submit(
                {.tick = 1, .player = player, .type = CommandType::Move, .squad = k, .target = {41, 171}});
    }
    ShowcaseStats stats(PlayerId(0));
    while (w.tick() < 40) {
        w.step();
        stats.afterStep(w, data.tables);
    }
    CHECK(stats.read(w, data.tables).squads[0].moving);
    while ((w.squads()[0].moving || w.tick() % 20 != 0) && w.tick() < 6000) {
        w.step();
        stats.afterStep(w, data.tables);
    }
    REQUIRE_FALSE(w.squads()[0].moving);
    const std::size_t men = w.squads()[0].members.size();
    REQUIRE(men > 5);
    const ShowcaseFrame whole = stats.read(w, data.tables);
    REQUIRE(whole.squads.size() == 3);
    CHECK(whole.squads[0].counted);
    CHECK_FALSE(whole.squads[1].counted); // a machine gun team
    CHECK_FALSE(whole.squads[2].counted); // the other side's
    CHECK(whole.squads[0].leader == w.squads()[0].leader);
    CHECK(whole.squads[0].living == men);
    CHECK(whole.squads[0].inCover == men);
    CHECK(w.soldierCoverRank(w.squads()[0].leader) == 1); // light cover is enough
    CHECK(stats.line().find(" cover " + std::to_string(w.tick()) + " cover2 -1 cover_squads 1 ") !=
          std::string::npos);

    // The dead are neither living nor in cover.
    for (std::size_t k = men - 5; k < men; ++k)
        WorldTestAccess::kill(w, w.squads()[0].members[k]);
    const ShowcaseFrame fewer = stats.read(w, data.tables);
    CHECK(fewer.squads[0].living == men - 5);
    CHECK(fewer.squads[0].inCover == men - 5);
    CHECK_FALSE(fewer.soldiers[w.squads()[0].members[men - 1]].alive);
}
