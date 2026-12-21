#pragma once
// simcli --orders FILE (#1318): play a scenario headless from a timed order script.
//
// The file is a JSON list of entries {"tick": T, "squad": S, "order": NAME, ...args}, or an object
// {"doc": "...", "expect": "...", "orders": [...]} (doc and expect are notes for people and tests; the run
// does not read them). S is the scenario's force index, which is its squad index (submitScenario spawns the
// forces first, in file order). Each entry becomes the Command the HUD sends for that order (orders.md 2),
// submitted with World::submit on tick T: the path every game order takes. Nothing here is a rule: the World
// accepts, refuses or drops each Command exactly as it would from the HUD.
//
// NAME and its arguments (points are [x, y] in whole metres on the map; "pace" is normal, fast or careful
// and defaults to normal):
//   move {"to": P, "pace"} or {"route": [P, ...], "pace"}   Move (formation Auto, as the HUD)
//   stop                                                     Stop
//   face {"at": P}                                           Face
//   fall_back                                                FallBack
//   fire_at_will, return_fire, hold_fire                     SetFireMode
//   smoke {"at": P}                                          Smoke (a grenade or the dischargers)
//   screen {"on": BOOL}                                      SetScreen
//   carry {"on": BOOL}                                       SetCarry
//   mount {"carrier": S2, "pace"}                            Mount (S2: an own squad, not S)
//   dismount                                                 Dismount
//   engage {"target": S2}                                    Engage (S2: a squad of another player)
//   garrison {"at": P, "pace"}                               Garrison
//   breach {"at": P, "pace"}                                 Breach
//   fire_mission {"at": P, "shell": "he" | "smoke"}          FireMission (shell defaults to he)
//
// A route is the player clicking each waypoint in turn: the first leg is a Move on tick T; each later leg is
// a Move submitted on the first tick (after the previous leg's) on which the squad is no longer `moving`
// (it arrived, or a rule halted it: a careful contact halt, a failed path, a refused order). A later move,
// stop, face, fall_back, mount, dismount, garrison or breach entry for the same squad ends the route (the new
// order replaces it, as in the game); the other orders leave it running.

#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "simcore/command.h"
#include "simcore/types.h"

namespace simcore {
class World;
struct CrossingConfig;
} // namespace simcore

namespace simcli {

enum class OrderName : std::uint8_t {
    Move,
    Stop,
    Face,
    FallBack,
    FireAtWill,
    ReturnFire,
    HoldFire,
    Smoke,
    Screen,
    Carry,
    Mount,
    Dismount,
    Engage,
    Garrison,
    Breach,
    FireMission,
};

struct OrderEntry {
    simcore::Tick tick = 0;
    std::uint32_t squad = 0; // the scenario's force index
    OrderName order = OrderName::Stop;
    // move: the route (one point for "to"); face, smoke, garrison, breach, fire_mission: the one point.
    std::vector<simcore::Vec2> points;
    simcore::MovePace pace = simcore::MovePace::Normal; // move, mount, garrison, breach
    bool on = false;                                    // screen, carry
    std::uint32_t other = simcore::kNoSquad;            // mount: the carrier; engage: the target
    simcore::Shell shell = simcore::Shell::HE;          // fire_mission
};

// What the file is checked against: the scenario's forces (their players, index = squad), the map's edge and
// the run's length (an order must fall on a tick the run steps: 0 <= tick < ticks).
struct OrdersScope {
    std::vector<simcore::PlayerId> forcePlayers;
    std::uint32_t mapSizeM = 0;
    simcore::Tick ticks = 0;
};

// Parses and checks the whole file before anything runs. The entries come back sorted by tick, in file order
// within a tick. On any problem: nullopt, and `error` names the entry ("orders[2].squad: ...").
std::optional<std::vector<OrderEntry>> parseOrders(std::string_view text, const OrdersScope& scope,
                                                   std::string& error);

// Submits the plan's Commands. Call beforeStep(w) once before every World::step, from the World's first step
// (tick 0, the scenario's spawns already submitted) on. `forcePlayers` is the list the entries were parsed
// against (OrdersScope::forcePlayers); an entry whose squad it does not hold is skipped.
class OrderPlayer {
  public:
    OrderPlayer(std::vector<OrderEntry> entries, std::vector<simcore::PlayerId> forcePlayers);
    void beforeStep(simcore::World& w);
    // Every Command submitted so far, in submission order (a test replays them directly).
    const std::vector<simcore::Command>& issued() const { return issued_; }

  private:
    struct Route {
        std::vector<simcore::Vec2> left; // legs not yet ordered, in order
        simcore::MovePace pace = simcore::MovePace::Normal;
        simcore::Tick lastLeg = 0; // the tick the last leg was submitted for
    };
    void submit(simcore::World& w, simcore::Command c);
    std::vector<OrderEntry> entries_;
    std::size_t next_ = 0;
    std::vector<simcore::PlayerId> players_;
    std::vector<Route> routes_; // per squad (force index)
    std::vector<simcore::Command> issued_;
};

// The CommandType's name in snake case ("smoke", "set_fire_mode"), "?" for a value outside the enum.
const char* commandName(simcore::CommandType t);

// simcli's "crossing ..." outcome line (#1255), without the newline.
std::string crossingLine(const simcore::World& w, const simcore::CrossingConfig& crossing);

// --trace (#1318): one line per squad, players ascending, squads in index order within a player:
// "trace T pP sS at X,Y alive A/N supp M wounded W carried C aboard B", plus " passengers K (wounded Q)" for
// a squad with carrier seats. X,Y is the centroid of the living members ("-" with none); M the mean
// suppression of the living members; W the squad's members wounded now, C of them carried by a bearer, B of
// them aboard a carrier; K the soldiers aboard this squad's carrier, Q of them wounded. Read-only.
std::string traceLines(const simcore::World& w);

} // namespace simcli
