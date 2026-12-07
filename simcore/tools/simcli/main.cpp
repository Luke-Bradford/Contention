// simcli: run the simulation headless. Used for benchmarks, soak tests and
// checking determinism across machines (the same arguments must print the same
// hash on Linux CI, the Windows server and the gaming PC).
//
//   simcli [--seed N] [--squads N] [--size N] [--ticks N] [--every N] [--map METRES] [--data DIR] [--demo 1]
//
// --data loads balance data and runs the armed variant: squads are rifle-role units that fight (#12).
// --demo 1 (with --data) runs the mirrored demo skirmish instead, the battle the Unreal view shows (#3).

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include <string>

#include "simcore/data.h"
#include "simcore/scenario.h"
#include "simcore/world.h"

using namespace simcore;

int main(int argc, char** argv) {
    std::uint64_t seed = 1;
    std::uint32_t squads = 250, size = 8, ticks = 1200, every = 0, map = 8000;
    std::string dataDir;
    bool demo = false;
    for (int i = 1; i + 1 < argc; i += 2) {
        const char* k = argv[i];
        const auto v = std::strtoull(argv[i + 1], nullptr, 10);
        if (!std::strcmp(k, "--data"))
            dataDir = argv[i + 1];
        else if (!std::strcmp(k, "--demo"))
            demo = v != 0;
        else if (!std::strcmp(k, "--map"))
            map = std::uint32_t(v);
        else if (!std::strcmp(k, "--seed"))
            seed = v;
        else if (!std::strcmp(k, "--squads"))
            squads = std::uint32_t(v);
        else if (!std::strcmp(k, "--size"))
            size = std::uint32_t(v);
        else if (!std::strcmp(k, "--ticks"))
            ticks = std::uint32_t(v);
        else if (!std::strcmp(k, "--every"))
            every = std::uint32_t(v);
        else {
            std::fprintf(stderr, "unknown option %s\n", k);
            return 2;
        }
    }

    DataLoadResult data;
    if (!dataDir.empty()) {
        data = loadDataDirectory(dataDir);
        for (const auto& e : data.errors)
            std::fprintf(stderr, "%s\n", e.c_str());
        if (!data.ok()) return 1;
    }
    const DataTables* tables = dataDir.empty() ? nullptr : &data.tables;
    World w({.seed = seed, .data = tables});
    if (demo) {
        if (!tables || !submitDemoSkirmish(w, *tables)) {
            std::fprintf(stderr, "--demo needs --data with the demo skirmish units\n");
            return 1;
        }
    } else {
        submitReferenceScenario(
            w,
            {.seed = seed, .squads = squads, .size = size, .ticks = ticks, .mapSizeM = map, .data = tables});
    }
    std::size_t shots = 0, kills = 0;

    const auto start = std::chrono::steady_clock::now();
    for (std::uint32_t t = 0; t < ticks; ++t) {
        w.step();
        for (const auto& e : w.events()) {
            shots += e.type == CombatEventType::Shot;
            kills += e.type == CombatEventType::Kill;
        }
        if (every && w.tick() % every == 0)
            std::printf("tick %u hash %016llx\n", w.tick(), (unsigned long long)w.stateHash());
    }
    const auto ms =
        std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();

    std::printf("soldiers %zu squads %zu ticks %u\n", w.soldierCount(), w.squads().size(), w.tick());
    if (tables) std::printf("shots %zu kills %zu\n", shots, kills);
    std::printf("final hash %016llx\n", (unsigned long long)w.stateHash());
    std::printf("total %.1f ms, %.3f ms/tick (budget at 20 Hz: 50 ms)\n", ms, ms / ticks);
    return 0;
}
