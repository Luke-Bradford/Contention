#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "ContentionDestructionFx.h"
#include "ContentionMapView.h"

#include "ContentionDestructionFxComponent.generated.h"

class AContentionBattleView;
class UContentionSimSubsystem;
class UContentionVfxComponent;
class UDecalComponent;
class UStaticMeshComponent;
namespace simcore
{
struct CombatEvent;
}

// The cosmetic layer of destruction (#616, docs/design/destruction.md 11 and 16): dust at every swap, Chaos debris (capped,
// frozen after a few seconds), bullet chips at the struck cell, fire on burning props, scorch and hole pieces on building
// sections, and foliage shake. Everything is spawned from a sim event of one step (Present) and never the other way (CLAUDE.md
// rule 3); the caps and the section arithmetic are ContentionDestructionFx (pure, tested). Cosmetic jobs wait in a queue and run
// `swaps_per_frame` at a time; the rule swaps themselves (props, cells, building states) are AContentionMapView's, drawn the
// frame the state changes, and this component never delays them.
UCLASS()
class CONTENTION_API UContentionDestructionFxComponent : public USceneComponent
{
	GENERATED_BODY()

public:
	UContentionDestructionFxComponent();

	// Loads vfx.json -> destruction and finds what it draws with. False (logged) when the sim is not running.
	bool Init(UContentionSimSubsystem* InSubsystem, UContentionVfxComponent* InVfx);
	// One frame's events, in order.
	void Present(TConstArrayView<simcore::CombatEvent> Events, float Now);
	// Runs this frame's queued jobs, freezes old debris, shakes the foliage.
	void Render(float Now, float DeltaSeconds);
	// "dust N, debris ..." for the -ContentionSeconds summary line.
	FString Summary() const;

private:
	enum class EJob : uint8 { Dust, Debris, Fire, Chip, SectionMark, FaceHoled };
	struct FJob
	{
		EJob Kind = EJob::Dust;
		FVector At = FVector::ZeroVector; // world, cm
		FVector Dir = FVector::ForwardVector; // Chip: from the shooter into the wall
		FVector2f AtM = FVector2f::ZeroVector;
		float RadiusM = 1.f;
		int32 A = 0, B = 0; // Debris: count and kind; FaceHoled: building and face
		uint32 Seed = 0;
	};
	struct FBody
	{
		TWeakObjectPtr<UStaticMeshComponent> Component;
		float Born = 0.f;
	};

	void Queue(const FJob& Job);
	void Run(const FJob& Job, float Now);
	void SpawnDebris(const FJob& Job, float Now);
	void FreezeDebris(float Now);
	FVector WorldAt(FVector2f AtM, float AboveCm) const;
	int32 WeaponPoints(uint32 Weapon, int32 Class) const;

	UPROPERTY() TObjectPtr<UContentionSimSubsystem> Subsystem;
	UPROPERTY() TObjectPtr<UContentionVfxComponent> Vfx;
	ContentionDestructionFx::FConfig Config;
	ContentionDestructionFx::TSwapQueue<FJob> Jobs;
	ContentionDestructionFx::TCapped<TWeakObjectPtr<UDecalComponent>> Chips;
	TArray<FBody> LiveBodies;                                          // simulating
	ContentionDestructionFx::TCapped<TWeakObjectPtr<UStaticMeshComponent>> FrozenBodies; // static now
	TArray<float> FireEnds;                                            // game seconds each full fire ends
	TArray<AContentionMapView::FShakeSource> Shakes;
	TArray<TStaticArray<int32, 11>> Matrix;                            // by weapon index: points per destruction class
	UPROPERTY() TMap<FString, TObjectPtr<UMaterialInterface>> DebrisMaterials;
	bool bReady = false;
	// Tallies for the summary line.
	int32 NumDust = 0, NumDebrisSpawned = 0, NumDebrisSprites = 0, NumChips = 0, NumSectionMarks = 0, NumFaceHoles = 0, NumFires = 0,
		  NumShakes = 0, NumBuildingHits = 0, NumSectionEvents = 0, PeakQueued = 0, PeakShaken = 0, PeakLiveBodies = 0, NumJobsRun = 0, MaxJobsInFrame = 0;
};
