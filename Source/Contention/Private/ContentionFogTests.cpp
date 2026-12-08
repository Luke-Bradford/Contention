#include "ContentionFog.h"
#include "ContentionHudSettings.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// docs/design/hud.md section 13 (T-HUD-5, 6, 7): fog of war. Run:
// UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Fog;Quit" -unattended -nullrhi
// -nosplash -log

using namespace ContentionFog;

// T-HUD-5: an enemy the side does not spot is not drawn and not picked (a right click there is a Move); with fog off it
// is drawn and picked (Engage). Bodies stay only for deaths the side saw.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionFogHiddenTest, "Contention.Fog.Hidden",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionFogHiddenTest::RunTest(const FString&)
{
	// Drawn: own always; enemies alive while spotted, dead if they died in sight; everyone with fog off.
	TestTrue(TEXT("own, fog on"), IsShown(true, true, false, false, true));
	TestTrue(TEXT("own dead, fog on"), IsShown(true, false, false, false, true));
	TestFalse(TEXT("unspotted enemy, fog on"), IsShown(false, true, false, false, true));
	TestTrue(TEXT("spotted enemy, fog on"), IsShown(false, true, true, false, true));
	TestTrue(TEXT("unspotted enemy, fog off"), IsShown(false, true, false, false, false));
	TestFalse(TEXT("enemy died unseen"), IsShown(false, false, false, false, true));
	TestTrue(TEXT("enemy died in sight"), IsShown(false, false, false, true, true));

	// Picking: an unspotted enemy right under the cursor is not there (INDEX_NONE: the click is a move); a spotted one
	// further off but within the radius is; fog off picks the nearest whatever the spotting.
	const FVector2D Cursor(500.0, 300.0);
	auto Marks = [](bool bFog) {
		return TArray<FEnemyMark>{
			{FVector2D(500.0, 300.0), 7, IsShown(false, true, false, false, bFog)}, // unspotted, under the cursor
			{FVector2D(515.0, 300.0), 9, IsShown(false, true, true, false, bFog)},  // spotted, 15 px away
		};
	};
	TestEqual(TEXT("fog on: only the unspotted one near: move"),
		PickEnemy(TArray<FEnemyMark>{Marks(true)[0]}, Cursor, 20.f), static_cast<int32>(INDEX_NONE));
	TestEqual(TEXT("fog on: the spotted one is picked"), PickEnemy(Marks(true), Cursor, 20.f), 9);
	TestEqual(TEXT("fog off: the nearest is picked"), PickEnemy(Marks(false), Cursor, 20.f), 7);
	TestEqual(TEXT("out of the radius"), PickEnemy(Marks(true), Cursor, 10.f), static_cast<int32>(INDEX_NONE));
	return true;
}

// T-HUD-6: the hud.md 8.2 worked example, and the ways a ghost goes early.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionFogGhostTest, "Contention.Fog.Ghost",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionFogGhostTest::RunTest(const FString&)
{
	const FGhostRules Rules = GetDefault<UContentionHudSettings>()->GetGhostRules(); // the shipped values
	TestEqual(TEXT("shipped life"), Rules.LifeTicks, 2400u);
	TestEqual(TEXT("shipped fade"), Rules.FadeTicks, 1200u);

	const FVector2f Wood(400.f, 610.f);
	FSighting Seen;
	Seen.bSeen = true;
	Seen.Mean = Wood;
	const FSighting Lost;
	// Squad 0 is own (never seen as an enemy), squad 1 the EDP rifle squad, seen until step 1,060.
	auto Run = [&](FGhostMemory& Memory, uint32 From, uint32 To, const FSighting& S) {
		for (uint32 Tick = From; Tick <= To; ++Tick)
		{
			Memory.Step(Tick, {Lost, S});
		}
	};
	FGhostMemory Memory;
	Run(Memory, 1000, 1060, Seen);
	TestEqual(TEXT("no ghost while seen (1,060)"), Memory.GhostsAt(1060, Rules).Num(), 0);
	Run(Memory, 1061, 1061, Lost);
	const TArray<FGhost> At1061 = Memory.GhostsAt(1061, Rules);
	if (TestEqual(TEXT("ghost from 1,061"), At1061.Num(), 1))
	{
		TestEqual(TEXT("ghost squad"), At1061[0].Squad, 1u);
		TestTrue(TEXT("ghost at the last mean"), At1061[0].Where.Equals(Wood, 1e-4f));
		TestEqual(TEXT("last seen 1,060"), At1061[0].LastSeenTick, 1060u);
	}
	auto Opacity = [&](uint32 Tick) { return GhostOpacity(Tick - 1060, Rules); };
	TestEqual(TEXT("just lost: 80 %"), Opacity(1061).Get(-1.f), 0.8f - 0.55f / 1200.f, 1e-4f);
	TestEqual(TEXT("52.5 % at 1,660"), Opacity(1660).Get(-1.f), 0.525f, 0.001f);
	TestEqual(TEXT("25 % at 2,260"), Opacity(2260).Get(-1.f), 0.25f, 0.001f);
	TestEqual(TEXT("25 % at 3,459"), Opacity(3459).Get(-1.f), 0.25f, 0.001f);
	TestFalse(TEXT("gone at 3,460"), Opacity(3460).IsSet());
	Run(Memory, 1062, 3459, Lost);
	TestEqual(TEXT("still there at 3,459"), Memory.GhostsAt(3459, Rules).Num(), 1);
	Run(Memory, 3460, 3460, Lost);
	TestEqual(TEXT("gone at 3,460"), Memory.GhostsAt(3460, Rules).Num(), 0);

	// Re-spotted at 1,500: the ghost goes, the live icon is back (no ghost); lost again, a new ghost at the new place.
	FGhostMemory Again;
	Run(Again, 1000, 1060, Seen);
	Run(Again, 1061, 1499, Lost);
	FSighting Moved = Seen;
	Moved.Mean = FVector2f(420.f, 640.f);
	Run(Again, 1500, 1500, Moved);
	TestEqual(TEXT("re-spot removes the ghost"), Again.GhostsAt(1500, Rules).Num(), 0);
	Run(Again, 1501, 1501, Lost);
	const TArray<FGhost> Later = Again.GhostsAt(1501, Rules);
	if (TestEqual(TEXT("lost again: a new ghost"), Later.Num(), 1))
	{
		TestTrue(TEXT("at the new place"), Later[0].Where.Equals(Moved.Mean, 1e-4f));
	}

	// The last member dies while spotted: removed at once. Dies unseen: the ghost stays and ages out.
	FGhostMemory Killed;
	Run(Killed, 1000, 1060, Seen);
	Run(Killed, 1061, 1100, Lost);
	FSighting DiedSeen;
	DiedSeen.bDiedWhileSeen = true;
	Run(Killed, 1101, 1101, DiedSeen);
	TestEqual(TEXT("seen dying: no ghost"), Killed.GhostsAt(1101, Rules).Num(), 0);
	Run(Killed, 1102, 1200, Lost);
	TestEqual(TEXT("seen dying: no ghost later"), Killed.GhostsAt(1200, Rules).Num(), 0);

	FGhostMemory Unseen;
	Run(Unseen, 1000, 1060, Seen);
	Run(Unseen, 1061, 1200, Lost); // dies at 1,101 out of sight: nothing tells the player
	TestEqual(TEXT("died unseen: the ghost stays"), Unseen.GhostsAt(1200, Rules).Num(), 1);

	// Never seen: never a ghost.
	FGhostMemory Never;
	Run(Never, 0, 100, Lost);
	TestEqual(TEXT("never seen: no ghost"), Never.GhostsAt(100, Rules).Num(), 0);
	return true;
}

// T-HUD-7: a tracer from an unseen shooter shows its last 40 m; a short one all of it; a seen shooter's all of it.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionFogTracerTest, "Contention.Fog.Tracer",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionFogTracerTest::RunTest(const FString&)
{
	const float Clip = GetDefault<UContentionHudSettings>()->TracerClipMetres;
	TestEqual(TEXT("shipped clip"), Clip, 40.f);
	const FVector2f Target(100.f, 200.f);
	const FVector2f Far(100.f + 300.f * 0.6f, 200.f + 300.f * 0.8f); // 300 m away, not along an axis
	const FVector2f Start = TracerStart(Far, Target, false, Clip);
	TestEqual(TEXT("unseen at 300 m: 40 m drawn"), FVector2f::Distance(Start, Target), 40.f, 0.01f);
	TestTrue(TEXT("on the line, toward the shooter"), Start.Equals(Target + FVector2f(0.6f, 0.8f) * 40.f, 0.01f));
	const FVector2f Near(125.f, 200.f);
	TestTrue(TEXT("unseen at 25 m: all 25 m"), TracerStart(Near, Target, false, Clip).Equals(Near, 1e-4f));
	TestTrue(TEXT("seen at 300 m: all 300 m"), TracerStart(Far, Target, true, Clip).Equals(Far, 1e-4f));
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
