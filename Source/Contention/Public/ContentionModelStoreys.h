#pragma once

#include "CoreMinimal.h"
#include "ContentionGarrisonWindows.h"

// The sim's storeys on a model's drawn floors (#1228, the #1199 follow-up). The sim's storey is garrison.floor_height_m (3.5 m) and the
// procedural shell draws it so: a window on each storey with its sill ShellWindowSillM over the floor, ShellWindowHeightM tall
// (ContentionBuildingMesh). A run-20 model (#683) draws its own floors, 2.84 m apart on the village houses, so a mark placed by the
// sim's storey (a wall opening, a ruin-kit wall decal, a hit's dust) stood over the model's upper windows. Garrisoned men already
// stand at the model's panes by storey (#708, ContentionGarrisonWindows::PaneLevels); this maps a height on a sim storey onto the
// same storey of the model, from the same panes: the shell's window onto the model's typical window of that storey, the floor and
// ceiling with it. The shell keeps 3.5 m (nothing here is used while it is drawn).
//
// Presentation only (CLAUDE.md rule 3): nothing here is read by the sim. Pure functions, tested.
namespace ContentionModelStoreys
{
// One drawn storey of a model, in metres over the building's ground: its floor, the sill and head of its typical window (the
// lower median of the panes of its band, so an entry window or a gable light does not move it) and its ceiling.
// FloorM <= SillM <= HeadM <= CeilingM.
struct FStorey
{
	float FloorM = 0.f;
	float SillM = 0.f;
	float HeadM = 0.f;
	float CeilingM = 0.f;
};

// A model's storeys, bottom up: one per band of its panes (PaneLevels: the bands garrisoned men are given). Empty when the model has
// no panes: then marks keep the sim's heights.
struct FStoreys
{
	TArray<FStorey> Storeys;
	bool IsEmpty() const { return Storeys.IsEmpty(); }
};

// The storeys of a model from its panes (as AContentionMapView::GetBuildingModelPanes gives them, world space), GroundCm the world
// height the heights are measured from (where a mark of height 0 is drawn), StoreyM the sim's storey and WallTopM the model's highest
// wall top over GroundCm (its massing's highest eaves; no ceiling is put over it unless a window is). Storey k's floor is its sill
// less the ground storey's sill (every storey of a run-20 model has the same sill over its floor); a storey's ceiling is the next
// one's floor, or, on the top one, its window head plus the shell's head room. Empty without panes, or when StoreyM leaves no room
// over the shell's window (it is data: combat_rules.json garrison.floor_height_m).
FStoreys FromPanes(TConstArrayView<ContentionGarrisonWindows::FPane> Panes, float GroundCm, float StoreyM, float WallTopM);

// A height LocalM over the floor of the sim's storey Storey, as drawn on the model: piecewise linear, the storey's floor onto the
// model storey's floor, the shell's sill and head onto the model's, StoreyM onto its ceiling (and past either end at one metre per
// metre). False when the model has no such storey: the caller keeps the sim's height.
bool MapHeight(const FStoreys& Model, int32 Storey, float LocalM, float StoreyM, float& OutM);

// A height over the building's ground in the sim's storeys (a ruin-kit wall decal's ZM): on storey floor(SimM / StoreyM).
bool MapSimHeight(const FStoreys& Model, float SimM, float StoreyM, float& OutM);

// Where a span of the sim's storey Storey (an opening, LowM to HighM over that storey's floor) is drawn on a model. InOutLowM and
// InOutHighM come in as the span in the sim's frame (the caller's) and are overwritten only when it is Mapped.
enum class ESpan : uint8
{
	Mapped,  // onto the model's storey: InOutLowM and InOutHighM are now its heights over the building's ground
	SimKept, // the model has no storeys (no Window_ sockets): the caller's sim heights stand, untouched
	Dropped  // the model draws no such storey (a half-down model keeps only its ground floor's windows): no wall to draw it on
};
ESpan MapSpan(const FStoreys& Model, int32 Storey, float LowM, float HighM, float StoreyM, float& InOutLowM, float& InOutHighM);
} // namespace ContentionModelStoreys
