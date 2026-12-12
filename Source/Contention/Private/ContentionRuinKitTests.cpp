#include "Algo/Reverse.h"
#include "ContentionRuinKit.h"
#include "Dom/JsonObject.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.RuinKit;Quit" -unattended -nullrhi
// -nosplash -log
// The ruin kit's plan (#633): coverage of the footprint, per-face states, determinism, and that every id it names is in the
// kit's manifest (the run's manifest.json, read from CONTENTION_RUIN_KIT or D:/Contention/work/assets-r14-ruins-b; skipped when the
// file is not there).

using namespace ContentionBuildingMesh;
using namespace ContentionRuinKit;

namespace
{
FBuildingSpec House(int32 State, int32 Floors = 2, int32 Kept = 1, uint32 Seed = 11)
{
	FBuildingSpec S;
	S.Id = TEXT("ruin_house");
	S.Look = TEXT("house_rendered");
	S.Polygon = {{476, 460}, {498, 460}, {498, 472}, {476, 472}}; // 22 x 12 m, counter-clockwise
	S.HeightM = Floors * 3.5f;
	S.Floors = Floors;
	S.StoreyM = 3.5f;
	S.Seed = Seed;
	S.State = State;
	S.FloorsKept = Kept;
	return S;
}

// Metres of wall a plan lays along the polygon: 1 m per corner leg (two legs), the segment's width times its scale.
float WallMetres(const FPlan& Plan)
{
	float Total = 0.f;
	for (const FPiece& P : Plan.Pieces)
	{
		int32 W = 0;
		if (P.Id.Contains(TEXT("_corner_")))
		{
			Total += 2.f;
		}
		else if (P.Id.Contains(TEXT("_breach_")) && !P.Id.Contains(TEXT("_fan_")))
		{
			Total += (P.Id.Contains(TEXT("_4m_")) ? 4.f : 2.f) * P.Scale.X;
		}
		else if (P.Id.Contains(TEXT("_wall_")))
		{
			FString After;
			P.Id.Split(TEXT("_wall_"), nullptr, &After);
			W = FCString::Atoi(*After);
			Total += W * P.Scale.X;
		}
	}
	return Total;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionRuinCoverageTest, "Contention.RuinKit.Coverage",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionRuinCoverageTest::RunTest(const FString&)
{
	const float Perimeter = 2.f * (22.f + 12.f);
	for (const uint32 Seed : {1u, 11u, 99u})
	{
		// Structural: every metre of the outline has a piece (corners 1 m on each leg, segments scaled to the run).
		const FPlan Two = PlanRuin(House(StateStructural, 2, 1, Seed), EFamily::Render);
		TestEqual(*FString::Printf(TEXT("seed %u: state 2 walls cover the perimeter"), Seed), WallMetres(Two), Perimeter, 0.05f);
		TestEqual(TEXT("four corners"), Two.Pieces.FilterByPredicate([](const FPiece& P) { return P.Id.Contains(TEXT("_corner_")); }).Num(), 4);
		// A ruin may have bays gone, never more than the outline.
		const FPlan Four = PlanRuin(House(StateRuined, 2, 1, Seed), EFamily::Render);
		TestTrue(TEXT("state 4 covers at most the perimeter"), WallMetres(Four) <= Perimeter + 0.05f);
		TestTrue(TEXT("state 4 keeps most of it standing as stumps"), WallMetres(Four) > Perimeter * 0.5f);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionRuinStatesTest, "Contention.RuinKit.States",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionRuinStatesTest::RunTest(const FString&)
{
	TestEqual(TEXT("an intact house draws no kit"), PlanRuin(House(StateIntact), EFamily::Brick).Pieces.Num(), 0);
	const FPlan Light = PlanRuin(House(StateLight), EFamily::Brick);
	TestEqual(TEXT("state 1 lays no wall pieces"), Light.Walls, 0);
	TestTrue(TEXT("state 1 has decals"), Light.Decals.Num() > 0);
	TestTrue(TEXT("state 1 has no roof bay (the procedural roof stands)"), Light.Roofs == 0);

	// Wall pieces follow the face state (#614): all faces ruined = one-storey stumps, none of two storeys.
	FBuildingSpec Faces = House(StateStructural, 3, 3);
	Faces.FaceState = {4, 4, 4, 4};
	for (const FPiece& P : PlanRuin(Faces, EFamily::Stone).Pieces)
	{
		TestFalse(TEXT("a ruined face has no 2- or 3-storey wall"), P.Id.Contains(TEXT("_2f_")) || P.Id.Contains(TEXT("_3f_")));
	}
	FBuildingSpec Standing = House(StateStructural, 3, 3);
	Standing.FaceState = {2, 2, 2, 2};
	int32 Tall = 0;
	for (const FPiece& P : PlanRuin(Standing, EFamily::Stone).Pieces)
	{
		Tall += P.Id.Contains(TEXT("_3f_")) ? 1 : 0;
	}
	TestTrue(TEXT("a structural face keeps three storeys of wall"), Tall > 0);

	// More floors left than a kit wall has: the rest is an intact wall body under the pieces.
	const FPlan Tower = PlanRuin(House(StateStructural, 9, 8), EFamily::Render);
	TestEqual(TEXT("eight floors left: five under the kit's three"), Tower.BodyM, 5 * 3.5f, 0.001f);
	TestEqual(TEXT("two floors left: no body"), PlanRuin(House(StateStructural, 3, 2), EFamily::Render).BodyM, 0.f);
	for (const FPiece& P : Tower.Pieces)
	{
		if (P.Id.Contains(TEXT("_wall_")) || P.Id.Contains(TEXT("_corner_")))
		{
			TestEqual(TEXT("wall pieces sit on the body"), P.ZM, Tower.BodyM, 0.001f);
		}
	}
	// State 3 draws a half: the fallen half has fewer storeys than the standing half.
	int32 Crest = 0, Stump = 0;
	for (const FPiece& P : PlanRuin(House(StatePartial, 2, 1), EFamily::Brick).Pieces)
	{
		Crest += P.Id.Contains(TEXT("_wall_")) && (P.Id.Contains(TEXT("_crest_")) || P.Id.Contains(TEXT("_shelf_"))) ? 1 : 0;
		Stump += P.Id.Contains(TEXT("_wall_")) && P.Id.Contains(TEXT("_stump_")) ? 1 : 0;
	}
	TestTrue(TEXT("state 3 has a standing half and a fallen half"), Crest > 0 && Stump > 0);
	// Face states land on their own edge whichever way the polygon winds: edge 0 ruined, the others two storeys of wall, then
	// no piece of edge 0 has two storeys (edge 0 is the south edge going forward, the north edge in the reversed list).
	for (const bool bReversed : {false, true})
	{
		FBuildingSpec Wound = House(StateStructural, 3, 2);
		Wound.FaceState = {4, 2, 2, 2};
		if (bReversed)
		{
			Algo::Reverse(Wound.Polygon);
			// reversed list: edge 0 is the north edge (476,472) to (498,472), FaceState {4, 2, 2, 2} as above
		}
		const float RuinedY = bReversed ? 472.f : 460.f;
		int32 OnRuined = 0, TallOnRuined = 0;
		for (const FPiece& P : PlanRuin(Wound, EFamily::Render).Pieces)
		{
			if (P.Id.Contains(TEXT("_wall_")) && FMath::Abs(P.AtM.Y - RuinedY) < 0.5f && P.AtM.X > 477.f && P.AtM.X < 497.f)
			{
				++OnRuined;
				TallOnRuined += P.Id.Contains(TEXT("_2f_")) || P.Id.Contains(TEXT("_3f_")) ? 1 : 0;
			}
		}
		TestTrue(TEXT("the ruined edge has wall segments"), OnRuined > 0);
		TestEqual(*FString::Printf(TEXT("reversed %d: no tall wall on the ruined edge"), bReversed), TallOnRuined, 0);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionRuinRoofTest, "Contention.RuinKit.RoofHoles",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionRuinRoofTest::RunTest(const FString&)
{
	// Light damage with the kit cuts 3 + 2 holes in a gable roof (and draws no black quad there); without it none are cut.
	FBuildingSpec Kit = House(StateLight);
	Kit.bKitRuin = true;
	FBuildingResult WithKit, Without;
	TestTrue(TEXT("built with the kit"), BuildBuilding(Kit, WithKit));
	TestTrue(TEXT("built without"), BuildBuilding(House(StateLight), Without));
	TestEqual(TEXT("five roof holes"), WithKit.RoofHoles.Num(), 5);
	TestEqual(TEXT("no holes without the kit"), Without.RoofHoles.Num(), 0);
	for (const FRoofHole& H : WithKit.RoofHoles)
	{
		TestTrue(TEXT("a hole is over the footprint"), H.CentreM.X > 475.f && H.CentreM.X < 499.f && H.CentreM.Y > 459.f && H.CentreM.Y < 473.f);
		TestTrue(TEXT("a hole is on the roof, above the eaves of a one-storey wall"), H.ZM > 3.5f);
		TestTrue(TEXT("the pitch is the roof's, 40 degrees"), FMath::Abs(FMath::RadiansToDegrees(H.PitchRad) - 40.f) < 0.5f);
	}
	// The bay's tilt: its +y (the yaw's left) runs uphill, toward the ridge at y = 466, on both slopes of the roof.
	int32 South = 0, North = 0;
	for (const FRoofHole& H : WithKit.RoofHoles)
	{
		const FVector2f LocalY(-FMath::Sin(H.UphillYawRad), FMath::Cos(H.UphillYawRad));
		const float ToRidge = H.CentreM.Y < 466.f ? 1.f : -1.f;
		TestTrue(*FString::Printf(TEXT("the bay's +y points uphill (hole at y %.1f)"), H.CentreM.Y), LocalY.Y * ToRidge > 0.99f);
		(H.CentreM.Y < 466.f ? South : North)++;
	}
	TestTrue(TEXT("holes on both slopes"), South > 0 && North > 0);
	TestTrue(TEXT("the kit's roof has fewer black quads"), WithKit.Surfaces.FindRef(Surface::Opening).Triangles.Num()
		< Without.Surfaces.FindRef(Surface::Opening).Triangles.Num());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionRoofCellsTest, "Contention.RuinKit.RoofCells",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionRoofCellsTest::RunTest(const FString&)
{
	// Overlapping, touching and nearly touching holes: the kept cells have the area of the square minus the union of the holes,
	// found by sampling, and do not overlap each other.
	TArray<TArray<FVector4f>> Cases;
	Cases.Add(TArray<FVector4f>{FVector4f(0.2f, 0.2f, 0.3f, 0.3f), FVector4f(0.35f, 0.3f, 0.3f, 0.3f)});     // overlapping
	Cases.Add(TArray<FVector4f>{FVector4f(0.1f, 0.1f, 0.3f, 0.3f), FVector4f(0.4f, 0.1f, 0.3f, 0.3f)});      // touching
	Cases.Add(TArray<FVector4f>{FVector4f(0.1f, 0.5f, 0.3f, 0.3f), FVector4f(0.4005f, 0.5f, 0.3f, 0.3f)});   // 0.5 mm apart
	Cases.Add(TArray<FVector4f>{FVector4f(0.5f, 0.5f, 0.4f, 0.4f)});                                         // one hole
	Cases.AddDefaulted();                                                                                    // none
	for (int32 C = 0; C < Cases.Num(); ++C)
	{
		TArray<FVector4f> Cells;
		RoofCells(Cases[C], Cells);
		constexpr int32 N = 400;
		int32 Kept = 0, Expected = 0, Doubled = 0;
		for (int32 I = 0; I < N; ++I)
		{
			for (int32 J = 0; J < N; ++J)
			{
				const float A = (I + 0.5f) / N, T = (J + 0.5f) / N;
				int32 In = 0;
				for (const FVector4f& K : Cells)
				{
					In += A > K.X && A < K.Z && T > K.Y && T < K.W ? 1 : 0;
				}
				bool bHole = false;
				for (const FVector4f& H : Cases[C])
				{
					bHole |= A > H.X && A < H.X + H.Z && T > H.Y && T < H.Y + H.W;
				}
				Kept += In > 0 ? 1 : 0;
				Doubled += In > 1 ? 1 : 0;
				Expected += bHole ? 0 : 1;
			}
		}
		TestEqual(*FString::Printf(TEXT("case %d: no point in two cells"), C), Doubled, 0);
		// A sliver of a boundary merged within 1 mm may move a few sample rows: 0.5 percent.
		TestTrue(*FString::Printf(TEXT("case %d: kept %d of %d samples"), C, Kept, Expected), FMath::Abs(Kept - Expected) <= N * N / 200);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionRuinDeterminismTest, "Contention.RuinKit.Determinism",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionRuinDeterminismTest::RunTest(const FString&)
{
	const FPlan A = PlanRuin(House(StateRuined, 2, 1, 5), EFamily::Brick);
	const FPlan B = PlanRuin(House(StateRuined, 2, 1, 5), EFamily::Brick);
	const FPlan C = PlanRuin(House(StateRuined, 2, 1, 6), EFamily::Brick);
	TestEqual(TEXT("same seed, same piece count"), A.Pieces.Num(), B.Pieces.Num());
	bool bSame = A.Pieces.Num() == B.Pieces.Num();
	for (int32 I = 0; bSame && I < A.Pieces.Num(); ++I)
	{
		bSame = A.Pieces[I].Id == B.Pieces[I].Id && A.Pieces[I].AtM == B.Pieces[I].AtM && A.Pieces[I].YawRad == B.Pieces[I].YawRad;
	}
	TestTrue(TEXT("same seed, same pieces"), bSame);
	bool bDiffers = A.Pieces.Num() != C.Pieces.Num();
	for (int32 I = 0; !bDiffers && I < A.Pieces.Num(); ++I)
	{
		bDiffers = A.Pieces[I].Id != C.Pieces[I].Id || A.Pieces[I].AtM != C.Pieces[I].AtM;
	}
	TestTrue(TEXT("another seed, another ruin"), bDiffers);
	// A reversed polygon is the same house: the same segments, in the same places.
	FBuildingSpec Reversed = House(StateStructural);
	FBuildingSpec Forward = House(StateStructural);
	Algo::Reverse(Reversed.Polygon);
	TestEqual(TEXT("winding does not change the wall run"), WallMetres(PlanRuin(Reversed, EFamily::Render)),
		WallMetres(PlanRuin(Forward, EFamily::Render)), 0.05f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionRuinManifestTest, "Contention.RuinKit.Manifest",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionRuinManifestTest::RunTest(const FString&)
{
	FString Dir = FPlatformMisc::GetEnvironmentVariable(TEXT("CONTENTION_RUIN_KIT"));
	if (Dir.IsEmpty())
	{
		Dir = TEXT("D:/Contention/work/assets-r14-ruins-b");
	}
	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *(Dir / TEXT("manifest.json"))))
	{
		AddInfo(TEXT("the ruin kit manifest is not on this machine: ids not checked"));
		return true;
	}
	TSharedPtr<FJsonObject> Root;
	TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		AddError(TEXT("manifest.json does not parse"));
		return false;
	}
	TSet<FString> Ids;
	for (const TSharedPtr<FJsonValue>& V : Root->GetArrayField(TEXT("assets")))
	{
		Ids.Add(V->AsObject()->GetStringField(TEXT("id")));
	}
	TSet<FString> Used;
	for (const EFamily Family : {EFamily::Render, EFamily::Brick, EFamily::Stone})
	{
		for (int32 State = StateLight; State <= StateRuined; ++State)
		{
			for (const uint32 Seed : {1u, 2u, 3u, 4u, 5u, 6u, 7u, 8u})
			{
				for (const int32 Floors : {1, 2, 4})
				{
					for (const FPiece& P : PlanRuin(House(State, Floors, FMath::Max(1, Floors - 1), Seed), Family).Pieces)
					{
						Used.Add(P.Id);
					}
				}
			}
		}
	}
	TestTrue(TEXT("the plans use a good share of the kit"), Used.Num() > 60);
	for (const FString& Id : Used)
	{
		TestTrue(*FString::Printf(TEXT("%s is in the manifest"), *Id), Ids.Contains(Id));
	}
	return true;
}

#endif
