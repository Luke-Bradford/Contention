#include "ContentionCoords.h"
#include "ContentionGroundDamage.h"
#include "ContentionMapMesh.h"
#include "ContentionTerrainMesh.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.GroundDamage;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionGroundDamage;

namespace
{
simcore::GameplayGrid OpenGrid(uint32 Side)
{
	simcore::GameplayGrid Grid = *simcore::GameplayGrid::create(Side, Side);
	for (uint32 Y = 0; Y < Side; ++Y)
	{
		for (uint32 X = 0; X < Side; ++X)
		{
			Grid.setTerrain(X, Y, simcore::TerrainClass::Open);
			Grid.setHeight(X, Y, static_cast<float>(X) * 0.1f); // a slope, so the surface is not flat
		}
	}
	return Grid;
}

float LiftedCm(float HeightM) { return HeightM * ContentionCoords::CmPerMetre + ContentionMapMesh::GroundLiftCm; }
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionGroundDamageFieldTest, "Contention.GroundDamage.Field",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionGroundDamageFieldTest::RunTest(const FString&)
{
	FOffsets Field;
	Field.Reset(64, 64);
	TestEqual(TEXT("flat field: no offset anywhere"), Field.OffsetM(41.f, 41.f), 0.f);
	TestTrue(TEXT("a change is reported"), Field.Set(20, 20, -30));
	TestFalse(TEXT("the same value again is not"), Field.Set(20, 20, -30));
	TestFalse(TEXT("off the grid is refused"), Field.Set(64, 0, -30));
	TestEqual(TEXT("one cell holds an offset"), Field.NonZeroCells(), 1);
	TestEqual(TEXT("the crater's own cell centre is its full depth"), Field.OffsetM(41.f, 41.f), -0.30f);
	TestEqual(TEXT("the next cell's centre is level"), Field.OffsetM(43.f, 41.f), 0.f);
	TestEqual(TEXT("two cells away is level"), Field.OffsetM(45.f, 45.f), 0.f);
	TestEqual(TEXT("half way is half the depth, smoothstep symmetric"), Field.OffsetM(42.f, 41.f), -0.15f);
	TestTrue(TEXT("between centres the bowl is shallower than its centre"),
		Field.OffsetM(41.5f, 41.f) > Field.OffsetM(41.f, 41.f) && Field.OffsetM(41.5f, 41.f) < 0.f);
	TestTrue(TEXT("spill raises the ground"), Field.Set(30, 30, 40) && Field.OffsetM(61.f, 61.f) > 0.39f);
	Field.Set(20, 20, 0);
	TestEqual(TEXT("filled in again: the count drops"), Field.NonZeroCells(), 1);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionGroundDamageTileTest, "Contention.GroundDamage.Tile",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionGroundDamageTileTest::RunTest(const FString&)
{
	const simcore::GameplayGrid Grid = OpenGrid(64);
	const ContentionTerrain::FSurfaceHeights Surface = ContentionTerrain::FSurfaceHeights::Build(Grid);
	FOffsets Field;
	Field.Reset(64, 64);
	Field.Set(20, 20, -100); // crater_large, tile (2, 2)
	Field.Set(16, 20, -30);  // on the west edge of that tile, so tile (1, 2) reads it too

	TestTrue(TEXT("the tile holding a crater is drawn finely"), Field.TileActive(2, 2));
	TestTrue(TEXT("its west neighbour reads the edge crater, so it is too"), Field.TileActive(1, 2));
	TestFalse(TEXT("the tile beyond that is not"), Field.TileActive(0, 2));
	TestFalse(TEXT("nor the one to the east"), Field.TileActive(3, 2));
	TestFalse(TEXT("nor one on another row"), Field.TileActive(2, 0));

	const ContentionTerrain::FChunk Tile = BuildTile(Grid, Surface, nullptr, Field, 2, 2);
	const int32 N = TileCells * StepsPerCell + 1;
	TestEqual(TEXT("vertices on a 0.25 m lattice"), Tile.Vertices.Num(), N * N);
	TestEqual(TEXT("two triangles per fine quad"), Tile.Triangles.Num(), (N - 1) * (N - 1) * 6);
	TestEqual(TEXT("every stream has a value per vertex"), Tile.Colours.Num() + Tile.Uv0.Num() + Tile.Uv1.Num() + Tile.Normals.Num(), 4 * N * N);
	// The crater cell's centre (41, 41) m is vertex column (41 - 32) / 0.25 = 36 on both axes.
	const FVector Bottom = Tile.Vertices[36 * N + 36];
	TestEqual(TEXT("the bowl's bottom is the crater's depth under the coarse ground"), static_cast<float>(Bottom.Z),
		LiftedCm(Surface.At(41.f, 41.f) - 1.0f), 0.01f);
	TestTrue(TEXT("shading up in the bowl's middle"), Tile.Normals[36 * N + 36].Z > 0.9);
	TestTrue(TEXT("and tilted on its wall"), FMath::Abs(Tile.Normals[36 * N + 40].X) > 0.05 || FMath::Abs(Tile.Normals[36 * N + 40].Y) > 0.05);
	bool bUp = true;
	for (int32 T = 0; T + 2 < Tile.Triangles.Num(); T += 3)
	{
		const FVector A = Tile.Vertices[Tile.Triangles[T]];
		bUp &= FVector::CrossProduct(Tile.Vertices[Tile.Triangles[T + 2]] - A, Tile.Vertices[Tile.Triangles[T + 1]] - A).Z > 0.0;
	}
	TestTrue(TEXT("every triangle faces up (as the coarse mesh)"), bUp);

	// No cracks: the shared edge of two fine tiles has the same heights, and the edge toward a coarse tile is the coarse surface.
	const ContentionTerrain::FChunk West = BuildTile(Grid, Surface, nullptr, Field, 1, 2);
	float MaxGap = 0.f;
	for (int32 J = 0; J < N; ++J)
	{
		MaxGap = FMath::Max(MaxGap, static_cast<float>(FMath::Abs(West.Vertices[J * N + N - 1].Z - Tile.Vertices[J * N].Z)));
	}
	TestEqual(TEXT("two fine tiles meet without a crack"), MaxGap, 0.f, 0.001f);
	float OffCoarse = 0.f;
	for (int32 J = 0; J < N; ++J)
	{
		const float YM = 32.f + J * 0.25f;
		OffCoarse = FMath::Max(OffCoarse, static_cast<float>(FMath::Abs(West.Vertices[J * N].Z - LiftedCm(Surface.At(16.f, 4.f + YM - 4.f)))));
	}
	TestEqual(TEXT("the fine edge next to a coarse tile is on the coarse surface"), OffCoarse, 0.f, 0.001f);

	// With no damage the tile is the coarse surface itself.
	FOffsets Flat;
	Flat.Reset(64, 64);
	const ContentionTerrain::FChunk Plain = BuildTile(Grid, Surface, nullptr, Flat, 4, 4);
	float Worst = 0.f;
	for (int32 J = 0; J < N; ++J)
	{
		for (int32 I = 0; I < N; ++I)
		{
			Worst = FMath::Max(Worst, static_cast<float>(FMath::Abs(Plain.Vertices[J * N + I].Z - LiftedCm(Surface.At(64.f + I * 0.25f, 64.f + J * 0.25f)))));
		}
	}
	TestEqual(TEXT("an undamaged tile follows the coarse ground"), Worst, 0.f, 0.001f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionGroundDamageHolesTest, "Contention.GroundDamage.Holes",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionGroundDamageHolesTest::RunTest(const FString&)
{
	const simcore::GameplayGrid Grid = OpenGrid(64);
	const TArray<ContentionTerrain::FChunk> Chunks = ContentionTerrain::BuildChunks(Grid, 64);
	TestEqual(TEXT("one chunk"), Chunks.Num(), 1);
	const TArray<int32>& All = Chunks[0].Triangles;
	const TArray<int32> Cut = TrianglesWithHoles(All, 0, 0, 64, 64, [](int32 TX, int32 TY) { return TX == 2 && TY == 3; });
	TestEqual(TEXT("one tile is 8 x 8 cells of two triangles"), All.Num() - Cut.Num(), 8 * 8 * 6);
	const TArray<int32> Same = TrianglesWithHoles(All, 0, 0, 64, 64, [](int32, int32) { return false; });
	TestTrue(TEXT("no hole: the chunk as it was"), Same == All);
	const TArray<int32> None = TrianglesWithHoles(All, 0, 0, 64, 64, [](int32, int32) { return true; });
	TestEqual(TEXT("every tile cut: nothing left"), None.Num(), 0);
	// The cut cells are the tile's: none of what is left has all three corners inside it (x 16..32 m, y 48..64 m).
	bool bTouches = false;
	for (int32 T = 0; T + 2 < Cut.Num(); T += 3)
	{
		int32 Inside = 0;
		for (int32 K = 0; K < 3; ++K)
		{
			const FVector V = Chunks[0].Vertices[Cut[T + K]];
			const float XM = static_cast<float>(V.X) / ContentionCoords::CmPerMetre;
			const float YM = -static_cast<float>(V.Y) / ContentionCoords::CmPerMetre;
			Inside += XM > 32.5f && XM < 47.5f && YM > 48.5f && YM < 63.5f;
		}
		bTouches |= Inside == 3;
	}
	TestFalse(TEXT("no triangle left inside the hole"), bTouches);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionGroundDamageBudgetTest, "Contention.GroundDamage.Budget",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionGroundDamageBudgetTest::RunTest(const FString&)
{
	// Codex's trial (#833): 64 near craters, then double. One crater per tile; 4 tiles upload a frame.
	for (const uint32 Side : {64u, 128u})
	{
		const simcore::GameplayGrid Grid = OpenGrid(Side);
		const ContentionTerrain::FSurfaceHeights Surface = ContentionTerrain::FSurfaceHeights::Build(Grid);
		FOffsets Field;
		Field.Reset(Side, Side);
		FTileQueue Queue;
		const int32 Tiles = Field.TilesX() * Field.TilesY();
		for (int32 TY = 0; TY < Field.TilesY(); ++TY)
		{
			for (int32 TX = 0; TX < Field.TilesX(); ++TX)
			{
				Field.Set(TX * TileCells + 4, TY * TileCells + 4, -100);
				Queue.AddCell(Field, TX * TileCells + 4, TY * TileCells + 4);
				Queue.AddCell(Field, TX * TileCells + 4, TY * TileCells + 4); // asked twice: queued once
			}
		}
		TestEqual(FString::Printf(TEXT("%d craters: one tile each, queued once"), Tiles), Queue.Num(), Tiles);
		int32 Frames = 0;
		int32 Built = 0;
		double WorstMs = 0.0;
		while (Queue.Num() > 0)
		{
			TArray<FIntPoint> Batch;
			Queue.Pop(TilesPerFrame, Field.TilesX(), Batch);
			TestTrue(TEXT("never more than the budget in a frame"), Batch.Num() <= TilesPerFrame);
			const double Start = FPlatformTime::Seconds();
			for (const FIntPoint& T : Batch)
			{
				const ContentionTerrain::FChunk Tile = BuildTile(Grid, Surface, nullptr, Field, T.X, T.Y);
				Built += Tile.Vertices.Num() > 0;
			}
			WorstMs = FMath::Max(WorstMs, (FPlatformTime::Seconds() - Start) * 1000.0);
			++Frames;
		}
		TestEqual(TEXT("every tile built"), Built, Tiles);
		TestEqual(TEXT("in tiles / 4 frames"), Frames, (Tiles + TilesPerFrame - 1) / TilesPerFrame);
		TestTrue(TEXT("a frame's 4 rebuilds stay far inside a second (CPU, editor build)"), WorstMs < 1000.0);
		UE_LOG(LogTemp, Display, TEXT("GroundDamage budget: %d craters, %d frames, worst frame %.2f ms for %d tiles of %d vertices"),
			Tiles, Frames, WorstMs, TilesPerFrame, (TileCells * StepsPerCell + 1) * (TileCells * StepsPerCell + 1));
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCraterSpacingTest, "Contention.GroundDamage.CraterSpacing",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCraterSpacingTest::RunTest(const FString&)
{
	// One 81 mm shell marks a 2 x 2 block of 2 m cells: one crater, not four.
	FCraterSpacing Shell;
	TestTrue(TEXT("first cell of a blast: drawn"), Shell.Claim(FVector2f(101.f, 101.f), false));
	TestFalse(TEXT("cell 2 m east: the first crater stands for it"), Shell.Claim(FVector2f(103.f, 101.f), false));
	TestFalse(TEXT("cell 2 m north"), Shell.Claim(FVector2f(101.f, 103.f), false));
	TestFalse(TEXT("diagonal cell, 2.8 m"), Shell.Claim(FVector2f(103.f, 103.f), false));
	TestTrue(TEXT("a second shell past CraterMergeM: its own crater"), Shell.Claim(FVector2f(101.f + CraterMergeM + 1.f, 101.f), false));

	// A large crater is not hidden by a small one; a small one yields to a large one.
	FCraterSpacing Mixed;
	TestTrue(TEXT("small"), Mixed.Claim(FVector2f(0.f, 0.f), false));
	TestTrue(TEXT("large beside a small: drawn"), Mixed.Claim(FVector2f(2.f, 0.f), true));
	TestFalse(TEXT("large beside a large: merged"), Mixed.Claim(FVector2f(4.f, 0.f), true));
	TestFalse(TEXT("small beside a large: merged"), Mixed.Claim(FVector2f(2.f, 4.f), false));
	TestTrue(TEXT("exactly CraterMergeM away: drawn"), Mixed.Claim(FVector2f(2.f + CraterMergeM, 0.f), true));
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
