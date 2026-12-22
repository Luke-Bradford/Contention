#pragma once
// Balance data tables loaded from data/*.csv (ADR-0007).
//
// Stats never live in C++: they come from these tables. Rows keep file order
// and units reference weapons by dense index, so the sim never does string
// lookups and never iterates a hash map (ADR-0003).
//
// Scope of checks here: CSV structure, column set, types, enum values,
// duplicate ids and unit -> weapon references. Numeric *ranges* are owned by
// the JSON schemas in data/schema and enforced by tools/data/validate.py in CI;
// they are deliberately not duplicated here.
//
// Number parsing uses std::from_chars, which ignores the C locale, so the same
// file gives the same bits on every machine (a German locale cannot turn
// "0.35" into 0).

#include <algorithm>
#include <array>
#include <cstdint>
#include <filesystem>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "simcore/command.h"
#include "simcore/grid.h"
#include "simcore/types.h"

namespace simcore {

enum class WeaponKind : std::uint8_t { SmallArms, MachineGun, Cannon, Atgm, HighExplosive, SurfaceToAir };

enum class UnitClass : std::uint8_t {
    Infantry,
    Mbt,
    Ifv,
    Apc,
    Truck,
    Helicopter,
    Artillery,
    AirDefence,
    Drone,
    Engineer
};
inline constexpr std::size_t kUnitClassCount = 10;

// What a unit is for on the battlefield, independent of its physical class:
// a technical is a Truck in the Ltv role, a tank destroyer an Ifv in the
// FireSupport role. Every playable faction must field each role listed in
// data/factions.json setting.core_roles (checked by tools/data/validate.py).
enum class UnitRole : std::uint8_t {
    Rifle,
    MachineGun,
    AntiTank,
    Recon,
    Mortar,
    Engineer,
    Ltv,
    Apc,
    Ifv,
    Mbt,
    Artillery,
    AirDefence,
    Uav,
    Logistics,
    ElectronicWarfare,
    Headquarters,
    FireSupport,
    // A bailed-out vehicle crew (vehicles.md 8.6, #150): never bought, never in the armed reference battle.
    Crew
};

// Armour facings, used as indices: unit.armour[ArmourFront].
enum ArmourFacing : std::uint8_t { ArmourFront = 0, ArmourSide = 1, ArmourRear = 2, ArmourTop = 3 };

// Where on a vehicle's hull an armour hit struck (#1107, for the presenter: doors and panels that come off
// where the round struck). `hit` is false for "no contact" (a missed shot, a shake from a near miss, a death
// with no hit this tick). `facing` is the ArmourFacing the armour roll used (vehicles.md 8.2). `side` is +1
// when the shooter is to the left of the hull heading (counter-clockwise from it, as manoeuvreSide()'s +1),
// -1 to the right, and 0 unless `facing` is ArmourSide. Output only: events carry it, the sim never reads it.
// A plain aggregate the presenter reads field by field, so the side/facing rule is not enforced by the type:
// the sim makes one only in hullContactOf() and as the HE roof hit's {hit, ArmourTop}, and the
// "#1107: hullContactOf ..." test checks side != 0 exactly on side hits.
struct HullContact {
    bool hit = false;
    ArmourFacing facing = ArmourFront;
    std::int8_t side = 0;
    friend constexpr bool operator==(HullContact, HullContact) = default;
};

struct WeaponDef {
    std::string id;
    std::string name;
    WeaponKind kind = WeaponKind::SmallArms;
    std::int32_t rangeM = 0;
    Scalar roundsPerMinute = 0;
    Scalar accuracyShort = 0; // hit chance at short range, 0..1
    Scalar accuracyLong = 0;  // hit chance at max range, 0..1
    Scalar suppression = 0;
    std::int32_t kineticPen = 0;
    std::int32_t hePen = 0;
    Scalar damage = 0;
};

// How a chassis drives: one row of data/mobility.csv (vehicles.md 2.1, #97; DataTables::chassis; the mover is
// vehicle.h), with maxSpeed filled in per unit from its speed_offroad_kmh.
struct ChassisParams {
    Scalar maxSpeed = 0;      // metres per second, forward
    Scalar accel = 0;         // metres per second squared
    Scalar decel = 0;         // metres per second squared (braking)
    Scalar turnRate = 0;      // tracked: radians per second the hull yaws, at any speed including 0
    Scalar minTurnRadius = 0; // wheeled: metres, yaw rate = speed / radius. 0 = tracked (uses turnRate)
    // Tracked only: pivot in place when the cosine of the angle to the goal is below this
    // (0.7071 = more than 45 degrees off the nose).
    Scalar pivotCos = Scalar(0.7071);
    // Cornering limit (vehicles.md 4.4, #98): while the vehicle turns with curvature k > 0, its target speed
    // is at most sqrt(maxLateralAccel / k), from lateral acceleration a = v^2 * k. Metres per second squared.
    // 0 = no cornering limit: only a chassis built by hand has that (mobility.csv must give wheeled and
    // tracked a value above 0).
    Scalar maxLateralAccel = 0;
    // Speed of a manoeuvre leg, backward or forward (vehicles.md 9.6-9.7: K-turn legs and back-offs). Metres
    // per second. 0 = this chassis makes no manoeuvre leg (a blocked step then fails its move at once): only
    // a chassis built by hand has that (mobility.csv must give wheeled and tracked a value above 0).
    Scalar manoeuvreSpeed = 0;
};

// #96: the most soldiers one squad may have. units.csv's size is 1..this (the schema stops at 16; tests
// build bigger crowds), and a SpawnSquad command asking for more is ignored (world.h). The same on every
// peer, so the refusal is deterministic. An engine limit, not a balance number.
inline constexpr std::int32_t kMaxSquadSize = 64;

struct UnitDef {
    std::string id;
    std::string faction;
    std::string name;
    UnitClass unitClass = UnitClass::Infantry;
    UnitRole role = UnitRole::Rifle;
    std::int32_t size = 0; // soldiers in the squad, or 1 for a vehicle
    Scalar hp = 0;
    Scalar speedRoadKmh = 0;
    Scalar speedOffroadKmh = 0;
    // units.csv `mobility` (vehicles.md 2.2, #97): foot, wheeled or tracked use the grid and that row of
    // mobility.csv; nullopt is `air`, not a ground mover (no Mobility value: the grid has three layers).
    std::optional<Mobility> mobility = Mobility::Foot;
    // Uses the kinematic vehicle mover (vehicle.h) with DataTables::chassis[*mobility].
    bool drives() const { return mobility == Mobility::Wheeled || mobility == Mobility::Tracked; }
    std::array<std::int32_t, 4> armour{}; // indexed by ArmourFacing
    std::vector<std::uint32_t> weapons; // indices into DataTables::weapons; empty = unarmed (UAV, EW, supply)
    std::int32_t cost = 0;
    std::string referenceClass; // generic real-world class; documentation only
};

// --- Line of sight, spotting and cover (data/combat_rules.json, docs/design/combat.md sections 1-3) ---

enum class CoverClass : std::uint8_t { None = 0, Light = 1, Heavy = 2 }; // ordered: better cover is larger
inline constexpr std::size_t kCoverClassCount = 3;

struct CoverEffect {
    Scalar hitMult = 1;
    Scalar blockChance = 0;
    std::int32_t blockPen = 0;
    Scalar suppMult = 1;
    Scalar recoveryMult = 1;
};

struct TerrainSight {
    CoverClass cover = CoverClass::None;
    Scalar concealment = 0;
    Scalar opacityPerM = 0;
};

struct FeatureSight {
    CoverClass cover = CoverClass::None;
    Scalar concealment = 0;
    Scalar opacity = 0;
    bool peek = false;
};

struct ClassSight {
    bool air = false;
    Scalar spotRangeM = 0;
    Scalar signature = 0;
    bool suppressible = false;
    bool usesCover = false;
};

// Suppression (combat_rules.json -> suppression, docs/design/combat.md 4). Seconds stay seconds here; the
// World turns them into ticks.
struct SuppressionStateRule {
    Scalar enter = 0, exit = 0; // value thresholds (hysteresis, combat.md 4.3)
    Scalar accMult = 1, cooldownMult = 1, speedMult = 1;
};

struct SuppressionRules {
    Scalar cap = 0;
    Scalar nearMissRadiusM = 0;
    Scalar nearMissFrac = 0;
    Scalar casualtyPoints = 0;
    Scalar casualtyRadiusM = 0;
    Scalar quietS = 0;
    Scalar decayPerS = 0;
    Scalar rallyS = 0;
    Scalar rallyMult = 1;
    SuppressionStateRule suppressed{};
    SuppressionStateRule pinned{};
    Scalar brokenEnterMean = 0;
    Scalar brokenExitMean = 0;
    Scalar fallbackM = 0;
};

// A move pace (combat_rules.json -> orders.pace, docs/design/orders.md 3).
struct PaceRule {
    Scalar speedMult = 1;   // infantry step; vehicles use min(speedMult, 1)
    Scalar postureMult = 1; // on posture.moving while it moves
    bool fireOnMove = true; // false: members of a moving squad pick no target
    bool haltOnContact = false;
};

// HE and indirect fire (combat_rules.json -> he, docs/design/indirect-fire.md 2). Stored value; append only.
enum class HeDelivery : std::uint8_t { Indirect = 0, Direct = 1, DirectSoft = 2 };

// One he.weapons row. The fields a delivery does not use stay 0 (indirect: the spread_near/far pair; direct:
// min range, set-up, time of flight, ranging and mission size). Seconds stay seconds here.
struct HeWeaponRule {
    std::string weapon; // weapons.csv id; the World resolves it against its weapons table
    HeDelivery delivery = HeDelivery::Indirect;
    Scalar minRangeM = 0, setupS = 0, tofBaseS = 0, tofPerKmS = 0;
    Scalar spreadFirstM = 0, spreadFinalM = 0;
    std::int32_t adjustRounds = 0, missionRounds = 0;
    Scalar spreadNearM = 0, spreadFarM = 0;
    Scalar innerM = 0, outerM = 0, suppRadiusM = 0, vehicleHitM = 0;
};

struct HeRules {
    Scalar deflectionRatio = 0;
    Scalar reuseRadiusM = 0;
    std::int32_t shortCrewMinCrew = 0;
    Scalar shortCrewCooldownMult = 1;
    Scalar exposureMoving = 1, exposureHalted = 1, exposurePinned = 1; // posture_exposure (5.2)
    std::array<Scalar, kCoverClassCount> coverExposure{};              // by CoverClass (5.2)
    std::vector<std::string> notYet;
    std::vector<HeWeaponRule> weapons; // file order
};

// Smoke (combat_rules.json -> smoke, docs/design/combat.md 6). What makes a cloud. Stored value; append only.
// None is "carries no smoke" (a class not in smoke.carriers, an override with source none, a generic spawn).
// Shell (#196, 6.5) is a cloud's source only: a mortar smoke round. It has no smoke.sources row and no
// carrier spelling (its numbers are smoke.shells, by weapon), so kSmokeSourceCount counts None..Discharger:
// the sources that index SmokeRules::sources and that a squad can carry.
// Fire (#1036, building-fire.md 9): the cloud of a burning building. Like Shell it has no sources row (its
// numbers are building_fire.smoke and the building's class); no squad carries it.
// Dust (#939, weather.md 5): the blast dust of an indirect HE burst. Like Shell it has no sources row (its
// numbers are blast_dust.weapons, by weapon) and no squad carries it. It is not smoke: it has its own cap and
// layer, and the observed check does not read it.
enum class SmokeSource : std::uint8_t {
    None = 0,
    Grenade = 1,
    Discharger = 2,
    Shell = 3,
    Fire = 4,
    Dust = 5
};
inline constexpr std::size_t kSmokeSourceCount = 3; // None, Grenade, Discharger: not every SmokeSource

// One smoke.sources row (6.1). Seconds stay seconds here; the World turns them into ticks. throwRangeM is the
// grenade's only (0 for the discharger); offsetsM ([forward, side] metres, 6.4) the discharger's only.
struct SmokeSourceRule {
    Scalar throwRangeM = 0;
    Scalar delayS = 0, cooldownS = 0;
    Scalar radiusM = 0, buildS = 0, lifeS = 0, fadeS = 0;
    std::vector<Vec2> offsetsM; // x = forward along u, y = to the side along v
};

// A carrier entry: the smoke a squad has at spawn (6.1).
struct SmokeCarrier {
    SmokeSource source = SmokeSource::None;
    std::int32_t charges = 0;
};

// One smoke.shells row (6.5): the smoke round of an indirect weapon. Seconds stay seconds here.
struct SmokeShellRule {
    std::string weapon; // weapons.csv id; the World resolves it against its weapons table
    std::int32_t missionRounds = 0;
    Scalar radiusM = 0, buildS = 0, lifeS = 0, fadeS = 0;
};

struct SmokeRules {
    Scalar opacityPerM = 0; // LOS opacity per metre of ray in density-1 smoke (6.6)
    std::int32_t maxClouds = 0;
    std::array<SmokeSourceRule, kSmokeSourceCount> sources{}; // by SmokeSource; [None] stays all zero
    std::array<SmokeCarrier, kUnitClassCount> carriers{};     // by UnitClass; classes not listed carry none
    // unit id -> carrier, replacing its class's entry (file order). The World resolves ids to unit indices.
    std::vector<std::pair<std::string, SmokeCarrier>> unitOverrides;
    std::vector<SmokeShellRule> shells; // file order (#196)

    // s is None, Grenade or Discharger (Shell has no row: see SmokeSource).
    const SmokeSourceRule& source(SmokeSource s) const { return sources[static_cast<std::size_t>(s)]; }
};

// Weather presets (combat_rules.json -> weather, docs/design/weather.md 2.1, #938). A scenario's weather
// block names them (map.h resolves the names into a WeatherConfig, weather.h); the World never reads this.
struct WeatherPreset {
    std::string name;                           // ^[a-z][a-z0-9_]*$
    Scalar sightM = 0;                          // 50 to 20,000; 0 = the preset has no sight_m (no limit)
    Scalar smokeLifeMult = 1, dustLifeMult = 1; // 0.25 to 4
};
struct WeatherRules {
    std::vector<WeatherPreset> presets; // file order; empty = no weather block (no scenario can name one)

    const WeatherPreset* preset(std::string_view name) const {
        for (const WeatherPreset& p : presets)
            if (p.name == name) return &p;
        return nullptr;
    }
};

// Blast dust (combat_rules.json -> blast_dust, docs/design/weather.md 2.2 and 5, #939). Optional: not
// `present` = no burst raises dust (and the block adds nothing to the content hash). One weapons row per
// indirect he.weapons id (file order); the World resolves the ids to weapon indices. Seconds stay seconds.
struct BlastDustWeapon {
    std::string weapon; // he.weapons id with delivery indirect (the validator's cross-check)
    Scalar radiusM = 0, buildS = 0, lifeS = 0, fadeS = 0;
};
struct BlastDustRules {
    bool present = false;
    Scalar density = 0;                            // (0, 1]: a dust cloud's peak density (smoke's is 1)
    std::int32_t maxClouds = 0;                    // 1 to 256: dust clouds alive or waiting at once
    std::array<bool, kTerrainClassCount> noDust{}; // by TerrainClass: a burst on such a cell raises none
    std::vector<BlastDustWeapon> weapons;
};

// Vehicle damage by facing and subsystem (combat_rules.json -> vehicle_damage, docs/design/vehicles.md 8,
// #149). A hit's facing is an ArmourFacing (front, side, rear, top: the armour it strikes, and the order of
// the outcome rows). What a penetration does, in the fixed walk order of 8.4. Stored value; append only.
enum class VehicleOutcome : std::uint8_t {
    NoEffect = 0,
    Shaken = 1,
    Mobility = 2,
    Firepower = 3,
    KnockedOut = 4,
    BrewedUp = 5
};
inline constexpr std::size_t kVehicleOutcomeCount = 6;
inline constexpr std::size_t kArmourFacingCount = 4;

// cos(deg) by the Taylor series 1 - x^2/2! + ... + x^12/12! (vehicles.md 4.6): only + and *, so the same on
// every platform (std::cos is not). Accurate to better than 1e-6 for 0..90 degrees, the schema's range.
Scalar cosDegreesSeries(Scalar degrees);
// pi / 180 as a Scalar constant (vehicles.md 4.6): degrees in data to the radians the sim turns by.
inline constexpr Scalar kRadiansPerDegree = Scalar(3.14159265358979) / Scalar(180);

// Seconds stay seconds here; the World turns them into ticks. bail_survive is read since #400 (transport.md
// 8: the passengers of a dying carrier) and crew_units since #150 (8.6). Tables without the block (built by
// hand) keep the built armour step.
struct VehicleDamageRules {
    bool enabled = false; // the block was loaded
    // bail_survive by fate (8.6): the chance one man inside survives a knocked_out / brewed_up vehicle.
    Scalar bailSurviveKnockedOut = 0, bailSurviveBrewedUp = 0;
    Scalar frontHalfArcDeg = 0, rearHalfArcDeg = 0;
    Scalar cosF = 1, cosR = 1; // cosines of the two half arcs, computed once at load (8.2)
    std::int32_t penBand = 1;
    std::vector<std::string> topAttackWeapons; // weapons.csv ids; the World resolves them
    std::int32_t shakeMinDamage = 0;
    Scalar shakenDurationS = 0, shakenAccMult = 1, shakenCooldownMult = 1;
    // outcomes[facing][outcome]: percent weights, each row summing to 100 (validator).
    std::array<std::array<std::int32_t, kVehicleOutcomeCount>, kArmourFacingCount> outcomes{};
    // crew[class] > 0: the class is armoured (a key of vehicle_damage.crew, 8.1).
    std::array<std::int32_t, kUnitClassCount> crew{};
    // crew_units (8.6): faction id -> units.csv id of the squad a bailed-out crew becomes, in file order.
    // The World resolves the ids; a faction without a usable row has no crew squad (CrewBailed, count 0).
    std::vector<std::pair<std::string, std::string>> crewUnits;

    bool armoured(UnitClass c) const { return enabled && crew[static_cast<std::size_t>(c)] > 0; }
};

// Garrisoning buildings (combat_rules.json -> garrison, docs/design/buildings.md 2). Seconds stay seconds
// here; the World turns them into ticks. S1 (#225) reads floorHeightM, maxFloors, m2PerSoldier and
// maxCapacity (buildings.md 3); the rest is loaded, range-checked and hashed now and read by S2/S3.
struct GarrisonRules {
    Scalar floorHeightM = 0;
    std::int32_t maxFloors = 0;
    std::int32_t m2PerSoldier = 0;
    std::int32_t maxCapacity = 0;
    Scalar doorRadiusM = 0;
    Scalar doorIntervalS = 0;
    Scalar reslotS = 0;
    Scalar reslotHoldS = 0;
    Scalar elevatedSpotMult = 1;
    CoverEffect cover{};                                // the cover row of every garrisoned soldier (7.3)
    Scalar heExposureInside = 0, heExposureOutside = 0; // he_exposure (8)
};

// Building damage (combat_rules.json -> building_damage, docs/design/buildings.md 19; #295). States are a
// fixed enum: index = state number (19.1). Stored value; append only.
enum class BuildingDamageState : std::uint8_t {
    Intact = 0,
    Light = 1,
    Structural = 2,
    PartialCollapse = 3,
    Ruined = 4,
};
inline constexpr std::size_t kBuildingDamageStateCount = 5;

// One states[k] row (19.2). State 4 (ruined) has only minPct, collapseKill and collapseSupp; its other fields
// stay at these defaults and are never read.
struct BuildingStateRule {
    std::int32_t minPct = 0;
    std::int32_t floorsLost = 0;
    std::int32_t floorsCap = 0; // 0 = no cap (floors_cap absent)
    std::int32_t capacityPct = 100;
    Scalar collapseKill = 0;
    std::int32_t collapseSupp = 0;
    std::optional<CoverEffect> cover; // absent = garrison.cover
    std::optional<Scalar> heInside;   // absent = garrison.he_exposure.inside
};

struct BuildingDamageRules {
    std::int32_t pointsPerCellFloor = 0;
    // The points a weapon adds are destruction.matrix[weapon].building (destruction.md 3.2, #614).
    // Empty in tables built by hand without the block: buildings are then indestructible (as before #295).
    std::vector<BuildingStateRule> states;
    // ruin (19.7): the sight row is also CombatRules::features[Feature::Ruin]; movement multipliers by
    // Mobility.
    FeatureSight ruinSight{};
    std::array<Scalar, kMobilityCount> ruinMult{};

    bool enabled() const { return states.size() == kBuildingDamageStateCount; }
    const BuildingStateRule& state(std::size_t s) const { return states[s]; }
};

// Opponent commander AI (combat_rules.json -> ai, docs/design/opponent-ai.md 8). One level's numbers, read by
// simcore::Commander (commander.h), never by the World. Seconds stay seconds here; the Commander turns them
// into ticks. The two aggression curves are ai.aggression_curve, copied into every level at load so a
// Commander needs nothing else.
struct AiLevel {
    Scalar thinkS = 0, reactionS = 0, aggression = 0;
    std::int32_t homeGuardSquads = 0, holdersPerPoint = 0, reinforceSquads = 0, minSquadsEnemyPoint = 0;
    // Section 5.6 second wave (#347): behind or ahead on points, the group size that may go for an
    // enemy-owned point (1..10); ahead, the living men a rested spent line squad needs to rejoin the group (0
    // = never).
    std::int32_t secondWaveMinSquads = 0, pressSpentMinMen = 0;
    Scalar contactMemoryS = 0, freshS = 0, threatRadiusM = 0, retakeBonusM = 0, switchMarginM = 0;
    Scalar stageM = 0, flank = 0, frontageM = 0, slotSpacingM = 0, regroupS = 0, maxWaitS = 0;
    Scalar carefulWithinM = 0, vehicleStandoffM = 0, spentFrac = 0, restS = 0, smokeThrowM = 0;
    Scalar faceMinCos = 0, reissueM = 0;
    Scalar dischargerAtM = 0, dischargerBackM = 0; // section 7 vehicle dischargers (#300)
    // Section 5.6 stalemate (#361): from this match time on, level on points with a point still neutral is
    // stalemate (0 = never).
    Scalar stalemateAfterS = 0;
    // Infantry transport (transport.md 2, 12; #401): a line squad within ride_max_m of a carrier whose stage
    // goal is at least ride_min_m away rides (ride_max_m 0 = never); a pair not boarding after ride_wait_s is
    // released.
    Scalar rideMaxM = 0, rideMinM = 0, rideWaitS = 0;
    // Engineers (engineers.md 2.2, 11; #449): in an assault an engineer squad breaches a held building on
    // the target point when the nearest spotted soldier in it is within breach_max_m of the squad's centroid
    // (0 = the AI never breaches).
    Scalar breachMaxM = 0;
    // Garrisons (opponent-ai.md 5.7, #1061): the unit roles whose point holders go into a building (line
    // roles only; empty = never), rule 6's share of the windows toward the threat that must be on the point
    // (0..100), and the damage state from which a garrison leaves and a building is not chosen (1..4).
    std::vector<UnitRole> garrisonRoles;
    std::int32_t garrisonInCirclePct = 0, garrisonLeaveState = 0;
    std::array<Scalar, 2> assaultRatioCurve{}; // [at aggression 0, at aggression 1]
    std::array<Scalar, 2> threatCostCurve{};
    // arcs.md 8.5 (#1015): every Move to a Support team is careful. Not in the data: the rule always holds in
    // play; only a test turns it off, to pin a soak to the rules before it (T-AI-12). Hashed only when off.
    // Last, so no positional initialiser of the fields above moves (none exists today).
    bool supportCareful = true;
};

struct AiRules {
    std::string defaultLevel;
    std::vector<std::pair<std::string, AiLevel>> levels; // file order
    // The level called `name` (the default level for an empty name), or nullptr.
    const AiLevel* level(std::string_view name = {}) const;
};

// Infantry transport (combat_rules.json -> transport, docs/design/transport.md 2; #400). Seconds stay seconds
// here; the World turns them into ticks. `seats` keeps the file's order (unit id, passengers); the World
// resolves the ids (an unknown id is the validator's error and is ignored).
struct TransportRules {
    std::vector<std::pair<std::string, std::int32_t>> seats;
    Scalar rampOffsetM = 0, boardRadiusM = 0, rampMaxSpeedMps = 0, rampS = 0, intervalS = 0;
};

// Recon optics (combat_rules.json -> optics, docs/design/combat.md 2.6; #423): per-unit overrides of the
// class spot range (the observer's eye) and of posture.stationary (how visible the unit is when still).
// `units` keeps the file's order; the World resolves the ids to unit indices (checkOpticsUnits() reports an
// id that is not a ground unit; a World built from unchecked tables ignores such an entry). An absent
// stationaryPosture means posture.stationary, whatever that is.
struct OpticsUnit {
    std::string id;
    Scalar spotRangeM = 0;
    std::optional<Scalar> stationaryPosture;
};
struct OpticsRules {
    std::vector<OpticsUnit> units;
};

// Engineers' breaching charges (combat_rules.json -> breach, docs/design/engineers.md 2.1; #448). Seconds
// stay seconds here; the World turns them into ticks. `weapon` is the weapons.csv row that marks an engineer
// squad and gives the blast its damage, suppression and he_pen; the World resolves it (an id the weapons
// table does not have is the validator's error: breaching is then off). The block is optional: tables
// without it (built by hand, older data) have no engineer squads, no Breach order and hash as before.
struct BreachRules {
    bool enabled = false; // the block was loaded
    std::string weapon;
    std::int32_t charges = 0;
    Scalar reachM = 0, placeS = 0, fuseS = 0, giveUpS = 0, standoffM = 0;
    std::int32_t gapHalfCells = 0;
    Scalar innerM = 0, outerM = 0, suppRadiusM = 0, vehicleHitM = 0;
};

// Anti-tank missiles in flight (combat_rules.json -> missiles, docs/design/vehicles.md 10.5-10.6; #384).
// How a missile is steered. Stored value; append only.
enum class MissileGuidance : std::uint8_t {
    FireAndForget = 0, // the seeker flies on alone; lost in smoke with chance smoke_lost_ff
    Command = 1,       // the shooter steers it to impact: lost if he dies or loses the line
};

// One missiles.weapons row. `weapon` is a weapons.csv id; the World resolves it (an id the weapons table does
// not have is the validator's error and is ignored there).
struct MissileWeaponRule {
    std::string weapon;
    MissileGuidance guidance = MissileGuidance::FireAndForget;
    Scalar speedMps = 0;  // mean flight speed; above 0
    Scalar minRangeM = 0; // arming distance: no shot at a nearer target (a target exactly at it may be shot)
};

// The block is optional: tables without it (built by hand, older data) have no missiles, every weapon
// resolves at once and they hash as before. Seconds stay seconds here; the World turns them into ticks.
// warningClasses and warningReactS are loaded, range-checked and hashed now and read by #385 (10.6).
struct MissileRules {
    bool enabled = false;                   // the block was loaded
    std::vector<MissileWeaponRule> weapons; // file order
    Scalar smokeLostFf = 0;
    std::array<bool, kUnitClassCount> warningClasses{}; // by UnitClass
    Scalar warningReactS = 0;
};

// Destruction (combat_rules.json -> destruction, docs/design/destruction.md 3-8; #612). The classes are the
// matrix's columns, in the spec's order. Stored value; append only.
enum class DestructionClass : std::uint8_t {
    Vehicle = 0,
    Shed = 1,
    Pile = 2,
    Bales = 3,
    Fence = 4,
    Hedge = 5,
    Wall = 6,
    Forest = 7,
    Ground = 8,
    Building = 9,
    Tree = 10, // lone trees (destruction.md 10, #617): the matrix column and the trunk rows
};
inline constexpr std::size_t kDestructionClassCount = 11;
// The class of a polygon prop's type (Vehicle, Shed, Pile or Bales; anything else maps to Vehicle).
constexpr DestructionClass destructionClassOf(Feature f) {
    switch (f) {
    case Feature::Shed:
        return DestructionClass::Shed;
    case Feature::Pile:
        return DestructionClass::Pile;
    case Feature::Bales:
        return DestructionClass::Bales;
    default:
        return DestructionClass::Vehicle;
    }
}

// A state's row (a feature class: cover, concealment, opacity, peek, height; the forest: opacity_per_m
// instead of opacity and peek) and the movement multipliers by Mobility (<= 0 = impassable).
struct DestructionRow {
    FeatureSight sight;
    Scalar opacityPerM = 0; // forest only
    std::array<Scalar, kMobilityCount> mult{};
    Scalar heightM = 0;
};

// The ground's overlay (docs/design/destruction.md 6): combined with the terrain row of its cell.
struct DestructionOverlay {
    CoverClass cover = CoverClass::None;
    Scalar concealment = 0;
    std::array<Scalar, kMobilityCount> mult{};
};

struct DestructionState {
    std::string id;
    std::int32_t points =
        0;              // threshold P(t) >= points; 0 = no threshold (state 0, and states reached by rule)
    bool timed = false; // lasts_s / then: goes to `then` once lastsS seconds have passed
    Scalar lastsS = 0;
    std::int32_t then = -1; // state index, above this one
    bool gone = false;      // the cell reads its terrain alone (Feature::None)
    std::optional<DestructionRow> row;
    std::optional<DestructionOverlay> overlay;
    // The grid feature value of this row (destructionFeature(slot)), allocated by the loader for the rows of
    // the feature classes; -1 = none (state 0, a state without a row of its own, forest and ground rows).
    std::int32_t slot = -1;
};

struct DestructionClassRules {
    std::vector<DestructionState> states; // index = state; [0] is "as the map made it"
    std::int32_t flip = -1;               // state index a flipping impact gives (vehicle), or -1
    std::int32_t crush = -1;              // state index a crusher gives, or -1
    std::int32_t crushHalfCells = 0;      // fence, hedge, wall (5)
};

// The block is optional: tables without it (built by hand, older data) load, hash and play exactly as
// before. `enabled` = the block was loaded. Seconds stay seconds here; the World turns them into ticks.
struct DestructionRules {
    bool enabled = false;
    std::int32_t maxPoints = 0, flipPoints = 0, maxCellsDamaged = 0;
    std::array<bool, kMobilityCount> crushMobility{}; // by Mobility
    // splash_cells: weapon id -> k cells (3.3); file order.
    std::vector<std::pair<std::string, std::int32_t>> splash;
    // matrix: weapon id -> points per class (by DestructionClass); file order.
    std::vector<std::pair<std::string, std::array<std::int32_t, kDestructionClassCount>>> matrix;
    std::array<DestructionClassRules, kDestructionClassCount> classes;
    std::int32_t faceHoledPoints = 0, holedState = 0; // classes.building (8.2): read by #614
    // classes.tree (10, #617): the state indexes of `snapped` (the top half falls) and `felled` (the whole
    // tree falls); -1 when the class is absent (tables without it have no trees that fall).
    std::int32_t treeSnapped = -1, treeFelled = -1;
    std::int32_t slotsUsed = 0; // feature slots allocated

    const DestructionClassRules& cls(DestructionClass c) const {
        return classes[static_cast<std::size_t>(c)];
    }
};

// combat_rules.json -> destruction_v2 (#848, docs/design/destruction-v2.md 3). Optional: tables without it
// play as v1. Everything the sim issues of that page read is here; `ruts` is loaded, checked and hashed and
// read by the ruts issue (#854). Seconds stay seconds; the World turns them into ticks.
struct DestructionV2Rules {
    bool enabled = false;
    // section (5, 5.1, 5.2)
    std::int32_t sectionHoledPoints = 0, sectionBreachedPoints = 0, sectionHoledState = 0,
                 sectionBreachedState = 0;
    Scalar breachKill = 0;
    std::int32_t breachSupp = 0;
    Scalar breachDoorIntervalMult = 1;
    // roof (5, 7.1)
    std::int32_t roofHoledPoints = 0, roofOpenPoints = 0;
    Scalar roofIntactBurstMult = 1;
    // floors (6, 7.1)
    std::int32_t collapsePct = 0, collapseSupp = 0;
    Scalar betweenMult = 1, collapseKill = 0;
    // grenade (7.2)
    struct Grenade {
        std::string weapon;
        std::vector<UnitClass> carriers;
        std::int32_t perSquad = 0, maxFloor = 0;
        std::vector<Scalar> inWindow;
        Scalar minRangeM = 0, throwRangeM = 0, delayS = 0, cooldownS = 0, innerM = 0, outerM = 0,
               suppRadiusM = 0, roomExposure = 0, outOffsetM = 0;
    } grenade;
    // ram (8)
    struct Ram {
        std::vector<UnitClass> classes;
        std::int32_t maxWallCm = 0, points = 0, halfBays = 0, upperPct = 0;
        Scalar reachM = 0;
    } ram;
    // ground (9)
    struct Spill {
        std::int32_t cm = 0;
        CoverClass cover = CoverClass::None;
        Scalar concealment = 0, multFoot = 1, multWheeled = 1, multTracked = 1;
    };
    std::vector<std::pair<std::string, std::int32_t>> craterCm; // crater state id -> offset (cm); file order
    Spill spill;
    // ruts (10, Post-slice)
    struct RutState {
        std::string id;
        std::int32_t points = 0, cm = 0;
        Scalar multFoot = 1, multWheeled = 1, multTracked = 1;
    };
    std::int32_t rutPassWheeled = 0, rutPassTracked = 0, rutMaxCells = 0;
    std::vector<std::pair<std::string, std::int32_t>> rutTerrainPct; // terrain class id -> pct; file order
    std::int32_t wetnessDry = 0, wetnessWet = 0, wetnessFrozen = 0;
    std::vector<RutState> rutStates; // [0] is `none`
};

// data/constructions.json (docs/design/construction.md 3, #712): what each building wall is made of, as far
// as the rules go. The art keys of the file (materials, roofs, floors, openings, thickness, steps) are not
// read here. The file is optional: tables without it play exactly as before (5.5).
// The columns of a wall's points_pct, by weapon group (5.3): a struck bullet round, a struck shaped-charge
// round (a weapon of kind atgm), an HE impact, and the blast of breach.weapon. Stored order; append only.
enum class WallGroup : std::uint8_t { Bullet = 0, Shaped = 1, Blast = 2, Charge = 3 };
inline constexpr std::size_t kWallGroupCount = 4;
inline constexpr std::uint32_t kNoWall = UINT32_MAX; // 'no wall': no construction applies

struct WallRule {
    std::string id;
    bool hasSim = false; // the wall has a `sim` block; a wall a building reads must have one
    // #1036 (building-fire.md 4): materials[structure].burns (false without a `structure` key).
    bool burns = false;
    std::int32_t thicknessCm =
        0; // `thickness_cm` (0 = absent): the ram refuses a wall thicker than max_wall_cm
    Scalar blockChance = 0;
    std::int32_t stopsPen = 0;
    std::array<std::int32_t, kWallGroupCount>
        pointsPct{}; // by WallGroup; 100 = the matrix points as they are
};

// What a map building's `construction` key says (walls, upper_walls, upper_from_m), as written: ids, not
// yet checked against the table. The art keys are ignored.
struct MapConstruction {
    std::string walls;
    std::optional<std::string> upperWalls;
    std::optional<Scalar> upperFromM;
    // #1036 (building-fire.md 4): the roof and floors records, ids as written; absent = none (the schema
    // requires `roof` in a file; a key built in code may leave it out: no roof record, nothing of it burns).
    std::optional<std::string> roof;
    std::optional<std::string> floors;
    // Empty when the key was well formed. Otherwise the first thing wrong with it, as resolveConstruction's
    // error ("construction.upper_from_m: ..."): the map loader keeps a malformed key instead of dropping it,
    // so a World given the table refuses the map (resolveConstruction fails on it).
    std::string malformed;
};

// A building's construction resolved against the table: wall indices (into ConstructionRules::walls).
struct ConstructionSpec {
    std::uint32_t walls = 0;
    std::optional<std::uint32_t> upperWalls;
    Scalar upperFromM = 0; // the course change height; meaningful with upperWalls
    // #1036 (building-fire.md 4): indices into ConstructionRules::roofs / floors; nullopt = none.
    std::optional<std::uint32_t> roof;
    std::optional<std::uint32_t> floors;
    friend bool operator==(const ConstructionSpec&, const ConstructionSpec&) = default;
};

// #1036 (building-fire.md 4): a roofs or floors record as the fire rules read it: whether its `structure`
// material burns (false without a `structure` key). Its art keys are not read.
struct PartRule {
    std::string id;
    bool burns = false;
};

// What of a building burns (building-fire.md 4), derived at load from its construction. Stored value (the
// read API's 0..3 and the index + 1 of BuildingFireRules::classes); append only.
enum class FireClass : std::uint8_t { None = 0, Shell = 1, Upper = 2, Whole = 3 };
inline constexpr std::size_t kFireClassCount = 3; // the classes with a row: Shell, Upper, Whole

struct ConstructionRules {
    Scalar aimHeightM = 1;               // the height above his floor at which a garrisoned man fires (5.1)
    std::vector<WallRule> walls;         // file order
    std::vector<PartRule> roofs, floors; // #1036: file order
    std::vector<std::pair<std::string, ConstructionSpec>> defaults; // by building kind; file order

    std::optional<std::uint32_t> wallIndex(std::string_view id) const;
    std::optional<std::uint32_t> roofIndex(std::string_view id) const;
    std::optional<std::uint32_t> floorIndex(std::string_view id) const;
    const ConstructionSpec* defaultFor(std::string_view kind) const;
    // 5.1 wallAt(b, h): the course of `spec` at height h m above the ground (the wall's index).
    static std::uint32_t wallAt(const ConstructionSpec& spec, Scalar heightM) {
        return spec.upperWalls && heightM >= spec.upperFromM ? *spec.upperWalls : spec.walls;
    }
    // building-fire.md 4, the first that holds: whole (the structure wall's structure burns), upper
    // (upper_walls whose structure burns), shell (the roof's structure burns, or the floors'), else none.
    // Coverings and skins are never read.
    FireClass fireClass(const ConstructionSpec& spec) const;
};

// Resolves one building: its map key (nullptr = absent: defaults[kind]) against `rules`. On failure returns
// false and sets `error` to "<key>: <message>" (the key as it is in the map file's construction object, e.g.
// "construction.walls", or "construction" for a kind missing from defaults); callers prefix the file and
// building. 5.5: an unknown wall, a wall without `sim`, upper_walls without upper_from_m, a kind with no
// defaults entry.
bool resolveConstruction(const ConstructionRules& rules, std::string_view kind, const MapConstruction* key,
                         ConstructionSpec& out, std::string& error);

// Fire at men (combat_rules.json -> man_target, combat.md 3.6; #816). A direct shot by a weapon whose kind
// has a half_m (above 0), at a target whose class uses cover, has its hit chance divided by 1 + (d /
// half_m)^2 and multiplied by the posture factor. The block is optional: tables without it (built by hand,
// older data) have `enabled` false, no factor, and hash as before.
struct ManTargetRules {
    bool enabled = false;
    std::array<Scalar, 6> halfM{}; // by WeaponKind; 0 = the kind is not listed (not a shot at a man)
    Scalar moving = 1;
    Scalar stationary = 1;
    Scalar pinned = 1;
};

// Height in line of sight (combat_rules.json -> height_sight, docs/design/height-sight.md 2.1; #1323). The
// map's relief blocks a ray from one sight height to another. The block is optional: tables without it, or
// with `enabled` false, have no relief test anywhere and hash as before (height-sight.md 4).
struct VehicleSightHeight {
    Scalar sightM = 0; // the vehicle's sights: its eye, and the point an observer must see
    Scalar hullM = 0;  // top of the hull (hull-down, height-sight.md 6; World::hullHeight(), #1324)
};
struct HeightSightRules {
    bool enabled = false;                            // the block was loaded and its `enabled` is true
    Scalar standingM = 0, crouchedM = 0, proneM = 0; // stance_m
    std::array<VehicleSightHeight, kUnitClassCount> classM{}; // by UnitClass; ground vehicle classes only
    Scalar aimPointM = 0;                                     // the observed check's aim point (2.4)
    Scalar hullDownHitMult = 1;                               // hull_down.hit_mult (6; World::fire, #1324)
};

// combat_rules.json -> drills (#820, drills.md 2; loaded by #836). Every sub-block is parsed, validated and
// hashed once, though only `react` is read so far. `enabled` = the block was loaded; without it every drill
// is off.
struct DrillRules {
    bool enabled = false;
    Scalar reactFreshS = 0, reactPauseS = 0;                  // react (3): pause_s 0 turns it off
    Scalar boundLengthM = 0, boundThreatS = 0, boundMaxS = 0; // bound (4): length_m 0 turns it off
    std::int32_t boundMinMen = 0;
    Scalar screenAheadM = 0, screenFarM = 0, screenOffsetM = 0; // screen (5)
    Scalar casWoundedShare = 0, casCrawlMps = 0;                // casualty (6): wounded_share 0 turns it off
    std::int32_t casCrawlRadiusCells = 0;
    Scalar casDragQuietS = 0, casDragReachM = 0;
    std::int32_t casDragRadiusCells = 0;
    Scalar casDragMps = 0;
    std::int32_t casMinFighters = 0;
};

// combat_rules.json -> casevac (#1248, crossing.md 5; loaded by #1256). Optional: absent = no squad ever
// carries (SetCarry is still stored). Deliberately not in DataTables::contentHash(): the block shipped before
// the sim read it, and only a squad with carry on (never the AI) reads it, so the World hashes the three
// numbers itself while any squad has carry on (World::stateHash), and every reference hash holds.
struct CasevacRules {
    bool enabled = false; // the block was loaded
    Scalar carryMps = 0;  // a bearer's speed with his man; his squad's leader walks no faster (5.4)
    Scalar pickupS = 0;   // standing still to lift him (5.3)
    Scalar reachM = 0;    // farthest a bearer goes to fetch a wounded man of his squad (5.3)
};

// combat_rules.json -> arcs (#912, arcs.md 2; loaded by #928). The block is optional: absent = nothing is
// directed and every unit fires all round as before. Rows are in file order and keyed by id; the World
// resolves unit ids to unit indexes. Cosines are computed once at load by cosDegreesSeries() (never std::cos,
// ADR-0003): for a half-angle above 90 degrees it is -cosDegreesSeries(180 - half). Only the turrets are read
// by the World so far (S-ARC-1); the teams and mortars are parsed, validated and hashed now, so the data hash
// moves once, and are read by S-ARC-2 (#929).
struct TurretArc {
    std::string unit;
    Scalar traverseDegs = 0;
    Scalar stepRad =
        0; // traverse_degs x kRadiansPerDegree x kTickSeconds (0.05): radians a tick (arcs.md 4.1 step 2)
};
struct TeamArc {
    std::string unit;
    std::vector<std::string> weapons; // weapons.csv ids of the directed weapons
    Scalar arcDeg = 0;
    Scalar cosHalfArc = 0; // cos(arc_deg / 2); -1 for 360
    Scalar setupS = 0;
    Scalar teardownS = 0;
};
struct MortarArc {
    std::string weapon;
    Scalar layHalfDeg = 0;
    Scalar cosLayHalf = 0; // cos(lay_half_deg)
};
struct ArcRules {
    bool enabled = false; // the block was loaded
    std::vector<TurretArc> turrets;
    std::vector<TeamArc> teams;
    std::vector<MortarArc> mortars;
    Scalar aiRefaceS = 0;

    const TurretArc* turret(std::string_view unit) const {
        for (const TurretArc& t : turrets)
            if (t.unit == unit) return &t;
        return nullptr;
    }
    const TeamArc* team(std::string_view unit) const {
        for (const TeamArc& t : teams)
            if (t.unit == unit) return &t;
        return nullptr;
    }
};

// Building fire (combat_rules.json -> building_fire, docs/design/building-fire.md 3; #1036). One row per fire
// class with a row (Shell, Upper, Whole: index = FireClass - 1). Seconds stay seconds here (whole numbers by
// the schema); the World turns them into ticks. The block is optional: without it, or without
// constructions.json, no building ever burns and tables and worlds hash as before (building-fire.md 15).
struct FireClassRule {
    std::int32_t ignitePoints = 0;                     // F(b) at or above which the building catches (5)
    std::int32_t untenableS = 0, fallS = 0, burnS = 0; // ages at which stages 2, 3 and 4 begin (6)
    std::int32_t burntState = 0;                       // the building_damage state the fall raises D to (8)
    Scalar spreadM = 0; // a building of this class catches when a building within this gap falls (10)
};
struct BuildingFireRules {
    bool enabled = false; // the block was loaded
    std::array<FireClassRule, kFireClassCount> classes{};
    std::int32_t smokeMarginM = 0, smokeBuildS = 0, smokeFadeS = 0; // the fire cloud (9)
    // c is Shell, Upper or Whole (None has no row).
    const FireClassRule& cls(FireClass c) const { return classes[static_cast<std::size_t>(c) - 1]; }
};

// Vehicle wrecks (combat_rules.json -> hulks, docs/design/wrecks.md 10; #1335). The block is optional:
// absent, `present` and `enabled` are false and nothing is placed, and tables hash as before. Seconds stay
// seconds here (whole numbers by the schema); the World turns them into ticks.
struct HulkFootprint {
    Scalar lengthM = 0, widthM = 0; // 3.1; hulkFootprint() halves them
};
struct HulkRules {
    bool present = false;     // the block was loaded (its numbers join the content hash)
    bool enabled = false;     // its `enabled`: false = no hulk is ever placed
    bool immobilised = false; // 2 item 2: an immobilised live vehicle lays a cold hulk too
    // footprint_m by UnitClass: set for the six ground vehicle classes (mbt, ifv, apc, truck, artillery, aa).
    std::array<HulkFootprint, kUnitClassCount> footprint{};
    // 4.2: the armour column of the hulk's unit that stops a struck round (with cover.heavy.block_pen as the
    // floor); nullopt = `none`, the heavy row's block_pen alone.
    std::optional<ArmourFacing> stopArmour;
    std::int32_t burnS = 0;     // 5.2
    std::int32_t heatCells = 0; // 5.4
    // 5.1: burning.row. Its sight row is also CombatRules::features[Feature::BurningHulk] and its movement
    // multipliers DataTables::terrain.featureMultiplier[Feature::BurningHulk] (both set at load).
    FeatureSight burningSight{};
    std::array<Scalar, kMobilityCount> burningMult{};
    std::int32_t smokeRadiusM = 0, smokeBuildS = 0, smokeFadeS = 0; // 5.3
    const HulkFootprint& footprintOf(UnitClass c) const { return footprint[static_cast<std::size_t>(c)]; }
};

// Using the cover around you (combat_rules.json -> cover_use, docs/design/formations.md 14.5; #1364). The
// block is optional: absent, `present` is false, all of section 14 is off and tables hash as before. The
// whole block is loaded, checked and hashed now, so the data hash moves once; only the route keys are read so
// far (path.h), the dash keys and run_to_cover are for S-DASH (#1365).
struct CoverUseRules {
    bool present = false;
    std::int32_t openPenaltyPct = 0; // route (14.2): 0 = the shortest way for everyone
    std::int32_t nearCells = 0;
    std::int32_t dashRadiusCells = 0; // dash (14.3): 0 = off
    std::int32_t dashBlockCells = 0;
    std::int32_t dashGainMen = 0;
    Scalar dashLightValue = 0;
    Scalar dashMetresPerMan = 0;
    Scalar dashForwardM = 0, dashBackM = 0, dashStandoffM = 0;
    Scalar dashSettleS = 0;
    bool runToCover = false; // 14.4
};

struct CombatRules {
    // los
    std::int32_t peekCells = 0;
    std::int32_t coverReachCells = 0;
    // spotting
    std::uint32_t spotEveryTicks = 1;
    Scalar memoryS = 0;
    Scalar fireRevealS = 0;
    // posture multipliers on the target's signature
    Scalar postureFiring = 0;
    Scalar postureMoving = 0;
    Scalar postureStationary = 0;
    Scalar posturePinned = 0;
    ManTargetRules manTarget;                               // #816 (combat.md 3.6); not enabled = no factors
    HeightSightRules heightSight;                           // #1323 (height-sight.md 2.1); not enabled = 2D
    std::array<CoverEffect, kCoverClassCount> cover{};      // by CoverClass
    std::array<TerrainSight, kTerrainClassCount> terrain{}; // by TerrainClass
    // By Feature; [None] stays all zero. The slots from kFeatureCount on are destruction rows (#612), set by
    // the destruction loader; the data hash covers the first kFeatureCount, as before, but for BurningHulk
    // (#1335: hashed with the hulks block, as the slots are with the destruction block).
    std::array<FeatureSight, kGridFeatureCount> features{};
    // destructionLow[slot]: the slot's feature is low like its class (isLowFeature, buildings.md 7.2).
    std::array<bool, kDestructionFeatureSlots> destructionLow{};
    std::array<ClassSight, kUnitClassCount> classes{}; // by UnitClass
    SuppressionRules suppression{};
    std::array<PaceRule, kMovePaceCount> paces{}; // by MovePace (orders, #118)
    Scalar walkMps = 0;                           // orders.walk_mps (#822): infantry walk at the normal pace
    Scalar returnFireS = 0;                       // orders.return_fire_s (#119, orders.md 4.1 rule 4)
    // take_cover (#173, formations.md 11): Chebyshev search radius in cells around a halting soldier (0 =
    // off), and how far ahead of the centroid along the heading the threat is guessed when none is known.
    std::int32_t takeCoverRadiusCells = 0;
    Scalar takeCoverGuessAheadM = 0;
    // take_cover.under_fire_* (#823, formations.md 13.4): radius in cells of a halted squad's search when
    // shot at (0 = off, whatever radius_cells is), and the seconds between two such searches by one squad.
    std::int32_t takeCoverUnderFireRadiusCells = 0;
    Scalar takeCoverUnderFireGapS = 0;
    VehicleDamageRules vehicleDamage;   // #149 (vehicles.md 8)
    HeRules he;                         // #186 (indirect-fire.md 2)
    SmokeRules smoke;                   // #195, #196 (combat.md 6)
    WeatherRules weather;               // #938 (weather.md 2.1); empty = no presets
    BlastDustRules blastDust;           // #939 (weather.md 2.2); not present = no burst raises dust
    DrillRules drills;                  // #820, #836 (drills.md 2); not enabled = every drill off
    CasevacRules casevac;               // #1256 (crossing.md 5); not enabled = nobody carries
    ArcRules arcs;                      // #928 (arcs.md 2); not enabled = no unit is directed
    GarrisonRules garrison;             // #225 (buildings.md 2)
    BuildingDamageRules buildingDamage; // #295 (buildings.md 19)
    TransportRules transport;           // #400 (transport.md 2)
    OpticsRules optics;                 // #423 (combat.md 2.6); empty = every unit uses its class values
    BreachRules breach;                 // #448 (engineers.md 2.1); not enabled = no breaching
    MissileRules missiles;              // #384 (vehicles.md 10.5); not enabled = every weapon is instant
    DestructionRules destruction;       // #612 (destruction.md 3); not enabled = nothing wears
    DestructionV2Rules destructionV2;   // #848 (destruction-v2.md 3); not enabled = destruction v1 exactly
    BuildingFireRules buildingFire;     // #1036 (building-fire.md 3); not enabled = no building burns
    HulkRules hulks;                    // #1335 (wrecks.md 10); not enabled = no hulk is ever placed
    CoverUseRules coverUse;             // #1364 (formations.md 14.5); not present = shortest routes
    // #207 (opponent-ai.md 8). Deliberately not in DataTables::contentHash(): the World never reads it, and
    // replays carry the AI's commands, not its settings. Commander::stateHash() covers the level's numbers.
    AiRules ai;

    const PaceRule& pace(MovePace p) const { return paces[static_cast<std::size_t>(p)]; }
    const ClassSight& classSight(UnitClass c) const { return classes[static_cast<std::size_t>(c)]; }
    const TerrainSight& terrainSight(TerrainClass t) const { return terrain[static_cast<std::size_t>(t)]; }
    const FeatureSight& featureSight(Feature f) const { return features[static_cast<std::size_t>(f)]; }
    // buildings.md 7.2: the features an elevated soldier sees over, a destruction slot by its class.
    bool lowFeature(Feature f) const;
};

// formations.csv (#104, docs/design/formations.md 2-5): slot spacing and follower pacing of one formation
// shape, as the file gives them (degrees stay degrees; the World converts them once).
struct FormationRow {
    Scalar sideSpacingM = 0; // sideways per rank (line, wedge); 0 for column
    Scalar backSpacingM = 0; // behind the leader per rank (wedge) or per file position (column); 0 for line
    Scalar leadS = 0;        // slots sit around where the leader will be this many seconds ahead
    Scalar paceBandM = 0;    // further behind the slot than this: hurry
    Scalar hurryFactor = 1;
    Scalar easeFactor = 1;   // ahead of the slot: ease off
    Scalar turnRateDegS = 0; // a moving formation's heading turns at most this fast (#411, #417)
    Scalar reslotDeg = 0;    // a move order turning the squad more than this re-assigns slots (#420)
    // formations.md 13.2 (#821). The defaults (8 = the largest rank, 0 = no jitter) are the pre-#821 shape,
    // so a hand-built table that sets neither keeps ruled lines and the full wedge.
    std::uint32_t wideRanks = 8; // wedge: ranks beyond this trail straight behind the outermost man
    Scalar jitterM = 0;          // per-man slot offset, each axis within +/- this many metres
};
inline constexpr std::size_t kFormationCount = 4; // Formation values, Auto included
// formations.md 4.3 (#105): a follower's speed factor from `behind`, metres behind its slot along the heading
// (negative = ahead). Continuous: 1 at the slot, rising to hurry_factor one pace band behind, falling to
// ease_factor one band ahead, saturating beyond, so a straggler closes the last metres instead of stopping at
// the band edge.
inline Scalar formationPaceFactor(const FormationRow& row, Scalar behind) {
    if (row.paceBandM <= Scalar(0))
        return Scalar(1); // the loader rejects a band of 0 or less; no divide by it here
    if (behind >= Scalar(0)) {
        const Scalar t = std::min(behind / row.paceBandM, Scalar(1));
        return Scalar(1) + t * (row.hurryFactor - Scalar(1));
    }
    const Scalar t = std::min(-behind / row.paceBandM, Scalar(1));
    return Scalar(1) - t * (Scalar(1) - row.easeFactor);
}

// The index of a formation's numbers in a per-Formation array. Auto has no numbers of its own and resolves
// to Wedge, and so does a value outside the enum (a Move command carries the byte unchecked, and the slot
// layout has always treated such a value as a wedge), so the result is always a valid index.
inline std::size_t formationIndex(Formation f) {
    const auto i = static_cast<std::size_t>(f);
    return i == 0 || i >= kFormationCount ? static_cast<std::size_t>(Formation::Wedge) : i;
}

// One row per Formation value, by formationIndex() (the Auto entry is unused).
struct FormationTable {
    std::array<FormationRow, kFormationCount> rows{};
    const FormationRow& row(Formation f) const { return rows[formationIndex(f)]; }
    FormationRow& row(Formation f) { return rows[formationIndex(f)]; }
};

struct DataTables {
    std::vector<WeaponDef> weapons;
    std::vector<UnitDef> units;
    // From terrain.csv + features.csv + mobility.csv; feeds GameplayGrid::rebuildCosts (#20, #90). Every
    // terrain class, feature and mobility class must have exactly one row, so there are no hard-coded
    // defaults (tables built by hand without features.csv keep feature multipliers of 1).
    TerrainRules terrain;
    // mobility.csv's chassis columns by Mobility (vehicles.md 2.1, #97), converted once at load: turnRate in
    // rad/s, pivotCos = cos(pivot_angle_deg) by cosDegreesSeries() for the tracked row, maxLateralAccel and
    // manoeuvreSpeed as read (#98, #162). maxSpeed is 0 here: the World sets it per unit. The foot row is all
    // zeros (nobody drives it). Tables built by hand without mobility.csv have no usable chassis, and
    // worldConfigError() refuses them once a unit drives.
    std::array<ChassisParams, kMobilityCount> chassis{};
    // features.csv height_m: how tall Unreal draws each feature (map buildings carry their own height).
    // Presentation only: no rule reads it, so it is not in contentHash(). [Feature::None] is 0.
    std::array<Scalar, kFeatureCount> featureHeightM{};
    // From combat_rules.json (#83). loadDataDirectory() always fills it. Tables built by hand without it
    // fight by the v0 rules of #12: no spotting, no line of sight (everyone is visible).
    std::optional<CombatRules> combat;
    // From formations.csv (#104). loadDataDirectory() always fills it. Tables built by hand, or no data at
    // all, need WorldConfig::formations instead: a World refuses a config with neither (#469).
    std::optional<FormationTable> formations;
    // From constructions.json (#712, construction.md 3). Optional: loadDataDirectory() fills it when the file
    // exists. Absent = every building plays as before (5.5).
    std::optional<ConstructionRules> constructions;

    std::optional<std::uint32_t> weaponIndex(std::string_view id) const;
    std::optional<std::uint32_t> unitIndex(std::string_view id) const;

    // Fingerprint of every value the sim reads (ids and stats; not display
    // names). Record it with replays so a replay is only trusted against the
    // data it was recorded with, while renaming a unit keeps replays valid.
    std::uint64_t contentHash() const;
};

struct DataLoadResult {
    DataTables tables;
    // "file:line: message" entries, same shape as tools/data/validate.py.
    std::vector<std::string> errors;
    bool ok() const { return errors.empty(); }
};

// Parse from text. `fileLabel` only prefixes error messages.
// Weapons must be parsed first: units resolve weapon ids against them.
void parseWeaponsCsv(std::string_view text, std::string_view fileLabel, DataLoadResult& out);
void parseUnitsCsv(std::string_view text, std::string_view fileLabel, DataLoadResult& out);
void parseTerrainCsv(std::string_view text, std::string_view fileLabel, DataLoadResult& out);
void parseMobilityCsv(std::string_view text, std::string_view fileLabel, DataLoadResult& out);
// features.csv (docs/design/maps.md 4): movement multiplier per mobility class and drawn height per feature.
void parseFeaturesCsv(std::string_view text, std::string_view fileLabel, DataLoadResult& out);
// Reads the los, spotting, posture, cover, terrain, features, unit_classes, suppression, orders, take_cover,
// he, smoke, garrison and ai sections into
// out.tables.combat (the orders section is read by the orders issues). Checks structure, types and that every
// terrain class, feature and unit class has an entry; ranges are tools/data/validate.py's job (#82). Sets
// nothing on error.
void parseCombatRulesJson(std::string_view text, std::string_view fileLabel, DataLoadResult& out);
// props.json (#274, docs/design/props.md 1): exactly the keys version, doc, max_cells and props, and props
// exactly vehicle, shed, pile, bales and fence (each with exactly the schema's ten keys and its own shape).
// Fills the prop rows of the same tables as features.csv (terrain.featureMultiplier, featureHeightM) and
// combat_rules.json -> features (combat->features), plus terrain.propMaxCells. Combat rules must be parsed
// first (parseCombatRulesJson replaces the whole feature table): without them it is an error. Sets nothing
// on error.
void parsePropsJson(std::string_view text, std::string_view fileLabel, DataLoadResult& out);
// formations.csv (#104, formations.md 2-5): exactly the schema's nine columns and exactly one row for each
// of line, wedge and column. The schema's ranges and per-shape rules are checked here too (the World
// divides nothing by them, but a zero band or a zero turn rate would freeze a squad). Sets
// DataTables::formations only when the whole file is good.
void parseFormationsCsv(std::string_view text, std::string_view fileLabel, DataLoadResult& out);

// combat.md 2.8 T-OPT-5: the cross-file check of combat_rules.json -> optics.units, run once units.csv and
// combat_rules.json are both parsed (loadDataDirectory does). Every key must be a units.csv id whose class
// is not air (drone, helicopter: outside ground spotting); each offender adds an error. `fileLabel` is the
// combat rules file's label. Nothing to check, and no error, without combat rules.
void checkOpticsUnits(std::string_view fileLabel, DataLoadResult& out);
// destruction.md 3.2 (#612): once weapons.csv and combat_rules.json are loaded, every weapon that is not
// surface-to-air has a matrix row and every matrix row is a weapon. loadDataDirectory() runs it.
void checkDestructionMatrix(std::string_view fileLabel, DataLoadResult& out);
// destruction_v2 (#848): the checks that need other tables (grenade weapon kind, ram classes, crater states,
// rut terrain classes). Run by loadDataDirectory; exposed for tests.
void checkDestructionV2(std::string_view fileLabel, DataLoadResult& out);
// constructions.json (construction.md 3, #712): aim_height_m, each wall's `sim` block (block_chance,
// stops_pen, points_pct.{bullet, shaped, blast, charge}) and `defaults` by building kind. A wall without
// `sim` is kept (hasSim false); a default must name a wall with one, and upper_walls comes with
// upper_from_m. #1036 (building-fire.md 4): each material's optional `burns`; the roofs and floors records;
// a wall's, roof's or floor's `structure`, which when given must be a material (it burns when that material
// does; no structure: it does not burn); and a default's roof and floors ids. Everything else (the art keys)
// is not read. Sets DataTables::constructions only when the whole file is good.
void parseConstructionsJson(std::string_view text, std::string_view fileLabel, DataLoadResult& out);

// Enum spellings used by the data and map files ("open", "road", ...; "hedge", "wall", ..., "vehicle",
// "fence"). nullopt if unknown. Feature::None has no spelling.
std::optional<TerrainClass> terrainClassFromName(std::string_view name);
std::optional<Feature> featureFromName(std::string_view name);

// Load weapons.csv, units.csv, terrain.csv, features.csv, mobility.csv, formations.csv, combat_rules.json
// and props.json (after combat_rules.json, whose feature table it extends) from a data directory. Maps
// (data/maps/) are loaded separately: map.h.
DataLoadResult loadDataDirectory(const std::filesystem::path& dir);

} // namespace simcore
