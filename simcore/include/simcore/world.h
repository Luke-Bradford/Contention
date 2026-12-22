#pragma once
// The authoritative game state and its fixed-step update.
//
// Layout is data-oriented: soldiers live in parallel arrays (structure of
// arrays), squads reference their members by index. This keeps thousands of
// units cheap to update and trivially hashable. The engine never writes here;
// it reads snapshots/events and sends Commands (ADR-0002, ADR-0005).

#include <array>
#include <cstdint>
#include <functional>
#include <memory>
#include <optional>
#include <span>
#include <string>
#include <utility>
#include <vector>

#include "simcore/building.h"
#include "simcore/command.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/path.h"
#include "simcore/rng.h"
#include "simcore/types.h"
#include "simcore/vehicle.h"
#include "simcore/victory.h"
#include "simcore/weather.h"

namespace simcore {

inline constexpr std::uint32_t kNoSoldier = UINT32_MAX;
inline constexpr std::uint32_t kNoWeapon = UINT32_MAX;

struct ScenarioSide;  // map.h
struct MapBuilding;   // map.h
struct MapProp;       // map.h
struct MapTree;       // map.h
class SnapshotReader; // snapshot.h

// A squad's garrison state (buildings.md 2). Stored value; append only.
enum class GarrisonState : std::uint8_t {
    None = 0,
    Approaching = 1, // Garrison accepted, walking to door D, nobody inside yet
    Entering = 2,    // some living members inside, some outside
    Garrisoned = 3,  // every living member inside
    Exiting = 4,     // leaving through door X, one man per door interval
};

// What an exiting squad does once its leader is out (buildings.md 10.1). Stored value; append only.
enum class ExitOrder : std::uint8_t {
    Stop = 0,     // hold by the door; halt (take cover) once the last man is out
    Move = 1,     // the player's Move (point, pace, formation)
    FallBack = 2, // the player's FallBack, its point fixed when ordered (orders.md 6)
    Run = 3,      // the broken fall-back of a squad that broke inside (buildings.md 9)
    Garrison = 4, // Garrison to another building (point, pace): its own approach from the door
    Mount = 5,    // Mount a carrier (transport.md 4.1, #400): its own approach once the last man is out
};

// A squad's mount state (transport.md 1). Stored value; append only.
enum class MountState : std::uint8_t {
    None = 0,
    Approaching = 1, // Mount accepted, walking to the carrier's ramp, nobody aboard yet
    Boarding = 2,    // some living members aboard, some outside
    Aboard = 3,      // every living member aboard
    Dismounting = 4, // leaving by the ramp, one man per ramp interval
};

// A bearer's phase (crossing.md 5.3-5.4, #1256). Stored value; append only.
enum class CarryPhase : std::uint8_t {
    None = 0,
    Fetching = 1, // walking to his wounded man
    Lifting = 2,  // within arriveRadius of him, standing still for pickup_s
    Carrying = 3, // the man on his back: his position follows the bearer's
};

// A squad's breach state (engineers.md 1). Stored value; append only.
enum class BreachState : std::uint8_t {
    None = 0,
    Approaching = 1, // Breach accepted, walking to the placing cell P, nobody there yet
    Placing = 2,     // the placer is at P or walking to it
};

// A squad's ram state (destruction-v2.md 8). Stored value; append only.
enum class RamState : std::uint8_t {
    None = 0,
    Approaching = 1, // Ram accepted, the tank drives to the approach cell A
    Landing = 2, // within reach of A: the hit lands in step 5 of the next tick, whatever happens to the tank
};

// What a vehicle on a path is doing besides normal driving (vehicles.md 9.7-9.8). Stored values (snapshot):
// append only.
enum class VehicleManoeuvre : std::uint8_t {
    None = 0,
    BackOff = 1, // reversing away from a cell it was kept out of
    KTurn = 2,   // wheeled: turning round with short legs at full lock (9.6)
};
inline constexpr std::uint8_t kVehicleManoeuvreCount = 3;

inline constexpr Tick kNeverTick = UINT32_MAX; // "never" for tick-valued state (last shot, spotted until)

struct Squad {
    PlayerId owner = 0;
    std::vector<std::uint32_t> members; // soldier indices, ascending; fixed at spawn (never added or removed)
    Vec2 destination{};
    bool moving = false;
    // Formation movement (#9). The leader walks to the destination; everyone else aims for a slot placed
    // relative to the leader. The leader is always the lowest-index living member (kNoSoldier once all
    // are dead). `heading` is a unit vector, the way the formation faces.
    std::uint32_t leader = kNoSoldier;
    Vec2 heading{0, 1};
    Formation formation = Formation::Wedge;
    // Slot order (#420): the order in which members take formation slots 1, 2, ... (leader, dead and men
    // inside skipped). Empty = `members` order. A move order that turns the formation by more than
    // the formation row's reslot_deg sets it to the nearest-man assignment for the new heading (and snaps
    // `heading` to it); it holds until the next such order. Always empty or a permutation of `members`.
    std::vector<std::uint32_t> slotOrder;
    // Suppression (#85, combat.md 4.4). A broken squad does not fire and runs at full speed; it rallies
    // when its members' mean suppression drops below broken.exit_mean. `runFrom` is the threat the squad
    // broke from (its most suppressed member's lastThreat), valid while hasRunFrom: the fall-back runs away
    // from it, and the orders filter of a broken squad (#121, orders.md 6.2) reads it. Cleared on rally.
    bool broken = false;
    bool hasRunFrom = false;
    Vec2 runFrom{};
    // Path following (#143), only on a World with a grid. While pathTicket != 0 the squad waits for its A*
    // result and holds where it stands. Then `path` holds the waypoints (pathWaypoints(), the last one is
    // `destination`) and path[pathNext] is the one the leader walks to now. Empty on gridless worlds,
    // which keep the straight-line move.
    std::vector<Vec2> path;
    std::uint32_t pathNext = 0;
    std::uint32_t pathTicket = 0;
    // Vehicle manoeuvres (#547, #162, vehicles.md 9.6-9.8), only for a vehicle squad following a path. A
    // manoeuvre is made of legs: the vehicle rolls manoeuvreDir (-1 reverse, +1 forward) for `manoeuvreLeft`
    // metres more, a wheeled one swinging its nose toward manoeuvreSide (+1 left, -1 right);
    // manoeuvreLegs is the number of the leg under way (1 = first). A back-off is one reverse leg, started
    // when a step into a cell the vehicle cannot enter was undone. A K-turn (wheeled) is up to
    // WorldConfig::kturnMaxLegs legs, reverse first, alternating. `backoffs` counts the blocks on this
    // path (normal driving and K-turn legs); more than WorldConfig::maxBackoffs fail the move. All of it
    // goes back to these values with each new path, new order and halt.
    VehicleManoeuvre manoeuvre = VehicleManoeuvre::None;
    std::int8_t manoeuvreDir = -1;
    std::int8_t manoeuvreSide = 1;
    Scalar manoeuvreLeft = 0;
    std::uint8_t manoeuvreLegs = 0;
    std::uint8_t backoffs = 0;
    // The pace of the player's last Move (#118, orders.md 3): sticky, kept through Stop and a contact halt;
    // the HUD reads it. Its rules apply only with combat rules. While broken, the squad moves at Normal
    // whatever this says (until #121 makes a broken run Fast), and gets this pace back on rallying.
    MovePace pace = MovePace::Normal;
    // Fire control (#119, orders.md 4): when members may pick targets, and the enemy squad they shoot first
    // (kNoSquad = none). Engage sets both; SetFireMode keeps the focus. The focus is cleared by Stop, a new
    // Engage, the squad breaking, and once the focus squad has no living member. Both act only with combat
    // rules; the HUD reads them.
    FireMode fireMode = FireMode::FireAtWill;
    std::uint32_t focusSquad = kNoSquad;
    // Fall back (#120, orders.md 6): set by the FallBack order (pace fast, focus cleared). While set, members
    // pick no targets and ignore their suppression speed_mult. Cleared when the move ends (arrival, Stop,
    // MoveFailed, rally) and by Move and Face; another FallBack recomputes the run. Only with combat rules.
    bool fallingBack = false;
    // Taking cover (#173, formations.md 11.3): the threat point Q of the squad's last halt, valid while
    // hasCoverThreat. Set only on a World with a grid and combat rules; never cleared (the HUD reads it).
    bool hasCoverThreat = false;
    Vec2 coverThreat{};
    // orders.md 5.1 (#910): the unit heading of the squad's last Move's final heading, valid while
    // hasFinalHeading. Set by a Move that carries one and is under way; cleared by the next Move, FallBack,
    // Face and any halt that is not an arrival (stopSquad). formations.md 11.3 rule 2a reads it for Q.
    bool hasFinalHeading = false;
    Vec2 finalHeading{};
    // formations.md 13.4 (#823): the first tick a halted squad shot at may search for cover again. Starts 0.
    Tick coverRetryTick = 0;
    // Drills (#836, drills.md 3, 8). lastShotAt: the last tick a member was shot at (kNeverTick = never).
    // reactUntil: a squad on the move goes to ground until this tick (reacting while tick < reactUntil; 0 =
    // not reacting). contactPoint / contactTick / hasContact: the contact mark the HUD reads, set by a
    // reaction and never cleared (a later contact overwrites it). Set only on a World with combat rules.
    Tick lastShotAt = kNeverTick;
    Tick reactUntil = 0;
    Vec2 contactPoint{};
    Tick contactTick = 0;
    bool hasContact = false;
    // drills.md 5 (#838): the player's option to screen the squad's own crossings with hand smoke. Set by
    // SetScreen, stored even while broken or without smoke; the slice AI never sets it.
    bool screenMoves = false;
    // crossing.md 5.2 (#1256): the player's carry option: its fit men carry its wounded. Set by SetCarry
    // (stored even while broken or without a casevac block) and by spawnWounded(); the AI never sets it in
    // M5.
    bool carry = false;
    // Bounding (#837, drills.md 4, 8): boundPhase 0 None, 1 A (the leader and side-0 followers rush), 2 B
    // (side-1 followers rush); boundTick: the tick the phase began; boundFrom: the leader's position then.
    std::uint8_t boundPhase = 0;
    Tick boundTick = 0;
    Vec2 boundFrom{};
    // Indirect fire (#186, indirect-fire.md 3, 7). A FireMission at missionPoint P is running while
    // missionActive, with roundsLeft rounds still to launch. Ranging: rangingPoint R and rangedCount k
    // (observed impacts on R), valid while hasRanging. setUpTick: the tick the squad last halted (spawn, or a
    // real moving -> halted transition: arrival, Stop, a FireMission's halt, MoveFailed, rally, contact halt;
    // lead ruling #186: a Stop or FireMission to a squad already halted does not restart set-up). All need
    // combat rules to matter and are hashed with them.
    bool missionActive = false;
    Vec2 missionPoint{};
    std::uint32_t roundsLeft = 0;
    // The running (or last) mission's shell (#196, combat.md 6.5); its rounds carry it too.
    Shell missionShell = Shell::HE;
    bool hasRanging = false;
    Vec2 rangingPoint{};
    std::uint32_t rangedCount = 0;
    Tick setUpTick = 0;
    // Firing arcs (#929, arcs.md 5.4, 6, 9). packUntil: a halted directed team that accepted a moving order
    // is packing up while tick < packUntil (0 = not): it is `moving` but no man gets a goal. lay / hasLay: a
    // listed mortar squad's laid bearing L (a unit vector), set at every halt and by a re-lay. Hashed (with
    // the snapshot) for a squad that is a directed team or has a lay only, so a run with no listed unit is
    // unchanged.
    Tick packUntil = 0;
    Vec2 lay{};
    bool hasLay = false;
    // Smoke (#195, combat.md 6.1, 6.3): the squad's source and uses left, fixed at spawn from its unit type
    // (smoke.unit_overrides first, then smoke.carriers by class; a generic spawn or a World without combat
    // rules carries none), and the first tick it may use smoke again. Hashed with combat rules.
    SmokeSource smokeSource = SmokeSource::None;
    std::uint32_t smokeCharges = 0;
    Tick smokeReadyTick = 0;
    // Garrisoning (#226, buildings.md 4-10, 12). garrisonBuilding is the building of every state but None
    // (kNoBuilding then); `door` is D while Approaching / Entering and X while Exiting. One man passes the
    // door per door interval: not before nextDoorTick. garrisonStartTick: the first entry (reslots count from
    // it). While Exiting, exitOrder (with exitTarget, exitPace, exitFormation) is what the squad does once
    // its leader is out; exitStarted says it has begun. Q reuses coverThreat. Hashed unconditionally.
    GarrisonState garrisonState = GarrisonState::None;
    std::uint32_t garrisonBuilding = kNoBuilding;
    CellXY door{};
    Tick nextDoorTick = 0;
    Tick garrisonStartTick = 0;
    ExitOrder exitOrder = ExitOrder::Stop;
    Vec2 exitTarget{};
    MovePace exitPace = MovePace::Normal;
    Formation exitFormation = Formation::Auto;
    bool exitStarted = false;
    // Garrison exit with a stored Mount (transport.md 4.1): the carrier squad it then approaches.
    std::uint32_t exitCarrier = kNoSquad;
    // Infantry transport (#400, transport.md 4-11). mountCarrier is the carrier of every state but None
    // (kNoSquad then). While Dismounting, mountOrder (with mountTarget, mountPace, mountFormation and, for a
    // stored Mount, mountNextCarrier) is what the squad does once its leader is out; mountStarted says it has
    // begun. nextRampTick: on a carrier squad, the first tick a man may pass its ramp (in or out). Hashed
    // unconditionally.
    MountState mountState = MountState::None;
    std::uint32_t mountCarrier = kNoSquad;
    ExitOrder mountOrder = ExitOrder::Stop;
    Vec2 mountTarget{};
    MovePace mountPace = MovePace::Normal;
    Formation mountFormation = Formation::Auto;
    std::uint32_t mountNextCarrier = kNoSquad;
    bool mountStarted = false;
    Tick nextRampTick = 0;
    // Breaching (#448, engineers.md 3-5, 12). breachCharges: charges left (breach.charges at spawn for an
    // engineer squad, 0 for every other). While breachState is not None: the aim cell A, the placing cell P
    // and the stand point S, fixed when the order was accepted. While Placing: the tick Placing began, the
    // work ticks done and the placer (a soldier index; kNoSoldier otherwise). Hashed with the breach rules.
    std::uint32_t breachCharges = 0;
    BreachState breachState = BreachState::None;
    CellXY breachA{}, breachP{};
    Vec2 breachS{};
    Tick placeStart = 0;
    std::uint32_t breachProgress = 0;
    std::uint32_t breachPlacer = kNoSoldier;
    // Ram (#849, destruction-v2.md 8): the building, the rammed bay c_t and the approach cell A while
    // ramState is not None (kNoBuilding otherwise). Hashed and saved with the destruction_v2 sections.
    RamState ramState = RamState::None;
    std::uint32_t ramBuilding = kNoBuilding;
    CellXY ramBay{}, ramApproach{};
    // Hand grenades (#850, destruction-v2.md 7.2): the grenades the squad has left, fixed at spawn from
    // destruction_v2.grenade (carriers, per_squad); 0 for every other squad and without the block. Hashed
    // and saved with the destruction_v2 sections.
    std::uint32_t grenades = 0;

    // Every field: a save game round-trips squads exactly (#265). A new field also goes in
    // World::saveSnapshot / readSnapshot (snapshot.cpp); the round-trip test compares squads with this.
    friend bool operator==(const Squad&, const Squad&) = default;
};

// A garrisoned soldier's slot (buildings.md 1, 12): a facade cell of `building` on `floor` (0 = ground).
struct SoldierSlot {
    std::uint32_t building = 0;
    CellXY cell{};
    std::int32_t floor = 0;
};

// Read-only order preview (#909, formations.md 11): one squad's request for World::planHalts(). The squad
// would be ordered to Move to `destination` and halt facing `heading` in `formation`.
struct HaltPlanRequest {
    std::uint32_t squad = 0;
    Vec2 destination{};
    Vec2 heading{0, 1}; // any direction (normalised; zero or non-finite: (0, 1))
    Formation formation = Formation::Auto;
    // The Move would carry `heading` as its final heading (orders.md 5.1, Command::finalHeading): the halt
    // turns to it and Q takes it (formations.md 11.3 rule 2a). False: a Move with none, so `heading` is only
    // the guess of the way the squad ends up facing (rule 4), and a final heading the squad holds from an
    // earlier order is not used (the Move clears it). A zero or non-finite heading with this set is no final
    // heading, as for the command (#999).
    bool hasFinalHeading = false;
};

// One living man of a planned halt. `slot` is where his formation slot falls (the point he walks to, and the
// cell he halts in); `stand` is where he ends: the centre of `coverCell` when he steps to cover, else `slot`.
struct HaltPlanMember {
    std::uint32_t soldier = 0;
    Vec2 slot{};
    Vec2 stand{};
    CellXY slotCell{};
    CellXY coverCell{};     // the cover cell 11.4 picks (the slot's cell when he stays or seeks none)
    std::uint32_t rank = 0; // 11.1 rank of coverCell against the plan's Q: 2 heavy or hidden, 1 light, 0 none
    bool hidden = false;    // rank 2 because Q cannot see the cell, not because of heavy cover
    bool seeker = false;    // takes cover at all (class uses cover, not the placer, a dragger or a bearer)
};

// A squad's planned halt. `members` are the living men that walk to a slot (not the ones inside a building or
// aboard a carrier, nor the breach placer), in the squad's member order. Empty when the order would not be
// accepted or the move would fail.
struct HaltPlan {
    std::uint32_t squad = 0;
    Vec2 destination{}; // as the move would have it: clamped onto the map, snapped to enterable ground
    Vec2 threat{};      // Q (11.3)
    bool threatGuessed = false;
    std::vector<HaltPlanMember> members;
};

// squadGarrison(s) (buildings.md 12): state, building (kNoBuilding with None) and door (D or X).
struct SquadGarrison {
    GarrisonState state = GarrisonState::None;
    std::uint32_t building = kNoBuilding;
    CellXY door{};
};

// squadMount(s) (transport.md 11): state and carrier squad (kNoSquad with None).
struct SquadMount {
    MountState state = MountState::None;
    std::uint32_t carrier = kNoSquad;
};

// squadBreach(s) (engineers.md 12): state, A and P (meaningful unless None), the work ticks done and the
// work ticks a charge takes (round(place_s x 20); 0 without the breach rules).
struct SquadBreach {
    BreachState state = BreachState::None;
    CellXY aim{}, placing{};
    std::uint32_t progress = 0;
    std::uint32_t placeTicks = 0;
};

// squadRam(s) (destruction-v2.md 8): the ram state, the building, the rammed bay c_t and the approach cell A
// (meaningful unless None).
struct SquadRam {
    RamState state = RamState::None;
    std::uint32_t building = kNoBuilding;
    CellXY bay{}, approach{};
};

// A placed charge waiting for its fuse (engineers.md 6). Sim state, hashed. It never moves and outlives its
// squad.
struct PlacedCharge {
    CellXY aim{};                         // A: the blast is at its centre
    std::uint32_t building = kNoBuilding; // the building A was a cell of when the order was accepted
    PlayerId owner = 0;
    std::uint32_t firer = 0; // the placer (kill credit; he may be dead by the blast)
    std::uint32_t squad = 0;
    Tick blastTick = 0; // goes off in step 5 of this tick

    friend bool operator==(const PlacedCharge&, const PlacedCharge&) = default;
};

// One gap blown in a wall or hedge (engineers.md 7). Sim state, hashed: the World's grid has no feature on
// `cells` any more.
struct BreachGap {
    CellXY aim{};              // A
    std::vector<CellXY> cells; // the gap cells, y then x

    friend bool operator==(const BreachGap&, const BreachGap&) = default;
};

// Vehicle wrecks (#1335, docs/design/wrecks.md 8.2). A hulk's stage (stored value; append only) and the hulk:
// its vehicle (soldier index), its stage, the tick that stage began (placement for a cold hulk, the brew-up
// tick tb for a burning one, the cooling tick for one that burnt out) and its cells in footprint order (3.1;
// empty when no cell round the vehicle could take one, 3.2). Sim state, hashed when the list is not empty.
enum class HulkStage : std::uint8_t { Cold = 0, Burning = 1 };
struct Hulk {
    std::uint32_t vehicle = 0;
    HulkStage stage = HulkStage::Cold;
    Tick stageTick = 0;
    std::vector<CellXY> cells;

    friend bool operator==(const Hulk&, const Hulk&) = default;
};
// wrecks.md 3.1, a pure function: the cells of the 5 x 5 block round cp = cell(p), in row order (dy outer, dx
// inner), whose centre is inside the hull rectangle (length_m x width_m, centred on p, long axis along the
// unit heading h; inclusive), or that are cp, and for which canTake(c) holds. canTake decides 3.2 and must
// also say whether c is in the grid. Every operation in Scalar, in the design's order (no trigonometry).
std::vector<CellXY> hulkFootprint(Vec2 p, Vec2 h, Scalar lengthM, Scalar widthM,
                                  const std::function<bool(CellXY)>& canTake);

// Why a missile in flight never struck (vehicles.md 10.5 step 3). Carried by MissileLost; append only.
enum class MissileLostReason : std::uint8_t {
    Target = 0,   // the target died (or went aboard a carrier) before impact
    Guidance = 1, // command guidance: the shooter died (or went aboard), or his line to the target is blocked
    Smoke = 2,    // fire-and-forget: the line from the launch point is blocked and the seeker lost the target
};
inline constexpr std::size_t kMissileLostReasonCount = 3;

// One missile between launch and impact (vehicles.md 10.5 step 2). Sim state, hashed when there is any. It
// outlives its shooter (kill credit stays his) and its target.
struct MissileInFlight {
    std::uint32_t shooter = 0; // soldier index
    std::uint32_t target = 0;  // soldier index
    std::uint32_t weapon = 0;  // index into DataTables::weapons; always a missiles.weapons row
    Vec2 launch{};             // L: the shooter's position at launch
    bool elevated = false; // the shooter was on an upper floor at launch (buildings.md 7.2: the line from L)
    Scalar hitChance = 0;  // p: the built hit chance at launch (combat.md 3.3)
    Tick impactTick = 0;   // resolves at the start of the shooting step of this tick

    friend bool operator==(const MissileInFlight&, const MissileInFlight&) = default;
};

// A crew's smoke reflex waiting for its tick (vehicles.md 10.6 rule 2). Sim state, hashed when there is any.
struct SmokeReflex {
    std::uint32_t squad = 0; // the warned vehicle's squad
    Vec2 toward{};           // the missile's launch point L: the dischargers fire toward it
    Tick tick = 0;           // fires at the start of this tick, before orders

    friend bool operator==(const SmokeReflex&, const SmokeReflex&) = default;
};

// One smoke cloud (combat.md 6.2). Sim state, hashed. `centre` is a grid cell (it may lie outside the grid
// only in a World without one, where clouds cover nothing). rc, buildTicks, lifeTicks and fadeTicks come from
// the source's data when the cloud is made (build, life and fade at least 1 tick).
struct SmokeCloud {
    std::uint32_t id = 0; // world counter, +1 per cloud
    SmokeSource source = SmokeSource::None;
    std::uint32_t weapon = kNoWeapon; // source Shell: the weapon index that fired the round (#196)
    CellXY centre{};
    Tick startTick = 0; // active from this tick on
    std::uint32_t rc = 0;
    Tick buildTicks = 1, lifeTicks = 1, fadeTicks = 1;
};

// A cloud as the presentation reads it (smokeClouds()): `radius` r(a) in cells and `density` d(a) at the
// World's tick(); both 0 while the cloud waits to start.
struct SmokeCloudView {
    std::uint32_t id = 0;
    SmokeSource source = SmokeSource::None;
    std::uint32_t weapon = kNoWeapon; // source Shell: the weapon index (mortar_81 or mortar_120 today)
    CellXY centre{};
    Tick startTick = 0;
    Tick lifeTicks = 0;
    std::uint32_t radius = 0;
    Scalar density = 0;
};

// One indirect round between launch and impact (indirect-fire.md 3.6). Sim state, hashed.
struct RoundInFlight {
    std::uint32_t id = 0;     // world counter, +1 per launch
    PlayerId owner = 0;       // the firing side
    std::uint32_t squad = 0;  // the firing squad (the round lands even if the squad is gone)
    std::uint32_t firer = 0;  // soldier index of the tube at launch (kill credit)
    std::uint32_t weapon = 0; // index into DataTables::weapons
    Vec2 impact{};            // I
    Tick landTick = 0;        // lands in step 5b of this tick
    Vec2 rangingPoint{};      // the squad's R at launch
    Shell shell = Shell::HE;  // the mission's shell at launch (#196)
};

// A suppressible soldier's state (combat.md 4.3). Stored value; append only.
enum class SuppressionState : std::uint8_t { None = 0, Suppressed = 1, Pinned = 2 };

// What happened during the last step, for presentation (tracers, sounds, death animations). Output
// only: derived from state, rebuilt every step, never read by the sim and not part of stateHash().
// CoverHit (#84, combat.md 3.3): the shot would have hit, but struck the target's hard cover and was stopped
// by it (no damage). Presentation puts the impact on the cover, not on the soldier.
// Suppression (#85, combat.md 4): StateChanged (`target` = the soldier, `state` = its new state),
// SquadBroken and SquadRallied (`squad`). Those leave shooter, target and weapon unused (kNoSoldier /
// kNoWeapon) unless stated.
// MoveFailed (#143, `squad`): a move (order or fall-back) found no way to its destination, so the squad
// halted where it stands (hud.md toast).
// Victory (#128, scenarios.md 7), only with WorldConfig::victory: PointNeutralised (`point`, `player` = the
// previous owner), PointCaptured (`point`, `player` = the new owner), MatchEnded (`player` = the winner when
// matchOutcome().state is Won; the full outcome is matchOutcome()).
// ContactHalt (#118, `squad`): a moving squad whose pace halts on contact (careful) stopped this tick because
// a member could engage an enemy (orders.md 3 rule 4). Not sent for Stop, arrival or a broken squad.
// OrderDropped (#119, orders.md 1, `squad`, `order` = the command's type): a valid order for the player's own
// squad that a rule refused: Engage on a squad that does not exist, is the player's own, or has no living
// member; Face at a point that is not finite, is off the map or within arriveRadius of the leader, or for a
// wheeled vehicle that arcs.turrets does not list (orders.md 5, arcs.md 4.2); FallBack in a World without
// combat rules (no fall-back distance); Move to a point that is not finite, or so far off that its squared
// distance from the leader is not finite (#95: the squad is left exactly as it was; a finite point off the
// map is clamped into it, not refused). Orders for other players' squads, for squads with no living member
// (Face, FallBack, a refused Move), out-of-range enum values and a SpawnSquad whose centre is not finite are
// ignored silently.
enum class CombatEventType : std::uint8_t {
    Shot,
    Hit,
    Kill,
    CoverHit,
    StateChanged,
    SquadBroken,
    SquadRallied,
    MoveFailed,
    PointNeutralised,
    PointCaptured,
    MatchEnded,
    ContactHalt,
    OrderDropped,
    // Indirect fire (#186, indirect-fire.md 7): RoundLaunched (`squad`, `shooter` = the tube, `weapon`, `at`
    // = the mission point P), Impact (`shooter` = the firer, `weapon`, `at` = the impact point I,
    // `indirect`), FireMissionComplete (`squad`, after its last launch). Blast victims get Hit and Kill as
    // built. OrderDropped also covers a refused FireMission (3.1). Both carry the round's `shell` (#196): a
    // smoke round's Impact has no blast, no Hit, and makes a cloud (combat.md 6.5).
    RoundLaunched,
    Impact,
    FireMissionComplete,
    // Smoke (#195, combat.md 6.3-6.4): SmokeLaunched (`squad`, `shooter` = the thrower or the vehicle,
    // `smokeSource`, `at` = the ordered point P). OrderDropped also covers a refused Smoke. A cloud starting
    // or ending emits nothing: the presentation reads smokeClouds().
    SmokeLaunched,
    // Garrisons (#226, buildings.md 12): GarrisonEntered (`squad`, `building`) when every living member is
    // inside; GarrisonExited (`squad`, `building`) when the last one is out. OrderDropped also covers a
    // refused Garrison (4, 5.2) and FireMission / Smoke / Face refused while inside (6.4).
    GarrisonEntered,
    GarrisonExited,
    // Building damage (#295, buildings.md 19.5): BuildingDamaged (`building`, `buildingState` = the new
    // state, 1..4) once when a building's state rises in the damage step, even if states were skipped.
    // Collapse deaths are Kill (`shooter` = the last damaging firer, `weapon` = its weapon); a ruin's squads
    // get GarrisonExited or OrderDropped (Garrison). Not sent for damage loaded from a battle file.
    BuildingDamaged,
    // Vehicle damage (#149, vehicles.md 8.4-8.5): Bounce / Penetration (`shooter`, `target`, `weapon`) after
    // every Hit on an armoured target; VehicleDamaged (`target` = the vehicle, `outcome`) when an outcome or
    // a fate is applied: the death fate (knocked_out or brewed_up, with the Kill), mobility, firepower or
    // shaken (each the first time; shaken every time it is refreshed). Output only, never read by the sim.
    // All three carry `contact` (#1107): on Bounce / Penetration the HullContact the armour roll used; on
    // VehicleDamaged the contact of the hit that caused it (the last hit this tick that set that outcome's
    // mark; for a death by hp with no fate mark, the last Penetration this tick), or none (`hit` false) for
    // a shake from a near miss and a death with no hit this tick.
    Bounce,
    Penetration,
    VehicleDamaged,
    // Infantry transport (#400, transport.md 11): Mounted (`squad`, `carrier`) when every living member is
    // aboard; Dismounted (`squad`, `carrier`) when the last one is out; PassengersHit (`carrier`, `squad`,
    // `killed`, `survived`) for each squad that had men aboard a carrier that died. OrderDropped also covers
    // a refused Mount or Dismount.
    Mounted,
    Dismounted,
    PassengersHit,
    // Breaching (#448, engineers.md 12): ChargePlaced (`squad`, `shooter` = the placer, `cell` = A,
    // `blastTick`) when a charge is set; Breached (`cell` = A, `cells` = the number of gap cells) when a
    // blast opens a gap. The blast itself is an Impact (`weapon` = breach.weapon, `at` = A's centre, not
    // `indirect`) with its Hits and Kills. OrderDropped also covers a refused or abandoned Breach.
    ChargePlaced,
    Breached,
    // Missiles (#384, vehicles.md 10.5): a missile's Shot is its launch; MissileLost (`shooter`, `target`,
    // `weapon`, `missileLost` = why) when it reaches its impact tick and does not strike. One that strikes
    // gives Hit (then Bounce / Penetration, CoverHit) on the impact tick as an instant shot does on the
    // launch tick; one that misses its hit roll gives nothing (it is then simply gone from missiles()).
    MissileLost,
    // Launch warning (#385, vehicles.md 10.6): MissileWarning (`target` = the warned vehicle, `shooter`,
    // `weapon`) on the tick a command missile is launched at a vehicle whose class is in
    // missiles.warning_classes. The crew's smoke reflex, if it comes, is a SmokeLaunched like an ordered one.
    MissileWarning,
    // Crew bail-out (#150, vehicles.md 8.6): CrewBailed (`target` = the dead vehicle, `squad` = the new crew
    // squad or kNoSquad, `survived` = its members) once for every armoured target that dies, after the
    // apply loop's events; `survived` 0 with no squad means the crew was lost.
    CrewBailed,
    // Destruction (#612, destruction.md 13): PropDamaged (`prop` = the prop index, `propState` = its new
    // state) once when a prop's state rises, in the destruction step (or the crush step), even if states were
    // skipped.
    PropDamaged,
    // Destruction cells (#613, destruction.md 13): CellDamaged (`cell` = the cell, `cellClass` = the class of
    // the table entry whose state rose, `cellState` = its new state) once per entry whose state rose in the
    // destruction step, in cell index order, or in the crush step (the cells of one crushing step in cell
    // index order, after those of the crushers before it). A Ground entry whose crater does not show (water,
    // a building cell, a cell that still has its feature) rises without an event: read it with cellState().
    CellDamaged,
    // Destruction buildings (#614, destruction.md 8.2, 13): BuildingFaceHoled (`building`, `face`) once when
    // a face's points first reach face_holed_points, in the building damage step.
    BuildingFaceHoled,
    // Lone trees (#617, destruction.md 10, 13): TreeDamaged (`tree` = the tree index, `treeState` = its new
    // state) once when a tree's state rises, in the destruction step (or the crush step), even if states were
    // skipped. TreeCleared (`tree`) once when a crusher entering a cell of its trunk clears the trunk.
    TreeDamaged,
    TreeCleared,
    // Drills (#836, drills.md 3, 8): ContactReact (`squad`, `at` = the contact point) once when a squad on
    // the move is shot at after react.fresh_s of quiet and goes to ground, in the drills step.
    ContactReact,
    // Casualties (#839, drills.md 6, 8): Wounded (`target`) follows the Kill of a casualty who was wounded,
    // not killed. DragStarted / DragEnded (`shooter` = the dragger, `target` = the wounded man) bracket a
    // drag; DragEnded is also sent for a drag that was dropped: `survived` is 1 for a finished drag, 0 for a
    // drop.
    Wounded,
    DragStarted,
    DragEnded,
    // Destruction v2 (#848, destruction-v2.md 11.2). BuildingHit: `building`, `sectionKind` (wall or roof),
    // `cell` (the section's facade cell or the roof cell), `storey`, `face`, `bay`, `at` = I (struck rounds:
    // the cell centre + n x 1 m), `weapon`, `hitGroup`, `points` = P; one per hit with P > 0, in step 5.
    // SectionDamaged: `building`, `cell`, `storey`, `face`, `bay`, `sectionState` (1 holed, 2 breached), `u`
    // (decimetres from the bay's start), `hitGroup`; one per section per tick, in the destruction step.
    // RoofDamaged: `building`, `cell`, `sectionState` (1 holed, 2 open). FloorLost: `building`, `storey` (the
    // storey that fell). Output only, never read by the sim.
    BuildingHit,
    SectionDamaged,
    RoofDamaged,
    FloorLost,
    // Ram (#849, destruction-v2.md 8): `shooter` = the vehicle, `building`, `cell` = the rammed bay c_t. Sent
    // when the hit lands (step 5), before its BuildingHit events (one per section it gave points to).
    BuildingRammed,
    // Hand grenades (#850, destruction-v2.md 7.2). GrenadeThrown: `shooter` = the thrower, `target` = the man
    // he threw at, `building`, `cell` = the target's slot cell, `storey`, `interior` = the throw goes in the
    // window; sent in step 4 when he throws instead of firing. Its landing, `delay_s` later, is an Impact
    // (`shooter` = the thrower, `weapon` = the grenade, `at` = P) with `interior` true for a grenade that
    // went in. Output only.
    GrenadeThrown,
    // Firing arcs (#929, arcs.md 5.3): ArcReaim (`squad`, `at` = the threat point Qr) once when a halted,
    // set-up directed team shot at from outside its arc turns to face the shooter by itself, in the drills
    // step. Output only, never read by the sim.
    ArcReaim,
    // Building fire (#1036, building-fire.md 11): BuildingFire (`building`, `fireStage` 1..4, and on stage 1
    // `fireCause`: -1 = HE, else the building it spread from) once on the tick b reaches each stage, in the
    // fire step (step 6, before BuildingDamaged). Output only, never read by the sim.
    BuildingFire,
    // Casualty carry (#1256, crossing.md 5.3-5.5). CarryStarted (`shooter` = the bearer, `target` = the
    // wounded man) when the lift ends and the carry begins; CarryEnded (same fields) when it ends: `survived`
    // 1 when the pair boarded a carrier (5.5), 0 for a drop (5.4). WoundedLost (`target`, `carrier` = the
    // carrier squad, or kNoSquad) when a wounded man dies of his wounds: aboard a carrier that is killed
    // (5.5), or, from S-CROSS (#1255, 4.2 step 2), on his deadline. Output only, never read by the sim.
    CarryStarted,
    CarryEnded,
    WoundedLost,
    // Crossing (#1255, crossing.md 4.2 step 1), only with WorldConfig::crossing: WoundedTreated (`target` =
    // the listed wounded man) on the step he is first in the exit zone. MatchEnded, as for victory, ends it.
    // Output only, never read by the sim.
    WoundedTreated,
    // Vehicle wrecks (#1335, wrecks.md 8.4). HulkPlaced (`target` = the vehicle, `hulkStage`, `cells` = its
    // cell count) when a vehicle that died or was immobilised lays its hulk; HulkStage (`target`,
    // `hulkStage`) when an existing hulk begins burning or cools. Both in the hulk step (step 6, after the
    // apply step). Output only, never read by the sim.
    HulkPlaced,
    HulkStage
};

enum class HitKind : std::uint8_t { Wall = 0, Roof = 1 };

struct CombatEvent {
    CombatEventType type = CombatEventType::Shot;
    std::uint32_t shooter = 0;                       // soldier index
    std::uint32_t target = 0;                        // soldier index
    std::uint32_t weapon = 0;                        // index into DataTables::weapons
    std::uint32_t squad = 0;                         // SquadBroken / SquadRallied: squad index
    SuppressionState state = SuppressionState::None; // StateChanged: the new state
    std::uint32_t point = 0;                         // PointNeutralised / PointCaptured: index in file order
    PlayerId player = 0;                             // victory events: see above
    CommandType order = CommandType::Move;           // OrderDropped: the refused command's type
    Vec2 at{};                                       // RoundLaunched, SmokeLaunched: P; Impact: I
    bool indirect = false;                           // Impact: true for an indirect round
    Shell shell = Shell::HE;                         // RoundLaunched, Impact (#196); HE for direct HE
    SmokeSource smokeSource = SmokeSource::None;     // SmokeLaunched
    bool drill = false; // SmokeLaunched (#838): true for a throw the squad's own drill made (drills.md 5)
    std::uint32_t building = kNoBuilding;              // GarrisonEntered / GarrisonExited / BuildingDamaged
    std::int32_t buildingState = 0;                    // BuildingDamaged: the new state (buildings.md 19.1)
    VehicleOutcome outcome = VehicleOutcome::NoEffect; // VehicleDamaged (#149)
    std::uint32_t carrier = kNoSquad;                  // Mounted, Dismounted, PassengersHit: carrier squad
    std::uint32_t killed = 0, survived = 0;            // PassengersHit; CrewBailed: survived
    CellXY cell{};                                     // ChargePlaced, Breached: the aim cell A
    std::uint32_t cells = 0;                           // Breached: gap cells
    Tick blastTick = 0;                                // ChargePlaced
    MissileLostReason missileLost = MissileLostReason::Target; // MissileLost
    // Destruction (#612, destruction.md 3.3, 13). Hit and CoverHit: `struck` = the round struck cover (hit
    // roll passed, then the block roll) and `cell` is the struck cell, the first of the target's cover cells
    // whose row is heavy; `struck` stays false when it struck cover that is not a heavy cell (a garrisoned
    // man's building row) and for every Hit that did not strike cover. PropDamaged: prop, propState.
    bool struck = false;
    std::uint32_t prop = UINT32_MAX;
    std::int32_t propState = 0;
    DestructionClass cellClass = DestructionClass::Fence; // CellDamaged (with `cell`)
    std::int32_t cellState = 0;                           // CellDamaged
    std::uint32_t face = 0;          // BuildingFaceHoled (with `building`): the face index
    std::uint32_t tree = UINT32_MAX; // TreeDamaged, TreeCleared
    std::int32_t treeState = 0;      // TreeDamaged
    // Event id (#848, destruction-v2.md 11.2): the tick the event was made in and its index in that tick's
    // event list, set when the step ends: (tick, seq) is unique in a run and stable on replay.
    Tick tick = 0;
    std::uint32_t seq = 0;
    // Destruction v2 events (see BuildingHit .. FloorLost).
    HitKind sectionKind = HitKind::Wall;
    WallGroup hitGroup = WallGroup::Bullet;
    std::int32_t storey = 0;
    std::uint32_t bay = 0;
    std::int32_t sectionState = 0;
    std::uint32_t u = 0;
    std::int32_t points = 0;
    // Hand grenades (#850, 11.2): Impact (a grenade that went in a window: a room blast) and GrenadeThrown
    // (the throw goes in the window).
    bool interior = false;
    // BuildingFire (#1036): the stage reached and, on stage 1 only, the cause (-1 = HE; stages 2-4 carry -1).
    std::int32_t fireStage = 0;
    std::int32_t fireCause = -1;
    // Bounce, Penetration, VehicleDamaged (#1107): where on the hull the hit struck (see Bounce above); a
    // default HullContact (`hit` false) on every other event.
    HullContact contact{};
    simcore::HulkStage hulkStage = simcore::HulkStage::Cold; // HulkPlaced, HulkStage (#1335)
};

// A hand grenade in the air (#850, destruction-v2.md 7.2, 12). Sim state, hashed and saved with the
// destruction_v2 sections: the thrower (kill credit), the building, the point P it lands at (the slot cell's
// centre for one that goes in, the point 0.5 m outside the wall line for one that misses the window), the
// storey, whether it went in, and the tick it lands in step 5. At most one per thrower at a time.
struct GrenadeInFlight {
    std::uint32_t thrower = 0;
    std::uint32_t building = kNoBuilding;
    Vec2 at{};
    std::int32_t storey = 0;
    bool in = false;
    Tick landTick = 0;

    friend bool operator==(const GrenadeInFlight&, const GrenadeInFlight&) = default;
};

inline constexpr std::uint32_t kNoTarget = UINT32_MAX;
// formations.md 11.7: how close a goal must be to a cover cell's centre to count as "sent there" (metres).
// The sim writes the centre itself, so this only absorbs float noise; it is not a balance number.
inline constexpr Scalar kCoverGoalToleranceM = Scalar(0.01);

// #96: world-wide caps. Commands will come over the network, so one command must not be able to exhaust
// memory, and soldier and squad indices are std::uint32_t with UINT32_MAX as "none" (kNoSoldier, kNoSquad,
// kNoTarget). INVARIANT: soldierCount() <= kMaxSoldiers and squads().size() <= kMaxSquads, always, so no
// index or uint32 loop counter can wrap. Every way in keeps it: a SpawnSquad that would pass either cap (or
// asks for more than kMaxSquadSize soldiers, data.h) is ignored whole, like an order for another player's
// squad (an empty squad, count or unit size 0, adds no soldier but does use a squad index, so it counts
// against kMaxSquads); a crew bail-out past either cap has no survivors (vehicles.md 8.6's draws still
// happen); loadSnapshot() refuses a save with more. The decisions read only the command and the counts,
// the same on every peer.
// Engine limits, not balance numbers (the movement reference run, 250 squads of 8, has 2,000 soldiers).
inline constexpr std::uint32_t kMaxSoldiers = 65536;
inline constexpr std::uint32_t kMaxSquads = 65536;

// A save game (#265) carries the World's state but not this: loadSnapshot() takes the same config again
// (its seed comes from the snapshot). A new tunable below must join configFingerprint() in snapshot.cpp, so
// a snapshot refuses to load under other numbers.
struct WorldConfig {
    std::uint64_t seed = 0;
    // Balance tables for typed spawns and direct fire. Not owned: must outlive the World. Null = no
    // unit types (every spawn is a generic unarmed soldier).
    const DataTables* data = nullptr;
    // The battlefield for line of sight, cover and concealment (#83). Not owned: must outlive the World.
    // Null = an endless open plain (no forest, no features): until the map loader (#90) feeds a real
    // grid, that is every World. Soldiers outside the grid stand on open ground.
    const GameplayGrid* grid = nullptr;
    // The win condition (#128, scenarios.md): capture points, tickets, match end. Not owned: must outlive
    // the World. Null = a sandbox with no win condition (tests, benchmarks), hashed as before.
    const VictoryConfig* victory = nullptr;
    // The crossing objective (#1255, crossing.md 4): the scenario's `crossing` block. Not owned: must outlive
    // the World. Null = none, hashed as before. A World given both this and `victory` is refused
    // (worldConfigError()).
    const CrossingConfig* crossing = nullptr;
    // The weather schedule (#938, weather.md 3): the scenario's `weather` block, or simcli --weather's one
    // preset. Not owned: must outlive the World. Null = no weather (no sight limit, smoke lives as in data),
    // hashed as before.
    const WeatherConfig* weather = nullptr;
    // The scenario's sides (#233, formations.md 11.8): each side's `player` and `start_zone`, which taking
    // cover reads to guess where the enemy is (11.3 rule 3). Not owned; read only while the World is
    // constructed (pass &LoadedScenario::sides). Null or empty = no zones (tests, --demo, benchmarks), hashed
    // as before.
    const std::vector<ScenarioSide>* sides = nullptr;
    // The map's buildings (#225, buildings.md 3): pass &LoadedMap::buildings with that map's grid. Not owned;
    // read only while the World is constructed (the table it builds is static map data, not hashed state).
    // Ignored without a grid. Null or empty = no buildings (tests, --demo, benchmarks).
    const std::vector<MapBuilding>* buildings = nullptr;
    // Damage carried in from earlier battles (#295, buildings.md 19.10): entry b is building b's damage
    // points (the battle file's buildings[] mapped to building indices by its loader, which also refuses
    // unknown ids and a garrison in a ruin). D(b) = clamp(entry, 0, SP(b)), the state follows, with no event,
    // no collapse roll and no points; a ruin has ruin cells from tick 0. Missing entries are 0. Not owned;
    // read only while the World is constructed. Ignored without combat rules (building_damage) or buildings.
    const std::vector<std::int32_t>* buildingDamage = nullptr;
    // The map's props (#612, destruction.md 4): pass &LoadedMap::props with that map's grid. Not owned; read
    // only while the World is constructed. The polygon props, in file order, are the World's props 0 ..
    // propCount() - 1 (fences are lines and are ignored here). Ignored without a grid or the destruction
    // rules, except that each polygon entry owns its cells for the observed check with or without them
    // (indirect-fire.md 1.1, #1212). Null or empty = no props that wear.
    const std::vector<MapProp>* props = nullptr;
    // The map's lone trees (#617, destruction.md 10): pass &LoadedMap::trees. Not owned; read only while the
    // World is constructed; file order = the tree index. Ignored without a grid, the destruction rules or
    // their `tree` class. Null or empty = no trees.
    const std::vector<MapTree>* trees = nullptr;
    Scalar soldierSpeed = Scalar(1.6); // metres per second, steady walk/jog
    Scalar arriveRadius = Scalar(0.25);
    // Formations (#9, #104): spacing, pacing, turn rate and re-slot angle come from a FormationTable
    // (formations.csv). A World whose data has `formations` reads it; this pointer, when set, replaces it
    // (a test's variant table, or the table of a data-less run such as the movement benchmark). Not owned:
    // must outlive the World. With neither, worldConfigError() refuses the config: there are no
    // formation numbers in simcore.
    const FormationTable* formations = nullptr;
    // Vehicles (#13): units whose mobility is wheeled or tracked (UnitDef::drives()) use the kinematic mover
    // in vehicle.h with their chassis row of data/mobility.csv (DataTables::chassis, #97) and a top speed of
    // their own speed_offroad_kmh (the mover has no terrain speeds yet).
    Scalar vehicleArriveRadius = Scalar(1); // metres; a vehicle halts within this of its goal
    // Pathfinding (#143), used only with a grid. Engine budget, not balance: A* node expansions spent per
    // tick over all queued requests (path.h), and a cap per request (0 = none: an unreachable goal then
    // searches the start's whole connected area once, ~262k cells on a 512 x 512 map).
    std::uint32_t pathExpansionsPerTick = 20000;
    std::uint32_t pathMaxExpansions = 0;
    // A destination on a cell the squad cannot enter moves to the nearest one it can, searched in rings
    // of Chebyshev distance 1 .. this many cells (ties: lowest y, then lowest x).
    std::uint32_t goalSnapCells = 16;
    // A vehicle on a path steers at a point this far ahead along it (pursuePath()): max(min, speed x s).
    Scalar vehicleLookaheadMinM = Scalar(6);
    Scalar vehicleLookaheadS = Scalar(0.6);
    // Engine constants of the back-off (vehicles.md 9.2, 9.7, #547): a vehicle whose step into a cell it
    // cannot enter was undone reverses this many metres, and a path's move fails on the block after this
    // many.
    Scalar backoffM = Scalar(3);
    std::uint8_t maxBackoffs = 3;
    // Slowing for corners (vehicles.md 9.5, #162): the bend at a path waypoint is measured over chords this
    // many metres back and forward along the path (CornerPlan::windowM).
    Scalar cornerWindowM = Scalar(12);
    // The K-turn (vehicles.md 9.6, #162): a wheeled vehicle no faster than standingSpeed (m/s) may start
    // one, and it has at most kturnMaxLegs legs.
    Scalar standingSpeed = Scalar(0.5);
    std::uint8_t kturnMaxLegs = 4;
};

// Where slot `slot` of a formation sits relative to the leader, in the formation's own frame: x metres to
// the right, y metres forward (negative = behind). Slot 0 is the leader at {0, 0}. Followers fill slots
// 1, 2, ... in member order; Line and Wedge alternate right, left, further right, ...
// `row` is the formation's own row (FormationTable::row(formation)).
Vec2 formationOffset(Formation formation, std::uint32_t slot, const FormationRow& row);
// Final placement of a trailing wedge slot beside an intact wall, shared by the move and preview.
Vec2 wallRank(const GameplayGrid& grid, Vec2 slot, Vec2 dest, Formation formation, const FormationRow& form,
              std::uint32_t index);

// formations.md 13.2 (#821): soldier `soldier` (World index)'s fixed slot offset in the formation frame, each
// axis within +/- row.jitterM, from a hash of the index alone (no RNG, no state). Followers only: the leader
// gets none, and the 3.3 re-slot assignment lays slots out without it.
Vec2 formationJitter(std::uint32_t soldier, const FormationRow& row);

// #96: why a World cannot be built from `config`, or "" if it can. Refused:
// - vehicleArriveRadius is not finite or not > 0 (a vehicle could never arrive);
// - backoffM is not finite or not > 0 (a back-off leg could never end);
// - cornerWindowM is not finite or not > 0 (no chord to measure a bend over);
// - standingSpeed is not finite or is negative;
// - no formation table: neither WorldConfig::formations nor config.data->formations (#469);
// - a unit row of config.data has a size outside 0..kMaxSquadSize;
// - a unit row that drives (UnitDef::drives()) has a speed_offroad_kmh that is not finite or is negative
//   (its top speed), or its mobility's chassis (DataTables::chassis, #97) fails chassisValid(): every
//   number finite, accel and decel > 0, radius >= 0, and a turn rate or a radius > 0.
// loadDataDirectory() refuses such rows already; this also covers tables built by hand (tables with a
// vehicle and no mobility.csv have an all-zero chassis). Reads only the
// config, so every peer with the same config gets the same answer.
std::string worldConfigError(const WorldConfig& config);

// Destruction cells (#613, destruction.md 13): one entry of the cell damage table. `cls` is Fence, Hedge or
// Wall (the cell's map line), Forest (terrain forest) or Ground; `state` indexes that class's states, with
// one more for a line crushed or breached away when the class has no gone state of its own (goneState()).
struct CellDamage {
    std::uint32_t cell = 0; // y * width + x
    DestructionClass cls = DestructionClass::Ground;
    std::int32_t state = 0;
    std::int32_t points = 0;
};

// What the player may plan with before an order is sent (arcs.md 9, #928): the combat_rules.json -> arcs row
// of a unit type. `kind` None = unlisted (all round, no set-up).
struct UnitArc {
    enum class Kind : std::uint8_t { None, Turret, Team };
    Kind kind = Kind::None;
    Scalar traverseDegs = 0; // Turret
    Scalar arcDeg = 0;       // Team: full width, 360 = no cone
    Scalar setupS = 0;       // Team
    Scalar teardownS = 0;    // Team
};

// Reads for the HUD (arcs.md 9, #929). squadArc: a listed team's arc (centre = the squad's heading, `arcDeg`
// 360 = no cone). squadSetUp: where a listed team is in its set-up cycle; `endsAt` is the tick packing or
// set-up ends (0 otherwise). squadLay: a listed mortar squad's laid sector; `relayEndsAt` is the tick its
// last halt or re-lay finishes (setUpTick + the weapon's setup_s): a tick already past once the tube is
// ready.
struct SquadArc {
    Vec2 centre{};
    Scalar arcDeg = 0;
};
enum class SetUpState : std::uint8_t { None, Moving, Packing, SettingUp, Ready };
struct SquadSetUp {
    SetUpState state = SetUpState::None;
    Tick endsAt = 0;
};
struct SquadLay {
    Vec2 bearing{};
    Scalar layHalfDeg = 0;
    Tick relayEndsAt = 0;
};

// Crossing a standing wall (#916). The game clock owns the plant and recovery,
// including the ticks where the centre is stationary. Positive normal points out.
struct WallClimb {
    std::uint8_t direction = 0; // idle, east, west, north, south
    std::uint32_t elapsed = 0, duration = 0;
    Scalar start = 0;
    bool active() const { return direction != 0; }
    Scalar phase() const { return duration ? Scalar(elapsed) / Scalar(duration) : 0; }
    Vec2 normal() const {
        switch (direction) {
        case 1:
            return {1, 0};
        case 2:
            return {-1, 0};
        case 3:
            return {0, 1};
        case 4:
            return {0, -1};
        default:
            return {};
        }
    }
};

class World {
  public:
    // Prefer create() where the config comes from outside the program. A World built here from a config
    // that worldConfigError() refuses is INERT: configError() says why, submit() drops every command (none
    // reaches the replay), step() changes nothing (tick() stays 0: do not loop on it) and stateHash() never
    // changes. So a broken chassis can no longer look like a squad that arrived (#96).
    explicit World(const WorldConfig& config = {});
    // A World, or nullopt with worldConfigError()'s text in *error (if given).
    static std::optional<World> create(const WorldConfig& config, std::string* error = nullptr);
    // "" for a working World. Derived from the config alone and fixed at construction, so it is not hashed
    // or saved separately: loadSnapshot() refuses a refused config.
    const std::string& configError() const { return configError_; }

    // Queue a command. It runs at the start of `cmd.tick` (or the next tick
    // if that tick is already past). Commands are also kept for replays.
    void submit(const Command& cmd);

    // Advance the simulation by exactly one fixed tick.
    void step();
    void stepN(std::uint32_t ticks);

    std::uint64_t stateHash() const;
    Tick tick() const { return tick_; }
    const Replay& replay() const { return replay_; }

    // Read-only views for the presentation layer and tests.
    std::size_t soldierCount() const { return posX_.size(); }
    const WallClimb& soldierClimb(std::uint32_t i) const { return climbs_[i]; }
    Vec2 soldierPosition(std::uint32_t i) const { return {posX_[i], posY_[i]}; }
    // Where soldier i is heading this tick (#111, formation-slot overlay): a moving leader's current
    // waypoint or destination; a follower's formation slot around where the leader will be, or the path
    // waypoint it cuts back to when the slot is out of walking reach; at rest, where it stops (a vehicle's
    // full-braking rest point). Set during step() before soldiers move; the spawn position until a move.
    // Meaningless for dead soldiers.
    Vec2 soldierGoal(std::uint32_t i) const { return {goalX_[i], goalY_[i]}; }
    // Vehicles: hull centre is soldierPosition(), hull facing is soldierHeading() (unit vector, x east,
    // y north) and soldierSpeed() is forward speed in m/s. Infantry keep their spawn heading and speed 0.
    Vec2 soldierHeading(std::uint32_t i) const { return {headX_[i], headY_[i]}; }
    Scalar soldierSpeed(std::uint32_t i) const { return speed_[i]; }
    bool soldierIsVehicle(std::uint32_t i) const { return drives_[i] != 0; }
    PlayerId soldierOwner(std::uint32_t i) const { return owner_[i]; }
    // The squad soldier i belongs to (index into squads()); fixed at spawn (#207: a commander groups the
    // enemy soldiers it has spotted by squad, opponent-ai.md 3.2).
    std::uint32_t soldierSquad(std::uint32_t i) const { return squadOf_[i]; }
    // WorldConfig::data as given and the grid the rules read (may be null). A commander reads unit rows and
    // the map's size only (opponent-ai.md 3.1). With buildings that can be damaged (#295) or the breach rules
    // (#448) the grid is the World's own copy of WorldConfig::grid, whose ruined buildings' cells hold
    // Feature::Ruin and whose gap cells (breaches()) hold no feature.
    const DataTables* data() const { return config_.data; }
    const GameplayGrid* grid() const { return config_.grid; }
    bool soldierAlive(std::uint32_t i) const { return hp_[i] > 0; }
    Scalar soldierHp(std::uint32_t i) const { return hp_[i]; }
    // Vehicle damage (#149, vehicles.md 8.5), only ever set on armoured targets: immobilised (never moves or
    // turns again), disarmed (never fires again), shaken while tick() < soldierShakenUntil() (0 = never).
    bool soldierImmobilised(std::uint32_t i) const { return immobilised_[i] != 0; }
    bool soldierDisarmed(std::uint32_t i) const { return disarmed_[i] != 0; }
    Tick soldierShakenUntil(std::uint32_t i) const { return shakenUntil_[i]; }
    std::uint32_t soldierUnitType(std::uint32_t i) const { return unitType_[i]; }
    std::uint32_t soldierWeapon(std::uint32_t i) const { return weapon_[i]; }
    std::uint32_t soldierTarget(std::uint32_t i) const { return target_[i]; }
    // Spotting (#83, combat.md 2.2): soldier i is spotted by side p while spottedUntil(p, i) >= tick().
    // kNeverTick if p has never spotted it (or p has no squads). Without combat rules nothing is tracked
    // and every enemy counts as visible.
    Tick spottedUntil(PlayerId p, std::uint32_t i) const {
        return p < spottedUntil_.size() ? spottedUntil_[p][i] : kNeverTick;
    }
    bool spottedBy(PlayerId p, std::uint32_t i) const {
        const Tick until = spottedUntil(p, i);
        return until != kNeverTick && until >= tick_;
    }
    // Recon optics (#423, combat.md 2.6): how far soldier i sees as an observer, in metres: its unit's listed
    // optics.units spot_range_m, else its class's spot_range_m, times garrison.elevated_spot_mult while it
    // holds an upper-storey slot. The same value spotting and the mortar's observed check use, so the HUD's
    // sight ring can draw it. 0 for an air unit and without combat rules. Pure read.
    Scalar soldierEye(std::uint32_t i) const;
    // Tick of soldier i's last shot, or kNeverTick.
    Tick soldierLastShotTick(std::uint32_t i) const { return lastShotTick_[i]; }
    // Squad of the target of soldier i's last shot, or kNoSquad (#119, orders.md 4.1 rule 4: return fire).
    std::uint32_t soldierLastShotSquad(std::uint32_t i) const { return lastShotSquad_[i]; }
    // Suppression (#85, combat.md 4). Value 0..cap; always 0 / None for classes that are not suppressible
    // and in worlds without combat rules. lastSuppressedTick is kNeverTick until it first gains points;
    // lastThreat is the shooter position of the last shot that gave it points (nullopt if none yet).
    Scalar soldierSuppression(std::uint32_t i) const { return supp_[i]; }
    SuppressionState soldierSuppressionState(std::uint32_t i) const {
        return static_cast<SuppressionState>(suppState_[i]);
    }
    Tick soldierLastSuppressedTick(std::uint32_t i) const { return lastSuppressedTick_[i]; }
    std::optional<Vec2> soldierLastThreat(std::uint32_t i) const {
        return hasThreat_[i] ? std::optional<Vec2>(Vec2{threatX_[i], threatY_[i]}) : std::nullopt;
    }
    // Taking cover (#173, formations.md 11.8), pure reads for the HUD. The cell soldier i took cover in at
    // its squad's last halt (nullopt: none, or released by a move order or death); squad s's threat point Q
    // (nullopt until its first halt on a grid with combat rules); and how well soldier i's current cell
    // protects it against that Q: 2 heavy cover or hidden, 1 light cover, 0 otherwise (also 0 without a Q or
    // for a class that does not use cover).
    std::optional<CellXY> soldierCoverCell(std::uint32_t i) const {
        return hasCover_[i] ? std::optional<CellXY>(CellXY{coverX_[i], coverY_[i]}) : std::nullopt;
    }
    std::optional<Vec2> squadCoverThreat(std::uint32_t s) const {
        return squads_[s].hasCoverThreat ? std::optional<Vec2>(squads_[s].coverThreat) : std::nullopt;
    }
    std::uint32_t soldierCoverRank(std::uint32_t i) const;
    // Pure reads for simcli --move-stats (#821, research 43 section 2); no state behind them. Whether soldier
    // i's class uses cover; the rank (11.1) of his own cell against a threat at `threat`; and the best rank
    // (0 = none) of a cell within `radiusCells` cells (a square) that 11.4 step 3 would accept (walkable on
    // foot, no feature, a clear straight walk), reservations ignored. 0 without a grid or combat rules.
    bool soldierUsesCover(std::uint32_t i) const;
    std::uint32_t soldierCoverRankAgainst(std::uint32_t i, Vec2 threat) const;
    std::uint32_t soldierBestCoverNear(std::uint32_t i, Vec2 threat, std::uint32_t radiusCells) const;
    // "Walking to cover" (#212, formations.md 11.7), pure reads for the HUD's `Taking cover` label; no state
    // behind them. Soldier i is walking to cover when he is alive, has a cover cell, his goal is that cell's
    // centre (within kCoverGoalToleranceM) and he is more than WorldConfig::arriveRadius from it. Only a man
    // the halt sent to a new cell has the centre as his goal: one who stayed keeps the cell he stands in but
    // not its centre as his goal, so he never counts. Squad s is taking cover while it is halted (not
    // `moving`) and any member is walking to cover.
    // Read-only order preview (#909, formations.md 11): where each living man of the squad(s) would halt
    // if ordered to Move now, and the cover cell he would take, by the code the real halt runs (slots: the
    // #420 re-slot, 3.3 sides, jitter, snapGoal; cover: 11.3 Q and 11.4's choice). No state changes and no
    // Rng draw. Reservations: every living soldier's cover cell outside the planned squads as it stands, plus
    // the picks of the plans before it in the list (the real halt takes cover in squad index order: pass them
    // in that order). A request whose squad is not a squad, or whose destination is not finite, gives an
    // empty plan; a heading that is zero or not finite is taken as (0, 1).
    std::vector<HaltPlan> planHalts(std::span<const HaltPlanRequest> requests) const;
    HaltPlan planHalt(std::uint32_t squad, Vec2 destination, Vec2 heading,
                      Formation formation = Formation::Auto, bool hasFinalHeading = false) const;
    // Read-only route preview (#1286, crossing.md 7's approach cue): the waypoints a Move of squad `squad` to
    // `target` at `pace` (nullopt: the squad's own pace now) would give it now, as squadPath() lists them
    // once its path arrives. orderMove()'s own request (moveRequest(): the map clamp, snapGoal, the leader's
    // mobility and cell) searched at once by a copy of the world's path finder, then takePaths()'s waypoints.
    // No state change and no Rng draw. Empty without a grid, for a squad index that is not a squad, and when
    // the Move would not path: a target the order drops (moveTargetUsable, a broken squad's Move toward its
    // threat, an immobilised vehicle), no living member, no enterable goal, no path within pathMaxExpansions.
    // Also empty for a squad inside a building or boarding, aboard or dismounting a carrier: its Move leaves
    // first and paths from there later; and for an out-of-range pace (orders.md 7: the Move would be
    // ignored). The pace decides whether a squad on foot keeps to cover (formations.md 14.2, #1364), judged
    // as the Move will leave the squad: a fall-back in progress is ignored, a broken squad runs. The search's
    // scratch is the size of the grid: ask when the target changes, not every frame.
    std::vector<Vec2> previewRoute(std::uint32_t squad, Vec2 target,
                                   std::optional<MovePace> pace = std::nullopt) const;
    // The approach cue's sight test (#1286, crossing.md 7): true when an enemy of `side` that `side` has
    // spotted now (spottedBy) would spot `soldier`, one of `side`'s men, were he standing at `at`, by
    // updateSpotting()'s own per-pair test (spots(): eye x signature x posture, concealment, sightOpacity).
    // Everything but his position is as it is now: posture (firing, pinned, moving, still), the upper-storey
    // flag, a passenger's invisibility. Enemies `side` has not spotted never count, and contact marks are
    // left out (lead, #1286): a mark is a point, not a man with an eye range. False without combat rules,
    // for a point that is not finite or (with a grid) off the map, and for a soldier not of `side`.
    // The cue does not call this form: it calls the projected one below (#1306), since a man parked while
    // the player plans would be judged still on the route he is about to walk.
    bool knownEnemySees(PlayerId side, std::uint32_t soldier, Vec2 at) const;
    // The approach cue's sight test at the projected posture (lead ruling, #1306): as above, except that
    // `soldier` is judged at the posture he will have while executing the previewed Move at `pace`, moving:
    // posture.moving x that pace's posture_mult, the pace being Fast for a broken squad as its real Move's is
    // (orders.md 6.2, paceRule()). Firing and pinned are not projected: the cue can't know them. Signature,
    // the upper-storey flag, a passenger's invisibility, the enemies `side` has spotted now and no contact
    // marks are as in the form above. `pace` is the pace the previewed Move would carry, as
    // previewRoute() takes it. Also false for an out-of-range pace (orders.md 7: the Move would
    // be ignored). Read-only: no state change and no Rng draw.
    bool knownEnemySees(PlayerId side, std::uint32_t soldier, Vec2 at, MovePace pace) const;
    bool soldierWalkingToCover(std::uint32_t i) const;
    bool squadTakingCover(std::uint32_t s) const;
    // Drills (#836, drills.md 3.2, 8): squad `s` is on the ground after a contact (tick < reactUntil), and
    // its contact mark (empty until the first reaction; a later contact overwrites it).
    bool squadReacting(std::uint32_t s) const { return tick_ < squads_[s].reactUntil; }
    // drills.md 5, 8 (#838): squad `s` has the smoke-on-the-move option on.
    bool squadScreenMoves(std::uint32_t s) const { return squads_[s].screenMoves; }
    // Casualties (#839, drills.md 6, 8): a wounded man is dead for every other rule (hp 0, not alive) and
    // lies where he fell, crawls to cover, or is dragged. kNoSoldier = none.
    bool soldierWounded(std::uint32_t i) const { return wounded_[i] != 0; }
    std::uint32_t soldierDragging(std::uint32_t i) const { return dragging_[i]; }
    std::uint32_t soldierDraggedBy(std::uint32_t i) const { return draggedBy_[i]; }
    // Casualty carry (#1256, crossing.md 5): squad `s` has carry on; the wounded man bearer `i` fetches,
    // lifts or carries, and the bearer of wounded man `i` (kNoSoldier = none); bearer `i`'s phase.
    bool squadCarry(std::uint32_t s) const { return squads_[s].carry; }
    std::uint32_t soldierBearing(std::uint32_t i) const { return bearing_[i]; }
    std::uint32_t soldierCarriedBy(std::uint32_t i) const { return carriedBy_[i]; }
    CarryPhase soldierCarryPhase(std::uint32_t i) const { return static_cast<CarryPhase>(carryPhase_[i]); }
    // Firing arcs (#928, arcs.md 4, 9): a vehicle listed in arcs.turrets has a gun with its own yaw: a world
    // bearing (unit vector) that the hull's turn does not drag, set from the spawn heading and turned toward
    // the target or the guard by the gun step. soldierGunYaw() is nullopt for any other soldier. The guard is
    // where the gun points with nothing to shoot: soldierGuard() is the bearing G an order set, or nullopt
    // for `hull` (straight ahead of the hull; also for an unlisted soldier). unitArc() is the data row of a
    // unit type (kind None for an unlisted one, an unknown index or tables without the block).
    std::optional<Vec2> soldierGunYaw(std::uint32_t i) const {
        return isTurret(i) ? std::optional<Vec2>(Vec2{gunX_[i], gunY_[i]}) : std::nullopt;
    }
    std::optional<Vec2> soldierGuard(std::uint32_t i) const {
        return isTurret(i) && guardMode_[i] != 0 ? std::optional<Vec2>(Vec2{guardX_[i], guardY_[i]})
                                                 : std::nullopt;
    }
    UnitArc unitArc(std::uint32_t unitType) const;
    // Teams and mortars (#929, arcs.md 9): nullopt for a squad that is not listed. squadSetUp()'s state is
    // None for an unlisted squad. All pure.
    std::optional<SquadArc> squadArc(std::uint32_t squad) const;
    SquadSetUp squadSetUp(std::uint32_t squad) const;
    std::optional<SquadLay> squadLay(std::uint32_t squad) const;
    // arcs.md 5.1: `to` is inside the arc of a team standing at `from` with squad heading `heading`,
    // `cosHalf` = TeamArc::cosHalfArc. The edge counts as inside. Pure; the commander (arcs.md 8.2) tests
    // contacts with it.
    static bool inArc(Vec2 from, Vec2 to, Vec2 heading, Scalar cosHalf);
    // combat.md 6.6: a clear line from cell a to cell b is blocked now (opacity >= 1 with this tick's smoke)?
    // The simcli fixtures read it (#838). Pure.
    bool sightBlocked(CellXY a, CellXY b) const { return rules_ && sightOpacity(a, b) >= Scalar(1); }
    // height-sight.md 2.1 (#1323): h(s), the sight height of soldier i in metres above the ground H of his
    // cell, as every sight check of the sim reads it now: a ground vehicle its class's sight_m; an
    // infantryman or engineer (a generic soldier counts as infantry) prone when pinned, standing when he
    // moved during the previous tick and his squad's pace resolves to normal or fast (a broken squad: fast),
    // else crouched; plus slot floor x garrison.floor_height_m inside a building. Negative (none: no relief
    // test) when height in sight is off (no combat rules, no grid, the height_sight block absent or not
    // enabled) and for air classes, which are outside ground sight. Pure; for Unreal's LOS overlay (U-HLOS,
    // #1325, not built yet).
    Scalar sightHeight(std::uint32_t i) const;
    // height-sight.md 6 (#1324): the top of soldier i's hull above his ground, his class's hull_m, for a
    // ground vehicle (a class with a class_m row: mbt, ifv, apc, truck, artillery, aa). Negative (none) for
    // every other class and when height in sight is off.
    Scalar hullHeight(std::uint32_t i) const;
    // height-sight.md 6: vehicle `target` is hull-down against `shooter` now: the ray from h(shooter) to the
    // target's sights is not relief-blocked and the same ray to its hull top (hullHeight()) is. False for a
    // target that is not a ground vehicle, a shooter with no sight height (air), and when height in sight is
    // off. World::fire() multiplies a direct shot's hit chance by hull_down.hit_mult (0.5 in the repository's
    // data) on the same test. Pure.
    bool hullDown(std::uint32_t shooter, std::uint32_t target) const;
    struct Contact {
        Vec2 point;
        Tick tick;
    };
    std::optional<Contact> squadContact(std::uint32_t s) const {
        const Squad& q = squads_[s];
        return q.hasContact ? std::optional<Contact>(Contact{q.contactPoint, q.contactTick}) : std::nullopt;
    }
    // Bounding (#837, drills.md 4, 8): squad `s`'s phase (0 None, 1 A, 2 B), which team soldier `i` is on (0
    // A: the leader and the side-0 followers, 1 B: the side-1 followers), and whether he is rushing now (his
    // team is the one on the move: he moves at the fast pace, ignores his suppression speed and picks no
    // target).
    std::uint8_t squadBoundPhase(std::uint32_t s) const { return squads_[s].boundPhase; }
    std::uint8_t soldierBoundTeam(std::uint32_t i) const;
    bool soldierRushing(std::uint32_t i) const;
    const std::vector<CombatEvent>& events() const { return events_; }
    const std::vector<Squad>& squads() const { return squads_; }
    // The waypoints squad `s` still has to walk, in order (path[pathNext] .. destination), for the path
    // overlay (#111). Empty without a grid, while the path is being searched, and once the move is over.
    std::span<const Vec2> squadPath(std::uint32_t s) const;
    // True while squad `s` waits for its path (it holds position meanwhile).
    bool squadPathPending(std::uint32_t s) const { return squads_[s].pathTicket != 0; }

    // Victory (#128, scenarios.md 7): read-only, for the HUD. victory() is WorldConfig::victory (null =
    // no win condition; then pointStatus() is empty and the rest are zero / Running). Point centre,
    // radius, id, name and starting owner are in victory()->points, in the same order as pointStatus().
    // Side 0 is A (victory()->sideA), side 1 is B.
    const VictoryConfig* victory() const { return config_.victory; }
    // Weather (#938, weather.md 3.3): k, ms and md at tick(), sight_m = 1 / k (none for k = 0), the preset
    // now and the next change. For the HUD; without WorldConfig::weather, present is false.
    WeatherNow weather() const;
    std::span<const PointStatus> pointStatus() const { return points_; }
    // The owning player of point p, or nullopt if none.
    std::optional<PlayerId> pointOwnerPlayer(std::uint32_t p) const;
    std::uint32_t sideTickets(std::uint32_t side) const { return tickets_[side]; }
    // time_limit - tick() while the match runs (the victory's or, #1255, the crossing's time limit); 0 once
    // it is over (matchOutcome().endTick has when) or without either.
    Tick ticksRemaining() const;
    const MatchOutcome& matchOutcome() const { return outcome_; }
    // Crossing (#1255, crossing.md 4), read-only, for the HUD and simcli. crossing() is WorldConfig::crossing
    // (null = none; then crossingWounded() is empty). crossingWounded()[i] is W(i+1)'s state and the tick it
    // was set; crossingSoldier(i) is his soldier index (kNoSoldier until his squad exists).
    // crossingVehicleState(k): listed vehicle k (crossing()->vehicles[k]) as the end check reads it now:
    // across (alive and in the exit zone), lost (dead, or immobilised outside it) or neither. inExitZone(p):
    // rule P on p's 2 m cell (false without a crossing).
    const CrossingConfig* crossing() const { return config_.crossing; }
    std::span<const CrossingWoundedStatus> crossingWounded() const { return crossingWounded_; }
    std::uint32_t crossingSoldier(std::uint32_t i) const;
    enum class CrossingVehicle : std::uint8_t { EnRoute = 0, Across = 1, Lost = 2 };
    CrossingVehicle crossingVehicleState(std::uint32_t k) const;
    bool inExitZone(Vec2 p) const;

    // Indirect fire (#186, indirect-fire.md 7), pure reads for the HUD. The mission fields are on squads().
    // missionSpread(s): the scatter s (metres) the squad's next launch would use now (3.3), 0 if the squad is
    // not an indirect squad or has no mission. roundsInFlight(): every round not yet landed, in launch order.
    Scalar missionSpread(std::uint32_t s) const;
    const std::vector<RoundInFlight>& roundsInFlight() const { return rounds_; }
    // The he.weapons row for weapon index w, or nullptr (no combat rules, or no HE rule for that weapon).
    const HeWeaponRule* heRule(std::uint32_t weapon) const;
    // The smoke.shells row for weapon index w, or nullptr (no combat rules, or no smoke round for it). Public
    // since #208: the commander's mortar smoke (opponent-ai.md 7) asks whether a tube has a smoke round.
    const SmokeShellRule* smokeShellRule(std::uint32_t weapon) const;

    // Smoke (#195, combat.md 6.7), pure reads for the presentation, evaluated at tick(): what the next step's
    // line of sight will read (step 1b cannot add a cloud active this tick, and drops exactly the expired
    // ones). smokeClouds(): every cloud not yet expired, in id order, waiting ones included (radius and
    // density 0). smokeDensity(c): the largest d of the active smoke clouds covering cell c, 0 if none,
    // outside the map or without a grid. The squad fields are on squads().
    // Blast dust (#939, weather.md 5): smokeClouds() lists dust clouds too (source Dust, the weapon index,
    // r and d with d = blast_dust.density x the built fade); smokeDensity(c) reads smoke clouds only and
    // dustDensity(c) dust clouds only (the line of sight reads the larger, weather.md 5.2).
    std::vector<SmokeCloudView> smokeClouds() const;
    Scalar smokeDensity(CellXY c) const;
    Scalar dustDensity(CellXY c) const;

    // Buildings (#225, buildings.md 3 and 12), pure reads. Buildings b = 0 .. buildingCount() - 1 in map file
    // order; none without a grid or WorldConfig::buildings. buildingAt(c): the building whose cell c is, or
    // nullopt (a ruined building still owns its cells). buildingFloors / buildingCapacity are those of b's
    // current damage state (buildings.md 19.4; 0 when ruined); buildingInfo(b) is the static table: b's
    // cells, facade, door cells and its intact floors and capacity. buildingOccupants(b): living soldiers
    // inside b; buildingOwner(b): their player, or nullopt when b is empty (one side per building, 5.2).
    std::uint32_t buildingCount() const { return buildings_.count(); }
    std::optional<std::uint32_t> buildingAt(CellXY c) const { return buildings_.at(c); }
    std::int32_t buildingFloors(std::uint32_t b) const { return bldFloors_[b]; }
    std::int32_t buildingCapacity(std::uint32_t b) const { return bldCapacity_[b]; }
    const BuildingInfo& buildingInfo(std::uint32_t b) const { return buildings_[b]; }
    // Construction (#712, construction.md 5.6), pure reads. buildingWall(b, floor): the index of the wall a
    // man on `floor` of b reads (his slot wall, 5.1); buildingStructureWall(b): floor 0's, the wall that
    // carries the building. nullopt without constructions.json, or for a floor the building does not have.
    // wallId(i): the id of wall i (empty for an index that is none).
    std::optional<std::uint32_t> buildingWall(std::uint32_t b, std::int32_t floor) const;
    std::optional<std::uint32_t> buildingStructureWall(std::uint32_t b) const;
    std::string_view wallId(std::uint32_t wall) const;
    // Building damage (#295, buildings.md 19.9). buildingState(b): 0 intact .. 4 ruined
    // (BuildingDamageState); buildingDamage(b): D(b), the damage points (a battle result's buildings[] is
    // every b with D > 0); buildingStructure(b): SP(b). All 0 without combat rules' building_damage
    // (buildings never take damage). isRuinCell(c): c is a cell of a ruined building.
    std::int32_t buildingState(std::uint32_t b) const { return bldState_[b]; }
    std::int32_t buildingDamage(std::uint32_t b) const { return bldDamage_[b]; }
    std::int32_t buildingStructure(std::uint32_t b) const { return bldSP_[b]; }
    // Building fire (#1036, building-fire.md 11), pure reads; fire is on with building_fire,
    // constructions.json and damageable buildings (fireOn()). Off: class 0, points 0, stage 0, tick -1, cause
    // -1, no neighbours. buildingFireClass(b): 0 none, 1 shell, 2 upper, 3 whole (FireClass);
    // buildingFirePoints(b): F(b); buildingFireIgnitePoints(b): its class's ignite_points (0 for none);
    // buildingFireStage(b): 0 not ignited, then 1 burning, 2 untenable, 3 fallen, 4 out, derived from the age
    // tick() - t_i (the stage the rules read during tick()); buildingFireTick(b): t_i (-1 = not ignited);
    // buildingFireCause(b): -1 HE (or not ignited), else the building it spread from; buildingOnFire(b):
    // stage 1, 2 or 3; fireNeighbours(b): the static list of 10 (every o != b of class != none within o's
    // spread_m of b), in index order.
    bool fireOn() const { return fireOn_; }
    std::int32_t buildingFireClass(std::uint32_t b) const {
        return fireOn_ ? static_cast<std::int32_t>(fireClass_[b]) : 0;
    }
    std::int32_t buildingFirePoints(std::uint32_t b) const { return fireOn_ ? fireF_[b] : 0; }
    std::int32_t buildingFireIgnitePoints(std::uint32_t b) const;
    std::int32_t buildingFireStage(std::uint32_t b) const { return fireOn_ ? fireStage(b) : 0; }
    std::int32_t buildingFireTick(std::uint32_t b) const { return fireOn_ ? fireT_[b] : -1; }
    std::int32_t buildingFireCause(std::uint32_t b) const { return fireOn_ ? fireCause_[b] : -1; }
    bool buildingOnFire(std::uint32_t b) const { return fireOn_ && onFire(b); }
    std::vector<std::uint32_t> fireNeighbours(std::uint32_t b) const {
        return fireOn_ ? fireNbrs_[b] : std::vector<std::uint32_t>{};
    }
    bool isRuinCell(CellXY c) const;
    // Faces (#614, destruction.md 8): buildingFaceCount(b) = the polygon's edges (buildingInfo(b).faces);
    // buildingFacePoints(b, f) = F(b, f); buildingFaceHoled(b, f): F reached face_holed_points as of the last
    // damage step; buildingFallenHalf(b): 0 none, 1 low half, 2 high half (kHalfLow / kHalfHigh, building.h),
    // set when b reached state 3 and kept after the ruin. All 0 without the destruction rules.
    std::uint32_t buildingFaceCount(std::uint32_t b) const {
        return static_cast<std::uint32_t>(buildings_[b].faces.size());
    }
    std::int32_t buildingFacePoints(std::uint32_t b, std::uint32_t f) const { return bldFace_[b][f]; }
    bool buildingFaceHoled(std::uint32_t b, std::uint32_t f) const { return bldFaceHoled_[b][f] != 0; }
    std::uint8_t buildingFallenHalf(std::uint32_t b) const { return bldFallen_[b]; }
    // Destruction v2 (#848, destruction-v2.md 11.3), pure reads; all 0 / empty without the destruction_v2
    // block (sectionsOn() false). A wall section (b, c, k) is the facade cell c of b on storey k: its index
    // is facadeRank(c) * floors(b) + k (floors(b) = buildingInfo(b).floors, the static count);
    // sectionCount(b) = facade cells x floors. roofState / roofPoints(b, c): the roof cell over cell c of b
    // (0 intact, 1 holed, 2 open). floorPoints(b, k): FP(b, k); floorsStanding(b): the storeys still standing
    // by the storey rule (6); floorsNow(b): the storeys that hold slots (buildings.md 19.4, min of state and
    // standing). buildingRevision(b) rises once per destruction step in which any section, roof cell, storey
    // or state of b changed. sectionFallen(b, i): derived: the section's cell is in the fallen half, its
    // storey is not standing, or b is a ruin. breachDoors(b): the door cells 4-adjacent to a facade cell
    // whose storey-0 section is breached, in (y, x) order (5.2).
    struct SectionView {
        CellXY cell{};
        std::uint32_t face = kNoFace, bay = 0;
        std::int32_t storey = 0, points = 0;
        std::uint8_t state = 0, u = 0;
    };
    bool sectionsOn() const { return sectionsOn_; }
    std::uint32_t sectionCount(std::uint32_t b) const;
    SectionView sectionAt(std::uint32_t b, std::uint32_t i) const;
    std::int32_t roofState(std::uint32_t b, CellXY c) const;
    std::int32_t roofPoints(std::uint32_t b, CellXY c) const;
    std::int32_t floorPoints(std::uint32_t b, std::int32_t k) const;
    std::int32_t floorsStanding(std::uint32_t b) const;
    std::int32_t floorsNow(std::uint32_t b) const { return bldFloors_[b]; }
    std::uint32_t buildingRevision(std::uint32_t b) const;
    bool sectionFallen(std::uint32_t b, std::uint32_t i) const;
    std::vector<CellXY> breachDoors(std::uint32_t b) const;
    // Ground (#851, destruction-v2.md 9, 11.3), pure reads; 0 / false / the plain terrain height without the
    // destruction_v2 block. groundOffsetCm(c): the crater offset of a cell whose crater shows
    // (ground.crater_cm of its state) plus ground.spill.cm if it carries the spill; derived, nothing stored.
    // groundHeightM(x, y) = heightAt(x, y) + offset / 100 at the cell's centre (0 outside the grid); the
    // slope rule reads heightAt alone. spillAt(c): the cell carries the rubble spill of a fallen half (state
    // 3: the door cells 4-adjacent to a facade cell of that half) or of a ruin (state 4: every door cell).
    // groundRevision(): a counter (hashed, saved) that rises once in each tick in which any offset changed.
    std::int32_t groundOffsetCm(CellXY c) const;
    Scalar groundHeightM(std::int32_t x, std::int32_t y) const;
    bool spillAt(CellXY c) const;
    std::uint32_t groundRevision() const { return groundRev_; }
    std::uint32_t buildingOccupants(std::uint32_t b) const;
    std::optional<PlayerId> buildingOwner(std::uint32_t b) const;
    // Destruction (#612, destruction.md 13), pure reads. Props p = 0 .. propCount() - 1 are the map's polygon
    // props in file order (0 without the destruction rules or a grid). propState(p) indexes
    // combat_rules.json -> destruction.classes.<type>.states (0 = as the map made it); propPoints(p) is P(p);
    // propStateTick(p) the tick the state was entered (0 for a starting state); propCells(p) the cells of p.
    std::uint32_t propCount() const { return static_cast<std::uint32_t>(propInfo_.size()); }
    std::int32_t propState(std::uint32_t p) const { return props_[p].state; }
    std::int32_t propPoints(std::uint32_t p) const { return props_[p].points; }
    Tick propStateTick(std::uint32_t p) const { return props_[p].stateTick; }
    Feature propType(std::uint32_t p) const { return propInfo_[p].base; }
    const std::vector<CellXY>& propCells(std::uint32_t p) const { return propInfo_[p].cells; }
    // Destruction cells (#613, destruction.md 13), pure reads. cellState(c, cls) / cellPoints(c, cls): the
    // state and points of cell c in class Fence, Hedge, Wall, Forest or Ground; 0 for a cell with no entry
    // (never damaged, outside the grid, or not of the class). A line cell crushed or breached away reads
    // cellGoneState(cls) (the class's `gone` state, else one past its last). cellDamages(): the table, sorted
    // by cell index then class. The grid's featureAt() is None for a gone cell.
    std::int32_t cellState(CellXY c, DestructionClass cls) const;
    std::int32_t cellPoints(CellXY c, DestructionClass cls) const;
    std::int32_t cellGoneState(DestructionClass cls) const { return goneState(cls); }
    const std::vector<CellDamage>& cellDamages() const { return cellDamage_; }
    // Lone trees (#617, destruction.md 10, 13), pure reads; trees t = 0 .. treeCount() - 1 are the map's
    // `trees` in file order (0 without the destruction rules' tree class, a grid or trees). treeState(t)
    // indexes classes.tree.states (0 standing, then stripped, snapped, felled); treeFallDir(t) is -1 until
    // the tree falls, then 0..7 = E, NE, N, NW, W, SW, S, SE; treeTrunk(t) the cells of its trunk in walk
    // order (empty until it falls and once a crusher has cleared it, treeCleared(t)); treeAt(t) its point.
    std::uint32_t treeCount() const { return static_cast<std::uint32_t>(treeInfo_.size()); }
    std::int32_t treeState(std::uint32_t t) const { return trees_[t].state; }
    std::int32_t treePoints(std::uint32_t t) const { return trees_[t].points; }
    std::int32_t treeFallDir(std::uint32_t t) const { return trees_[t].dir; }
    bool treeCleared(std::uint32_t t) const { return trees_[t].cleared; }
    const std::vector<CellXY>& treeTrunk(std::uint32_t t) const { return trees_[t].trunk; }
    Vec2 treeAt(std::uint32_t t) const { return treeInfo_[t].at; }
    CellXY treeCell(std::uint32_t t) const { return treeInfo_[t].cell; }
    Scalar treeHeightM(std::uint32_t t) const { return treeInfo_[t].heightM; }
    // Garrisons (#226, buildings.md 12), pure reads. soldierSlot(i): the slot soldier i holds, nullopt when
    // it is not inside a building (the dead hold none). A soldier inside stands at its slot cell's centre.
    std::optional<SoldierSlot> soldierSlot(std::uint32_t i) const {
        if (slotBuilding_[i] == kNoBuilding) return std::nullopt;
        return SoldierSlot{slotBuilding_[i], {slotX_[i], slotY_[i]}, slotFloor_[i]};
    }
    SquadGarrison squadGarrison(std::uint32_t s) const {
        const Squad& q = squads_[s];
        return {q.garrisonState, q.garrisonBuilding, q.door};
    }
    // Infantry transport (#400, transport.md 11), pure reads. carrierSeats(s): seats of squad s if it is a
    // carrier (a one-soldier squad whose unit has transport.seats; 0 otherwise, and without combat rules);
    // carrierPassengers(s): soldiers aboard it, wounded included (crossing.md 5.5, #1256); squadMount(s):
    // mount state and carrier; soldierAboard(i): the carrier squad soldier i rides in, nullopt when not
    // aboard (the dead ride nothing; the wounded do).
    std::uint32_t carrierSeats(std::uint32_t s) const;
    std::uint32_t carrierPassengers(std::uint32_t s) const;
    // squadIsRider(s): every living member is infantry or engineer class, or generic (1 "rider"; the
    // opponent AI's pairing test, 12). False without combat rules.
    bool squadIsRider(std::uint32_t s) const { return rules_ && isRider(squads_[s]); }
    SquadMount squadMount(std::uint32_t s) const {
        const Squad& q = squads_[s];
        return {q.mountState, q.mountCarrier};
    }
    std::optional<std::uint32_t> soldierAboard(std::uint32_t i) const {
        return aboard_[i] == kNoSquad ? std::nullopt : std::optional<std::uint32_t>(aboard_[i]);
    }

    // Breaching (#448, engineers.md 12), pure reads. All empty / 0 / None without the breach rules.
    // squadCharges(s): charges squad s has left (0 for a squad that is not an engineer squad).
    // squadBreach(s): its breach state, A, P and the placing progress. charges(): placed charges not yet
    // gone off, in the order they were placed. breaches(): every gap blown so far, in blast order.
    // isBreachedCell(c): c is a gap cell.
    std::uint32_t squadCharges(std::uint32_t s) const { return squads_[s].breachCharges; }
    SquadBreach squadBreach(std::uint32_t s) const {
        const Squad& q = squads_[s];
        return {q.breachState, q.breachA, q.breachP, q.breachProgress, placeTicks_};
    }
    SquadRam squadRam(std::uint32_t s) const {
        const Squad& q = squads_[s];
        return {q.ramState, q.ramBuilding, q.ramBay, q.ramApproach};
    }
    // Hand grenades (#850, destruction-v2.md 11.3): the grenades squad s has left; a soldier's first tick he
    // may throw again; the grenades in the air.
    std::uint32_t grenadesLeft(std::uint32_t s) const { return squads_[s].grenades; }
    Tick soldierGrenadeReadyTick(std::uint32_t i) const {
        return i < grenadeReady_.size() ? grenadeReady_[i] : 0;
    }
    const std::vector<GrenadeInFlight>& grenadesInFlight() const { return grenadesAir_; }
    const std::vector<PlacedCharge>& charges() const { return charges_; }
    const std::vector<BreachGap>& breaches() const { return breaches_; }
    bool isBreachedCell(CellXY c) const;
    // Vehicle wrecks (#1335, wrecks.md 8.4), pure reads. hulksOn(): combat rules with vehicle_damage and the
    // hulks block enabled, and a grid (the hulk cells live on the World's own copy of it). hulks(): every
    // hulk in creation order (empty when off). hulkAt(c): the vehicle whose hulk owns cell c, kNoSoldier for
    // none (and off the grid). hulkBurnTicks(): round(burning.burn_s x 20), how long a hulk burns (0 when
    // off).
    bool hulksOn() const { return hulksOn_; }
    const std::vector<Hulk>& hulks() const { return hulks_; }
    std::uint32_t hulkAt(CellXY c) const;
    Tick hulkBurnTicks() const { return hulkBurnTicks_; }
    // isBreachableCell(c): c holds a wall or a hedge in any state but gone (a holed wall, a thinned hedge,
    // rubble, a gap: destruction.md 5), the cells a Breach order's aim may be and a charge's gap takes. Not
    // the cells of a building (those are `buildingAt`).
    bool isBreachableCell(CellXY c) const;

    // Missiles (#384, vehicles.md 10.5), pure reads. missiles(): every missile in flight, in launch order
    // (the presentation draws each from its launch point toward its target until impactTick).
    // weaponMissile(w): weapon w's missiles.weapons row, or nullptr when it resolves at once (always nullptr
    // without the missiles rules).
    const std::vector<MissileInFlight>& missiles() const { return missiles_; }
    // Smoke reflexes waiting for their tick (#385, vehicles.md 10.6), in the order they were scheduled.
    const std::vector<SmokeReflex>& smokeReflexes() const { return reflexes_; }
    const MissileWeaponRule* weaponMissile(std::uint32_t weapon) const;

    // Re-run a recorded match from scratch to `untilTick`. A config that worldConfigError() refuses gives
    // the inert World at tick 0 (check configError()).
    static World fromReplay(const Replay& replay, Tick untilTick, const WorldConfig& base = {});

    // Save games (#265, snapshot.h; in snapshot.cpp). saveSnapshot(): every piece of state between two
    // steps (all of stateHash() and the rest that decides later steps: queued commands, the replay, the path
    // search in progress, per-soldier carry-overs), as a versioned blob. loadSnapshot(bytes, config): a World
    // that steps on exactly as the saved one would, given the same WorldConfig it was made with (data, grid,
    // victory, sides, buildings, building damage and tunables; config.seed is ignored, the snapshot has it).
    // nullopt for another version, a config whose fingerprints differ, a config worldConfigError() refuses,
    // more soldiers or squads than kMaxSoldiers / kMaxSquads (#96), or a truncated / corrupt blob.
    // events() starts empty (they belong to the step before the save). Commanders and Delegations are saved
    // separately (commander.h, delegation.h).
    std::vector<std::uint8_t> saveSnapshot() const;
    static std::optional<World> loadSnapshot(std::span<const std::uint8_t> bytes, const WorldConfig& config);

  private:
    // Tests set up suppression scenarios (combat.md 4.6: "set a soldier's value to 70") through this; it
    // is defined only in the test sources. Never use it from game code: state changes come from Commands.
    friend struct WorldTestAccess;

    // loadSnapshot's body on a World freshly built from the config: false on any mismatch or bad value.
    bool readSnapshot(SnapshotReader& in);

    void applyCommands();
    void apply(const Command& cmd);
    void applyFiltered(const Command& cmd); // apply() after the broken filter
    // orders.md 6.2 (#121): what a broken squad does with a player order. Run: a Move that is accepted as a
    // run.
    enum class BrokenOrder : std::uint8_t { Pass, Drop, Run };
    BrokenOrder brokenFilter(const Command& cmd) const;
    // `stacked` (a bailed-out crew, vehicles.md 8.6): every member exactly on `centre`, no jitter draws.
    void spawnSquad(PlayerId player, Vec2 centre, std::uint32_t count, std::uint32_t unitType, Vec2 heading,
                    bool stacked = false);
    bool spawnFits(std::uint32_t count) const; // #96: within kMaxSquads and kMaxSoldiers after it
    void orderMove(std::uint32_t squad, Vec2 target, Formation formation);
    void assignSlots(Squad& s, Vec2 target);
    // The #420 re-slot for a move to `target` (no side effects): the new slot order and, per follower, his
    // side (0 right, 1 left), and the new heading; nullopt when the squad keeps its slots.
    struct SlotAssignment {
        std::vector<std::uint32_t> order;
        std::vector<std::pair<std::uint32_t, std::uint8_t>> sides;
        Vec2 heading{};
    };
    std::optional<SlotAssignment> computeSlotAssignment(const Squad& s, Formation formation,
                                                        std::uint32_t leader, Vec2 target) const;
    // Face and Fall back (#120, orders.md 5-6), after the ownership check.
    void orderFace(const Command& cmd);
    // Firing arcs (#928, arcs.md 4); in arcs.cpp. isTurret(): the soldier's unit is in arcs.turrets.
    // gunStep(): arcs.md 4.1 steps 1-2 for a living, armed listed vehicle: desired bearing = `target` (a
    // soldier, or kNoTarget for the guard), turn the gun one tick; true when it is on that bearing (the fire
    // gate). setGuard() / resetGuard(): 4.2.
    bool isTurret(std::size_t i) const {
        return i < unitType_.size() && unitType_[i] < turretOf_.size() &&
               turretOf_[unitType_[i]] != kNoTurret;
    }
    bool gunStep(std::uint32_t i, std::uint32_t target);
    void setGuard(std::uint32_t i, Vec2 from, Vec2 to);
    void resetGuard(const Squad& s);
    // Directed teams (#929, arcs.md 5): the team row of soldier i's squad when i carries one of the team's
    // directed weapons (nullptr otherwise, and for every soldier without the arcs block); teamOfSquad(): the
    // row of the squad's unit, whatever each man carries.
    const TeamArc* directedTeam(std::uint32_t i) const;
    const TeamArc* teamOfSquad(const Squad& s) const;
    bool teamSetUp(const Squad& s, const TeamArc& t) const; // 5.2: tick >= setUpTick + round(setup_s x 20)
    // Every halt that sets setUpTick (5.2): stamps it and, for a listed mortar squad, lays it (6).
    void markHalt(Squad& s);
    const MortarArc* mortarOfSquad(const Squad& s) const;
    void layMortar(Squad& s);
    void reLayMortar(Squad& s, Vec2 missionPoint);
    // 5.4: a halted directed team that accepted a moving order waits teardown_s.
    void startPacking(Squad& s);
    // 5.3, first in the drills step.
    void updateReaim();
    void orderFallBack(const Command& cmd);
    // orders.md 6's run point: fallback_m from `centroid`, away from `threat` if given, else from the nearest
    // spotted enemy ground soldier, else away from the heading. Needs combat rules.
    Vec2 fallBackPoint(const Squad& s, Vec2 centroid, std::optional<Vec2> threat) const;
    // orders.md 6 threat rule 1 (runFrom first while broken, 6.2); nullopt: use rule 2.
    std::optional<Vec2> fallBackThreat(const Squad& s) const;
    // Mean position of the squad's living members; nullopt if none is alive.
    std::optional<Vec2> centroidOf(const Squad& s) const;
    // The living enemy ground soldier spotted by `side` nearest `from` (squared distance; ties the lower
    // index), or kNoSoldier: orders.md 6 threat rule 2 and formations.md 11.3 rule 2. Needs combat rules.
    std::uint32_t nearestSpottedEnemy(PlayerId side, Vec2 from) const;
    void updateFormations();
    void updateMovement();
    bool wallStep(std::uint32_t i, Vec2& to, Scalar baseStep);
    void moveOne(std::uint32_t soldier, Scalar baseStep, Scalar arriveSq);
    // Chassis for a driving unit (maxSpeed filled from its data row), or nullopt on foot or in the air.
    std::optional<ChassisParams> chassisFor(std::uint32_t soldier) const;
    bool atGoal(std::uint32_t soldier) const;
    void updateSpotting();
    void updateCombat();
    // `focus` is the shooter's squad's focusSquad (kNoSquad = none): its nearest allowed member wins.
    // `minRangeSq`: a missile's squared arming distance (vehicles.md 10.5 rule 1), 0 for every other weapon.
    std::uint32_t findTarget(std::uint32_t shooter, Scalar rangeSq, Scalar minRangeSq, std::uint32_t focus,
                             const TeamArc* arc = nullptr);
    // orders.md 4.1 rule 4: under ReturnFire, T must have shot at the shooter's squad within return_fire_s.
    bool returnFireAllows(const Squad& s, std::uint32_t squadIndex, std::uint32_t target) const;
    void clearDeadFocus();              // tick step 4, after targets (orders.md 4.3)
    void dropOrder(const Command& cmd); // OrderDropped
    // A point an order may name: both coordinates finite and, with a grid, inside the map ([0, width) x
    // [0, height) in metres). Without a grid there is no map edge, so any finite point is on it.
    bool onMap(Vec2 p) const;
    // #95: a Move's target is usable when it is finite and its squared distance from the squad's leader is
    // finite too (a squad with no living member has no leader: finite is enough). A finite point off the
    // map is usable: orderMove() clamps it into the map.
    bool moveTargetUsable(const Squad& s, Vec2 target) const;
    bool hasLivingMember(const Squad& s) const;
    // combat.md 2.3: with combat rules, a target must be spotted by the shooter's side and in its LOS.
    bool canEngage(std::uint32_t shooter, std::uint32_t target) const;
    UnitClass classOf(std::uint32_t soldier) const;  // a generic soldier counts as infantry
    Scalar spotPosture(std::uint32_t soldier) const; // combat.md 2.1, 2.6 posture(T); needs rules_
    // combat.md 2.1 signature(T) x posture(T); 0 for the dead, air units and passengers (never spotted).
    // With `projected` (#1306, the cue's projected form of knownEnemySees()), posture(T) is moving at that
    // pace (movingPosture() of movePace()) in place of spotPosture(): the one product both share.
    Scalar spotSignatureOf(std::uint32_t soldier, std::optional<MovePace> projected = std::nullopt) const;
    // combat.md 2.1 posture.moving x orders.md 3's posture_mult: spotPosture()'s moving term.
    Scalar movingPosture(const PaceRule& pace) const { return rules_->postureMoving * pace.postureMult; }
    // knownEnemySees()'s two forms: `projected` as spotSignatureOf() takes it.
    bool knownEnemySeesAs(PlayerId side, std::uint32_t soldier, Vec2 at,
                          std::optional<MovePace> projected) const;
    bool spotsAsObserver(std::uint32_t soldier) const; // alive, on the ground, not a passenger
    // combat.md 2.1's test for one pair (#83), shared by updateSpotting() and knownEnemySees() (#1286): does
    // observer `o` (eye soldierEye(o), standing at `from` in `fromCell`) spot target `t` of signature x
    // posture `signature` standing at `at`? R = eye x signature x (1 - concealment) x (1 - opacity).
    // `heights`: h(o) and h(t) (height-sight.md 2.4), for the ray from o's cell to t's.
    bool spots(std::uint32_t o, Scalar eye, Vec2 from, CellXY fromCell, std::uint32_t t, Scalar signature,
               Vec2 at, LosHeights heights) const;
    const FormationRow& formationRow(const Squad& s) const { return formations_.row(s.formation); }
    void fire(std::uint32_t shooter, std::uint32_t target, Scalar distance);
    // combat.md 3.3 from the hit roll on, for a shot of `weapon` by `shooter` that comes from `from`: u1
    // against `p`; on a hit u2 when `cover` can be struck; then Hit and the armour step (vehicles.md 8.4 for
    // an armoured target, its facing seen from `from`). An instant shot calls it at once with the shooter's
    // position; a missile calls it at impact with its launch point.
    void resolveShot(std::uint32_t shooter, std::uint32_t target, std::uint32_t weapon, Scalar p,
                     const CoverEffect& cover, Vec2 from);
    // Missiles (#384, vehicles.md 10.5); in missile.cpp.
    // Rule 2: the missile joins missiles_ (launch order) with hit chance `p`; no draw.
    void launchMissile(std::uint32_t shooter, std::uint32_t target, std::uint32_t weapon, Scalar distance,
                       Scalar p);
    void resolveMissiles();                       // rule 3: the missiles due this tick, in launch order
    void missileImpact(const MissileInFlight& m); // rule 3 for one missile
    // Launch warning and smoke reflex (#385, vehicles.md 10.6); in missile.cpp.
    // Rules 1-2, at launch: MissileWarning for a command missile at a warned class, and a reflex scheduled
    // if the target's squad could fire its dischargers now and has none pending.
    void warnOfMissile(const MissileInFlight& m);
    void fireSmokeReflexes(); // rule 3: the reflexes due this tick, before orders, in the order scheduled
    // Vehicle damage (#149, vehicles.md 8). armoured(): the target's class is a key of vehicle_damage.crew
    // (false without the rules: the built armour step). shaken(): tick() < shakenUntil_.
    bool armoured(std::uint32_t soldier) const;
    bool shaken(std::uint32_t soldier) const { return tick_ < shakenUntil_[soldier]; }
    // 8.4 steps 3-6 after the Hit on armoured `target`: P from `pen` against the facing's armour, u3 always,
    // Bounce (and a shaken mark for a heavy round) or Penetration (damage, lastHitBy, u4 and its outcome
    // mark).
    // `contact` is the hit's HullContact; its facing is the one the roll reads, and the events carry it
    // whole.
    void armourHit(std::uint32_t firer, std::uint32_t target, std::uint32_t weapon, HullContact contact,
                   std::int32_t pen);
    // The one place a hit's damage is queued for the apply step (#448): the damage, who gets the kill and the
    // weapon the Kill will name are always set together, so a Kill never reads a weapon no hit set.
    void queueHit(std::uint32_t target, Scalar damage, std::uint32_t firer, std::uint32_t weapon) {
        pendingDamage_[target] += damage;
        lastHitBy_[target] = firer;
        lastHitWeapon_[target] = weapon;
    }
    // A mark from a hit records the hit's contact for that outcome (the last such hit this tick wins); one
    // with no contact (a near-miss shake) keeps whatever a hit recorded (#1107).
    void markVehicle(std::uint32_t soldier, VehicleOutcome o, HullContact contact = {}) {
        vdMarks_[soldier] |= std::uint8_t(1u << static_cast<unsigned>(o));
        if (contact.hit) vdMarkContact_[soldier][static_cast<std::size_t>(o)] = contact;
    }
    // 8.5 step 2 for a vehicle that lives on: its marks (bits as vdMarks_) in order mobility, firepower,
    // shaken. `contacts` (#1107): per outcome, the contact its VehicleDamaged carries.
    void applyVehicleMarks(std::uint32_t soldier, std::uint8_t marks,
                           const std::array<HullContact, kVehicleOutcomeCount>& contacts);
    // A living member of the squad is immobilised: Move, FallBack and Face are dropped (8.5).
    bool hasImmobilised(const Squad& s) const;
    // 8.6, at the end of the apply step: each vehicle that died in it, in index order, draws for its crew,
    // the survivors spawn as a squad that falls back from the killer, and CrewBailed goes out.
    void crewBailOuts();
    // Whether `weapon` fires direct (picks targets, combat.md 2.3): the built direct-fire kinds, plus an he
    // weapon whose he.weapons row has delivery direct (agl_40, indirect-fire.md 4, #187).
    bool firesDirect(std::uint32_t weapon) const;
    // indirect-fire.md 4 (#187): the HE rule a direct shot at `target` uses (delivery direct, or direct_soft
    // against a soft target), else nullptr (the built shot).
    const HeWeaponRule* directHeRule(std::uint32_t shooter, std::uint32_t target) const;
    // indirect-fire.md 4: one direct HE shot: scatter around the target, Shot + Impact, blast at I now.
    void fireHe(std::uint32_t shooter, std::uint32_t target, Scalar distance, const HeWeaponRule& w);
    void stopSquad(std::uint32_t squad);
    // Orders (#118, orders.md 3). The pace rule squad `s` moves by: its pace, Fast while broken (6.2);
    // nullptr without combat rules (paces then change nothing).
    const PaceRule* paceRule(const Squad& s) const;
    // The rule a Move of squad `s` at `pace` would move it by (paceRule()'s choice for that pace: Fast while
    // broken). Needs combat rules and a pace in range.
    const PaceRule& movePace(const Squad& s, MovePace pace) const;
    // Infantry walk at the normal pace (#822): orders.walk_mps with combat rules, else
    // WorldConfig::soldierSpeed.
    Scalar walkSpeed() const { return rules_ ? rules_->walkMps : config_.soldierSpeed; }
    // Rule 4: a living member of the squad could engage someone (orders.md 1 "contact").
    bool inContact(const Squad& s) const;
    void haltOnContact(); // tick step 4, after targets
    // Suppression (#85, combat.md 4). suppressible() is false without combat rules.
    bool suppressible(std::uint32_t soldier) const;
    const SuppressionStateRule* stateRule(std::uint32_t soldier) const; // nullptr for None
    // 4.1: the points one shot gives its target and the target's neighbours (pending until applyDamage).
    void addShotSuppression(std::uint32_t shooter, std::uint32_t target, Scalar targetSuppMult);
    void gainSuppression(std::uint32_t soldier, Scalar points, const Vec2* threat);
    void applyDamage();       // tick step 6: damage, then this tick's suppression gains and casualty points
    void updateSuppression(); // tick step 7: decay, states, broken / rallied
    void fallBack(std::uint32_t squad); // a breaking squad's run away from its runFrom (4.4)
    // Path following (#143); all no-ops without a grid.
    void refreshLeader(Squad& s);
    std::uint32_t leaderFor(const Squad& s) const;    // what refreshLeader() would set
    void holdGoals(std::uint32_t squad);              // every member's goal = where it comes to rest
    Vec2 restPoint(std::uint32_t soldier) const;      // where it comes to rest (a vehicle brakes to it)
    void clearManoeuvre(Squad& s);                    // 9.7: no manoeuvre under way, block count 0
    void failMove(std::uint32_t squad);               // halt + MoveFailed
    void takePaths();                                 // spend the tick's budget, hand out results
    Mobility mobilityOf(std::uint32_t soldier) const; // the cost layer its paths use
    bool enterable(CellXY c, Mobility m) const;       // in the grid and passable
    // formations.md 10.1 rule 1 (#174): the enterable cell in the first Chebyshev ring around `goal` (within
    // goalSnapCells) that has one; within that ring the cell nearest `from` (squared distance in cells), ties
    // lowest y, then lowest x.
    std::optional<CellXY> snapGoal(CellXY goal, Mobility m, CellXY from) const;
    // orderMove()'s path request (#143, #174; shared with planHalts() and previewRoute(), #1286): `target`
    // clamped into the map's edge cell centres; for `leader` (leaderFor()), a goal cell he cannot enter
    // snapped by snapGoal() to the nearest enterable cell's centre, on foot pushed outside any facade, and
    // the request from his cell. Needs a grid. `destination` is what orderMove() keeps as the squad's
    // destination whatever the status: the clamped target for NoLeader and NoGoal, the final point else.
    struct MoveRequest {
        enum class Status : std::uint8_t {
            Ok,
            NoLeader, // nobody left to move
            NoGoal,   // no enterable cell near the target (MoveFailed)
            OffMap,   // the leader stands outside the grid (MoveFailed)
        };
        Status status = Status::NoLeader;
        Vec2 destination{};
        PathRequest path{}; // when Ok
    };
    // `path.covered` is left false: the pace decides it (coveredRoute()), and planHalts() needs no route.
    MoveRequest moveRequest(std::uint32_t leader, Vec2 target) const;
    // formations.md 14.2 (#1364): whether a leader's path request keeps to covered ground; `running` = broken
    // or falling back.
    bool coveredRoute(Mobility mobility, MovePace pace, bool running) const;
    // takePaths()'s waypoints for a found path (pathWaypoints(), then outside any facade for a leader on
    // foot); shared with previewRoute().
    std::vector<Vec2> routeWaypoints(const std::vector<GridCell>& cells, Vec2 destination,
                                     std::uint32_t leader) const;
    Vec2 followerGoal(const Squad& s, std::uint32_t member, Vec2 slotGoal) const;
    Vec2 blockedStep(std::uint32_t soldier, Vec2 from, Vec2 to) const;
    // Taking cover (#173, formations.md 11); no-ops without a grid or combat rules.
    // Drills (#836, drills.md 3, 7 step 7b): react to contact, then lastShotAt for the squads shot at.
    void updateDrills();
    // drills.md 5 (#838): smoke on the move. `shotNow`: a member of squad `si` was shot at this tick.
    void drillScreen(std::uint32_t si, bool shotNow);
    bool drillEligible(const Squad& s, bool pathFound = true) const;   // drills.md 1 "eligible"
    std::uint8_t boundTeam(std::uint32_t lead, std::uint32_t m) const; // 0 A, 1 B
    std::uint32_t boundLeader(const Squad& s) const;
    bool boundThreat(const Squad& s, bool pathFound) const; // drills.md 4 "under threat"
    void dive(std::uint32_t squad);                         // drills.md 4 "dive"
    void updateBound(std::uint32_t squad);                  // drills.md 4: one tick of the squad's bound
    void markShotAt(std::uint32_t soldier, std::uint32_t shooter); // a shot targeted or near-missed `soldier`
    // Casualties (#839, drills.md 6): the wounded draw in the apply step, the crawl, and the drag.
    void woundCasualties();
    void startCrawl(std::uint32_t w);
    std::optional<CellXY> nearestSafeCell(CellXY from, CellXY q, const std::vector<CellXY>& offsets) const;
    Vec2 casualtyThreat(const Squad& s, std::uint32_t w) const; // Q for a wounded man of squad `s`
    void drillDrag(std::uint32_t si, bool shotNow);             // assignment, once a second
    void updateDrags();                                         // per tick: carry, end, drop
    void dropDrag(std::uint32_t dragger);                       // link cleared, DragEnded, W stays
    bool dragCarrying(std::uint32_t dragger) const;             // the dragger has reached his man
    void crawlWounded();                                        // step 8: the wounded crawl
    // Casualty carry (#1256, crossing.md 5.1-5.5); in carry.cpp.
    // 5.1, a SpawnSquad's `wounded`: the last `count` members of the new squad `s` become wounded where they
    // stand, as drills.md 6 makes a man wounded (hp 0, goal = position) but with no Kill, no Wounded event
    // and no casualty points, and the squad gets carry on. Nothing happens unless 0 < count < its size and
    // every member is alive and of a class that uses cover.
    void spawnWounded(std::uint32_t s, std::uint32_t count);
    void updateCarries();                    // step 7b, after the drills: drops, then (once a second) bearers
    void assignBearers(std::uint32_t squad); // 5.3, one squad
    void dropCarry(std::uint32_t bearer);    // 5.4: link cleared, CarryEnded (survived 0), W stays
    void holdBearers();                      // step 8, before the walk: 5.3's goals for fetching and lifting
    void carryAfterMove(std::uint32_t bearer);  // step 8, after bearer's walk: W follows a carrying bearer
    void advanceCarries();                      // step 8, after the walk: fetching -> lifting -> carrying
    bool squadHasBearer(const Squad& s) const;  // 5.4: any member fetching, lifting or carrying
    Scalar carryStepCap(std::uint32_t i) const; // 5.4: metres a tick for a carrier or his leader, else 0
    std::uint32_t carriedWounded(const Squad& s) const; // 5.5: its wounded not aboard that have a bearer
    void takeCoverAfterHalts();                         // end of movement: halted squads, in index order
    void takeCover(std::uint32_t squad, const std::vector<CellXY>& offsets); // 11.3 Q, then 11.4 per seeker
    // 14.3 (#1365): the under-fire search of a halted squad or of a reaction: the whole squad to one block of
    // cover when that is worth it, else takeCover() over the under-fire radius.
    void takeCoverUnderFire(std::uint32_t squad);
    bool groupDash(std::uint32_t squad); // false: no dash, and nothing was changed
    // The longest a squad stays down after a contact (drills.react.pause_s's maximum, 10 s): the cap of a
    // dash's pause, and the most readSnapshot() accepts for reactUntil.
    static constexpr Tick kMaxReactTicks = 10 * kTicksPerSecond;
    // 14.4: the speed of a man running to a cover cell (cover_use.run_to_cover), m/s; the walk without it.
    bool runsToCover() const { return rules_ && rules_->coverUse.present && rules_->coverUse.runToCover; }
    Scalar coverRunSpeed() const {
        return runsToCover() ? walkSpeed() * rules_->pace(MovePace::Fast).speedMult : walkSpeed();
    }
    // 11.4 steps 2-5 for one man standing in cell `at`: the cell he takes (`at` when he stays). `reserved` is
    // the sorted cell keys of the other men's cover cells. Shared by takeCover() and planHalts().
    CellXY chooseCoverCell(CellXY at, CellXY q, bool guessed, const std::vector<CellXY>& offsets,
                           const std::vector<std::uint64_t>& reserved) const;
    // 11.1 rank(c) against Q's cell. height-sight.md 2.4: "hidden" reads relief with `hc` the sight height
    // at c (stanceHeight(), crouched by default) and Q crouched.
    std::uint32_t coverRank(CellXY c, CellXY q) const {
        return coverRank(c, q, stanceHeight(Stance::Crouched));
    }
    std::uint32_t coverRank(CellXY c, CellXY q, Scalar hc) const;
    // height-sight.md 2.1: the three stances of an infantryman or engineer.
    enum class Stance : std::uint8_t { Prone, Crouched, Standing };
    // Height in sight is on: combat rules with the height_sight block enabled, and a grid (2.3: the World's
    // switch; losOpacity() itself never reads `enabled`).
    bool reliefOn() const { return rules_ && config_.grid && rules_->heightSight.enabled; }
    // stance_m of `s` when reliefOn(), else negative (none).
    Scalar stanceHeight(Stance s) const;
    // sightHeight() with the soldier judged moving at `projected` (2.4, the cue's projected form): standing
    // for a pace that resolves to normal or fast, crouched for careful; a vehicle its sight_m; no floor.
    Scalar sightHeightAs(std::uint32_t i, std::optional<MovePace> projected) const;
    // height-sight.md 6: the ray from cell `from` at height `eye` to `target`'s hull top (target in cell
    // `at`) is relief-blocked. hullDown() is this with the sights ray clear; fire() reads it alone where its
    // opacity already says the sights are seen.
    bool hullHidden(CellXY from, CellXY at, Scalar eye, std::uint32_t target) const;
    // 11.3 rule 3: Q toward the nearest enemy start-zone cell, or nullopt when the rule gives nothing.
    std::optional<Vec2> zoneThreat(PlayerId owner, Vec2 centroid) const;
    // 11.4 step 3: the straight walk from `at` to `c` is clear on foot and visits no feature cell.
    bool coverWalkClear(CellXY at, CellXY c, bool holdSide = false) const;
    void releaseCover(const Squad& s); // 11.5: a move order gives cover up
    // 11.3 rules 1-2 (the most suppressed member's lastThreat; the nearest spotted enemy), or nullopt.
    std::optional<Vec2> seenThreat(const Squad& s, Vec2 centroid) const;
    // 11.3 rules 1-4: seenThreat, else the start-zone guess, else the heading guess (`guessed` set for 3-4).
    Vec2 threatPoint(const Squad& s, Vec2 centroid, bool& guessed) const {
        return threatPoint(s, centroid, s.heading, guessed);
    }
    // Rule 2a from the squad's own final heading (orders.md 5.1), rule 4 along `heading`.
    Vec2 threatPoint(const Squad& s, Vec2 centroid, Vec2 heading, bool& guessed) const {
        return threatPoint(s, centroid, heading,
                           s.hasFinalHeading ? std::optional<Vec2>(s.finalHeading) : std::nullopt, guessed);
    }
    // Rule 2a from `finalHeading` as given (nullopt: rule 2a does not apply), whatever the squad holds now:
    // planHalts() asks for the Move it would send, which replaces the squad's final heading (#999).
    Vec2 threatPoint(const Squad& s, Vec2 centroid, Vec2 heading, std::optional<Vec2> finalHeading,
                     bool& guessed) const;
    // Garrisons (#226, buildings.md 4-11); in garrison.cpp.
    bool inside(std::uint32_t i) const { return slotBuilding_[i] != kNoBuilding; }
    // Fighting from inside (#227, buildings.md 7-8). Elevated: inside on floor >= 1 (1). LOS between two
    // soldiers is elevated when either one is (7.2), so it stays symmetric.
    bool elevated(std::uint32_t i) const { return inside(i) && slotFloor_[i] >= 1; }
    bool elevatedPair(std::uint32_t a, std::uint32_t b) const { return elevated(a) || elevated(b); }
    // The cover row of soldier i against a threat in cell `threat` (7.3): garrison.cover for a man inside,
    // else the combat.md 3.1 class of his cell and cover cells (None when !usesCover).
    // By value: inside a building the garrison row is capped by his slot wall (#712, construction.md 5.2).
    CoverEffect coverRow(std::uint32_t i, CellXY threat, bool usesCover) const;
    // Some member is inside a building (states Entering, Garrisoned, Exiting).
    static bool hasInside(const Squad& s) {
        return s.garrisonState == GarrisonState::Entering || s.garrisonState == GarrisonState::Garrisoned ||
               s.garrisonState == GarrisonState::Exiting;
    }
    void orderGarrison(const Command& cmd); // 4, after the ownership check
    // The door cell of b nearest `from` (squared cell distance; ties lower y, then lower x).
    CellXY nearestDoor(std::uint32_t b, CellXY from) const;
    // 4: walk to D. `aim` (destruction-v2.md 5.2): a Garrison aimed at a breached storey-0 bay goes in by
    // that bay's breach door nearest it.
    void beginApproach(std::uint32_t squad, std::uint32_t b, MovePace pace,
                       std::optional<Vec2> aim = std::nullopt);
    void cancelApproach(Squad& s); // an Approaching squad given another order, halted or broken: state None
    // 10.1: start (or re-aim) the exit with `order` stored; the order starts at once if the leader is out.
    void startExit(std::uint32_t squad, ExitOrder order, Vec2 target, MovePace pace, Formation formation);
    void beginExitOrder(std::uint32_t squad);          // 10.2: the leader is out, the stored order starts
    void updateGarrisons();                            // 11 step 8a-c, after movement
    void exitStep(std::uint32_t squad);                // 10.2
    void entryStep(std::uint32_t squad);               // 5.1
    bool firstEntryRefused(std::uint32_t squad) const; // 5.2
    void takeSlot(std::uint32_t soldier, std::uint32_t b, CellXY cell, std::int32_t floor);
    void leaveSlot(std::uint32_t soldier);
    // 6.2: the slots of b in squad s's slot order against Qc, into slotOrder_.
    void buildSlotOrder(std::uint32_t b, CellXY qc);
    void reslot(std::uint32_t squad); // 6.3 steps 2-4 against the squad's current Q
    void emitGarrison(CombatEventType type, std::uint32_t squad, std::uint32_t b);
    // 10.2's end of an exit (nobody living inside): state None, GarrisonExited, then a Stop halts and a
    // stored Garrison starts its approach. Shared by exitStep and the ruin (19.6).
    void finishExit(std::uint32_t squad);
    // Infantry transport (#400, transport.md 4-11); in transport.cpp.
    bool aboard(std::uint32_t i) const { return aboard_[i] != kNoSquad; }
    // A squad with a living member aboard a carrier (states Boarding, Aboard, Dismounting).
    static bool hasAboard(const Squad& s) {
        return s.mountState == MountState::Boarding || s.mountState == MountState::Aboard ||
               s.mountState == MountState::Dismounting;
    }
    // Every living member is infantry or engineer class (uses cover, not air), or generic (1 "rider").
    bool isRider(const Squad& s) const;
    std::uint32_t livingCount(const Squad& s) const;
    Vec2 rampPoint(std::uint32_t carrier) const;      // R(c) (1), from this tick's position and heading
    bool carrierStopped(std::uint32_t carrier) const; // 1 "stopped"
    // The order table of 4.3 for a squad with a mount state: true when it handled `cmd` (the caller then does
    // nothing more), false when the order runs as built (after the mount was cancelled if the table says so).
    bool transportOrder(const Command& cmd);
    void orderMount(const Command& cmd);    // 4.1, after the ownership check
    void orderDismount(const Command& cmd); // 4.2, after the ownership check
    void beginMount(std::uint32_t squad, std::uint32_t carrier, MovePace pace); // 4.1: walk to R(c)
    void cancelMount(Squad& s); // an Approaching squad given another order, halted or broken: state None
    void dropSquadOrder(std::uint32_t squad, CommandType order); // OrderDropped (squad, order), no command
    // 7.1: start (or re-aim) the dismount with `order` stored; the order starts at once if the leader is out.
    void startDismount(std::uint32_t squad, ExitOrder order, Vec2 target, MovePace pace, Formation formation,
                       std::uint32_t nextCarrier);
    void beginMountOrder(std::uint32_t squad); // 7.2: the leader is out, the stored order starts
    void finishDismount(std::uint32_t squad);  // 7.2: nobody aboard: state None, Dismounted, Stop / approach
    void updateTransport();                    // 10 step 8b-c, after the garrison step
    void dismountStep(std::uint32_t squad);    // 7.2
    void boardStep(std::uint32_t squad);       // 5.1-5.2
    // 8: carrier soldier `c` dies in this apply step with `fate`: its passengers draw, its squads reset.
    void carrierKilled(std::uint32_t c, VehicleOutcome fate, std::uint32_t killer,
                       std::uint32_t killerWeapon);
    // orders.md 6 for squad `si` from its centroid, away from `threat` (nullopt: 6's own threat rules).
    void fallBackFrom(std::uint32_t squad, std::optional<Vec2> threat);
    bool firstBoardingRefused(std::uint32_t squad) const; // 5.2
    void haltAsStop(std::uint32_t squad); // "halts as a Stop": focus cleared, ranging kept, halt

    // Breaching (#448, engineers.md 3-8); in breach.cpp. breachOn(): the breach block is loaded and its
    // weapon is a weapons row (false without combat rules).
    bool breachOn() const { return breachWeapon_ != kNoWeapon; }
    // 1 "free cell": in the grid, passable on foot, no feature, not a building cell.
    bool freeCell(CellXY c) const;
    void orderBreach(const Command& cmd); // 4, after the ownership check
    // 4.1: the breach ends with no event and no charge spent (state None, no placer).
    void cancelBreach(Squad& s);
    void updateBreaches();                // 10 step 8d, before the take-cover step
    void breachStep(std::uint32_t squad); // 5, one Approaching or Placing squad
    // 5 steps 1 and 3: the first living member within reach_m of P's centre in member order, else the living
    // member nearest it (squared distance; ties the lower index); kNoSoldier when nobody lives.
    std::uint32_t pickPlacer(const Squad& s) const;
    void blastCharges(); // 6, step 5: the charges due this tick, in list order, then off the list
    void openGaps();     // 7, step 6: the gaps of this tick's blasts, then one cost refresh

    // Ram (#849, destruction-v2.md 8); in ram.cpp. orderRam: the command step, after the ownership check;
    // cancelRam: an Approaching ram ends with no event (a Landing one is never recalled); ramStep: step 8
    // after the crush step, the arrival within reach_m of A queues the hit; landRams: step 5 (after the
    // charges), the queued hits in squad index order.
    void orderRam(const Command& cmd);
    void cancelRam(Squad& s);
    void ramStep();
    void landRams();

    // Hand grenades (#850, destruction-v2.md 7.2); in grenade.cpp. grenadeOn(): destruction v2 is loaded and
    // its grenade weapon is a weapons row. throwGrenade: step 4, in place of the shot of `thrower` at
    // `target` when every condition of 7.2 holds (true: he threw, one draw); landGrenades: step
    // 5, before the impacts, the grenades due this tick in flight order.
    bool grenadeOn() const { return grenadeWeapon_ != kNoWeapon; }
    bool throwGrenade(std::uint32_t thrower, std::uint32_t target);
    void landGrenades();
    void roomBlast(const GrenadeInFlight& g);

    // Destruction (#612, destruction.md 3-4, 12); in destruction.cpp. propsOn(): the destruction rules are
    // loaded and the World has props. initDestruction(): construction (the matrix and splash by weapon, the
    // rows' movement numbers, the cell tables, then the props and their starting states on the World's own
    // grid); it runs before the path queue is built.
    bool propsOn() const { return !propInfo_.empty(); }
    void initDestruction();
    void initProps();
    // indirect-fire.md 1.1 (#1212): propOwnerAt_ when the map has polygon props and initProps() built no
    // propAt_ (no destruction rules, or rules without prop states). After initDestruction().
    void initPropOwners();
    // 3.3 impacts: every blast (indirect, direct HE, charges) gives the props near cell(I) their points.
    void addPropImpact(std::uint32_t weapon, const HeWeaponRule& w, Vec2 at);
    // 3.3 struck rounds: the first of the target's cover cells (its own, then the ray walk toward `threat`
    // within los.cover_reach_cells) whose current row is heavy; points to the prop that owns it.
    std::optional<CellXY> struckCell(std::uint32_t target, CellXY threat) const;
    void addStruckPoints(std::uint32_t weapon, CellXY cell);
    void updateDestruction(); // 12 step 6: the props, in index order
    // 12 step 8: crushers' cells before movement, then after it.
    void noteCrushers();
    void crushStep();
    // Set prop p to state s: its cells' features and costs from that state's row (no path refresh here).
    void setPropState(std::uint32_t p, std::int32_t s);
    std::int32_t highestState(const DestructionClassRules& cr, std::int32_t points) const;
    // 7: the gap cells of a charge on A become open ground on the World's own grid (no cost refresh here).
    void clearGapCell(CellXY c);

    // Destruction cells (#613, destruction.md 3.3, 5-7, 12); in destruction_cells.cpp. cellsOn(): the rules
    // are loaded with a state list for each of the five cell classes, and the World owns its grid
    // (initCells). The table cellDamage_ holds an entry for each (cell, class) that took points or changed
    // state, sorted by cell index then class.
    bool cellsOn() const { return cellsOn_; }
    void initCells();
    // Impacts: cell(I) gets matrix[W][class], every cell within splash_cells[W] (Chebyshev, clipped) half.
    void addCellImpact(std::uint32_t weapon, Vec2 at);
    void addCellPoints(std::uint32_t cell, DestructionClass cls, std::int32_t points);
    void updateCells(bool& changed);            // 12 step 6, after the props
    void crushCells(CellXY now, bool& changed); // 12 step 8: a crusher entered `now`
    // The feature a line cell of class `cls` has in `state` (None for a gone state), and the gone state of
    // the class (its first `gone` state, else one past the last).
    Feature lineFeature(DestructionClass cls, std::int32_t state) const;
    std::int32_t goneState(DestructionClass cls) const;
    // The cell's grid layers (its line feature, forest row, crater) from the table, then its costs.
    void settleCell(CellXY c);
    // #851 (destruction-v2.md 9.2): the door cells of b that carry the rubble spill at its state, set on the
    // grid with their costs rebuilt (one path refresh at the end); the state only rises, so a cell never
    // loses it.
    void applySpill(std::uint32_t b);
    // The first index of cellDamage_ not before (cell, cls), and the entry for it or null.
    std::size_t cellLowerBound(std::uint32_t cell, DestructionClass cls) const;
    CellDamage* findCell(std::uint32_t cell, DestructionClass cls);
    const CellDamage* findCell(std::uint32_t cell, DestructionClass cls) const;
    // Entry for (cell, cls), made at 0 points and state 0 if new; null when the table is at its cap.
    CellDamage* touchCell(std::uint32_t cell, DestructionClass cls, bool force = false);
    // Sets a line cell's table state to its gone state (entry made if needed; false at the cap unless
    // forced), with a CellDamaged event if `emit`. False too when the cell is no line cell or is gone
    // already.
    bool setLineGone(CellXY c, bool force, bool emit);
    // engineers.md 1, 7 with destruction.md 5: a wall or hedge cell in any state but gone.
    bool breachableFeature(Feature f) const;
    void applyDestructionTerrain(TerrainRules& t) const;

    // Lone trees (#617, destruction.md 10, 12); in destruction_trees.cpp. treesOn(): the rules have the tree
    // class and the World has trees. Impacts: a tree in cell(I) gets matrix[W].tree, a tree within
    // splash_cells[W] cells half. updateTrees (step 6, after the cells): state from points; a tree reaching
    // snapped or felled lays its trunk on the grid. crushTrees (step 8): a crusher entering a trunk cell
    // clears the trunk, then a crusher entering a tree's cell fells it along its step. repathBlocked(): every
    // wheeled squad whose route crosses a cell that no longer admits wheels plans a new one.
    bool treesOn() const { return !treeInfo_.empty(); }
    void initTrees();
    void addTreeImpact(std::uint32_t weapon, Vec2 at);
    void updateTrees(bool& changed);
    void crushTrees(CellXY from, CellXY now, bool& changed);
    void layTrunk(std::uint32_t t, std::int32_t state);
    Feature trunkFeature(std::uint32_t t) const; // the grid feature of tree t's trunk in its state
    void clearTrunk(std::uint32_t t);
    // `tracked` (#1335, wrecks.md 6): the hulk step's call tests tracked leaders too, each with its own
    // mobility; every other call is wheeled-only, as built.
    void repathBlocked(bool tracked = false);

    // Vehicle wrecks (#1335, wrecks.md 2-8); in hulks.cpp. initHulks(): construction, after the grid
    // ownership (hulksOn_, the owner table, the burn ticks). updateHulks(): the hulk step, step 6 right after
    // the apply step (8.1 a-d). hulkCellAt(c): the index in hulks_ of the hulk owning c, kNoHulk for none
    // (and off the grid). writeHulkCell(c): c's grid feature from its owner's stage, then its costs (8.1
    // "writing a cell"). canTakeHulk(c): 3.2 (and c in the grid). heatCell(c): 5.4, c is within
    // burning.heat_cells (Chebyshev) of a cell of a burning hulk. hulkStopPen(k): 4.2's
    // max(cover.heavy.block_pen, armour[stop_armour]). hulkIndexOf(v): vehicle v's hulk, kNoHulk for none.
    // addHulkCloud(c): 5.3, the fire cloud centred on c.
    static constexpr std::uint32_t kNoHulk = UINT32_MAX;
    void initHulks();
    void updateHulks();
    std::uint32_t hulkCellAt(CellXY c) const;
    void writeHulkCell(CellXY c);
    bool canTakeHulk(CellXY c) const;
    bool heatCell(CellXY c) const;
    std::int32_t hulkStopPen(const Hulk& k) const;
    std::uint32_t hulkIndexOf(std::uint32_t vehicle) const;
    void addHulkCloud(CellXY centre);
    static std::int32_t fallDirection(Vec2 away);
    // The cell step of fall direction 0..7 (E, NE, N, NW, W, SW, S, SE).
    static CellXY fallStep(std::int32_t dir);

    // Building damage (#295, buildings.md 19); in garrison.cpp. damageOn(): building_damage is loaded and
    // there are buildings. The cover row and HE exposure inside b in its current state (19.4).
    bool damageOn() const { return buildings_.count() > 0 && rules_ && rules_->buildingDamage.enabled(); }
    // The row and exposure of man i's slot: b's state row, or state max(state, holed_state) when the face of
    // his slot cell is holed (destruction.md 8.2).
    // With constructions.json (#712, construction.md 5.2): block_chance = min(row, slot wall), block_pen =
    // the wall's stops_pen; `floor` is the man's slot floor.
    CoverEffect garrisonCover(std::uint32_t b, CellXY slotCell, std::int32_t floor) const;
    Scalar heInside(std::uint32_t b, CellXY slotCell, std::int32_t floor) const;
    std::size_t rowState(std::uint32_t b, CellXY slotCell, std::int32_t floor) const;
    void initBuildingDamage(); // construction: SP, states 0, the battle file's damage (19.10)
    std::int32_t stateFor(std::uint32_t b, std::int32_t damage) const; // 19.3: the highest k reached
    void setBuildingState(std::uint32_t b, std::int32_t s);            // state, floors, capacity; ruin cells
    // 19.3: D(b) += points (capped at SP) and lastDamager(b) = (firer, weapon), if b is not ruined and
    // points > 0; and, with a face (destruction.md 8.1), F(b, face) += points (capped at max_points). The one
    // path for impacts (blast), struck rounds on a garrison and the test hook.
    void addBuildingDamage(std::uint32_t b, std::int32_t points, std::uint32_t firer, std::uint32_t weapon,
                           std::uint32_t face = kNoFace);
    // Destruction v2 (#848; sections.cpp). One hit of destruction-v2.md 4: P to D(b), a face, a wall section
    // or roof cell, and a storey; splash along the wall or the roof; the BuildingHit event. `aimCell` is the
    // section's facade cell (wall) or the roof cell; `at` is I (`atKnown` false: the bay centre).
    struct BuildingHitSpec {
        std::uint32_t b = kNoBuilding;
        HitKind kind = HitKind::Wall;
        CellXY cell{};
        std::int32_t storey = 0, points = 0;
        Vec2 at{};
        bool atKnown = false;
        WallGroup group = WallGroup::Bullet;
        std::uint32_t weapon = kNoWeapon, firer = kNoSoldier, face = kNoFace;
    };
    void landBuildingHit(const BuildingHitSpec& h);
    void initSections();
    void updateSections(std::uint32_t b, bool stateRose, bool& reslotNeeded); // destruction step
    // 4: the three deliveries of blast() and a struck round on a garrisoned man.
    void landImpactOnBuilding(std::uint32_t firer, std::uint32_t weapon, const HeWeaponRule& w, Vec2 at,
                              std::uint32_t target);
    void landStruckRound(std::uint32_t target, std::uint32_t firer, std::uint32_t weapon);
    void landStruckAt(std::uint32_t b, CellXY slotCell, std::int32_t floor, std::uint32_t firer,
                      std::uint32_t weapon);
    void applyFloors(std::uint32_t b);   // floors and capacity from state and standing
    void dropAndReslot(std::uint32_t b); // 19.5 step 4
    std::uint32_t sectionIndexOf(std::uint32_t b, CellXY c, std::int32_t k) const;
    bool sectionHoledAt(std::uint32_t b, CellXY c, std::int32_t k, std::uint8_t atLeast) const;
    bool isBreachDoor(std::uint32_t b, CellXY door) const;
    Tick doorInterval(std::uint32_t b, CellXY door) const;
    // The storey factor of 7.1 for a burst at cell(I) in b: set by blast() for its soldiers.
    struct BlastBuilding {
        bool on = false;
        std::uint32_t b = kNoBuilding;
        std::int32_t hitStorey = 0;
        Scalar base = 1;
    };
    BlastBuilding blastBuilding(std::uint32_t weapon, const HeWeaponRule& w, Vec2 at,
                                std::uint32_t target) const;
    Scalar storeyFactor(std::uint32_t j) const;
    // destruction.md 3.2: matrix[weapon].building, 0 without the destruction rules. With constructions.json
    // (#712, construction.md 5.3) the points are floor(matrix x pct / 100) of `wall` (a wall index) and the
    // weapon group of the hit; kNoWall or no constructions: the matrix points as they are.
    std::int32_t buildingPointsOf(std::uint32_t weapon, std::uint32_t wall = kNoWall,
                                  WallGroup group = WallGroup::Bullet) const;
    // construction.md 5.1, 5.3: derive every building's slot walls and structure wall (static; once).
    void initConstructions();
    std::uint32_t slotWallOf(std::uint32_t b, std::int32_t floor) const;
    // The group of a struck round of `weapon` (shaped for kind atgm) and of an impact (charge for
    // breach.weapon).
    WallGroup struckGroup(std::uint32_t weapon) const;
    WallGroup impactGroup(std::uint32_t weapon) const {
        return weapon == breachWeapon_ ? WallGroup::Charge : WallGroup::Blast;
    }
    // destruction.md 8.3: the half of b that falls when it reaches state 3 (more face points; a tie the low
    // half).
    std::uint8_t chooseFallenHalf(std::uint32_t b) const;
    bool facesOn() const { return facesOn_; }
    void updateBuildingDamage();      // 19.5, end of step 6
    void ruinSquads(std::uint32_t b); // 19.6: slots cleared, squads of b out
    // Building fire (#1036, building-fire.md); in fire.cpp. initFire() derives the static data (class, cloud,
    // neighbours) once, after the constructions and building damage. fireStage(b): 0..4 at tick_ (6); onFire:
    // stage 1-3. addFirePoints: 5, the points of one blast impact with cell(I) in b (its weapon's matrix
    // building column), F capped at max_points; nothing on a ruin. updateBuildingFire(): the fire step (11
    // step 6, before the damage step). igniteBuilding: 5's ignition and its actions (event, cloud, approaches
    // dropped, stragglers held); driveOut: 7's stage 2; fallBuilding: 8's raise then 10's spread.
    // farthestDoor: 7's X.
    void initFire();
    std::int32_t fireStage(std::uint32_t b) const;
    bool onFire(std::uint32_t b) const {
        const std::int32_t s = fireStage(b);
        return s >= 1 && s <= 3;
    }
    void addFirePoints(std::uint32_t b, std::int32_t points);
    void updateBuildingFire();
    void igniteBuilding(std::uint32_t b, std::int32_t cause);
    void driveOut(std::uint32_t b);
    void fallBuilding(std::uint32_t b);
    CellXY farthestDoor(std::uint32_t b, CellXY qc) const;
    void emitFire(std::uint32_t b, std::int32_t stage, std::int32_t cause);
    // Victory (#128, scenarios.md 6, steps 9-11): points, tickets, end check, after movement and the tick
    // counter. In victory.cpp; a no-op without WorldConfig::victory or once the outcome is set.
    void updateVictory();
    // Crossing (#1255, crossing.md 4.2): in updateVictory()'s place, after the tick counter: treated,
    // deadlines, end check. In victory.cpp; a no-op without WorldConfig::crossing or once the outcome is set.
    void updateCrossing();
    // Indirect fire (#186, indirect-fire.md 3, 5); in indirect.cpp.
    void orderFireMission(const Command& cmd); // 3.1, after the ownership check
    void endMission(Squad& s, bool resetRanging);
    // The squad's indirect rule (its unit's first weapon, indirect delivery), or nullptr.
    const HeWeaponRule* indirectRule(const Squad& s) const;
    bool observed(PlayerId side, Vec2 p) const; // 1 "observed"
    // 1.1 (#1212): the map entry that owns cell c, F(c): the building buildingAt(c) returns, else the polygon
    // prop entry whose cells hold it (propAt_, or propOwnerAt_ without it), else none. An owner is a kind and
    // an index: building 3 and prop 3 are different owners.
    struct CellOwner {
        enum class Kind : std::uint8_t { None, Building, Prop } kind = Kind::None;
        std::uint32_t index = 0;
        friend bool operator==(const CellOwner&, const CellOwner&) = default;
    };
    CellOwner cellOwner(CellXY c) const;
    Scalar spreadFor(const Squad& s, const HeWeaponRule& w, bool isObserved) const; // 3.3
    Vec2 clampToMap(Vec2 p) const; // into the edge cell centres; unchanged without a grid
    // 3.4 steps 1-3: four rng.unit() draws, I clamped into the map.
    Vec2 scatter(Vec2 from, Vec2 p, Scalar s);
    void resolveImpacts();                  // step 5b
    void launchRounds();                    // step 5c
    void landRound(const RoundInFlight& r); // 3.6: blast, ranging count, Impact event
    // 5: the blast of weapon `weapon` at I for `firer`; `threat` is lastThreat for the suppression it gives.
    void blast(std::uint32_t firer, std::uint32_t weapon, const HeWeaponRule& w, Vec2 at, Vec2 threat,
               std::uint32_t target = kNoSoldier);
    // 5.2's p for soldier j (a soft target) against a burst at I; 0 at or beyond outer_m.
    Scalar blastHitChance(std::uint32_t j, const HeWeaponRule& w, Vec2 at) const;
    // buildings.md 8: j is inside and the burst cell is a cell of his building.
    bool burstInHisBuilding(std::uint32_t j, CellXY atCell) const;
    // Smoke (#195, combat.md 6); in smoke.cpp.
    void orderSmoke(const Command& cmd); // 6.3-6.4, after the ownership check
    // 6.3-6.4's rules for squad `squad` and point P, and the throw or salvo if they all pass (charge,
    // cooldown, clouds, SmokeLaunched). False, with nothing changed, when a rule refuses. The Smoke order and
    // the crew's smoke reflex (vehicles.md 10.6) both go through it.
    bool launchSmoke(std::uint32_t squad, Vec2 p, bool drill = false);
    // 6.2: append a cloud of `source` (Grenade or Discharger) centred on cell `centre`, active from
    // `startTick`; a full list first drops its lowest id. Used by the Smoke order and the test hook.
    void addCloud(SmokeSource source, CellXY centre, Tick startTick);
    // 6.5: the cloud of a smoke round of `weapon` (rule `r`), source Shell.
    void addShellCloud(std::uint32_t weapon, const SmokeShellRule& r, CellXY centre, Tick startTick);
    // building-fire.md 9: building b's fire cloud (source Fire), active from t_i + 1; outside the cap.
    void addFireCloud(std::uint32_t b);
    // weather.md 5.1 (#939): the dust cloud of an HE burst of `weapon` (rule `r`) on cell `centre`, source
    // Dust, active from tick_ + 1, life and fade x md(tick_); counted against blast_dust.max_clouds only.
    void addDustCloud(std::uint32_t weapon, const BlastDustWeapon& r, CellXY centre);
    // The blast_dust.weapons row for weapon index w, or nullptr (no rules, no block, or not listed).
    const BlastDustWeapon* dustRule(std::uint32_t weapon) const;
    // d(a) of cloud c at age a (combat.md 6.2), x blast_dust.density for a Dust cloud (weather.md 5.2).
    Scalar cloudDensity(const SmokeCloud& c, Tick age) const;
    Scalar layerDensity(CellXY c, bool dust) const; // smokeDensity (dust false) and dustDensity (true)
    void pushCloud(SmokeCloud c); // 6.2's cap, then append with the next id (addCloud and addShellCloud)
    void updateSmoke();           // step 1b: drop expired clouds, rebuild smoke(c) and dust(c) for tick_
    // los(a, b) as gameplay reads it: the grid and this tick's smoke (6.6), plus the weather's k(t) x L
    // (weather.md 4.1; in weather.cpp). Taking cover ignores smoke and weather and calls losOpacity() without
    // the layer. `elevated`: buildings.md 7.2 (see elevatedPair).
    // Blast dust (weather.md 5.2, #939): reads seen(c) = max(smoke(c), dust(c)).
    // `heights` (height-sight.md 2.3): the sight heights of a and b; none by default.
    Scalar sightOpacity(CellXY a, CellXY b, bool elevated = false, LosHeights heights = {}) const;
    // weather.md 5.3 (#939): the same, but reading smoke(c) only: the observed check's ray (dust does not
    // hide the fall of shot from its observer). Equal to sightOpacity() when no dust cloud covers the ray.
    // `exempt`: indirect-fire.md 1.1 (#1212), passed by the observed check alone (see losOpacity()).
    Scalar smokeSightOpacity(CellXY a, CellXY b, bool elevated = false, LosExempt exempt = {},
                             LosHeights heights = {}) const;
    Scalar sightOpacityOver(std::span<const Scalar> layer, CellXY a, CellXY b, bool elevated,
                            LosExempt exempt = {}, LosHeights heights = {}) const;
    // weather.md 4.3: ms(tick_), 1 without weather (weather.cpp). 5.1: md(tick_), the same for dust.
    Scalar weatherSmokeMult() const;
    Scalar weatherDustMult() const;

    WorldConfig config_;
    std::string configError_;            // worldConfigError(config_): not empty = this World is inert (#96)
    const CombatRules* rules_ = nullptr; // config_.data->combat, if there is one
    std::uint64_t gridHash_ = 0;         // config_.grid->contentHash(), taken once at construction
    Rng rng_;
    Tick tick_ = 0;

    // Soldiers (structure of arrays). A save game (#265) writes every per-soldier array below, scratch
    // included: a new one joins World::saveSnapshot / readSnapshot (snapshot.cpp).
    std::vector<Scalar> posX_, posY_;
    std::vector<Scalar> goalX_, goalY_;
    std::vector<Scalar> headX_, headY_; // facing, unit vector (vehicles turn it; infantry keep spawn's)
    std::vector<Scalar> speed_;         // forward speed, m/s (vehicles only; 0 for infantry)
    // Face (#120, orders.md 5): a tracked vehicle pivoting to face (faceX_, faceY_) while facing_ is 1. Set
    // only on vehicles; cleared when the hull faces the point, and by Stop and every move. Hashed with the
    // vehicle's heading and speed.
    std::vector<Scalar> faceX_, faceY_;
    std::vector<std::uint8_t> facing_;
    // 1 if the unit type drives (UnitDef::drives()). Derived from the hashed unit type at spawn, cached so
    // the per-tick paths skip the data lookup for infantry; not separately hashed.
    std::vector<std::uint8_t> drives_;
    // Formation side (#106, formations.md 3.3): 0 right, 1 left. Set at spawn (member k >= 1: odd right, even
    // left; member 0 right) and by assignSlots(); a follower keeps it when a squad-mate dies. Hashed.
    std::vector<std::uint8_t> side_;
    // Casualties (#839, drills.md 6, 8): wounded_ is 1 for a casualty who was wounded, not killed; dragging_
    // is the wounded man this soldier drags (kNoSoldier = none). Both hashed with a drills block and saved.
    // draggedBy_ is the reverse link, rebuilt from dragging_ (not hashed, not saved).
    std::vector<std::uint8_t> wounded_;
    std::vector<std::uint32_t> dragging_, draggedBy_;
    // Casualty carry (#1256, crossing.md 5): bearing_ is the wounded man this soldier fetches, lifts or
    // carries (kNoSoldier = none), carryPhase_ his CarryPhase and carryTick_ the tick his lift began
    // (fetching: 0). Hashed only where a link exists, and saved. carriedBy_ is the reverse link, rebuilt (not
    // hashed, not saved).
    std::vector<std::uint32_t> bearing_, carriedBy_;
    std::vector<std::uint8_t> carryPhase_;
    std::vector<Tick> carryTick_;
    // Scratch of one apply step: the deaths that draw for wounded, in ascending index (not hashed).
    std::vector<std::uint32_t> woundCandidates_;
    std::vector<CellXY> crawlOffsets_, dragOffsets_; // #839: radius lists, same tie order
    // Vehicle damage (#149, vehicles.md 8.7): set only on armoured targets, so hashed inside the drives_
    // block of stateHash() (armoured classes all drive). shakenUntil_ 0 = never shaken.
    std::vector<std::uint8_t> immobilised_, disarmed_;
    // Firing arcs (#928, arcs.md 9): gun yaw Y (gunX_, gunY_), guard mode (0 hull, 1 bearing) and bearing G
    // (guardX_, guardY_), per soldier; only a soldier whose unit is in arcs.turrets (turretOf_, below) ever
    // changes them, and only those are hashed. Spawn: Y = the spawn heading, guard hull.
    std::vector<Scalar> gunX_, gunY_, guardX_, guardY_;
    std::vector<std::uint8_t> guardMode_;
    std::vector<Tick> shakenUntil_;
    std::vector<PlayerId> owner_;
    std::vector<std::uint32_t> squadOf_;
    std::vector<std::uint32_t> unitType_;      // index into data units, or kNoUnitType
    std::vector<Scalar> hp_;                   // <= 0 means dead
    std::vector<std::uint32_t> weapon_;        // index into data weapons, or kNoWeapon
    std::vector<std::uint32_t> cooldown_;      // ticks until the weapon can fire again
    std::vector<std::uint32_t> target_;        // soldier index, or kNoTarget
    std::vector<Tick> lastShotTick_;           // kNeverTick until it fires (#83: the firing posture)
    std::vector<std::uint32_t> lastShotSquad_; // squad of its last shot's target, or kNoSquad (#119)
    std::vector<std::uint8_t> moved_;          // 1 if its position changed in the previous tick's movement
    // spottedUntil_[side][soldier] (combat.md 2.2): one row per PlayerId up to the highest squad owner.
    std::vector<std::vector<Tick>> spottedUntil_;
    // Suppression (#85, combat.md 4); hashed with the combat rules.
    std::vector<Scalar> supp_;              // 0..cap
    std::vector<std::uint8_t> suppState_;   // SuppressionState
    std::vector<Tick> lastSuppressedTick_;  // kNeverTick until the first points
    std::vector<Scalar> threatX_, threatY_; // lastThreat, valid while hasThreat_
    std::vector<std::uint8_t> hasThreat_;
    // Taking cover (#173): the soldier's cover cell, valid while hasCover_; hashed with the grid.
    std::vector<std::int32_t> coverX_, coverY_;
    std::vector<std::uint8_t> hasCover_;
    // Garrisons (#226, buildings.md 12): the slot a soldier holds (building kNoBuilding = not inside; the
    // dead hold none). Hashed unconditionally.
    std::vector<std::uint32_t> slotBuilding_;
    std::vector<std::int32_t> slotX_, slotY_, slotFloor_;
    // Transport (#400, transport.md 11): the carrier squad a soldier rides in (kNoSquad = not aboard; the
    // dead ride nothing). Hashed unconditionally. seatsOf_[unit] = transport.seats by unit index, resolved
    // once from the hashed data (not hashed itself).
    std::vector<std::uint32_t> aboard_;
    std::vector<std::uint32_t> seatsOf_;
    // Recon optics (#423, combat.md 2.6) by unit index, resolved once from the hashed data (not hashed
    // themselves): a unit's listed spot range and stationary posture, 0 = not listed. Both empty when no
    // unit is listed.
    std::vector<Scalar> opticsEye_, opticsStill_;
    // Formations (#104), resolved once and not hashed: WorldConfig::formations, else the data's table (hashed
    // through contentHash) (#469). By formationIndex(): the largest turn of the heading in one tick,
    // radians, and the cosine of the re-slot angle.
    FormationTable formations_;
    std::array<Scalar, kFormationCount> formationTurnStep_{}, formationReslotCos_{};
    // Slot scratch (not hashed): one building's slots in a squad's slot order (6.2), rebuilt on every use.
    struct SlotRef {
        CellXY cell{};
        std::int32_t floor = 0;
    };
    std::vector<SlotRef> slotOrder_;
    // Cover scratch, empty or zero between steps (not hashed): 1 per squad that halted this step (stopSquad
    // or arrival), the reserved cover cells of one halt (sorted keys), and the candidate offsets within
    // take_cover.radius_cells in tie order (dx^2 + dy^2, then dy, then dx), built once from the rules.
    std::vector<std::uint8_t> halted_;
    std::vector<std::uint64_t> reserved_;
    std::vector<CellXY> coverOffsets_;
    // Drills scratch (#836): per squad, the first shooter of a shot that targeted or near-missed one of its
    // members this tick (kNoSoldier = none). Sized on demand; cleared by the drills step, so zero / none
    // between steps and not part of the state hash.
    std::vector<std::uint32_t> shotAtBy_;
    std::vector<CellXY> underFireOffsets_; // #823: its own radius-3 list, same tie order (not a prefix)
    // Combat scratch: always zero / kNoTarget between steps, so not part of the state hash.
    std::vector<Scalar> pendingDamage_;
    std::vector<std::uint32_t> lastHitBy_;
    // The weapon of the hit that set lastHitBy_ (#448, engineers.md 6): a Kill names it, so a man killed by
    // a charge is not reported as shot with the placer's rifle. Meaningful only while lastHitBy_ is set.
    std::vector<std::uint32_t> lastHitWeapon_;
    // Vehicle outcome marks of this tick (bit = VehicleOutcome), applied and cleared in applyDamage (#149).
    std::vector<std::uint8_t> vdMarks_;
    // #1107, output only (read only to fill VehicleDamaged's `contact`): per outcome, the contact of the
    // last hit this tick that set its mark, and the contact of the last Penetration this tick. Written only
    // together with a mark bit (a Penetration always sets one, no_effect included), so applyDamage visits and
    // resets every entry it wrote: empty between steps, hence neither hashed nor saved (snapshot load sizes
    // them).
    std::vector<std::array<HullContact, kVehicleOutcomeCount>> vdMarkContact_;
    std::vector<HullContact> vdPenContact_;
    std::vector<Scalar> pendingSupp_;            // points gained this tick
    std::vector<std::uint8_t> pendingHasThreat_; // 1 if a shot gave points this tick (then pendingThreat*)
    std::vector<Scalar> pendingThreatX_, pendingThreatY_;
    std::vector<std::uint32_t> deaths_; // soldiers killed this tick, ascending
    // Vehicles that died in this apply step, ascending (vehicles.md 8.5 step 1): the fate, and the killer's
    // position read before lastHitBy_ is reset. Empty outside applyDamage(), so neither hashed nor saved.
    struct BailOut {
        std::uint32_t vehicle = 0;
        VehicleOutcome fate = VehicleOutcome::KnockedOut;
        std::optional<Vec2> killerAt;
    };
    std::vector<BailOut> bailOuts_;
    // Vehicle wrecks (#1335, wrecks.md 8.1 b): each vehicle that died (with its fate) or was immobilised in
    // this apply step, ascending. Filled by applyDamage, emptied by the hulk step that follows it, so neither
    // hashed nor saved.
    struct HulkCandidate {
        std::uint32_t vehicle = 0;
        bool died = false;
        VehicleOutcome fate = VehicleOutcome::KnockedOut;
    };
    std::vector<HulkCandidate> hulkNew_;
    // Soldiers that fired this tick, ascending. Their lastShotTick_ / lastShotSquad_ are written after every
    // target is picked (orders.md 4.1: return fire reads them as of the start of the tick).
    std::vector<std::uint32_t> shooters_;
    // Persistent per-soldier movement state. Saved, hashed when active, kept through a stationary plant.
    std::vector<WallClimb> climbs_;
    // Movement scratch: rebuilt at the start of every movement update, so not part of the state hash.
    std::vector<Scalar> speedFactor_;
    // 1 if blockedStep() kept the soldier where it was this tick although it wanted to move (#143).
    std::vector<std::uint8_t> blocked_;
    // Spotting and targeting scratch: rebuilt every use, so not part of the state hash.
    std::vector<Scalar> spotSignature_; // signature x posture per soldier, 0 = cannot be spotted
    // updateSpotting()'s scratch (#1323): sightHeight() per soldier at this spot tick. Rebuilt before every
    // use from hashed state, so it is neither hashed nor saved.
    std::vector<Scalar> spotHeight_;
    std::vector<std::pair<Scalar, std::uint32_t>> candidates_;

    std::vector<Squad> squads_;
    // A* request queue (#143) over config_.grid; empty without a grid. Hashed (with the squads' paths)
    // only when there is a grid.
    std::optional<PathQueue> paths_;

    // Victory (#128); all hashed only with WorldConfig::victory, so worlds without it keep their hashes.
    std::uint64_t victoryHash_ = 0; // config_.victory->contentHash(), taken once at construction
    std::uint64_t weatherHash_ = 0; // #938: config_.weather->contentHash(), taken once at construction
    std::vector<PointStatus> points_;
    std::uint32_t tickets_[2] = {0, 0}; // side A, side B
    MatchOutcome outcome_;
    // Crossing (#1255); hashed only with WorldConfig::crossing (with outcome_), so worlds without it keep
    // their hashes. crossingHash_ is config_.crossing->contentHash(), taken once at construction;
    // crossingWounded_ has one entry per listed wounded man.
    std::uint64_t crossingHash_ = 0;
    std::vector<CrossingWoundedStatus> crossingWounded_;

    // Start zones (#233, formations.md 11.8): per scenario side with a zone, its player and its zone cells
    // (maps.md rule P, row order), sorted by player (stable, so file order breaks ties). Derived once at
    // construction from WorldConfig::sides and the grid (no grid = no cells). zonesHash_ hashes the input
    // (each side's player, then its points in file order) and joins stateHash() only when hasZones_.
    struct ZoneSide {
        PlayerId player = 0;
        std::vector<CellXY> cells;
    };
    std::vector<ZoneSide> zones_;
    BuildingTable buildings_; // #225: static, built once from WorldConfig::buildings
    // Building damage (#295, buildings.md 19.9), per building b, all empty without buildings. bldDamage_ D(b)
    // and bldState_ are state, hashed unconditionally. bldSP_, bldFloors_ and bldCapacity_ (the current
    // state's) are derived from static data and the state. lastFirer_/lastWeapon_ are lastDamager(b): set by
    // this tick's impacts, read and reset (kNoSoldier / kNoWeapon) by the damage step, so never set between
    // steps. Faces (#614, destruction.md 8): facesOn_ = the destruction rules are loaded and there are
    // damageable buildings; then bldFace_[b][f] = F(b, f) and bldFallen_[b] (kHalf*) are state (hashed,
    // saved), and bldFaceHoled_[b][f] = F reached face_holed_points as of the last damage step (derived:
    // rebuilt on load).
    // Constructions (#712): static, derived at load (not hashed per tick; the resolved walls join the hash).
    // bldSlotWall_[b][floor] = the wall index of that floor's slot wall; bldStructWall_[b] = floor 0's.
    // Empty without constructions.json.
    std::vector<std::vector<std::uint32_t>> bldSlotWall_;
    std::vector<std::uint32_t> bldStructWall_;
    std::vector<std::int32_t> bldDamage_, bldState_;
    std::vector<std::int32_t> bldSP_, bldFloors_, bldCapacity_;
    std::vector<std::uint32_t> lastFirer_, lastWeapon_;
    bool facesOn_ = false;
    std::vector<std::vector<std::int32_t>> bldFace_;
    std::vector<std::vector<std::uint8_t>> bldFaceHoled_;
    std::vector<std::uint8_t> bldFallen_;
    // Destruction v2 (#848, destruction-v2.md 12): sectionsOn_ = destruction_v2 is loaded and buildings are
    // damageable with faces. Per building: sections_[b][sectionIndex], roofs_[b][cellRank], floorPts_[b][k],
    // standing_[b], bldRevision_[b] are state (hashed, saved). hitU / hitGroup of a section are this tick's
    // last hit (output for SectionDamaged; reset by the destruction step, never set between steps).
    struct SectionState {
        std::int32_t points = 0;
        std::uint8_t state = 0, u = 0, hitU = 255;
        WallGroup hitGroup = WallGroup::Bullet;
    };
    struct RoofCell {
        std::int32_t points = 0;
        std::uint8_t state = 0;
    };
    bool sectionsOn_ = false;
    // Ground (#851): craterCm_[state] = the offset of a showing crater of that ground state (0 for none);
    // groundRev_ is state (hashed, saved); groundDirty_ marks an offset change this tick (the step makes it
    // one increment at its end; never state between steps, except from the test hooks).
    std::vector<std::int32_t> craterCm_;
    std::uint32_t groundRev_ = 0;
    bool groundDirty_ = false;
    std::vector<std::vector<SectionState>> sections_;
    std::vector<std::vector<RoofCell>> roofs_;
    std::vector<std::vector<std::int32_t>> floorPts_;
    std::vector<std::int32_t> standing_;
    std::vector<std::uint32_t> bldRevision_;
    // bldTouched_[b]: b took a section, roof or storey hit this tick; set by the hit, cleared by the
    // destruction step (so only the test hooks set it between steps). blast_: the building the current
    // blast() hit (7.1).
    std::vector<std::uint8_t> bldTouched_;
    BlastBuilding blast_;
    // Building fire (#1036, building-fire.md 11). fireOn_: the building_fire block, constructions.json and
    // damageable buildings; every vector below is empty otherwise. State (hashed, saved), per building:
    // fireF_ F(b), fireT_ t_i (-1 = not ignited), fireCause_ (-1 HE, else the building it spread from).
    // Static (derived at construction from the map and the tables, hashed with the state): fireClass_,
    // fireCentre_ and fireRc_ (the cloud, 9), fireNbrs_ (10).
    bool fireOn_ = false;
    std::vector<std::int32_t> fireF_, fireT_, fireCause_;
    std::vector<FireClass> fireClass_;
    std::vector<CellXY> fireCentre_;
    std::vector<std::uint32_t> fireRc_;
    std::vector<std::vector<std::uint32_t>> fireNbrs_;
    // The grid the rules read when buildings can be damaged or breaching is on (#448): a copy of
    // WorldConfig::grid (config_.grid then points here), so a ruin can change its cells (19.6-19.7) and a
    // charge can open a gap (engineers.md 7). Heap-held so its address survives a move of
    // the World (paths_ and config_.grid point at it). ruinTerrain_: data terrain rules plus the ruin row's
    // movement multipliers, for rebuilding ruin cells. Both derived from the hashed states, not hashed.
    std::unique_ptr<GameplayGrid> ownGrid_;
    TerrainRules ruinTerrain_;
    std::uint64_t zonesHash_ = 0;
    bool hasZones_ = false;

    // Indirect fire (#186). Rounds in flight in launch order and the next round id; hashed with combat rules.
    // heRuleOf_[weapon] indexes rules_->he.weapons (kNoWeapon = none): derived from the hashed data at
    // construction, not hashed itself.
    std::vector<RoundInFlight> rounds_;
    std::uint32_t nextRoundId_ = 0;
    std::vector<std::uint32_t> heRuleOf_;
    // smokeShellOf_[weapon] indexes rules_->smoke.shells (kNoWeapon = none), like heRuleOf_ (#196).
    std::vector<std::uint32_t> smokeShellOf_;
    // dustOf_[weapon] indexes rules_->blastDust.weapons (kNoWeapon = none), resolved the same way (#939).
    std::vector<std::uint32_t> dustOf_;
    // topAttack_[weapon] = 1 for a vehicle_damage.top_attack_weapons id (#149), resolved like heRuleOf_.
    std::vector<std::uint8_t> topAttack_;
    // crewUnitOf_[unit] = the unit a bailed-out crew of `unit` becomes (vehicle_damage.crew_units by the
    // unit's faction, #150), or kNoUnitType: no entry, an unknown id, or a row that is not foot infantry.
    std::vector<std::uint32_t> crewUnitOf_;

    // Smoke (#195). Clouds in id order and the next id: hashed with combat rules. smokeLayer_ is smoke(c) per
    // grid cell (y * width + x) for the current tick, rebuilt in step 1b from the clouds; smokeSet_ lists the
    // cells it set last time (cleared on the next rebuild). Both derived, not hashed; empty without a grid or
    // combat rules. smokeOverride_[unit] is the smoke.unit_overrides carrier of a unit index, if any
    // (resolved from the hashed data at construction).
    std::vector<SmokeCloud> clouds_;
    std::uint32_t nextCloudId_ = 0;
    std::vector<Scalar> smokeLayer_;
    std::vector<std::uint32_t> smokeSet_;
    // Blast dust (#939, weather.md 5.2): dustLayer_ is dust(c), seenLayer_ is seen(c) = max(smoke(c),
    // dust(c)) (what the line of sight reads), both rebuilt with smokeLayer_ over the same smokeSet_.
    // Derived, not hashed; empty without a grid or without the blast_dust block (then the line of sight reads
    // smokeLayer_).
    std::vector<Scalar> dustLayer_;
    std::vector<Scalar> seenLayer_;
    std::vector<std::optional<SmokeCarrier>> smokeOverride_;

    // Breaching (#448, engineers.md 6-7, 12). charges_: placed charges in placing order; breaches_: the gaps
    // blown, in blast order. Both hashed with the breach rules. Derived once from the hashed data, not hashed
    // themselves: breachWeapon_ (breach.weapon's index; kNoWeapon = breaching off), engineerUnit_[unit] (1 if
    // the unit's weapons list holds it), the blast's numbers as an HE rule, and the place / fuse / give-up
    // times in ticks. blown_: the charges that went off this tick, for step 6's gaps (empty between steps).
    std::vector<PlacedCharge> charges_;
    std::vector<BreachGap> breaches_;
    std::uint32_t breachWeapon_ = kNoWeapon;
    std::vector<std::uint8_t> engineerUnit_;
    HeWeaponRule breachBlast_;
    // Hand grenades (#850): grenadeWeapon_ (destruction_v2.grenade.weapon's index; kNoWeapon = off) and the
    // numbers of its blast as an HE rule, derived from the hashed data in initSections(). grenadeReady_[i]:
    // the first tick soldier i may throw again; grenadesAir_: the grenades in flight, in throwing order;
    // both state, hashed and saved with the sections (grenadeReady_ is sized to the soldiers once sections
    // are on).
    std::uint32_t grenadeWeapon_ = kNoWeapon;
    HeWeaponRule grenadeBlast_;
    std::vector<Tick> grenadeReady_;
    std::vector<GrenadeInFlight> grenadesAir_;
    std::uint32_t placeTicks_ = 0;
    Tick fuseTicks_ = 0, giveUpTicks_ = 0;
    std::vector<PlacedCharge> blown_;

    // Destruction (#612, destruction.md 13). propInfo_: the static table (a polygon prop's class, base
    // feature, cells, their bounding box), built once from WorldConfig::props. props_: per prop the points
    // P, the state and the tick it was entered, hashed with the rules; propFlip_ is transient (set in step 5,
    // read and cleared in step 6). propAt_[y * width + x]: the prop owning cell (x, y), or kNoProp.
    // destrMatrix_[weapon]: destruction.matrix by weapon index (all 0 for a weapon with no row);
    // destrTerrain_: data terrain rules plus the destruction rows' movement multipliers, for rebuilding a
    // prop's cells. crushStart_: (soldier, cell at the start of movement) of every living crusher.
    static constexpr std::uint32_t kNoProp = UINT32_MAX;
    struct PropInfo {
        DestructionClass cls = DestructionClass::Vehicle;
        Feature base = Feature::Vehicle;
        std::vector<CellXY> cells;
        CellXY lo{}, hi{}; // bounding box of the cells
    };
    struct PropState {
        std::int32_t points = 0;
        std::int32_t state = 0;
        Tick stateTick = 0;
    };
    std::vector<PropInfo> propInfo_;
    std::vector<PropState> props_;
    std::vector<std::uint8_t> propFlip_;
    std::vector<std::uint32_t> propAt_;
    // indirect-fire.md 1.1 (#1212): propOwnerAt_[y * width + x], the polygon prop entry owning cell (x, y)
    // (its index among the map's polygon entries, the lower entry first, as propAt_) or kNoProp. Built by
    // initPropOwners() only when propAt_ is not; empty otherwise. Static (from WorldConfig::props): neither
    // hashed nor saved, as propAt_.
    std::vector<std::uint32_t> propOwnerAt_;
    std::vector<std::array<std::int32_t, kDestructionClassCount>> destrMatrix_;
    TerrainRules destrTerrain_;
    std::vector<std::pair<std::uint32_t, CellXY>> crushStart_;
    // Destruction cells (#613). cellsOn_: the rules loaded and the World owns its grid. cellDamage_: the cell
    // damage table, sorted by (cell, class), capped at destruction.max_cells_damaged; hashed and in the
    // snapshot. cellLine_[y * width + x]: the DestructionClass (Fence, Hedge, Wall) of the line feature the
    // map put on the cell, kNoLine for none; static. destrSplash_[weapon]: splash_cells by weapon index (0
    // for a weapon without an entry); destrSlotClass_[slot]: the class of a destruction feature slot (a line
    // class or a prop class). cellDirty_: the entries that took points this tick (transient: empty between
    // steps).
    static constexpr std::uint8_t kNoLine = 0xFF;
    bool cellsOn_ = false;
    std::vector<CellDamage> cellDamage_;
    std::vector<std::uint8_t> cellLine_;
    std::vector<std::int32_t> destrSplash_;
    std::vector<DestructionClass> destrSlotClass_;
    std::vector<std::pair<std::uint32_t, DestructionClass>> cellDirty_;
    // Lone trees (#617). treeInfo_: the static table (the map's trees: cell, point, height, the next tree in
    // the same cell). trees_: per tree the points, state, fall direction (-1 none), whether a crusher cleared
    // the trunk, and the trunk cells; hashed with the rules and trees, and in the snapshot.
    // treeFirst_[y * width + x]: the first tree in the cell, kNoTree for none; trunkOwner_[y * width + x]:
    // the tree whose trunk lies on the cell, kNoTree for none (both derived: built at construction,
    // trunkOwner_ from the trunks on load). treeBest_ / treeFrom_ / treeDirty_: this tick's heaviest impact
    // per tree that took points, its point, and those trees (transient: empty between steps). trunkLaid_: a
    // trunk was laid this step, so wheeled routes are checked once the step's costs are refreshed
    // (transient).
    static constexpr std::uint32_t kNoTree = UINT32_MAX;
    struct TreeInfo {
        CellXY cell{};
        Vec2 at{};
        Scalar heightM = 0;
        std::uint32_t next = kNoTree;
    };
    struct TreeState {
        std::int32_t points = 0;
        std::int32_t state = 0;
        std::int32_t dir = -1;
        bool cleared = false;
        std::vector<CellXY> trunk;
    };
    std::vector<TreeInfo> treeInfo_;
    std::vector<TreeState> trees_;
    std::vector<std::uint32_t> treeFirst_;
    std::vector<std::uint32_t> trunkOwner_;
    std::vector<std::int32_t> treeBest_;
    std::vector<Vec2> treeFrom_;
    std::vector<std::uint32_t> treeDirty_;
    bool trunkLaid_ = false;

    // Vehicle wrecks (#1335, wrecks.md 8.2). hulksOn_: see hulksOn(). hulks_: state, in creation order
    // (hashed when not empty, saved). hulkOwner_[y * width + x]: the index in hulks_ of the hulk owning the
    // cell, kNoHulk for none (derived: rebuilt on load; sized to the grid only when hulksOn_).
    // hulkBurnTicks_: burn_s in ticks.
    bool hulksOn_ = false;
    std::vector<Hulk> hulks_;
    std::vector<std::uint32_t> hulkOwner_;
    Tick hulkBurnTicks_ = 0;

    std::vector<Command> pending_; // not yet executed, kept sorted
    Replay replay_;
    // Missiles (#384, vehicles.md 10.5). missileRuleOf_[weapon]: its index in missiles.weapons, kNoWeapon
    // for a weapon that resolves at once (resolved like heRuleOf_; empty without the missiles rules).
    // missiles_: in flight, in launch order; hashed only when not empty.
    std::vector<std::uint32_t> missileRuleOf_;
    // arcs.turrets rows by unit index (#928): the row's index, kNoTurret for an unlisted unit; empty without
    // the arcs block. An id the units table does not have is the validator's error and is ignored here.
    static constexpr std::uint32_t kNoTurret = UINT32_MAX;
    std::vector<std::uint32_t> turretOf_;
    // arcs.teams rows by unit index (#929): the row's index, kNoTurret for an unlisted unit; the directed
    // weapons of each row as weapon indexes; arcs.mortars rows by weapon index. Empty without the arcs block.
    std::vector<std::uint32_t> teamOf_;
    std::vector<std::vector<std::uint32_t>> teamWeapons_;
    std::vector<std::uint32_t> mortarOf_;
    std::vector<MissileInFlight> missiles_;
    // Smoke reflexes (#385, vehicles.md 10.6), in the order scheduled; hashed only when not empty.
    std::vector<SmokeReflex> reflexes_;
    Tick reactTicks_ = 0; // missiles.warning_react_s in ticks

    std::vector<CombatEvent> events_; // last step only
};

} // namespace simcore
