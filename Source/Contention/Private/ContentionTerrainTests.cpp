#include "ContentionCoords.h"
#include "ContentionMapMesh.h"
#include "ContentionTerrainMesh.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Terrain;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionTerrain;
using simcore::TerrainClass;

namespace
{
simcore::GameplayGrid OpenGrid(uint32 Side)
{
	simcore::GameplayGrid Grid = *simcore::GameplayGrid::create(Side, Side);
	for (uint32 Y = 0; Y < Side; ++Y)
	{
		for (uint32 X = 0; X < Side; ++X)
		{
			Grid.setTerrain(X, Y, TerrainClass::Open);
		}
	}
	return Grid;
}

// Grids must be whole sim chunks (simcore::kChunkCells): 64 cells, 128 m a side.
constexpr uint32 Cells = 64;
constexpr float MapM = 128.f;

// A grid with a road down column 10, a raised block (a "ridge") and some woods: every case the terrain handles.
simcore::GameplayGrid MixedGrid()
{
	simcore::GameplayGrid Grid = OpenGrid(Cells);
	for (uint32 Y = 0; Y < Cells; ++Y)
	{
		Grid.setTerrain(10, Y, TerrainClass::Road);
		for (uint32 X = 20; X < 30; ++X)
		{
			Grid.setHeight(X, Y, static_cast<float>(Y) * 0.25f);
			Grid.setTerrain(X, Y, Y < 20 ? TerrainClass::Forest : TerrainClass::Field);
		}
	}
	return Grid;
}

bool AllFaceUp(const FChunk& C)
{
	for (int32 T = 0; T + 2 < C.Triangles.Num(); T += 3)
	{
		const FVector A = C.Vertices[C.Triangles[T]];
		const FVector B = C.Vertices[C.Triangles[T + 1]];
		const FVector D = C.Vertices[C.Triangles[T + 2]];
		if (FVector::CrossProduct(D - A, B - A).Z <= 0.0)
		{
			return false;
		}
	}
	return true;
}

float LiftedCm(float HeightM) { return HeightM * ContentionCoords::CmPerMetre + ContentionMapMesh::GroundLiftCm; }
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionTerrainWeightsTest, "Contention.Terrain.Weights",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionTerrainWeightsTest::RunTest(const FString&)
{
	const simcore::GameplayGrid Grid = MixedGrid();
	auto Sum = [](const TStaticArray<float, simcore::kTerrainClassCount>& W) {
		float S = 0.f;
		for (const float V : W)
		{
			S += V;
		}
		return S;
	};
	const auto Edge = CornerWeights(Grid, 10, 5); // between open (x 9) and road (x 10)
	TestEqual(TEXT("half road"), Edge[static_cast<int32>(TerrainClass::Road)], 0.5f);
	TestEqual(TEXT("half open"), Edge[static_cast<int32>(TerrainClass::Open)], 0.5f);
	TestEqual(TEXT("sums to 1"), Sum(Edge), 1.f);
	const auto Corner = CornerWeights(Grid, 0, 0);
	TestEqual(TEXT("map corner: its one cell"), Corner[static_cast<int32>(TerrainClass::Open)], 1.f);
	TestEqual(TEXT("road corner takes no undulation"), UndulationMask(Edge), 0.f);
	TestEqual(TEXT("open corner takes full undulation"), UndulationMask(Corner), 1.f);
	TestEqual(TEXT("road corner sits at the sim's height"), CornerSurfaceM(Grid, 10, 5),
		ContentionMapMesh::CornerHeightM(Grid, 10, 5));

	float Lo = TNumericLimits<float>::Max();
	float Hi = TNumericLimits<float>::Lowest();
	for (int32 I = 0; I < 4000; ++I)
	{
		const float X = I * 1.37f - 300.f;
		const float Y = I * 0.61f + 17.f;
		const float U = UndulationM(X, Y);
		Lo = FMath::Min(Lo, U);
		Hi = FMath::Max(Hi, U);
		if (U != UndulationM(X, Y))
		{
			AddError(TEXT("undulation is not a pure function of position"));
			break;
		}
	}
	TestTrue(TEXT("undulation never below the sim's height"), Lo >= 0.f);
	TestTrue(TEXT("undulation within its cap"), Hi <= UndulationMaxM);
	TestTrue(TEXT("undulation actually varies"), Hi - Lo > 0.1f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionTerrainChunksTest, "Contention.Terrain.Chunks",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionTerrainChunksTest::RunTest(const FString&)
{
	const simcore::GameplayGrid Grid = MixedGrid();
	const TArray<FChunk> Chunks = BuildChunks(Grid, 24);
	TestEqual(TEXT("64 cells in chunks of 24: 3 x 3"), Chunks.Num(), 9);
	int32 Quads = 0;
	TMap<FIntPoint, FVector> Seen; // corner -> position, across chunks
	for (const FChunk& C : Chunks)
	{
		Quads += C.Triangles.Num() / 6;
		TestTrue(TEXT("faces up"), AllFaceUp(C));
		TestEqual(TEXT("one colour per vertex"), C.Colours.Num(), C.Vertices.Num());
		TestEqual(TEXT("one UV0 per vertex"), C.Uv0.Num(), C.Vertices.Num());
		TestEqual(TEXT("one UV1 per vertex"), C.Uv1.Num(), C.Vertices.Num());
		for (const FVector& V : C.Vertices)
		{
			const FVector2f P = ContentionCoords::ToSim(V);
			const FIntPoint Key(FMath::RoundToInt32(P.X / 2.f), FMath::RoundToInt32(P.Y / 2.f));
			if (const FVector* Prev = Seen.Find(Key))
			{
				TestEqual(TEXT("chunks share edge vertices exactly (no cracks)"), *Prev, V);
			}
			Seen.Add(Key, V);
			TestEqual(TEXT("vertex at the surface height"), static_cast<float>(V.Z),
				LiftedCm(CornerSurfaceM(Grid, Key.X, Key.Y)), 1e-3f);
		}
	}
	TestEqual(TEXT("every cell drawn once"), Quads, static_cast<int32>(Cells * Cells));
	TestEqual(TEXT("every corner present"), Seen.Num(), static_cast<int32>((Cells + 1) * (Cells + 1)));

	// SurfaceHeightM lies on the drawn triangles: check points inside both triangles of some cells.
	for (const FVector2f P : {FVector2f(3.3f, 1.1f), FVector2f(3.1f, 1.7f), FVector2f(45.9f, 50.2f),
			 FVector2f(45.2f, 50.9f), FVector2f(20.5f, 20.5f)})
	{
		const uint32 I = static_cast<uint32>(P.X / 2.f);
		const uint32 J = static_cast<uint32>(P.Y / 2.f);
		const float U = P.X / 2.f - I;
		const float V = P.Y / 2.f - J;
		const FVector A(0, 0, CornerSurfaceM(Grid, I, J));
		const FVector C(1, 1, CornerSurfaceM(Grid, I + 1, J + 1));
		const FVector Third = U >= V ? FVector(1, 0, CornerSurfaceM(Grid, I + 1, J)) : FVector(0, 1, CornerSurfaceM(Grid, I, J + 1));
		const FVector N = FVector::CrossProduct(C - A, Third - A);
		const float Expected = A.Z - (N.X * U + N.Y * V) / N.Z; // the plane through the triangle
		TestEqual(TEXT("surface height on the drawn triangle"), SurfaceHeightM(Grid, P.X, P.Y), Expected, 1e-4f);
	}
	TestEqual(TEXT("off the map clamps to the edge"), SurfaceHeightM(Grid, -50.f, 3.f), SurfaceHeightM(Grid, 0.f, 3.f));

	// The cached heights the map view answers soldiers from give exactly the same surface.
	const FSurfaceHeights Cached = FSurfaceHeights::Build(Grid);
	TestEqual(TEXT("one height per corner"), Cached.Corners.Num(), static_cast<int32>((Cells + 1) * (Cells + 1)));
	for (const FVector2f P : {FVector2f(3.3f, 1.1f), FVector2f(3.1f, 1.7f), FVector2f(45.9f, 50.2f), FVector2f(-9.f, 200.f),
			 FVector2f(127.9f, 0.1f), FVector2f(60.5f, 30.25f)})
	{
		TestEqual(TEXT("cached surface = surface"), Cached.At(P.X, P.Y), SurfaceHeightM(Grid, P.X, P.Y));
	}
	TestEqual(TEXT("unbuilt cache answers 0"), FSurfaceHeights().At(5.f, 5.f), 0.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionTerrainSkirtTest, "Contention.Terrain.Skirt",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionTerrainSkirtTest::RunTest(const FString&)
{
	const simcore::GameplayGrid Grid = MixedGrid();
	const FChunk Skirt = BuildSkirt(Grid);
	TestTrue(TEXT("faces up"), AllFaceUp(Skirt));
	TestEqual(TEXT("one normal per vertex"), Skirt.Normals.Num(), Skirt.Vertices.Num());
	TSet<FVector> SkirtVerts(Skirt.Vertices);
	// Every edge vertex of the map surface is also a skirt vertex: the two meet without a crack.
	int32 EdgeVerts = 0;
	for (const FChunk& C : BuildChunks(Grid, 24))
	{
		for (const FVector& V : C.Vertices)
		{
			const FVector2f P = ContentionCoords::ToSim(V);
			if (P.X <= 0.f || P.Y <= 0.f || P.X >= MapM || P.Y >= MapM)
			{
				++EdgeVerts;
				TestTrue(TEXT("map edge vertex shared with the skirt"), SkirtVerts.Contains(V));
			}
		}
	}
	TestTrue(TEXT("edge vertices checked"), EdgeVerts >= static_cast<int32>(4 * Cells));
	FBox2f Box(ForceInit);
	for (const FVector& V : Skirt.Vertices)
	{
		Box += ContentionCoords::ToSim(V);
		const FVector2f P = ContentionCoords::ToSim(V);
		TestFalse(TEXT("no skirt vertex strictly inside the map"), P.X > 0.f && P.Y > 0.f && P.X < MapM && P.Y < MapM);
	}
	TestEqual(TEXT("reaches out west"), Box.Min.X, -SkirtReachM, 1.f);
	TestEqual(TEXT("reaches out north"), Box.Max.Y, MapM + SkirtReachM, 1.f);
	// The road (x 20..22 m) runs straight out of the map: a skirt vertex south of it is still mostly road.
	for (int32 I = 0; I < Skirt.Vertices.Num(); ++I)
	{
		const FVector2f P = ContentionCoords::ToSim(Skirt.Vertices[I]);
		if (FMath::IsNearlyEqual(P.X, 21.f, 0.01f) || !FMath::IsNearlyEqual(P.Y, -128.f, 0.01f))
		{
			continue;
		}
		if (FMath::IsNearlyEqual(P.X, 22.f, 0.01f))
		{
			TestEqual(TEXT("road runs on out of the map"), static_cast<float>(Skirt.Uv0[I].X), 0.5f, 1e-4f);
		}
		if (FMath::IsNearlyEqual(P.X, 50.f, 0.01f))
		{
			TestEqual(TEXT("woods fade to open country"), Skirt.Colours[I].G, 0.f, 1e-4f);
		}
	}
	return true;
}

#endif
