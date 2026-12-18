#pragma once

#include "CoreMinimal.h"
#include "ContentionVfx.h"

#include <cstdint>

namespace simcore
{
class GameplayGrid;
struct DestructionRules;
}

// Codex's surface impact bursts (#1116, Part of #904; tools/art/court/EJECT.md): an HE hit on dry soil or asphalt draws one ray-marched
// volume of thrown dust (M_<cue> on a 100 cm cube scaled to 16 x 16 x 7.6 m) and one batch of 160 solid fragments (SM_<cue>, its own
// opaque M_Chip_<cue>) in place of the layered Niagara impact's dirt column, debris and ground dust. Pure rules: which hits qualify
// (weapon size, the surface under and around the contact, the ground's fit to a plane), the frame both batches share, and the
// per-instance floats. Cosmetic only: the sim's Impact event decides that a shell landed and where (CLAUDE.md rule 3); nothing here
// is read back. Tested in ContentionEjectTests.cpp.
namespace ContentionEject
{
// The lane's copies of Codex's two pairs (tools/unreal/setup_eject.py builds them under /Game/Fx/Eject; nothing under /Game/Bench).
inline constexpr const TCHAR* RoadMaterialPath = TEXT("/Game/Fx/Eject/M_road.M_road");
inline constexpr const TCHAR* VergeMaterialPath = TEXT("/Game/Fx/Eject/M_verge.M_verge");
inline constexpr const TCHAR* RoadChipsPath = TEXT("/Game/Fx/Eject/SM_road.SM_road");
inline constexpr const TCHAR* VergeChipsPath = TEXT("/Game/Fx/Eject/SM_verge.SM_verge");

inline constexpr int32 Floats = 10;    // EJECT.md's table, in its order (Payload)
inline constexpr int32 ChipFloats = 2; // the fragment batch takes the first two (AgeS, Seed)
inline constexpr int32 Pivots = 160;   // fragments per cue; each one's resting pivot is a row of Bake/<cue>.json
// The volume material's scalar parameters, one per instance float, in the payload's order (tools/art/court/eject.py PARAMS).
inline constexpr const TCHAR* FloatNames[Floats] = {
	TEXT("AgeS"), TEXT("Seed"), TEXT("Amount"), TEXT("BedAmount"), TEXT("Light"), TEXT("SunX"), TEXT("SunY"), TEXT("DriftX"), TEXT("DriftY"),
	TEXT("Busy")};
// Triangles in each fragment mesh (EJECT.md step 2: "Each mesh contains 2,880 triangles"; 18 per fragment).
inline constexpr int32 ChipTriangles = 2880;
// The fragment material each mesh wears (eject_import.solid: M_Chip_<cue>).
inline constexpr const TCHAR* RoadChipMaterialPath = TEXT("/Game/Fx/Eject/M_Chip_road.M_Chip_road");
inline constexpr const TCHAR* VergeChipMaterialPath = TEXT("/Game/Fx/Eject/M_Chip_verge.M_Chip_verge");

// EJECT.md step 3: the cube centred 360 cm along the normal from contact, scaled (16, 16, 7.6); the fragments seated at contact at
// unit scale.
inline constexpr float BoxXYM = 16.f;
inline constexpr float BoxZM = 7.6f;
inline constexpr float CentreM = 3.6f;
// EJECT.md step 4: at 2.625 s the air is clear, the chips are still and the mark remains (the bake's 63 frames at 24 Hz).
inline constexpr float SettleS = 63.f / 24.f;

// EJECT.md "Testing the contact plane on Vale": a plane fitted by least squares to eight heights 4 m out (each within 2 cm of it),
// then sixteen heights 8 m out within 8 cm. Both rings start on map +X (sim east).
inline constexpr float InnerRingM = 4.f;
inline constexpr int32 InnerSamples = 8;
inline constexpr float InnerMissM = 0.02f;
inline constexpr float OuterRingM = 8.f;
inline constexpr int32 OuterSamples = 16;
inline constexpr float OuterMissM = 0.08f;
// The stricter placement EJECT.md offers: each resting pivot against the drawn ground, with the outer ring's limit. Pivots within
// CraterClearM of the contact are not compared: the sim's own crater for this hit (one 2 m cell, its bowl reaching the next cell
// centres, World::groundOffsetCm) may already be drawn there.
inline constexpr float PivotMissM = 0.08f;
inline constexpr float CraterClearM = 3.f;

// The receiver: every cell within ReceiverM of the contact is the cue's surface; a contact nearer another surface (a road's edge)
// is a mixed receiver and keeps today's effect.
inline constexpr float ReceiverM = 1.f;
// The patch: no cell within PatchM of the contact may carry a feature (hedge, wall, building, fence, prop, ruin, hulk) or be
// built-up ground (kerbs and paving), wood, marsh or water (EJECT.md step 3: curbs, hedges and crossing geometry fall back).
inline constexpr float PatchM = 8.f;
// Armour: no vehicle (alive or a wreck) with its hull centre within this of the contact (a hull crosses the 8 m patch).
inline constexpr float ArmourClearM = 11.f;
// Weapons: mortar, tank-gun and heavier HE whose column (vfx.json blasts.column_m) is at least this; grenades and charges keep
// today's effect (the volume is authored at one reference size, EJECT.md "At reference size").
inline constexpr float MinColumnM = 6.f;
// Shots drawn at once (each lives as long as its scorch decal); past this a new hit keeps today's effect.
inline constexpr int32 MaxLive = 64;
// The sim's ground offsets under a shot are snapshotted this long after it lands (its own crater has settled by then); a later
// change there retires the shot (its fragments would float or sink).
inline constexpr float GroundSettleS = 1.f;
// Wind: the local drift (m) is the wind (m/s) times DriftPerWindS, at most MaxDriftM long (EJECT.md: length at most 2).
inline constexpr float DriftPerWindS = 1.f;
inline constexpr float MaxDriftM = 2.f;
// Busy (fixed per shot, EJECT.md: "try busy for heavy near overlap only"): at least BusyOverlap shots still in the air within
// BusyRangeM of this one, and the camera within BusyNearM of it.
inline constexpr int32 BusyOverlap = 2;
inline constexpr float BusyRangeM = 16.f;
inline constexpr float BusyNearM = 80.f;

enum class ECue : uint8
{
	Road,  // asphalt: a shallow grey fan
	Verge, // dry open soil, field or track: a taller broken brown one
};
CONTENTION_API const TCHAR* CueName(ECue Cue);

// Why a hit keeps today's effect (None: it draws the burst).
enum class EReject : uint8
{
	None,
	Weapon,    // grenade, charge or too small a column
	Surface,   // not road, open, field or track under the contact (or off the map)
	Mixed,     // another surface within ReceiverM
	Patch,     // a feature or a blocking terrain class within PatchM, or the patch leaves the map
	Armour,    // a vehicle near
	InnerRing, // the 4 m ring misses the plane by more than 2 cm
	OuterRing, // the 8 m ring misses it by more than 8 cm
	Landing,   // a resting pivot misses it by more than 8 cm
	Full,      // MaxLive shots drawn already
	Count
};
CONTENTION_API const TCHAR* RejectName(EReject Reason);

// The weapon test: mortar, tank HE and heavy (howitzer, MLRS) classes with a column of at least MinColumnM.
CONTENTION_API bool WeaponQualifies(ContentionVfx::EBlastSize Size, float ColumnM);

// The grid cells (x, y; 2 m each, unbounded) any part of which lies within RadiusM of a point (sim metres), row by row. The receiver,
// the patch and the ground snapshot of a drawn shot read these.
CONTENTION_API void CellsWithin(FVector2f AtM, float RadiusM, TArray<FIntPoint>& Out);

// The surface test on the sim's grid (null: no map, the look-dev plain, read as open ground): the cue under the contact, then the
// receiver and the patch. ContactM in sim metres.
CONTENTION_API EReject CheckSurface(const simcore::GameplayGrid* Grid, FVector2f ContactM, ECue& OutCue);

// The hit's own crater (#1116): the sim stamps it on the hit's cell and every cell within the weapon's splash_cells (Chebyshev;
// combat_rules destruction, 0 for a weapon it does not list, at most MaxSplashCells) before the presentation sees the impact, so
// the plane test leaves those cells' offsets out: it measures the ground the burst was thrown from, and its crater stays.
inline constexpr int32 MaxSplashCells = 4;
CONTENTION_API int32 SplashCellsOf(const simcore::DestructionRules& Rules, const FString& WeaponId);
CONTENTION_API FIntPoint CellOfM(FVector2f AtM); // the 2 m grid cell holding a sim point (simcore::cellOf, unbounded)
CONTENTION_API bool InOwnCrater(FIntPoint HitCell, int32 SplashCells, int32 X, int32 Y);

// Ring sample I of N at RadiusM around the contact (sim metres, x east, y north), counterclockwise from +X.
CONTENTION_API FVector2f RingPointM(int32 I, int32 N, float RadiusM);

// A plane over the contact in sim metres: height (m) = HeightM + SlopeX * x + SlopeY * y, x east and y north of the contact.
struct FGroundPlane
{
	float HeightM = 0.f;
	float SlopeX = 0.f;
	float SlopeY = 0.f;
	float At(FVector2f OffsetM) const { return HeightM + SlopeX * OffsetM.X + SlopeY * OffsetM.Y; }
};
// Least squares through points (sim metres from the contact) and their heights (m). False for fewer than three points, a
// degenerate set (all on one line) or a non-finite value.
CONTENTION_API bool FitPlane(TConstArrayView<FVector2f> OffsetsM, TConstArrayView<float> HeightsM, FGroundPlane& Out);
// The plane's upward unit normal in world axes (UE: X east, Y south, Z up).
CONTENTION_API FVector NormalOf(const FGroundPlane& Plane);

// The shot's frame: local +Z along Normal, local +X the heading YawDeg (UE degrees about Z) laid into the plane.
CONTENTION_API FQuat FrameOf(const FVector& Normal, float YawDeg);
// The heading and the material's Seed from the event's cosmetic seed (EJECT.md: vary the yaw as well as the seed). Seed01 is in
// [0, 1).
CONTENTION_API float YawOf(uint32 EventSeed);
CONTENTION_API float Seed01Of(uint32 EventSeed);

// The resting pivots of a cue's fragments in the shot's local frame (cm, UE axes: Bake/<cue>.json X, -Y), from
// ContentionEjectTable.inl.
CONTENTION_API TConstArrayView<FVector2f> PivotsCm(ECue Cue);
CONTENTION_API FStringView BakeSha256(ECue Cue); // Bake/<cue>.json's sha256 the table was made from

// The ground test: the rings, then the pivots, against GroundCm(sim metres) -> drawn ground height (world cm). Whenever the 4 m ring
// fits a plane (Out.bFitted), Out holds the plane (its height in metres, as GroundCm / 100), its normal, the frame and all three
// misses, pass or fail; the first test that fails is returned (inner ring, outer ring, landings).
struct FFit
{
	FGroundPlane Plane;
	FVector Normal = FVector::UpVector;
	FQuat Frame = FQuat::Identity;
	bool bFitted = false; // the plane, normal, frame and all three misses are measured (false only for a degenerate ring)
	float InnerMissM = 0.f, OuterMissM = 0.f, PivotMissM = 0.f; // the largest miss of each test
};
CONTENTION_API EReject CheckGround(TFunctionRef<double(FVector2f)> GroundCm, FVector2f ContactM, ECue Cue, float YawDeg, FFit& Out);

// Where both batches go (world cm): the cube's centre and scale, and the fragments' origin, for a contact on the plane.
CONTENTION_API FVector ContactCm(FVector2f ContactM, const FFit& Fit);
CONTENTION_API FTransform CubeTransform(FVector2f ContactM, const FFit& Fit);
CONTENTION_API FTransform ChipsTransform(FVector2f ContactM, const FFit& Fit);

// The material's age: seconds since the hit, held at SettleS (0 hides the shot, as before it lands).
CONTENTION_API float AgeOf(float SinceS);
// The local drift (m) for a wind in the shot's local XY (m/s).
CONTENTION_API FVector2f DriftOf(FVector2f WindLocalMps);
// The surface deposit over the shot's life: 1, then down to 0 with the scorch decal's fade (the last 20 % of DecalS).
CONTENTION_API float BedOf(float SinceS, float DecalS);
// Busy for a shot with this many others still in the air within BusyRangeM, its camera this far away.
CONTENTION_API bool BusyOf(int32 AirborneNear, float CameraM);

// One shot at one moment. False for inputs eject.py data() refuses (a seed outside [0, 1), a sun or drift too long, a negative
// light, anything not finite).
struct FInputs
{
	float AgeS = 0.f;
	float Seed = 0.f;
	float Amount = 1.f;
	float Bed = 1.f;
	float Light = 1.f;
	FVector2f Sun = FVector2f(0.6f, -0.8f); // local XY of the unit direction to the light
	FVector2f Drift = FVector2f::ZeroVector;
	bool bBusy = false;
};
CONTENTION_API bool Payload(const FInputs& In, float (&Out)[Floats]);
} // namespace ContentionEject
