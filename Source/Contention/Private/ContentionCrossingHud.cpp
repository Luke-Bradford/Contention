#include "ContentionCrossingHud.h"

#include "simcore/victory.h"
#include "simcore/world.h"

namespace ContentionCrossingHud
{
FString CrossingLine(const simcore::World& World)
{
	const simcore::CrossingConfig* Crossing = World.crossing();
	if (!Crossing)
	{
		return FString();
	}
	// simcli prints, in order (simcore/tools/simcli/main.cpp, `if (crossing) { // #1255`):
	//   std::printf("crossing %s", kState[std::size_t(o.state)]);
	//   std::printf(" player %u reason %s tick %u", unsigned(o.winner), kReason[std::size_t(o.reason)], o.endTick);  (won only)
	//   std::printf(" wounded");  then " W%zu:pending" or " W%zu:%s@%u" ("treated" / "lost") per man,
	//   std::printf(" vehicles");  then " %u:%s" (crossing->vehicles[k]; "across" / "lost" / "enroute") per vehicle.
	// Its kState and kReason tables, in MatchState and MatchEndReason order (both "stored value; append only"):
	static constexpr const TCHAR* States[] = {TEXT("running"), TEXT("won"), TEXT("draw")};
	static constexpr const TCHAR* Reasons[] = {TEXT("none"), TEXT("annihilation"), TEXT("tickets"), TEXT("time"), TEXT("crossed"),
		TEXT("vehicle_lost"), TEXT("wounded_lost")};
	static_assert(static_cast<int32>(simcore::MatchEndReason::WoundedLost) + 1 == UE_ARRAY_COUNT(Reasons),
		"one word per MatchEndReason");
	static_assert(static_cast<int32>(simcore::MatchState::Draw) + 1 == UE_ARRAY_COUNT(States), "one word per MatchState");
	const simcore::MatchOutcome& O = World.matchOutcome();
	const int32 State = static_cast<int32>(O.state);
	const int32 Reason = static_cast<int32>(O.reason);
	FString Line = FString::Printf(TEXT("crossing %s"), State < UE_ARRAY_COUNT(States) ? States[State] : TEXT("?"));
	if (O.state == simcore::MatchState::Won)
	{
		Line += FString::Printf(TEXT(" player %u reason %s tick %u"), static_cast<uint32>(O.winner),
			Reason < UE_ARRAY_COUNT(Reasons) ? Reasons[Reason] : TEXT("?"), O.endTick);
	}
	Line += TEXT(" wounded");
	const std::span<const simcore::CrossingWoundedStatus> Wounded = World.crossingWounded();
	for (size_t I = 0; I < Wounded.size(); ++I)
	{
		const simcore::CrossingWoundedStatus& St = Wounded[I];
		if (St.state == simcore::CrossingWoundedState::Pending)
		{
			Line += FString::Printf(TEXT(" W%llu:pending"), static_cast<unsigned long long>(I + 1));
		}
		else
		{
			Line += FString::Printf(TEXT(" W%llu:%s@%u"), static_cast<unsigned long long>(I + 1),
				St.state == simcore::CrossingWoundedState::Treated ? TEXT("treated") : TEXT("lost"), St.tick);
		}
	}
	Line += TEXT(" vehicles");
	for (uint32 K = 0; K < Crossing->vehicles.size(); ++K)
	{
		const simcore::World::CrossingVehicle V = World.crossingVehicleState(K);
		Line += FString::Printf(TEXT(" %u:%s"), Crossing->vehicles[K],
			V == simcore::World::CrossingVehicle::Across ? TEXT("across")
			: V == simcore::World::CrossingVehicle::Lost ? TEXT("lost")
														 : TEXT("enroute"));
	}
	return Line;
}

FWoundedMark WoundedMarkFor(const FWoundedInput& In)
{
	FWoundedMark Out;
	Out.Number = In.Number;
	Out.Soldier = In.Soldier;
	Out.bHasDeadline = In.DeadlineTick > 0;
	if (In.bTreated || In.bLost)
	{
		Out.State = In.bTreated ? EWoundedState::Treated : EWoundedState::Lost;
		return Out;
	}
	Out.State = In.AboardSquad ? EWoundedState::Aboard : In.bCarried ? EWoundedState::Carried : EWoundedState::Waiting;
	Out.Carrier = In.AboardSquad ? *In.AboardSquad : MAX_uint32;
	Out.TicksLeft = Out.bHasDeadline && In.DeadlineTick > In.Now ? In.DeadlineTick - In.Now : 0;
	return Out;
}

TArray<FWoundedMark> WoundedMarks(const simcore::World& World)
{
	TArray<FWoundedMark> Out;
	const simcore::CrossingConfig* Crossing = World.crossing();
	if (!Crossing)
	{
		return Out;
	}
	const simcore::MatchOutcome& O = World.matchOutcome();
	const uint32 Now = O.state == simcore::MatchState::Running ? World.tick() : O.endTick;
	const std::span<const simcore::CrossingWoundedStatus> Status = World.crossingWounded();
	for (uint32 I = 0; I < Status.size(); ++I)
	{
		FWoundedInput In;
		In.Number = static_cast<int32>(I) + 1;
		In.bTreated = Status[I].state == simcore::CrossingWoundedState::Treated;
		In.bLost = Status[I].state == simcore::CrossingWoundedState::Lost;
		In.DeadlineTick = I < Crossing->deadlineTicks.size() ? Crossing->deadlineTicks[I] : 0;
		In.Now = Now;
		const uint32 Soldier = World.crossingSoldier(I);
		if (Soldier != simcore::kNoSoldier && Soldier < World.soldierCount())
		{
			In.Soldier = Soldier;
			const uint32 Bearer = World.soldierCarriedBy(Soldier);
			In.bCarried = Bearer != simcore::kNoSoldier && Bearer < World.soldierCount()
				&& World.soldierCarryPhase(Bearer) == simcore::CarryPhase::Carrying;
			if (const std::optional<std::uint32_t> Aboard = World.soldierAboard(Soldier))
			{
				In.AboardSquad = *Aboard;
			}
		}
		Out.Add(WoundedMarkFor(In));
	}
	return Out;
}

FString WoundedLabel(const FWoundedMark& Mark)
{
	const FString Name = FString::Printf(TEXT("W%d"), Mark.Number);
	switch (Mark.State)
	{
	case EWoundedState::Treated:
		return Name + TEXT(" treated");
	case EWoundedState::Lost:
		return Name + TEXT(" lost");
	case EWoundedState::Waiting:
	case EWoundedState::Carried:
	case EWoundedState::Aboard:
		break;
	}
	return Mark.bHasDeadline ? Name + TEXT(" ") + ContentionHud::ClockText(Mark.TicksLeft) : Name;
}

bool IsUrgent(const FWoundedMark& Mark)
{
	const bool bPending = Mark.State != EWoundedState::Treated && Mark.State != EWoundedState::Lost;
	return bPending && Mark.bHasDeadline && Mark.TicksLeft < UrgentTicks;
}

FCarrySquad CarrySquadFor(const simcore::World& World, uint32 Squad)
{
	FCarrySquad Out;
	if (Squad >= World.squads().size())
	{
		return Out;
	}
	Out.bOn = World.squadCarry(Squad);
	for (const uint32 M : World.squads()[Squad].members)
	{
		Out.bWounded = Out.bWounded || (M < World.soldierCount() && World.soldierWounded(M) && !World.soldierAboard(M));
	}
	return Out;
}

FCarryButton CarryButtonFor(TConstArrayView<FCarrySquad> Selected)
{
	FCarryButton Out;
	Out.bLit = true;
	for (const FCarrySquad& S : Selected)
	{
		if (S.Concerned())
		{
			Out.bShown = true;
			Out.bLit = Out.bLit && S.bOn;
		}
	}
	Out.bLit = Out.bLit && Out.bShown; // a hidden button is never lit
	return Out;
}

FCounts CountsFor(TConstArrayView<FWoundedMark> Marks, int32 Needed)
{
	FCounts Out;
	Out.Listed = Marks.Num();
	Out.Needed = Needed;
	for (const FWoundedMark& M : Marks)
	{
		Out.Treated += M.State == EWoundedState::Treated ? 1 : 0;
		Out.Lost += M.State == EWoundedState::Lost ? 1 : 0;
	}
	return Out;
}

FString CountsText(const FCounts& Counts)
{
	FString Text = FString::Printf(TEXT("Wounded treated %d of %d (need %d)"), Counts.Treated, Counts.Listed, Counts.Needed);
	if (Counts.Lost > 0)
	{
		Text += FString::Printf(TEXT(" · lost %d"), Counts.Lost);
	}
	return Text;
}

FString VehicleMarkText(uint8 CrossingVehicleState)
{
	switch (static_cast<simcore::World::CrossingVehicle>(CrossingVehicleState))
	{
	case simcore::World::CrossingVehicle::Across:
		return TEXT("ACROSS");
	case simcore::World::CrossingVehicle::Lost:
		return TEXT("LOST");
	case simcore::World::CrossingVehicle::EnRoute:
		break;
	}
	return TEXT("MUST CROSS");
}

TOptional<ContentionHud::FBanner> BannerFor(const simcore::MatchOutcome& Outcome, uint32 LocalPlayer, const FCounts& Counts)
{
	using ContentionHud::EBannerResult;
	using simcore::MatchEndReason;
	if (Outcome.state == simcore::MatchState::Running)
	{
		return {};
	}
	const TCHAR* Why = TEXT("Out of time"); // MatchEndReason::Time, and anything a crossing does not set
	switch (Outcome.reason)
	{
	case MatchEndReason::Crossed:
		Why = TEXT("Across");
		break;
	case MatchEndReason::VehicleLost:
		Why = TEXT("Vehicle lost");
		break;
	case MatchEndReason::WoundedLost:
		Why = TEXT("Too many wounded lost");
		break;
	case MatchEndReason::None:
	case MatchEndReason::Annihilation:
	case MatchEndReason::Tickets:
	case MatchEndReason::Time:
		break;
	}
	const FString Reason = FString::Printf(TEXT("%s: %d of %d wounded treated"), Why, Counts.Treated, Counts.Listed);
	if (Outcome.state == simcore::MatchState::Draw) // a crossing never draws (crossing.md 4.2); shown as the sim says
	{
		return ContentionHud::FBanner{EBannerResult::Draw, TEXT("Draw"), Reason};
	}
	const bool bWon = Outcome.winner == LocalPlayer;
	return ContentionHud::FBanner{bWon ? EBannerResult::Victory : EBannerResult::Defeat, bWon ? TEXT("Victory") : TEXT("Defeat"),
		Reason};
}
} // namespace ContentionCrossingHud
