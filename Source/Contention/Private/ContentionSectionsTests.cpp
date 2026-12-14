#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"

#include <optional>

#include "ContentionSections.h"
#include "simcore/building.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/world.h"

#if WITH_DEV_AUTOMATION_TESTS

// Buildings drawn by section (#852, docs/design/destruction-v2.md 11, T-DV2 presentation side): the ledger's dedupe by (tick, seq),
// coalescing per section per frame, two openings on one storey kept after a third event, a room event leaving the outside as it
// was, the section frame, the grey-box openings, and a rebuild from the read API equal to the events that led there.

using namespace ContentionSections;
using simcore::CombatEvent;
using simcore::CombatEventType;

namespace
{
CombatEvent Section(uint32 Building, int32 X, int32 Y, int32 Storey, int32 State, uint32 U, simcore::Tick Tick, uint32 Seq, uint32 Face = 0, uint32 Bay = 0)
{
	CombatEvent E;
	E.type = CombatEventType::SectionDamaged;
	E.building = Building;
	E.cell = {X, Y};
	E.storey = Storey;
	E.sectionState = State;
	E.u = U;
	E.face = Face;
	E.bay = Bay;
	E.tick = Tick;
	E.seq = Seq;
	return E;
}
CombatEvent Roof(uint32 Building, int32 X, int32 Y, int32 State, simcore::Tick Tick, uint32 Seq)
{
	CombatEvent E;
	E.type = CombatEventType::RoofDamaged;
	E.building = Building;
	E.cell = {X, Y};
	E.sectionState = State;
	E.tick = Tick;
	E.seq = Seq;
	return E;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSectionsDedupeTest, "Contention.Sections.Dedupe",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSectionsDedupeTest::RunTest(const FString&)
{
	FLedger Ledger;
	const CombatEvent A = Section(0, 50, 50, 0, 1, 7, 100, 3);
	TestTrue(TEXT("a new event is accepted"), Ledger.Accept(A));
	TestFalse(TEXT("the same (tick, seq) again is a replay"), Ledger.Accept(A));
	TestFalse(TEXT("same id with other content is still the same event"), Ledger.Accept(Section(0, 51, 50, 0, 2, 7, 100, 3)));
	TestTrue(TEXT("same tick, next seq is new"), Ledger.Accept(Section(0, 51, 50, 0, 2, 7, 100, 4)));
	TestTrue(TEXT("same seq, next tick is new"), Ledger.Accept(Section(0, 52, 50, 0, 1, 7, 101, 3)));
	TestEqual(TEXT("three accepted"), Ledger.AcceptedCount(), 3);
	TestEqual(TEXT("two refused"), Ledger.DuplicateCount(), 2);
	FLedger::FFrame Frame = Ledger.TakeDirty();
	TestEqual(TEXT("the replay added no piece: three sections"), Frame.Pieces.Num(), 3);
	TestFalse(TEXT("after a reset the same id is new again (a new battle)"), (Ledger.Reset(), !Ledger.Accept(A)));

	// BuildingDamaged at state 3 asks for a whole read, and a replay of it asks for nothing (the dedupe runs before any state changes).
	CombatEvent Down;
	Down.type = CombatEventType::BuildingDamaged;
	Down.building = 2;
	Down.buildingState = 3;
	Down.tick = 300;
	Down.seq = 9;
	TestTrue(TEXT("a collapse is accepted once"), Ledger.Accept(Down));
	TestFalse(TEXT("and its replay is not"), Ledger.Accept(Down));
	const FLedger::FFrame DownFrame = Ledger.TakeDirty();
	TestTrue(TEXT("one rebuild of that building, not two"), DownFrame.Rebuild.Num() == 1 && DownFrame.Rebuild[0] == 2);
	Down.buildingState = 2;
	Down.seq = 10;
	TestFalse(TEXT("a state below 3 is not a section event"), Ledger.Accept(Down));
	// A piece whose building or cell does not fit the packed key is refused, not shared with another piece.
	TestFalse(TEXT("a building past 16 bits is refused"), Ledger.Accept(Section(0x10000, 50, 50, 0, 1, 7, 400, 0)));
	TestFalse(TEXT("a cell past 16 bits is refused"), Ledger.Accept(Section(0, 0x10000, 50, 0, 1, 7, 400, 1)));
	TestFalse(TEXT("a negative storey is refused"), Ledger.Accept(Section(0, 50, 50, -1, 1, 7, 400, 2)));

	CombatEvent Shot;
	Shot.type = CombatEventType::Impact;
	Shot.tick = 5;
	Shot.seq = 1;
	TestFalse(TEXT("a v1 event is not a section event"), Ledger.Accept(Shot));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSectionsCoalesceTest, "Contention.Sections.Coalesce",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSectionsCoalesceTest::RunTest(const FString&)
{
	FLedger Ledger;
	Ledger.Accept(Section(0, 50, 50, 0, 1, 4, 10, 0));
	Ledger.Accept(Section(0, 50, 50, 0, 2, 10, 11, 0)); // the same bay holed, then breached, before the frame is drawn
	Ledger.Accept(Section(0, 50, 50, 0, 1, 15, 12, 0)); // a late holed event (out of order) must not lower it
	Ledger.Accept(Roof(0, 52, 52, 1, 12, 1));
	Ledger.Accept(Roof(0, 52, 52, 2, 13, 0));
	FLedger::FFrame Frame = Ledger.TakeDirty();
	TestEqual(TEXT("one piece per section and roof cell"), Frame.Pieces.Num(), 2);
	for (const FLedger::FDirty& P : Frame.Pieces)
	{
		if (P.bRoof)
		{
			TestEqual(TEXT("the roof cell is open"), static_cast<int32>(P.Roof.State), static_cast<int32>(ERoofState::Open));
		}
		else
		{
			TestEqual(TEXT("the section is breached"), static_cast<int32>(P.Section.State), static_cast<int32>(ESectionState::Breached));
			TestEqual(TEXT("with the u of the event that breached it"), static_cast<int32>(P.Section.U), 10);
		}
	}
	TestTrue(TEXT("the next frame is empty"), Ledger.TakeDirty().Pieces.IsEmpty());

	// A floor lost or a building at state 3: the building is read whole, and its pieces are not drawn twice.
	Ledger.Accept(Section(0, 50, 50, 0, 1, 4, 20, 0));
	CombatEvent Floor;
	Floor.type = CombatEventType::FloorLost;
	Floor.building = 0;
	Floor.storey = 1;
	Floor.tick = 20;
	Floor.seq = 1;
	Ledger.Accept(Floor);
	Frame = Ledger.TakeDirty();
	TestEqual(TEXT("a lost floor asks for a rebuild"), Frame.Rebuild.Num(), 1);
	TestEqual(TEXT("and its pieces are covered by it"), Frame.Pieces.Num(), 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSectionsKeepTest, "Contention.Sections.TwoOpeningsKept",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSectionsKeepTest::RunTest(const FString&)
{
	// Two openings on one storey, then a third event elsewhere: both stay, the third is added (nothing is redrawn from scratch).
	FLedger Ledger;
	FBuildingSections Model;
	Ledger.Accept(Section(0, 50, 50, 0, 1, 6, 1, 0));
	Ledger.Accept(Section(0, 52, 50, 0, 2, 10, 1, 1));
	for (const FLedger::FDirty& P : Ledger.TakeDirty().Pieces)
	{
		ApplyDirty(Model, P);
	}
	TestEqual(TEXT("two openings"), Model.Sections.Num(), 2);
	Ledger.Accept(Section(0, 54, 50, 0, 1, 3, 2, 0));
	for (const FLedger::FDirty& P : Ledger.TakeDirty().Pieces)
	{
		ApplyDirty(Model, P);
	}
	TestEqual(TEXT("a third makes three"), Model.Sections.Num(), 3);
	const FSectionRec* First = Model.Sections.Find(SectionKey(0, 50, 50, 0));
	const FSectionRec* Second = Model.Sections.Find(SectionKey(0, 52, 50, 0));
	TestTrue(TEXT("the first is still holed at its u"), First && First->State == ESectionState::Holed && First->U == 6);
	TestTrue(TEXT("the second is still breached"), Second && Second->State == ESectionState::Breached);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSectionsRoomTest, "Contention.Sections.RoomEventLeavesOutside",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSectionsRoomTest::RunTest(const FString&)
{
	// A room event (a grenade through a window, destruction-v2.md 7.2) is an Impact and Kills, and no section, roof or floor event:
	// the ledger takes none of them, so the outside draws nothing new.
	FLedger Ledger;
	FBuildingSections Model;
	Ledger.Accept(Section(0, 50, 50, 0, 1, 6, 1, 0));
	for (const FLedger::FDirty& P : Ledger.TakeDirty().Pieces)
	{
		ApplyDirty(Model, P);
	}
	const FBuildingSections Before = Model;
	CombatEvent Blast;
	Blast.type = CombatEventType::Impact;
	Blast.building = 0;
	Blast.tick = 2;
	Blast.seq = 0;
	CombatEvent Dead;
	Dead.type = CombatEventType::Kill;
	Dead.tick = 2;
	Dead.seq = 1;
	TestFalse(TEXT("the blast is not a section event"), Ledger.Accept(Blast));
	TestFalse(TEXT("nor is the kill"), Ledger.Accept(Dead));
	const FLedger::FFrame Frame = Ledger.TakeDirty();
	TestTrue(TEXT("nothing to draw, nothing to rebuild"), Frame.Pieces.IsEmpty() && Frame.Rebuild.IsEmpty());
	TestTrue(TEXT("the outside is as it was"), Model == Before);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSectionsFrameTest, "Contention.Sections.FrameAndOpening",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSectionsFrameTest::RunTest(const FString&)
{
	// The south face of the 20 x 12 m house of the spec's tests: (100, 100) to (120, 100), outward normal -y; the bay of cell 52
	// has its centre at (105, 101) and starts at x = 104.
	FSectionFrame F;
	TestTrue(TEXT("a frame"), MakeFrame({100.f, 100.f}, {120.f, 100.f}, {0.f, -1.f}, {105.f, 101.f}, 1, 3.5f, F));
	TestTrue(TEXT("origin at the bay start on the wall line"), F.OriginM.Equals(FVector2f(104.f, 100.f), 1e-3f));
	TestTrue(TEXT("tangent along the face"), F.TangentM.Equals(FVector2f(1.f, 0.f), 1e-4f));
	TestTrue(TEXT("outward normal as given"), F.NormalM.Equals(FVector2f(0.f, -1.f), 1e-4f));
	TestEqual(TEXT("storey 1 starts one storey up"), F.BaseHeightM, 3.5f);
	TestFalse(TEXT("a zero-length face has no frame"), MakeFrame({1.f, 1.f}, {1.f, 1.f}, {0.f, 1.f}, {1.f, 1.f}, 0, 3.5f, F));

	const FOpening Holed = OpeningFor(ESectionState::Holed, 0, 10);
	TestTrue(TEXT("holed: 0.6 m at (u, 1.0 m)"), Holed.bDrawn && FMath::IsNearlyEqual(Holed.WidthM, 0.6f) && FMath::IsNearlyEqual(Holed.UpM, 1.0f) && FMath::IsNearlyEqual(Holed.AlongM, 1.0f));
	TestEqual(TEXT("u 0 is clamped to 0.4 m"), OpeningFor(ESectionState::Holed, 0, 0).AlongM, 0.4f);
	TestEqual(TEXT("u 20 is clamped to 1.6 m"), OpeningFor(ESectionState::Holed, 0, 20).AlongM, 1.6f);
	const FOpening Ground = OpeningFor(ESectionState::Breached, 0, 3);
	TestTrue(TEXT("breached storey 0: the bay open to 2.2 m"), Ground.bDrawn && Ground.WidthM == 2.f && FMath::IsNearlyEqual(Ground.UpM + Ground.HeightM * 0.5f, 2.2f, 1e-3f));
	const FOpening Upper = OpeningFor(ESectionState::Breached, 1, 3);
	TestTrue(TEXT("breached storey 1: 0.4 m to 2.8 m over the base"), FMath::IsNearlyEqual(Upper.UpM - Upper.HeightM * 0.5f, 0.4f, 1e-3f) && FMath::IsNearlyEqual(Upper.UpM + Upper.HeightM * 0.5f, 2.8f, 1e-3f));
	TestFalse(TEXT("a fallen section draws nothing"), OpeningFor(ESectionState::Fallen, 0, 0).bDrawn);
	TestFalse(TEXT("an intact one neither"), OpeningFor(ESectionState::Intact, 0, 0).bDrawn);
	TestEqual(TEXT("roof holed 1 m"), RoofOpeningM(ERoofState::Holed), 1.f);
	TestEqual(TEXT("roof open 2 m"), RoofOpeningM(ERoofState::Open), 2.f);

	const uint32 Seed = CosmeticSeed(TEXT("map"), TEXT("b0"), SectionIdString(TEXT("b0"), 0, 2, 1));
	TestEqual(TEXT("the seed is the same twice"), Seed, CosmeticSeed(TEXT("map"), TEXT("b0"), TEXT("b0/w0.2.1")));
	TestNotEqual(TEXT("and differs by section"), Seed, CosmeticSeed(TEXT("map"), TEXT("b0"), SectionIdString(TEXT("b0"), 0, 3, 1)));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSectionsRebuildTest, "Contention.Sections.RebuildEqualsSim",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSectionsRebuildTest::RunTest(const FString&)
{
	// A World built from the real data and a map's grid with one building already at state 3 (the carried-in damage of
	// buildings.md 19.10, no events): rebuilding from the read API gives the sim's own answer for every section and roof cell.
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	const simcore::MapLoadResult Map = simcore::loadMapFile(
		TCHAR_TO_UTF8(*FPaths::Combine(DataDir, TEXT("maps"), TEXT("greybox_01"), TEXT("map.json"))), Data.tables.terrain);
	if (!TestTrue(TEXT("data and map load"), Data.ok() && Map.ok()) || !TestTrue(TEXT("the map has buildings"), !Map.map->buildings.empty()))
	{
		return false;
	}
	simcore::WorldConfig Config;
	Config.seed = 1;
	Config.data = &Data.tables;
	Config.grid = &Map.map->grid;
	Config.buildings = &Map.map->buildings;
	std::vector<int32_t> Damage(Map.map->buildings.size(), 0);
	simcore::World Probe(Config);
	if (!TestTrue(TEXT("the sim has sections (destruction_v2 loaded)"), Probe.sectionsOn()))
	{
		return false;
	}
	Damage[0] = Probe.buildingStructure(0) * 8 / 10; // well into state 3 or 4: the half that fell, or a ruin
	Config.buildingDamage = &Damage;
	const simcore::World World(Config);
	FBuildingSections Read;
	TestTrue(TEXT("a building reads"), ReadBuilding(World, 0, Read));
	TestEqual(TEXT("its state"), Read.BuildingState, World.buildingState(0));
	TestTrue(TEXT("it is damaged"), World.buildingState(0) >= 3);
	int32 Fallen = 0, SimFallen = 0;
	for (uint32 I = 0; I < World.sectionCount(0); ++I)
	{
		const simcore::World::SectionView V = World.sectionAt(0, I);
		const FSectionRec* R = Read.Sections.Find(SectionKey(0, static_cast<int32>(V.cell.x), static_cast<int32>(V.cell.y), V.storey));
		const bool bSimFallen = World.sectionFallen(0, I);
		SimFallen += bSimFallen;
		if (R && R->State == ESectionState::Fallen)
		{
			++Fallen;
		}
		TestEqual(*FString::Printf(TEXT("section %u: kept exactly when it is not intact"), I), R != nullptr, V.state != 0 || bSimFallen);
		TestEqual(*FString::Printf(TEXT("section %u: fallen as the sim says"), I), R && R->State == ESectionState::Fallen, bSimFallen);
	}
	TestEqual(TEXT("fallen sections"), Fallen, SimFallen);
	TestEqual(TEXT("floors standing"), Read.FloorsStanding, World.floorsStanding(0));

	// The event path: BuildingDamaged at state 3 or more asks for a whole read; the read is the one above.
	FLedger Ledger;
	CombatEvent Down;
	Down.type = CombatEventType::BuildingDamaged;
	Down.building = 0;
	Down.buildingState = World.buildingState(0);
	TestTrue(TEXT("the state change is taken"), Ledger.Accept(Down));
	const FLedger::FFrame Frame = Ledger.TakeDirty();
	TestTrue(TEXT("and the building is read whole"), Frame.Rebuild.Num() == 1 && Frame.Rebuild[0] == 0);
	TestTrue(TEXT("the debug line reads the points"), DebugPoints(World, 0).StartsWith(TEXT("WP ")));
	return true;
}


IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSectionsLiveTest, "Contention.Sections.LiveEqualsRead",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSectionsLiveTest::RunTest(const FString&)
{
	// A mortar section shells building 0 of the real map; every section event goes through the ledger and onto a model, frame by
	// frame (a frame is 20 ticks, a coalesced batch); the model must equal what the read API says at the end ("rebuild from a
	// snapshot equals live state"), and a replay of the same events must change nothing.
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	const simcore::MapLoadResult Map = simcore::loadMapFile(
		TCHAR_TO_UTF8(*FPaths::Combine(DataDir, TEXT("maps"), TEXT("greybox_01"), TEXT("map.json"))), Data.tables.terrain);
	if (!TestTrue(TEXT("data and map load"), Data.ok() && Map.ok()))
	{
		return false;
	}
	simcore::WorldConfig Config;
	Config.seed = 3;
	Config.data = &Data.tables;
	Config.grid = &Map.map->grid;
	Config.buildings = &Map.map->buildings;
	simcore::World World(Config);
	const std::optional<uint32_t> Mortar = Data.tables.unitIndex("psa_mortar_team");
	if (!TestTrue(TEXT("sections on, mortar unit known"), World.sectionsOn() && Mortar.has_value()))
	{
		return false;
	}
	const simcore::BuildingInfo& Info = World.buildingInfo(0);
	double Cx = 0, Cy = 0;
	for (const simcore::CellXY& C : Info.cells)
	{
		Cx += (C.x + 0.5) * 2.0;
		Cy += (C.y + 0.5) * 2.0;
	}
	const simcore::Vec2 Target{simcore::Scalar(Cx / Info.cells.size()), simcore::Scalar(Cy / Info.cells.size())};
	simcore::Command Spawn;
	Spawn.player = 1;
	Spawn.type = simcore::CommandType::SpawnSquad;
	Spawn.target = {Target.x, Target.y - simcore::Scalar(90)};
	Spawn.unitType = *Mortar;
	Spawn.tick = World.tick();
	World.submit(Spawn);
	World.step();

	FLedger Ledger;
	FBuildingSections Model;
	TArray<CombatEvent> All;
	int32 Hits = 0;
	for (int32 Tick = 0; Tick < 2400; ++Tick)
	{
		if (Tick % 40 == 0)
		{
			simcore::Command Fire;
			Fire.player = 1;
			Fire.type = simcore::CommandType::FireMission;
			Fire.squad = 0;
			Fire.target = Target;
			Fire.tick = World.tick();
			World.submit(Fire);
		}
		World.step();
		for (const simcore::CombatEvent& E : World.events())
		{
			All.Add(E);
			Hits += E.type == CombatEventType::BuildingHit;
			Ledger.Accept(E);
		}
		if (Tick % 20 == 19)
		{
			const FLedger::FFrame Frame = Ledger.TakeDirty();
			for (const uint32 B : Frame.Rebuild)
			{
				if (B == 0)
				{
					ReadBuilding(World, B, Model); // a floor or state change: read whole
				}
			}
			for (const FLedger::FDirty& P : Frame.Pieces)
			{
				if (P.Building == 0)
				{
					ApplyDirty(Model, P);
				}
			}
		}
	}
	const FLedger::FFrame Last = Ledger.TakeDirty();
	for (const uint32 B : Last.Rebuild)
	{
		if (B == 0)
		{
			ReadBuilding(World, B, Model);
		}
	}
	for (const FLedger::FDirty& P : Last.Pieces)
	{
		if (P.Building == 0)
		{
			ApplyDirty(Model, P);
		}
	}
	AddInfo(FString::Printf(TEXT("%d events, %d BuildingHit, %d accepted, %d sections and %d roof cells changed, state %d"), All.Num(), Hits,
		Ledger.AcceptedCount(), Model.Sections.Num(), Model.Roofs.Num(), World.buildingState(0)));
	if (!TestTrue(TEXT("the mortars hit the building"), Hits > 0))
	{
		return false;
	}
	FBuildingSections Read;
	ReadBuilding(World, 0, Read);
	// The building state and the standing storeys reach the view as BuildingDamaged (3 or more) and FloorLost, which rebuild; the pieces
	// are what events carry one by one, and those must equal the read.
	Model.BuildingState = Read.BuildingState;
	Model.FloorsStanding = Read.FloorsStanding;
	TestEqual(TEXT("live sections equal the read API"), Model.Sections.Num(), Read.Sections.Num());
	TestEqual(TEXT("live roof cells equal the read API"), Model.Roofs.Num(), Read.Roofs.Num());
	TestTrue(TEXT("live model equals the read API"), Model == Read);
	// A replay of every event again: all duplicates, nothing changes.
	int32 Fresh = 0;
	for (const CombatEvent& E : All)
	{
		Fresh += Ledger.Accept(E);
	}
	TestEqual(TEXT("a replay of the run's events is all duplicates"), Fresh, 0);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
