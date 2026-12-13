#include "simcore/scenario.h"

#include <iterator>
#include <vector>

#include "simcore/rng.h"

namespace simcore {

void submitReferenceScenario(World& world, const ReferenceScenario& s) {
    Rng script(s.seed ^ 0xC0FFEEull);
    const Scalar mapSize = Scalar(s.mapSizeM);
    std::vector<std::uint32_t> riflemen; // rifle-role unit indices, file order
    if (s.data)
        for (std::uint32_t u = 0; u < s.data->units.size(); ++u)
            if (s.data->units[u].role == UnitRole::Rifle) riflemen.push_back(u);
    for (std::uint32_t q = 0; q < s.squads; ++q) {
        Command c;
        c.player = PlayerId(q % 2);
        c.type = CommandType::SpawnSquad;
        c.target = {Scalar(script.below(s.mapSizeM)), Scalar(script.below(s.mapSizeM))};
        c.count = s.size;
        if (!riflemen.empty()) c.unitType = riflemen[q % riflemen.size()];
        world.submit(c);
    }
    for (Tick t = 20; t < s.ticks; t += 20) {
        for (std::uint32_t k = 0; k < s.squads / 10 + 1; ++k) {
            Command c;
            c.tick = t;
            c.squad = script.below(s.squads);
            c.player = PlayerId(c.squad % 2);
            c.type = CommandType::Move;
            c.target = {Scalar(script.unit() * mapSize), Scalar(script.unit() * mapSize)};
            world.submit(c);
        }
    }
}

bool submitDemoSkirmish(World& world, const DataTables& data) {
    struct Placement {
        PlayerId player;
        const char* unit;
        Scalar x, y;        // spawn point, metres
        Scalar advanceY;    // move order target (same x)
        std::uint32_t move; // tick the Move is queued for
    };
    // vehicles.md 10.7 (#387, revised by #416): the infantry keep their lines 500 m apart; only the MBTs
    // start 250 m further back, 1,120 m apart, beyond the 900 m at which a stationary MBT is seen, so nobody
    // fires before the advance at tick 40. The MBTs hold in overwatch until tick 1,200 (60 s), then advance,
    // so they join the infantry fight instead of deciding it alone in a tank duel.
    static constexpr std::uint32_t kAdvance = 2 * kTicksPerSecond; // a short pause, then both sides advance
    static constexpr std::uint32_t kMbtAdvance = 60 * kTicksPerSecond;
    static constexpr Placement kForces[] = {
        {0, "adc_rifle_squad", -90, 0, 260, kAdvance},   {0, "adc_rifle_squad", -30, 0, 260, kAdvance},
        {0, "adc_rifle_squad", 30, 0, 260, kAdvance},    {0, "adc_rifle_squad", 90, 0, 260, kAdvance},
        {0, "adc_mg_team", -60, -25, 230, kAdvance},     {0, "adc_at_team", 60, -25, 230, kAdvance},
        {0, "adc_mbt", 0, -310, 200, kMbtAdvance},       {1, "edp_rifle_squad", -90, 500, 240, kAdvance},
        {1, "edp_rifle_squad", -30, 500, 240, kAdvance}, {1, "edp_rifle_squad", 30, 500, 240, kAdvance},
        {1, "edp_rifle_squad", 90, 500, 240, kAdvance},  {1, "edp_mg_team", -60, 525, 270, kAdvance},
        {1, "edp_at_team", 60, 525, 270, kAdvance},      {1, "edp_mbt", 0, 810, 300, kMbtAdvance},
    };
    std::uint32_t types[std::size(kForces)];
    for (std::size_t i = 0; i < std::size(kForces); ++i) {
        const auto idx = data.unitIndex(kForces[i].unit);
        if (!idx) return false;
        types[i] = *idx;
    }
    const auto first = static_cast<std::uint32_t>(world.squads().size());
    for (std::size_t i = 0; i < std::size(kForces); ++i) {
        const Placement& f = kForces[i];
        Command spawn;
        spawn.player = f.player;
        spawn.type = CommandType::SpawnSquad;
        spawn.target = {f.x, f.y};
        spawn.unitType = types[i];
        // vehicles.md 10.7 (#386): player 1 spawns north of player 0, so it faces south toward it.
        if (f.player == 1) spawn.heading = {0, -1};
        world.submit(spawn);
        Command move;
        move.tick = f.move;
        move.player = f.player;
        move.type = CommandType::Move;
        move.squad = first + static_cast<std::uint32_t>(i);
        move.target = {f.x, f.advanceY};
        world.submit(move);
    }
    return true;
}

bool submitMortarDuel(World& world, const DataTables& data) {
    struct Placement {
        PlayerId player;
        const char* unit;
        Vec2 at;
    };
    // Squads first + 0..3 in this order; mortar k fires at the enemy rifle squad's spawn point.
    static constexpr Placement kForces[] = {{0, "psa_mortar_team", {100, 100}},
                                            {0, "adc_rifle_squad", {550, 300}},
                                            {1, "scu_mortar_team", {900, 900}},
                                            {1, "edp_rifle_squad", {900, 300}}};
    std::uint32_t types[std::size(kForces)];
    for (std::size_t i = 0; i < std::size(kForces); ++i) {
        const auto idx = data.unitIndex(kForces[i].unit);
        if (!idx) return false;
        types[i] = *idx;
    }
    const auto first = static_cast<std::uint32_t>(world.squads().size());
    for (std::size_t i = 0; i < std::size(kForces); ++i) {
        Command spawn;
        spawn.player = kForces[i].player;
        spawn.type = CommandType::SpawnSquad;
        spawn.target = kForces[i].at;
        spawn.unitType = types[i];
        world.submit(spawn);
    }
    for (const auto& [mortar, target] : {std::pair{0u, 3u}, std::pair{2u, 1u}}) {
        Command fire;
        fire.tick = 1;
        fire.player = kForces[mortar].player;
        fire.type = CommandType::FireMission;
        fire.squad = first + mortar;
        fire.target = kForces[target].at;
        world.submit(fire);
    }
    return true;
}

World runReferenceScenario(const ReferenceScenario& s) {
    World world({.seed = s.seed, .data = s.data, .formations = s.formations});
    submitReferenceScenario(world, s);
    world.stepN(s.ticks);
    return world;
}

} // namespace simcore
