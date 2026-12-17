#include "ContentionFireMission.h"
#include "ContentionSimSubsystem.h"
#include "ContentionToasts.h"
#include "Misc/AutomationTest.h"
#include "UObject/StrongObjectPtr.h"
#include "simcore/command.h"
#include "simcore/world.h"

#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.FireMission;Quit"
// -unattended -nullrhi -nosplash -log
// T-HUD style tests for the fire mission presentation (docs/design/indirect-fire.md 9, #188): the armed cursor's colour from
// range, the card's words, the incoming-ring condition, and the order, the labels, the rings and the shellfire news against
// a real mortar section on the open plain. The order bar button's layout is checked with the other buttons
// (Contention.Hud.PanelLayout), its key with Contention.Hud.OrderSettings.

using namespace ContentionFireMission;

namespace
{
bool Spawn(UContentionSimSubsystem& Subsystem, const char* UnitId, simcore::PlayerId Player, float X, float Y, uint32* OutSquad = nullptr)
{
	const simcore::DataTables& Data = *Subsystem.GetData();
	simcore::Command Cmd;
	Cmd.type = simcore::CommandType::SpawnSquad;
	Cmd.player = Player;
	Cmd.unitType = simcore::kNoUnitType;
	for (uint32 U = 0; U < Data.units.size(); ++U)
	{
		Cmd.unitType = Data.units[U].id == UnitId ? U : Cmd.unitType;
	}
	Cmd.target = {X, Y};
	const size_t Before = Subsystem.GetSim()->squads().size();
	const bool bOk = Cmd.unitType != simcore::kNoUnitType && Subsystem.SubmitOrder(Cmd, 1) != 0;
	if (bOk)
	{
		Subsystem.Tick(0.1f); // the spawn runs on the next step
		if (OutSquad)
		{
			*OutSquad = static_cast<uint32>(Before);
		}
	}
	return bOk && Subsystem.GetSim()->squads().size() > Before;
}

void RunSeconds(UContentionSimSubsystem& Subsystem, float Seconds)
{
	for (float T = 0.f; T < Seconds; T += 0.25f)
	{
		Subsystem.Tick(0.25f);
	}
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionFireMissionIncomingTest, "Contention.FireMission.IncomingRule",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionFireMissionIncomingTest::RunTest(const FString&)
{
	// indirect-fire.md 9: the last 40 steps; an enemy round only within supp_radius_m of an own soldier; own rounds always.
	TestEqual(TEXT("the window is 40 steps"), IncomingSteps, 40);
	TestTrue(TEXT("enemy, 40 steps out, inside the radius"), ShowsIncomingRing(false, 20.f, 35.f, 40));
	TestFalse(TEXT("enemy, 41 steps out: not yet"), ShowsIncomingRing(false, 20.f, 35.f, 41));
	TestTrue(TEXT("enemy, landing this step"), ShowsIncomingRing(false, 20.f, 35.f, 0));
	TestFalse(TEXT("already landed"), ShowsIncomingRing(false, 20.f, 35.f, -1));
	TestTrue(TEXT("exactly on the radius counts"), ShowsIncomingRing(false, 35.f, 35.f, 10));
	TestFalse(TEXT("just outside the radius: no leak of enemy fire plans"), ShowsIncomingRing(false, 35.01f, 35.f, 10));
	TestFalse(TEXT("no own soldier at all"), ShowsIncomingRing(false, -1.f, 35.f, 10));
	TestFalse(TEXT("NaN distance"), ShowsIncomingRing(false, std::numeric_limits<float>::quiet_NaN(), 35.f, 10));
	TestTrue(TEXT("own round: always, far from every man"), ShowsIncomingRing(true, 900.f, 35.f, 25));
	TestTrue(TEXT("own round, no own soldier left"), ShowsIncomingRing(true, -1.f, 35.f, 25));
	TestFalse(TEXT("own round, 41 steps out"), ShowsIncomingRing(true, 0.f, 35.f, 41));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionFireMissionCursorTest, "Contention.FireMission.Cursor",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionFireMissionCursorTest::RunTest(const FString&)
{
	// The armed cursor is white inside every selected squad's band (both ends inclusive), red with OUT OF RANGE otherwise.
	const FBand A{80.f, 5000.f};
	const FBand B{150.f, 3000.f};
	TestTrue(TEXT("exactly the minimum is fine (an 81 at 80 m)"), InBand(A, 80.f));
	TestFalse(TEXT("inside the minimum"), InBand(A, 79.9f));
	TestTrue(TEXT("exactly the maximum"), InBand(A, 5000.f));
	TestFalse(TEXT("beyond the maximum"), InBand(A, 5000.1f));
	TestFalse(TEXT("NaN"), InBand(A, std::numeric_limits<float>::quiet_NaN()));

	const FBand One[] = {A};
	const float InA[] = {1000.f};
	const FCursor White = Combine(One, InA);
	TestTrue(TEXT("one squad in range"), White.bAny && White.bInRange);
	TestEqual(TEXT("its text"), CursorText(White), FString(TEXT("FIRE MISSION")));

	const float OutA[] = {60.f};
	const FCursor Red = Combine(One, OutA);
	TestTrue(TEXT("one squad too close"), Red.bAny && !Red.bInRange);
	TestEqual(TEXT("its text"), CursorText(Red), FString(TEXT("OUT OF RANGE")));

	const FBand Two[] = {A, B};
	const float Mixed[] = {1000.f, 100.f}; // the second squad is inside its minimum
	TestFalse(TEXT("white only inside every squad's band"), Combine(Two, Mixed).bInRange);
	const float Both[] = {1000.f, 2000.f};
	TestTrue(TEXT("both inside"), Combine(Two, Both).bInRange);
	const float Short[] = {1000.f}; // a missing distance is not a pass
	TestFalse(TEXT("a squad with no distance fails"), Combine(Two, Short).bInRange);

	const FCursor None = Combine({}, {});
	TestFalse(TEXT("no indirect squad: nothing drawn"), None.bAny);
	TestTrue(TEXT("and no text"), CursorText(None).IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionFireMissionLabelsTest, "Contention.FireMission.Labels",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionFireMissionLabelsTest::RunTest(const FString&)
{
	// indirect-fire.md 9: Setting up / Ranging k/n / Firing N left / Firing blind N left / Holding.
	FLabelInput In;
	TestTrue(TEXT("no mission yet: no label"), MissionLabel(In).IsEmpty());
	In.bHasRanging = true;
	TestEqual(TEXT("mission over, ranging kept"), MissionLabel(In), FString(TEXT("Holding")));

	In = FLabelInput();
	In.bActive = true;
	In.bHasRanging = true;
	In.bObserved = true;
	In.AdjustRounds = 2;
	In.RoundsLeft = 10;
	In.bReady = false;
	TestEqual(TEXT("before the tube is ready"), MissionLabel(In), FString(TEXT("Setting up")));
	In.bObserved = false;
	TestEqual(TEXT("setting up wins over blind"), MissionLabel(In), FString(TEXT("Setting up")));

	In.bReady = true;
	In.bObserved = true;
	TestEqual(TEXT("observed, no round ranged yet"), MissionLabel(In), FString(TEXT("Ranging 0/2")));
	In.RangedCount = 1;
	TestEqual(TEXT("one ranged"), MissionLabel(In), FString(TEXT("Ranging 1/2")));
	In.RangedCount = 2;
	TestEqual(TEXT("ranged in: firing for effect"), MissionLabel(In), FString(TEXT("Firing 10 left")));
	In.RoundsLeft = 7;
	TestEqual(TEXT("rounds left count down"), MissionLabel(In), FString(TEXT("Firing 7 left")));

	In.bObserved = false;
	TestEqual(TEXT("P not observed"), MissionLabel(In), FString(TEXT("Firing blind 7 left")));
	In.RangedCount = 0;
	TestEqual(TEXT("blind fire never ranges"), MissionLabel(In), FString(TEXT("Firing blind 7 left")));

	In.bObserved = true;
	In.AdjustRounds = 0; // the guided mortar: on target from the first round
	TestEqual(TEXT("n = 0: no ranging"), MissionLabel(In), FString(TEXT("Firing 7 left")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionFireMissionBattleTest, "Contention.FireMission.Battle",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// An own mortar section (and a rifle squad that is not one) on the open plain: the button follows the selection, the order
// goes to the mortar only, the cursor reads the section's band, and the card's words follow the sim through set-up,
// ranging, a blind mission and its end.
bool FContentionFireMissionBattleTest::RunTest(const FString&)
{
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	if (!TestTrue(TEXT("the open plain starts"),
			Subsystem->StartBattle(UContentionSimSubsystem::LookDevMap, UContentionSimSubsystem::DefaultScenario)))
	{
		return false;
	}
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	uint32 Mortar = 0;
	uint32 Rifle = 0;
	if (!TestTrue(TEXT("spawned"), Spawn(*Subsystem, "psa_mortar_team", Local, -400.f, -400.f, &Mortar)
			&& Spawn(*Subsystem, "psa_rifle_squad", Local, -380.f, -400.f, &Rifle)))
	{
		return false;
	}
	const simcore::World& World = *Subsystem->GetSim();
	const simcore::DataTables& Data = *Subsystem->GetData();

	// Button and order.
	TestTrue(TEXT("a mortar section is an indirect squad"), IsIndirectSquad(World, Mortar));
	TestFalse(TEXT("a rifle squad is not"), IsIndirectSquad(World, Rifle));
	TestTrue(TEXT("the button shows for the mortar"), ShowsButton(World, TArray<uint32>{Mortar}));
	TestTrue(TEXT("... in a mixed selection"), ShowsButton(World, TArray<uint32>{Rifle, Mortar}));
	TestFalse(TEXT("... not for the rifle squad alone"), ShowsButton(World, TArray<uint32>{Rifle}));
	TestFalse(TEXT("... not for nothing"), ShowsButton(World, TArray<uint32>()));
	simcore::Command Cmd;
	TestFalse(TEXT("the rifle squad ignores the click"), MakeOrder(World, Rifle, simcore::Vec2{0, 0}, Cmd));
	TestTrue(TEXT("the mortar takes it"), MakeOrder(World, Mortar, simcore::Vec2{-400, -100}, Cmd));
	TestTrue(TEXT("a HE FireMission at P"), Cmd.type == simcore::CommandType::FireMission && Cmd.shell == simcore::Shell::HE
			&& Cmd.squad == Mortar && Cmd.target.x == -400 && Cmd.target.y == -100);

	// The cursor reads the weapon's own band: min_range_m to range_m.
	FBand Band;
	if (!TestTrue(TEXT("the section has a band"), BandOf(World, Data, Mortar, Band)))
	{
		return false;
	}
	const TArray<uint32> Both = {Rifle, Mortar};
	const simcore::Vec2 Tube = World.soldierPosition(TubeOf(World, Mortar));
	const auto At = [&](float DistanceM) { return simcore::Vec2{Tube.x, Tube.y + DistanceM}; };
	TestTrue(TEXT("the shipped 81 mm: 80 m minimum"), FMath::IsNearlyEqual(Band.MinM, 80.f));
	TestTrue(TEXT("midway: white"), CursorFor(World, Data, Both, At(500.f)).bInRange);
	TestTrue(TEXT("exactly the minimum: white"), CursorFor(World, Data, Both, At(Band.MinM)).bInRange);
	TestFalse(TEXT("inside the minimum: red"), CursorFor(World, Data, Both, At(Band.MinM - 1.f)).bInRange);
	TestFalse(TEXT("beyond the maximum: red"), CursorFor(World, Data, Both, At(Band.MaxM + 1.f)).bInRange);
	TestTrue(TEXT("the click point has a verdict"), CursorFor(World, Data, Both, At(500.f)).bAny);
	TestFalse(TEXT("the rifle squad alone has none"), CursorFor(World, Data, TArray<uint32>{Rifle}, At(500.f)).bAny);

	// The card's words. P1 is 300 m from the section and its own crew sees that far (observed); P2 is 1,100 m off (not).
	const simcore::Vec2 P1{-400, -100};
	const simcore::Vec2 P2{400, 400};
	TestTrue(TEXT("before any mission: no label"), MissionLabel(LabelInput(World, Mortar)).IsEmpty());
	Cmd = simcore::Command();
	Cmd.player = Local;
	TestTrue(TEXT("order 1"), MakeOrder(World, Mortar, P1, Cmd) && Subsystem->SubmitOrder(Cmd, 1) != 0);
	Subsystem->Tick(0.25f);
	TestEqual(TEXT("set-up not done (8 s)"), MissionLabel(LabelInput(World, Mortar)), FString(TEXT("Setting up")));
	RunSeconds(*Subsystem, 12.f); // set up at 8 s, first round launched, none landed yet (6.9 s flight)
	TestEqual(TEXT("observed, adjusting"), MissionLabel(LabelInput(World, Mortar)), FString(TEXT("Ranging 0/2")));

	TestTrue(TEXT("order 2"), MakeOrder(World, Mortar, P2, Cmd) && Subsystem->SubmitOrder(Cmd, 1) != 0);
	Subsystem->Tick(0.25f);
	// P2 lies outside the laid sector (+-15 deg, arcs.md 6): the section re-lays first, and only then fires blind.
	TestEqual(TEXT("P2 is outside the lay: re-lay"), MissionLabel(LabelInput(World, Mortar)), FString(TEXT("Setting up")));
	RunSeconds(*Subsystem, 12.f);
	const FString Blind = MissionLabel(LabelInput(World, Mortar));
	TestTrue(*FString::Printf(TEXT("P2 is not observed: \"%s\""), *Blind), Blind.StartsWith(TEXT("Firing blind ")) && Blind.EndsWith(TEXT(" left")));

	// Own rounds ring for their last 40 steps and not before.
	bool bRingSeen = false;
	bool bRingTooEarly = false;
	bool bRingWithoutRound = false;
	FString Last = Blind;
	for (int32 Frame = 0; Frame < 4 * 70 && Last != TEXT("Holding"); ++Frame)
	{
		Subsystem->Tick(0.25f);
		Last = MissionLabel(LabelInput(World, Mortar));
		const TArray<FIncomingRing> Rings = IncomingRings(World, Local);
		int32 Due = 0;
		for (const simcore::RoundInFlight& R : World.roundsInFlight())
		{
			const int64 Steps = static_cast<int64>(R.landTick) - static_cast<int64>(World.tick());
			Due += R.owner == Local && R.shell == simcore::Shell::HE && Steps >= 0 && Steps <= IncomingSteps ? 1 : 0;
		}
		bRingSeen = bRingSeen || Rings.Num() > 0;
		bRingTooEarly = bRingTooEarly || Rings.Num() > Due;
		bRingWithoutRound = bRingWithoutRound || (Rings.Num() > 0 && World.roundsInFlight().empty());
		for (const FIncomingRing& Ring : Rings)
		{
			bRingTooEarly = bRingTooEarly || !Ring.bOwn || Ring.Progress < 0.f || Ring.Progress > 1.f || !(Ring.RadiusM > 0.f);
		}
	}
	TestTrue(TEXT("an own round drew its ring"), bRingSeen);
	TestFalse(TEXT("... and only in its last 40 steps, own, with the weapon's outer radius"), bRingTooEarly);
	TestFalse(TEXT("no ring without a round"), bRingWithoutRound);
	TestEqual(TEXT("the last round launched: Holding"), Last, FString(TEXT("Holding")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionFireMissionShellfireTest, "Contention.FireMission.Shellfire",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// An enemy mortar section shells an own rifle squad it cannot see: the squad gets "under shellfire" news once per quiet gap
// in place of its "under fire", the incoming rings show only in the last 40 steps, and nothing is shown for a round far
// from every own man.
bool FContentionFireMissionShellfireTest::RunTest(const FString&)
{
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	if (!TestTrue(TEXT("the open plain starts"),
			Subsystem->StartBattle(UContentionSimSubsystem::LookDevMap, UContentionSimSubsystem::DefaultScenario)))
	{
		return false;
	}
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	const simcore::PlayerId Enemy = Local == 0 ? 1 : 0;
	uint32 Rifle = 0;
	uint32 Mortar = 0;
	if (!TestTrue(TEXT("spawned"), Spawn(*Subsystem, "adc_rifle_squad", Local, -400.f, -400.f, &Rifle)
			&& Spawn(*Subsystem, "edp_mortar_team", Enemy, 400.f, 400.f, &Mortar)))
	{
		return false;
	}
	const simcore::World& World = *Subsystem->GetSim();
	simcore::Command Cmd;
	Cmd.player = Enemy;
	const simcore::Vec2 P = World.soldierPosition(World.squads()[Rifle].members.front());
	if (!TestTrue(TEXT("the enemy order"), MakeOrder(World, Mortar, P, Cmd) && Subsystem->SubmitOrder(Cmd, 1) != 0))
	{
		return false;
	}

	TArray<ContentionToasts::FNews> Shellfire;
	bool bNearRing = false;
	bool bFarRing = false;
	bool bTooEarly = false;
	for (int32 Frame = 0; Frame < 4 * 90; ++Frame)
	{
		Subsystem->Tick(0.25f);
		for (const ContentionToasts::FNews& N : Subsystem->ConsumeToastNews())
		{
			if (N.Kind == ContentionToasts::ENews::Shellfire)
			{
				Shellfire.Add(N);
			}
		}
		const TArray<FIncomingRing> Rings = IncomingRings(World, Local);
		int32 Due = 0;
		for (const simcore::RoundInFlight& R : World.roundsInFlight())
		{
			const int64 Steps = static_cast<int64>(R.landTick) - static_cast<int64>(World.tick());
			const simcore::HeWeaponRule* He = World.heRule(R.weapon);
			if (R.owner == Local || R.shell != simcore::Shell::HE || !He || Steps < 0 || Steps > IncomingSteps)
			{
				continue;
			}
			float Nearest = TNumericLimits<float>::Max();
			for (const uint32 M : World.squads()[Rifle].members)
			{
				if (World.soldierAlive(M))
				{
					const simcore::Vec2 At = World.soldierPosition(M);
					Nearest = FMath::Min(Nearest, FMath::Sqrt(FMath::Square(float(At.x - R.impact.x)) + FMath::Square(float(At.y - R.impact.y))));
				}
			}
			const bool bNear = Nearest <= static_cast<float>(He->suppRadiusM);
			Due += bNear ? 1 : 0;
			bFarRing = bFarRing || !bNear; // a far round is due but must have drawn nothing: checked through the count below
		}
		bNearRing = bNearRing || Rings.Num() > 0;
		bTooEarly = bTooEarly || Rings.Num() != Due; // exactly the enemy rounds near an own man and due
	}
	TestTrue(TEXT("shells landed near the squad: it drew a ring"), bNearRing);
	TestFalse(TEXT("rings only for due rounds near an own man (a far round shows nothing)"), bTooEarly);
	if (TestTrue(TEXT("the squad got shellfire news"), Shellfire.Num() > 0))
	{
		TestEqual(TEXT("... for the rifle squad"), Shellfire[0].Squad, Rifle);
		for (int32 I = 0; I < Shellfire.Num(); ++I)
		{
			for (int32 J = I + 1; J < Shellfire.Num(); ++J)
			{
				if (Shellfire[I].Squad == Shellfire[J].Squad)
				{
					TestTrue(TEXT("... again only after 600 quiet steps"), Shellfire[J].Tick - Shellfire[I].Tick >= 601);
				}
			}
		}
		TestEqual(TEXT("the words"), ContentionToasts::ShellfireText(TEXT("Rifle Squad 2")), FString(TEXT("Rifle Squad 2 under shellfire")));
	}
	AddInfo(FString::Printf(TEXT("%d shellfire news, ring seen %d, far round in the air at some step %d"), Shellfire.Num(), bNearRing ? 1 : 0, bFarRing ? 1 : 0));
	return true;
}

#endif
