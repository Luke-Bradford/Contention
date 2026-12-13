#include "ContentionMapMesh.h"
#include "ContentionOverlay.h"
#include "ContentionProps.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/map.h"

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

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPropsNoRoadTest, "Contention.Map.Props.NoRoad",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPropsNoRoadTest::RunTest(const FString&)
{
	// props.md 8 / #275: a bulky prop never reaches a road cell. Over map 01, every drawn prop's footprint, as
	// ContentionMapViewProps.cpp places it (Fit for polygon props, FenceSegments for fences), is checked against every
	// road and track cell. Polygon props are checked with mesh sizes from tiny to far larger than the box: Fit shrinks the
	// mesh to the box plus OverhangM, so the worst case is the clamped one whatever the real mesh measures.
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	const simcore::MapLoadResult Map = simcore::loadMapFile(
		TCHAR_TO_UTF8(*FPaths::Combine(DataDir, TEXT("maps"), TEXT("greybox_01"), TEXT("map.json"))), Data.tables.terrain);
	if (!TestTrue(TEXT("data and map load"), Data.ok() && Map.ok()))
	{
		return false;
	}
	const simcore::GameplayGrid& Grid = Map.map->grid;
	const int32 W = static_cast<int32>(Grid.width()), H = static_cast<int32>(Grid.height());
	// Does the rectangle [Lo, Hi] (sim metres) overlap the inside of any road or track cell? Shrunk by 1 mm so touching
	// an edge is not overlapping.
	auto HitsRoad = [&](FVector2f Lo, FVector2f Hi, FIntPoint& Where) {
		constexpr float Eps = 1e-3f;
		for (int32 Y = FMath::Max(0, FMath::FloorToInt(Lo.Y / 2.f)); Y <= FMath::Min(H - 1, FMath::FloorToInt(Hi.Y / 2.f)); ++Y)
		{
			for (int32 X = FMath::Max(0, FMath::FloorToInt(Lo.X / 2.f)); X <= FMath::Min(W - 1, FMath::FloorToInt(Hi.X / 2.f)); ++X)
			{
				const simcore::TerrainClass T = Grid.terrainAt(static_cast<uint32>(X), static_cast<uint32>(Y));
				if ((T == simcore::TerrainClass::Road || T == simcore::TerrainClass::Track)
					&& Lo.X < 2.f * (X + 1) - Eps && Hi.X > 2.f * X + Eps && Lo.Y < 2.f * (Y + 1) - Eps && Hi.Y > 2.f * Y + Eps)
				{
					Where = FIntPoint(X, Y);
					return true;
				}
			}
		}
		return false;
	};
	static const FVector2f MeshSizes[] = {{0.5f, 0.5f}, {1.f, 2.f}, {4.2f, 1.8f}, {12.f, 6.f}, {3.f, 40.f}, {60.f, 60.f}};
	int32 Props = 0, Fences = 0;
	for (const simcore::MapProp& Prop : Map.map->props)
	{
		TArray<FIntPoint> Cells;
		for (const simcore::CellXY& C : Prop.cells)
		{
			Cells.Emplace(static_cast<int32>(C.x), static_cast<int32>(C.y));
		}
		if (Cells.IsEmpty() || !IsProp(Prop.type))
		{
			continue;
		}
		const FString Id = UTF8_TO_TCHAR(Prop.id.c_str());
		FIntPoint Where;
		if (Prop.type == simcore::Feature::Fence)
		{
			++Fences;
			for (const FSegment& S : FenceSegments(Cells))
			{
				TestFalse(*FString::Printf(TEXT("fence %s panel clear of roads"), *Id),
					HitsRoad(S.From.ComponentMin(S.To), S.From.ComponentMax(S.To), Where));
			}
			continue;
		}
		++Props;
		const FBox2f Box = CellBox(Cells);
		for (const FVector2f& Mesh : MeshSizes)
		{
			for (uint32 Hash = 0; Hash < 4; ++Hash)
			{
				const FPlacement P = Fit(Box, Mesh, Hash);
				const bool bQuarter = FMath::IsNearlyEqual(FMath::Fmod(P.YawDeg, 180.f), 90.f);
				const FVector2f Half = (bQuarter ? FVector2f(Mesh.Y, Mesh.X) : Mesh) * (0.5f * P.Scale);
				TestFalse(*FString::Printf(TEXT("prop %s (mesh %.1f x %.1f, hash %u) clear of roads"), *Id, Mesh.X, Mesh.Y, Hash),
					HitsRoad(P.CentreM - Half, P.CentreM + Half, Where));
			}
		}
	}
	TestTrue(TEXT("map 01 has polygon props to check"), Props > 0);
	TestTrue(TEXT("map 01 has fences to check"), Fences > 0);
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

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPropsStateTest, "Contention.Map.Props.State",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPropsStateTest::RunTest(const FString&)
{
	TestEqual(TEXT("burnt hides"), StateLook(TEXT("burnt"), false, 1.f), EStateLook::Hide);
	TestEqual(TEXT("a gone state hides"), StateLook(TEXT("whatever"), true, 1.f), EStateLook::Hide);
	TestEqual(TEXT("flipped flips"), StateLook(TEXT("flipped"), false, 1.f), EStateLook::Flip);
	TestEqual(TEXT("a low row squashes"), StateLook(TEXT("flattened"), false, 0.2f), EStateLook::Squash);
	TestEqual(TEXT("an unchanged row stands"), StateLook(TEXT("holed"), false, 1.f), EStateLook::Stand);

	// A 4 m x 2 m x 1.5 m prop whose mesh middle is (0, 0, 75) cm, drawn at (1000, 0, 0) cm, unrotated, scale 1.
	const FBoxSphereBounds Bounds(FVector(0, 0, 75), FVector(200, 100, 75), 250);
	const FTransform Base(FQuat::Identity, FVector(1000, 0, 0), FVector::OneVector);
	const FTransform Squashed = StateTransform(Base, EStateLook::Squash, 0.4f, Bounds);
	TestTrue(TEXT("squash keeps the foot"), Squashed.GetTranslation().Equals(Base.GetTranslation()));
	TestTrue(TEXT("squash lowers the height"), FMath::IsNearlyEqual(Squashed.GetScale3D().Z, 0.4f));
	TestTrue(TEXT("squash spreads a little"), Squashed.GetScale3D().X > 1.f && Squashed.GetScale3D().X < 1.2f);
	const FTransform Flipped = StateTransform(Base, EStateLook::Flip, 1.f, Bounds);
	// The middle of the mesh (z 75) stays at the same world point: on its back, as high as it stood.
	TestTrue(TEXT("flip keeps the middle"),
		Flipped.TransformPosition(Bounds.Origin).Equals(Base.TransformPosition(Bounds.Origin), 0.01));
	TestTrue(TEXT("flip puts the roof down"), Flipped.TransformPosition(FVector(0, 0, 150)).Z < 1.f);
	TestTrue(TEXT("hide scales to nothing"), StateTransform(Base, EStateLook::Hide, 1.f, Bounds).GetScale3D().X < 0.01f);
	return true;
}

#endif
