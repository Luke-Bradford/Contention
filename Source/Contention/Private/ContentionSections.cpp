#include "ContentionSections.h"

#include "ContentionBuildingFire.h"
#include "ContentionBuildingMesh.h"
#include "Misc/Crc.h"
#include "simcore/building.h"

namespace ContentionSections
{
namespace
{
// Seen (tick, seq) keys older than this many ticks behind the newest are forgotten (a replay never goes back that far in one run).
constexpr uint64 PruneTicks = 256;
constexpr int32 PruneAbove = 4096;

bool IsSectionEvent(simcore::CombatEventType T)
{
	using simcore::CombatEventType;
	return T == CombatEventType::BuildingHit || T == CombatEventType::SectionDamaged || T == CombatEventType::RoofDamaged
		|| T == CombatEventType::FloorLost || T == CombatEventType::BuildingRammed;
}

ESectionState SectionStateOf(int32 Sim)
{
	return Sim >= 2 ? ESectionState::Breached : (Sim == 1 ? ESectionState::Holed : ESectionState::Intact);
}
ERoofState RoofStateOf(int32 Sim)
{
	return Sim >= 2 ? ERoofState::Open : (Sim == 1 ? ERoofState::Holed : ERoofState::Intact);
}
} // namespace

uint64 SectionKey(uint32 Building, int32 CellX, int32 CellY, int32 Storey)
{
	return (static_cast<uint64>(Building & 0xFFFFu) << 48) | (static_cast<uint64>(CellX & 0xFFFF) << 32) | (static_cast<uint64>(CellY & 0xFFFF) << 16)
		| (static_cast<uint64>(Storey & 0x7FFF) << 1);
}
uint64 RoofKey(uint32 Building, int32 CellX, int32 CellY)
{
	return SectionKey(Building, CellX, CellY, 0) | 1ull; // the low bit tells a roof cell from a storey-0 section
}

bool MakeFrame(FVector2f FaceA, FVector2f FaceB, FVector2f OutwardNormal, FVector2f BayCentreM, int32 Storey, float StoreyM, FSectionFrame& Out)
{
	const FVector2f Edge = FaceB - FaceA;
	const float Length = Edge.Size();
	if (Length < 1e-4f)
	{
		return false;
	}
	const FVector2f D = Edge / Length;
	const float T = FVector2f::DotProduct(BayCentreM - FaceA, D);
	Out.OriginM = FaceA + D * (T - 1.f); // the bay is 2 m: its start is a metre before its centre
	Out.TangentM = D;
	Out.NormalM = OutwardNormal;
	Out.BaseHeightM = static_cast<float>(Storey) * StoreyM;
	Out.WidthM = 2.f;
	return true;
}

bool FBuildingSections::operator==(const FBuildingSections& O) const
{
	if (BuildingState != O.BuildingState || FloorsStanding != O.FloorsStanding || Sections.Num() != O.Sections.Num() || Roofs.Num() != O.Roofs.Num())
	{
		return false;
	}
	for (const TPair<uint64, FSectionRec>& S : Sections)
	{
		const FSectionRec* Other = O.Sections.Find(S.Key);
		if (!Other || !(*Other == S.Value))
		{
			return false;
		}
	}
	for (const TPair<uint64, FRoofRec>& R : Roofs)
	{
		const FRoofRec* Other = O.Roofs.Find(R.Key);
		if (!Other || !(*Other == R.Value))
		{
			return false;
		}
	}
	return true;
}

bool ReadBuilding(const simcore::World& World, uint32 B, FBuildingSections& Out)
{
	Out = FBuildingSections();
	if (!World.sectionsOn() || B >= World.buildingCount())
	{
		return false;
	}
	Out.BuildingState = World.buildingState(B);
	Out.FloorsStanding = World.floorsStanding(B);
	Out.Revision = World.buildingRevision(B);
	const uint32 Count = World.sectionCount(B);
	for (uint32 I = 0; I < Count; ++I)
	{
		const simcore::World::SectionView V = World.sectionAt(B, I);
		const bool bFallen = World.sectionFallen(B, I);
		if (V.state == 0 && !bFallen)
		{
			continue;
		}
		FSectionRec R;
		R.CellX = static_cast<int32>(V.cell.x);
		R.CellY = static_cast<int32>(V.cell.y);
		R.Storey = V.storey;
		R.Face = V.face;
		R.Bay = V.bay;
		R.State = bFallen ? ESectionState::Fallen : SectionStateOf(V.state);
		R.U = V.u;
		Out.Sections.Add(SectionKey(B, R.CellX, R.CellY, R.Storey), R);
	}
	const int32 FireStage = World.buildingFireStage(B);
	for (const simcore::CellXY& C : World.buildingInfo(B).cells)
	{
		const ERoofState S = DrawnRoof(RoofStateOf(World.roofState(B, C)), FireStage);
		if (S != ERoofState::Intact)
		{
			FRoofRec R;
			R.CellX = static_cast<int32>(C.x);
			R.CellY = static_cast<int32>(C.y);
			R.State = S;
			Out.Roofs.Add(RoofKey(B, R.CellX, R.CellY), R);
		}
	}
	return true;
}

bool KeyFits(const simcore::CombatEvent& E)
{
	// SectionKey packs the building and cell into 16 bits each and the storey into 15: an event past that would share a key with another
	// piece, so it is refused (the sim's own caps are far below: a map has tens of buildings and cells under 4,096 a side).
	return E.building < 0x10000u && E.cell.x >= 0 && E.cell.x < 0x10000 && E.cell.y >= 0 && E.cell.y < 0x10000 && E.storey >= 0 && E.storey < 0x8000;
}

bool FLedger::Accept(const simcore::CombatEvent& E)
{
	using simcore::CombatEventType;
	// A building whose state reached 3 or more, or whose fire has just fallen, stage 3 (building-fire.md 8: from then every roof cell is
	// drawn gone, and a fire that falls on a building already past its burnt state moves no state and no revision): read it whole. Only
	// the fall itself: stage 4 (out) changes nothing the read draws, so its event would be a second whole read for nothing.
	const bool bDown = (E.type == CombatEventType::BuildingDamaged && E.buildingState >= 3)
		|| (E.type == CombatEventType::BuildingFire && E.fireStage == ContentionBuildingFire::StageFallen);
	if (!bDown && !IsSectionEvent(E.type))
	{
		return false;
	}
	if (!KeyFits(E))
	{
		return false;
	}
	// The dedupe runs first, before any state is touched, for every event kind (a replayed BuildingDamaged must not queue a second rebuild).
	const TTuple<uint64, uint32> Id(static_cast<uint64>(E.tick), E.seq);
	if (Seen.Contains(Id))
	{
		++Duplicates;
		return false;
	}
	Seen.Add(Id);
	NewestTick = FMath::Max<simcore::Tick>(NewestTick, E.tick);
	if (Seen.Num() > PruneAbove)
	{
		for (auto It = Seen.CreateIterator(); It; ++It)
		{
			if (It->Get<0>() + PruneTicks < static_cast<uint64>(NewestTick))
			{
				It.RemoveCurrent();
			}
		}
	}
	if (bDown)
	{
		StaleBuildings.Add(E.building); // the half that fell, or a ruin: which sections are fallen is the sim's to say (sectionFallen)
		++Accepted;
		return true;
	}
	++Accepted;
	switch (E.type)
	{
	case CombatEventType::SectionDamaged:
	{
		FDirty D;
		D.Building = E.building;
		D.Section.CellX = static_cast<int32>(E.cell.x);
		D.Section.CellY = static_cast<int32>(E.cell.y);
		D.Section.Storey = E.storey;
		D.Section.Face = E.face;
		D.Section.Bay = E.bay;
		D.Section.State = SectionStateOf(E.sectionState);
		D.Section.U = static_cast<uint8>(FMath::Clamp<uint32>(E.u, 0u, 20u));
		const uint64 Key = SectionKey(E.building, D.Section.CellX, D.Section.CellY, D.Section.Storey);
		FDirty* Old = Pending.Find(Key);
		if (!Old || static_cast<uint8>(Old->Section.State) <= static_cast<uint8>(D.Section.State))
		{
			Pending.Add(Key, D); // states only rise: the latest of equal or higher wins and carries its own u
		}
		break;
	}
	case CombatEventType::RoofDamaged:
	{
		FDirty D;
		D.bRoof = true;
		D.Building = E.building;
		D.Roof.CellX = static_cast<int32>(E.cell.x);
		D.Roof.CellY = static_cast<int32>(E.cell.y);
		D.Roof.State = RoofStateOf(E.sectionState);
		const uint64 Key = RoofKey(E.building, D.Roof.CellX, D.Roof.CellY);
		FDirty* Old = Pending.Find(Key);
		if (!Old || static_cast<uint8>(Old->Roof.State) <= static_cast<uint8>(D.Roof.State))
		{
			Pending.Add(Key, D);
		}
		break;
	}
	case CombatEventType::FloorLost:
		StaleBuildings.Add(E.building);
		break;
	default:
		break; // BuildingHit and BuildingRammed: cosmetic marks, drawn by their own consumers once Accept said they are new
	}
	return true;
}

FLedger::FFrame FLedger::TakeDirty()
{
	FFrame Out;
	for (const uint32 B : StaleBuildings)
	{
		Out.Rebuild.Add(B);
	}
	Out.Rebuild.Sort();
	TArray<uint64> Keys;
	Pending.GetKeys(Keys);
	Keys.Sort();
	for (const uint64 K : Keys)
	{
		const FDirty& D = Pending[K];
		if (!StaleBuildings.Contains(D.Building))
		{
			Out.Pieces.Add(D);
		}
	}
	Pending.Reset();
	StaleBuildings.Reset();
	return Out;
}

void FLedger::Reset()
{
	Seen.Reset();
	Pending.Reset();
	StaleBuildings.Reset();
	NewestTick = 0;
	Accepted = 0;
	Duplicates = 0;
}

ERoofState DrawnRoof(ERoofState Sim, int32 FireStage)
{
	return ContentionBuildingFire::RoofGone(FireStage) ? ERoofState::Open : Sim;
}

FOpening OpeningFor(ESectionState State, int32 Storey, uint8 U)
{
	FOpening O;
	switch (State)
	{
	case ESectionState::Holed:
		// about 0.6 m across, centred at (u, 1.0 m), u clamped to [0.4, 1.6] m (11.4)
		O.bDrawn = true;
		O.AlongM = FMath::Clamp(static_cast<float>(U) * 0.1f, 0.4f, 1.6f);
		O.UpM = 1.0f;
		O.WidthM = 0.6f;
		O.HeightM = 0.6f;
		break;
	case ESectionState::Breached:
		O.bDrawn = true;
		O.AlongM = 1.f;
		O.WidthM = 2.f;
		if (Storey == 0)
		{
			O.UpM = 1.1f; // the floor to 2.2 m
			O.HeightM = 2.2f;
		}
		else
		{
			O.UpM = 1.6f; // 0.4 m to 2.8 m over the storey base
			O.HeightM = 2.4f;
		}
		break;
	default:
		break; // intact: nothing; fallen: the section is gone (hidden)
	}
	return O;
}

float RoofOpeningM(ERoofState State)
{
	return State == ERoofState::Open ? 2.f : (State == ERoofState::Holed ? 1.f : 0.f);
}

bool RoofStanding(int32 DrawnState, bool bFireRoofGone)
{
	return !bFireRoofGone && DrawnState < ContentionBuildingMesh::StateStructural;
}

float RoofMarkerM(const FRoofDraw& Draw)
{
	return Draw.bRoofGone || Draw.bOffRoof ? 0.f : RoofOpeningM(Draw.State);
}

uint32 CosmeticSeed(const FString& MapId, const FString& BuildingId, const FString& PieceId)
{
	return FCrc::StrCrc32(*FString::Printf(TEXT("%s|%s|%s"), *MapId, *BuildingId, *PieceId));
}
FString SectionIdString(const FString& BuildingId, uint32 Face, uint32 Bay, int32 Storey)
{
	return FString::Printf(TEXT("%s/w%u.%u.%d"), *BuildingId, Face, Bay, Storey);
}
FString RoofIdString(const FString& BuildingId, int32 CellX, int32 CellY)
{
	return FString::Printf(TEXT("%s/r%d.%d"), *BuildingId, CellX, CellY);
}

FString DebugPoints(const simcore::World& World, uint32 B)
{
	if (!World.sectionsOn() || B >= World.buildingCount())
	{
		return FString();
	}
	int32 Wp = 0, Holed = 0, Breached = 0, Rp = 0, Roofs = 0;
	const uint32 Count = World.sectionCount(B);
	for (uint32 I = 0; I < Count; ++I)
	{
		const simcore::World::SectionView V = World.sectionAt(B, I);
		Wp += V.points;
		Holed += V.state == 1;
		Breached += V.state == 2;
	}
	for (const simcore::CellXY& C : World.buildingInfo(B).cells)
	{
		const int32 P = World.roofPoints(B, C);
		Rp += P;
		Roofs += P > 0;
	}
	FString Fp;
	for (int32 K = 0; K < World.buildingInfo(B).floors; ++K)
	{
		Fp += FString::Printf(TEXT("%s%d"), K ? TEXT(",") : TEXT(""), World.floorPoints(B, K));
	}
	return FString::Printf(TEXT("WP %d (%dh %db) RP %d (%d) FP %s"), Wp, Holed, Breached, Rp, Roofs, *Fp);
}

bool FLedger::HasPending(uint32 Building) const
{
	for (const TPair<uint64, FDirty>& P : Pending)
	{
		if (P.Value.Building == Building)
		{
			return true;
		}
	}
	return false;
}

void ApplyDirty(FBuildingSections& Into, const FLedger::FDirty& Piece)
{
	if (Piece.bRoof)
	{
		FRoofRec& R = Into.Roofs.FindOrAdd(RoofKey(Piece.Building, Piece.Roof.CellX, Piece.Roof.CellY));
		if (static_cast<uint8>(Piece.Roof.State) >= static_cast<uint8>(R.State))
		{
			R = Piece.Roof;
		}
		return;
	}
	FSectionRec& S = Into.Sections.FindOrAdd(SectionKey(Piece.Building, Piece.Section.CellX, Piece.Section.CellY, Piece.Section.Storey));
	if (static_cast<uint8>(Piece.Section.State) >= static_cast<uint8>(S.State))
	{
		S = Piece.Section;
	}
}
} // namespace ContentionSections
