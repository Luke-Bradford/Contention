#pragma once

#include "CoreMinimal.h"
#include "Containers/StaticArray.h"
#include "simcore/grid.h"

#include <string_view>

// Geometry for drawing a loaded map as a grey box (#91, docs/design/maps.md "Drawing it"). Pure functions of the sim's
// gameplay grid and the map's building polygons: no file is read here, nothing here feeds back into the sim
// (CLAUDE.md rule 3). AContentionMapView turns the results into components; ContentionMapMeshTests.cpp tests them.
// Positions are Unreal world space (cm) through ContentionCoords.h.
namespace ContentionMapMesh
{
// Everything drawn for a map sits this far above the heights the sim gives, so the level's own flat backdrop at z = 0
// never z-fights with it. Soldiers stand on the same lifted surface.
inline constexpr float GroundLiftCm = 10.f;

// Triangle soup for one procedural mesh section.
struct FSection
{
	TArray<FVector> Vertices;
	TArray<FVector> Normals;
	TArray<int32> Triangles;

	// Adds triangle (A, B, C) wound so its front face looks along Facing (Unreal's face normal is (C - A) x (B - A)).
	void AddTriangle(const FVector& A, const FVector& B, const FVector& C, const FVector& NA, const FVector& NB,
		const FVector& NC, const FVector& Facing);
	// Quad A-B-C-D (in order around its edge) as two triangles facing Facing.
	void AddQuad(const FVector (&P)[4], const FVector (&N)[4], const FVector& Facing);
};

// The ground: one section per terrain class (index = TerrainClass value), so each class takes one material.
struct FGround
{
	TStaticArray<FSection, simcore::kTerrainClassCount> Sections;
	int32 Quads = 0; // after merging
};

// Height (m) of cell corner (I, J), 0 <= I <= width, 0 <= J <= height: the mean of the cells that touch it. The drawn
// ground passes through these, so the ridge reads as a smooth rise rather than 2 m steps.
float CornerHeightM(const simcore::GameplayGrid& Grid, uint32 I, uint32 J);

// Height (m, not lifted) of the drawn ground under sim point (X, Y): bilinear between the corners of the cell it is in.
// Points off the map clamp to the edge.
float GroundHeightM(const simcore::GameplayGrid& Grid, float XMetres, float YMetres);

// Builds the ground. Cells whose four corners share one height merge with equal neighbours of the same terrain class
// into rectangles (greedy: widest run first, then down as many rows as match); every other cell is its own quad with
// its corners' heights. Merged edges carry the same height as the cells beside them, so there are no cracks.
FGround BuildGround(const simcore::GameplayGrid& Grid);

// An extruded prism from a polygon in sim metres (either winding, simple), walls and a flat roof, from BaseCm to TopCm.
// False (and nothing added) if the polygon has fewer than 3 points or no area.
bool AddPrism(FSection& Out, TConstArrayView<FVector2f> PolygonMetres, float BaseCm, float TopCm);

// Grey-box colours (maps.md "Drawing it"). Unknown values come back magenta, so a new class is obvious.
FLinearColor GroundColour(simcore::TerrainClass Terrain);
FLinearColor FeatureBlockColour(simcore::Feature Feature);
FLinearColor BuildingColour(std::string_view Kind);
// "#RRGGBB" (sRGB, as in data/factions.json) to linear. False on anything else.
bool ParseHexColour(const FString& Hex, FLinearColor& Out);
} // namespace ContentionMapMesh
