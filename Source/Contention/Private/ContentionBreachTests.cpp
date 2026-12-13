#include "Misc/AutomationTest.h"

#include "ContentionBreach.h"
#include "ContentionBuildingMesh.h"
#include "ContentionCoords.h"
#include "ContentionHudModel.h"
#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/world.h"

// T-BREACH-1..4 (docs/design/engineers.md 13, #450): the card, cursor and countdown words, the cursor's hint cells, the
// side a satchel sits on, and the wall mesh without a blown gap. All pure: no engine world, no sim run.

namespace
{
constexpr uint32 Side = 64;

simcore::GameplayGrid OpenGrid()
{
	simcore::GameplayGrid Grid = *simcore::GameplayGrid::create(Side, Side);
	for (uint32 Y = 0; Y < Side; ++Y)
	{
		for (uint32 X = 0; X < Side; ++X)
		{
			Grid.setTerrain(X, Y, simcore::TerrainClass::Open);
		}
	}
	return Grid;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBreachWordsTest, "Contention.Breach.Words",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBreachWordsTest::RunTest(const FString&)
{
	using namespace ContentionBreach;
	TestEqual(TEXT("charges"), ChargesLabel(2), FString(TEXT("Charges 2")));
	TestEqual(TEXT("no charges left"), ChargesLabel(0), FString(TEXT("Charges 0")));
	TestEqual(TEXT("walking to the wall"), StateLabel(simcore::BreachState::Approaching, 0, 300, false), FString(TEXT("Breaching")));
	TestEqual(TEXT("small: walking"), StateLabel(simcore::BreachState::Approaching, 0, 300, true), FString(TEXT("Breach")));
	TestEqual(TEXT("nothing in hand"), StateLabel(simcore::BreachState::None, 0, 300, false), FString());
	// place_s 15 s = 300 work ticks: seconds left round up.
	TestEqual(TEXT("just started"), StateLabel(simcore::BreachState::Placing, 0, 300, false), FString(TEXT("Placing 15 s")));
	TestEqual(TEXT("9 s left"), StateLabel(simcore::BreachState::Placing, 120, 300, false), FString(TEXT("Placing 9 s")));
	TestEqual(TEXT("a tick over 9 s rounds up"), StateLabel(simcore::BreachState::Placing, 119, 300, false),
		FString(TEXT("Placing 10 s")));
	TestEqual(TEXT("last tick"), StateLabel(simcore::BreachState::Placing, 299, 300, false), FString(TEXT("Placing 1 s")));
	TestEqual(TEXT("small: placing"), StateLabel(simcore::BreachState::Placing, 120, 300, true), FString(TEXT("Place 9")));
	TestEqual(TEXT("progress past the work never underflows"), StateLabel(simcore::BreachState::Placing, 400, 300, false),
		FString(TEXT("Placing 0 s")));
	TestEqual(TEXT("fuse 15 s"), CountdownText(1300, 1000), FString(TEXT("15 s")));
	TestEqual(TEXT("fuse rounds up"), CountdownText(1300, 1001), FString(TEXT("15 s")));
	TestEqual(TEXT("fuse 14 s"), CountdownText(1300, 1020), FString(TEXT("14 s")));
	TestEqual(TEXT("due"), CountdownText(1300, 1300), FString(TEXT("0 s")));
	TestEqual(TEXT("past due never underflows"), CountdownText(1300, 1500), FString(TEXT("0 s")));

	const ContentionHud::FPointToast Own = BreachToast(TEXT("Sapper Section"), true);
	TestEqual(TEXT("own toast"), Own.Text, FString(TEXT("Sapper Section: breach blown")));
	TestTrue(TEXT("own toast is good news"), Own.bGoodForUs);
	const ContentionHud::FPointToast Enemy = BreachToast(TEXT("Sapper Section"), false);
	TestEqual(TEXT("enemy toast names no unit"), Enemy.Text, FString(TEXT("Wall breached")));
	TestFalse(TEXT("enemy toast is bad news"), Enemy.bGoodForUs);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBreachHintTest, "Contention.Breach.Hint",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBreachHintTest::RunTest(const FString&)
{
	simcore::GameplayGrid Grid = OpenGrid();
	for (uint32 X = 5; X <= 9; ++X)
	{
		Grid.setFeature(X, 10, simcore::Feature::Wall);
	}
	Grid.setFeature(20, 20, simcore::Feature::Hedge);
	Grid.setFeature(30, 30, simcore::Feature::Fence);
	// One building, cells x 50..55, y 50..54 (polygon in metres, two metres a cell).
	std::vector<simcore::MapBuilding> Buildings;
	Buildings.push_back({"b0", "house", simcore::Scalar(7), {{100, 100}, {112, 100}, {112, 110}, {100, 110}}});
	for (const simcore::CellXY C : simcore::polygonCells(Buildings[0].polygon, Side))
	{
		Grid.setFeature(static_cast<uint32>(C.x), static_cast<uint32>(C.y), simcore::Feature::Building);
	}
	// A World refuses a config without a formation table (#469); these tests never move a squad, so one
	// plain table (pace band and turn rate non-zero, as the loader requires) is enough.
	simcore::FormationTable Formations;
	for (simcore::FormationRow& Row : Formations.rows)
	{
		Row = {.sideSpacingM = simcore::Scalar(2), .backSpacingM = simcore::Scalar(2), .leadS = simcore::Scalar(1),
			.paceBandM = simcore::Scalar(4), .hurryFactor = simcore::Scalar(1.2), .easeFactor = simcore::Scalar(0.8),
			.turnRateDegS = simcore::Scalar(90), .reslotDeg = simcore::Scalar(60)};
	}
	simcore::WorldConfig Config;
	Config.grid = &Grid;
	Config.buildings = &Buildings;
	Config.formations = &Formations;
	const simcore::World World(Config);

	using ContentionBreach::AimHint;
	using ContentionBreach::IsBreachable;
	TestTrue(TEXT("a wall cell"), IsBreachable(World, {7, 10}));
	TestTrue(TEXT("a hedge cell"), IsBreachable(World, {20, 20}));
	TestTrue(TEXT("a building cell"), IsBreachable(World, {52, 52}));
	TestFalse(TEXT("open ground"), IsBreachable(World, {7, 11}));
	TestFalse(TEXT("a fence is not a wall"), IsBreachable(World, {30, 30}));
	TestFalse(TEXT("off the grid"), IsBreachable(World, {-1, 5}));
	TestFalse(TEXT("off the grid, far side"), IsBreachable(World, {Side, 5}));

	TestFalse(TEXT("no aim over open ground"), AimHint(World, {7, 11}).IsSet());
	const TOptional<simcore::CellXY> Wall = AimHint(World, {7, 10});
	TestTrue(TEXT("a wall cell aims at itself"), Wall.IsSet() && *Wall == simcore::CellXY{7, 10});
	// A click in the middle of the building aims at a facade cell; the nearest one, the lower y then lower x on a tie.
	const TOptional<simcore::CellXY> Inside = AimHint(World, {52, 52});
	TestTrue(TEXT("a building click aims at the facade"),
		Inside.IsSet() && (Inside->x == 50 || Inside->x == 55 || Inside->y == 50 || Inside->y == 54));
	if (Inside)
	{
		const int32 Dx = Inside->x - 52;
		const int32 Dy = Inside->y - 52;
		TestEqual(TEXT("the nearest facade cell is two cells away"), Dx * Dx + Dy * Dy, 4);
	}
	const TOptional<simcore::CellXY> Corner = AimHint(World, {50, 50});
	TestTrue(TEXT("a click on a facade cell aims at it"), Corner.IsSet() && *Corner == simcore::CellXY{50, 50});
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBreachSatchelTest, "Contention.Breach.Satchel",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBreachSatchelTest::RunTest(const FString&)
{
	using namespace ContentionBreach;
	const simcore::CellXY A{10, 10}; // centre (21, 21) m
	TestEqual(TEXT("P east of A"), FaceStep(A, simcore::CellXY{11, 10}, FVector2f(0.f, 0.f)), FIntPoint(1, 0));
	TestEqual(TEXT("P north of A"), FaceStep(A, simcore::CellXY{10, 11}, FVector2f(0.f, 0.f)), FIntPoint(0, 1));
	TestEqual(TEXT("P south of A"), FaceStep(A, simcore::CellXY{10, 9}, FVector2f(99.f, 99.f)), FIntPoint(0, -1));
	TestEqual(TEXT("no P: the squad is west"), FaceStep(A, {}, FVector2f(5.f, 21.f)), FIntPoint(-1, 0));
	TestEqual(TEXT("no P: the squad is north"), FaceStep(A, {}, FVector2f(22.f, 40.f)), FIntPoint(0, 1));
	TestEqual(TEXT("no P: a tie goes to x"), FaceStep(A, {}, FVector2f(31.f, 31.f)), FIntPoint(1, 0));
	TestEqual(TEXT("no P, squad on the cell: still a side"), FaceStep(A, {}, FVector2f(21.f, 21.f)), FIntPoint(1, 0));

	const FVector2f East = SatchelAt(A, FIntPoint(1, 0));
	const FVector2f West = SatchelAt(A, FIntPoint(-1, 0));
	TestTrue(TEXT("east satchel is east of the cell centre"), East.X > 21.f && FMath::IsNearlyEqual(East.Y, 21.f));
	TestTrue(TEXT("west satchel is west of it"), West.X < 21.f);
	TestTrue(TEXT("both stay inside the cell (a cell is 2 m)"), East.X < 22.f && West.X > 20.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBreachWallGapTest, "Contention.Breach.WallGap",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBreachWallGapTest::RunTest(const FString&)
{
	// engineers.md 13: the wall mesh over the gap cells is cut out. The map's grid still has the wall there; BuildWalls
	// leaves out the cells it is given, and the run's new ends get piers.
	simcore::GameplayGrid Grid = OpenGrid();
	for (uint32 X = 10; X <= 20; ++X)
	{
		Grid.setFeature(X, 30, simcore::Feature::Wall);
	}
	const auto Style = [](FIntPoint) { return ContentionBuildingMesh::WallStyleFor(TEXT("wall_fieldstone")); };
	const auto Flat = [](float, float) { return 0.f; };
	const ContentionBuildingMesh::FWallResult Whole = ContentionBuildingMesh::BuildWalls(Grid, 1.2f, Style, Flat);
	TestEqual(TEXT("an unbroken run: cells"), Whole.Cells, 11);
	TestEqual(TEXT("an unbroken run: two piers"), Whole.Piers, 2);

	const TSet<FIntPoint> Gap = {FIntPoint(14, 30), FIntPoint(15, 30), FIntPoint(16, 30)}; // gap_half_cells 1 around A
	const ContentionBuildingMesh::FWallResult Cut = ContentionBuildingMesh::BuildWalls(Grid, 1.2f, Style, Flat, Gap);
	TestEqual(TEXT("the gap cells are not built"), Cut.Cells, 8);
	TestEqual(TEXT("both ends of both halves now have piers"), Cut.Piers, 4);
	// Nothing is drawn over the gap: cells 14..16 span x 28..34 m; the pier cells 13 and 17 centre at x 27 and 35, and a
	// pier's cap reaches 0.43 m from its centre. (Vertices are world space, cm: back to sim metres first.)
	bool bClear = true;
	for (const TPair<FName, ContentionBuildingMesh::FSurfaceMesh>& S : Cut.Surfaces)
	{
		for (const FVector& V : S.Value.Vertices)
		{
			const float X = ContentionCoords::ToSim(V).X;
			bClear &= !(X > 27.5f && X < 34.5f);
		}
	}
	TestTrue(TEXT("no wall geometry over the gap"), bClear);
	const ContentionBuildingMesh::FWallResult Same =
		ContentionBuildingMesh::BuildWalls(Grid, 1.2f, Style, Flat, TSet<FIntPoint>());
	TestEqual(TEXT("an empty gap set changes nothing"), Same.Cells, Whole.Cells);
	TestEqual(TEXT("an empty gap set changes nothing: piers"), Same.Piers, Whole.Piers);
	// A gap cell that is not a wall cell is ignored.
	const ContentionBuildingMesh::FWallResult Stray =
		ContentionBuildingMesh::BuildWalls(Grid, 1.2f, Style, Flat, TSet<FIntPoint>{FIntPoint(40, 40)});
	TestEqual(TEXT("a gap off the wall changes nothing"), Stray.Cells, Whole.Cells);
	return true;
}
