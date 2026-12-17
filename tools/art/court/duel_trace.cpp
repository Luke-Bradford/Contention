// Read-only replay for the two #916 Vale camera tests. Link against the same
// simcore and run with the same data directory as the editor build.
#include "simcore/data.h"
#include "simcore/map.h"
#include "simcore/scenario.h"
#include "simcore/world.h"

#include <cstdio>

namespace {
using namespace simcore;

const char* label(CombatEventType type) {
    using E = CombatEventType;
    switch (type) {
    case E::Shot: return "shot";
    case E::Bounce: return "bounce";
    case E::Penetration: return "penetration";
    case E::Hit: return "hit";
    case E::VehicleDamaged: return "damage";
    case E::CrewBailed: return "bail";
    case E::Kill: return "kill";
    case E::Impact: return "impact";
    default: return nullptr;
    }
}

bool trace(unsigned seed) {
    auto data = loadDataDirectory("data");
    if (!data.ok()) return false;
    auto map = loadMapFile("data/maps/brodek_vale/map.json", data.tables.terrain);
    auto scenario = loadScenarioFile("data/maps/brodek_vale/scenario_valley.json", data.tables);
    const auto own = data.tables.unitIndex("adc_mbt");
    const auto opposing = data.tables.unitIndex("edp_mbt");
    if (!map.ok() || !scenario.ok() || !own || !opposing) return false;

    auto& valley = *scenario.scenario;
    auto& vale = *map.map;
    World world(WorldConfig{.seed = seed,
                            .data = &data.tables,
                            .grid = &vale.grid,
                            .victory = valley.victory ? &*valley.victory : nullptr,
                            .sides = &valley.sides,
                            .buildings = &vale.buildings,
                            .props = &vale.props,
                            .trees = &vale.trees});
    submitScenario(world, valley);
    for (Tick tick = 0; tick < 1200; ++tick) {
        const auto before = world.squads().size();
        const bool spawn = tick == 320 || tick == 360;
        if (spawn) {
            const bool enemy = tick == 360;
            world.submit(Command{.tick = tick,
                                 .player = static_cast<PlayerId>(enemy),
                                 .type = CommandType::SpawnSquad,
                                 .target = enemy ? Vec2{508, 535} : Vec2{512, 501},
                                 .unitType = enemy ? *opposing : *own});
        }
        world.step();
        if (world.tick() != tick + 1 || (spawn && world.squads().size() != before + 1)) return false;
        for (const auto& event : world.events()) {
            if (const char* kind = label(event.type)) {
                // VehicleDamaged can have no shooter or weapon. Keep the raw IDs.
                std::printf("%u,%u,%s,%u,%u,%u,%u,%u\n", seed, tick, kind, event.shooter, event.target,
                            event.weapon, static_cast<unsigned>(event.outcome), event.survived);
            }
        }
    }
    std::fprintf(stderr, "seed=%u tick=%u hash=%016llx\n", seed, world.tick(),
                 static_cast<unsigned long long>(world.stateHash()));
    return true;
}
} // namespace

int main() {
    std::puts("seed,tick,kind,shooter,target,weapon,outcome,survivors");
    return trace(9) && trace(12) ? 0 : 1;
}
