#include "ContentionBuildingMesh.h"
#include "ContentionCoords.h"
#include "ContentionDressing.h"
#include "ContentionMapMesh.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "simcore/data.h"
#include "simcore/map.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Dressing;Quit" -unattended
// -nullrhi -nosplash -log
// Map dressing (#222): buildings, walls and the scatter keep to the sim's footprints (docs/design/map01-dressing.md).

using namespace ContentionBuildingMesh;
using simcore::Feature;
using simcore::TerrainClass;

namespace
{
constexpr uint32 Cells = 64; // whole sim chunks

simcore::GameplayGrid OpenGrid()
{
	simcore::GameplayGrid Grid = *simcore::GameplayGrid::create(Cells, Cells);
	for (uint32 Y = 0; Y < Cells; ++Y)
	{
		for (uint32 X = 0; X < Cells; ++X)
		{
			Grid.setTerrain(X, Y, TerrainClass::Open);
		}
	}
	return Grid;
}

// Every vertex of every surface, back in sim metres (x, y) and metres above the sim's ground (z).
TArray<FVector> SimVertices(const FSurfaces& Surfaces, FName Only = NAME_None)
{
	TArray<FVector> Out;
	for (const TPair<FName, FSurfaceMesh>& S : Surfaces)
	{
		if (!Only.IsNone() && S.Key != Only)
		{
			continue;
		}
		for (const FVector& W : S.Value.Vertices)
		{
			const FVector2f P = ContentionCoords::ToSim(W);
			Out.Emplace(P.X, P.Y, (W.Z - ContentionMapMesh::GroundLiftCm) / ContentionCoords::CmPerMetre);
		}
	}
	return Out;
}

FBuildingSpec House()
{
	// Like village_house_1: 22 x 12 m, 7 m eaves, 2 storeys, entrances on all four sides.
	FBuildingSpec S;
	S.Id = TEXT("test_house");
	S.Look = TEXT("house_rendered");
	S.Polygon = {{476, 460}, {498, 460}, {498, 472}, {476, 472}};
	S.HeightM = 7.f;
	S.Floors = 2;
	S.StoreyM = 3.5f;
	S.Entrances = {{ESide::E, FName(TEXT("door")), FIntPoint(248, 232)}, {ESide::W, FName(TEXT("door")), FIntPoint(238, 232)},
		{ESide::N, FName(TEXT("entry_window")), FIntPoint(243, 235)}, {ESide::S, FName(TEXT("entry_window")), FIntPoint(243, 230)}};
	S.Seed = 7;
	return S;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingFootprintTest, "Contention.Dressing.BuildingFootprint",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingFootprintTest::RunTest(const FString&)
{
	// map01-dressing.md 2.4: walls on the polygon; below 2.5 m nothing past it but steps and sills (<= 0.3 m); above,
	// eaves and verges at most 0.5 m. Eaves at height_m, roof above.
	FBuildingResult R;
	if (!TestTrue(TEXT("builds"), BuildBuilding(House(), R)))
	{
		return false;
	}
	bool bLowInside = true, bHighInside = true, bEaves = false;
	for (const FVector& V : SimVertices(R.Surfaces))
	{
		const float Out = FMath::Max(FMath::Max(476.f - V.X, V.X - 498.f), FMath::Max(460.f - V.Y, V.Y - 472.f));
		if (V.Z < 2.5f)
		{
			bLowInside &= Out <= GroundOverhangMaxM + 1e-3f;
		}
		bHighInside &= Out <= 0.5f + 1e-3f;
		bEaves |= FMath::IsNearlyEqual(static_cast<float>(V.Z), 7.f, 1e-3f) && FMath::IsNearlyEqual(Out, 0.f, 1e-3f);
	}
	TestTrue(TEXT("below 2.5 m within 0.3 m of the polygon"), bLowInside);
	TestTrue(TEXT("everything within 0.5 m of the polygon"), bHighInside);
	TestTrue(TEXT("walls reach the eaves at height_m"), bEaves);
	TestTrue(TEXT("roof above the eaves"), R.RidgeM > 7.5f);
	TestEqual(TEXT("one entrance per side"), R.Entrances, 4);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingWindowsTest, "Contention.Dressing.BuildingWindows",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingWindowsTest::RunTest(const FString&)
{
	// Windows on every facade and storey, about every 4 m (map01-dressing.md 2.4): sills at f x 3.5 + 0.9 m.
	FBuildingResult R;
	FBuildingSpec Spec = House();
	Spec.Entrances.Reset();
	if (!TestTrue(TEXT("builds"), BuildBuilding(Spec, R)))
	{
		return false;
	}
	// 22 m sides: 6 slots (round(5.5)); 12 m sides: 3; two storeys; plus an attic window in each gable.
	TestEqual(TEXT("windows"), R.Windows, 2 * (6 + 3) * 2 + 2);
	// Glass panes start at the storey sills.
	TSet<int32> SillsCm;
	for (const FVector& V : SimVertices(R.Surfaces, Surface::Glass))
	{
		SillsCm.Add(FMath::RoundToInt(V.Z * 100.f));
	}
	TestTrue(TEXT("ground-floor sill at 0.9 m"), SillsCm.Contains(90));
	TestTrue(TEXT("first-floor sill at 4.4 m"), SillsCm.Contains(440));
	// An entrance replaces the ground-floor windows beside it, not the ones above.
	FBuildingResult WithDoors;
	BuildBuilding(House(), WithDoors);
	TestTrue(TEXT("entrances take ground-floor window slots"), WithDoors.Windows < R.Windows);
	TestTrue(TEXT("upper storey keeps its windows"), WithDoors.Windows >= R.Windows - 8);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingEntranceTest, "Contention.Dressing.BuildingEntrance",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingEntranceTest::RunTest(const FString&)
{
	// map01-dressing.md 2.5: the entrance sits over its door cell, centre (2cx + 1, 2cy + 1).
	FBuildingSpec Spec = House();
	Spec.Entrances = {{ESide::E, FName(TEXT("door")), FIntPoint(248, 231)}};
	FBuildingResult R;
	BuildBuilding(Spec, R);
	const TArray<FVector> Door = SimVertices(R.Surfaces, Surface::Door);
	if (!TestTrue(TEXT("door drawn"), Door.Num() > 0))
	{
		return false;
	}
	FVector Mean = FVector::ZeroVector;
	for (const FVector& V : Door)
	{
		Mean += V;
	}
	Mean /= Door.Num();
	TestNearlyEqual(TEXT("door on the east wall"), static_cast<float>(Mean.X), 498.f, 0.05f);
	TestNearlyEqual(TEXT("door centred on its cell"), static_cast<float>(Mean.Y), 2.f * 231 + 1, 0.05f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingShapesTest, "Contention.Dressing.BuildingShapes",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingShapesTest::RunTest(const FString&)
{
	FBuildingResult R;
	FBuildingSpec Spec = House();
	Spec.Polygon = {{0, 0}, {10, 0}};
	TestFalse(TEXT("two points: nothing"), BuildBuilding(Spec, R));
	Spec.Polygon = {{0, 0}, {10, 0}, {20, 0}};
	TestFalse(TEXT("no area: nothing"), BuildBuilding(Spec, R));
	// Clockwise input draws the same building as counter-clockwise.
	Spec = House();
	FBuildingResult Ccw, Cw;
	BuildBuilding(Spec, Ccw);
	Algo::Reverse(Spec.Polygon);
	BuildBuilding(Spec, Cw);
	TestEqual(TEXT("winding does not matter"), Cw.Windows, Ccw.Windows);
	// The church's tower and spire stand above its nave (map01-dressing.md 6: tower ~22 m).
	Spec = House();
	Spec.Look = TEXT("church");
	Spec.Polygon = {{464, 520}, {496, 520}, {496, 536}, {464, 536}};
	Spec.HeightM = 12.f;
	Spec.Floors = 3;
	Spec.Entrances.Reset();
	BuildBuilding(Spec, R);
	TestTrue(TEXT("church tower"), R.RidgeM >= 22.f);
	// A pentagon gets a flat roof at the eaves.
	Spec = House();
	Spec.Polygon = {{0, 0}, {10, 0}, {12, 6}, {5, 10}, {-2, 6}};
	Spec.Entrances.Reset();
	TestTrue(TEXT("other footprints build"), BuildBuilding(Spec, R));
	TestNearlyEqual(TEXT("flat roof at the eaves"), R.RidgeM, 7.f, 1e-3f);
	// A four-sided footprint that is not a rectangle gets a flat roof too, not a gable that misses its walls.
	Spec.Polygon = {{0, 0}, {20, 0}, {16, 10}, {4, 10}};
	TestTrue(TEXT("trapezoid builds"), BuildBuilding(Spec, R));
	TestNearlyEqual(TEXT("trapezoid: flat roof"), R.RidgeM, 7.f, 1e-3f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDressingUntrustedTest, "Contention.Dressing.Untrusted",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDressingUntrustedTest::RunTest(const FString&)
{
	// Bad files fail the parse (the map view then keeps the greybox look); they never crash.
	ContentionDressing::FPlan Plan;
	FString Error;
	TestFalse(TEXT("not JSON"), ContentionDressing::ParsePlan(TEXT("{"), Plan, Error));
	TestFalse(TEXT("item not an object"),
		ContentionDressing::ParsePlan(TEXT(R"({"areas":[{"id":"a","where":{},"items":[3]}]})"), Plan, Error));
	TestFalse(TEXT("band not numbers"), ContentionDressing::ParsePlan(
		TEXT(R"({"areas":[{"id":"a","where":{},"items":[{"asset":"tree_pine","band_m":["x",4]}]}]})"), Plan, Error));
	TestTrue(TEXT("band open at the far edge"), ContentionDressing::ParsePlan(
		TEXT(R"({"areas":[{"id":"a","where":{},"items":[{"asset":"tree_pine","band_m":[4,null]}]}]})"), Plan, Error));
	TestTrue(TEXT("open band reads as -1"), Plan.Areas.Num() == 1 && Plan.Areas[0].Items[0].BandTo < 0.f);
	TestFalse(TEXT("entrance not an object"), ContentionDressing::ParsePlan(
		TEXT(R"({"areas":[],"buildings":[{"id":"b","look":"shed","entrances":["n"]}]})"), Plan, Error));
	TestFalse(TEXT("entrance cell not whole"), ContentionDressing::ParsePlan(
		TEXT(R"({"areas":[],"buildings":[{"id":"b","look":"shed","entrances":[{"side":"N","kind":"door","cell":[1.5,2]}]}]})"),
		Plan, Error));
	TestTrue(TEXT("good entrance"), ContentionDressing::ParsePlan(
		TEXT(R"({"areas":[],"buildings":[{"id":"b","look":"shed","entrances":[{"side":"N","kind":"door","cell":[1,2]}]}]})"),
		Plan, Error));
	// Coordinates must be whole numbers, as simcore's map loader requires: a fractional shape draws nothing.
	ContentionDressing::FMapLayout Layout;
	TestTrue(TEXT("layout parses"), ContentionDressing::ParseMapLayout(
		TEXT(R"({"features":[{"id":"w1","type":"wall","line":[[0,0],[10.5,0]]},{"id":"w2","type":"wall","line":[[0,4],[10,4]]}]})"),
		Cells, Layout, Error));
	TestFalse(TEXT("fractional line skipped"), Layout.Cells.Contains(TEXT("w1")));
	TestTrue(TEXT("whole line kept"), Layout.Cells.Contains(TEXT("w2")));
	// Seeds are a fixed function of the text: FNV-1a, so layouts repeat on every platform.
	TestEqual(TEXT("stable hash"), ContentionDressing::StableHash(TEXT("a"), 0), ContentionDressing::StableHash(TEXT("a"), 0));
	TestNotEqual(TEXT("seed matters"), ContentionDressing::StableHash(TEXT("a"), 0), ContentionDressing::StableHash(TEXT("a"), 1));
	TestNotEqual(TEXT("case matters"), ContentionDressing::StableHash(TEXT("a"), 0), ContentionDressing::StableHash(TEXT("A"), 0));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionWallCellsTest, "Contention.Dressing.WallCells",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionWallCellsTest::RunTest(const FString&)
{
	// map01-dressing.md 2.2: walls on exactly their cells, piers at each end of a run (so a gap reads as a way through).
	simcore::GameplayGrid Grid = OpenGrid();
	for (uint32 X = 10; X <= 20; ++X)
	{
		if (X != 15)
		{
			Grid.setFeature(X, 30, Feature::Wall); // two runs either side of a one-cell gap at x 15
		}
	}
	const FWallResult R = BuildWalls(
		Grid, 1.2f, [](FIntPoint) { return WallStyleFor(TEXT("wall_fieldstone")); }, [](float, float) { return 0.f; });
	TestEqual(TEXT("cells"), R.Cells, 10);
	TestEqual(TEXT("piers: both ends of both runs"), R.Piers, 4);
	bool bOnCells = true, bGapClear = true;
	float Top = 0.f;
	for (const FVector& V : SimVertices(R.Surfaces))
	{
		// x 20..42 m (cells 10..20), y 60..62 m (row 30); piers 0.75 m and caps reach ~0.43 m from a cell centre.
		bOnCells &= V.X >= 20.f - 1e-3f && V.X <= 42.f + 1e-3f && V.Y >= 60.f && V.Y <= 62.f;
		bGapClear &= !(V.X > 30.45f && V.X < 31.55f); // gap cell 15 spans x 30..32
		Top = FMath::Max(Top, static_cast<float>(V.Z));
	}
	TestTrue(TEXT("nothing outside the wall cells"), bOnCells);
	TestTrue(TEXT("the gap stays open"), bGapClear);
	TestTrue(TEXT("piers stand above the wall"), Top > 1.3f && Top < 1.6f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDressingMap01Test, "Contention.Dressing.Map01",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDressingMap01Test::RunTest(const FString&)
{
	// The real plan on the real map: the class rules of map01-dressing.md 2 hold for every placed object.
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
	TestEqual(TEXT("seed"), Plan.Seed, 244);
	TestEqual(TEXT("every building has a look"), Plan.Buildings.Num(), static_cast<int32>(Map.map->buildings.size()));
	TestTrue(TEXT("farm wall interior"), Layout.Cells.Contains(TEXT("wall_farmyard#inside")));
	const TMap<FString, FString> Walls = ContentionDressing::WallAssets(Plan, Layout);
	TestEqual(TEXT("farm wall look"), Walls.FindRef(TEXT("wall_farmyard")), FString(TEXT("wall_fieldstone")));
	TestEqual(TEXT("churchyard wall look"), Walls.FindRef(TEXT("wall_churchyard")), FString(TEXT("wall_churchyard")));
	TestEqual(TEXT("garden wall look"), Walls.FindRef(TEXT("wall_village_sw")), FString(TEXT("wall_brick_garden")));
	TestEqual(TEXT("east field wall look"), Walls.FindRef(TEXT("wall_east_field")), FString(TEXT("wall_fieldstone")));

	const ContentionDressing::FScatter S = ContentionDressing::Scatter(Plan, Layout, Grid);
	const ContentionDressing::FScatter Again = ContentionDressing::Scatter(Plan, Layout, Grid);
	bool bSame = S.Instances.Num() == Again.Instances.Num();
	for (int32 I = 0; bSame && I < S.Instances.Num(); ++I)
	{
		bSame = S.Instances[I].Mesh == Again.Instances[I].Mesh && S.Instances[I].AtM == Again.Instances[I].AtM;
	}
	TestTrue(TEXT("same plan, same layout"), bSame);

	int32 HedgeCells = 0;
	for (uint32 Y = 0; Y < Grid.height(); ++Y)
	{
		for (uint32 X = 0; X < Grid.width(); ++X)
		{
			HedgeCells += Grid.featureAt(X, Y) == Feature::Hedge;
		}
	}
	TestEqual(TEXT("hedge mass on every hedge cell"), S.Placed.FindRef(TEXT("hedge_mass")), HedgeCells);
	bool bHedgeOnHedge = true, bSmallClear = true, bTreesOffBuildings = true, bNoBulky = true;
	TSet<FIntPoint> Used;
	bool bOnePerCell = true;
	for (const ContentionDressing::FInstance& I : S.Instances)
	{
		const int32 X = FMath::FloorToInt(I.AtM.X / 2.f), Y = FMath::FloorToInt(I.AtM.Y / 2.f);
		const Feature F = Grid.featureAt(X, Y);
		const TerrainClass T = Grid.terrainAt(X, Y);
		bNoBulky &= Plan.AssetClass.FindRef(I.Asset) != TEXT("bulky");
		if (I.Asset == TEXT("hedge_mass") || I.Asset == TEXT("hedge_standard"))
		{
			bHedgeOnHedge &= F == Feature::Hedge;
			continue;
		}
		bSmallClear &= F == Feature::None && T != TerrainClass::Road && T != TerrainClass::Track && T != TerrainClass::Water;
		if (I.Asset != TEXT("street_lamp")) // hangs on its pole
		{
			bOnePerCell &= !Used.Contains(FIntPoint(X, Y));
			Used.Add(FIntPoint(X, Y));
		}
		if (I.Asset.StartsWith(TEXT("tree_")) || I.Asset == TEXT("snag_dead"))
		{
			for (int32 Dy = -2; Dy <= 2; ++Dy)
			{
				for (int32 Dx = -2; Dx <= 2; ++Dx)
				{
					const bool bInside = X + Dx >= 0 && Y + Dy >= 0 && X + Dx < static_cast<int32>(Grid.width())
						&& Y + Dy < static_cast<int32>(Grid.height());
					if (bInside && Dx * Dx + Dy * Dy <= 4 && Grid.featureAt(X + Dx, Y + Dy) == Feature::Building)
					{
						bTreesOffBuildings = false;
					}
				}
			}
		}
	}
	TestTrue(TEXT("hedge objects only on hedge cells"), bHedgeOnHedge);
	TestTrue(TEXT("small objects off roads, tracks, water and features"), bSmallClear);
	TestTrue(TEXT("at most one small object per cell"), bOnePerCell);
	TestTrue(TEXT("trees at least 2 cells from buildings"), bTreesOffBuildings);
	TestTrue(TEXT("no bulky props (map01-dressing.md 4)"), bNoBulky);
	// Woods: 440 live stems per hectare over 9.2 ha (map01-dressing.md 2.3), give or take the clumping.
	const int32 WoodTrees = S.Placed.FindRef(TEXT("tree_pine")) + S.Placed.FindRef(TEXT("tree_oak"))
		+ S.Placed.FindRef(TEXT("tree_hornbeam"));
	TestTrue(TEXT("woods are dense"), WoodTrees > 2000 && WoodTrees < 4500);
	TestTrue(TEXT("avenue and poles placed"), S.Placed.FindRef(TEXT("tree_lime_avenue")) > 50 && S.Placed.FindRef(TEXT("power_pole")) > 20);
	TestTrue(TEXT("gravestones in the churchyard"), S.Placed.FindRef(TEXT("gravestone")) > 20);
	// #697: stones stand in rows (even cell rows) all facing one way; hedges differ in height, width and plant along a run.
	bool bRows = true, bFacing = true;
	float LowZ = 10.f, HighZ = 0.f, LowY = 10.f, HighY = 0.f;
	TSet<FName> HedgeMeshes;
	for (const ContentionDressing::FInstance& I : S.Instances)
	{
		if (I.Asset == TEXT("gravestone"))
		{
			bRows &= (FMath::FloorToInt(I.AtM.Y / 2.f) & 1) == 0;
			bFacing &= FMath::Abs(I.YawDeg) <= 3.f;
		}
		else if (I.Asset == TEXT("hedge_mass"))
		{
			LowZ = FMath::Min(LowZ, I.ScaleZ);
			HighZ = FMath::Max(HighZ, I.ScaleZ);
			LowY = FMath::Min(LowY, I.ScaleY);
			HighY = FMath::Max(HighY, I.ScaleY);
			HedgeMeshes.Add(I.Mesh);
		}
	}
	TestTrue(TEXT("gravestones in rows"), bRows);
	TestTrue(TEXT("gravestones all face one way"), bFacing);
	TestTrue(TEXT("hedge height varies along the map"), HighZ - LowZ > 0.4f);
	TestTrue(TEXT("hedge width varies along the map"), HighY - LowY > 0.4f);
	TestTrue(TEXT("more than one hedge plant"), HedgeMeshes.Contains(FName(TEXT("hedge_6"))) && HedgeMeshes.Num() >= 5);

	// Walls on the real map: the farm wall's track gap gets a pier each side.
	const FWallResult W = BuildWalls(
		Grid, 1.2f, [](FIntPoint) { return WallStyleFor(TEXT("wall_fieldstone")); }, [](float, float) { return 0.f; });
	TestTrue(TEXT("piers at the wall gaps and ends"), W.Piers >= 2);

	// Wires (#293): every pole belongs to a pole line.
	bool bPolesLined = true;
	for (const ContentionDressing::FInstance& I : S.Instances)
	{
		bPolesLined &= (I.Asset == TEXT("power_pole")) == (I.Line >= 0);
	}
	TestTrue(TEXT("every power pole, and only poles, on a pole line"), bPolesLined);

	// Tree clearance under power lines (#372, map01-dressing.md 2.6.1): no tree's crown within wire_clear_m of any span
	// or service drop.
	TestEqual(TEXT("power_lines.wire_clear_m"), Plan.WireClearM, 2.f);
	TestEqual(TEXT("tree_lime_avenue crown"), Plan.CrownRadiusM.FindRef(TEXT("tree_lime_avenue")), 4.f);
	const TArray<ContentionDressing::FSpan> Spans = ContentionDressing::WireSpans(S, Plan, Layout);
	int32 Drops = 0;
	for (const ContentionDressing::FSpan& Sp : Spans)
	{
		Drops += Sp.PoleB == INDEX_NONE;
	}
	TestTrue(TEXT("pole spans and service drops"), Spans.Num() - Drops > 20 && Drops > 5);
	int32 InWires = 0, Trees = 0;
	FString First;
	for (const ContentionDressing::FInstance& I : S.Instances)
	{
		const float* Crown = Plan.CrownRadiusM.Find(I.Asset);
		if (!Crown)
		{
			continue;
		}
		++Trees;
		for (const ContentionDressing::FSpan& Sp : Spans)
		{
			if (ContentionDressing::SpanDistance(I.AtM, Sp) < *Crown + Plan.WireClearM - 1e-3f)
			{
				First = First.IsEmpty() ? FString::Printf(TEXT(" (first: %s at %.1f, %.1f)"), *I.Asset, I.AtM.X, I.AtM.Y) : First;
				++InWires;
				break;
			}
		}
	}
	TestEqual(FString::Printf(TEXT("trees with a crown in a wire corridor%s"), *First), InWires, 0);
	TestTrue(TEXT("trees were moved or dropped for the wires"), S.WireMoved + S.WireDropped > 0);
	TestTrue(TEXT("most trees stay"), Trees > 2000);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDressingWireClearTest, "Contention.Dressing.WireClearance",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDressingWireClearTest::RunTest(const FString&)
{
	// SpanDistance: to the segment, not the infinite line.
	ContentionDressing::FSpan Sp;
	Sp.A = FVector2f(0.f, 0.f);
	Sp.B = FVector2f(40.f, 0.f);
	TestEqual(TEXT("beside the span"), ContentionDressing::SpanDistance(FVector2f(20.f, 3.f), Sp), 3.f, 1e-4f);
	TestEqual(TEXT("past its end"), ContentionDressing::SpanDistance(FVector2f(43.f, 4.f), Sp), 5.f, 1e-4f);
	// The plan's numbers parse; no power_lines block: no rule.
	ContentionDressing::FPlan Plan;
	FString Error;
	TestTrue(TEXT("parses"), ContentionDressing::ParsePlan(
		TEXT("{\"seed\": 1, \"power_lines\": {\"wire_clear_m\": 2, \"woods_corridor_m\": 10},")
		TEXT(" \"assets\": {\"tree_oak\": {\"class\": \"small\", \"crown_radius_m\": 6}}, \"areas\": []}"), Plan, Error));
	TestEqual(TEXT("wire_clear_m"), Plan.WireClearM, 2.f);
	TestEqual(TEXT("woods_corridor_m"), Plan.WoodsCorridorM, 10.f);
	TestEqual(TEXT("crown_radius_m"), Plan.CrownRadiusM.FindRef(TEXT("tree_oak")), 6.f);
	ContentionDressing::FPlan None;
	ContentionDressing::ParsePlan(TEXT("{\"areas\": []}"), None, Error);
	TestTrue(TEXT("no power_lines: no rule"), None.WireClearM < 0.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDressingGroundTest, "Contention.Dressing.Ground",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDressingGroundTest::RunTest(const FString&)
{
	// Dressing pass 2 (#293) on the real map: ground paint, ground cover and decals are deterministic and keep the class
	// rules (map01-dressing.md 2.1: soft cover never on roads, tracks, water or features).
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
	const int32 W = static_cast<int32>(Grid.width()), H = static_cast<int32>(Grid.height());

	// Paint: fits the grid, same twice, every value in 0..1; lawn, paving, verge and shoulder all present; no lawn or
	// paving out in the fields (only built-up cells take them).
	const ContentionTerrain::FPaint Paint = ContentionDressing::PaintGround(Plan, Layout, Grid);
	const ContentionTerrain::FPaint Again = ContentionDressing::PaintGround(Plan, Layout, Grid);
	if (!TestTrue(TEXT("paint fits the grid"), Paint.Fits(Grid)))
	{
		return false;
	}
	TestTrue(TEXT("paint is deterministic"), Paint.Layers == Again.Layers && Paint.FieldKind == Again.FieldKind);
	// A verge strip comes from an area's hedge lines alone when the area lists terrain cells too (ContentionGroundPaint.cpp,
	// PaintVerges): the plots area is the only grass_verge area that lists both, so no other area's verge changed.
	{
		int32 BothKinds = 0;
		FString Which;
		for (const ContentionDressing::FArea& A : Plan.Areas)
		{
			if (A.Items.ContainsByPredicate([](const ContentionDressing::FItem& I) { return I.Asset == TEXT("grass_verge"); })
				&& !A.TerrainIds.IsEmpty() && !A.FeatureIds.IsEmpty())
			{
				++BothKinds;
				Which = A.Id;
			}
		}
		TestEqual(TEXT("one grass_verge area lists terrain and feature ids"), BothKinds, 1);
		TestEqual(TEXT("and it is the plots area"), Which, FString(TEXT("plots")));
	}
	// The plots (#682, #692): the middle of village garden_w1 (451 m, 460 m) is field terrain painted as dug soil (the ploughed kind,
	// 2/3) with no verge grass over it; the plots area's verge strip belongs to its hedge lines, not to every garden cell.
	{
		const int32 Gx = 225, Gy = 230; // cell of (451, 460)
		if (TestTrue(TEXT("map 01 has the garden at 451, 460"), Grid.terrainAt(Gx, Gy) == TerrainClass::Field))
		{
			const int32 Corner = Gy * (W + 1) + Gx;
			TestTrue(TEXT("garden soil is the ploughed kind"), FMath::IsNearlyEqual(Paint.FieldKind[Corner], 2.f / 3.f, 0.01f));
			TestEqual(TEXT("no verge grass over the garden"), Paint.Layers[Corner].Z, 0.f);
		}
	}
	bool bInRange = true;
	FVector4f Sum(0.f, 0.f, 0.f, 0.f);
	for (const FVector4f& L : Paint.Layers)
	{
		bInRange &= L.X >= 0.f && L.X <= 1.f && L.Y >= 0.f && L.Y <= 1.f && L.Z >= 0.f && L.Z <= 1.f && L.W >= 0.f && L.W <= 1.f;
		Sum += L;
	}
	TestTrue(TEXT("paint in 0..1"), bInRange);
	TestTrue(TEXT("gardens, paving, verges and shoulders painted"), Sum.X > 100.f && Sum.Y > 100.f && Sum.Z > 100.f && Sum.W > 50.f);
	bool bBuiltUpOnly = true;
	for (int32 Y = 0; Y < H; ++Y)
	{
		for (int32 X = 0; X < W; ++X)
		{
			// A corner only takes garden or paving if one of its four cells is built-up.
			bool bUrban = false;
			for (int32 Dy = -1; Dy <= 0; ++Dy)
			{
				for (int32 Dx = -1; Dx <= 0; ++Dx)
				{
					const int32 Cx = X + Dx, Cy = Y + Dy;
					bUrban |= Cx >= 0 && Cy >= 0 && Cx < W && Cy < H && Grid.terrainAt(Cx, Cy) == TerrainClass::Urban;
				}
			}
			const FVector4f& L = Paint.Layers[Y * (W + 1) + X];
			bBuiltUpOnly &= bUrban || (L.X == 0.f && L.Y == 0.f);
		}
	}
	TestTrue(TEXT("lawn and paving only at built-up corners"), bBuiltUpOnly);

	// Cover: same twice, never on a road, track, water or feature cell, and the near-camera fade is set for every mesh.
	const ContentionDressing::FScatter Cover = ContentionDressing::ScatterCover(Plan, Layout, Grid, Paint);
	const ContentionDressing::FScatter CoverAgain = ContentionDressing::ScatterCover(Plan, Layout, Grid, Paint);
	bool bCoverSame = Cover.Instances.Num() == CoverAgain.Instances.Num();
	for (int32 I = 0; bCoverSame && I < Cover.Instances.Num(); ++I)
	{
		bCoverSame = Cover.Instances[I].Mesh == CoverAgain.Instances[I].Mesh && Cover.Instances[I].AtM == CoverAgain.Instances[I].AtM;
	}
	TestTrue(TEXT("cover is deterministic"), bCoverSame);
	TestTrue(TEXT("plenty of grass"), Cover.Placed.FindRef(TEXT("grass_rough")) > 50000);
	TestTrue(TEXT("reeds placed"), Cover.Placed.FindRef(TEXT("reeds_low")) > 0);
	// #883: weeds in the ring round every hedge, fence and wall, and stubble clumps in the stubble fields; none of either
	// before (ScatterCover with bGroundV2 off is the cover as it was).
	TestTrue(TEXT("weeds along hedges and fences"), Cover.Placed.FindRef(TEXT("hedge_weeds")) > 2000);
	TestTrue(TEXT("stubble clumps in the stubble fields"), Cover.Placed.FindRef(TEXT("field_stubble")) > 1000);
	const ContentionDressing::FScatter OldCover = ContentionDressing::ScatterCover(Plan, Layout, Grid, Paint, false);
	TestEqual(TEXT("the old cover has no hedge weeds"), OldCover.Placed.FindRef(TEXT("hedge_weeds")), 0);
	TestEqual(TEXT("the old cover has no stubble clumps"), OldCover.Placed.FindRef(TEXT("field_stubble")), 0);
	TestEqual(TEXT("the old cover's grass is unchanged"), OldCover.Placed.FindRef(TEXT("grass_rough")), Cover.Placed.FindRef(TEXT("grass_rough")));
	bool bWeedsByHedge = true;
	for (const ContentionDressing::FInstance& I : Cover.Instances)
	{
		if (I.Asset != TEXT("hedge_weeds"))
		{
			continue;
		}
		constexpr float CellM = static_cast<float>(simcore::kCellSizeM);
		const int32 X = FMath::FloorToInt(I.AtM.X / CellM), Y = FMath::FloorToInt(I.AtM.Y / CellM);
		bool bNear = false;
		for (int32 Dy = -1; Dy <= 1; ++Dy)
		{
			for (int32 Dx = -1; Dx <= 1; ++Dx)
			{
				const Feature F = Grid.featureAt(FMath::Clamp(X + Dx, 0, int32(Grid.width()) - 1), FMath::Clamp(Y + Dy, 0, int32(Grid.height()) - 1));
				bNear |= F == Feature::Hedge || F == Feature::Fence || F == Feature::Wall;
			}
		}
		bWeedsByHedge &= bNear;
	}
	TestTrue(TEXT("every hedge weed stands within a cell of a hedge, fence or wall"), bWeedsByHedge);
	bool bCoverClear = true, bCulled = true;
	for (const ContentionDressing::FInstance& I : Cover.Instances)
	{
		constexpr float CellM = static_cast<float>(simcore::kCellSizeM);
		const int32 X = FMath::FloorToInt(I.AtM.X / CellM), Y = FMath::FloorToInt(I.AtM.Y / CellM);
		const TerrainClass T = Grid.terrainAt(X, Y);
		// Reeds stand in the pond's edge (within 2 cells of land); nothing else goes on water.
		bCoverClear &= Grid.featureAt(X, Y) == Feature::None && T != TerrainClass::Road && T != TerrainClass::Track
			&& (T != TerrainClass::Water || I.Asset == TEXT("reeds_low"));
		const FVector2f* Cull = Cover.CullM.Find(I.Mesh);
		bCulled &= Cull && Cull->X > 0.f && Cull->Y > Cull->X;
	}
	TestTrue(TEXT("cover off roads, tracks, water and features"), bCoverClear);
	TestTrue(TEXT("every cover mesh fades out"), bCulled);

	// Decals: same twice, inside the map, the plan's crater and scorch counts, and ruts along the tracks.
	const TArray<ContentionDressing::FDecal> Decals = ContentionDressing::PlaceDecals(Plan, Layout, Grid, Paint);
	const TArray<ContentionDressing::FDecal> DecalsAgain = ContentionDressing::PlaceDecals(Plan, Layout, Grid, Paint);
	bool bDecalsSame = Decals.Num() == DecalsAgain.Num(), bDecalsIn = true;
	TMap<FName, int32> Kinds;
	constexpr float DecalCellM = static_cast<float>(simcore::kCellSizeM);
	for (int32 I = 0; I < Decals.Num(); ++I)
	{
		const ContentionDressing::FDecal& D = Decals[I];
		bDecalsSame &= bDecalsSame && D.Kind == DecalsAgain[I].Kind && D.AtM == DecalsAgain[I].AtM;
		bDecalsIn &= D.AtM.X >= 0.f && D.AtM.Y >= 0.f && D.AtM.X < W * DecalCellM && D.AtM.Y < H * DecalCellM && D.SizeM.X > 0.f
			&& D.SizeM.Y > 0.f;
		Kinds.FindOrAdd(D.Kind)++;
	}
	TestTrue(TEXT("decals are deterministic"), bDecalsSame);
	TestTrue(TEXT("decals inside the map"), bDecalsIn);
	int32 PlanCraters = 0, PlanScorch = 0;
	for (const ContentionDressing::FArea& A : Plan.Areas)
	{
		for (const ContentionDressing::FItem& It : A.Items)
		{
			PlanCraters += It.Asset == TEXT("crater_decal") ? FMath::Max(It.Count, 0) : 0;
			PlanScorch += It.Asset == TEXT("scorch_decal") ? FMath::Max(It.Count, 0) : 0;
		}
	}
	TestTrue(TEXT("craters up to the plan's count"), Kinds.FindRef(TEXT("crater")) > 0 && Kinds.FindRef(TEXT("crater")) <= PlanCraters);
	TestTrue(TEXT("scorch up to the plan's count"), Kinds.FindRef(TEXT("scorch")) <= PlanScorch);
	TestTrue(TEXT("ruts along the tracks"), Kinds.FindRef(TEXT("ruts")) > 20);
	TestTrue(TEXT("mud at the gates"), Kinds.FindRef(TEXT("mud")) > 0);
	return true;
}

#endif
