// simcli: run the simulation headless. Used for benchmarks, soak tests and
// checking determinism across machines (the same arguments must print the same
// hash on Linux CI, the Windows server and the gaming PC).
//
//   simcli [--seed N] [--squads N] [--size N] [--ticks N] [--every N]

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "simcore/world.h"

using namespace simcore;

int main(int argc, char** argv) {
    std::uint64_t seed = 1;
    std::uint32_t squads = 250, size = 8, ticks = 1200, every = 0;
    for (int i = 1; i + 1 < argc; i += 2) {
        const char* k = argv[i];
        const auto v = std::strtoull(argv[i + 1], nullptr, 10);
        if (!std::strcmp(k, "--seed")) seed = v;
        else if (!std::strcmp(k, "--squads")) squads = std::uint32_t(v);
        else if (!std::strcmp(k, "--size")) size = std::uint32_t(v);
        else if (!std::strcmp(k, "--ticks")) ticks = std::uint32_t(v);
        else if (!std::strcmp(k, "--every")) every = std::uint32_t(v);
        else { std::fprintf(stderr, "unknown option %s\n", k); return 2; }
    }

    World w({.seed = seed});
    Rng script(seed ^ 0xC0FFEEull);
    const Scalar mapSize = 8000; // 8 km battle map
    for (std::uint32_t s = 0; s < squads; ++s) {
        Command c;
        c.player = PlayerId(s % 2);
        c.type = CommandType::SpawnSquad;
        c.target = {Scalar(script.below(8000)), Scalar(script.below(8000))};
        c.count = size;
        w.submit(c);
    }
    for (Tick t = 20; t < ticks; t += 20) {
        for (std::uint32_t k = 0; k < squads / 10 + 1; ++k) {
            Command c;
            c.tick = t;
            c.squad = script.below(squads);
            c.player = PlayerId(c.squad % 2);
            c.type = CommandType::Move;
            c.target = {Scalar(script.unit() * mapSize), Scalar(script.unit() * mapSize)};
            w.submit(c);
        }
    }

    const auto start = std::chrono::steady_clock::now();
    for (std::uint32_t t = 0; t < ticks; ++t) {
        w.step();
        if (every && w.tick() % every == 0)
            std::printf("tick %u hash %016llx\n", w.tick(), (unsigned long long)w.stateHash());
    }
    const auto ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();

    std::printf("soldiers %zu squads %zu ticks %u\n", w.soldierCount(), w.squads().size(), w.tick());
    std::printf("final hash %016llx\n", (unsigned long long)w.stateHash());
    std::printf("total %.1f ms, %.3f ms/tick (budget at 20 Hz: 50 ms)\n", ms, ms / ticks);
    return 0;
}
