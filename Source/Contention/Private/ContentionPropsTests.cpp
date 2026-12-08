#include "ContentionMapMesh.h"
#include "ContentionOverlay.h"
#include "ContentionProps.h"
#include "Misc/AutomationTest.h"
#include "simcore/grid.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Map.Props;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionProps;

namespace
{
bool Near(const FVector2f& A, const FVector2f& B) { return A.Equals(B, 1e-3f); }
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPropsFenceTest, "Contention.Map.Props.Fence",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPropsFenceTest::RunTest(const FString&)
{
	TestEqual(TEXT("no cells, no panels"), FenceSegments({}).Num(), 0);

	// A straight run of three cells along x: two centre-to-centre panels, carried on to the outer cell edges.
	const TArray<FIntPoint> Straight = {{10, 5}, {11, 5}, {12, 5}};
	const TArray<FSegment> S = FenceSegments(Straight);
	TestEqual(TEXT("straight: two panels"), S.Num(), 2);
	TestTrue(TEXT("straight: starts at the first cell's west edge"), Near(S[0].From, FVector2f(20.f, 11.f)));
	TestTrue(TEXT("straight: ends at the last cell's east edge"), Near(S[1].To, FVector2f(26.f, 11.f)));

	// A road gap splits the walk into two runs: each stops at the gap's cell edge, nothing spans the gap.
	const TArray<FIntPoint> Gap = {{0, 0}, {1, 0}, {3, 0}, {4, 0}};
	const TArray<FSegment> G = FenceSegments(Gap);
	TestEqual(TEXT("gap: one panel per run"), G.Num(), 2);
	TestTrue(TEXT("gap: west run ends at x 4"), Near(G[0].To, FVector2f(4.f, 1.f)));
	TestTrue(TEXT("gap: east run starts at x 6"), Near(G[1].From, FVector2f(6.f, 1.f)));

	// Diagonal steps join too.
	const TArray<FSegment> D = FenceSegments({{0, 0}, {1, 1}});
	TestEqual(TEXT("diagonal: one panel"), D.Num(), 1);
	TestTrue(TEXT("diagonal: about 2.83 m + two half cells"), FMath::IsNearlyEqual(FVector2f::Distance(D[0].From, D[0].To),
		2.f * UE_SQRT_2 + 2.f, 1e-3f));

	// A lone cell (between two gaps) lies along the whole fence's direction, one cell long, through its centre.
	const TArray<FSegment> L = FenceSegments({{0, 0}, {0, 2}, {0, 4}});
	TestEqual(TEXT("lone cells: one panel each"), L.Num(), 3);
	TestTrue(TEXT("lone cell: along y"), Near(L[1].From, FVector2f(1.f, 4.f)) && Near(L[1].To, FVector2f(1.f, 6.f)));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPropsFitTest, "Contention.Map.Props.Fit",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPropsFitTest::RunTest(const FString&)
{
	// Two cells along y: a 2 x 4 m box. A 4.2 x 1.8 m car (long along x) turns a quarter and keeps its size.
	const FBox2f Box = CellBox(TArray<FIntPoint>{{5, 5}, {5, 6}});
	TestTrue(TEXT("box"), Near(Box.Min, FVector2f(10.f, 10.f)) && Near(Box.Max, FVector2f(12.f, 14.f)));
	for (uint32 Hash = 0; Hash < 4; ++Hash)
	{
		const FPlacement P = Fit(Box, FVector2f(4.2f, 1.8f), Hash);
		TestTrue(TEXT("long side along the box"), FMath::IsNearlyEqual(P.YawDeg, 90.f) || FMath::IsNearlyEqual(P.YawDeg, 270.f));
		TestTrue(TEXT("centred"), Near(P.CentreM, FVector2f(11.f, 12.f)));
		TestEqual(TEXT("fits within the overhang: no shrink"), P.Scale, 1.f);
	}
	// Too long for the box plus overhang: shrinks to box + 2 x 0.3 m. Never grows.
	TestTrue(TEXT("shrinks"), FMath::IsNearlyEqual(Fit(Box, FVector2f(5.f, 1.f), 0).Scale, 4.6f / 5.f, 1e-4f));
	TestEqual(TEXT("never grows"), Fit(Box, FVector2f(1.f, 0.5f), 0).Scale, 1.f);

	// A square box: the front (+y at yaw 0) turns toward the point given.
	const FBox2f Square = CellBox(TArray<FIntPoint>{{0, 0}});
	const FVector2f East(50.f, 1.f), North(1.f, 50.f), West(-50.f, 1.f), South(1.f, -50.f);
	TestEqual(TEXT("faces north"), Fit(Square, FVector2f(2.f, 2.f), 1, &North).YawDeg, 0.f);
	TestEqual(TEXT("faces west"), Fit(Square, FVector2f(2.f, 2.f), 0, &West).YawDeg, 90.f);
	TestEqual(TEXT("faces south"), Fit(Square, FVector2f(2.f, 2.f), 0, &South).YawDeg, 180.f);
	TestEqual(TEXT("faces east"), Fit(Square, FVector2f(2.f, 2.f), 0, &East).YawDeg, 270.f);
	// Exactly north-east: north and east tie; the first turn in the list (north, yaw 0) wins whatever the hash.
	const FVector2f NorthEast(51.f, 51.f);
	TestEqual(TEXT("exact tie: first turn"), Fit(Square, FVector2f(2.f, 2.f), 3, &NorthEast).YawDeg, 0.f);
	// Same hash, same look.
	TestEqual(TEXT("stable"), Fit(Square, FVector2f(2.f, 2.f), 7).YawDeg, Fit(Square, FVector2f(2.f, 2.f), 7).YawDeg);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPropsRoadTest, "Contention.Map.Props.Road",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPropsRoadTest::RunTest(const FString&)
{
	// A road along x = 10 (cells), a two-cell shelter at x 8 (two cells off): it faces the road cell level with it.
	simcore::GameplayGrid Grid = *simcore::GameplayGrid::create(32, 32);
	for (uint32 Y = 0; Y < 32; ++Y)
	{
		Grid.setTerrain(10, Y, simcore::TerrainClass::Road);
	}
	FVector2f At;
	TestTrue(TEXT("road within reach"), NearestRoad(Grid, TArray<FIntPoint>{{8, 5}, {8, 6}}, RoadReachCells, At));
	TestTrue(TEXT("nearest road cell centre"), Near(At, FVector2f(21.f, 11.f)) || Near(At, FVector2f(21.f, 13.f)));
	TestFalse(TEXT("garden shed further in: none"), NearestRoad(Grid, TArray<FIntPoint>{{5, 5}}, RoadReachCells, At));
	TestFalse(TEXT("no cells: none"), NearestRoad(Grid, {}, RoadReachCells, At));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPropsColourTest, "Contention.Map.Props.Colour",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPropsColourTest::RunTest(const FString&)
{
	// Every feature value has its own grey-box and overlay colour: no magenta (the "newer than this code" colour).
	const FLinearColor Magenta(1.f, 0.f, 1.f);
	for (size_t I = 1; I < simcore::kFeatureCount; ++I)
	{
		const simcore::Feature F = static_cast<simcore::Feature>(I);
		TestFalse(FString::Printf(TEXT("feature %d block colour"), static_cast<int32>(I)),
			ContentionMapMesh::FeatureBlockColour(F).Equals(Magenta));
		const FLinearColor O = ContentionOverlay::FeatureColour(F);
		TestFalse(FString::Printf(TEXT("feature %d overlay colour"), static_cast<int32>(I)),
			FLinearColor(O.R, O.G, O.B).Equals(Magenta));
	}
	return true;
}

#endif
