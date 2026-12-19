#pragma once

#include "CoreMinimal.h"
#include "ContentionBuildingMesh.h"

// A building's massing as the dressing plan gives it (dressing.json buildings -> parts, docs/design/map01-buildings.md 2): the
// blocks the run-20 models were built from (#667, #683), each with its eaves, ridge and roof form. The sim reads only the map
// polygon and height_m; its walls stand height_m high everywhere, while a model's wing may stop at 3 m. Where the grey box marks the
// sim's roof cells and wall sections on a model (#852, #1199), it needs the model's roof, not the procedural shell's: RoofAt.
//
// Presentation only (CLAUDE.md rule 3): nothing here is read by the sim. Pure functions, tested.
namespace ContentionBuildingParts
{
enum class ERoof : uint8
{
	Gable, // ridge on the part's long axis
	Hip,   // as gable, and the short ends slope too, at the same pitch
	Mono,  // one slope, falling away from parts[0] (on parts[0]: from the front toward the back)
	Flat,  // a deck at the eaves behind a parapet up to the ridge
	Spire  // a square tower to the eaves, a pyramid to the ridge
};
bool ParseRoof(const FString& Text, ERoof& Out);

struct FPart
{
	TArray<FVector2f> Polygon; // sim metres, a rectangle or a near-rectangle when the building is turned
	float EavesM = 0.f;        // wall top over the building's ground
	float RidgeM = 0.f;        // highest point (at least EavesM)
	ERoof Roof = ERoof::Gable;
};

struct FMassing
{
	TArray<FPart> Parts; // parts[0] is the main range
	ContentionBuildingMesh::ESide Front = ContentionBuildingMesh::ESide::S;
	bool IsEmpty() const { return Parts.IsEmpty(); }
};

// The roof of the massing over a sim point: its height over the building's ground and its slope (rise per metre along sim x and
// y; zero on a ridge, a flat deck or a spire's tip). The highest part whose footprint holds the point to within SlackM wins (two
// parts meet on a shared wall line). False when no part holds it: the point is off the model.
bool RoofAt(const FMassing& Massing, FVector2f AtM, float SlackM, float& OutHeightM, FVector2f& OutSlope);
} // namespace ContentionBuildingParts
