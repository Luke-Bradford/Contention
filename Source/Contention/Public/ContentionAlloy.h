#pragma once

#include "CoreMinimal.h"

class UObject;
class UTexture2D;

// Codex's Alloy west-lane profile on the live Vale grade (#1284; tools/art/court/ALLOY.md, alloy_grade.py, alloy_lane.py): a 12.5 cm
// lattice over the west lane where it crosses eastings WestM..EastM and northings SouthM..NorthM. Each node is four bytes, baked from
// Codex's lane.bin by tools/unreal/setup_vale_alloy.py (vale_alloy_rules.bake) into Content/Environment/Vale/alloy_lane.bin:
//   0  the signed millimetre offset of the drawn ground there, plus 128 (no parked belt: ALLOY.md "Clear the static footprint")
//   1  apron: coverage of the track (Codex's vertex R)
//   2  crown: growth on the crown (vertex G), eased for a moving pass as Codex's refine(traffic=True) does
//   3  lip: the raised or wet edge (vertex B)
// The offsets are added to the live drawn ground (the 1 m Vale mesh with its relief), drawn on the battle's fine ground tiles
// (ContentionGroundDamage::BuildTile) near the camera and read by everything that stands on the ground (DrawnGroundM). Channels 1-3
// go to the trial ground material as a texture (StripTexels). Presentation only (CLAUDE.md rule 3): no collision, cover, sight or
// movement change; the sim reads none of it.
namespace ContentionAlloy
{
// The lattice (alloy_grade.py WEST, EAST, SOUTH, NORTH, RATE; tools/unreal/test_vale_alloy.py checks these against Codex's file).
inline constexpr int32 WestM = 321;
inline constexpr int32 EastM = 419;
inline constexpr int32 SouthM = 760;
inline constexpr int32 NorthM = 808;
inline constexpr int32 Rate = 8; // nodes per metre: 12.5 cm
inline constexpr int32 NodesX = (EastM - WestM) * Rate + 1; // 785
inline constexpr int32 NodesY = (NorthM - SouthM) * Rate + 1; // 385
inline constexpr int32 BytesPerNode = 4;
inline constexpr int32 FileBytes = NodesX * NodesY * BytesPerNode; // 1,208,900, as Codex's lane.bin
// Where the game reads it, under Content/ (Perforce, never git).
inline constexpr const TCHAR* ContentFile = TEXT("Environment/Vale/alloy_lane.bin");

// The strip texture: the lattice in the low corner of a power-of-two texture (so it has a full mip chain), one texel per node,
// texel (i, j) = node (i, j), row 0 the south. R apron, G crown, B lip, A the offset byte.
inline constexpr int32 TextureX = 1024;
inline constexpr int32 TextureY = 512;
inline constexpr int32 TextureMips = 11; // 1024 x 512 down to 1 x 1 (the y side stays 1 for the last level)

// The fine strip's lattice: vertex steps per 2 m sim cell. 16 is 12.5 cm (Codex's nodes), 8 is 25 cm (every other node).
inline constexpr int32 StepsFine = 16;
inline constexpr int32 StepsCoarse = 8;

class FLandform
{
public:
	// Takes the baked file's bytes. False, with Error, when the size is not FileBytes.
	bool Load(TArray<uint8>&& Raw, FString& Error);
	bool IsValid() const { return Nodes.Num() == FileBytes; }

	// Node (I, J) on the lattice from (WestM, SouthM): its offset in mm, 0 off the lattice.
	int32 NodeMm(int32 I, int32 J) const;
	uint8 NodeByte(int32 I, int32 J, int32 Channel) const;

	// The offset (m) at sim point (X, Y), interpolated over the same south-west to north-east diagonal as Codex's refined triangles
	// (alloy_grade.Grade.height). 0 off the lattice. Exactly the node's value on a node.
	float OffsetM(float XMetres, float YMetres) const;

	// The 16 m ground tiles (TileCells cells of CellM) whose closed square holds a node with a non-zero offset: drawn finely, every
	// other tile meets them on an edge where the offset is 0 (no crack against the 1 m mesh).
	const TArray<FIntPoint>& Tiles() const { return TileList; }
	bool HasTile(int32 TileX, int32 TileY) const { return TileSet.Contains(FIntPoint(TileX, TileY)); }
	// Where the offset is not 0: the box of those nodes (sim metres).
	FBox2f Bounds() const { return NonZero; }
	int32 NonZeroNodes() const { return NonZeroCount; }

	// The texels of the strip texture's first level (TextureX x TextureY, row 0 the south), outside the lattice 0.
	TArray<FColor> StripTexels() const;

private:
	TArray<uint8> Nodes;
	TArray<FIntPoint> TileList;
	TSet<FIntPoint> TileSet;
	FBox2f NonZero = FBox2f(ForceInit);
	int32 NonZeroCount = 0;
};

// The tiles of an FLandform for a tile grid of TileCells cells, each CellM metres (ContentionGroundDamage's 8 x 2 m): split out so
// the tests can check the closed-square rule on a small lattice.
void TilesTouched(const FLandform& Landform, int32 TileCells, float CellM, TArray<FIntPoint>& Out);

// The full mip chain of the strip texture from its first level (box filter, 2 x 2, the last x side 1), every level row 0 the south.
TArray<TArray<FColor>> StripMips(const TArray<FColor>& Level0);

// A transient, linear, trilinear, clamped texture holding StripMips, every mip resident.
UTexture2D* MakeStripTexture(UObject* Outer, const TArray<TArray<FColor>>& Mips);

// The material's AlloyArea: (x, y) of texel 0's corner in sim metres, (z, w) texels per metre over the texture's size, so
// uv = (simXY - Area.xy) * Area.zw (the material: tools/unreal/setup_vale_alloy.py).
FLinearColor StripArea();

// How far the trial material's passes reach (Codex's study areas, which setup_vale_alloy.py gives the material: the Till field's
// RootArea, 256 m from (240, 672), holds the Gun lane's LaneArea, 128 m from (304, 720), and the strip; test_vale_alloy.py checks):
// the terrain chunks this box touches draw the trial material, the rest the default one.
inline constexpr float ReachWestM = 240.f;
inline constexpr float ReachSouthM = 672.f;
inline constexpr float ReachEastM = 496.f;
inline constexpr float ReachNorthM = 928.f;

// The fine strip is drawn when the camera (world cm) is within NearM of the strip's box at the ground (Bounds, Z the strip's
// ground height in cm), and stays drawn until it is NearM + HysteresisM away.
inline constexpr float NearDefaultM = 100.f;
inline constexpr float HysteresisM = 20.f;
float CameraDistanceM(const FBox2f& BoundsM, float GroundCm, const FVector& CameraWorld);
bool WantFine(bool bFineNow, float DistanceM, float NearM);
} // namespace ContentionAlloy
