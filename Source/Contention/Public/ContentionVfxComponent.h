#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "ContentionBore.h"
#include "ContentionBuildingFire.h"
#include "ContentionBuildingMesh.h"
#include "ContentionCollapseDust.h"
#include "ContentionEject.h"
#include "ContentionUnitArt.h"
#include "ContentionVfx.h"

#include "ContentionVfxComponent.generated.h"

class AContentionBattleView;
class ADirectionalLight;
class UContentionSimSubsystem;
class UDecalComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UNiagaraSystem;
class UPointLightComponent;
class UStaticMesh;
class UTexture2D;
namespace simcore
{
struct CombatEvent;
}

// Draws the combat effects of docs/design/combat-vfx.md (#223): tracers, muzzle flashes and lights, impact puffs,
// HE blasts with scorch decals and camera shake, and smoke clouds. Every effect is spawned from a sim event of one
// step (PresentStep) or a sim read (smokeClouds()), never the reverse (CLAUDE.md rule 3); the rules are
// ContentionVfx (pure, tested). The look is a CPU particle list drawn as camera-facing quads in four instanced static
// meshes (lit puffs, round glows, star flashes, tracer streaks), rebuilt every frame: one draw per kind, never one
// actor or component per round (spec 7.4). Materials and sprites are made by tools/unreal/setup_vfx.py.
UCLASS()
class CONTENTION_API UContentionVfxComponent : public USceneComponent
{
	GENERATED_BODY()

public:
	UContentionVfxComponent();

	// Loads data/vfx.json and the /Game/Vfx assets. False (logged) if either is missing: nothing is drawn.
	bool Init(UContentionSimSubsystem* InSubsystem, AContentionBattleView* InView);
	// One sim step's events, in list order, with whether the local side saw each event's shooter during that step.
	// OutDeathDelay gets, per soldier killed in this step, how long after now his death plays (4.5); OutTrackDelay, per vehicle
	// immobilised in this step (VehicleDamaged mobility), how long after now the round that did it lands (#1258).
	void PresentStep(TConstArrayView<simcore::CombatEvent> Events, TConstArrayView<bool> ShooterSeen, uint32 Step,
		float Now, TMap<uint32, float>& OutDeathDelay, TMap<uint32, float>& OutTrackDelay);
	// Advances and draws everything for this frame.
	void Render(float Now, float DeltaSeconds);
	// The camera shake now (5.2): the largest live amplitude, 0 when none.
	float GetShake(float Now) const;
	// A building reaching damage state 1..4 (#297): dust rolling out of its failed walls, the dark core of what burns in it from
	// state 3 (centre At, cm; RadiusM its half diagonal), falling plaster from state 2. The battle view calls it for each
	// BuildingDamaged event.
	// #1227: the dust is laid as low rolls at Rolls (ContentionCollapseDust: the failed wall spans, on the ground, each rolling out
	// along its span's normal); no roll, no dust (an intact wall throws none). Contention.CollapseDust picks how they are drawn,
	// and 0 brings back the old ring of puffs over the footprint (the A/B; Rolls ignored). Returns the dust particles laid (the
	// rolls, or with 0 the ring's puffs).
	// #713 (construction.md 7.3): DustColours, when given, are the building's materials' surface colours in order (its skin's, then
	// its structure's): each site rolls the first colour, then (with two) the last half a second later and further out, and what
	// falls is the last. Empty: vfx.json's building plaster, as before.
	int32 BuildingDamaged(const FVector& At, float RadiusM, int32 State, float Time, uint32 Seed, TConstArrayView<FLinearColor> DustColours = {},
		TConstArrayView<ContentionCollapseDust::FRoll> Rolls = {});
	// Destruction B (#616): flames and a smoke column over a burning prop at At (cm) from Now for the vehicle fire's duration
	// (vfx.json brew_up burn_s), and a small puff of dust where a swap happened (Radius m across). Cosmetic, from sim events.
	void AddFire(const FVector& At, float Now, uint32 Seed);
	void SwapDust(const FVector& At, float RadiusM, float Time, uint32 Seed);
	// #1236: a thrown turret meeting the ground (a ContentionKeel contact, timed by its impulse, not a sim event): the surface's
	// impact (vfx.json surfaces: its dust and clods) SizeM across at At (cm) from Time. Never dropped by the detail rungs; the
	// caller draws only contacts the player sees.
	void GroundContact(const FString& Surface, float SizeM, const FVector& At, float Time, uint32 Seed);
	// True when open-ground blasts play the layered Niagara impact (#904), which carries its own soil dust.
	bool ShellImpactActive() const;
	// Look-dev only (`Contention.VfxTest`): one of each effect at the camera's focus, no sim event behind it.
	void DebugBurst(float Now);
	// Look-dev only (`Contention.FxImpact <weapon> <x> <y>`, #904): the blast of this weapon at a sim point (metres), now.
	void DebugBlast(const FString& WeaponId, FVector2f At, float Now);
	// Look-dev (Contention.FxFire, #904): a weapon's muzzle at From firing at To and its impact there, now (sim metres).
	void DebugFire(const FString& WeaponId, FVector2f From, FVector2f To, float Now);
	// Look-dev (#907): a wreck at the sim point (metres), now: brewed up, or knocked out and catching fire after CatchAfterS
	// (< 0: it never catches).
	void DebugWreck(FVector2f At, bool bBrewUp, float CatchAfterS, float Now);
	// #1220 (Contention.SmokeReport): the next frame logs each smoke screen drawn with the lit clip against the sim's cells.
	void RequestScreenReport() { bReportScreens = true; }
	// "N tracers, M flashes, ..." for the -ContentionSeconds summary line.
	FString Summary() const;
	// Live particles now (the `Contention.FrameWindow` measurement, #819).
	int32 LiveParticles() const { return Particles.Num(); }
	// Tank gun blasts drawn now (#1081): each one dust and one gas volume.
	int32 LiveBore() const { return BoreShots.Num(); }
	// Surface bursts drawn now (#1116): each one dust volume and one fragment batch.
	int32 LiveEject() const { return EjectShots.Num(); }
	// #1344 (-ContentionFxRead): what this frame drew on screen of the shot effects, for the film's readability measure: for the
	// muzzle flash, the muzzle smoke and the impact, how many effects show and the largest one's size across (pixels); for tracers,
	// how many show and the longest and widest drawn streak (pixels); then the running spawn tallies. Empty when the switch is off.
	FString ReadLine() const;
	bool IsReadOn() const { return bReadStats; }
	// #1345: the HE blasts laid since the last call (not smoke rounds, not a grenade in a window), for the men near them.
	struct FBlastAt
	{
		FVector2f AtM = FVector2f::ZeroVector; // the sim's impact point
		float Time = 0.f;                      // game seconds it goes off (a shell in flight: its arrival)
		uint32 Weapon = 0;
	};
	TArray<FBlastAt> TakeBlasts() { return MoveTemp(BlastsLaid); }
	// Buildings whose fire is drawn now (#1035): on fire or smouldering.
	int32 BuildingFiresLive() const { return BuildingFires.Num(); }
	// The flipbook materials Init loads, in book order (#1046 test): all or none, so one missing turns every flip off.
	static TArray<FString> FlipMaterialPaths();
	// The book an open-ground round's dust kick plays (#1046): mirrored on half the hits, so its material is two-sided.
	static FString DustKickMaterialPath();
	// #1220/#1249: the grey clip's material the smoke screens draw with (their own instances of it), for the tests.
	static FString ScreenSmokeMaterialPath();

private:
	// MgBurst (#1075): one visual round of an MG Shot from Codex's burst atlas (FParticle::Cell its take).
	enum class EKind : uint8 { Puff, Glow, Flash, Streak, Flip, MgBurst };
	// Codex's follow-up flipbooks (#904, build_vfx.py FLIPBOOKS), one instanced mesh each: EKind::Flip particles name theirs.
	// #907 adds the wreck clips: ammunition cook-off jets, the deck fire, the black oil column's base and grey smoke.
	enum class EBook : uint8
	{
		FlashRifle, FlashMg, FlashTank, PuffDirt, PuffBrick, PuffWood, PuffMetal, CookoffJet, WreckFire, OilColumn, GreySmoke,
		PuffDust, BlastDust, DustBurst, Num
	};
	enum class EPool : uint8 { Tracers, Flashes, Impacts, Blasts, None };

	struct FParticle
	{
		FVector Pos = FVector::ZeroVector; // cm
		FVector Vel = FVector::ZeroVector; // cm/s
		float Born = 0.f;
		float Life = 1.f;
		float Size0 = 100.f; // cm across at birth
		float Size1 = 100.f; // at death
		FLinearColor Colour = FLinearColor::White; // glows: HDR emissive
		float Alpha0 = 1.f;
		float FadeIn = 0.f; // fraction of life spent fading in
		float Roll = 0.f;   // degrees
		float Spin = 0.f;   // degrees/s
		float Gravity = 0.f; // cm/s^2, down
		float Drag = 0.f;    // 1/s
		float MinPx = 0.f;   // never smaller on screen (7.1)
		float Read = 0.f;    // 0..1: how much of the distance ReadScale its size takes (#341)
		uint32 Effect = 0;   // budget record, 0 = none
		bool bLinger = false; // smoke left hanging after a blast or along a streak (#819): outside the pools, capped by LingerCap
		EKind Kind = EKind::Puff;
		uint8 Cell = 0; // puff atlas cell 0..3
		bool bFastStart = false; // EKind::Flip: the clip runs ahead early and slows later (age 1 - (1 - t)^2): a blast's burst (#904)
		EBook Book = EBook::PuffDirt; // EKind::Flip: which flipbook
		FVector Axis = FVector::UpVector; // EKind::Flip: the world direction the clip grows along (its tile's up), from its foot at Pos
		float FlipX = 1.f; // EKind::Flip: the quad's width over its height; negative mirrors the clip left to right (#1046)
		// EKind::Puff stretched along a line (#1062: a rocket's or missile's trail): this much longer than wide along Along
		// (world, unit) as seen side on, foreshortened as the line turns toward the eye, and not lifted off its point.
		float ExtraCm = 0.f;
		FVector Along = FVector::ZeroVector;
		bool bTrail = false; // laid by LayTrail (#1104: a trail line segment draws with Codex's wake strip)
		// EKind::MgBurst: the soldier whose crew weapon's muzzle socket it stays on while it plays (#1031 prop; it follows the
		// gun if he traverses), INDEX_NONE = where it was spawned. Cell holds its take (ContentionVfx::MgBurstTake); bFront: the
		// front view, centred on the muzzle rather than standing on it.
		int32 Anchor = INDEX_NONE;
		bool bFront = false;
		// EKind::Flip: drawn on its foot, not slid half its size toward the camera (a window flame in a ruin kit opening, #1073:
		// the slide would pull its base 1.1 m out of the 5 cm recess the surround is meant to hide it in).
		bool bNoPull = false;
		// EKind::Flip of EBook::GreySmoke drawn with the smoke screens' material (#1227: a collapse roll; its six-way shadow side
		// lifted, as #1220's overlapping puffs need), fading out over its life, sorted with the screens.
		bool bScreenMid = false;
		// With bScreenMid: drawn in Codex's low rolling screen clip instead of the grey one (#1249: Contention.CollapseDust 3, the
		// trial of the bank clip on the collapse rolls).
		bool bBankMid = false;
		// #1345: a thrown chunk lands: falling to RestZ (world cm) it stops there and lies for the rest of its life.
		bool bLands = false;
		float RestZ = 0.f;
		uint8 ShotFx = 0; // #1344: ERead of the shot effect it belongs to (ReadLine), from ReadTag when it was added
	};

	struct FTracer
	{
		FVector From = FVector::ZeroVector;
		FVector To = FVector::ZeroVector;
		float Born = 0.f;
		float Arrive = 0.f; // the head reaches To
		float Linger = 0.f; // drawn this long after arriving: the unseen streak, or a tracer's tail draining into its end
		float LengthCm = 600.f;
		float WidthCm = 4.f;
		FLinearColor Colour = FLinearColor::White;
		bool bStatic = false; // the whole From-To segment at once (unseen streak)
		bool bMotor = false;  // a rocket or missile (#819): a glowing motor rides the head while it flies
		bool bMgAtlas = false; // an MG round (#1075): its streaks are the burst atlas's masks, drawn in the MgBurst batch
		// #1098, an MG mask streak on a map (bOverGround): the line's height over the drawn ground at From and at To (cm),
		// which the drawn streak keeps (interpolated, MgOverGroundZ) where the straight line would pass under a rise.
		bool bOverGround = false;
		float ClearFromCm = 0.f, ClearToCm = 0.f;
		uint32 Effect = 0;
		// A guided missile in flight (#388): To follows the target every frame until the sim resolves the missile
		// (bResolved), and a smoke trail is laid behind the head (TrailA: the fraction of the flight trailed so far).
		bool bMissile = false;
		bool bResolved = false;
		uint32 Shooter = 0, Target = 0, Weapon = 0, ImpactTick = 0;
		float TrailA = 0.f;
	};

	// #904: a Niagara blast waiting for its time (a shell still in flight); spawned by Render.
	struct FPendingFx
	{
		float Time = 0.f;
		FVector At = FVector::ZeroVector;
		FLinearColor Soil = FLinearColor::Black;
		float Size = 1.f; // the weapon's blast size relative to the size the system is built at
		bool bEject = false; // #1116: Codex's surface burst draws this hit's dirt, debris and dust (the system's Column, Debris, Dust off)
	};

	struct FLight
	{
		FVector Pos = FVector::ZeroVector;
		float Born = 0.f;
		float Life = 0.1f;
		float RadiusCm = 100.f;
		float Intensity = 1.f;
		bool bBlast = false;
	};

	struct FLive
	{
		uint32 Id = 0;
		ContentionVfx::ERung Rung = ContentionVfx::ERung::MissPuff;
		FVector At = FVector::ZeroVector;
		float End = 0.f;
	};

	struct FShake
	{
		float Start = 0.f;
		FVector At = FVector::ZeroVector;
		ContentionVfx::FBlast Blast;
	};

	struct FScheduledDecal
	{
		float Time = 0.f;
		FVector At = FVector::ZeroVector;
		float RadiusM = 1.f;
		float LifeS = 60.f;
		uint32 Seed = 0; // the blast's cosmetic seed: the decal's yaw
		uint32 Eject = 0; // #1116: the surface burst that lives as long as this decal (FEjectShot::Id), 0 = none
	};

	// A wreck (#151, #907): a brewed-up or knocked-out vehicle, its fire and smoke from Start until WreckEndS.
	struct FBurning
	{
		FVector At = FVector::ZeroVector; // where the fire burns: the kit body's Fire socket (#907 step 2), else the hull's roof
		FVector SmokeAt = FVector::ZeroVector; // where a knocked-out deck smokes grey: the Smoke socket, else At
		TArray<FVector, TInlineAllocator<ContentionUnitArt::MaxWreckHatches>> Hatches; // the cook-off jets' mouths; none: about At
		float Start = 0.f;
		float EmittedTo = 0.f; // age up to which flames and smoke have been emitted
		float FireFromS = 0.f; // ContentionVfx::WreckLevels: 0 brewed up, < 0 never (knocked out), later: look-dev only
		// #1337: a brewed-up vehicle of the battle: its soldier index, whose hulk SyncWrecks keeps Start and the burn time to
		// (INDEX_NONE: a look-dev wreck or a burning prop, on FBrewUp's times).
		int32 Vehicle = INDEX_NONE;
		float DelayS = 0.f;   // how long after the sim's kill its death plays (the killing round's flight)
		float BurnS = -1.f;   // the hulk's burn time and the fire cloud's fade_s; < 0: FBrewUp's
		float FadeS = 0.f;
		bool bCooled = false; // its hulk has been seen cold (logged once)
		float Phase = 0.f;     // where its looping clips start, 0..1
		bool bBrewUp = false;  // the ammunition cooks off (jets from the hatches) for the first CookoffS
		bool bHullFire = false; // a Wreck13 body (FWreckAnchors::bWreck13): Codex's hull fire volume draws its flame and column base
		bool bHullDrawn = false; // its volume has been drawn (NumHullFires counts each wreck once)
		// #1173: decided once, when its death plays (BrewUpFireball): its burst is the Brew907 gas, not #1159's round glows. Kept
		// on the wreck so the glows and the gas can never both draw or both be missing if Contention.Brew changes mid-burst.
		bool bGasBurst = false;
		bool bBrewDrawn = false; // #1173: its ammunition gas has been drawn (NumBrewGas counts each wreck once)
		FRandomStream Random;
	};

	struct FView
	{
		FVector Location = FVector::ZeroVector;
		FVector Forward = FVector::ForwardVector;
		FVector Right = FVector::RightVector;
		FVector Up = FVector::UpVector;
		float CmPerPxAt1Cm = 0.001f; // world size of one pixel at 1 cm distance
		float CosHalfFov = 0.5f;
		float HeightM = 90.f; // camera height above the ground (combat-vfx.md 1)
		FVector Focus = FVector::ZeroVector;
		FVector2f ViewPx = FVector2f(1920.f, 1080.f); // the viewport (#1344: ScreenPx)
		bool bValid = false;
	};

	// Budget (7.4): a new effect in a pool; false = dropped. Evicted effects lose their particles.
	uint32 Admit(EPool Pool, ContentionVfx::ERung Rung, const FVector& At, float End, float Now);
	void Evict(uint32 Id);

	// Spawners. Times are absolute (game seconds); a particle born later waits unseen.
	// Seed: the event's cosmetic seed (HashCombine of step and event index), so a replay looks the same.
	// Anchor: the soldier whose crew weapon fired (#1031), so the MG burst stays on its muzzle socket; INDEX_NONE = none.
	// BarrelPivot (#1081): a tank whose drawn barrel is known (AContentionBattleView::GetVehicleBarrel): At is its lip and this its
	// trunnion, so the gun's blast is laid along the barrel as drawn.
	void Muzzle(const ContentionVfx::FWeaponClass& Class, const FVector& At, const FVector& Dir, float Time, uint32 Seed,
		int32 Anchor = INDEX_NONE, const FVector* BarrelPivot = nullptr);
	void ImpactPuff(const FString& Surface, float Scale, const FVector& At, float Time, ContentionVfx::ERung Rung, uint32 Seed);
	void Chip(const FVector& At, float Scale, float Time); // #1344: a round's spark off a wall or building face
	void SoftHit(const FVector& At, float Time, uint32 Seed);
	void Bounce(const FVector& At, const FVector& ShotDir, float Scale, float Time, uint32 Seed);
	// Target (#907 step 5): the struck vehicle; its smoke comes out of the hole as the vehicle is drawn when each puff is let out
	// (EmitVents). UINT32_MAX or a vehicle not drawn: the puffs are laid at At up front, as before.
	void Penetration(const FVector& At, float Scale, float Time, uint32 Seed, uint32 Target = UINT32_MAX);
	// Face (#1345): the round struck a building; At is on its drawn wall or roof and Face the way out of it (world, unit).
	void Blast(const FString& WeaponId, const FVector& At, float Time, uint32 Seed, const FVector* Face = nullptr);
	// #1345: what makes a blast read at the game camera, over either look of Blast (the Niagara impact, or the sprites): the flash and
	// its light, jets of dirt thrown up and out, chunks that land and lie, the ground shock ring (bNiagara: the sprites have their
	// own) and smoke that hangs. Off a building Face: plaster dust, brick and tile, and no ring on the ground.
	void BlastBurst(const ContentionVfx::FBlast& B, const ContentionVfx::FBlastWeight& W, const FString& Surface, const FVector& At,
		float Time, uint32 Effect, uint32 Seed, const FVector* Face, bool bNiagara);
	// #1345: the drawn wall or roof the Impact at ImpactIndex struck (its BuildingHit), and the way out of it; false: none.
	bool BlastFace(TConstArrayView<simcore::CombatEvent> Events, int32 ImpactIndex, FVector& OutAt, FVector& OutFace) const;
	// #888: a grenade that went in a window (CombatEvent.interior): a short flash and a puff of smoke and dust at the window,
	// no ground column, no decal (destruction-v2.md 11.4). Sized by the weapon's blast row.
	void WindowPuff(const FString& WeaponId, const FVector& At, float Time, uint32 Seed);
	// #819: a rocket's or missile's launch: a flash and a dust cone thrown out behind the launcher, then a cloud that hangs.
	void Backblast(const FVector& At, const FVector& Dir, float Time, uint32 Seed);
	// #819: smoke left hanging at At from Time, drifting with the cosmetic breeze; false once LingerCap puffs are live.
	bool Linger(const FVector& At, float Time, float LifeS, float Size0, float Size1, const FLinearColor& Colour, float Alpha,
		float RiseCmps, float Read, FRandomStream& R);
	// #1062: one puff of a rocket's or missile's trail at At, laid at Time along the flight line Dir (unit), SpacingCm from its
	// neighbours; counted with the lingering puffs (false once LingerCap are live).
	bool LayTrail(const FVector& At, const FVector& Dir, float Time, float SpacingCm, FRandomStream& R);
	void SmokeRound(const FString& WeaponId, const FVector& At, float Time, uint32 Seed);
	// Guided missiles (#388). The Shot is the launch (PresentStep makes the flying missile, timed by the sim's own impact
	// tick); the sim's Hit, CoverHit or MissileLost on that tick ends it (EndMissile, from PresentStep), and one that
	// vanishes from World::missiles() with no event of its own missed (ExpireMissiles, every frame).
	void EndMissile(int32 TracerIndex, const FVector& End, float Now);
	void VeerMissile(FTracer& T, FVector2f Target2, float Now, uint32 Seed, const ContentionVfx::FWeaponClass& Class);
	void ExpireMissiles(float Now);
	// Lays the trail behind each guided missile's head up to where it is at Now. bWake (#1104): each new segment is born when the
	// head crossed it (at most StepS ago, ContentionVfx::WakeCrossedAgo); otherwise at Now (#1062).
	void TrailMissiles(float Now, float StepS, bool bWake);
	FVector AimPoint(uint32 Shooter, uint32 Target, FVector2f* OutEnd2 = nullptr) const;
	// #907 step 4: the Hit at HitIndex, paired with its sim verdict, struck a split-door vehicle's side (the verdict's contact:
	// hit, ArmourSide, a side) where the local player sees it: its door hit is queued on the battle view for At along the drawn
	// line From -> To. Returns where that line meets a door's skin now (the tracer's end and the impact); unset otherwise.
	TOptional<FVector> DoorHit(TConstArrayView<simcore::CombatEvent> Events, int32 HitIndex, const FVector& From, const FVector& To, float At);
	// #907 step 5: the Hit at HitIndex, paired with its sim verdict (a Bounce or Penetration whose contact is hit), on the face of the
	// drawn hull that contact names, along the line from From (ContentionVfx::HullContactLocal): world cm, where the tracer ends and
	// the spark or spall flashes. Unset without a confirmed contact, a drawn vehicle, or a face that line reaches from outside.
	// OutNormal: that face's outward unit normal (world), when set.
	TOptional<FVector> HullHit(TConstArrayView<simcore::CombatEvent> Events, int32 HitIndex, const FVector& From,
		FVector* OutNormal = nullptr) const;
	// #1187: the same Hit on an ADC tank with Codex's moving plates: queued on the battle view for At (the line From -> Wear, the
	// hull contact HullHit gave and its face's normal; the sim's verdict; a loss only where ContentionVfx::PlateLossAdmitted).
	// Returns where that line meets a plate now (the tracer's end and the impact); unset where it meets none.
	TOptional<FVector> PlateHit(TConstArrayView<simcore::CombatEvent> Events, int32 HitIndex, const FVector& From, const FVector& Wear,
		const FVector& WearNormal, float At);
	// #907 step 5: a penetration's smoke let out of its hole (ContentionVfx::VentPuffDueS) where the hole is on the vehicle now: Local
	// in the vehicle's frame. Only while the local player sees the vehicle; a vehicle lost to fog or no longer drawn stops it.
	struct FVent
	{
		uint32 Target = 0;
		FVector Local = FVector::ZeroVector;
		FVector Out = FVector::ZeroVector; // vehicle frame: off the hull, away from its centre, so a puff starts outside the plate
		float Start = 0.f;
		int32 Emitted = 0;
		uint32 Effect = 0;
		FRandomStream Random;
	};
	TArray<FVent> Vents;
	void EmitVents(float Now);
	// #907 step 5: a brewed-up vehicle's fireball (ContentionVfx::BrewUpFireballM) at its fire point when its death plays, B.Start.
	// #1173: sets B.bGasBurst (BrewOn); on such a wreck only the first flash and the light: the gas replaces the round glows and puffs.
	void BrewUpFireball(FBurning& B, uint32 Seed);
	// This frame's flames and smoke for every burning vehicle; burnt-out ones are dropped.
	// #1337 (wrecks.md 9): sets each brewed-up vehicle's fire clock from its hulk's stage in the sim.
	void SyncWrecks(float Now);
	// The look wreck B burns by: Config.BrewUp with its hulk's burn and fade times.
	ContentionVfx::FBrewUp LookOf(const FBurning& B) const;
	void EmitBurning(float Now);
	// Building fire (#1035, building-fire.md 12): what one burning building draws, from the sim's buildingFireStage and t_i read
	// every frame (a loaded game draws the same); anchors from the drawn building's footprint and storeys.
	struct FBuildingFireFx
	{
		uint32 Building = 0;
		int32 Stage = 0;       // the stage drawn last frame (0: first frame seen, no roof-fall burst for a fire already fallen)
		int32 FloorsKept = -1; // the drawn storeys the window anchors were made for
		int32 DrawSerial = -1; // the building's draw (AContentionMapView::GetBuildingDrawSerial) they were made for
		float LastNow = -1.f;
		// World cm: the flame's foot of each window. A footprint window (one per window per standing storey) is window-high and out
		// of the wall; a ruin kit opening (#1073) is 5 cm inside its hole, a quarter of its smaller side under the clear centre.
		TArray<FVector> Windows;
		TArray<FVector> WindowSmoke; // world cm: where its smoke starts (a kit opening: a quarter of its smaller side over the centre)
		TArray<FVector> WindowOut;   // the window's outward unit normal (world), parallel to Windows
		// The window's ordinal for WindowAlight: a footprint window's (ContentionBuildingFire::WindowPoints, so storeys are alight
		// together); a kit opening's count after them, in ContentionRuinFire::KitAnchors' order.
		TArray<int32> WindowIndex;
		// 1: a ruin kit opening (no jitter, lift, outset or camera pull: RUIN_FIRE.md step 4); 2 (#1105): a window the procedural mesh
		// draws (its real frame) or (#1226, #1231) a run-20 model's Window_ socket; 0: a footprint point (the grey box, a model without
		// sockets).
		TArray<uint8> WindowKit;
		// #1105, parallel to Windows: Codex's fire volume (world; a kit opening's M_Hearth box, a frame's M_HearthPane), a frame's
		// WidthRatio and HeightRatio, and a kit opening's group, instance and slot (FAnchor's). KitInstances: by group, its instances.
		TArray<FTransform> WindowCube;
		TArray<FVector2f> WindowRatio;
		TArray<FIntVector> WindowSlot;
		TArray<int32> KitInstances;
		bool bStreak = false; // this frame: the kit wears M_Streak (AContentionMapView::HasKitStreak, read after AddHearth syncs it)
		// #1105: the fallen roof bays Codex's gable fire stands in (GABLE.md): the M_Gable box (world), RoofTile, mirror bit, and the
		// bay's six fuel points for its mirror (world cm, lifted), BaySources[6 * bay + k].
		TArray<FTransform> BayCube;
		TArray<int32> BayTile;
		TArray<uint8> BayMirror;
		TArray<FVector> BaySources;
		TArray<FVector> RoofPoints; // world cm: over the roof (on the wall tops once the roof is in)
		// #1207: the fire's body, from the sim's cells (ContentionBuildingFire::FlamePoints, in the order they light), world cm at the
		// height the flames stand at this stage: in the roof under the eaves while it stands (2), a metre under the tops of the walls
		// left standing once it is in (3), on the rubble of a ruin. Never from the drawn roof pieces, shell or model.
		TArray<FVector> FlamePoints;
		FIntPoint DrawnLevel = FIntPoint(-1, -1); // ContentionBuildingFire::DrawnLevel logged last (points alight, heat in tenths)
		FVector Column = FVector::ZeroVector; // world cm: the fire cloud's centre at the roof's height
		FIntPoint CloudCell = FIntPoint::ZeroValue; // building-fire.md 9: the fire cloud's centre cell
		// #1106: where Codex's volume column rises (world cm). Measured (ContentionRoofColumn::RootOf) while a listed model stands
		// intact on the footprint Codex measured; otherwise Column without the puffs' extra metre (following the storeys, then rubble).
		FVector ColumnRoot = FVector::ZeroVector;
		const TCHAR* ColumnModel = nullptr; // the measured root's model, null on the fallback point
		uint32 Seed = 0;
		float Carry[7] = {}; // fractional emissions carried to the next frame, by part
		float Light = 0.f;   // this frame's light level (ContentionBuildingFire::FLevels::Light), for UpdateLights
		FRandomStream Random;
	};
	// This frame's fire, smoke and embers for every building the sim says is burning or out (smouldering); with the roof column on
	// (RoofColumnOn), each fire's volume column goes into ColumnXf / ColumnData instead of the column puffs.
	void EmitBuildingFires(float Now);
	// #1106: the material Contention.RoofColumn asks for, if it is loaded and the batch exists (null: the #1035 column puffs).
	UMaterialInterface* RoofColumnMaterial() const;
	// #1106: one fire's volume column for this frame, appended to ColumnXf / ColumnData; false when there is nothing to draw.
	bool AddRoofColumn(const FBuildingFireFx& F, int32 Stage, float ColumnLevel, float Ember, const float* Density, float Now);
	// (Re)makes F's anchors from the drawn building; false when the building is not drawn.
	bool BuildingFireAnchors(FBuildingFireFx& F) const;
	// #1105: the fallen roof bays of F's drawn kit (GABLE.md), into F's Bay arrays.
	void GableBays(FBuildingFireFx& F, const ContentionBuildingMesh::FBuildingSpec& Spec) const;
	// #1105: the fire's age (seconds since ignition, between ticks as the view draws) and its class's untenable age; false when the
	// building has no fire clock.
	bool BuildingFireClock(uint32 Building, float& OutAgeS, float& OutUntenableS) const;
	// #1105: this frame's window fire with Codex's pack (panes, kit opening volumes, the kit walls' soot) and the gable bays; true
	// for a window the pack draws (no flipbook flame there).
	void AddHearth(FBuildingFireFx& F, int32 Stage, const ContentionBuildingFire::FLevels& L);
	bool HearthDraws(const FBuildingFireFx& F, int32 W) const;
	// True from stage 3 (the roof's fall) for a building whose drawn kit has fallen roof pieces in its footprint (GableBays).
	bool GableDraws(const FBuildingFireFx& F) const;
	// #1207: how much flame F's building shows now (ContentionBuildingFire::FlameCoverAt from the sim's stage, t_i and class), and
	// its age in seconds since ignition (between ticks, as BuildingFireClock) and its class's untenable_s and fall_s; empty without a
	// fire clock, and then bOutClock is false (the caller must not read the empty cover as a fire gone out).
	ContentionBuildingFire::FFlameCover BuildingFlameCover(const FBuildingFireFx& F, int32 Stage, bool& bOutClock, float& OutAgeS,
		float& OutUntenableS, float& OutFallS) const;
	// #1207: the fire's body as Codex's hull fire volumes (ContentionHullFire's Coal-shaded flame; its black smoke on the first
	// FLook::SmokePoints points only), one cube per flame point alight, appended to HullXf / HullData. False (nothing appended) when
	// the volume is not built or Contention.HullFire is 0, and the flame clips then draw the body instead; true with nothing drawn when
	// Contention.BuildingFlames is 0. Logs a line when the drawn level changes.
	bool AddBodyFire(FBuildingFireFx& F, int32 Stage, const ContentionBuildingFire::FFlameCover& Cover, float AgeS, float UntenableS,
		float FallS);
	// The world unit vector toward the sun in UE XY, dimmed to nothing as the weather dims the sun (the hull fire's SunX, SunY).
	FVector2f HullSunXY();
	// How much each part of b's fire shows now (ContentionBuildingFire::LevelsAt from the sim's tick and t_i).
	ContentionBuildingFire::FLevels BuildingFireLevels(uint32 Building, int32 Stage) const;
	// A wreck from now: its fire, smoke and light (look-dev, and the sim's VehicleDamaged events).
	FBurning& AddWreck(const FVector& Roof, float Start, bool bBrewUp, uint32 Seed);
	// The wreck's anchors from the battle view (#907 step 2), if its kit body has them.
	void Anchor(FBurning& B, const ContentionUnitArt::FWreckAnchors& A) const;
	// The cosmetic drift of wreck smoke (cm/s), FBrewUp.WindMps toward WindToDeg.
	FVector WindCmps() const;
	void Sparks(const FVector& At, int32 Count, float SpeedCm, float SizeCm, float Time, uint32 Effect, FRandomStream& R);
	void AddTracer(const FVector& From, const FVector& To, float Born, float Arrive, float LengthCm, float WidthCm,
		const FLinearColor& Colour, uint32 Effect);
	FParticle& Add(EKind Kind, const FVector& Pos, float Born, float Life, float Size0, float Size1,
		const FLinearColor& Colour, uint32 Effect);

	void UpdateView();
	float PxToCm(const FVector& At, float Px) const;
	// ContentionVfx::ReadScale for a point at this frame's camera distance (#341).
	float ReadScaleAt(const FVector& At) const;
	bool OnScreen(const FVector& At) const;
	bool IsFar() const { return CameraView.HeightM >= Config.FarMinM; }
	// #1220: one puff of a smoke screen in Codex's lit grey clip (EBook::GreySmoke), pushed by Render like a wreck's clip.
	struct FScreenFlip
	{
		FVector Foot = FVector::ZeroVector;
		FVector Axis = FVector::UpVector;
		float SizeCm = 0.f;
		FLinearColor Colour = FLinearColor::White;
		float Alpha = 0.f;
		float Age = 0.f; // 0..1 through the clip
		bool bBank = false; // #1249: in Codex's low rolling screen clip (BankSmoke), else the grey clip (ScreenSmoke)
	};
	// The sim's smoke clouds: the old round sprites into Xf / Data / Dist, and (#1220, Contention.SmokeScreen 1 with the clips
	// built) the grenade, discharger and mortar smoke clouds and the blast dust clouds as lit clip puffs into Screens instead.
	void DrawSmoke(float Now, float DeltaSeconds, TArray<FTransform>& Xf, TArray<float>& Data, TArray<float>& Dist,
		TArray<FScreenFlip>& Screens);
	void FlushInstances(UInstancedStaticMeshComponent* Ism, TArray<FTransform>& Xf, TArray<float>& Data, int32 Floats);
	void UpdateLights(float Now);
	void UpdateDecals(float Now);
	FVector Ground(FVector2f Metres, float AboveCm = 0.f) const;
	// ContentionVfx::SurfaceAt on the World's own grid, with the battle's rules (#1337).
	FString SurfaceHere(FVector2f Metres) const;
	FTransform Billboard(const FVector& At, float SizeCm, float RollDeg) const;

	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Puffs;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Glows;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Flashes;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Streaks;
	UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> Flips; // by EBook; empty when the flipbook materials are missing
	bool FlipsReady() const;
	// #1075: Codex's MG burst atlas (ContentionVfx::MgBurstMaterialPath): MG flashes and MG tracer streaks, five floats per
	// instance. Null when the material is missing: MG fire then draws as before.
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> MgBurst;
	// #1220: smoke screens' puffs of the grey clip (EBook::GreySmoke's material through ScreenSmokeMid, its six-way shadow lifted to
	// Contention.SmokeScreenShadow), five floats per instance, sorted far to near. Null without the flipbooks: screens draw as before.
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> ScreenSmoke;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> ScreenSmokeMid;
	float ScreenSmokeShadow = -1.f; // the SixWayShadow last set on ScreenSmokeMid
	// #1249: smoke screens in Codex's low rolling screen clip (Bank916Kit, tools/unreal/setup_screen_bank.py): the same grey clip
	// material through a dynamic instance of its own with the bank's three sheets, same shadow, same five floats. Null unless all
	// three sheets are built (then every screen draws in the grey clip, as #1220). Blast dust and the wrecks never use it; the
	// collapse rolls only with Contention.CollapseDust 3 (a trial).
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> BankSmoke;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> BankSmokeMid;
	float BankSmokeShadow = -1.f; // the SixWayShadow last set on BankSmokeMid
	bool MgBurstReady() const;
	// #1104: Codex's wake strip (ContentionVfx::WakeMaterialPath): the rocket and missile trail's line segments, six floats per
	// instance, sorted far to near on their own and drawn before the puffs. Null when the material is missing: the trail then
	// draws as #1062 did, in the puff batch.
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Wake;
	// #1081: Codex's tank gun blast (ContentionBore): one dust ring (M_Lift, laid on the ground under the lip, along the gun's
	// bearing) and one muzzle gas (M_Jet, along the barrel) per tank main gun shot, volume flipbooks on 100 cm cubes, fixed where
	// the gun fired. Both batches or neither: null when a material is missing, and tank shots then draw the #904 domes and puffs.
	struct FBoreShot
	{
		float Born = 0.f;
		uint32 Seed = 0;
		uint32 Effect = 0;    // the muzzle's budget record: evicted with it
		FTransform DustFrame; // world: origin the drawn ground under the lip, +X the barrel's bearing laid flat, Z up (no scale)
		FTransform GasFrame;  // world: origin the lip, +X along the barrel
		bool bDust = false;   // false: water under the lip (no dust)
		ContentionBore::FPigment Pigment;
		ContentionBore::FGround Ground;
		int32 Slot = INDEX_NONE; // a rough-ground shot's slot in BoreAtlas, held until the dust has played
		FVector2f DustSun = FVector2f::ZeroVector, GasSun = FVector2f::ZeroVector; // toward the sun in each frame
		float Light = 1.f;
	};
	// #1106: Codex's roof smoke column (ContentionRoofColumn): one 100 cm cube per burning building with eleven floats, made here
	// at Init (ROOF_SMOKE.md: a batch created after other draws read zero per-instance values) and its slots reused. Null when
	// neither material is built: the column then draws as #1035's puffs. ColumnXf / ColumnData: this frame's instances.
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> RoofColumn;
	UPROPERTY() TObjectPtr<UMaterialInterface> RoofPlumeMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> RoofSmokeMaterial;
	TArray<FTransform> ColumnXf;
	TArray<float> ColumnData;
	// #907 step 6: Codex's hull fire (ContentionHullFire): one 100 cm cube per burning Wreck13 wreck with eleven floats (a brew-up's
	// first ContentionBrew::EndS go in Brew below instead), made at Init and its slots reused. Null when M_HullFire is not built:
	// every wreck then draws the flame cards and oil column as before.
	// HullXf / HullData: this frame's instances; HullLamps: their light track's centroid (world cm) and power, for UpdateLights.
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> HullFire;
	TArray<FTransform> HullXf;
	TArray<float> HullData;
	TArray<TPair<FVector, float>> HullLamps;
	// Whether wreck B is drawn by the hull fire volume this frame (bound, built, Contention.HullFire on).
	bool HullFireOn(const FBurning& B) const;
	// #1173: Codex's ammunition fire gas (ContentionBrew): for the first ContentionBrew::EndS of a brew-up drawn by the hull fire
	// volume, its cube goes into this batch (M_Brew, fourteen floats) instead of HullFire's, then back at the same age. Made at Init
	// beside HullFire; null when M_Brew is not built, and a brew-up then keeps #1159's round fireball. BrewXf / BrewData: this frame's.
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Brew;
	TArray<FTransform> BrewXf;
	TArray<float> BrewData;
	// Whether brewed-up wreck B gets the ammunition gas (a brew-up the hull fire volume draws, M_Brew built, Contention.Brew on): asked
	// once, when its death plays, and kept in FBurning::bGasBurst.
	bool BrewOn(const FBurning& B) const;
	// Fills HullXf, HullData, BrewXf, BrewData and HullLamps from the burning wrecks.
	void EmitHullFires(float Now);
	// #1105: Codex's window fire and fallen-roof fire (ContentionHearth), each a batch of 100 cm cubes made at Init: M_Hearth in kit
	// openings, M_HearthPane over procedural windows, M_Gable in fallen roof bays. Null when its material is not built (that part
	// then draws as #1073 did). This frame's instances beside each.
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> HearthHoles;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> HearthPanes;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Gables;
	TArray<FTransform> HoleXf, PaneXf, GableXf;
	TArray<float> HoleData, PaneData, GableData;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> BoreLift;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> BoreJet;
	// The rough-ground profiles (ContentionBore::AtlasSide, R8 linear, 8 x 8 slots), on BoreLift's material instance.
	UPROPERTY() TObjectPtr<UTexture2D> BoreAtlas;
	TWeakObjectPtr<ADirectionalLight> BoreSun;
	TArray<FBoreShot> BoreShots;
	uint64 BoreSlots = 0; // ContentionBore::TakeSlot's bits
	bool BoreReady() const;
	// A tank main gun's blast from the barrel (world cm: trunnion, lip) at Time; Effect the muzzle's budget record.
	void Bore(const FVector& Pivot, const FVector& Lip, float Time, uint32 Seed, uint32 Effect);
	// Where the ground profile of a rough-ground shot goes: its tile into BoreAtlas's Slot.
	void UploadBoreTile(int32 Slot, const TArray<uint8>& Tile);
	// This frame's dust and gas instances; spent shots are dropped (their atlas slots freed).
	void DrawBore(float Now, TArray<FTransform>& LiftXf, TArray<float>& LiftData, TArray<FTransform>& JetXf, TArray<float>& JetData);
	// The unit vector toward the level's sun (world), and the light gain for the sim's weather now (1 in clear daylight).
	FVector BoreSunDir();
	float BoreLight() const;
	// #1116: Codex's surface impact bursts (ContentionEject): per qualifying HE hit on dry soil or asphalt, one dust volume (M_<cue>
	// on a 100 cm cube) and one batch of 160 fragments (SM_<cue>), both in the frame fitted to the ground, drawn until the hit's
	// scorch decal goes. Made at Init (a batch made after other draws reads zero per-instance values); all four or none (null: every
	// hit keeps the Niagara impact's dirt, debris and dust).
	struct FEjectShot
	{
		uint32 Id = 0;
		float Born = 0.f;
		float DecalS = 0.f; // the scorch decal's life (vfx.json decal_s): the shot goes with it
		FVector2f ContactM = FVector2f::ZeroVector;
		ContentionEject::ECue Cue = ContentionEject::ECue::Verge;
		ContentionEject::FFit Fit;
		float Seed01 = 0.f;
		bool bBusy = false;
		float Light = 1.f;
		FVector2f Sun = FVector2f::ZeroVector;   // local XY toward the sun
		FVector2f Drift = FVector2f::ZeroVector; // local metres
		TWeakObjectPtr<UDecalComponent> Decal;   // set when the decal spawns (UpdateDecals)
		bool bDecalSpawned = false;
		// The sim's ground offsets (cm) of the cells under the patch at admission but the hit's own crater cells
		// (ContentionEject::InOwnCrater), the ground the plane test read; any later change there retires the shot.
		TArray<FIntPoint> GroundCells;
		TArray<int32> GroundCm;
	};
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> EjectVolume[2]; // by ContentionEject::ECue
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> EjectChips[2];
	TArray<FEjectShot> EjectShots;
	uint32 NextEject = 1;
	uint32 EjectGroundRev = 0;
	bool EjectReady() const;
	// The surface burst for a blast of WeaponId at At (world cm, on the drawn ground) at Time, if the hit qualifies: its id (0 = the
	// hit keeps today's effect; the reason is counted).
	uint32 TryEject(const FString& WeaponId, const ContentionVfx::FBlast& B, const FVector& At, float Time, uint32 Seed);
	// A vehicle (alive or a wreck) with its hull centre within RadiusM of a sim point.
	bool VehicleNear(FVector2f AtM, float RadiusM) const;
	// The sim's ground offsets of the shot's patch cells, now.
	void ReadEjectGround(const FEjectShot& S, TArray<int32>& Out) const;
	// The drawn ground (world cm) under a sim point for the plane test: as drawn, with the sim's offsets for every cell but the hit's
	// own crater (HitCell and SplashCells round it, ContentionEject::InOwnCrater), in place of the map view's copy of them. Known
	// gap: fragments that land on the hit's own bowl (3-5 m out for a one-cell splash) rest on this plane, above the drawn slope.
	double EjectGroundCm(FVector2f AtM, FIntPoint HitCell, int32 SplashCells) const;
	// This frame's volumes and fragments by cue; spent shots (decal gone, ground changed under them) are dropped.
	void DrawEject(float Now, TArray<FTransform> (&VolXf)[2], TArray<float> (&VolData)[2], TArray<FTransform> (&ChipXf)[2],
		TArray<float> (&ChipData)[2]);
	// The ring of puffs over a footprint (centre At at ground, cm; RadiusCm its reach) a building's damage threw up before #1227:
	// still a swap's dust, and the building's with Contention.CollapseDust 0 (the A/B). Returns the puffs laid.
	int32 DiscDust(const FVector& At, float RadiusCm, int32 State, float Time, FRandomStream& R, const FLinearColor& First,
		const FLinearColor& Then, int32 FirstPuffs, uint32 Effect);
	// A flipbook quad: its foot at At, growing along Axis; Size0/Size1 across the tile (cm).
	FParticle& AddFlip(EBook Book, const FVector& At, const FVector& Axis, float Time, float Life, float Size0, float Size1,
		const FLinearColor& Colour, uint32 Effect);
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> Lights;
	UPROPERTY() TArray<TObjectPtr<UDecalComponent>> Decals;
	UPROPERTY() TObjectPtr<UMaterialInterface> ScorchMaterial;
	// #904: the layered Niagara shell impact (tools/unreal/build_vfx.py); null = the old quad blast.
	UPROPERTY() TObjectPtr<UNiagaraSystem> ShellImpactFx;
	UPROPERTY() TObjectPtr<UContentionSimSubsystem> Subsystem;
	UPROPERTY() TObjectPtr<AContentionBattleView> BattleView;

	ContentionVfx::FConfig Config;
	TArray<const ContentionVfx::FWeaponClass*> WeaponClass; // by weapon index
	TArray<FLinearColor> PlayerTracer;                       // by player id
	TArray<int32> ShotCounter;                               // by soldier (3.2)
	TArray<float> LastShotAt;                                // by soldier: game time of his last Shot, < 0 none yet (#1344)
	TArray<FParticle> Particles;
	TArray<FTracer> Tracers;
	TArray<FLight> LightRequests;
	TArray<FShake> Shakes;
	TArray<FBurning> Burning;
	TArray<FBuildingFireFx> BuildingFires; // #1035, ascending building
	ContentionBuildingFire::FLook FireLook;
	TArray<FScheduledDecal> PendingDecals;
	TArray<FPendingFx> PendingFx;
	void SpawnPendingFx(float Now);
	TArray<FLive> Live[static_cast<int32>(EPool::None)];
	TMap<uint32, float> CloudRadius; // smoke cloud id -> drawn radius (m), eased (6)
	// #1220: Contention.SmokeReport asks the next frame's DrawSmoke to log each screen against the sim's cells.
	bool bReportScreens = false;
	int32 PeakScreenPuffs = 0; // most clip puffs drawn for smoke screens in one frame
	TArray<float> ImpactTimes;       // spawn times in the last second (impacts_per_s)
	FView CameraView;
	// #1344 (-ContentionFxRead): the shot effect a particle belongs to (FParticle::ShotFx; Add copies ReadTag, which Muzzle and the
	// impact functions set while they add theirs), and this frame's tally of them on screen.
	// #1345: from ReadBlastFlash on, the layers of an HE blast (BlastBurst); Contention.FxShots 0 does not hide those.
	enum ERead : uint8
	{
		ReadNone, ReadFlash, ReadSmoke, ReadImpact, ReadBlastFlash, ReadBlastDirt, ReadBlastChunks, ReadBlastRing, ReadBlastSmoke, ReadKinds
	};
	static bool IsShotRead(uint8 Tag) { return Tag > ReadNone && Tag < ReadBlastFlash; }
	uint8 ReadTag = ReadNone;
	TArray<FBlastAt> BlastsLaid; // TakeBlasts
	struct FReadFrame
	{
		TSet<uint32> Seen[ReadKinds];
		int32 Unnamed[ReadKinds] = {}; // particles with no budget record (Effect 0), each counted as one
		float MaxPx[ReadKinds] = {};
		FBox2f Extent[ReadKinds]; // #1345: a blast layer's whole extent on screen (pixels from the centre)
		FReadFrame()
		{
			for (FBox2f& B : Extent)
			{
				B.Init();
			}
		}
		int32 Tracers = 0;
		float TracerLenPx = 0.f, TracerWidthPx = 0.f;
	};
	FReadFrame ReadNow;
	bool bReadStats = false;
	// Pixels from the screen's centre (x right, y up) of a world point; false when it is behind the camera or off the screen.
	bool ScreenPx(const FVector& At, FVector2f& Out) const;
	// How opaque a particle is drawn at T (0..1 through its life), and the least that counts as showing.
	static float ReadOpacity(const FParticle& P, float T, float GlowScale);
	static constexpr float ReadMinOpacity = 0.2f;
	uint32 NextEffect = 1;
	bool bReady = false;
	// Tallies for the summary line.
	int32 NumTracers = 0, NumFlashes = 0, NumImpacts = 0, NumBlasts = 0, NumDropped = 0, PeakParticles = 0, PeakClouds = 0;
	// Vehicle damage (#151): armour hits drawn by the sim's own verdict, and vehicles set burning.
	int32 NumBounces = 0, NumPenetrations = 0, NumBrewUps = 0, NumKnockouts = 0;
	// #907 step 5: armour hits drawn on the hull face the sim's contact names; penetration vents and their puffs let out on a vehicle
	// (vents cut short by fog or the vehicle going); brew-up fireballs drawn with #1159's round glows, and (#1173) brew-ups whose
	// glows were left to the Brew907 gas.
	int32 NumHullContacts = 0, NumVents = 0, NumVentPuffs = 0, NumVentsStopped = 0, NumBrewUpFireballs = 0, NumBrewGlowsLeft = 0;
	// Missiles (#388): launched, struck (Hit or CoverHit), lost (MissileLost) and missed (vanished with no event).
	int32 NumMissilesLaunched = 0, NumMissilesStruck = 0, NumMissilesLost = 0, NumMissilesMissed = 0;
	// #819: lingering smoke puffs live (counted each frame) and their peak; fireballs drawn.
	int32 LingerLive = 0, PeakLinger = 0, NumFireballs = 0;
	int32 PeakWake = 0; // #1104: most trail segments drawn with the wake strip in one frame
	// #1035: buildings drawn burning at once (peak), and roofs seen falling in (the spark burst).
	int32 PeakBuildingFires = 0, NumRoofFalls = 0;
	// #1207: most hull fire volumes drawn over burning buildings in one frame, and the building-frames the flame clips drew instead.
	int32 PeakBodyVolumes = 0, NumBodyClipFrames = 0;
	// #1106: most volume columns drawn in one frame, and of them on a measured root.
	int32 PeakColumns = 0, PeakColumnsMeasured = 0;
	// #907 step 6: wrecks bound to the hull fire volume when their death played, and the most cubes drawn in one frame.
	int32 NumHullFires = 0, PeakHullFires = 0;
	// #1173: brewed-up wrecks whose ammunition gas was drawn (counted at its first drawn frame), and the most drawn in one frame.
	int32 NumBrewGas = 0, PeakBrewGas = 0;
	// #1105: most window fire volumes (kit openings, panes) and gable bays drawn in one frame; kit groups put on M_Streak.
	int32 PeakHoles = 0, PeakPanes = 0, PeakGables = 0, PeakStreakGroups = 0;
	// #1075: MG rounds drawn from the burst atlas, and of them those anchored to a crew weapon's muzzle; MG tracers drawn with it.
	int32 NumMgPulses = 0, NumMgAnchored = 0, NumMgTracers = 0;
	int32 NumNearMisses = 0; // #1344: misses at a man drawn beside him (ContentionVfx::MissEnd)
	// #1081: tank gun blasts laid (of them from a drawn barrel's lip), on rough ground with a profile, rough without one
	// (no free atlas slot, or heights a profile could not pack: the nine heights instead), on water (gas only); the most live at once.
	int32 NumBore = 0, NumBoreBarrel = 0, NumBoreProfiles = 0, NumBoreNoSlot = 0, NumBoreWater = 0, PeakBoreLive = 0;
	// #1116: surface bursts drawn by cue (NumEjectPastPlane of them drawn past a refused plane fit, Contention.FxEjectPlane 0), hits
	// that kept today's effect by reason (ContentionEject::EReject), shots retired because the ground changed under them, and the
	// most live at once.
	int32 NumEject[2] = {}, NumEjectKept[static_cast<int32>(ContentionEject::EReject::Count)] = {}, NumEjectPastPlane = 0,
		  NumEjectRetired = 0, PeakEjectLive = 0;
};
