#include "simcore/scenario.h"

#include "simcore/rng.h"

namespace simcore {

void submitReferenceScenario(World& world, const ReferenceScenario& s) {
    Rng script(s.seed ^ 0xC0FFEEull);
    const Scalar mapSize = 8000; // 8 km battle map
    for (std::uint32_t q = 0; q < s.squads; ++q) {
        Command c;
        c.player = PlayerId(q % 2);
        c.type = CommandType::SpawnSquad;
        c.target = {Scalar(script.below(8000)), Scalar(script.below(8000))};
        c.count = s.size;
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
    World world({.seed = s.seed});
    submitReferenceScenario(world, s);
    world.stepN(s.ticks);
    return world;
}

} // namespace simcore
