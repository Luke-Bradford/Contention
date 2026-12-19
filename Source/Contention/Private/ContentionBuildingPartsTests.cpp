#include "ContentionBuildingParts.h"

#include "ContentionBuildingModel.h"
#include "ContentionDressing.h"
#include "Engine/StaticMesh.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/map.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.BuildingParts;Quit" -unattended
// -nullrhi -nosplash -log
// #1199: the model's roof from the dressing plan's parts, which the section marks on a model-drawn building follow.

using namespace ContentionBuildingParts;

namespace
{
FPart MakePart(TArray<FVector2f> Polygon, float Eaves, float Ridge, ERoof Roof)
{
	FPart P;
	P.Polygon = MoveTemp(Polygon);
	P.EavesM = Eaves;
	P.RidgeM = Ridge;
	P.Roof = Roof;
	return P;
}

TArray<FVector2f> PartRect(float X0, float Y0, float X1, float Y1)
{
	return {{X0, Y0}, {X1, Y0}, {X1, Y1}, {X0, Y1}};
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingPartsRoofTest, "Contention.BuildingParts.Roof",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingPartsRoofTest::RunTest(const FString&)
{
	float H = 0.f;
	FVector2f S;
	// village_house_1 (greybox_01 dressing): a 12 x 8 m house, eaves 6, ridge 9, and an 8 x 6 m wing, eaves 3, ridge 6; both gables.
	FMassing House;
	House.Front = ContentionBuildingMesh::ESide::E;
	House.Parts.Add(MakePart(PartRect(486, 462, 498, 470), 6.f, 9.f, ERoof::Gable));
	House.Parts.Add(MakePart(PartRect(478, 462, 486, 468), 3.f, 6.f, ERoof::Gable));
	TestTrue(TEXT("house: on the ridge (y 466) the ridge height, level"), RoofAt(House, {491.f, 466.f}, 0.05f, H, S) && FMath::IsNearlyEqual(H, 9.f, 1e-3f)
		&& S.IsNearlyZero(1e-3f));
	TestTrue(TEXT("house: a cell centre 1 m north of the ridge, 8.25 m, falling north at 0.75"),
		RoofAt(House, {491.f, 467.f}, 0.05f, H, S) && FMath::IsNearlyEqual(H, 8.25f, 1e-3f) && FMath::IsNearlyEqual(S.Y, -0.75f, 1e-3f)
			&& FMath::IsNearlyEqual(S.X, 0.f, 1e-3f));
	TestTrue(TEXT("house: at its north eaves, 6 m"), RoofAt(House, {491.f, 470.f}, 0.05f, H, S) && FMath::IsNearlyEqual(H, 6.f, 1e-3f));
	TestTrue(TEXT("wing: on its ridge (y 465), 6 m, not the sim's 9 m"), RoofAt(House, {481.f, 465.f}, 0.05f, H, S) && FMath::IsNearlyEqual(H, 6.f, 1e-3f));
	TestTrue(TEXT("wing: a cell centre 2 m south of its ridge, 4 m, rising north"),
		RoofAt(House, {481.f, 463.f}, 0.05f, H, S) && FMath::IsNearlyEqual(H, 4.f, 1e-3f) && FMath::IsNearlyEqual(S.Y, 1.f, 1e-3f));
	TestFalse(TEXT("the polygon's step north of the wing (x 478-486, y 468-470) is off the model"), RoofAt(House, {481.f, 469.f}, 0.05f, H, S));
	TestFalse(TEXT("past the north wall: off the model"), RoofAt(House, {491.f, 471.f}, 0.05f, H, S));
	TestTrue(TEXT("on the shared wall line the higher part wins"), RoofAt(House, {486.f, 463.f}, 0.05f, H, S) && FMath::IsNearlyEqual(H, 6.75f, 1e-3f));

	// Hip: 12 x 8, eaves 6, ridge 9 (pitch 0.75): 1 m in from a short end on the ridge line is 6.75 m; the middle is the ridge.
	FMassing Hip;
	Hip.Parts.Add(MakePart(PartRect(0, 0, 12, 8), 6.f, 9.f, ERoof::Hip));
	TestTrue(TEXT("hip: middle at the ridge"), RoofAt(Hip, {6.f, 4.f}, 0.f, H, S) && FMath::IsNearlyEqual(H, 9.f, 1e-3f));
	TestTrue(TEXT("hip: 1 m in from the short end"), RoofAt(Hip, {1.f, 4.f}, 0.f, H, S) && FMath::IsNearlyEqual(H, 6.75f, 1e-3f)
		&& FMath::IsNearlyEqual(S.X, 0.75f, 1e-3f));
	// The same hip turned (village_house_5 is a near-rectangle at an angle): the frame is the first edge's.
	FMassing Turned;
	const FVector2f U = FVector2f(3.f, 4.f) / 5.f, V(-U.Y, U.X);
	Turned.Parts.Add(MakePart({U * 0.f, U * 12.f, U * 12.f + V * 8.f, V * 8.f}, 6.f, 9.f, ERoof::Hip));
	TestTrue(TEXT("hip turned: 1 m in from the short end"), RoofAt(Turned, U * 1.f + V * 4.f, 0.f, H, S) && FMath::IsNearlyEqual(H, 6.75f, 1e-3f)
		&& S.Equals(U * 0.75f, 1e-3f));

	// Mono on parts[0] (farm_shed, front N): high at the front, falling back (south): 1 m from the north wall of an 8 m deep shed.
	FMassing Shed;
	Shed.Front = ContentionBuildingMesh::ESide::N;
	Shed.Parts.Add(MakePart(PartRect(178, 362, 190, 370), 3.f, 4.5f, ERoof::Mono));
	TestTrue(TEXT("mono on parts[0]: high at the front"), RoofAt(Shed, {184.f, 369.f}, 0.f, H, S) && FMath::IsNearlyEqual(H, 4.3125f, 1e-3f)
		&& FMath::IsNearlyEqual(S.Y, 0.1875f, 1e-3f));
	// Mono on another part (village_shop's store, east of the shop): high on the side of parts[0], falling away (east).
	FMassing Shop;
	Shop.Front = ContentionBuildingMesh::ESide::W;
	Shop.Parts.Add(MakePart(PartRect(526, 494, 536, 508), 7.5f, 8.f, ERoof::Flat));
	Shop.Parts.Add(MakePart(PartRect(536, 500, 544, 508), 3.5f, 4.5f, ERoof::Mono));
	TestTrue(TEXT("flat: the deck at the eaves"), RoofAt(Shop, {531.f, 497.f}, 0.f, H, S) && FMath::IsNearlyEqual(H, 7.5f, 1e-3f) && S.IsNearlyZero(1e-3f));
	TestTrue(TEXT("mono on a lean-to: high by parts[0]"), RoofAt(Shop, {537.f, 503.f}, 0.f, H, S) && FMath::IsNearlyEqual(H, 4.375f, 1e-3f)
		&& FMath::IsNearlyEqual(S.X, -0.125f, 1e-3f));
	// Spire: a 6 m tower to 18 m, the tip at 26 m in its middle.
	FMassing Tower;
	Tower.Parts.Add(MakePart(PartRect(464, 526, 470, 532), 18.f, 26.f, ERoof::Spire));
	TestTrue(TEXT("spire: the tip"), RoofAt(Tower, {467.f, 529.f}, 0.f, H, S) && FMath::IsNearlyEqual(H, 26.f, 1e-3f));
	TestTrue(TEXT("spire: at the belfry's edge"), RoofAt(Tower, {464.f, 529.f}, 0.f, H, S) && FMath::IsNearlyEqual(H, 18.f, 1e-3f));

	FMassing None;
	TestFalse(TEXT("no parts: no roof"), RoofAt(None, {0.f, 0.f}, 1.f, H, S));
	ERoof R;
	TestTrue(TEXT("roof names"), ParseRoof(TEXT("hip"), R) && R == ERoof::Hip && !ParseRoof(TEXT("dome"), R));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingPartsParseTest, "Contention.BuildingParts.Parse",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingPartsParseTest::RunTest(const FString&)
{
	ContentionDressing::FPlan Plan;
	FString Error;
	const TCHAR* Good = TEXT(R"({"areas":[],"buildings":[{"id":"b","look":"shed","front":"N","entrances":[],"parts":[)"
							 R"({"name":"shed","polygon":[[0,0],[4,0],[4,2],[0,2]],"eaves_m":3,"ridge_m":4.5,"roof":"mono"}]}]})");
	if (TestTrue(TEXT("parts parse"), ContentionDressing::ParsePlan(Good, Plan, Error)) && TestTrue(TEXT("building b"), Plan.Buildings.Contains(TEXT("b"))))
	{
		const FMassing& M = Plan.Buildings[TEXT("b")].Massing;
		TestTrue(TEXT("front, part, eaves, ridge, roof"), M.Front == ContentionBuildingMesh::ESide::N && M.Parts.Num() == 1 && M.Parts[0].Polygon.Num() == 4
			&& M.Parts[0].EavesM == 3.f && M.Parts[0].RidgeM == 4.5f && M.Parts[0].Roof == ERoof::Mono);
	}
	TestFalse(TEXT("an unknown roof"), ContentionDressing::ParsePlan(TEXT(R"({"areas":[],"buildings":[{"id":"b","look":"shed","parts":[)"
		R"({"name":"s","polygon":[[0,0],[4,0],[4,2]],"eaves_m":3,"ridge_m":4,"roof":"dome"}]}]})"), Plan, Error));
	TestFalse(TEXT("a ridge under the eaves"), ContentionDressing::ParsePlan(TEXT(R"({"areas":[],"buildings":[{"id":"b","look":"shed","parts":[)"
		R"({"name":"s","polygon":[[0,0],[4,0],[4,2]],"eaves_m":3,"ridge_m":2,"roof":"flat"}]}]})"), Plan, Error));
	TestFalse(TEXT("a ridge past any float (1e999 reads as infinity)"), ContentionDressing::ParsePlan(TEXT(R"({"areas":[],"buildings":[{"id":"b","look":"shed","parts":[)"
		R"({"name":"s","polygon":[[0,0],[4,0],[4,2]],"eaves_m":3,"ridge_m":1e999,"roof":"flat"}]}]})"), Plan, Error));
	TestFalse(TEXT("a bad front"), ContentionDressing::ParsePlan(TEXT(R"({"areas":[],"buildings":[{"id":"b","look":"shed","front":"up"}]})"), Plan, Error));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingPartsMapsTest, "Contention.BuildingParts.Maps",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingPartsMapsTest::RunTest(const FString&)
{
	// On both maps that draw models, every sim cell of a building (its roof cells) has a part over its centre, so a sim roof cell
	// always has a model roof to sit on (bOffRoof is only a guard).
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	if (!TestTrue(TEXT("data loads"), Data.ok()))
	{
		return false;
	}
	for (const TCHAR* MapId : {TEXT("greybox_01"), ContentionBuildingModel::ValeMapId})
	{
		const FString MapDir = FPaths::Combine(DataDir, TEXT("maps"), MapId);
		const simcore::MapLoadResult Map = simcore::loadMapFile(TCHAR_TO_UTF8(*FPaths::Combine(MapDir, TEXT("map.json"))), Data.tables.terrain);
		FString PlanText, Error;
		ContentionDressing::FPlan Plan;
		if (!TestTrue(*FString::Printf(TEXT("%s loads"), MapId), Map.ok() && FFileHelper::LoadFileToString(PlanText, *FPaths::Combine(MapDir, TEXT("dressing.json")))
				&& ContentionDressing::ParsePlan(PlanText, Plan, Error)))
		{
			continue;
		}
		int32 Cells = 0;
		for (const simcore::MapBuilding& B : Map.map->buildings)
		{
			const FString Id = UTF8_TO_TCHAR(B.id.c_str());
			const ContentionDressing::FBuildingPlan* P = Plan.Buildings.Find(Id);
			if (!TestTrue(*FString::Printf(TEXT("%s %s has parts"), MapId, *Id), P && !P->Massing.IsEmpty()))
			{
				continue;
			}
			// Rule P (simcore polygonCells): the sim's cells of the building, the only cells that can carry a roof marker.
			int32 Off = 0;
			for (const simcore::CellXY& C : simcore::polygonCells(B.polygon, Map.map->grid.width()))
			{
				float H = 0.f;
				FVector2f S;
				const simcore::Vec2 Centre = simcore::GameplayGrid::cellCentre(C.x, C.y);
				const bool bRoof = RoofAt(P->Massing, FVector2f(static_cast<float>(Centre.x), static_cast<float>(Centre.y)), 0.05f, H, S);
				Off += bRoof ? 0 : 1;
				Cells += bRoof ? 1 : 0;
			}
			TestEqual(*FString::Printf(TEXT("%s %s: sim cells with no part over them"), MapId, *Id), Off, 0);
		}
		AddInfo(FString::Printf(TEXT("%s: %d sim building cells, each under a part"), MapId, Cells));
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingPartsValeTest, "Contention.BuildingParts.Vale",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingPartsValeTest::RunTest(const FString&)
{
	// A Vale plot is drawn with a map 01 model (ContentionBuildingModel::ModelId) but its marks read the Vale plan's parts: those must be
	// the model's own parts (map 01's), the same about each polygon's centroid, where PlacementFor puts the model's pivot.
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	struct FLoaded
	{
		simcore::MapLoadResult Map;
		ContentionDressing::FPlan Plan;
		TMap<FString, TArray<FVector2f>> Polygons;
	};
	auto Load = [&](const TCHAR* MapId, FLoaded& Out) {
		const FString MapDir = FPaths::Combine(DataDir, TEXT("maps"), MapId);
		Out.Map = simcore::loadMapFile(TCHAR_TO_UTF8(*FPaths::Combine(MapDir, TEXT("map.json"))), Data.tables.terrain);
		FString Text, Error;
		if (!Out.Map.ok() || !FFileHelper::LoadFileToString(Text, *FPaths::Combine(MapDir, TEXT("dressing.json"))) || !ContentionDressing::ParsePlan(Text, Out.Plan, Error))
		{
			return false;
		}
		for (const simcore::MapBuilding& B : Out.Map.map->buildings)
		{
			TArray<FVector2f>& Poly = Out.Polygons.Add(UTF8_TO_TCHAR(B.id.c_str()));
			for (const simcore::MapPoint& Q : B.polygon)
			{
				Poly.Emplace(static_cast<float>(Q.x), static_cast<float>(Q.y));
			}
		}
		return true;
	};
	FLoaded Map01, Vale;
	if (!TestTrue(TEXT("data and both maps load"), Data.ok() && Load(TEXT("greybox_01"), Map01) && Load(ContentionBuildingModel::ValeMapId, Vale)))
	{
		return false;
	}
	// A part as text about a centre: its heights and roof, then its corners sorted, so point order does not matter.
	auto Describe = [](const FPart& P, FVector2f Centre) {
		TArray<FString> Corners;
		for (const FVector2f& Q : P.Polygon)
		{
			Corners.Add(FString::Printf(TEXT("(%.2f,%.2f)"), Q.X - Centre.X, Q.Y - Centre.Y));
		}
		Corners.Sort();
		return FString::Printf(TEXT("%.2f/%.2f/%d %s"), P.EavesM, P.RidgeM, static_cast<int32>(P.Roof), *FString::Join(Corners, TEXT("")));
	};
	int32 Compared = 0;
	for (const TPair<FString, TArray<FVector2f>>& Plot : Vale.Polygons)
	{
		const FString Model = ContentionBuildingModel::ModelId(ContentionBuildingModel::ValeMapId, Plot.Key);
		if (Model == Plot.Key)
		{
			continue; // the church: a model of its own, built from Vale's own plan
		}
		const ContentionDressing::FBuildingPlan* Mine = Vale.Plan.Buildings.Find(Plot.Key);
		const ContentionDressing::FBuildingPlan* Theirs = Map01.Plan.Buildings.Find(Model);
		const TArray<FVector2f>* ModelPoly = Map01.Polygons.Find(Model);
		if (!TestTrue(*FString::Printf(TEXT("%s and its model %s have plans and a polygon"), *Plot.Key, *Model), Mine && Theirs && ModelPoly))
		{
			continue;
		}
		TArray<FString> A, B;
		for (const FPart& P : Mine->Massing.Parts)
		{
			A.Add(Describe(P, ContentionBuildingModel::PolygonCentroid(Plot.Value)));
		}
		for (const FPart& P : Theirs->Massing.Parts)
		{
			B.Add(Describe(P, ContentionBuildingModel::PolygonCentroid(*ModelPoly)));
		}
		A.Sort();
		B.Sort();
		TestEqual(*FString::Printf(TEXT("%s has the parts of its model %s"), *Plot.Key, *Model), FString::Join(A, TEXT(" | ")), FString::Join(B, TEXT(" | ")));
		++Compared;
	}
	TestEqual(TEXT("every aliased Vale plot compared"), Compared, ContentionBuildingModel::ValeModelCount());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingPartsModelsTest, "Contention.BuildingParts.Models",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingPartsModelsTest::RunTest(const FString&)
{
	// Each imported map 01 model is as tall as its parts say: the mesh's top is the highest ridge (a chimney may stand up to 2 m over
	// it). Skipped without Content/ (CI): the log says so.
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	FString PlanText, Error;
	ContentionDressing::FPlan Plan;
	if (!TestTrue(TEXT("map 01 plan loads"), FFileHelper::LoadFileToString(PlanText, *FPaths::Combine(DataDir, TEXT("maps"), TEXT("greybox_01"), TEXT("dressing.json")))
			&& ContentionDressing::ParsePlan(PlanText, Plan, Error)))
	{
		return false;
	}
	TArray<FString> Ids;
	Plan.Buildings.GetKeys(Ids);
	Ids.Sort();
	int32 Checked = 0;
	for (const FString& Id : Ids)
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *ContentionBuildingModel::MeshPath(Id), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Mesh)
		{
			continue;
		}
		float Ridge = 0.f;
		for (const FPart& P : Plan.Buildings[Id].Massing.Parts)
		{
			Ridge = FMath::Max(Ridge, P.RidgeM);
		}
		const FBox B = Mesh->GetBoundingBox();
		const float TopM = static_cast<float>(B.Max.Z) / 100.f;
		AddInfo(FString::Printf(TEXT("%s: mesh %.2f x %.2f m, top %.2f m; parts' ridge %.2f m"), *Id, (B.Max.X - B.Min.X) / 100.f, (B.Max.Y - B.Min.Y) / 100.f,
			TopM, Ridge));
		TestTrue(*FString::Printf(TEXT("%s: top %.2f m is the ridge %.2f m (up to 2 m over it)"), *Id, TopM, Ridge), TopM >= Ridge - 0.3f && TopM <= Ridge + 2.f);
		++Checked;
	}
	AddInfo(FString::Printf(TEXT("%d map 01 models checked%s"), Checked, Checked == 0 ? TEXT(" (skipped: models not imported here)") : TEXT("")));
	return true;
}

#endif
