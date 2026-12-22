#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"

class UMaterialInterface;

namespace simcore
{
class GameplayGrid;
struct CombatRules;
struct Hulk;
struct SmokeCloudView;
enum ArmourFacing : uint8; // simcore/data.h: std::uint8_t, the same type
struct CombatEvent;
struct UnitDef;
struct WeaponDef;
struct DataTables;
} // namespace simcore

// Combat effects (#223, docs/design/combat-vfx.md): the rules, as pure functions over data/vfx.json, so they can be
// tested without a world (T-VFX, ContentionVfxTests.cpp). UContentionVfxComponent draws what these decide.
// Presentation only (CLAUDE.md rule 3): everything here reads sim events and sim data, and nothing here is read by
// the sim. The randomness is a cosmetic FRandomStream per event (CosmeticStream), never simcore::Rng.
namespace ContentionVfx
{
// vfx.json -> weapon_classes.<class>.tracer
struct FTracerSpec
{
	float LengthM = 0.f;
	float WidthCm = 0.f;
	bool bTrail = false;
};

// vfx.json -> weapon_classes.<class>.muzzle
struct FMuzzleSpec
{
	float FlashM = 0.f;
	float FlashS = 0.f;
	float SmokeM = 0.f;
	bool bLight = false;
	bool bFar = false; // drawn at the far camera too (7.1)
};

// vfx.json -> weapon_classes.<class> (3.1)
struct FWeaponClass
{
	FString Name;
	int32 TracerEvery = 0; // 0 = never
	int32 VisualRounds = 1;
	TOptional<FTracerSpec> Tracer;
	float SpeedMps = 900.f;
	float MaxFlightS = 0.5f;
	TOptional<FMuzzleSpec> Muzzle;
	float ImpactScale = 1.f;
	bool IsNone() const { return Name == TEXT("none"); }
};

// vfx.json -> surfaces.<surface> (4.1) and hits.<look> (4.2)
struct FPuffLook
{
	FString Look;
	FLinearColor Colour = FLinearColor::Gray; // linear (parsed from the sRGB hex)
	float PuffM = 0.5f;
	float LifeS = 1.f;
	float Sparks = 0.f;   // surfaces: chance of sparks
	float Ricochet = 0.f; // hits.armour_bounce
	float SmokeS = 0.f;   // hits.armour_pen
};

// vfx.json -> blasts.<weapon id> (5)
struct FBlast
{
	float FlashM = 3.f;
	float ColumnM = 8.f;
	float ColumnS = 3.f;
	float RingM = 10.f;
	float DecalM = 1.f;
	float DecalS = 60.f;
	float Shake = 0.f;
	float ShakeRadiusM = 1.f;
	float ShakeS = 0.5f;
};

// A brewed-up vehicle (#151, vehicles.md 8.5 fate brewed_up): flames at the hull and a column of dark smoke for BurnS,
// dying down over the last FadeS. vfx.json -> hits.brew_up when the design lane adds it; these defaults until then. A wreck
// with a hulk in the sim burns for the sim's time instead of BurnS and FadeS (#1337: HulkFireAt).
struct FBrewUp
{
	// #907: a wreck burns for minutes, not one: issue 907 asks for "burning for minutes, then smouldering".
	float BurnS = 150.f;
	float FadeS = 30.f;
	float FlamesPerS = 10.f;
	float FlameM = 3.f;       // a flame's size at birth
	float FlameLifeS = 0.6f;
	// #904: 3 m puffs growing 3.5x (and by the far read scale) lay a ~25 m dark carpet at the game camera (#957 vd_04); an oil
	// fire's column is a few metres across at the base and widens slowly as it climbs. Smaller, more and faster puffs.
	float SmokePerS = 2.5f;
	float SmokeM = 2.f;        // a smoke puff's size at birth; it grows to SmokeGrow times this
	float SmokeGrow = 2.6f;
	float SmokeLifeS = 9.f;
	float SmokeRiseMps = 6.f;  // the column stands about SmokeLifeS x this tall
	FLinearColor FlameColour = FLinearColor(1.f, 0.45f, 0.12f);
	FLinearColor SmokeColour = FLinearColor(0.07f, 0.064f, 0.058f); // #907: 0.035 read as flat black paper in light (w1)
	FLinearColor GreySmokeColour = FLinearColor(0.28f, 0.27f, 0.25f); // a knocked-out deck's smoke and the smoulder
	// #907, the wreck's life (WreckLevels). A knocked-out vehicle (vehicles.md 8.5) smokes grey from the engine deck,
	// thickening over GreySpreadS, for GreyHoldS, and never catches fire: the sim says it is cold cover (wrecks.md 9, #1337).
	// CatchS: how long a fire that starts late takes to grow (look-dev only: Contention.FxWreck ko with a catch_s; a
	// brew-up is alight at once). Every wreck then smoulders, a thin grey thread dying away over SmoulderS.
	float GreySpreadS = 15.f;
	float GreyHoldS = 90.f;
	float SmoulderS = 90.f;
	float CatchS = 6.f;
	// Brew-up: the ammunition cooks off, jets of flame from the hatches, JetsPerS for the first CookoffS.
	float CookoffS = 5.f;
	float JetsPerS = 1.8f;
	float JetM = 7.f;    // a jet's tile across (the jet stands about this tall)
	// Codex's clips (#907): the deck fire, the black oil column's base and the grey smoke, each a tile this many metres across.
	float FireClipM = 3.5f;
	float OilClipM = 12.f;  // #904: 16 was most of the dark carpet at the game camera
	float GreyClipM = 9.f;
	// Cosmetic drift of wreck smoke until the sim has wind (weather.md has none yet): this fast, toward this heading.
	float WindMps = 3.f;    // #904: a light breeze (Beaufort 2) streams the plume into a trail, which reads from above; 1.5 stood it in a blob
	float WindToDeg = 60.f; // compass-style in the sim plane: 0 = +Y, 90 = +X
};

// #907: how much of each part of a wreck's fire shows at AgeS since its death played, 0..1 each: Fire drives the flames
// and the black oil smoke over them, Grey the grey smoke (a knocked-out deck before any fire, then the smoulder).
struct FWreckLevels
{
	float Fire = 0.f;
	float Grey = 0.f;
};

// vfx.json -> smoke.<source> (6)
struct FSmokeLook
{
	FLinearColor Colour = FLinearColor::White;
	float TopM = 6.f;
	float MaxAlpha = 0.95f;
	FString Burst;
};

// The grey smoke a blast leaves hanging (linear).
inline const FLinearColor LingerSmoke(0.2f, 0.19f, 0.18f);

// #1371: how the sim's blast dust cloud is drawn, from vfx.json's weather.dust: greyer, darker and thinner, so the men lying in it can
// be counted and it matches the burst's grey smoke. Its height is unchanged; its footprint and life are the sim's.
CONTENTION_API FSmokeLook BlastDustLook(const FSmokeLook& Dust);

// vfx.json -> weather.presets.<preset> (#940, weather.md 7.1-7.2): how one sim weather preset is drawn. Look values
// only: the sim reads none of them. The fog's density is not here: it is the sim's k = 1 / sight_m (ContentionWeather).
struct FWeatherLook
{
	float HeightFalloffM = 20.f;               // the weather fog's density falls to 1/e every this many metres of height
	FLinearColor FogTint = FLinearColor::White; // x the level fog's own in-scattering colour, by the weather's share of the fog
	float SunDim = 0.f;                         // 0..1: the sun's intensity x (1 - SunDim)
	float Rain = 0.f;                           // 0..1: share of weather.rain_drops drawn around the camera
};

struct FConfig
{
	TMap<FString, FWeaponClass> Classes;
	TMap<FString, FString> Weapons; // weapon id -> class name
	TMap<FString, FLinearColor> TracerColours; // faction id -> colour
	TMap<FString, FPuffLook> Surfaces;
	FPuffLook Soft, Bounce, Penetration;
	FBrewUp BrewUp;
	TMap<FString, FBlast> Blasts; // he weapon id -> blast
	TMap<FString, FSmokeLook> Smoke; // grenade, discharger, mortar_81, mortar_120
	// weather (#940): per sim preset (combat_rules.json weather.presets keys), the blast dust clouds' look (weather.md 7.3),
	// and the rain drops drawn at rain 1. A preset not listed draws as WeatherDefault.
	TMap<FString, FWeatherLook> Weather;
	FWeatherLook WeatherDefault;
	FSmokeLook Dust = {FLinearColor(0.33f, 0.27f, 0.2f), 5.f, 0.9f, FString()};
	int32 RainDrops = 3000;
	// camera
	float CloseMaxM = 40.f;
	float FarMinM = 400.f;
	float ShakeFullBelowM = 100.f;
	float ShakeNoneAboveM = 600.f;
	// readability (3.3-3.5, 4.1, 5.1, 7.5). Defaults are the shipped values.
	float TracerMinWidthPx = 3.f;
	float TracerMinLengthPx = 8.f;
	float FlashMinPx = 8.f; // #1344: 3 before
	float BlastFlashMinPx = 6.f;
	float BlastColumnMinPx = 12.f;
	FLinearColor UnseenColour = FLinearColor::White;
	float UnseenAlpha = 0.35f;
	float UnseenWidthCm = 2.f;
	float UnseenLifeS = 0.08f;
	float UnseenMinWidthPx = 1.5f;
	float MaxReadScale = 5.f;       // distance.max_scale
	float ReadPrimary = 1.f;        // distance.weight.*: how much of the read scale an effect takes (7.5 table)
	float ReadSecondary = 0.5f;
	float ReadBlast = 0.3f;
	float TracerHaloWidthX = 3.f;   // tracer_halo
	float TracerHaloGlow = 0.35f;
	float TracerAfterglowLengthX = 3.f; // tracer_afterglow
	float TracerAfterglowWidthX = 1.5f;
	float TracerAfterglowGlow = 0.35f;
	float TracerDrainS = 0.15f;
	// tracer_mask (#1098): an MG round's tracer drawn as one atlas core mask (cell 60), a fixed-length moving segment.
	float TracerMaskLengthM = 15.f;
	float TracerMaskMaxLengthM = 20.f;
	float TracerMaskWidthX = 1.5f;
	float TracerMaskGlow = 1.f;
	float MuzzleAfterglowS = 0.2f; // #1344: 0.12 before
	float HazeLifeS = 5.f;          // muzzle_haze
	float HazeAlpha = 0.2f;
	float HazeGrowX = 1.8f;
	// muzzle_puff (#1344): one denser gun smoke puff per Shot over the haze, readable for about a second.
	float MuzzlePuffLifeS = 1.f;
	float MuzzlePuffAlpha = 0.5f;
	float MuzzlePuffGrowX = 3.f;
	// near_miss (#1344): the share of misses at a man that strike beside him (his cover, or the ground just short of him) instead
	// of 2.2's point past him, spread SideM either side of the line.
	float NearMissShare = 0.5f;
	float NearMissSideM = 0.6f;
	// impact_kick (#1344): a dense spurt of dust where a round strikes, puff size x Scale growing to grow_x of it over life_s.
	float ImpactKickLifeS = 0.45f;
	float ImpactKickAlpha = 0.95f;
	float ImpactKickGrowX = 2.8f;
	// cover_chip (#1344): the spark of a round striking a wall or a building (a CoverHit, or a near miss on its face).
	float ChipLifeS = 0.3f;
	float ChipMinPx = 3.f;
	float LingerLifeX = 3.f;        // impact_linger
	float LingerAlpha = 0.4f;
	float LingerGrowX = 2.2f;
	FLinearColor PaleDust = FLinearColor(0.552f, 0.503f, 0.418f); // pale_dust (linear, from #C4BCAD)
	float PaleDustMix = 0.5f;
	float ColumnShade = 0.9f;
	float BuildingColumnShade = 0.8f;
	// budget (7.4)
	int32 TracersLive = 600;
	int32 MuzzleFlashesLive = 400;
	int32 MuzzleLights = 16;
	int32 ImpactsPerS = 400;
	int32 ImpactsLive = 300;
	int32 DecalsLive = 200;
	int32 BlastsLive = 40;
	int32 SmokeSpritesPerCloud = 24;

	// The class of a weapon id; the `none` class (draws nothing) for an unmapped id.
	const FWeaponClass& ClassOf(const FString& WeaponId) const;
	// A blast for a he weapon id: its row, else the mortar_81 row (logged once by the caller), else defaults.
	const FBlast& BlastOf(const FString& WeaponId) const;
	// A surface by name, `open` if unknown.
	const FPuffLook& SurfaceOf(const FString& Name) const;

private:
	FWeaponClass NoneClass;
	FBlast DefaultBlast;
	FPuffLook DefaultSurface;
};

// Parses vfx.json text. False with a reason on a malformed file (a missing optional block keeps the defaults above).
CONTENTION_API bool ParseConfig(const FString& JsonText, FConfig& Out, FString& OutError);
// <project>/data/vfx.json. False (and logged) if it does not load: callers then draw nothing new.
CONTENTION_API bool LoadConfig(FConfig& Out);

// Finishes a material's shaders now, at map start (#1382), and returns the seconds it took. An uncooked run otherwise asks for them at
// the first draw and, until they arrive, draws the engine's default material (a decal: an opaque square) or nothing. Null is fine.
CONTENTION_API double ReadyMaterial(UMaterialInterface* Material);

// Every weapon in the data with no class in vfx.json (T-VFX-10): those draw as `none`.
CONTENTION_API TArray<FString> UnmappedWeapons(const FConfig& Config, const simcore::DataTables& Data);

// --- 2: reading a step's events ---
enum class EOutcome : uint8
{
	NotAShot,
	Cover,    // a CoverHit with the same shooter and target
	DirectHe, // an Impact, not indirect, with the same shooter and weapon
	Hit,      // a Hit with the same shooter, target and weapon that is not a blast victim
	Miss,
	Missile,  // #388: the launch of a guided missile; it ends on a later tick, so it claims nothing in this step
};

struct FStepPairing
{
	TArray<EOutcome> Outcome; // per event; NotAShot for every event that is not a Shot
	TArray<int32> End;        // per Shot: the CoverHit / Impact / Hit event that ends it, INDEX_NONE for a miss
	TArray<bool> BlastVictim; // per event: a Hit caught by a blast of this step (same shooter and weapon as an Impact)
};

// Pairs every Shot of ONE step with its outcome, scanning the whole list (2: the order differs by delivery; an
// indirect round's blast Hits come before its Impact). Each CoverHit, direct Impact and Hit ends at most one Shot.
// IsMissile (#388) says whether a weapon index is a guided missile: its Shot is a launch (EOutcome::Missile), not a
// Shot with a miss, and the Hit that ends it comes on a later tick.
CONTENTION_API FStepPairing PairStep(TConstArrayView<simcore::CombatEvent> Events,
	const TFunction<bool(uint32 Weapon)>& IsMissile = TFunction<bool(uint32 Weapon)>());

// The cosmetic randomness of one event: seeded with HashCombine(step, event index). The same replay looks the same.
CONTENTION_API FRandomStream CosmeticStream(uint32 Step, int32 EventIndex);

// --- 3: rounds in the air ---
// A Shot draws a tracer when the class has one every n Shots and the shooter's counter (before this Shot) is a multiple.
CONTENTION_API bool DrawsTracer(const FWeaponClass& Class, int32 ShotCounter);
// #1344: the longest a muzzle puff, impact kick or chip may last however the data reads, and the widest a near miss spreads.
inline constexpr float MaxShotFxLifeS = 10.f;
inline constexpr float MaxNearMissSideM = 5.f;
// #1344: a soldier's Shot more than this after his last one starts a new burst.
inline constexpr float BurstResetS = 1.f;
// #1344: the counter a Shot is drawn with (DrawsTracer): 0 when it starts a burst (SinceLastShotS > BurstResetS, or his first
// Shot: a negative SinceLastShotS), so every burst opens with a tracer and the class's one-in-n holds inside it; else Counter.
CONTENTION_API int32 BurstShotCounter(int32 Counter, float SinceLastShotS);
// t_f = min(d / speed, max_flight) (2.1). Never negative.
CONTENTION_API float ArrivalTime(const FWeaponClass& Class, float DistanceM);
// The miss point M of a Shot from S at T (2.2), 2D sim metres; RangeM is the weapon's range (weapons.csv). ClearM is added
// to `over` (#1046): a round that misses a vehicle lands past its hull, not under it (MissClearM). The random draws are
// the same whatever ClearM is, so the effects and the audio, which both call this, still agree.
CONTENTION_API FVector2f MissPoint(FRandomStream& Random, FVector2f Shooter, FVector2f Target, float ImpactScale,
	float RangeM, float ClearM = 0.f);
// #1046: how far past a target's centre a miss starts: VehicleMissClearM for a vehicle (any unit class but infantry and
// engineers), 0 for a man or no unit. A main battle tank's hull with its gun is some 10 m long: 2.2's 2 m `over` put the
// dust of a round that missed it under the tank (the #907 duel frames).
inline constexpr float VehicleMissClearM = 4.5f;
CONTENTION_API float MissClearM(const simcore::UnitDef* Target);
// #1344: a near miss at a man: the point his cover would stop the round (ContentionImpacts::CoverImpactPoint, or just short of
// him in the open), moved Side metres across the line of fire (sim metres).
CONTENTION_API FVector2f NearMissPoint(FVector2f CoverPoint, FVector2f Shooter, FVector2f Target, float Side);
// #1344: a Miss's end point, as the effects and the audio both find it: MissPoint (2.2); then, at a man (infantry or engineer),
// near_miss.share of them land beside him instead (NearMissPoint from CoverPoint(), sim metres; *OutNear set). Its two extra draws
// come after MissPoint's and are made for every miss, so a stream draws the same whatever the target.
CONTENTION_API FVector2f MissEnd(FRandomStream& Random, FVector2f Shooter, FVector2f Target, float ImpactScale, float RangeM,
	const simcore::UnitDef* TargetUnit, const FConfig& Config, TFunctionRef<FVector2f()> CoverPoint, bool* OutNear = nullptr);

// --- #388: guided missiles (vehicles.md 10.5, 10.6) ---
// How long a missile launched on LaunchTick flies before the sim resolves it on ImpactTick, in seconds: the sim's own
// flight time (World::missiles()), not the weapon class's cap (3 above). Never negative.
CONTENTION_API float MissileFlightSeconds(uint32 LaunchTick, uint32 ImpactTick, uint32 TicksPerSecond);
// A missile the sim lost (MissileLost) or that missed (it simply vanishes from World::missiles()) is shown veering off
// at the last moment and striking the ground this far from its target: between MissileVeerMinM and MissileVeerMaxM, in a
// cosmetic random direction, over MissileVeerSeconds. Cosmetic only (CLAUDE.md rule 3): the sim already decided.
inline constexpr float MissileVeerMinM = 12.f;
inline constexpr float MissileVeerMaxM = 35.f;
inline constexpr float MissileVeerSeconds = 0.4f;
CONTENTION_API FVector2f MissileVeerPoint(FRandomStream& Random, FVector2f Target);

// --- 4: impacts ---
// The surface name at a 2D point (4.1): the cell's feature if it has one, else its terrain class. Empty when the
// point is off the map (no impact is drawn). Without a grid (the open plain): `open`. Pass the World's own grid
// (UContentionSimSubsystem::GetLiveGrid), so hulks, ruins and damaged props and lines are what the sim has there. Rules name the
// class of a damaged cell (a holed wall is `wall`, a burnt-out car `hulk`); null, or a felled tree: the ground under it.
CONTENTION_API FString SurfaceAt(const simcore::GameplayGrid* Grid, FVector2f Metres, const simcore::CombatRules* Rules);
// The ground's own surface there: its terrain class only, whatever stands on the cell (#1236: a thrown turret lands on the soil
// beside a wreck, not on the wreck's hulk cell). Empty off the map; `open` without a grid.
CONTENTION_API FString GroundSurfaceAt(const simcore::GameplayGrid* Grid, FVector2f Metres);
// The surface a vehicle's steel is (vfx.json and audio.json surfaces): what a round striking a hulk, or a hulk's own parts
// striking the ground, sound and look like.
inline const TCHAR* const HulkSurface = TEXT("hulk");

enum class EHitLook : uint8 { Soft, Bounce, Penetration };
// 4.2 without the sim's verdict (SimHitLook's fallback): a soldier with no front armour (or no unit) is soft; else
// pen = max(ke, he) < armour -> bounce.
CONTENTION_API EHitLook HitLook(const simcore::WeaponDef& Weapon, const simcore::UnitDef* Target);

// 4.2 with the sim's own verdict (#149, vehicles.md 8.4): the Bounce or Penetration event that follows the Hit at
// HitIndex in its step (same shooter, target and weapon, before that triple's next Hit). Fallback when there is none
// (a soft target, or a sim without the vehicle damage rules), or when HitIndex is not a Hit.
CONTENTION_API EHitLook SimHitLook(TConstArrayView<simcore::CombatEvent> Events, int32 HitIndex, EHitLook Fallback);
// The index of that Bounce or Penetration event (its `contact` says where on the hull it struck, #1107); INDEX_NONE without one.
CONTENTION_API int32 SimArmourIndex(TConstArrayView<simcore::CombatEvent> Events, int32 HitIndex);

// --- #907 step 5: where on the drawn hull an armour hit lands ---
// The hull's box is in the vehicle's own frame: +X forward, +Y right, Z up, cm (the frame the hull model is drawn in).
// A face is inset by this share of its size from each edge, so the strike sits on the plate, not on a corner of the box.
inline constexpr float HullFaceInset = 0.12f;
// A strike on a front, side or rear face sits at least this share of the hull's height above its foot: above the running gear.
inline constexpr float HullFaceLowZ = 0.3f;
// The sim's contact (#1107: Facing the armour the roll used; Side +1 shooter left of the hull heading, -1 right, for a side hit)
// on the hull box Hull (vehicle frame): the point where the line from FromLocal (the muzzle) to the box's centre at height AimZ crosses the face the sim
// named (front +X, rear -X, side +1 the left face -Y, side -1 the right face +Y, top +Z), kept within that face (HullFaceInset,
// HullFaceLowZ). Unset when the box is empty or has no size, a side hit has no side, or the muzzle is not outside that face
// (the line would reach it through the hull): the caller keeps its aim point.
CONTENTION_API TOptional<FVector> HullContactLocal(const FBox& Hull, simcore::ArmourFacing Facing, int32 Side,
	const FVector& FromLocal, float AimZ);
// The outward unit normal (vehicle frame) of the face HullContactLocal puts that contact on; zero where it puts none (a side hit
// with no side, an unknown facing).
CONTENTION_API FVector HullFaceNormalLocal(simcore::ArmourFacing Facing, int32 Side);
// #1187: may the Bounce or Penetration at ArmourIndex tear a moving plate off (ContentionPlates)? Only a penetration the sim also
// damaged the vehicle with (ARDENT.md 4: "Use the game destruction event to permit any loss"): a VehicleDamaged on the same target
// in the same step carrying the same contact. False for a bounce, a bad index, or a penetration that changed nothing.
CONTENTION_API bool PlateLossAdmitted(TConstArrayView<simcore::CombatEvent> Events, int32 ArmourIndex);
// The penetration's smoke (vfx.json hits.armour_pen smoke_s): VentPuffs puffs, the k-th due at k / VentSpacing of smoke_s after
// the strike, each let out where the hole is on the hull at that moment (the vehicle may be driving on), then left to drift.
inline constexpr int32 VentPuffs = 6;
inline constexpr float VentSpacing = 8.f;
// The age (seconds after the strike) at which vent puff K is let out.
CONTENTION_API float VentPuffDueS(int32 K, float SmokeS);

// --- #907 step 5: a brew-up's fireball ---
// At the moment a brewed-up vehicle's death plays, before its burning wreck: a flash, BrewUpBalls rolling orange balls that swell
// to about BrewUpFireballM across and rise for BrewUpFireballS, and a sooty shell of BrewUpBalls dark puffs as they burn out.
inline constexpr float BrewUpFireballM = 9.f;
inline constexpr float BrewUpFireballS = 1.3f;
inline constexpr int32 BrewUpBalls = 6;

// --- #151: a brewed-up vehicle's fire ---
// How strongly it burns AgeS seconds after it brewed up: 0 before 0 and from BurnS on, 1 until BurnS - FadeS, falling
// linearly between. Flames and smoke are emitted at their rate times this.
CONTENTION_API float BrewUpLevel(float AgeS, const FBrewUp& Look);
// How many emissions fall due between ages FromS (exclusive) and ToS (inclusive) at PerS a second, when the fire
// burns at Level: one each time Level x PerS x age passes a whole number. 0 for a rate, level or interval that is not
// positive.
CONTENTION_API int32 BrewUpDue(float FromS, float ToS, float PerS, float Level);

// #907: a wreck's levels at AgeS. FireFromS: the age its fire takes hold, 0 for a brew-up (full at once), later for a
// knocked-out vehicle that catches (grows over CatchS), < 0 for one that never does. NaN or negative age: nothing.
CONTENTION_API FWreckLevels WreckLevels(float AgeS, float FireFromS, const FBrewUp& Look);
// The age at which WreckLevels is zero for good: the wreck can be forgotten.
CONTENTION_API float WreckEndS(float FireFromS, const FBrewUp& Look);

// #1337 (wrecks.md 5.2, 9): a brewed-up vehicle's fire as its hulk says. AgeS: since the fire is seen to start (negative while
// the killing round is still in flight); BurnS: the age at which the sim's hulk turns cold. So WreckLevels with this BurnS draws
// flames exactly while the hulk is in stage Burning, and none once it is Cold.
struct FHulkFire
{
	float AgeS = 0.f;
	float BurnS = 0.f;
};
// Hulk: a hulk that burns, or one that burnt out (its stageTick is then the cooling tick); Tick: World::tick(), one past the last
// step; Alpha: how far the view is from that step to the next; BurnTicks: World::hulkBurnTicks(); DelayS: how long after the
// sim's kill the death is shown.
CONTENTION_API FHulkFire HulkFireAt(const simcore::Hulk& Hulk, int64 Tick, float Alpha, int64 BurnTicks, float DelayS);
// Whether a Fire smoke cloud is this hulk's (wrecks.md 5.3: centred on the vehicle's cell (CellX, CellY), started the tick after
// the brew-up), not a burning building's.
CONTENTION_API bool IsHulkCloud(const simcore::SmokeCloudView& Cloud, const simcore::Hulk& Hulk, int32 CellX, int32 CellY,
	int64 BurnTicks);
// Where a looping clip of ClipS is at AgeS, 0..1, started Phase (0..1) of the way in: wrecks side by side do not flicker in step.
CONTENTION_API float LoopAge(float AgeS, float ClipS, float Phase);
// #904: a clip's age 0..1 played fast at first and slowly at the end, 1 - (1 - T)^2 with T clamped to 0..1: a blast's dust
// bursts out, then hangs.
CONTENTION_API float FastStartAge(float T);

// --- #819: blasts with weight ---
// The size class of an HE blast, from its weapon id and vfx.json weapon class: what extra pieces it draws on top of the 5.1
// flash, column and ring. A presentation choice, not balance (the blast's sizes stay vfx.json blasts.<id>).
enum class EBlastSize : uint8
{
	Grenade, // agl, hand grenades: a sharp pop, no fireball
	Mortar,  // 81 / 120 mm bombs
	TankHe,  // tank and autocannon HE, unguided rockets
	Charge,  // breaching and demolition charges: a fat fireball and a lot of masonry dust
	Heavy,   // howitzer shells and MLRS rockets
};
CONTENTION_API EBlastSize BlastSizeOf(const FString& WeaponId, const FString& ClassName);

// The extra pieces of a blast by size class (#819). 0 turns a piece off.
struct FBlastWeight
{
	float FireballM = 0.f;  // a rolling orange fireball's width at its largest; 0 = none
	float FireballS = 0.f;  // how long it burns before it is all smoke
	float ShockRingM = 0.f; // a thin pale ring racing out along the ground in the first moment
	float ShockRingS = 0.f;
	int32 Debris = 0;       // chunks thrown out (soil, stone) that fall back
	float DebrisMps = 0.f;  // their highest launch speed
	int32 LingerPuffs = 0;  // smoke left hanging and drifting after the column has gone
	float LingerS = 0.f;
	float LingerM = 0.f;    // a lingering puff's width at its largest
	int32 Jets = 0;         // #1345: jets of dirt (or brick and plaster) thrown up and out in the first moment
};
CONTENTION_API FBlastWeight BlastWeightOf(EBlastSize Size);

// #1345: a thrown chunk's flight under gravity (cm, cm/s, no drag): seconds until it is back down at GroundZ from StartZ with upward
// speed Vz. 0 for a chunk that starts under the ground and never reaches it, or for a non-finite input.
CONTENTION_API float ChunkFlightS(float StartZ, float Vz, float GroundZ);

// #1345: the building an HE round of one step struck: the index of the BuildingHit event for the Impact at ImpactIndex (the same
// weapon, the nearest within BuildingHitMatchM of its point), INDEX_NONE when it struck none.
inline constexpr float BuildingHitMatchM = 3.f;
CONTENTION_API int32 BuildingHitOf(TConstArrayView<simcore::CombatEvent> Events, int32 ImpactIndex);

// The cosmetic drift of smoke that hangs (lingering blast smoke, a missile's streak), in m/s along sim x and y: one steady
// breeze for the whole battle, so every cloud on screen leans the same way. The sim has no wind; nothing here is read by it.
inline constexpr float SmokeDriftXMps = 0.6f;
inline constexpr float SmokeDriftYMps = 0.25f;

// --- #819: rockets and missiles ---
// A rocket's or guided missile's smoke streak hangs along the path it really flew for this long, widening as it goes.
inline constexpr float StreakLingerS = 9.f;
inline constexpr float StreakPuffCm = 150.f; // a streak puff's width when laid; it grows to StreakGrowX times this
inline constexpr float StreakGrowX = 4.f;
inline constexpr int32 StreakMaxPuffs = 100; // per flight: the puff spacing widens on a long shot to stay under it
// The spacing between a streak's puffs over a flight of AlongCm: StreakSpacingMinCm, widened so a flight lays at most
// StreakMaxPuffs. Non-positive or NaN lengths give the minimum.
inline constexpr float StreakSpacingMinCm = 400.f;
CONTENTION_API float StreakSpacingCm(float AlongCm);
// An unguided rocket's streak, laid at once from muzzle to end: the number of intervals between its puffs, so it lays this
// plus one puffs, at least StreakMinIntervals + 1 and at most StreakMaxPuffs. Non-positive or NaN lengths give the minimum.
inline constexpr int32 StreakMinIntervals = 4;
CONTENTION_API int32 StreakIntervals(float AlongCm);
// Whether a weapon class launches with a backblast and flies with a glowing motor (rocket, missile).
CONTENTION_API bool HasMotor(const FString& ClassName);

// --- #1062: a rocket's or missile's smoke trail ---
// The #819 streak (round 1.5 m puffs 4 m apart) read from above as a dotted line of cotton balls. The trail is a few
// overlapping puffs each stretched along the flight line: thin where it is laid, widening and thinning out as it hangs,
// no two the same, each carried off by the presentation wind at its own speed so the line bends and breaks up with age.
// Contention.FxTrail 0 draws the #819 streak again (before/after shots).
inline constexpr float TrailWidthCm = 70.f;      // a trail puff's width when laid (the motor's exhaust, about 0.5-0.9 m)
inline constexpr float TrailGrowX = 5.f;         // it widens to about this times as it hangs
inline constexpr float TrailLingerS = 10.f;      // about this long, thinning all the while, then gone
inline constexpr float TrailSpacingMinCm = 150.f; // between puff centres, widened so a flight lays at most TrailMaxPuffs
inline constexpr int32 TrailMaxPuffs = 120;
// A puff's length along the line over the spacing (at least): each stretch of the line lies under two or three puffs, so it
// is one unbroken line when laid (1.6 showed the puffs' ends as separate pieces at 40 m, #1062 r1).
inline constexpr float TrailOverlapX = 2.4f;
// The spacing between trail puffs over a flight of AlongCm: TrailSpacingMinCm, widened so a flight lays at most TrailMaxPuffs.
// Non-positive or NaN lengths give the minimum.
CONTENTION_API float TrailSpacingCm(float AlongCm);
// An unguided rocket's trail, laid at once from muzzle to end: the number of puffs, one per interval, at least 1 and at most
// TrailMaxPuffs. Non-positive or NaN lengths give 1.
CONTENTION_API int32 TrailPuffCount(float AlongCm);
// One trail puff's draw, from the flight's cosmetic stream.
struct FTrailPuff
{
	float Width0Cm = TrailWidthCm; // across the line when laid
	float Width1Cm = TrailWidthCm; // when it has gone
	float ExtraCm = 0.f;           // its length along the line beyond its width (seen side on)
	float LifeS = TrailLingerS;
	float Alpha = 0.4f;            // opacity when laid: some puffs thinner than others, so the line is not even
	float Shade = 1.f;             // brightness around the trail's grey
	float YawDeg = 0.f;            // the puff turned off the flight line about the vertical: the line wavers a little
	FVector Drift = FVector::ZeroVector; // cm/s: carried off by the wind (each puff at its own share of it) and rising
};
// SpacingCm: the trail's puff spacing (TrailSpacingCm). WindCmps: the presentation wind (brew_up.wind_*).
CONTENTION_API FTrailPuff TrailPuff(FRandomStream& Random, float SpacingCm, const FVector& WindCmps);

// --- #1104: Codex's wake strip (tools/art/court/WAKE.md) on the #1062 trail ---
// The trail's line segments (LayTrail's stretched puffs) draw with M_Wake (tools/unreal/setup_wake.py), an atlas of rolling
// exhaust whose long axis runs along the segment, in their own instanced batch with six floats per instance: R, G, B,
// WakeAlpha, the atlas column (the puff's cell, 0-3) and T (age over life). Contention.FxWake 0 draws them as #1062 did (the
// round puff texture, its 0.25 s fade-in, laid a frame late); a missing material does the same. Contention.FxWakeThin 0 drops
// the distance thinning (the RealCm / SizeCm factor below) for A/B shots.
inline constexpr const TCHAR* WakeMaterialPath = TEXT("/Game/Fx/Wake/M_Wake.M_Wake");
inline constexpr int32 WakeFloats = 6;
// A segment fades in over this long from its birth (replacing the 0.25 s ramp of the other lingering puffs).
inline constexpr float WakeFadeInS = 0.055f;
// A segment's opacity: Alpha0 x min(1, AgeS / WakeFadeInS) x (1 - T) x RealCm / SizeCm. RealCm and SizeCm are its width
// before and after the distance enlargement (#341): enlarged segments overlap more, so each is thinner by the same ratio
// (capped at 1). 0 for a negative or NaN age, T outside [0, 1] or a non-positive width.
CONTENTION_API float WakeAlpha(float Alpha0, float AgeS, float T, float RealCm, float SizeCm);
// A guided missile's trail point at flight fraction At, its head now at A of a SpanS-second flight: how many seconds ago the
// head crossed it, at most StepS (this presentation step), never negative. The segment is laid with that age in the frame it
// is crossed, so the trail starts at the motor rather than one frame behind it. NaN in any argument gives 0.
CONTENTION_API float WakeCrossedAgo(float A, float At, float SpanS, float StepS);

// --- 5.2: camera shake ---
// A = shake * max(0, 1 - D / radius)^2 * H(h), with H 1 at or below shake_full_below_m and 0 at or above
// shake_none_above_m, linear between.
CONTENTION_API float ShakeAmplitude(const FBlast& Blast, float DistanceM, float CameraHeightM, const FConfig& Config);

// --- 7.1 / #341: reading at RTS distance ---
// How much a soldier-scale effect (a muzzle flash, a puff, a tracer) is enlarged at a camera distance so that it reads
// from 100-150 m up, as real-size effects do not: 1 within the close band (camera.close_max_m), growing linearly with
// distance past it, capped at MaxScale. A presentation exaggeration of the kind combat-vfx.md 8 lists; it changes
// nothing in the sim. Non-positive or NaN inputs give 1.
CONTENTION_API float ReadScale(float CameraDistanceM, float CloseMaxM, float MaxScale);
// A size enlarged by Weight (0 = real size, 1 = the full ReadScale): blasts and smoke clouds, already sized to read, take
// little or none of it.
CONTENTION_API float ReadSize(float SizeCm, float Scale, float Weight);

// --- 4.1 / 5.1 / 7.5: pale dust (#341, #355) ---
// An impact puff's dust: the surface colour lifted toward readability.pale_dust by pale_dust.mix.
CONTENTION_API FLinearColor ImpactDust(const FLinearColor& SurfaceColour, const FConfig& Config);
// A blast column's soil: the impact dust shaded by pale_dust.column_shade (a building: its colour x building_column_shade).
CONTENTION_API FLinearColor ColumnSoil(const FLinearColor& SurfaceColour, bool bBuilding, const FConfig& Config);

// --- #1046: a round's dust kick on open ground ---
// Codex's dust_burst clip (tools/art/court/COMBAT.md): 2 s, a low, wide, soft kick that thins out; played by
// ContentionVfxComponent::ImpactPuff on soil, mud and dirt tracks in place of the dense puff_dirt ball.
inline constexpr float DustClipS = 2.f;
// The clip's tile is this many puff sizes (vfx.json surfaces.<s>.puff_m) across: the kick fills about 0.6 of its tile at
// its widest, so a tile of 2.4 puffs gives dust some 1.4 puffs wide.
inline constexpr float DustTileX = 2.4f;
// The lean's tangent is the wind (cm/s) over this, times 0.6-1 per kick (plus a small wobble): a 3 m/s breeze leans a kick
// 10-17 degrees downwind.
inline constexpr float DustLeanWindCmps = 1000.f;
// The kick's colour: the surface colour lifted toward readability.pale_dust by this share of pale_dust.mix. The full mix, lit by
// the sun, drew as pale grey smoke (#1046 r1); none, the bare soil colour, a faint smear on the grass (r2).
inline constexpr float DustPaleMixX = 0.5f;
// Codex's dust_burst atlas, linear mean colour over alpha > 0.5 (a pale cream, measured from dust_burst.png).
inline const FLinearColor DustAtlasMean(0.793f, 0.694f, 0.517f);
// The per-instance tint of a kick: the surface colour lifted by DustPaleMixX of pale_dust.mix, times Shade, divided by
// DustAtlasMean, so the cream clip comes out the soil's colour on average. Each channel is clamped to 0..1, so the drawn base
// colour (atlas x tint) never passes the atlas's own: a pale soil cannot blow the dust out. The shipped ground surfaces stay
// well inside (largest channel about 0.56, a dirt track at shade 1.1).
CONTENTION_API FLinearColor DustKickTint(const FLinearColor& SurfaceColour, float Shade, const FConfig& Config);
// One kick's draw, from the impact's cosmetic stream: no two hits the same size, length, side or lean.
struct FDustKick
{
	float TileCm = 100.f; // the clip's tile, across and high (cm)
	float LifeS = 1.f;    // the whole clip is played in this time
	float FlipX = 1.f;    // the tile's width over its height; negative = mirrored left to right
	FVector Axis = FVector::UpVector; // the direction the kick rises along (world): up, leaned downwind
	FVector Drift = FVector::ZeroVector; // cm/s: the dust carried off by the wind
	float Shade = 1.f;    // brightness of this kick, around the surface's dust colour
};
// PuffCm: the surface's puff size x the weapon's impact_scale, in cm. WindCmps: the presentation wind (brew_up.wind_*).
CONTENTION_API FDustKick DustKick(FRandomStream& Random, float PuffCm, const FVector& WindCmps);

// --- #1249: Codex's low rolling smoke-screen clip (Bank916Kit, tools/art/court/BANK.md) ---
// Three sheets tools/unreal/setup_screen_bank.py imports (test_screen_bank.py pins it to these paths), set on the smoke screens' own
// instance of the grey clip's material in this order of parameters: the sRGB colour atlas, then the linear six-way light maps. Same
// grid, frames, 5 s and foot pivot as the grey clip; mean alpha 0.240 against its 0.239, so the same tint scale for the first
// comparison. All three or none (Contention.SmokeScreenClip; the grey clip whole when any is missing).
inline constexpr const TCHAR* ScreenBankTextures[] = {
	TEXT("/Game/FxScreen/Textures/T_FxScreen_smoke.T_FxScreen_smoke"),
	TEXT("/Game/FxScreen/Textures/T_FxScreen_smoke_RLT.T_FxScreen_smoke_RLT"),
	TEXT("/Game/FxScreen/Textures/T_FxScreen_smoke_BBF.T_FxScreen_smoke_BBF"),
};
inline constexpr const TCHAR* ScreenBankParams[] = {TEXT("Atlas"), TEXT("SixWayRLT"), TEXT("SixWayBBF")};
static_assert(UE_ARRAY_COUNT(ScreenBankTextures) == UE_ARRAY_COUNT(ScreenBankParams), "one parameter per bank sheet");

// --- #1075: Codex's crew MG burst (tools/art/court/MG_BURST.md) ---
// One 8 x 8 atlas (tools/unreal/setup_mg_burst.py) holds an MG Shot's flash and its tracer streaks, drawn by one instanced
// mesh with five floats per instance: R, G, B gain, strength, MgBurstPick(cell). Each of a Shot's three visual rounds plays a
// six-cell clip: take t (of MgBurstTakes) seen from the side (cells 12 t .. 12 t + 5) or, near end-on, from the front
// (12 t + 6 ..), one cell per 10 ms exposure, 60 ms in all with no fade. Contention.FxMgBurst 0 draws the #950 flipbook
// flash and the old streaks again (before/after shots, frame cost A/B).
inline constexpr const TCHAR* MgBurstMaterialPath = TEXT("/Game/Fx/M_FxMgBurst.M_FxMgBurst");
inline constexpr int32 MgBurstTakes = 5;
inline constexpr int32 MgBurstExposures = 6;
inline constexpr float MgBurstExposureS = 0.01f;
inline constexpr int32 MgBurstCells = 64;
// The streak masks: a tight core, a halo and an afterglow, each stretched along +V toward the head at the tile's foot (V
// 0.9609375); and a round dot for a streak seen end-on. An MG tracer draws one of them, the core (#1098, Codex's "one mask
// per admitted streak"): the halo and afterglow are alternative profiles, not layers.
inline constexpr int32 MgStreakCore = 60;
inline constexpr int32 MgStreakHalo = 61;
inline constexpr int32 MgStreakAfterglow = 62;
inline constexpr int32 MgStreakEndOn = 63;
// A firing direction (or a streak) whose unit vector projects shorter than this on the camera plane is seen end-on: the
// front view of the flash, the dot for a streak (Codex's suggested threshold).
inline constexpr float MgEndOnBelow = 0.45f;
// Whether the burst draws (the console switch; on by default). Read when an effect is spawned.
CONTENTION_API bool MgBurstOn();
// The take a visual round plays, 0..MgBurstTakes-1, from the muzzle's cosmetic seed and the round (0..2).
CONTENTION_API int32 MgBurstTake(uint32 MuzzleSeed, int32 Round);
// The atlas cell of a round ElapsedS into its 60 ms pulse: 12 Take + (front ? 6 : 0) + floor(ElapsedS / 10 ms).
// INDEX_NONE outside 0 <= ElapsedS < 60 ms (or NaN), or for a take out of range.
CONTENTION_API int32 MgBurstCell(int32 Take, bool bFront, float ElapsedS);
// The fifth custom float for a cell: (cell + 0.5) / 64, the tile's centre on the material's 64-cell ramp.
CONTENTION_API float MgBurstPick(int32 Cell);
// True when a unit direction whose camera-plane projection is ScreenLength long reads end-on (< MgEndOnBelow; NaN: false).
CONTENTION_API bool MgEndOn(float ScreenLength);
// The drawn length of an MG tracer's mask streak (#1098): LengthCm, raised to the pixel floor MinCm, then held within MaxCm
// (the cap wins over the floor) and within the distance the head has flown, FlownCm. Not read-scaled: a far camera widens
// the streak but never lengthens it, so the line of fire stays a dashed stream. Never negative.
CONTENTION_API float MgMaskStreakCm(float LengthCm, float MinCm, float MaxCm, float FlownCm);
// The drawn height of a point of an MG mask streak (#1098): the straight muzzle-to-end line's LineZ, raised where it would
// pass under the ground to GroundZ plus the line's own clearance at the muzzle (ClearFromCm) and at the end (ClearToCm),
// interpolated by Along (0 muzzle .. 1 end, clamped; negative clearances count as 0). Both ends therefore stay where they
// are; over a rise between them the streak skims the ground instead of vanishing into it. Cosmetic only.
CONTENTION_API double MgOverGroundZ(double LineZ, double GroundZ, float ClearFromCm, float ClearToCm, float Along);

// --- 7.4: drop ladder (first dropped first) ---
enum class ERung : uint8
{
	MissPuff = 1,
	LightFlash = 2, // rifle and AGL muzzle flashes
	HitPuff = 3,    // soft hit and cover hit puffs
	OtherFlash = 4,
	Tracer = 5,
	Never = 6, // blasts, penetrations, smoke, the unseen streak
};

struct FLiveKey
{
	ERung Rung = ERung::MissPuff;
	bool bOnScreen = true;
	float DistanceM = 0.f; // from the focus
};

// What to do when a full pool gets a new effect. Returns the index in Live of the effect to evict for it, or
// INDEX_NONE to drop the new one. ERung::Never is always spawned: evicts the most droppable live effect, or (all of
// them Never too) returns SpawnOverCap.
inline constexpr int32 SpawnOverCap = -2;
CONTENTION_API int32 PickVictim(TConstArrayView<FLiveKey> Live, const FLiveKey& New);
} // namespace ContentionVfx
