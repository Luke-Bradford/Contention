#include "ContentionBuildingFire.h"
#include "ContentionBuildingHud.h"
#include "ContentionBuildingMesh.h"
#include "ContentionBuildingModel.h"
#include "ContentionCoords.h"
#include "ContentionGarrisonWindows.h"
#include "ContentionHearth.h"
#include "ContentionSections.h"
#include "Engine/StaticMesh.h"
#include "Misc/AutomationTest.h"
#include "simcore/world.h"
#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.BuildingFire;Quit" -unattended
// -nullrhi -nosplash -log
// Building fire as the player sees it (#1035, docs/design/building-fire.md 8 and 12): the levels per stage, the window anchors,
// the cloud's centre cell, the roof contract, the HUD's words, countdown and cursor, and the toasts of one step.

using namespace ContentionBuildingFire;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingFireLevelsTest, "Contention.BuildingFire.Levels",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingFireLevelsTest::RunTest(const FString&)
{
	const FLook Look;
	// Not ignited: nothing. Out of range: nothing.
	const FLevels None = LevelsAt(StageNone, 5.f, Look);
	TestTrue(TEXT("stage 0 draws nothing"), None.WindowSmoke == 0.f && None.WindowFlame == 0.f && None.Column == 0.f && None.Smoulder == 0.f);
	TestTrue(TEXT("stage 5 draws nothing"), LevelsAt(5, 5.f, Look).Column == 0.f);
	// 1 burning: smoke from the roof and the windows at once, the first flames grow in a share of the windows.
	const FLevels Lit = LevelsAt(StageBurning, 0.f, Look);
	TestTrue(TEXT("1: smoke from roof and windows at once"), Lit.WindowSmoke > 0.f && Lit.RoofSmoke > 0.f);
	TestEqual(TEXT("1: no window alight at the first tick"), Lit.FlameShare, 0.f);
	const FLevels Grown = LevelsAt(StageBurning, Look.FirstFlamesS, Look);
	TestTrue(TEXT("1: the first flames are a share of the windows"), Grown.FlameShare > 0.f && Grown.FlameShare < 1.f);
	TestEqual(TEXT("1: no roof flame"), Grown.RoofFlame, 0.f);
	// 2 untenable: flames at every window.
	const FLevels Untenable = LevelsAt(StageUntenable, 0.f, Look);
	TestEqual(TEXT("2: every window alight"), Untenable.FlameShare, 1.f);
	TestEqual(TEXT("2: no roof flame yet"), Untenable.RoofFlame, 0.f);
	// 3 fallen: flames through the roof, no smoke through a roof that is gone.
	const FLevels Fallen = LevelsAt(StageFallen, 0.f, Look);
	TestTrue(TEXT("3: flames through the roof"), Fallen.RoofFlame > 0.f);
	TestEqual(TEXT("3: no roof smoke"), Fallen.RoofSmoke, 0.f);
	TestTrue(TEXT("3: the strongest light"), Fallen.Light >= Untenable.Light && Untenable.Light >= Grown.Light);
	// 4 out: smouldering, no flame, gone after SmoulderS.
	const FLevels Out = LevelsAt(StageOut, 0.f, Look);
	TestTrue(TEXT("4: smoulder, no flame, no column, no light"),
		Out.Smoulder == 1.f && Out.WindowFlame == 0.f && Out.RoofFlame == 0.f && Out.Column == 0.f && Out.Light == 0.f);
	TestTrue(TEXT("4: the smoulder dies away"), LevelsAt(StageOut, Look.SmoulderS * 0.5f, Look).Smoulder < 1.f);
	TestEqual(TEXT("4: and is gone"), LevelsAt(StageOut, Look.SmoulderS, Look).Smoulder, 0.f);
	// When each stage begins: the class's ages (building_fire.upper: 10, 120, 600).
	TestEqual(TEXT("stage 1 at 0"), StageStartS(StageBurning, 10, 120, 600), 0.f);
	TestEqual(TEXT("stage 2 at untenable_s"), StageStartS(StageUntenable, 10, 120, 600), 10.f);
	TestEqual(TEXT("stage 3 at fall_s"), StageStartS(StageFallen, 10, 120, 600), 120.f);
	TestEqual(TEXT("stage 4 at burn_s"), StageStartS(StageOut, 10, 120, 600), 600.f);
	TestTrue(TEXT("on fire: 1 to 3"), !OnFire(0) && OnFire(1) && OnFire(2) && OnFire(3) && !OnFire(4));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingFireWindowsTest, "Contention.BuildingFire.Windows",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingFireWindowsTest::RunTest(const FString&)
{
	// A 12 x 6 m footprint, counter-clockwise (x east, y north): 4 + 2 + 4 + 2 windows at 3 m.
	const TArray<FVector2f> Ccw = {{0.f, 0.f}, {12.f, 0.f}, {12.f, 6.f}, {0.f, 6.f}};
	const TArray<FWindow> W = WindowPoints(Ccw, 3.f, 0.5f);
	TestEqual(TEXT("12 windows"), W.Num(), 12);
	if (W.Num() == 12)
	{
		TestTrue(TEXT("the first on the south face, half a step in, outside the wall"), W[0].AtM.Equals(FVector2f(1.5f, -0.5f), 1e-4f));
		TestTrue(TEXT("its normal points south (out)"), W[0].Normal.Equals(FVector2f(0.f, -1.f), 1e-4f));
		TestTrue(TEXT("the east face's point east"), W[4].Normal.Equals(FVector2f(1.f, 0.f), 1e-4f) && W[4].Face == 1);
	}
	// The same footprint clockwise: the same points, still outside.
	const TArray<FVector2f> Cw = {{0.f, 0.f}, {0.f, 6.f}, {12.f, 6.f}, {12.f, 0.f}};
	const TArray<FWindow> W2 = WindowPoints(Cw, 3.f, 0.5f);
	bool bAllOutside = W2.Num() == 12;
	for (const FWindow& X : W2)
	{
		bAllOutside &= X.AtM.X < 0.f || X.AtM.X > 12.f || X.AtM.Y < 0.f || X.AtM.Y > 6.f;
	}
	TestTrue(TEXT("either winding: every anchor outside the walls"), bAllOutside);
	// A short edge of half a step or more gets one; a shorter one none; a bad footprint none.
	const TArray<FVector2f> Small = {{0.f, 0.f}, {1.6f, 0.f}, {0.f, 1.2f}};
	const TArray<FVector2f> Line = {{0.f, 0.f}, {5.f, 0.f}};
	TestEqual(TEXT("edges of 1.6 and 2 m: one each; 1.2 m: none"), WindowPoints(Small, 3.f, 0.f).Num(), 2);
	TestEqual(TEXT("two points: none"), WindowPoints(Line, 3.f, 0.f).Num(), 0);
	TestEqual(TEXT("no spacing: none"), WindowPoints(Ccw, 0.f, 0.f).Num(), 0);

	// The windows alight: none at 0, all at 1, and the set only grows with the share.
	bool bGrows = true;
	int32 AtHalf = 0;
	for (int32 I = 0; I < 200; ++I)
	{
		bGrows &= !WindowAlight(7, I, 0.f) && WindowAlight(7, I, 1.f) && (!WindowAlight(7, I, 0.3f) || WindowAlight(7, I, 0.6f));
		AtHalf += WindowAlight(7, I, 0.5f) ? 1 : 0;
	}
	TestTrue(TEXT("none at 0, all at 1, the set only grows"), bGrows);
	TestTrue(TEXT("about half at 0.5"), AtHalf > 70 && AtHalf < 130);

	// building-fire.md 9: the cloud's centre cell is floor((xmin + xmax) / 4), floor((ymin + ymax) / 4).
	const TArray<FVector2f> House = {{480.f, 458.f}, {496.f, 458.f}, {496.f, 476.f}, {480.f, 476.f}};
	const TArray<FVector2f> Tiny = {{1.f, 1.f}, {4.f, 1.f}, {4.f, 4.f}};
	TestEqual(TEXT("cloud centre cell"), CloudCentreCell(House), FIntPoint(244, 233));
	TestEqual(TEXT("rounded down"), CloudCentreCell(Tiny), FIntPoint(1, 1));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingFireCoverTest, "Contention.BuildingFire.FlameCover",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingFireCoverTest::RunTest(const FString&)
{
	// #1207: how much flame a burning building shows comes from the sim's stage and age alone (building_fire.shell: 30, 240, 480).
	const FLook Look;
	const float U = 30.f, Fall = 240.f, Burn = 480.f;
	TestTrue(TEXT("stage 0 shows none"), FlameCoverAt(StageNone, 10.f, U, Fall, Burn, Look).IsEmpty());
	TestTrue(TEXT("stage 1 shows none (inside: smoke and the windows)"), FlameCoverAt(StageBurning, 20.f, U, Fall, Burn, Look).IsEmpty());
	TestTrue(TEXT("stage 4 shows none (the smoulder)"), FlameCoverAt(StageOut, 490.f, U, Fall, Burn, Look).IsEmpty());
	TestTrue(TEXT("bad ages show none"), FlameCoverAt(StageFallen, 300.f, U, U, Burn, Look).IsEmpty()
		&& FlameCoverAt(StageFallen, std::numeric_limits<float>::quiet_NaN(), U, Fall, Burn, Look).IsEmpty());
	// 2: venting through the roof, the share growing over the stage to VentShare.
	TestTrue(TEXT("2: nothing the instant it begins"), FlameCoverAt(StageUntenable, U, U, Fall, Burn, Look).IsEmpty());
	const FFlameCover Mid = FlameCoverAt(StageUntenable, 0.5f * (U + Fall), U, Fall, Burn, Look);
	TestEqual(TEXT("2: half way, half the vents"), Mid.Share, 0.5f * Look.VentShare, 1e-5f);
	TestEqual(TEXT("2: at the vent heat"), Mid.Heat, Look.VentHeat);
	// 3: the whole footprint at full heat, then dying down before burn_s.
	const FFlameCover Full = FlameCoverAt(StageFallen, Fall, U, Fall, Burn, Look);
	TestTrue(TEXT("3: the fall sets the whole footprint alight"), Full.Heat == 1.f && Full.Share == 1.f);
	TestTrue(TEXT("3: still full before the die-down"), FlameCoverAt(StageFallen, Burn - Look.DieDownS - 1.f, U, Fall, Burn, Look).Heat == 1.f);
	const FFlameCover Dying = FlameCoverAt(StageFallen, Burn - 0.5f * Look.DieDownS, U, Fall, Burn, Look);
	TestTrue(TEXT("3: dying down, less heat and less of the footprint"), Dying.Heat == 0.5f && Dying.Share < 1.f && Dying.Share > Look.DieDownShare);
	TestTrue(TEXT("3: nothing left at burn_s"), FlameCoverAt(StageFallen, Burn, U, Fall, Burn, Look).IsEmpty());
	const FFlameCover Short = FlameCoverAt(StageFallen, 60.f + 30.f, 10.f, 60.f, 120.f, Look); // whole: 60 s of stage 3
	TestEqual(TEXT("3: a short stage 3 dies down over its second half only"), Short.Heat, 1.f);
	// Points light and go dark one by one, in rank order.
	const int32 N = 6;
	TestTrue(TEXT("full: every point at full heat"), PointHeat(Full, 0, N) == 1.f && PointHeat(Full, N - 1, N) == 1.f);
	TestEqual(TEXT("out of range: dark"), PointHeat(Full, N, N), 0.f);
	TestTrue(TEXT("half way through 2: the first vent lit, the last point dark"), PointHeat(Mid, 0, N) > 0.f && PointHeat(Mid, N - 1, N) == 0.f);
	TestEqual(TEXT("the drawn level: points alight, heat in tenths"), DrawnLevel(Full, N), FIntPoint(N, 10));
	TestEqual(TEXT("no fire: level 0"), DrawnLevel(FFlameCover(), N), FIntPoint(0, 0));
	TestTrue(TEXT("dying: fewer points alight"), DrawnLevel(Dying, N).X < N && DrawnLevel(Dying, N).X > 0);
	// When each lights: the vents through stage 2 (rank 0 at once), the rest at the fall; and the cover agrees.
	TestEqual(TEXT("rank 0 lights at untenable_s"), PointLitAtS(0, N, U, Fall, Look), U);
	TestEqual(TEXT("rank 5 waits for the fall"), PointLitAtS(5, N, U, Fall, Look), Fall);
	const float Lit1 = PointLitAtS(1, N, U, Fall, Look);
	TestTrue(TEXT("rank 1 lights during stage 2"), Lit1 > U && Lit1 < Fall);
	TestTrue(TEXT("dark just before, alight just after"), PointHeat(FlameCoverAt(StageUntenable, Lit1 - 0.5f, U, Fall, Burn, Look), 1, N) == 0.f
		&& PointHeat(FlameCoverAt(StageUntenable, Lit1 + 0.5f, U, Fall, Burn, Look), 1, N) > 0.f);
	// The points: a 12 x 8 m footprint of 2 m cells (6 x 4), from the middle out, at least 4 m apart, at most 6.
	TArray<FVector2f> Cells;
	for (int32 Y = 0; Y < 4; ++Y)
	{
		for (int32 X = 0; X < 6; ++X)
		{
			Cells.Add(FVector2f(1.f + 2.f * X, 1.f + 2.f * Y));
		}
	}
	const TArray<int32> P = FlamePoints(Cells, 4.f, 6);
	TestEqual(TEXT("six points"), P.Num(), 6);
	bool bApart = true;
	for (int32 I = 0; I < P.Num(); ++I)
	{
		for (int32 J = I + 1; J < P.Num(); ++J)
		{
			bApart &= FVector2f::Distance(Cells[P[I]], Cells[P[J]]) >= 4.f - 1e-4f;
		}
	}
	TestTrue(TEXT("at least the spacing apart"), bApart);
	TestTrue(TEXT("the first is a middle cell"), P.Num() > 0 && FVector2f::Distance(Cells[P[0]], FVector2f(6.f, 4.f)) < 1.5f);
	TestTrue(TEXT("the next is a far end"), P.Num() > 1 && FVector2f::Distance(Cells[P[1]], Cells[P[0]]) > 5.f);
	TestEqual(TEXT("the same cells give the same points"), FlamePoints(Cells, 4.f, 6), P);
	TestEqual(TEXT("a shed of two cells: one point"), FlamePoints({FVector2f(1.f, 1.f), FVector2f(3.f, 1.f)}, 4.f, 6).Num(), 1);
	TestEqual(TEXT("capped"), FlamePoints(Cells, 2.f, 3).Num(), 3);
	TestEqual(TEXT("no cells: none"), FlamePoints({}, 4.f, 6).Num(), 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingFireRoofTest, "Contention.BuildingFire.RoofContract",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingFireRoofTest::RunTest(const FString&)
{
	using namespace ContentionSections;
	// building-fire.md 8: from stage 3 every roof cell reads open, whatever roofState says; before, the sim's state.
	TestTrue(TEXT("stages 0-2 keep the roof"), !RoofGone(0) && !RoofGone(1) && !RoofGone(2));
	TestTrue(TEXT("stages 3-4: gone"), RoofGone(3) && RoofGone(4));
	TestTrue(TEXT("an intact cell of a fallen fire is open"), DrawnRoof(ERoofState::Intact, StageFallen) == ERoofState::Open);
	TestTrue(TEXT("a holed one too (a later hit does not close it)"), DrawnRoof(ERoofState::Holed, StageOut) == ERoofState::Open);
	TestTrue(TEXT("before the fall the sim's state"), DrawnRoof(ERoofState::Holed, StageUntenable) == ERoofState::Holed);
	// The grey box marks a hole in a standing roof; a roof gone whole gets no marker (no dark lid over the fire).
	FRoofDraw Cell;
	Cell.State = ERoofState::Holed;
	TestEqual(TEXT("a holed cell of a standing roof: a 1 m marker"), RoofMarkerM(Cell), 1.f);
	Cell.State = DrawnRoof(ERoofState::Holed, StageFallen);
	Cell.bRoofGone = RoofGone(StageFallen);
	TestEqual(TEXT("the same cell once the fire has fallen: none"), RoofMarkerM(Cell), 0.f);
	// #616: nor over a building drawn in state 2 or more (buildings.md 19.1: the roof is gone from structural on; state 3 is the half
	// that fell): those markers hung in the air over the farmhouse's fallen half in the battle run.
	TestTrue(TEXT("states 0 and 1 have a roof"), RoofStanding(0, false) && RoofStanding(1, false));
	TestFalse(TEXT("state 2 has none"), RoofStanding(2, false));
	TestFalse(TEXT("state 3 (half fallen) has none"), RoofStanding(3, false));
	TestFalse(TEXT("state 4 has none"), RoofStanding(4, false));
	TestFalse(TEXT("a fallen fire takes it at state 0"), RoofStanding(0, RoofGone(StageFallen)));
	TestTrue(TEXT("a fire before its fall leaves it"), RoofStanding(1, RoofGone(StageUntenable)));
	// The fall reaches the view as a whole read: a BuildingFire at stage 3 rebuilds the building (once), stages 1, 2 and 4 do not.
	FLedger Ledger;
	simcore::CombatEvent Fire;
	Fire.type = simcore::CombatEventType::BuildingFire;
	Fire.building = 4;
	Fire.fireStage = StageUntenable;
	Fire.tick = 200;
	Fire.seq = 1;
	TestFalse(TEXT("stage 2 is not the view's"), Ledger.Accept(Fire));
	Fire.fireStage = StageFallen;
	Fire.seq = 2;
	TestTrue(TEXT("stage 3 is taken"), Ledger.Accept(Fire));
	TestFalse(TEXT("its replay is not"), Ledger.Accept(Fire));
	Fire.fireStage = StageOut;
	Fire.tick = 600;
	Fire.seq = 3;
	TestFalse(TEXT("stage 4 is not: the roof was already read gone"), Ledger.Accept(Fire));
	const FLedger::FFrame Frame = Ledger.TakeDirty();
	TestTrue(TEXT("one whole read of that building"), Frame.Rebuild.Num() == 1 && Frame.Rebuild[0] == 4);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingFireHudTest, "Contention.BuildingFire.Hud",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingFireHudTest::RunTest(const FString&)
{
	// The badge's flame on a building on fire; the countdown only on an own garrison's building in stage 1.
	TestTrue(TEXT("flame in stages 1-3"), ShowsFlame(1) && ShowsFlame(2) && ShowsFlame(3) && !ShowsFlame(0) && !ShowsFlame(4));
	TestTrue(TEXT("countdown: stage 1 with own men in"), ShowsCountdown(1, 4));
	TestFalse(TEXT("not without own men"), ShowsCountdown(1, 0));
	TestFalse(TEXT("not once untenable"), ShowsCountdown(2, 4));
	// Seconds to stage 2 from the sim's tick: t_i 100, untenable_s 30 at 20 ticks a second, rounded up, never below 0.
	TestEqual(TEXT("at ignition: 30 s"), SecondsToUntenable(100, 100, 30, 20), 30);
	TestEqual(TEXT("a tick later: still 30 s (rounded up)"), SecondsToUntenable(101, 100, 30, 20), 30);
	TestEqual(TEXT("the last tick before: 1 s"), SecondsToUntenable(699, 100, 30, 20), 1);
	TestEqual(TEXT("at stage 2: 0"), SecondsToUntenable(700, 100, 30, 20), 0);
	TestEqual(TEXT("past it: 0"), SecondsToUntenable(900, 100, 30, 20), 0);
	TestEqual(TEXT("countdown text"), CountdownText(20), FString(TEXT("OUT IN 20 s")));
	// Toasts and the debug overlay.
	TestEqual(TEXT("on fire toast"), OnFireText(TEXT("village_house_1")), FString(TEXT("village_house_1 is on fire")));
	TestEqual(TEXT("driven out toast"), DrivenOutText(TEXT("Rifle Squad 2")), FString(TEXT("Rifle Squad 2 driven out by fire")));
	TestEqual(TEXT("debug: F / ignite_points and the stage"), DebugText(12, 20, 0), FString(TEXT("F 12/20 fire 0")));
	TestTrue(TEXT("debug: nothing for a building that cannot burn"), DebugText(0, 0, 0).IsEmpty());
	// The Garrison cursor over a building on fire reads ON FIRE in red; a ruin still has no cursor.
	const TOptional<ContentionBuildingHud::FEnterCursor> C = ContentionBuildingHud::EnterCursor(1, 14, 0, 9, true);
	if (TestTrue(TEXT("a cursor over the burning house"), C.IsSet()))
	{
		TestEqual(TEXT("ON FIRE"), C->Text, OnFireCursorText());
		TestTrue(TEXT("in red"), C->bFull);
	}
	TestFalse(TEXT("no cursor over a burning ruin"), ContentionBuildingHud::EnterCursor(4, 0, 0, 9, true).IsSet());
	const TOptional<ContentionBuildingHud::FEnterCursor> Cold = ContentionBuildingHud::EnterCursor(2, 14, 0, 9, false);
	TestTrue(TEXT("a burnt-out house takes men again"), Cold.IsSet() && Cold->Text == TEXT("14 room"));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingFireNewsTest, "Contention.BuildingFire.News",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingFireNewsTest::RunTest(const FString&)
{
	// Own men in building 3 before the step; own squads 5 (in 3), 2 (in 3) and 7 (in 6) held buildings.
	const TArray<uint8> OwnBefore = {0, 0, 0, 1, 0, 0, 0};
	const TArray<FHeld> Held = {{5, 3}, {2, 3}, {7, 6}};
	// The sim's drive-out put squads 2 and 5 out of building 3 (squad 7's building did not reach stage 2).
	const auto Left = [](uint32 Squad, uint32 Building) { return Building == 3 && (Squad == 2 || Squad == 5); };
	TArray<TPair<uint32, int32>> Events;
	Events.Add({6u, 1});
	Events.Add({3u, 2});
	Events.Add({1u, 3});
	Events.Add({2u, 4});
	const TArray<FFireNews> News = FireNewsOfStep(Events, OwnBefore, Held, Left);
	if (!TestEqual(TEXT("stages 1 and 2 only"), News.Num(), 2))
	{
		return false;
	}
	TestTrue(TEXT("building 6 caught, no own men in it"), News[0].Building == 6 && News[0].Stage == 1 && !News[0].bOwnInside
		&& News[0].DrivenOut.IsEmpty());
	TestTrue(TEXT("building 3 untenable with own men in"), News[1].Building == 3 && News[1].Stage == 2 && News[1].bOwnInside);
	TestTrue(TEXT("squads 2 and 5 driven out, ascending"), News[1].DrivenOut == TArray<uint32>({2, 5}));
	// A squad that still holds the building is not news.
	TArray<TPair<uint32, int32>> Untenable;
	Untenable.Add({3u, 2});
	const TArray<FFireNews> None = FireNewsOfStep(Untenable, OwnBefore, Held, [](uint32, uint32) { return false; });
	TestTrue(TEXT("nobody left: no squad named"), None.Num() == 1 && None[0].DrivenOut.IsEmpty());
	TArray<TPair<uint32, int32>> Far;
	Far.Add({40u, 1});
	const TArray<FFireNews> FarNews = FireNewsOfStep(Far, OwnBefore, Held, Left);
	TestTrue(TEXT("a building index past the flags is not own"), FarNews.Num() == 1 && !FarNews[0].bOwnInside);
	// Driven out: no longer holding the building and alive, whether still at the door (Exiting) or out in the same step.
	TestTrue(TEXT("out and alive: driven out"), DrivenOut(false, true));
	TestFalse(TEXT("still holding: not driven out"), DrivenOut(true, true));
	TestFalse(TEXT("all dead: not driven out"), DrivenOut(false, false));
	return true;
}

namespace
{
// A window fire's anchors against the pane of glass they came from (#1231), in the pane's own wall frame (cm): along the wall, out
// of the glass, up from its centre. Centre and Out are where the pane's glass is (world cm) and the way it faces (world, horizontal),
// worked out by the caller. Every check that the fire stands in that opening; the failures are named for What.
bool CheckGlassFire(FAutomationTestBase& Test, const FString& What, const ContentionGarrisonWindows::FPane& P, const FVector& Centre,
	const FVector& Out, float OutsetM, float LiftCm, bool bQuiet)
{
	const FGlassFire G = GlassFire(P.AtM, P.BottomCm, P.OutM, P.WidthM, P.HeightM, 0.f, 0.f, OutsetM, LiftCm);
	const FVector Along = FVector::CrossProduct(Out, FVector::UpVector);
	const auto Local = [&](const FVector& At) {
		const FVector D = At - Centre;
		return FVector(FVector::DotProduct(D, Along), FVector::DotProduct(D, Out), D.Z);
	};
	const double WidthCm = P.WidthM * 100.0, HeightCm = P.HeightM * 100.0;
	const FVector Foot = Local(G.Foot);
	bool bOk = true;
	const auto Check = [&](const TCHAR* Claim, bool bTrue) {
		bOk &= bTrue;
		if (!bTrue || !bQuiet)
		{
			Test.TestTrue(*FString::Printf(TEXT("%s: %s"), *What, Claim), bTrue);
		}
	};
	Check(TEXT("out is the way the glass faces"), G.Out.Equals(Out, 1e-3));
	// The #1073 flame: on the pane's centre line, a quarter up the glass, OutsetM in front of it.
	Check(TEXT("the flame's foot is on the opening's centre line"), FMath::Abs(Foot.X) < 0.5);
	Check(TEXT("the flame's foot is OutsetM out of the glass"), FMath::IsNearlyEqual(Foot.Y, OutsetM * 100.0, 0.5));
	Check(TEXT("the flame's foot is a quarter up the glass"), FMath::IsNearlyEqual(Foot.Z, -0.25 * HeightCm, 0.5));
	Check(TEXT("the smoke starts over the foot"), G.Smoke.Equals(G.Foot + FVector(0.0, 0.0, LiftCm), 0.01));
	// Codex's pane: centred on the glass along the wall and up, its depth's centre where Panel puts it, the glass's size.
	ContentionHearth::FPane Pane;
	if (P.WidthM > 0.f && P.HeightM > 0.f && ContentionHearth::Panel(P.WidthM, P.HeightM, 0.f, 0.f, Pane))
	{
		const FVector Cube = Local(G.Cube.GetLocation());
		Check(TEXT("the pane is centred on the glass along the wall"), FMath::Abs(Cube.X) < 0.5);
		Check(TEXT("the pane is centred on the glass's height"), FMath::Abs(Cube.Z) < 0.5);
		Check(TEXT("the pane's depth is Panel's"), FMath::IsNearlyEqual(Cube.Y, Pane.Cube.CentreM.Y * 100.0, 0.5));
		Check(TEXT("the pane is the glass's width and height"),
			G.Cube.GetScale3D().Equals(FVector(P.WidthM, Pane.Cube.SizeM.Y, P.HeightM), 1e-3));
		Check(TEXT("the pane's +X runs along the wall, +Y out"),
			G.Cube.GetUnitAxis(EAxis::X).Equals(Along, 1e-3) && G.Cube.GetUnitAxis(EAxis::Y).Equals(Out, 1e-3));
		Check(TEXT("the glass is the whole pane (no wall margin)"), G.Ratio.Equals(FVector2f::UnitVector, 1e-4f));
		Check(TEXT("the flame stands inside the opening"), FMath::Abs(Foot.X) <= 0.5 * WidthCm && FMath::Abs(Foot.Z) <= 0.5 * HeightCm);
	}
	else
	{
		Check(TEXT("no pane: the identity (the flame is drawn instead)"), G.Cube.Equals(FTransform::Identity, 0.0));
	}
	return bOk;
}

// A pane's glass centre (world cm) and the way it faces (world), from the pane alone (ContentionCoords, not GlassFire).
FVector PaneCentre(const ContentionGarrisonWindows::FPane& P)
{
	return ContentionCoords::ToWorld(P.AtM, P.BottomCm + P.HeightM * 50.0);
}
FVector PaneOut(const ContentionGarrisonWindows::FPane& P)
{
	return (ContentionCoords::ToWorld(P.AtM + P.OutM, 0.0) - ContentionCoords::ToWorld(P.AtM, 0.0)).GetSafeNormal();
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingFireGlassTest, "Contention.BuildingFire.GlassFire",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingFireGlassTest::RunTest(const FString&)
{
	// #1231: a run-20 model's window fire stands at its Window_ sockets (X out of the glass, scale X width, Z height, in metres).
	const FLook Look;
	const TPair<const TCHAR*, FTransform> Sockets[] = {
		{TEXT("socket facing world +Y"), FTransform(FRotator(0.f, 90.f, 0.f), FVector(100.f, -200.f, 300.f), FVector(1.1f, 1.f, 1.f))},
		{TEXT("socket at 33 degrees, tall"), FTransform(FRotator(0.f, 33.f, 0.f), FVector(-450.f, 720.f, 412.f), FVector(0.9f, 1.f, 1.4f))},
		{TEXT("zero-width socket"), FTransform(FRotator(0.f, -120.f, 0.f), FVector(10.f, 20.f, 250.f), FVector(0.f, 1.f, 1.f))},
	};
	for (const TPair<const TCHAR*, FTransform>& S : Sockets)
	{
		const ContentionGarrisonWindows::FPane P = ContentionGarrisonWindows::PaneFromSocket(S.Value);
		// The frame the checks use is the socket's own: its location and its X axis on the ground plane.
		const FVector Fwd = S.Value.GetRotation().GetForwardVector();
		const FVector Out = FVector(Fwd.X, Fwd.Y, 0.0).GetSafeNormal();
		TestTrue(*FString::Printf(TEXT("%s: the pane's glass is the socket's"), S.Key), PaneCentre(P).Equals(S.Value.GetLocation(), 0.1)
			&& PaneOut(P).Equals(Out, 1e-3));
		// GlassFire normalises the direction it is given; a socket's comes unit already (PaneFromSocket: OutSim.GetSafeNormal()).
		TestTrue(*FString::Printf(TEXT("%s: the pane faces a unit direction"), S.Key), FMath::IsNearlyEqual(P.OutM.Size(), 1.f, 1e-5f));
		CheckGlassFire(*this, S.Key, P, S.Value.GetLocation(), Out, Look.WindowOutsetM, 60.f, false);
	}
	// A drawn frame (#1105) keeps its wall margins: the pane is wider and taller than the glass.
	const FGlassFire Framed = GlassFire(FVector2f(3.f, 4.f), 150.f, FVector2f(0.f, -1.f), 1.f, 1.2f, 0.3f, 0.2f, Look.WindowOutsetM, 60.f);
	TestTrue(TEXT("a frame's margins: the glass is less than the pane"), Framed.Ratio.X < 1.f && Framed.Ratio.Y < 1.f);
	TestTrue(TEXT("a frame's out: sim south is world +Y"), Framed.Out.Equals(FVector(0.0, 1.0, 0.0), 1e-4));
	// A direction that is not unit is normalised: the foot is still OutsetM out of the glass, not three times it.
	const FGlassFire Long = GlassFire(FVector2f(3.f, 4.f), 150.f, FVector2f(0.f, -3.f), 1.f, 1.2f, 0.3f, 0.2f, Look.WindowOutsetM, 60.f);
	TestTrue(TEXT("a long out vector: the foot is OutsetM out"), Long.Foot.Equals(Framed.Foot, 0.01) && Long.Out.Equals(Framed.Out, 1e-4));

	// The models the B2 replay burns (#1231 done-when), intact and half-down, in the mesh's own frame (the placement is a turn and a
	// shift, which the checks do not depend on), read by the map view's own socket loop. Skipped where they are not imported.
	int32 Meshes = 0, Panes = 0;
	for (const TCHAR* Id : {TEXT("farmhouse"), TEXT("village_house_1")})
	{
		for (const FString& Path : {ContentionBuildingModel::MeshPath(Id),
				 ContentionBuildingModel::MeshPath(Id, ContentionBuildingMesh::StatePartial, ContentionBuildingModel::HalfLow),
				 ContentionBuildingModel::MeshPath(Id, ContentionBuildingMesh::StatePartial, ContentionBuildingModel::HalfHigh)})
		{
			const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
			TArray<ContentionGarrisonWindows::FPane> Found;
			if (Mesh)
			{
				ContentionGarrisonWindows::MeshPanes(*Mesh, FTransform::Identity, Found);
			}
			int32 Good = 0;
			for (int32 I = 0; I < Found.Num(); ++I)
			{
				const FString What = FString::Printf(TEXT("%s pane %d"), *FPaths::GetBaseFilename(Path), I);
				Good += CheckGlassFire(*this, What, Found[I], PaneCentre(Found[I]), PaneOut(Found[I]), Look.WindowOutsetM, 60.f, true) ? 1 : 0;
			}
			if (Mesh && Found.IsEmpty())
			{
				AddWarning(FString::Printf(TEXT("%s has no Window_ sockets: its window fire is not checked (re-run setup_building_windows.py)"),
					*FPaths::GetBaseFilename(Path)));
			}
			if (!Found.IsEmpty())
			{
				++Meshes;
				Panes += Found.Num();
				AddInfo(FString::Printf(TEXT("%s: %d of %d window fires in their sockets"), *FPaths::GetBaseFilename(Path), Good, Found.Num()));
			}
		}
	}
	AddInfo(FString::Printf(TEXT("%d models, %d sockets checked"), Meshes, Panes));
	if (Meshes == 0)
	{
		AddWarning(TEXT("no B2 model with Window_ sockets (Content/ not linked): only the synthetic sockets were checked"));
	}
	return true;
}

#endif
