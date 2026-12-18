#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"

namespace ContentionVfx
{
struct FConfig;
}

// Combat audio (#353, docs/design/combat-audio.md): the rules, as pure functions over data/audio.json, so they can be
// tested without a world (T-AUD-1..12, ContentionAudioTests.cpp). UContentionAudioComponent plays what these decide.
// Presentation only (CLAUDE.md rule 3): everything here reads sim events and sim data, nothing here is read by the sim,
// and the randomness is the cosmetic FRandomStream of combat-vfx.md 1 (ContentionVfx::CosmeticStream), never
// simcore::Rng. The sim never reads audio.json, so no reference hash moves.
namespace ContentionAudio
{
// The mix buses of combat-audio.md 1 ("category"), one per set.
enum class ECategory : uint8
{
	Shots,
	Cracks,
	Impacts,
	Blasts,
	Launches,
	Incoming,
	Vehicles,
	Ambience,
	Wind,
	BattleBed,
	Count
};
inline constexpr int32 CategoryCount = static_cast<int32>(ECategory::Count);
CONTENTION_API const TCHAR* CategoryName(ECategory Category);
// The `budget.voices` group a category's voices count against (11: `ambience` covers ambience, wind and battle_bed).
CONTENTION_API ECategory BudgetGroup(ECategory Category);

// The distance layers of a layered set (3.3).
enum class ELayer : uint8 { Close, Mid, Far, Distant, Count };
inline constexpr int32 LayerCount = static_cast<int32>(ELayer::Count);
CONTENTION_API const TCHAR* LayerName(ELayer Layer);

// audio.json -> propagation (3)
struct FPropagation
{
	float SpeedOfSoundMps = 343.f;
	float CameraHeightFrac = 0.1f;
	float MaxDelayS = 4.f;
	float UnseenMinM = 300.f;
	float RefM = 10.f;
	float Rolloff = 0.8f;
	float CutoffDb = -40.f;
	float XfadeFrac = 0.4f;
	float LowpassFullM = 100.f;
	float LowpassExponent = 0.7f;
	float LowpassMinHz = 600.f;
	float LowpassMaxHz = 20000.f;
};

// A sound with a set, a level and a reach: impacts, hits, debris, smoke, incoming (no reach: MaxM 0 = any).
struct FSound
{
	FString Set;
	float LevelDb = 0.f;
	float MaxM = 0.f;
};

// A layered sound: weapon reports and launches (3.3) and HE blasts (7.1).
struct FLayered
{
	FString Set;
	float LevelDb = 0.f;
	float LayersM[3] = {50.f, 300.f, 1000.f}; // B1, B2, B3
	float MaxM = 2500.f;
};

struct FCrack
{
	FString Set;
	float RadiusM = 20.f;
};

// audio.json -> weapon_classes.<class> (a null class is absent from FConfig::Classes and recorded in SilentClasses).
struct FWeaponSound
{
	FLayered Report;
	bool bVolley = false;
	TOptional<FCrack> Crack;
};

// audio.json -> volley (5)
struct FVolleyRules
{
	float CellM = 40.f;
	int32 WindowSteps = 3;
	float MinDistanceM = 60.f;
	int32 GroupMin = 3;
	float BoostDbPerDecade = 5.f;
	float BoostMaxDb = 6.f;
};

// audio.json -> vehicles.chassis.<name> (8)
struct FChassis
{
	FString Engine;
	FString Tracks; // empty: no tracks voice
	float IdleDb = 0.f;
	float FullDb = 0.f;
	float LoadDb = 0.f;
	float IdlePitch = 1.f;
	float FullPitch = 1.f;
	float TracksDb = 0.f;
	float TracksFullMps = 1.f;
	float MaxM = 500.f;
};

// audio.json -> ambience.birds (9)
struct FBirdRules
{
	FSound Sound;
	float ShotRadiusM = 250.f;
	float ImpactRadiusM = 400.f;
	float FadeOutS = 1.f;
	float HoldS = 20.f;
	float RecoverS = 30.f;
};

// audio.json -> ambience.battle_bed (9)
struct FBattleBedRules
{
	FSound Sound;
	float WindowS = 2.f;
	float FullPerS = 40.f;
	float ImpactWeight = 5.f;
};

// audio.json -> ambience.beds.<name> (9)
struct FBed
{
	FString Name;
	FSound Sound;
	TArray<FString> Surfaces;
};

// audio.json -> budget (11)
struct FBudget
{
	int32 RealVoices = 64;
	int32 StartsPerFrame = 16;
	float ReplaceMarginDb = 3.f;
	float NeverDropDb = -20.f;
	int32 Voices[CategoryCount] = {}; // by budget group (BudgetGroup); 0 for the categories folded into another
};

// audio.json -> sets.<name>
struct FSetInfo
{
	ECategory Category = ECategory::Shots;
	bool bLayered = false;
	bool bLoop = false;
};

struct FConfig
{
	FPropagation Prop;
	TMap<FString, FWeaponSound> Classes; // class name -> sound; `none` and other null classes are in SilentClasses
	TSet<FString> SilentClasses;
	FVolleyRules Volley;
	TMap<FString, FString> Surfaces; // surface name -> impact set
	float ImpactLevelDb = -6.f;
	float ImpactMaxM = 150.f;
	FSound HitSoft, HitBounce, HitPen;
	TMap<FString, FLayered> Blasts; // he weapon id -> blast
	FSound Debris;
	float DebrisDelayS = 0.6f;
	TMap<FString, FSound> Smoke;    // grenade, discharger, mortar_81, mortar_120
	TMap<FString, FSound> Incoming; // weapon class -> whistle
	TMap<FString, FChassis> Chassis;
	TMap<FString, FString> ChassisTracked; // unit class (mbt, ifv, ...) -> chassis name
	TMap<FString, FString> ChassisWheeled;
	float LoadWindowS = 0.5f;
	float LoadMinDvMps = 0.2f;
	FSound Wind;
	FBirdRules Birds;
	FBattleBedRules BattleBed;
	TArray<FBed> Beds;
	float BedSampleRadiusM = 100.f;
	float BedUpdateS = 1.f;
	float BedXfadeS = 2.f;
	float MixAnchorsM[3] = {12.f, 90.f, 1500.f};
	float Mix[CategoryCount][3] = {}; // dB at the anchors, by category
	float PitchPct = 4.f;
	float VariationGainDb = 1.5f;
	int32 NoRepeat = 2;
	FBudget Budget;
	TMap<FString, FSetInfo> Sets;

	// The weapon sound of a class, null for a silent or unknown class.
	const FWeaponSound* ClassSound(const FString& ClassName) const { return Classes.Find(ClassName); }
	// The category of a set; Shots for an unknown set (CheckConfig reports those).
	ECategory CategoryOf(const FString& Set) const;
};

// Parses audio.json text. False with a reason on a malformed file.
CONTENTION_API bool ParseConfig(const FString& JsonText, FConfig& Out, FString& OutError);
// <project>/data/audio.json. False (and logged) if it does not load: callers then play nothing.
CONTENTION_API bool LoadConfig(FConfig& Out);
// T-AUD-12: every vfx.json weapon class has an audio.json class entry (null allowed), and every set named anywhere in
// audio.json exists in `sets`. Returns one line per problem (empty when the data is consistent).
CONTENTION_API TArray<FString> CheckConfig(const FConfig& Audio, const ContentionVfx::FConfig& Vfx);

// --- 3: how far, how loud, how late ---
// 3.1: d_h = sqrt(d2^2 + (camera_height_frac x h)^2).
CONTENTION_API float HeardDistance(float D2, float CameraHeightM, const FPropagation& Prop);
// 4.2: the distance an unseen shooter's report is heard at: max(d_h, unseen_min_m).
CONTENTION_API float UnseenDistance(float HeardM, const FPropagation& Prop);
// 3.4: min(d_h / speed_of_sound, max_delay_s).
CONTENTION_API float Delay(float HeardM, const FPropagation& Prop);
// 3.2: -20 x rolloff x log10(max(d_h, ref_m) / ref_m).
CONTENTION_API float DistanceDb(float HeardM, const FPropagation& Prop);
// 3.2: a sound starts only when d_h <= max_m (MaxM <= 0: no reach limit) and total_db >= cutoff_db.
CONTENTION_API bool Audible(float HeardM, float MaxM, float TotalDb, const FPropagation& Prop);
// 3.2: the air-absorption low-pass cutoff in Hz.
CONTENTION_API float LowpassHz(float HeardM, const FPropagation& Prop);

struct FLayerGains
{
	float G[LayerCount] = {};
	float Of(ELayer L) const { return G[static_cast<int32>(L)]; }
	// The layer with the largest gain (the earlier on a tie).
	ELayer Strongest() const;
};
// 3.3: the four layer gains at d_h for crossovers LayersM with equal-power cross-fades of width XfadeFrac.
CONTENTION_API FLayerGains LayerGains(float HeardM, const float LayersM[3], float XfadeFrac);

// --- 4.2 / 8: what the fog lets through ---
// A vehicle's engine and tracks play only while it is shown and alive (unseen enemy vehicles are silent).
inline bool PlaysVehicle(bool bShown, bool bAlive) { return bShown && bAlive; }
// A RoundLaunched plays only from an own or spotted tube (indirect-fire.md 9).
inline bool PlaysLaunch(bool bTubeShown) { return bTubeShown; }
// Blasts ignore the fog, as their look does (combat-vfx.md 5).
inline bool PlaysBlast(bool /*bShooterShown*/) { return true; }

// --- 4.4: the supersonic crack ---
// Seconds after the round passes A until the focus F hears its crack, for a round flying A -> E in FlightS (2D sim
// metres). Unset when the focus hears none: subsonic, farther than RadiusM off the path, beside or behind the shooter
// (s_e < 0), or past the round's end (s_e > dist).
CONTENTION_API TOptional<float> CrackTime(FVector2f A, FVector2f E, FVector2f F, float FlightS, float RadiusM,
	const FPropagation& Prop);

// --- 5: volleys ---
CONTENTION_API int64 VolleyWindow(uint32 Step, const FVolleyRules& Rules);
CONTENTION_API FIntPoint VolleyCell(FVector2f Source, const FVolleyRules& Rules);
// min(boost_max_db, boost_db_per_decade x log10 n); 0 for n <= 1.
CONTENTION_API float VolleyBoostDb(int32 Count, const FVolleyRules& Rules);
// Whether a Shot of a class joins a volley: the class has volley true and the report is heard at least min_distance_m away.
CONTENTION_API bool JoinsVolley(const FWeaponSound& Class, float HeardM, const FVolleyRules& Rules);

// One Shot waiting for its volley window to close.
struct FVolleyShot
{
	FString Class;
	bool bUnseen = false;
	FVector2f Source = FVector2f::ZeroVector; // sim metres: the shooter, or the unseen streak start
	uint32 Step = 0;
	int32 EventIndex = 0;
	float T0 = 0.f; // the presentation time of its step
};

// One voice for a key (class, unseen, cell) and window.
struct FVolleyVoice
{
	FString Class;
	bool bUnseen = false;
	FIntPoint Cell = FIntPoint::ZeroValue;
	int64 Window = 0;
	FVector2f Source = FVector2f::ZeroVector; // the mean of the Shots' source points
	float FirstT0 = 0.f;                       // the first Shot's step time; the voice starts at FirstT0 + delay(Source)
	uint32 FirstStep = 0;
	int32 FirstEvent = 0;
	int32 Count = 0;
	float BoostDb = 0.f;
	bool bVolleyFiles = false; // n >= group_min: the `volley` file variant, else `single`
};
// Groups Shots into voices by window and key, in order of each voice's first Shot (step, then event index).
CONTENTION_API TArray<FVolleyVoice> GroupVolleys(TConstArrayView<FVolleyShot> Shots, const FVolleyRules& Rules);

// --- 8: engines ---
// The chassis name for a unit class (mbt, ifv, apc, artillery, aa, truck) and mobility; empty when there is none.
CONTENTION_API FString ChassisOf(const FConfig& Config, const FString& UnitClass, bool bTracked);

struct FEngineMix
{
	float S = 0.f;        // speed share, 0..1
	float Pitch = 1.f;
	float EngineDb = 0.f;
	TOptional<float> TracksDb; // unset: silent (no tracks, or standing still)
};
// 8: v = |speed|, VMaxMps = speed_road_kmh / 3.6, VAgoMps = the speed load_window_s ago.
CONTENTION_API FEngineMix EngineMix(const FChassis& Chassis, float SpeedMps, float VMaxMps, float VAgoMps, float LoadMinDvMps);

// --- 9: ambience ---
// A Shot disturbs the birds when its source or end point lies within shot_radius_m of the focus.
CONTENTION_API bool ShotDisturbs(FVector2f Source, FVector2f End, FVector2f Focus, const FBirdRules& Rules);
CONTENTION_API bool ImpactDisturbs(FVector2f At, FVector2f Focus, const FBirdRules& Rules);

// The birds' multiplier m over time (9). Feed every disturbance, then step once per frame.
struct FBirdState
{
	float M = 1.f;
	float SinceDisturbS = TNumericLimits<float>::Max(); // seconds since the last disturbance
	void Disturb() { SinceDisturbS = 0.f; }
	// Advances by Dt: while less than hold_s has passed since the last disturbance m falls by Dt / fade_out_s, after
	// that it rises by Dt / recover_s; clamped to [0, 1].
	CONTENTION_API void Step(float Dt, const FBirdRules& Rules);
};

// 9: the battle bed's gain before the mix: level_db + 10 log10(min(1, I / full_per_s)) with
// I = (Shots + impact_weight x Impacts) / window_s. Unset (silent) at I = 0.
CONTENTION_API TOptional<float> BattleBedDb(int32 Shots, int32 Impacts, const FBattleBedRules& Rules);

// 9: each bed's share f_b of the sampled surfaces (same order as Config.Beds).
CONTENTION_API TArray<float> BedShares(TConstArrayView<FString> Surfaces, const FConfig& Config);
// level_db + 20 log10 f; unset (silent) at f = 0.
CONTENTION_API TOptional<float> BedDb(float LevelDb, float Share);

// --- 10: the camera-height mix ---
// Linear in ln h between anchors, held flat outside.
CONTENTION_API float MixDb(const FConfig& Config, ECategory Category, float CameraHeightM);

// --- 3.6: variation ---
// The file to play out of Count, never one of Recent (the last no_repeat played) unless there are too few files.
CONTENTION_API int32 PickVariant(FRandomStream& Random, int32 Count, TConstArrayView<int32> Recent);

// --- 11: voice budget ---
struct FVoiceKey
{
	float TotalDb = 0.f;
	uint32 Step = 0;
	int32 EventIndex = 0;
	bool bNeverDrop = false;
	float StartedAt = 0.f; // playing voices: when they started (the oldest never-drop is replaced first)
};
// Whether a sound is never dropped: incoming always, blasts and penetrations at or above never_drop_db.
CONTENTION_API bool NeverDrops(ECategory Category, bool bPenetration, float TotalDb, const FBudget& Budget);
// Which due starts go ahead this frame (indices into Due, loudest first, ties by step then event): every never-drop
// start, and the loudest others up to starts_per_frame. The rest are dropped.
CONTENTION_API TArray<int32> PickStarts(TConstArrayView<FVoiceKey> Due, const FBudget& Budget);
// A start into a category playing Playing with room for Cap voices: StartFree when there is room, the index of the voice
// to replace, or DropNew.
inline constexpr int32 StartFree = -1;
inline constexpr int32 DropNew = -2;
CONTENTION_API int32 PickReplace(TConstArrayView<FVoiceKey> Playing, int32 Cap, const FVoiceKey& New, const FBudget& Budget);

// --- 12: a set with no files (T-AUD-12) ---
// Remembers which sets were reported missing, so each is logged once.
class CONTENTION_API FMissingSets
{
public:
	// True the first time a set is reported (the caller logs then); false after.
	bool Report(const FString& Set);
	int32 Num() const { return Reported.Num(); }

private:
	TSet<FString> Reported;
};

inline float DbToGain(float Db) { return FMath::Pow(10.f, Db / 20.f); }

// --- #1075: sound edits cut to a visual burst ---
// /Game/Audio/<set>/burst/MS_<set>_burst_<k> (tools/unreal/setup_mg_burst.py): one MetaSound per edit, the graph of MS_<set>
// (one wave per distance layer, mixed by the voice's layer gains and low-pass). A layered voice of a set that has them plays one
// (PickVariant, never the last NoRepeat) in place of MS_<set>; without them (pack absent, or Contention.FxMgBurst 0) MS_<set>
// plays as before. Their waves, under burst/<layer>/, are not files of the set.
inline constexpr const TCHAR* BurstFolder = TEXT("burst");
CONTENTION_API FString BurstMetaSoundName(const FString& Set, int32 Edit);
enum class EAudioAsset : uint8
{
	File,           // a wave of the set: Layer (LayerCount = no layer folder) and Variant (0 single, 1 volley)
	SetMetaSound,   // MS_<set> at the set's root
	BurstMetaSound, // MS_<set>_burst_<k> in its burst folder
	Skip,           // a burst wave, or anything else in the burst folder
};
struct FAudioAssetPlace
{
	EAudioAsset Kind = EAudioAsset::Skip;
	int32 Layer = LayerCount;
	int32 Variant = 0;
};
// Where a sound asset named AssetName belongs; Parts are its folders below /Game/Audio, the set first
// (/Game/Audio/<set>/[<layer>/][single|volley/]<file>, /Game/Audio/<set>/MS_<set>, /Game/Audio/<set>/burst/...).
CONTENTION_API FAudioAssetPlace PlaceAudioAsset(TConstArrayView<FString> Parts, const FString& AssetName);
} // namespace ContentionAudio
