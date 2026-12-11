#include "ContentionBuildingHud.h"
#include "ContentionOverlay.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.BuildingHud;Quit" -unattended
// -nullrhi -nosplash -log
// The building badge, enter cursor, collapse toasts and debug line (#297, docs/design/buildings.md 13 and 19.11).

using namespace ContentionBuildingHud;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingBadgeTest, "Contention.BuildingHud.Badge",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingBadgeTest::RunTest(const FString&)
{
	// One crack per state 1 to 3; none intact; none on a ruin.
	const int32 Pips[] = {0, 1, 2, 3, 0};
	for (int32 State = 0; State <= RuinState; ++State)
	{
		TestEqual(FString::Printf(TEXT("pips in state %d"), State), PipCount(State), Pips[State]);
	}
	TestTrue(TEXT("state 3 has a badge"), ShowsBadge(3));
	TestFalse(TEXT("a ruin has none"), ShowsBadge(RuinState));
	// The count is occupants over the CURRENT capacity: a 9-man garrison in a house that fell to capacity 6.
	TestEqual(TEXT("count"), CountText(9, 6), FString(TEXT("9/6")));
	TestTrue(TEXT("9 in 6 is red"), IsOverCapacity(9, 6));
	TestFalse(TEXT("6 in 6 is not"), IsOverCapacity(6, 6));
	TestFalse(TEXT("0 in 0 is not"), IsOverCapacity(0, 0));
	// Something to draw: pips, an own garrison, a holed face; nothing for an intact empty house; never for a ruin.
	TestFalse(TEXT("intact and empty"), HasBadge(0, 0, 0));
	TestTrue(TEXT("pip only"), HasBadge(1, 0, 0));
	TestTrue(TEXT("garrison only"), HasBadge(0, 4, 0));
	TestTrue(TEXT("holed face only"), HasBadge(0, 0, 1));
	TestFalse(TEXT("ruin with a hole and men"), HasBadge(RuinState, 3, 2));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingEnterCursorTest, "Contention.BuildingHud.EnterCursor",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingEnterCursorTest::RunTest(const FString&)
{
	// buildings.md 13: capacity minus own occupants; red FULL when the selected men exceed it.
	TOptional<FEnterCursor> C = EnterCursor(0, 14, 0, 9);
	if (TestTrue(TEXT("intact house"), C.IsSet()))
	{
		TestEqual(TEXT("14 room"), C->Text, FString(TEXT("14 room")));
		TestFalse(TEXT("9 fit"), C->bFull);
	}
	// The damaged house: capacity 6 now, the 9-man squad no longer fits (T-BLD-14).
	C = EnterCursor(2, 6, 0, 9);
	if (TestTrue(TEXT("structural house"), C.IsSet()))
	{
		TestEqual(TEXT("room from the current capacity"), C->Text, FString(TEXT("6 room FULL")));
		TestTrue(TEXT("9 > 6"), C->bFull);
	}
	C = EnterCursor(2, 6, 0, 6);
	TestFalse(TEXT("exactly the room is not full"), C.IsSet() && C->bFull);
	// Own men inside use room; more than the capacity (after a collapse of a floor) is no negative room.
	C = EnterCursor(2, 6, 4, 3);
	if (TestTrue(TEXT("part full"), C.IsSet()))
	{
		TestEqual(TEXT("2 room, 3 men"), C->Text, FString(TEXT("2 room FULL")));
	}
	TestEqual(TEXT("over capacity is 0 room"), FreeRoom(3, 9), 0);
	// A ruin is ground: no cursor, whatever the numbers (capacity is 0 there in the sim, but do not rely on it).
	TestFalse(TEXT("ruin: no enter cursor"), EnterCursor(RuinState, 0, 0, 4).IsSet());
	TestFalse(TEXT("ruin with a stale capacity"), EnterCursor(RuinState, 6, 0, 1).IsSet());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingToastTest, "Contention.BuildingHud.Toasts",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingToastTest::RunTest(const FString&)
{
	TestEqual(TEXT("collapsed"), CollapsedText(TEXT("village_house_1")), FString(TEXT("village_house_1 collapsed")));
	TestEqual(TEXT("loss"), CollapseLossText(TEXT("Rifle Squad 2"), 3), FString(TEXT("Rifle Squad 2 lost 3 men in the collapse")));
	TestEqual(TEXT("one man"), CollapseLossText(TEXT("Weapons Team"), 1), FString(TEXT("Weapons Team lost 1 man in the collapse")));
	// Losses are counted per squad, ascending by squad, whatever order the kills came in.
	FCollapseNews News;
	AddLoss(News, 5);
	AddLoss(News, 2);
	AddLoss(News, 5);
	AddLoss(News, 9);
	AddLoss(News, 5);
	if (TestEqual(TEXT("three squads"), News.Lost.Num(), 3))
	{
		TestEqual(TEXT("squad 2 first"), News.Lost[0].Key, 2u);
		TestEqual(TEXT("squad 2 lost 1"), News.Lost[0].Value, 1);
		TestEqual(TEXT("squad 5 second"), News.Lost[1].Key, 5u);
		TestEqual(TEXT("squad 5 lost 3"), News.Lost[1].Value, 3);
		TestEqual(TEXT("squad 9 last"), News.Lost[2].Key, 9u);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingCollapseNewsTest, "Contention.BuildingHud.CollapseNews",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingCollapseNewsTest::RunTest(const FString&)
{
	// Men 10, 11 (squad 4) and 12 (squad 6) stood in building 2; man 13 (squad 4) in building 5; man 99 is the enemy's.
	const auto Stood = [](uint32 Target, uint32& Squad, uint32& Building) {
		switch (Target)
		{
		case 10: case 11: Squad = 4; Building = 2; return true;
		case 12: Squad = 6; Building = 2; return true;
		case 13: Squad = 4; Building = 5; return true;
		default: return false;
		}
	};
	const uint8 Own[] = {0, 0, 1, 0, 0, 1};
	const auto Damaged = [](uint32 B, int32 S) { return FStepEvent{EStepEvent::BuildingDamaged, B, S, 0}; };
	const auto Killed = [](uint32 T) { return FStepEvent{EStepEvent::Kill, 0, 0, T}; };
	const auto Struck = [](uint32 T) { return FStepEvent{EStepEvent::Hit, 0, 0, T}; };

	// Building 2 falls to state 4: 10 and 12 die of it, 11 was shot dead (a Hit on him), 13 is another building's, 99 the enemy's.
	TArray<FCollapseNews> News = CollapseNewsOfStep({Damaged(2, 4), Killed(12), Killed(10), Struck(11), Killed(11), Killed(13), Killed(99)}, Own, Stood);
	if (TestEqual(TEXT("one collapse"), News.Num(), 1))
	{
		TestEqual(TEXT("building"), News[0].Building, 2u);
		TestEqual(TEXT("state"), News[0].State, 4);
		if (TestEqual(TEXT("two squads"), News[0].Lost.Num(), 2))
		{
			TestEqual(TEXT("squad 4 lost the one"), News[0].Lost[0].Value, 1);
			TestEqual(TEXT("squad 6 lost the one"), News[0].Lost[1].Value, 1);
		}
	}
	// State 3 counts; state 2 does not.
	TestEqual(TEXT("state 3"), CollapseNewsOfStep({Damaged(2, 3)}, Own, Stood).Num(), 1);
	TestEqual(TEXT("state 2 is no collapse"), CollapseNewsOfStep({Damaged(2, 2)}, Own, Stood).Num(), 0);
	// A building that held no own man before the step (another side's, or empty): no news.
	TestEqual(TEXT("not an own garrison"), CollapseNewsOfStep({Damaged(3, 4), Killed(10)}, Own, Stood).Num(), 0);
	// An own garrison whose men all lived: the collapsed toast only, no losses.
	News = CollapseNewsOfStep({Damaged(5, 3)}, Own, Stood);
	if (TestEqual(TEXT("garrison of 5"), News.Num(), 1))
	{
		TestEqual(TEXT("nobody lost"), News[0].Lost.Num(), 0);
	}
	// A building index past the table is ignored.
	TestEqual(TEXT("out of range"), CollapseNewsOfStep({Damaged(40, 4)}, Own, Stood).Num(), 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingDebugTest, "Contention.BuildingHud.Debug",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingDebugTest::RunTest(const FString&)
{
	// D, SP and the state number per building (buildings.md 19.11); map 01's village_house_1 has SP 132.
	TestEqual(TEXT("line"), DebugLine(12, TEXT("house"), 53, 132, 2), FString(TEXT("b12 house D 53 SP 132 S2")));
	// The overlay exists, is its own bit and is on in `all`.
	bool bFound = false;
	for (const ContentionOverlay::FOverlayInfo& Info : ContentionOverlay::GetOverlays())
	{
		bFound |= Info.Bit == ContentionOverlay::Buildings && FString(Info.Name) == TEXT("buildings");
	}
	TestTrue(TEXT("buildings overlay listed"), bFound);
	TestTrue(TEXT("in All"), (ContentionOverlay::All & ContentionOverlay::Buildings) != 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingWindowTest, "Contention.BuildingHud.Window",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingWindowTest::RunTest(const FString&)
{
	// buildings.md 13: 0.8 m toward the first outside 4-neighbour, order E, N, W, S (sim y north).
	TestEqual(TEXT("east first"), WindowOffset(true, true, true, true), FVector2f(0.8f, 0.f));
	TestEqual(TEXT("north when east is inside"), WindowOffset(false, true, true, true), FVector2f(0.f, 0.8f));
	TestEqual(TEXT("west next"), WindowOffset(false, false, true, true), FVector2f(-0.8f, 0.f));
	TestEqual(TEXT("south last"), WindowOffset(false, false, false, true), FVector2f(0.f, -0.8f));
	TestEqual(TEXT("an inner cell stays put"), WindowOffset(false, false, false, false), FVector2f::ZeroVector);
	// Height floor x 3.5 + 0.5 with the data's storey height.
	TestEqual(TEXT("ground floor"), WindowHeightM(0, 3.5f), 0.5f);
	TestEqual(TEXT("first floor"), WindowHeightM(1, 3.5f), 4.0f);
	TestEqual(TEXT("second floor"), WindowHeightM(2, 3.5f), 7.5f);
	TestEqual(TEXT("a negative floor is the ground floor"), WindowHeightM(-1, 3.5f), 0.5f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingGarrisonClickTest, "Contention.BuildingHud.GarrisonClick",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingGarrisonClickTest::RunTest(const FString&)
{
	using ContentionHud::EPace;
	TestFalse(TEXT("a first plain click waits"), GarrisonClickPace({}, false, false).IsSet());
	TestEqual(TEXT("second click: fast"), GarrisonClickPace({}, false, true).Get(EPace::Normal), EPace::Fast);
	TestEqual(TEXT("Ctrl: careful"), GarrisonClickPace({}, true, false).Get(EPace::Normal), EPace::Careful);
	TestEqual(TEXT("Ctrl on a second click: careful"), GarrisonClickPace({}, true, true).Get(EPace::Normal), EPace::Careful);
	TestEqual(TEXT("armed careful wins over a double click"), GarrisonClickPace(EPace::Careful, false, true).Get(EPace::Fast), EPace::Careful);
	TestEqual(TEXT("armed normal goes out at once"), GarrisonClickPace(EPace::Normal, false, false).Get(EPace::Fast), EPace::Normal);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingGarrisonNewsTest, "Contention.BuildingHud.GarrisonNews",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingGarrisonNewsTest::RunTest(const FString&)
{
	TestTrue(TEXT("own squad all inside"), GarrisonIsNews(true, true, false));
	TestFalse(TEXT("own squad out, not broken: no toast"), GarrisonIsNews(true, false, false));
	TestTrue(TEXT("own squad out after breaking"), GarrisonIsNews(true, false, true));
	TestFalse(TEXT("an enemy squad all inside"), GarrisonIsNews(false, true, false));
	TestFalse(TEXT("an enemy squad out broken"), GarrisonIsNews(false, false, true));
	// The roof marker: our count wins; the enemy's marker needs a spotted man; nothing when none is.
	TestTrue(TEXT("own men: count"), MarkerOf(3, 0) == EMarker::OwnCount);
	TestTrue(TEXT("enemy spotted: marker"), MarkerOf(0, 2) == EMarker::EnemySpotted);
	TestTrue(TEXT("enemy inside, none spotted: nothing"), MarkerOf(0, 0) == EMarker::None);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
