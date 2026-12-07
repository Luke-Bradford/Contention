#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Templates/UniquePtr.h"
#include "simcore/data.h"
#include "simcore/world.h"

#include "ContentionSimSubsystem.generated.h"

class AContentionBattleView;

// Owns the authoritative simcore::World for a game world and steps it at the sim's fixed rate
// (20 Hz) on an accumulator, independent of frame rate (ADR-0002, ADR-0005). Presentation reads
// positions and events from here; it never writes to the sim (CLAUDE.md rule 3).
//
// Start a battle with the console command `Contention.Battle`, or launch the game with
// -ContentionBattle to start the demo skirmish on BeginPlay.
UCLASS()
class CONTENTION_API UContentionSimSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	// Loads data/ and starts simcore's mirrored demo skirmish (simcore::submitDemoSkirmish), seed 1.
	// Returns false and logs why if the data does not load.
	bool StartDemoBattle();
	// StartDemoBattle, then replace any battle view in this world with a fresh one.
	void StartAndShowDemoBattle(UWorld& World);

	bool IsRunning() const { return Sim.IsValid(); }
	const simcore::World* GetSim() const { return Sim.Get(); }
	const simcore::DataTables* GetData() const { return Data.IsValid() ? &Data->tables : nullptr; }

	// Fraction of the way from the previous sim tick to the current one, for interpolation.
	float GetAlpha() const;
	// Soldier position at the previous tick (metres, sim space). Same indexing as the sim.
	FVector2f GetPrevPosition(uint32 Soldier) const;

	// Combat events from every tick stepped since the last call, in order.
	TArray<simcore::CombatEvent> ConsumeEvents();

	// The view drawing the current battle, if any (the RTS camera follows it).
	AContentionBattleView* GetBattleView() const;

private:
	TUniquePtr<simcore::DataLoadResult> Data;
	TUniquePtr<simcore::World> Sim; // points into Data: reset it before Data changes
	TWeakObjectPtr<AContentionBattleView> View;
	double Accumulator = 0.0;
	TArray<FVector2f> PrevPositions;
	TArray<simcore::CombatEvent> PendingEvents;
};
