// Tests for ContentionCrossingHud (crossing.md 7, U-CROSS #1257): the pure rules, then the shipped crossing scenario run
// through the game's own subsystem, its log line checked against what the sim decided.

#include "ContentionCrossingHud.h"
#include "ContentionSimSubsystem.h"
#include "Misc/AutomationTest.h"
#include "UObject/StrongObjectPtr.h"
#include "simcore/types.h"
#include "simcore/victory.h"
#include "simcore/world.h"

#if WITH_DEV_AUTOMATION_TESTS

using namespace ContentionCrossingHud;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCrossingMarksTest, "Contention.Crossing.Marks",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCrossingMarksTest::RunTest(const FString&)
{
	FWoundedInput In;
	In.Number = 1;
	In.Soldier = 7;
	In.DeadlineTick = 2400;
	In.Now = 300;
	FWoundedMark M = WoundedMarkFor(In);
	TestTrue(TEXT("pending, lying: waiting"), M.State == EWoundedState::Waiting);
	TestEqual(TEXT("ticks to his deadline"), M.TicksLeft, 2100u);
	TestEqual(TEXT("label: the countdown, as the clock"), WoundedLabel(M), FString(TEXT("W1 1:45")));
	TestFalse(TEXT("1:45 left is not urgent"), IsUrgent(M));

	In.Now = 2400 - UrgentTicks;
	TestFalse(TEXT("exactly UrgentTicks left is not urgent"), IsUrgent(WoundedMarkFor(In)));
	In.Now = 2400 - UrgentTicks + 1;
	TestTrue(TEXT("one tick under is urgent"), IsUrgent(WoundedMarkFor(In)));
	In.Now = 2399;
	TestEqual(TEXT("one tick left rounds up to 0:01"), WoundedLabel(WoundedMarkFor(In)), FString(TEXT("W1 0:01")));
	In.Now = 2500;
	TestEqual(TEXT("past the deadline (the sim has not stepped yet): 0 left"), WoundedMarkFor(In).TicksLeft, 0u);

	In.Now = 300;
	In.bCarried = true;
	TestTrue(TEXT("carried"), WoundedMarkFor(In).State == EWoundedState::Carried);
	In.AboardSquad = 3u;
	M = WoundedMarkFor(In);
	TestTrue(TEXT("aboard wins over carried (the carry ends as he boards)"), M.State == EWoundedState::Aboard);
	TestEqual(TEXT("his carrier"), M.Carrier, 3u);
	TestEqual(TEXT("still counting down"), WoundedLabel(M), FString(TEXT("W1 1:45")));

	In.bTreated = true;
	M = WoundedMarkFor(In);
	TestTrue(TEXT("treated is final, whatever else"), M.State == EWoundedState::Treated);
	TestEqual(TEXT("treated label"), WoundedLabel(M), FString(TEXT("W1 treated")));
	TestFalse(TEXT("a treated man is never urgent"), IsUrgent(M));
	In.bTreated = false;
	In.bLost = true;
	In.Number = 3;
	TestEqual(TEXT("lost label"), WoundedLabel(WoundedMarkFor(In)), FString(TEXT("W3 lost")));

	FWoundedInput Never;
	Never.Number = 4;
	Never.Now = 100000;
	M = WoundedMarkFor(Never);
	TestFalse(TEXT("deadline 0: none"), M.bHasDeadline);
	TestEqual(TEXT("no countdown"), WoundedLabel(M), FString(TEXT("W4")));
	TestFalse(TEXT("never urgent"), IsUrgent(M));

	// Counts and the panel line.
	TArray<FWoundedMark> Marks;
	for (EWoundedState S : {EWoundedState::Treated, EWoundedState::Lost, EWoundedState::Carried, EWoundedState::Treated})
	{
		FWoundedMark Mark;
		Mark.State = S;
		Marks.Add(Mark);
	}
	const FCounts Counts = CountsFor(Marks, 3);
	TestEqual(TEXT("listed"), Counts.Listed, 4);
	TestEqual(TEXT("treated"), Counts.Treated, 2);
	TestEqual(TEXT("lost"), Counts.Lost, 1);
	TestEqual(TEXT("panel line"), CountsText(Counts), FString(TEXT("Wounded treated 2 of 4 (need 3) · lost 1")));
	TestEqual(TEXT("no loss, no tail"), CountsText(CountsFor({}, 0)), FString(TEXT("Wounded treated 0 of 0 (need 0)")));

	TestEqual(TEXT("vehicle en route"), VehicleMarkText(static_cast<uint8>(simcore::World::CrossingVehicle::EnRoute)), FString(TEXT("MUST CROSS")));
	TestEqual(TEXT("vehicle across"), VehicleMarkText(static_cast<uint8>(simcore::World::CrossingVehicle::Across)), FString(TEXT("ACROSS")));
	TestEqual(TEXT("vehicle lost"), VehicleMarkText(static_cast<uint8>(simcore::World::CrossingVehicle::Lost)), FString(TEXT("LOST")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCrossingBannerTest, "Contention.Crossing.Banner",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCrossingBannerTest::RunTest(const FString&)
{
	using ContentionHud::EBannerResult;
	FCounts Counts;
	Counts.Listed = 4;
	Counts.Treated = 3;
	simcore::MatchOutcome O;
	TestFalse(TEXT("running: no banner"), BannerFor(O, 0, Counts).IsSet());
	O.state = simcore::MatchState::Won;
	O.winner = 0;
	O.reason = simcore::MatchEndReason::Crossed;
	TOptional<ContentionHud::FBanner> B = BannerFor(O, 0, Counts);
	if (TestTrue(TEXT("crossed"), B.IsSet()))
	{
		TestTrue(TEXT("ours: victory"), B->Result == EBannerResult::Victory);
		TestEqual(TEXT("title"), B->Title, FString(TEXT("Victory")));
		TestEqual(TEXT("reason with the count"), B->Reason, FString(TEXT("Across: 3 of 4 wounded treated")));
	}
	B = BannerFor(O, 1, Counts);
	TestTrue(TEXT("seen from the tank's side: defeat"), B.IsSet() && B->Result == EBannerResult::Defeat);
	const TPair<simcore::MatchEndReason, const TCHAR*> Reasons[] = {
		{simcore::MatchEndReason::VehicleLost, TEXT("Vehicle lost: 3 of 4 wounded treated")},
		{simcore::MatchEndReason::WoundedLost, TEXT("Too many wounded lost: 3 of 4 wounded treated")},
		{simcore::MatchEndReason::Time, TEXT("Out of time: 3 of 4 wounded treated")},
	};
	O.winner = 1;
	for (const TPair<simcore::MatchEndReason, const TCHAR*>& R : Reasons)
	{
		O.reason = R.Key;
		B = BannerFor(O, 0, Counts);
		TestTrue(*FString::Printf(TEXT("reason %d: defeat"), static_cast<int32>(R.Key)), B.IsSet() && B->Result == EBannerResult::Defeat);
		TestEqual(*FString::Printf(TEXT("reason %d: words"), static_cast<int32>(R.Key)), B ? B->Reason : FString(), FString(R.Value));
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCrossingCarryButtonTest, "Contention.Crossing.CarryButton",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCrossingCarryButtonTest::RunTest(const FString&)
{
	const FCarrySquad Plain;			   // nobody to carry, option off
	const FCarrySquad WoundedOff{true, false};
	const FCarrySquad WoundedOn{true, true};
	const FCarrySquad OnNoWounded{false, true}; // everyone carried aboard, or nobody hurt: the option is still on
	TestFalse(TEXT("nobody selected: hidden"), CarryButtonFor({}).bShown);
	FCarryButton B = CarryButtonFor({Plain, Plain});
	TestFalse(TEXT("nobody to carry: hidden"), B.bShown);
	TestFalse(TEXT("a hidden button is never lit"), B.bLit);
	B = CarryButtonFor({Plain, WoundedOff});
	TestTrue(TEXT("one squad with wounded: shown"), B.bShown);
	TestFalse(TEXT("its option off: not lit"), B.bLit);
	TestTrue(TEXT("a press turns it on"), CarryPressValue(B));
	B = CarryButtonFor({Plain, WoundedOn});
	TestTrue(TEXT("a squad with nobody to carry does not unlight it"), B.bLit);
	TestFalse(TEXT("a press turns it off"), CarryPressValue(B));
	B = CarryButtonFor({WoundedOn, WoundedOff});
	TestFalse(TEXT("one concerned squad off: not lit"), B.bLit);
	B = CarryButtonFor({OnNoWounded});
	TestTrue(TEXT("on with nobody left to carry: still shown, so it can be turned off"), B.bShown && B.bLit);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCrossingBattleTest, "Contention.Crossing.Battle",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// The shipped crossing scenario through the game's own start (UContentionSimSubsystem::StartBattle, as play.ps1 runs it):
// the crossing reaches the world, no commander starts, the casualty squad's CARRY reads on, its bearers carry, and with
// nobody ordered anywhere the end and the log line are the ones the scenario's own numbers give.
bool FContentionCrossingBattleTest::RunTest(const FString&)
{
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	if (!TestTrue(TEXT("map 01 crossing starts"), Subsystem->StartBattle(TEXT("greybox_01"), TEXT("crossing"))))
	{
		return false;
	}
	const simcore::World& World = *Subsystem->GetSim();
	const simcore::CrossingConfig* Crossing = World.crossing();
	if (!TestNotNull(TEXT("the game passes the crossing to the world"), Crossing))
	{
		return false;
	}
	TestTrue(TEXT("no commander (crossing.md 3)"), Subsystem->GetCommanders().empty());
	const int32 Listed = static_cast<int32>(Crossing->wounded.size());
	if (!TestTrue(TEXT("listed wounded"), Listed > 0 && Crossing->deadlineTicks.size() == Crossing->wounded.size()
			&& !Crossing->vehicles.empty()))
	{
		return false;
	}
	// The scenario's squads spawn in the first step (submitScenario queues SpawnSquad commands for tick 0).
	Subsystem->Tick(static_cast<float>(simcore::kTickSeconds));
	if (!TestEqual(TEXT("one step run"), World.tick(), 1u))
	{
		return false;
	}
	TArray<FWoundedMark> Marks = WoundedMarks(World);
	TestEqual(TEXT("one mark per listed man"), Marks.Num(), Listed);
	TestTrue(TEXT("each listed man exists"), !Marks.ContainsByPredicate([](const FWoundedMark& M) { return M.Soldier == MAX_uint32; }));
	TestEqual(TEXT("W1's countdown: his deadline less the tick"), Marks.Num() > 0 ? Marks[0].TicksLeft : 0u,
		Crossing->deadlineTicks[0] - World.tick());

	// The casualty squad (the squad of W1) starts with carry on and wounded to carry (crossing.md 5.1); its CARRY is lit.
	const uint32 CasualtySquad = Crossing->wounded[0].squad;
	const FCarrySquad Casualty = CarrySquadFor(World, CasualtySquad);
	TestTrue(TEXT("the casualty squad has wounded to carry"), Casualty.bWounded);
	TestTrue(TEXT("and carry on"), Casualty.bOn);
	TestTrue(TEXT("its CARRY button is lit"), CarryButtonFor({Casualty}).bLit);
	TestFalse(TEXT("the listed vehicle is not concerned"), CarrySquadFor(World, Crossing->vehicles[0]).Concerned());
	TestFalse(TEXT("a bad squad index is not concerned"), CarrySquadFor(World, MAX_uint32).Concerned());

	// 10 s on: the bearers have lifted their men (3 s to walk, 2 s to lift, crossing.md 5.3). Each mark says Carried exactly
	// when the sim's bearer is carrying, and at least one is.
	for (int32 Frame = 0; Frame < 20; ++Frame)
	{
		Subsystem->Tick(0.5f); // ten sim steps each
	}
	Marks = WoundedMarks(World);
	int32 Carried = 0;
	for (int32 I = 0; I < Marks.Num(); ++I)
	{
		const uint32 W = World.crossingSoldier(static_cast<uint32>(I));
		const uint32 Bearer = W < World.soldierCount() ? World.soldierCarriedBy(W) : simcore::kNoSoldier;
		const bool bSimCarried = Bearer < World.soldierCount() && World.soldierCarryPhase(Bearer) == simcore::CarryPhase::Carrying;
		TestEqual(*FString::Printf(TEXT("W%d carried as the sim has him"), I + 1), Marks[I].State == EWoundedState::Carried, bSimCarried);
		Carried += bSimCarried ? 1 : 0;
	}
	TestTrue(TEXT("a bearer carries by 10 s"), Carried > 0);

	// Nobody moves and the tank cannot see the start (crossing.md 2), so nobody is treated and the vehicle is not lost:
	// each man dies at his deadline, and the match ends on the first deadline tick that leaves fewer than wounded_needed.
	uint32 EndTick = 0;
	for (const uint32 T : Crossing->deadlineTicks)
	{
		int32 LostBy = 0;
		for (const uint32 D : Crossing->deadlineTicks)
		{
			LostBy += D > 0 && D <= T ? 1 : 0;
		}
		if (T > 0 && Listed - LostBy < static_cast<int32>(Crossing->woundedNeeded) && (EndTick == 0 || T < EndTick))
		{
			EndTick = T;
		}
	}
	if (!TestTrue(TEXT("the shipped numbers end on a deadline before the time limit"), EndTick > 0 && EndTick < Crossing->timeLimitTicks))
	{
		return false;
	}
	FString Expected = FString::Printf(TEXT("crossing won player %u reason wounded_lost tick %u wounded"),
		static_cast<uint32>(Crossing->other), EndTick);
	for (int32 I = 0; I < Listed; ++I)
	{
		const uint32 D = Crossing->deadlineTicks[I];
		Expected += D > 0 && D <= EndTick ? FString::Printf(TEXT(" W%d:lost@%u"), I + 1, D) : FString::Printf(TEXT(" W%d:pending"), I + 1);
	}
	Expected += TEXT(" vehicles");
	for (const uint32 V : Crossing->vehicles)
	{
		Expected += FString::Printf(TEXT(" %u:enroute"), V);
	}
	for (int32 Frame = 0; Frame < 4000 && !Subsystem->IsMatchOver(); ++Frame)
	{
		Subsystem->Tick(0.5f);
	}
	TestTrue(TEXT("the match is over"), Subsystem->IsMatchOver());
	TestEqual(TEXT("the log line"), CrossingLine(World), Expected);
	Marks = WoundedMarks(World);
	const FCounts Counts = CountsFor(Marks, static_cast<int32>(Crossing->woundedNeeded));
	const TOptional<ContentionHud::FBanner> Banner = BannerFor(World.matchOutcome(), Crossing->side, Counts);
	if (TestTrue(TEXT("a banner"), Banner.IsSet()))
	{
		TestTrue(TEXT("the crossing side lost"), Banner->Result == ContentionHud::EBannerResult::Defeat);
		TestEqual(TEXT("why, with the count"), Banner->Reason,
			FString::Printf(TEXT("Too many wounded lost: 0 of %d wounded treated"), Listed));
	}
	if (Marks.Num() > 0)
	{
		// The countdown of a man still pending stops at the end tick, as the clock does.
		const FWoundedMark& Last = Marks.Last();
		const uint32 D = Crossing->deadlineTicks.back();
		if (Last.State != EWoundedState::Lost && D > EndTick)
		{
			TestEqual(TEXT("a pending man's countdown stops at the end"), Last.TicksLeft, D - EndTick);
		}
	}
	TestTrue(TEXT("a world without a crossing has no line"),
		Subsystem->StartBattle(TEXT("greybox_01"), TEXT("slice")) && CrossingLine(*Subsystem->GetSim()).IsEmpty());
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
