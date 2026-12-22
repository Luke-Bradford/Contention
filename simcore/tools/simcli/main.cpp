// simcli: run the simulation headless. Used for benchmarks, soak tests and
// checking determinism across machines (the same arguments must print the same
// hash on Linux CI, the Windows server and the gaming PC).
//
//   simcli [--seed N] [--squads N] [--size N] [--ticks N] [--every N] [--map METRES] [--data DIR] [--demo 1]
//          [--formations FILE]
//          [--duel 1] [--drill NAME] [--firefight R,COVER_A,COVER_B [--seeds N]]
//          [--map-file PATH [--scenario NAME [--advance-to X,Y [--smoke-at TICK]]]]
//          [--ai P[,P] [--ai-level NAME]] [--passive P] [--village MODE] [--delegate
//          P:S,S,...:POINT[@TICK]]... [--snapshot-at TICK] [--reversals TICKS] [--breach X,Y] [--arcs 0]
//          [--weather PRESET] [--orders FILE] [--trace N] [--showcase-stats 1]
//
// --orders FILE (with --scenario; #1318) plays the timed order script FILE for the scenario's squads: each
// entry {"tick": T, "squad": S, "order": NAME, ...} is submitted as the Command the HUD sends for that order
// on tick T (orders_file.h lists the orders, their arguments and how a waypoint route is played). The whole
// file is checked first: an unknown order or key, a squad that is not a scenario force, a tick outside
// 0 .. --ticks - 1 or a point off the map exits 2 with a message naming the entry, before anything runs.
// Example plans: simcore/tests/plans/.
// --trace N (#1318; N a whole number up to 999,999,999; 0, the default, is off) prints, after every step
// whose tick is a multiple of N, one "trace" line per squad (orders_file.h traceLines: centroid, alive, mean
// suppression, wounded carried or aboard), and after every step a "trace T sS dropped ORDER" line for each
// OrderDropped event of that step (ORDER: orders_file.h commandName). Read-only: the final hash is the same
// with or without it.
//
// --weather PRESET (with --data; #938, docs/design/weather.md 3.3) gives the World the schedule
// {"start": PRESET} (a combat_rules.json weather.presets key), replacing the scenario's `weather` block if it
// has one; an unknown name exits 2. A run with a schedule (from either) prints "weather start S changes N"
// first. Not with --firefight (exit 2).
//
// --firefight R,COVER_A,COVER_B (with --data; #816, docs/design/combat.md 3.6.5) runs the firefight fixture
// (runFirefight): adc_rifle_squad against edp_rifle_squad R metres apart (an integer, 1 to 700) on an open
// grid, each side on COVER open or light, for seeds --seed .. --seed + N - 1 (--seeds N, 1 to 10,000, default
// 1). Per seed it prints "firefight seed S first_shot T end broken|wiped|none squad Q dur_s D alive A B" (a
// seed with no end counts as 400 s), then "firefight median_s M seeds N a_first F" (F = seeds where side A
// broke or died first). It prints no hash.
//
// --formations FILE (#104, #469): the formation numbers of a run without --data (the movement benchmark),
// default data/formations.csv relative to the working directory. With --data the data's own table is used
// and the option is ignored. simcore has no formation numbers of its own.
//
// --breach X,Y (whole metres, with --scenario; #448, docs/design/engineers.md) on tick 1 gives a Breach at
// that point to every squad of player 0 that has breaching charges (its engineer squads). It prints "breach
// dropped D placed P blasts B gaps G cells C": refused or abandoned orders (OrderDropped for Breach), charges
// placed, charge blasts, gaps opened and the gap cells on the World's grid at the end.
//
// --reversals TICKS (#411) counts walk-backs over the first TICKS ticks: a living soldier's step (position
// change over one tick) is a reversal step when its dot product with the mean of his previous 10 steps is
// below 0, and a walk-back is a run of reversal steps (one starts on a reversal step with none in his 3
// ticks before). It prints "reversals steps N walkbacks W soldiers-3plus M": M soldiers had 3 or more
// walk-backs. Read-only: the final hash is the same with or without it.
//
// --move-stats 1 (#821, docs/research/43-soldier-movement.md section 2) prints "move-stats" lines: the
// footprint (width, depth, nearest mate) of moving squads with 4 or more seekers, the halt spread and cover
// rank shares, how many men under fire stand in the open against their own shooter and have cover within 3
// and 8 cells, and the moving speed, suppressed / pinned share and path-wait share. Read-only: the final
// hash is the same with or without it. (Options take a value, so the flag is `--move-stats 1`.)
// --showcase-stats 1 (with --scenario; #1353, docs/design/showcase.md 4) prints one "showcase" line after the
// run: when each of the showcase fight's five items first happened, and their counts (showcase_stats.h
// defines each field). Read-only like --move-stats; 0, the default, is off, and any other value exits 2.
//
// --snapshot-at TICK (#265) saves the World, every commander and every Delegation between two steps when the
// World reaches TICK, loads them back and runs on with the loaded ones. It prints "snapshot at T bytes N same
// hash" (N = all blobs together), so any run's final hash with it must equal the run without it. Exit 1 if
// a snapshot does not load back.
//
// --data loads balance data and runs the armed variant: squads are rifle-role units that fight (#12).
// --demo 1 (with --data) runs the mirrored demo skirmish instead, the battle the Unreal view shows (#3).
// --duel 1 (with --data) runs the mortar duel (#186, submitMortarDuel) on an open 1,024 m grid: indirect
// fire, ranging and blasts; "launches" and "impacts" count its rounds.
// --drill NAME (with --data; #836, docs/design/drills.md 9) runs a drill fixture on an open 512 x 512 cell
// (1,024 m) grid for 3,000 ticks (the design says 2,400, but the squad reaches the MG's 400 m spotting range
// only at about tick 2,730) and prints one "drill NAME: ..." line. `react`: an adc_rifle_squad at
// (500, 100) ordered to (500, 900) at normal pace, an edp_mg_team at (500, 800) on fire at will, a wall on
// cells (252..258, 205). The line: the first tick the squad is shot at, ContactReact events, men who walked
// to a cover cell during the first pause, the distance moved in it by the man who led at the contact (m), and
// the ticks the first pause ran from and to. `screen` (#838, drills.md 5): an adc_rifle_squad at (300, 300)
// on hold fire with SetScreen on, ordered east to (700, 300); an edp_mg_team at (500, 420) on fire at will; a
// hedge on cells (140..170, 155). `screen_off` is the same run without SetScreen. The line: the drill throws
// (tick, P, and how far P is from the point 10 m from A toward Q, A being 12 m along the leader's route),
// grenades left, squad casualties, and the share of the squad's soldier-ticks within 250 m of the MG whose
// line from the MG is blocked (opacity >= 1 with smoke).
// `casualty` (#839, drills.md 6): an adc_rifle_squad halted at (500, 300) with a wall on cells (240..260,
// 154) (y 308-310 m), an edp_mg_team at (500, 450) on fire at will until tick 600 and then on hold fire, and
// wounded_share 1. The line: wounded, crawls started and how many ended at rank 2, drags started and finished
// (and how many finished at rank 2), the first DragStarted tick and how long after the squad was last shot at
// it came, and Shot events by men who were dragging.
// --drill bound (#837, drills.md 9) is the same set-up for 7,000 ticks (the squad needs about 5,100 to
// reach y = 600 under bounding). The line: bound phases started, the mean length in ticks of A and of B
// phases, the mean leader advance of an A phase (m), the Shot events fired by men while rushers, and the
// tick the leader passes y = 600 with bounding on and with bound.length_m 0 (a second run of the same
// set-up).
// --map-file (with --data) loads a vector map (docs/design/maps.md, #90), prints its grid hash and fights
// on it; --scenario NAME places the forces of scenario_NAME.json from the map's folder (no orders) and gives
// the World its sides' start zones (taking cover guesses the enemy from them, #233).
// --advance-to X,Y (whole metres, with --scenario) orders every squad of both sides to that point on tick 0,
// so the sides meet and fight (#131). With --data, the combat event counts over the run are printed.
// --smoke-at TICK (with --advance-to) on that tick orders every squad that still has smoke to use it 20 m
// from its leader toward the advance point (at the point if nearer): grenades and vehicle dischargers (#195,
// combat.md 6.3-6.4). "smoke" counts the launches (SmokeLaunched) and refusals (OrderDropped for Smoke).
// A scenario with a `victory` block plays it (#128): a "victory ..." line gives the outcome, both sides'
// tickets, the point captures and neutralisations over the run, and each point as id:owner:meter:a/b
// (owner "-" = none; a/b = soldiers of side A/B present on the last tick).
// A scenario with a `crossing` block plays it (#1255, docs/design/crossing.md 4): its forces' wounded spawn
// wounded, and a "crossing ..." line gives the outcome (running, or won by a player with the reason and
// tick), each listed wounded man Wi as treated@TICK, lost@TICK or pending, and each listed vehicle (by force
// index) as across, lost or enroute on the last tick. No commander runs for it: --ai and --delegate are
// refused.
// --ai P[,P] (with --data) runs an opponent commander (#207, docs/design/opponent-ai.md) for each listed
// player, in ascending player order after any scripted commands of the tick and before the step;
// --ai-level NAME picks combat_rules.json ai.levels entry (default: ai.default_level). Prints "ai commands"
// per commander and, with a victory scenario, "ai points": every capture (id:player@tick) and neutralisation
// (id:-@tick) in order. --passive P (with --scenario) sends SetFireMode HoldFire to all of P's scenario
// squads on tick 0 (opponent-ai.md T-AI-1, T-AI-2).
// --arcs 0 (with --data; #929) removes the combat_rules.json `arcs` block, so every unit fires all round at
// once as before arcs.md (the cover and bounding fixtures of the ctests pin their numbers that way).
// --village MODE (with --map-file data/maps/greybox_01/map.json, no --scenario; #226, buildings.md tuning
// ask) garrisons three northern village buildings with player 0 (ADC: a rifle squad in village_house_3, one
// in village_church, the weapons team in village_workshop; Garrison on tick 1) and attacks them from the
// north with player 1 (EDP): MODE 1 two rifle squads; MODE 2 also an HMG vehicle and a heavy mortar section.
// The garrisons walk in from the south (all in by about tick 2,400 on seed 1); the attackers wait at the
// north edge on hold fire until tick 2400, then advance to y = 690 (about 100 m from the houses) firing at
// will, and the mortar shells the three buildings in turn (ticks 3000, 4500, 6000). Prints a "village" line:
// garrison entries, exits and breaks of player 0's squads, and its men still inside on the last tick.
// --delegate P:S,S,...:POINT[@TICK] (with --scenario and a victory block; repeatable; #317,
// docs/design/delegation.md 8) hands player P's squads S (scenario squad indices) to a group commander with
// Take or Hold of the point whose id is POINT, at the start of tick TICK (default 0; the scenario's squads
// spawn during tick 0's step, so a tick-0 hand-over is made at tick 1). P gets one Delegation and must not be
// in --ai; it runs after the opponent commanders (delegation.md 3.1) with --ai-level's level. Prints a
// "delegate" line per player: each hand-over (gN or the refusal), then events (TakeDone done:Q, TakeFailed
// failed:Q>R or Q>-, GroupDestroyed destroyed) with their ticks, the groups left and the Delegation hash.

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include <filesystem>
#include <fstream>
#include <limits>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

#include "simcore/commander.h"
#include "simcore/data.h"
#include "simcore/delegation.h"
#include "simcore/map.h"
#include "simcore/scenario.h"
#include "simcore/world.h"

#include "orders_file.h"
#include "showcase_stats.h"

using namespace simcore;

namespace {

// --delegate P:S,S,...:POINT[@TICK] (see the header). False on a malformed value.
struct DelegateArg {
    PlayerId player = 0;
    std::vector<std::uint32_t> squads;
    std::string point;
    Tick tick = 0;
};
bool digitsOnly(const std::string& t, std::size_t maxLen) {
    return !t.empty() && t.size() <= maxLen && t.find_first_not_of("0123456789") == std::string::npos;
}
std::optional<DelegateArg> parseDelegate(const std::string& a) {
    DelegateArg d;
    const std::size_t c1 = a.find(':');
    const std::size_t c2 = c1 == std::string::npos ? c1 : a.find(':', c1 + 1);
    if (c2 == std::string::npos) return std::nullopt;
    const std::string p = a.substr(0, c1);
    if (!digitsOnly(p, 3) || std::stoul(p) > 255) return std::nullopt;
    d.player = PlayerId(std::stoul(p));
    std::size_t pos = c1 + 1;
    while (pos <= c2) {
        const std::size_t comma = std::min(a.find(',', pos), c2);
        const std::string part = a.substr(pos, comma - pos);
        if (!digitsOnly(part, 9)) return std::nullopt;
        d.squads.push_back(std::uint32_t(std::stoul(part)));
        pos = comma + 1;
    }
    std::string rest = a.substr(c2 + 1);
    if (const std::size_t at = rest.find('@'); at != std::string::npos) {
        const std::string t = rest.substr(at + 1);
        if (!digitsOnly(t, 9)) return std::nullopt;
        d.tick = Tick(std::stoul(t));
        rest.resize(at);
    }
    if (rest.empty()) return std::nullopt;
    d.point = rest;
    return d;
}

// --village (see the header): false, queuing nothing, if a unit or building is missing.
bool submitVillage(World& w, const DataTables& d, const std::vector<MapBuilding>& buildings,
                   std::uint32_t mode) {
    const auto centreOf = [&](const char* id) -> std::optional<Vec2> {
        for (const MapBuilding& b : buildings)
            if (b.id == id) {
                Vec2 sum{};
                for (const MapPoint& p : b.polygon)
                    sum = sum + Vec2{Scalar(p.x), Scalar(p.y)};
                return sum * (Scalar(1) / Scalar(b.polygon.size()));
            }
        return std::nullopt;
    };
    struct Force {
        PlayerId player;
        const char* unit;
        Vec2 at;
        bool heavy; // MODE 2 only
    };
    static constexpr Force kForces[] = {
        {0, "adc_rifle_squad", {470, 410}, false},  {0, "adc_rifle_squad", {513, 410}, false},
        {0, "adc_mg_team", {556, 410}, false},      {1, "edp_rifle_squad", {470, 1000}, false},
        {1, "edp_rifle_squad", {530, 1000}, false}, {1, "edp_ltv", {500, 1005}, true},
        {1, "edp_mortar_team", {500, 1015}, true},
    };
    const char* const homes[] = {"village_house_3", "village_church", "village_workshop"};
    std::vector<Vec2> targets;
    for (const char* h : homes) {
        const auto c = centreOf(h);
        if (!c) return false;
        targets.push_back(*c);
    }
    std::vector<std::uint32_t> types;
    for (const Force& f : kForces) {
        const auto u = d.unitIndex(f.unit);
        if (!u) return false;
        types.push_back(*u);
    }
    auto squad = static_cast<std::uint32_t>(w.squads().size());
    for (std::size_t k = 0; k < std::size(kForces); ++k) {
        const Force& f = kForces[k];
        if (f.heavy && mode < 2) continue;
        w.submit({.player = f.player, .type = CommandType::SpawnSquad, .target = f.at, .unitType = types[k]});
        if (f.player == 0) {
            w.submit({.tick = 1,
                      .player = 0,
                      .type = CommandType::Garrison,
                      .squad = squad,
                      .target = targets[k]});
        } else if (std::strcmp(f.unit, "edp_mortar_team") == 0) {
            for (std::size_t t = 0; t < targets.size(); ++t)
                w.submit({.tick = Tick(3000 + 1500 * t),
                          .player = 1,
                          .type = CommandType::FireMission,
                          .squad = squad,
                          .target = targets[t]});
        } else {
            w.submit({.player = 1,
                      .type = CommandType::SetFireMode,
                      .squad = squad,
                      .fireMode = FireMode::HoldFire});
            w.submit({.tick = 2400,
                      .player = 1,
                      .type = CommandType::Move,
                      .squad = squad,
                      .target = {f.at.x, 690}});
            w.submit({.tick = 2400,
                      .player = 1,
                      .type = CommandType::SetFireMode,
                      .squad = squad,
                      .fireMode = FireMode::FireAtWill});
        }
        ++squad;
    }
    return true;
}

constexpr std::uint64_t kMaxFirefightSeeds =
    10000; // --seeds: a typo (or a negative wrapped by strtoull) is refused

// --firefight (#816): parse "R,COVER_A,COVER_B", run the seeds, print the lines.
int runFirefightMode(const std::string& arg, const std::string& dataDir, std::uint64_t firstSeed,
                     std::uint64_t seedCount) {
    const auto bad = [&] {
        std::fprintf(stderr, "--firefight needs R,COVER_A,COVER_B (R whole metres 1-700; covers open or "
                             "light; --seeds 1-10000)\n");
        return 2;
    };
    const auto c1 = arg.find(','), c2 = c1 == std::string::npos ? c1 : arg.find(',', c1 + 1);
    if (c2 == std::string::npos || arg.find(',', c2 + 1) != std::string::npos || c1 == 0) return bad();
    const std::string range = arg.substr(0, c1), coverA = arg.substr(c1 + 1, c2 - c1 - 1),
                      coverB = arg.substr(c2 + 1);
    if (range.size() > 3 || range.find_first_not_of("0123456789") != std::string::npos) return bad();
    const unsigned r = unsigned(std::strtoul(range.c_str(), nullptr, 10));
    const auto cover = [](const std::string& c, FirefightCover& out) {
        if (c == "open")
            out = FirefightCover::Open;
        else if (c == "light")
            out = FirefightCover::Light;
        else
            return false;
        return true;
    };
    FirefightCover a{}, b{};
    if (r < 1 || r > 700 || !cover(coverA, a) || !cover(coverB, b) || seedCount < 1 ||
        seedCount > kMaxFirefightSeeds)
        return bad();
    if (dataDir.empty()) {
        std::fprintf(stderr, "--firefight needs --data\n");
        return 2;
    }
    const DataLoadResult data = loadDataDirectory(dataDir);
    for (const auto& e : data.errors)
        std::fprintf(stderr, "%s\n", e.c_str());
    if (!data.ok()) return 1;
    std::vector<double> durations;
    std::uint32_t aFirst = 0;
    for (std::uint64_t k = 0; k < seedCount; ++k) {
        FirefightResult res;
        const std::uint64_t seed = firstSeed + k;
        if (!runFirefight(data.tables, r, a, b, seed, res)) {
            std::fprintf(stderr, "--firefight needs --data with combat rules and the units adc_rifle_squad, "
                                 "edp_rifle_squad\n");
            return 1;
        }
        const char* end = res.end == FirefightEnd::Broken  ? "broken"
                          : res.end == FirefightEnd::Wiped ? "wiped"
                                                           : "none";
        std::printf("firefight seed %llu first_shot %lld end %s squad %u dur_s %.1f alive %u %u\n",
                    static_cast<unsigned long long>(seed), static_cast<long long>(res.firstShotTick), end,
                    res.endSquad, res.durationS, res.alive[0], res.alive[1]);
        durations.push_back(res.durationS);
        aFirst += res.end != FirefightEnd::None && res.endSquad == 0;
    }
    std::sort(durations.begin(), durations.end());
    const std::size_t n = durations.size();
    const double median = n % 2 ? durations[n / 2] : (durations[n / 2 - 1] + durations[n / 2]) / 2;
    std::printf("firefight median_s %.1f seeds %zu a_first %u\n", median, n, aFirst);
    return 0;
}

// --move-stats (#821, docs/research/43-soldier-movement.md section 2): read-only metrics of how squads move.
// A "seeker" is a living soldier whose class uses cover, in a squad whose garrison and mount states are None.
struct MoveStats {
    // Footprint of moving squads with 4 or more seekers (every 20th tick).
    double width = 0, depth = 0, mate = 0;
    std::vector<double> widths, depths;
    std::size_t footprints = 0;
    // Halt spread (every 20th tick, halted squads) and cover rank shares at a halt.
    double spread = 0;
    std::size_t haltSquads = 0, haltMen = 0, haltRank1 = 0, haltRank2 = 0;
    // Under fire: seekers of halted squads suppressed within 100 ticks, with a lastThreat.
    std::size_t fireMen = 0, fireRank0 = 0, fireRank2 = 0, fireNear3 = 0, fireNear8 = 0;
    // Pace: seekers of moving squads that do not wait for a path (every tick).
    double speedSum = 0;
    std::size_t paceMen = 0, paceSupp = 0, pacePinned = 0, moveSquadTicks = 0, waitSquadTicks = 0;
    std::vector<Vec2> last; // positions before the step
};

bool isSeeker(const World& w, const Squad& sq, std::uint32_t squadIndex, std::uint32_t m) {
    return w.soldierAlive(m) && w.soldierUsesCover(m) &&
           w.squadGarrison(squadIndex).state == GarrisonState::None &&
           w.squadMount(squadIndex).state == MountState::None && sq.leader != kNoSoldier;
}

// Called after a step: `sample` is true on every 20th tick (footprint, halt, cover), the pace every tick.
void sampleMoveStats(MoveStats& st, const World& w, bool sample) {
    const auto n = static_cast<std::uint32_t>(w.soldierCount());
    for (std::uint32_t s = 0; s < w.squads().size(); ++s) {
        const Squad& sq = w.squads()[s];
        std::vector<std::uint32_t> seekers;
        for (const std::uint32_t m : sq.members)
            if (isSeeker(w, sq, s, m)) seekers.push_back(m);
        if (seekers.empty()) continue;
        const bool waiting = w.squadPathPending(s);
        if (sq.moving) {
            ++st.moveSquadTicks;
            st.waitSquadTicks += waiting;
        }
        if (sq.moving && !waiting)
            for (const std::uint32_t m : seekers) {
                if (m >= st.last.size()) continue;
                st.speedSum += double(length(w.soldierPosition(m) - st.last[m])) * kTicksPerSecond;
                ++st.paceMen;
                const SuppressionState ss = w.soldierSuppressionState(m);
                st.paceSupp += ss == SuppressionState::Suppressed;
                st.pacePinned += ss == SuppressionState::Pinned;
            }
        if (!sample) continue;
        if (sq.moving && !waiting && !sq.broken && seekers.size() >= 4) {
            const Vec2 h = sq.heading, right{h.y, -h.x};
            double x0 = 1e30, x1 = -1e30, y0 = 1e30, y1 = -1e30, mate = 0;
            for (const std::uint32_t m : seekers) {
                const Vec2 p = w.soldierPosition(m);
                const double x = double(p.x * right.x + p.y * right.y), y = double(p.x * h.x + p.y * h.y);
                x0 = std::min(x0, x), x1 = std::max(x1, x), y0 = std::min(y0, y), y1 = std::max(y1, y);
                double near = 1e30;
                for (const std::uint32_t o : seekers)
                    if (o != m) near = std::min(near, double(length(w.soldierPosition(o) - p)));
                mate += near;
            }
            st.widths.push_back(x1 - x0);
            st.depths.push_back(y1 - y0);
            st.width += x1 - x0;
            st.depth += y1 - y0;
            st.mate += mate / double(seekers.size());
            ++st.footprints;
        }
        if (sq.moving) continue;
        Vec2 centre{0, 0};
        for (const std::uint32_t m : seekers)
            centre = centre + w.soldierPosition(m);
        centre = centre * (Scalar(1) / Scalar(seekers.size()));
        double spread = 0;
        for (const std::uint32_t m : seekers) {
            spread += double(length(w.soldierPosition(m) - centre));
            const std::uint32_t rank = w.soldierCoverRank(m);
            ++st.haltMen;
            st.haltRank1 += rank >= 1;
            st.haltRank2 += rank == 2;
            const Tick last = w.soldierLastSuppressedTick(m);
            const auto threat = w.soldierLastThreat(m);
            if (last == kNeverTick || w.tick() - last > 100 || !threat) continue;
            ++st.fireMen;
            const std::uint32_t own = w.soldierCoverRankAgainst(m, *threat);
            st.fireRank0 += own == 0;
            st.fireRank2 += own == 2;
            if (own == 0) {
                st.fireNear3 += w.soldierBestCoverNear(m, *threat, 3) >= 1;
                st.fireNear8 += w.soldierBestCoverNear(m, *threat, 8) >= 1;
            }
        }
        st.spread += spread / double(seekers.size());
        ++st.haltSquads;
    }
    st.last.resize(n);
    for (std::uint32_t i = 0; i < n; ++i)
        st.last[i] = w.soldierPosition(i);
}

double percentile90(std::vector<double> v) {
    if (v.empty()) return 0;
    std::sort(v.begin(), v.end());
    return v[(v.size() - 1) * 9 / 10];
}

void printMoveStats(const MoveStats& st) {
    const auto share = [](std::size_t a, std::size_t b) { return b ? 100.0 * double(a) / double(b) : 0.0; };
    const auto mean = [](double sum, std::size_t n) { return n ? sum / double(n) : 0.0; };
    std::printf("move-stats footprint samples %zu width %.2f (p90 %.2f) depth %.2f (p90 %.2f) mate %.2f\n",
                st.footprints, mean(st.width, st.footprints), percentile90(st.widths),
                mean(st.depth, st.footprints), percentile90(st.depths), mean(st.mate, st.footprints));
    std::printf("move-stats halt squads %zu spread %.2f men %zu rank1+ %.1f%% rank2 %.1f%%\n", st.haltSquads,
                mean(st.spread, st.haltSquads), st.haltMen, share(st.haltRank1, st.haltMen),
                share(st.haltRank2, st.haltMen));
    std::printf("move-stats under-fire men %zu rank0 %.1f%% rank2 %.1f%% of rank0: cover within 3 cells "
                "%.1f%% within 8 cells %.1f%%\n",
                st.fireMen, share(st.fireRank0, st.fireMen), share(st.fireRank2, st.fireMen),
                share(st.fireNear3, st.fireRank0), share(st.fireNear8, st.fireRank0));
    std::printf("move-stats pace soldier-ticks %zu speed %.2f m/s suppressed %.1f%% pinned %.1f%% "
                "path-wait %.1f%%\n",
                st.paceMen, mean(st.speedSum, st.paceMen), share(st.paceSupp, st.paceMen),
                share(st.pacePinned, st.paceMen), share(st.waitSquadTicks, st.moveSquadTicks));
}

CellXY cellAt(Vec2 p) { // a cell is 2 m square
    return {std::int32_t(p.x / 2), std::int32_t(p.y / 2)};
}

// --drill casualty (drills.md 9, #839): see the header. Squad 0 is the rifle squad, squad 1 the MG team.
bool submitDrillCasualty(World& w, const DataTables& d) {
    const auto rifle = d.unitIndex("adc_rifle_squad");
    const auto mg = d.unitIndex("edp_mg_team");
    if (!rifle || !mg) return false;
    w.submit({.player = 0, .type = CommandType::SpawnSquad, .target = {500, 300}, .unitType = *rifle});
    w.submit({.player = 1, .type = CommandType::SpawnSquad, .target = {500, 450}, .unitType = *mg});
    w.submit({.tick = 600,
              .player = 1,
              .type = CommandType::SetFireMode,
              .squad = 1,
              .fireMode = FireMode::HoldFire});
    return true;
}

bool isScreenDrill(const std::string& name) {
    return name == "screen" || name == "screen_off";
}

// --drill screen (drills.md 9, #838): see the header. Squad 0 is the rifle squad, squad 1 the MG team.
bool submitDrillScreen(World& w, const DataTables& d, bool option) {
    const auto rifle = d.unitIndex("adc_rifle_squad");
    const auto mg = d.unitIndex("edp_mg_team");
    if (!rifle || !mg) return false;
    w.submit({.player = 0, .type = CommandType::SpawnSquad, .target = {300, 300}, .unitType = *rifle});
    w.submit({.player = 1, .type = CommandType::SpawnSquad, .target = {500, 420}, .unitType = *mg});
    w.submit({.player = 0, .type = CommandType::SetFireMode, .squad = 0, .fireMode = FireMode::HoldFire});
    if (option) w.submit({.player = 0, .type = CommandType::SetScreen, .squad = 0, .on = true});
    w.submit({.player = 0,
              .type = CommandType::Move,
              .squad = 0,
              .target = {700, 300},
              .formation = Formation::Wedge,
              .pace = MovePace::Normal});
    return true;
}

// The point `ahead` metres along a route (the leader's look-ahead, as World's own alongRoute walks it).
Vec2 routePoint(const std::vector<Vec2>& path, std::uint32_t next, Vec2 from, Vec2 aim, Scalar ahead) {
    Vec2 to = aim;
    for (std::size_t k = next;;) {
        const Scalar len = length(to - from);
        if (len >= ahead) return len > 0 ? from + (to - from) * (ahead / len) : to;
        ahead -= len;
        from = to;
        if (++k >= path.size()) return to;
        to = path[k];
    }
}

// --drill react (drills.md 9): see the header. Squad 0 is the rifle squad, squad 1 the MG team.
bool submitDrillReact(World& w, const DataTables& d) {
    const auto rifle = d.unitIndex("adc_rifle_squad");
    const auto mg = d.unitIndex("edp_mg_team");
    if (!rifle || !mg) return false;
    w.submit({.player = 0, .type = CommandType::SpawnSquad, .target = {500, 100}, .unitType = *rifle});
    w.submit({.player = 1, .type = CommandType::SpawnSquad, .target = {500, 800}, .unitType = *mg});
    w.submit({.player = 0,
              .type = CommandType::Move,
              .squad = 0,
              .target = {500, 900},
              .formation = Formation::Wedge,
              .pace = MovePace::Normal});
    return true;
}

} // namespace

int main(int argc, char** argv) {
    std::uint64_t seed = 1;
    std::uint32_t squads = 250, size = 8, ticks = 1200, every = 0, map = 8000;
    std::string dataDir, mapFile, scenarioName, formationsFile = "data/formations.csv", drillName;
    std::optional<std::string> advanceTo; // set when given, even if empty (an empty point is rejected)
    std::optional<std::string> breachArg;
    std::optional<std::uint32_t> smokeAt, snapshotAt, reversalTicks;
    std::optional<std::string> aiArg, aiLevel, firefightArg, weatherArg, ordersArg;
    std::uint32_t trace = 0; // --trace N (#1318)
    std::uint64_t seedCount = 1;
    std::optional<std::uint32_t> passive, village;
    std::vector<std::string> delegateArgs;
    bool demo = false, duel = false, moveStats = false, showcase = false;
    bool noArcs =
        false; // --arcs 0 (#929): drop the combat_rules.json `arcs` block (units fire all round at once)
    if (argc % 2 == 0) {
        std::fprintf(stderr, "option %s needs a value\n", argv[argc - 1]);
        return 2;
    }
    for (int i = 1; i + 1 < argc; i += 2) {
        const char* k = argv[i];
        const auto v = std::strtoull(argv[i + 1], nullptr, 10);
        if (!std::strcmp(k, "--data"))
            dataDir = argv[i + 1];
        else if (!std::strcmp(k, "--formations"))
            formationsFile = argv[i + 1];
        else if (!std::strcmp(k, "--map-file"))
            mapFile = argv[i + 1];
        else if (!std::strcmp(k, "--scenario"))
            scenarioName = argv[i + 1];
        else if (!std::strcmp(k, "--advance-to"))
            advanceTo = argv[i + 1];
        else if (!std::strcmp(k, "--breach"))
            breachArg = argv[i + 1];
        else if (!std::strcmp(k, "--drill"))
            drillName = argv[i + 1];
        else if (!std::strcmp(k, "--smoke-at"))
            smokeAt = std::uint32_t(v);
        else if (!std::strcmp(k, "--snapshot-at"))
            snapshotAt = std::uint32_t(v);
        else if (!std::strcmp(k, "--reversals"))
            reversalTicks = std::uint32_t(v);
        else if (!std::strcmp(k, "--firefight"))
            firefightArg = argv[i + 1];
        else if (!std::strcmp(k, "--weather"))
            weatherArg = argv[i + 1];
        else if (!std::strcmp(k, "--orders"))
            ordersArg = argv[i + 1];
        else if (!std::strcmp(k, "--trace")) {
            // #1318 (review lesson 63, 74): digits only and capped before the narrowing.
            if (!digitsOnly(argv[i + 1], 9)) {
                std::fprintf(stderr, "--trace %s: need a whole number of ticks, 0 to 999999999\n",
                             argv[i + 1]);
                return 2;
            }
            trace = std::uint32_t(v);
        } else if (!std::strcmp(k, "--seeds"))
            seedCount = v;
        else if (!std::strcmp(k, "--ai"))
            aiArg = argv[i + 1];
        else if (!std::strcmp(k, "--ai-level"))
            aiLevel = argv[i + 1];
        else if (!std::strcmp(k, "--delegate"))
            delegateArgs.push_back(argv[i + 1]);
        else if (!std::strcmp(k, "--passive"))
            passive = std::uint32_t(v);
        else if (!std::strcmp(k, "--village"))
            village = std::uint32_t(v);
        else if (!std::strcmp(k, "--move-stats"))
            moveStats = v != 0;
        else if (!std::strcmp(k, "--showcase-stats")) {
            const std::string on = argv[i + 1];
            if (on != "0" && on != "1") {
                std::fprintf(stderr, "--showcase-stats %s: need 0 or 1\n", argv[i + 1]);
                return 2;
            }
            showcase = on == "1";
        } else if (!std::strcmp(k, "--arcs"))
            noArcs = v == 0;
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
    if (firefightArg && weatherArg) {
        std::fprintf(stderr, "--weather excludes --firefight\n");
        return 2;
    }
    if (firefightArg) return runFirefightMode(*firefightArg, dataDir, seed, seedCount);
    // #96: the World ignores a spawn above its caps, which would leave a benchmark quietly short of squads.
    if (size > std::uint32_t(kMaxSquadSize) || squads > kMaxSquads ||
        std::uint64_t(squads) * size > kMaxSoldiers) {
        // One specifier for all three: each is cast to unsigned, whatever its constant's type.
        std::fprintf(stderr, "--size is at most %u, --squads at most %u, and --squads x --size at most %u\n",
                     unsigned(kMaxSquadSize), unsigned(kMaxSquads), unsigned(kMaxSoldiers));
        return 2;
    }

    DataLoadResult data;
    if (!dataDir.empty()) {
        data = loadDataDirectory(dataDir);
        for (const auto& e : data.errors)
            std::fprintf(stderr, "%s\n", e.c_str());
        if (!data.ok()) return 1;
    }
    // --arcs 0 (#929, arcs.md 2): the run without the arcs block, for fixtures about something else (cover,
    // bounding) whose numbers were pinned before crew weapons had arcs and set-up.
    if (noArcs && data.tables.combat) data.tables.combat->arcs = ArcRules{};
    // --drill casualty: every infantry casualty is wounded (drills.md 9), set before the World reads the
    // data.
    if (drillName == "casualty" && data.tables.combat) data.tables.combat->drills.casWoundedShare = Scalar(1);
    const DataTables* tables = dataDir.empty() ? nullptr : &data.tables;
    // #469: a run without --data still needs formation numbers; read them from formations.csv.
    DataLoadResult formationData;
    if (dataDir.empty()) {
        std::ifstream in(formationsFile, std::ios::binary);
        std::ostringstream text;
        text << in.rdbuf();
        if (!in) {
            std::fprintf(stderr, "cannot read %s (--formations FILE, or run from the repository root)\n",
                         formationsFile.c_str());
            return 1;
        }
        parseFormationsCsv(text.str(), formationsFile, formationData);
        for (const auto& e : formationData.errors)
            std::fprintf(stderr, "%s\n", e.c_str());
        if (!formationData.ok() || !formationData.tables.formations) return 1;
    }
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
    if (breachArg && scenarioName.empty()) {
        std::fprintf(stderr, "--breach needs --map-file and --scenario\n");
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
    if (!drillName.empty() && (!tables || demo || duel || !mapFile.empty() ||
                               (drillName != "react" && drillName != "casualty" && drillName != "bound" &&
                                !isScreenDrill(drillName)))) {
        std::fprintf(
            stderr,
            "--drill needs --data, one of: react, bound, screen, screen_off, casualty; it excludes --demo, "
            "--duel and --map-file\n");
        return 2;
    }
    // drills.md 9 says 2,400: contact comes at about tick 2,730, and the leader needs about 5,100 ticks to
    // reach y = 600 under bounding.
    if (!drillName.empty()) ticks = drillName == "bound" ? 7000 : 3000;
    // --duel and --drill: an open 512 x 512 cell (1,024 m) grid, every cell walkable by the data's terrain
    // rules; --drill react adds its wall on cells (252..258, 205).
    std::optional<GameplayGrid> openGrid;
    if (duel || !drillName.empty()) {
        openGrid = GameplayGrid::create(512, 512);
        if (drillName == "react")
            for (std::uint32_t x = 252; x <= 258; ++x)
                openGrid->setFeature(x, 205, Feature::Wall);
        if (drillName == "casualty")
            for (std::uint32_t x = 240; x <= 260; ++x)
                openGrid->setFeature(x, 154, Feature::Wall);
        if (isScreenDrill(drillName))
            for (std::uint32_t x = 140; x <= 170; ++x)
                openGrid->setFeature(x, 155, Feature::Hedge);
        openGrid->rebuildCosts(tables->terrain);
    }
    MapLoadResult loadedMap;
    std::optional<LoadedScenario> scenario;
    std::optional<MapPoint> advance, breachAt;
    if (!mapFile.empty()) {
        loadedMap =
            loadMapFile(mapFile, tables->terrain, tables->combat ? &tables->combat->destruction : nullptr);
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
        if (breachArg) {
            breachAt = parseMapPointArg(*breachArg, loadedMap.map->sizeM);
            if (!breachAt) {
                std::fprintf(stderr, "--breach %s: need X,Y in whole metres inside the %u m map\n",
                             breachArg->c_str(), loadedMap.map->sizeM);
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
    if (village && (mapFile.empty() || scenario || *village < 1 || *village > 2)) {
        std::fprintf(stderr, "--village needs --map-file, no --scenario, and MODE 1 or 2\n");
        return 2;
    }
    // --orders (#1318): the whole file is read and checked before anything runs.
    std::optional<simcli::OrderPlayer> orderPlayer;
    if (ordersArg) {
        if (!scenario) {
            std::fprintf(stderr, "--orders needs --map-file and --scenario\n");
            return 2;
        }
        std::ifstream in(*ordersArg, std::ios::binary);
        std::ostringstream text;
        text << in.rdbuf();
        if (!in) {
            std::fprintf(stderr, "--orders %s: cannot read the file\n", ordersArg->c_str());
            return 2;
        }
        simcli::OrdersScope scope{.mapSizeM = loadedMap.map->sizeM, .ticks = ticks};
        for (const ScenarioForce& f : scenario->forces)
            scope.forcePlayers.push_back(f.player);
        std::string why;
        auto entries = simcli::parseOrders(text.str(), scope, why);
        if (!entries) {
            std::fprintf(stderr, "--orders %s: %s\n", ordersArg->c_str(), why.c_str());
            return 2;
        }
        orderPlayer.emplace(std::move(*entries), scope.forcePlayers);
    }
    std::optional<simcli::ShowcaseStats> showcaseStats; // --showcase-stats (#1353)
    if (showcase) {
        if (!scenario || scenario->forces.empty()) {
            std::fprintf(stderr, "--showcase-stats needs --map-file and a --scenario with forces\n");
            return 2;
        }
        showcaseStats.emplace(scenario->forces[0].player);
    }
    if (passive && (!scenario || *passive > 255)) {
        std::fprintf(stderr, "--passive needs --scenario and a player id\n");
        return 2;
    }
    if (aiLevel && !aiArg && delegateArgs.empty()) {
        std::fprintf(stderr, "--ai-level needs --ai or --delegate\n");
        return 2;
    }
    // --ai: "P" or "P,P", whole player ids 0..255, listed once each; commanders run in ascending order.
    std::vector<PlayerId> aiPlayers;
    if (aiArg) {
        const std::string& a = *aiArg;
        bool good = !a.empty() && tables && tables->combat;
        std::size_t pos = 0;
        while (good && pos <= a.size()) {
            const std::size_t comma = std::min(a.find(',', pos), a.size());
            const std::string part = a.substr(pos, comma - pos);
            good = !part.empty() && part.size() <= 3 &&
                   part.find_first_not_of("0123456789") == std::string::npos && std::stoul(part) <= 255;
            if (good) aiPlayers.push_back(PlayerId(std::stoul(part)));
            pos = comma + 1;
        }
        std::sort(aiPlayers.begin(), aiPlayers.end());
        good = good && std::adjacent_find(aiPlayers.begin(), aiPlayers.end()) == aiPlayers.end();
        if (!good) {
            std::fprintf(stderr, "--ai %s: need --data and P or P,P (player ids 0-255, each once)\n",
                         a.c_str());
            return 2;
        }
        if (!tables->combat->ai.level(aiLevel.value_or(""))) {
            std::fprintf(stderr, "--ai-level %s: no such level in combat_rules.json ai.levels\n",
                         aiLevel.value_or(tables->combat->ai.defaultLevel).c_str());
            return 2;
        }
    }
    const VictoryConfig* victory = scenario && scenario->victory ? &*scenario->victory : nullptr;
    // #1255 (crossing.md 3): nothing starts a commander for a crossing scenario.
    const CrossingConfig* crossing = scenario && scenario->crossing ? &*scenario->crossing : nullptr;
    if (crossing && (aiArg || !delegateArgs.empty())) {
        std::fprintf(stderr, "--ai and --delegate: a crossing scenario runs no commander\n");
        return 2;
    }
    // #938 (weather.md 3.3): --weather replaces the scenario's schedule with its one preset.
    std::optional<WeatherConfig> weatherOverride;
    if (weatherArg) {
        if (tables && tables->combat)
            weatherOverride = weatherFromPreset(tables->combat->weather, *weatherArg);
        if (!weatherOverride) {
            std::fprintf(stderr, "--weather %s: need --data and a combat_rules.json weather.presets key\n",
                         weatherArg->c_str());
            return 2;
        }
    }
    const WeatherConfig* weather =
        weatherOverride ? &*weatherOverride : (scenario && scenario->weather ? &*scenario->weather : nullptr);
    // --delegate: parsed and checked against the scenario's points and --ai before the run.
    struct Handover {
        DelegateArg arg;
        std::uint32_t point = 0;
    };
    std::vector<Handover> handovers;
    for (const std::string& a : delegateArgs) {
        // #350: one message per failed check, in this order; every one exits 2.
        const auto reject = [&](const std::string& why) {
            std::fprintf(stderr, "--delegate %s: %s\n", a.c_str(), why.c_str());
            return 2;
        };
        const auto d = parseDelegate(a);
        if (!d) return reject("need P:S,S,...:POINT[@TICK]");
        if (!victory || victory->points.empty()) return reject("need --scenario with victory points");
        std::optional<std::uint32_t> point;
        for (std::uint32_t p = 0; p < victory->points.size(); ++p)
            if (victory->points[p].id == d->point) point = p;
        if (!point) return reject("no point '" + d->point + "' in the scenario");
        if (std::find(aiPlayers.begin(), aiPlayers.end(), d->player) != aiPlayers.end())
            return reject("player " + std::to_string(d->player) + " is also in --ai");
        if (!tables || !tables->combat || !tables->combat->ai.level(aiLevel.value_or("")))
            return reject("need --data with AI levels and a valid --ai-level");
        handovers.push_back({.arg = *d, .point = *point});
    }
    const WorldConfig worldConfig{
        .seed = seed,
        .data = tables,
        .grid = loadedMap.map ? &loadedMap.map->grid : (openGrid ? &*openGrid : nullptr),
        .victory = victory,
        .crossing = crossing,
        .weather = weather,
        .sides = scenario ? &scenario->sides : nullptr,
        .buildings = loadedMap.map ? &loadedMap.map->buildings : nullptr,
        .props = loadedMap.map ? &loadedMap.map->props : nullptr,
        .trees = loadedMap.map ? &loadedMap.map->trees : nullptr,
        .formations = formationData.tables.formations ? &*formationData.tables.formations : nullptr};
    // #96: a config the World refuses (data tables that passed the loader cannot cause one today).
    if (const std::string why = worldConfigError(worldConfig); !why.empty()) {
        std::fprintf(stderr, "cannot build the world: %s\n", why.c_str());
        return 2;
    }
    if (weather)
        std::printf("weather start %s changes %zu\n", weather->start.c_str(), weather->changes.size());
    World w(worldConfig);
    if (!mapFile.empty()) {
        if (village && !submitVillage(w, *tables, loadedMap.map->buildings, *village)) {
            std::fprintf(stderr, "--village needs map 01's village buildings and the ADC / EDP units\n");
            return 1;
        }
        if (scenario) submitScenario(w, *scenario);
        if (advance) submitScenarioAdvance(w, *scenario, *advance);
        if (passive)
            for (std::uint32_t k = 0; k < scenario->forces.size(); ++k)
                if (scenario->forces[k].player == *passive)
                    w.submit({.tick = 0,
                              .player = PlayerId(*passive),
                              .type = CommandType::SetFireMode,
                              .squad = k,
                              .fireMode = FireMode::HoldFire});
    } else if (duel) {
        if (!submitMortarDuel(w, *tables)) {
            std::fprintf(stderr, "--duel needs --data with the duel's units\n");
            return 1;
        }
    } else if (!drillName.empty()) {
        if (!(isScreenDrill(drillName)  ? submitDrillScreen(w, *tables, drillName == "screen")
              : drillName == "casualty" ? submitDrillCasualty(w, *tables)
                                        : submitDrillReact(w, *tables))) {
            std::fprintf(stderr, "--drill %s needs --data with adc_rifle_squad and edp_mg_team\n",
                         drillName.c_str());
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
    std::size_t propChanges = 0;                   // #612: PropDamaged events
    std::size_t treeChanges = 0, treesCleared = 0; // #617: TreeDamaged, TreeCleared events
    // #613: CellDamaged events by class: lines (fence, hedge, wall), forest, craters (ground, shown ones).
    std::size_t lineChanges = 0, forestChanges = 0, craterChanges = 0;
    std::size_t shots = 0, hits = 0, kills = 0, coverHits = 0, stateChanges = 0, captured = 0,
                neutralised = 0, launches = 0, impacts = 0, smokes = 0, smokeDropped = 0, gEntered = 0,
                gExited = 0, gBroken = 0, breachDropped = 0, chargesPlaced = 0, chargeBlasts = 0, gaps = 0;
    // #384 (vehicles.md 10.4's table): missile launches, strikes and losses by reason; kills by an MBT; and
    // each MBT death (its tick and the weapon of the killing hit, kNoWeapon when nobody is credited).
    std::size_t missileShots = 0, missileHits = 0, mbtKills = 0;
    // #385 (vehicles.md 10.6): launch warnings, and discharger salvos (ordered ones and crew reflexes alike).
    std::size_t missileWarnings = 0, dischargerSalvos = 0;
    // #150 (vehicles.md 8.6): vehicles whose crew drew a bail-out, crew squads made and the men in them.
    std::size_t crewBails = 0, crewSquads = 0, crewMen = 0;
    std::size_t grenadesThrown = 0, grenadesIn = 0; // #850
    // #1036 (building-fire.md 16 T-FIRE-12): fires lit (index@tick, <cause for a spread), spreads, and the
    // squads driven out (Entering or Garrisoned in b just before the step in which b became untenable).
    std::size_t firesLit = 0, fireSpreads = 0, firesDriven = 0;
    std::string fireLog;
    std::vector<std::pair<GarrisonState, std::uint32_t>> preGarrison;
    std::array<std::size_t, kMissileLostReasonCount> missileLost{};
    std::vector<std::pair<Tick, std::uint32_t>> mbtDeaths;
    const auto isMbt = [&](std::uint32_t soldier) {
        return tables && soldier < w.soldierCount() && w.soldierUnitType(soldier) != kNoUnitType &&
               tables->units[w.soldierUnitType(soldier)].unitClass == UnitClass::Mbt;
    };
    std::vector<std::size_t> mounted, dismounted; // #401: per player
    // --drill react (#836): the first tick the rifle squad was shot at, ContactReact events, the men who
    // walked to a cover cell during the first pause, the leader's start of it and the farthest he went.
    Tick drillFirstShot = kNeverTick, drillPauseFrom = 0, drillPauseTo = 0;
    std::size_t drillReacts = 0;
    std::vector<std::uint32_t> drillWalkers;
    std::size_t contactReacts = 0; // #836: ContactReact events of every squad, over the run
    std::uint32_t drillLeader = kNoSoldier;
    Vec2 drillStart{};
    Scalar drillMoved = 0;
    // --drill screen (#838): the drill throws (tick, P, P's error against A + 10 m toward Q), and the blocked
    // share of the squad's soldier-ticks within 250 m of the MG.
    struct ScreenThrow {
        Tick tick;
        Vec2 p;
        Scalar err;
    };
    std::vector<ScreenThrow> screenThrows;
    // --drill casualty (#839): counts over the run, the first DragStarted and how long the squad had been
    // quiet.
    std::size_t casWounded = 0, casCrawls = 0, casCrawlsAtRank2 = 0, casDragsStarted = 0, casDragsEnded = 0,
                casDragsAtRank2 = 0, casDraggerShots = 0;
    Tick casFirstDrag = kNeverTick, casQuietBefore = 0;
    std::vector<std::uint32_t> casCrawlers;
    // Casualty counts of any run (#839): wounded, those with cover in reach (already at rank 2 or a crawl
    // goal), drags started (and within 30 s of the wound), finished and dropped.
    std::size_t woundedAll = 0, woundedReach = 0, dragsStarted = 0, dragsQuick = 0, dragsFinished = 0,
                dragsDropped = 0;
    std::vector<Tick> woundedAt;
    std::vector<std::uint8_t> casWasDragging;
    std::size_t screenSeen = 0, screenBlocked = 0;
    // --drill bound (#837): phases started, tick sums of finished A / B phases, A's leader advances, shots by
    // rushers, and the tick the leader first passes y = 600.
    std::size_t boundStarts = 0, boundAN = 0, boundBN = 0, rusherShots = 0;
    Tick boundATicks = 0, boundBTicks = 0, boundPhaseFrom = 0, boundY600 = kNeverTick;
    Scalar boundMaxY = 0;
    Scalar boundAdvance = 0;
    std::uint8_t boundWas = 0;
    Vec2 boundLeaderFrom{};
    Vec2 boundPreLead{};                    // the leader's position before the current step
    std::vector<std::uint8_t> boundRushers; // squad 0's members that were rushers before this step
    std::vector<Commander> commanders;
    for (const PlayerId p : aiPlayers)
        commanders.emplace_back(p, *tables->combat->ai.level(aiLevel.value_or("")), seed);
    std::string pointLog; // --ai with victory: captures and neutralisations in order
    // --delegate: one Delegation per player, ascending player id (delegation.md 3.1), and its log.
    std::vector<Delegation> delegations;
    std::vector<std::string> delegateLog;
    for (const Handover& h : handovers)
        if (std::none_of(delegations.begin(), delegations.end(),
                         [&](const Delegation& d) { return d.player() == h.arg.player; }))
            delegations.emplace_back(h.arg.player, *tables->combat->ai.level(aiLevel.value_or("")), seed);
    std::sort(delegations.begin(), delegations.end(),
              [](const Delegation& a, const Delegation& b) { return a.player() < b.player(); });
    delegateLog.resize(delegations.size());
    const auto delegationOf = [&](PlayerId p) {
        std::size_t k = 0;
        while (delegations[k].player() != p)
            ++k;
        return k;
    };

    // --reversals (#411): per soldier, the last kWindow steps (ring buffer), his position before this step,
    // his walk-back count and the tick of his last reversal step.
    constexpr std::size_t kWindow = 10;
    constexpr Tick kWalkbackGap = 3;
    std::vector<std::array<Vec2, kWindow>> steps;
    MoveStats moveStatsAcc;
    std::vector<std::size_t> stepCount, walkbacks;
    std::vector<Tick> lastReversal;
    std::vector<Vec2> lastPos;
    std::size_t reversalSteps = 0;
    const auto start = std::chrono::steady_clock::now();
    for (std::uint32_t t = 0; t < ticks; ++t) {
        // --snapshot-at (#265): save the World, the commanders and the Delegations between two steps and run
        // on with what loads back, so the run's final hash proves the round trip.
        if (snapshotAt && w.tick() == *snapshotAt) {
            const AiLevel* level =
                tables && tables->combat ? tables->combat->ai.level(aiLevel.value_or("")) : nullptr;
            const auto bytes = w.saveSnapshot();
            std::size_t total = bytes.size();
            auto loaded = World::loadSnapshot(bytes, worldConfig);
            bool good = loaded.has_value();
            for (Commander& c : commanders) {
                const auto cb = c.saveSnapshot();
                total += cb.size();
                auto lc = Commander::loadSnapshot(cb, *level);
                good = good && lc;
                if (lc) c = std::move(*lc);
            }
            for (Delegation& d : delegations) {
                const auto db = d.saveSnapshot();
                total += db.size();
                auto ld = Delegation::loadSnapshot(db, *level);
                good = good && ld;
                if (ld) d = std::move(*ld);
            }
            if (!good) {
                std::fprintf(stderr, "--snapshot-at %u: the snapshot did not load back\n", w.tick());
                return 1;
            }
            const std::uint64_t before = w.stateHash();
            w = std::move(*loaded);
            std::printf("snapshot at %u bytes %zu %s\n", w.tick(), total,
                        w.stateHash() == before ? "same hash" : "DIFFERENT HASH");
        }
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
        if (orderPlayer) orderPlayer->beforeStep(w); // --orders (#1318): the plan's Commands for this tick
        // --breach: on tick 1 (the scenario's squads spawn during tick 0's step), from what the World shows.
        if (breachAt && w.tick() == 1)
            for (std::uint32_t s = 0; s < w.squads().size(); ++s)
                if (w.squads()[s].owner == 0 && w.squadCharges(s) > 0)
                    w.submit({.tick = w.tick(),
                              .player = 0,
                              .type = CommandType::Breach,
                              .squad = s,
                              .target = {Scalar(breachAt->x), Scalar(breachAt->y)}});
        // delegation.md 3.1 step 1: hand-overs (the human's input), in argument order.
        for (const Handover& h : handovers) {
            if (std::max<Tick>(h.arg.tick, 1) != w.tick()) continue;
            const std::size_t k = delegationOf(h.arg.player);
            static constexpr const char* kRefusal[] = {"none", "no-squads", "no-rifle-squad", "no-free-group",
                                                       "bad-point"};
            const std::uint32_t g = delegations[k].handOver(w, h.arg.squads, h.point);
            delegateLog[k] += " " +
                              (g ? "g" + std::to_string(g)
                                 : std::string(kRefusal[std::size_t(delegations[k].lastRefusal())])) +
                              "@" + std::to_string(w.tick());
        }
        for (Commander& c : commanders) // opponent-ai.md 2: after scripted commands, ascending player id
            c.update(w);
        for (std::size_t k = 0; k < delegations.size(); ++k) { // delegation.md 3.1: then each Delegation
            delegations[k].update(w);
            for (const DelegationEvent& e : delegations[k].events()) {
                std::string text = " A" + std::to_string(e.group);
                if (e.type == DelegationEvent::Type::TakeDone)
                    text += ":done:" + victory->points[e.point].id;
                else if (e.type == DelegationEvent::Type::TakeFailed)
                    text += ":failed:" + victory->points[e.point].id + ">" +
                            (e.fallback == kNoPoint ? std::string("-") : victory->points[e.fallback].id);
                else
                    text += ":destroyed";
                delegateLog[k] += text + "@" + std::to_string(w.tick());
            }
        }
        if (reversalTicks && w.tick() < *reversalTicks && w.tick() > 0) {
            const std::size_t n = w.soldierCount();
            steps.resize(n);
            stepCount.resize(n, 0);
            walkbacks.resize(n, 0);
            lastReversal.resize(n, kNeverTick);
            lastPos.resize(n);
            for (std::uint32_t i = 0; i < n; ++i)
                lastPos[i] = w.soldierPosition(i);
        }
        if (moveStats && moveStatsAcc.last.empty()) { // positions before the first step
            moveStatsAcc.last.resize(w.soldierCount());
            for (std::uint32_t i = 0; i < w.soldierCount(); ++i)
                moveStatsAcc.last[i] = w.soldierPosition(i);
        }
        // --drill screen: the leader's route as the squad's drill step sees it (before the tick's movement).
        Vec2 preLead{}, preA{};
        if (isScreenDrill(drillName) && !w.squads().empty()) { // empty until the first step spawns them
            const Squad& sq = w.squads()[0];
            if (sq.leader != kNoSoldier && w.soldierAlive(sq.leader)) {
                preLead = w.soldierPosition(sq.leader);
                const Vec2 aim = sq.path.empty()
                                     ? sq.destination
                                     : sq.path[std::min<std::size_t>(sq.pathNext, sq.path.size() - 1)];
                preA = routePoint(sq.path, sq.pathNext, preLead, aim, tables->combat->drills.screenAheadM);
            }
        }
        if (drillName == "bound") {
            // Squads exist from the first step on (spawns run on tick 0).
            if (!w.squads().empty() && w.squads()[0].leader != kNoSoldier)
                boundPreLead = w.soldierPosition(w.squads()[0].leader);
            boundRushers.assign(w.squads().empty() ? 0 : w.squads()[0].members.size(), 0);
            for (std::size_t k = 0; k < boundRushers.size(); ++k)
                boundRushers[k] = w.soldierRushing(w.squads()[0].members[k]);
        }
        if (w.fireOn()) {
            preGarrison.clear();
            for (const Squad& q : w.squads())
                preGarrison.emplace_back(q.garrisonState, q.garrisonBuilding);
        }
        w.step();
        if (moveStats) sampleMoveStats(moveStatsAcc, w, w.tick() % 20 == 0);
        if (showcaseStats) showcaseStats->afterStep(w, *tables);
        if (reversalTicks && w.tick() <= *reversalTicks && !lastPos.empty())
            for (std::uint32_t i = 0; i < w.soldierCount() && i < lastPos.size(); ++i) {
                if (!w.soldierAlive(i)) continue;
                const Vec2 d = w.soldierPosition(i) - lastPos[i];
                if (stepCount[i] >= kWindow && (d.x != 0 || d.y != 0)) {
                    Vec2 mean{0, 0};
                    for (const Vec2& q : steps[i])
                        mean = mean + q;
                    if (d.x * mean.x + d.y * mean.y < 0) {
                        ++reversalSteps;
                        if (lastReversal[i] == kNeverTick || w.tick() - lastReversal[i] > kWalkbackGap)
                            ++walkbacks[i];
                        lastReversal[i] = w.tick();
                    }
                }
                steps[i][stepCount[i] % kWindow] = d;
                ++stepCount[i];
            }
        if (isScreenDrill(drillName) && w.squads().size() >= 2) {
            for (const auto& e : w.events())
                if (e.type == CombatEventType::SmokeLaunched && e.drill && e.squad == 0) {
                    // Q: the MG man nearest the squad's centroid (formations.md 11.3 rule 2). Rule 1 (the
                    // most suppressed man's last threat) can name another MG man once shots land: then `err`
                    // shows it.
                    Vec2 centroid{};
                    std::size_t living = 0;
                    for (const auto m : w.squads()[0].members)
                        if (w.soldierAlive(m)) {
                            centroid = centroid + w.soldierPosition(m);
                            ++living;
                        }
                    centroid = centroid * (Scalar(1) / Scalar(living));
                    Vec2 q{};
                    Scalar best = std::numeric_limits<Scalar>::infinity();
                    for (const auto m : w.squads()[1].members)
                        if (w.soldierAlive(m) && lengthSq(w.soldierPosition(m) - centroid) < best) {
                            best = lengthSq(w.soldierPosition(m) - centroid);
                            q = w.soldierPosition(m);
                        }
                    const Vec2 dir = q - preA;
                    const Vec2 expect = preA + dir * (tables->combat->drills.screenOffsetM / length(dir));
                    screenThrows.push_back({w.tick() - 1, e.at, length(e.at - expect)});
                }
            const Squad& sq = w.squads()[0];
            const Squad& mgSquad = w.squads()[1];
            if (mgSquad.leader != kNoSoldier && w.soldierAlive(mgSquad.leader)) {
                const Vec2 mgAt = w.soldierPosition(mgSquad.leader);
                for (const auto m : sq.members) {
                    if (!w.soldierAlive(m) || length(w.soldierPosition(m) - mgAt) > Scalar(250)) continue;
                    ++screenSeen;
                    screenBlocked += w.sightBlocked(cellAt(mgAt), cellAt(w.soldierPosition(m)));
                }
            }
        }
        if (drillName == "casualty") {
            casWasDragging.resize(w.soldierCount(), 0);
            for (const auto& e : w.events()) {
                if (e.type == CombatEventType::Wounded) {
                    ++casWounded;
                    if (length(w.soldierGoal(e.target) - w.soldierPosition(e.target)) > Scalar(0.25)) {
                        ++casCrawls; // he has somewhere to crawl to
                        casCrawlers.push_back(e.target);
                    }
                } else if (e.type == CombatEventType::DragStarted) {
                    ++casDragsStarted;
                    if (casFirstDrag == kNeverTick) {
                        casFirstDrag = w.tick() - 1;
                        const Tick last = w.squads()[0].lastShotAt;
                        casQuietBefore = last == kNeverTick ? casFirstDrag : casFirstDrag - last;
                    }
                } else if (e.type == CombatEventType::DragEnded && w.soldierWounded(e.target)) {
                    ++casDragsEnded;
                    casDragsAtRank2 += w.soldierCoverRank(e.target) == 2;
                } else if (e.type == CombatEventType::Shot &&
                           (w.soldierDragging(e.shooter) != kNoSoldier || casWasDragging[e.shooter])) {
                    ++casDraggerShots;
                }
            }
            for (std::uint32_t i = 0; i < w.soldierCount(); ++i)
                casWasDragging[i] = w.soldierDragging(i) != kNoSoldier;
        }
        if (drillName == "bound") {
            const Squad& sq = w.squads()[0];
            for (const auto& e : w.events())
                if (e.type == CombatEventType::Shot && e.shooter < sq.members.size() &&
                    boundRushers[e.shooter])
                    ++rusherShots; // squad 0's members are soldiers 0..n-1, in order
            const std::uint8_t now = w.squadBoundPhase(0);
            // The leader as the step began: the sim measures a phase's advance (and sets boundFrom) before
            // the tick's movement.
            const Vec2 lead = boundPreLead;
            if (now != boundWas) {
                // A phase counts when it ended in B's turn: one cut short (the threat ended, or the leader
                // came within length_m of the destination) did not run its length.
                if (boundWas == 1 && now == 2) {
                    boundATicks += w.tick() - boundPhaseFrom;
                    boundAdvance += length(lead - boundLeaderFrom);
                    ++boundAN;
                } else if (boundWas == 2) {
                    boundBTicks += w.tick() - boundPhaseFrom;
                    ++boundBN;
                }
                boundStarts += now != 0;
                boundPhaseFrom = w.tick();
                boundLeaderFrom = lead;
                boundWas = now;
            }
            if (sq.leader != kNoSoldier) {
                const Scalar y = w.soldierPosition(sq.leader).y;
                if (boundY600 == kNeverTick && y >= 600) boundY600 = w.tick();
                boundMaxY = std::max(boundMaxY, y);
            }
        }
        if (!drillName.empty() && !isScreenDrill(drillName) && drillName != "casualty") {
            const Squad& sq = w.squads()[0];
            if (drillFirstShot == kNeverTick && sq.lastShotAt != kNeverTick) drillFirstShot = sq.lastShotAt;
            for (const auto& e : w.events()) {
                if (e.type != CombatEventType::ContactReact || e.squad != 0) continue;
                if (drillReacts++ == 0) {
                    drillPauseFrom = w.tick() - 1;
                    drillPauseTo = sq.reactUntil;
                    drillLeader = sq.leader;
                    drillStart = w.soldierPosition(drillLeader);
                }
            }
            if (drillReacts > 0 && w.tick() - 1 >= drillPauseFrom && w.tick() <= drillPauseTo) {
                // The man who led at the contact, while he lives (a dead one stays where he fell).
                drillMoved = std::max(drillMoved, length(w.soldierPosition(drillLeader) - drillStart));
                for (const auto m : sq.members)
                    if (w.soldierWalkingToCover(m) &&
                        std::find(drillWalkers.begin(), drillWalkers.end(), m) == drillWalkers.end())
                        drillWalkers.push_back(m);
            }
        }
        for (const auto& e : w.events()) {
            if (victory && !commanders.empty() &&
                (e.type == CombatEventType::PointCaptured || e.type == CombatEventType::PointNeutralised))
                pointLog += " " + victory->points[e.point].id + ":" +
                            (e.type == CombatEventType::PointCaptured ? std::to_string(e.player) : "-") +
                            "@" + std::to_string(w.tick());
            contactReacts += e.type == CombatEventType::ContactReact;
            if (e.type == CombatEventType::Wounded) {
                ++woundedAll;
                woundedReach += w.soldierCoverRank(e.target) == 2 ||
                                length(w.soldierGoal(e.target) - w.soldierPosition(e.target)) > Scalar(0.25);
                woundedAt.resize(w.soldierCount(), kNeverTick);
                woundedAt[e.target] = w.tick() - 1;
            }
            if (e.type == CombatEventType::DragStarted) {
                ++dragsStarted;
                dragsQuick += woundedAt.size() > e.target && w.tick() - 1 - woundedAt[e.target] <= 600;
            }
            if (e.type == CombatEventType::DragEnded) (e.survived ? dragsFinished : dragsDropped)++;
            shots += e.type == CombatEventType::Shot;
            hits += e.type == CombatEventType::Hit;
            kills += e.type == CombatEventType::Kill;
            coverHits += e.type == CombatEventType::CoverHit;
            propChanges += e.type == CombatEventType::PropDamaged;
            treeChanges += e.type == CombatEventType::TreeDamaged;
            treesCleared += e.type == CombatEventType::TreeCleared;
            if (e.type == CombatEventType::CellDamaged) {
                lineChanges += e.cellClass == DestructionClass::Fence ||
                               e.cellClass == DestructionClass::Hedge ||
                               e.cellClass == DestructionClass::Wall;
                forestChanges += e.cellClass == DestructionClass::Forest;
                craterChanges += e.cellClass == DestructionClass::Ground;
            }
            stateChanges += e.type == CombatEventType::StateChanged;
            captured += e.type == CombatEventType::PointCaptured;
            neutralised += e.type == CombatEventType::PointNeutralised;
            launches += e.type == CombatEventType::RoundLaunched;
            impacts += e.type == CombatEventType::Impact;
            smokes += e.type == CombatEventType::SmokeLaunched;
            smokeDropped += e.type == CombatEventType::OrderDropped && e.order == CommandType::Smoke;
            if (trace && e.type == CombatEventType::OrderDropped) // #1318: why a plan's order did nothing
                std::printf("trace %u s%u dropped %s\n", w.tick(), e.squad, simcli::commandName(e.order));
            // #448: the weapon check needs `tables` (an Impact exists only with data).
            breachDropped += e.type == CombatEventType::OrderDropped && e.order == CommandType::Breach;
            chargesPlaced += e.type == CombatEventType::ChargePlaced;
            chargeBlasts += e.type == CombatEventType::Impact && tables->combat &&
                            tables->weapons[e.weapon].id == tables->combat->breach.weapon;
            gaps += e.type == CombatEventType::Breached;
            grenadesThrown += e.type == CombatEventType::GrenadeThrown;        // #850
            if (e.type == CombatEventType::BuildingFire && e.fireStage == 1) { // #1036
                ++firesLit;
                fireSpreads += e.fireCause >= 0;
                fireLog += " " + std::to_string(e.building) + "@" + std::to_string(w.tick() - 1) +
                           (e.fireCause >= 0 ? "<" + std::to_string(e.fireCause) : "");
            }
            if (e.type == CombatEventType::BuildingFire && e.fireStage == 2)
                for (const auto& [state, b] : preGarrison)
                    firesDriven += b == e.building &&
                                   (state == GarrisonState::Entering || state == GarrisonState::Garrisoned);
            grenadesIn += e.type == CombatEventType::GrenadeThrown && e.interior;
            // #384: a Shot or Hit by a weapon with a missiles row (weaponMissile is nullptr for any other
            // index). A Kill's shooter is kNoTarget when nobody is credited (isMbt checks the range).
            const bool byMissile = (e.type == CombatEventType::Shot || e.type == CombatEventType::Hit) &&
                                   w.weaponMissile(e.weapon) != nullptr;
            missileShots += e.type == CombatEventType::Shot && byMissile;
            missileHits += e.type == CombatEventType::Hit && byMissile;
            if (e.type == CombatEventType::MissileLost && std::size_t(e.missileLost) < missileLost.size())
                ++missileLost[std::size_t(e.missileLost)];
            missileWarnings += e.type == CombatEventType::MissileWarning;
            if (e.type == CombatEventType::CrewBailed) {
                ++crewBails;
                crewSquads += e.squad != kNoSquad;
                crewMen += e.survived;
            }
            dischargerSalvos +=
                e.type == CombatEventType::SmokeLaunched && e.smokeSource == SmokeSource::Discharger;
            if (e.type == CombatEventType::Kill) {
                mbtKills += isMbt(e.shooter);
                // The tick of the step that just ran.
                if (isMbt(e.target)) mbtDeaths.emplace_back(w.tick() - 1, e.weapon);
            }
            // #401: Mounted / Dismounted per owner of the riding squad (both events carry `squad`).
            if ((e.type == CombatEventType::Mounted || e.type == CombatEventType::Dismounted) &&
                e.squad < w.squads().size()) {
                auto& n = e.type == CombatEventType::Mounted ? mounted : dismounted;
                const PlayerId p = w.squads()[e.squad].owner;
                if (n.size() <= p) n.resize(std::size_t(p) + 1, 0);
                ++n[p];
            }
            // #226: player 0's garrisons. Only these three event types carry a squad index (the field
            // defaults to 0 on the others), and the bounds check keeps a bad index from reading past
            // squads().
            const bool squadEvent = e.type == CombatEventType::GarrisonEntered ||
                                    e.type == CombatEventType::GarrisonExited ||
                                    e.type == CombatEventType::SquadBroken;
            if (village && squadEvent && e.squad < w.squads().size() && w.squads()[e.squad].owner == 0) {
                gEntered += e.type == CombatEventType::GarrisonEntered;
                gExited += e.type == CombatEventType::GarrisonExited;
                gBroken += e.type == CombatEventType::SquadBroken;
            }
        }
        if (every && w.tick() % every == 0)
            std::printf("tick %u hash %016llx\n", w.tick(), (unsigned long long)w.stateHash());
        if (trace && w.tick() % trace == 0) std::printf("%s", simcli::traceLines(w).c_str());
    }
    const auto ms =
        std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();

    std::printf("soldiers %zu squads %zu ticks %u\n", w.soldierCount(), w.squads().size(), w.tick());
    if (moveStats) printMoveStats(moveStatsAcc);
    if (showcaseStats) std::printf("%s\n", showcaseStats->line().c_str());
    if (reversalTicks) {
        std::size_t all = 0, three = 0;
        for (const std::size_t r : walkbacks) {
            all += r;
            three += r >= 3;
        }
        std::printf("reversals steps %zu walkbacks %zu soldiers-3plus %zu\n", reversalSteps, all, three);
    }
    if (tables) {
        std::printf("shots %zu kills %zu\n", shots, kills);
        std::printf("hits %zu cover hits %zu suppression changes %zu\n", hits, coverHits, stateChanges);
        std::printf("launches %zu impacts %zu\n", launches, impacts);                           // #186
        if (smokeAt || ordersArg) std::printf("smoke %zu dropped %zu\n", smokes, smokeDropped); // #195, #1318
        if (contactReacts > 0) std::printf("contact reacts %zu\n", contactReacts); // #836, drills.md 3
        if (breachAt) {                                                            // #448
            std::size_t cells = 0;
            for (const BreachGap& g : w.breaches())
                cells += g.cells.size();
            std::printf("breach dropped %zu placed %zu blasts %zu gaps %zu cells %zu\n", breachDropped,
                        chargesPlaced, chargeBlasts, gaps, cells);
        }
        if (!mounted.empty() || !dismounted.empty()) { // #401: only with rides
            const std::size_t players = std::max(mounted.size(), dismounted.size());
            mounted.resize(players, 0);
            dismounted.resize(players, 0);
            std::printf("transport mounted");
            for (std::size_t p = 0; p < players; ++p)
                std::printf(" %zu:%zu", p, mounted[p]);
            std::printf(" dismounted");
            for (std::size_t p = 0; p < players; ++p)
                std::printf(" %zu:%zu", p, dismounted[p]);
            std::printf("\n");
        }
        if (village) { // #226
            std::size_t inside = 0;
            for (std::uint32_t i = 0; i < w.soldierCount(); ++i)
                inside += w.soldierSlot(i).has_value() && w.soldierOwner(i) == 0;
            std::printf("village entered %zu exited %zu broken %zu inside %zu\n", gEntered, gExited, gBroken,
                        inside);
        }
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
        if (woundedAll > 0) // #839
            std::printf("casualties wounded %zu in reach of rank 2 %zu drags started %zu within 30 s %zu "
                        "finished %zu dropped %zu\n",
                        woundedAll, woundedReach, dragsStarted, dragsQuick, dragsFinished, dragsDropped);
        // #384: the missile line only when one was launched, the MBT line only when the run has an MBT, so
        // runs without either print what they did before.
        std::size_t mbts = 0;
        for (std::uint32_t i = 0; i < w.soldierCount(); ++i)
            mbts += isMbt(i);
        if (missileShots > 0)
            std::printf("missiles launched %zu hits %zu lost target %zu guidance %zu smoke %zu in flight %zu "
                        "warnings %zu discharger salvos %zu\n",
                        missileShots, missileHits, missileLost[std::size_t(MissileLostReason::Target)],
                        missileLost[std::size_t(MissileLostReason::Guidance)],
                        missileLost[std::size_t(MissileLostReason::Smoke)], w.missiles().size(),
                        missileWarnings, dischargerSalvos);
        // #850: only when a hand grenade was thrown, so runs without one print what they did before.
        if (grenadesThrown > 0)
            std::printf("grenades thrown %zu in the window %zu\n", grenadesThrown, grenadesIn);
        // #1036: only when a building caught fire, so runs without one print what they did before.
        if (firesLit > 0)
            std::printf("fires %zu spreads %zu driven %zu lit%s\n", firesLit, fireSpreads, firesDriven,
                        fireLog.c_str());
        // #150: only when a vehicle died, so runs without one print what they did before.
        if (crewBails > 0)
            std::printf("crew bail-outs %zu squads %zu men %zu\n", crewBails, crewSquads, crewMen);
        if (mbts > 0) {
            std::printf("mbt %zu dead %zu kills by mbt %zu deaths", mbts, mbtDeaths.size(), mbtKills);
            for (const auto& [t, weapon] : mbtDeaths)
                std::printf(" %u:%s", t,
                            weapon < tables->weapons.size() ? tables->weapons[weapon].id.c_str() : "-");
            std::printf("\n");
        }
    }
    if (victory) {
        static constexpr const char* kState[] = {"running", "won", "draw"};
        static constexpr const char* kReason[] = {"none",    "annihilation", "tickets",     "time",
                                                  "crossed", "vehicle_lost", "wounded_lost"};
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
    if (crossing) std::printf("%s\n", simcli::crossingLine(w, *crossing).c_str()); // #1255
    if (!commanders.empty()) {
        std::printf("ai commands");
        for (const Commander& c : commanders)
            std::printf(" %u:%llu", unsigned(c.player()), (unsigned long long)c.commandsIssued());
        std::printf("\n");
        if (victory) std::printf("ai points%s\n", pointLog.c_str());
    }
    for (std::size_t k = 0; k < delegations.size(); ++k)
        std::printf("delegate %u:%s groups %zu hash %016llx\n", unsigned(delegations[k].player()),
                    delegateLog[k].c_str(), delegations[k].groups().size(),
                    (unsigned long long)delegations[k].stateHash());
    // Building damage (#295, buildings.md 19): every building with damage, as index:D/SP:state.
    if (w.buildingCount() > 0) {
        std::printf("buildings damaged");
        for (std::uint32_t b = 0; b < w.buildingCount(); ++b)
            if (w.buildingDamage(b) > 0)
                std::printf(" %u:%d/%d:%d", b, w.buildingDamage(b), w.buildingStructure(b),
                            w.buildingState(b));
        std::printf("\n");
        // #614: faces holed (b.f:points) and the half that fell (b:1 low, 2 high), only when there are any.
        std::string holed, fallen;
        for (std::uint32_t b = 0; b < w.buildingCount(); ++b) {
            for (std::uint32_t f = 0; f < w.buildingFaceCount(b); ++f)
                if (w.buildingFaceHoled(b, f))
                    holed += " " + std::to_string(b) + "." + std::to_string(f) + ":" +
                             std::to_string(w.buildingFacePoints(b, f));
            if (w.buildingFallenHalf(b) != 0)
                fallen += " " + std::to_string(b) + ":" + std::to_string(w.buildingFallenHalf(b));
        }
        if (!holed.empty() || !fallen.empty())
            std::printf("faces holed%s fallen%s\n", holed.c_str(), fallen.c_str());
        // #848 (destruction-v2.md 12, T-DV2-14): wall sections by state (holed / breached), roof cells by
        // state (holed / open), storeys that fell and the revision total, only with the destruction_v2 block.
        if (w.sectionsOn()) {
            unsigned holedSec = 0, breachedSec = 0, holedRoof = 0, openRoof = 0, lost = 0, revisions = 0;
            for (std::uint32_t b = 0; b < w.buildingCount(); ++b) {
                for (std::uint32_t i = 0; i < w.sectionCount(b); ++i) {
                    const unsigned st = w.sectionAt(b, i).state;
                    holedSec += st == 1;
                    breachedSec += st == 2;
                }
                for (const CellXY c : w.buildingInfo(b).cells) {
                    const int st = w.roofState(b, c);
                    holedRoof += st == 1;
                    openRoof += st == 2;
                }
                lost += unsigned(w.buildingInfo(b).floors - w.floorsStanding(b));
                revisions += w.buildingRevision(b);
            }
            std::printf("sections holed %u breached %u roofs holed %u open %u storeys lost %u revisions %u\n",
                        holedSec, breachedSec, holedRoof, openRoof, lost, revisions);
        }
    }
    // Destruction (#612, destruction.md 13): only with props, the state changes and each damaged prop as
    // index:points:state.
    if (w.propCount() > 0) {
        std::printf("props state changes %zu damaged", propChanges);
        for (std::uint32_t p = 0; p < w.propCount(); ++p)
            if (w.propPoints(p) > 0 || w.propState(p) > 0)
                std::printf(" %u:%d:%d", p, w.propPoints(p), w.propState(p));
        std::printf("\n");
    }
    // Destruction cells (#613, destruction.md 13): only when a cell was damaged (so runs without print what
    // they did before): the table's entries and the state changes by class.
    if (!w.cellDamages().empty())
        std::printf("cells damaged %zu line changes %zu forest changes %zu craters %zu\n",
                    w.cellDamages().size(), lineChanges, forestChanges, craterChanges);
    // Lone trees (#617, destruction.md 13): only when a tree changed state, the changes, the trunks cleared
    // and each damaged tree as index:points:state:direction.
    if (treeChanges > 0) {
        std::printf("trees state changes %zu cleared %zu damaged", treeChanges, treesCleared);
        for (std::uint32_t t = 0; t < w.treeCount(); ++t)
            if (w.treeState(t) > 0)
                std::printf(" %u:%d:%d:%d", t, w.treePoints(t), w.treeState(t), w.treeFallDir(t));
        std::printf("\n");
    }
    if (isScreenDrill(drillName)) {
        std::size_t dead = 0;
        for (const auto m : w.squads()[0].members)
            dead += !w.soldierAlive(m);
        std::printf("drill %s: drill throws %zu", drillName.c_str(), screenThrows.size());
        for (const ScreenThrow& st : screenThrows)
            std::printf(" [tick %u P (%.2f, %.2f) err %.4f m]", st.tick, double(st.p.x), double(st.p.y),
                        double(st.err));
        std::printf(" charges left %u casualties %zu blocked share %.4f (%zu of %zu soldier-ticks)\n",
                    w.squads()[0].smokeCharges, dead,
                    screenSeen ? double(screenBlocked) / double(screenSeen) : 0.0, screenBlocked, screenSeen);
    } else if (drillName == "casualty") {
        // Crawlers who were not dragged afterwards lie at rank 2 now; a dragged one is counted by its drag.
        for (const auto c : casCrawlers)
            casCrawlsAtRank2 += w.soldierCoverRank(c) == 2;
        std::printf(
            "drill casualty: wounded %zu crawls %zu at rank 2 %zu drags started %zu finished %zu at rank 2 "
            "%zu first drag at %d (quiet %u ticks) dragger shots %zu\n",
            casWounded, casCrawls, casCrawlsAtRank2, casDragsStarted, casDragsEnded, casDragsAtRank2,
            casFirstDrag == kNeverTick ? -1 : int(casFirstDrag), casQuietBefore, casDraggerShots);
    } else if (drillName == "bound") {
        // The same set-up with bound.length_m 0, for the tick the leader passes y = 600 without bounding.
        // DataTables::combat is a std::optional<CombatRules> (a value, data.h): this copy leaves `tables`
        // alone.
        DataTables off = *tables;
        off.combat->drills.boundLengthM = 0;
        WorldConfig offConfig = worldConfig;
        offConfig.data = &off;
        World ref(offConfig);
        submitDrillReact(ref, off);
        Tick refY600 = kNeverTick;
        Scalar refMaxY = 0;
        for (std::uint32_t t = 0; t < ticks; ++t) {
            ref.step();
            const std::uint32_t lead = ref.squads()[0].leader;
            if (lead == kNoSoldier) continue;
            const Scalar y = ref.soldierPosition(lead).y;
            if (refY600 == kNeverTick && y >= 600) refY600 = ref.tick();
            refMaxY = std::max(refMaxY, y);
        }
        std::printf("drill bound: phases %zu A %zu mean %.1f ticks, B %zu mean %.1f ticks, A advance %.2f m, "
                    "rusher shots %zu, y600 at %d (length_m 0: %d), farthest y %.1f (length_m 0: %.1f)\n",
                    boundStarts, boundAN, boundAN ? double(boundATicks) / double(boundAN) : 0.0, boundBN,
                    boundBN ? double(boundBTicks) / double(boundBN) : 0.0,
                    boundAN ? double(boundAdvance) / double(boundAN) : 0.0, rusherShots,
                    boundY600 == kNeverTick ? -1 : int(boundY600), refY600 == kNeverTick ? -1 : int(refY600),
                    double(boundMaxY), double(refMaxY));
    } else if (!drillName.empty())
        std::printf(
            "drill %s: first shot at %d reacts %zu walked to cover %zu leader moved %.2f m pause %u..%u\n",
            drillName.c_str(), drillFirstShot == kNeverTick ? -1 : int(drillFirstShot), drillReacts,
            drillWalkers.size(), double(drillMoved), drillPauseFrom, drillPauseTo);
    std::printf("final hash %016llx\n", (unsigned long long)w.stateHash());
    std::printf("total %.1f ms, %.3f ms/tick (budget at 20 Hz: 50 ms)\n", ms, ms / ticks);
    return 0;
}
