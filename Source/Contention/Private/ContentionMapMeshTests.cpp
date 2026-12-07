#include "Algo/Reverse.h"
#include "ContentionCoords.h"
#include "ContentionMapMesh.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Map;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionMapMesh;

namespace
{
simcore::GameplayGrid FlatGrid(uint32 Cells, simcore::TerrainClass Class)
{
	simcore::GameplayGrid Grid = *simcore::GameplayGrid::create(Cells, Cells);
	for (uint32 Y = 0; Y < Cells; ++Y)
	{
		for (uint32 X = 0; X < Cells; ++X)
		{
			Grid.setTerrain(X, Y, Class);
		}
	}
	return Grid;
}

// Ground area per terrain class seen from above (m^2): that class's cell count x 4 m^2, slopes or not.
double SectionAreaM2(const FSection& S)
{
	double Sum = 0.0;
	for (int32 T = 0; T + 2 < S.Triangles.Num(); T += 3)
	{
		const FVector A = S.Vertices[S.Triangles[T]];
		const FVector B = S.Vertices[S.Triangles[T + 1]];
		const FVector C = S.Vertices[S.Triangles[T + 2]];
		Sum += FMath::Abs(FVector::CrossProduct(B - A, C - A).Z) * 0.5 / 10000.0;
	}
	return Sum;
}

// Every triangle's front face (Unreal: (C - A) x (B - A)) points up.
bool AllFaceUp(const FSection& S)
{
	for (int32 T = 0; T + 2 < S.Triangles.Num(); T += 3)
	{
		const FVector A = S.Vertices[S.Triangles[T]];
		const FVector B = S.Vertices[S.Triangles[T + 1]];
		const FVector C = S.Vertices[S.Triangles[T + 2]];
		if (FVector::CrossProduct(C - A, B - A).Z <= 0.0)
		{
			return false;
		}
	}
	return true;
}

// Even-odd point in polygon (sim metres).
bool Inside(TConstArrayView<FVector2f> Poly, FVector2f P)
{
	bool bIn = false;
	for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
	{
		if ((Poly[I].Y > P.Y) != (Poly[J].Y > P.Y)
			&& P.X < (Poly[J].X - Poly[I].X) * (P.Y - Poly[I].Y) / (Poly[J].Y - Poly[I].Y) + Poly[I].X)
		{
			bIn = !bIn;
		}
	}
	return bIn;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCoordsTest, "Contention.Map.Coords",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCoordsTest::RunTest(const FString&)
{
	using namespace ContentionCoords;
	const FVector North = ToWorld(0.f, 10.f);
	const FVector East = ToWorld(10.f, 0.f);
	TestEqual(TEXT("east is +X"), East, FVector(1000.0, 0.0, 0.0));
	TestEqual(TEXT("north is -Y"), North, FVector(0.0, -1000.0, 0.0));
	// Seen from above with north up, east must be on the right: Unreal's right of a camera facing North.
	const FVector RightOfNorth = FRotator(0.f, YawOf(0.f, 1.f), 0.f).RotateVector(FVector::RightVector);
	TestTrue(TEXT("east is to the right when facing north (not mirrored)"), RightOfNorth.Equals(FVector(1, 0, 0), 1e-4));
	TestTrue(TEXT("yaw of north faces -Y"), FRotator(0.f, YawOf(0.f, 1.f), 0.f).Vector().Equals(FVector(0, -1, 0), 1e-4));
	TestTrue(TEXT("yaw of east faces +X"), FRotator(0.f, YawOf(1.f, 0.f), 0.f).Vector().Equals(FVector(1, 0, 0), 1e-4));
	for (const FVector2f P : {FVector2f(0.f, 0.f), FVector2f(512.25f, 1023.5f), FVector2f(-3.f, 7.75f)})
	{
		TestEqual(TEXT("round trip sim -> world -> sim"), ToSim(ToWorld(P, 123.0)), P);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionMapGroundMergeTest, "Contention.Map.GroundMerge",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionMapGroundMergeTest::RunTest(const FString&)
{
	using simcore::TerrainClass;
	{
		const FGround G = BuildGround(FlatGrid(32, TerrainClass::Field));
		TestEqual(TEXT("one flat class merges to one quad"), G.Quads, 1);
		TestEqual(TEXT("in the field section"), G.Sections[static_cast<int32>(TerrainClass::Field)].Triangles.Num(), 6);
		TestEqual(TEXT("area"), SectionAreaM2(G.Sections[static_cast<int32>(TerrainClass::Field)]), 64.0 * 64.0, 1e-3);
	}
	{
		// A road across row 10 and one water cell: every cell drawn exactly once, in its own class.
		simcore::GameplayGrid Grid = FlatGrid(32, TerrainClass::Open);
		for (uint32 X = 0; X < 32; ++X)
		{
			Grid.setTerrain(X, 10, TerrainClass::Road);
		}
		Grid.setTerrain(5, 20, TerrainClass::Water);
		const FGround G = BuildGround(Grid);
		TestEqual(TEXT("road area"), SectionAreaM2(G.Sections[static_cast<int32>(TerrainClass::Road)]), 32 * 4.0, 1e-3);
		TestEqual(TEXT("water area"), SectionAreaM2(G.Sections[static_cast<int32>(TerrainClass::Water)]), 4.0, 1e-3);
		TestEqual(TEXT("open area"), SectionAreaM2(G.Sections[static_cast<int32>(TerrainClass::Open)]),
			(32 * 32 - 33) * 4.0, 1e-3);
		TestTrue(TEXT("few quads"), G.Quads <= 8);
		for (const FSection& S : G.Sections)
		{
			TestTrue(TEXT("faces up"), AllFaceUp(S));
		}
	}
	{
		// Sub-millimetre height noise does not split a flat area: flatness compares whole millimetres.
		simcore::GameplayGrid Grid = FlatGrid(32, TerrainClass::Open);
		Grid.setHeight(7, 7, 0.0001f);
		TestEqual(TEXT("0.1 mm bump still merges to one quad"), BuildGround(Grid).Quads, 1);
	}
	{
		// One raised cell: its neighbours' corners rise too, so they are drawn as single sloped quads.
		simcore::GameplayGrid Grid = FlatGrid(32, TerrainClass::Open);
		Grid.setHeight(10, 10, 4.f);
		TestEqual(TEXT("corner shared by four cells averages them"), CornerHeightM(Grid, 10, 10), 1.f);
		TestEqual(TEXT("map corner touches one cell"), CornerHeightM(Grid, 0, 0), 0.f);
		const FGround G = BuildGround(Grid);
		TestEqual(TEXT("raised cell's centre height"), GroundHeightM(Grid, 21.f, 21.f), 1.f);
		TestEqual(TEXT("flat ground far away"), GroundHeightM(Grid, 50.f, 50.f), 0.f);
		const FSection& Open = G.Sections[static_cast<int32>(TerrainClass::Open)];
		float Top = 0.f;
		for (const FVector& V : Open.Vertices)
		{
			Top = FMath::Max(Top, static_cast<float>(V.Z));
		}
		TestEqual(TEXT("highest vertex is the averaged corner, lifted"), Top, 100.f + GroundLiftCm);
		TestTrue(TEXT("sloped quads face up"), AllFaceUp(Open));
		TestEqual(TEXT("area still covers the map"), SectionAreaM2(Open), 64.0 * 64.0, 1e-3);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionMapPrismTest, "Contention.Map.Prism",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionMapPrismTest::RunTest(const FString&)
{
	// An L-shaped building, both windings.
	TArray<FVector2f> L = {{0, 0}, {20, 0}, {20, 10}, {10, 10}, {10, 20}, {0, 20}};
	for (int32 Pass = 0; Pass < 2; ++Pass)
	{
		FSection S;
		TestTrue(TEXT("built"), AddPrism(S, L, 0.f, 800.f));
		TestEqual(TEXT("6 walls + 4 roof triangles"), S.Triangles.Num() / 3, 6 * 2 + 4);
		// Roof faces up; each wall faces out: a step along its normal leaves the footprint.
		for (int32 T = 0; T + 2 < S.Triangles.Num(); T += 3)
		{
			const FVector A = S.Vertices[S.Triangles[T]];
			const FVector B = S.Vertices[S.Triangles[T + 1]];
			const FVector C = S.Vertices[S.Triangles[T + 2]];
			const FVector N = FVector::CrossProduct(C - A, B - A);
			const FVector Mid = (A + B + C) / 3.0;
			if (FMath::IsNearlyEqual(A.Z, B.Z) && FMath::IsNearlyEqual(B.Z, C.Z))
			{
				TestTrue(TEXT("roof faces up"), N.Z > 0.0);
			}
			else
			{
				const FVector2f Out = ContentionCoords::ToSim(Mid + N.GetSafeNormal() * 50.0);
				const FVector2f In = ContentionCoords::ToSim(Mid - N.GetSafeNormal() * 50.0);
				TestFalse(TEXT("wall faces out"), Inside(L, Out));
				TestTrue(TEXT("wall's back is inside"), Inside(L, In));
			}
		}
		Algo::Reverse(L);
	}
	FSection Empty;
	TestFalse(TEXT("two points is no building"), AddPrism(Empty, {{0, 0}, {1, 1}}, 0.f, 1.f));
	TestFalse(TEXT("no area"), AddPrism(Empty, {{0, 0}, {1, 1}, {2, 2}}, 0.f, 1.f));
	TestEqual(TEXT("nothing added on failure"), Empty.Vertices.Num(), 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionMapColoursTest, "Contention.Map.Colours",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionMapColoursTest::RunTest(const FString&)
{
	FLinearColor C;
	TestTrue(TEXT("factions.json colour"), ParseHexColour(TEXT("#3B6EA5"), C));
	TestEqual(TEXT("sRGB decoded"), C.ToFColorSRGB(), FColor(0x3B, 0x6E, 0xA5));
	TestFalse(TEXT("no hash"), ParseHexColour(TEXT("3B6EA5"), C));
	TestFalse(TEXT("short"), ParseHexColour(TEXT("#3B6"), C));
	TestFalse(TEXT("not hex"), ParseHexColour(TEXT("#3B6EZ5"), C));
	TestEqual(TEXT("unknown kind is magenta"), BuildingColour("castle"), FLinearColor(1.f, 0.f, 1.f));
	TestNotEqual(TEXT("barn has a colour"), BuildingColour("barn"), FLinearColor(1.f, 0.f, 1.f));
	for (uint8 T = 0; T < simcore::kTerrainClassCount; ++T)
	{
		TestNotEqual(TEXT("every terrain class has a colour"), GroundColour(static_cast<simcore::TerrainClass>(T)),
			FLinearColor(1.f, 0.f, 1.f));
	}
	return true;
}

#endif
