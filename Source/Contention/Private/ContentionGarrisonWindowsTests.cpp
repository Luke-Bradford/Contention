#include "ContentionGarrisonWindows.h"

#include "Algo/Reverse.h"
#include "ContentionBuildingModel.h"
#include "ContentionCoords.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "simcore/data.h"
#include "simcore/map.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.GarrisonWindows;Quit" -unattended
// -nullrhi -nosplash -log
// Garrisoned men at a model's drawn windows (#708): the pure rules, and (when tools/unreal/setup_building_windows.py has written the
// Window_ sockets; skipped otherwise) that every socket of a map 01 model sits on its polygon's outline, facing out of it.

using namespace ContentionGarrisonWindows;

namespace
{
FPane MakePane(float X, float Y, float OutX, float OutY, float BottomCm, float WidthM = 1.f)
{
	FPane P;
	P.AtM = FVector2f(X, Y);
	P.OutM = FVector2f(OutX, OutY);
	P.BottomCm = BottomCm;
	P.WidthM = WidthM;
	return P;
}

FSlot MakeSlot(float X, float Y, FVector2f Out, FVector2f From, FVector2f To, int32 Floor)
{
	FSlot S;
	S.CellM = FVector2f(X, Y);
	S.OutM = Out;
	S.FaceFromM = From;
	S.FaceToM = To;
	S.Floor = Floor;
	return S;
}

// The place a man gets at slot Slot when he is alone in the building (every pane free): the preference order alone decides.
FPlace Alone(TConstArrayView<FPane> Panes, TConstArrayView<FSlot> Slots, int32 Slot)
{
	FWindowBook Book{TArray<FPane>(Panes), TArray<FSlot>(Slots)};
	const FOccupant Man{1, Slot};
	Book.Update(MakeArrayView(&Man, 1));
	const FPlace* Place = Book.PlaceOf(1);
	return Place ? *Place : FPlace();
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionGarrisonWindowsRulesTest, "Contention.GarrisonWindows.Rules",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionGarrisonWindowsRulesTest::RunTest(const FString&)
{
	// A socket's world transform: at (100, -200, 300) cm, X axis turned to world +Y (sim south), 1.1 m wide and 1.0 m high.
	const FPane FromSocket = PaneFromSocket(FTransform(FRotator(0.f, 90.f, 0.f), FVector(100.f, -200.f, 300.f), FVector(1.1f, 1.f, 1.f)));
	TestTrue(TEXT("socket centre in sim metres"), FromSocket.AtM.Equals(FVector2f(1.f, 2.f), 1e-4f));
	TestTrue(TEXT("world +Y is sim south"), FromSocket.OutM.Equals(FVector2f(0.f, -1.f), 1e-4f));
	TestTrue(TEXT("bottom of the glass: centre less half the height"), FMath::IsNearlyEqual(FromSocket.BottomCm, 250.f, 0.01f));
	TestTrue(TEXT("width from scale X"), FMath::IsNearlyEqual(FromSocket.WidthM, 1.1f, 1e-4f));
	// #1226: the height too (scale Z), which the window fire's pane on a half-down model is sized by; the bottom follows it.
	const FPane Tall = PaneFromSocket(FTransform(FRotator::ZeroRotator, FVector(0.f, 0.f, 300.f), FVector(0.9f, 1.f, 1.4f)));
	TestTrue(TEXT("height from scale Z"), FMath::IsNearlyEqual(Tall.HeightM, 1.4f, 1e-4f));
	TestTrue(TEXT("a taller pane's bottom is lower"), FMath::IsNearlyEqual(Tall.BottomCm, 230.f, 0.01f));

	// Storeys by sill: the run-20 models' ground sills (104.5 cm, an entry window 109.5), first floor 387.5, gable light 631.
	const TArray<FPane> Levelled = {MakePane(0, 0, 1, 0, 387.5f), MakePane(0, 0, 1, 0, 104.5f), MakePane(0, 0, 1, 0, 631.f),
		MakePane(0, 0, 1, 0, 109.5f)};
	TestTrue(TEXT("storeys from the sills"), PaneLevels(Levelled) == TArray<int32>({1, 0, 2, 0}));

	// An L in plan: a house whose north wall is y = 6 (x 0..10) behind a one-storey wing whose north wall is y = 4 (x 10..20).
	// Panes: the house's wall at x 2 and 7 on both storeys; the wing's wall at x 15, ground storey only; none facing east.
	const FVector2f North(0.f, 1.f);
	const TArray<FPane> Panes = {
		MakePane(2.f, 5.72f, 0, 1, 104.5f),  // 0
		MakePane(7.f, 5.72f, 0, 1, 104.5f),  // 1
		MakePane(2.f, 5.72f, 0, 1, 387.5f),  // 2
		MakePane(7.f, 5.72f, 0, 1, 387.5f),  // 3
		MakePane(15.f, 3.72f, 0, 1, 104.5f), // 4
		MakePane(-0.28f, 2.f, -1, 0, 104.5f), // 5: the west wall's one pane
	};
	const FVector2f HouseA(0.f, 6.f), HouseB(10.f, 6.f), WingA(10.f, 4.f), WingB(20.f, 4.f);
	const TArray<FSlot> Slots = {
		MakeSlot(3.f, 5.f, North, HouseA, HouseB, 0),   // 0: house wall, ground: pane 0 (on its wall, its storey)
		MakeSlot(9.f, 5.f, North, HouseA, HouseB, 1),   // 1: house wall, first floor: pane 3
		MakeSlot(11.f, 3.f, North, WingA, WingB, 1),    // 2: wing wall, first floor (the wing has none): the house's pane 3 (facing, storey)
		MakeSlot(15.f, 3.f, North, WingA, WingB, 0),    // 3: wing wall, ground: pane 4
		MakeSlot(19.f, 3.f, FVector2f(1.f, 0.f), FVector2f(20.f, 0.f), FVector2f(20.f, 4.f), 0), // 4: east wall, no east pane: pane 4 (storey)
		MakeSlot(13.f, 3.f, North, WingA, WingB, 2),    // 5: no storey 2 anywhere: on its wall line at the nearest storey, pane 4
		MakeSlot(1.f, 1.f, FVector2f(0.f, -1.f), FVector2f(20.f, 0.f), FVector2f(0.f, 0.f), 0), // 6: south wall, no south pane: the
		                                                                                     // west pane (near) beats the north ones
	};
	TArray<FPlace> Places;
	for (int32 S = 0; S < Slots.Num(); ++S)
	{
		Places.Add(Alone(Panes, Slots, S));
	}
	TestEqual(TEXT("own wall, own storey"), Places[0].Pane, 0);
	TestEqual(TEXT("  found first"), Places[0].Tier, 1);
	TestEqual(TEXT("first floor of the house"), Places[1].Pane, 3);
	TestEqual(TEXT("wing first floor: the house's window facing the same way"), Places[2].Pane, 3);
	TestEqual(TEXT("  found second"), Places[2].Tier, 2);
	TestEqual(TEXT("wing ground floor"), Places[3].Pane, 4);
	TestEqual(TEXT("east wall without panes: nearest at its storey"), Places[4].Pane, 4);
	TestEqual(TEXT("  found fourth"), Places[4].Tier, 4);
	TestEqual(TEXT("no such storey: its own wall's nearest storey"), Places[5].Pane, 4);
	TestEqual(TEXT("  found third"), Places[5].Tier, 3);
	// Slots 4 and 6 both have no pane facing their way: distance picks, in two different directions (east slot -> a north pane,
	// south slot -> the west pane), so facing alone cannot pass (review lesson 88).
	TestEqual(TEXT("south wall without panes: the nearest, the west one"), Places[6].Pane, 5);
	TestEqual(TEXT("  found fourth"), Places[6].Tier, 4);

	// A pane alone: the man at its centre (spot 0), StandOutM out of the glass, feet FeetUnderSillM under the sill.
	TestEqual(TEXT("alone: the first spot"), Places[0].Spot, 0);
	TestTrue(TEXT("alone at the pane's centre"), Places[0].AtM.Equals(FVector2f(2.f, 5.72f + StandOutM), 1e-4f));
	TestTrue(TEXT("feet under the sill"), FMath::IsNearlyEqual(Places[0].FeetCm, 104.5f - FeetUnderSillM * 100.f, 0.01f));
	// The socket names are the importer's (tools/unreal/building_r20.py): its prefix and its cap, read from the file as text.
	FString Importer;
	if (TestTrue(TEXT("building_r20.py read"), FFileHelper::LoadFileToString(Importer,
			*FPaths::Combine(FPaths::ProjectDir(), TEXT("tools"), TEXT("unreal"), TEXT("building_r20.py")))))
	{
		TestTrue(TEXT("same socket prefix as the importer"),
			Importer.Contains(FString::Printf(TEXT("WINDOW_SOCKET = \"%s\""), SocketPrefix)));
		TestTrue(TEXT("same socket cap as the importer"), Importer.Contains(FString::Printf(TEXT("MAX_WINDOWS = %d "), MaxSockets)));
	}
	// No panes: nobody is placed (the game keeps the shell's placement).
	FWindowBook Empty{TArray<FPane>(), TArray<FSlot>(Slots)};
	const FOccupant Man{1, 0};
	TestFalse(TEXT("no panes: nothing changes"), Empty.Update(MakeArrayView(&Man, 1)));
	TestTrue(TEXT("no panes, no place"), Empty.PlaceOf(1) == nullptr && Empty.MenInside() == 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionGarrisonWindowsBookTest, "Contention.GarrisonWindows.Book",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionGarrisonWindowsBookTest::RunTest(const FString&)
{
	// #1202. A house 10 m by 6 m: three ground-storey panes on its north wall (y = 6) at x 2, 5 and 8, one on its south wall (y = 0)
	// at x 5, each 1.2 m wide. Slots 0-4: the north wall's ground-floor cells at x 1, 3, 5, 7, 9; slot 5: a south cell at x 5.
	const FVector2f North(0.f, 1.f), South(0.f, -1.f);
	const TArray<FPane> Panes = {
		MakePane(2.f, 5.72f, 0, 1, 104.5f, 1.2f), // 0
		MakePane(5.f, 5.72f, 0, 1, 104.5f, 1.2f), // 1
		MakePane(8.f, 5.72f, 0, 1, 104.5f, 1.2f), // 2
		MakePane(5.f, 0.28f, 0, -1, 104.5f, 1.2f), // 3: south
	};
	const FVector2f NA(0.f, 6.f), NB(10.f, 6.f), SA(10.f, 0.f), SB(0.f, 0.f);
	const TArray<FSlot> Slots = {MakeSlot(1.f, 5.f, North, NA, NB, 0), MakeSlot(3.f, 5.f, North, NA, NB, 0),
		MakeSlot(5.f, 5.f, North, NA, NB, 0), MakeSlot(7.f, 5.f, North, NA, NB, 0), MakeSlot(9.f, 5.f, North, NA, NB, 0),
		MakeSlot(5.f, 1.f, South, SA, SB, 0)};
	// The men inside after each Update (soldier, slot).
	const TArray<TArray<FOccupant>> Steps = {
		{{10, 3}},                                                  // 0: 10 alone: pane 2, the nearest
		{{10, 3}, {11, 4}},                                         // 1: 11 at x 9: pane 2 is nearer but held, so the free pane 1
		{{10, 3}, {11, 4}, {12, 0}},                                // 2: 12: pane 0
		{{10, 3}, {11, 4}, {12, 0}, {13, 1}},                       // 3: 13 at x 3: the free south pane before a shared north one
		{{10, 3}, {11, 4}, {12, 0}, {13, 1}, {14, 2}},              // 4: 14 at x 5: none free: shares pane 1, spot 1
		{{10, 3}, {11, 4}, {12, 0}, {13, 1}, {14, 2}, {15, 2}},     // 5: 15 at x 5: panes 0 and 2 (one man, 3 m) tie: the lower, 0
		{{10, 3}, {11, 4}, {14, 2}, {15, 2}},                       // 6: 12 and 13 leave: nobody moves; 15 keeps spot 1 at pane 0
		{{10, 3}, {11, 4}, {14, 2}, {15, 2}, {16, 4}},              // 7: 16 at x 9: the free south pane
		{{10, 3}, {11, 4}, {14, 2}, {15, 2}, {16, 4}, {17, 0}},     // 8: 17 at x 1: pane 0, the spot 12 left (0, the centre)
		{{11, 4}, {14, 2}, {15, 2}, {16, 4}, {17, 0}, {18, 3}},     // 9: 10 leaves and 18 comes in one update: 18 takes pane 2
		{{11, 4}, {14, 5}, {15, 2}, {16, 4}, {17, 0}, {18, 3}},     // 10: the sim moves 14 to the south slot: placed again, pane 3
	};
	constexpr uint32 FirstMan = 10, LastMan = 18;
	// Every man's place after every step, from a book fed the steps as listed, or with each list reversed.
	const auto Run = [&](bool bReversed) {
		FWindowBook Book{TArray<FPane>(Panes), TArray<FSlot>(Slots)};
		TArray<TArray<FPlace>> Seen;
		for (const TArray<FOccupant>& Step : Steps)
		{
			TArray<FOccupant> List = Step;
			if (bReversed)
			{
				Algo::Reverse(List);
			}
			Book.Update(List);
			TArray<FPlace>& Now = Seen.AddDefaulted_GetRef();
			for (uint32 Man = FirstMan; Man <= LastMan; ++Man)
			{
				const FPlace* Place = Book.PlaceOf(Man);
				Now.Add(Place ? *Place : FPlace());
			}
		}
		return Seen;
	};
	const TArray<TArray<FPlace>> Seen = Run(false);
	const auto At = [&](int32 Step, uint32 Man) { return Seen[Step][Man - FirstMan]; };
	const auto Same = [](const FPlace& A, const FPlace& B) {
		return A.Pane == B.Pane && A.Spot == B.Spot && A.Tier == B.Tier && A.AtM.Equals(B.AtM, 0.f) && A.FeetCm == B.FeetCm;
	};

	// Fill order: a free pane before a shared one.
	TestEqual(TEXT("alone: the nearest pane"), At(0, 10).Pane, 2);
	TestEqual(TEXT("a nearer held pane loses to a farther free one on the same wall"), At(1, 11).Pane, 1);
	TestEqual(TEXT("  still found first (own wall, own storey)"), At(1, 11).Tier, 1);
	TestEqual(TEXT("the last free north pane"), At(2, 12).Pane, 0);
	TestEqual(TEXT("a free pane on another wall before sharing one on his own"), At(3, 13).Pane, 3);
	TestEqual(TEXT("  found fourth (another facing, his storey)"), At(3, 13).Tier, 4);
	TestEqual(TEXT("no pane free: shares his own"), At(4, 14).Pane, 1);
	TestEqual(TEXT("  at the next spot"), At(4, 14).Spot, 1);
	// Spot 1 is a third of the width along the tangent's negative side: north-facing glass, tangent (-1, 0), so x + 0.4.
	TestTrue(TEXT("  a third of the pane to one side"), At(4, 14).AtM.Equals(FVector2f(5.4f, 5.72f + StandOutM), 1e-4f));
	TestEqual(TEXT("a pane with one man before one with two; distance tie: the lower pane"), At(5, 15).Pane, 0);
	TestEqual(TEXT("  next spot there"), At(5, 15).Spot, 1);

	// Stability: an entry or an exit moves nobody else.
	for (int32 Step = 1; Step < Steps.Num(); ++Step)
	{
		for (const FOccupant& Before : Steps[Step - 1])
		{
			const bool bStays = Steps[Step].ContainsByPredicate(
				[&](const FOccupant& O) { return O.Soldier == Before.Soldier && O.Slot == Before.Slot; });
			if (bStays)
			{
				TestTrue(*FString::Printf(TEXT("step %d: man %u kept his place"), Step, Before.Soldier),
					Same(At(Step - 1, Before.Soldier), At(Step, Before.Soldier)));
			}
		}
	}
	TestEqual(TEXT("leavers released"), At(6, 12).Pane, INDEX_NONE);
	TestEqual(TEXT("a freed pane is free again"), At(7, 16).Pane, 3);
	TestEqual(TEXT("the lowest spot nobody holds"), At(8, 17).Pane, 0);
	TestEqual(TEXT("  the centre, while 15 keeps his"), At(8, 17).Spot, 0);
	TestEqual(TEXT("an exit frees its pane before the same update's entry"), At(9, 18).Pane, 2);
	TestEqual(TEXT("  first spot"), At(9, 18).Spot, 0);
	TestEqual(TEXT("moved to another slot: placed again, his own (south) wall"), At(10, 14).Pane, 3);
	TestEqual(TEXT("  found first"), At(10, 14).Tier, 1);
	TestEqual(TEXT("  beside 16"), At(10, 14).Spot, 1);

	// Determinism: the same sequence, each list in the other order, gives the same places at every step.
	const TArray<TArray<FPlace>> Reversed = Run(true);
	bool bSame = true;
	for (int32 Step = 0; Step < Steps.Num(); ++Step)
	{
		for (int32 M = 0; M < Seen[Step].Num(); ++M)
		{
			bSame &= Same(Seen[Step][M], Reversed[Step][M]);
		}
	}
	TestTrue(TEXT("deterministic: same steps, same places, whatever the list order"), bSame);

	// Counts for the log: after step 5, 6 men at 4 panes, panes 0 and 1 hold two each.
	FWindowBook Counted{TArray<FPane>(Panes), TArray<FSlot>(Slots)};
	TestTrue(TEXT("placing changes the book"), Counted.Update(Steps[5]));
	TestFalse(TEXT("the same men again change nothing"), Counted.Update(Steps[5]));
	TestEqual(TEXT("men inside"), Counted.MenInside(), 6);
	TestEqual(TEXT("panes used"), Counted.PanesUsed(), 4);
	TestEqual(TEXT("men sharing"), Counted.MenSharing(), 4);

	// Bad input: a slot out of range is ignored; a soldier listed twice is placed once, at the lower slot.
	FWindowBook Odd{TArray<FPane>(Panes), TArray<FSlot>(Slots)};
	const TArray<FOccupant> Bad = {{30, Slots.Num()}, {31, 4}, {31, 0}, {32, INDEX_NONE}};
	Odd.Update(Bad);
	TestEqual(TEXT("one man placed"), Odd.MenInside(), 1);
	TestTrue(TEXT("bad slots ignored"), Odd.PlaceOf(30) == nullptr && Odd.PlaceOf(32) == nullptr);
	TestEqual(TEXT("twice listed: the lower slot (x 1: pane 0)"), Odd.PlaceOf(31) ? Odd.PlaceOf(31)->Pane : INDEX_NONE, 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionGarrisonWindowsMap01Test, "Contention.GarrisonWindows.Map01",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionGarrisonWindowsMap01Test::RunTest(const FString&)
{
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	const simcore::MapLoadResult Map = simcore::loadMapFile(
		TCHAR_TO_UTF8(*FPaths::Combine(DataDir, TEXT("maps"), TEXT("greybox_01"), TEXT("map.json"))), Data.tables.terrain);
	if (!TestTrue(TEXT("data and map load"), Data.ok() && Map.ok()))
	{
		return false;
	}
	int32 Checked = 0, Sockets = 0;
	// Each building's intact model, and its half-down models (#1226) whose standing openings men take the same way (#1202).
	TArray<TPair<FString, const simcore::MapBuilding*>> Models;
	for (const simcore::MapBuilding& B : Map.map->buildings)
	{
		const FString BuildingId = UTF8_TO_TCHAR(B.id.c_str());
		Models.Emplace(ContentionBuildingModel::MeshPath(BuildingId), &B);
		Models.Emplace(ContentionBuildingModel::MeshPath(BuildingId, 3, ContentionBuildingModel::HalfLow), &B);
		Models.Emplace(ContentionBuildingModel::MeshPath(BuildingId, 3, ContentionBuildingModel::HalfHigh), &B);
	}
	for (const TPair<FString, const simcore::MapBuilding*>& Entry : Models)
	{
		const FString& Path = Entry.Key;
		const simcore::MapBuilding& B = *Entry.Value;
		const FString Id = FPaths::GetBaseFilename(Path); // SM_<id>[_s3_low|_s3_high]
		const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		const FName First(*FString::Printf(TEXT("%s00"), SocketPrefix));
		if (!Mesh || !Mesh->FindSocket(First))
		{
			continue; // not imported here, or its sockets not written
		}
		TArray<FVector2f> Polygon;
		for (const simcore::MapPoint& P : B.polygon)
		{
			Polygon.Emplace(static_cast<float>(P.x), static_cast<float>(P.y));
		}
		const FTransform Placement = ContentionBuildingModel::PlacementFor(Polygon, 0.f);
		// The polygon's winding (twice its signed area): counter-clockwise puts the outside on the right of each edge.
		float Twice = 0.f;
		for (int32 E = 0; E < Polygon.Num(); ++E)
		{
			Twice += FVector2f::CrossProduct(Polygon[E], Polygon[(E + 1) % Polygon.Num()]);
		}
		const float Winding = Twice >= 0.f ? 1.f : -1.f;
		for (int32 I = 0; I < MaxSockets; ++I)
		{
			const UStaticMeshSocket* Socket = Mesh->FindSocket(FName(*FString::Printf(TEXT("%s%02d"), SocketPrefix, I)));
			if (!Socket)
			{
				break;
			}
			const FTransform Local(Socket->RelativeRotation, Socket->RelativeLocation, Socket->RelativeScale);
			const FPane Pane = PaneFromSocket(Local * Placement);
			// The nearest polygon edge: the pane's glass is within 0.5 m of it and faces out of the polygon along its normal.
			float BestDist = TNumericLimits<float>::Max();
			float BestDot = -1.f;
			for (int32 E = 0; E < Polygon.Num(); ++E)
			{
				const FVector2f A = Polygon[E], C = Polygon[(E + 1) % Polygon.Num()];
				const FVector2f Closest(FMath::ClosestPointOnSegment2D(FVector2D(Pane.AtM), FVector2D(A), FVector2D(C)));
				const float Dist = FVector2f::Distance(Pane.AtM, Closest);
				if (Dist < BestDist)
				{
					BestDist = Dist;
					// Outward normal of edge A->C from the winding (review lesson 154: never from a probe point, which an L defeats).
					const FVector2f Normal = FVector2f(C.Y - A.Y, A.X - C.X).GetSafeNormal() * Winding;
					BestDot = FVector2f::DotProduct(Normal, Pane.OutM);
				}
			}
			TestTrue(*FString::Printf(TEXT("%s window %d on its outline (%.2f m off) facing out (%.2f)"), *Id, I, BestDist, BestDot),
				BestDist <= 0.5f && BestDot >= 0.9f);
			TestTrue(*FString::Printf(TEXT("%s window %d has a size"), *Id, I), Pane.WidthM > 0.2f && Socket->RelativeScale.Z > 0.2f);
			++Sockets;
		}
		++Checked;
	}
	AddInfo(FString::Printf(TEXT("%d models (intact or half down) of %d buildings have window sockets (%d sockets)%s"), Checked,
		static_cast<int32>(Map.map->buildings.size()), Sockets,
		Checked == 0 ? TEXT(" (skipped: tools/unreal/setup_building_windows.py not run here)") : TEXT("")));
	return true;
}

#endif
