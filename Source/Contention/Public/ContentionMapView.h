#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ContentionBuildingMesh.h"
#include "ContentionBuildingModel.h"
#include "ContentionConstruction.h"
#include "ContentionDestructionFx.h"
#include "ContentionDressing.h"
#include "ContentionGarrisonWindows.h"
#include "ContentionModelStoreys.h"
#include "ContentionSections.h"
#include "ContentionStartZones.h"
#include "ContentionTerrainMesh.h"
#include "ContentionAlloy.h"
#include "ContentionTread.h"
#include "ContentionGroundDamage.h"
#include "ContentionRuinFire.h"
#include "simcore/data.h"
#include "simcore/grid.h"

#include "ContentionMapView.generated.h"

namespace ContentionPasture
{
struct FMoisture;
}
class UActorComponent;
class UHierarchicalInstancedStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMeshComponent;
class UProceduralMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;

// Draws the map the sim is running on as a grey box (#91, docs/design/maps.md "Drawing it"):
// - ground: the sim's grid, coloured by terrain class at each cell's height (ContentionMapMesh::BuildGround);
// - hedges and walls: one block per feature cell of the sim's grid, so gaps are exactly where the sim has them;
// - map props (#307): a block per prop cell coloured by type, fences a thin panel along their cells;
// - buildings: each map polygon extruded to its height, coloured by kind;
// - start zones: outlines in the side's faction colour (data/factions.json "colour"), for the opening only (#1137,
//   ContentionStartZones): faded out on vfx.json start_zones' times, then hidden.
// With the dressing assets (#222, tools/unreal/setup_dressing.py) and data/maps/<map>/dressing.json, hedges, walls and
// buildings are drawn as real objects on exactly the same cells (ContentionBuildingMesh, ContentionDressing), and trees,
// poles and small props are scattered by the plan's rules; map props are their assets on their cells (ContentionProps).
// Without them (or with -ContentionGreyBox): the grey box above.
// Everything is read from UContentionSimSubsystem (grid, building list, scenario sides) when the actor begins play; no
// map file is parsed here, and nothing here feeds back into the sim (CLAUDE.md rule 3). Only the ground has collision,
// for camera height and the player's clicks.
UCLASS()
class CONTENTION_API AContentionMapView : public AActor, public ContentionSections::IPresenter
{
	GENERATED_BODY()

public:
	AContentionMapView();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	// Layered ground material for the lit terrain (#221). If it is missing the ground is drawn as the grey box.
	static const TCHAR* const TerrainMaterialPath;

	// Height (m, not lifted) of the ground as drawn under sim point (X, Y): the lit terrain's surface (with its cosmetic
	// undulation) or the grey box's. What stands on the ground uses this so it meets the drawn surface.
	// With the sim's crater depth and rubble spill added (#853): the man in a crater stands in it.
	float DrawnGroundM(float XMetres, float YMetres) const;
	// The same with the sim's grid given (#1235: the track contact asks thousands of times a tick; no subsystem lookup each time).
	float DrawnGroundM(const simcore::GameplayGrid& Grid, float XMetres, float YMetres) const;
	// The drawn ground's wetness (0 dry .. 1 wet) under sim point (X, Y) (#1229, for the plate marks): Brodek Vale's substrate
	// moisture (moisture.bin, the plant pass's) or, on a map drawn with the baked mask, its Moisture channel (#883, what M_Terrain
	// darkens); 0 (dry) without either.
	float GroundWetness(float XMetres, float YMetres) const;
	// Ground damage (#853, destruction-v2.md 9, 11.4): cells whose offset the sim may have changed (a CellDamaged, or a building at
	// state 3-4 whose door cells take the spill) are read again from World::groundOffsetCm in the next Tick, and the fine tiles
	// over them rebuilt, TilesPerFrame a frame. groundRevision() catches up a view that missed the events (a loaded game).
	void NoteGroundCell(int32 X, int32 Y);
	void NoteGroundBuilding(uint32 Building);
	// Look-dev (Contention.GroundDemo): this view's offset for a cell, as if the sim had given it (not sim state; the next
	// full read of the sim's offsets replaces it).
	void DemoGroundCell(int32 X, int32 Y, int32 Cm);
	// What the ground has drawn: fine tiles standing, rebuilt so far, waiting; the worst CPU time one frame spent on them (ms).
	int32 GetGroundTilesDrawn() const { return GroundTiles.Num(); }
	int32 GetGroundTileBuilds() const { return GroundTileBuilds; }
	int32 GetGroundTilesWaiting() const { return GroundQueue.Num(); }
	float GetGroundWorstFrameMs() const { return GroundWorstFrameMs; }
	// Look-dev and tests: the cell offsets as the view holds them.
	const ContentionGroundDamage::FOffsets& GetGroundField() const { return GroundField; }

	// Gaps blown by breaching charges so far, as drawn (engineers.md 7, #450): the number of World::breaches() entries
	// applied. The view follows the sim's list every frame, so a battle loaded with gaps already in it draws them too.
	int32 GetBreachesApplied() const { return BreachesApplied; }

	// Building damage (#297): the state building `Index` (sim index) is drawn in, -1 if it is not drawn; and its spec.
	int32 GetBuildingStateDrawn(int32 Index) const;
	const ContentionBuildingMesh::FBuildingSpec* GetBuildingSpec(int32 Index) const;
	// #713 (construction.md 7.3): the colours of building `Index`'s collapse dust, in order (its skin's, then its structure's), as
	// vfx.json surface colours (linear); empty when it has no construction record (the plaster dust as before).
	void GetCollapseDust(int32 Index, TArray<FLinearColor>& Out) const;
	// The sim's fallen half of a building (ContentionBuildingModel::HalfLow / HalfHigh), HalfNone when none fell or the sim has no
	// faces for it; when its state is forced (look-dev), the forced half (HalfNone unless one was given). Also where #1227's
	// collapse dust rolls out at state 3.
	uint8 FallenHalfOf(int32 Index) const;
	// #713: the map's construction records (empty without data/constructions.json or a dressed map).
	const ContentionConstruction::FTable& GetConstructions() const { return Constructions; }
	// Building fire (#1073): bumped every time building `Index` is drawn anew (DrawBuilding), so the fire's window anchors are
	// remade when the drawn kit changes, even at the same state and storeys; -1 if it is not drawn.
	int32 GetBuildingDrawSerial(int32 Index) const;
	// #1226: the half of building `Index` drawn fallen (ContentionBuildingModel::HalfLow / HalfHigh) while it is drawn at state 3 (by
	// its half-down model or by the shell and ruin kit), else HalfNone.
	uint8 GetBuildingFallenHalfDrawn(int32 Index) const;
	// The window fire's anchors in the openings of building `Index`'s drawn ruin kit (ContentionRuinFire::KitAnchors over its
	// wall and breach groups): false when its walls are not the kit's (an intact model, the procedural shell, no kit drawn).
	bool GetKitOpenings(int32 Index, TArray<ContentionRuinFire::FAnchor>& Out) const;
	// #1105: every instanced group of building `Index`'s drawn ruin kit (piece id and world transforms), in KitParts order: the
	// groups GetKitOpenings and SetKitStreakData number.
	void GetKitPieces(int32 Index, TArray<ContentionRuinFire::FKitGroup>& Out) const;
	// #1105: the windows building `Index`'s procedural mesh draws (ContentionBuildingMesh::FWindowFrame), null when it is not drawn by
	// the procedural mesh (an intact model, the grey box, not drawn).
	const TArray<ContentionBuildingMesh::FWindowFrame>* GetWindowFrames(int32 Index) const;
	// #1105: Codex's soot on the opaque wall slot (M_Ruin_<family>) of building `Index`'s kit wall and breach groups with openings:
	// M_Streak_<family> with the piece's FirstTile and WindowCount and ten floats per instance (bOn), or the kit's own material
	// back (off). Returns the groups wearing it; 0 when off, when the kit is not drawn or M_Streak is not built
	// (tools/unreal/setup_hearth.py). The dust skirt keeps its material.
	int32 SetKitStreak(int32 Index, bool bOn);
	// Whether building `Index`'s kit wears M_Streak now (the one record of it: a redraw or CharBuilding clears it).
	bool HasKitStreak(int32 Index) const;
	// The ten floats (Coat0..4, Heat0..4) of every instance of group Group (GetKitOpenings' FAnchor::Group) wearing M_Streak, in
	// instance order, uploaded once.
	void SetKitStreakData(int32 Index, int32 Group, TConstArrayView<float> Data);
	// The run-20 model standing for building `Index` (#683: drawn at the intact state when imported and fitting), else null.
	UStaticMeshComponent* GetBuildingModel(int32 Index) const;
	// The panes of that model's glass, from its Window_00.. sockets in order (tools/unreal/setup_building_windows.py), in world space;
	// empty when no model draws it or the model has no sockets. The garrison's windows (#708) and the window fire on a half-down model
	// (#1226) both read them here.
	void GetBuildingModelPanes(int32 Index, TArray<ContentionGarrisonWindows::FPane>& Out) const;
	// Look-dev (Contention.BuildingState): draw building `Index` in `State` whatever the sim says; a negative state ends it. At state 3
	// `Half` (ContentionBuildingModel::HalfLow / HalfHigh) is the half drawn fallen (#1226: both authored halves without a fight).
	void ForceBuildingState(int32 Index, int32 State, uint8 Half = ContentionBuildingModel::HalfNone);
	// Look-dev (Contention.TreeState): draw lone tree `Index` (sim index) in `State` (0..3) falling toward `Dir` (0..7) whatever
	// the sim says; a negative state ends it. Not sim state: nothing reads it.
	void ForceTreeState(int32 Index, int32 State, int32 Dir);

	// Destruction B (#616, destruction.md 11): the cosmetic layer's hooks into what this view draws. Nothing here is read by the sim.
	// An impact at ImpactM (sim metres) marks the building section nearest it: 1 -> a scorch over the wall, 2 -> a hole piece in it.
	// False when no building is within MarginM of the impact (a blast inside a footprint always marks).
	bool MarkSection(FVector2f ImpactM, float MarginM);
	// The middle of the face `Face` of building `Building` (sim index), as a mark of 2: the sim holed that face.
	bool MarkFaceHoled(int32 Building, int32 Face);
	// The sim metres of the middle of a building's face; false for a building that is not drawn or a bad face.
	bool FaceMiddle(int32 Building, int32 Face, FVector2f& OutM) const;

	// Buildings by section (#852, destruction-v2.md 11): the sim's section events come in through AcceptSectionEvent (dedupe by
	// (tick, seq); true when the event is new), and each Tick the changed sections and roof cells are drawn through the presenter
	// (this actor is the grey-box one until Codex's section kit fills ContentionSections::IPresenter).
	bool AcceptSectionEvent(const simcore::CombatEvent& E) { return SectionLedger.Accept(E); }
	// Where a hit lands, for the cosmetic marks: the point on the building's wall (at the storey's aim height) or roof, in world cm.
	// On a building drawn by its model (#1199) the roof is the model's (its dressing parts): false off the model, and a wall point
	// stays under the model's wall top there.
	bool BuildingSurfacePoint(uint32 Building, bool bRoof, FVector2f AtM, int32 Storey, FVector& OutWorld) const;
	// What the grey box has drawn: sections, roof cells (the tests and the -ContentionSeconds line read these).
	int32 GetSectionPiecesDrawn() const { return SectionPiecesDrawn; }
	int32 GetSectionRebuilds() const { return SectionRebuilds; }
	int32 GetSectionPiecesOffModel() const { return SectionPiecesOffModel; }
	int32 GetSectionPiecesOnStoreys() const { return SectionPiecesOnStoreys; }
	// ContentionSections::IPresenter, the grey box: a dark opening box per holed or breached section, a dark square per holed
	// or open roof cell; a fallen section is hidden; state 4 keeps the ruin.
	virtual void DrawSection(const ContentionSections::FSectionDraw& Draw) override;
	virtual void DrawRoofCell(const ContentionSections::FRoofDraw& Draw) override;
	virtual void ClearBuilding(uint32 Building) override;
	// Look-dev (Contention.SectionDemo): draws demo openings on a building without a fight. Not sim state. With a storey (0 or more,
	// #1228) every demo section is on that storey instead of the default mix.
	void DemoSections(uint32 Building, int32 OnStorey = INDEX_NONE);
	// A world-space decal on the scenery: a wall decal of the ruin kit ("soot_plume", "shell_pocks_small") facing In (a world
	// direction, from the surface into it), scaled; owned by this actor. Null when the kit's decal is not imported.
	class UDecalComponent* AddMarkDecal(FName Id, const FVector& WorldAt, const FVector& Into, float Scale, float Opacity, float FadeAfterS);
	// A tinted shape material for debris (the grey box's material with a colour).
	UMaterialInterface* DebrisMaterial(const FLinearColor& Colour) { return Tinted(Colour); }
	UStaticMesh* DebrisCube() const { return Cube; }
	// Foliage shake: blasts at AtM (sim metres) from StartS (game seconds). The view tilts the trees of woods, the lone trees and
	// the hedge cells within RadiusM of each live blast while it lasts, and puts them back (the sim's state wins at every swap).
	struct FShakeSource
	{
		FVector2f AtM = FVector2f::ZeroVector;
		float StartS = 0.f;
	};
	void ShakeFoliage(TConstArrayView<FShakeSource> Sources, float Now, float RadiusM, float DurationS);
	int32 ShakenNow() const { return Shaken.Num(); } // plants tilted this frame
	// Crown fade (#309, ContentionCrownFade): every standing tree whose crown is between Camera and one of Targets (world cm,
	// the units the player sees) is swapped for a see-through copy, faded in and out over a few frames. Call once a frame.
	void FadeCrowns(TConstArrayView<FVector> Targets, const FVector& Camera, float DeltaSeconds);
	int32 CrownsFadedNow() const { return FadedCrowns.Num(); } // trees drawn see-through this frame (fading in or out)
	int32 CrownsFadedMost() const { return CrownsFadedPeak; }  // the most at once so far

	// Start-zone outlines (#1137, ContentionStartZones): the one switch a deployment phase (#286) uses. Held: drawn at full strength,
	// whenever it is called (before the first Tick, or after they faded: they are shown again). Released: the opening's fade runs again,
	// counted from that battle second. A battle starts not held, so releasing then changes nothing; a phase holds them for as long as it
	// lasts and releases them once.
	void SetStartZonesHeld(bool bHeld);

	// #1188: the Vale ground's material pass (the turnouts' wheel paths and broken turf) on or off in a running game, for the A/B.
	// False when this view has no traffic mask (not Vale, or the ground material without the reader).
	bool SetValeTrafficOn(bool bOn);
	// #1251 trial (Contention.ValeAlder): draw Vale's oaks, shrubs, grass and hedges with Codex's Alder meshes (true) or the Bough
	// and Wattle ones (false), swapping the mesh of every instanced component that draws one, in place (same instances, same
	// transforms; the two sets share names, heights and pivots). False with OutReport saying why when nothing can be swapped (not
	// Vale, or Alder not imported); else OutReport counts the components and instances swapped.
	bool SetValeAlder(bool bOn, FString& OutReport);

	// #1234, Vale ground trials (Contention.ValeGround, -ContentionValeGround=<tag>). SetValeGroundVariant draws the maps imported
	// under Tag (ContentionPasture::GroundVariantNames; an empty tag: the material's own maps) through the same material, scans and
	// traffic pass; with bApply false it only loads them. HoldS > 0 keeps every mip of the two maps resident for that many seconds, for
	// stills that pair two deliveries in one run (a map swapped in mid-run is otherwise still streaming in). False, with Error set,
	// when this view has no Vale ground instance or the maps are not imported. SetValeGroundTint sets RutTint or ApronTint.
	bool SetValeGroundVariant(const FString& Tag, bool bApply, float HoldS, FString& Error);
	bool SetValeGroundTint(FName Parameter, const FLinearColor& Tint);
	// The maps drawn now, their resident mips and memory, and the RHI's texture memory, for the trial's log.
	FString DescribeValeGround() const;

	// #1235, Codex's Ardent track contact (ContentionTread, ContentionMapViewTread.cpp). TreadBed: what a print lands on at a sim point
	// (the grid's class and feature, a ploughed field from the dressing paint's field kind). HasTreadPass: the Vale ground instance's
	// material has the tread pass (tools/unreal/import_vale_ground.py binds tools/art/court/tread_material.py). SetTreadPass sets its
	// TreadMask, TreadArea and TreadAmount (0 draws the ground as without the pass).
	ContentionTread::EBed TreadBed(float XMetres, float YMetres) const;
	bool HasTreadPass() const;
	void SetTreadPass(UTexture2D* Mask, const FLinearColor& Area, float Amount);
	// The planting's grass and rush clumps on the pages under Inked pressed down (ContentionTread::BendScale of Pressure at each root,
	// ContentionTread::FLayer::Pressure), those on the pages under Cleared stood up again. Only the clumps whose shape changes are
	// moved. Returns the clumps moved.
	//
	// #1285, the Strike stems trial (Contention.TreadStrike bit 1; ContentionTread::StrikeBrush): with Stems, each observed pose of
	// this tick (map x, y, yaw) first brushes the clumps within its reach (each keeps the most it was brushed and that pose's heading,
	// until its page is cleared), then every clump on a page touched, inked or brushed is shaped by ContentionTread::StrikeLoad of its
	// wheel and brush (ContentionTread::StrikeScale, laid along the heading past StrikeLayFrom). A clump whose page holds no retained
	// ink (HasPage false) stands: the brush lasts only as long as the page it lies on.
	struct FTreadStems
	{
		TConstArrayView<FVector3d> Poses;
		TFunctionRef<bool(FVector2f AtM)> HasPage;
	};
	int32 PressTreadPlants(TFunctionRef<float(FVector2f AtM)> Pressure, TConstArrayView<FBox2f> Inked, TConstArrayView<FBox2f> Cleared,
		const FTreadStems* Stems = nullptr);
	// #1285, the Strike soil trial (Contention.TreadStrike bit 2): the Alloy trial's fine tiles (ContentionMapViewAlloy.cpp) under
	// new ink or cleared pages are built again, each at most every ContentionTread::StrikeTileGapS, with the ground sunk by ContentionTread::StrikeDepthM
	// of the battle view's layer (AContentionBattleView::TreadDepthLayer). Only the fine strip has the vertices for it; DrawnGroundM
	// (the hull's seat, the plants, everything else) does not see it, and a tile edge against a coarse tile does not sink.
	void QueueTreadTiles(TConstArrayView<FBox2f> Ink, TConstArrayView<FBox2f> Cleared);
	FString TreadTileSummary() const;
	// Every pressed clump stood up (the layer cleared or turned off). Returns the clumps moved.
	int32 StandTreadPlants();
	// #1285: every clump's Strike brush forgotten (the layer cleared: a brush must not outlive the observations it came from).
	void ClearTreadBrushes();
	int32 TreadPlantsPressed() const { return TreadPressed; }
	int32 TreadPlantsTracked() const { return TreadPlants.Num(); }
	int64 TreadPlantBrushes() const { return TreadBrushes; } // #1285: times a pose raised a clump's brush (the Strike stems)

	// #1284, Codex's Alloy west-lane trial (ContentionAlloy, ContentionMapViewAlloy.cpp; Contention.Alloy, whose paint bit is the
	// battle view's). With the ground on, the lane's 12.5 cm landform is drawn on the fine ground tiles while the camera is near the
	// strip (ContentionAlloy::WantFine; the 1 m mesh with the material's normal-only passes farther out), DrawnGroundM adds it, and
	// the terrain chunks the trial's passes reach draw M_ValeGround_Alloy (tools/unreal/setup_vale_alloy.py) with this view's
	// ground parameters. False, with Error, when the profile (Content/Environment/Vale/alloy_lane.bin) or that material is missing:
	// the ground is then drawn as without the trial.
	bool SetValeAlloyGround(bool bOn, FString& Error);
	bool ValeAlloyGroundOn() const { return bAlloyGround; }
	// The fine strip's steps per 2 m cell (ContentionAlloy::StepsFine 12.5 cm or StepsCoarse 25 cm) and its camera distance.
	bool SetValeAlloySteps(int32 Steps);
	void SetValeAlloyNearM(float NearM);
	FString DescribeValeAlloy() const;

private:
	// Cuts the wall or hedge over the cells of every breach not drawn yet and lays rubble or torn branches on them.
	void SyncBreaches();
	void BuildGround();
	void BuildTerrain(const simcore::GameplayGrid& Grid);
	float GroundM(const simcore::GameplayGrid& Grid, float XMetres, float YMetres) const;
	void BuildFeatures();
	void BuildProps(); // map props (#307): dressed meshes, or grey blocks and fence panels
	void BuildBuildings();
	void BuildValePlants(); // Brodek Vale only (#935): Codex's supplemental planting as hierarchical instances, cosmetic
	void BuildValeStreet(); // Brodek Vale only (#915): the one street mesh with its footway, signs and churchyard path
	// Field entrances and cut pasture, Brodek Vale only (#1188, ContentionPasture, ContentionMapViewPasture.cpp). BuildValeTraffic
	// finds the turnouts and their wheel paths from the map's shapes and readies the plant pass's inputs (wetness, hedges, the
	// sim's trees); it runs from BuildTerrain, before the cover and the planting. ValeGroundWithTraffic gives the Vale ground
	// material with the traffic mask (Contention.ValeTraffic turns the material pass off and on in a running game).
	void BuildValeTraffic(const simcore::GameplayGrid& Grid);
	UMaterialInterface* ValeGroundWithTraffic(UMaterialInterface* ValeGround);
	// The plant pass for one cosmetic plant at AtM (Layer: ContentionPasture::ELayer): false when it is not kept; else, with bShape,
	// its rotation gains the lean and its scale the shortened height and it takes its place in the layer's spacing. Without bShape
	// (reeds, stubble, bracken, the planting's trees) only its root is kept off traffic and the sim's trees. Counted for LogPasture.
	bool ShapePasturePlant(uint8 Layer, bool bShape, const FVector2f& AtM, uint32 Hash, FQuat& InOutRotation, FVector& InOutScale);
	void LogPasture() const;
	void DrawBuilding(int32 Index, int32 State); // (re)draws one building in a damage state
	// The burnt look (#1035, building-fire.md 8 and 12): from fire stage 3 every material slot of the building's drawn parts is
	// charred. A ruin kit slot (M_Ruin_<family>[_Dust]) gets Codex's burnt material with its piece's BurnTile (#1073,
	// BurntRuinMaterial) while Contention.BurntRuin is 1; else a slot with a tint (M_Surface's Tint, the grey box's Color) has it
	// multiplied by ContentionBuildingFire::FLook::CharTint, and any other slot is drawn flat in CharColour. Returns the slots
	// charred; OutBurnt the ones on a burnt kit material.
	int32 CharBuilding(int32 Index, int32& OutBurnt);
	// The burnt material for a slot drawn with Original on Mesh (a kit piece: its mesh name gives the tile), one instance per
	// original material and tile shared by every building; null when Original is not a kit material or the burnt one is not imported
	// (tools/unreal/setup_ruin_fire.py).
	UMaterialInterface* BurntRuinMaterial(UMaterialInterface* Original, const UMeshComponent* Mesh);
	// The ruin kit's pieces and decals of a building in its drawn state (#633): false if the kit is not imported
	// (tools/unreal/setup_ruins.py), when the caller draws the procedural ruin instead. Nothing is added then.
	// The state per face of building `Index` drawn in `State` into Out (FBuildingSpec::FaceState, #614): the sim's fallen half
	// is ruined, a holed face is at least the rules' holed_state. Out is empty when the sim has no face data for the building,
	// nothing is holed or fallen yet, or the state is forced (look-dev): then State and the seed's half apply.
	void FaceStatesFor(int32 Index, int32 State, TArray<uint8>& Out) const;
	mutable TArray<uint8> FaceScratch; // SyncBuildings compares into this every frame: no allocation once it has grown
	// One log line per redraw of a building the sim has holed or split (#616): holed faces, the fallen half and the face states, so
	// a battle run shows the live sim events reaching the drawing.
	void LogFaces(int32 Index, int32 State) const;
	bool DrawRuinKit(int32 Index, const TArray<ContentionBuildingMesh::FRoofHole>& RoofHoles);
	void ClearRuinKit(int32 Index);
	// #713: building `Index`'s record look (its heaps' mix and whether its timbers burnt: a timber roof or floor, and the sim's fire at
	// stage 3 or past); false when it has no construction record (the kit as before #713).
	bool RecordLookFor(int32 Index, ContentionRuinKit::FRecordLook& Out) const;
	// #713: M_RuinRubble (tools/unreal/setup_construction_rubble.py) with Family's kit textures and construction material Material's
	// tint, one instance per pair shared by every building; null when it is not built or Material has no look (the kit's own then).
	UMaterialInterface* RubbleMaterial(ContentionRuinKit::EFamily Family, FName Material);
	// #713: the colours rubble of the map's walls and fences takes from their assets' constructions (structure material), by cell.
	void BuildLineRubbleColours();
	FLinearColor LineRubbleColour(FIntPoint Cell, simcore::DestructionClass Class) const;
	// #713: a shed prop's construction steps (construction.md 9.2): holed lays a few chips of its walls, flattened a heap of its
	// mix (walls, roof covering, frame) round the squashed mesh, in the materials' colours.
	void LayPropRubble(int32 Index, const FString& StateId);
	ContentionConstruction::FTable Constructions;
	UPROPERTY() TMap<FString, TObjectPtr<UMaterialInstanceDynamic>> RubbleMaterials; // "<family>/<material>"
	// Each rubble instance and the kit material it stands for (CharBuilding puts Codex's burnt one of the original on it).
	UPROPERTY() TMap<TObjectPtr<UMaterialInterface>, TObjectPtr<UMaterialInterface>> RubbleOriginals;
	int32 RubbleMaterialState = -1; // -1 not looked for, 0 M_RuinRubble missing, 1 built
	TSet<FString> RubbleMissing;    // "<family>/<material>" whose textures or kit material did not load (not tried again)
	UPROPERTY() TObjectPtr<UMaterialInterface> RubbleParent; // M_RuinRubble, once loaded
	TSet<int32> ConstructionLogged; // buildings whose construction the log named when they first changed state
	TMap<FIntPoint, FLinearColor> WallRubbleColour, FenceRubbleColour; // line cells -> their asset's structure colour
	int32 LineCellsByRecord = 0; // wall and fence cells (cell states and breaches) whose rubble took their record's colour
	// Rubble blocks by colour (walls, fences, props): one instanced component per colour.
	UPROPERTY() TMap<uint32, TObjectPtr<UInstancedStaticMeshComponent>> RubbleByColour;
	UInstancedStaticMeshComponent* RubbleBlocksIn(const FLinearColor& Colour);
	UStaticMesh* RuinMesh(const FString& Id);       // SM_<Id> of the kit, loaded once (a missing one is not tried again)
	UMaterialInterface* RuinDecalMaterial(FName Id); // M_RuinDecal_<Id>, once
	void SyncBuildings();                        // redraws every building whose sim state differs from the drawn one
	void SyncProps();                            // swaps every civilian car whose sim state differs from the drawn one (#628)
	void SyncScenery(); // rule swaps of the other props, line cells, woods and craters, the frame the sim's state changes (#615)
	// Draws one worn cell; false when the draw has to wait (a crater under a feature), so it is not recorded as drawn.
	bool ApplyCellState(FIntPoint Cell, simcore::DestructionClass Class, int32 State, bool& bWallsCut);
	void ApplyPropState(int32 Index, int32 State);
	void DrawDestructionDebug() const;           // Contention.DestructionDebug 1: prop states, cell states, craters
	UStaticMesh* CraterMesh(bool bLarge);        // the imported crater meshes (small, large), loaded once; null if missing
	UInstancedStaticMeshComponent* CraterBatch(bool bLarge); // what draws them, made once with its materials ready; null if no mesh
	void SyncTrees();                            // redraws every lone tree whose sim state differs from the drawn one (#641)
	void ApplyTree(int32 Index, int32 State, int32 Dir, int32 Cells, bool bCleared); // one tree, the frame its state changes
	UStaticMesh* TreePieceMesh(FName Name, float& OutHeightCm); // dressing mesh (cached) and its height; null if missing
	UInstancedStaticMeshComponent* TreePieceIsm(FName Name);    // the instanced component of one mesh's swapped pieces
	const class UContentionSimSubsystem* SimSubsystem() const; // looked up once, then kept: Tick runs every frame
	void BuildStartZones();
	// Fades the start-zone outlines on the battle's clock (sim ticks), hides them once gone. A compare per frame while shown; nothing
	// once hidden.
	void SyncStartZones();
	float BattleSeconds() const; // the sim's tick in seconds; 0 without a running sim
	bool LoadDressing();     // plan, map layout and materials; false = grey box
	void BuildWalls();       // also rebuilds them without the cells a charge has opened (GapCells)
	void BuildScatter();     // hedge mass, trees, poles, props
	void BuildCover();       // ground cover near the camera (#293)
	void BuildDecals();      // craters, scorch, ruts, gate mud, garden plots (#293)
	void BuildTrim();        // kerbs and post-and-wire fences (#293)
	void BuildWires(const ContentionDressing::FScatter& Scatter); // overhead lines and service drops (#293)
	UInstancedStaticMeshComponent* NewTrim(UMaterialInterface* Material);
	UStaticMesh* DressingMesh(FName Name) const;
	UMaterialInterface* SurfaceMaterial(FName SurfaceName);
	UProceduralMeshComponent* NewSurfaceMesh(const TCHAR* Name, const ContentionBuildingMesh::FSurfaces& Surfaces,
		FName TintSurface = NAME_None, const FLinearColor& Tint = FLinearColor::White);
	UMaterialInterface* Tinted(const FLinearColor& Colour);
	UInstancedStaticMeshComponent* NewBlocks(const FLinearColor& Colour);

	// Start-zone outlines (#1137): one instanced component per side, and its fading material (M_ZoneLine) when imported.
	UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> StartZoneLines;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> StartZoneMaterials;
	ContentionStartZones::FFade StartZoneFade;
	float StartZoneFromS = 0.f;        // battle second the fade counts from: 0, or a deployment phase's release (kept by a redraw)
	float StartZoneOpacityDrawn = 1.f;
	bool bStartZonesHeld = false;      // SetStartZonesHeld (kept by a redraw)
	bool bStartZonesShown = false;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Ground;
	// One mesh per map building, redrawn when the sim's state for it changes (#297).
	UPROPERTY() TArray<TObjectPtr<UProceduralMeshComponent>> BuildingMeshes;
	struct FBuildingDraw
	{
		ContentionBuildingMesh::FBuildingSpec Spec; // polygon, floors, look: all but the state, which DrawBuilding sets
		FString Kind;                               // the map's building kind, for the grey box's colour
		int32 Drawn = -1;                           // the state the mesh shows
		uint8 DrawnHalf = ContentionBuildingModel::HalfNone; // FallenHalfOf when it was drawn (#1226: a forced half's change redraws it)
		TWeakObjectPtr<UStaticMeshComponent> Model; // the run-20 model drawn instead of the procedural mesh at state 0 (#683)
		ContentionBuildingParts::FMassing Massing;  // the dressing plan's parts the model was built from: its roof (#1199)
		ContentionModelStoreys::FStoreys Storeys;   // the drawn model's storeys from its Window_ sockets (#1228; empty with no model or no sockets)
		TArray<TWeakObjectPtr<UActorComponent>> KitParts; // the ruin kit's instanced pieces and decals (DrawRuinKit)
		// Destruction B (#616): the sections the war has marked, and what is drawn for them in the drawn state.
		ContentionDestructionFx::FSectionMarks Marks;
		TMap<uint32, ContentionDestructionFx::FSection> MarkedAt; // FSection::Key -> where
		TArray<TWeakObjectPtr<UActorComponent>> SectionParts;
		bool bCharred = false; // CharBuilding ran on what is drawn now (DrawBuilding draws it fresh, uncharred)
		bool bKitCharred = false; // #713: the drawn kit's roof bays are burnt timber (FRecordLook::bCharred)
		bool bFireSoot = false; // #1105: the building burns with Codex's soot (FBuildingSpec::bNoSoot on what is drawn, but a model's)
		bool bStreak = false;   // #1105: SetKitStreak put M_Streak on the kit drawn now
		TArray<ContentionBuildingMesh::FWindowFrame> Frames; // #1105: the procedural mesh's windows (none while a model is drawn)
		int32 Serial = 0;      // DrawBuilding's count (GetBuildingDrawSerial)
	};
	// Buildings by section (#852): the ledger of the sim's events, the grey-box pieces by section key, and what was last read.
	void SyncSections();
	void SyncGround();
	void RebuildGroundTile(int32 TileX, int32 TileY);
	void SetGroundHole(int32 TileX, int32 TileY, bool bActive);
	// #1284: the Alloy trial's side of the ground tiles (ContentionMapViewAlloy.cpp). LoadValeAlloy reads the profile (BuildTerrain,
	// Vale only); SyncAlloy turns the fine strip on and off with the camera's distance; AlloyTileFine: the tile draws the landform;
	// GroundMaterialFor: the material a chunk (and its fine tiles) draws with now.
	void LoadValeAlloy();
	void SyncAlloy();
	bool AlloyTileFine(int32 TileX, int32 TileY) const;
	void QueueAlloyTiles();
	UMaterialInterface* GroundMaterialFor(int32 Chunk) const;
	int32 ChunkOfTile(int32 TileX, int32 TileY) const;
	void ApplyGroundMaterials();
	void ReadGroundCell(const simcore::World& Sim, int32 X, int32 Y);
	void RebuildSections(uint32 Building, const simcore::World& Sim);
	bool KeepPiece(uint32 Building, uint64 Key, uint32 Sig); // a piece already drawn with this state and u: kept (and marked kept in a rebuild)
	TMap<uint32, TMap<uint64, uint32>> SectionSigs; // building -> piece key -> what it was drawn as (state << 8 | u)
	TSet<uint64>* RebuildKeep = nullptr;           // the pieces a whole read is keeping or drawing (null outside one)
	bool FillSectionDraw(uint32 Building, const ContentionSections::FSectionRec& R, const simcore::World& Sim, ContentionSections::FSectionDraw& D) const;
	bool FillRoofDraw(uint32 Building, const ContentionSections::FRoofRec& R, ContentionSections::FRoofDraw& D) const;
	ContentionSections::FLedger SectionLedger;
	TMap<uint32, TMap<uint64, TArray<TWeakObjectPtr<UActorComponent>>>> SectionPieces; // building -> piece key -> parts
	TMap<uint32, uint32> SectionRevisionSeen;                                          // building -> sim buildingRevision when last read
	const void* SectionsSimPtr = nullptr;                                              // identity of the sim the ledger follows
	uint64 SectionsLastTick = 0;
	int32 SectionPiecesDrawn = 0, SectionRebuilds = 0;
	int32 SectionPiecesOffModel = 0; // #1199: openings and roof cells not drawn because the model has no wall or roof there
	int32 SectionPiecesOnStoreys = 0; // #1228: openings drawn on a model's own storey (its window band), not the sim's 3.5 m one
	UStaticMeshComponent* AddSectionBox(uint32 Building, uint64 Key, const FVector& CentreWorld, const FRotator& Rotation, const FVector& SizeM);
	// Whether a building's marks follow its model (#1199): it is drawn by a model now. Its roof is then the model's, from the dressing
	// plan's parts (FBuildingDraw::Massing), never the procedural shell's.
	bool DrawnByModel(uint32 Building) const;
	// The model's roof over a sim point, above the building's ground (Spec.BaseM), and its slope (rise per metre along sim x, y). False
	// when the building is not drawn by a model, has no massing, or no part holds the point to within SlackM (off the model).
	bool ModelRoofAt(uint32 Building, FVector2f AtM, float SlackM, float& OutHeightM, FVector2f& OutSlope) const;
	// The top of a model's wall at a point on its wall line (above Spec.BaseM): its part's eaves, or the gable's slope on an end wall,
	// read a little in from the line on whichever side of AcrossM the model is (the lower if both are). False off the model.
	bool ModelWallTopAt(uint32 Building, FVector2f OnWallM, FVector2f AcrossM, float& OutTopM) const;
	void DrawSections(int32 Index); // (re)draws the marked sections of a building that are still standing in its drawn state
	void ClearSections(int32 Index);
	// A tilted plant: its instance, the transform it had, and the one this view last wrote (so a swap by anyone else is seen).
	struct FShaken
	{
		TWeakObjectPtr<UInstancedStaticMeshComponent> Ism;
		int32 Index = 0;
		FTransform Base;
		FTransform Written;
	};
	TArray<FShaken> Shaken;
	// Crown fade (#309): the trees that can be faded (the woods' and the lone ones), bucketed on the ground, and the faded ones.
	struct FCrownTree
	{
		TWeakObjectPtr<UInstancedStaticMeshComponent> Ism;
		int32 Index = 0;
	};
	struct FFadedCrown
	{
		int32 Tree = 0;         // CrownTrees index
		FTransform Base;        // the tree's transform before it was faded: written back after
		FTransform Marker;      // what this view wrote over it (hidden, below the ground): anything else means someone swapped it
		TWeakObjectPtr<UInstancedStaticMeshComponent> Ghost;
		int32 GhostIndex = 0;
		float Opacity = 1.f;
		float LastWantedS = 0.f;
	};
	void BuildCrownTrees();
	UInstancedStaticMeshComponent* CrownGhostIsm(UStaticMesh* Mesh); // the see-through copy's component for one mesh; null without M_CrownFade
	void ReleaseCrown(const FFadedCrown& Faded, bool bRestore);
	TArray<FCrownTree> CrownTrees;
	TMap<FIntPoint, TArray<int32>> CrownGrid; // ground cell (CrownCellCm) -> CrownTrees
	int32 CrownTreesBuiltFrom = -1;           // WoodTrees + SimTrees when CrownTrees was built
	float CrownMaxRadiusCm = 0.f;
	TArray<FFadedCrown> FadedCrowns;
	int32 CrownsFadedPeak = 0;
	float CrownClockS = 0.f;
	UPROPERTY() TObjectPtr<UMaterialInterface> CrownFadeMaterial;
	bool bCrownFadeTried = false;
	UPROPERTY() TMap<TObjectPtr<UStaticMesh>, TObjectPtr<UInstancedStaticMeshComponent>> CrownGhosts;
	TMap<UInstancedStaticMeshComponent*, TArray<int32>> CrownGhostFree; // hidden ghost instances to reuse
	TMap<int32, int32> ForcedStates;                // look-dev only: building -> state to draw instead of the sim's
	TMap<int32, uint8> ForcedHalves;                // look-dev only: building -> the half drawn fallen with its forced state 3
	mutable TWeakObjectPtr<const class UContentionSimSubsystem> CachedSim;
	// A car prop drawn as a civilian fleet body (#628): one mesh component, its mesh swapped with the prop's state.
	struct FCarProp
	{
		int32 SimProp = -1;           // World::propState index (the map's polygon props in file order); -1: no sim state
		FString Body;                 // "saloon" ...: ContentionCivilFleet::Bodies
		FString StartState;           // the map's own state (MapProp::state, or parked) when the sim has none
		FString Drawn;                // the fleet state the mesh shows
		FString Tried;                // the last fleet state no mesh could be loaded for (not tried again until it changes)
		TObjectPtr<UStaticMeshComponent> Component;
	};
	TArray<FCarProp> CarProps;
	UStaticMesh* CarMesh(const FString& Body, const FString& State, FString* Used = nullptr) const; // with the fallbacks; null if none
	UPROPERTY() TMap<FString, TObjectPtr<UStaticMesh>> RuinMeshes;       // kit meshes loaded so far
	TSet<FString> RuinMeshesTried;                                         // kit mesh ids that failed to load
	UPROPERTY() TMap<FName, TObjectPtr<UMaterialInterface>> RuinDecals;
	TSet<FName> RuinDecalsTried;
	UPROPERTY() TMap<FString, TObjectPtr<UMaterialInstanceDynamic>> BurntRuinMaterials; // "<original path>#<tile>" -> instance (#1073)
	TSet<FString> BurntRuinMissing;                                                       // burnt material paths that failed to load
	int32 BurntRuinSeen = 1; // Contention.BurntRuin as last drawn: a change redraws the charred buildings
	// #1105: M_Streak instances by "<streak path>#<piece id>" (FirstTile and WindowCount set), streak paths that failed to load, and
	// whether Codex's soot replaces the old one (Contention.Hearth on and M_HearthPane built), loaded once.
	UPROPERTY() TMap<FString, TObjectPtr<UMaterialInstanceDynamic>> StreakMaterials;
	TSet<FString> StreakMissing;
	int32 HearthPane = -1; // -1 not looked for yet, 0 missing, 1 built
	bool HearthSootOn();
	// The kit's instanced groups with a mesh, in KitParts order (the groups GetKitOpenings numbers).
	void KitGroups(int32 Index, TArray<UInstancedStaticMeshComponent*>& Out) const;
	TArray<FBuildingDraw> BuildingDraws;            // by sim building index (= map.buildings order)
	UPROPERTY() TMap<FString, TObjectPtr<UStaticMesh>> BuildingModels; // run-20 models by building id (#683)
	TSet<FString> BuildingModelsTried;
	int32 BuildingModelsSeen = 1; // Contention.BuildingModels as last drawn: a change redraws the intact buildings
	int32 HalfModelsSeen = 1;     // Contention.HalfModels as last drawn: a change redraws the buildings at state 3 (#1226)
	FString ModelIdOf(const FString& BuildingId) const; // the model a building is drawn with: Vale shares map 01's (#915)
	// SM_<id> (state 0), SM_<id>_s<state>, or with a fallen half SM_<id>_s<state>_low / _high (#616); null when not imported
	UStaticMesh* BuildingModel(const FString& Id, int32 State, uint8 FallenHalf = ContentionBuildingModel::HalfNone);
	// The model of that state (and half); false (nothing drawn) when not imported or not fitting the polygon
	bool DrawBuildingModel(int32 Index, int32 State, uint8 FallenHalf = ContentionBuildingModel::HalfNone);
	// #1226: at state 3, logs the triangles building `Index`'s body is drawn with and what drew it (model, or shell and ruin kit).
	void LogBodyTriangles(int32 Index, const TCHAR* DrawnBy) const;
	UPROPERTY() TArray<TObjectPtr<UProceduralMeshComponent>> Terrain;
	// Ground damage (#853): the coarse chunks kept for their holes, the fine tiles by tile key, the cell offsets and what waits.
	TArray<ContentionTerrain::FChunk> GroundChunks; // the coarse terrain chunks (Terrain[0..], row by row); the skirt is not here
	int32 GroundChunksX = 0;
	TArray<TSet<int32>> GroundHoles;               // per chunk: the tiles drawn finely, whose coarse cells are cut out of section 1
	UPROPERTY() TMap<int32, TObjectPtr<UProceduralMeshComponent>> GroundTiles;
	ContentionGroundDamage::FOffsets GroundField;
	ContentionGroundDamage::FTileQueue GroundQueue;
	TSet<int64> GroundPending;                     // cells to read again, packed (y << 32 | x)
	const void* GroundSimPtr = nullptr;            // identity of the sim the field follows
	uint32 GroundRevSeen = 0;
	int32 GroundTileBuilds = 0;
	float GroundWorstFrameMs = 0.f;
	UPROPERTY() TObjectPtr<UMaterialInterface> TerrainMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> TerrainDrawMaterial; // TerrainMaterial with the baked ground mask (#665)
	UPROPERTY() TObjectPtr<UTexture2D> GroundMaskTexture;
	UPROPERTY() TObjectPtr<UTexture2D> GroundDetailTexture;   // #883: road and track edges, lawn, ruts
	UPROPERTY() TObjectPtr<UTexture2D> GroundMoistureTexture; // #883: wet hollows, dry rises
	// #1188, Vale only: the traffic mask (ContentionPasture::FTraffic::Rasterise) and the ground material instance reading it.
	UPROPERTY() TObjectPtr<UTexture2D> ValeTrafficTexture;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> ValeGroundMid;
	FString ValeGroundTag; // #1234: the variant drawn ("" = the material's own maps)
	// #1234: every variant loaded this run (tag -> albedo, substrate), kept referenced so a swap back needs no reload.
	UPROPERTY() TMap<FString, TObjectPtr<UTexture2D>> ValeGroundAlbedos;
	UPROPERTY() TMap<FString, TObjectPtr<UTexture2D>> ValeGroundSubstrates;
	// The plant pass's inputs and its record, built by BuildValeTraffic, used by BuildCover and BuildValePlants and released after
	// BuildValePlants. bPasture: Vale, the pass not turned off (-ContentionNoPasture).
	struct FPastureState;
	TSharedPtr<FPastureState> Pasture;
	bool bPasture = false;
	TSharedPtr<const ContentionPasture::FMoisture> Wetness; // GroundWetness's grid, kept for the battle (Pasture is released)
	// #1235: the planting's grass and rush clumps (BuildValePlants), their placed transforms, by 16 m tread page.
	struct FTreadPlant
	{
		TWeakObjectPtr<UHierarchicalInstancedStaticMeshComponent> Hism;
		int32 Index = INDEX_NONE;
		FTransform Base;
		FVector2f AtM = FVector2f::ZeroVector;
		uint8 Level = 0; // the shape drawn: pressure in sixteenths (0 upright)
		// #1285 (the Strike stems): the most a pose brushed it (x 255) and that pose's heading; the shape drawn is the Strike one,
		// and laid along LaidYawRad.
		uint8 Brush = 0;
		float BrushYawRad = 0.f;
		bool bStrike = false;
		bool bLaid = false;
		float LaidYawRad = 0.f;
	};
	TArray<FTreadPlant> TreadPlants;
	TMap<int32, TArray<int32>> TreadPlantPages;
	int32 TreadPressed = 0;
	int64 TreadBrushes = 0;
	// #1285: the fine tiles waiting to sink under the track layer, and when each may be built again (FPlatformTime seconds).
	TSet<int32> TreadTilesPending;
	TMap<int32, double> TreadTileNext;
	int32 TreadTileBuilds = 0;
	int32 TreadTilesSunk = 0;   // of them, with any vertex sunk
	float TreadWorstTileMs = 0.f;
	float TreadDeepestMm = 0.f;
	mutable int8 bTreadPassProbe = -1; // HasTreadPass's answer for ValeGroundMid's material (-1 not asked yet)
	// #1284: the Alloy trial. Alloy is null without the profile (AlloyMissing says why).
	TSharedPtr<const ContentionAlloy::FLandform> Alloy;
	FString AlloyMissing;
	bool bAlloyGround = false;
	bool bAlloyFine = false; // the strip is drawn finely now (the camera is near it)
	int32 AlloySteps = ContentionAlloy::StepsFine;
	float AlloyNearM = ContentionAlloy::NearDefaultM;
	float AlloyCameraM = -1.f; // the camera's distance from the strip at the last check
	float AlloyGroundCm = 0.f; // the strip's mean drawn ground height (cm, lifted), for that distance
	TSet<int32> AlloyChunks;   // the terrain chunks the trial material is drawn on
	int32 AlloyTileBuilds = 0;
	int32 AlloyFineSwitches = 0;
	float AlloyWorstTileMs = 0.f;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> AlloyMid;
	UPROPERTY() TObjectPtr<UTexture2D> AlloyStripTexture;
	ContentionTerrain::FSurfaceHeights Surface; // the lit terrain's corner heights, for DrawnGroundM every frame
	UPROPERTY() TObjectPtr<UStaticMesh> Cube;
	UPROPERTY() TObjectPtr<UMaterialInterface> ShapeMaterial;
	UPROPERTY() TMap<FName, TObjectPtr<UMaterialInterface>> SurfaceMaterials;
	UPROPERTY() TArray<TObjectPtr<UProceduralMeshComponent>> DressingMeshes;
	// One drawn instance standing on a wall or hedge cell, so a breach can take it away (SyncBreaches).
	struct FCellInstance
	{
		TWeakObjectPtr<UInstancedStaticMeshComponent> Ism;
		int32 Index = 0;
	};
	TMap<FIntPoint, TArray<FCellInstance>> CellInstances;
	// Draws a tree (a lone one or one of a wood) in a sim state: hides its last pieces, then either stands it or lays the state's
	// pieces (snag, stump, lying) on its foot. One instance of the standing mesh is the tree; it is hidden while pieces show.
	// LogTree >= 0: a lone tree's sim index, whose lying piece's ground contact is logged at Display (else Verbose, kit pieces only).
	void DrawTreeState(UInstancedStaticMeshComponent* Standing, int32 StandingIndex, const FVector2f& AtM, float GroundCm, float HeightM,
		float MeshHeightCm, float YawDeg, int32 Variant, FName TreeMesh, int32 State, int32 Dir, int32 Cells, bool bCleared,
		TArray<FCellInstance>& PiecesDrawn, const FVector2f& LeanDeg = FVector2f::ZeroVector, int32 LogTree = -1);
	// The tilt of a tree lying from AtM along sim yaw YawDeg for LengthM onto the drawn ground under its crown (#1176).
	FQuat LyingTilt(const FVector2f& AtM, float YawDeg, float LengthM) const;
	// A tree mesh by name: the dressing set's, one of the street's winter trees (#692, ContentionStreetTrees), one of Vale's
	// Bough kit (#1176, ContentionValeBough) or one of Vale's Wattle hedges (#1230, ContentionValeWattle), cached.
	UStaticMesh* LoadTreeMesh(FName Name);
	// Brodek Vale draws Codex's Bough kit in place of the dressing set's birch, alder, oak, pine, shrubs and grass (#1176): decided
	// once per map (Vale, the kit imported, no -ContentionOldBough), before the dressing is built.
	bool bValeBough = false;
	void DecideValeBough();
	// The name to draw dressing mesh `Name` with: its kit name on Vale when the kit has it, else `Name`.
	FName ValeBoughName(FName Name) const;
	// -ContentionBoughContact: how far the base of each standing kit plant (a ring of BaseRadiusCm times its scale round its foot)
	// stands above the drawn ground on its downhill side, logged per builder (#1176: no floating meshes on slopes).
	struct FBoughContact
	{
		int32 Plants = 0;
		int32 Over5 = 0;
		float WorstCm = -1000.f;
	};
	// The lowest drawn ground (world cm, GroundLiftCm included) at AtM and on a ring of RadiusCm round it (four points): where a
	// kit clump or shrub on a slope is seated, so its downhill side does not hang in the air (#1176).
	float BaseGroundCm(const FVector2f& AtM, float RadiusCm) const;
	void NoteBoughContact(FBoughContact& Contact, const FTransform& At, float BaseRadiusCm, float MeshBottomCm) const;
	bool bBoughContact = false;
	void LogBoughContact(const TCHAR* Where, const FBoughContact& Contact) const;
	// Brodek Vale draws Codex's Wattle kit (#1230, ContentionValeWattle) in place of the dressing set's hedge mass, and its sheared
	// pieces on breached hedge cells: decided once per map (Vale, the kit imported, no -ContentionOldWattle), before the dressing is
	// built. Every other map keeps the dressing set.
	bool bValeWattle = false;
	void DecideValeWattle();
	// Brodek Vale draws Codex's Alder meshes (#1251, ContentionValeAlder: leaves and blades lit through) in place of the Bough and
	// Wattle meshes of the same name: decided once per map (Bough or Wattle drawn, Alder imported, no -ContentionOldAlder), after
	// those two and before the dressing is built. Contention.ValeAlder swaps the drawn set in place later (SetValeAlder).
	bool bValeAlder = false;
	void DecideValeAlder();
	// The asset path LoadTreeMesh and DressingMesh load for a Bough or Wattle kit name: its Alder mesh while bValeAlder is set and
	// Alder delivers it, else `KitPath` (the kit's own).
	FString AlderOr(FName Name, const FString& KitPath) const;
	// How far the ground line (z = 0, where the kit's low roots meet the grass) of each hedge-mass section stands above the drawn
	// ground at the four corners of its footprint, logged once per map with where the worst one stands, how many meshes (and how
	// many of them Nanite) and LOD 0 triangles the hedge mass draws (#1230: the low roots on a slope; the cost beside the old set).
	struct FHedgeContact
	{
		int32 Sections = 0;
		int32 Over5 = 0;
		float WorstCm = -1000.f;
		FVector2f WorstAtM = FVector2f::ZeroVector;
		int32 Meshes = 0;
		int32 NaniteMeshes = 0;
		int64 Triangles = 0; // LOD 0 (a Nanite mesh's fallback), times the instances
	};
	void NoteHedgeContact(FHedgeContact& Contact, const FTransform& At, const FBox& MeshBox) const;
	// A new instanced component for a tree mesh: no collision, and a street model gets its bark override and no distance-field shadow.
	UInstancedStaticMeshComponent* NewTreeIsm(UStaticMesh* Mesh, FName Name);
	// One lone tree of the map's `trees` (#641): its standing instance, and what is drawn for its sim state now.
	struct FSimTree
	{
		TWeakObjectPtr<UInstancedStaticMeshComponent> Ism; // the standing instance (the dressing's tree mesh)
		int32 Index = -1;
		FVector2f AtM = FVector2f::ZeroVector;
		float HeightM = 0.f;
		float GroundCm = 0.f;
		float YawDeg = 0.f;
		int32 Variant = 0;
		FName Mesh;           // the tree's own mesh (tree_lime_1, or winter_maple)
		FVector2f LeanDeg = FVector2f::ZeroVector; // pitch, roll of a standing tree (#692)
		float MeshHeightCm = 0.f;
		int32 DrawnState = 0; // the sim state, direction and cleared flag the pieces show
		int32 DrawnDir = -1;
		bool bDrawnCleared = false;
		TArray<FCellInstance> Pieces; // swapped-in pieces (snag, stump, lying), hidden again at the next change
	};
	TSet<int32> ForcedTrees;                     // look-dev only: trees SyncTrees leaves alone
	TArray<FSimTree> SimTrees;                   // by sim tree index (= the map's trees order)
	UPROPERTY() TMap<FName, TObjectPtr<UInstancedStaticMeshComponent>> TreePieceIsms;
	UPROPERTY() TMap<FName, TObjectPtr<UStaticMesh>> TreePieceMeshes;
	TSet<FName> TreePieceMissing;                 // meshes that failed to load: not tried again
	// Destruction A (#615). A standing piece of the scenery: one instance of one ISM, hidden by scaling it to nothing.
	struct FScenePiece
	{
		TWeakObjectPtr<UInstancedStaticMeshComponent> Ism;
		int32 Index = -1;
		FTransform Base; // as drawn in state 0
	};
	// A dressed map prop that is not a civilian car (shed, pile, bales, tractor, trailer): swapped by its sim state.
	struct FPropDraw
	{
		int32 SimProp = -1;
		simcore::DestructionClass Class = simcore::DestructionClass::Vehicle;
		FScenePiece Piece;
		float StandHeightM = 1.f; // the state 0 row's height
		int32 Drawn = 0;
		FString Asset;            // #713: the dressing asset it draws (garden_shed, garage, ...): its construction
		FVector2f CentreM = FVector2f::ZeroVector; // #713: where its rubble goes
		float RadiusM = 1.f;
		TSet<FString> Laid;       // #713: the steps whose rubble is laid already (holed, flattened)
	};
	TArray<FPropDraw> PropDraws;
	struct FFencePanel
	{
		FScenePiece Piece;
		FIntPoint Cell; // the cell the panel's middle is in
	};
	TArray<FFencePanel> FencePanels;
	// A tree of a wood (dressing trees on forest cells, not the sim's lone trees): swapped by its cell's forest state.
	struct FWoodTree
	{
		FScenePiece Piece;
		FIntPoint Cell;
		FVector2f AtM = FVector2f::ZeroVector;
		float GroundCm = 0.f;
		float HeightM = 0.f;
		float MeshHeightCm = 0.f;
		float YawDeg = 0.f;
		int32 Variant = 0;
		int32 Ordinal = 0; // by dressing order, so "one in three" is the same every run
		int32 DrawnTreeState = -1; // the ContentionTrees::EState drawn, so the same look is not laid twice
		FName Mesh;
		FVector2f LeanDeg = FVector2f::ZeroVector;
		TArray<FCellInstance> Pieces;
	};
	TArray<FWoodTree> WoodTrees;
	TMap<FIntPoint, TArray<int32>> WoodByCell;
	TMap<uint32, int32> DrawnCells; // (cell index * 16 + class) -> the cell state drawn
	TArray<uint64> SceneryTable;    // the sim's cell table as last seen (packed), and its breach count: compared entry by entry
	size_t SceneryBreaches = 0;
	int32 CratersDrawn = 0;
	TMap<FIntPoint, int32> CraterSmallIndex; // cell -> its small crater's instance, until a large one replaces it
	UPROPERTY() TObjectPtr<UStaticMesh> CraterSmall;
	UPROPERTY() TObjectPtr<UStaticMesh> CraterLarge;
	bool bCraterTried = false;
	// Rim diameter (m) of the loaded small / large crater mesh when it is one of Codex's #906 craters (scaled by rim); 0 = an
	// older mesh, scaled by its bounds.
	float CraterRimM[2] = {0.f, 0.f};
	// Where craters were drawn: one crater per shell, not one per blasted cell (ContentionGroundDamage::FCraterSpacing).
	ContentionGroundDamage::FCraterSpacing CraterSpacing;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> CraterIsmSmall;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> CraterIsmLarge;
	TSet<FIntPoint> GapCells; // every cell of every breach drawn so far
	int32 BreachesApplied = 0;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> WallsMesh;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> RubbleBlocks;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> BranchSticks;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> LeafClumps;
	bool bDressed = false;
	ContentionDressing::FPlan Plan;
	ContentionDressing::FMapLayout Layout;
	ContentionTerrain::FPaint Paint; // ground paint from the plan (#293): terrain streams and where cover may grow
};
