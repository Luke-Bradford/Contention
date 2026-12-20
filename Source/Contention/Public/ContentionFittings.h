#pragma once

#include "CoreMinimal.h"
#include "ContentionUnitArt.h"

// Codex's Ardent916 close-camera fittings (#1175, #1167; tools/art/court/BREW.md "Ardent at close range"): optional detail
// meshes (tow cables, skirts, sights, stowage) drawn on the ADC tank's hull and turret, one per part. Presentation only: the
// hit surfaces, aim and muzzle sockets stay the hull's and turret's own (BREW.md), and nothing in the sim reads them (rule 3).
//
// Frames: a fitting is in the kit frame (faces +Y, like the wreck kits; the pack's local_yaw_deg is -90). Its parent is the part
// it was fitted on: the run-13 hull or turret the battle draws alive (faces +X; the turret's origin on its ring, on the hull's
// Turret socket), or a Wreck13 piece cut from the same bodies (kit frame; a top's ring on its own Turret socket). BREW.md: "Each
// part follows its own parent at local zero with a local yaw of -90 degrees ... On the detached Wreck13 mesh use the Turret
// socket position and its component axes instead, with no yaw correction."
namespace ContentionFittings
{
enum class EPart : uint8
{
	Hull,
	Turret,
	Count
};
inline constexpr int32 PartCount = static_cast<int32>(EPart::Count);
// fittings.json's attach value for the part ("Hull", "Turret").
CONTENTION_API const TCHAR* PartName(EPart Part);
// tools/unreal/setup_ardent_fittings.py's folder and names: SM_<unit>_Fitting_<part> and M_VehicleFittings. Empty for an
// unusable unit id (ContentionUnitArt::AssetId).
inline const TCHAR* const Folder = TEXT("/Game/Units/Vehicles/Combat/Fittings");
CONTENTION_API FString MeshPath(const FString& UnitId, EPart Part);
CONTENTION_API FString MaterialPath();
// The pack's local_yaw_deg: on a parent that faces +X a fitting is turned this much (the kit yaw).
inline constexpr float LocalYawDeg = ContentionUnitArt::WreckKitYawDeg;

// The run-13 state the parent mesh was cut from. Intact: SM_<unit>_Hull / _Turret, Wreck13 burnt / seated. Damaged (the
// immobilised look): _Hull_Damaged / _Turret_Damaged, Wreck13 disabled / disabled_seated: lowered, rolled and nodded, the turret
// turned on its ring. The brewed-up turret_off body carries no hull fitting (below) and its detached top is unturned, so it is
// Intact for the turret.
enum class EPose : uint8
{
	Intact,
	Damaged
};
// The ADC tank's turret ring (cm, battle hull frame), which the damaged turret turns about: the run-13 generator's mbt ring, and
// the Turret socket of SM_adc_mbt_Hull and SM_adc_mbt_Hull_Damaged (Contention.Units.Fittings checks both sockets when the
// meshes load).
inline const FVector AdcMbtRingCm{35.0, 0.0, 187.0};
// How the part moved from Intact to Pose, in the battle hull's frame (cm; X forward, Y right, Z up): for the hull about the
// vehicle's origin, for the turret about its ring (its own origin). Identity for Intact. Unset where the pose is not known for
// the unit (the fitting is then not drawn on that parent): only the ADC tank's damaged state is (ContentionFittings.cpp, from
// the run-13 generator that built those meshes).
CONTENTION_API TOptional<FTransform> PoseDelta(const FString& UnitId, EPose Pose, EPart Part);
// The fitting's transform relative to its parent component. bKitFrame: the parent mesh is in the kit frame (a Wreck13 piece);
// SocketCm: the parent's Turret socket in its own frame for a Wreck13 top (its ring), zero otherwise. Unset where PoseDelta is.
CONTENTION_API TOptional<FTransform> OnParent(const FString& UnitId, EPose Pose, EPart Part, bool bKitFrame, const FVector& SocketCm);

// Where the fittings stop being drawn (cm from the eye): where the hull they sit on drops to its last LOD, the far mesh BREW.md
// leaves alone, so the fittings go with the same step the hull takes. UE's static mesh LOD rule (ComputeBoundsScreenSize: screen
// size = 2 * max(P[0][0], P[1][1]) / 2 * radius / distance, P the projection) solved for the distance: HullRadiusCm is the hull
// mesh's bounds sphere radius, FarScreenSize its last LOD's screen size, HorizontalFovDeg and Aspect (width / height) the
// camera's. 0 (no distance) for a non-positive or non-finite input: the battle view then draws no fittings.
CONTENTION_API float MaxDrawCm(float HullRadiusCm, float FarScreenSize, float HorizontalFovDeg, float Aspect);
// The aspect the draw distance is worked out for: the captures' and a 16:9 screen's.
inline constexpr float DrawAspect = 16.f / 9.f;
} // namespace ContentionFittings
