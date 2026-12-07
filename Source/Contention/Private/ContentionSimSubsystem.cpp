#include "ContentionSimSubsystem.h"

#include "Contention.h"
#include "ContentionBattleView.h"
#include "ContentionMapView.h"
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
		FString MapId = DefaultMap;
		FString ScenarioName = DefaultScenario;
		FParse::Value(FCommandLine::Get(), TEXT("ContentionMap="), MapId);
		FParse::Value(FCommandLine::Get(), TEXT("ContentionScenario="), ScenarioName);
		StartAndShowBattle(InWorld, MapId, ScenarioName);
	}
}

void UContentionSimSubsystem::StartAndShowBattle(UWorld& InWorld, const FString& MapId, const FString& ScenarioName)
{
	// On failure the old battle (if any) keeps running and keeps its views.
	if (!StartBattle(MapId, ScenarioName))
	{
		return;
	}
	if (Map.IsValid())
	{
		MapView = InWorld.SpawnActor<AContentionMapView>(); // before the soldiers: they stand on its ground
	}
	View = InWorld.SpawnActor<AContentionBattleView>();
}

AContentionBattleView* UContentionSimSubsystem::GetBattleView() const
{
	return View.Get();
}

bool UContentionSimSubsystem::StartBattle(const FString& MapId, const FString& ScenarioName)
{
	// Both names become path segments: letters, digits, '_' and '-' only, so a console argument cannot leave data/.
	auto IsName = [](const FString& Name) {
		if (Name.IsEmpty() || Name.Len() > 64)
		{
			return false;
		}
		for (TCHAR C : Name)
		{
			if (!FChar::IsAlnum(C) && C != TEXT('_') && C != TEXT('-'))
			{
				return false;
			}
		}
		return true;
	};
	if (!IsName(MapId) || !IsName(ScenarioName)) // both, always: ScenarioName is unused on the plain
	{
		UE_LOG(LogContention, Error, TEXT("Battle: bad map or scenario name '%s' / '%s' (letters, digits, _ and - only)"),
			*MapId, *ScenarioName);
		return false;
	}
	const bool bPlain = MapId == PlainMap;
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	auto Loaded = MakeUnique<simcore::DataLoadResult>(simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir)));
	auto LogErrors = [](const TCHAR* What, const std::vector<std::string>& Errors) {
		for (const std::string& Error : Errors)
		{
			UE_LOG(LogContention, Error, TEXT("%s: %hs"), What, Error.c_str());
		}
	};
	if (!Loaded->ok())
	{
		LogErrors(TEXT("Data"), Loaded->errors);
		return false;
	}
	TUniquePtr<simcore::LoadedMap> NewMap;
	TUniquePtr<simcore::LoadedScenario> NewScenario;
	if (!bPlain)
	{
		const FString MapDir = FPaths::Combine(DataDir, TEXT("maps"), MapId);
		simcore::MapLoadResult MapResult =
			simcore::loadMapFile(TCHAR_TO_UTF8(*FPaths::Combine(MapDir, TEXT("map.json"))), Loaded->tables.terrain);
		if (!MapResult.ok())
		{
			LogErrors(TEXT("Map"), MapResult.errors);
			return false;
		}
		const FString ScenarioFile = FPaths::Combine(MapDir, FString::Printf(TEXT("scenario_%s.json"), *ScenarioName));
		simcore::ScenarioLoadResult ScenarioResult = simcore::loadScenarioFile(TCHAR_TO_UTF8(*ScenarioFile), Loaded->tables);
		if (!ScenarioResult.ok())
		{
			LogErrors(TEXT("Scenario"), ScenarioResult.errors);
			return false;
		}
		NewMap = MakeUnique<simcore::LoadedMap>(MoveTemp(*MapResult.map));
		NewScenario = MakeUnique<simcore::LoadedScenario>(MoveTemp(*ScenarioResult.scenario));
	}
	// Build the new world against the new tables and grid (heap-owned, so the pointers survive the moves below); only
	// replace the running battle once it is ready.
	auto NewSim = MakeUnique<simcore::World>(simcore::WorldConfig{
		.seed = 1, .data = &Loaded->tables, .grid = NewMap.IsValid() ? &NewMap->grid : nullptr});
	if (NewScenario.IsValid())
	{
		simcore::submitScenario(*NewSim, *NewScenario);
	}
	else if (!simcore::submitDemoSkirmish(*NewSim, Loaded->tables))
	{
		UE_LOG(LogContention, Error, TEXT("Demo skirmish: a unit it needs is missing from data/units.csv"));
		return false;
	}
	// The views read the old world, tables and grid: destroy them before any of that goes (StartAndShowBattle spawns
	// new ones). Then the old world, which points into the old tables and grid, before them.
	if (View.IsValid())
	{
		View->Destroy();
	}
	if (MapView.IsValid())
	{
		MapView->Destroy();
	}
	View.Reset();
	MapView.Reset();
	Sim.Reset();
	Data = MoveTemp(Loaded);
	Map = MoveTemp(NewMap);
	Scenario = MoveTemp(NewScenario);
	Sim = MoveTemp(NewSim);
	Accumulator = 0.0;
	PrevPositions.Reset();
	PendingEvents.Reset();
	LastShotAt.Reset();
	StepTiming.Reset();
	++BattleSerial;
	if (Map.IsValid())
	{
		// Same line as simcli prints, so the two can be compared.
		UE_LOG(LogContention, Display, TEXT("map %hs cells %u grid hash %016llx"), Map->id.c_str(), Map->grid.width(),
			static_cast<unsigned long long>(Map->grid.contentHash()));
	}
	UE_LOG(LogContention, Display, TEXT("Battle started on %s%s%s (seed 1, data hash %016llx)"), *MapId,
		bPlain ? TEXT("") : TEXT(", scenario "), bPlain ? TEXT("") : *ScenarioName,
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
		const simcore::Tick Stepped = Sim->tick() - 1; // the events belong to the tick just run
		const uint32 Soldiers = static_cast<uint32>(Sim->soldierCount()); // after the step: it may have spawned some
		while (LastShotAt.Num() < static_cast<int32>(Soldiers))
		{
			LastShotAt.Add(simcore::kNeverTick); // soldiers spawned since: never shot at
		}
		for (const simcore::CombatEvent& E : Sim->events())
		{
			if (E.type == simcore::CombatEventType::Shot && E.target < Soldiers)
			{
				LastShotAt[E.target] = Stepped;
			}
		}
		Accumulator -= TickSeconds;
		++Steps;
	}
	if (Accumulator >= TickSeconds)
	{
		// Hit the step cap: drop the whole ticks we couldn't run (fall behind rather than freeze), but keep
		// the fraction so interpolation doesn't snap.
		Accumulator = FMath::Fmod(Accumulator, TickSeconds);
	}
	// Log the hash at fixed points so a run can be checked against simcli with the same map and scenario (or --demo 1).
	const simcore::Tick T = Sim->tick();
	if (Steps > 0 && (T == 1200 || T == 2400))
	{
		UE_LOG(LogContention, Display, TEXT("Battle tick %u hash %016llx"), T,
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

simcore::Tick UContentionSimSubsystem::GetLastShotAtTick(uint32 Soldier) const
{
	return LastShotAt.IsValidIndex(static_cast<int32>(Soldier)) ? LastShotAt[Soldier] : simcore::kNeverTick;
}

TArray<simcore::CombatEvent> UContentionSimSubsystem::ConsumeEvents()
{
	TArray<simcore::CombatEvent> Out = MoveTemp(PendingEvents);
	PendingEvents.Reset();
	return Out;
}

namespace
{
// Contention.Battle [map] [scenario]: start a battle in the current game world and show it.
FAutoConsoleCommandWithWorldAndArgs BattleCommand(TEXT("Contention.Battle"),
	TEXT("Contention.Battle [map] [scenario]: start a battle in this game world (default greybox_01 demo; map `plain` "
		 "is the open-plain demo skirmish) and spawn its views."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		UContentionSimSubsystem* Subsystem = World ? World->GetSubsystem<UContentionSimSubsystem>() : nullptr;
		if (!Subsystem)
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.Battle: run it in a game or PIE world"));
			return;
		}
		Subsystem->StartAndShowBattle(*World, Args.IsValidIndex(0) ? Args[0] : UContentionSimSubsystem::DefaultMap,
			Args.IsValidIndex(1) ? Args[1] : UContentionSimSubsystem::DefaultScenario);
	}));
} // namespace
