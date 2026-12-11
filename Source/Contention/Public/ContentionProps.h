#pragma once

#include "CoreMinimal.h"
#include "simcore/grid.h"

// Where a map prop (#307, docs/design/props.md 8) is drawn: pure functions of the cells the sim gave it
// (simcore::MapProp::cells) and the drawn mesh's footprint. Nothing here reads a file or feeds the sim (CLAUDE.md
// rule 3); AContentionMapView turns the results into instances, ContentionPropsTests.cpp tests them. Positions are sim
// metres (x east, y north); yaws are sim yaws (degrees from +x toward +y), as in ContentionDressing::FInstance.
namespace ContentionProps
{
// The feature values a map prop's cells carry (simcore::MapProp::type).
inline bool IsProp(simcore::Feature F)
{
	return F == simcore::Feature::Vehicle || F == simcore::Feature::Shed || F == simcore::Feature::Pile
		|| F == simcore::Feature::Bales || F == simcore::Feature::Fence;
}

// How far a dressed prop may overhang its cells' bounding box on each side (props.md 8).
inline constexpr float OverhangM = 0.3f;

// One straight fence panel run, sim metres.
struct FSegment
{
	FVector2f From = FVector2f::ZeroVector;
	FVector2f To = FVector2f::ZeroVector;
};

// Fence panels along a line prop's cells, given in walk order (props.md 2: road and track gaps already removed).
// Consecutive cells that touch (also diagonally) are joined centre to centre; each run of touching cells is carried on
// half a cell past its end cells, so a fence stops at the edge of a road gap rather than at a cell centre. A lone cell
// gets one cell-long panel through its centre, along the fence's overall direction (first to last cell), or along x.
TArray<FSegment> FenceSegments(TConstArrayView<FIntPoint> Cells);

// The axis-aligned bounding box of the cells, sim metres (a cell (x, y) covers [2x, 2x + 2] x [2y, 2y + 2]).
FBox2f CellBox(TConstArrayView<FIntPoint> Cells);

// A shed this close to a road or track (cells, Chebyshev, from any of its cells) faces it: a bus shelter opens onto the
// road. Props keep one free cell from roads (props.md 4), so a garden shed further in still faces its house.
inline constexpr int32 RoadReachCells = 2;

// The centre (sim metres) of the road or track cell nearest the cells' bounding-box centre, within ReachCells of any of
// them; false if there is none. Ties go to the first in row order (y, then x), so the answer is stable.
bool NearestRoad(const simcore::GameplayGrid& Grid, TConstArrayView<FIntPoint> Cells, int32 ReachCells, FVector2f& Out);

// Where a polygon prop's mesh goes.
struct FPlacement
{
	FVector2f CentreM = FVector2f::ZeroVector;
	float YawDeg = 0.f; // sim yaw
	float Scale = 1.f;  // uniform; below 1 only when the mesh would overhang the box by more than OverhangM
};

// Centres a mesh whose footprint at yaw 0 is MeshSizeM (sim x by sim y, metres) on Box, its long side along the box's
// long side (a square box allows all four quarter turns). The mesh's front is its +y side at yaw 0: with FaceToward set,
// the allowed turn whose front points most toward that point wins (a shed's door faces the nearest house); otherwise
// Hash picks one, so the same prop always looks the same. The mesh shrinks (never grows) to keep within the box plus
// OverhangM a side.
FPlacement Fit(const FBox2f& Box, FVector2f MeshSizeM, uint32 Hash, const FVector2f* FaceToward = nullptr);

// How a map prop is drawn in a sim state (#615, destruction.md 4, 16): its standing mesh moved, never a new mesh (the
// assets have no state meshes yet). Squash: flattened / scattered / crushed, the mesh squashed to HeightRatio of its
// height and spread a little; Flip: rolled over about its long axis; Hide: burnt or gone.
enum class EStateLook : uint8 { Stand, Squash, Flip, Hide };

// The look of a state id ("flipped", "burnt", ...). `bGone` is the rules' own `gone` flag; HeightRatio the state row's
// height over the standing row's (1 = no change): below 0.95 the prop is squashed.
CONTENTION_API EStateLook StateLook(const FString& StateId, bool bGone, float HeightRatio);

// The transform of a prop whose standing transform is `Base` in `Look`. `LocalBounds` are its mesh's own bounds (before
// Base's scale and rotation): a flip turns it about the middle of its long horizontal side, so any pivot lands it on its
// back at the same height.
CONTENTION_API FTransform StateTransform(const FTransform& Base, EStateLook Look, float HeightRatio, const FBoxSphereBounds& LocalBounds);
} // namespace ContentionProps
