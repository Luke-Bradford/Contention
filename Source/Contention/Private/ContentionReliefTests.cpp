#include "ContentionCoords.h"
#include "ContentionGroundDamage.h"
#include "ContentionMapMesh.h"
#include "ContentionRelief.h"
#include "ContentionTerrainMesh.h"
#include "Misc/AutomationTest.h"

#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Relief;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionRelief;
using simcore::TerrainClass;

namespace
{
constexpr uint32 Cells = 64; // a whole sim chunk: 128 m a side
constexpr float MapM = 128.f;

simcore::GameplayGrid OpenGrid()
{
	simcore::GameplayGrid Grid = *simcore::GameplayGrid::create(Cells, Cells);
	for (uint32 Y = 0; Y < Cells; ++Y)
	{
		for (uint32 X = 0; X < Cells; ++X)
		{
			Grid.setTerrain(X, Y, TerrainClass::Open);
			Grid.setHeight(X, Y, 0.1f * static_cast<float>(X)); // a gentle sim slope
		}
	}
	return Grid;
}

// A relief over the whole map at 0.5 m: target = 10 + x / 4 + y / 8, weight 0 within 4 m of the edge, 1 elsewhere.
FRelief MakeRelief(float InnerWeight = 1.f)
{
	FRelief R;
	R.Side = static_cast<int32>(MapM / 0.5f) + 1;
	R.SpacingM = 0.5f;
	R.Target.SetNumUninitialized(R.Side * R.Side);
	R.Weight.SetNumUninitialized(R.Side * R.Side);
	for (int32 J = 0; J < R.Side; ++J)
	{
		for (int32 I = 0; I < R.Side; ++I)
		{
			const float X = I * 0.5f;
			const float Y = J * 0.5f;
			R.Target[J * R.Side + I] = 10.f + X * 0.25f + Y * 0.125f;
			const bool bEdge = X < 4.f || Y < 4.f || X > MapM - 4.f || Y > MapM - 4.f;
			R.Weight[J * R.Side + I] = bEdge ? 0.f : InnerWeight;
		}
	}
	return R;
}

TArray<uint8> Bytes(const TArray<float>& Floats)
{
	TArray<uint8> Out;
	Out.SetNumUninitialized(Floats.Num() * sizeof(float));
	FMemory::Memcpy(Out.GetData(), Floats.GetData(), Out.Num());
	return Out;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionReliefParseTest, "Contention.Relief.Parse",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionReliefParseTest::RunTest(const FString&)
{
	FString Error;
	FRelief Out;
	// 3 x 3 samples, (target, weight) pairs.
	TArray<float> Good;
	for (int32 K = 0; K < 9; ++K)
	{
		Good.Add(static_cast<float>(K));
		Good.Add(0.5f);
	}
	TestTrue(TEXT("a good file parses"), Parse(Bytes(Good), 3, 0.5f, Out, Error));
	TestTrue(TEXT("and is valid"), Out.IsValid());
	TestEqual(TEXT("target of sample 4"), Out.Target[4], 4.f);
	TestEqual(TEXT("weight of sample 4"), Out.Weight[4], 0.5f);
	TestEqual(TEXT("extent"), Out.ExtentM(), 1.f);

	FRelief Keep = Out;
	TArray<float> Short = Good;
	Short.RemoveAt(0);
	TestFalse(TEXT("a short file is refused"), Parse(Bytes(Short), 3, 0.5f, Keep, Error));
	TestFalse(TEXT("the wrong side is refused"), Parse(Bytes(Good), 4, 0.5f, Keep, Error));
	TestFalse(TEXT("a zero spacing is refused"), Parse(Bytes(Good), 3, 0.f, Keep, Error));
	TArray<float> HighWeight = Good;
	HighWeight[1] = 1.5f;
	TestFalse(TEXT("a weight over 1 is refused"), Parse(Bytes(HighWeight), 3, 0.5f, Keep, Error));
	TArray<float> NotFinite = Good;
	NotFinite[6] = std::numeric_limits<float>::quiet_NaN();
	TestFalse(TEXT("a NaN height is refused"), Parse(Bytes(NotFinite), 3, 0.5f, Keep, Error));
	TestEqual(TEXT("a refused file leaves the target as it was"), Keep.Target[4], 4.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionReliefInfoTest, "Contention.Relief.Info",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionReliefInfoTest::RunTest(const FString&)
{
	FString Error;
	int32 Side = -1;
	float Spacing = -1.f;
	TestTrue(TEXT("the Vale grade's side and spacing pass"), CheckInfo(2049.0, 0.5, Side, Spacing, Error));
	TestEqual(TEXT("side"), Side, 2049);
	TestEqual(TEXT("spacing"), Spacing, 0.5f);
	for (const double Bad : {1e20, -1.0, 1.0, 2049.5, 8194.0, std::numeric_limits<double>::infinity(), std::numeric_limits<double>::quiet_NaN()})
	{
		Side = -1;
		TestFalse(*FString::Printf(TEXT("side %g is refused"), Bad), CheckInfo(Bad, 0.5, Side, Spacing, Error));
		TestEqual(TEXT("a refused side leaves the output alone"), Side, -1);
	}
	for (const double Bad : {0.0, -0.5, 1e9, std::numeric_limits<double>::quiet_NaN()})
	{
		TestFalse(*FString::Printf(TEXT("spacing %g is refused"), Bad), CheckInfo(2049.0, Bad, Side, Spacing, Error));
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionReliefSampleTest, "Contention.Relief.Sample",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionReliefSampleTest::RunTest(const FString&)
{
	FRelief R;
	R.Side = 2;
	R.SpacingM = 1.f;
	R.Target = {0.f, 10.f, 20.f, 40.f}; // (0,0) (1,0) / (0,1) (1,1), rows north
	R.Weight = {0.f, 0.f, 1.f, 1.f};
	float T = 0.f;
	float W = 0.f;
	R.Sample(0.f, 0.f, T, W);
	TestEqual(TEXT("corner target"), T, 0.f);
	R.Sample(1.f, 1.f, T, W);
	TestEqual(TEXT("far corner target"), T, 40.f);
	// South-east of the diagonal: the triangle (0,0) (1,0) (1,1). At (0.75, 0.25): 0 + 0.75 * 10 + 0.25 * 30 = 15.
	R.Sample(0.75f, 0.25f, T, W);
	TestEqual(TEXT("target on the south-west to north-east diagonal's lower triangle"), T, 15.f, 1e-4f);
	// North-west: the triangle (0,0) (1,1) (0,1). At (0.25, 0.75): 0 + 0.75 * 20 + 0.25 * 20 = 20.
	R.Sample(0.25f, 0.75f, T, W);
	TestEqual(TEXT("target on the upper triangle"), T, 20.f, 1e-4f);
	R.Sample(0.5f, 0.5f, T, W);
	TestEqual(TEXT("on the diagonal the two triangles agree"), T, 20.f, 1e-4f);
	R.Sample(-5.f, 7.f, T, W);
	TestEqual(TEXT("off the grid clamps to its edge"), T, 20.f, 1e-4f);
	TestEqual(TEXT("blend at weight 0 keeps the ground"), Blend(3.f, 9.f, 0.f), 3.f);
	TestEqual(TEXT("blend at weight 1 is the target"), Blend(3.f, 9.f, 1.f), 9.f);
	TestEqual(TEXT("blend at weight 0.25"), Blend(4.f, 8.f, 0.25f), 5.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionReliefSurfaceTest, "Contention.Relief.Surface",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionReliefSurfaceTest::RunTest(const FString&)
{
	const simcore::GameplayGrid Grid = OpenGrid();
	const ContentionTerrain::FSurfaceHeights Plain = ContentionTerrain::FSurfaceHeights::Build(Grid);
	TestEqual(TEXT("no relief, one step: one height per sim corner"), Plain.Corners.Num(),
		static_cast<int32>((Cells + 1) * (Cells + 1)));

	// Weight 0 everywhere: subdividing alone moves nothing.
	const FRelief Off = MakeRelief(0.f);
	const ContentionTerrain::FSurfaceHeights Zero = ContentionTerrain::FSurfaceHeights::Build(Grid, &Off, 2);
	TestEqual(TEXT("two steps: a vertex every metre"), Zero.Corners.Num(), static_cast<int32>((2 * Cells + 1) * (2 * Cells + 1)));
	TestTrue(TEXT("fits its grid"), Zero.Fits(Grid));
	for (const FVector2f P : {FVector2f(3.3f, 1.1f), FVector2f(45.9f, 50.2f), FVector2f(60.5f, 30.25f), FVector2f(127.9f, 0.1f)})
	{
		TestEqual(TEXT("weight 0 draws the sim's own surface"), Zero.At(P.X, P.Y), Plain.At(P.X, P.Y), 1e-4f);
	}

	// Weight 1 inside: the target, exactly, at the vertices; between them the same diagonal as the mesh.
	const FRelief On = MakeRelief(1.f);
	const ContentionTerrain::FSurfaceHeights Full = ContentionTerrain::FSurfaceHeights::Build(Grid, &On, 2);
	for (const FVector2f P : {FVector2f(30.f, 40.f), FVector2f(64.f, 64.f), FVector2f(100.f, 20.f), FVector2f(30.5f, 40.5f)})
	{
		float T = 0.f;
		float W = 0.f;
		On.Sample(P.X, P.Y, T, W);
		TestEqual(TEXT("full weight draws the target"), Full.At(P.X, P.Y), T, 1e-3f);
	}
	// The map's edge keeps the sim surface (weight 0 there), so the skirt around the map still meets it.
	TestEqual(TEXT("edge vertex is the sim corner"), Full.At(0.f, 0.f), Plain.At(0.f, 0.f), 1e-4f);
	TestEqual(TEXT("far edge vertex is the sim corner"), Full.At(MapM, 64.f), Plain.At(MapM, 64.f), 1e-4f);

	// An invalid relief and an unbuilt cache are ignored, not read.
	const FRelief Empty;
	const ContentionTerrain::FSurfaceHeights Ignored = ContentionTerrain::FSurfaceHeights::Build(Grid, &Empty, 1);
	TestEqual(TEXT("an empty relief changes nothing"), Ignored.At(30.f, 40.f), Plain.At(30.f, 40.f));
	TestEqual(TEXT("an unbuilt cache answers 0"), ContentionTerrain::FSurfaceHeights().At(5.f, 5.f), 0.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionReliefChunksTest, "Contention.Relief.Chunks",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionReliefChunksTest::RunTest(const FString&)
{
	const simcore::GameplayGrid Grid = OpenGrid();
	const FRelief On = MakeRelief(1.f);
	const ContentionTerrain::FSurfaceHeights Surface = ContentionTerrain::FSurfaceHeights::Build(Grid, &On, 2);
	const TArray<ContentionTerrain::FChunk> Chunks = ContentionTerrain::BuildChunks(Grid, 32, nullptr, &Surface);
	TestEqual(TEXT("64 cells in chunks of 32: 2 x 2"), Chunks.Num(), 4);
	int32 Quads = 0;
	int32 Checked = 0;
	for (const ContentionTerrain::FChunk& C : Chunks)
	{
		Quads += C.Triangles.Num() / 6;
		TestEqual(TEXT("33 sim cells' worth of vertices: 65 x 65"), C.Vertices.Num(), 65 * 65);
		TestEqual(TEXT("one colour per vertex"), C.Colours.Num(), C.Vertices.Num());
		for (int32 T = 0; T + 2 < C.Triangles.Num(); T += 3)
		{
			const FVector A = C.Vertices[C.Triangles[T]];
			const FVector B = C.Vertices[C.Triangles[T + 1]];
			const FVector D = C.Vertices[C.Triangles[T + 2]];
			if (FVector::CrossProduct(D - A, B - A).Z <= 0.0)
			{
				AddError(TEXT("a triangle faces down"));
				break;
			}
		}
		for (int32 K = 0; K < C.Vertices.Num(); K += 97)
		{
			const FVector2f P = ContentionCoords::ToSim(C.Vertices[K]);
			const float Expect = Surface.At(P.X, P.Y) * ContentionCoords::CmPerMetre + ContentionMapMesh::GroundLiftCm;
			TestEqual(TEXT("a vertex lies on the one height function"), static_cast<float>(C.Vertices[K].Z), Expect, 0.5f);
			float Sum = 0.f;
			Sum += C.Colours[K].R + C.Colours[K].G + C.Colours[K].B + C.Colours[K].A + C.Uv0[K].X + C.Uv0[K].Y + C.Uv1[K].X;
			TestTrue(TEXT("terrain shares stay within 0..1 after blending (Open is the rest)"), Sum >= 0.f && Sum <= 1.001f);
			++Checked;
		}
	}
	TestEqual(TEXT("quads: a metre apart over 128 m"), Quads, 128 * 128);
	TestTrue(TEXT("vertices checked"), Checked > 100);

	// Neighbouring chunks share their edge vertices exactly (no cracks).
	TMap<FIntPoint, FVector> Seen;
	for (const ContentionTerrain::FChunk& C : Chunks)
	{
		for (const FVector& V : C.Vertices)
		{
			const FVector2f P = ContentionCoords::ToSim(V);
			const FIntPoint Key(FMath::RoundToInt32(P.X * 2.f), FMath::RoundToInt32(P.Y * 2.f));
			if (const FVector* Prev = Seen.Find(Key))
			{
				TestTrue(TEXT("shared vertex agrees"), Prev->Equals(V, 0.01));
			}
			else
			{
				Seen.Add(Key, V);
			}
		}
	}
	TestEqual(TEXT("129 x 129 distinct vertices"), Seen.Num(), 129 * 129);

	// The skirt still meets the map edge: its edge vertices are map corners, which keep the sim height.
	const ContentionTerrain::FChunk Skirt = ContentionTerrain::BuildSkirt(Grid);
	TSet<FVector> SkirtVerts(Skirt.Vertices);
	int32 EdgeCorners = 0;
	for (const ContentionTerrain::FChunk& C : Chunks)
	{
		for (const FVector& V : C.Vertices)
		{
			const FVector2f P = ContentionCoords::ToSim(V);
			const bool bCorner = FMath::Fmod(P.X, 2.f) < 1e-3f && FMath::Fmod(P.Y, 2.f) < 1e-3f;
			if (bCorner && (P.X <= 0.f || P.Y <= 0.f || P.X >= MapM || P.Y >= MapM))
			{
				++EdgeCorners;
				TestTrue(TEXT("map edge corner shared with the skirt"), SkirtVerts.Contains(V));
			}
		}
	}
	TestTrue(TEXT("edge corners checked"), EdgeCorners >= static_cast<int32>(4 * Cells));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionReliefHolesTest, "Contention.Relief.Holes",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionReliefHolesTest::RunTest(const FString&)
{
	using namespace ContentionGroundDamage;
	// A 16 x 16 cell patch drawn at two steps: 32 x 32 quads. Tile (1, 0) covers sim cells 8..15 across, 0..7 up
	// (TileCells = 8), so 16 x 16 quads of the 32 x 32.
	TArray<int32> All;
	for (int32 Q = 0; Q < 32 * 32; ++Q)
	{
		for (int32 K = 0; K < 6; ++K)
		{
			All.Add(Q * 6 + K);
		}
	}
	const TArray<int32> Cut = TrianglesWithHoles(All, 0, 0, 32, 32, [](int32 TX, int32 TY) { return TX == 1 && TY == 0; }, 2);
	TestEqual(TEXT("a tile removes its 16 x 16 quads"), Cut.Num(), (32 * 32 - 16 * 16) * 6);
	const int32 FirstQuadInTile = 16; // fine quad (16, 0) is the tile's south-west corner
	TestFalse(TEXT("its first quad is gone"), Cut.Contains(FirstQuadInTile * 6));
	TestTrue(TEXT("the quad before it stays"), Cut.Contains((FirstQuadInTile - 1) * 6));
	const TArray<int32> Plain = TrianglesWithHoles(All, 0, 0, 16, 16, [](int32 TX, int32 TY) { return TX == 1 && TY == 0; });
	TestEqual(TEXT("one step keeps the earlier meaning: 8 x 8 quads removed"), Plain.Num(), (16 * 16 - 8 * 8) * 6);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
