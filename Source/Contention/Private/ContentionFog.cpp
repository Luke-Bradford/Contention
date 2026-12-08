#include "ContentionFog.h"

#include "ContentionSelection.h"
#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace ContentionFog
{
namespace
{
TAutoConsoleVariable<int32> CVarFog(TEXT("Contention.Fog"), 1,
	TEXT("Fog of war (hud.md 8): 1 shows the player only what their side has spotted, 0 reveals everything (testing). "
		 "-ContentionNoFog starts with 0. Debug overlays always show everything."),
	ECVF_Default);
} // namespace

bool IsFogOn()
{
	// -ContentionNoFog applies once, at the first ask, so Contention.Fog 1 can still turn fog back on afterwards.
	static const bool bApplied = [] {
		if (FParse::Param(FCommandLine::Get(), TEXT("ContentionNoFog")))
		{
			CVarFog->Set(0, ECVF_SetByCommandline);
		}
		return true;
	}();
	return CVarFog.GetValueOnGameThread() != 0;
}

bool IsShown(bool bOwn, bool bAlive, bool bSpotted, bool bBodyKnown, bool bFogOn)
{
	if (bOwn || !bFogOn)
	{
		return true;
	}
	return bAlive ? bSpotted : bBodyKnown;
}

int32 PickEnemy(TConstArrayView<FEnemyMark> Marks, FVector2D Cursor, float RadiusPixels)
{
	TArray<ContentionSelection::FScreenMark> Shown;
	for (const FEnemyMark& M : Marks)
	{
		if (M.bShown)
		{
			Shown.Add({M.Pixel, M.Squad});
		}
	}
	return ContentionSelection::PickSquad(Shown, Cursor, RadiusPixels);
}

FVector2f TracerStart(FVector2f Shooter, FVector2f Target, bool bShooterShown, float ClipMetres)
{
	const FVector2f Line = Shooter - Target;
	const float Length = Line.Size();
	if (bShooterShown || Length <= ClipMetres)
	{
		return Shooter;
	}
	return Target + Line * (ClipMetres / Length);
}

TOptional<float> GhostOpacity(uint32 Age, const FGhostRules& Rules)
{
	if (Age >= Rules.LifeTicks)
	{
		return {};
	}
	const float Faded = Rules.FadeTicks > 0
		? static_cast<float>(FMath::Min(Age, Rules.FadeTicks)) / static_cast<float>(Rules.FadeTicks)
		: 1.f;
	return Rules.StartOpacity - Rules.FadeOpacity * Faded;
}

void FGhostMemory::Step(uint32 Tick, TConstArrayView<FSighting> Squads)
{
	if (Entries.Num() < Squads.Num())
	{
		Entries.SetNum(Squads.Num());
	}
	for (int32 Q = 0; Q < Squads.Num(); ++Q)
	{
		const FSighting& S = Squads[Q];
		FEntry& E = Entries[Q];
		if (S.bDiedWhileSeen)
		{
			E = FEntry(); // the player saw the squad die: nothing left to remember
		}
		else if (S.bSeen)
		{
			E.bKnown = true;
			E.bSeenNow = true;
			E.Where = S.Mean;
			E.LastSeenTick = Tick;
		}
		else
		{
			E.bSeenNow = false;
		}
	}
}

TArray<FGhost> FGhostMemory::GhostsAt(uint32 Tick, const FGhostRules& Rules) const
{
	TArray<FGhost> Out;
	for (int32 Q = 0; Q < Entries.Num(); ++Q)
	{
		const FEntry& E = Entries[Q];
		if (E.bKnown && !E.bSeenNow && Tick >= E.LastSeenTick && GhostOpacity(Tick - E.LastSeenTick, Rules).IsSet())
		{
			Out.Add({static_cast<uint32>(Q), E.Where, E.LastSeenTick});
		}
	}
	return Out;
}

bool IsSpotted(const simcore::World& World, simcore::PlayerId Local, uint32 Soldier)
{
	return World.soldierOwner(Soldier) == Local || World.spottedBy(Local, Soldier);
}

bool IsShown(const simcore::World& World, const FFogMemory& Memory, simcore::PlayerId Local, uint32 Soldier)
{
	return IsShown(World.soldierOwner(Soldier) == Local, World.soldierAlive(Soldier), World.spottedBy(Local, Soldier),
		Memory.IsBodyKnown(Soldier), IsFogOn());
}

bool FFogMemory::SeenDuringStep(const simcore::World& World, simcore::PlayerId Local, uint32 Soldier) const
{
	return (SeenBefore.IsValidIndex(static_cast<int32>(Soldier)) && SeenBefore[Soldier])
		|| IsSpotted(World, Local, Soldier);
}

void FFogMemory::Reset()
{
	SeenBefore.Reset();
	BodyKnown.Reset();
	Ghosts.Reset();
}

void FFogMemory::BeforeStep(const simcore::World& World, simcore::PlayerId Local)
{
	const int32 Count = static_cast<int32>(World.soldierCount());
	SeenBefore.SetNum(Count);
	for (int32 I = 0; I < Count; ++I)
	{
		SeenBefore[I] = IsSpotted(World, Local, static_cast<uint32>(I));
	}
}

void FFogMemory::AfterStep(const simcore::World& World, simcore::PlayerId Local,
	TConstArrayView<simcore::CombatEvent> Events)
{
	const int32 Count = static_cast<int32>(World.soldierCount());
	SeenBefore.SetNum(Count); // soldiers spawned by the step were not seen before it
	BodyKnown.SetNum(Count);
	const auto& Squads = World.squads();
	SquadOf.Init(INDEX_NONE, Count);
	for (uint32 Q = 0; Q < Squads.size(); ++Q)
	{
		for (uint32 M : Squads[Q].members)
		{
			if (static_cast<int32>(M) < Count)
			{
				SquadOf[M] = static_cast<int32>(Q);
			}
		}
	}

	// A Kill the local side saw: spotted in the picture before the step, or spotted during it (spotting runs before
	// fire in a sim step, and the dead keep their spotted-until time).
	KilledInSight.Init(false, static_cast<int32>(Squads.size()));
	for (const simcore::CombatEvent& E : Events)
	{
		if (E.type != simcore::CombatEventType::Kill || static_cast<int32>(E.target) >= Count)
		{
			continue;
		}
		const uint32 T = E.target;
		if (World.soldierOwner(T) == Local)
		{
			continue;
		}
		const bool bSeen = SeenBefore[T] || World.spottedBy(Local, T);
		BodyKnown[T] = bSeen;
		if (bSeen && SquadOf[T] != INDEX_NONE)
		{
			KilledInSight[SquadOf[T]] = true;
		}
	}

	Sightings.Reset();
	Sightings.SetNum(static_cast<int32>(Squads.size()));
	for (uint32 Q = 0; Q < Squads.size(); ++Q)
	{
		const simcore::Squad& S = Squads[Q];
		if (S.owner == Local)
		{
			continue; // own squads are never ghosts
		}
		FVector2f Sum = FVector2f::ZeroVector;
		int32 Seen = 0;
		bool bAnyAlive = false;
		for (uint32 M : S.members)
		{
			if (!World.soldierAlive(M))
			{
				continue;
			}
			bAnyAlive = true;
			if (World.spottedBy(Local, M))
			{
				const simcore::Vec2 P = World.soldierPosition(M);
				Sum += FVector2f(P.x, P.y);
				++Seen;
			}
		}
		FSighting& Out = Sightings[Q];
		Out.bSeen = Seen > 0;
		Out.Mean = Seen > 0 ? Sum / static_cast<float>(Seen) : FVector2f::ZeroVector;
		Out.bDiedWhileSeen = !bAnyAlive && KilledInSight[Q];
	}
	Ghosts.Step(World.tick(), Sightings);
}
} // namespace ContentionFog
