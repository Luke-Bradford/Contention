#pragma once

#include "CoreMinimal.h"

// Codex's roof smoke column (#1106, tools/art/court/ROOF_SMOKE.md and PLUME.md): the dense rising column over a burning building,
// drawn as one ray-marched volume per fire (a 100 cm cube, /Engine/BasicShapes/Cube, with M_RoofPlume and eleven per-instance
// floats) in place of the #1035 column puffs. These are the pure rules ContentionVfxComponent draws it by: where the column rises
// for a drawn model (Codex's measured roots, compiled from column_roots.json), the cube's transform for a wind heading and lean, the
// visible height range over the fire's age, the fade near the camera and the payload's order. Presentation only: the sim's fire
// cloud (centre cell, density, footprint, sight) is untouched, and nothing here is read back by the sim (CLAUDE.md rule 3).
namespace ContentionRoofColumn
{
// The material tools/unreal/setup_roof_column.py builds with Codex's builder (M_RoofSmoke beside it, the comparison material of
// PLUME.md: same volume, controls and cube).
inline constexpr const TCHAR* PlumeMaterialPath = TEXT("/Game/Fx/RoofSmoke/M_RoofPlume.M_RoofPlume");
inline constexpr const TCHAR* SmokeMaterialPath = TEXT("/Game/Fx/RoofSmoke/M_RoofSmoke.M_RoofSmoke");
inline constexpr int32 Floats = 11; // ROOF_SMOKE.md's table, in its order (Payload)

// ROOF_SMOKE.md: the volume is 18 m across and 32 m tall; a lean s widens the cube by 32 s along the wind.
inline constexpr float WidthM = 18.f;
inline constexpr float TallM = 32.f;
inline constexpr float MaxLean = 1.25f;
inline constexpr float LoopS = 64.f / 12.f; // 64 fields at 12 per second
inline constexpr float CalmMps = 0.1f;      // slower wind than this: a fixed heading (east) and no lean

// #1106 step 3 (the #907 lesson: a column must not lie flat on screen like a dark carpet): Load01 x a tenth within 12 m of the
// eye, easing to 1 by 28 m, measured to the nearest point of the leaning plume axis between StartM and EndM.
inline constexpr float NearFadeFromM = 12.f;
inline constexpr float NearFadeToM = 28.f;
inline constexpr float NearFadeFloor = 0.1f;
// The footprint cross-check: the measured root's offset from the footprint's area centroid (local_en_m) agrees within this.
inline constexpr float FootprintCheckM = 0.05f;

// One model's root (column_roots.json): metres east of the fire cloud's centre cell, metres over the building's base, and the
// cross-check offset (east, north) of that point from the footprint's area centroid.
struct FRoot
{
	const TCHAR* Model; // the mesh name without SM_
	float EastM;
	float RootM;
	float LocalEastM;
	float LocalNorthM;
};
CONTENTION_API TConstArrayView<FRoot> Roots();
CONTENTION_API FStringView RootsSha256(); // column_roots.json's sha256 the table was made from

// The entry for a drawn mesh's name (SM_<model>, intact): null for an unknown model and for a damage state's mesh (SM_<model>_s<N>,
// a model change: the entry stops applying, ROOF_SMOKE.md).
CONTENTION_API const FRoot* RootOf(FStringView MeshName);
// Whether the footprint is the one Codex measured: CellCentreM + (EastM, 0) - CentroidM is (LocalEastM, LocalNorthM) within
// FootprintCheckM (sim metres, x east, y north). A changed footprint falls back to the #1035 column point.
CONTENTION_API bool FitsFootprint(const FRoot& Root, FVector2f CellCentreM, FVector2f CentroidM);

// The column's heading: a unit vector along the world wind (UE XY, the cube's local +X) and the lean, horizontal travel per metre
// of rise (wind speed over the rise speed, clamped to 0..MaxLean). Calm (or a bad wind): east, no lean.
struct FHeading
{
	float CosYaw = 1.f;
	float SinYaw = 0.f;
	float Lean = 0.f;
};
CONTENTION_API FHeading HeadingFor(const FVector& WindCmps, float RiseMps);

// The cube's world transform (ROOF_SMOKE.md): yawed to the heading, scale (18 + 32 s, 18, 32) of the 100 cm cube, centred at
// RootCm + 1600 x (s cos, s sin, 1) cm. The shader shears the field inside it.
CONTENTION_API FTransform CubeTransform(const FVector& RootCm, const FHeading& H);

// The direction toward the sun projected onto the cube's local X and Y (its horizontal length kept): SunX, SunY.
CONTENTION_API FVector2f SunAxes(const FVector& ToSun, const FHeading& H);

// The visible height range, metres over the root: EndM rises from 0 at ignition at RiseMps (to TallM); once the fire is out
// (OutAgeS >= 0, seconds since stage 4 began) StartM rises the same way, so the last smoke rises away. Bad numbers: empty.
struct FSpan
{
	float StartM = 0.f;
	float EndM = 0.f;
	bool IsEmpty() const { return !(EndM > StartM); }
};
CONTENTION_API FSpan SpanAt(float AgeS, float OutAgeS, float RiseMps);

// Metres from the eye to the nearest point of the plume's leaning axis between Span.StartM and Span.EndM (the axis point at height
// h is RootCm + 100 x (s cos h, s sin h, h) cm). An empty span: the distance to the root.
CONTENTION_API float AxisDistanceM(const FVector& EyeCm, const FVector& RootCm, const FHeading& H, const FSpan& Span);
// The near fade for that distance: NearFadeFloor up to NearFadeFromM, a smoothstep to 1 at NearFadeToM, 1 beyond. NaN: the floor.
CONTENTION_API float NearFade(float DistanceM);

// The column's strength (Load01) before the near fade: the fire's column level (ContentionBuildingFire::FLevels::Column, 0.6 in
// stage 1, 1 in 2 and 3) times the sim cloud's density (at least 0.25, as the #1035 puffs); in stage 4 (out, Column 0) the last
// smoke keeps full strength while it rises away. Clamped to 0..1.
CONTENTION_API float Load(int32 Stage, float ColumnLevel, const float* Density);

// The phase of the 64-field loop at game time GameS, offset per building by Seed: 0..1.
CONTENTION_API float Cycle(float GameS, uint32 Seed);

// The eleven floats in ROOF_SMOKE.md's order: Cycle, Load01, CosYaw, SinYaw, Lean, SunX, SunY, Skylight, Ember, StartM, EndM.
struct FPayload
{
	float Cycle = 0.f;
	float Load01 = 0.f;
	FHeading Heading;
	FVector2f Sun = FVector2f::ZeroVector;
	float Skylight = 1.f;
	float Ember = 0.f;
	FSpan Span;
};
CONTENTION_API void Pack(const FPayload& P, TArray<float>& Out); // appends Floats values
} // namespace ContentionRoofColumn
