#include "Algo/Reverse.h"
#include "ContentionBuildingMesh.h"
#include "ContentionCoords.h"
#include "ContentionMapMesh.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.BuildingDamage;Quit" -unattended
// -nullrhi -nosplash -log
// Building damage states as drawn (#297, docs/design/buildings.md 19.1): what each state removes, and that the footprint,
// the faces and the winding of the polygon decide where it happens.

using namespace ContentionBuildingMesh;

namespace
{
// Every vertex of the named surface (all surfaces when none is named), back in sim metres (x, y) and metres above the ground.
TArray<FVector> SimVerts(const FSurfaces& Surfaces, FName Only = NAME_None)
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

// A two-storey house, 22 x 12 m, 7 m to the eaves, as the slice map's village houses are.
FBuildingSpec House(int32 State)
{
	FBuildingSpec S;
	S.Id = TEXT("damage_house");
	S.Look = TEXT("house_rendered");
	S.Polygon = {{476, 460}, {498, 460}, {498, 472}, {476, 472}};
	S.HeightM = 7.f;
	S.Floors = 2;
	S.StoreyM = 3.5f;
	S.Seed = 11;
	S.State = State;
	S.FloorsKept = State == StateStructural ? FloorsKept(2, 1, 0) : (State == StatePartial ? FloorsKept(2, 0, 1) : 2);
	return S;
}

float MaxZ(const TArray<FVector>& V)
{
	float Top = 0.f;
	for (const FVector& P : V)
	{
		Top = FMath::Max(Top, static_cast<float>(P.Z));
	}
	return Top;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDamageFloorsTest, "Contention.BuildingDamage.FloorsKept",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDamageFloorsTest::RunTest(const FString&)
{
	// buildings.md 19.4: floors_s = min(cap, max(1, floors - lost)); no cap is 0.
	TestEqual(TEXT("one lost of two"), FloorsKept(2, 1, 0), 1);
	TestEqual(TEXT("one lost of three"), FloorsKept(3, 1, 0), 2);
	TestEqual(TEXT("never below one"), FloorsKept(1, 1, 0), 1);
	TestEqual(TEXT("cap of one"), FloorsKept(3, 0, 1), 1);
	TestEqual(TEXT("a cap above the floors changes nothing"), FloorsKept(2, 0, 5), 2);
	TestEqual(TEXT("lost and capped"), FloorsKept(3, 2, 1), 1);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDamageHeightTest, "Contention.BuildingDamage.Height",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDamageHeightTest::RunTest(const FString&)
{
	// Each state takes height away: the roof stays through state 1, state 2 stops at the floor left, state 3 at one storey
	// plus rubble, a ruin is a heap under three metres.
	float Top[StateCount];
	for (int32 State = 0; State < StateCount; ++State)
	{
		FBuildingResult R;
		if (!TestTrue(*FString::Printf(TEXT("state %d builds"), State), BuildBuilding(House(State), R)))
		{
			return false;
		}
		Top[State] = MaxZ(SimVerts(R.Surfaces));
		TestTrue(*FString::Printf(TEXT("state %d: RidgeM is the highest vertex"), State),
			FMath::Abs(R.RidgeM - Top[State]) < 0.6f); // the roof's fascia and the chimney sit a little past the ridge
	}
	TestTrue(TEXT("state 1 keeps the roof"), Top[StateLight] >= Top[StateIntact] - 0.01f);
	TestTrue(TEXT("state 2 is lower than the intact eaves"), Top[StateStructural] <= 3.5f + 0.01f);
	TestTrue(TEXT("state 3 stands one storey at most"), Top[StatePartial] <= 3.5f + 0.01f);
	TestTrue(TEXT("a ruin is a heap, under 3.2 m"), Top[StateRuined] < 3.2f);
	TestTrue(TEXT("the ruin is lower than the standing storey"), Top[StateRuined] < Top[StatePartial]);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDamageWindowsTest, "Contention.BuildingDamage.Windows",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDamageWindowsTest::RunTest(const FString&)
{
	FBuildingResult Intact, Light, Ruin;
	BuildBuilding(House(StateIntact), Intact);
	BuildBuilding(House(StateLight), Light);
	BuildBuilding(House(StateRuined), Ruin);
	TestTrue(TEXT("an intact house has glass"), SimVerts(Intact.Surfaces, Surface::Glass).Num() > 0);
	TestEqual(TEXT("state 1: every window is out (no glass)"), SimVerts(Light.Surfaces, Surface::Glass).Num(), 0);
	TestEqual(TEXT("state 1 keeps every window of the intact house"), Light.Windows, Intact.Windows);
	TestEqual(TEXT("a ruin has no glass"), SimVerts(Ruin.Surfaces, Surface::Glass).Num(), 0);
	TestEqual(TEXT("a ruin has no window"), Ruin.Windows, 0);
	TestEqual(TEXT("a ruin has no entrance"), Ruin.Entrances, 0);
	// Soot and roof holes are black openings (Surface::Opening): more of them in state 1 than the windows alone give.
	TestTrue(TEXT("state 1 has roof holes"), SimVerts(Light.Surfaces, Surface::Opening).Num() > SimVerts(Intact.Surfaces, Surface::Opening).Num());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDamageFootprintTest, "Contention.BuildingDamage.Footprint",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDamageFootprintTest::RunTest(const FString&)
{
	// Rubble lies over the footprint and in a ring round it no wider than the ring's reach (2.5 m) plus the longest beam's half length (1.8 m) and a little for its width; walls stand
	// on the polygon.
	for (int32 State = StateStructural; State <= StateRuined; ++State)
	{
		FBuildingResult R;
		BuildBuilding(House(State), R);
		TestTrue(*FString::Printf(TEXT("state %d lays rubble"), State), R.RubblePieces > 0);
		float Out = 0.f;
		for (const FVector& V : SimVerts(R.Surfaces))
		{
			Out = FMath::Max(Out, FMath::Max(FMath::Max(476.f - V.X, V.X - 498.f), FMath::Max(460.f - V.Y, V.Y - 472.f)));
		}
		TestTrue(*FString::Printf(TEXT("state %d stays within 4.5 m of the polygon (%.2f)"), State, Out), Out <= 4.5f);
	}
	FBuildingResult Ruin;
	BuildBuilding(House(StateRuined), Ruin);
	int32 Inside = 0, All = 0;
	for (const FVector& V : SimVerts(Ruin.Surfaces))
	{
		++All;
		Inside += (V.X >= 476.f && V.X <= 498.f && V.Y >= 460.f && V.Y <= 472.f) ? 1 : 0;
	}
	TestTrue(TEXT("most of a ruin's geometry is over the footprint"), Inside * 10 >= All * 7);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDamageDeterministicTest, "Contention.BuildingDamage.Deterministic",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDamageDeterministicTest::RunTest(const FString&)
{
	// Cosmetic choices come from the seed alone: the same building in the same state is the same mesh, another seed another.
	for (int32 State = StateLight; State <= StateRuined; ++State)
	{
		FBuildingResult A, B, C;
		BuildBuilding(House(State), A);
		BuildBuilding(House(State), B);
		FBuildingSpec Other = House(State);
		Other.Seed = 12;
		BuildBuilding(Other, C);
		const TArray<FVector> Va = SimVerts(A.Surfaces), Vb = SimVerts(B.Surfaces), Vc = SimVerts(C.Surfaces);
		TestEqual(*FString::Printf(TEXT("state %d: same seed, same vertex count"), State), Va.Num(), Vb.Num());
		bool bSame = Va.Num() == Vb.Num();
		for (int32 I = 0; bSame && I < Va.Num(); ++I)
		{
			bSame = Va[I].Equals(Vb[I], 1e-4);
		}
		TestTrue(*FString::Printf(TEXT("state %d: same seed, same vertices"), State), bSame);
		if (State >= StateStructural)
		{
			bool bDiffers = Va.Num() != Vc.Num();
			for (int32 I = 0; !bDiffers && I < Va.Num(); ++I)
			{
				bDiffers = !Va[I].Equals(Vc[I], 1e-4);
			}
			TestTrue(*FString::Printf(TEXT("state %d: another seed, another mesh"), State), bDiffers);
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDamageFacesTest, "Contention.BuildingDamage.Faces",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDamageFacesTest::RunTest(const FString&)
{
	// Per-face damage (destruction.md 8, #614): edge 0 of the polygon (y = 460) stands, the others are ruined. Whatever the
	// polygon's winding, the tall wall is the one on edge 0 (FBuildingSpec::FaceState indexes Polygon as given).
	for (const bool bReverse : {false, true})
	{
		FBuildingSpec Spec = House(StateStructural);
		Spec.FaceState = {StateStructural, StateRuined, StateRuined, StateRuined};
		if (bReverse)
		{
			// The same square walked the other way: edge 0 is now the one that ran 498,460 -> 476,460; FaceState is keyed to the
			// new order, so the standing wall is the first edge of the new polygon, here y = 460 again.
			Spec.Polygon = {{498, 460}, {476, 460}, {476, 472}, {498, 472}};
		}
		FBuildingResult R;
		if (!TestTrue(TEXT("builds"), BuildBuilding(Spec, R)))
		{
			return false;
		}
		float TallOutsideEdge = 0.f;
		float WallTop = 0.f;
		for (const FVector& V : SimVerts(R.Surfaces, R.WallSurface))
		{
			WallTop = FMath::Max(WallTop, static_cast<float>(V.Z));
			if (V.Z > 2.0f && V.Y > 461.f)
			{
				TallOutsideEdge = FMath::Max(TallOutsideEdge, static_cast<float>(V.Y) - 461.f);
			}
		}
		TestTrue(*FString::Printf(TEXT("reverse %d: the face on edge 0 stands to the torn crown (%.2f)"), bReverse, WallTop), WallTop > 2.4f);
		TestEqual(*FString::Printf(TEXT("reverse %d: no tall wall away from edge 0"), bReverse), TallOutsideEdge, 0.f);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionDamageHalfTest, "Contention.BuildingDamage.FallenHalf",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionDamageHalfTest::RunTest(const FString&)
{
	// State 3 without face states: one half of the house along its long axis stands one storey, the other is stubs.
	FBuildingResult R;
	BuildBuilding(House(StatePartial), R);
	bool bTallWest = false, bTallEast = false;
	for (const FVector& V : SimVerts(R.Surfaces, R.WallSurface))
	{
		if (V.Z > 2.0f) // the standing columns reach 0.62 x 3.5 m and up; stubs stop at 1.35 m, and rubble is not this surface
		{
			bTallWest |= V.X < 486.f;
			bTallEast |= V.X > 488.f;
		}
	}
	TestTrue(TEXT("one half stands, one side only"), bTallWest != bTallEast);
	// The same function the mesh uses: a point on the fallen side is a ruin column, on the other a standing one.
	const FBuildingSpec Spec = House(StatePartial);
	const FVector2f Centre(487.f, 466.f), Axis(1.f, 0.f);
	TestEqual(TEXT("fallen side"), ColumnState(Spec, 0, FVector2f(493.f, 460.f), Centre, Axis, 1.f), static_cast<int32>(StateRuined));
	TestEqual(TEXT("standing side"), ColumnState(Spec, 0, FVector2f(481.f, 460.f), Centre, Axis, 1.f), static_cast<int32>(StatePartial));
	TestEqual(TEXT("other sign flips them"), ColumnState(Spec, 0, FVector2f(493.f, 460.f), Centre, Axis, -1.f), static_cast<int32>(StatePartial));
	FBuildingSpec Faced = House(StatePartial);
	Faced.FaceState = {StateLight};
	TestEqual(TEXT("a face state wins"), ColumnState(Faced, 0, FVector2f(493.f, 460.f), Centre, Axis, 1.f), static_cast<int32>(StateLight));
	TestEqual(TEXT("an edge without a face state falls back"), ColumnState(Faced, 1, FVector2f(493.f, 460.f), Centre, Axis, 1.f),
		static_cast<int32>(StateRuined));
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
