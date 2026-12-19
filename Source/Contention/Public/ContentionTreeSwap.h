#pragma once

#include "CoreMinimal.h"

// What a lone tree is drawn as in each sim state (#641, destruction.md 10, 16). Pure functions on the sim's reads
// (state, fall direction, trunk cells, cleared): nothing here reads a mesh, a physics body or a render result
// (CLAUDE.md rule 3), so the same sim state always gives the same pieces.
//
// The pieces reuse the dressing set's meshes (no new import): a stripped crown draws the dead-tree mesh (snag); a fallen
// tree is the tree's own mesh laid along the fall direction, its length the sim's (snapped: half the height, felled: the
// whole height, cut short to the trunk's cells when the sim stopped the trunk early); a stump stays where the tree
// stood. A cleared trunk is gone and its stump stays. Rule swaps are never queued: the view applies these the frame the
// state changes.
namespace ContentionTrees
{
// The sim's tree states (classes.tree.states, combat_rules.json): the index the sim reports.
enum class EState : int32 { Standing = 0, Stripped = 1, Snapped = 2, Felled = 3 };

enum class EPiece : uint8
{
	Crown, // the standing tree's own mesh
	Snag,  // the stripped crown: the dead-tree mesh standing in its place
	Stump, // what is left where a snapped or felled tree stood
	Lying, // the tree's own mesh laid along the fall direction (the whole tree, or the top half when snapped)
};

struct FPiece
{
	EPiece Kind = EPiece::Crown;
	float YawDeg = 0.f;   // sim yaw (from +x toward +y): of a standing piece's mesh, or the direction a lying one points
	float LengthM = 0.f;  // Lying: how long it lies along YawDeg (its mesh's top ends this far from the base)
	float HeightM = 0.f;  // the tree's own height: the size a standing piece is drawn to
};

// The eight fall directions of the sim (E, NE, N, NW, W, SW, S, SE = 0..7): the sim yaw each points along. A direction
// outside 0..7 (the sim's -1: not fallen yet) is east, as in the sim's own tie rule.
float DirYawDeg(int32 Dir);

// Metres of trunk the sim's `Cells` cells cover along `Dir`: 2 m a cell, and a diagonal step is sqrt 2 as long.
float CellsLengthM(int32 Dir, int32 Cells);

// The pieces to draw for a tree in `State` (one of EState; any other value draws it standing). `Dir` is the sim's
// treeFallDir, `Cells` the number of cells in treeTrunk (0: none), `bCleared` treeCleared, `HeightM` the map's height.
// A lying trunk is as long as the sim says (snapped: HeightM / 2, felled: HeightM) but no longer than its cells: a
// tree that fell on a wall or another trunk lies short, as the trunk the sim laid does. At least one cell's length stays.
TArray<FPiece> PiecesFor(int32 State, int32 Dir, int32 Cells, bool bCleared, float HeightM);

// The mesh a piece uses, from the tree's own mesh name (tree_lime_1) and its variant number: Crown and Lying the tree's
// own; Snag snag_<variant mod 2>; Stump stump_<variant mod 2>. Presentation names of /Game/Environment/Dressing/Meshes.
FName MeshFor(EPiece Kind, FName TreeMesh, int32 Variant);

// The rotation that lays a mesh (its +Z axis the tree's top) along sim yaw `YawDeg` on the ground: the mesh's top ends
// up pointing the way the tree fell, in world space (sim x east = world +X, sim y north = world -Y, as ToWorld).
FQuat LyingRotation(float YawDeg);

// The rotation of a standing mesh turned to sim yaw `YawDeg` (the view's convention: world yaw is the negative).
FQuat StandingRotation(float YawDeg);

// A tree's foot is drawn this far (cm) below the ground, so trunks never float on a slope.
inline constexpr float FootSinkCm = 5.f;
// A tree lying on the ground rests on its crown: its axis is this share of its height above the foot, so the branches are not
// half buried. (The trunk's cells are the sim's; this is only how high the picture floats.) Codex's folded crowns (#1169,
// bough_export.down) flatten their ground side to this share less FootSinkCm, so they rest on the ground at this lift.
inline constexpr float LyingLiftPerHeight = 0.05f;

// The instance transform of a lying piece: its mesh (MeshHeightCm tall standing) laid from `Foot` (the ground less FootSinkCm)
// along sim yaw `YawDeg`, LengthM long, its cross-section at the tree's own scale (HeightM / mesh height), its axis lifted
// LyingLiftPerHeight of HeightM along the ground's normal; `Tilt` (identity on flat ground) turns it onto the ground plane about
// the foot (ContentionValeBough::GroundTilt).
FTransform LyingTransform(const FVector& Foot, float YawDeg, float HeightM, float MeshHeightCm, float LengthM, const FQuat& Tilt);
} // namespace ContentionTrees
