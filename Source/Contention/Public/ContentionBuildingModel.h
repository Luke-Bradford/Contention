#pragma once

#include "CoreMinimal.h"

// The run-20 building models (#683, tools/unreal/setup_buildings_r20.py) drawn on map 01's footprints at the intact state.
//
// Pure rules (no actor, no file): where a model stands for a map polygon and whether the model belongs to the polygon. The
// models have their pivot at the footprint's area centroid at ground level and their yaw baked, so a map polygon needs only
// its own centroid; nothing is read from the run's manifest. A model whose size does not match the polygon (the map was
// changed after the run, e.g. by #682's plots) is not drawn: the procedural building is drawn instead. Nothing here feeds
// back into the sim (CLAUDE.md rule 3).
namespace ContentionBuildingModel
{
inline constexpr TCHAR MeshFolder[] = TEXT("/Game/Environment/Buildings/Meshes");

// The model asset of a building id, e.g. /Game/Environment/Buildings/Meshes/SM_village_house_5.SM_village_house_5.
FString MeshPath(const FString& Id);

// Area centroid of a simple polygon (either winding), sim metres.
FVector2f PolygonCentroid(const TArray<FVector2f>& Polygon);

// A mesh point (the imported static mesh's local space, cm) in sim metres relative to the footprint centroid (x east, y north).
FVector2f MeshToSimLocal(const FVector& MeshLocalCm);

// The model's world transform for a building: pivot at the polygon's centroid, GroundM (metres) high.
FTransform PlacementFor(const TArray<FVector2f>& Polygon, float GroundM);

// Whether a model's footprint (its bounds in the mesh's local space, cm) belongs to the polygon: the model reaches every side
// of the polygon's bounding box to within InnerSlackM and goes past it by no more than OuterMarginM (eaves, porch, tower).
bool FitsPolygon(const TArray<FVector2f>& Polygon, const FBox& MeshBoundsCm, float OuterMarginM = 2.0f, float InnerSlackM = 0.25f);
} // namespace ContentionBuildingModel
