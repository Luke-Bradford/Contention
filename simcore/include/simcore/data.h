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

#include <array>
#include <cstdint>
#include <filesystem>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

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
    FireSupport
};

// Armour facings, used as indices: unit.armour[ArmourFront].
enum ArmourFacing : std::uint8_t { ArmourFront = 0, ArmourSide = 1, ArmourRear = 2, ArmourTop = 3 };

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
    std::array<std::int32_t, 4> armour{}; // indexed by ArmourFacing
    std::vector<std::uint32_t> weapons;   // indices into DataTables::weapons; empty = unarmed (UAV, EW, supply)
    std::int32_t cost = 0;
    std::string referenceClass; // generic real-world class; documentation only
};

struct DataTables {
    std::vector<WeaponDef> weapons;
    std::vector<UnitDef> units;
    // From terrain.csv + mobility.csv; feeds GameplayGrid::rebuildCosts (#20). Every terrain class and
    // mobility class must have exactly one row, so there are no hard-coded defaults.
    TerrainRules terrain;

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

// Load weapons.csv, units.csv, terrain.csv and mobility.csv from a data directory.
DataLoadResult loadDataDirectory(const std::filesystem::path& dir);

} // namespace simcore
