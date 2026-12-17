// Standalone art check for #916. Link against the same simcore revision as the
// Battle capture. Stdout records movement, stderr gives phase and hash checks.
#include "simcore/data.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/scenario.h"
#include "simcore/world.h"

#include <clocale>
#include <cstdio>

namespace {
using namespace simcore;

bool run(std::uint64_t seed) {
    auto data = loadDataDirectory("data");
    if (!data.ok()) return false;
    auto map = loadMapFile("data/maps/greybox_01/map.json", data.tables.terrain);
    auto scenario = loadScenarioFile("data/maps/greybox_01/scenario_slice.json", data.tables);
    auto rifles = data.tables.unitIndex("adc_rifle_squad");
    auto mg = data.tables.unitIndex("edp_mg_team");
    if (!map.ok() || !scenario.ok() || !rifles || !mg) return false;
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
    auto squad = kNoSquad;
    unsigned phase = 0;
    for (Tick tick = 0; tick < 1200; ++tick) {
        // Same three order ticks as the #899 shot. No AI.
        const bool spawning = tick == 99 || tick == 109;
        const auto before = world.squads().size();
        const auto side = static_cast<PlayerId>(tick == 109);
        const auto unit = side ? *mg : *rifles;
        if (spawning)
            world.submit(Command{.tick = tick + 1,
                                 .player = side,
                                 .type = CommandType::SpawnSquad,
                                 .target = {300, side ? 420.f : 300.f},
                                 .unitType = unit});
        if (tick == 166)
            world.submit(
                Command{.tick = 167, .type = CommandType::Move, .squad = squad, .target = {300, 380}});
        world.step();
        if (world.tick() != tick + 1) return false;
        if (tick < 100) continue;
        // The spawn command submitted above takes effect on the next step.
        if (tick == 100 || tick == 110) {
            if (world.squads().size() != before + 1) return false;
            const auto& added = world.squads().back();
            const bool enemy = tick == 110;
            if (added.owner != static_cast<PlayerId>(enemy) || added.members.empty()) return false;
            for (auto id : added.members)
                if (id >= world.soldierCount() || world.soldierUnitType(id) != (enemy ? *mg : *rifles))
                    return false;
            if (!enemy) {
                squad = static_cast<std::uint32_t>(before);
                std::fprintf(stderr, "seed %u squad %u members %zu\n", unsigned(seed), squad,
                             added.members.size());
            }
        }
        if (squad >= world.squads().size()) return false;
        if (phase != world.squadBoundPhase(squad)) {
            phase = world.squadBoundPhase(squad);
            std::fprintf(stderr, "seed %u tick %u phase %u\n", unsigned(seed), unsigned(tick), phase);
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

int main() {
    if (!std::setlocale(LC_NUMERIC, "C")) return 1;
    std::puts("seed,step,id,x,y,hedge,field_south,phase,rushing,alive");
    // First two seeds correspond to the films. The last exercises the drill after #1018.
    int status = 0;
    for (unsigned seed : {1u, 11u, 6u}) {
        if (!run(seed)) {
            std::fprintf(stderr, "seed %u trace incomplete\n", seed);
            status = 1;
        }
    }
    return status;
}
