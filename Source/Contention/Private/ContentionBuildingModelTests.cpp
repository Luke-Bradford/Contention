#include "Algo/Reverse.h"
#include "ContentionBuildingModel.h"

#include "ContentionCoords.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#if WITH_EDITOR
#include "MeshDescription.h"
#include "StaticMeshAttributes.h"
#endif
#include "simcore/data.h"
#include "simcore/map.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.BuildingModel;Quit" -unattended
// -nullrhi -nosplash -log
// The run-20 building models (#683): the pure placement rules, and (when tools/unreal/setup_buildings_r20.py has imported the
// models; skipped otherwise) that every model stands on its map polygon: each polygon corner has a model vertex at ground
// level within 0.2 m of where the placement puts it, so centroid, yaw and mirroring are all checked.

using namespace ContentionBuildingModel;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingModelRulesTest, "Contention.BuildingModel.Rules",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingModelRulesTest::RunTest(const FString&)
{
	// An L: a 2 x 1 box (centroid 1, .5) and a 1 x 1 box (.5, 1.5) -> (5/6, 5/6), either winding.
	TArray<FVector2f> L = {{0, 0}, {2, 0}, {2, 1}, {1, 1}, {1, 2}, {0, 2}};
	const FVector2f C = PolygonCentroid(L);
	TestTrue(TEXT("L centroid"), FMath::IsNearlyEqual(C.X, 5.f / 6.f, 1e-5f) && FMath::IsNearlyEqual(C.Y, 5.f / 6.f, 1e-5f));
	Algo::Reverse(L);
	TestTrue(TEXT("same centroid, other winding"), PolygonCentroid(L).Equals(C, 1e-5f));

	const FTransform T = PlacementFor(L, 2.f);
	TestTrue(TEXT("placed at the centroid, north is -Y, ground height in cm"),
		T.GetLocation().Equals(FVector(C.X * 100.f, -C.Y * 100.f, 200.f), 0.01));

	// The importer's basis, pinned without any asset: mesh +X is east, mesh -Y is north (the same rule as ContentionCoords).
	TestTrue(TEXT("mesh axes to sim: +X east, -Y north"), MeshToSimLocal(FVector(300.0, -500.0, 70.0)).Equals(FVector2f(3.f, 5.f), 1e-5f));
	TestTrue(TEXT("zero yaw: the baked yaw is the mesh's"), PlacementFor(L, 0.f).GetRotation().Equals(FQuat::Identity));

	// A 16 x 8 m footprint centred on its centroid: a model with eaves 0.6 m past it fits; a 12 m wide one, or one 5 m too big, does not.
	const TArray<FVector2f> Box = {{0, 0}, {16, 0}, {16, 8}, {0, 8}};
	auto Bounds = [](float HalfE, float HalfN) { return FBox(FVector(-HalfE * 100.f, -HalfN * 100.f, 0.f), FVector(HalfE * 100.f, HalfN * 100.f, 900.f)); };
	TestTrue(TEXT("eaves past the footprint fit"), FitsPolygon(Box, Bounds(8.6f, 4.6f)));
	TestFalse(TEXT("a model narrower than the polygon does not"), FitsPolygon(Box, Bounds(6.f, 4.f)));
	TestFalse(TEXT("a model far larger does not"), FitsPolygon(Box, Bounds(13.f, 4.f)));
	TestFalse(TEXT("an empty box does not"), FitsPolygon(Box, FBox(ForceInit)));

	// A state model's asset name (#760): state 0 is SM_<id>, state N > 0 is SM_<id>_s<N>, same folder.
	TestEqual(TEXT("state 0 path"), MeshPath(TEXT("court12")), FString(TEXT("/Game/Environment/Buildings/Meshes/SM_court12.SM_court12")));
	TestEqual(TEXT("state 0 explicit"), MeshPath(TEXT("court12"), 0), MeshPath(TEXT("court12")));
	TestEqual(TEXT("state 2 path"), MeshPath(TEXT("court12"), 2), FString(TEXT("/Game/Environment/Buildings/Meshes/SM_court12_s2.SM_court12_s2")));
	// The half that fell (#616, destruction.md 8.3): SM_<id>_s3_low / _high; no half, an unknown half or state 0 is the plain path.
	TestEqual(TEXT("low half down"), MeshPath(TEXT("village_house_1"), 3, HalfLow),
		FString(TEXT("/Game/Environment/Buildings/Meshes/SM_village_house_1_s3_low.SM_village_house_1_s3_low")));
	TestEqual(TEXT("high half down"), MeshPath(TEXT("village_house_1"), 3, HalfHigh),
		FString(TEXT("/Game/Environment/Buildings/Meshes/SM_village_house_1_s3_high.SM_village_house_1_s3_high")));
	TestEqual(TEXT("no half"), MeshPath(TEXT("village_house_1"), 3, HalfNone), MeshPath(TEXT("village_house_1"), 3));
	TestEqual(TEXT("unknown half"), MeshPath(TEXT("village_house_1"), 3, 7), MeshPath(TEXT("village_house_1"), 3));
	TestEqual(TEXT("state 0 has no half"), MeshPath(TEXT("village_house_1"), 0, HalfLow), MeshPath(TEXT("village_house_1")));

	// The intact model with face damage (#616): a holed face (drawn at holed_state 2) keeps the model; a face torn down (3, 4) needs
	// the shell; state 1 needs the ruin kit; states 2 and up are never the intact model.
	const TArray<uint8> NoFaces;
	const TArray<uint8> Holed = {1, 1, 2, 1, 1, 1}; // the calibration run's village_house_1 at state 1, one face holed
	const TArray<uint8> Fallen = {3, 4, 4, 3};
	TestTrue(TEXT("intact"), IntactModelDraws(0, false, NoFaces));
	TestTrue(TEXT("light with the kit"), IntactModelDraws(1, true, NoFaces));
	TestFalse(TEXT("light without the kit"), IntactModelDraws(1, false, NoFaces));
	TestTrue(TEXT("a holed face keeps the model"), IntactModelDraws(1, true, Holed));
	TestTrue(TEXT("a holed face at state 0"), IntactModelDraws(0, false, TArray<uint8>{2, 0, 0, 0}));
	TestFalse(TEXT("a torn-down face needs the shell"), IntactModelDraws(1, true, TArray<uint8>{1, 3, 1, 1}));
	TestFalse(TEXT("fallen half"), IntactModelDraws(3, true, Fallen));
	TestFalse(TEXT("structural"), IntactModelDraws(2, true, NoFaces));

	// Court 12 R2: a 21 x 12 m footprint, a mesh 16.9 m deep (2.45 m past each long side, steps and canopies). The fixed 2 m margin
	// refuses it; its Footprint_Min/Max sockets (the wall line, 0.25 m either way) accept it, and still refuse a wrong footprint.
	const TArray<FVector2f> Court = {{0, 0}, {21, 0}, {21, 12}, {0, 12}};
	const FBox Court12(FVector(-1097.f, -845.4f, 0.f), FVector(1097.f, 845.4f, 1840.f));
	const FBox Walls(FVector(-1050.f, -600.f, 0.f), FVector(1050.f, 600.f, 0.f));
	TestFalse(TEXT("2.45 m past the footprint: refused without sockets"), FitsModel(Court, Court12, TOptional<FBox>()));
	TestTrue(TEXT("with sockets the wall line is tested"), FitsModel(Court, Court12, TOptional<FBox>(Walls)));
	TestTrue(TEXT("a wall line 0.2 m inside still fits"), FitsModel(Court, Court12, TOptional<FBox>(FBox(FVector(-1030.f, -580.f, 0.f), FVector(1030.f, 580.f, 0.f)))));
	TestFalse(TEXT("a wall line 0.5 m inside does not"), FitsModel(Court, Court12, TOptional<FBox>(FBox(FVector(-1000.f, -550.f, 0.f), FVector(1000.f, 550.f, 0.f)))));
	TestFalse(TEXT("a wall line 0.5 m outside does not"), FitsModel(Court, Court12, TOptional<FBox>(FBox(FVector(-1100.f, -650.f, 0.f), FVector(1100.f, 650.f, 0.f)))));
	TestFalse(TEXT("an empty mesh is no model, sockets or not"), FitsModel(Court, FBox(ForceInit), TOptional<FBox>(Walls)));
	TestTrue(TEXT("no sockets: unchanged from FitsPolygon"), FitsModel(Box, Bounds(8.6f, 4.6f), TOptional<FBox>()) == FitsPolygon(Box, Bounds(8.6f, 4.6f)));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingModelMap01Test, "Contention.BuildingModel.Map01",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingModelMap01Test::RunTest(const FString&)
{
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	const simcore::MapLoadResult Map = simcore::loadMapFile(
		TCHAR_TO_UTF8(*FPaths::Combine(DataDir, TEXT("maps"), TEXT("greybox_01"), TEXT("map.json"))), Data.tables.terrain);
	if (!TestTrue(TEXT("data and map load"), Data.ok() && Map.ok()))
	{
		return false;
	}
	int32 Checked = 0;
	for (const simcore::MapBuilding& B : Map.map->buildings)
	{
		const FString Id = UTF8_TO_TCHAR(B.id.c_str());
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *MeshPath(Id), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Mesh)
		{
			continue; // not imported on this machine
		}
		TArray<FVector2f> Polygon;
		for (const simcore::MapPoint& P : B.polygon)
		{
			Polygon.Emplace(static_cast<float>(P.x), static_cast<float>(P.y));
		}
		TestTrue(*FString::Printf(TEXT("%s fits its polygon"), *Id), FitsPolygon(Polygon, Mesh->GetBoundingBox()));
#if WITH_EDITOR // Nanite settings and source models are editor-only data; the stand-alone game target compiles this file too (#798)
		TestTrue(*FString::Printf(TEXT("%s is a Nanite mesh with 3 authored LODs"), *Id), Mesh->IsNaniteEnabled() && Mesh->GetNumSourceModels() == 3);
		const FMeshDescription* Description = Mesh->GetMeshDescription(0);
		if (!TestNotNull(*FString::Printf(TEXT("%s has a LOD 0 mesh description"), *Id), Description))
		{
			continue;
		}
		const FStaticMeshConstAttributes Attributes(*Description);
		const TVertexAttributesConstRef<FVector3f> Positions = Attributes.GetVertexPositions();
		const FVector2f Centre = PolygonCentroid(Polygon);
		for (int32 I = 0; I < Polygon.Num(); ++I)
		{
			const FVector2f Want = Polygon[I] - Centre;
			float Best = TNumericLimits<float>::Max();
			for (const FVertexID V : Description->Vertices().GetElementIDs())
			{
				const FVector3f P = Positions[V];
				if (P.Z > 50.f) // the ground ring only (cm)
				{
					continue;
				}
				Best = FMath::Min(Best, FVector2f::Distance(MeshToSimLocal(FVector(P)), Want));
			}
			TestTrue(*FString::Printf(TEXT("%s corner %d within 0.2 m (nearest %.3f m)"), *Id, I, Best), Best <= 0.2f);
		}
#endif
		++Checked;
	}
	// Without Content/ (CI) nothing is checked: say so in the log, so a skip is visible (the model tests run on the machine that has it).
	AddInfo(FString::Printf(TEXT("%d of %d buildings have an imported model%s"), Checked, static_cast<int32>(Map.map->buildings.size()),
		Checked == 0 ? TEXT(" (skipped: tools/unreal/setup_buildings_r20.py not run here)") : TEXT("")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBuildingModelValeTest, "Contention.BuildingModel.Vale",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBuildingModelValeTest::RunTest(const FString&)
{
	TestEqual(TEXT("map 01 keeps its own ids"), ModelId(TEXT("greybox_01"), TEXT("west_0")), FString(TEXT("west_0")));
	TestEqual(TEXT("Vale's church has its own model"), ModelId(ValeMapId, TEXT("church")), FString(TEXT("church")));
	TestEqual(TEXT("a Vale plot uses a map 01 model"), ModelId(ValeMapId, TEXT("vale_shop")), FString(TEXT("village_shop")));
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	const simcore::MapLoadResult Map = simcore::loadMapFile(
		TCHAR_TO_UTF8(*FPaths::Combine(DataDir, TEXT("maps"), ValeMapId, TEXT("map.json"))), Data.tables.terrain);
	if (!TestTrue(TEXT("data and the Vale map load"), Data.ok() && Map.ok()))
	{
		return false;
	}
	TestEqual(TEXT("Vale has 45 buildings"), static_cast<int32>(Map.map->buildings.size()), 45);
	// The table covers exactly the map's plots but the church: a renamed or added plot fails here, not silently as a procedural house.
	int32 Aliased = 0;
	for (const simcore::MapBuilding& B : Map.map->buildings)
	{
		const FString Id = UTF8_TO_TCHAR(B.id.c_str());
		const bool bChurch = Id == TEXT("church");
		TestEqual(*FString::Printf(TEXT("%s is aliased unless it is the church"), *Id), ModelId(ValeMapId, Id) != Id, !bChurch);
		Aliased += ModelId(ValeMapId, Id) != Id ? 1 : 0;
	}
	TestEqual(TEXT("every table entry is a Vale plot"), ValeModelCount(), Aliased);
	int32 Checked = 0;
	bool bChurchChecked = false;
	for (const simcore::MapBuilding& B : Map.map->buildings)
	{
		const FString Id = UTF8_TO_TCHAR(B.id.c_str());
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *MeshPath(ModelId(ValeMapId, Id)), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Mesh)
		{
			continue; // not imported on this machine (the cottage and the village barn have no shared model)
		}
		TArray<FVector2f> Polygon;
		for (const simcore::MapPoint& P : B.polygon)
		{
			Polygon.Emplace(static_cast<float>(P.x), static_cast<float>(P.y));
		}
		TOptional<FBox> Footprint;
		const UStaticMeshSocket* Min = Mesh->FindSocket(FootprintMinSocket);
		const UStaticMeshSocket* Max = Mesh->FindSocket(FootprintMaxSocket);
		if (Min && Max)
		{
			Footprint = FBox(Min->RelativeLocation, Max->RelativeLocation);
		}
		TestTrue(*FString::Printf(TEXT("%s fits its polygon"), *Id), FitsModel(Polygon, Mesh->GetBoundingBox(), Footprint));
		++Checked;
		bChurchChecked |= Id == TEXT("church");
	}
	if (Checked > 0) // Content is here (tools/unreal/import_vale.py ran): the Vale-specific model must be among those checked
	{
		TestTrue(TEXT("SM_church is imported and fits the church plot"), bChurchChecked);
	}
	AddInfo(FString::Printf(TEXT("%d of 45 Vale buildings have an imported model"), Checked));
	return true;
}

#endif
