#include "ContentionSimSubsystem.h"

#include "Contention.h"
#include "ContentionBattleView.h"
#include "Engine/World.h"
#include "HAL/PlatformTime.h"
#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "simcore/scenario.h"

namespace
{
// Never run more than this many sim ticks in one frame: after a long hitch the sim falls behind
// real time instead of freezing the game trying to catch up.
constexpr int32 MaxStepsPerFrame = 10;
constexpr double TickSeconds = static_cast<double>(simcore::kTickSeconds);
} // namespace

bool UContentionSimSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && (World->WorldType == EWorldType::Game || World->WorldType == EWorldType::PIE);
}

void UContentionSimSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	if (FParse::Param(FCommandLine::Get(), TEXT("ContentionBattle")))
	{
		StartAndShowDemoBattle(InWorld);
	}
}

void UContentionSimSubsystem::StartAndShowDemoBattle(UWorld& InWorld)
{
	// On failure the old battle (if any) keeps running and keeps its view.
	if (!StartDemoBattle())
	{
		return;
	}
	if (View.IsValid())
	{
		View->Destroy(); // its soldier views index the old world
	}
	View = InWorld.SpawnActor<AContentionBattleView>();
}

AContentionBattleView* UContentionSimSubsystem::GetBattleView() const
{
	return View.Get();
}

bool UContentionSimSubsystem::StartDemoBattle()
{
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	auto Loaded = MakeUnique<simcore::DataLoadResult>(simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir)));
	if (!Loaded->ok())
	{
		for (const std::string& Error : Loaded->errors)
		{
			UE_LOG(LogContention, Error, TEXT("Data: %hs"), Error.c_str());
		}
		return false;
	}
	// Build the new world against the new tables (heap-owned by Loaded, so the pointer survives the move
	// below); only replace the running battle once it is ready.
	auto NewSim = MakeUnique<simcore::World>(simcore::WorldConfig{.seed = 1, .data = &Loaded->tables});
	if (!simcore::submitDemoSkirmish(*NewSim, Loaded->tables))
	{
		UE_LOG(LogContention, Error, TEXT("Demo skirmish: a unit it needs is missing from data/units.csv"));
		return false;
	}
	Sim.Reset(); // the old world points into the old tables: drop it before them
	Data = MoveTemp(Loaded);
	Sim = MoveTemp(NewSim);
	Accumulator = 0.0;
	PrevPositions.Reset();
	PendingEvents.Reset();
	StepTiming.Reset();
	++BattleSerial;
	UE_LOG(LogContention, Display, TEXT("Demo battle started (seed 1, data hash %016llx)"),
		static_cast<unsigned long long>(Sim->replay().dataHash));
	return true;
}

simcore::Tick UContentionSimSubsystem::SubmitOrder(simcore::Command Cmd, int32 DelayTicks)
{
	if (!Sim.IsValid() || DelayTicks < 1)
	{
		return 0;
	}
	// tick() is the next tick step() will run; commands for it run at the start of that step. +DelayTicks >= 1 keeps
	// the order clear of the tick in flight.
	Cmd.tick = Sim->tick() + static_cast<simcore::Tick>(DelayTicks);
	Sim->submit(Cmd);
	return Cmd.tick;
}

void UContentionSimSubsystem::Tick(float DeltaTime)
{
	if (!Sim.IsValid())
	{
		return;
	}
	Accumulator += DeltaTime;
	int32 Steps = 0;
	while (Accumulator >= TickSeconds && Steps < MaxStepsPerFrame)
	{
		const uint32 Count = static_cast<uint32>(Sim->soldierCount());
		PrevPositions.SetNum(Count);
		for (uint32 I = 0; I < Count; ++I)
		{
			const simcore::Vec2 P = Sim->soldierPosition(I);
			PrevPositions[I] = FVector2f(P.x, P.y);
		}
		const double StepStart = FPlatformTime::Seconds();
		Sim->step();
		StepTiming.Add((FPlatformTime::Seconds() - StepStart) * 1000.0);
		PendingEvents.Append(Sim->events().data(), static_cast<int32>(Sim->events().size()));
		Accumulator -= TickSeconds;
		++Steps;
	}
	if (Accumulator >= TickSeconds)
	{
		// Hit the step cap: drop the whole ticks we couldn't run (fall behind rather than freeze), but keep
		// the fraction so interpolation doesn't snap.
		Accumulator = FMath::Fmod(Accumulator, TickSeconds);
	}
	// Log the hash at fixed points so a run can be checked against `simcli --demo 1 --ticks N`.
	const simcore::Tick T = Sim->tick();
	if (Steps > 0 && (T == 1200 || T == 2400))
	{
		UE_LOG(LogContention, Display, TEXT("Demo battle tick %u hash %016llx"), T,
			static_cast<unsigned long long>(Sim->stateHash()));
	}
}

TStatId UContentionSimSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UContentionSimSubsystem, STATGROUP_Tickables);
}

float UContentionSimSubsystem::GetAlpha() const
{
	return static_cast<float>(FMath::Clamp(Accumulator / TickSeconds, 0.0, 1.0));
}

FVector2f UContentionSimSubsystem::GetPrevPosition(uint32 Soldier) const
{
	if (PrevPositions.IsValidIndex(static_cast<int32>(Soldier)))
	{
		return PrevPositions[Soldier];
	}
	const simcore::Vec2 P = Sim->soldierPosition(Soldier);
	return FVector2f(P.x, P.y);
}

TArray<simcore::CombatEvent> UContentionSimSubsystem::ConsumeEvents()
{
	TArray<simcore::CombatEvent> Out = MoveTemp(PendingEvents);
	PendingEvents.Reset();
	return Out;
}

namespace
{
// Contention.Battle: start the demo skirmish in the current game world and show it.
FAutoConsoleCommandWithWorld BattleCommand(TEXT("Contention.Battle"),
	TEXT("Start simcore's demo skirmish in this game world and spawn the battle view."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		UContentionSimSubsystem* Subsystem = World ? World->GetSubsystem<UContentionSimSubsystem>() : nullptr;
		if (!Subsystem)
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.Battle: run it in a game or PIE world"));
			return;
		}
		Subsystem->StartAndShowDemoBattle(*World);
	}));
} // namespace
