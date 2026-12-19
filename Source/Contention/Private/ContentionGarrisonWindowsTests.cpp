#include "ContentionGarrisonWindows.h"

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
	const TArray<FPlace> Places = Assign(Panes, Slots);
	if (!TestEqual(TEXT("one place per slot"), Places.Num(), Slots.Num()))
	{
		return false;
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

	// A pane alone: the man at its centre, StandOutM out of the glass, feet FeetUnderSillM under the sill.
	TestTrue(TEXT("alone at the pane's centre"), Places[0].AtM.Equals(FVector2f(2.f, 5.72f + StandOutM), 1e-4f));
	TestTrue(TEXT("feet under the sill"), FMath::IsNearlyEqual(Places[0].FeetCm, 104.5f - FeetUnderSillM * 100.f, 0.01f));
	// Shared panes: pane 3 holds slots 1 and 2, pane 4 slots 3, 4 and 5, side by side across the pane's 1 m (width / n apart,
	// centred), in slot order. North-facing glass: the wall runs along -x (the tangent is (-out.y, out.x)).
	TestTrue(TEXT("two at one pane: a quarter each side"), Places[1].AtM.Equals(FVector2f(7.25f, 5.8f), 1e-4f)
		&& Places[2].AtM.Equals(FVector2f(6.75f, 5.8f), 1e-4f));
	TestTrue(TEXT("three at one pane: a third apart"), Places[3].AtM.Equals(FVector2f(15.f + 1.f / 3.f, 3.8f), 1e-4f)
		&& Places[4].AtM.Equals(FVector2f(15.f, 3.8f), 1e-4f) && Places[5].AtM.Equals(FVector2f(15.f - 1.f / 3.f, 3.8f), 1e-4f));
	// The same input, the same places (presentation must not flicker between frames or runs).
	const TArray<FPlace> Again = Assign(Panes, Slots);
	bool bSame = true;
	for (int32 I = 0; I < Places.Num(); ++I)
	{
		bSame &= Again[I].Pane == Places[I].Pane && Again[I].AtM.Equals(Places[I].AtM, 0.f);
	}
	TestTrue(TEXT("deterministic"), bSame);
	// The socket names are the importer's (tools/unreal/building_r20.py): its prefix and its cap, read from the file as text.
	FString Importer;
	if (TestTrue(TEXT("building_r20.py read"), FFileHelper::LoadFileToString(Importer,
			*FPaths::Combine(FPaths::ProjectDir(), TEXT("tools"), TEXT("unreal"), TEXT("building_r20.py")))))
	{
		TestTrue(TEXT("same socket prefix as the importer"),
			Importer.Contains(FString::Printf(TEXT("WINDOW_SOCKET = \"%s\""), SocketPrefix)));
		TestTrue(TEXT("same socket cap as the importer"), Importer.Contains(FString::Printf(TEXT("MAX_WINDOWS = %d "), MaxSockets)));
	}
	// No panes: no place (the game keeps the shell's placement).
	const TArray<FPlace> None = Assign(TArray<FPane>(), Slots);
	TestTrue(TEXT("no panes, no pane"), None.Num() == Slots.Num() && None[0].Pane == INDEX_NONE && None[0].Tier == 0);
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
	for (const simcore::MapBuilding& B : Map.map->buildings)
	{
		const FString Id = UTF8_TO_TCHAR(B.id.c_str());
		const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *ContentionBuildingModel::MeshPath(Id), nullptr, LOAD_NoWarn | LOAD_Quiet);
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
	AddInfo(FString::Printf(TEXT("%d of %d buildings have window sockets (%d sockets)%s"), Checked,
		static_cast<int32>(Map.map->buildings.size()), Sockets,
		Checked == 0 ? TEXT(" (skipped: tools/unreal/setup_building_windows.py not run here)") : TEXT("")));
	return true;
}

#endif
