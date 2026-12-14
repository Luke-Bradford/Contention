#include "ContentionDressing.h"
#include "ContentionGroundMask.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "simcore/data.h"
#include "simcore/map.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.GroundMask;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionGroundMask;
using simcore::Feature;
using simcore::TerrainClass;

namespace
{
constexpr uint32 Cells = 64; // whole sim chunks: 128 m a side
constexpr float MapM = 128.f;

// Open ground with: a road down column 10 (x 20-22 m), a field x 60-100 m by y 40-60 m (wider than tall: rows along x)
// with a hedge cell column on its west edge, and a second field 20 m wide by 40 m tall (rows along y).
simcore::GameplayGrid TestGrid()
{
	simcore::GameplayGrid Grid = *simcore::GameplayGrid::create(Cells, Cells);
	for (uint32 Y = 0; Y < Cells; ++Y)
	{
		for (uint32 X = 0; X < Cells; ++X)
		{
			Grid.setTerrain(X, Y, TerrainClass::Open);
		}
		Grid.setTerrain(10, Y, TerrainClass::Road);
	}
	for (uint32 Y = 20; Y < 30; ++Y)
	{
		for (uint32 X = 30; X < 50; ++X)
		{
			Grid.setTerrain(X, Y, TerrainClass::Field);
		}
		Grid.setFeature(30, Y, Feature::Hedge);
	}
	for (uint32 Y = 40; Y < 60; ++Y)
	{
		for (uint32 X = 20; X < 30; ++X)
		{
			Grid.setTerrain(X, Y, TerrainClass::Field);
		}
	}
	return Grid;
}

FColor Mask(const FMask& M, float XMetres, float YMetres) { return M.AtM(XMetres, YMetres); }
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGroundMaskChamferTest, "Contention.GroundMask.Chamfer",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FGroundMaskChamferTest::RunTest(const FString&)
{
	TArray<uint8> Source;
	Source.Init(0, 16 * 16);
	Source[8 * 16 + 8] = 1;
	const TArray<float> D = ChamferDistance(16, Source, 100.f);
	TestEqual(TEXT("zero on the source"), D[8 * 16 + 8], 0.f);
	TestEqual(TEXT("one step orthogonal"), D[8 * 16 + 11], 3.f);
	TestEqual(TEXT("diagonal steps"), D[11 * 16 + 11], 3.f * 1.4142f, 0.01f);
	TArray<uint8> None;
	None.Init(0, 16 * 16);
	TestEqual(TEXT("no source: the cap"), ChamferDistance(16, None, 5.f)[3], 5.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGroundMaskBuildTest, "Contention.GroundMask.Build",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FGroundMaskBuildTest::RunTest(const FString&)
{
	const simcore::GameplayGrid Grid = TestGrid();
	const TArray<TArray<FVector2f>> Buildings = {
		{FVector2f(80.f, 100.f), FVector2f(100.f, 100.f), FVector2f(100.f, 112.f), FVector2f(80.f, 112.f)}};
	const FMask M = Build(Grid, Buildings);
	TestEqual(TEXT("size"), M.Size, static_cast<int32>(Cells) * TexelsPerCell);
	TestEqual(TEXT("texel metres"), M.TexelM, 0.5f);

	// Wear: full on the road and a building, falling to nothing at the reach, nothing far away.
	TestEqual(TEXT("wear on the road"), static_cast<int32>(Mask(M, 21.f, 5.f).R), 255);
	TestEqual(TEXT("wear inside a building"), static_cast<int32>(Mask(M, 90.f, 105.f).R), 255);
	const int32 Near = Mask(M, 22.f + 0.75f, 5.f).R;
	const int32 Far = Mask(M, 22.f + 1.75f, 5.f).R;
	TestTrue(TEXT("wear falls with distance from the road"), Near > Far && Far > 0);
	TestEqual(TEXT("no wear past the reach"), static_cast<int32>(Mask(M, 22.f + WearReachM + 1.f, 5.f).R), 0);
	TestEqual(TEXT("no wear in open ground"), static_cast<int32>(Mask(M, 50.f, 5.f).R), 0);

	// Fields: nothing outside; rows along the long side (x for the first, y for the second); distinct hashes allowed to
	// match only by chance, so only the axis flag is pinned; B grows inward from the edge.
	TestEqual(TEXT("no field in open ground"), static_cast<int32>(Mask(M, 50.f, 5.f).G), 0);
	const FColor WideField = Mask(M, 80.f, 50.f);
	const FColor TallField = Mask(M, 50.f, 100.f);
	TestTrue(TEXT("wide field: rows along x"), WideField.G != 0 && FieldRowsAlongX(WideField.G));
	TestTrue(TEXT("tall field: rows along y"), TallField.G != 0 && !FieldRowsAlongX(TallField.G));
	TestTrue(TEXT("hash in range"), FieldHash(WideField.G) >= 0 && FieldHash(WideField.G) < 127);
	TestTrue(TEXT("depth grows inward"), Mask(M, 80.f, 50.f).B > Mask(M, 80.f, 40.75f).B);
	TestTrue(TEXT("the first texel in from the edge is under a metre deep"), Mask(M, 80.f, 40.25f).B < 255 * 1.f / FieldEdgeMaxM);
	TestEqual(TEXT("a hedge cell is not field ground"), static_cast<int32>(Mask(M, 61.f, 50.f).G), 0);

	// Hedge foot: full on the hedge cell, gone by the reach.
	TestEqual(TEXT("hedge foot on the hedge"), static_cast<int32>(Mask(M, 61.f, 50.f).A), 255);
	TestEqual(TEXT("no hedge foot far away"), static_cast<int32>(Mask(M, 61.f + 2.f + HedgeFootReachM + 1.f, 50.f).A), 0);
	return true;
}

// The vector pass (#883): shapes, not cells.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGroundMaskVectorTest, "Contention.GroundMask.Vectors",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FGroundMaskVectorTest::RunTest(const FString&)
{
	simcore::GameplayGrid Grid = *simcore::GameplayGrid::create(Cells, Cells);
	for (uint32 Y = 0; Y < Cells; ++Y)
	{
		for (uint32 X = 0; X < Cells; ++X)
		{
			Grid.setTerrain(X, Y, TerrainClass::Open);
		}
	}
	FVectorLayers V;
	// A field whose west edge (x = 60.7) falls inside a cell, a road along x = 20 (3 m half width), a gate track into the
	// field from the west (ends at x = 70, so the way in is +x), a hedge line on the field's south edge.
	V.FieldPolys.Add({FVector2f(60.7f, 40.f), FVector2f(100.f, 40.f), FVector2f(100.f, 60.f), FVector2f(60.7f, 60.f)});
	V.Roads.Add({{FVector2f(20.f, 0.f), FVector2f(20.f, 128.f)}, 3.f});
	V.Tracks.Add({{FVector2f(56.f, 50.f), FVector2f(70.f, 50.f)}, 3.f});
	V.Hedges.Add({{FVector2f(60.7f, 61.f), FVector2f(100.f, 61.f)}, 1.f});
	V.Gates.Add({FVector2f(70.f, 50.f), FVector2f(1.f, 0.f)});
	V.Mud.Add(FVector2f(100.f, 100.f));
	V.LawnCorners.Init(0.f, (Cells + 1) * (Cells + 1));
	for (int32 Y = 10; Y <= 20; ++Y)
	{
		for (int32 X = 5; X <= 15; ++X)
		{
			V.LawnCorners[Y * (Cells + 1) + X] = 1.f; // lawn from x 10..30 m, y 20..40 m
		}
	}
	const FMask M = Build(Grid, {}, &V);
	TestEqual(TEXT("size"), M.Size, static_cast<int32>(Cells) * TexelsPerCell);
	TestEqual(TEXT("detail texture matches"), M.Detail.Num(), M.Texels.Num());

	// Field edge to the texel: x = 60.7 m is inside the cell 30 (60-62 m), so the cell-based mask cannot hold it.
	TestEqual(TEXT("off the field just west of the polygon edge (inside the cell that holds it)"), static_cast<int32>(M.AtM(60.2f, 45.f).G), 0);
	TestTrue(TEXT("on the field just east of it"), M.AtM(61.0f, 45.f).G != 0);
	TestTrue(TEXT("field row axis from the polygon"), FieldRowsAlongX(M.AtM(80.f, 45.f).G));
	TestTrue(TEXT("the gate track is not field ground"), M.AtM(65.f, 50.f).G == 0);
	TestTrue(TEXT("depth grows inward from the polygon edge"), M.AtM(70.f, 45.f).B > M.AtM(61.2f, 45.f).B);

	// Detail R: signed distance to the asphalt edge, 0.5 on it.
	const int32 OnEdge = M.Detail[FMath::FloorToInt32(5.f / M.TexelM) * M.Size + FMath::FloorToInt32(23.f / M.TexelM)].R;
	const int32 Outside = M.Detail[FMath::FloorToInt32(5.f / M.TexelM) * M.Size + FMath::FloorToInt32(26.f / M.TexelM)].R;
	const int32 Inside = M.Detail[FMath::FloorToInt32(5.f / M.TexelM) * M.Size + FMath::FloorToInt32(20.f / M.TexelM)].R;
	TestTrue(TEXT("edge is the middle value"), FMath::Abs(OnEdge - 128) <= 4);
	TestTrue(TEXT("outside is above it, inside below"), Outside > OnEdge && Inside < OnEdge);
	TestEqual(TEXT("far outside saturates"), static_cast<int32>(M.Detail[FMath::FloorToInt32(5.f / M.TexelM) * M.Size + FMath::FloorToInt32(60.f / M.TexelM)].R), 255);

	// Wear: full on the road and on a mud spill, none far away.
	TestEqual(TEXT("wear on the road"), static_cast<int32>(M.AtM(20.f, 5.f).R), 255);
	TestTrue(TEXT("mud spill wears the ground"), M.AtM(100.f, 100.f).R > 150);
	TestEqual(TEXT("no wear far from anything"), static_cast<int32>(M.AtM(40.f, 5.f).R), 0);
	// Hedge foot: from the line (1 m half width), full on it.
	TestEqual(TEXT("hedge foot on the line"), static_cast<int32>(M.AtM(80.f, 61.f).A), 255);
	TestEqual(TEXT("no hedge foot a reach away"), static_cast<int32>(M.AtM(80.f, 61.f + 1.f + HedgeFootReachM + 0.6f).A), 0);

	// Ruts: two lines either side of the gate track, nothing between them, nothing far from the gate.
	auto Rut = [&](float X, float Y) { return M.Detail[FMath::FloorToInt32(Y / M.TexelM) * M.Size + FMath::FloorToInt32(X / M.TexelM)].A; };
	TestTrue(TEXT("a rut at the offset"), Rut(72.f, 50.f + RutOffsetM) > 200 && Rut(72.f, 50.f - RutOffsetM) > 200);
	TestEqual(TEXT("clear ground between the ruts"), static_cast<int32>(Rut(72.f, 50.f)), 0);
	TestEqual(TEXT("no ruts far from the gate"), static_cast<int32>(Rut(72.f + RutLengthInM + 3.f, 50.f + RutOffsetM)), 0);

	// Lawn: a threshold of the lawn share, a sharp edge inside a cell pair rather than a 2 m ramp.
	auto Lawn = [&](float X, float Y) { return M.Detail[FMath::FloorToInt32(Y / M.TexelM) * M.Size + FMath::FloorToInt32(X / M.TexelM)].B; };
	TestEqual(TEXT("lawn inside"), static_cast<int32>(Lawn(20.f, 30.f)), 255);
	TestEqual(TEXT("no lawn outside"), static_cast<int32>(Lawn(40.f, 30.f)), 0);

	// Moisture: texels of MoistureTexelM over the whole map.
	TestEqual(TEXT("moisture size"), M.MoistureSize, FMath::CeilToInt32(MapM / MoistureTexelM));
	TestEqual(TEXT("moisture texels"), M.Moisture.Num(), M.MoistureSize * M.MoistureSize);
	// Without vector layers nothing of this is made, and the cell-based mask is as before.
	const FMask Plain = Build(Grid, {});
	TestTrue(TEXT("no detail without vectors"), Plain.Detail.IsEmpty() && Plain.Moisture.IsEmpty() && Plain.MoistureSize == 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGroundMaskMap01Test, "Contention.GroundMask.Map01Vectors",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FGroundMaskMap01Test::RunTest(const FString&)
{
	// The real map: the shapes the vector pass reads are there, are the same on a second call, and the mask they make has
	// the gates' ruts and the fields on the polygons.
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
	const ContentionTerrain::FPaint Paint = ContentionDressing::PaintGround(Plan, Layout, Grid);
	const FVectorLayers V = ContentionDressing::GroundVectors(Plan, Layout, Grid, Paint);
	const FVectorLayers Again = ContentionDressing::GroundVectors(Plan, Layout, Grid, Paint);
	TestEqual(TEXT("fields and garden plots"), V.FieldPolys.Num(), 14);
	TestEqual(TEXT("one road"), V.Roads.Num(), 1);
	TestEqual(TEXT("road half width: (1 + 0.5) cells of 2 m"), V.Roads[0].HalfWidthM, 3.f);
	TestTrue(TEXT("tracks"), V.Tracks.Num() >= 15);
	TestTrue(TEXT("hedge lines"), V.Hedges.Num() > 20);
	TestEqual(TEXT("the two gates that lead into the west field (the mid gate lies inside it)"), V.Gates.Num(), 2);
	TestTrue(TEXT("mud at track ends"), V.Mud.Num() > 8);
	TestTrue(TEXT("desire lines from the doors"), V.Desire.Num() > 0);
	TestEqual(TEXT("lawn per corner"), V.LawnCorners.Num(), static_cast<int32>((Grid.width() + 1) * (Grid.height() + 1)));
	bool bSame = V.Desire.Num() == Again.Desire.Num() && V.Gates.Num() == Again.Gates.Num() && V.Hedges.Num() == Again.Hedges.Num();
	for (int32 I = 0; bSame && I < V.Desire.Num(); ++I)
	{
		bSame = V.Desire[I].Pts == Again.Desire[I].Pts;
	}
	TestTrue(TEXT("the same twice"), bSame);

	TArray<TArray<FVector2f>> Outlines;
	for (const simcore::MapBuilding& B : Map.map->buildings)
	{
		TArray<FVector2f>& Ring = Outlines.AddDefaulted_GetRef();
		for (const simcore::MapPoint& P : B.polygon)
		{
			Ring.Emplace(static_cast<float>(P.x), static_cast<float>(P.y));
		}
	}
	const FMask M = Build(Grid, Outlines, &V);
	// field_w is x 260-440, y 440-600 (180 wide, 160 tall: rows along x), with a hedge down x = 350.
	TestTrue(TEXT("on the field_w polygon"), M.AtM(320.f, 540.f).G != 0 && FieldRowsAlongX(M.AtM(320.f, 540.f).G));
	TestEqual(TEXT("not on its hedge"), static_cast<int32>(M.AtM(351.f, 540.f).G), 0);
	TestEqual(TEXT("just off the polygon (north of it)"), static_cast<int32>(M.AtM(320.f, 438.f).G), 0);
	TestTrue(TEXT("a gate puts ruts into the field"), [&] {
		for (const FGate& G : V.Gates)
		{
			const FVector2f P = G.At + G.In * 6.f + FVector2f(-G.In.Y, G.In.X) * RutOffsetM;
			if (M.Detail[FMath::FloorToInt32(P.Y / M.TexelM) * M.Size + FMath::FloorToInt32(P.X / M.TexelM)].A > 150)
			{
				return true;
			}
		}
		return false;
	}());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGroundMaskGateOrderTest, "Contention.GroundMask.GateIdOrder",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FGroundMaskGateOrderTest::RunTest(const FString&)
{
	// A gate is found whatever its id sorts to against the field's: "gate_a" sorts before "zfield".
	ContentionDressing::FMapLayout Layout;
	Layout.TerrainClassOf.Add(TEXT("zfield"), TEXT("field"));
	Layout.Polygons.Add(TEXT("zfield"), {FVector2f(40.f, 40.f), FVector2f(100.f, 40.f), FVector2f(100.f, 80.f), FVector2f(40.f, 80.f)});
	Layout.TerrainClassOf.Add(TEXT("gate_a"), TEXT("track"));
	Layout.Lines.Add(TEXT("gate_a"), {FVector2f(30.f, 60.f), FVector2f(50.f, 60.f)}); // from outside, ends inside
	Layout.HalfWidthCells.Add(TEXT("gate_a"), 1.f);
	const simcore::GameplayGrid Grid = *simcore::GameplayGrid::create(Cells, Cells);
	const FVectorLayers V = ContentionDressing::GroundVectors(ContentionDressing::FPlan(), Layout, Grid, ContentionTerrain::FPaint());
	TestEqual(TEXT("one field polygon"), V.FieldPolys.Num(), 1);
	TestEqual(TEXT("the gate whose id sorts before the field's"), V.Gates.Num(), 1);
	if (V.Gates.Num() == 1)
	{
		TestTrue(TEXT("the way in is +x"), V.Gates[0].In.X > 0.99f);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGroundMaskGuardTest, "Contention.GroundMask.NonSquareGivesNothing",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FGroundMaskGuardTest::RunTest(const FString&)
{
	const simcore::GameplayGrid Grid = *simcore::GameplayGrid::create(Cells, Cells * 2);
	const FMask M = Build(Grid, {});
	TestEqual(TEXT("no mask for a map that is not square"), M.Size, 0);
	return true;
}

#endif
