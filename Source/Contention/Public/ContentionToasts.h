#pragma once

#include "CoreMinimal.h"
#include "simcore/data.h"

namespace simcore
{
class World;
struct CombatEvent;
} // namespace simcore
namespace ContentionFog
{
class FFogMemory;
}

// The event feed's own sources (#140, docs/design/hud.md 9.2): an own squad under fire, broken, rallied or lost; an enemy
// vehicle spotted; an enemy squad destroyed in sight. UContentionSimSubsystem steps FNewsTracker after every sim step and
// queues what it finds; AContentionHUD words it (squad names, enemy class words) and pushes it on the feed
// (ContentionHud::FToastFeed), which merges repeats and keeps each line's jump point. Everything here is read from what
// the sim already decided; nothing goes back (CLAUDE.md rule 3). Pure rules tested in ContentionToastsTests.cpp (T-HUD-8).
namespace ContentionToasts
{
// "News after a quiet gap" (hud.md 9.2): an own squad's first Shot at a member, or the first after QuietTicks steps with
// none (under fire, 600); an enemy vehicle's first spotted step, or the first after QuietTicks steps unspotted (1,200).
// The caller notes every occurrence (every Shot, every spotted step) for a key (a squad, a soldier); Note says whether
// this one is news. Ticks must not go backwards for a key.
class CONTENTION_API FQuietGapRule
{
public:
	void Reset() { Last.Reset(); }
	// True if Key never had an occurrence, or at least QuietTicks steps lie strictly between its last one and Tick
	// (Tick - Last - 1 >= QuietTicks). An occurrence on the same tick as the last is never news.
	bool Note(uint32 Key, uint32 Tick, uint32 QuietTicks);

private:
	TArray<int64> Last; // by key: the tick of the last occurrence, or -1
};

// The words for an enemy unit (hud.md 9.2), never its name: mbt "tank", ifv "IFV", apc "APC", infantry with role at
// "anti-tank team", with role mg "machine-gun team", other infantry and engineers "infantry squad", any other class its
// class id from units.csv ("truck", "artillery", "aa", ...).
CONTENTION_API FString EnemyWord(simcore::UnitClass Class, simcore::UnitRole Role);

// The lines (hud.md 9.2).
CONTENTION_API FString UnderFireText(const FString& Squad);     // "Rifle Squad 2 under fire"
CONTENTION_API FString BrokenText(const FString& Squad);        // "Rifle Squad 2 broken: falling back"
CONTENTION_API FString RalliedText(const FString& Squad);       // "Rifle Squad 2 rallied"
CONTENTION_API FString LostText(const FString& Squad);          // "Rifle Squad 2 lost" / "Ardent lost"
CONTENTION_API FString EnemySpottedText(const FString& Word);   // "Enemy tank spotted"
CONTENTION_API FString EnemyDestroyedText(const FString& Word); // "Enemy anti-tank team destroyed"
CONTENTION_API FString ShellfireText(const FString& Squad);     // "Rifle Squad 2 under shellfire" (indirect-fire.md 9)
CONTENTION_API FString ContactText(const FString& Squad);       // "Rifle Squad 2: contact" (drills.md 10 H-3)

enum class ENews : uint8
{
	UnderFire,      // own squad: a Shot at a member, the first or after the quiet gap
	Broken,         // own SquadBroken
	Rallied,        // own SquadRallied
	SquadLost,      // own squad: a Kill left it no living member
	EnemySpotted,   // enemy vehicle: spotted for the first time or after the unspotted gap
	EnemyDestroyed, // enemy squad: its last members killed while the local side saw them (hud.md 8.2's seen kill)
	Shellfire,      // own squad: an indirect HE Impact within supp_radius_m of a member, the first or after the quiet gap (#188)
	Contact,        // own squad: a ContactReact (drills.md 10 H-3, #840); it replaces the squad's under fire line in that step
};

// One piece of news, found after the step that made it.
struct FNews
{
	ENews Kind = ENews::UnderFire;
	uint32 Squad = 0;   // the squad the line is about
	uint32 Soldier = 0; // the vehicle spotted, or the last man killed (EnemyDestroyed, SquadLost); else the squad leader
	FVector2f Where = FVector2f::ZeroVector; // sim metres: the jump point, fixed now (a squad that moves on is not followed)
	uint32 Tick = 0;    // the sim tick it was stepped on
};

struct FNewsRules
{
	uint32 UnderFireQuietTicks = 0;      // 600
	uint32 EnemyVehicleUnspottedTicks = 0; // 1,200
};

// The memory behind the news of one battle, stepped with the sim (UContentionSimSubsystem::Tick).
class CONTENTION_API FNewsTracker
{
public:
	void Reset();
	// After World::step() and FFogMemory::AfterStep(), with that step's events (Tick = the tick just run). Appends the
	// step's news to Out in this order: shellfire (impact order), then contacts (event order), then the events' news in event
	// order (under fire, broken, rallied; then lost and destroyed squads, ascending), then enemy vehicles spotted, ascending
	// soldier.
	void AfterStep(const simcore::World& World, simcore::PlayerId Local, const ContentionFog::FFogMemory& Fog,
		TConstArrayView<simcore::CombatEvent> Events, uint32 Tick, const FNewsRules& Rules, TArray<FNews>& Out);

private:
	FQuietGapRule UnderFire;    // by squad
	FQuietGapRule Shellfire;    // by squad: indirect impacts near a member, the same quiet gap as under fire
	FQuietGapRule VehicleSeen;  // by soldier
	TArray<bool> Reported;      // by squad: its lost / destroyed line has been made (once a battle)
	TArray<int32> EmptiedBy;    // scratch, by squad: the last Kill in this step that may have emptied it, or INDEX_NONE
	TArray<bool> SeenKill;      // scratch, by squad: a member killed in this step while the local side saw it
	TArray<bool> Shelled;       // scratch, by squad: shellfire news made in this step (it replaces that squad's under fire)
	TArray<bool> Contacted;     // scratch, by squad: contact news made in this step (it replaces that squad's under fire)
};
} // namespace ContentionToasts
