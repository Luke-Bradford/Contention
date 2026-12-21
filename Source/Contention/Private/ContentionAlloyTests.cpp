#include "ContentionAlloy.h"
#include "ContentionCoords.h"
#include "ContentionGroundDamage.h"
#include "ContentionMapMesh.h"
#include "ContentionTerrainMesh.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Alloy;Quit" -unattended -nullrhi
// -nosplash -log

using namespace ContentionAlloy;

namespace
{
// A profile of FileBytes with every offset 0 and no paint, then the given nodes' offsets (mm) and paint.
struct FNode
{
	int32 I, J, Mm;
	uint8 Apron = 0, Crown = 0, Lip = 0;
};
TArray<uint8> Profile(std::initializer_list<FNode> Nodes)
{
	TArray<uint8> Raw;
	Raw.SetNumZeroed(FileBytes);
	for (int32 K = 0; K < FileBytes; K += BytesPerNode)
	{
		Raw[K] = 128;
	}
	for (const FNode& N : Nodes)
	{
		const int32 K = (N.J * NodesX + N.I) * BytesPerNode;
		Raw[K] = static_cast<uint8>(128 + N.Mm);
		Raw[K + 1] = N.Apron;
		Raw[K + 2] = N.Crown;
		Raw[K + 3] = N.Lip;
	}
	return Raw;
}

float NodeX(int32 I) { return static_cast<float>(WestM) + static_cast<float>(I) / Rate; }
float NodeY(int32 J) { return static_cast<float>(SouthM) + static_cast<float>(J) / Rate; }

simcore::GameplayGrid SlopeGrid(uint32 Side)
{
	simcore::GameplayGrid Grid = *simcore::GameplayGrid::create(Side, Side);
	for (uint32 Y = 0; Y < Side; ++Y)
	{
		for (uint32 X = 0; X < Side; ++X)
		{
			Grid.setTerrain(X, Y, simcore::TerrainClass::Open);
			Grid.setHeight(X, Y, static_cast<float>(X) * 0.05f + static_cast<float>(Y) * 0.02f);
		}
	}
	return Grid;
}

float LiftedCm(float HeightM) { return HeightM * ContentionCoords::CmPerMetre + ContentionMapMesh::GroundLiftCm; }
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionAlloyLatticeTest, "Contention.Alloy.Lattice",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionAlloyLatticeTest::RunTest(const FString&)
{
	TestEqual(TEXT("Codex's lane.bin size"), FileBytes, 1208900);
	FLandform L;
	FString Error;
	TArray<uint8> Short;
	Short.SetNumZeroed(FileBytes - 4);
	TestFalse(TEXT("a file of another size is refused"), L.Load(MoveTemp(Short), Error));
	TestFalse(TEXT("and leaves no profile"), L.IsValid());
	TestEqual(TEXT("nothing offset then"), L.OffsetM(NodeX(10), NodeY(10)), 0.f);

	TestTrue(TEXT("a file of FileBytes loads"), L.Load(Profile({{10, 10, 40}, {300, 200, -105}}), Error));
	TestEqual(TEXT("a node's offset"), L.NodeMm(10, 10), 40);
	TestEqual(TEXT("the deepest Codex's profile holds"), L.NodeMm(300, 200), -105);
	TestEqual(TEXT("off the lattice is 0"), L.NodeMm(-1, 10) + L.NodeMm(NodesX, 0) + L.NodeMm(0, NodesY), 0);
	TestEqual(TEXT("on a node exactly its value"), L.OffsetM(NodeX(10), NodeY(10)), 0.040f, 1e-6f);
	// alloy_grade.Grade.height: (1 - max(u, v)) n(i, j) + min(u, v) n(i + 1, j + 1) + |u - v| far, far = n(i + 1, j) if u > v else
	// n(i, j + 1). From node (10, 10) east by half a node: u .5, v 0: half of it.
	TestEqual(TEXT("half a node east is half of it"), L.OffsetM(NodeX(10) + 0.0625f, NodeY(10)), 0.020f, 1e-5f);
	TestEqual(TEXT("u .25, v .75 (the north-west triangle): a quarter"), L.OffsetM(NodeX(10) + 0.03125f, NodeY(10) + 0.09375f), 0.010f, 1e-5f);
	// From node (9, 9) the point (9.5, 9.5) is on the diagonal toward (10, 10): half of it, whichever side.
	TestEqual(TEXT("on the diagonal to it: half"), L.OffsetM(NodeX(9) + 0.0625f, NodeY(9) + 0.0625f), 0.020f, 1e-5f);
	// From (9, 9), u .75 v .25 (south-east triangle): far is node (10, 9) = 0, the diagonal end (10, 10) weighs min = .25.
	TestEqual(TEXT("the south-east triangle weighs the far corner"), L.OffsetM(NodeX(9) + 0.09375f, NodeY(9) + 0.03125f), 0.010f, 1e-5f);
	TestEqual(TEXT("west of the lattice is 0"), L.OffsetM(static_cast<float>(WestM) - 0.01f, NodeY(10)), 0.f);
	TestEqual(TEXT("north of it is 0"), L.OffsetM(NodeX(10), static_cast<float>(NorthM) + 0.01f), 0.f);
	TestEqual(TEXT("two nodes offset"), L.NonZeroNodes(), 2);
	TestTrue(TEXT("their box"), L.Bounds().Min.Equals(FVector2f(NodeX(10), NodeY(10))) && L.Bounds().Max.Equals(FVector2f(NodeX(300), NodeY(200))));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionAlloyTilesTest, "Contention.Alloy.Tiles",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionAlloyTilesTest::RunTest(const FString&)
{
	// Ground tiles are 16 m (ContentionGroundDamage: 8 cells of 2 m). Node (120, 64) is (336, 768): a corner of four tiles.
	TestEqual(TEXT("node 120 is easting 336"), NodeX(120), 336.f);
	TestEqual(TEXT("node 64 is northing 768"), NodeY(64), 768.f);
	FLandform L;
	FString Error;
	TestTrue(TEXT("loads"), L.Load(Profile({{120, 64, 5}}), Error));
	const TArray<FIntPoint> Want = {FIntPoint(20, 47), FIntPoint(21, 47), FIntPoint(20, 48), FIntPoint(21, 48)};
	TestTrue(TEXT("a node on a corner: all four tiles"), L.Tiles() == Want);
	TestTrue(TEXT("Load lists the battle's 16 m tiles"), L.HasTile(20, 47) && L.HasTile(21, 48) && !L.HasTile(22, 48));

	TestTrue(TEXT("loads"), L.Load(Profile({{120, 70, 5}}), Error));
	const TArray<FIntPoint> Edge = {FIntPoint(20, 48), FIntPoint(21, 48)};
	TestTrue(TEXT("a node on an edge: both tiles"), L.Tiles() == Edge);

	TestTrue(TEXT("loads"), L.Load(Profile({{121, 70, 5}, {122, 71, -3}}), Error));
	const TArray<FIntPoint> Inside = {FIntPoint(21, 48)};
	TestTrue(TEXT("nodes inside one tile: that tile"), L.Tiles() == Inside);

	// Paint alone draws no landform: it is the material's.
	TestTrue(TEXT("loads"), L.Load(Profile({{200, 100, 0, 255, 255, 255}}), Error));
	TestEqual(TEXT("no offset, no tile"), L.Tiles().Num(), 0);
	TestFalse(TEXT("and no box"), static_cast<bool>(L.Bounds().bIsValid));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionAlloyStitchTest, "Contention.Alloy.Stitch",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionAlloyStitchTest::RunTest(const FString&)
{
	using namespace ContentionGroundDamage;
	// A grid that holds the lane (northing 808 is cell 404): 416 cells, a multiple of the sim's chunk.
	const simcore::GameplayGrid Grid = SlopeGrid(416);
	const ContentionTerrain::FSurfaceHeights Surface = ContentionTerrain::FSurfaceHeights::Build(Grid, nullptr, 2); // Vale's 1 m mesh
	FOffsets Field;
	Field.Reset(416, 416);
	// A bump inside tile (21, 48): eastings 336..352, northings 768..784 are nodes 120..248 and 64..192.
	FLandform L;
	FString Error;
	TestTrue(TEXT("loads"), L.Load(Profile({{184, 128, 60}, {185, 128, 30}, {200, 150, -80}}), Error));
	const TArray<FIntPoint> One = {FIntPoint(21, 48)};
	TestTrue(TEXT("one tile"), L.Tiles() == One);
	const auto Extra = [&L](float X, float Y) { return L.OffsetM(X, Y); };
	for (const int32 Steps : {StepsFine, StepsCoarse})
	{
		const ContentionTerrain::FChunk A = BuildTile(Grid, Surface, nullptr, Field, 21, 48, Steps, Extra);
		const int32 N = TileCells * Steps + 1;
		TestEqual(*FString::Printf(TEXT("%d steps: a vertex every %.3f m"), Steps, 2.f / Steps), A.Vertices.Num(), N * N);
		// Node (184, 128) is (344, 776): tile column (344 - 336) / step, row (776 - 768) / step.
		const float StepM = 2.f / Steps;
		const int32 Col = FMath::RoundToInt32(8.f / StepM);
		TestEqual(*FString::Printf(TEXT("%d steps: the node's vertex is the 1 m surface plus its offset"), Steps),
			static_cast<float>(A.Vertices[Col * N + Col].Z), LiftedCm(Surface.At(344.f, 776.f) + 0.060f), 0.01f);
		// Both sides of each stitch: every edge vertex of the trial tile is the 1 m surface (the offset is 0 there), so the plain
		// tiles and coarse chunks beside it meet it on the same line.
		float Worst = 0.f;
		for (int32 K = 0; K < N; ++K)
		{
			const float T = static_cast<float>(K) * StepM;
			const struct { int32 Index; float X, Y; } Edges[4] = {{K, 336.f + T, 768.f}, {(N - 1) * N + K, 336.f + T, 784.f},
				{K * N, 336.f, 768.f + T}, {K * N + N - 1, 352.f, 768.f + T}};
			for (const auto& E : Edges)
			{
				Worst = FMath::Max(Worst, static_cast<float>(FMath::Abs(A.Vertices[E.Index].Z - LiftedCm(Surface.At(E.X, E.Y)))));
			}
		}
		TestEqual(*FString::Printf(TEXT("%d steps: every edge vertex is on the 1 m surface"), Steps), Worst, 0.f, 0.01f);
		// And the plain neighbour east (a crater's 25 cm tile, or the chunk) has the same heights where their vertices meet.
		const ContentionTerrain::FChunk B = BuildTile(Grid, Surface, nullptr, Field, 22, 48);
		const int32 NB = TileCells * StepsPerCell + 1;
		const int32 Ratio = (N - 1) / (NB - 1);
		float Gap = 0.f;
		for (int32 K = 0; K < NB; ++K)
		{
			Gap = FMath::Max(Gap, static_cast<float>(FMath::Abs(A.Vertices[K * Ratio * N + N - 1].Z - B.Vertices[K * NB].Z)));
		}
		TestEqual(*FString::Printf(TEXT("%d steps: the trial tile meets a plain one without a crack"), Steps), Gap, 0.f, 0.01f);
	}
	// Without the extra offset the trial's overload is the plain tile.
	const ContentionTerrain::FChunk Plain = BuildTile(Grid, Surface, nullptr, Field, 21, 48);
	const ContentionTerrain::FChunk Zero = BuildTile(Grid, Surface, nullptr, Field, 21, 48, StepsPerCell, [](float, float) { return 0.f; });
	TestTrue(TEXT("a zero offset draws the plain tile"), Plain.Vertices == Zero.Vertices && Plain.Normals == Zero.Normals);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionAlloyStripTest, "Contention.Alloy.Strip",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionAlloyStripTest::RunTest(const FString&)
{
	FLandform L;
	FString Error;
	TestTrue(TEXT("loads"), L.Load(Profile({{0, 0, 0, 10, 20, 30}, {784, 384, -7, 200, 100, 50}}), Error));
	const TArray<FColor> Texels = L.StripTexels();
	TestEqual(TEXT("one level of 1024 x 512"), Texels.Num(), TextureX * TextureY);
	TestTrue(TEXT("node (0, 0): apron, crown, lip, offset byte"), Texels[0] == FColor(10, 20, 30, 128));
	TestTrue(TEXT("the last node, row 384 (rows run north)"), Texels[384 * TextureX + 784] == FColor(200, 100, 50, 121));
	TestTrue(TEXT("past the lattice: nothing"), Texels[384 * TextureX + 785] == FColor(0, 0, 0, 0) && Texels[385 * TextureX] == FColor(0, 0, 0, 0));
	// The material: uv = (simXY - Area.xy) * (Area.z, Area.w); texel i's centre is at (i + .5) / 1024.
	const FLinearColor Area = StripArea();
	const auto U = [&Area](float X) { return (X - Area.R) * Area.B; };
	const auto V = [&Area](float Y) { return (Y - Area.G) * Area.A; };
	TestEqual(TEXT("node 0's easting at texel 0's centre"), U(NodeX(0)), 0.5f / TextureX, 1e-6f);
	TestEqual(TEXT("node 784's easting at texel 784's centre"), U(NodeX(784)), 784.5f / TextureX, 1e-6f);
	TestEqual(TEXT("node 384's northing at texel row 384's centre"), V(NodeY(384)), 384.5f / TextureY, 1e-6f);

	const TArray<TArray<FColor>> Mips = StripMips(Texels);
	TestEqual(TEXT("a full chain"), Mips.Num(), TextureMips);
	TestEqual(TEXT("level 1 is 512 x 256"), Mips[1].Num(), 512 * 256);
	TestEqual(TEXT("the last is 1 x 1"), Mips.Last().Num(), 1);
	TestTrue(TEXT("a 2 x 2 box, rounded"), Mips[1][0] == FColor(3, 5, 8, 128)); // R (10 + 0 + 0 + 0 + 2) / 4; every node's A is 128
	TestEqual(TEXT("a level of the wrong size makes nothing"), StripMips(TArray<FColor>()).Num(), 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionAlloyGateTest, "Contention.Alloy.Gate",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionAlloyGateTest::RunTest(const FString&)
{
	const FBox2f Strip(FVector2f(321.f, 762.f), FVector2f(419.f, 802.f));
	const float GroundCm = 5000.f;
	// Straight above the strip at 40 m: 40 m; 150 m up and 30 m south of it: hypot(30, 150).
	TestEqual(TEXT("over it"), CameraDistanceM(Strip, GroundCm, ContentionCoords::ToWorld(370.f, 780.f, GroundCm + 4000.f)), 40.f, 0.01f);
	TestEqual(TEXT("off to the south and up"), CameraDistanceM(Strip, GroundCm, ContentionCoords::ToWorld(370.f, 732.f, GroundCm + 15000.f)),
		FMath::Sqrt(30.f * 30.f + 150.f * 150.f), 0.01f);
	TestTrue(TEXT("no strip: never near"), CameraDistanceM(FBox2f(ForceInit), GroundCm, FVector::ZeroVector) > 1e6f);
	TestTrue(TEXT("comes in at the distance"), WantFine(false, NearDefaultM, NearDefaultM));
	TestFalse(TEXT("not beyond it"), WantFine(false, NearDefaultM + 1.f, NearDefaultM));
	TestTrue(TEXT("once in, stays in a little farther"), WantFine(true, NearDefaultM + HysteresisM - 1.f, NearDefaultM));
	TestFalse(TEXT("and goes out past that"), WantFine(true, NearDefaultM + HysteresisM + 1.f, NearDefaultM));
	TestTrue(TEXT("the reach holds the strip"), FBox2f(FVector2f(ReachWestM, ReachSouthM), FVector2f(ReachEastM, ReachNorthM)).IsInside(Strip));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionAlloyDeliveryTest, "Contention.Alloy.Delivery",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionAlloyDeliveryTest::RunTest(const FString&)
{
	// The baked profile, where this machine has it (Content is Perforce; tools/unreal/setup_vale_alloy.py writes it).
	TArray<uint8> Raw;
	if (!FFileHelper::LoadFileToArray(Raw, *(FPaths::ProjectContentDir() / ContentFile), FILEREAD_Silent))
	{
		AddInfo(TEXT("no Content/Environment/Vale/alloy_lane.bin on this machine: the delivery's checks are skipped"));
		return true;
	}
	FLandform L;
	FString Error;
	TestTrue(*FString::Printf(TEXT("the baked profile loads (%s)"), *Error), L.Load(MoveTemp(Raw), Error));
	TestTrue(TEXT("it offsets the ground"), L.NonZeroNodes() > 0 && L.Tiles().Num() > 0);
	// Closure: on every edge a listed tile shares with a tile not listed, every node is 0, so the strip meets the 1 m mesh exactly.
	int32 Bad = 0, Checked = 0;
	const float TileM = ContentionGroundDamage::TileCells * static_cast<float>(simcore::kCellSizeM);
	for (const FIntPoint& T : L.Tiles())
	{
		const FIntPoint Side[4] = {FIntPoint(-1, 0), FIntPoint(1, 0), FIntPoint(0, -1), FIntPoint(0, 1)};
		for (const FIntPoint& D : Side)
		{
			if (L.HasTile(T.X + D.X, T.Y + D.Y))
			{
				continue;
			}
			for (int32 K = 0; K <= ContentionGroundDamage::TileCells * 2 * Rate; ++K)
			{
				const float Along = static_cast<float>(K) / Rate;
				const float X = D.X != 0 ? (T.X + (D.X > 0 ? 1 : 0)) * TileM : T.X * TileM + Along;
				const float Y = D.Y != 0 ? (T.Y + (D.Y > 0 ? 1 : 0)) * TileM : T.Y * TileM + Along;
				++Checked;
				Bad += FMath::Abs(L.OffsetM(X, Y)) > 0.f ? 1 : 0;
			}
		}
	}
	TestTrue(TEXT("edges toward the 1 m mesh were checked"), Checked > 0);
	TestEqual(TEXT("and none of their nodes is offset"), Bad, 0);
	// Every node, not a sample: the pinned profile reaches both ends of Codex's clip, tools/art/court/alloy_lane.py
	// `z = np.clip(z, -.105, .105) * fade`.
	int32 LowMm = 0, HighMm = 0;
	for (int32 J = 0; J < NodesY; ++J)
	{
		for (int32 I = 0; I < NodesX; ++I)
		{
			LowMm = FMath::Min(LowMm, L.NodeMm(I, J));
			HighMm = FMath::Max(HighMm, L.NodeMm(I, J));
		}
	}
	TestEqual(TEXT("its lowest node is -105 mm"), LowMm, -105);
	TestEqual(TEXT("its highest node is +105 mm"), HighMm, 105);
	return true;
}

#endif
