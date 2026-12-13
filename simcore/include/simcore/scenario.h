#pragma once
// The reference scenario: a scripted battle used for benchmarks and for checking determinism across
// machines and builds. simcli (CMake build) and the Unreal module both run it, and the same parameters
// must give the same final state hash everywhere (ADR-0003).

#include <cstdint>

#include "simcore/world.h"

namespace simcore {

struct ReferenceScenario {
    std::uint64_t seed = 1;
    std::uint32_t squads = 250;
    std::uint32_t size = 8; // soldiers per squad
    std::uint32_t ticks = 1200;
    // Square battle map edge, metres (8 km: the reference recorded in STATUS.md). 0 is allowed and
    // well-defined (Rng::below(0) == 0): every spawn and move target is the origin.
    std::uint32_t mapSizeM = 8000;
    // With data, squads spawn typed and armed: each takes the next rifle-role unit of the data in file
    // order (so `size` is ignored and squad sizes come from the units), and the world fights (#12).
    // Not owned; must outlive the world. Null = the unarmed movement-only scenario.
    const DataTables* data = nullptr;
    // The formation numbers of a run without data (#469; with data, its formations.csv table is used). Not
    // owned; must outlive the world.
    const FormationTable* formations = nullptr;
};

// Queues the scenario's commands (spawns, then a move order wave every 20 ticks) into a fresh world
// created with WorldConfig{.seed = s.seed, .data = s.data, .formations = s.formations}. Does not step the
// world.
void submitReferenceScenario(World& world, const ReferenceScenario& s);

// A small mirrored infantry-and-armour skirmish used for in-engine look-dev and demos: per side four
// rifle squads, a machine gun team, an anti-tank team and an MBT. The infantry start about 500 m apart and
// advance at tick 40; the MBTs start 1,120 m apart and hold until tick 1,200 (vehicles.md 10.7).
// ADC is player 0 (south, y = 0), EDP player 1 (north). Needs data (unit ids from data/units.csv);
// returns false, queuing nothing, if any unit is missing. Call it on a fresh world (move orders address
// squads by index, counting from the squads that exist when it is called). simcli --demo and the Unreal
// battle view run this same function, so their hashes can be compared (ADR-0003).
bool submitDemoSkirmish(World& world, const DataTables& data);

// The indirect-fire reference (#186, indirect-fire.md T-HE-11): on an open map of at least 1,000 m (the World
// must have a grid), per side an 81 mm mortar section and a rifle squad. The rifle squads face each other
// 350 m apart and each mortar fires a FireMission (tick 1) at the enemy rifle squad's spawn point, which its
// own rifle squad observes, so both missions range in. PSA (mortar) + ADC (rifles) are player 0, SCU (mortar)
// + EDP (rifles) player 1. Needs data; returns false, queuing nothing, if a unit is missing. Call it on a
// fresh world. simcli --duel runs it, so Linux and Windows hashes can be compared.
bool submitMortarDuel(World& world, const DataTables& data);

// The firefight fixture (#816, combat.md 3.6.5): two infantry squads on an open 512 x 512 cell (1,024 m)
// grid, side A (player 0, adc_rifle_squad) at (150, 512) heading east, side B (player 1, edp_rifle_squad) at
// (150 + rangeM - 3, 512) heading west and ordered at tick 2 to Move to (150 + rangeM, 512), so it is moving
// when spotting first runs. Cover `Light` makes the urban patch x in [cx/2 - 15, cx/2 + 15], y in
// [cy/2 - 20, cy/2 + 20] cells around that side's centre (cell = floor(m / 2)); `Open` leaves open ground.
// The fight ends on the first SquadBroken or when a squad has no living man, at most maxTicks.
enum class FirefightCover : std::uint8_t { Open, Light };
enum class FirefightEnd : std::uint8_t { None, Broken, Wiped };
struct FirefightResult {
    std::int64_t firstShotTick = -1; // -1: nobody fired
    std::int64_t endTick = -1;       // -1: no end within maxTicks
    FirefightEnd end = FirefightEnd::None;
    std::uint32_t endSquad = 0; // the squad that broke or died (0 = side A, 1 = side B)
    std::uint32_t alive[2] = {0, 0};
    // (endTick - firstShotTick) / kTicksPerSecond; the 400 s the targets count for a seed with no end when
    // the fight has no end or no first shot.
    double durationS = 400;
};
inline constexpr std::uint32_t kFirefightMaxRangeM = 700;
// Runs one seed. Returns false (result untouched) when the data has no combat rules or lacks the two units,
// or rangeM is not 1 to kFirefightMaxRangeM.
bool runFirefight(const DataTables& data, std::uint32_t rangeM, FirefightCover coverA, FirefightCover coverB,
                  std::uint64_t seed, FirefightResult& out, Tick maxTicks = 8000);

// Creates the world, queues the scenario and steps it s.ticks times. Returns the final world.
World runReferenceScenario(const ReferenceScenario& s);

} // namespace simcore
