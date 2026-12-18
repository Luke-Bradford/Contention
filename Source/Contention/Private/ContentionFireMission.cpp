#include "ContentionFireMission.h"
#include "ContentionWeather.h"

#include "simcore/data.h"

namespace ContentionFireMission
{
namespace
{
float Distance(simcore::Vec2 A, simcore::Vec2 B)
{
	const float Dx = static_cast<float>(A.x) - static_cast<float>(B.x);
	const float Dy = static_cast<float>(A.y) - static_cast<float>(B.y);
	return FMath::Sqrt(Dx * Dx + Dy * Dy);
}

// The tube's he rule when the squad is an indirect squad, else null.
const simcore::HeWeaponRule* IndirectRuleOf(const simcore::World& World, uint32 Squad, uint32& OutWeapon)
{
	const uint32 Tube = TubeOf(World, Squad);
	if (Tube == simcore::kNoSoldier)
	{
		return nullptr;
	}
	OutWeapon = World.soldierWeapon(Tube);
	const simcore::HeWeaponRule* He = World.heRule(OutWeapon);
	return He && He->delivery == simcore::HeDelivery::Indirect ? He : nullptr;
}
} // namespace

bool ShowsIncomingRing(bool bOwnRound, float NearestOwnSoldierM, float SuppRadiusM, int32 StepsToLand)
{
	if (StepsToLand < 0 || StepsToLand > IncomingSteps)
	{
		return false;
	}
	if (bOwnRound)
	{
		return true; // our own fire always shows its ring: "get out of there" is for our men near it too
	}
	// NaN and negative (no own soldier) fail the comparison below.
	return NearestOwnSoldierM >= 0.f && NearestOwnSoldierM <= SuppRadiusM;
}

TArray<FIncomingRing> IncomingRings(const simcore::World& World, simcore::PlayerId Local)
{
	TArray<FIncomingRing> Out;
	const int64 Now = static_cast<int64>(World.tick());
	const uint32 Soldiers = static_cast<uint32>(World.soldierCount());
	for (const simcore::RoundInFlight& Round : World.roundsInFlight())
	{
		const int64 Steps = static_cast<int64>(Round.landTick) - Now;
		const simcore::HeWeaponRule* He = World.heRule(Round.weapon);
		if (Round.shell != simcore::Shell::HE || !He || Steps < 0 || Steps > IncomingSteps)
		{
			continue;
		}
		const bool bOwn = Round.owner == Local;
		float Nearest = -1.f;
		if (!bOwn)
		{
			for (uint32 S = 0; S < Soldiers; ++S)
			{
				if (World.soldierOwner(S) == Local && World.soldierAlive(S))
				{
					const float D = Distance(World.soldierPosition(S), Round.impact);
					Nearest = Nearest < 0.f ? D : FMath::Min(Nearest, D);
				}
			}
		}
		if (ShowsIncomingRing(bOwn, Nearest, static_cast<float>(He->suppRadiusM), static_cast<int32>(Steps)))
		{
			FIncomingRing Ring;
			Ring.At = FVector2f(static_cast<float>(Round.impact.x), static_cast<float>(Round.impact.y));
			Ring.RadiusM = static_cast<float>(He->outerM);
			Ring.Progress = 1.f - static_cast<float>(Steps) / static_cast<float>(IncomingSteps);
			Ring.bOwn = bOwn;
			Out.Add(Ring);
		}
	}
	return Out;
}

uint32 TubeOf(const simcore::World& World, uint32 Squad)
{
	if (Squad >= World.squads().size())
	{
		return simcore::kNoSoldier;
	}
	const simcore::Squad& S = World.squads()[Squad];
	if (S.leader != simcore::kNoSoldier && World.soldierAlive(S.leader))
	{
		return S.leader;
	}
	for (const uint32 M : S.members)
	{
		if (World.soldierAlive(M))
		{
			return M;
		}
	}
	return simcore::kNoSoldier;
}

bool IsIndirectSquad(const simcore::World& World, uint32 Squad)
{
	uint32 Weapon = 0;
	return IndirectRuleOf(World, Squad, Weapon) != nullptr;
}

bool ShowsButton(const simcore::World& World, TConstArrayView<uint32> Selection)
{
	for (const uint32 Q : Selection)
	{
		if (IsIndirectSquad(World, Q))
		{
			return true;
		}
	}
	return false;
}

bool InBand(const FBand& Band, float DistanceM)
{
	return DistanceM >= Band.MinM && DistanceM <= Band.MaxM; // NaN fails both
}

float SetUpSecondsOf(const simcore::World& World, uint32 Squad)
{
	uint32 Weapon = 0;
	const simcore::HeWeaponRule* He = IndirectRuleOf(World, Squad, Weapon);
	return He ? static_cast<float>(He->setupS) : 0.f;
}

bool BandOf(const simcore::World& World, const simcore::DataTables& Data, uint32 Squad, FBand& Out)
{
	uint32 Weapon = 0;
	const simcore::HeWeaponRule* He = IndirectRuleOf(World, Squad, Weapon);
	if (!He || Weapon >= Data.weapons.size())
	{
		return false;
	}
	Out.MinM = static_cast<float>(He->minRangeM);
	Out.MaxM = static_cast<float>(Data.weapons[Weapon].rangeM);
	return true;
}

FCursor Combine(TConstArrayView<FBand> Bands, TConstArrayView<float> DistancesM)
{
	FCursor Out;
	Out.bAny = Bands.Num() > 0;
	Out.bInRange = Out.bAny;
	for (int32 I = 0; I < Bands.Num(); ++I)
	{
		if (!DistancesM.IsValidIndex(I) || !InBand(Bands[I], DistancesM[I]))
		{
			Out.bInRange = false;
		}
	}
	return Out;
}

FCursor CursorFor(const simcore::World& World, const simcore::DataTables& Data, TConstArrayView<uint32> Squads, simcore::Vec2 P)
{
	TArray<FBand> Bands;
	TArray<float> Distances;
	for (const uint32 Q : Squads)
	{
		FBand Band;
		if (BandOf(World, Data, Q, Band))
		{
			Bands.Add(Band);
			Distances.Add(Distance(World.soldierPosition(TubeOf(World, Q)), P));
		}
	}
	return Combine(Bands, Distances);
}

FString CursorText(const FCursor& Cursor)
{
	if (!Cursor.bAny)
	{
		return FString();
	}
	return Cursor.bInRange ? TEXT("FIRE MISSION") : TEXT("OUT OF RANGE");
}

bool MakeOrder(const simcore::World& World, uint32 Squad, simcore::Vec2 P, simcore::Command& Out)
{
	if (!IsIndirectSquad(World, Squad))
	{
		return false; // the others ignore the click (indirect-fire.md 9)
	}
	Out.type = simcore::CommandType::FireMission;
	Out.squad = Squad;
	Out.target = P;
	Out.shell = simcore::Shell::HE;
	return true;
}

FString MissionLabel(const FLabelInput& In)
{
	if (!In.bActive)
	{
		return In.bHasRanging ? FString(TEXT("Holding")) : FString();
	}
	if (!In.bReady)
	{
		return TEXT("Setting up");
	}
	if (!In.bObserved)
	{
		return FString::Printf(TEXT("Firing blind %u left"), In.RoundsLeft);
	}
	if (In.RangedCount < In.AdjustRounds)
	{
		return FString::Printf(TEXT("Ranging %u/%u"), In.RangedCount, In.AdjustRounds);
	}
	return FString::Printf(TEXT("Firing %u left"), In.RoundsLeft);
}

bool ObservedByRange(const simcore::World& World, simcore::PlayerId Side, simcore::Vec2 P)
{
	const uint32 Soldiers = static_cast<uint32>(World.soldierCount());
	const float SightM = ContentionWeather::SightM(World.weather());
	for (uint32 O = 0; O < Soldiers; ++O)
	{
		if (World.soldierOwner(O) != Side || !World.soldierAlive(O) || World.soldierAboard(O))
		{
			continue;
		}
		// Within the eye and, under weather, within sight_m: in fog nothing beyond it is observed (weather.md 6, 4.2).
		const float Eye = ContentionWeather::ObservedRangeM(static_cast<float>(World.soldierEye(O)), SightM); // 0: air unit
		if (Eye > 0.f && Distance(World.soldierPosition(O), P) <= Eye)
		{
			return true;
		}
	}
	return false;
}

FLabelInput LabelInput(const simcore::World& World, uint32 Squad)
{
	FLabelInput Out;
	uint32 Weapon = 0;
	const simcore::HeWeaponRule* He = IndirectRuleOf(World, Squad, Weapon);
	if (!He || Squad >= World.squads().size())
	{
		return Out;
	}
	const simcore::Squad& S = World.squads()[Squad];
	Out.bActive = S.missionActive;
	Out.bHasRanging = S.hasRanging;
	Out.RangedCount = S.rangedCount;
	Out.AdjustRounds = static_cast<uint32>(FMath::Max(0, He->adjustRounds));
	Out.RoundsLeft = S.roundsLeft;
	// indirect-fire.md 3.2: the tube launches when halted and tick >= setUpTick + round(setup_s x 20).
	const int64 SetUpTicks = FMath::RoundToInt(static_cast<float>(He->setupS) * static_cast<float>(simcore::kTicksPerSecond));
	Out.bReady = !S.moving && static_cast<int64>(World.tick()) >= static_cast<int64>(S.setUpTick) + SetUpTicks;
	Out.bObserved = S.missionActive && ObservedByRange(World, S.owner, S.missionPoint);
	return Out;
}

bool ImpactNewsFor(const simcore::World& World, uint32 Squad, simcore::Vec2 I, float SuppRadiusM)
{
	if (Squad >= World.squads().size())
	{
		return false;
	}
	for (const uint32 M : World.squads()[Squad].members)
	{
		if (World.soldierAlive(M) && Distance(World.soldierPosition(M), I) <= SuppRadiusM)
		{
			return true;
		}
	}
	return false;
}
} // namespace ContentionFireMission
