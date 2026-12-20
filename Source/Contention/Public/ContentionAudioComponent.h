#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "ContentionAudio.h"
#include "ContentionVfx.h"

#include "ContentionAudioComponent.generated.h"

class AContentionBattleView;
class UAudioComponent;
class UContentionSimSubsystem;
class USoundAttenuation;
class USoundBase;
class USoundConcurrency;
namespace simcore
{
struct CombatEvent;
}

// Plays the combat audio of docs/design/combat-audio.md (#353): reports, volleys, cracks, impacts, blasts, smoke, incoming
// whistles, engines and tracks, wind, birds, terrain beds and the battle bed. Every sound is started from a sim event of
// one step (PresentStep, fed the same Shot-outcome pairing as the effects, ContentionVfx::PairStep) or a sim read
// (smokeClouds(), roundsInFlight(), positions and speeds), never the reverse (CLAUDE.md rule 3); the rules are
// ContentionAudio (pure, tested). Sounds wait in a scheduler on the presentation clock (game time: a paused game pauses
// them) until their speed-of-sound delay has passed; the listener is the focus under the screen centre, not the camera.
//
// Files are found under /Game/Audio/<set>/[<layer>/][single|volley/] (Perforce, never git). A set with no files logs once
// and plays nothing (T-AUD-12), so this runs before every set has files. A layered set plays as one voice: its
// MetaSound /Game/Audio/<set>/MS_<set> with GainClose/Mid/Far/Distant and LowpassHz when there is one, else the wave of
// its strongest layer with the voice's own low-pass.
UCLASS()
class CONTENTION_API UContentionAudioComponent : public USceneComponent
{
	GENERATED_BODY()

public:
	UContentionAudioComponent();

	// Loads data/audio.json and data/vfx.json and indexes /Game/Audio. False (logged) if the data does not load: then no
	// sound is played.
	bool Init(UContentionSimSubsystem* InSubsystem, AContentionBattleView* InView);
	// One sim step's events, in list order, with whether the local side saw each event's shooter during that step.
	void PresentStep(TConstArrayView<simcore::CombatEvent> Events, TConstArrayView<bool> ShooterSeen, uint32 Step, float Now);
	// #1236: a thrown turret meeting the ground (a ContentionKeel contact, not a sim event; the caller plays only contacts the
	// player sees). Codex's brew_sound.py pair, at the contact's time ContactAt plus its speed-of-sound delay: the steel (the hulk's
	// impact set) at Gain and the soil thump (the debris set) at Gain squared, each from its data level (Gain 1: the hardest).
	void GroundContact(FVector2f AtM, float Gain, float ContactAt, uint32 Seed);
	// Per frame: the listener, closed volley windows, due starts within the budget, loops (engines, ambience), incoming.
	void Update(float Now, float DeltaSeconds);
	// "N scheduled, M started, ..." for the -ContentionSeconds summary line.
	FString Summary() const;

private:
	using ECategory = ContentionAudio::ECategory;

	// A sound waiting for its start time.
	struct FPending
	{
		FString Set;
		ECategory Category = ECategory::Shots;
		FVector At = FVector::ZeroVector; // world cm
		float StartAt = 0.f;
		float HeardM = 0.f;
		float BaseDb = 0.f; // level + boost + distance + variation, before the camera-height mix
		ContentionAudio::FLayerGains Gains;
		bool bLayered = false;
		bool bVolleyFiles = false;
		bool bPenetration = false;
		bool bForceNeverDrop = false; // incoming whistles
		float Pitch = 1.f;
		uint32 Step = 0;
		int32 EventIndex = 0;
		uint32 Seed = 0;
	};

	// A voice playing (one-shots).
	struct FVoice
	{
		TWeakObjectPtr<UAudioComponent> Comp;
		bool bHasComp = false; // false: counted only (a dry run, or no audio device)
		ECategory Category = ECategory::Shots;
		float BaseDb = 0.f;
		ContentionAudio::FVoiceKey Key;
		float EndAt = 0.f;
	};

	// A loop (engine, tracks, wind, birds, beds, battle bed): kept while it is wanted, playing only while audible.
	struct FLoop
	{
		FString Set;
		ECategory Category = ECategory::Ambience;
		TWeakObjectPtr<UAudioComponent> Comp;
		FVector At = FVector::ZeroVector;
		bool b2D = true;
		float Db = -100.f;       // eased level (dB, mix included)
		float TargetDb = -100.f; // unset loops ease to silence
		float Pitch = 1.f;
		float TargetPitch = 1.f;
		float LowpassHz = 20000.f;
		float EaseS = 0.2f;
		bool bWanted = false; // this frame
		bool bVirtual = true;
	};

	// The files of one set by layer (index LayerCount = no layer folder) and variant (0 single, 1 volley).
	struct FSetFiles
	{
		TArray<USoundBase*> Files[ContentionAudio::LayerCount + 1][2]; // kept alive by LoadedSounds
		USoundBase* MetaSound = nullptr;
		TArray<USoundBase*> Burst; // #1075: MS_<set>_burst_<k>, by name; played in place of MetaSound when there are any
		TArray<int32> Recent; // indices into the folder last played (3.6)
		TArray<int32> RecentBurst; // indices into Burst last played
		bool bAny = false;
	};

	void IndexFiles();
	// Picks a file for a voice; null (and logged once) when the set has none.
	USoundBase* PickFile(const FString& Set, int32 Layer, bool bVolley, FRandomStream& Random, bool* bOutMetaSound = nullptr);
	void Schedule(FPending&& P) { Pending.Add(MoveTemp(P)); ++NumScheduled; }
	// A layered or simple one-shot at a 2D source point heard at HeardM: computes gain, layers, low-pass and delay.
	void ScheduleAt(const FString& Set, FVector2f Source2, float HeardM, float LevelDb, float StartAt, const float* LayersM,
		uint32 Step, int32 EventIndex, bool bVolleyFiles = false, bool bPenetration = false, float MaxM = 0.f);
	void StartDue(float Now);
	// Whether a due sound can play at all (Contention.Audio on, and the set has files or the dry run counts it); counts and
	// logs (once per set) a set with no files. Checked before the budget picks a voice to replace.
	bool CanStart(const FString& Set);
	bool StartVoice(const FPending& P, float Now);
	void UpdateLoops(float Now, float DeltaSeconds);
	void WantLoop(const FString& Key, const FString& Set, ECategory Category, const FVector* At, float TargetDb, float Pitch,
		float LowpassHz, float EaseS);
	void UpdateIncoming(float Now);
	void UpdateClouds(float Now);
	void UpdateBeds(float Now);
	void FlushVolleys(uint32 UpToStep);
	void UpdateListener();
	float HeardFromFocus(FVector2f Source2) const;
	FVector Ground(FVector2f Metres, float AboveCm = 0.f) const;

	UPROPERTY() TObjectPtr<UContentionSimSubsystem> Subsystem;
	UPROPERTY() TObjectPtr<AContentionBattleView> BattleView;
	UPROPERTY() TObjectPtr<USoundAttenuation> PanOnly; // stereo pan from the listener, no engine distance loss (we do that)
	UPROPERTY() TArray<TObjectPtr<USoundConcurrency>> Concurrency; // by budget group (11)
	UPROPERTY() TArray<TObjectPtr<USoundBase>> LoadedSounds; // every file in Files, held for the battle
	TMap<FString, FSetFiles> Files;

	ContentionAudio::FConfig Config;
	ContentionVfx::FConfig Vfx;
	TArray<const ContentionVfx::FWeaponClass*> WeaponClass; // by weapon index
	TArray<FString> WeaponId;                               // by weapon index
	ContentionAudio::FMissingSets Missing;
	TArray<FPending> Pending;
	TArray<FVoice> Voices;
	TMap<FString, FLoop> Loops;
	struct FVolleyEntry
	{
		ContentionAudio::FVolleyShot Shot;
	};
	TArray<FVolleyEntry> VolleyPending;
	ContentionAudio::FBirdState Birds;
	TArray<float> ShotTimes;   // every Shot in the world, last battle_bed.window_s (9)
	TArray<float> ImpactTimes; // every Impact
	TArray<float> BedShare;    // eased share per bed
	TArray<float> BedTarget;
	float NextBedSample = 0.f;
	TSet<uint32> IncomingPlayed; // round ids
	TSet<uint32> KnownClouds;
	struct FSpeedSample
	{
		float Time = 0.f;
		float Speed = 0.f;
	};
	TMap<uint32, TArray<FSpeedSample>> SpeedHistory; // vehicle soldier -> recent speeds (8: the load window)
	FVector Focus = FVector::ZeroVector;
	FVector2f Focus2 = FVector2f::ZeroVector;
	float CameraHeightM = 90.f;
	FRotator ListenerRotation = FRotator::ZeroRotator;
	bool bReady = false;
	// Tallies for the summary line.
	int32 NumScheduled = 0, NumStarted = 0, NumSilent = 0, NumDroppedFrame = 0, NumDroppedFull = 0, NumReplaced = 0,
		NumInaudible = 0, NumVolleys = 0, NumVolleyShots = 0, NumCracks = 0, NumIncoming = 0, PeakVoices = 0, PeakLoops = 0;
	int32 PeakByCategory[ContentionAudio::CategoryCount] = {};
	int32 StartedByCategory[ContentionAudio::CategoryCount] = {};
};
