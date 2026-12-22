#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "ContentionAppearance.h"
#include "ContentionBuildingFire.h"
#include "ContentionBuildingHud.h"
#include "ContentionFog.h"
#include "ContentionOverlay.h"
#include "ContentionToasts.h"
#include "Templates/UniquePtr.h"
#include "simcore/commander.h"
#include "simcore/data.h"
#include "simcore/map.h"
#include "simcore/world.h"

#include "ContentionSimSubsystem.generated.h"

class AContentionBattleView;
class AContentionMapView;

// Owns the authoritative simcore::World for a game world and steps it at the sim's fixed rate
// (20 Hz) on an accumulator, independent of frame rate (ADR-0002, ADR-0005). Presentation reads
// positions and events from here; it never writes to the sim (CLAUDE.md rule 3).
//
// Start a battle with the console command `Contention.Battle [map] [scenario]`, or launch the game with -ContentionBattle
// to start one on BeginPlay (-ContentionMap=<id> and -ContentionScenario=<name> choose; default greybox_01 / demo).
// Map `plain` is simcore's endless open plain with its mirrored demo skirmish (simcore::submitDemoSkirmish).
//
// A scenario with a `victory` block plays it (#128, scenarios.md): the World gets the block through
// WorldConfig::victory, and once the outcome is set the sim is no longer stepped (the HUD shows the banner, #129).
// The opponent commander AI (#209, opponent-ai.md 2 and 9): in a scenario with a `victory` block every side but the local
// player's is played by a simcore::Commander, run before each World::step() (after the player's orders, ascending player
// id). -ContentionNoAI turns it off, -ContentionAI=0,1 names the AI players (both: spectate), -ContentionAILevel=NAME picks
// the level. Commands go through World::submit, so the replay holds them.
// -ContentionAdvanceTo=X,Y (whole metres, on a map) orders every squad of both sides to that point on tick 0, as
// `simcli --advance-to X,Y`, so a capture and a match end can be watched unattended (developer switch; applies to
// every battle of the run, restarts included).
UCLASS()
class CONTENTION_API UContentionSimSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	static constexpr const TCHAR* DefaultMap = TEXT("greybox_01");
	static constexpr const TCHAR* DefaultScenario = TEXT("demo");
	static constexpr const TCHAR* PlainMap = TEXT("plain");
	// The open plain with no forces at all (#461): for model, pose and material checks on the look-dev level
	// (/Game/Maps/LookDev, tools/unreal/setup_lookdev_map.py), so they do not load a battle.
	static constexpr const TCHAR* LookDevMap = TEXT("lookdev");

	// Loads data/ and, seed 1, either map data/maps/<MapId>/map.json with the forces of its scenario_<Scenario>.json
	// (as `simcli --map-file ... --scenario ...`), or for MapId `plain` the demo skirmish (as `simcli --demo 1`), or for
	// MapId `lookdev` the open plain with nobody on it.
	// Returns false and logs why if anything does not load; the running battle, if any, is then left as it was. On
	// success the old battle and map views are destroyed (they read the data being replaced).
	bool StartBattle(const FString& MapId, const FString& ScenarioName);
	// StartBattle, then replace the battle and map views in this world with fresh ones.
	void StartAndShowBattle(UWorld& World, const FString& MapId, const FString& ScenarioName);

	bool IsRunning() const { return Sim.IsValid(); }
	const simcore::World* GetSim() const { return Sim.Get(); }
	const simcore::DataTables* GetData() const { return Data.IsValid() ? &Data->tables : nullptr; }
	// The map's grid as loaded: terrain classes, heights, and the features the map was drawn with. What the fight changed since is
	// not in it (the World runs on its own copy): a read of a cell's feature or cover that must agree with the sim takes
	// GetLiveGrid(). Null on the open plain.
	const simcore::GameplayGrid* GetGrid() const { return Map.IsValid() ? &Map->grid : nullptr; }
	// The World's own grid (#1337, wrecks.md 9), with the hulks, ruins, breaches and damaged props and lines the sim has now. Null
	// without a battle and on the open plain.
	const simcore::GameplayGrid* GetLiveGrid() const;
	// The actor drawing the map's ground, buildings and features; null on the open plain or once the battle ends.
	const AContentionMapView* GetMapView() const { return MapView.Get(); }
	// The same actor, for the presentation layers that hand it cosmetic marks (destruction B, #616); the sim never sees it.
	AContentionMapView* GetMapViewForPresentation() const { return MapView.Get(); }
	// The loaded map (grid plus building polygons for drawing) and scenario (start zones), or null on the open plain.
	const simcore::LoadedMap* GetMap() const { return Map.Get(); }
	const simcore::LoadedScenario* GetScenario() const { return Scenario.Get(); }
	// The weather schedule the running World was given (the very object in WorldConfig::weather: the scenario's block or
	// -ContentionWeather's preset), for the drawing that follows it (#940); null = no weather.
	const simcore::WeatherConfig* GetWeather() const;
	// Real time spent in simcore::World::step() (milliseconds, last second of ticks). Measured outside the sim;
	// never feeds back into it.
	const ContentionOverlay::FStepTiming& GetStepTiming() const { return StepTiming; }

	// Fraction of the way from the previous sim tick to the current one, for interpolation.
	float GetAlpha() const;
	// Soldier position at the previous tick (metres, sim space). Same indexing as the sim.
	FVector2f GetPrevPosition(uint32 Soldier) const;

	// Combat events from every tick stepped since the last call, in order. One reader: the battle view.
	// OutShooterSeen, if given, gets one entry per event: the local side saw its shooter during the step that fired it
	// (own, or spotted before or after that step), for the fog of war's tracer clip (hud.md 8.3). OutTicks, if given,
	// gets the sim tick each event was stepped on (combat effects pair a step's events, combat-vfx.md 2).
	TArray<simcore::CombatEvent> ConsumeEvents(TArray<bool>* OutShooterSeen = nullptr, TArray<simcore::Tick>* OutTicks = nullptr);
	// The victory events (PointNeutralised, PointCaptured, MatchEnded) and the vehicle damage events (VehicleDamaged,
	// CrewBailed: #151) stepped since the last call, in order. One reader: the HUD (#129). Kept apart from
	// ConsumeEvents so neither reader steals the other's events.
	TArray<simcore::CombatEvent> ConsumeMatchEvents();
	// The film's own copy of every event stepped (#1321, ContentionFilm): kept only once EnableFilmTap has been called (a run
	// with -ContentionFilm), so no other run holds them. One reader: the film recorder. Presentation memory; the sim never reads it.
	void EnableFilmTap() { bFilmTap = true; }
	TArray<simcore::CombatEvent> ConsumeFilmEvents();
	// Building collapses (buildings.md 19.11) stepped since the last call, in order: each building that reached state 3 or
	// 4 while an own squad was garrisoned in it, with the own men its collapse killed. One reader: the HUD's feed.
	TArray<ContentionBuildingHud::FCollapseNews> ConsumeCollapseNews();
	// Garrison news (buildings.md 13) stepped since the last call, in order: an own squad all inside, an own squad out after
	// breaking. One reader: the HUD's feed.
	TArray<ContentionBuildingHud::FGarrisonNews> ConsumeGarrisonNews();
	// Building fire news (building-fire.md 12, #1035) stepped since the last call, in order: a building that caught (with whether
	// own men were inside), a building that became untenable (with the own squads it drove out). One reader: the HUD's feed.
	TArray<ContentionBuildingFire::FFireNews> ConsumeFireNews();
	// The toast feed's own news (#140, hud.md 9.2, ContentionToasts.h) stepped since the last call, in order: own squads
	// under fire, broken, rallied, lost; enemy vehicles spotted; enemy squads destroyed in sight. One reader: the HUD.
	TArray<ContentionToasts::FNews> ConsumeToastNews();
	// An own squad's order that a rule refused (OrderDropped, orders.md 1, #123): the squad and the sim tick it was
	// stepped on. Presentation memory for the HUD's red flash at the leader; the sim never reads it.
	struct FOrderDrop
	{
		uint32 Squad = 0;
		simcore::Tick Tick = 0;
	};
	// The recent drops, oldest first (bounded; the HUD ignores those older than its flash).
	const TArray<FOrderDrop>& GetOrderDrops() const { return OrderDrops; }

	// The commanders of the running battle, ascending player id (empty without AI). Debug overlay only: it reads
	// Commander::intent(), which is not fog-limited.
	const std::vector<simcore::Commander>& GetCommanders() const { return Commanders; }

	// The match is over (scenarios.md 5): the outcome is set, and the sim is no longer stepped (scenarios.md 7: the
	// presentation stops play). Always false without a victory block.
	bool IsMatchOver() const;
	// Start the running battle again from tick 0, same map, scenario and advance (hud.md 9.3: Enter).
	void RestartBattle(UWorld& World);
	// The last sim tick on which a Shot event targeted this soldier, or simcore::kNeverTick. Presentation memory, built
	// from the events as they are stepped (the HUD's "under fire" brackets, docs/design/hud.md 7.1).
	simcore::Tick GetLastShotAtTick(uint32 Soldier) const;
	// Fog of war memory for the local player (hud.md 8, #139): bodies the player saw fall and last-known enemy squad
	// positions, built step by step from what the sim decided.
	const ContentionFog::FFogMemory& GetFog() const { return Fog; }
	// The player this machine shows the battle to (UContentionOrderSettings::LocalPlayer).
	static simcore::PlayerId GetLocalPlayer();

	// The view drawing the current battle, if any (the RTS camera follows it).
	AContentionBattleView* GetBattleView() const;

	// Each soldier's resolved look this battle, by faction and roster key (#862): kept here, not in the battle view, so a
	// rebuilt view or a replaced actor finds the same look. Presentation memory only; the sim never reads it.
	ContentionAppearance::FSoldierLookBook& GetLooks() { return Looks; }
	const ContentionAppearance::FSoldierLookBook& GetLooks() const { return Looks; }

	// Counts battles started in this world; changes whenever squad and soldier indices start meaning something else
	// (a selection made in an older battle must be dropped).
	int32 GetBattleSerial() const { return BattleSerial; }

	// The only way the player changes the sim (#11, ADR-0003): queue an order to run DelayTicks (>= 1) after the
	// sim's current tick, so it always lands on a future tick and is recorded in the replay. Overwrites Cmd.tick.
	// Returns the tick it will run on, or 0 (and queues nothing) if no battle is running or DelayTicks < 1.
	simcore::Tick SubmitOrder(simcore::Command Cmd, int32 DelayTicks);

private:
	// After the new battle's world is in place: one commander per AI player (ContentionAi::ChoosePlayers).
	void StartCommanders();
	void LogMatchEnd() const;
	void AddMatchEvent(const simcore::CombatEvent& E);
	// After a step: queue the collapse news for the step's BuildingDamaged events. OwnGarrisonBefore (one flag per
	// building) says where an own squad was garrisoned before the step (a ruin's squads are out by the time it ends);
	// PrevPositions says where each man stood. A collapse kill is a Kill of an own man with no Hit on him in the same
	// step, standing in the building that fell.
	void TakeCollapseNews(const TArray<uint8>& OwnGarrisonBefore);
	// After a step: queue the fire news of the step's BuildingFire events (ContentionBuildingFire::FireNewsOfStep). HeldBefore: the
	// own squads that held a building (entering or in) before the step.
	void TakeFireNews(const TArray<uint8>& OwnGarrisonBefore, const TArray<ContentionBuildingFire::FHeld>& HeldBefore);
	// After a step: the toast feed's own news (ContentionToasts::FNewsTracker), logged and queued for the HUD.
	void TakeToastNews(simcore::PlayerId Local, simcore::Tick Stepped);
	void NoteBrokenExits(simcore::PlayerId Local);
	void PruneBrokenExits();
	static constexpr int32 MaxPendingMatchEvents = 64;

	TUniquePtr<simcore::DataLoadResult> Data;
	TUniquePtr<simcore::LoadedMap> Map;
	TUniquePtr<simcore::LoadedScenario> Scenario;
	TUniquePtr<simcore::WeatherConfig> WeatherOverride; // -ContentionWeather's schedule; null = the scenario's, if any
	TUniquePtr<simcore::World> Sim; // points into Data and Map: reset it before they change
	std::vector<simcore::Commander> Commanders; // each holds a copy of its level and reads the World only in update()
	TWeakObjectPtr<AContentionBattleView> View;
	TWeakObjectPtr<AContentionMapView> MapView;
	double Accumulator = 0.0;
	int32 BattleSerial = 0;
	ContentionAppearance::FSoldierLookBook Looks;
	TArray<FVector2f> PrevPositions;
	TArray<simcore::CombatEvent> PendingEvents;
	TArray<bool> PendingShooterSeen; // parallel to PendingEvents
	TArray<simcore::Tick> PendingEventTicks; // parallel to PendingEvents
	TArray<simcore::CombatEvent> PendingMatchEvents;
	TArray<simcore::CombatEvent> PendingFilmEvents; // filled only while bFilmTap
	bool bFilmTap = false;
	TArray<ContentionBuildingHud::FCollapseNews> PendingCollapseNews;
	TArray<ContentionBuildingHud::FGarrisonNews> PendingGarrisonNews;
	TArray<ContentionBuildingFire::FFireNews> PendingFireNews;
	TArray<ContentionToasts::FNews> PendingToastNews;
	ContentionToasts::FNewsTracker ToastNews;
	TArray<ContentionToasts::FNews> StepNews; // scratch for one step
	TArray<FOrderDrop> OrderDrops;
	TArray<uint8> LoggedBoundPhase; // per squad, the last bound phase written to the log (drills.md 10 H-4)
	TArray<uint8> LoggedSetUp; // per squad, the last crew set-up state (simcore::SetUpState) written to the log (#1030)
	TSet<uint32> BrokenExits; // own squads seen leaving a building while broken, until their GarrisonExited
	FString BattleMap;      // what StartBattle last started, for RestartBattle
	FString BattleScenario;
	uint32 PointsCaptured = 0; // counted over the run for the match-end log line (as simcli's)
	uint32 PointsNeutralised = 0;
	// Vehicle damage over the run (#151), by simcore::VehicleOutcome, and crew bail-outs: logged at the end of a
	// -ContentionSeconds run so the events a run showed can be read from its log.
	uint32 VehicleOutcomes[simcore::kVehicleOutcomeCount] = {};
	uint32 CrewBailOuts = 0;
	uint32 CrewMenOut = 0;

public:
	// "Vehicle damage: 3 shaken, 1 mobility, ...; 2 crew bail-outs, 3 men out" for the run summary.
	FString VehicleDamageSummary() const;

private:
	TArray<simcore::Tick> LastShotAt; // by soldier index
	ContentionFog::FFogMemory Fog;
	ContentionOverlay::FStepTiming StepTiming{static_cast<int32>(simcore::kTicksPerSecond)};
};
