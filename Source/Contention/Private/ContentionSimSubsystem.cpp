#include "ContentionSimSubsystem.h"

#include "Contention.h"
#include "ContentionAi.h"
#include "ContentionArcs.h"
#include "ContentionBattleView.h"
#include "ContentionCrossingHud.h"
#include "ContentionHudSettings.h"
#include "ContentionMapView.h"
#include "ContentionOrderSettings.h"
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
// simcore::VehicleOutcome by value, as combat_rules.json names them (log lines only).
constexpr const TCHAR* VehicleOutcomeNames[simcore::kVehicleOutcomeCount] = {
	TEXT("no_effect"), TEXT("shaken"), TEXT("mobility"), TEXT("firepower"), TEXT("knocked_out"), TEXT("brewed_up")};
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

const simcore::GameplayGrid* UContentionSimSubsystem::GetLiveGrid() const
{
	return Sim.IsValid() ? Sim->grid() : nullptr;
}

const simcore::WeatherConfig* UContentionSimSubsystem::GetWeather() const
{
	if (WeatherOverride.IsValid())
	{
		return WeatherOverride.Get();
	}
	return Scenario.IsValid() && Scenario->weather ? &*Scenario->weather : nullptr;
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
	const bool bLookDev = MapId == LookDevMap;
	const bool bPlain = bLookDev || MapId == PlainMap; // neither has a map file or a scenario file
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
	// -ContentionAdvanceTo=X,Y: the scripted advance of simcli --advance-to (#131), for watching a capture unattended.
	TOptional<simcore::MapPoint> Advance;
	FString AdvanceArg;
	if (!bPlain && NewMap.IsValid() && FParse::Value(FCommandLine::Get(), TEXT("ContentionAdvanceTo="), AdvanceArg, false)) // keep the comma
	{
		const std::optional<simcore::MapPoint> Parsed =
			simcore::parseMapPointArg(TCHAR_TO_UTF8(*AdvanceArg), NewMap->sizeM);
		if (!Parsed)
		{
			UE_LOG(LogContention, Error, TEXT("-ContentionAdvanceTo=%s: want X,Y in whole metres on the %u m map"),
				*AdvanceArg, NewMap->sizeM);
			return false;
		}
		Advance = *Parsed;
	}
	// Build the new world against the new tables, grid and victory block (heap-owned, so the pointers survive the
	// moves below); only replace the running battle once it is ready.
	const simcore::VictoryConfig* Victory =
		NewScenario.IsValid() && NewScenario->victory ? &*NewScenario->victory : nullptr;
	// -ContentionSeed=N: the world's seed (default 1), so a recorded shot names its run (the demo video's shot list, #893).
	uint64 Seed = 1;
	FString SeedArg;
	if (FParse::Value(FCommandLine::Get(), TEXT("ContentionSeed="), SeedArg))
	{
		// Digits only, at most 18 of them: the parser alone would take a sign, or `5abc` as 5.
		bool bDigits = !SeedArg.IsEmpty() && SeedArg.Len() <= 18;
		for (int32 I = 0; bDigits && I < SeedArg.Len(); ++I)
		{
			bDigits = FChar::IsDigit(SeedArg[I]);
		}
		if (!bDigits || !LexTryParseString(Seed, *SeedArg))
		{
			UE_LOG(LogContention, Error, TEXT("-ContentionSeed=%s: want a whole number of 1 to 18 digits (0 or more)"), *SeedArg);
			return false;
		}
	}
	// The weather schedule (#940, weather.md 3.3 and 7.5), as simcli passes it: the scenario's `weather` block, or with
	// -ContentionWeather=<preset> the schedule {"start": preset} in its place (on any map, the look-dev plain too). An
	// unknown preset fails the start, as simcli --weather exits 2. Heap owned, so the pointer survives the moves below.
	TUniquePtr<simcore::WeatherConfig> NewWeather;
	FString WeatherArg;
	if (FParse::Value(FCommandLine::Get(), TEXT("ContentionWeather="), WeatherArg))
	{
		std::optional<simcore::WeatherConfig> Parsed;
		if (Loaded->tables.combat && IsName(WeatherArg))
		{
			Parsed = simcore::weatherFromPreset(Loaded->tables.combat->weather, TCHAR_TO_UTF8(*WeatherArg));
		}
		if (!Parsed)
		{
			UE_LOG(LogContention, Error, TEXT("-ContentionWeather=%s: want a combat_rules.json weather.presets key"), *WeatherArg);
			return false;
		}
		NewWeather = MakeUnique<simcore::WeatherConfig>(MoveTemp(*Parsed));
	}
	const simcore::WeatherConfig* Weather = NewWeather.IsValid() ? NewWeather.Get()
		: NewScenario.IsValid() && NewScenario->weather ? &*NewScenario->weather
														: nullptr;
	auto NewSim = MakeUnique<simcore::World>(simcore::WorldConfig{.seed = Seed,
		.data = &Loaded->tables,
		.grid = NewMap.IsValid() ? &NewMap->grid : nullptr,
		.victory = Victory,
		// The crossing objective (#1257, crossing.md 4), as simcli passes it: without this a crossing scenario plays as a
		// sandbox (its wounded still spawn, but nothing is treated, lost or won). Heap owned by NewScenario, so the
		// pointer survives the move below.
		.crossing = NewScenario.IsValid() && NewScenario->crossing ? &*NewScenario->crossing : nullptr,
		// Without this the game ran the slice with no weather while simcli --scenario slice ran its lifting fog (#940).
		.weather = Weather,
		// The scenario's sides, as simcli passes them (#234): each side's start zone feeds taking-cover's guess of where
		// the enemy is (formations.md 11.3 rule 3) and is hashed, so a scenario run matches `simcli --scenario`. Heap
		// owned by NewScenario, so the pointer survives the move below; null on --demo and look-dev (no zones).
		.sides = NewScenario.IsValid() ? &NewScenario->sides : nullptr,
		// The map's buildings, as simcli passes them: without this the world has none, so nothing garrisons and no
		// building takes damage (#297); the grid already has their cells either way.
		.buildings = NewMap.IsValid() ? &NewMap->buildings : nullptr,
		// The map's polygon props (#612, #651): without this propCount() is 0, so map cars, sheds, piles and bales
		// take no damage and #628's per-state car bodies never change in a battle.
		.props = NewMap.IsValid() ? &NewMap->props : nullptr,
		// The map's lone trees (#641, #617): without this the world has none and the dressing's trees take no damage.
		.trees = NewMap.IsValid() ? &NewMap->trees : nullptr});
	if (NewScenario.IsValid())
	{
		simcore::submitScenario(*NewSim, *NewScenario);
		if (Advance)
		{
			simcore::submitScenarioAdvance(*NewSim, *NewScenario, *Advance);
		}
	}
	else if (bLookDev)
	{
		// No forces: an empty world, so the battle view runs (data tables, Contention.LookDev lineup, -ContentionAt,
		// -ContentionSeconds) with nothing to fight. Forces can still be staged with Contention.Order spawn.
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
	WeatherOverride = MoveTemp(NewWeather);
	Sim = MoveTemp(NewSim);
	StartCommanders();
	Accumulator = 0.0;
	PrevPositions.Reset();
	PendingEvents.Reset();
	PendingShooterSeen.Reset();
	PendingEventTicks.Reset();
	PendingMatchEvents.Reset();
	PendingCollapseNews.Reset();
	PendingGarrisonNews.Reset();
	PendingFireNews.Reset();
	PendingToastNews.Reset();
	ToastNews.Reset();
	OrderDrops.Reset();
	BrokenExits.Reset();
	LoggedBoundPhase.Reset(); // squad indices are the new battle's
	LoggedSetUp.Reset();
	PointsCaptured = 0;
	PointsNeutralised = 0;
	for (uint32& Count : VehicleOutcomes)
	{
		Count = 0;
	}
	CrewBailOuts = 0;
	CrewMenOut = 0;
	LastShotAt.Reset();
	Fog.Reset();
	StepTiming.Reset();
	Looks.Reset(); // a new battle's soldier indices are other men (#862)
	BattleMap = MapId;
	BattleScenario = ScenarioName;
	++BattleSerial;
	if (Map.IsValid())
	{
		// Same line as simcli prints, so the two can be compared.
		UE_LOG(LogContention, Display, TEXT("map %hs cells %u grid hash %016llx"), Map->id.c_str(), Map->grid.width(),
			static_cast<unsigned long long>(Map->grid.contentHash()));
	}
	if (Weather)
	{
		// Same line as simcli prints for a run with a schedule.
		UE_LOG(LogContention, Display, TEXT("weather start %hs changes %d"), Weather->start.c_str(),
			static_cast<int32>(Weather->changes.size()));
	}
	UE_LOG(LogContention, Display, TEXT("Battle started on %s%s%s (seed 1, data hash %016llx)%s%s"), *MapId,
		bPlain ? TEXT("") : TEXT(", scenario "), bPlain ? TEXT("") : *ScenarioName,
		static_cast<unsigned long long>(Sim->replay().dataHash), Victory ? TEXT(", victory: control") : Sim->crossing() ? TEXT(", crossing") : TEXT(""),
		Advance ? *FString::Printf(TEXT(", advance to %lld,%lld"), static_cast<long long>(Advance->x),
					  static_cast<long long>(Advance->y))
				: TEXT(""));
	return true;
}

void UContentionSimSubsystem::StartCommanders()
{
	Commanders.clear(); // also drops the old battle's, whatever this one turns out to be
	const ContentionAi::FSwitches Switches = ContentionAi::ParseSwitches(FCommandLine::Get());
	if (!Switches.Error.IsEmpty())
	{
		UE_LOG(LogContention, Warning, TEXT("AI: -ContentionAI=: %s (ignored)"), *Switches.Error);
	}
	if (Sim->crossing())
	{
		// #1257 (crossing.md 3): nothing starts a commander for a crossing, as simcli refuses --ai there.
		if (Switches.bExplicit)
		{
			UE_LOG(LogContention, Warning, TEXT("AI: -ContentionAI=: a crossing scenario runs no commander (ignored)"));
		}
		return;
	}
	const simcore::VictoryConfig* Victory = Sim->victory();
	const TArray<simcore::PlayerId> Players = ContentionAi::ChoosePlayers(Switches, Victory != nullptr,
		Victory ? Victory->sideA : 0, Victory ? Victory->sideB : 0, GetLocalPlayer());
	if (Players.IsEmpty())
	{
		return;
	}
	const simcore::AiRules* Rules = Data.IsValid() && Data->tables.combat ? &Data->tables.combat->ai : nullptr;
	const simcore::AiLevel* Level = Rules ? Rules->level(TCHAR_TO_UTF8(*Switches.Level)) : nullptr;
	FString LevelName = Switches.Level;
	if (Rules && !Level && !Switches.Level.IsEmpty())
	{
		UE_LOG(LogContention, Warning, TEXT("AI: no level '%s' in combat_rules.json ai.levels: using '%hs'"), *Switches.Level,
			Rules->defaultLevel.c_str());
		Level = Rules->level();
		LevelName.Reset();
	}
	if (!Level)
	{
		UE_LOG(LogContention, Warning, TEXT("AI: combat_rules.json has no ai level: no commander"));
		return;
	}
	if (LevelName.IsEmpty())
	{
		LevelName = UTF8_TO_TCHAR(Rules->defaultLevel.c_str());
	}
	for (simcore::PlayerId P : Players) // ascending, the order the commanders run in
	{
		Commanders.emplace_back(P, *Level, Sim->replay().seed); // the match seed (opponent-ai.md 2)
		UE_LOG(LogContention, Display, TEXT("AI: player %u is a commander (level %s)"), static_cast<uint32>(P), *LevelName);
	}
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
	if (!Sim.IsValid() || IsMatchOver())
	{
		return; // scenarios.md 7: once the outcome is set the presentation stops play
	}
	Accumulator += DeltaTime;
	int32 Steps = 0;
	while (Accumulator >= TickSeconds && Steps < MaxStepsPerFrame && !IsMatchOver())
	{
		const uint32 Count = static_cast<uint32>(Sim->soldierCount());
		PrevPositions.SetNum(Count);
		for (uint32 I = 0; I < Count; ++I)
		{
			const simcore::Vec2 P = Sim->soldierPosition(I);
			PrevPositions[I] = FVector2f(P.x, P.y);
		}
		const simcore::PlayerId Local = GetLocalPlayer();
		Fog.BeforeStep(*Sim, Local); // outside the timed step: presentation memory, not sim cost
		TArray<uint8> OwnGarrisonBefore;
		OwnGarrisonBefore.SetNumZeroed(static_cast<int32>(Sim->buildingCount()));
		if (OwnGarrisonBefore.Num() > 0)
		{
			for (uint32 I = 0; I < Count; ++I) // one pass over the men: each building holds one side (buildings.md 5.2)
			{
				const std::optional<simcore::SoldierSlot> Slot = Sim->soldierSlot(I);
				if (Slot && Slot->building < Sim->buildingCount() && Sim->soldierOwner(I) == Local)
				{
					OwnGarrisonBefore[static_cast<int32>(Slot->building)] = 1;
				}
			}
		}
		// building-fire.md 12: the own squads holding a building before the step, for the "driven out by fire" toast.
		TArray<ContentionBuildingFire::FHeld> HeldBefore;
		for (uint32 Q = 0; Q < Sim->squads().size(); ++Q)
		{
			const simcore::Squad& S = Sim->squads()[Q];
			if (S.owner == Local && S.garrisonBuilding != simcore::kNoBuilding
				&& (S.garrisonState == simcore::GarrisonState::Entering || S.garrisonState == simcore::GarrisonState::Garrisoned))
			{
				HeldBefore.Add({Q, S.garrisonBuilding});
			}
		}
		// opponent-ai.md 2: the player's orders are in (SubmitOrder), then each commander in ascending player id, then the step.
		for (simcore::Commander& Commander : Commanders)
		{
			Commander.update(*Sim);
		}
		const double StepStart = FPlatformTime::Seconds();
		Sim->step();
		StepTiming.Add((FPlatformTime::Seconds() - StepStart) * 1000.0);
		NoteBrokenExits(Local);
		Fog.AfterStep(*Sim, Local, TConstArrayView<simcore::CombatEvent>(Sim->events().data(),
			static_cast<int32>(Sim->events().size())));
		PendingEvents.Append(Sim->events().data(), static_cast<int32>(Sim->events().size()));
		if (bFilmTap)
		{
			PendingFilmEvents.Append(Sim->events().data(), static_cast<int32>(Sim->events().size()));
		}
		for (const simcore::CombatEvent& E : Sim->events())
		{
			// Whether the local side saw this event's shooter during the step that fired it (hud.md 8.3), decided now:
			// the view may draw it a frame later, when the shooter is dead or out of sight.
			PendingShooterSeen.Add(E.shooter < Sim->soldierCount() && Fog.SeenDuringStep(*Sim, Local, E.shooter));
		}
		TakeCollapseNews(OwnGarrisonBefore);
		TakeFireNews(OwnGarrisonBefore, HeldBefore);
		const simcore::Tick Stepped = Sim->tick() - 1; // the events belong to the tick just run
		TakeToastNews(Local, Stepped);
		// A bound phase change is not an event: the run's log says when a squad starts and ends bounding (capture timing).
		LoggedBoundPhase.SetNumZeroed(static_cast<int32>(Sim->squads().size()));
		for (uint32 Q = 0; Q < Sim->squads().size(); ++Q)
		{
			const uint8 Phase = Sim->squadBoundPhase(Q);
			if (Phase != LoggedBoundPhase[Q])
			{
				UE_LOG(LogContention, Display, TEXT("Drill: squad %u bound phase %u (tick %u)"), Q, Phase, Stepped);
				LoggedBoundPhase[Q] = Phase;
			}
		}
		// Nor is a crew weapon's set-up cycle (arcs.md 5.2): logged when a team starts moving, packs up, sets up or is ready, so
		// a capture can time its shots on the halt and the set-up (#1030). None (not a listed team) is never logged.
		LoggedSetUp.SetNumZeroed(static_cast<int32>(Sim->squads().size()));
		for (uint32 Q = 0; Q < Sim->squads().size(); ++Q)
		{
			const simcore::SetUpState State = Sim->squadSetUp(Q).state;
			if (static_cast<uint8>(State) != LoggedSetUp[Q])
			{
				LoggedSetUp[Q] = static_cast<uint8>(State);
				UE_LOG(LogContention, Display, TEXT("Crew: squad %u %s (tick %u)"), Q, ContentionArcs::SetUpStateName(State), Stepped);
			}
		}
		while (PendingEventTicks.Num() < PendingEvents.Num())
		{
			PendingEventTicks.Add(Stepped);
		}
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
			switch (E.type)
			{
			case simcore::CombatEventType::PointCaptured:
				++PointsCaptured;
				AddMatchEvent(E);
				break;
			case simcore::CombatEventType::PointNeutralised:
				++PointsNeutralised;
				AddMatchEvent(E);
				break;
			case simcore::CombatEventType::MatchEnded:
				AddMatchEvent(E);
				LogMatchEnd();
				break;
			// Vehicle damage (#151, vehicles.md 8.5 and 8.6): to the HUD's feed, counted, and logged so a run's
			// events can be read from its log.
			case simcore::CombatEventType::VehicleDamaged:
				if (static_cast<size_t>(E.outcome) < simcore::kVehicleOutcomeCount && E.target < Sim->soldierCount())
				{
					++VehicleOutcomes[static_cast<size_t>(E.outcome)];
					const simcore::Vec2 At = Sim->soldierPosition(E.target);
					UE_LOG(LogContention, Display, TEXT("Vehicle damage: soldier %u (player %u) at (%.0f, %.0f) %s (tick %u)"),
						E.target, static_cast<uint32>(Sim->soldierOwner(E.target)), static_cast<double>(At.x),
						static_cast<double>(At.y), VehicleOutcomeNames[static_cast<size_t>(E.outcome)], Stepped);
				}
				AddMatchEvent(E);
				break;
			case simcore::CombatEventType::CrewBailed:
			{
				++CrewBailOuts;
				CrewMenOut += E.survived;
				const FString As =
					E.squad == simcore::kNoSquad ? FString(TEXT("no crew squad")) : FString::Printf(TEXT("squad %u"), E.squad);
				UE_LOG(LogContention, Display, TEXT("Crew bail-out: vehicle %u, %u out, %s (tick %u)"), E.target, E.survived,
					*As, Stepped);
				AddMatchEvent(E);
				break;
			}
			// Transport (transport.md 11): logged only (PassengersHit is not one of hud.md 9.2's toasts).
			case simcore::CombatEventType::Mounted:
				UE_LOG(LogContention, Display, TEXT("Transport: squad %u is aboard carrier %u (tick %u)"), E.squad,
					E.carrier, Stepped);
				break;
			case simcore::CombatEventType::Dismounted:
				UE_LOG(LogContention, Display, TEXT("Transport: squad %u is out of carrier %u (tick %u)"), E.squad,
					E.carrier, Stepped);
				break;
			case simcore::CombatEventType::PassengersHit:
				UE_LOG(LogContention, Display, TEXT("Transport: carrier %u lost with squad %u aboard: %u killed, %u got out"),
					E.carrier, E.squad, E.killed, E.survived);
				break;
			// Breaching (engineers.md 12, #450): the charge being set is logged; the blast's gap goes to the HUD's feed.
			case simcore::CombatEventType::ChargePlaced:
				UE_LOG(LogContention, Display, TEXT("Breach: squad %u set a charge on cell (%d, %d), blast on tick %u (tick %u)"),
					E.squad, E.cell.x, E.cell.y, E.blastTick, Stepped);
				break;
			case simcore::CombatEventType::Breached:
				UE_LOG(LogContention, Display, TEXT("Breach: squad %u opened a gap of %u cells at (%d, %d) (tick %u)"), E.squad,
					E.cells, E.cell.x, E.cell.y, Stepped);
				AddMatchEvent(E);
				break;
			// Garrisons (buildings.md 13): own squads all inside, and out after breaking, are toasts.
			case simcore::CombatEventType::GarrisonEntered:
			case simcore::CombatEventType::GarrisonExited:
			{
				const bool bEntered = E.type == simcore::CombatEventType::GarrisonEntered;
				const bool bOwn = E.squad < Sim->squads().size() && Sim->squads()[E.squad].owner == GetLocalPlayer();
				const bool bBroken = !bEntered && bOwn && (BrokenExits.Contains(E.squad) || Sim->squads()[E.squad].broken);
				BrokenExits.Remove(E.squad);
				UE_LOG(LogContention, Display, TEXT("Garrison: squad %u %s building %u%s (tick %u)"), E.squad,
					bEntered ? TEXT("is in") : TEXT("is out of"), E.building, bBroken ? TEXT(", broken") : TEXT(""), Stepped);
				if (ContentionBuildingHud::GarrisonIsNews(bOwn, bEntered, bBroken))
				{
					if (PendingGarrisonNews.Num() >= MaxPendingMatchEvents)
					{
						PendingGarrisonNews.RemoveAt(0); // bounded like the match events
					}
					PendingGarrisonNews.Add({E.squad, E.building, bEntered});
				}
				break;
			}
			// Building fire (building-fire.md 11, #1035): logged so a capture can time its shots on the stages; the HUD's toasts
			// come from TakeFireNews, the drawing from the sim's reads.
			case simcore::CombatEventType::BuildingFire:
				UE_LOG(LogContention, Display, TEXT("Fire: building %u stage %d%s (tick %u)"), E.building, E.fireStage,
					E.fireStage == 1 ? *FString::Printf(TEXT(", cause %d"), E.fireCause) : TEXT(""), Stepped);
				break;
			case simcore::CombatEventType::ContactHalt:
				// A squad on a careful move stopped by a sighting (orders.md 3); the #1030 captures time a support team's halt from it.
				UE_LOG(LogContention, Display, TEXT("Contact halt: squad %u (tick %u)"), E.squad, Stepped);
				break;
			// Drills (drills.md 8, #840): logged so a run's log says when a squad went to ground, which man was wounded and
			// who dragged whom; a throw the squad's own drill made goes to the HUD (the SCREEN glyph flashes, H-7).
			case simcore::CombatEventType::ContactReact:
				UE_LOG(LogContention, Display, TEXT("Drill: squad %u contact at (%.0f, %.0f) (tick %u)"), E.squad,
					static_cast<double>(E.at.x), static_cast<double>(E.at.y), Stepped);
				break;
			case simcore::CombatEventType::Wounded:
				UE_LOG(LogContention, Display, TEXT("Drill: soldier %u wounded (tick %u)"), E.target, Stepped);
				break;
			case simcore::CombatEventType::DragStarted:
			case simcore::CombatEventType::DragEnded:
				UE_LOG(LogContention, Display, TEXT("Drill: soldier %u %s soldier %u (tick %u)"), E.shooter,
					E.type == simcore::CombatEventType::DragStarted ? TEXT("drags")
						: E.survived != 0							  ? TEXT("got to cover with")
																	  : TEXT("dropped the drag of"),
					E.target, Stepped);
				break;
			// Re-aim (arcs.md 5.3, 10 H-5): a halted directed team turned to face a shooter outside its arc. Logged so a run
			// can time its capture of the icon flash; the HUD flashes the icon.
			case simcore::CombatEventType::ArcReaim:
				UE_LOG(LogContention, Display, TEXT("ArcReaim: squad %u turns to (%.0f, %.0f) (tick %u)"), E.squad,
					static_cast<double>(E.at.x), static_cast<double>(E.at.y), Stepped);
				AddMatchEvent(E);
				break;
			case simcore::CombatEventType::SmokeLaunched:
				if (E.drill)
				{
					UE_LOG(LogContention, Display, TEXT("Drill: squad %u screened its crossing at (%.0f, %.0f) (tick %u)"), E.squad,
						static_cast<double>(E.at.x), static_cast<double>(E.at.y), Stepped);
					AddMatchEvent(E);
				}
				break;
			// A refused order for an own squad (orders.md 1): the HUD flashes it at the leader (#123).
			case simcore::CombatEventType::OrderDropped:
				if (E.squad < Sim->squads().size() && Sim->squads()[E.squad].owner == GetLocalPlayer())
				{
					UE_LOG(LogContention, Display, TEXT("Orders: squad %u's order (type %d) was dropped (tick %u)"), E.squad,
						static_cast<int32>(E.order), Stepped);
					if (OrderDrops.Num() >= MaxPendingMatchEvents)
					{
						OrderDrops.RemoveAt(0); // bounded like the match events
					}
					OrderDrops.Add({E.squad, Stepped});
				}
				break;
			// Scenery damage (destruction.md 13): the views read the states, so these lines only let a run's log say
			// which prop or tree a fight changed (#651).
			case simcore::CombatEventType::PropDamaged:
				UE_LOG(LogContention, Display, TEXT("Scenery: prop %u is now state %d (tick %u)"), E.prop, E.propState, Stepped);
				break;
			case simcore::CombatEventType::CellDamaged:
				if (E.cellClass != simcore::DestructionClass::Ground) // craters are hundreds: not worth a line each
				{
					UE_LOG(LogContention, Display, TEXT("Scenery: cell (%d, %d) class %d is now state %d (tick %u)"), E.cell.x,
						E.cell.y, static_cast<int32>(E.cellClass), E.cellState, Stepped);
				}
				break;
			case simcore::CombatEventType::TreeDamaged:
				UE_LOG(LogContention, Display, TEXT("Scenery: tree %u is now state %d (tick %u)"), E.tree, E.treeState, Stepped);
				break;
			default:
				break;
			}
		}
		PruneBrokenExits(); // after the events: a GarrisonExited above still reads its entry
		// Log the hash at fixed points so a run can be checked against simcli with the same map and scenario (or
		// --demo 1; 4800 for the --advance-to reference run): every minute of sim time (#1321: a film's run is checked against
		// the same run without it minute by minute). Per step, so a frame that runs several cannot skip one.
		const simcore::Tick T = Sim->tick();
		if (T % 1200 == 0)
		{
			UE_LOG(LogContention, Display, TEXT("Battle tick %u hash %016llx"), T,
				static_cast<unsigned long long>(Sim->stateHash()));
		}
		Accumulator -= TickSeconds;
		++Steps;
	}
	if (IsMatchOver())
	{
		Accumulator = TickSeconds; // drawn at the last tick (alpha 1) from now on
	}
	else if (Accumulator >= TickSeconds)
	{
		// Hit the step cap: drop the whole ticks we couldn't run (fall behind rather than freeze), but keep
		// the fraction so interpolation doesn't snap.
		Accumulator = FMath::Fmod(Accumulator, TickSeconds);
	}
}

void UContentionSimSubsystem::TakeCollapseNews(const TArray<uint8>& OwnGarrisonBefore)
{
	using namespace ContentionBuildingHud;
	const simcore::PlayerId Local = GetLocalPlayer();
	const uint32 Soldiers = static_cast<uint32>(Sim->soldierCount());
	TArray<FStepEvent> Events;
	for (const simcore::CombatEvent& E : Sim->events())
	{
		switch (E.type)
		{
		case simcore::CombatEventType::BuildingDamaged:
			Events.Add({EStepEvent::BuildingDamaged, E.building, E.buildingState, 0});
			break;
		case simcore::CombatEventType::Kill:
			Events.Add({EStepEvent::Kill, 0, 0, E.target});
			break;
		case simcore::CombatEventType::Hit:
			Events.Add({EStepEvent::Hit, 0, 0, E.target});
			break;
		default:
			break;
		}
	}
	const auto OwnManStoodIn = [&](uint32 Target, uint32& OutSquad, uint32& OutBuilding) {
		if (Target >= Soldiers || Target >= static_cast<uint32>(PrevPositions.Num()) || Sim->soldierOwner(Target) != Local)
		{
			return false;
		}
		const simcore::Vec2 At{PrevPositions[Target].X, PrevPositions[Target].Y}; // where he stood before the step
		const std::optional<std::uint32_t> In = Sim->buildingAt(simcore::cellOf(At));
		OutSquad = Sim->soldierSquad(Target);
		OutBuilding = In ? *In : simcore::kNoBuilding;
		return In.has_value();
	};
	for (FCollapseNews& News : CollapseNewsOfStep(Events, OwnGarrisonBefore, OwnManStoodIn))
	{
		UE_LOG(LogContention, Display, TEXT("Building %u reached state %d with an own garrison; %d own squads lost men (tick %u)"),
			News.Building, News.State, News.Lost.Num(), Sim->tick() - 1);
		if (PendingCollapseNews.Num() >= MaxPendingMatchEvents)
		{
			PendingCollapseNews.RemoveAt(0); // bounded like the match events: nothing reading it must not grow it
		}
		PendingCollapseNews.Add(MoveTemp(News));
	}
}

void UContentionSimSubsystem::NoteBrokenExits(simcore::PlayerId Local)
{
	// A squad that breaks inside leaves running (buildings.md 9); it may rally before its last man is out, so the break is
	// remembered while the exit is under way and read at its GarrisonExited.
	const std::vector<simcore::Squad>& Squads = Sim->squads();
	for (uint32 Q = 0; Q < Squads.size(); ++Q)
	{
		if (Squads[Q].owner == Local && Squads[Q].broken && Squads[Q].garrisonState == simcore::GarrisonState::Exiting)
		{
			BrokenExits.Add(Q);
		}
	}
}

void UContentionSimSubsystem::PruneBrokenExits()
{
	// A squad that rallied, died or went in again is no longer leaving: its entry must not mark a later exit as broken.
	const std::vector<simcore::Squad>& Squads = Sim->squads();
	for (auto It = BrokenExits.CreateIterator(); It; ++It)
	{
		if (*It >= Squads.size() || Squads[*It].garrisonState != simcore::GarrisonState::Exiting)
		{
			It.RemoveCurrent();
		}
	}
}

void UContentionSimSubsystem::TakeFireNews(const TArray<uint8>& OwnGarrisonBefore, const TArray<ContentionBuildingFire::FHeld>& HeldBefore)
{
	TArray<TPair<uint32, int32>> Fires;
	for (const simcore::CombatEvent& E : Sim->events())
	{
		if (E.type == simcore::CombatEventType::BuildingFire)
		{
			Fires.Add({E.building, E.fireStage});
		}
	}
	if (Fires.IsEmpty())
	{
		return;
	}
	const std::vector<simcore::Squad>& Squads = Sim->squads();
	const auto HasLeft = [&Squads](uint32 Squad, uint32 Building) {
		if (Squad >= Squads.size())
		{
			return false;
		}
		const simcore::Squad& S = Squads[Squad];
		const bool bHolds = S.garrisonBuilding == Building
			&& (S.garrisonState == simcore::GarrisonState::Entering || S.garrisonState == simcore::GarrisonState::Garrisoned);
		return ContentionBuildingFire::DrivenOut(bHolds, S.leader != simcore::kNoSoldier); // the leader is kNoSoldier once all are dead
	};
	for (ContentionBuildingFire::FFireNews& News : ContentionBuildingFire::FireNewsOfStep(Fires, OwnGarrisonBefore, HeldBefore, HasLeft))
	{
		if (PendingFireNews.Num() >= MaxPendingMatchEvents)
		{
			PendingFireNews.RemoveAt(0); // bounded like the match events
		}
		PendingFireNews.Add(MoveTemp(News));
	}
}

TArray<ContentionBuildingFire::FFireNews> UContentionSimSubsystem::ConsumeFireNews()
{
	TArray<ContentionBuildingFire::FFireNews> Out = MoveTemp(PendingFireNews);
	PendingFireNews.Reset();
	return Out;
}

TArray<ContentionBuildingHud::FGarrisonNews> UContentionSimSubsystem::ConsumeGarrisonNews()
{
	TArray<ContentionBuildingHud::FGarrisonNews> Out = MoveTemp(PendingGarrisonNews);
	PendingGarrisonNews.Reset();
	return Out;
}

void UContentionSimSubsystem::TakeToastNews(simcore::PlayerId Local, simcore::Tick Stepped)
{
	const UContentionHudSettings* Hud = GetDefault<UContentionHudSettings>();
	const ContentionToasts::FNewsRules Rules{static_cast<uint32>(FMath::Max(1, Hud->UnderFireQuietTicks)),
		static_cast<uint32>(FMath::Max(1, Hud->EnemyVehicleUnspottedTicks))};
	StepNews.Reset();
	ToastNews.AfterStep(*Sim, Local, Fog,
		TConstArrayView<simcore::CombatEvent>(Sim->events().data(), static_cast<int32>(Sim->events().size())), Stepped, Rules,
		StepNews);
	static const TCHAR* const KindNames[] = {TEXT("under fire"), TEXT("broken"), TEXT("rallied"), TEXT("squad lost"),
		TEXT("enemy vehicle spotted"), TEXT("enemy squad destroyed"), TEXT("shellfire"), TEXT("contact")};
	static_assert(UE_ARRAY_COUNT(KindNames) == static_cast<int32>(ContentionToasts::ENews::Contact) + 1);
	for (const ContentionToasts::FNews& N : StepNews)
	{
		// One line per piece of news, so a run's log says what the feed showed (#140).
		UE_LOG(LogContention, Display, TEXT("Toast: %s, squad %u, soldier %u, at (%.0f, %.0f) (tick %u)"),
			KindNames[static_cast<int32>(N.Kind)], N.Squad, N.Soldier, N.Where.X, N.Where.Y, Stepped);
		if (PendingToastNews.Num() >= MaxPendingMatchEvents)
		{
			PendingToastNews.RemoveAt(0); // bounded like the match events
		}
		PendingToastNews.Add(N);
	}
}

TArray<ContentionToasts::FNews> UContentionSimSubsystem::ConsumeToastNews()
{
	TArray<ContentionToasts::FNews> Out = MoveTemp(PendingToastNews);
	PendingToastNews.Reset();
	return Out;
}

TArray<ContentionBuildingHud::FCollapseNews> UContentionSimSubsystem::ConsumeCollapseNews()
{
	TArray<ContentionBuildingHud::FCollapseNews> Out = MoveTemp(PendingCollapseNews);
	PendingCollapseNews.Reset();
	return Out;
}

void UContentionSimSubsystem::AddMatchEvent(const simcore::CombatEvent& E)
{
	// Bounded: if nothing reads the queue (no HUD, or its config is invalid) it must not grow for the whole match. The
	// HUD reads it every frame, and a frame's steps give a few of these at most, so the cap never drops one in play.
	if (PendingMatchEvents.Num() >= MaxPendingMatchEvents)
	{
		PendingMatchEvents.RemoveAt(0);
	}
	PendingMatchEvents.Add(E);
}

FString UContentionSimSubsystem::VehicleDamageSummary() const
{
	FString Line = TEXT("Vehicle damage:");
	for (size_t O = 1; O < simcore::kVehicleOutcomeCount; ++O) // 0 is no_effect: never sent
	{
		Line += FString::Printf(TEXT("%s %u %s"), O == 1 ? TEXT("") : TEXT(","), VehicleOutcomes[O], VehicleOutcomeNames[O]);
	}
	return Line + FString::Printf(TEXT("; %u crew bail-outs, %u men out"), CrewBailOuts, CrewMenOut);
}

bool UContentionSimSubsystem::IsMatchOver() const
{
	return Sim.IsValid() && Sim->matchOutcome().state != simcore::MatchState::Running;
}

void UContentionSimSubsystem::RestartBattle(UWorld& InWorld)
{
	if (!BattleMap.IsEmpty())
	{
		StartAndShowBattle(InWorld, FString(BattleMap), FString(BattleScenario)); // copies: StartBattle overwrites them
	}
}

void UContentionSimSubsystem::LogMatchEnd() const
{
	if (Sim->crossing())
	{
		// A crossing (#1257): simcli's "crossing ..." line instead, field for field.
		UE_LOG(LogContention, Display, TEXT("Match ended: %s (hash %016llx)"), *ContentionCrossingHud::CrossingLine(*Sim),
			static_cast<unsigned long long>(Sim->stateHash()));
		return;
	}
	// The same fields as simcli's "victory ..." line, so a run can be checked against it.
	static constexpr const TCHAR* States[] = {TEXT("running"), TEXT("won"), TEXT("draw")};
	static constexpr const TCHAR* Reasons[] = {TEXT("none"), TEXT("annihilation"), TEXT("tickets"), TEXT("time")};
	// A victory match ends only with these four (the crossing reasons come after them and return above).
	static_assert(static_cast<int32>(simcore::MatchEndReason::Time) + 1 == UE_ARRAY_COUNT(Reasons), "one word per victory reason");
	const simcore::MatchOutcome& O = Sim->matchOutcome();
	FString Line = FString::Printf(TEXT("victory %s"), States[static_cast<int32>(O.state)]);
	if (O.state == simcore::MatchState::Won)
	{
		Line += FString::Printf(TEXT(" player %u"), static_cast<uint32>(O.winner));
	}
	Line += FString::Printf(TEXT(" reason %s tick %u tickets %u %u captured %u neutralised %u points"),
		Reasons[static_cast<int32>(O.reason)], O.endTick, Sim->sideTickets(0), Sim->sideTickets(1), PointsCaptured,
		PointsNeutralised);
	const simcore::VictoryConfig* Victory = Sim->victory();
	for (uint32 P = 0; Victory && P < Sim->pointStatus().size(); ++P)
	{
		const std::optional<simcore::PlayerId> Owner = Sim->pointOwnerPlayer(P);
		const simcore::PointStatus& St = Sim->pointStatus()[P];
		Line += FString::Printf(TEXT(" %hs:%s:%d:%u/%u"), Victory->points[P].id.c_str(),
			Owner ? *FString::FromInt(*Owner) : TEXT("-"), St.meter, St.presentA, St.presentB);
	}
	for (const simcore::Commander& Commander : Commanders) // as simcli's "ai commands" line
	{
		Line += FString::Printf(TEXT(" ai%u:%llu commands"), static_cast<uint32>(Commander.player()),
			static_cast<unsigned long long>(Commander.commandsIssued()));
	}
	UE_LOG(LogContention, Display, TEXT("Match ended: %s (hash %016llx)"), *Line,
		static_cast<unsigned long long>(Sim->stateHash()));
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

simcore::PlayerId UContentionSimSubsystem::GetLocalPlayer()
{
	// Validate() keeps it in [0, 255] for a usable config; an unusable one has no orders and fog shows side 0's view.
	return static_cast<simcore::PlayerId>(FMath::Clamp(GetDefault<UContentionOrderSettings>()->LocalPlayer, 0, 255));
}

simcore::Tick UContentionSimSubsystem::GetLastShotAtTick(uint32 Soldier) const
{
	return LastShotAt.IsValidIndex(static_cast<int32>(Soldier)) ? LastShotAt[Soldier] : simcore::kNeverTick;
}

TArray<simcore::CombatEvent> UContentionSimSubsystem::ConsumeEvents(TArray<bool>* OutShooterSeen,
	TArray<simcore::Tick>* OutTicks)
{
	TArray<simcore::CombatEvent> Out = MoveTemp(PendingEvents);
	PendingEvents.Reset();
	if (OutShooterSeen)
	{
		*OutShooterSeen = MoveTemp(PendingShooterSeen);
	}
	PendingShooterSeen.Reset();
	if (OutTicks)
	{
		*OutTicks = MoveTemp(PendingEventTicks);
	}
	PendingEventTicks.Reset();
	return Out;
}

TArray<simcore::CombatEvent> UContentionSimSubsystem::ConsumeFilmEvents()
{
	TArray<simcore::CombatEvent> Out = MoveTemp(PendingFilmEvents);
	PendingFilmEvents.Reset();
	return Out;
}

TArray<simcore::CombatEvent> UContentionSimSubsystem::ConsumeMatchEvents()
{
	TArray<simcore::CombatEvent> Out = MoveTemp(PendingMatchEvents);
	PendingMatchEvents.Reset();
	return Out;
}

namespace
{
// Contention.Battle [map] [scenario]: start a battle in the current game world and show it.
FAutoConsoleCommandWithWorldAndArgs BattleCommand(TEXT("Contention.Battle"),
	TEXT("Contention.Battle [map] [scenario]: start a battle in this game world (default greybox_01 demo; map `plain` "
		 "is the open-plain demo skirmish, `lookdev` the open plain with no forces) and spawn its views."),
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

#if !UE_BUILD_SHIPPING
// Developer orders the HUD has no button for yet (fire missions #188, smoke #197), for unattended checks of what they
// look like (#223). Each is a Command through SubmitOrder, so it is recorded in the replay like any order.
FAutoConsoleCommandWithWorldAndArgs OrderCommand(TEXT("Contention.Order"),
	TEXT("Contention.Order smoke <squad> <dx> <dy> | mission <squad> <x> <y> | smokemission <squad> <x> <y> | garrison <squad> <x> <y> "
		 "| spawn <unit id> <player> <x> <y>: a smoke grenade or discharger toward the squad's first member + (dx, dy), a fire mission "
		 "at (x, y) (HE, or smoke rounds: #1220), the squad garrisons the building at (x, y) (any side: for the enemy marker's "
		 "captures), or a new squad (metres)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		UContentionSimSubsystem* Subsystem = World ? World->GetSubsystem<UContentionSimSubsystem>() : nullptr;
		const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
		float X = 0.f;
		float Y = 0.f;
		int32 Index = 0;
		simcore::Command Cmd;
		bool bOk = Sim && Args.Num() >= 4 && LexTryParseString(X, *Args[Args.Num() - 2])
			&& LexTryParseString(Y, *Args[Args.Num() - 1]) && FMath::IsFinite(X) && FMath::IsFinite(Y);
		// The battle has two sides, players 0 and 1.
		if (bOk && Args[0] == TEXT("spawn") && Args.Num() == 5 && LexTryParseString(Index, *Args[2]) && Index >= 0 && Index <= 1)
		{
			const simcore::DataTables& Data = *Subsystem->GetData();
			Cmd.type = simcore::CommandType::SpawnSquad;
			Cmd.player = static_cast<simcore::PlayerId>(Index);
			Cmd.unitType = simcore::kNoUnitType;
			for (uint32 U = 0; U < Data.units.size(); ++U)
			{
				if (Args[1] == UTF8_TO_TCHAR(Data.units[U].id.c_str()))
				{
					Cmd.unitType = U;
				}
			}
			bOk = Cmd.unitType != simcore::kNoUnitType;
			Cmd.target = {X, Y};
		}
		else if (bOk && Args.Num() == 4 && LexTryParseString(Index, *Args[1]) && Index >= 0
			&& static_cast<size_t>(Index) < Sim->squads().size() && !Sim->squads()[Index].members.empty()
			&& (Args[0] == TEXT("smoke") || Args[0] == TEXT("mission") || Args[0] == TEXT("smokemission") || Args[0] == TEXT("garrison")))
		{
			const simcore::Squad& Squad = Sim->squads()[Index];
			Cmd.squad = static_cast<uint32>(Index);
			Cmd.player = Squad.owner;
			if (Args[0] == TEXT("smoke"))
			{
				const simcore::Vec2 At = Sim->soldierPosition(Squad.members[0]);
				Cmd.type = simcore::CommandType::Smoke;
				Cmd.target = {At.x + X, At.y + Y};
			}
			else if (Args[0] == TEXT("garrison"))
			{
				Cmd.type = simcore::CommandType::Garrison;
				Cmd.target = {X, Y};
				Cmd.pace = simcore::MovePace::Normal;
			}
			else
			{
				Cmd.type = simcore::CommandType::FireMission;
				Cmd.target = {X, Y};
				Cmd.shell = Args[0] == TEXT("smokemission") ? simcore::Shell::Smoke : simcore::Shell::HE;
			}
		}
		else
		{
			bOk = false;
		}
		if (!bOk || Subsystem->SubmitOrder(Cmd, 1) == 0)
		{
			UE_LOG(LogContention, Warning,
				TEXT("usage: Contention.Order smoke <squad> <dx> <dy> | mission <squad> <x> <y> | smokemission <squad> <x> <y> | garrison <squad> "
					 "<x> <y> | spawn <unit id> <player> <x> <y> (in a battle; no order sent)"));
			return;
		}
		UE_LOG(LogContention, Display, TEXT("Contention.Order: %s sent for tick %u"), *FString::Join(Args, TEXT(" ")),
			Subsystem->GetSim()->tick() + 1);
	}));
#endif
} // namespace
