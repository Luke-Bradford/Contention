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

// M_Vehicle's per-vehicle parameters (#379, setup_units.py build_vehicle_master): metres driven (turns the wheels and
// runs the track links), the gun's pitch in degrees (up positive), and the burnt-out wreck state 0..1.
inline const FName VehicleDistParam(TEXT("Dist"));
inline const FName VehicleGunPitchParam(TEXT("GunPitch"));
inline const FName VehicleBurntParam(TEXT("Burnt"));
// The gun's elevation limits (degrees) and the pitch toward a target `Rise` metres above (negative: below) the gun
// at `Range` metres; Range <= 0 gives 0.
inline constexpr float MinGunPitch = -8.f;
inline constexpr float MaxGunPitch = 18.f;
CONTENTION_API float GunPitchToward(float Rise, float Range);
// The pitch this frame, moving at most MaxDegrees from Current toward Target (or back to level without a target).
CONTENTION_API float GunPitch(float Current, TOptional<float> Target, float MaxDegrees);

// How a destroyed vehicle's turret sits (#379): knocked off true on its ring, gun drooped. Varies by Seed (the
// soldier index: cosmetic only, nothing random), the same every run.
struct FWreckPose
{
	float Pitch = 0.f;  // degrees, turret tilt nose up (+) or down (-)
	float Roll = 0.f;   // degrees
	float Yaw = 0.f;    // degrees, turned off the turret's last bearing
	float LiftCm = 0.f; // lifted off the ring
	float GunPitch = 0.f; // degrees, the gun drooped (negative)
};
CONTENTION_API FWreckPose WreckPose(uint32 Seed);
} // namespace ContentionUnitArt
