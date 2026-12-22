#pragma once

#include "CoreMinimal.h"
#include "simcore/grid.h"

namespace simcore { struct DataTables; }

// Where the unit models live (#360). tools/unreal/setup_units.py builds them under /Game/Units from the FBX files the
// Blender scripts (tools/unreal/soldier_meshes.py, vehicle_meshes.py) write; the battle view loads them by these names
// and falls back to the template mannequins and grey boxes when one is missing (a fresh clone has no Content/).
// Presentation only: nothing here feeds the sim (CLAUDE.md rule 3).
namespace ContentionUnitArt
{
// Soldier variants per faction the battle view looks for (_0, _1, ...; it stops at the first missing one).
inline constexpr int32 MaxSoldierVariants = 4;
// The animations setup_units.py retargets to every soldier skeleton (A_<name> in its Anims folder; the combat ones are
// authored by tools/unreal/soldier_anims.py on the template mannequin as SRC_<name>, #378).
enum class ESoldierAnim : uint8
{
	Idle,      // standing, rifle up (a man who has just stopped)
	Walk,
	Run,
	Fire,      // standing, firing
	Hit,       // standing, flinching from a hit (one-shot)
	Kneel,     // halted: kneeling, rifle up (the sim's stationary posture is a crouch)
	KneelFire,
	KneelHit,
	Prone,     // pinned: lying flat (combat.md 4.4)
	ProneFire,
	ProneHit,
	Crawl,     // pinned and moving
	CrouchWalk, // moving bent low: careful pace, or under fire (suppressed) (#818)
	Dive,       // dropping to the ground when pinned (one-shot, ends in the prone pose) (#818)
	TurnLeft,   // standing, stepping round on the spot (#818)
	TurnRight,
	PushThrough, // shoulder first through live brush, on the walk stride
	Count
};
// The asset name part (A_<name>, SRC_<name>).
CONTENTION_API const TCHAR* SoldierAnimName(ESoldierAnim Anim);
// What to play when a skeleton lacks Anim (older Content/): the nearest pose it may have, ending at Idle.
CONTENTION_API ESoldierAnim SoldierAnimFallback(ESoldierAnim Anim);
inline constexpr int32 DeathAnimCount = 5; // Death0..Death4

// His squad's pace (the sim's MovePace, orders.md 3), as the clips read it.
enum class ESoldierPace : uint8
{
	Normal,
	Fast,    // a rush: he runs
	Careful, // half speed, hard to see: he moves bent low
};

// Where his squad's crew weapon is in its set-up cycle (arcs.md 5.2; the sim's World::squadSetUp, #1030), as the clips read
// it. None: not a listed team (MG or AT team), or a team on the move.
enum class ECrewSetUp : uint8
{
	None,
	SettingUp, // halted, the weapon going into action (setup_s)
	Ready,     // set up: the weapon may fire
	Packing,   // ordered on, the weapon coming out of action (teardown_s) before the team moves
};

// What a soldier is doing, read from the sim each frame by the battle view (presentation only, CLAUDE.md rule 3).
struct FSoldierAnimInput
{
	float SpeedMps = 0.f;       // drawn speed: his move over the last tick
	bool bPinned = false;       // suppression state pinned: lying flat, crawls when he moves
	bool bSuppressed = false;   // suppression state suppressed (not pinned): kneels at once, moves bent low (#818)
	bool bWalkingToCover = false; // the sim sends him to a cover cell (World::soldierWalkingToCover): under fire he runs (#824)
	ESoldierPace Pace = ESoldierPace::Normal;
	float StillSeconds = 0.f;   // how long he has stood still (0 while moving)
	float TurnDegPerSec = 0.f;  // how fast he is drawn turning (positive: to his right, as Unreal yaw)
	bool bFiring = false;       // fired within the last FireHoldSeconds
	bool bHit = false;          // hit and alive, or a near miss (gained suppression), within the last HitHoldSeconds
	ESoldierAnim Was = ESoldierAnim::Count; // the clip playing now (Count: none yet)
	bool bWasDone = false;      // that clip does not loop and has reached its end
	// Drills (drills.md 10 animation cues, #840), all sim state (CLAUDE.md rule 3):
	bool bBlastDown = false; // #1345: an HE round went off near him a moment ago: halted, he drops flat
	bool bReacting = false; // his squad is on the ground after a contact (World::squadReacting)
	bool bWounded = false;  // a casualty wounded, not killed (World::soldierWounded): lies, crawls, no ragdoll
	bool bHauled = false;   // wounded and being pulled by a dragger: he lies still while the body slides
	bool bHauling = false;  // alive and pulling a wounded man (World::soldierDragging, with the man in tow)
	// Bounding (drills.md 4, 10, #837/#840): his team is on the move (World::soldierRushing: he runs), or his squad is
	// bounding and his team is the one holding (he kneels at once and fires; pinned, he stays flat).
	bool bRushing = false;
	bool bBoundDown = false;
	// Cover (#908, formations.md 11): the sim's rank of the cell he stands in against his squad's threat point Q
	// (World::soldierCoverRank): 2 heavy cover or hidden, 1 light cover, 0 none. A man behind cover goes down at once
	// instead of standing a moment first; suppressed behind it he lies flat, otherwise he kneels over it (#1006).
	uint32 CoverRank = 0;
	bool bPushThrough = false; // moving across intact brush, clear in an opening
	// The squad leader or a machine gunner: stays kneeling (aiming, directing), never lies down for cover (#908).
	bool bKeepsKneeling = false;
	// Crew weapon (arcs.md 5.2, #1030): his team's set-up state, and whether he is the man on the gun (the machine gunner of
	// an MG team). A team that sets up goes down at once; in the open its gunner lies behind the gun, and gets back on a knee
	// while it packs up.
	ECrewSetUp SetUp = ECrewSetUp::None;
	bool bCrewGunner = false;
};
inline constexpr float MovingMps = 0.3f;     // slower than this counts as still (interpolation noise)
// A wounded man crawls at drills.casualty.crawl_mps (0.3 m/s, drills.md 6), right at MovingMps: he counts as moving above
// this instead. Nothing else moves a casualty, so there is no noise to filter.
inline constexpr float WoundedMovingMps = 0.05f;
// Faster than this runs (#824, formations.md 13.5): a normal move (2.2 m/s) and a follower catching up (2.75) walk, the fast
// pace (3.3) runs.
inline constexpr float RunMps = 3.0f;
inline constexpr float TurnInPlaceDegPerSec = 45.f; // a standing man turning faster than this steps round
// How fast he is drawn turning, from his yaw last frame and now (degrees per second, positive to his right). A change
// larger than MaxDegPerSec allows in that time is a yaw set outright (leaving a ramp, a window), not a turn: 0.
CONTENTION_API float SoldierTurnDegPerSec(float YawBefore, float YawNow, float DeltaSeconds, float MaxDegPerSec);
// The drag (drills.md 6, 10, #840): the sim puts a hauled wounded man on his dragger's own position every tick, so he is
// drawn this far behind him, against the way they move, and stays that far off where the drag ends.
inline constexpr float HaulBehindMetres = 0.9f;
// The two count as hauling (not the dragger still walking to him) while the sim has them this close (metres).
inline constexpr float HaulTogetherMetres = 0.05f;
CONTENTION_API bool IsHauling(FVector2f Dragger, FVector2f Wounded);
// Where a hauled man is drawn from his sim position: HaulBehindMetres back along Step (their move this tick); Previous when
// they did not move (so he stays put where the drag ends).
CONTENTION_API FVector2f HaulOffset(FVector2f Step, FVector2f Previous);
// The carry (crossing.md 5.4, #1257): the sim puts a carried wounded man on his bearer's own position every tick. He is drawn
// lying (the prone pose, still) across the bearer's shoulders: lifted this far and turned square to the bearer's facing. A
// stand-in until a fireman's-carry pair clip exists, as the drag's is (#826).
inline constexpr float CarriedLiftCm = 120.f;
inline constexpr float CarriedYawDeg = 90.f;
// A man getting out of a carrier walks from the hull centre to the ramp point over this long (transport.md 13).
inline constexpr float RampExitSeconds = 1.2f;
// #907 step 5, crew bail-out (vehicles.md 8.6): the sim puts a dead vehicle's surviving crew, a new squad, on the hull centre and
// they fall back at once. Each man is drawn instead climbing out of a hatch (up from inside, unseen, BailBelowHatchCm below the
// rim), crossing the deck to its edge, jumping down BailOutsideCm outside the hull, then easing onto where the sim has him by
// then. The first man is out BailFirstSeconds after the vehicle's death plays, each next one BailGapSeconds later.
inline constexpr float BailFirstSeconds = 0.8f;
inline constexpr float BailGapSeconds = 0.7f;
inline constexpr float BailClimbSeconds = 0.6f;
inline constexpr float BailCrossSeconds = 0.4f;
inline constexpr float BailDropSeconds = 0.45f;
inline constexpr float BailCatchSeconds = 1.f;
inline constexpr float BailBelowHatchCm = 140.f;
inline constexpr float BailOutsideCm = 80.f;
inline constexpr float BailHopCm = 30.f; // the jump's rise over the straight line down
inline constexpr float BailSpreadCm = 70.f; // along the hull between men who leave by the same hatch
enum class EBailPhase : uint8 { Inside, Climb, Cross, Drop, Catch, Done };
struct FBailPose
{
	EBailPhase Phase = EBailPhase::Done;
	FVector At = FVector::ZeroVector; // Climb, Cross, Drop: his feet (world cm)
	float Catch = 1.f;                // Catch: 0 at the landing point .. 1 where the sim has him (eased)
};
// A man ElapsedS after his own start (negative: still inside), climbing out at Hatch (world cm, the hatch rim), crossing to
// Edge (the deck's edge, world cm) and landing at Land (the ground, world cm). NaN: Done.
CONTENTION_API FBailPose BailOutPose(float ElapsedS, const FVector& Hatch, const FVector& Edge, const FVector& Land);
// The deck's edge and the landing point (vehicle frame, cm) for a hatch at HatchLocal on a hull box: straight out to the nearer
// side (+Y or -Y) at the hatch's height, and BailOutsideCm past that side at the box's foot. Round is how many men left by
// that hatch before this one: each next one goes down BailSpreadCm further along the hull (ahead, behind, then twice as far...),
// kept within the hull's length, so a crew cut down as they get out does not lie in one heap.
CONTENTION_API void BailEdgeLocal(const FBox& Hull, const FVector& HatchLocal, FVector& OutEdge, FVector& OutLand, int32 Round = 0);
inline constexpr float KneelAfterSeconds = 0.6f; // a man who stops stands a moment, then kneels
inline constexpr float FireHoldSeconds = 1.5f;
inline constexpr float HitHoldSeconds = 0.7f; // the hit reaction's length
inline constexpr float FlinchGapSeconds = 2.5f; // near misses make a man flinch at most once in this long after one
// The clip for that state: a dive under way plays to its end; wounded -> prone (crawl while he moves on his own, still
// while hauled), falling there first (Dive) from a standing clip; hauling and moving -> crouch-walk (the drag's stand-in
// until the pair clip, #826); moving to cover while suppressed, pinned or reacting -> run (the scramble, #824); reacting
// to a contact -> prone, diving there first from a standing clip (drills.md 10);
// pinned -> prone (crawl if moving), dropping there first (Dive) from a standing clip; moving -> run
// on a fast pace, crouch-walk on a careful one or suppressed, else walk or run by speed; still -> stand (stepping round
// while he turns), then kneel (at once when suppressed); a team's crew weapon setting up or set up (#1030) -> kneel at
// once (a man the halt sends on to cover: once he is there), its gunner lying behind the gun in the open (dropping there
// first from a standing clip); packing up -> kneel; firing and hits use the stance's own fire / hit clip (a moving man
// keeps walking).
CONTENTION_API ESoldierAnim ChooseSoldierAnim(const FSoldierAnimInput& In);
// Features a man is never drawn standing in (#908): the picture puts him against them, on the far side from the threat.
CONTENTION_API bool IsSolidFeature(simcore::Feature F);
// Where a halted man is drawn (sim metres) when the sim's cell for him is Solid (a hedge, wall or fence cell): just clear
// of that cell's edge on the neighbouring side that points furthest from Threat (no Threat: the nearest free side), with
// his place along the edge kept. Pos itself when its cell is free or all four neighbours are solid. Cells are
// simcore::kCellSizeM square. Presentation only: the sim keeps him at the cell.
CONTENTION_API FVector2f OutOfSolidCell(FVector2f Pos, TOptional<FVector2f> Threat, TFunctionRef<bool(int32, int32)> Solid);
// A fixed offset (sim metres) for a halted man behind cover so a squad's line is not a ruler (#908): up to LooseSideMetres
// sideways (across the way he faces; Threat, else the +Y direction) and up to LooseBackMetres away from the threat, both
// from his soldier id and position only (the same man always stands in the same place). Presentation only.
CONTENTION_API FVector2f LooseOffset(uint32 SoldierId, FVector2f Pos, TOptional<FVector2f> Threat);
inline constexpr float LooseSideMetres = 0.7f;
inline constexpr float LooseBackMetres = 0.3f;
// Where a halted man behind cover sits inside his cell (#908): LooseOffset's sideways spread, but pulled toward the
// nearest solid cell (hedge, wall, fence, building) within about 70 degrees of Q, until his root is StandOffMetres (plus his own
// CoverDepthMetres) from the FACE of what is drawn there. That cell may be up to CoverFaceSearchCells away: the sim stops a
// man where the cover is within its reach, or hidden behind it at any distance (formations.md 11.1 rank 2: Q cannot see the
// cell), not always beside it (#1006, #1020: a weapons team's men stood 6 to 7 m back, four cells). FaceInset gives, per cell, how far inside it the
// face is from its near edge (CoverFaceInsetMetres), or a negative number when the cell is not solid. With no solid cell
// toward Q it is LooseOffset. *bOutAgainstFace (when given) says whether a face was found: then he may stand in the near strip
// of the solid cell, clear of the face by construction. Presentation only.
CONTENTION_API FVector2f AgainstCoverOffset(uint32 SoldierId, FVector2f Pos, TOptional<FVector2f> Threat,
	TFunctionRef<float(int32, int32)> FaceInset, float StandOffMetres, bool* bOutAgainstFace = nullptr);
inline constexpr int32 CoverFaceSearchCells = 5;
// How thick the map view draws each line feature (BuildWalls' FWallStyle::ThickM; the dressing's hedge footprint; the grey fence).
inline constexpr float WallThicknessM = 0.6f;
inline constexpr float HedgeThicknessM = 1.2f;
inline constexpr float FenceThicknessM = 0.1f;
// From the near edge of a solid cell to the face of what is drawn in it, metres.
CONTENTION_API float CoverFaceInsetMetres(simcore::Feature F);
// Root to cover face (#1006). A kneeling man has his shoulder near it. A prone man's root is at his chest (his head is 0.15 m
// ahead of it, measured on the drawn skeleton) and his rifle is taken to reach about 0.5 m past the head (a judgement from the
// captures, not a measurement): the muzzle at the face.
inline constexpr float CoverStandOffKneelMetres = 0.5f;
inline constexpr float CoverStandOffProneMetres = 0.6f;
CONTENTION_API float CoverStandOffFor(ESoldierAnim Anim);
// Per-man extra distance back from the face (0 to CoverDepthVarMetres, from his id) so a squad's line is not at one depth.
inline constexpr float CoverDepthVarMetres = 0.4f;
CONTENTION_API float CoverDepthMetres(uint32 SoldierId);
// A fixed yaw offset (degrees) from his id: 10 to 25 either way, so neighbours facing Q never point the same way (#908).
CONTENTION_API float CoverYawSpreadDeg(uint32 SoldierId);
// How far (metres) past the cell edge he stands, so his body clears the hedge or wall.
inline constexpr float CoverStandOffMetres = 0.55f;
// Read the current world grid, including cleared gaps. Progress is measured from the entry side.
struct FCrossing
{
	bool bPushThrough = false;
	float VaultPhase = -1.f; // entry to landing, negative when no obstacle needs stepping over
	float Scale = 1.f; // damaged obstacle height relative to a full wall
};
CONTENTION_API FCrossing CrossingAt(const simcore::GameplayGrid& Grid, const FVector2f& Point, const FVector2f& Step,
	const simcore::DataTables* Data = nullptr);
CONTENTION_API float VaultWeight(float Phase);
inline constexpr float VaultLiftCm = 72.f;

// A wall climb uses the simulation clock. Negative lift bends the knees on the ground.
struct FWallPose
{
	float Phase = -1.f;
	float OffsetCm = 0.f; // signed distance along the normal from the centre of the cap
	float HeightCm = 0.f;
	float LiftCm = 0.f;
	float Support = 0.f;
	float Turn = 0.f;
	FVector2f Lead = FVector2f::ZeroVector;
	FVector2f Rear = FVector2f::ZeroVector;
};
CONTENTION_API FWallPose WallPose(float Phase, float OffsetCm, float HeightCm, uint32 Soldier = 0);
// The yaw a man on foot wants to face (Unreal degrees): his target's while he has one; else the way he steps while he moves
// (Step is his move this tick, metres); else, halted, his squad's cover threat point Q when it has one (#824, formations.md
// 13.5); else the yaw he has. Threat and Pos are sim metres; a threat on top of him (under 0.1 m) keeps CurrentYaw.
CONTENTION_API float SoldierWantYaw(float CurrentYaw, TOptional<float> TargetYaw, bool bMoving, FVector2f Step, FVector2f Pos,
	TOptional<FVector2f> Threat);
// Play rate: walking, running and crawling clips follow his speed (so feet do not slide much), others 1.
// Start fraction for a walking or running cycle. All other actions start at zero.
CONTENTION_API float GaitStart(ESoldierAnim From, ESoldierAnim To, uint32 Soldier, float PreviousFraction);
CONTENTION_API float SoldierAnimRate(ESoldierAnim Anim, float SpeedMps);
// Seconds to cross-fade from one clip to the next: quick for fire and hits, longer to kneel, longest to drop prone; quick
// into a dive (it starts from the pose he is in) and from it to the ground clips (it ends in their pose).
CONTENTION_API float SoldierAnimBlendSeconds(ESoldierAnim From, ESoldierAnim To);
// Hit reactions and the dive play once; every other clip loops.
CONTENTION_API bool SoldierAnimLoops(ESoldierAnim Anim);
// A man killed while on the ground (prone, crawling) stays there: the template death clips start standing, so he would
// rise to fall. He plays his prone hit once instead and holds its last (prone) frame.
CONTENTION_API bool SoldierDiesLying(ESoldierAnim Anim);
// Above his feet, in the pose Anim draws: his rifle's muzzle (where tracers and flashes start) and his chest (where
// rounds that hit him end). Standing 145 / 110 cm (the heights before #378), kneeling and prone lower.
CONTENTION_API float SoldierMuzzleCm(ESoldierAnim Anim);
CONTENTION_API float SoldierChestCm(ESoldierAnim Anim);
// The hull mesh's socket the turret hangs on (setup_units.py adds it from vehicle_meshes.py's turret ring).
inline const FName TurretSocket(TEXT("Turret"));
// The skeleton bone the rifle hangs on. The rifle FBX has its firing-hand grip at the origin and its muzzle along +X
// (soldier_meshes.py); its place in the bone's frame is GRifleInHand in ContentionBattleView.cpp.
inline const FName RifleBone(TEXT("hand_r"));

// The soldier model a man wears (#650, Codex run 15-b): variant n of a faction is role n, so SK_Soldier_<f>_<n> matches this
// enum. Cosmetic only: the sim decides who carries what, the picture reads it.
enum class ESoldierRole : uint8
{
	Rifleman = 0,
	Gunner = 1,     // carries a machine gun (the LMG model, with the LMG in his hands)
	Leader = 2,     // the squad's leader (radio)
	AntiArmour = 3, // carries a missile or rocket launcher (stowed on his back)
	Count
};
// The role of a man: the squad leader is the leader whatever he carries; then a launcher carrier; then a machine gunner;
// everyone else is a rifleman.
CONTENTION_API ESoldierRole ChooseSoldierRole(bool bSquadLeader, bool bMachineGun, bool bLauncher);
// The screen size (the model's bounds against the screen height) each of a soldier model's three authored LODs takes over
// at, LOD0 first. LOD1 (5-6k triangles) is for ~40 m and LOD2 (1.6-1.8k) for ~150 m, where the run's sheets judged them;
// python cannot set these on a skeletal mesh, so the battle view does when it loads one.
inline constexpr float SoldierLodScreenSizes[] = {1.0f, 0.07f, 0.025f};
// His weapon model: the LMG for a gunner, else the faction rifle (the anti-armour man's launcher is on the soldier mesh).
CONTENTION_API bool SoldierHoldsLmg(ESoldierRole Role);

// A data id made safe for an asset name: lower-case letters, digits and '_' kept, anything else dropped. Unit and
// faction ids come from data/*.csv (trusted, but they end up in a package path).
CONTENTION_API FString AssetId(const FString& Id);
// Object paths ("/Game/Units/...Name.Name"); empty if the id has nothing usable in it.
CONTENTION_API FString SoldierMeshPath(const FString& Faction, int32 Variant);
CONTENTION_API FString SoldierAnimPath(const FString& Faction, int32 Variant, const FString& Anim);
CONTENTION_API FString RiflePath(const FString& Faction);
// The faction's LMG (SM_Lmg_<f>, #650); empty if the id has nothing usable in it.
CONTENTION_API FString LmgPath(const FString& Faction);
// The side-tint overlay every model soldier wears (#380): side colour faded in with distance (setup_units.py).
inline constexpr const TCHAR* SoldierSideTintPath = TEXT("/Game/Units/Materials/M_SoldierSideTint.M_SoldierSideTint");
// Part is "Hull" or "Turret", or a state's part from VehicleLookPart.
CONTENTION_API FString VehiclePartPath(const FString& UnitId, const TCHAR* Part);

// How a model vehicle is drawn (#628): its sound hull and turret; the immobilised pair (tracks off, the sim's
// soldierImmobilised); the wreck, which has no turret of its own (its thrown turret is in the hull mesh).
// tools/unreal/vehicle_states.py (asset_name) makes the assets with these suffixes.
enum class EVehicleLook : uint8
{
	Sound,
	Immobilised,
	Wreck,
};
// Dead beats immobilised beats sound: a vehicle the sim has killed is a wreck whatever it was.
CONTENTION_API EVehicleLook VehicleLook(bool bDead, bool bImmobilised);
// The part name for VehiclePartPath: "Hull", "Hull_Damaged", "Hull_Wreck", "Turret", "Turret_Damaged"; nullptr for a
// wreck's turret (none).
CONTENTION_API const TCHAR* VehicleLookPart(EVehicleLook Look, bool bTurret);

// The side an immobilised vehicle's thrown track comes off (#1258, crossing.md 7), in the sim's HullContact convention: +1
// the hull's left (counter-clockwise from its heading), -1 its right, 0 not known. A side hit's contact side (ContactSide,
// the sim's); otherwise (a front, rear or top hit) the side of the heading the shooter stood on (HeadingSim and ToShooterSim
// in sim metres, ToShooterSim from the vehicle to the shooter); 0 for a shooter dead ahead or astern, none, or a zero
// heading. Presentation only: the sim never reads which track came off.
CONTENTION_API int32 TrackOffSide(int32 ContactSide, FVector2f HeadingSim, TOptional<FVector2f> ToShooterSim);
// The side of the immobilised hull model's own thrown track: the vehicle's right. Codex's run-13 generator (not in the repo)
// builds every unit with `bad_side = -1` in the hand-over frame that tools/unreal/vehicle_states.py describes as "(x forward,
// y left, z up)"; the #1258 look-dev stills show it on the right of SM_edp_mbt_Hull_Damaged and SM_adc_mbt_Hull_Damaged.
inline constexpr int32 DamagedModelTrackSide = -1;
// Whether the immobilised hull is drawn mirrored across its centre line, so that its thrown track is on Side: only for a
// known side that is not the model's own.
CONTENTION_API bool MirrorDamagedHull(int32 Side);

// The turret's yaw (world degrees) this frame: toward the target if there is one, else back over the hull's front,
// turning at most MaxDegrees from Current.
CONTENTION_API float TurretYaw(float Current, float HullYaw, TOptional<float> TargetYaw, float MaxDegrees);

// M_Vehicle's per-vehicle parameters (#379, setup_units.py build_vehicle_master): metres driven (turns the wheels and
// runs the track links), the gun's pitch in degrees (up positive), and the burnt-out wreck state 0..1.
inline const FName VehicleDistParam(TEXT("Dist"));
inline const FName VehicleGunPitchParam(TEXT("GunPitch"));
inline const FName VehicleBurntParam(TEXT("Burnt"));
// The gun's elevation limits (degrees) and the pitch toward a target `Rise` metres above (negative: below) the gun
// at `Range` metres; Range <= 0 gives 0.
inline constexpr float MinGunPitch = -8.f;
inline constexpr float MaxGunPitch = 18.f;
CONTENTION_API float GunPitchToward(float Rise, float Range);
// The pitch this frame, moving at most MaxDegrees from Current toward Target (or back to level without a target).
CONTENTION_API float GunPitch(float Current, TOptional<float> Target, float MaxDegrees);

// How a destroyed vehicle's turret sits (#379): knocked off true on its ring, gun drooped. Varies by Seed (the
// soldier index: cosmetic only, nothing random), the same every run.
struct FWreckPose
{
	float Pitch = 0.f;  // degrees, turret tilt nose up (+) or down (-)
	float Roll = 0.f;   // degrees
	float Yaw = 0.f;    // degrees, turned off the turret's last bearing
	float LiftCm = 0.f; // lifted off the ring
	float GunPitch = 0.f; // degrees, the gun drooped (negative)
};
CONTENTION_API FWreckPose WreckPose(uint32 Seed);

// Codex's wreck kit (#907 step 2, tools/art/court/COMBAT.md): per vehicle a burnt exterior with its turret on, and for the
// vehicles with a separate turret the burnt body without it plus the turret on its own. Imported by Codex's
// combat_import.py into /Game/Bench/Court/Combat/Vehicles as SM_<unit>_burnt, _turret_off and _detached; referenced here,
// never edited.
enum class EWreckPiece : uint8
{
	Burnt,     // the burnt exterior, turret on
	TurretOff, // the burnt body with the turret gone (a brew-up threw it)
	Detached,  // the turret on its own, centred in its own bounds
};
// The object path of a kit piece; empty if the id has nothing usable in it.
CONTENTION_API FString WreckKitPath(const FString& UnitId, EWreckPiece Piece);
// The kit faces Blender's -Y, which the import turns into UE +Y; a battle hull faces +X. The kit body is turned this much
// (yaw, degrees) on the hull's frame.
inline constexpr float WreckKitYawDeg = -90.f;
// A point in a kit mesh's own frame (cm) in the battle hull's frame (X forward).
inline FVector KitToHull(const FVector& KitCm) { return FRotator(0.f, WreckKitYawDeg, 0.f).RotateVector(KitCm); }
// The sockets Codex's importer puts on a kit body from its attach_m (tools/unreal/asset_import.py): where a wreck's fire
// burns, where its engine deck smokes, and its hatches (Hatch_0..), the cook-off jets' mouths.
inline const FName WreckFireSocket(TEXT("Fire"));
inline const FName WreckSmokeSocket(TEXT("Smoke"));
inline constexpr int32 MaxWreckHatches = 8;
CONTENTION_API FName WreckHatchSocket(int32 Index);
// Those points on a wreck in the world (cm), for the effects.
struct FWreckAnchors
{
	FVector Fire = FVector::ZeroVector;
	FVector Smoke = FVector::ZeroVector;
	TArray<FVector, TInlineAllocator<MaxWreckHatches>> Hatches;
	bool bWreck13 = false; // the body is a Wreck13 part: Codex's hull fire volume binds to its Fire socket (#907 step 6)
};
// The detached turret's centre on the kit's turret_off body (cm, kit frame), from the committed table
// ContentionWreckMounts.inl (tools/unreal/wreck_mounts.py); unset for a unit without one.
CONTENTION_API TOptional<FVector> WreckTurretMount(const FString& UnitId);
// The body a wreck draws, given which kit pieces exist: a brew-up throws its turret (turret_off, with the detached turret
// flying) when the kit has both pieces, else it and a knocked-out vehicle are the burnt exterior. Unset: no kit body (the
// older Hull_Wreck stays).
CONTENTION_API TOptional<EWreckPiece> WreckBody(bool bBrewedUp, bool bHasBurnt, bool bHasTurretOff, bool bHasDetached);

// Codex's Wreck13 kit (#907 step 3, #1040, tools/art/court/WRECK_KIT.md): wrecks cut from the same run-13 bodies the battle
// draws alive (the step-2 kit above is Motorpool-derived), as matched body + top pairs. Built by Codex's own builder into the
// project's /Game/Units/Vehicles/Combat/Wreck13 as SM_<unit>_<part> (tools/unreal/setup_ltv_doors.py, #907 step 4: with
// M_Wreck13Char, the Wreck13-only burnt finish, and the LTV's split-door wrecks). Every part has a Turret socket (its own
// frame); the bodies carry Fire, Smoke and Hatch_N like the step-2 kit. A seated top's origin is on its ring; a detached
// top's is its bounds centre.
enum class EWreck13Part : uint8
{
	Burnt,          // knocked out while it could move: sooted body, gun-less
	Seated,         // its turret, seated on the ring
	Disabled,       // knocked out after immobilisation: the slumped body with broken running gear
	DisabledSeated, // its turret
	TurretOff,      // brewed up: the stripped body without its turret
	Detached,       // the turret the cook-off throws
	Count
};
CONTENTION_API FString Wreck13Path(const FString& UnitId, EWreck13Part Part);
// The kit's three outcomes, each a body and its top (WRECK_KIT.md "Binding"). A pair is bound only when both meshes exist and
// both carry their Turret socket (the seat and the throw are placed from it).
enum class EWreck13Pair : uint8
{
	Burnt,    // burnt + seated
	Disabled, // disabled + disabled_seated
	Thrown,   // turret_off + detached
	Count
};
CONTENTION_API EWreck13Part Wreck13Body(EWreck13Pair Pair);
CONTENTION_API EWreck13Part Wreck13Top(EWreck13Pair Pair);
inline constexpr uint8 Wreck13Bit(EWreck13Pair Pair) { return static_cast<uint8>(1u << static_cast<uint8>(Pair)); }
// What a wreck draws: a Wreck13 pair, else the step-2 kit, else the older Hull_Wreck.
enum class EWreckSet : uint8
{
	Hull,       // Hull_Wreck (no kit body)
	KitBurnt,   // step-2 kit: burnt, turret in the mesh
	KitThrown,  // step-2 kit: turret_off, its detached turret thrown
	Burnt13,    // Wreck13 burnt + seated at the last bearing
	Disabled13, // Wreck13 disabled + disabled_seated at the last bearing
	Thrown13,   // Wreck13 turret_off, detached thrown from the last bearing
};
// The sim decides the fate (bBrewedUp: VehicleDamaged brewed_up) and whether the vehicle was immobilised first
// (World::soldierImmobilised); the picture takes the nearest complete set to it. A brew-up throws its turret if any kit can
// (Wreck13, then step 2), else draws a burnt body; a knock-out draws disabled after immobilisation, else burnt (Wreck13, then
// step 2). Pairs13: Wreck13Bit of each complete pair. KitBody: the step-2 kit's choice (WreckBody), unset without one.
CONTENTION_API EWreckSet ChooseWreck(bool bBrewedUp, bool bImmobilised, uint8 Pairs13, TOptional<EWreckPiece> KitBody);
// The Wreck13 pair a set draws; unset for the others.
CONTENTION_API TOptional<EWreck13Pair> Wreck13PairOf(EWreckSet Set);
// A Wreck13 top's rotation on the hull's frame (X forward) for a turret last drawn RelYawDeg off the hull's heading (the live
// turret yaw minus the hull yaw): the kit yaw first (its +Y onto the hull's +X), then the bearing.
CONTENTION_API FQuat Wreck13TopRotation(float RelYawDeg);
// Where a detached top's origin (its bounds centre) starts on the hull's frame: its Turret socket (DetachedSocketKitCm, its own
// frame) laid on the body's Turret socket (BodySocketHullCm, already on the hull's frame) at Start (Wreck13TopRotation).
CONTENTION_API FVector Wreck13ThrowStart(const FVector& BodySocketHullCm, const FVector& DetachedSocketKitCm, const FQuat& Start);

// A brewed-up vehicle's turret thrown by the cook-off (#907 step 2): cosmetic and seeded, so a replay on the same build
// throws it the same way (its heading goes through FMath::Sin/Cos, which may differ in the last bits between platforms;
// nothing in the sim reads it, rule 3). A ballistic arc (no physics engine: nothing depends on collision, and the landing
// spot is known at launch), spinning from the mount's rotation to a resting one it reaches exactly as it lands.
struct FTurretThrow
{
	FVector VelocityCmps = FVector::ZeroVector; // at launch, in the hull's frame (X forward, Z up)
	FRotator Rest = FRotator::ZeroRotator;      // its rotation (in the hull's frame) once it lies on the ground
	int32 Turns = 0;                            // whole turns of yaw it spins through on the way
};
inline constexpr float GravityCmps2 = 981.f;
CONTENTION_API FTurretThrow TurretThrow(uint32 Seed);
// The seconds from launch until a turret thrown with this upward speed falls DropCm below where it started (DropCm >= 0;
// a negative drop counts as 0).
CONTENTION_API float TurretFlightS(float UpCmps, float DropCm);
// Where the thrown turret is AgeS after launch: its offset from the mount (cm, hull frame) and rotation (hull frame), DropCm
// being how far below the mount it comes to rest. Before launch (AgeS <= 0) it sits on the mount; after landing it lies still.
struct FThrownPose
{
	FVector OffsetCm = FVector::ZeroVector;
	FRotator Rotation = FRotator::ZeroRotator;
	bool bLanded = false;
};
CONTENTION_API FThrownPose ThrownTurretPose(const FTurretThrow& Throw, float AgeS, float DropCm);

// The ground scorch under a kit wreck (#1041): Codex's wreck_scorch decal (Saved/Court/Combat/Kills, imported by
// build_vfx.py as /Game/Fx/M_FxWreckScorch). Cosmetic and seeded like the throw; nothing in the sim reads it (rule 3).
inline const TCHAR* const WreckScorchMaterialPath = TEXT("/Game/Fx/M_FxWreckScorch.M_FxWreckScorch");
// The burn in the texture is longer than wide and centred: its alpha (> 0.05) spans this share of the texture down V (its
// length) and across U (measured on wreck_scorch.png, 1024 px: rows 69-941, columns 144-881).
inline constexpr float WreckScorchCoverLong = 0.85f;
inline constexpr float WreckScorchCoverWide = 0.72f;
// How far the burn reaches past the body's footprint on every side, before the seeded scale (cm). The texture's edge is soft (its
// alpha is past 0.5 only within about nine tenths of the burn's extent), and in a grass field the tufts stand over it: at 1.2 m the visible
// burn hardly cleared the hull in the battle's 40 m view (#1041); 2.5 m reads at 150 m.
inline constexpr float WreckScorchMarginCm = 250.f;
// The decal box's height: it reaches from DepthBelowCm under the vehicle's origin (on the ground) to DepthAboveCm over it,
// enough for a slope under a vehicle, low enough that a man walking over the wreck's patch is painted at most to the knee.
inline constexpr float WreckScorchDepthBelowCm = 150.f;
inline constexpr float WreckScorchDepthAboveCm = 60.f;
struct FWreckScorch
{
	FVector2D CentreCm = FVector2D::ZeroVector; // the decal's centre on the hull's frame (X forward, Y right), cm
	float HalfLongCm = 0.f;                     // half the decal (texture V) along its yaw
	float HalfWideCm = 0.f;                     // half the decal (texture U) across it
	float YawDeg = 0.f;                         // off the hull's heading: a little either way, nose or tail first
};
// From the kit body's bounds in its own frame (cm; the kit faces +Y, KitToHull) and Seed. A non-positive or non-finite extent
// counts as none: the scorch is then the margin alone.
CONTENTION_API FWreckScorch WreckScorch(const FVector& BodyOriginKitCm, const FVector& BodyExtentKitCm, uint32 Seed);
// The decal component that draws it, on the hull's frame (yaw only, origin on the ground). A decal projects along its X and maps
// texture U along its Z and V along its Y (DeferredDecal.usf: DecalUVs = OSPosition.zy): pitched straight down and turned a
// quarter, its Y (the burn's length, V) lies along the hull. Size is the half extents (DecalSize).
struct FWreckScorchDecal
{
	FVector Location = FVector::ZeroVector;
	FRotator Rotation = FRotator::ZeroRotator;
	FVector Size = FVector::ZeroVector;
};
CONTENTION_API FWreckScorchDecal WreckScorchDecal(const FWreckScorch& Scorch);
} // namespace ContentionUnitArt
