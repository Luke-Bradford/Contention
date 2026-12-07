// simcli: run the simulation headless. Used for benchmarks, soak tests and
// checking determinism across machines (the same arguments must print the same
// hash on Linux CI, the Windows server and the gaming PC).
//
//   simcli [--seed N] [--squads N] [--size N] [--ticks N] [--every N] [--map METRES] [--data DIR] [--demo 1]
//          [--map-file PATH [--scenario NAME [--advance-to X,Y]]]
//
// --data loads balance data and runs the armed variant: squads are rifle-role units that fight (#12).
// --demo 1 (with --data) runs the mirrored demo skirmish instead, the battle the Unreal view shows (#3).
// --map-file (with --data) loads a vector map (docs/design/maps.md, #90), prints its grid hash and fights
// on it; --scenario NAME places the forces of scenario_NAME.json from the map's folder (no orders).
// --advance-to X,Y (whole metres, with --scenario) orders every squad of both sides to that point on tick 0,
// so the sides meet and fight (#131). With --data, the combat event counts over the run are printed.

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include <filesystem>
#include <optional>
#include <string>

#include "simcore/data.h"
#include "simcore/map.h"
#include "simcore/scenario.h"
#include "simcore/world.h"

using namespace simcore;

int main(int argc, char** argv) {
    std::uint64_t seed = 1;
    std::uint32_t squads = 250, size = 8, ticks = 1200, every = 0, map = 8000;
    std::string dataDir, mapFile, scenarioName;
    std::optional<std::string> advanceTo; // set when given, even if empty (an empty point is rejected)
    bool demo = false;
    if (argc % 2 == 0) {
        std::fprintf(stderr, "option %s needs a value\n", argv[argc - 1]);
        return 2;
    }
    for (int i = 1; i + 1 < argc; i += 2) {
        const char* k = argv[i];
        const auto v = std::strtoull(argv[i + 1], nullptr, 10);
        if (!std::strcmp(k, "--data"))
            dataDir = argv[i + 1];
        else if (!std::strcmp(k, "--map-file"))
            mapFile = argv[i + 1];
        else if (!std::strcmp(k, "--scenario"))
            scenarioName = argv[i + 1];
        else if (!std::strcmp(k, "--advance-to"))
            advanceTo = argv[i + 1];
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
    if ((!mapFile.empty() || !scenarioName.empty()) && (!tables || mapFile.empty())) {
        std::fprintf(stderr, "--map-file needs --data; --scenario needs --map-file\n");
        return 2;
    }
    if (advanceTo && scenarioName.empty()) {
        std::fprintf(stderr, "--advance-to needs --map-file and --scenario\n");
        return 2;
    }
    if (demo && !mapFile.empty()) {
        std::fprintf(stderr,
                     "--demo and --map-file are exclusive (use --scenario demo for the map's demo forces)\n");
        return 2;
    }
    MapLoadResult loadedMap;
    std::optional<LoadedScenario> scenario;
    std::optional<MapPoint> advance;
    if (!mapFile.empty()) {
        loadedMap = loadMapFile(mapFile, tables->terrain);
        for (const auto& e : loadedMap.errors)
            std::fprintf(stderr, "%s\n", e.c_str());
        if (!loadedMap.ok()) return 1;
        if (advanceTo) {
            advance = parseMapPointArg(*advanceTo, loadedMap.map->sizeM);
            if (!advance) {
                std::fprintf(stderr, "--advance-to %s: need X,Y in whole metres inside the %u m map\n",
                             advanceTo->c_str(), loadedMap.map->sizeM);
                return 2;
            }
        }
        std::printf("map %s cells %u grid hash %016llx\n", loadedMap.map->id.c_str(),
                    loadedMap.map->grid.width(), (unsigned long long)loadedMap.map->grid.contentHash());
        if (!scenarioName.empty()) {
            const auto path =
                std::filesystem::path(mapFile).parent_path() / ("scenario_" + scenarioName + ".json");
            auto loaded = loadScenarioFile(path, *tables);
            for (const auto& e : loaded.errors)
                std::fprintf(stderr, "%s\n", e.c_str());
            if (!loaded.ok()) return 1;
            scenario = std::move(loaded.scenario);
        }
    }
    World w({.seed = seed, .data = tables, .grid = loadedMap.map ? &loadedMap.map->grid : nullptr});
    if (!mapFile.empty()) {
        if (scenario) submitScenario(w, *scenario);
        if (advance) submitScenarioAdvance(w, *scenario, *advance);
    } else if (demo) {
        if (!tables || !submitDemoSkirmish(w, *tables)) {
            std::fprintf(stderr, "--demo needs --data with the demo skirmish units\n");
            return 1;
        }
    } else {
        submitReferenceScenario(
            w,
            {.seed = seed, .squads = squads, .size = size, .ticks = ticks, .mapSizeM = map, .data = tables});
    }
    std::size_t shots = 0, hits = 0, kills = 0, coverHits = 0, stateChanges = 0;

    const auto start = std::chrono::steady_clock::now();
    for (std::uint32_t t = 0; t < ticks; ++t) {
        w.step();
        for (const auto& e : w.events()) {
            shots += e.type == CombatEventType::Shot;
            hits += e.type == CombatEventType::Hit;
            kills += e.type == CombatEventType::Kill;
            coverHits += e.type == CombatEventType::CoverHit;
            stateChanges += e.type == CombatEventType::StateChanged;
        }
        if (every && w.tick() % every == 0)
            std::printf("tick %u hash %016llx\n", w.tick(), (unsigned long long)w.stateHash());
    }
    const auto ms =
        std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();

    std::printf("soldiers %zu squads %zu ticks %u\n", w.soldierCount(), w.squads().size(), w.tick());
    if (tables) {
        std::printf("shots %zu kills %zu\n", shots, kills);
        std::printf("hits %zu cover hits %zu suppression changes %zu\n", hits, coverHits, stateChanges);
    }
    std::printf("final hash %016llx\n", (unsigned long long)w.stateHash());
    std::printf("total %.1f ms, %.3f ms/tick (budget at 20 Hz: 50 ms)\n", ms, ms / ticks);
    return 0;
}
