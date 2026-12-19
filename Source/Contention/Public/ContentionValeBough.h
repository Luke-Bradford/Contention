#pragma once

#include "CoreMinimal.h"

// Codex's Bough916Kit (#1169, tools/art/court/BOUGH.md) on Brodek Vale's field margins and fallen crowns (#1176). The kit is
// late-autumn birch, alder, oak and pine, three shrubs and three grass clumps, named like the dressing meshes they replace on
// Vale only (tree_oak_0, shrub_2, grass_1, ...), and a folded `_down` piece for each tree: the same tree, its crown spread on the
// side that rests on the ground, drawn only for a lying tree (snapped or felled). tools/unreal/import_vale_bough.py imports it into
// Folder; the dressing set stays where it is for every other map.
//
// Presentation only (CLAUDE.md rule 3): the sim still says where a tree stands, how tall it is, its state, its fall direction and
// the length it lies; nothing here reads a mesh for a rule. Plain functions: no world, no asset is loaded here.
namespace ContentionValeBough
{
inline constexpr TCHAR Folder[] = TEXT("/Game/Environment/Vale/Bough"); // vale_bough_rules.KIT_FOLDER

// The view's name for a kit mesh: the dressing name with this prefix (bough_tree_oak_0), so it never collides with the dressing
// mesh of the same name in the caches keyed by name.
inline constexpr TCHAR Prefix[] = TEXT("bough_");
inline constexpr TCHAR DownSuffix[] = TEXT("_down");

// The kit's name for dressing mesh `DressingMesh` (tree_oak_0 -> bough_tree_oak_0), NAME_None when the kit has no such mesh (the
// hornbeams, limes, willow, fruit trees, snags, stumps, the street's winter models and everything that is not a plant).
FName KitName(FName DressingMesh);

// True for a kit name (bough_...), standing or folded.
bool IsKit(FName Name);

// The asset path of a kit name: bough_tree_oak_0 -> /Game/Environment/Vale/Bough/SM_tree_oak_0.SM_tree_oak_0, and the same for
// a `_down` piece. Empty for a name that is not a kit name.
FString MeshPath(FName KitName);

// The mesh a lying piece of a tree drawn as `TreeMesh` uses: the kit's folded piece for a kit tree (bough_tree_oak_0 ->
// bough_tree_oak_0_down), the tree's own mesh for anything else (the original fallback: a street model or a dressing tree lies as
// its standing mesh turned on its side).
FName LyingMesh(FName TreeMesh);

// The scale factor that draws the kit mesh as tall as the dressing mesh it replaces would have been at the same scale (the scatter
// chose that scale for the old mesh): OldHeightCm / KitHeightCm, 1 when either height is unknown (<= 1 cm).
float KeepHeight(float OldHeightCm, float KitHeightCm);

// The radius (mesh cm) of the base of a standing kit plant, for the ground-contact record: a ring this wide round the foot is
// where a trunk, a shrub's stems or a clump's blades meet the ground. Trees 50, shrubs 30, grass 20; 0 for anything else.
float BaseRadiusCm(FName KitName);

// The lowest ground (metres, `GroundMAt(x, y)` in sim metres) at `AtM` and at four points on a ring of `RadiusM` round it: the
// height a standing kit plant is seated at, so on a slope its base meets the ground on the downhill side too.
float LowestOnRingM(const FVector2f& AtM, float RadiusM, TFunctionRef<float(float, float)> GroundMAt);

// A lying tree on a slope: the world rotation (applied after ContentionTrees::LyingRotation, about the tree's foot) that takes the
// flat ground plane onto the ground plane under the crown, so the crown neither hangs over a downhill fall nor sinks into an uphill
// one. `YawDeg` is the sim yaw the tree lies along; the ground rises `AlongRiseM` over `AlongM` along it and `AcrossRiseM` over
// `AcrossM` toward its left (sim yaw + 90). The tilt is at most MaxTiltDeg (a bank or a wall cell is not a plane). Flat ground: the
// identity.
inline constexpr float MaxTiltDeg = 25.f;
FQuat GroundTilt(float YawDeg, float AlongRiseM, float AlongM, float AcrossRiseM, float AcrossM);

// How far a lying piece's ground side is from the ground: the four corners and the middle of its mesh box's +X face (the side
// ContentionTrees::LyingRotation turns down, and the side the kit's folded crowns flatten), under `At`, minus the ground there
// (world cm, `GroundCmAt(x, y)`). OutMinCm < 0: buried that deep; OutMaxCm > 0: hanging that high.
void LyingContactCm(const FBox& MeshBox, const FTransform& At, TFunctionRef<float(double, double)> GroundCmAt, float& OutMinCm,
	float& OutMaxCm);

// Where on Vale a dressing plant stands, for the record of what the kit draws where (the map view logs a count per edge, asset and
// mesh drawn). Lone: one of the sim's trees; Hedge: a standard in a hedge; WoodEdge: a wood tree within 5 cells of open ground (the
// street models may draw it); Wood: deeper in; Open: anything else of the scatter (the understorey shrubs).
enum class EEdge : uint8 { Lone, Hedge, WoodEdge, Wood, Open };
const TCHAR* EdgeName(EEdge Edge);
} // namespace ContentionValeBough
