#pragma once

#include "CoreMinimal.h"
#include "ContentionBuildingHud.h"
#include "ContentionBuildingMesh.h"
#include "simcore/grid.h"

class UStaticMesh;

// Garrisoned men at a model's drawn windows (#708, buildings.md 13). Presentation only (CLAUDE.md rule 3): the sim keeps every man at
// his slot cell's centre and its slot count is untouched; this only picks where on the model he is drawn.
//
// The procedural shell draws a window about every 4 m on every storey (ContentionBuildingMesh::WindowSpacingM, storey = the sim's
// floor height), and a man is drawn at his slot cell moved onto the wall (ContentionBuildingHud::WindowOffset). A run-20 model
// (#683) draws its own windows in its own places and storeys (2.84 m apart, not the sim's 3.5 m), so on a model the men stood in
// blank wall between them. The importer writes one socket per pane of the model's glass (tools/unreal/setup_building_windows.py:
// Window_00, Window_01, ...; X axis out of the glass, scale = pane width and height in metres), and every man inside is given one
// of those panes here (FWindowBook, #1202: a free pane before a shared one, and he keeps it while he holds his slot).
//
// Pure rules (no actor, no asset): the game reads the sockets into FPane, the sim's facade into FSlot and the men inside into
// FOccupant.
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
	float HeightM = 1.f; // #1226: the glass's height, for the window fire's pane on a half-down model
};

// A pane from its socket's world transform (the model component's GetSocketTransform): X axis out of the glass, scale X = width and
// scale Z = height in metres (building_r20.window_sockets).
FPane PaneFromSocket(const FTransform& SocketWorld);

// Every pane of a mesh's Window_ sockets (Window_00, Window_01, ... up to the first one missing), each socket placed through
// MeshToWorld as UE 5.8's UStaticMeshSocket::GetSocketTransform places it on a component (StaticMesh.cpp: "OutTransform =
// FTransform(RelativeRotation, RelativeLocation, RelativeScale) * MeshComp->GetComponentTransform();"): the one socket loop for
// the map view (AContentionMapView::GetBuildingModelPanes, the component's transform) and the tests (the mesh's own frame).
void MeshPanes(const UStaticMesh& Mesh, const FTransform& MeshToWorld, TArray<FPane>& Out);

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

// Where a man is drawn: the pane he stands at (an index into the panes; INDEX_NONE when there are none), the preference it was
// found by (FWindowBook's order of preference, 1..5; 0 with no pane), his spot at that pane (SpotAcross), his place (sim metres)
// and the height of his feet (world cm).
struct FPlace
{
	int32 Pane = INDEX_NONE;
	int32 Tier = 0;
	int32 Spot = 0;
	FVector2f AtM = FVector2f::ZeroVector;
	float FeetCm = 0.f;
};

// One man inside the building: his sim soldier id and the index of the slot he holds in the building's slot list (the FSlot array
// given to FWindowBook).
struct FOccupant
{
	uint32 Soldier = 0;
	int32 Slot = INDEX_NONE;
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
// The shell's window sill over its floor (ContentionBuildingMesh.cpp's house windows: `Floor * Spec.StoreyM + ShellWindowSillM`).
inline constexpr float ShellSillM = ContentionBuildingMesh::ShellWindowSillM;
// His feet this far under the bottom of the glass: under the shell's sill by as much as the shell stands him (WindowSillM over the
// floor) under it.
inline constexpr float FeetUnderSillM = ShellSillM - ContentionBuildingHud::WindowSillM;
// Pane bottoms (sills) within this of the lowest sill of a band are one storey of the model.
inline constexpr float LevelToleranceM = 0.6f;

// The model's storey of each pane: 0 for the lowest band of sills, 1 for the next, ... (a band starts at the first sill more than
// LevelToleranceM over the previous band's start).
TArray<int32> PaneLevels(TConstArrayView<FPane> Panes);

// Where the j-th man at one pane stands across its width, as a fraction of the width from its centre (along the wall, the tangent
// (-out.y, out.x)): the first at the centre, the next a third of the width to one side, the third a third to the other. A spot,
// once taken, is kept, so a man joining or leaving a pane moves nobody else at it. Spot j uses SpotAcross[j % NumSpots]: a fourth
// man at one pane would stand where the first does. A newcomer goes to a pane with the fewest men, so a pane gets a third man only
// when every pane has two: more men than village_house_1 (29 panes, 46 slots) or the farmhouse (30 panes, 50 slots) can hold.
inline constexpr float SpotAcross[] = {0.f, -1.f / 3.f, 1.f / 3.f};
inline constexpr int32 NumSpots = UE_ARRAY_COUNT(SpotAcross);

// The panes of one building and the men at them (#1202). A man is given a pane when he comes in and keeps it while he holds the
// same slot; when he leaves (or the sim moves him to another slot) his pane is free again and nobody else moves.
//
// A newcomer takes a free pane if there is one anywhere on the building, else the pane with the fewest men; among those, in this
// order of preference, the nearest one (to his slot cell's centre):
//   1. on his slot's face wall line, at his floor's storey of the model;
//   2. facing the same way (another wall line, e.g. the house behind a one-storey wing), at that storey;
//   3. on his wall line at the storey nearest his floor (a lower one on a tie);
//   4. anywhere at that storey; 5. anywhere.
// then the lowest pane index. At his pane he takes the lowest spot nobody there holds (SpotAcross).
//
// Determinism (review lesson 148): no map or pointer order. Update releases first, then places the newcomers in ascending soldier
// id, so the same sequence of Update calls gives every man the same pane and spot in every run, whatever order each call lists
// the men in.
class FWindowBook
{
public:
	FWindowBook() = default;
	FWindowBook(TArray<FPane> InPanes, TArray<FSlot> InSlots);

	// Brings the book to the men inside now: everyone held who is no longer listed, or is listed at another slot, is released; then
	// everyone listed and not held is placed. An entry whose slot is not an index into the slots is ignored; a soldier listed twice
	// counts once, at the lower slot. Returns whether anyone was placed or released. With no panes nobody is placed.
	bool Update(TConstArrayView<FOccupant> Inside);
	// The place of a man now held, else null.
	const FPlace* PlaceOf(uint32 Soldier) const;

	int32 NumPanes() const { return Panes.Num(); }
	int32 NumSlots() const { return Slots.Num(); }
	int32 MenInside() const { return Held.Num(); }
	// Panes with at least one man.
	int32 PanesUsed() const;
	// Men at a pane that holds more than one.
	int32 MenSharing() const;

private:
	struct FHeld
	{
		uint32 Soldier = 0;
		int32 Slot = INDEX_NONE;
		FPlace Place;
	};
	FPlace Place(int32 Slot) const;

	TArray<FPane> Panes;
	TArray<int32> Levels; // PaneLevels(Panes)
	TArray<FSlot> Slots;
	TArray<FHeld> Held;   // ascending soldier id
	TArray<int32> Men;    // per pane: the men held at it
};
} // namespace ContentionGarrisonWindows
