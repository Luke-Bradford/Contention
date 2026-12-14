#include "ContentionDrillHud.h"
#include "ContentionSimSubsystem.h"
#include "ContentionToasts.h"
#include "Misc/AutomationTest.h"
#include "UObject/StrongObjectPtr.h"
#include "simcore/command.h"
#include "simcore/world.h"

#if WITH_DEV_AUTOMATION_TESTS

// docs/design/drills.md 10 (H-1, H-3, H-5, H-7; #840). Run:
// UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.DrillHud;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionDrillHud;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDrillHudRingsTest, "Contention.DrillHud.Rings",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDrillHudRingsTest::RunTest(const FString&)
{
	// H-1: MembersToRing(squad, hovered, selected) returns the living, drawn members, and marks the stragglers.
	const FVector2f Leader(100.f, 100.f);
	const TArray<FRingMember> Members = {
		{10, true, true, Leader},                       // the leader
		{11, true, true, Leader + FVector2f(24.f, 0.f)}, // 24 m: with the squad
		{12, false, true, Leader},                      // dead (or wounded): no ring
		{13, true, true, Leader + FVector2f(0.f, 25.5f)}, // past 25 m: a straggler
		{14, true, false, Leader},                      // aboard a carrier: not drawn, no ring
	};
	TestEqual(TEXT("neither hovered nor selected: no rings"), MembersToRing(Members, Leader, false, false).Num(), 0);
	for (const bool bHovered : {true, false})
	{
		const TArray<FRing> Rings = MembersToRing(Members, Leader, bHovered, !bHovered);
		if (TestEqual(TEXT("the living, drawn members, in member order"), Rings.Num(), 3))
		{
			TestEqual(TEXT("leader first"), Rings[0].Soldier, 10u);
			TestEqual(TEXT("then 11"), Rings[1].Soldier, 11u);
			TestEqual(TEXT("then 13"), Rings[2].Soldier, 13u);
			TestFalse(TEXT("the leader is no straggler"), Rings[0].bStraggler);
			TestFalse(TEXT("24 m is with the squad"), Rings[1].bStraggler);
			TestTrue(TEXT("25.5 m is a straggler"), Rings[2].bStraggler);
		}
	}
	const TArray<FRing> Leaderless = MembersToRing(Members, {}, true, true);
	TestTrue(TEXT("no living leader: rings, no stragglers"),
		Leaderless.Num() == 3 && !Leaderless.ContainsByPredicate([](const FRing& R) { return R.bStraggler; }));
	TestTrue(TEXT("exactly 25 m is not past it"),
		!MembersToRing({{FRingMember{20, true, true, Leader + FVector2f(25.f, 0.f)}}}, Leader, true, false)[0].bStraggler);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDrillHudContactTest, "Contention.DrillHud.Contact",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDrillHudContactTest::RunTest(const FString&)
{
	// H-3: the spotted enemy near the contact point, else the bearing; never the point itself.
	const FVector2f Leader(0.f, 0.f);
	const FVector2f Contact(100.f, 0.f);
	const FContactMark None = ContactMarkFor(Leader, Contact, {});
	TestEqual(TEXT("nobody spotted: the wedge"), None.Enemy, INDEX_NONE);
	TestTrue(TEXT("bearing points at the contact"), None.Bearing.Equals(FVector2f(1.f, 0.f), 1e-5f));
	const TArray<FSpottedEnemy> Far = {{7, FVector2f(100.f, 6.5f)}, {8, FVector2f(20.f, 0.f)}};
	TestEqual(TEXT("spotted, but over 6 m away: still the wedge"), ContactMarkFor(Leader, Contact, Far).Enemy, INDEX_NONE);
	const TArray<FSpottedEnemy> Near = {{7, FVector2f(105.f, 0.f)}, {8, FVector2f(100.f, 3.f)}, {9, FVector2f(103.f, 0.f)},
		{10, FVector2f(100.f, -3.f)}};
	TestEqual(TEXT("the nearest within 6 m; ties to the earlier"), ContactMarkFor(Leader, Contact, Near).Enemy, 1);
	TestEqual(TEXT("exactly 6 m counts"), ContactMarkFor(Leader, Contact, {{FSpottedEnemy{3, FVector2f(106.f, 0.f)}}}).Enemy, 0);
	TestEqual(TEXT("two exactly 6 m away: the earlier"),
		ContactMarkFor(Leader, Contact, {{FSpottedEnemy{3, FVector2f(106.f, 0.f)}, FSpottedEnemy{4, FVector2f(94.f, 0.f)}}}).Enemy, 0);
	TestTrue(TEXT("a contact on the leader: no bearing"), ContactMarkFor(Leader, Leader, {}).Bearing.IsZero());

	// The mark shows for ShowSeconds of real time after each new contact tick, then goes.
	FContactClock Clock;
	TestFalse(TEXT("no contact yet"), Clock.Update(2, {}, 0.f, 10.f));
	TestTrue(TEXT("a new contact shows"), Clock.Update(2, 40u, 5.f, 10.f));
	TestTrue(TEXT("still at 9.9 s"), Clock.Update(2, 40u, 14.9f, 10.f));
	TestFalse(TEXT("gone at 10 s"), Clock.Update(2, 40u, 15.f, 10.f));
	TestTrue(TEXT("a later contact starts it again"), Clock.Update(2, 400u, 30.f, 10.f));
	TestFalse(TEXT("another squad keeps its own clock"), Clock.Update(0, {}, 30.f, 10.f));
	Clock.Reset();
	TestTrue(TEXT("after a reset the same tick is new again"), Clock.Update(2, 400u, 100.f, 10.f));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDrillHudPipsTest, "Contention.DrillHud.Pips",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDrillHudPipsTest::RunTest(const FString&)
{
	// H-5: living, then wounded (hollow with a red cross), then dead (empty).
	const TArray<EPip> Pips = PipList(9, 5, 3);
	const TArray<EPip> Want = {EPip::Alive, EPip::Alive, EPip::Alive, EPip::Alive, EPip::Alive, EPip::Wounded, EPip::Wounded,
		EPip::Wounded, EPip::Dead};
	TestTrue(TEXT("5 living, 3 wounded, 1 dead"), Pips == Want);
	TestTrue(TEXT("nobody wounded: as before"), PipList(3, 2, 0) == TArray<EPip>({EPip::Alive, EPip::Alive, EPip::Dead}));
	TestTrue(TEXT("too many wounded are clamped"), PipList(3, 2, 5) == TArray<EPip>({EPip::Alive, EPip::Alive, EPip::Wounded}));
	TestEqual(TEXT("an empty squad"), PipList(0, 0, 0).Num(), 0);
	TestEqual(TEXT("card suffix"), WoundedSuffix(2), FString(TEXT(" · 2 wounded")));
	TestEqual(TEXT("no wounded: no suffix"), WoundedSuffix(0), FString());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDrillHudScreenTest, "Contention.DrillHud.Screen",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDrillHudScreenTest::RunTest(const FString&)
{
	// H-7: shown while a selected squad carries grenades; lit while every selected squad has the option on.
	TestFalse(TEXT("nothing selected: hidden"), ScreenButtonFor({}).bShown);
	const FScreenButton NoGrenades = ScreenButtonFor({{FScreenSquad{false, true}}});
	TestTrue(TEXT("no grenades: hidden and unlit"), !NoGrenades.bShown && !NoGrenades.bLit);
	const FScreenButton Off = ScreenButtonFor({{FScreenSquad{true, false}}});
	TestTrue(TEXT("grenades, off: shown, unlit"), Off.bShown && !Off.bLit);
	TestTrue(TEXT("a press turns it on"), ScreenPressValue(Off));
	const FScreenButton Mixed = ScreenButtonFor({FScreenSquad{true, true}, FScreenSquad{false, false}});
	TestTrue(TEXT("mixed selection: shown, unlit"), Mixed.bShown && !Mixed.bLit);
	TestTrue(TEXT("... a press turns them all on"), ScreenPressValue(Mixed));
	const FScreenButton AllOn = ScreenButtonFor({FScreenSquad{true, true}, FScreenSquad{false, true}});
	TestTrue(TEXT("every selected squad on: lit"), AllOn.bShown && AllOn.bLit);
	TestFalse(TEXT("... a press turns them all off"), ScreenPressValue(AllOn));
	return true;
}

namespace
{
bool SpawnSquad(UContentionSimSubsystem& Subsystem, const char* UnitId, simcore::PlayerId Player, float X, float Y)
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
	return Cmd.unitType != simcore::kNoUnitType && Subsystem.SubmitOrder(Cmd, 1) != 0;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDrillHudContactNewsTest, "Contention.DrillHud.ContactNews",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// H-3's toast from a real fight, staged as tools/unreal/run_drill_shots.ps1 stages it (map 01, scenario hold_wall: the drills
// need the map's grid; the look-dev world has none, so no squad reacts there). An EDP MG team 435 m north of own rifle
// squad 0 (past the 400 m an infantryman spots at, so nobody fires before the move); squad 0 walks north across the open
// field toward it (to y 720). Its ContactReact is a "contact" line, and that step's "under fire" line for the squad does not go out.
bool FContentionDrillHudContactNewsTest::RunTest(const FString&)
{
	using namespace ContentionToasts;
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	if (!TestTrue(TEXT("map 01 hold_wall starts"), Subsystem->StartBattle(TEXT("greybox_01"), TEXT("hold_wall"))))
	{
		return false;
	}
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	const simcore::PlayerId Enemy = Local == 0 ? 1 : 0;
	constexpr uint32 Own = 0; // hold_wall's first force: an ADC rifle squad at (600, 425)
	Subsystem->Tick(0.25f); // the scenario's forces are spawn commands: they land on the first steps
	Subsystem->ConsumeToastNews();
	if (!TestTrue(TEXT("own rifle squad 0"), Subsystem->GetSim()->squads().size() > Own && Subsystem->GetSim()->squads()[Own].owner == Local)
		|| !TestTrue(TEXT("spawned"), SpawnSquad(*Subsystem, "edp_mg_team", Enemy, 590.f, 860.f)))
	{
		return false;
	}
	simcore::Command Move;
	Move.type = simcore::CommandType::Move;
	Move.player = Local;
	Move.squad = Own;
	Move.target = {590.f, 720.f}; // the MG team opens fire at about y 540, so the move must still be under way then (a halted squad does not react)
	TestTrue(TEXT("move ordered"), Subsystem->SubmitOrder(Move, 1) != 0);

	int32 Contacts = 0;
	for (int32 Frame = 0; Frame < 600 && Contacts == 0; ++Frame)
	{
		Subsystem->Tick(0.25f); // five sim steps each: 150 s at most
		const TArray<FNews> News = Subsystem->ConsumeToastNews();
		for (const FNews& N : News)
		{
			if (N.Kind != ENews::Contact)
			{
				continue;
			}
			++Contacts;
			TestEqual(TEXT("contact: the own squad"), N.Squad, Own);
			TestFalse(TEXT("no under fire line for it in the same step"), News.ContainsByPredicate([&N](const FNews& Other) {
				return Other.Kind == ENews::UnderFire && Other.Squad == N.Squad && Other.Tick == N.Tick;
			}));
			TestEqual(TEXT("the line"), ContactText(TEXT("Rifle Squad")), FString(TEXT("Rifle Squad: contact")));
			const std::optional<simcore::World::Contact> Mark = Subsystem->GetSim()->squadContact(Own);
			TestTrue(TEXT("the sim holds the contact mark the HUD reads"), Mark.has_value() && Mark->tick == N.Tick);
		}
	}
	TestTrue(TEXT("the squad made contact on the way"), Contacts > 0);
	return true;
}

#endif
