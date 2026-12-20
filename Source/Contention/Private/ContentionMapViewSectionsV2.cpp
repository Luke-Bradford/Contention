#include "ContentionMapView.h"

#include "Algo/AllOf.h"
#include "Components/StaticMeshComponent.h"
#include "Contention.h"
#include "ContentionBuildingFire.h"
#include "ContentionCoords.h"
#include "ContentionMapMesh.h"
#include "ContentionSimSubsystem.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "simcore/building.h"

// Buildings drawn by section from the sim (#852, docs/design/destruction-v2.md 11). The sim says which section or roof cell is
// holed, breached, open or fallen, and where (u); this file draws a grey-box piece for each, the same from a live fight, a load
// or a reset (the read API, 11.3). Nothing here is read back by a rule (CLAUDE.md rule 3). Look work (the section kit, materials,
// debris) is Codex's: it fills ContentionSections::IPresenter in place of the dark boxes below.

namespace
{
using ContentionCoords::CmPerMetre;
using namespace ContentionSections;

constexpr float OutsetM = 0.03f;       // opening boxes sit this far out of the wall line
constexpr float BoxThicknessM = 0.1f;  // and are this thick, so a hole reads as dark depth
constexpr float RoofSlabM = 0.05f;
// Grey-box roof rise over the eaves: the pitch of the nearest edge (a roof plane of about 30 degrees), capped (map 01's ridges
// are 3 m or less over the eaves). The real roof is the model's; the square only has to sit on top of it.
constexpr float RoofRisePerM = 0.58f;
constexpr float RoofRiseMaxM = 3.f;
// On a model (#1199): a wall's top is read this far in from its wall line (so a part that only meets the wall at a corner is not
// taken for it), a part holds a point to within ModelSlackM, and a hit on a wall is aimed at least WallTopClearM under its top.
constexpr float WallInsetM = 0.3f;
constexpr float ModelSlackM = 0.05f;
constexpr float WallHitSlackM = 0.5f;
constexpr float WallTopClearM = 0.3f;
// A wall hit's dust and debris start this far over the floor of the storey it hit (window-high on the shell's storey).
constexpr float WallHitUpM = 1.2f;

const FLinearColor OpeningColour(0.015f, 0.013f, 0.012f);

uint64 PieceKey(uint32 Face, uint32 Bay, int32 Storey)
{
	return (static_cast<uint64>(Face) << 40) | (static_cast<uint64>(Bay & 0xFFFFFFu) << 8) | static_cast<uint64>(Storey & 0xFF);
}
uint64 RoofPieceKey(int32 X, int32 Y)
{
	return (1ull << 63) | (static_cast<uint64>(X & 0xFFFF) << 16) | static_cast<uint64>(Y & 0xFFFF);
}

float DistToEdges(TConstArrayView<FVector2f> Poly, FVector2f P)
{
	float Best = TNumericLimits<float>::Max();
	for (int32 I = 0; I < Poly.Num(); ++I)
	{
		const FVector2f A = Poly[I];
		const FVector2f B = Poly[(I + 1) % Poly.Num()];
		const FVector2f AB = B - A;
		const float L2 = FVector2f::DotProduct(AB, AB);
		const float T = L2 > 0.f ? FMath::Clamp(FVector2f::DotProduct(P - A, AB) / L2, 0.f, 1.f) : 0.f;
		Best = FMath::Min(Best, FVector2f::Distance(P, A + AB * T));
	}
	return Best;
}
} // namespace

UStaticMeshComponent* AContentionMapView::AddSectionBox(uint32 Building, uint64 Key, const FVector& CentreWorld, const FRotator& Rotation, const FVector& SizeM)
{
	if (!Cube)
	{
		return nullptr;
	}
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetStaticMesh(Cube);
	C->SetMaterial(0, Tinted(OpeningColour));
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision); // presentation only: the sim decides cover and sight
	C->CastShadow = false;
	C->SetupAttachment(RootComponent);
	C->SetWorldTransform(FTransform(Rotation, CentreWorld, SizeM)); // the engine cube is 1 m: scale = metres
	C->RegisterComponent();
	SectionPieces.FindOrAdd(Building).FindOrAdd(Key).Add(C);
	++SectionPiecesDrawn;
	return C;
}

void AContentionMapView::ClearBuilding(uint32 Building)
{
	if (TMap<uint64, TArray<TWeakObjectPtr<UActorComponent>>>* Parts = SectionPieces.Find(Building))
	{
		for (TPair<uint64, TArray<TWeakObjectPtr<UActorComponent>>>& P : *Parts)
		{
			for (TWeakObjectPtr<UActorComponent>& C : P.Value)
			{
				if (UActorComponent* Part = C.Get())
				{
					Part->DestroyComponent();
				}
			}
		}
		Parts->Reset();
	}
	SectionSigs.Remove(Building);
}

namespace
{
void ClearPiece(TMap<uint32, TMap<uint64, TArray<TWeakObjectPtr<UActorComponent>>>>& All, uint32 Building, uint64 Key)
{
	TMap<uint64, TArray<TWeakObjectPtr<UActorComponent>>>* Parts = All.Find(Building);
	TArray<TWeakObjectPtr<UActorComponent>>* Old = Parts ? Parts->Find(Key) : nullptr;
	if (!Old)
	{
		return;
	}
	for (TWeakObjectPtr<UActorComponent>& C : *Old)
	{
		if (UActorComponent* Part = C.Get())
		{
			Part->DestroyComponent();
		}
	}
	Parts->Remove(Key);
}
} // namespace

void AContentionMapView::DrawSection(const FSectionDraw& Draw)
{
	const uint64 Key = PieceKey(Draw.Face, Draw.Bay, Draw.Storey);
	const FOpening O = OpeningFor(Draw.State, Draw.Storey, Draw.U);
	const uint32 Sig = (static_cast<uint32>(Draw.State) << 8) | Draw.U;
	if (O.bDrawn && KeepPiece(Draw.Building, Key, Sig))
	{
		return; // already drawn exactly so (a whole read after the events that made it)
	}
	ClearPiece(SectionPieces, Draw.Building, Key);
	SectionSigs.FindOrAdd(Draw.Building).Remove(Key);
	if (!O.bDrawn || !BuildingDraws.IsValidIndex(static_cast<int32>(Draw.Building)))
	{
		return; // intact: nothing to add; fallen: hidden (the whole ruin or the half that fell is the building mesh's)
	}
	const FBuildingDraw& B = BuildingDraws[Draw.Building];
	const FSectionFrame& F = Draw.Frame;
	float UpM = O.UpM, HeightM = O.HeightM;
	if (DrawnByModel(Draw.Building))
	{
		// On a model the opening is on the model's storey (#1228): its bottom and top on the sim's 3.5 m storey map onto the model's
		// floor and window band (its 2.84 m storeys), so an upper-floor opening sits on the upper windows. A model that draws no such
		// storey (a half-down model keeps only its ground floor's windows) has no wall there; a model without Window_ sockets keeps the
		// sim's heights.
		// The sim's frame first (F.BaseHeightM is the storey's floor, ContentionSections::MakeFrame); MapSpan replaces both only when
		// it maps them onto the model's storey.
		float BottomM = F.BaseHeightM + O.UpM - O.HeightM * 0.5f;
		float TopM = F.BaseHeightM + O.UpM + O.HeightM * 0.5f;
		const ContentionModelStoreys::ESpan Span = ContentionModelStoreys::MapSpan(B.Storeys, Draw.Storey, O.UpM - O.HeightM * 0.5f,
			O.UpM + O.HeightM * 0.5f, B.Spec.StoreyM, BottomM, TopM);
		if (Span == ContentionModelStoreys::ESpan::Dropped)
		{
			++SectionPiecesOffModel;
			return;
		}
		// The wall stops at its part's eaves (#1199: a 3 m wing under the sim's 9 m prism), or at the gable's slope: an opening
		// centred over that top has no wall to sit in (it would float on the roof), and one under it is cut at the top.
		float WallTopM = 0.f;
		const float CentreM = (BottomM + TopM) * 0.5f;
		if (!ModelWallTopAt(Draw.Building, F.OriginM + F.TangentM * O.AlongM, F.NormalM, WallTopM) || CentreM >= WallTopM)
		{
			++SectionPiecesOffModel;
			return;
		}
		TopM = FMath::Min(TopM, WallTopM);
		HeightM = TopM - BottomM;
		UpM = (TopM + BottomM) * 0.5f - F.BaseHeightM;
		SectionPiecesOnStoreys += Span == ContentionModelStoreys::ESpan::Mapped ? 1 : 0;
	}
	const FVector2f At = F.OriginM + F.TangentM * O.AlongM + F.NormalM * (OutsetM + BoxThicknessM * 0.5f - 0.05f);
	const float ZCm = (B.Spec.BaseM + F.BaseHeightM + UpM) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
	const float YawDeg = -FMath::RadiansToDegrees(FMath::Atan2(F.TangentM.Y, F.TangentM.X)); // sim y flips into world -Y
	AddSectionBox(Draw.Building, Key, ContentionCoords::ToWorld(At, ZCm), FRotator(0.f, YawDeg, 0.f), FVector(O.WidthM, BoxThicknessM, HeightM));
	SectionSigs.FindOrAdd(Draw.Building).Add(Key, Sig);
	if (RebuildKeep)
	{
		RebuildKeep->Add(Key);
	}
}

bool AContentionMapView::KeepPiece(uint32 Building, uint64 Key, uint32 Sig)
{
	// A piece drawn with the same state and u is kept (a rebuild after the events that drew it changes nothing on screen).
	const TMap<uint64, uint32>* Sigs = SectionSigs.Find(Building);
	const uint32* Old = Sigs ? Sigs->Find(Key) : nullptr;
	const TMap<uint64, TArray<TWeakObjectPtr<UActorComponent>>>* Parts = SectionPieces.Find(Building);
	if (!Old || *Old != Sig || !Parts || !Parts->Contains(Key))
	{
		return false;
	}
	if (RebuildKeep)
	{
		RebuildKeep->Add(Key);
	}
	return true;
}

void AContentionMapView::DrawRoofCell(const FRoofDraw& Draw)
{
	const uint64 Key = RoofPieceKey(Draw.CellX, Draw.CellY);
	const float Side = RoofMarkerM(Draw); // none once the roof is gone whole (the fire has fallen, or the building stands in state 2+)
	const uint32 Sig = static_cast<uint32>(Draw.State);
	if (Side > 0.f && KeepPiece(Draw.Building, Key, Sig))
	{
		return;
	}
	ClearPiece(SectionPieces, Draw.Building, Key);
	SectionSigs.FindOrAdd(Draw.Building).Remove(Key);
	if (Side <= 0.f || !BuildingDraws.IsValidIndex(static_cast<int32>(Draw.Building)))
	{
		SectionPiecesOffModel += Draw.bOffRoof && !Draw.bRoofGone && RoofOpeningM(Draw.State) > 0.f ? 1 : 0;
		return;
	}
	const FBuildingDraw& B = BuildingDraws[Draw.Building];
	const FVector2f Centre = Draw.CellMinM + FVector2f(1.f, 1.f);
	// Laid on the roof plane (#1199: a model's pitched roof; the shell's marker lies flat, SlopeM zero), half the slab above it.
	const double ZCm = (B.Spec.BaseM + Draw.TopM) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
	const FVector OnRoof = ContentionCoords::ToWorld(Centre, ZCm);
	// The roof plane's two tangents through ToWorld (sim y north is world -Y there), so the normal follows the one convention.
	const FVector AlongX = ContentionCoords::ToWorld(Centre + FVector2f(1.f, 0.f), ZCm + Draw.SlopeM.X * CmPerMetre) - OnRoof;
	const FVector AlongY = ContentionCoords::ToWorld(Centre + FVector2f(0.f, 1.f), ZCm + Draw.SlopeM.Y * CmPerMetre) - OnRoof;
	FVector Up = FVector::CrossProduct(AlongX, AlongY).GetSafeNormal();
	Up = Up.Z < 0.0 ? -Up : Up; // the side facing the sky, whatever the handedness of the cross product
	AddSectionBox(Draw.Building, Key, OnRoof + Up * (RoofSlabM * CmPerMetre * 0.5f), FRotationMatrix::MakeFromZX(Up, FVector::ForwardVector).Rotator(),
		FVector(Side, Side, RoofSlabM));
	SectionSigs.FindOrAdd(Draw.Building).Add(Key, Sig);
	if (RebuildKeep)
	{
		RebuildKeep->Add(Key);
	}
}

bool AContentionMapView::BuildingSurfacePoint(uint32 Building, bool bRoof, FVector2f AtM, int32 Storey, FVector& OutWorld) const
{
	if (!BuildingDraws.IsValidIndex(static_cast<int32>(Building)))
	{
		return false;
	}
	const FBuildingDraw& B = BuildingDraws[Building];
	float HeightM = 0.f;
	FVector2f Slope;
	if (DrawnByModel(Building))
	{
		// The model's roof (#1199): a roof hit off it has nowhere to land. A wall hit stays under the wall's top there; the wall's side
		// is not known here, so the top is read across both axes and the lower one kept (by a wing that is the wing's, never the house's).
		float TopM = 0.f;
		if (bRoof)
		{
			if (!ModelRoofAt(Building, AtM, ModelSlackM, TopM, Slope))
			{
				return false;
			}
			HeightM = TopM;
		}
		else
		{
			float AcrossY = 0.f;
			const bool bX = ModelWallTopAt(Building, AtM, FVector2f(1.f, 0.f), TopM);
			const bool bY = ModelWallTopAt(Building, AtM, FVector2f(0.f, 1.f), AcrossY);
			TopM = bX && bY ? FMath::Min(TopM, AcrossY) : (bX ? TopM : AcrossY);
			if (!bX && !bY && !ModelRoofAt(Building, AtM, WallHitSlackM, TopM, Slope))
			{
				return false;
			}
			float OnStoreyM = static_cast<float>(Storey) * B.Spec.StoreyM + WallHitUpM;
			ContentionModelStoreys::MapHeight(B.Storeys, Storey, WallHitUpM, B.Spec.StoreyM, OnStoreyM); // #1228: on the model's storey, if it has it
			HeightM = FMath::Max(0.5f, FMath::Min(OnStoreyM, TopM - WallTopClearM));
		}
	}
	else if (bRoof)
	{
		HeightM = B.Spec.HeightM + FMath::Min(RoofRiseMaxM, DistToEdges(B.Spec.Polygon, AtM) * RoofRisePerM);
	}
	else
	{
		HeightM = static_cast<float>(Storey) * B.Spec.StoreyM + WallHitUpM; // window-high on the storey
	}
	OutWorld = ContentionCoords::ToWorld(AtM, (B.Spec.BaseM + HeightM) * CmPerMetre + ContentionMapMesh::GroundLiftCm);
	return true;
}

bool AContentionMapView::FillSectionDraw(uint32 Building, const FSectionRec& R, const simcore::World& Sim, FSectionDraw& D) const
{
	const simcore::BuildingInfo& Info = Sim.buildingInfo(Building);
	if (R.Face >= Info.faces.size() || !BuildingDraws.IsValidIndex(static_cast<int32>(Building)))
	{
		return false;
	}
	const FBuildingDraw& B = BuildingDraws[Building];
	const UContentionSimSubsystem* Subsystem = SimSubsystem();
	const FString MapId = Subsystem && Subsystem->GetMap() ? FString(UTF8_TO_TCHAR(Subsystem->GetMap()->id.c_str())) : FString();
	const simcore::BuildingFace& Face = Info.faces[R.Face];
	const simcore::Vec2 N = Info.faceNormal[R.Face];
	const FVector2f BayCentre((R.CellX + 0.5f) * 2.f, (R.CellY + 0.5f) * 2.f);
	if (!MakeFrame(FVector2f(static_cast<float>(Face.a.x), static_cast<float>(Face.a.y)), FVector2f(static_cast<float>(Face.b.x), static_cast<float>(Face.b.y)),
			FVector2f(static_cast<float>(N.x), static_cast<float>(N.y)), BayCentre, R.Storey, B.Spec.StoreyM, D.Frame))
	{
		return false;
	}
	D.Building = Building;
	D.BuildingId = B.Spec.Id;
	D.Construction = B.Spec.Look;
	D.State = R.State;
	D.U = R.U;
	D.Storey = R.Storey;
	D.Face = R.Face;
	D.Bay = R.Bay;
	D.CosmeticSeed = CosmeticSeed(MapId, D.BuildingId, SectionIdString(D.BuildingId, R.Face, R.Bay, R.Storey));
	return true;
}

bool AContentionMapView::FillRoofDraw(uint32 Building, const FRoofRec& R, FRoofDraw& D) const
{
	if (!BuildingDraws.IsValidIndex(static_cast<int32>(Building)))
	{
		return false;
	}
	const FBuildingDraw& B = BuildingDraws[Building];
	const UContentionSimSubsystem* Subsystem = SimSubsystem();
	const FString MapId = Subsystem && Subsystem->GetMap() ? FString(UTF8_TO_TCHAR(Subsystem->GetMap()->id.c_str())) : FString();
	D.Building = Building;
	D.BuildingId = B.Spec.Id;
	D.Construction = B.Spec.Look;
	D.CellX = R.CellX;
	D.CellY = R.CellY;
	D.CellMinM = FVector2f(R.CellX * 2.f, R.CellY * 2.f);
	D.State = R.State;
	const bool bFireRoofGone = Subsystem && Subsystem->GetSim() && ContentionBuildingFire::RoofGone(Subsystem->GetSim()->buildingFireStage(Building));
	D.bRoofGone = !RoofStanding(B.Drawn, bFireRoofGone); // no marker over a roof that is not drawn (#616: state 2+, the fallen half)
	D.CosmeticSeed = CosmeticSeed(MapId, D.BuildingId, RoofIdString(D.BuildingId, R.CellX, R.CellY));
	const FVector2f Centre = D.CellMinM + FVector2f(1.f, 1.f);
	if (DrawnByModel(Building))
	{
		// The model's roof (#1199), not the shell's: the shell's eaves are the sim's height_m (the main range's ridge), and its roof stood
		// 1.3 to 6.2 m over the models' (village_house_1, farmhouse), so from the game camera its markers hung behind the model. A cell
		// no part covers has none.
		D.bOffRoof = !ModelRoofAt(Building, Centre, ModelSlackM, D.TopM, D.SlopeM);
		return true;
	}
	FVector Top;
	if (!BuildingSurfacePoint(Building, true, Centre, 0, Top))
	{
		return false;
	}
	D.TopM = (static_cast<float>(Top.Z) - ContentionMapMesh::GroundLiftCm) / CmPerMetre - B.Spec.BaseM;
	return true;
}

bool AContentionMapView::DrawnByModel(uint32 Building) const
{
	return BuildingDraws.IsValidIndex(static_cast<int32>(Building)) && BuildingDraws[Building].Model.IsValid();
}

bool AContentionMapView::ModelWallTopAt(uint32 Building, FVector2f OnWallM, FVector2f AcrossM, float& OutTopM) const
{
	const FVector2f Across = AcrossM.GetSafeNormal();
	bool bFound = false;
	for (const float Side : {1.f, -1.f})
	{
		float H = 0.f;
		FVector2f Slope;
		if (ModelRoofAt(Building, OnWallM + Across * (Side * WallInsetM), ModelSlackM, H, Slope))
		{
			OutTopM = bFound ? FMath::Min(OutTopM, H) : H;
			bFound = true;
		}
	}
	return bFound;
}

bool AContentionMapView::ModelRoofAt(uint32 Building, FVector2f AtM, float SlackM, float& OutHeightM, FVector2f& OutSlope) const
{
	if (!DrawnByModel(Building))
	{
		return false;
	}
	const FBuildingDraw& B = BuildingDraws[Building];
	float H = 0.f;
	if (!ContentionBuildingParts::RoofAt(B.Massing, AtM, SlackM, H, OutSlope))
	{
		return false; // off every part, or no massing in the plan: no roof of the model's to mark
	}
	OutHeightM = H - ContentionBuildingModel::GroundSinkM; // the model stands that far under the building's ground
	return true;
}

void AContentionMapView::RebuildSections(uint32 Building, const simcore::World& Sim)
{
	++SectionRebuilds;
	FBuildingSections Read;
	if (!ReadBuilding(Sim, Building, Read))
	{
		ClearBuilding(Building);
		return;
	}
	SectionRevisionSeen.Add(Building, Read.Revision);
	if (Read.BuildingState >= ContentionBuildingMesh::StateRuined)
	{
		ClearBuilding(Building);
		return; // a ruin is the whole ruin mesh: no sections left to open
	}
	// A whole read draws what the sim holds and drops what it no longer shows; a piece already drawn as it is read is left alone.
	TSet<uint64> Keep;
	RebuildKeep = &Keep;
	TArray<uint64> Keys;
	Read.Sections.GetKeys(Keys);
	Keys.Sort();
	for (const uint64 K : Keys)
	{
		FSectionDraw D;
		if (FillSectionDraw(Building, Read.Sections[K], Sim, D))
		{
			DrawSection(D);
		}
	}
	TArray<uint64> RoofKeys;
	Read.Roofs.GetKeys(RoofKeys);
	RoofKeys.Sort();
	for (const uint64 K : RoofKeys)
	{
		FRoofDraw D;
		if (FillRoofDraw(Building, Read.Roofs[K], D))
		{
			DrawRoofCell(D);
		}
	}
	RebuildKeep = nullptr;
	if (TMap<uint64, TArray<TWeakObjectPtr<UActorComponent>>>* Parts = SectionPieces.Find(Building))
	{
		TArray<uint64> Drawn;
		Parts->GetKeys(Drawn);
		for (const uint64 K : Drawn)
		{
			if (!Keep.Contains(K))
			{
				ClearPiece(SectionPieces, Building, K);
				if (TMap<uint64, uint32>* Sigs = SectionSigs.Find(Building))
				{
					Sigs->Remove(K);
				}
			}
		}
	}
}

void AContentionMapView::SyncSections()
{
	const UContentionSimSubsystem* Subsystem = SimSubsystem();
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	if (!Sim || !Sim->sectionsOn())
	{
		return;
	}
	if (SectionsSimPtr != Sim || Sim->tick() < SectionsLastTick)
	{
		// A new battle, a reset or a loaded snapshot: nothing seen so far applies. Events of the new run are new.
		for (TPair<uint32, TMap<uint64, TArray<TWeakObjectPtr<UActorComponent>>>>& B : SectionPieces)
		{
			ClearBuilding(B.Key);
		}
		SectionPieces.Reset();
		SectionRevisionSeen.Reset();
		SectionLedger.Reset();
		SectionsSimPtr = Sim;
	}
	SectionsLastTick = Sim->tick();
	const uint32 Count = FMath::Min<uint32>(Sim->buildingCount(), static_cast<uint32>(BuildingDraws.Num()));
	for (uint32 B = 0; B < Count; ++B)
	{
		const uint32* Seen = SectionRevisionSeen.Find(B);
		if (!Seen || (*Seen != Sim->buildingRevision(B) && !SectionLedger.HasPending(B)))
		{
			SectionLedger.MarkStale(B); // buildingRevision says what we drew is out of date: read it whole
		}
	}
	const FLedger::FFrame Frame = SectionLedger.TakeDirty();
	for (const uint32 B : Frame.Rebuild)
	{
		if (B < Count)
		{
			RebuildSections(B, *Sim);
		}
	}
	// The pieces that changed this frame, each once (the ledger coalesced them); a rebuilt building's pieces are not here.
	for (const FLedger::FDirty& P : Frame.Pieces)
	{
		if (P.Building >= Count)
		{
			continue;
		}
		if (P.bRoof)
		{
			// building-fire.md 8: a roof hit on a building whose fire has fallen (stage 3+) leaves the cell drawn gone.
			FRoofRec Roof = P.Roof;
			Roof.State = DrawnRoof(Roof.State, Sim->buildingFireStage(P.Building));
			FRoofDraw D;
			if (FillRoofDraw(P.Building, Roof, D))
			{
				DrawRoofCell(D);
			}
		}
		else
		{
			FSectionDraw D;
			if (FillSectionDraw(P.Building, P.Section, *Sim, D))
			{
				DrawSection(D);
			}
		}
	}
	// The revision is not advanced here: the next frame reads each of these buildings whole (nothing waits for it any more), and a piece
	// already drawn as the read says is kept, so a missed or reordered event is repaired by the sim's own answer, not lost.
}

void AContentionMapView::DemoSections(uint32 Building, int32 OnStorey)
{
	const UContentionSimSubsystem* Subsystem = SimSubsystem();
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	if (!Sim || Building >= Sim->buildingCount())
	{
		return;
	}
	const simcore::BuildingInfo& Info = Sim->buildingInfo(Building);
	// Every facade cell of the first two faces that have bays gets a state by its bay: 0 holed (u 2), 1 holed (u 10), 2 holed (u 18),
	// 3 breached on the ground floor, 4 breached on the first floor; the first cells of the roof are holed, then open. With OnStorey
	// (#1228: a holed upper floor on a model), every one of those sections is on that storey, if the building has it.
	int32 Drawn = 0;
	for (size_t I = 0; I < Info.facade.size(); ++I)
	{
		const uint32 Face = Info.facadeFace[I];
		const uint32 Bay = Info.facadeBay[I];
		if (Face >= 2 || Bay > 4)
		{
			continue;
		}
		FSectionRec R;
		R.CellX = static_cast<int32>(Info.facade[I].x);
		R.CellY = static_cast<int32>(Info.facade[I].y);
		R.Face = Face;
		R.Bay = Bay;
		R.Storey = OnStorey >= 0 ? OnStorey : (Bay == 4 && Info.floors > 1 ? 1 : 0);
		if (R.Storey >= static_cast<int32>(Info.floors))
		{
			continue;
		}
		R.State = Bay >= 3 ? ESectionState::Breached : ESectionState::Holed;
		R.U = Bay == 0 ? 2 : (Bay == 1 ? 10 : 18);
		FSectionDraw D;
		if (FillSectionDraw(Building, R, *Sim, D))
		{
			DrawSection(D);
			++Drawn;
		}
	}
	int32 Roofs = 0;
	for (const simcore::CellXY& C : Info.cells)
	{
		if (Roofs >= 4)
		{
			break;
		}
		if ((C.x + C.y) % 3 != 0)
		{
			continue;
		}
		FRoofRec R;
		R.CellX = static_cast<int32>(C.x);
		R.CellY = static_cast<int32>(C.y);
		R.State = (Roofs & 1) ? ERoofState::Open : ERoofState::Holed;
		FRoofDraw D;
		if (FillRoofDraw(Building, R, D))
		{
			DrawRoofCell(D);
			++Roofs;
		}
	}
	UE_LOG(LogContention, Display, TEXT("Contention.SectionDemo: building %u: %d sections, %d roof cells drawn (look-dev, not sim state)"), Building, Drawn, Roofs);
}

namespace
{
// Contention.SectionDemo <building index> [storey]: look-dev only. Draws grey-box openings on the first faces and the roof of a
// building the way the sim's events would, without a fight, to check the frames and sizes at any camera height (with a storey, all
// on that storey: #1228's holed upper floor). Not sim state; nothing reads it.
FAutoConsoleCommandWithWorldAndArgs SectionDemoCommand(TEXT("Contention.SectionDemo"),
	TEXT("Contention.SectionDemo <building index> [storey]: draw demo section openings and roof holes on a building (look-dev); with a storey, every demo section is on it."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		int32 Building = 0, Storey = INDEX_NONE;
		// The storey: one or two digits, checked before LexTryParseString, which is lenient (review lesson 74).
		const auto Digits = [](const FString& Text) { return Text.Len() >= 1 && Text.Len() <= 2 && Algo::AllOf(Text, [](TCHAR C) { return FChar::IsDigit(C); }); };
		if (!World || Args.Num() < 1 || Args.Num() > 2 || !LexTryParseString(Building, *Args[0]) || Building < 0
			|| (Args.Num() == 2 && (!Digits(Args[1]) || !LexTryParseString(Storey, *Args[1]))))
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.SectionDemo <building index> [storey]"));
			return;
		}
		for (TActorIterator<AContentionMapView> It(World); It; ++It)
		{
			It->DemoSections(static_cast<uint32>(Building), Storey);
		}
	}));
} // namespace
