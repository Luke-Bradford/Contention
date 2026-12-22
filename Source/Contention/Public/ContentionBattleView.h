#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ContentionAppearance.h"
#include "ContentionCrewKit.h"
#include "ContentionFilm.h"
#include "ContentionFittings.h"
#include "ContentionGarrisonWindows.h"
#include "ContentionKeel.h"
#include "ContentionPlates.h"
#include "ContentionTread.h"
#include "ContentionLtvDoors.h"
#include "ContentionLtvPaint.h"
#include "ContentionMortar.h"
#include "ContentionRagdoll.h"
#include "ContentionUnitArt.h"

#include "ContentionBattleView.generated.h"

class UAnimSequence;
class UDecalComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class USceneComponent;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UTexture2D;
class UInstancedStaticMeshComponent;
class UProceduralMeshComponent;
class USkeletalMesh;
class UContentionSimSubsystem;
class UContentionDestructionFxComponent;
class UContentionVfxComponent;
class UContentionAudioComponent;
class UContentionBreachComponent;
class UContentionWeatherComponent;
class AContentionMapView;
namespace simcore
{
class GameplayGrid;
struct CombatRules;
struct CombatEvent;
struct SoldierSlot;
} // namespace simcore

namespace ContentionImpacts
{
// Where a round stopped by the target's hard cover (a CoverHit event, combat.md 3.3) strikes, in sim metres: where the
// shot's line, coming from the shooter, enters the first cell holding a feature that gives the cover which stopped it
// (the target's own cell, then the cells the walk from target to shooter visits within cover_reach_cells: the same
// cells simcore::coverAgainst reads). If that cover came from the target cell's terrain instead (no such feature), just short
// of the target: ShortOfTargetMetres back toward the shooter. Presentation only (#125).
inline constexpr float ShortOfTargetMetres = 1.f;
// The Shot events whose round cover stopped: for each CoverHit, the nearest earlier Shot with the same shooter and target
// that no other CoverHit has claimed (simcore pushes a shot's CoverHit right after its Shot, in the same step; at most
// other shots' and suppression events sit between). Indexes into Events.
CONTENTION_API TSet<int32> StoppedShots(TConstArrayView<simcore::CombatEvent> Events);
CONTENTION_API FVector2f CoverImpactPoint(const simcore::GameplayGrid* Grid, const simcore::CombatRules& Rules,
	FVector2f Shooter, FVector2f Target);
} // namespace ContentionImpacts

// Draws the battle in UContentionSimSubsystem: one animated soldier with a rifle per soldier, a hull
// and turret per vehicle, and the combat effects of the sim's events (UContentionVfxComponent,
// #223: tracers, muzzle flashes, impacts, blasts, smoke; the old debug lines stay behind `Contention.Overlay shots`). Visual
// state only follows the sim (positions interpolated between ticks, facing toward the current
// target); nothing here feeds back into it (CLAUDE.md rule 3). Art: the faction models made by
// tools/unreal/setup_units.py (#360); where they are missing, the engine's template mannequins and basic shapes.
//
// The camera is the player's (AContentionCameraPawn); this view tells it where the fighting is.
//
// -ContentionSeconds=<n> quits after n game seconds and logs the real frame rate (default: run until
// closed). -ContentionCapture=<dir> also writes one PNG per frame into <dir> (a developer switch on
// your own command line; run with -UseFixedTimeStep -FPS=30 for an even frame rate); -ContentionCaptureFrom=<s> starts
// those frames only at s game seconds (a short capture of a fight, #223); -ContentionCaptureUI draws the HUD into them
// (the demo video's HUD shots, #893). -ContentionFilm=<dir> films the fight (ContentionFilm.h, #1321); the run's summary ends with
// "Battle end: tick N hash H", the same with or without the film.
UCLASS()
class CONTENTION_API AContentionBattleView : public AActor
{
	GENERATED_BODY()
	friend class FContentionUnitArtSideTintTest; // SideTintFor without a sim (#380)

public:
	AContentionBattleView();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	// Where the fighting is: the centre of where shots landed in the last few seconds; before contact, the
	// centre of side 0's living soldiers. World space, cm. False if there is nothing to look at.
	bool GetActionFocus(FVector& Out) const;
	// The dust and smoke of building `Building` reaching damage state `State` (#297), at the current time. The sim's
	// BuildingDamaged events call it; so does the look-dev command Contention.BuildingState.
	void PresentBuildingDamaged(uint32 Building, int32 State, float Now);
	// Launch warning (#388, vehicles.md 10.6): sim steps left before the missile the sim warned this own vehicle of
	// arrives (its impact tick), 0 when the soldier has no warning. From the sim's MissileWarning events, never counted by
	// the HUD itself.
	int32 GetMissileWarningTicks(uint32 Soldier, uint32 NowTick) const;
	// Centre of a side's living soldiers (world space, cm). False if it has none (or the battle is not drawn).
	bool GetSideCentre(int32 Side, FVector& Out) const;
	// Where a soldier is drawn this frame: feet on the ground, interpolated between sim ticks (world space, cm). False
	// if it is not drawn (yet). For selection and order markers; presentation only.
	bool GetSoldierLocation(uint32 Soldier, FVector& Out) const;
	// Where a squad is drawn this frame (world cm): its leader, else its first drawn living man. False with none (the demo
	// camera's squad track, #893).
	bool GetSquadLocation(uint32 Squad, FVector& Out) const;
	// Where soldier Soldier is drawn (sim metres) and how high above the ground (cm): his window while he holds a slot,
	// else the sim's position and 0. Shots start and end here (#228).
	FVector2f DrawnSimAt(uint32 Soldier) const;
	float DrawnLiftCm(uint32 Soldier) const;
	// The drawn ground's height under a point (sim metres), world cm. For markers placed where nobody stands (ghosts).
	float GroundAt(FVector2f Metres) const;
	// The same on a map, with the grid and map view (null on the grey box) given: what GroundAt returns there, and what the track
	// contact asks for its thousands of samples a tick (#1235) without a subsystem lookup each.
	static float GroundOnMapCm(const AContentionMapView* Map, const simcore::GameplayGrid& Grid, FVector2f Metres);
	// Where vehicle Soldier's wreck burns, smokes and cooks off (world cm, #907 step 2): its kit body's Fire, Smoke and Hatch_N
	// sockets for that fate (and, #907 step 3, whether the sim immobilised it first), on the vehicle as drawn now; a wreck
	// already drawn uses the body it draws. False without a kit body or sockets (the effects then use the roof).
	bool WreckAnchors(uint32 Soldier, bool bBrewedUp, ContentionUnitArt::FWreckAnchors& Out) const;
	// Look-dev (Contention.FxWreck): the anchors of a wreck already drawn within 3 m of a sim point, the look-dev lineup's
	// included, for its own fate. False with none there.
	bool WreckAnchorsNear(FVector2f Metres, ContentionUnitArt::FWreckAnchors& Out) const;
	// The own breaching charges as props, and their countdowns for the HUD (#450).
	const UContentionBreachComponent* GetBreach() const { return Breach; }
	// The camera shake HE blasts cause now (combat-vfx.md 5.2), 0 when none. The RTS camera applies it.
	float GetCameraShake() const;
	// Height above his feet of a soldier's muzzle and chest in the pose he is drawn in (#378), for tracers and impacts.
	float GetSoldierMuzzleCm(uint32 Soldier) const;
	float GetSoldierChestCm(uint32 Soldier) const;
	// A crew weapon in action (#1031): the muzzle of the deployed or shouldered prop as drawn now (world, cm), where its flash and
	// tracer start. False when he has none out (the muzzle is then his stance's, GetSoldierMuzzleCm).
	bool GetCrewMuzzle(uint32 Soldier, FVector& Out) const;
	// A run-13 MBT's main gun as drawn now (#1081, ContentionBore::Barrel): its trunnion and barrel lip (world, cm) through the
	// turret's transform at the drawn gun pitch, the damaged turret's own angles when immobilised. False for a vehicle without
	// a measured barrel (another model, the placeholder shapes, a wreck) or one not drawn yet.
	bool GetVehicleBarrel(uint32 Soldier, FVector& OutPivot, FVector& OutLip) const;
	// A confirmed side hit on a vehicle with Codex's split-door kit (#907 step 4, ContentionLtvDoors): the drawn line From -> To
	// (world cm, the tracer's), the sim's contact side (+1 its left, -1 its right) and verdict, the weapon's weight, and when the
	// round arrives (game seconds). Kept on the vehicle and applied on arrival, in arrival order, against the doors as they are
	// then; a vehicle already drawn dead, one not drawn or without the kit takes none. Returns where on a door the line meets
	// the skin now (world cm), for the tracer's end and the impact; unset when it meets none.
	TOptional<FVector> QueueDoorHit(uint32 Target, const FVector& From, const FVector& To, int32 Side, bool bPenetration, bool bHeavy,
		float At);
	// Look-dev (Contention.LtvDoors): every split-door vehicle of the look-dev lineup, alive and wrecked, takes these doors (not
	// sim state). Returns how many did.
	int32 SetLookDevDoors(const ContentionLtvDoors::FDoors& Doors);
	// Look-dev (Contention.LtvDoorHit, #1174): a confirmed hit on Key's plate at U, V (0..1 on its sheet) of every split-door
	// vehicle of the lineup, alive and wrecked, run through the battle's own door path (Resolve, the marks, Respond) at once.
	// The line comes from outside that side, travelling along the door by AlongPerInward cm per cm inward. Returns how many
	// vehicles' doors or marks changed.
	int32 LookDevDoorHit(ContentionLtvDoors::EKey Key, bool bPenetration, bool bHeavy, double U, double V, double AlongPerInward);
	// Look-dev (Contention.LtvSplit): every living split-door vehicle of the lineup drawn on its carrier with its door panels even
	// when all are whole and unmarked (the swap a first scrape makes, CLOSED_HULLS.md), or back on its single hull. Returns how many.
	int32 SetLookDevSplit(bool bSplit);
	// #907 step 5: vehicle Soldier as drawn now: its frame (world: on the ground, +X its heading) and its hull's box in that frame
	// (cm; the hull model drawn now, or the placeholder's hull block). False when it is not a vehicle or not drawn yet.
	bool GetVehicleHull(uint32 Soldier, FTransform& OutFrame, FBox& OutHull) const;
	// #1235: the track contact layer's state and counts, one line (Contention.TreadReport and the run summary).
	FString TreadSummary() const;
	// #1285: the track layer the Strike soil trial sinks the fine ground under (Contention.TreadStrike bit 2 with the layer on), else null.
	const ContentionTread::FLayer* TreadDepthLayer() const;
	// #1284: Codex's Alloy ADC paint (tools/art/court/ALLOY.md; Contention.Alloy bit 2). On, every model's M_Vehicle_adc instance is
	// made again on M_Vehicle_adc_Alloy (tools/unreal/setup_vale_alloy.py: a smoother normal, its own roughness and a soil splash on
	// the hull's paint) with the same parameters, and vehicles drawn later take it too; off, the reverse. False, with Error, when
	// that material is not imported. AlloyPaintSummary: on or off and the instances that draw it.
	bool SetAlloyPaint(bool bOn, FString& Error);
	FString AlloyPaintSummary() const;
	// #1187: a confirmed armour hit on an ADC tank drawn with Codex's moving plates (ContentionPlates): the shooter From, the drawn
	// hull contact Wear and its face's outward normal (world cm, UContentionVfxComponent::HullHit), the sim's verdict, whether the
	// sim also damaged the vehicle with it (bLoss: the plate may come off), and when the round arrives (game seconds). Kept on the
	// vehicle in its hull frame and applied on arrival, in arrival order, against the plates as they are then. Returns where the
	// line meets a plate now (world cm), for the tracer's end and the impact; unset when it meets none (the hull contact stands),
	// or the vehicle has no plates or is not drawn.
	TOptional<FVector> QueuePlateHit(uint32 Target, const FVector& From, const FVector& Wear, const FVector& WearNormal, bool bPenetration,
		bool bLoss, float At);
	// Look-dev (Contention.PlateHit): a hit through QueuePlateHit on every living, drawn vehicle with plates (the battle's and the
	// lineup's): on its hull box's left (Side +1) or right (-1) face at X cm along the hull and Z cm above its foot, the line from
	// outside that side, travelling AlongPerInward cm along the hull per cm inward. OnlySquad >= 0: that battle squad's vehicles
	// only (the lineup's none). Returns how many vehicles took it.
	int32 LookDevPlateHit(int32 Side, double X, double Z, bool bPenetration, bool bLoss, double AlongPerInward, int32 OnlySquad = -1);
	// Look-dev (Contention.CargoHit, #1250): a hit through QueuePlateHit on every living, drawn vehicle whose turret stowage is drawn
	// now, aimed at the point RingCm of its turret's ring frame (+X forward, +Y right, Z up from the ring) from BearingDeg (0: from
	// ahead of the turret, 90: from its right, 180: from behind) and ElevationDeg above the horizontal, from 30 m out. OnlySquad as
	// LookDevPlateHit. Returns how many vehicles took it.
	int32 LookDevCargoHit(const FVector& RingCm, double BearingDeg, double ElevationDeg, bool bPenetration, int32 OnlySquad = -1);

private:
	enum class EPose : uint8 { None, Alive, Dead };
	using ESoldierAnim = ContentionUnitArt::ESoldierAnim;

	// One soldier look: a faction model (#360) or the template mannequin placeholder, with the animations for its
	// skeleton.
	struct FSoldierArt
	{
		USkeletalMesh* Mesh = nullptr;
		UStaticMesh* Rifle = nullptr;           // his weapon: the faction rifle, or its LMG for the gunner (#650)
		FName RifleBone;
		UAnimSequence* Anims[static_cast<int32>(ESoldierAnim::Count)] = {}; // Idle and Walk always set
		TArray<UAnimSequence*> Deaths;
		// Anim, or the nearest one this skeleton has (SoldierAnimFallback); OutPlayed says which.
		UAnimSequence* Get(ESoldierAnim Anim, ESoldierAnim& OutPlayed) const;
		bool bTinted = false; // the placeholder's paint takes the side colour
		bool bFacesY = true;  // modelled facing +Y (both the mannequin and the MPFB soldiers): turned -90 to face the yaw
		ContentionRagdoll::FRig Rig; // the skeleton's bones for the ragdoll (#818); invalid: deaths play the death clips
	};
	// A dead soldier's ragdoll (#818): the falling points, the ground under him, the pose he died in (component space,
	// per mesh bone) and where the points were then (component space), and the component's transform it is solved in.
	struct FRagdollState
	{
		ContentionRagdoll::FBody Body;
		ContentionRagdoll::FGround Ground;
		bool bThrown = false; // #1345: off the ground: its Ground is sampled again as he flies
		float StartedAt = 0.f; // game s
		bool bLives = false;   // #1345: a living (or wounded) man knocked down: the sim owns his place, so only his fall is a ragdoll's
		TArray<FTransform> Start;
		FVector StartPoints[ContentionRagdoll::PointCount];
		FTransform Component;
		TArray<FTransform> Local; // the solved pose, kept: no allocation each frame
	};
	// A vehicle model (#360): hull and turret meshes, or none (placeholder boxes).
	struct FVehicleArt
	{
		UStaticMesh* Hull = nullptr;
		UStaticMesh* Turret = nullptr;
		// The other looks (#628, ContentionUnitArt::EVehicleLook), each null where the model has none: the hull and turret
		// of an immobilised vehicle, and the wreck hull (its turret thrown off, in the same mesh).
		UStaticMesh* HullImmobilised = nullptr;
		UStaticMesh* TurretImmobilised = nullptr;
		UStaticMesh* HullWreck = nullptr;
		// Codex's wreck kit (#907 step 2, ContentionUnitArt::EWreckPiece), each null where the kit has none: drawn in place of
		// HullWreck when present. TurretMount: the detached turret's centre on the turret_off body (kit frame, cm).
		UStaticMesh* WreckBurnt = nullptr;
		UStaticMesh* WreckTurretOff = nullptr;
		UStaticMesh* WreckTurret = nullptr;
		FVector TurretMount = FVector::ZeroVector;
		// Codex's Wreck13 kit (#907 step 3, ContentionUnitArt::EWreck13Part), each null where it has none; Wreck13Pairs: the
		// complete pairs (ContentionUnitArt::Wreck13Bit), the only ones drawn.
		UStaticMesh* Wreck13[static_cast<int32>(ContentionUnitArt::EWreck13Part::Count)] = {};
		uint8 Wreck13Pairs = 0;
		// Codex's split light-vehicle kit (#907 step 4, ContentionLtvDoors), bound only complete: the driving carriers (EPose) with
		// their Turret socket and the door panels ([EKey][shape: whole, broken, bent]); and per Wreck13 body (burnt, disabled,
		// turret_off) a carrier with its Door_<key> sockets and its panels, WreckDoorBodies a bit per complete body.
		UStaticMesh* DoorCarrier[static_cast<int32>(ContentionLtvDoors::EPose::Count)] = {};
		UStaticMesh* DoorPanel[ContentionLtvDoors::KeyCount][ContentionLtvDoors::ShapeCount] = {};
		bool bDoors = false;
		// Codex's one-piece driving hulls with the four whole doors (#1174, Closed907, CLOSED_HULLS.md; EPose order), drawn in
		// place of Hull and HullImmobilised while the doors are whole and unmarked; bClosed: both loaded (with the Turret socket
		// when there is a turret) and the driving kit complete.
		UStaticMesh* ClosedHull[static_cast<int32>(ContentionLtvDoors::EPose::Count)] = {};
		bool bClosed = false;
		// Lasting marks on the doors (#1174, ContentionLtvPaint): the marked whole or broken door's material ([0] the faction's
		// driving, [1] the wreck char, Plate13) and the marked bent door's instance (Dent; [EBody][EKey]); bMarks: all of them for
		// the driving kit and every complete wreck body. Without them a hit leaves no mark and splits nothing new.
		UMaterialInterface* PlateMaterial[2] = {};
		UMaterialInterface* DentInstance[static_cast<int32>(ContentionLtvPaint::EBody::Count)][ContentionLtvDoors::KeyCount] = {};
		bool bMarks = false;
		UStaticMesh* WreckDoorCarrier[3] = {};
		UStaticMesh* WreckDoorPanel[3][ContentionLtvDoors::KeyCount][ContentionLtvDoors::ShapeCount] = {};
		uint8 WreckDoorBodies = 0;
		// Codex's close-camera fittings (#1175, ContentionFittings), each null where the unit has none: drawn on the hull and the
		// turret while the hull is nearer than FittingDrawCm (its last LOD's distance; set wherever a fitting is).
		UStaticMesh* Fitting[ContentionFittings::PartCount] = {};
		float FittingDrawCm = 0.f;
		// Codex's moving plates (#1187, ContentionPlates::EMesh order): bPlates when the unit has the kit, every mesh loaded, the
		// compiled-in contact tables loaded, the hull and turret models drawn, and a last-LOD distance (PlateDrawCm) to draw the rail
		// and the rack to (the plates themselves are drawn at every range: the hull's skirt).
		UStaticMesh* PlateMesh[ContentionPlates::MeshCount] = {};
		float PlateDrawCm = 0.f;
		bool bPlates = false;
		// Codex's turret stowage (#1250): bPlates, the three Pannier meshes loaded and the traced tables read from Content
		// (tools/unreal/setup_pannier.py). Drawn while Contention.Pannier is on.
		bool bPannier = false;
		// What a wreck of this vehicle draws for a fate (ContentionUnitArt::ChooseWreck).
		ContentionUnitArt::EWreckSet WreckSet(bool bBrewedUp, bool bImmobilised) const;
		// The kit body a set draws; null: none (HullWreck is drawn).
		UStaticMesh* WreckBodyMesh(ContentionUnitArt::EWreckSet Set) const;
		// The set's separate turret: the Wreck13 top (seated or thrown) or the step-2 kit's thrown one; null for the others.
		UStaticMesh* WreckTopMesh(ContentionUnitArt::EWreckSet Set) const;
	};

	struct FSoldierView
	{
		USkeletalMeshComponent* Body = nullptr; // infantry
		const FSoldierArt* Art = nullptr;       // infantry: the look it was made with
		UStaticMeshComponent* Rifle = nullptr;  // infantry
		int32 RifleTuning = 0;                  // Contention.RifleInHand generation the rifle was placed with
		float RifleDownAt = -1.f;               // dead infantry: when the rifle goes to the ground (< 0: not due)
		bool bRifleDown = false;                // dead infantry: the rifle lies on the ground, detached
		USceneComponent* Vehicle = nullptr;     // vehicles: hull, turret and gun under this
		USceneComponent* Turret = nullptr;      // vehicles with a model: the turret, yawed on its own
		UStaticMeshComponent* Hull = nullptr;   // vehicles with a model: the hull (swapped with the look, #628)
		FString UnitId;                         // vehicles with a model: the art they were made from
		ContentionUnitArt::EVehicleLook Look = ContentionUnitArt::EVehicleLook::Sound; // vehicles: the models drawn now
		float TurretYaw = 0.f;                  // world degrees
		// A listed vehicle (arcs.md 10 H-1): the sim's gun yaw at the last two ticks seen (world degrees), the tick of the newer
		// (UINT32_MAX: none yet), so the turret is drawn between them like the hull's position.
		float GunFromYaw = 0.f;
		float GunToYaw = 0.f;
		uint32 GunTick = UINT32_MAX;
		TArray<UMaterialInstanceDynamic*> Paint;
		bool bModelPaint = false;               // Paint is M_Vehicle instances (#379), not BasicShapeMaterial
		float Driven = 0.f;                     // vehicles: metres driven forward (minus reversed), turns the wheels
		float GunPitch = 0.f;                   // vehicles: degrees, up positive
		FVector2f LastDrawn = FVector2f::ZeroVector; // vehicles: last frame's drawn position (sim metres)
		ContentionUnitArt::FWreckPose Wreck;    // vehicles: how the turret sits once destroyed
		// Vehicles (#907 step 2): the sim's death fate was brewed_up (its VehicleDamaged event); the turret the cook-off threw
		// (the kit's detached piece, under Vehicle), its throw, when, from where (hull frame, cm) and how far below that it
		// comes to rest.
		bool bBrewedUp = false;
		// Vehicles (#907 step 3): the sim had immobilised it when it died (World::soldierImmobilised); the wreck set drawn; a
		// Wreck13 seated turret (on the body's Turret socket, at the last bearing); the thrown turret's rotation at launch
		// (hull frame).
		bool bImmobilisedWreck = false;
		// Vehicles (#1258): the side its thrown track came off (ContentionUnitArt::TrackOffSide: +1 left, -1 right, 0 not known,
		// drawn as the model is built), from the sim's VehicleDamaged mobility event and the hit's bearing; and when that round
		// lands (game seconds), before which the sound model stays. Presentation only (rule 3). Both start at their defaults:
		// CreateViews only appends a new FSoldierView per new soldier (Views.AddDefaulted_GetRef) and BuildLookDev makes new
		// ones, so no view inherits another's.
		int32 TrackSide = 0;
		float TrackOffAt = 0.f;
		ContentionUnitArt::EWreckSet WreckSet = ContentionUnitArt::EWreckSet::Hull;
		UStaticMeshComponent* Seated = nullptr;
		// Vehicles with fittings (#1175): one component per part, on the part they fit (PlaceFittings); hidden where none fits.
		UStaticMeshComponent* Fitting[ContentionFittings::PartCount] = {};
		// Vehicles with Codex's moving plates (#1187): their history (kept for the vehicle's whole life; the set chosen when it was
		// made), the hits still in flight by arrival (in the hull frame then: ContentionPlates::HullFromRail), and when it was
		// wrecked (its char's start; < 0: alive).
		TSharedPtr<ContentionPlates::FTank> Plates;
		// #1235, an ADC tank on a map with the tread pass: its last good ride fit (ContentionTread::Seat) and the drawn pose it was
		// fitted at (refitted only when the pose moves); bSeated false: drawn level, as before.
		bool bSeated = false;
		FVector2f SeatAt = FVector2f::ZeroVector;
		float SeatYaw = 0.f;
		ContentionTread::FSeat Seat;
		struct FPlateHit
		{
			float At = 0.f;
			FVector From = FVector::ZeroVector;
			FVector Wear = FVector::ZeroVector;
			FVector Normal = FVector::ZeroVector;
			bool bPenetration = false;
			bool bLoss = false;
		};
		TArray<FPlateHit> PlateHits;
		float WreckedAt = -1.f;
		FQuat ThrownStart = FQuat::Identity;
		UStaticMeshComponent* Thrown = nullptr;
		ContentionUnitArt::FTurretThrow Throw;
		float ThrownAt = 0.f;
		FVector ThrownFrom = FVector::ZeroVector;
		float ThrowDropCm = 0.f;
		bool bThrownLanded = false;
		// #1236: a Wreck13 top thrown on Codex's ring (ContentionKeel: its own contact with the drawn ground; null: the arc above),
		// freed once it lies still.
		TSharedPtr<ContentionKeel::FThrow> Keel;
		UDecalComponent* Scorch = nullptr;      // vehicles (#1041): the ground scorch under a kit wreck, under Vehicle
		// Split-door vehicles (#907 step 4): each door's state, kept for the vehicle's whole life (through immobilisation, fog
		// and death); the panels drawn (under Hull; null for a missing door or while it is drawn whole); the hits still in
		// flight, by arrival (hull frame, cm: the line as it was drawn when fired).
		ContentionLtvDoors::FDoors Doors;
		UStaticMeshComponent* DoorPanels[ContentionLtvDoors::KeyCount] = {};
		struct FDoorHit
		{
			float At = 0.f;
			FVector From = FVector::ZeroVector;
			FVector To = FVector::ZeroVector;
			int32 Side = 0;
			bool bPenetration = false;
			bool bHeavy = false;
		};
		TArray<FDoorHit> DoorHits;
		// The doors' marks (#1174), kept like Doors for the vehicle's whole life (the door components are not where they live).
		ContentionLtvPaint::FHistory DoorPaint;
		bool bLookDevSplit = false; // look-dev: drawn split although its doors are whole and unmarked (Contention.LtvSplit)
		UMaterialInstanceDynamic* SideTint = nullptr; // model soldiers: the side-tint overlay while alive (#380)
		FString LookId;                         // model soldiers: the look he wears (#862, FSoldierLook::Id); empty: none
		UStaticMeshComponent* Kit = nullptr;    // model soldiers: his carried kit model (#862), if it has one
		EPose Pose = EPose::None;
		ESoldierAnim Anim = ESoldierAnim::Count; // infantry: the clip playing (Count: none yet)
		float FireUntil = 0.f;  // infantry: fired; holds the firing clip until this time
		float HitUntil = 0.f;   // infantry: hit and alive; flinches until this time
		bool bHitAgain = false; // infantry: hit again while still flinching: the flinch starts over
		ESoldierAnim DeadAs = ESoldierAnim::Prone; // dead infantry: the stance his body ends in (impact heights); every
		                                           // death clip ends lying on the ground (#443)
		float StillSince = 0.f; // infantry: when he last moved
		uint32 LastSuppressedTick = UINT32_MAX; // infantry: the sim's lastSuppressedTick last read (UINT32_MAX = kNeverTick);
		                                        // a new one (a near miss) makes him flinch
		TSharedPtr<FRagdollState> Ragdoll; // dead infantry (#818): his body falling, then lying still (Body.bSettled)
		FVector HitFrom = FVector::ZeroVector; // infantry: where the last round that hit him came from (world, cm)
		bool bHitFromSet = false;
		bool bHeavyHit = false;                // that round was heavy (HE, a cannon): he is thrown, not knocked down
		float BlastInnerM = 0.f;               // #1345: an HE blast hit him (HitFrom is the impact): its inner_m; 0: not a blast
		float BlastHitAt = -1.f;               // #1345: when it went off (game s, the round's arrival): a man who dies of it later is not thrown then
		bool bBlastKnock = false;              // #1345: it has still to knock him down, if he lives
		float BlastFrom = 0.f, BlastUntil = -1.f; // #1345: alive near a blast: down flat between these game seconds
		FVector MoveVelocity = FVector::ZeroVector; // infantry: how fast he is drawn moving (world cm/s), carried into his fall
		float Yaw = 0.f;
		float GroundZ = 0.f;
		FVector Location = FVector::ZeroVector; // as drawn this frame
		bool bPlaced = false;
		bool bShown = true; // drawn: fog of war (hud.md 8.1, an enemy the local side has not spotted) and not a passenger
		bool bWasAboard = false;           // infantry: rode a carrier last frame (transport.md 13)
		FVector2f RampFrom = FVector2f::ZeroVector; // infantry: where he rode (the hull centre), sim metres
		float RampExitAt = -1.f;           // infantry: when he got out (< 0: not walking off the ramp)
		float DieAt = 0.f;  // a man killed by a round still in flight falls when it arrives (combat-vfx.md 4.5)
		FVector2f LastTraced = FVector2f(1e9f, 1e9f);
		// Garrison (buildings.md 13, #228): while he holds a slot he is drawn at his window, WindowAt (sim metres), LiftCm
		// above the ground; a man killed inside keeps it. Presentation only, the sim keeps him at the cell centre.
		bool bInWindow = false;
		FVector2f WindowAt = FVector2f::ZeroVector;
		float LiftCm = 0.f;
		// Mortar crew (#812): while his team's tube is down he kneels at his crew spot CrewAt (sim metres) facing CrewYaw;
		// CrewWeight eases from 0 (where the sim has him) to 1 (at the spot) and back, so he walks there. Presentation
		// only: the sim keeps him in his formation place.
		bool bCrewWanted = false;
		float CrewWeight = 0.f;
		FVector2f CrewAt = FVector2f::ZeroVector;
		float CrewYaw = 0.f;
		FVector2f CrewDrawn = FVector2f::ZeroVector; // where he is drawn while CrewWeight > 0 (DrawnSimAt)
		// Crew bail-out (#907 step 5, FBail): while he climbs out of his dead vehicle and onto the ground, where he is drawn (sim
		// metres) and how high off the ground (cm), for DrawnSimAt and DrawnLiftCm (shots at him start and end there).
		bool bBailDrawn = false;
		FVector2f BailDrawn = FVector2f::ZeroVector;
		float BailLiftCm = 0.f;
		// A crewman killed before or while getting out lies here (world), beside the hull, from then on; his FBail is dropped.
		bool bBailFell = false;
		FVector BailFellAt = FVector::ZeroVector;
		// The drag (drills.md 10, #840): a wounded man is drawn this far (sim metres) from where the sim has him, behind his
		// dragger, from the first hauled step on (ContentionUnitArt::HaulOffset). Presentation only.
		FVector2f HaulOffset = FVector2f::ZeroVector;
		// Cover (#908): a halted man whose sim cell is a hedge, wall or fence is drawn CoverShift (sim metres) off it, on the
		// side away from his squad's threat point, eased in and out so he steps there. CrossLiftCm follows his lift
		// over the obstacle. Presentation only.
		FVector2f CoverShift = FVector2f::ZeroVector;
		float CrossLiftCm = 0.f;
		bool bRestoreClimbRate = false;
		// Crew weapon (#1031, ContentionCrewKit): a man carrying a team's machine gun or launcher, with the kit models his
		// faction has (null: not imported), the look drawn now, and the prop component (made on first use) that draws the
		// deployed weapon on the ground or the launcher on his shoulder. The meshes are kept alive by Loaded (CrewKitAsset); the
		// prop is one of the actor's components and goes with it (battle views are never rebuilt; the look-dev lineup gets none).
		struct FCrewKit
		{
			ContentionCrewKit::EFamily Family = ContentionCrewKit::EFamily::Count; // Count: no kit
			UStaticMesh* Carried = nullptr;
			UStaticMesh* Deployed = nullptr;
			USkeletalMesh* EmptyBack = nullptr; // the AT body without the launcher (same skeleton as his own)
			ContentionCrewKit::FLook Look;
			UStaticMeshComponent* Prop = nullptr;
		} Crew;
	};
	// A mortar team's tube (#812, ContentionMortar): baseplate, tube and bipod from engine shapes, on the ground while the
	// team is deployed, on the gunner's back while it is carried.
	struct FTubeView
	{
		uint32 Squad = 0;
		ContentionMortar::FTubeSize Size;
		ContentionMortar::ETubeState State = ContentionMortar::ETubeState::Carried;
		UStaticMeshComponent* Tube = nullptr;
		UStaticMeshComponent* Base = nullptr;
		UStaticMeshComponent* Legs[2] = {};
		uint32 Gunner = UINT32_MAX; // the soldier serving (or carrying) it now; UINT32_MAX: none
		FVector2f At = FVector2f::ZeroVector;      // deployed: the baseplate (sim metres)
		FVector2f Dir = FVector2f(0.f, 1.f);       // deployed: the line of fire (unit, sim frame)
		float Elevation = ContentionMortar::ReadyElevationDeg;
		float LaunchedAt = -1.f; // the last RoundLaunched (recoil), game seconds
		bool bHasDir = false;
		bool bShown = true;
		bool bCarryLogged = false; // the bones it is carried between are logged once
	};

	void CreateViews();
	// The looks for a faction (loaded once): its model variants, or the mannequin placeholders if it has none.
	const TArray<FSoldierArt>& SoldierArtFor(const FString& Faction);
	const FVehicleArt& VehicleArtFor(const FString& UnitId);
	// Index: the sim soldier (picks among the placeholder mannequins); ModelRole: which model variant a faction model soldier
	// wears (#650: variant n is role n, ContentionUnitArt::ESoldierRole).
	// Look: his resolved appearance (#862; ApplyLook), or null for none.
	void MakeSoldier(FSoldierView& V, int32 Index, int32 Side, const FString& Faction,
		ContentionUnitArt::ESoldierRole ModelRole = ContentionUnitArt::ESoldierRole::Rifleman,
		const ContentionAppearance::FSoldierLook* Look = nullptr);
	// A model soldier's look (#862): Cut and Weather as custom primitive data (ContentionAppearance::SoldierData) and on
	// those of his materials that have the Cut / Weather parameters, and his kit model on KitBone if one is imported.
	void ApplyLook(FSoldierView& V, const ContentionAppearance::FSoldierLook& Look);
	// The kit model for Look (loaded once per path); null for plain or when none is imported.
	UStaticMesh* KitMeshFor(const ContentionAppearance::FSoldierLook& Look);
	void MakeVehicle(FSoldierView& V, int32 Side, const FString& UnitId);
	// A model vehicle's hull and turret swapped to the models of Look (#628); a look the model has no mesh for keeps
	// what is drawn. The turret of a wreck is gone: it is in the wreck hull.
	// bRefresh: draw the look again although it is the current one (its doors changed, #907 step 4).
	void SetVehicleLook(FSoldierView& V, ContentionUnitArt::EVehicleLook Look, bool bRefresh = false);
	// #1258: whether a vehicle may draw its immobilised hull mirrored (ContentionUnitArt::MirrorDamagedHull): not one with the
	// split-door kit, whose hit table is by side in the hull's own frame; and the hull's scale for its look now.
	static bool CanMirrorHull(const FVehicleArt& Art);
	static FVector HullScale(const FSoldierView& V, const FVehicleArt& Art, ContentionUnitArt::EVehicleLook Look);
	// #1258: one sim step's events: for each vehicle immobilised in it (VehicleDamaged mobility), the side its track comes off
	// (the hit's contact side, else the bearing of the last penetrating shooter in the step) and when (Delay: the round's
	// arrival after Now, from the combat effects).
	void NoteTrackOff(TConstArrayView<simcore::CombatEvent> Events, const TMap<uint32, float>& Delay, float Now);
	// The split-door carrier a vehicle draws for Look (its doors not all whole and the kit for it complete); null: its usual hull.
	UStaticMesh* DoorCarrierFor(const FSoldierView& V, const FVehicleArt& Art, ContentionUnitArt::EVehicleLook Look) const;
	// The door panels on the carrier drawn now (none on any other hull).
	void PlaceDoorPanels(FSoldierView& V);
	// The fittings (#1175) on the hull and turret drawn now: the live parts in either driving pose, the Wreck13 pieces cut from them
	// (burnt and seated, disabled and its seated top, the thrown top); hidden on any other mesh (the brewed-up body, the step-2 kit,
	// the older wreck hull). ParkFittings takes them off the turret before it is destroyed.
	void PlaceFittings(FSoldierView& V) const;
	// #1284: V's paint instances on the Alloy trial's material or the original, as bAlloyPaint says (only those of the ADC material).
	int32 ApplyAlloyPaint(FSoldierView& V);
	void ParkFittings(FSoldierView& V) const;
	// The component a fitting of Part sits on now and its transform relative to it (PlaceFittings' rule). bMoving: for the moving
	// plates' rail and rack (#1187), which also ride the brewed-up Wreck13 body (ARDENT.md: "The carrier stays with the hull").
	UStaticMeshComponent* FittingParent(const FSoldierView& V, ContentionFittings::EPart Part, bool bMoving, FTransform& OutRelative) const;
	// The physical hull pose of a vehicle with plates (ContentionPlates::HullFromRail of its rail as it would be drawn); unset where
	// the rail has no parent (an older wreck model).
	TOptional<FTransform> PlateHull(const FSoldierView& V) const;
	// #1250: the live intact turret the stowage's load is drawn on now (Contention.Pannier on, the kit's art has it, the vehicle has
	// plates, its live intact hull and turret models are drawn), and the load's transform relative to it; null otherwise (the damaged
	// turret, a wreck's top, a thrown one: PANNIER.md keeps the cloth on the seated intact mesh only).
	const UStaticMeshComponent* CargoTurret(const FSoldierView& V, FTransform& OutRelative) const;
	// #1187, each frame: the loose plates fall, every vehicle's plate hits due by Now are applied (in arrival order), its hinges
	// swing, and the instanced batches are drawn again (rail, rack and plates of every shown vehicle, the loose plates).
	void UpdatePlates(float Now, float DeltaSeconds);
	// #1229: the loose sheets' ground marks, one mesh per square of ground (ContentionPlates::MarkTile) rebuilt only when its marks
	// change; Contention.PlateMarks and Contention.PlateMarkCullM read every frame.
	void UpdatePlateMarks();
	// #1235, Codex's Ardent track contact (ContentionTread, Contention.Tread). SeatVehicle places a drawn ADC tank's hull on the
	// drawn ground (its ride fit) at Drawn, facing V.Yaw; false where the layer is off or the vehicle is not an ADC tank (the caller
	// draws it level). UpdateTread, each frame after the soldiers: on a new sim tick each ADC tank's observed pose goes to the layer;
	// then the window follows the camera, its changes go to the GPU and the planting's grass is pressed or stood up.
	bool SeatVehicle(FSoldierView& V, FVector2f Drawn);
	void UpdateTread();
	void UpdateVehiclePlates(FSoldierView& V, uint32 Soldier, float Now, float DeltaSeconds, TArray<ContentionPlates::FInstance>& Out);
	// QueuePlateHit on one view (a battle vehicle or a look-dev one).
	TOptional<FVector> QueuePlateHitOn(FSoldierView& V, const FVector& From, const FVector& Wear, const FVector& WearNormal, bool bPenetration,
		bool bLoss, float At) const;
	// The door hits due by Now, applied in arrival order (ContentionLtvDoors::Resolve, Respond).
	void UpdateDoorHits(FSoldierView& V, uint32 Soldier, float Now);
	// One door hit applied: the door it meets in the pose it was struck in, the mark it leaves on a plate (before the shape
	// changes), the new shape. True if the door's shape or its marks changed (the vehicle is drawn again).
	bool ApplyDoorHit(FSoldierView& V, const FSoldierView::FDoorHit& Hit, uint32 Soldier, float Now);
	// The single hull a vehicle draws for a look that is not a wreck: Codex's closed hull where there is one (#1174).
	UStaticMesh* SingleHull(const FVehicleArt& Art, ContentionUnitArt::EVehicleLook Look) const;
	// A drawn door panel's material and custom primitive data from its marks (#1174): unmarked, the mesh's own material and no
	// data; marked, Plate13 (whole or broken) or the mesh's Dent instance (bent) on slot 0 and the packed marks. Body: the wreck
	// body (WreckDoorBody), INDEX_NONE on the driving carrier.
	void BindDoorPaint(UStaticMeshComponent* Panel, const FSoldierView& V, const FVehicleArt& Art, ContentionLtvDoors::EKey Key,
		ContentionLtvDoors::ESkin Shape, int32 Body) const;
	void UpdateSoldier(int32 Index, float Now, float DeltaSeconds);
	// Puts soldier S's view V at the window of Slot (see FSoldierView::bInWindow): the model's pane SyncModelWindows gave him when the
	// building is drawn by a model that carries panes (#708, #1202), else the shell's (his slot cell moved onto the wall, at the sim's
	// storey height).
	void SetWindow(FSoldierView& V, uint32 S, const simcore::SoldierSlot& Slot) const;
	// #708, #1202: the panes of a building drawn by a model with Window_ sockets, and the men at them (FWindowBook: a free pane before
	// a shared one, kept while he holds his slot). Made on first use for that model component; a redraw (a new component) makes it
	// again, and the men inside are placed afresh.
	struct FModelWindows
	{
		TWeakObjectPtr<const UStaticMeshComponent> Model;
		FString MeshName;                                 // for the log
		int32 Floors = 0;                                 // BuildingInfo::floors: slot index = facade index * Floors + floor
		TMap<FIntPoint, int32> FacadeIndex;               // facade cell -> its index in BuildingInfo::facade (looked up, never iterated)
		ContentionGarrisonWindows::FWindowBook Book;      // no panes: the model has none (the shell's placement is used)
		// The index of Slot in Book's slots, or INDEX_NONE when its cell is not on the facade.
		int32 SlotIndex(const simcore::SoldierSlot& Slot) const;
	};
	TMap<uint32, FModelWindows> ModelWindows; // by building id, looked up, never iterated (review lesson 148)
	// The table of a building now drawn by a model that has panes, else null (no map view, no model, or no Window_ sockets).
	FModelWindows* ModelWindowsFor(uint32 Building);
	// Once a frame, before the soldiers are drawn: every building's book is brought to the men the sim has inside it now, building
	// by building in index order (FWindowBook::Update), and a building whose model went away releases its men to the shell.
	void SyncModelWindows();
	TArray<TPair<uint32, simcore::SoldierSlot>> WindowEntries;        // SyncModelWindows scratch: (soldier, slot) of every man inside
	TArray<ContentionGarrisonWindows::FOccupant> WindowOccupants; // SyncModelWindows scratch: one building's men
	// Contention.LookDev: the lineup of every model; Crowd > 0 (Contention.LookDevCrowd, #818): that many soldiers instead.
	void BuildLookDev(FVector2f At, int32 Crowd = 0);
	void PlaceRifle(FSoldierView& V) const;
	// Crew weapon (#1031): SetUpCrewKit gives a new man on foot the kit of his weapon (his faction's models, the team's gun in his
	// hands); UpdateCrewKit draws it for his team's set-up state (SetUp) and the clip he plays, each frame after his pose. Not
	// bAlive (killed or wounded): a deployed weapon stays where it stands, a shouldered launcher goes.
	void SetUpCrewKit(FSoldierView& V, const FString& Faction, uint32 Soldier);
	void UpdateCrewKit(FSoldierView& V, uint32 Soldier, ContentionUnitArt::ECrewSetUp SetUp, bool bAlive);
	template <typename T> T* CrewKitAsset(const FString& Path);
	// Infantry: play Anim (cross-fading from the last clip) at the rate for Speed (m/s).
	void PlaySoldierAnim(FSoldierView& View, ESoldierAnim Anim, float Speed, uint32 Soldier = 0) const;
	// The stance soldier Soldier is drawn in, for muzzle and impact heights (the dead: how his body ends up).
	ESoldierAnim DrawnStance(uint32 Soldier) const;
	// Infantry: fall dead at time Now: a ragdoll (#818) when his skeleton has the bones for one and Contention.Ragdoll is
	// on, else death clip Index % the deaths there are.
	void PlayDeath(FSoldierView& View, int32 Index, float Now);
	// Starts View's ragdoll from the pose he is drawn in now, pushed away from HitFrom; false if it cannot (no pose yet).
	// bLives: a living or wounded man, who gets his clip back (#1345).
	bool StartRagdoll(FSoldierView& View, float Now, bool bLives = false);
	// #1345: a man a blast wounds, or misses this close, is knocked down by it as a ragdoll, then eases into his clip. bLetGo: ease at once.
	void KnockLiving(FSoldierView& View, float Now, float DeltaSeconds, bool bLetGo);
	// #1345: the open ground (cm, at most 10 m) from From along Away before a wall or building cell of the sim's grid.
	float ThrowClearCm(const FVector& From, const FVector& Away) const;
	// The drawn ground under a body at At (sim metres), as a plane.
	ContentionRagdoll::FGround RagdollGround(FVector2f At) const;
	// #1345: the men near this frame's HE blasts flinch and go down (FSoldierView::BlastFrom, BlastUntil).
	void NoteBlasts();
	// Moves a ragdoll on by DeltaSeconds and draws the pose; nothing once it has settled.
	void UpdateRagdoll(FSoldierView& View, float DeltaSeconds);
	// Takes a ragdoll off (a look-dev man stood up again).
	void StopRagdoll(FSoldierView& View) const;
	// Dead infantry (#443): once the fall is over, the rifle leaves the hand and lies flat on the ground beside him (in
	// the hand it would sink into the ground with the hand). RaiseRifle puts it back in the hand (a look-dev man stood up).
	void DropRifle(FSoldierView& V, float Now) const;
	void RaiseRifle(FSoldierView& V) const;
	void DrawEvents(float Now);
	// Mortar teams (#812): MakeTubes adds a tube for each new infantry indirect squad; UpdateTubes decides each tube's
	// state and its crew spots from the sim (before the soldiers are drawn); PlaceTubes puts the props where the drawn
	// men are (after).
	void MakeTubes();
	void UpdateTubes(float Now);
	void PlaceTubes(float Now);
	void FadeCrowns(float DeltaSeconds); // crown fade (#309): hands the map view the units the player sees and the camera
	// The side-tint overlay (#380) for a side's model soldiers: one instance per side, made on first use; null if
	// /Game/Units/Materials/M_SoldierSideTint is missing. ApplySideTint puts it on (or takes it off) one soldier.
	UMaterialInstanceDynamic* SideTintFor(int32 Side);
	void ApplySideTint(FSoldierView& V) const;
	// A destroyed vehicle (#379): the model burnt out (M_Vehicle Burnt), its turret knocked askew and gun drooped
	// (WreckPose by Seed); a placeholder goes black. With Codex's wreck kit (#907 step 2) the burnt exterior instead, and a
	// brew-up's turret thrown from Now (TurretThrow by Seed). With Codex's Wreck13 kit (#907 step 3) the pair for the fate:
	// its turret seated on the body, or thrown, from the turret's last bearing (V.TurretYaw against V.Yaw).
	void Wreck(FSoldierView& V, uint32 Seed, float Now);
	// The thrown turret's flight (#907 step 2): placed for Now until it lands, then left lying. #1236: a top thrown on Codex's ring
	// (V.Keel) follows its solver instead, and its contacts make their dust, sound and mark (KeelContact).
	void UpdateThrownTurret(FSoldierView& V, float Now);
	// #1236 (Contention.Keel): throws a Wreck13 top already placed on its mount (V.Thrown, V.Throw) on Codex's ring when its pair is
	// the ring's; false (the arc is drawn) otherwise, or when the release refuses it.
	bool ThrowOnRing(FSoldierView& V);
	// One contact of a top thrown on the ring, Now being the game time it is drawn at: the dust, the sound and the ground mark at the
	// contact's own time, when the player sees the vehicle and the contact is not stale (ContentionKeel::StaleS).
	void KeelContact(FSoldierView& V, const ContentionKeel::FContact& C, float Now);
	// The drawn ground's height for the ring's solver (world cm; NaN off the map).
	double KeelGroundCm(double X, double Y) const;
	// The plate marks' ground (#1229) at a world point (cm): its class and wetness; and its drawn height (NaN off the map).
	ContentionPlates::FMarkGround MarkGroundAt(double X, double Y) const;
	double MarkHeightAt(double X, double Y) const;
	// Codex's mark material, looked for once (null: no marks; logged).
	bool EnsurePlateMarkMaterial();
	// WreckAnchors for one view, drawn now, with the body of Set.
	bool AnchorsOf(const FSoldierView& V, ContentionUnitArt::EWreckSet Set, ContentionUnitArt::FWreckAnchors& Out) const;
	// The ground scorch under a wreck drawn with a kit body (#1041): Codex's wreck_scorch decal sized to the body's footprint,
	// seeded by Seed. Each one laid draws over those laid before it (a fixed sort order, so two that overlap never flicker).
	void LayWreckScorch(FSoldierView& V, const FVehicleArt& Art, uint32 Seed);

	// Crew bail-out (#907 step 5, ContentionUnitArt::BailOutPose): a man of a crew the sim just spawned on a dead vehicle (its
	// CrewBailed event), drawn climbing out of one of its hatches from Start. The hatch, the deck's edge and the landing point
	// (world cm) are fixed the first frame he climbs (the vehicle is drawn dead by then). Kept by soldier until he is out, or
	// until he falls (then FSoldierView::BailFellAt holds where he lies).
	struct FBail
	{
		uint32 Vehicle = 0;
		float Start = 0.f;
		int32 Order = 0; // his place in the crew: which hatch (Order % hatches)
		bool bPlaced = false;
		bool bFromHatch = false; // placed at a Hatch_N socket (else the middle of the deck)
		FVector Hatch = FVector::ZeroVector;
		FVector Edge = FVector::ZeroVector;
		FVector Land = FVector::ZeroVector;
	};
	TMap<uint32, FBail> Bails;
	// Soldier S's bail now (Phase Done: none); fixes its points on the first frame he climbs. Ends (and forgets) it once he is out.
	// A man killed before or while getting out is drawn fallen at his landing point (Phase Catch, Catch 0) from then on.
	ContentionUnitArt::FBailPose BailPoseOf(FSoldierView& V, uint32 S, bool bAlive, float Now);
	// Fixes B's hatch, deck edge and landing point on its vehicle as drawn now; false when the vehicle is not drawn.
	bool PlaceBail(FBail& B);
	// For the summary line: crews, men drawn climbing out, of them out of a model's hatch, and men killed before or while getting
	// out (drawn fallen beside the hull).
	int32 BailOutsDrawn = 0, BailMenDrawn = 0, BailFromHatch = 0, BailDied = 0;
	// For the summary line (#1258): vehicles immobilised by an event seen here, and immobilised hulls drawn mirrored.
	int32 TracksShed = 0, TracksMirrored = 0;

	UMaterialInstanceDynamic* SideTints[2] = {};
	bool bSideTintTried = false;
	bool bSideTintOn = true; // Contention.SoldierTint
	UMaterialInterface* WreckScorchMaterial = nullptr; // #1041, build_vfx.py; kept alive by Loaded
	bool bWreckScorchTried = false;
	int32 WreckScorchesLaid = 0; // the next scorch's place in the sort order

	UPROPERTY() TObjectPtr<UContentionSimSubsystem> Subsystem;
	UPROPERTY() TObjectPtr<UContentionVfxComponent> Vfx;
	UPROPERTY() TObjectPtr<UContentionAudioComponent> Audio; // combat audio (#353), fed the same steps as Vfx
	UPROPERTY() TObjectPtr<UContentionDestructionFxComponent> DestructionFx; // dust, debris, chips, sections, shake (#616)
	UPROPERTY() TObjectPtr<UContentionBreachComponent> Breach; // own placed charges as props (#450)
	UPROPERTY() TObjectPtr<UContentionWeatherComponent> WeatherFx; // the sim's weather as fog, sun and rain (#940)
	UPROPERTY() TArray<TObjectPtr<UObject>> Loaded; // keeps the assets below alive
	// #1187: one instanced batch per moving-plate mesh (ContentionPlates::EMesh), made on first use, refilled every frame.
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> PlateBatches[ContentionPlates::MeshCount];
	ContentionPlates::FLoose LoosePlates;
	// #1235: the tread layer (null while off), its window texture, and what it was last cleared for: the viewer, the fog switch, the
	// sim and its tick (a rewind, a fresh battle or a change of viewer clears it).
	TUniquePtr<ContentionTread::FLayer> Tread;
	UPROPERTY() TObjectPtr<UTexture2D> TreadTexture;
	const void* TreadSim = nullptr;
	int64 TreadTick = -1;
	int32 TreadViewer = -1;
	bool bTreadFog = true;
	bool bTreadPassSet = false;
	FLinearColor TreadArea = FLinearColor::Transparent;
	int64 TreadPlantsMoved = 0;
	int64 TreadSeatFits = 0;
	int64 TreadSeatFailed = 0;
	double TreadSeatSeconds = 0.0;
	double TreadPlantSeconds = 0.0;
	double TreadWorstFrameMs = 0.0;
	TMap<int32, FVector4f> TreadLastAt; // each ADC tank's position and map yaw on the last tick observed, for the motion log line
	TMap<int32, uint8> TreadMotion;     // and how it was moving then (0 still, 1 rolling, 2 pivoting, 3 reversing)
	int32 TreadStrikeMode = 0;          // #1285: Contention.TreadStrike as the layer was made with
	TArray<FVector3d> TreadPoses;       // #1285: this tick's observed poses (map x, y, yaw) for the Strike stems
	// What each batch drew last (world transforms, custom floats): an unchanged batch is not touched, a same-count one updated in place.
	TArray<FTransform> PlateDrawnTransforms[ContentionPlates::MeshCount];
	TArray<float> PlateDrawnData[ContentionPlates::MeshCount];
	TArray<ContentionPlates::FInstance> PlateInstances; // kept, so no allocation each frame
	int32 PlateHitsApplied = 0, PlateContacts = 0, PlatesReleased = 0; // for the summary line
	// #1250's summary line: hits offered to a drawn load, how many met the turret steel first, how many marked or changed a load, the
	// most load instances in the batch at once (before its draw cut), and the time inside RecordCargo (the steel traces).
	int32 CargoOffered = 0, CargoTurretFirst = 0, CargoChanged = 0, PeakCargoDrawn = 0;
	double CargoSeconds = 0.0;
	// #1236: the ring throws for the summary line: made, refused (the arc drawn), in flight now and at most; their contacts (made
	// effects, hidden by fog, stale), marks, and the solver's totals over finished throws (worst throw's solver time, largest memory),
	// and its worst single frame over every throw (all their solving in one frame, finished or not).
	int32 KeelThrows = 0, KeelRefused = 0, KeelLive = 0, PeakKeelLive = 0;
	int32 KeelShown = 0, KeelHidden = 0, KeelStale = 0, KeelMarks = 0;
	int64 KeelTicks = 0, KeelGroundNodes = 0;
	double KeelSolverSeconds = 0.0, KeelWorstMs = 0.0, KeelWorstFrameMs = 0.0, KeelFrameSeconds = 0.0;
	SIZE_T PeakKeelBytes = 0;
	TArray<ContentionKeel::FContact> KeelScratch; // kept, so no allocation each frame
	int32 PeakLoosePlates = 0;
	// #1229: Codex's mark material (loaded once, on the first loose plate; null: no marks), the squares drawn (by MarkTile) and the
	// mark ids each was last built from, the marks' serial they match, and the numbers for the summary line.
	UPROPERTY() TObjectPtr<UMaterialInterface> PlateMarkMaterial;
	bool bPlateMarkMaterialTried = false;
	UPROPERTY() TMap<FIntPoint, TObjectPtr<UProceduralMeshComponent>> PlateMarkTiles;
	TMap<FIntPoint, TArray<uint64>> PlateMarkTileIds;
	uint64 PlateMarksDrawnSerial = 0;
	bool bPlateMarksShown = true;
	int32 PlateMarkCullCm = 0;
	int32 PlateMarkSectionUpdates = 0, PeakPlateMarks = 0, PeakPlateMarkTriangles = 0;
	double PlateMarkUploadSeconds = 0.0, PlateMarkUploadWorstMs = 0.0;
	SIZE_T PeakPlateMarkBytes = 0;
	ContentionPlates::FMarkSection PlateMarkScratch; // kept, so no allocation each rebuild

	TArray<FSoldierArt> Placeholders; // Manny and Quinn, tinted by side
	TMap<FString, TArray<FSoldierArt>> SoldierArts; // by faction id
	TMap<FString, FVehicleArt> VehicleArts;          // by unit id
	TMap<FString, UStaticMesh*> KitMeshes;           // by asset path (#862); null: tried, not imported (kept alive by Loaded)
	TMap<FString, UObject*> CrewKitAssets;           // by asset path (#1031); null: tried, not imported (kept alive by Loaded)
	int32 LookMaterials = 0;                         // soldier materials given Cut / Weather instances (#862), for the log
	UStaticMesh* Cube = nullptr;
	UStaticMesh* Cylinder = nullptr;
	UMaterialInterface* ShapeMaterial = nullptr;

	TArray<FSoldierView> Views;
	// #1284: the Alloy paint trial (SetAlloyPaint); the two parents, loaded when it is first turned on.
	bool bAlloyPaint = false;
	UPROPERTY() TObjectPtr<UMaterialInterface> AlloyPaintFrom;
	UPROPERTY() TObjectPtr<UMaterialInterface> AlloyPaintTo;
	TArray<FSoldierView> LookDev; // Contention.LookDev's lineup: models only, not sim soldiers
	TArray<FTubeView> Tubes;      // mortar teams (#812)
	int32 TubeSquadsSeen = 0;     // squads MakeTubes has looked at
	int32 LaunchesDrawn = 0;      // RoundLaunched recoils drawn, for the -ContentionSeconds summary line
	float StartTime = 0.f;
	struct FShotMark { float Time; FVector Where; };
	TArray<FShotMark> RecentShots; // where the fighting is, for the camera
	struct FMissileWarning { uint32 Target; uint32 ImpactTick; };
	TArray<FMissileWarning> MissileWarnings; // own vehicles warned of a missile in flight (#388)
	FString CaptureDir;
	float CaptureSeconds = 0.f; // 0 = run until closed
	float CaptureFrom = 0.f;    // game seconds before -ContentionCapture starts writing frames
	bool bCaptureUI = false;    // -ContentionCaptureUI: the captured frames include the HUD
	TUniquePtr<ContentionFilm::FRecorder> Film; // -ContentionFilm (#1321); null without it
	bool bAssetsReady = false;
	bool bBreachReady = false; // UContentionBreachComponent::Init found the engine shapes
	bool bVfxTried = false; // UContentionVfxComponent::Init runs once, when the battle first draws
	int32 CaptureFrame = 0;
	int32 FrameCount = 0;
	int32 TracersDrawn = 0; // Shot events drawn, for the -ContentionSeconds summary line
	int32 CoverHitsDrawn = 0; // CoverHit impacts drawn on the cover (#125)
	int32 TracersClipped = 0; // tracers from shooters the player cannot see, drawn short (hud.md 8.3)
	TArray<FVector> CrownTargets;     // FadeCrowns: kept, so no allocation each frame
	static constexpr float CrownTargetLiftCm = 120.f; // a unit is looked at this high above his feet (a man's chest, a hull)
	int32 MaxHidden = 0;      // most enemy soldiers hidden by fog in one frame, for the summary line
	int32 RagdollsStarted = 0; // for the summary line (#818)
	int32 BlastThrows = 0;     // #1345: those thrown off the ground by an HE blast
	int32 BlastKnocks = 0;     // #1345: living and wounded men knocked down by one (not counted among the ragdolls: they get their clips back)
	int32 RagdollsSettled = 0;
	float RagdollSettleSum = 0.f; // seconds from death to settled, summed over RagdollsSettled
	double WallStart = 0.0;
};
