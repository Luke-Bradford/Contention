#include "ContentionModelStoreys.h"

#include "ContentionBuildingMesh.h"
#include "ContentionBuildingModel.h"
#include "ContentionCoords.h"
#include "ContentionDressing.h"
#include "ContentionMapMesh.h"
#include "ContentionSections.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "simcore/data.h"
#include "simcore/map.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.ModelStoreys;Quit" -unattended
// -nullrhi -nosplash -log
// #1228: the sim's storeys on a model's drawn floors, for the wall openings, wall decals and hit points on a model-drawn building.

using namespace ContentionModelStoreys;

namespace
{
constexpr float StoreyM = 3.5f; // combat_rules.json garrison.floor_height_m
constexpr float ShellSillM = ContentionBuildingMesh::ShellWindowSillM;
constexpr float ShellHeadM = ContentionBuildingMesh::ShellWindowSillM + ContentionBuildingMesh::ShellWindowHeightM;

ContentionGarrisonWindows::FPane Pane(float BottomM, float TopM, float GroundCm = 0.f)
{
	ContentionGarrisonWindows::FPane P;
	P.BottomCm = GroundCm + BottomM * ContentionCoords::CmPerMetre;
	P.HeightM = TopM - BottomM;
	return P;
}

// village_house_1's panes as building_r20.glazing_panes reads its GLB (sill and head over the model's ground): three of the ground
// floor's 14 windows, one of its two entry windows, three of the upper floor's 12 and the gable light.
TArray<ContentionGarrisonWindows::FPane> HousePanes(float GroundCm = 0.f)
{
	return {Pane(1.04f, 2.07f, GroundCm), Pane(1.10f, 2.15f, GroundCm), Pane(1.04f, 2.07f, GroundCm), Pane(3.88f, 4.91f, GroundCm),
		Pane(6.31f, 7.29f, GroundCm), Pane(3.88f, 4.91f, GroundCm), Pane(1.04f, 2.07f, GroundCm), Pane(3.88f, 4.91f, GroundCm)};
}

float Mapped(const FStoreys& M, int32 Storey, float LocalM)
{
	float Out = -1000.f;
	return MapHeight(M, Storey, LocalM, StoreyM, Out) ? Out : -1000.f;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionModelStoreysRulesTest, "Contention.ModelStoreys.Rules",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionModelStoreysRulesTest::RunTest(const FString&)
{
	constexpr float Tol = 0.005f;
	const FStoreys House = FromPanes(HousePanes(), 0.f, StoreyM, 5.9f);
	if (!TestEqual(TEXT("a storey per band of sills (ground, upper, gable light)"), House.Storeys.Num(), 3))
	{
		return false;
	}
	const FStorey& G = House.Storeys[0];
	const FStorey& U = House.Storeys[1];
	const FStorey& L = House.Storeys[2];
	// The typical window: the entry window (1.10 / 2.15) does not move the ground storey's band.
	TestEqual(TEXT("ground: floor at the ground"), G.FloorM, 0.f, Tol);
	TestEqual(TEXT("ground: sill"), G.SillM, 1.04f, Tol);
	TestEqual(TEXT("ground: head"), G.HeadM, 2.07f, Tol);
	TestEqual(TEXT("ground: ceiling is the upper floor"), G.CeilingM, 2.84f, Tol);
	TestEqual(TEXT("upper: floor 2.84 m (its sill less the ground's)"), U.FloorM, 2.84f, Tol);
	TestEqual(TEXT("upper: sill"), U.SillM, 3.88f, Tol);
	TestEqual(TEXT("upper: head"), U.HeadM, 4.91f, Tol);
	TestEqual(TEXT("upper: ceiling is the gable storey's floor"), U.CeilingM, 5.27f, Tol);
	TestEqual(TEXT("gable: no ceiling over the wall top unless the window is (5.9 m < head 7.29 m)"), L.CeilingM, L.HeadM, Tol);

	// The shell's window onto the model's, the storey's floor and top onto the model storey's.
	TestEqual(TEXT("storey 1 floor"), Mapped(House, 1, 0.f), 2.84f, Tol);
	TestEqual(TEXT("storey 1 sill"), Mapped(House, 1, ShellSillM), 3.88f, Tol);
	TestEqual(TEXT("storey 1 head"), Mapped(House, 1, ShellHeadM), 4.91f, Tol);
	TestEqual(TEXT("storey 1 top"), Mapped(House, 1, StoreyM), 5.27f, Tol);
	TestEqual(TEXT("storey 0 mid-window"), Mapped(House, 0, (ShellSillM + ShellHeadM) * 0.5f), (1.04f + 2.07f) * 0.5f, Tol);
	TestEqual(TEXT("past the top: a metre per metre"), Mapped(House, 0, StoreyM + 0.5f), 2.84f + 0.5f, Tol);
	TestEqual(TEXT("under the floor: a metre per metre"), Mapped(House, 0, -0.2f), -0.2f, Tol);
	float Out = 0.f;
	TestFalse(TEXT("no storey 3 on the model: the caller keeps the sim's height"), MapHeight(House, 3, 1.f, StoreyM, Out));
	TestFalse(TEXT("no negative storey"), MapHeight(House, -1, 1.f, StoreyM, Out));

	// The bug (#1228): a holed opening on the sim's storey 1 stood at 4.2-4.8 m, at the top of the upper windows (3.88-4.91 m), and a
	// breach at 3.9-6.3 m, over them. Mapped, each stands to the model's window as it stands to the shell's: the hole (0.7-1.3 m over
	// the storey's floor, destruction-v2.md 11.4) across the sill (the shell's 0.9 m), the breach over the whole window.
	const ContentionSections::FOpening Holed = ContentionSections::OpeningFor(ContentionSections::ESectionState::Holed, 1, 10);
	const float HoledLo = Mapped(House, 1, Holed.UpM - Holed.HeightM * 0.5f), HoledHi = Mapped(House, 1, Holed.UpM + Holed.HeightM * 0.5f);
	TestTrue(TEXT("the shell's hole straddles its sill (the relation the mapping keeps)"),
		Holed.UpM - Holed.HeightM * 0.5f < ShellSillM && Holed.UpM + Holed.HeightM * 0.5f > ShellSillM);
	TestTrue(*FString::Printf(TEXT("a holed opening on storey 1 (%.2f-%.2f m) straddles the upper sill, on the upper window"), HoledLo, HoledHi),
		HoledLo < U.SillM && HoledHi > U.SillM && HoledHi < U.HeadM && HoledLo > U.FloorM);
	const ContentionSections::FOpening Breach = ContentionSections::OpeningFor(ContentionSections::ESectionState::Breached, 1, 10);
	const float BreachLo = Mapped(House, 1, Breach.UpM - Breach.HeightM * 0.5f), BreachHi = Mapped(House, 1, Breach.UpM + Breach.HeightM * 0.5f);
	TestTrue(*FString::Printf(TEXT("a breach on storey 1 (%.2f-%.2f m) spans the upper window, inside the storey"), BreachLo, BreachHi),
		BreachLo <= U.SillM && BreachHi >= U.HeadM && BreachLo >= U.FloorM && BreachHi <= U.CeilingM);

	// Monotonic on every storey, and a sim height over the ground goes through its own storey.
	for (int32 S = 0; S < House.Storeys.Num(); ++S)
	{
		float Prev = -1000.f;
		bool bRising = true;
		for (float H = -0.5f; H <= StoreyM + 0.5f; H += 0.05f)
		{
			const float M = Mapped(House, S, H);
			bRising &= M >= Prev - KINDA_SMALL_NUMBER;
			Prev = M;
		}
		TestTrue(*FString::Printf(TEXT("storey %d never falls"), S), bRising);
	}
	TestTrue(TEXT("a sim height (decal ZM 2.8 m) maps on storey 0"), MapSimHeight(House, 2.8f, StoreyM, Out) && FMath::IsNearlyEqual(Out, Mapped(House, 0, 2.8f), Tol));
	TestTrue(TEXT("a sim height (4.5 m) maps on storey 1"), MapSimHeight(House, 4.5f, StoreyM, Out) && FMath::IsNearlyEqual(Out, Mapped(House, 1, 1.f), Tol));
	TestTrue(TEXT("a sim height under the ground stays on storey 0"), MapSimHeight(House, -0.3f, StoreyM, Out) && FMath::IsNearlyEqual(Out, -0.3f, Tol));

	// The ground the heights are read from.
	const FStoreys Raised = FromPanes(HousePanes(1234.f), 1234.f, StoreyM, 5.9f);
	TestTrue(TEXT("heights are read over GroundCm"), Raised.Storeys.Num() == 3 && FMath::IsNearlyEqual(Raised.Storeys[1].SillM, 3.88f, Tol));
	// The top storey of a model with no gable light: its head plus the shell's head room, under the wall top.
	const FStoreys TwoBands = FromPanes({Pane(1.04f, 2.07f), Pane(3.88f, 4.91f)}, 0.f, StoreyM, 5.9f);
	TestTrue(TEXT("top storey: the head plus the shell's 1.2 m, capped at the wall top"), TwoBands.Storeys.Num() == 2 && FMath::IsNearlyEqual(TwoBands.Storeys[1].CeilingM, 5.9f, Tol));
	const FStoreys Tall = FromPanes({Pane(1.04f, 2.07f), Pane(3.88f, 4.91f)}, 0.f, StoreyM, 20.f);
	TestTrue(TEXT("top storey under a high wall top: the head plus the shell's 1.2 m"), Tall.Storeys.Num() == 2 && FMath::IsNearlyEqual(Tall.Storeys[1].CeilingM, 4.91f + StoreyM - ShellHeadM, Tol));
	// A barn's high windows (farm_barn): one entry window on the ground, a band of high windows over it. Every storey stays ordered.
	const FStoreys Barn = FromPanes({Pane(1.10f, 2.15f), Pane(2.58f, 3.49f), Pane(2.58f, 3.49f)}, 0.f, StoreyM, 4.9f);
	bool bOrdered = Barn.Storeys.Num() == 2;
	for (const FStorey& S : Barn.Storeys)
	{
		bOrdered &= S.FloorM <= S.SillM && S.SillM <= S.HeadM && S.HeadM <= S.CeilingM;
	}
	TestTrue(TEXT("barn: floor <= sill <= head <= ceiling on both storeys"), bOrdered);

	// An opening's span: mapped on a storey the model has, dropped on one it does not, the sim's heights on a model with no storeys.
	float Lo = 0.f, Hi = 0.f;
	TestTrue(TEXT("span on storey 1: mapped"), MapSpan(House, 1, ShellSillM, ShellHeadM, StoreyM, Lo, Hi) == ESpan::Mapped
		&& FMath::IsNearlyEqual(Lo, 3.88f, Tol) && FMath::IsNearlyEqual(Hi, 4.91f, Tol));
	const FStoreys HalfDown = FromPanes({Pane(1.04f, 2.07f), Pane(1.10f, 2.15f)}, 0.f, StoreyM, 5.9f);
	TestTrue(TEXT("span on storey 1 of a model with only its ground floor's windows (half down): dropped"),
		MapSpan(HalfDown, 1, 0.7f, 1.3f, StoreyM, Lo, Hi) == ESpan::Dropped);
	Lo = 4.2f;
	Hi = 4.8f; // the caller's span in the sim's frame (storey 1's floor at 3.5 m)
	TestTrue(TEXT("span on a model with no storeys: the caller's sim heights, untouched"), MapSpan(FStoreys(), 1, 0.7f, 1.3f, StoreyM, Lo, Hi) == ESpan::SimKept
		&& Lo == 4.2f && Hi == 4.8f);
	TestTrue(TEXT("a dropped span leaves the caller's heights untouched"), MapSpan(HalfDown, 1, 0.7f, 1.3f, StoreyM, Lo, Hi) == ESpan::Dropped
		&& Lo == 4.2f && Hi == 4.8f);

	TestTrue(TEXT("no panes: no storeys (marks keep the sim's heights)"), FromPanes({}, 0.f, StoreyM, 5.9f).IsEmpty());
	TestTrue(TEXT("a sim storey with no room over the shell's window: no storeys"), FromPanes(HousePanes(), 0.f, 2.f, 5.9f).IsEmpty());
	TestFalse(TEXT("an empty model maps nothing"), MapHeight(FStoreys(), 0, 1.f, StoreyM, Out));
	TestFalse(TEXT("a zero storey maps nothing"), MapSimHeight(House, 1.f, 0.f, Out));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionModelStoreysModelsTest, "Contention.ModelStoreys.Models",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionModelStoreysModelsTest::RunTest(const FString&)
{
	// For every map 01 model with window sockets (intact, and the half-down models of #1226): each of the sim's storeys its building
	// keeps in the model's state (all of them intact; FloorsKept of state 3's rule on a half-down model, which keeps only its ground
	// floor's windows) maps onto a storey of the model, inside the model's wall height, with the shell's window on the model's window
	// band. The panes are read as AContentionMapView reads them (the model sunk GroundSinkM, heights over the ground the marks are
	// drawn from). Skipped without Content/ (CI): the log says so.
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	const simcore::MapLoadResult Map = simcore::loadMapFile(
		TCHAR_TO_UTF8(*FPaths::Combine(DataDir, TEXT("maps"), TEXT("greybox_01"), TEXT("map.json"))), Data.tables.terrain);
	FString PlanText, Error;
	ContentionDressing::FPlan Plan;
	if (!TestTrue(TEXT("data, map and plan load"), Data.ok() && Map.ok() && Data.tables.combat && Data.tables.combat->buildingDamage.enabled()
			&& FFileHelper::LoadFileToString(PlanText, *FPaths::Combine(DataDir, TEXT("maps"), TEXT("greybox_01"), TEXT("dressing.json")))
			&& ContentionDressing::ParsePlan(PlanText, Plan, Error)))
	{
		return false;
	}
	const float SimStoreyM = static_cast<float>(Data.tables.combat->garrison.floorHeightM);
	const int32 MaxFloors = FMath::Max(1, Data.tables.combat->garrison.maxFloors);
	const simcore::BuildingStateRule& HalfDown = Data.tables.combat->buildingDamage.state(ContentionBuildingMesh::StatePartial); // the half-down models' state
	const float GroundCm = ContentionMapMesh::GroundLiftCm; // the building's ground at 0, marks drawn GroundLiftCm over it
	int32 Checked = 0, StoreysMapped = 0;
	for (const simcore::MapBuilding& B : Map.map->buildings)
	{
		const FString Id = UTF8_TO_TCHAR(B.id.c_str());
		const ContentionDressing::FBuildingPlan* Look = Plan.Buildings.Find(Id);
		TArray<FVector2f> Polygon;
		for (const simcore::MapPoint& P : B.polygon)
		{
			Polygon.Emplace(static_cast<float>(P.x), static_cast<float>(P.y));
		}
		const int32 Floors = FMath::Clamp(FMath::FloorToInt(static_cast<float>(B.heightM) / SimStoreyM), 1, MaxFloors); // FBuildingSpec::Floors
		float EavesM = 0.f;
		for (int32 P = 0; Look && P < Look->Massing.Parts.Num(); ++P)
		{
			EavesM = FMath::Max(EavesM, Look->Massing.Parts[P].EavesM);
		}
		const float WallTopM = EavesM - ContentionBuildingModel::GroundSinkM - GroundCm / ContentionCoords::CmPerMetre;
		const int32 HalfFloors = ContentionBuildingMesh::FloorsKept(Floors, HalfDown.floorsLost, HalfDown.floorsCap);
		for (const TPair<FString, int32>& Entry : {TPair<FString, int32>(ContentionBuildingModel::MeshPath(Id), Floors),
				 TPair<FString, int32>(ContentionBuildingModel::MeshPath(Id, ContentionBuildingMesh::StatePartial, ContentionBuildingModel::HalfLow), HalfFloors),
				 TPair<FString, int32>(ContentionBuildingModel::MeshPath(Id, ContentionBuildingMesh::StatePartial, ContentionBuildingModel::HalfHigh), HalfFloors)})
		{
			const FString& Path = Entry.Key;
			const int32 Kept = Entry.Value;
			const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
			if (!Mesh)
			{
				continue;
			}
			const FTransform Placement = ContentionBuildingModel::PlacementFor(Polygon, -ContentionBuildingModel::GroundSinkM);
			TArray<ContentionGarrisonWindows::FPane> Panes;
			for (int32 I = 0; I < ContentionGarrisonWindows::MaxSockets; ++I)
			{
				const UStaticMeshSocket* Socket = Mesh->FindSocket(FName(*FString::Printf(TEXT("%s%02d"), ContentionGarrisonWindows::SocketPrefix, I)));
				if (!Socket)
				{
					break;
				}
				Panes.Add(ContentionGarrisonWindows::PaneFromSocket(FTransform(Socket->RelativeRotation, Socket->RelativeLocation, Socket->RelativeScale) * Placement));
			}
			if (Panes.IsEmpty())
			{
				continue; // its sockets not written here
			}
			const FString Name = FPaths::GetBaseFilename(Path);
			const FStoreys Model = FromPanes(Panes, GroundCm, SimStoreyM, WallTopM);
			FString Line;
			for (const FStorey& S : Model.Storeys)
			{
				Line += FString::Printf(TEXT(" [%.2f %.2f-%.2f %.2f]"), S.FloorM, S.SillM, S.HeadM, S.CeilingM);
			}
			AddInfo(FString::Printf(TEXT("%s: %d panes, %d sim storeys kept, wall top %.2f m; model storeys [floor sill-head ceiling]:%s"), *Name, Panes.Num(), Kept,
				WallTopM, *Line));
			for (int32 S = 0; S < Kept; ++S)
			{
				const FString What = FString::Printf(TEXT("%s sim storey %d"), *Name, S);
				float Floor = 0.f, Top = 0.f, Mid = 0.f;
				if (!TestTrue(*(What + TEXT(" has a storey of the model")), MapHeight(Model, S, 0.f, SimStoreyM, Floor) && MapHeight(Model, S, SimStoreyM, SimStoreyM, Top)
						&& MapHeight(Model, S, (ShellSillM + ShellHeadM) * 0.5f, SimStoreyM, Mid)))
				{
					continue;
				}
				const FStorey& On = Model.Storeys[S];
				TestTrue(*FString::Printf(TEXT("%s maps inside the model's wall height (%.2f-%.2f m, wall top %.2f m)"), *What, Floor, Top, WallTopM),
					Floor >= -0.01f && Top <= WallTopM + 0.01f);
				TestTrue(*FString::Printf(TEXT("%s: the shell's window maps onto the model's window band (%.2f m in %.2f-%.2f m)"), *What, Mid, On.SillM, On.HeadM),
					Mid >= On.SillM && Mid <= On.HeadM);
				++StoreysMapped;
			}
			++Checked;
		}
	}
	AddInfo(FString::Printf(TEXT("%d map 01 models with window sockets, %d sim storeys mapped%s"), Checked, StoreysMapped,
		Checked == 0 ? TEXT(" (skipped: models or their Window_ sockets not imported here)") : TEXT("")));
	return true;
}

#endif
