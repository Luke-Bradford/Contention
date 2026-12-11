#include "ContentionGroundMask.h"
#include "Misc/AutomationTest.h"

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
