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

// The model asset of a building id, e.g. /Game/Environment/Buildings/Meshes/SM_village_house_5.SM_village_house_5. State 0 (intact)
// is SM_<id>; a damage state N > 0 is SM_<id>_s<N> (#760), in the same folder, with the same pivot (the footprint centroid).
FString MeshPath(const FString& Id, int32 State = 0);

// The half of a building that fell at state 3 (destruction.md 8.3, simcore's kHalfLow / kHalfHigh): the sim splits the footprint's
// bounding box across its long side (x extent >= y extent: the line y = mid, else x = mid); the low half is the side of smaller sim
// y (south) or x (west), the high half the other. A model's yaw is baked into the mesh and PlacementFor adds none (FRotator::ZeroRotator),
// so the same half is the same side of the mesh on every plot that shares it.
inline constexpr uint8 HalfNone = 0;
inline constexpr uint8 HalfLow = 1;
inline constexpr uint8 HalfHigh = 2;
// A state model with that half down (#616: two state-3 meshes per building, low half down and high half down): SM_<id>_s<N>_low or
// SM_<id>_s<N>_high, same folder and pivot. HalfNone, any other half, or state 0 give MeshPath(Id, State).
FString MeshPath(const FString& Id, int32 State, uint8 FallenHalf);
// The half of Polygon (sim metres) that PointM (sim metres) is in, by the rule above: HalfLow, HalfHigh, or HalfNone on the line (as
// the sim's halfOf in simcore/src/building.cpp; a point outside the bounding box still gets the side of the line it is on).
uint8 HalfAt(TConstArrayView<FVector2f> Polygon, FVector2f PointM);

// Whether the intact model draws a building in State with these per-face states (FBuildingSpec::FaceState, empty when the sim has
// no face damage): state 0, and state 1 when the ruin kit is there to add its soot and debris (bKitRuin), as long as no face is torn
// down (a face at state 3 or more: the fallen half, a ruined face) — that needs the shell. A holed face (destruction.md 8.2: drawn
// at the rules' holed_state, 2) keeps the model: its holes are drawn on it by the sections (#616: damage composes with Codex's
// model and its fire instead of replacing them).
bool IntactModelDraws(int32 State, bool bKitRuin, TConstArrayView<uint8> FaceStates);

// Brodek Vale (#915): the map whose plots share map 01's models, and the model a building id is drawn with on a map (the id itself
// everywhere else). Damage states follow the model: SM_<model>_s<N>.
inline constexpr TCHAR ValeMapId[] = TEXT("brodek_vale");
FString ModelId(const FString& MapId, const FString& BuildingId);
int32 ValeModelCount(); // the aliased plots: every Vale building but the church (the test checks them against map.json)

// The socket names a model may carry for its wall-line footprint (mesh space, cm; the importer adds them from the record's
// footprint_m, tools/unreal/asset_import.py). With both, FitsModel tests them instead of the mesh bounds, so steps, canopies and
// balconies may overhang the polygon without a fixed margin.
inline constexpr TCHAR FootprintMinSocket[] = TEXT("Footprint_Min");
inline constexpr TCHAR FootprintMaxSocket[] = TEXT("Footprint_Max");
inline constexpr float FootprintMarginM = 0.25f; // a footprint's walls may differ from the polygon by this much, in or out

// Area centroid of a simple polygon (either winding), sim metres.
FVector2f PolygonCentroid(const TArray<FVector2f>& Polygon);

// A mesh point (the imported static mesh's local space, cm) in sim metres relative to the footprint centroid (x east, y north).
FVector2f MeshToSimLocal(const FVector& MeshLocalCm);

// A model stands this far below the lowest ground under its footprint, so a slope shows no gap under the plinth (m).
inline constexpr float GroundSinkM = 0.1f;

// The model's world transform for a building: pivot at the polygon's centroid, GroundM (metres) high.
FTransform PlacementFor(const TArray<FVector2f>& Polygon, float GroundM);

// Whether a model's footprint (its bounds in the mesh's local space, cm) belongs to the polygon: the model reaches every side
// of the polygon's bounding box to within InnerSlackM and goes past it by no more than OuterMarginM (eaves, porch, tower).
bool FitsPolygon(const TArray<FVector2f>& Polygon, const FBox& MeshBoundsCm, float OuterMarginM = 2.0f, float InnerSlackM = 0.25f);

// Whether a model belongs to a polygon. Without a footprint (the sockets are absent) this is FitsPolygon on the mesh bounds with
// its 2 m outer margin. With one, the footprint box (mesh space, cm, from the two sockets) is tested with FootprintMarginM both
// ways and the mesh bounds are not (they may reach further: eaves, steps, canopies).
bool FitsModel(const TArray<FVector2f>& Polygon, const FBox& MeshBoundsCm, const TOptional<FBox>& FootprintCm);
} // namespace ContentionBuildingModel
