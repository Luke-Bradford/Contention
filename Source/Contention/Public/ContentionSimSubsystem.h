#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "ContentionOverlay.h"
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
	// The gameplay grid the sim runs on (WorldConfig::grid), for overlays that must see what the sim sees. Null: the
	// demo battle runs on simcore's endless open plain until the map loader (#90) feeds a grid; when it does, this
	// must return that same grid.
	const simcore::GameplayGrid* GetGrid() const { return nullptr; }
	// Real time spent in simcore::World::step() (milliseconds, last second of ticks). Measured outside the sim;
	// never feeds back into it.
	const ContentionOverlay::FStepTiming& GetStepTiming() const { return StepTiming; }

	// Fraction of the way from the previous sim tick to the current one, for interpolation.
	float GetAlpha() const;
	// Soldier position at the previous tick (metres, sim space). Same indexing as the sim.
	FVector2f GetPrevPosition(uint32 Soldier) const;

	// Combat events from every tick stepped since the last call, in order.
	TArray<simcore::CombatEvent> ConsumeEvents();

	// The view drawing the current battle, if any (the RTS camera follows it).
	AContentionBattleView* GetBattleView() const;

	// Counts battles started in this world; changes whenever squad and soldier indices start meaning something else
	// (a selection made in an older battle must be dropped).
	int32 GetBattleSerial() const { return BattleSerial; }

	// The only way the player changes the sim (#11, ADR-0003): queue an order to run DelayTicks (>= 1) after the
	// sim's current tick, so it always lands on a future tick and is recorded in the replay. Overwrites Cmd.tick.
	// Returns the tick it will run on, or 0 (and queues nothing) if no battle is running or DelayTicks < 1.
	simcore::Tick SubmitOrder(simcore::Command Cmd, int32 DelayTicks);

private:
	TUniquePtr<simcore::DataLoadResult> Data;
	TUniquePtr<simcore::World> Sim; // points into Data: reset it before Data changes
	TWeakObjectPtr<AContentionBattleView> View;
	double Accumulator = 0.0;
	int32 BattleSerial = 0;
	TArray<FVector2f> PrevPositions;
	TArray<simcore::CombatEvent> PendingEvents;
	ContentionOverlay::FStepTiming StepTiming{static_cast<int32>(simcore::kTicksPerSecond)};
};
