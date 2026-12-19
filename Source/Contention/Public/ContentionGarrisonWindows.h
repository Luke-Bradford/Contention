#pragma once

#include "CoreMinimal.h"
#include "ContentionBuildingHud.h"
#include "simcore/grid.h"

// Garrisoned men at a model's drawn windows (#708, buildings.md 13). Presentation only (CLAUDE.md rule 3): the sim keeps every man at
// his slot cell's centre and its slot count is untouched; this only picks where on the model he is drawn.
//
// The procedural shell draws a window about every 4 m on every storey (ContentionBuildingMesh::WindowSpacingM, storey = the sim's
// floor height), and a man is drawn at his slot cell moved onto the wall (ContentionBuildingHud::WindowOffset). A run-20 model
// (#683) draws its own windows in its own places and storeys (2.84 m apart, not the sim's 3.5 m), so on a model the men stood in
// blank wall between them. The importer writes one socket per pane of the model's glass (tools/unreal/setup_building_windows.py:
// Window_00, Window_01, ...; X axis out of the glass, scale = pane width and height in metres), and every slot of the building is
// given one of those panes here.
//
// Pure rules (no actor, no asset): the game reads the sockets into FPane and the sim's facade into FSlot.
namespace ContentionGarrisonWindows
{
inline constexpr TCHAR SocketPrefix[] = TEXT("Window_"); // tools/unreal/building_r20.py WINDOW_SOCKET
inline constexpr int32 MaxSockets = 100;                // Window_00 .. Window_99 (building_r20.MAX_WINDOWS)

// One drawn pane, in sim terms: its centre (sim metres), the bottom of the glass (world cm), its width along the wall (m) and the
// horizontal unit direction its glass faces (sim, outward).
struct FPane
{
	FVector2f AtM = FVector2f::ZeroVector;
	float BottomCm = 0.f;
	float WidthM = 1.f;
	FVector2f OutM = FVector2f(1.f, 0.f);
};

// A pane from its socket's world transform (the model component's GetSocketTransform): X axis out of the glass, scale X = width and
// scale Z = height in metres (building_r20.window_sockets).
FPane PaneFromSocket(const FTransform& SocketWorld);

// One garrison slot of the building (buildings.md 1: a facade cell on a floor): the cell's centre (sim metres), the outward normal of
// the face it belongs to (BuildingInfo::faceNormal; for a cell with no face, the shell's WindowOffset direction), that face's
// corners (FaceFromM == FaceToM when it has none) and the floor (0 = ground).
struct FSlot
{
	FVector2f CellM = FVector2f::ZeroVector;
	FVector2f OutM = FVector2f(1.f, 0.f);
	FVector2f FaceFromM = FVector2f::ZeroVector;
	FVector2f FaceToM = FVector2f::ZeroVector;
	int32 Floor = 0;
};

// Where the man of a slot is drawn: the pane he stands at (an index into the panes; INDEX_NONE when there are none), the preference
// it was found by (Assign's 1..5, 0 with no pane), his place (sim metres) and the height of his feet (world cm).
struct FPlace
{
	int32 Pane = INDEX_NONE;
	int32 Tier = 0;
	FVector2f AtM = FVector2f::ZeroVector;
	float FeetCm = 0.f;
};

// A pane counts as on a face's wall line when its glass is this close to the line (the run-20 panes sit 0.28 m in) and no further
// than this past either end of it.
inline constexpr float OnLineM = 0.75f;
// The run-20 panes sit this far inside the wall line (measured on village_house_1 and the farmhouse: glass at 497.72 m on a wall at
// 498 m).
inline constexpr float ModelPaneInsetM = 0.28f;
// The man stands this far out from the glass: as deep in the wall as the shell draws him (his cell's centre, half a cell from the
// wall line, moved WindowInsetM toward it), so he shows in the model's window as he did in the shell's.
inline constexpr float StandOutM = ModelPaneInsetM - (0.5f * static_cast<float>(simcore::kCellSizeM) - ContentionBuildingHud::WindowInsetM);
// The shell's window sill over its floor (ContentionBuildingMesh.cpp's house windows: `Floor * Spec.StoreyM + 0.9f`).
inline constexpr float ShellSillM = 0.9f;
// His feet this far under the bottom of the glass: under the shell's sill by as much as the shell stands him (WindowSillM over the
// floor) under it.
inline constexpr float FeetUnderSillM = ShellSillM - ContentionBuildingHud::WindowSillM;
// Pane bottoms (sills) within this of the lowest sill of a band are one storey of the model.
inline constexpr float LevelToleranceM = 0.6f;

// The model's storey of each pane: 0 for the lowest band of sills, 1 for the next, ... (a band starts at the first sill more than
// LevelToleranceM over the previous band's start).
TArray<int32> PaneLevels(TConstArrayView<FPane> Panes);

// The place of every slot. A slot takes, in this order of preference, the nearest pane (to its cell centre):
//   1. on its face's wall line, at its floor's storey of the model;
//   2. facing the same way (another wall line, e.g. the house behind a one-storey wing), at that storey;
//   3. on its wall line at the storey nearest its floor (a lower one on a tie);
//   4. anywhere at that storey; 5. anywhere.
// Slots that share a pane stand side by side across its width, in slot order (the same men on every frame and every run).
TArray<FPlace> Assign(TConstArrayView<FPane> Panes, TConstArrayView<FSlot> Slots);
} // namespace ContentionGarrisonWindows
