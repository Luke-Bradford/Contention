#include "simcore/scenario.h"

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

World runReferenceScenario(const ReferenceScenario& s) {
    World world({.seed = s.seed, .data = s.data});
    submitReferenceScenario(world, s);
    world.stepN(s.ticks);
    return world;
}

} // namespace simcore
