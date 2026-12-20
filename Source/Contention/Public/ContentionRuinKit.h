#pragma once

#include "CoreMinimal.h"
#include "ContentionBuildingMesh.h"

// Building damage drawn with the Codex ruin kit (#633, runs 14 and 14-b; tools/unreal/setup_ruins.py imports it).
//
// A pure function of the building's spec: which kit piece stands where, in the kit's own frame (docs of the run: right
// handed, sim-like: x east, y north, z up from the building's base; a wall piece runs from its pivot along +x with its
// exterior face at local y = 0 and the interior along +y). Cosmetic only: nothing here is read by the sim (CLAUDE.md rule
// 3), every choice is a hash of the building's seed (stable per building, so a state swap keeps what it can), and the walls
// follow FBuildingSpec::ColumnState, so #614's per-face holed state and fallen half need no change here.
//
// What each state draws (states 0 and 1 keep the procedural house, which has the windows and roof holes; state 1 adds
// decals and a little debris):
//  2 wall-top segments (1, 2, 4 m) along the polygon at FloorsKept, a few bays torn down, breach panels with their fans,
//    skirts at the foot, mounds inside, a sagged roof bay and snapped joists;
//  3 the standing half one storey high, the fallen half stumps, bigger mounds, a torn floor edge, a sagged roof bay;
//  4 stumps with one key corner and wall run left, mounds all over, a burnt roof bay low in them, a fallen chimney.
namespace ContentionRuinKit
{
enum class EFamily : uint8
{
	Render,
	Brick,
	Stone
};

// The kit family for a building's wall surface (ContentionBuildingMesh::Surface): fieldstone is stone, brick is brick,
// anything else render.
EFamily FamilyFor(FName WallSurface);
const TCHAR* FamilyName(EFamily Family);

inline constexpr float StoreyPitchM = 2.8f; // the kit's storey pitch (manifest floor_pitch_m)
inline constexpr int32 MaxKitFloors = 3;    // the tallest wall piece

struct FPiece
{
	FString Id;          // r14_<family>_..., the mesh SM_<Id> under /Game/Environment/Ruins/Pieces/<Id>
	FVector2f AtM;       // pivot, sim metres
	float ZM = 0.f;      // pivot height above the building's base (m)
	float YawRad = 0.f;  // sim yaw: the piece's +x points along (cos, sin)
	float PitchRad = 0.f; // tilt about the piece's own x: raises its +y (roof bays on a pitched roof); 0 for everything the plan makes
	FVector Scale = FVector::OneVector;
	// #713: the construction material a heap is made of (constructions.json materials id); None for every other piece, and for heaps
	// of a building with no record (drawn in the wall family as before).
	FName Material;
};

struct FDecal
{
	FName Id;            // soot_plume, scorch_ground, dust_layer, shell_pocks_small, shell_pocks_blast
	FVector2f AtM;
	float ZM = 0.f;
	float YawRad = 0.f;  // a wall decal: the wall's direction (it faces to its left, out of the building); a ground one: any
	float Scale = 1.f;
	float Opacity = 1.f;
	bool bWall = false;
};

struct FPlan
{
	TArray<FPiece> Pieces;
	TArray<FDecal> Decals;
	float BodyM = 0.f;  // a building with more floors left than a piece has keeps this much intact wall under the pieces
	int32 Walls = 0;    // wall segments and corners
	int32 Breaches = 0;
	int32 Mounds = 0;   // rubble mounds inside and skirts outside
	int32 Roofs = 0;
};

// #713 (construction.md 7.3, 8.2): what a building's heaps are made of and whether its timbers burnt, from its construction record
// (ContentionConstruction) and the sim's fire. Each heap draws one material of Mix by share, in that material's kit family.
struct FMound
{
	FName Material;
	EFamily Family = EFamily::Render;
	float Share = 0.f; // the shares of a mix sum to 1
};
struct FRecordLook
{
	TArray<FMound> Mix;
	// The roof bays fall as burnt timber (roof_burnt) and the ground under them is scorched: the roof's or floors' structure burns
	// and the sim's fire burnt it. False: the bays fall unburnt (roof_sagged) in every state.
	bool bCharred = false;
};

// The pieces and decals of Spec in Spec.State (2 to 4; state 1 gets decals and debris only; 0 gets none). Record null (no
// constructions.json, or a building with no record): every heap in Family, and the state-4 roof bays burnt, as before #713.
FPlan PlanRuin(const ContentionBuildingMesh::FBuildingSpec& Spec, EFamily Family, const FRecordLook* Record = nullptr);

// Piece ids, one place for the manifest's naming (the test reads manifest.json's pattern from these).
FString WallId(EFamily Family, int32 WidthM, int32 Floors, const TCHAR* Profile, TCHAR Variant);
FString CornerId(EFamily Family, int32 Floors, const TCHAR* Profile, TCHAR Variant);
FString BreachId(EFamily Family, int32 WidthM, TCHAR Variant, bool bFan);
FString NamedId(EFamily Family, const TCHAR* Name); // rubble_<shape>, rubble_skirt, roof_sagged, ...
} // namespace ContentionRuinKit
