#include "ContentionAi.h"
#include "ContentionSimSubsystem.h"
#include "Misc/AutomationTest.h"
#include "UObject/StrongObjectPtr.h"
#include "simcore/world.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Ai;Quit" -unattended
// -nullrhi -nosplash -log
// The commander AI in the game (#209, opponent-ai.md 2 and 9): who is AI, what the overlay's labels say, and one real
// battle with the commander running.

using namespace ContentionAi;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionAiSwitchesTest, "Contention.Ai.Switches",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionAiSwitchesTest::RunTest(const FString&)
{
	const FSwitches None = ParseSwitches(TEXT("-ContentionBattle -ContentionMap=greybox_01"));
	TestFalse(TEXT("no switches: not off"), None.bNoAI);
	TestFalse(TEXT("no switches: no list"), None.bExplicit);
	TestTrue(TEXT("no switches: default level"), None.Level.IsEmpty());

	const FSwitches Both = ParseSwitches(TEXT("-ContentionBattle -ContentionAI=1,0 -ContentionAILevel=normal"));
	TestTrue(TEXT("a list is explicit"), Both.bExplicit);
	TestEqual(TEXT("the list keeps both players"), Both.Players.Num(), 2);
	TestEqual(TEXT("ascending"), Both.Players[0], static_cast<simcore::PlayerId>(0));
	TestEqual(TEXT("the level name"), Both.Level, FString(TEXT("normal")));
	TestTrue(TEXT("no error"), Both.Error.IsEmpty());

	TestEqual(TEXT("a repeated id is listed once"), ParseSwitches(TEXT("-ContentionAI=1,1")).Players.Num(), 1);
	TestFalse(TEXT("-ContentionAILevel alone is not a list"), ParseSwitches(TEXT("-ContentionAILevel=hard")).bExplicit);
	TestTrue(TEXT("-ContentionNoAI"), ParseSwitches(TEXT("-ContentionNoAI")).bNoAI);
	for (const TCHAR* Bad : {TEXT("-ContentionAI=x"), TEXT("-ContentionAI=256"), TEXT("-ContentionAI=-1"), TEXT("-ContentionAI=1.5")})
	{
		TestFalse(*FString::Printf(TEXT("%s is an error"), Bad), ParseSwitches(Bad).Error.IsEmpty());
	}

	const FSwitches Default;
	TestTrue(TEXT("victory scenario: the side that is not local"),
		ChoosePlayers(Default, true, 0, 1, 0) == TArray<simcore::PlayerId>{1});
	TestTrue(TEXT("local is the other side"), ChoosePlayers(Default, true, 0, 1, 1) == TArray<simcore::PlayerId>{0});
	TestTrue(TEXT("a spectator id: both sides"), ChoosePlayers(Default, true, 0, 1, 7) == (TArray<simcore::PlayerId>{0, 1}));
	TestTrue(TEXT("no victory block: nobody"), ChoosePlayers(Default, false, 0, 1, 0).IsEmpty());
	TestTrue(TEXT("an explicit list, even with no victory block"),
		ChoosePlayers(Both, false, 0, 1, 0) == (TArray<simcore::PlayerId>{0, 1}));
	FSwitches Off = Both;
	Off.bNoAI = true;
	TestTrue(TEXT("-ContentionNoAI wins"), ChoosePlayers(Off, true, 0, 1, 0).IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionAiLabelsTest, "Contention.Ai.Labels",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionAiLabelsTest::RunTest(const FString&)
{
	using simcore::AiJob;
	using simcore::AiPhase;
	using simcore::AiStanding;
	TestEqual(TEXT("guard"), SquadLabel(AiJob::Guard, TEXT("Ridge"), AiPhase::None, false), FString(TEXT("GUARD Ridge")));
	TestEqual(TEXT("attack, stage"), SquadLabel(AiJob::Attack, TEXT("Village"), AiPhase::Stage, false),
		FString(TEXT("ATTACK Village STAGE")));
	TestEqual(TEXT("attack, assault"), SquadLabel(AiJob::Attack, TEXT("Village"), AiPhase::Assault, false),
		FString(TEXT("ATTACK Village ASSAULT")));
	TestEqual(TEXT("support has no point"), SquadLabel(AiJob::Support, FString(), AiPhase::None, false), FString(TEXT("SUPPORT")));
	TestEqual(TEXT("a phase on another job is not shown"), SquadLabel(AiJob::Support, FString(), AiPhase::Stage, false),
		FString(TEXT("SUPPORT")));
	TestEqual(TEXT("resting"), SquadLabel(AiJob::Spent, FString(), AiPhase::None, true), FString(TEXT("SPENT REST")));
	TestEqual(TEXT("reinforce"), SquadLabel(AiJob::Reinforce, TEXT("Ridge"), AiPhase::None, false),
		FString(TEXT("REINFORCE Ridge")));
	TestEqual(TEXT("vehicle"), SquadLabel(AiJob::Vehicle, FString(), AiPhase::None, false), FString(TEXT("VEHICLE")));
	TestEqual(TEXT("plan, even"), PlanLabel(TEXT("Village"), AiPhase::Stage, AiStanding::Even), FString(TEXT("PLAN Village STAGE")));
	TestEqual(TEXT("plan, behind"), PlanLabel(TEXT("Village"), AiPhase::Assault, AiStanding::Behind),
		FString(TEXT("PLAN Village ASSAULT BEHIND")));
	TestEqual(TEXT("plan, ahead"), PlanLabel(TEXT("Farm"), AiPhase::Stage, AiStanding::Ahead), FString(TEXT("PLAN Farm STAGE AHEAD")));
	TestEqual(TEXT("plan, stalemate"), PlanLabel(TEXT("Farm"), AiPhase::Stage, AiStanding::Stalemate),
		FString(TEXT("PLAN Farm STAGE STALEMATE")));
	TestEqual(TEXT("contact"), ContactLabel(3, false), FString(TEXT("3")));
	TestEqual(TEXT("vehicle contact"), ContactLabel(1, true), FString(TEXT("1V")));
	TestEqual(TEXT("a fresh contact is opaque"), ContactAlpha(0), 1.f);
	TestEqual(TEXT("an old one stays at the floor"), ContactAlpha(5000), 0.15f);
	TestTrue(TEXT("fading"), ContactAlpha(300) < ContactAlpha(100) && ContactAlpha(300) > 0.15f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionAiBattleTest, "Contention.Ai.Battle",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// The slice scenario on map 01: the side that is not the local player's gets one commander, which issues orders that are
// in the world's replay and, with nobody opposing it, takes the village; the look-dev plain (no victory block) gets none.
bool FContentionAiBattleTest::RunTest(const FString&)
{
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	if (!TestTrue(TEXT("map 01 slice starts"), Subsystem->StartBattle(TEXT("greybox_01"), TEXT("slice"))))
	{
		return false;
	}
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	if (!TestEqual(TEXT("one commander"), Subsystem->GetCommanders().size(), static_cast<size_t>(1)))
	{
		return false;
	}
	TestNotEqual(TEXT("it is not the local player's"), Subsystem->GetCommanders()[0].player(), Local);
	for (int32 Frame = 0; Frame < 120; ++Frame)
	{
		Subsystem->Tick(0.5f); // ten sim steps each: 60 s
	}
	const simcore::Commander& Commander = Subsystem->GetCommanders()[0];
	TestTrue(TEXT("it has given orders"), Commander.commandsIssued() > 0);
	TestFalse(TEXT("it has squads with jobs"), Commander.intent().squads.empty());
	uint32 InReplay = 0;
	for (const simcore::Command& Cmd : Subsystem->GetSim()->replay().commands)
	{
		InReplay += Cmd.player == Commander.player() && Cmd.type != simcore::CommandType::SpawnSquad ? 1 : 0;
	}
	TestTrue(TEXT("its orders are in the replay"), InReplay > 0);

	// opponent-ai.md 11: with nothing ordered on the other side, the commander takes the village within 12,000 ticks (T-AI-2).
	for (int32 Frame = 120; Frame < 1200 && Subsystem->GetSim()->tick() < 12000 && !Subsystem->IsMatchOver(); ++Frame)
	{
		Subsystem->Tick(0.5f);
	}
	const simcore::World& World = *Subsystem->GetSim();
	bool bTaken = false;
	for (uint32 P = 0; World.victory() && P < World.victory()->points.size(); ++P)
	{
		bTaken = bTaken || (World.victory()->points[P].name == "Village" && World.pointOwnerPlayer(P) == Commander.player());
	}
	TestTrue(TEXT("the village is the commander's"), bTaken);

	TestTrue(TEXT("the look-dev plain starts"), Subsystem->StartBattle(UContentionSimSubsystem::LookDevMap, TEXT("demo")));
	TestTrue(TEXT("no victory block: no commander, and the old one is gone"), Subsystem->GetCommanders().empty());
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
