#include "ContentionDestructionFx.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Destruction.Fx;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionDestructionFx;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDestructionFxConfigTest, "Contention.Destruction.Fx.Config",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDestructionFxConfigTest::RunTest(const FString&)
{
	// The shipped file: the spec's section 16 numbers (read from data/vfx.json, not copied here).
	FConfig Shipped;
	TestTrue(TEXT("data/vfx.json loads"), LoadConfig(Shipped));
	TestEqual(TEXT("swaps_per_frame"), Shipped.SwapsPerFrame, 32);
	TestEqual(TEXT("debris_bodies_live"), Shipped.DebrisBodiesLive, 150);
	TestEqual(TEXT("chips_live"), Shipped.ChipsLive, 150);
	TestEqual(TEXT("shake_sources_live"), Shipped.ShakeSourcesLive, 8);
	TestEqual(TEXT("fires_live"), Shipped.FiresLive, 12);
	TestEqual(TEXT("tree_strip_points"), Shipped.TreeStripPoints, 20);

	// A key missing keeps the default; a bad key is an error and leaves Out untouched.
	FConfig C;
	FString Error;
	TestTrue(TEXT("partial block"), ParseConfig(TEXT("{\"destruction\":{\"chips_live\":40}}"), C, Error));
	TestEqual(TEXT("chips_live read"), C.ChipsLive, 40);
	TestEqual(TEXT("others keep the default"), C.SwapsPerFrame, 32);
	FConfig D;
	D.ChipsLive = 7;
	TestFalse(TEXT("wrong type"), ParseConfig(TEXT("{\"destruction\":{\"chips_live\":\"many\"}}"), D, Error));
	TestFalse(TEXT("swaps_per_frame 0 would never drain the queue"), ParseConfig(TEXT("{\"destruction\":{\"swaps_per_frame\":0}}"), D, Error));
	TestFalse(TEXT("no block"), ParseConfig(TEXT("{\"vfx\":{}}"), D, Error));
	TestFalse(TEXT("not json"), ParseConfig(TEXT("nope"), D, Error));
	TestEqual(TEXT("a failed parse leaves Out alone"), D.ChipsLive, 7);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDestructionFxCapsTest, "Contention.Destruction.Fx.Caps",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDestructionFxCapsTest::RunTest(const FString&)
{
	TCapped<int32> Chips;
	TArray<int32> Evicted;
	for (int32 I = 0; I < 5; ++I)
	{
		Chips.Add(I, 3, Evicted);
	}
	TestEqual(TEXT("three kept"), Chips.Items.Num(), 3);
	TestEqual(TEXT("oldest kept is 2"), Chips.Items[0], 2);
	TestEqual(TEXT("two evicted"), Evicted.Num(), 2);
	TestTrue(TEXT("evicted oldest first"), Evicted[0] == 0 && Evicted[1] == 1);
	TArray<int32> None;
	TCapped<int32> Zero;
	Zero.Add(9, 0, None);
	TestEqual(TEXT("cap 0 keeps nothing"), Zero.Items.Num(), 0);
	TestEqual(TEXT("and evicts the new one"), None.Num(), 1);

	// swaps_per_frame: 100 queued, 32 a frame, in order, none lost.
	TSwapQueue<int32> Queue;
	for (int32 I = 0; I < 100; ++I)
	{
		Queue.Push(I);
	}
	TArray<int32> Frame;
	Queue.Take(32, Frame);
	TestEqual(TEXT("32 in the first frame"), Frame.Num(), 32);
	TestEqual(TEXT("68 wait"), Queue.Num(), 68);
	int32 Frames = 1;
	while (Queue.Num() > 0)
	{
		Queue.Take(32, Frame);
		++Frames;
	}
	TestEqual(TEXT("four frames drain 100"), Frames, 4);
	bool bOrdered = Frame.Num() == 100;
	for (int32 I = 0; I < Frame.Num(); ++I)
	{
		bOrdered &= Frame[I] == I;
	}
	TestTrue(TEXT("in order, none lost"), bOrdered);

	TestEqual(TEXT("debris: room for 10 of 20"), DebrisAllowed(20, 140, 150), 10);
	TestEqual(TEXT("debris: full"), DebrisAllowed(20, 150, 150), 0);
	TestEqual(TEXT("debris: over full is not negative"), DebrisAllowed(20, 400, 150), 0);
	TestEqual(TEXT("debris: wants less than room"), DebrisAllowed(5, 0, 150), 5);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDestructionFxSectionTest, "Contention.Destruction.Fx.Sections",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDestructionFxSectionTest::RunTest(const FString&)
{
	// A 10 m x 6 m house: faces 0 (south, 10 m), 1 (east, 6 m), 2 (north, 10 m), 3 (west, 6 m).
	const TArray<FVector2f> House = {{0, 0}, {10, 0}, {10, 6}, {0, 6}};
	TestEqual(TEXT("10 m face: 5 sections"), SectionCount(10.f), 5);
	TestEqual(TEXT("1 m face: still 1"), SectionCount(1.f), 1);

	FSection S;
	TestTrue(TEXT("an impact at the south wall"), NearestSection(House, FVector2f(5.1f, -0.5f), 4.f, S));
	TestEqual(TEXT("face 0"), S.Face, 0);
	TestEqual(TEXT("the third of five sections"), S.Index, 2);
	TestEqual(TEXT("count"), S.Count, 5);
	TestTrue(TEXT("section centre is 5 m along"), S.CentreM.Equals(FVector2f(5.f, 0.f), 1e-3f));
	TestTrue(TEXT("direction along the face"), S.AlongU.Equals(FVector2f(1.f, 0.f), 1e-4f));

	TestTrue(TEXT("east wall, near the corner with the north"), NearestSection(House, FVector2f(11.f, 5.9f), 4.f, S));
	TestEqual(TEXT("face 1"), S.Face, 1);
	TestEqual(TEXT("last section of three"), S.Index, 2);

	// Inside the footprint, at the exact middle: the south and north faces are both 3 m away; the lower index wins (8.1).
	TestTrue(TEXT("tie: found"), NearestSection(House, FVector2f(5.f, 3.f), 4.f, S));
	TestEqual(TEXT("tie: the lower face"), S.Face, 0);
	TestFalse(TEXT("a blast 20 m away marks nothing"), NearestSection(House, FVector2f(5.f, -20.f), 4.f, S));
	TestFalse(TEXT("two points are no building"), NearestSection({FVector2f(0, 0), FVector2f(1, 0)}, FVector2f(0, 0), 4.f, S));

	// A reversed polygon names its faces by its own file order: the same wall has another index.
	const TArray<FVector2f> Reversed = {{0, 6}, {10, 6}, {10, 0}, {0, 0}};
	TestTrue(TEXT("reversed"), NearestSection(Reversed, FVector2f(5.1f, -0.5f), 4.f, S));
	TestEqual(TEXT("the south wall is face 2 of the reversed file"), S.Face, 2);

	FSectionMarks Marks;
	TestEqual(TEXT("first impact: windows out"), Marks.Hit(7), 1);
	TestEqual(TEXT("second: a hole"), Marks.Hit(7), 2);
	TestEqual(TEXT("third: nothing new"), Marks.Hit(7), 0);
	TestEqual(TEXT("another section starts at 1"), Marks.Hit(8), 1);
	Marks.Raise(9, 2);
	TestEqual(TEXT("a holed face is a hole at once"), Marks.Hit(9), 0);
	Marks.Raise(8, 1);
	TestEqual(TEXT("Raise never lowers a mark"), Marks.Hit(8), 2);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDestructionFxShakeTest, "Contention.Destruction.Fx.Shake",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDestructionFxShakeTest::RunTest(const FString&)
{
	TestEqual(TEXT("outside the radius"), ShakeTiltDeg(40.f, 40.f, 0.1f, 1.5f, 0.f), 0.f);
	TestEqual(TEXT("after the time"), ShakeTiltDeg(5.f, 40.f, 1.5f, 1.5f, 0.f), 0.f);
	TestEqual(TEXT("before the blast"), ShakeTiltDeg(5.f, 40.f, -0.1f, 1.5f, 0.f), 0.f);
	// The envelope (phase chosen so the sine is at its peak) falls with distance and with age.
	const float Peak = UE_HALF_PI;
	const float Close = FMath::Abs(ShakeTiltDeg(5.f, 40.f, 0.f, 1.5f, Peak));
	const float Far = FMath::Abs(ShakeTiltDeg(30.f, 40.f, 0.f, 1.5f, Peak));
	TestTrue(TEXT("closer leans more"), Close > Far && Far > 0.f);
	const float Early = FMath::Abs(ShakeTiltDeg(5.f, 40.f, 0.01f, 1.5f, Peak - 0.01f * 14.f));
	const float Late = FMath::Abs(ShakeTiltDeg(5.f, 40.f, 1.2f, 1.5f, Peak - 1.2f * 14.f));
	TestTrue(TEXT("dies away with time"), Early > Late && Late > 0.f);
	TestEqual(TEXT("no radius, no shake"), ShakeTiltDeg(1.f, 0.f, 0.1f, 1.5f, 0.f), 0.f);

	// destruction.md 11: strip at tree_strip_points, snap at twice it.
	TestEqual(TEXT("under"), TreeLookFor(19, 20), 0);
	TestEqual(TEXT("at the threshold: stripped"), TreeLookFor(20, 20), 1);
	TestEqual(TEXT("under twice: stripped"), TreeLookFor(39, 20), 1);
	TestEqual(TEXT("twice: snapped"), TreeLookFor(40, 20), 2);
	TestEqual(TEXT("a bad threshold strips nothing"), TreeLookFor(100, 0), 0);
	return true;
}

#endif
