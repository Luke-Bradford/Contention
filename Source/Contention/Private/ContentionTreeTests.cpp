#include "ContentionCoords.h"
#include "ContentionDressing.h"
#include "ContentionTreeSwap.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "simcore/data.h"
#include "simcore/map.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Trees;Quit" -unattended
// -nullrhi -nosplash -log
// Lone trees as sim objects (#641, docs/design/destruction.md 10, 16): which piece and which way for each sim state, and
// that the dressing draws exactly the map's trees.

using namespace ContentionTrees;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionTreeSwapTest, "Contention.Trees.Swap",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionTreeSwapTest::RunTest(const FString&)
{
	// Standing and stripped: one piece, no direction.
	{
		const TArray<FPiece> Standing = PiecesFor(0, -1, 0, false, 14.f);
		TestEqual(TEXT("standing: one piece"), Standing.Num(), 1);
		TestTrue(TEXT("standing: the tree's own crown"), Standing.Num() == 1 && Standing[0].Kind == EPiece::Crown);
		const TArray<FPiece> Stripped = PiecesFor(1, -1, 0, false, 14.f);
		TestTrue(TEXT("stripped: the dead-tree mesh stands in"), Stripped.Num() == 1 && Stripped[0].Kind == EPiece::Snag);
		TestEqual(TEXT("an unknown state draws the tree standing"), PiecesFor(9, 2, 3, false, 14.f)[0].Kind, EPiece::Crown);
	}
	// Eight directions, snapped and felled: the stump, and the tree lying toward the sim's direction.
	const FName TreeMesh(TEXT("tree_lime_1"));
	for (int32 Dir = 0; Dir < 8; ++Dir)
	{
		const float YawDeg = 45.f * Dir;
		TestEqual(*FString::Printf(TEXT("dir %d yaw"), Dir), DirYawDeg(Dir), YawDeg);
		const FQuat Lie = LyingRotation(YawDeg);
		// The mesh's top (+Z) ends up pointing the way the sim said, in world space: sim x east = world +X, sim y north = world -Y.
		const FVector Top = Lie.RotateVector(FVector::ZAxisVector);
		const FVector Want(FMath::Cos(FMath::DegreesToRadians(YawDeg)), -FMath::Sin(FMath::DegreesToRadians(YawDeg)), 0.0);
		TestTrue(*FString::Printf(TEXT("dir %d: the top points along the fall (%s vs %s)"), Dir, *Top.ToString(), *Want.ToString()),
			Top.Equals(Want, 1e-4));
		// ...and the same direction as the simulation's own coordinate helper gives for that heading.
		const FVector Along = ContentionCoords::ToWorld(FMath::Cos(FMath::DegreesToRadians(YawDeg)),
			FMath::Sin(FMath::DegreesToRadians(YawDeg)), 0.0);
		TestTrue(*FString::Printf(TEXT("dir %d: agrees with ToWorld"), Dir), Top.Equals(Along.GetSafeNormal(), 1e-4));

		const TArray<FPiece> Snapped = PiecesFor(2, Dir, 8, false, 14.f);
		TestEqual(*FString::Printf(TEXT("dir %d snapped: stump and top half"), Dir), Snapped.Num(), 2);
		if (Snapped.Num() == 2)
		{
			TestTrue(TEXT("snapped: the stump first"), Snapped[0].Kind == EPiece::Stump);
			TestTrue(TEXT("snapped: the top half lies"), Snapped[1].Kind == EPiece::Lying);
			TestEqual(TEXT("snapped: yaw"), Snapped[1].YawDeg, YawDeg);
			TestEqual(TEXT("snapped: half the height"), Snapped[1].LengthM, 7.f);
		}
		const TArray<FPiece> Felled = PiecesFor(3, Dir, 8, false, 14.f);
		TestEqual(*FString::Printf(TEXT("dir %d felled: stump and whole tree"), Dir), Felled.Num(), 2);
		if (Felled.Num() == 2)
		{
			TestTrue(TEXT("felled: the whole tree lies"), Felled[1].Kind == EPiece::Lying);
			TestEqual(TEXT("felled: yaw"), Felled[1].YawDeg, YawDeg);
			TestEqual(TEXT("felled: the whole height"), Felled[1].LengthM, 14.f);
		}
		// A trunk the sim stopped early (a wall, another trunk) lies short: n cells of 2 m, sqrt 2 more on a diagonal.
		const TArray<FPiece> Short = PiecesFor(3, Dir, 2, false, 14.f);
		const float Step = (Dir & 1) ? 2.f * UE_SQRT_2 : 2.f;
		TestTrue(*FString::Printf(TEXT("dir %d: cut to two cells"), Dir), Short.Num() == 2 && FMath::IsNearlyEqual(Short[1].LengthM, 2.f * Step, 1e-4f));
		TestTrue(TEXT("a cleared trunk is gone, its stump stays"),
			PiecesFor(3, Dir, 0, true, 14.f).Num() == 1 && PiecesFor(3, Dir, 0, true, 14.f)[0].Kind == EPiece::Stump);
	}
	// The mesh each piece uses.
	TestEqual(TEXT("crown mesh"), MeshFor(EPiece::Crown, TreeMesh, 1), TreeMesh);
	TestEqual(TEXT("lying mesh is the tree's own"), MeshFor(EPiece::Lying, TreeMesh, 1), TreeMesh);
	TestEqual(TEXT("snag mesh"), MeshFor(EPiece::Snag, TreeMesh, 3), FName(TEXT("snag_1")));
	TestEqual(TEXT("stump mesh"), MeshFor(EPiece::Stump, TreeMesh, 2), FName(TEXT("stump_0")));
	// No direction yet (-1) and any state past standing: east, the sim's own tie rule; a trunk with no cells is one cell long.
	const TArray<FPiece> NoDir = PiecesFor(3, -1, 0, false, 14.f);
	TestTrue(TEXT("no direction: east, one cell"), NoDir.Num() == 2 && NoDir[1].YawDeg == 0.f && FMath::IsNearlyEqual(NoDir[1].LengthM, 2.f));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionTreeMap01Test, "Contention.Trees.Map01",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionTreeMap01Test::RunTest(const FString&)
{
	// The dressing draws the map's trees where the sim has them, and does not place its own on top of them.
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const FString MapDir = FPaths::Combine(DataDir, TEXT("maps"), TEXT("greybox_01"));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	const simcore::MapLoadResult Map =
		simcore::loadMapFile(TCHAR_TO_UTF8(*FPaths::Combine(MapDir, TEXT("map.json"))), Data.tables.terrain);
	FString PlanText, MapText, Error;
	if (!TestTrue(TEXT("data and map load"), Data.ok() && Map.ok())
		|| !TestTrue(TEXT("files read"), FFileHelper::LoadFileToString(PlanText, *FPaths::Combine(MapDir, TEXT("dressing.json")))
				&& FFileHelper::LoadFileToString(MapText, *FPaths::Combine(MapDir, TEXT("map.json")))))
	{
		return false;
	}
	ContentionDressing::FPlan Plan;
	ContentionDressing::FMapLayout Layout;
	const simcore::GameplayGrid& Grid = Map.map->grid;
	if (!TestTrue(TEXT("plan parses"), ContentionDressing::ParsePlan(PlanText, Plan, Error))
		|| !TestTrue(TEXT("layout parses"), ContentionDressing::ParseMapLayout(MapText, Grid.width(), Layout, Error)))
	{
		return false;
	}
	const std::vector<simcore::MapTree>& Trees = Map.map->trees;
	TestTrue(TEXT("map 01 has its trees"), Trees.size() > 100);
	const ContentionDressing::FScatter Without = ContentionDressing::Scatter(Plan, Layout, Grid);
	const ContentionDressing::FScatter With = ContentionDressing::Scatter(Plan, Layout, Grid, &Trees);
	const ContentionDressing::FScatter Again = ContentionDressing::Scatter(Plan, Layout, Grid, &Trees);

	TArray<int32> Seen;
	Seen.Init(0, static_cast<int32>(Trees.size()));
	bool bAtSim = true, bSame = With.Instances.Num() == Again.Instances.Num(), bKnownVariant = true;
	for (int32 N = 0; N < With.Instances.Num(); ++N)
	{
		const ContentionDressing::FInstance& I = With.Instances[N];
		bSame &= I.Mesh == Again.Instances[N].Mesh && I.AtM == Again.Instances[N].AtM && I.YawDeg == Again.Instances[N].YawDeg;
		if (I.SimTree < 0)
		{
			continue;
		}
		if (!Seen.IsValidIndex(I.SimTree))
		{
			bAtSim = false;
			continue;
		}
		++Seen[I.SimTree];
		const simcore::MapTree& T = Trees[static_cast<size_t>(I.SimTree)];
		bAtSim &= I.AtM.X == T.x && I.AtM.Y == T.y && I.HeightM == T.heightM && I.Asset == UTF8_TO_TCHAR(T.asset.c_str());
		bKnownVariant &= I.Mesh.ToString().StartsWith(TEXT("tree_")) || I.Mesh.ToString().StartsWith(TEXT("snag_"));
	}
	bool bEach = true;
	for (const int32 Count : Seen)
	{
		bEach &= Count == 1;
	}
	TestTrue(TEXT("every sim tree is drawn once, at its own point and height"), bEach && bAtSim);
	TestTrue(TEXT("each has a tree or snag mesh"), bKnownVariant);
	for (const simcore::MapTree& T : Trees)
	{
		// A tree asset with no draw entry is silently skipped (#726: tree_pine_yard was): every sim tree asset must be drawn.
		if (With.NotDrawn.Contains(UTF8_TO_TCHAR(T.asset.c_str())))
		{
			AddError(FString::Printf(TEXT("sim tree asset %s has no mesh"), UTF8_TO_TCHAR(T.asset.c_str())));
			break;
		}
	}
	TestTrue(TEXT("same map, same trees"), bSame);

	// The plan's own lone trees are not placed as well: per asset, the sim's count (the woods' own trees stay the plan's).
	auto SimCount = [&Trees](const TCHAR* Asset) {
		int32 N = 0;
		for (const simcore::MapTree& T : Trees)
		{
			N += FString(UTF8_TO_TCHAR(T.asset.c_str())) == Asset;
		}
		return N;
	};
	for (const TCHAR* Asset : {TEXT("tree_lime_avenue"), TEXT("tree_yard"), TEXT("tree_willow"), TEXT("tree_alder"), TEXT("tree_pine_yard")})
	{
		TestEqual(*FString::Printf(TEXT("%s: only the sim's"), Asset), With.Placed.FindRef(Asset), SimCount(Asset));
	}
	// A wood mass (all cells forest: woods, copses, orchards, #811) keeps its own trees, even of an asset the sim's lone
	// trees use: the orchards draw fruit trees beyond the sim's yard and plot ones (#828).
	TestTrue(TEXT("tree_fruit: the orchards add their own"), With.Placed.FindRef(TEXT("tree_fruit")) > SimCount(TEXT("tree_fruit")));
	// The wood masses' trees are the plan's; the only change the sim's trees make is the cells they take first. So each
	// woods asset is short by at most the number of sim trees standing on forest cells, and never gains.
	int32 SimOnForest = 0;
	for (const simcore::MapTree& T : Trees)
	{
		const int32 X = static_cast<int32>(T.x / simcore::kCellSizeM);
		const int32 Y = static_cast<int32>(T.y / simcore::kCellSizeM);
		SimOnForest += X >= 0 && Y >= 0 && X < static_cast<int32>(Grid.width()) && Y < static_cast<int32>(Grid.height())
			&& Grid.terrainAt(static_cast<uint32>(X), static_cast<uint32>(Y)) == simcore::TerrainClass::Forest;
	}
	for (const TCHAR* Asset : {TEXT("tree_pine"), TEXT("tree_oak"), TEXT("tree_hornbeam")})
	{
		const int32 Short = Without.Placed.FindRef(Asset) - With.Placed.FindRef(Asset);
		TestTrue(*FString::Printf(TEXT("%s: the woods keep their trees (short %d, sim trees on forest %d)"), Asset, Short, SimOnForest),
			Short >= 0 && Short <= SimOnForest);
	}
	TestTrue(TEXT("without the map's trees the plan places its own avenue"), Without.Placed.FindRef(TEXT("tree_lime_avenue")) > 50);
	// Birch and snags: the woods keep theirs, so the total is the woods' plus the sim's.
	int32 SimBirch = 0, SimSnag = 0;
	for (const simcore::MapTree& T : Trees)
	{
		SimBirch += T.asset == "tree_birch";
		SimSnag += T.asset == "snag_dead";
	}
	TestTrue(TEXT("birch: the woods' plus the sim's, fewer than the plan's lone birches and the woods' together"),
		With.Placed.FindRef(TEXT("tree_birch")) >= SimBirch && With.Placed.FindRef(TEXT("tree_birch")) < Without.Placed.FindRef(TEXT("tree_birch")) + SimBirch);
	TestTrue(TEXT("snags: the woods' plus the sim's"), With.Placed.FindRef(TEXT("snag_dead")) >= SimSnag);
	// Hedge standards are not in the sim's list and stay.
	TestEqual(TEXT("hedge standards unchanged"), With.Placed.FindRef(TEXT("hedge_standard")), Without.Placed.FindRef(TEXT("hedge_standard")));
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
