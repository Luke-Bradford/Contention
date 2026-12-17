// Standalone art check for #916. Link against the same simcore revision as the
// Battle capture. Stdout records movement, stderr gives phase and hash checks.
#include "simcore/data.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/scenario.h"
#include "simcore/world.h"

#include <clocale>
#include <cstdio>
#include <cstring>

namespace {
using namespace simcore;

enum class Run { Hedge, Street, Gun, Gap, Column };

// This follows one section at the same hedge, first to place a charge,
// then with an ordinary fast Move after the blast. Nothing steers the members here.
bool gapTrace(World& world, std::uint32_t engineers, Formation formation) {
    constexpr std::uint32_t squad = 28;
    std::puts("step,id,x,y,column,row,breached,hedge,hedge_state,alive");
    for (Tick tick = 0; tick < 1800; ++tick) {
        if (tick == 1200)
            std::fprintf(stderr, "tick 1200 hash %016llx\n", static_cast<unsigned long long>(world.stateHash()));
        if (tick == 100 && world.squads().size() != squad) {
            std::fprintf(stderr, "expected spawn slot %u, got %zu\n", unsigned(squad), world.squads().size());
            return false;
        }
        if ((tick == 167 || tick == 873) &&
            (squad >= world.squads().size() || world.squads()[squad].members.empty())) {
            std::fprintf(stderr, "missing engineer squad %u at tick %u\n", unsigned(squad), unsigned(tick));
            return false;
        }
        if (tick == 100)
            world.submit(Command{.tick = tick, .type = CommandType::SpawnSquad,
                                 .target = {493, 483}, .unitType = engineers});
        if (tick == 167)
            world.submit(Command{.tick = tick, .type = CommandType::Breach,
                                 .squad = squad, .target = {493, 497}});
        if (tick == 873)
            world.submit(Command{.tick = tick, .type = CommandType::Move,
                                 .squad = squad, .target = {493, 517},
                                 .formation = formation, .pace = MovePace::Fast});
        const auto charges = world.charges().size();
        world.step();
        if (tick < 100) continue;
        if (tick == 100 && world.squads().size() != squad + 1) {
            std::fprintf(stderr, "engineer spawn failed at tick 100 (size %zu)\n", world.squads().size());
            return false;
        }
        if (world.charges().size() != charges) {
            std::fprintf(stderr, "step %u charges %zu gaps %zu", unsigned(tick), world.charges().size(),
                         world.breaches().size());
            for (const auto& gap : world.breaches())
                for (auto c : gap.cells) std::fprintf(stderr, " (%d,%d)", int(c.x), int(c.y));
            std::fputc('\n', stderr);
        }
        if (squad >= world.squads().size() || world.squads()[squad].members.empty()) return false;
        for (auto id : world.squads()[squad].members) {
            if (id >= world.soldierCount() || world.soldierUnitType(id) != engineers) return false;
            const auto p = world.soldierPosition(id);
            const auto c = cellOf(p);
            if (!world.grid()->inBounds(c.x, c.y)) return false;
            const bool hedge = world.grid()->featureAt(c.x, c.y) == Feature::Hedge;
            std::printf("%u,%u,%.4f,%.4f,%d,%d,%d,%d,%d,%d\n", unsigned(tick), unsigned(id), p.x, p.y,
                        int(c.x), int(c.y), int(world.isBreachedCell(c)), int(hedge),
                        int(world.cellState(c, DestructionClass::Hedge)), int(world.soldierAlive(id)));
        }
    }
    std::fprintf(stderr, "tick 1800 hash %016llx\n", static_cast<unsigned long long>(world.stateHash()));
    return world.breaches().size() == 1;
}

bool run(std::uint64_t seed, Run test) {
    const bool vale = test != Run::Hedge;
    auto data = loadDataDirectory("data");
    if (!data.ok()) return false;
    const auto mapFile = vale ? "data/maps/brodek_vale/map.json" : "data/maps/greybox_01/map.json";
    const auto scenarioFile =
        vale ? "data/maps/brodek_vale/scenario_valley.json" : "data/maps/greybox_01/scenario_slice.json";
    auto map = loadMapFile(mapFile, data.tables.terrain);
    auto scenario = loadScenarioFile(scenarioFile, data.tables);
    const Vec2 riflesAt = vale ? Vec2{510, 480} : Vec2{300, 300};
    const Vec2 enemyAt = test == Run::Street ? Vec2{510, 604} : (vale ? Vec2{510, 566} : Vec2{300, 420});
    const Vec2 destination = vale ? Vec2{510, 540} : Vec2{300, 380};
    auto rifles = data.tables.unitIndex("adc_rifle_squad");
    auto enemy = data.tables.unitIndex(test == Run::Street ? "edp_rifle_squad" : "edp_mg_team");
    if (!map.ok() || !scenario.ok()) return false;
    auto& slice = *scenario.scenario;
    auto& field = *map.map;
    World world(WorldConfig{.seed = seed,
                            .data = &data.tables,
                            .grid = &field.grid,
                            .victory = slice.victory ? &*slice.victory : nullptr,
                            .sides = &slice.sides,
                            .buildings = &field.buildings,
                            .props = &field.props,
                            .trees = &field.trees});
    submitScenario(world, slice);
    if (test == Run::Gap || test == Run::Column) {
        auto engineers = data.tables.unitIndex("adc_combat_engineers");
        // The controller sends Auto. Column is a sim-only comparison.
        const auto shape = test == Run::Column ? Formation::Column : Formation::Auto;
        return engineers && gapTrace(world, *engineers, shape);
    }
    if (!rifles || !enemy) return false;
    auto squad = kNoSquad;
    unsigned phase = 0;
    for (Tick tick = 0; tick < 1200; ++tick) {
        // Same three order ticks as the #899 shot. No AI.
        const bool spawning = tick == 100 || tick == 110;
        const auto before = world.squads().size();
        const auto side = static_cast<PlayerId>(tick == 110);
        const auto unit = side ? *enemy : *rifles;
        if (spawning)
            world.submit(Command{.tick = tick,
                                 .player = side,
                                 .type = CommandType::SpawnSquad,
                                 .target = side ? enemyAt : riflesAt,
                                 .unitType = unit});
        if (tick == 167)
            world.submit(
                Command{.tick = tick, .type = CommandType::Move, .squad = squad, .target = destination});
        world.step();
        if (world.tick() != tick + 1) return false;
        if (tick < 100) continue;
        // World::step applies commands for the current tick before advancing the clock.
        if (spawning) {
            if (world.squads().size() != before + 1) return false;
            const auto& added = world.squads().back();
            if (added.owner != side || added.members.empty()) return false;
            for (auto id : added.members)
                if (id >= world.soldierCount() || world.soldierUnitType(id) != unit) return false;
            std::fprintf(stderr, "seed %u step %u squads %zu -> %zu members %zu\n", unsigned(seed),
                         unsigned(tick), before, world.squads().size(), added.members.size());
            if (side == 0) squad = static_cast<std::uint32_t>(before);
        }
        if (squad >= world.squads().size()) return false;
        if (phase != world.squadBoundPhase(squad)) {
            phase = world.squadBoundPhase(squad);
            std::fprintf(stderr, "seed %u tick %u phase %u\n", unsigned(seed), unsigned(tick), phase);
        }
        if (vale) {
            for (const auto& e : world.events()) {
                const char* type = nullptr;
                if (e.type == CombatEventType::Shot) type = "shot";
                if (e.type == CombatEventType::Hit) type = "hit";
                if (e.type == CombatEventType::Kill) type = "kill";
                if (type)
                    std::fprintf(stderr, "seed %u tick %u seq %u %s from %u to %u weapon %u\n",
                                 unsigned(seed), unsigned(e.tick), unsigned(e.seq), type, e.shooter, e.target,
                                 e.weapon);
            }
        }
        for (auto id : world.squads()[squad].members) {
            if (id >= world.soldierCount()) return false;
            auto p = world.soldierPosition(id);
            auto cell = cellOf(p);
            if (!world.grid()->inBounds(cell.x, cell.y)) return false;
            const bool hedge = world.grid()->featureAt(cell.x, cell.y) == Feature::Hedge;
            const bool fieldSouth =
                cell.y > 0 && world.grid()->terrainAt(cell.x, cell.y - 1) == TerrainClass::Field;
            std::printf("%u,%u,%u,%.4f,%.4f,%u,%u,%u,%u,%u\n", unsigned(seed), unsigned(tick), id, p.x, p.y,
                        unsigned(hedge), unsigned(fieldSouth), phase, unsigned(world.soldierRushing(id)),
                        unsigned(world.soldierAlive(id)));
        }
    }
    std::fprintf(stderr, "seed %u tick 1200 hash %016llx\n", unsigned(seed),
                 static_cast<unsigned long long>(world.stateHash()));
    return true;
}
} // namespace

int main(int argc, char** argv) {
    Run test = Run::Hedge;
    if (argc == 2 && std::strcmp(argv[1], "--vale") == 0)
        test = Run::Street;
    else if (argc == 2 && std::strcmp(argv[1], "--vale-mg") == 0)
        test = Run::Gun;
    else if (argc == 2 && std::strcmp(argv[1], "--vale-gap") == 0)
        test = Run::Gap;
    else if (argc == 2 && std::strcmp(argv[1], "--vale-column") == 0)
        test = Run::Column;
    else if (argc != 1)
        return 1;
    if (!std::setlocale(LC_NUMERIC, "C")) return 1;
    if (test == Run::Gap || test == Run::Column) return run(14, test) ? 0 : 1;
    std::puts("seed,step,id,x,y,hedge,field_south,phase,rushing,alive");
    if (test != Run::Hedge) {
        for (unsigned seed = 1; seed <= 16; ++seed)
            if (!run(seed, test)) return 1;
        return 0;
    }
    // First two seeds correspond to the films. The last exercises the drill after #1018.
    int status = 0;
    for (unsigned seed : {1u, 11u, 6u}) {
        if (!run(seed, test)) {
            std::fprintf(stderr, "seed %u trace incomplete\n", seed);
            status = 1;
        }
    }
    return status;
}
