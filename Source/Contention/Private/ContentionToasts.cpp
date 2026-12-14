// The event feed's own sources (#140, docs/design/hud.md 9.2). See ContentionToasts.h.

#include "ContentionToasts.h"

#include "ContentionFireMission.h"
#include "ContentionFog.h"
#include "simcore/world.h"

namespace ContentionToasts
{
bool FQuietGapRule::Note(uint32 Key, uint32 Tick, uint32 QuietTicks)
{
	if (static_cast<int32>(Key) >= Last.Num())
	{
		const int32 Old = Last.Num();
		Last.SetNum(static_cast<int32>(Key) + 1);
		for (int32 I = Old; I < Last.Num(); ++I)
		{
			Last[I] = -1;
		}
	}
	const int64 Before = Last[Key];
	Last[Key] = FMath::Max<int64>(Before, Tick);
	if (Before < 0)
	{
		return true;
	}
	// Steps strictly between the last occurrence and this one, none of which had one.
	return static_cast<int64>(Tick) - Before - 1 >= static_cast<int64>(QuietTicks);
}

FString EnemyWord(simcore::UnitClass Class, simcore::UnitRole Role)
{
	using simcore::UnitClass;
	using simcore::UnitRole;
	switch (Class)
	{
	case UnitClass::Mbt: return TEXT("tank");
	case UnitClass::Ifv: return TEXT("IFV");
	case UnitClass::Apc: return TEXT("APC");
	case UnitClass::Infantry:
		return Role == UnitRole::AntiTank ? TEXT("anti-tank team")
			: Role == UnitRole::MachineGun ? TEXT("machine-gun team")
										   : TEXT("infantry squad");
	case UnitClass::Engineer: return TEXT("infantry squad");
	// Any other class: its id in units.csv (simcore's kUnitClasses).
	case UnitClass::Truck: return TEXT("truck");
	case UnitClass::Helicopter: return TEXT("helicopter");
	case UnitClass::Artillery: return TEXT("artillery");
	case UnitClass::AirDefence: return TEXT("aa");
	case UnitClass::Drone: return TEXT("drone");
	}
	return TEXT("unit");
}

FString UnderFireText(const FString& Squad)
{
	return Squad + TEXT(" under fire");
}

FString BrokenText(const FString& Squad)
{
	return Squad + TEXT(" broken: falling back");
}

FString RalliedText(const FString& Squad)
{
	return Squad + TEXT(" rallied");
}

FString LostText(const FString& Squad)
{
	return Squad + TEXT(" lost");
}

FString ContactText(const FString& Squad)
{
	return FString::Printf(TEXT("%s: contact"), *Squad);
}

FString ShellfireText(const FString& Squad)
{
	return Squad + TEXT(" under shellfire");
}

FString EnemySpottedText(const FString& Word)
{
	return TEXT("Enemy ") + Word + TEXT(" spotted");
}

FString EnemyDestroyedText(const FString& Word)
{
	return TEXT("Enemy ") + Word + TEXT(" destroyed");
}

void FNewsTracker::Reset()
{
	UnderFire.Reset();
	Shellfire.Reset();
	Shelled.Reset();
	VehicleSeen.Reset();
	Reported.Reset();
	EmptiedBy.Reset();
	SeenKill.Reset();
}

namespace
{
FVector2f At(const simcore::World& World, uint32 Soldier)
{
	const simcore::Vec2 P = World.soldierPosition(Soldier);
	return FVector2f(static_cast<float>(P.x), static_cast<float>(P.y));
}

bool AnyAlive(const simcore::World& World, const simcore::Squad& Squad)
{
	for (uint32 M : Squad.members)
	{
		if (World.soldierAlive(M))
		{
			return true;
		}
	}
	return false;
}
} // namespace

void FNewsTracker::AfterStep(const simcore::World& World, simcore::PlayerId Local, const ContentionFog::FFogMemory& Fog,
	TConstArrayView<simcore::CombatEvent> Events, uint32 Tick, const FNewsRules& Rules, TArray<FNews>& Out)
{
	using simcore::CombatEventType;
	const std::vector<simcore::Squad>& Squads = World.squads();
	const uint32 SquadCount = static_cast<uint32>(Squads.size());
	const uint32 Soldiers = static_cast<uint32>(World.soldierCount());
	Reported.SetNum(static_cast<int32>(SquadCount)); // new squads (crews that bailed out) start unreported
	EmptiedBy.Init(INDEX_NONE, static_cast<int32>(SquadCount));
	SeenKill.Init(false, static_cast<int32>(SquadCount));
	Shelled.Init(false, static_cast<int32>(SquadCount));
	Contacted.Init(false, static_cast<int32>(SquadCount));
	const auto Leader = [&](uint32 Q) {
		const uint32 L = Squads[Q].leader;
		return L < Soldiers ? L : (Squads[Q].members.empty() ? 0u : Squads[Q].members.front());
	};
	const auto Own = [&](uint32 Q) { return Squads[Q].owner == Local; };

	// indirect-fire.md 9: an indirect HE Impact within supp_radius_m of an own squad's member is that squad's "under
	// shellfire", the first or after the quiet gap, and it replaces the squad's under fire line for this step.
	for (const simcore::CombatEvent& E : Events)
	{
		const simcore::HeWeaponRule* He = E.type == CombatEventType::Impact && E.indirect && E.shell == simcore::Shell::HE
			? World.heRule(E.weapon)
			: nullptr;
		if (!He)
		{
			continue;
		}
		for (uint32 Q = 0; Q < SquadCount; ++Q)
		{
			if (Own(Q) && ContentionFireMission::ImpactNewsFor(World, Q, E.at, static_cast<float>(He->suppRadiusM))
				&& Shellfire.Note(Q, Tick, Rules.UnderFireQuietTicks))
			{
				const uint32 L = Leader(Q);
				Out.Add({ENews::Shellfire, Q, L, L < Soldiers ? At(World, L) : FVector2f(static_cast<float>(E.at.x), static_cast<float>(E.at.y)), Tick});
				Shelled[Q] = true;
			}
		}
	}

	// drills.md 10 H-3: an own squad's ContactReact is news every time (the sim already waits react.fresh_s of quiet), and
	// its under fire line of the same step does not go out (the quiet gap is still noted, so it does not come right after).
	for (const simcore::CombatEvent& E : Events)
	{
		if (E.type == CombatEventType::ContactReact && E.squad < SquadCount && Own(E.squad) && !Contacted[E.squad])
		{
			const uint32 L = Leader(E.squad);
			Out.Add({ENews::Contact, E.squad, L, L < Soldiers ? At(World, L) : FVector2f(static_cast<float>(E.at.x), static_cast<float>(E.at.y)), Tick});
			Contacted[E.squad] = true;
		}
	}

	for (const simcore::CombatEvent& E : Events)
	{
		switch (E.type)
		{
		case CombatEventType::Shot:
		{
			if (E.target >= Soldiers || World.soldierOwner(E.target) != Local)
			{
				break;
			}
			const uint32 Q = World.soldierSquad(E.target);
			if (Q < SquadCount && !Shelled[Q] && UnderFire.Note(Q, Tick, Rules.UnderFireQuietTicks) && !Contacted[Q])
			{
				const uint32 L = Leader(Q);
				Out.Add({ENews::UnderFire, Q, L, L < Soldiers ? At(World, L) : At(World, E.target), Tick});
			}
			break;
		}
		case CombatEventType::SquadBroken:
		case CombatEventType::SquadRallied:
		{
			if (E.squad >= SquadCount || !Own(E.squad))
			{
				break;
			}
			const uint32 L = Leader(E.squad);
			if (L < Soldiers)
			{
				Out.Add({E.type == CombatEventType::SquadBroken ? ENews::Broken : ENews::Rallied, E.squad, L, At(World, L), Tick});
			}
			break;
		}
		case CombatEventType::Kill:
		{
			if (E.target >= Soldiers)
			{
				break;
			}
			const uint32 Q = World.soldierSquad(E.target);
			if (Q < SquadCount)
			{
				EmptiedBy[Q] = static_cast<int32>(E.target);
				// hud.md 8.2's seen kill, as the fog memory decides it (spotted before the step, or after it).
				SeenKill[Q] = SeenKill[Q] || (!Own(Q) && Fog.SeenDuringStep(World, Local, E.target));
			}
			break;
		}
		default:
			break;
		}
	}

	// Squads a Kill of this step left with no living member: own ones lost, enemy ones destroyed in sight.
	for (uint32 Q = 0; Q < SquadCount; ++Q)
	{
		if (EmptiedBy[Q] == INDEX_NONE || Reported[Q] || AnyAlive(World, Squads[Q]))
		{
			continue;
		}
		const uint32 Last = static_cast<uint32>(EmptiedBy[Q]);
		if (Own(Q))
		{
			Reported[Q] = true;
			Out.Add({ENews::SquadLost, Q, Last, At(World, Last), Tick});
		}
		else if (SeenKill[Q])
		{
			Reported[Q] = true;
			Out.Add({ENews::EnemyDestroyed, Q, Last, At(World, Last), Tick});
		}
	}

	// Enemy vehicles the local side spots now: news the first time, or after the unspotted gap.
	for (uint32 I = 0; I < Soldiers; ++I)
	{
		if (World.soldierOwner(I) == Local || !World.soldierIsVehicle(I) || !World.soldierAlive(I)
			|| !World.spottedBy(Local, I))
		{
			continue;
		}
		if (VehicleSeen.Note(I, Tick, Rules.EnemyVehicleUnspottedTicks))
		{
			Out.Add({ENews::EnemySpotted, World.soldierSquad(I), I, At(World, I), Tick});
		}
	}
}
} // namespace ContentionToasts
