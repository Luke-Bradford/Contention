#pragma once

#include "CoreMinimal.h"
#include "simcore/world.h"

// Fog of war at grey-box level (docs/design/hud.md section 8, #139). The sim decides what each side has spotted
// (simcore::World::spottedBy, combat.md 2.2); this shows the local player exactly that and nothing more. Everything here
// is presentation memory built from what the sim already decided (bodies the player saw fall, last-known squad
// positions); nothing is fed back (CLAUDE.md rule 3). The pure rules are apart so the automation tests can check them
// (ContentionFogTests.cpp, T-HUD-5..7).
//
// On by default. The console variable Contention.Fog 0, or -ContentionNoFog on the command line, reveals everything
// for testing. The debug overlays (#127) always show everything.
namespace ContentionFog
{
// Contention.Fog (and -ContentionNoFog, which sets it to 0 at start).
CONTENTION_API bool IsFogOn();

// --- Who is drawn (hud.md 8.1) -------------------------------------------------------------------------------------

// Whether a soldier is drawn and pickable for the local player. Own soldiers always; with fog off, everyone. An enemy
// is drawn alive while the local side spots it (bSpotted); dead, only if it died while spotted (bBodyKnown).
CONTENTION_API bool IsShown(bool bOwn, bool bAlive, bool bSpotted, bool bBodyKnown, bool bFogOn);

// One living enemy soldier on screen, for right-click picking (hud.md 6.3).
struct FEnemyMark
{
	FVector2D Pixel;
	uint32 Squad = 0;
	bool bShown = false; // IsShown: a hidden enemy is not pickable (a right click there is a move)
};

// The squad of the nearest shown enemy within RadiusPixels of Cursor (ties to the earlier mark), or INDEX_NONE: then a
// right click there is a move, exactly as if nobody stood there.
CONTENTION_API int32 PickEnemy(TConstArrayView<FEnemyMark> Marks, FVector2D Cursor, float RadiusPixels);

// --- Incoming fire from unseen shooters (hud.md 8.3) ---------------------------------------------------------------

// Where a tracer from Shooter to Target starts: at the shooter if it is shown, else at most ClipMetres before the
// target along the line (all of it if the shot is shorter). Sim metres.
CONTENTION_API FVector2f TracerStart(FVector2f Shooter, FVector2f Target, bool bShooterShown, float ClipMetres);

// --- Ghosts: last known positions (hud.md 8.2) ---------------------------------------------------------------------

struct FGhostRules
{
	float StartOpacity = 0.f; // just lost (0.8)
	float FadeOpacity = 0.f;  // taken off over FadeTicks (0.55: 25 % left after 60 s)
	uint32 FadeTicks = 0;     // fades over this many sim steps (1,200)
	uint32 LifeTicks = 0;     // removed once this old (2,400)
};

// Opacity of a ghost Age sim steps old: StartOpacity - FadeOpacity x min(Age, FadeTicks) / FadeTicks. Unset once
// Age >= LifeTicks (gone).
CONTENTION_API TOptional<float> GhostOpacity(uint32 Age, const FGhostRules& Rules);

// One squad on one sim step, as the local side sees it.
struct FSighting
{
	bool bSeen = false;          // a living member is spotted: Mean is their mean position
	FVector2f Mean = FVector2f::ZeroVector;
	bool bDiedWhileSeen = false; // its last living member was killed this step while spotted
};

struct FGhost
{
	uint32 Squad = 0;
	FVector2f Where = FVector2f::ZeroVector; // sim metres: the mean of its spotted members when last seen
	uint32 LastSeenTick = 0;
};

// Last known positions of every squad the local side has seen. Step it once per sim step with every squad's sighting
// (own squads: never seen, so never ghosts).
class CONTENTION_API FGhostMemory
{
public:
	void Reset() { Entries.Reset(); }
	void Step(uint32 Tick, TConstArrayView<FSighting> Squads);
	// The squads that have a ghost on Tick (seen before, not seen now, younger than Rules.LifeTicks, not seen dying),
	// in squad order.
	TArray<FGhost> GhostsAt(uint32 Tick, const FGhostRules& Rules) const;
	// The side has seen the squad and not seen it die (it has an icon now, or had one): a squad the player may name.
	bool IsKnown(uint32 Squad) const
	{
		return Entries.IsValidIndex(static_cast<int32>(Squad)) && Entries[Squad].bKnown;
	}

private:
	struct FEntry
	{
		bool bKnown = false;  // seen at least once and not seen dying
		bool bSeenNow = false; // seen on the last step: it has its icon, no ghost
		FVector2f Where = FVector2f::ZeroVector;
		uint32 LastSeenTick = 0;
	};
	TArray<FEntry> Entries; // by squad index
};

// --- The memory a battle keeps (UContentionSimSubsystem steps it with the sim) -------------------------------------

class CONTENTION_API FFogMemory
{
public:
	void Reset();
	// Before World::step(): who the local side sees in the picture on screen while the step runs.
	void BeforeStep(const simcore::World& World, simcore::PlayerId Local);
	// After it, with the step's events: who died in sight (their bodies stay), and the ghosts.
	void AfterStep(const simcore::World& World, simcore::PlayerId Local, TConstArrayView<simcore::CombatEvent> Events);

	// The soldier died while the local side saw it: its body stays drawn.
	bool IsBodyKnown(uint32 Soldier) const { return BodyKnown.IsValidIndex(static_cast<int32>(Soldier)) && BodyKnown[Soldier]; }
	const FGhostMemory& GetGhosts() const { return Ghosts; }
	// After AfterStep: the soldier was own or spotted before the step just run, or is spotted after it.
	bool SeenDuringStep(const simcore::World& World, simcore::PlayerId Local, uint32 Soldier) const;

private:
	TArray<bool> SeenBefore; // by soldier: spotted (or own) before the step
	TArray<bool> BodyKnown;  // by soldier
	// Scratch for AfterStep, kept to avoid allocating every sim step.
	TArray<int32> SquadOf;
	TArray<bool> KilledInSight;
	TArray<FSighting> Sightings;
	FGhostMemory Ghosts;
};

// The soldier is the local player's own or the local side spots it now.
CONTENTION_API bool IsSpotted(const simcore::World& World, simcore::PlayerId Local, uint32 Soldier);
// IsShown for a soldier of a running battle, with the live fog setting.
CONTENTION_API bool IsShown(const simcore::World& World, const FFogMemory& Memory, simcore::PlayerId Local,
	uint32 Soldier);
} // namespace ContentionFog
