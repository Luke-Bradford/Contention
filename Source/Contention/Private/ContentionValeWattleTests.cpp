#include "ContentionValeWattle.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/map.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>/Contention.uproject -ExecCmds="Automation RunTests Contention.ValeWattle;Quit" -unattended
// -nullrhi -nosplash -log
// Codex's Wattle916Kit on Brodek Vale (#1230): which meshes the kit replaces, the sheared piece the breach loader picks for a blown
// hedge cell, and (when the kit is imported) that the piece it picks for hedge_39's opening is a sheared mesh of the kit.

using namespace ContentionValeWattle;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionValeWattleNamesTest, "Contention.ValeWattle.Names",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionValeWattleNamesTest::RunTest(const FString&)
{
	// The kit replaces the dressing's seven hedge-mass plants and the three sheared pieces; nothing else.
	for (const TCHAR* N : {TEXT("hedge_0"), TEXT("hedge_3"), TEXT("hedge_6"), TEXT("hedge_cut_0"), TEXT("hedge_cut_2")})
	{
		TestEqual(*FString::Printf(TEXT("%s is the kit's"), N), KitName(N), FName(*(FString(TEXT("wattle_")) + N)));
	}
	for (const TCHAR* N : {TEXT("hedge_7"), TEXT("hedge_cut_3"), TEXT("hedge_standard"), TEXT("hedge_mass"), TEXT("tree_oak_0"),
			 TEXT("grass_0"), TEXT("wattle_hedge_0")})
	{
		TestTrue(*FString::Printf(TEXT("%s is not in the kit"), N), KitName(N).IsNone());
	}
	TestTrue(TEXT("a kit name"), IsKit(TEXT("wattle_hedge_4")) && IsKit(TEXT("wattle_hedge_cut_1")));
	TestFalse(TEXT("a dressing name is not"), IsKit(TEXT("hedge_4")));
	TestFalse(TEXT("a Bough name is not"), IsKit(TEXT("bough_tree_oak_0")));
	TestEqual(TEXT("path"), MeshPath(TEXT("wattle_hedge_4")), FString(TEXT("/Game/Environment/Vale/Wattle/SM_hedge_4.SM_hedge_4")));
	TestEqual(TEXT("sheared path"), MeshPath(TEXT("wattle_hedge_cut_1")),
		FString(TEXT("/Game/Environment/Vale/Wattle/SM_hedge_cut_1.SM_hedge_cut_1")));
	TestTrue(TEXT("no path for a dressing name"), MeshPath(TEXT("hedge_4")).IsEmpty());
	// The hedge-mass sections, either set's; never a sheared piece or another hedge_ name.
	for (const TCHAR* N : {TEXT("hedge_0"), TEXT("hedge_6"), TEXT("wattle_hedge_0"), TEXT("wattle_hedge_6")})
	{
		TestTrue(*FString::Printf(TEXT("%s is a section"), N), IsSection(N));
	}
	for (const TCHAR* N : {TEXT("hedge_standard"), TEXT("hedge_7"), TEXT("hedge_cut_0"), TEXT("wattle_hedge_cut_2"), TEXT("wattle_hedge_standard"),
			 TEXT("tree_oak_0"), TEXT("bough_shrub_0")})
	{
		TestFalse(*FString::Printf(TEXT("%s is not a section"), N), IsSection(N));
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionValeWattleBreachPickTest, "Contention.ValeWattle.BreachPick",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionValeWattleBreachPickTest::RunTest(const FString&)
{
	// The breach loader's pick (SyncBreaches calls BreachMesh): with the kit on, a sheared kit piece for every cell; off, the dressing
	// name it always used ((x + 2y) mod 3, unchanged for the other maps).
	for (int32 Y = 0; Y < 4; ++Y)
	{
		for (int32 X = 0; X < 4; ++X)
		{
			const FName Off = BreachMesh(FIntPoint(X, Y), false);
			const FName On = BreachMesh(FIntPoint(X, Y), true);
			TestEqual(*FString::Printf(TEXT("(%d, %d) off: the dressing piece"), X, Y), Off,
				FName(*FString::Printf(TEXT("hedge_cut_%d"), (X + 2 * Y) % 3)));
			TestEqual(*FString::Printf(TEXT("(%d, %d) on: the kit's sheared piece"), X, Y), On, KitName(Off));
			TestTrue(*FString::Printf(TEXT("(%d, %d) on: a kit name"), X, Y), IsKit(On) && On.ToString().Contains(TEXT("_cut_")));
		}
	}
	// Three cells of a straight cut, along x or along y, are three different pieces.
	for (const FIntPoint Step : {FIntPoint(1, 0), FIntPoint(0, 1)})
	{
		TSet<FName> Seen;
		for (int32 K = 0; K < 3; ++K)
		{
			Seen.Add(BreachMesh(FIntPoint(245, 248) + Step * K, true));
		}
		TestEqual(*FString::Printf(TEXT("a three-cell cut along (%d, %d): three pieces"), Step.X, Step.Y), Seen.Num(), 3);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionValeWattleOpeningTest, "Contention.ValeWattle.Opening",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionValeWattleOpeningTest::RunTest(const FString&)
{
	// hedge_39's opening on Brodek Vale (docs/art/vale-hedge.md: the charge opens cells (245..247, 248)): each cell is a hedge cell of
	// the sim's grid (what SyncBreaches checks before drawing a cut), and the mesh the loader picks for it with the kit on is a
	// sheared piece of the imported kit, one slot in the Thorn material, far lighter than a standing section. Skipped (with a note)
	// where the kit is not imported.
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	const simcore::MapLoadResult Map = simcore::loadMapFile(
		TCHAR_TO_UTF8(*FPaths::Combine(DataDir, TEXT("maps"), TEXT("brodek_vale"), TEXT("map.json"))), Data.tables.terrain);
	if (!TestTrue(TEXT("data and Vale load"), Data.ok() && Map.ok()))
	{
		return false;
	}
	const simcore::GameplayGrid& Grid = Map.map->grid;
	const UStaticMesh* Standing =
		LoadObject<UStaticMesh>(nullptr, *MeshPath(KitName(TEXT("hedge_0"))), nullptr, LOAD_NoWarn | LOAD_Quiet);
	TSet<FName> Picked;
	for (int32 X = 245; X <= 247; ++X)
	{
		const FIntPoint Cell(X, 248);
		TestTrue(*FString::Printf(TEXT("(%d, 248) is a hedge cell"), X),
			Grid.inBounds(X, 248) && Grid.featureAt(static_cast<uint32>(X), 248u) == simcore::Feature::Hedge);
		const FName Mesh = BreachMesh(Cell, true);
		Picked.Add(Mesh);
		const UStaticMesh* Cut = LoadObject<UStaticMesh>(nullptr, *MeshPath(Mesh), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Cut || !Standing)
		{
			// A checkout with Vale's other assets must have the kit too; one without Vale's Content skips (CI has no Content/).
			if (FPaths::DirectoryExists(FPaths::ProjectContentDir() / TEXT("Environment/Vale")))
			{
				AddError(FString::Printf(TEXT("%s: Vale is imported but the Wattle kit is not (tools/unreal/import_vale_wattle.py)"),
					*Mesh.ToString()));
				return false;
			}
			AddInfo(TEXT("no Vale content here; the Wattle kit check is skipped"));
			return true;
		}
		TestTrue(*FString::Printf(TEXT("%s: in the kit's folder"), *Mesh.ToString()),
			Cut->GetPathName().StartsWith(FString(Folder) + TEXT("/SM_hedge_cut_")));
		TestEqual(*FString::Printf(TEXT("%s: one slot"), *Mesh.ToString()), Cut->GetStaticMaterials().Num(), 1);
		const UMaterialInterface* Thorn = Cut->GetMaterial(0);
		TestTrue(*FString::Printf(TEXT("%s: the Thorn material"), *Mesh.ToString()),
			Thorn && Thorn->GetPathName() == FString(Folder) + TEXT("/M_ValeThorn.M_ValeThorn"));
		// wattle_cut.json: 634 or 346 triangles; a standing section has 3,807 to 3,888
		TestTrue(*FString::Printf(TEXT("%s: sheared (low and light)"), *Mesh.ToString()),
			Cut->GetNumTriangles(0) < Standing->GetNumTriangles(0) / 4 && Cut->GetBoundingBox().Max.Z < 40.0);
	}
	TestEqual(TEXT("three pieces in the opening"), Picked.Num(), 3);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
