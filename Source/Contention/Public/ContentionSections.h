#pragma once

#include "CoreMinimal.h"
#include "simcore/world.h"

// Buildings drawn by section from the sim (#852, docs/design/destruction-v2.md 11). The sim owns every section and roof cell
// (state, hit point u, fallen); this module only follows it: it dedupes the events by (tick, seq), coalesces them per section
// per frame, rebuilds a building from the read API (11.3) when its revision moves, and hands each changed piece to a presenter.
// Pure functions and small containers, tested; nothing here reads a mesh back and nothing changes a sim result (CLAUDE.md rule 3).
namespace ContentionSections
{
enum class ESectionState : uint8 { Intact = 0, Holed = 1, Breached = 2, Fallen = 3 };
enum class ERoofState : uint8 { Intact = 0, Holed = 1, Open = 2 };

// A wall section (building, facade cell, storey) or a roof cell (building, cell) as one key. Cells and storeys fit their fields on
// any map the sim accepts (cells under 65536, storeys under 256).
uint64 SectionKey(uint32 Building, int32 CellX, int32 CellY, int32 Storey);
uint64 RoofKey(uint32 Building, int32 CellX, int32 CellY);

// The section frame of 11.1: origin on the wall line at the bay's start, unit tangent along the face, outward unit normal,
// and the height of the storey's floor above the building's ground. Sim metres, x east, y north.
struct FSectionFrame
{
	FVector2f OriginM = FVector2f::ZeroVector;
	FVector2f TangentM = FVector2f(1.f, 0.f);
	FVector2f NormalM = FVector2f(0.f, -1.f);
	float BaseHeightM = 0.f;
	float WidthM = 2.f;
};
// From the face's two ends (sim metres), the outward normal (the sim's faceNormal), the bay cell's centre and the storey.
// False for a zero-length face.
bool MakeFrame(FVector2f FaceA, FVector2f FaceB, FVector2f OutwardNormal, FVector2f BayCentreM, int32 Storey, float StoreyM,
	FSectionFrame& Out);

// One section as the sim reports it.
struct FSectionRec
{
	int32 CellX = 0, CellY = 0, Storey = 0;
	uint32 Face = 0, Bay = 0;
	ESectionState State = ESectionState::Intact;
	uint8 U = 0; // decimetres from the bay's start, 0..20
	bool operator==(const FSectionRec& O) const
	{
		return CellX == O.CellX && CellY == O.CellY && Storey == O.Storey && Face == O.Face && Bay == O.Bay && State == O.State && U == O.U;
	}
};
struct FRoofRec
{
	int32 CellX = 0, CellY = 0;
	ERoofState State = ERoofState::Intact;
	bool operator==(const FRoofRec& O) const { return CellX == O.CellX && CellY == O.CellY && State == O.State; }
};

// What one building shows now. Only pieces that differ from intact are kept (a fallen section is kept as Fallen).
struct FBuildingSections
{
	TMap<uint64, FSectionRec> Sections;
	TMap<uint64, FRoofRec> Roofs;
	int32 BuildingState = 0;
	int32 FloorsStanding = 0;
	uint32 Revision = 0;
	bool operator==(const FBuildingSections& O) const; // the pieces, state and storeys (not the revision)
};

// building-fire.md 8, the roof contract: from fire stage 3 every roof cell of the building reads open, whatever roofState says
// (later roof hits still emit RoofDamaged, for the marks only). The whole roof is then gone, so the grey box lays no hole marker
// on any cell (RoofMarkerM).
ERoofState DrawnRoof(ERoofState Sim, int32 FireStage);

// 11.3: the building's state as the read API reports it right now, every section and roof cell (each roof cell as DrawnRoof draws
// it). Empty (and false) when the sim has no sections (the destruction_v2 block is absent) or b is out of range.
bool ReadBuilding(const simcore::World& World, uint32 B, FBuildingSections& Out);

// Follows the sim's events of a run. Feed Accept every event of every step in order; each frame call TakeDirty once.
class FLedger
{
public:
	// One piece that changed since the last TakeDirty: the latest state of a section or roof cell, coalesced.
	struct FDirty
	{
		bool bRoof = false;
		uint32 Building = 0;
		FSectionRec Section;
		FRoofRec Roof;
	};
	struct FFrame
	{
		TArray<FDirty> Pieces;      // in key order, so the same events always draw the same way
		TArray<uint32> Rebuild;     // buildings to rebuild whole from ReadBuilding (a floor or a state change, or a stale revision)
	};

	// False when the event was already seen (same tick and seq), is not a destruction v2 event (or BuildingDamaged below state 3, or
	// BuildingFire other than stage 3), or does not fit the key (building or cell past 16 bits). BuildingDamaged at state 3 or more and
	// BuildingFire at stage 3 are deduped like the rest and only ask for a whole read; the dedupe runs before anything else
	// changes. The state of a piece only rises.
	bool Accept(const simcore::CombatEvent& E);
	// The coalesced changes since the last call; clears them. A building in Rebuild is not in Pieces (its rebuild covers them).
	FFrame TakeDirty();
	// The sim's buildingRevision moved without an event reaching us (a load, a snapshot, a reset): rebuild that building.
	void MarkStale(uint32 Building) { StaleBuildings.Add(Building); }
	// True when an event of this building waits for TakeDirty (its pieces will be drawn from it, so the revision need not be read).
	bool HasPending(uint32 Building) const;
	// Forget everything: a reset or a new battle (events of the new run are new even if (tick, seq) repeats).
	void Reset();

	int32 AcceptedCount() const { return Accepted; }
	int32 DuplicateCount() const { return Duplicates; }

private:
	TSet<TTuple<uint64, uint32>> Seen; // (tick, seq), pruned to the last PruneTicks ticks
	simcore::Tick NewestTick = 0;
	TMap<uint64, FDirty> Pending;
	TSet<uint32> StaleBuildings;
	int32 Accepted = 0, Duplicates = 0;
};

// What a presenter is asked to draw for one wall section (11.4). The art fills a presenter; the grey box is AContentionMapView's.
struct FSectionDraw
{
	uint32 Building = 0;
	FString BuildingId;
	FString Construction;   // the building's wall family / look (the art picks the `holed` and `breached` pieces from it)
	FSectionFrame Frame;
	ESectionState State = ESectionState::Intact;
	uint8 U = 0;
	int32 Storey = 0;
	uint32 Face = 0, Bay = 0;
	uint32 CosmeticSeed = 0; // hash(map id, building id, section id): stable across replays and reloads
};
struct FRoofDraw
{
	uint32 Building = 0;
	FString BuildingId;
	FString Construction;
	int32 CellX = 0, CellY = 0;
	FVector2f CellMinM = FVector2f::ZeroVector; // the cell square [x, x + 2] x [y, y + 2], sim metres
	float TopM = 0.f;                           // the roof surface at the cell's centre over the building's ground
	FVector2f SlopeM = FVector2f::ZeroVector;   // the roof's rise per metre there along sim x and y (#1199: a model's pitched roof; 0 on the shell)
	ERoofState State = ERoofState::Intact;
	bool bRoofGone = false; // the whole roof is gone: !RoofStanding (the fire has fallen, or the building is drawn in state 2 or more)
	bool bOffRoof = false;  // #1199: the building is drawn by a model whose roof does not cover this cell: nothing to mark here
	uint32 CosmeticSeed = 0;
};
class IPresenter
{
public:
	virtual ~IPresenter() = default;
	// Replace whatever was drawn for this section (intact: nothing, fallen: nothing) with the piece for its state.
	virtual void DrawSection(const FSectionDraw& Draw) = 0;
	virtual void DrawRoofCell(const FRoofDraw& Draw) = 0;
	// Remove everything drawn for the building (before a whole rebuild, and at a ruin).
	virtual void ClearBuilding(uint32 Building) = 0;
};

// What the grey-box draws for a section: the opening's size and place in the section frame (11.4 table). Pure, so it is tested.
struct FOpening
{
	bool bDrawn = false;
	float AlongM = 0.f;   // centre along the bay from its start
	float UpM = 0.f;      // centre above the storey base
	float WidthM = 0.f;
	float HeightM = 0.f;
};
FOpening OpeningFor(ESectionState State, int32 Storey, uint8 U);
// A roof cell's opening: the side of the square (0 intact, 1 m holed, 2 m open).
float RoofOpeningM(ERoofState State);
// The hole marker the grey box lays over a roof cell: RoofOpeningM of its state, none off a model's roof (bOffRoof), and none once the whole roof is gone (fire stage
// 3+: the building is drawn in its burnt state, 2 or more, which draws what is left of the roof; a marker would be a dark lid over
// the fire).
float RoofMarkerM(const FRoofDraw& Draw);

// Whether a building has a roof to mark (#616): the roof stands while the building is drawn in state 0 or 1 (buildings.md 19.1: from
// state 2, structural, the upper floor and the roof are gone; state 3 adds the fallen half) and its fire has not fallen
// (building-fire.md 8, bFireRoofGone = ContentionBuildingFire::RoofGone of its stage). A grey-box roof marker drawn past that hangs
// in the air over the ruin.
bool RoofStanding(int32 DrawnState, bool bFireRoofGone);

// A stable seed: hash(map id, building id, section id), identical across replays and reloads.
uint32 CosmeticSeed(const FString& MapId, const FString& BuildingId, const FString& PieceId);
FString SectionIdString(const FString& BuildingId, uint32 Face, uint32 Bay, int32 Storey); // "<id>/w<f>.<j>.<k>"
FString RoofIdString(const FString& BuildingId, int32 CellX, int32 CellY);                  // "<id>/r<x>.<y>"

// Debug line per building, e.g. "WP 48 (2h 1b) RP 8 (1) FP 12,0": the sum of every section's points (how many are holed, breached), the sum of
// roof-cell points (how many cells have any), and the points of each storey.
FString DebugPoints(const simcore::World& World, uint32 B);

// Applies one coalesced piece to a building's model (what a presenter that keeps no state of its own would hold). States only rise.
void ApplyDirty(FBuildingSections& Into, const FLedger::FDirty& Piece);
} // namespace ContentionSections
