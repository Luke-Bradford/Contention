// simcli: run the simulation headless. Used for benchmarks, soak tests and
// checking determinism across machines (the same arguments must print the same
// hash on Linux CI, the Windows server and the gaming PC).
//
//   simcli [--seed N] [--squads N] [--size N] [--ticks N] [--every N] [--map METRES] [--data DIR] [--demo 1]
//          [--duel 1]
//          [--map-file PATH [--scenario NAME [--advance-to X,Y [--smoke-at TICK]]]]
//
// --data loads balance data and runs the armed variant: squads are rifle-role units that fight (#12).
// --demo 1 (with --data) runs the mirrored demo skirmish instead, the battle the Unreal view shows (#3).
// --duel 1 (with --data) runs the mortar duel (#186, submitMortarDuel) on an open 1,024 m grid: indirect
// fire, ranging and blasts; "launches" and "impacts" count its rounds.
// --map-file (with --data) loads a vector map (docs/design/maps.md, #90), prints its grid hash and fights
// on it; --scenario NAME places the forces of scenario_NAME.json from the map's folder (no orders).
// --advance-to X,Y (whole metres, with --scenario) orders every squad of both sides to that point on tick 0,
// so the sides meet and fight (#131). With --data, the combat event counts over the run are printed.
// --smoke-at TICK (with --advance-to) on that tick orders every squad that still has smoke to use it 20 m
// from its leader toward the advance point (at the point if nearer): grenades and vehicle dischargers (#195,
// combat.md 6.3-6.4). "smoke" counts the launches (SmokeLaunched) and refusals (OrderDropped for Smoke).
// A scenario with a `victory` block plays it (#128): a "victory ..." line gives the outcome, both sides'
// tickets, the point captures and neutralisations over the run, and each point as id:owner:meter:a/b
// (owner "-" = none; a/b = soldiers of side A/B present on the last tick).

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include <filesystem>
#include <optional>
#include <string>
#include <vector>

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
    std::optional<std::uint32_t> smokeAt;
    bool demo = false, duel = false;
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
        else if (!std::strcmp(k, "--smoke-at"))
            smokeAt = std::uint32_t(v);
        else if (!std::strcmp(k, "--demo"))
            demo = v != 0;
        else if (!std::strcmp(k, "--duel"))
            duel = v != 0;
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
    if (smokeAt && !advanceTo) {
        std::fprintf(stderr, "--smoke-at needs --advance-to\n");
        return 2;
    }
    if (demo && !mapFile.empty()) {
        std::fprintf(stderr,
                     "--demo and --map-file are exclusive (use --scenario demo for the map's demo forces)\n");
        return 2;
    }
    if (duel && (!tables || demo || !mapFile.empty())) {
        std::fprintf(stderr, "--duel needs --data and excludes --demo and --map-file\n");
        return 2;
    }
    // --duel: an open 512 x 512 cell (1,024 m) grid, every cell walkable by the data's terrain rules.
    std::optional<GameplayGrid> openGrid;
    if (duel) {
        openGrid = GameplayGrid::create(512, 512);
        openGrid->rebuildCosts(tables->terrain);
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
    const VictoryConfig* victory = scenario && scenario->victory ? &*scenario->victory : nullptr;
    World w({.seed = seed,
             .data = tables,
             .grid = loadedMap.map ? &loadedMap.map->grid : (openGrid ? &*openGrid : nullptr),
             .victory = victory});
    if (!mapFile.empty()) {
        if (scenario) submitScenario(w, *scenario);
        if (advance) submitScenarioAdvance(w, *scenario, *advance);
    } else if (duel) {
        if (!submitMortarDuel(w, *tables)) {
            std::fprintf(stderr, "--duel needs --data with the duel's units\n");
            return 1;
        }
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
    std::size_t shots = 0, hits = 0, kills = 0, coverHits = 0, stateChanges = 0, captured = 0,
                neutralised = 0, launches = 0, impacts = 0, smokes = 0, smokeDropped = 0;

    const auto start = std::chrono::steady_clock::now();
    for (std::uint32_t t = 0; t < ticks; ++t) {
        // --smoke-at: orders from what the World shows now (squads and leaders), like a player, so the run
        // stays a pure function of the command log.
        if (smokeAt && w.tick() == *smokeAt) {
            const Vec2 goal{Scalar(advance->x), Scalar(advance->y)};
            for (std::uint32_t s = 0; s < w.squads().size(); ++s) {
                const Squad& sq = w.squads()[s];
                if (sq.smokeCharges == 0 || sq.leader == kNoSoldier || !w.soldierAlive(sq.leader)) continue;
                const Vec2 from = w.soldierPosition(sq.leader);
                const Scalar len = length(goal - from);
                const Vec2 p = len > Scalar(20) ? from + (goal - from) * (Scalar(20) / len) : goal;
                w.submit({.tick = w.tick(),
                          .player = sq.owner,
                          .type = CommandType::Smoke,
                          .squad = s,
                          .target = p});
            }
        }
        w.step();
        for (const auto& e : w.events()) {
            shots += e.type == CombatEventType::Shot;
            hits += e.type == CombatEventType::Hit;
            kills += e.type == CombatEventType::Kill;
            coverHits += e.type == CombatEventType::CoverHit;
            stateChanges += e.type == CombatEventType::StateChanged;
            captured += e.type == CombatEventType::PointCaptured;
            neutralised += e.type == CombatEventType::PointNeutralised;
            launches += e.type == CombatEventType::RoundLaunched;
            impacts += e.type == CombatEventType::Impact;
            smokes += e.type == CombatEventType::SmokeLaunched;
            smokeDropped += e.type == CombatEventType::OrderDropped && e.order == CommandType::Smoke;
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
        std::printf("launches %zu impacts %zu\n", launches, impacts);              // #186
        if (smokeAt) std::printf("smoke %zu dropped %zu\n", smokes, smokeDropped); // #195
        // Losses per player (#173: the take-cover ablation counts the defenders' dead).
        std::vector<std::size_t> dead;
        for (std::uint32_t i = 0; i < w.soldierCount(); ++i) {
            const PlayerId p = w.soldierOwner(i);
            if (dead.size() <= p) dead.resize(std::size_t(p) + 1, 0);
            dead[p] += !w.soldierAlive(i);
        }
        std::printf("dead by player");
        for (std::size_t p = 0; p < dead.size(); ++p)
            std::printf(" %zu:%zu", p, dead[p]);
        std::printf("\n");
    }
    if (victory) {
        static constexpr const char* kState[] = {"running", "won", "draw"};
        static constexpr const char* kReason[] = {"none", "annihilation", "tickets", "time"};
        const MatchOutcome& o = w.matchOutcome();
        std::printf("victory %s", kState[std::size_t(o.state)]);
        if (o.state == MatchState::Won) std::printf(" player %u", unsigned(o.winner));
        if (o.state != MatchState::Running)
            std::printf(" reason %s tick %u", kReason[std::size_t(o.reason)], o.endTick);
        std::printf(" tickets %u %u captured %zu neutralised %zu points", w.sideTickets(0), w.sideTickets(1),
                    captured, neutralised);
        for (std::uint32_t p = 0; p < w.pointStatus().size(); ++p) {
            const auto owner = w.pointOwnerPlayer(p);
            const std::string who = owner ? std::to_string(*owner) : "-";
            const PointStatus& st = w.pointStatus()[p];
            std::printf(" %s:%s:%d:%u/%u", victory->points[p].id.c_str(), who.c_str(), int(st.meter),
                        st.presentA, st.presentB);
        }
        std::printf("\n");
    }
    std::printf("final hash %016llx\n", (unsigned long long)w.stateHash());
    std::printf("total %.1f ms, %.3f ms/tick (budget at 20 Hz: 50 ms)\n", ms, ms / ticks);
    return 0;
}
