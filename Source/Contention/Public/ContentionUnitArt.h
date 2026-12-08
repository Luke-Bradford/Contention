#pragma once

#include "CoreMinimal.h"

// Where the unit models live (#360). tools/unreal/setup_units.py builds them under /Game/Units from the FBX files the
// Blender scripts (tools/unreal/soldier_meshes.py, vehicle_meshes.py) write; the battle view loads them by these names
// and falls back to the template mannequins and grey boxes when one is missing (a fresh clone has no Content/).
// Presentation only: nothing here feeds the sim (CLAUDE.md rule 3).
namespace ContentionUnitArt
{
// Soldier variants per faction the battle view looks for (_0, _1, ...; it stops at the first missing one).
inline constexpr int32 MaxSoldierVariants = 4;
// The animations setup_units.py retargets to every soldier skeleton (A_<name> in its Anims folder).
inline constexpr const TCHAR* IdleAnim = TEXT("Idle");
inline constexpr const TCHAR* WalkAnim = TEXT("Walk");
inline constexpr int32 DeathAnimCount = 5; // Death0..Death4
// The hull mesh's socket the turret hangs on (setup_units.py adds it from vehicle_meshes.py's turret ring).
inline const FName TurretSocket(TEXT("Turret"));
// The skeleton bone the rifle hangs on. The rifle FBX has its firing-hand grip at the origin and its muzzle along +X
// (soldier_meshes.py); its place in the bone's frame is GRifleInHand in ContentionBattleView.cpp.
inline const FName RifleBone(TEXT("hand_r"));

// A data id made safe for an asset name: lower-case letters, digits and '_' kept, anything else dropped. Unit and
// faction ids come from data/*.csv (trusted, but they end up in a package path).
CONTENTION_API FString AssetId(const FString& Id);
// Object paths ("/Game/Units/...Name.Name"); empty if the id has nothing usable in it.
CONTENTION_API FString SoldierMeshPath(const FString& Faction, int32 Variant);
CONTENTION_API FString SoldierAnimPath(const FString& Faction, int32 Variant, const FString& Anim);
CONTENTION_API FString RiflePath(const FString& Faction);
CONTENTION_API FString SoldierMaterialPath(const FString& Faction);
// The side-tint overlay every model soldier wears (#380): side colour faded in with distance (setup_units.py).
inline constexpr const TCHAR* SoldierSideTintPath = TEXT("/Game/Units/Materials/M_SoldierSideTint.M_SoldierSideTint");
// Part is "Hull" or "Turret".
CONTENTION_API FString VehiclePartPath(const FString& UnitId, const TCHAR* Part);

// The turret's yaw (world degrees) this frame: toward the target if there is one, else back over the hull's front,
// turning at most MaxDegrees from Current.
CONTENTION_API float TurretYaw(float Current, float HullYaw, TOptional<float> TargetYaw, float MaxDegrees);
} // namespace ContentionUnitArt
