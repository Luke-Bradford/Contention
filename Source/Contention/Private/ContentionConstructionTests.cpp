#include "ContentionConstruction.h"
#include "ContentionRuinKit.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Construction;Quit" -unattended
// -nullrhi -nosplash -log
// The construction records as the presentation reads them (#713, docs/design/construction.md 4, 7.3, 8.2, 9): every building, part
// and asset of the maps resolves, the rubble mix and the dust order, the charred-timber rule, and the ruin kit's heaps by record.

using namespace ContentionConstruction;

namespace
{
FString DataDir() { return FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data"))); }

bool LoadTable(FAutomationTestBase& Test, const TCHAR* Map, FTable& Out, TArray<FString>& Errors)
{
	FString Records, MapText, Dressing;
	const FString MapDir = FPaths::Combine(DataDir(), TEXT("maps"), Map);
	if (!FFileHelper::LoadFileToString(Records, *FPaths::Combine(DataDir(), TEXT("constructions.json")))
		|| !FFileHelper::LoadFileToString(MapText, *FPaths::Combine(MapDir, TEXT("map.json")))
		|| !FFileHelper::LoadFileToString(Dressing, *FPaths::Combine(MapDir, TEXT("dressing.json"))))
	{
		Test.AddError(FString::Printf(TEXT("data files of %s not found under %s"), Map, *DataDir()));
		return false;
	}
	return BuildTable(Records, MapText, Dressing, Out, Errors);
}

float ShareOf(TConstArrayView<FMixPart> Mix, const TCHAR* Material)
{
	for (const FMixPart& P : Mix)
	{
		if (P.Material == Material)
		{
			return P.Share;
		}
	}
	return 0.f;
}

float Total(TConstArrayView<FMixPart> Mix)
{
	float Sum = 0.f;
	for (const FMixPart& P : Mix)
	{
		Sum += P.Share;
	}
	return Sum;
}

ContentionBuildingMesh::FBuildingSpec House(int32 State, uint32 Seed)
{
	ContentionBuildingMesh::FBuildingSpec S;
	S.Id = TEXT("record_house");
	S.Look = TEXT("house_rendered");
	S.Polygon = {{476, 460}, {498, 460}, {498, 472}, {476, 472}};
	S.HeightM = 7.f;
	S.Floors = 2;
	S.StoreyM = 3.5f;
	S.Seed = Seed;
	S.State = State;
	S.FloorsKept = 1;
	return S;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionConstructionMapsTest, "Contention.Construction.Maps",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionConstructionMapsTest::RunTest(const FString&)
{
	// Map 01 (greybox_01, the slice): every building and every shed, wall, pier and fence asset resolves to a construction.
	FTable Table;
	TArray<FString> Errors;
	if (!TestTrue(TEXT("map 01's table reads"), LoadTable(*this, TEXT("greybox_01"), Table, Errors)))
	{
		return false;
	}
	for (const FString& E : Errors)
	{
		AddError(FString::Printf(TEXT("greybox_01: %s"), *E));
	}
	TestEqual(TEXT("map 01: 15 buildings"), Table.Buildings.Num(), 15);
	for (const TCHAR* Asset : {TEXT("garden_shed"), TEXT("garage"), TEXT("privy"), TEXT("hen_house"), TEXT("lean_to"), TEXT("bus_shelter"),
			 TEXT("wall_fieldstone"), TEXT("wall_brick_garden"), TEXT("wall_churchyard"), TEXT("wall_pier"), TEXT("fence_garden")})
	{
		TestNotNull(*FString::Printf(TEXT("asset %s has a construction"), Asset), Table.Asset(Asset));
	}
	// 9.1's structure walls (the slot wall of floor 0): spot checks of each kind of build.
	const auto Structure = [&](const TCHAR* Id) {
		const FConstruction* C = Table.Building(Id);
		return C ? StructureWall(Table.Records, *C) : FString();
	};
	TestEqual(TEXT("village_house_1 brick_380"), Structure(TEXT("village_house_1")), FString(TEXT("brick_380")));
	TestEqual(TEXT("farm_barn brick_250 (base)"), Structure(TEXT("farm_barn")), FString(TEXT("brick_250")));
	TestEqual(TEXT("farm_shed boards (1.0 m >= 0.6 m)"), Structure(TEXT("farm_shed")), FString(TEXT("boards_on_frame")));
	TestEqual(TEXT("village_workshop block_200"), Structure(TEXT("village_workshop")), FString(TEXT("block_200")));
	TestEqual(TEXT("village_church brick_600"), Structure(TEXT("village_church")), FString(TEXT("brick_600")));
	// Parts: one per dressing part, the shop's store with its own roof, the rest of the shop as the map says.
	const TArray<FConstruction>* Shop = Table.Parts.Find(TEXT("village_shop"));
	if (TestNotNull(TEXT("the shop has parts"), Shop) && TestEqual(TEXT("two shop parts"), Shop->Num(), 2))
	{
		TestEqual(TEXT("shop main roof"), (*Shop)[0].Roof, FString(TEXT("felt_on_slab")));
		TestEqual(TEXT("shop store roof"), (*Shop)[1].Roof, FString(TEXT("steel_sheet_on_timber")));
		TestEqual(TEXT("shop store walls"), (*Shop)[1].Walls, FString(TEXT("brick_250")));
		TestEqual(TEXT("shop store keeps the skin"), (*Shop)[1].Skin, FString(TEXT("cement_render")));
	}
	for (const TPair<FString, FConstruction>& B : Table.Buildings)
	{
		TestEqual(*FString::Printf(TEXT("%s: the mix sums to 1"), *B.Key), Total(BuildingMix(Table, B.Key)), 1.f, 1e-4f);
	}

	// The Vale (the second battle map) resolves too.
	FTable Vale;
	TArray<FString> ValeErrors;
	if (TestTrue(TEXT("Brodek Vale's table reads"), LoadTable(*this, TEXT("brodek_vale"), Vale, ValeErrors)))
	{
		for (const FString& E : ValeErrors)
		{
			AddError(FString::Printf(TEXT("brodek_vale: %s"), *E));
		}
		TestEqual(TEXT("Vale: 45 buildings"), Vale.Buildings.Num(), 45);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionConstructionLooksTest, "Contention.Construction.Looks",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionConstructionLooksTest::RunTest(const FString&)
{
	// Every material of constructions.json has a look (7.1), with dust exactly when its record has dust.
	FString Text;
	FRecords Records;
	FString Error;
	if (!TestTrue(TEXT("constructions.json loads"), FFileHelper::LoadFileToString(Text, *FPaths::Combine(DataDir(), TEXT("constructions.json"))))
		|| !TestTrue(*FString::Printf(TEXT("parses (%s)"), *Error), ParseRecords(Text, Records, Error)))
	{
		return false;
	}
	TestEqual(TEXT("sixteen materials"), Records.Materials.Num(), 16);
	for (const TPair<FString, FMaterialRecord>& M : Records.Materials)
	{
		FLook Look;
		if (TestTrue(*FString::Printf(TEXT("%s has a look"), *M.Key), LookOf(M.Key, Look)))
		{
			TestEqual(*FString::Printf(TEXT("%s: dust drawn exactly when the record has dust"), *M.Key), Look.Dust.A > 0,
				!M.Value.Dust.IsEmpty() && M.Value.Dust != TEXT("none"));
		}
	}
	FLook Brick;
	LookOf(TEXT("brick"), Brick);
	TestTrue(TEXT("brick heaps are the brick kit"), Brick.Family == ContentionRuinKit::EFamily::Brick);
	TestTrue(TEXT("brick heaps keep the kit's colour"), Brick.Tint.Equals(FLinearColor::White));
	FLook Unknown;
	TestFalse(TEXT("an unknown id has no look"), LookOf(TEXT("cardboard"), Unknown));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionConstructionRulesTest, "Contention.Construction.Rules",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionConstructionRulesTest::RunTest(const FString&)
{
	FTable Table;
	TArray<FString> Errors;
	if (!LoadTable(*this, TEXT("greybox_01"), Table, Errors))
	{
		return false;
	}
	const FRecords& R = Table.Records;
	const auto Con = [&](const TCHAR* Id) { return Table.Building(Id) ? *Table.Building(Id) : FConstruction(); };

	// 7.3: 70 % structure, 20 % roof covering, 10 % frame and floor (a brick house's rafters and joists are both timber_frame).
	const TArray<FMixPart> House = RubbleMix(R, Con(TEXT("village_house_1")));
	TestEqual(TEXT("house: brick 70 %"), ShareOf(House, TEXT("brick")), 0.7f, 1e-4f);
	TestEqual(TEXT("house: pantile 20 %"), ShareOf(House, TEXT("clay_pantile")), 0.2f, 1e-4f);
	TestEqual(TEXT("house: timber 10 %"), ShareOf(House, TEXT("timber_frame")), 0.1f, 1e-4f);
	if (TestEqual(TEXT("house: three materials"), House.Num(), 3))
	{
		TestEqual(TEXT("house: brick first"), House[0].Material, FString(TEXT("brick")));
	}
	// The farm shed: boards (its structure wall is the board course), felt, the frame and the roof's timber.
	const TArray<FMixPart> Shed = RubbleMix(R, Con(TEXT("farm_shed")));
	TestEqual(TEXT("shed: boards 70 %"), ShareOf(Shed, TEXT("timber_boards")), 0.7f, 1e-4f);
	TestEqual(TEXT("shed: felt 20 %"), ShareOf(Shed, TEXT("roofing_felt")), 0.2f, 1e-4f);
	TestEqual(TEXT("shed: frame 10 %"), ShareOf(Shed, TEXT("timber_frame")), 0.1f, 1e-4f);
	// The workshop has no floors: its 10 % is the roof's timber alone.
	const TArray<FMixPart> Workshop = RubbleMix(R, Con(TEXT("village_workshop")));
	TestEqual(TEXT("workshop: block 70 %"), ShareOf(Workshop, TEXT("concrete_block")), 0.7f, 1e-4f);
	TestEqual(TEXT("workshop: fibre cement 20 %"), ShareOf(Workshop, TEXT("fibre_cement_sheet")), 0.2f, 1e-4f);
	TestEqual(TEXT("workshop: timber 10 %"), ShareOf(Workshop, TEXT("timber_frame")), 0.1f, 1e-4f);
	// A wall with no roof and no frame: all of it the structure (the other shares spread over it).
	const FConstruction* Fieldstone = Table.Asset(TEXT("wall_fieldstone"));
	if (!TestNotNull(TEXT("wall_fieldstone has a construction"), Fieldstone))
	{
		return false;
	}
	const TArray<FMixPart> Wall = RubbleMix(R, *Fieldstone);
	TestEqual(TEXT("fieldstone wall: one material"), Wall.Num(), 1);
	TestEqual(TEXT("fieldstone wall: all fieldstone"), ShareOf(Wall, TEXT("fieldstone")), 1.f, 1e-4f);
	// The shop's parts: the main range's slab roof and the store's steel sheets share the covering.
	const TArray<FMixPart> Shop = BuildingMix(Table, TEXT("village_shop"));
	TestEqual(TEXT("shop: brick 70 %"), ShareOf(Shop, TEXT("brick")), 0.7f, 1e-4f);
	TestEqual(TEXT("shop: felt 10 %"), ShareOf(Shop, TEXT("roofing_felt")), 0.1f, 1e-4f);
	TestEqual(TEXT("shop: steel sheet 10 %"), ShareOf(Shop, TEXT("steel_sheet")), 0.1f, 1e-4f);
	// Pick: cumulative shares, the last for U at or past 1.
	TestEqual(TEXT("pick 0.69 -> brick"), PickMaterial(House, 0.69f), FString(TEXT("brick")));
	TestEqual(TEXT("pick 0.71 -> pantile"), PickMaterial(House, 0.71f), FString(TEXT("clay_pantile")));
	TestEqual(TEXT("pick 0.95 -> timber"), PickMaterial(House, 0.95f), FString(TEXT("timber_frame")));
	TestEqual(TEXT("pick 1 -> the last"), PickMaterial(House, 1.f), FString(TEXT("timber_frame")));
	TestEqual(TEXT("pick from nothing"), PickMaterial({}, 0.5f), FString());

	// 7.3 dust: the skin's colour first, then the structure's; a barn has no skin; the shed's board course wears tar.
	TestTrue(TEXT("house dust"), DustOrder(R, Con(TEXT("village_house_1"))) == TArray<FString>({TEXT("lime_render"), TEXT("brick")}));
	TestTrue(TEXT("barn dust"), DustOrder(R, Con(TEXT("farm_barn"))) == TArray<FString>({TEXT("brick")}));
	TestTrue(TEXT("shed dust"), DustOrder(R, Con(TEXT("farm_shed"))) == TArray<FString>({TEXT("tar_coat"), TEXT("timber_boards")}));
	TestTrue(TEXT("church dust"), DustOrder(R, Con(TEXT("village_church"))) == TArray<FString>({TEXT("whitewash_render"), TEXT("brick")}));

	// 8.2: charred timber where the roof's or the floors' structure burns.
	TestTrue(TEXT("house: timber roof and floors"), TimberRoofOrFloor(R, Con(TEXT("village_house_1"))));
	TestTrue(TEXT("cottage: timber roof, no floors"), TimberRoofOrFloor(R, Con(TEXT("village_cottage"))));
	TestFalse(TEXT("shop: slab roof and slab floor"), TimberRoofOrFloor(R, Con(TEXT("village_shop"))));

	// Merge: a part's key replaces its building's; an upper course comes with its height and skin.
	FConstruction Base = Con(TEXT("farm_barn"));
	FConstruction Over;
	Over.Walls = TEXT("brick_380");
	const FConstruction Wing = Merge(Base, Over);
	TestEqual(TEXT("merge: walls replaced"), Wing.Walls, FString(TEXT("brick_380")));
	TestEqual(TEXT("merge: roof kept"), Wing.Roof, Base.Roof);
	TestEqual(TEXT("merge: upper course kept"), Wing.UpperWalls, Base.UpperWalls);
	Over.UpperWalls = TEXT("brick_250");
	Over.UpperFromM = 4.f;
	const FConstruction Raised = Merge(Base, Over);
	TestEqual(TEXT("merge: upper_from_m with upper_walls"), Raised.UpperFromM, 4.f);
	TestTrue(TEXT("merge: upper_skin with upper_walls"), Raised.UpperSkin.IsEmpty());

	// Check: what does not resolve is named.
	FConstruction Bad = Con(TEXT("village_house_1"));
	Bad.Roof = TEXT("thatch");
	Bad.Skin = TEXT("brick"); // a structure material is no skin
	TArray<FString> Problems;
	Check(R, Bad, TEXT("test"), Problems);
	TestEqual(TEXT("two problems"), Problems.Num(), 2);
	TestTrue(TEXT("names the roof"), Problems.Contains(TEXT("test: roof thatch")));
	TestTrue(TEXT("names the skin"), Problems.Contains(TEXT("test: skin brick")));
	TestEqual(TEXT("log words"), Describe(Base), FString(TEXT("walls brick_250 / boards_on_frame from 2.5 m, roof steel_sheet_on_timber, floors timber_joists, skin -")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionConstructionHeapsTest, "Contention.Construction.Heaps",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionConstructionHeapsTest::RunTest(const FString&)
{
	using namespace ContentionRuinKit;
	// A record's heaps: every heap carries a material of the mix, in that material's family; the shares come out near the mix's.
	FRecordLook Record;
	Record.Mix = {{TEXT("brick"), EFamily::Brick, 0.7f}, {TEXT("clay_pantile"), EFamily::Brick, 0.2f}, {TEXT("timber_frame"), EFamily::Stone, 0.1f}};
	int32 Heaps = 0, Brick = 0, Timber = 0;
	for (uint32 Seed = 1; Seed <= 40; ++Seed)
	{
		for (const FPiece& P : PlanRuin(House(ContentionBuildingMesh::StateRuined, Seed), EFamily::Render, &Record).Pieces)
		{
			if (!P.Id.Contains(TEXT("_rubble_")))
			{
				TestTrue(*FString::Printf(TEXT("%s carries no material"), *P.Id), P.Material.IsNone());
				continue;
			}
			++Heaps;
			Brick += P.Material == TEXT("brick") ? 1 : 0;
			Timber += P.Material == TEXT("timber_frame") ? 1 : 0;
			const bool bStone = P.Material == TEXT("timber_frame");
			TestTrue(*FString::Printf(TEXT("%s is in its material's family"), *P.Id),
				P.Id.StartsWith(bStone ? TEXT("r14_stone_") : TEXT("r14_brick_")));
		}
	}
	if (TestTrue(TEXT("ruins have heaps"), Heaps > 200))
	{
		TestEqual(TEXT("brick share near 70 %"), static_cast<float>(Brick) / Heaps, 0.7f, 0.06f);
		TestEqual(TEXT("timber share near 10 %"), static_cast<float>(Timber) / Heaps, 0.1f, 0.05f);
	}
	// 8.2: the roof bays are burnt timber only when the record's timbers burnt; without a record, state 4's are burnt as before.
	const auto Count = [](const FPlan& Plan, const TCHAR* Name) {
		int32 N = 0;
		for (const FPiece& P : Plan.Pieces)
		{
			N += P.Id.EndsWith(Name) ? 1 : 0;
		}
		return N;
	};
	const FPlan Unburnt = PlanRuin(House(ContentionBuildingMesh::StateRuined, 7), EFamily::Render, &Record);
	TestEqual(TEXT("unburnt ruin: no burnt bay"), Count(Unburnt, TEXT("_roof_burnt")), 0);
	TestTrue(TEXT("unburnt ruin: sagged bays"), Count(Unburnt, TEXT("_roof_sagged")) > 0);
	Record.bCharred = true;
	const FPlan Burnt = PlanRuin(House(ContentionBuildingMesh::StateStructural, 7), EFamily::Render, &Record);
	TestTrue(TEXT("burnt shell: burnt bays"), Count(Burnt, TEXT("_roof_burnt")) > 0);
	TestEqual(TEXT("burnt shell: no sagged bay"), Count(Burnt, TEXT("_roof_sagged")), 0);
	const FPlan Before = PlanRuin(House(ContentionBuildingMesh::StateRuined, 7), EFamily::Render);
	TestTrue(TEXT("no record: state 4 burnt as before"), Count(Before, TEXT("_roof_burnt")) > 0);
	for (const FPiece& P : Before.Pieces)
	{
		TestTrue(TEXT("no record: no heap material"), P.Material.IsNone());
	}
	// The record changes only what heaps are made of: the same pieces stand in the same places.
	Record.bCharred = false;
	const FPlan WithRecord = PlanRuin(House(ContentionBuildingMesh::StateStructural, 9), EFamily::Render, &Record);
	const FPlan Without = PlanRuin(House(ContentionBuildingMesh::StateStructural, 9), EFamily::Render);
	if (TestEqual(TEXT("the same number of pieces"), WithRecord.Pieces.Num(), Without.Pieces.Num()))
	{
		for (int32 I = 0; I < Without.Pieces.Num(); ++I)
		{
			TestTrue(TEXT("the same place"), WithRecord.Pieces[I].AtM.Equals(Without.Pieces[I].AtM, 1e-4f));
		}
	}
	return true;
}

#endif
