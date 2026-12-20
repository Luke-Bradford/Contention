#include "ContentionDestructionFxComponent.h"

#include "Components/DecalComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Contention.h"
#include "ContentionCoords.h"
#include "ContentionMapView.h"
#include "ContentionSimSubsystem.h"
#include "ContentionVfxComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "simcore/world.h"

// See the header. Nothing here decides a rule: every job comes from an event the sim already emitted, and nothing is read back.

namespace
{
using ContentionCoords::CmPerMetre;
using namespace ContentionDestructionFx;

// Debris that has landed and been frozen stays as a static mesh; past this many the oldest goes (vfx.json caps the live bodies,
// not the still ones).
constexpr int32 FrozenKept = 600;
// A fire counts against fires_live for this long (s): the vehicle fire's default burn_s (FBrewUp::BurnS in ContentionVfx.h, no vfx.json override), the length of the flames Vfx->AddFire draws.
constexpr float FireFullS = 60.f;
// A blast marks a building section when it lands inside the footprint or this close to a wall (m).
constexpr float SectionMarginM = 3.f;
// How high a chip sits on a struck cell, and how far it is moved back out of the cell toward the shooter (m).
constexpr float ChipHeightM = 1.1f;
constexpr float ChipBackM = 0.35f;
// What the cell size of the grid is, in metres.
constexpr float CellM = 2.f;

// Contention.DestructionFx 0: the cosmetic layer draws nothing, for a before and after of frame time (the rule swaps are not touched).
TAutoConsoleVariable<int32> CVarDestructionFx(TEXT("Contention.DestructionFx"), 1,
	TEXT("1 draws destruction's cosmetic layer (dust, debris, chips, section marks, fire, shake); 0 draws none of it."), ECVF_Default);

// Debris kinds (FJob::B): a colour each.
enum EDebrisKind : int32 { Masonry = 0, Plaster = 1, Timber = 2, Metal = 3 };
const TCHAR* KindName(int32 Kind)
{
	static const TCHAR* const Names[] = {TEXT("masonry"), TEXT("plaster"), TEXT("timber"), TEXT("metal")};
	return Names[FMath::Clamp(Kind, 0, 3)];
}
FLinearColor KindColour(int32 Kind)
{
	switch (Kind)
	{
	case Plaster: return FLinearColor(0.34f, 0.31f, 0.27f);
	case Timber: return FLinearColor(0.10f, 0.065f, 0.035f);
	case Metal: return FLinearColor(0.04f, 0.04f, 0.04f);
	default: return FLinearColor(0.16f, 0.13f, 0.11f);
	}
}

FVector2f CellCentre(simcore::CellXY C) { return FVector2f((C.x + 0.5f) * CellM, (C.y + 0.5f) * CellM); }
} // namespace

UContentionDestructionFxComponent::UContentionDestructionFxComponent()
{
	PrimaryComponentTick.bCanEverTick = false; // the battle view calls Render
}

bool UContentionDestructionFxComponent::Init(UContentionSimSubsystem* InSubsystem, UContentionVfxComponent* InVfx)
{
	Subsystem = InSubsystem;
	Vfx = InVfx;
	const simcore::DataTables* Data = Subsystem ? Subsystem->GetData() : nullptr;
	if (!Data)
	{
		return false;
	}
	ContentionDestructionFx::LoadConfig(Config);
	// The matrix by weapon index, so an Impact event's weapon reads its points without a string compare.
	Matrix.Reset();
	Matrix.SetNum(static_cast<int32>(Data->weapons.size()));
	for (TStaticArray<int32, 11>& Row : Matrix)
	{
		for (int32 C = 0; C < 11; ++C)
		{
			Row[C] = 0;
		}
	}
	if (Data->combat)
	{
		for (const auto& Entry : Data->combat->destruction.matrix)
		{
			for (size_t W = 0; W < Data->weapons.size(); ++W)
			{
				if (Data->weapons[W].id == Entry.first)
				{
					for (size_t C = 0; C < Entry.second.size() && C < 11; ++C)
					{
						Matrix[static_cast<int32>(W)][static_cast<int32>(C)] = Entry.second[C];
					}
				}
			}
		}
	}
	bReady = true;
	UE_LOG(LogContention, Display,
		TEXT("Destruction fx: swaps %d/frame, chips %d, debris bodies %d for %.1f s, fires %d, shake sources %d (%.0f m, %.1f s), strip at %d points"),
		Config.SwapsPerFrame, Config.ChipsLive, Config.DebrisBodiesLive, Config.DebrisLifeS, Config.FiresLive, Config.ShakeSourcesLive,
		Config.FoliageShakeM, Config.FoliageShakeS, Config.TreeStripPoints);
	return true;
}

int32 UContentionDestructionFxComponent::WeaponPoints(uint32 Weapon, int32 Class) const
{
	return Matrix.IsValidIndex(static_cast<int32>(Weapon)) && Class >= 0 && Class < 11 ? Matrix[static_cast<int32>(Weapon)][Class] : 0;
}

FVector UContentionDestructionFxComponent::WorldAt(FVector2f AtM, float AboveCm) const
{
	const AContentionMapView* View = Subsystem ? Subsystem->GetMapView() : nullptr;
	const float GroundM = View ? View->DrawnGroundM(AtM.X, AtM.Y) : 0.f;
	return ContentionCoords::ToWorld(AtM, GroundM * CmPerMetre + AboveCm);
}

void UContentionDestructionFxComponent::Queue(const FJob& Job)
{
	Jobs.Push(Job);
	PeakQueued = FMath::Max(PeakQueued, Jobs.Num());
}

void UContentionDestructionFxComponent::Present(TConstArrayView<simcore::CombatEvent> Events, float Now)
{
	using simcore::CombatEventType;
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	const simcore::DataTables* Data = Subsystem ? Subsystem->GetData() : nullptr;
	AContentionMapView* View = Subsystem ? Subsystem->GetMapViewForPresentation() : nullptr;
	if (!bReady || !Sim || !Data || !View || CVarDestructionFx.GetValueOnGameThread() == 0)
	{
		return;
	}
	for (const simcore::CombatEvent& E : Events)
	{
		uint32 Seed = HashCombine(static_cast<uint32>(E.type), HashCombine(E.prop, HashCombine(E.building, E.cell.x * 4099u + E.cell.y)));
		const bool bNewSection = View->AcceptSectionEvent(E); // destruction v2 (#852): dedupe by (tick, seq), and the view draws the pieces
		NumBuildingHits += bNewSection && E.type == CombatEventType::BuildingHit;
		if (E.type == CombatEventType::CellDamaged) // ground damage (#853): the cell's offset is read again, its fine tiles rebuilt
		{
			View->NoteGroundCell(E.cell.x, E.cell.y);
		}
		else if (E.type == CombatEventType::BuildingDamaged && E.buildingState >= 3)
		{
			View->NoteGroundBuilding(E.building); // the spill on its door cells
		}
		NumSectionEvents += bNewSection && (E.type == CombatEventType::SectionDamaged || E.type == CombatEventType::RoofDamaged);
		switch (E.type)
		{
		case CombatEventType::Impact:
		{
			if (E.shell == simcore::Shell::Smoke)
			{
				break; // a smoke round blasts nothing (combat.md 6.5): no section mark, no shaken foliage, no crater
			}
			const FVector2f At(static_cast<float>(E.at.x), static_cast<float>(E.at.y));
			if (!Sim->sectionsOn() && WeaponPoints(E.weapon, static_cast<int32>(simcore::DestructionClass::Building)) > 0) // v2: BuildingHit marks the section
			{
				FJob J;
				J.Kind = EJob::SectionMark;
				J.AtM = At;
				Queue(J);
			}
			// A blast that wears woods, hedges or lone trees shakes the foliage around it (the oldest source goes past the cap).
			if (Config.ShakeSourcesLive > 0
				&& (WeaponPoints(E.weapon, static_cast<int32>(simcore::DestructionClass::Forest)) > 0
				|| WeaponPoints(E.weapon, static_cast<int32>(simcore::DestructionClass::Tree)) > 0
				|| WeaponPoints(E.weapon, static_cast<int32>(simcore::DestructionClass::Hedge)) > 0))
			{
				Shakes.Add({At, Now});
				++NumShakes;
				while (Shakes.Num() > Config.ShakeSourcesLive)
				{
					Shakes.RemoveAt(0, 1, EAllowShrinking::No);
				}
			}
			break;
		}
		case CombatEventType::CoverHit:
		case CombatEventType::Hit:
			if (E.struck && E.shooter < Sim->soldierCount())
			{
				const FVector2f Cell = CellCentre(E.cell);
				const simcore::Vec2 From = Sim->soldierPosition(E.shooter);
				const FVector2f Toward = (Cell - FVector2f(static_cast<float>(From.x), static_cast<float>(From.y))).GetSafeNormal();
				FJob J;
				J.Kind = EJob::Chip;
				J.AtM = Cell - Toward * ChipBackM;
				J.At = WorldAt(J.AtM, ChipHeightM * CmPerMetre);
				J.Dir = FVector(Toward.X, -Toward.Y, 0.f); // sim y flips into world -Y
				J.Seed = Seed;
				Queue(J);
			}
			break;
		case CombatEventType::PropDamaged:
		{
			if (!Data->combat || E.prop >= Sim->propCount() || Sim->propCells(E.prop).empty())
			{
				break;
			}
			const std::vector<simcore::CellXY>& Cells = Sim->propCells(E.prop);
			FVector2f Mid = FVector2f::ZeroVector;
			for (const simcore::CellXY& C : Cells)
			{
				Mid += CellCentre(C);
			}
			Mid /= static_cast<float>(Cells.size());
			const float RadiusM = FMath::Clamp(FMath::Sqrt(static_cast<float>(Cells.size())) * CellM * 0.6f, 1.5f, 6.f);
			const simcore::DestructionClass Class = simcore::destructionClassOf(Sim->propType(E.prop));
			const int32 Kind = Class == simcore::DestructionClass::Vehicle ? Metal : Timber;
			FJob Dust;
			Dust.Kind = EJob::Dust;
			Dust.AtM = Mid;
			Dust.At = WorldAt(Mid, 80.f);
			Dust.RadiusM = RadiusM;
			Dust.Seed = Seed;
			Queue(Dust);
			FJob Debris = Dust;
			Debris.Kind = EJob::Debris;
			Debris.A = FMath::Clamp(static_cast<int32>(Cells.size()) * 2, 4, 14);
			Debris.B = Kind;
			Queue(Debris);
			// A prop that catches fire (state id "burning", destruction.md 4.1) burns until the sim moves it on.
			const simcore::DestructionClassRules& Rules = Data->combat->destruction.cls(Class);
			if (E.propState >= 0 && E.propState < static_cast<int32>(Rules.states.size()) && Rules.states[static_cast<size_t>(E.propState)].id == "burning")
			{
				FJob Fire = Dust;
				Fire.Kind = EJob::Fire;
				Fire.At = WorldAt(Mid, 120.f);
				Queue(Fire);
			}
			break;
		}
		case CombatEventType::CellDamaged:
		{
			const FVector2f Mid = CellCentre(E.cell);
			const bool bSolid = E.cellClass == simcore::DestructionClass::Wall || E.cellClass == simcore::DestructionClass::Fence;
			// A ground cell is cratered by a blast whose Niagara impact already throws soil dust (#904); the grey plaster puff
			// per cratered cell stacked into a white popcorn grid at each strike (r15-r17 barrage).
			if (E.cellClass == simcore::DestructionClass::Ground && Vfx && Vfx->ShellImpactActive())
			{
				break;
			}
			FJob Dust;
			Dust.Kind = EJob::Dust;
			Dust.AtM = Mid;
			Dust.At = WorldAt(Mid, 60.f);
			Dust.RadiusM = E.cellClass == simcore::DestructionClass::Ground ? 1.5f : 1.f;
			Dust.Seed = Seed;
			Queue(Dust);
			if (bSolid)
			{
				FJob Debris = Dust;
				Debris.Kind = EJob::Debris;
				Debris.A = E.cellClass == simcore::DestructionClass::Wall ? 6 : 3;
				Debris.B = E.cellClass == simcore::DestructionClass::Wall ? Masonry : Timber;
				Queue(Debris);
			}
			break;
		}
		case CombatEventType::TreeDamaged:
		{
			if (Subsystem->GetMap() && E.tree < static_cast<uint32>(Subsystem->GetMap()->trees.size()))
			{
				const simcore::MapTree& T = Subsystem->GetMap()->trees[E.tree];
				FJob Dust;
				Dust.Kind = EJob::Dust;
				Dust.AtM = FVector2f(static_cast<float>(T.x), static_cast<float>(T.y));
				Dust.At = WorldAt(Dust.AtM, 150.f);
				Dust.RadiusM = 2.f;
				Dust.Seed = Seed;
				Queue(Dust);
			}
			break;
		}
		case CombatEventType::BuildingHit:
		{
			// A hit on a wall section or roof cell (11.2): a chip or a scorch at I on the surface, through the chips' cap.
			FVector Surface;
			if (!bNewSection || !View->BuildingSurfacePoint(E.building, E.sectionKind == simcore::HitKind::Roof, FVector2f(static_cast<float>(E.at.x), static_cast<float>(E.at.y)), E.storey, Surface))
			{
				break;
			}
			FJob J;
			J.Kind = EJob::Chip;
			J.At = Surface;
			J.A = E.hitGroup == simcore::WallGroup::Bullet ? 0 : 1; // bullets pock, everything else scorches
			J.Seed = Seed;
			if (E.sectionKind == simcore::HitKind::Roof)
			{
				J.Dir = FVector(0.f, 0.f, -1.f);
			}
			else
			{
				const simcore::BuildingInfo& Info = Sim->buildingInfo(E.building);
				const simcore::Vec2 N = E.face < Info.faceNormal.size() ? Info.faceNormal[E.face] : simcore::Vec2{};
				J.Dir = FVector(-static_cast<float>(N.x), static_cast<float>(N.y), 0.f); // into the wall; sim y flips into world -Y
			}
			Queue(J);
			break;
		}
		case CombatEventType::SectionDamaged:
		{
			if (!bNewSection)
			{
				break;
			}
			const FVector2f Mid = CellCentre(E.cell);
			FJob Dust;
			Dust.Kind = EJob::Dust;
			Dust.AtM = Mid;
			Dust.At = WorldAt(Mid, (static_cast<float>(E.storey) * 3.5f + 1.2f) * CmPerMetre);
			Dust.RadiusM = E.sectionState >= 2 ? 2.5f : 1.2f;
			Dust.Seed = Seed;
			Queue(Dust);
			break;
		}
		case CombatEventType::BuildingFaceHoled:
		{
			FVector2f Mid;
			if (!View->FaceMiddle(static_cast<int32>(E.building), static_cast<int32>(E.face), Mid))
			{
				break;
			}
			FJob Hole;
			Hole.Kind = EJob::FaceHoled; // v1 only: with sections the sim's SectionDamaged draws the hole where it landed
			Hole.A = static_cast<int32>(E.building);
			Hole.B = static_cast<int32>(E.face);
			if (!Sim->sectionsOn())
			{
				Queue(Hole);
			}
			FJob Dust;
			Dust.Kind = EJob::Dust;
			Dust.AtM = Mid;
			Dust.At = WorldAt(Mid, 180.f);
			Dust.RadiusM = 3.f;
			Dust.Seed = Seed;
			Queue(Dust);
			FJob Debris = Dust;
			Debris.Kind = EJob::Debris;
			Debris.A = 12;
			Debris.B = Masonry;
			Queue(Debris);
			break;
		}
		case CombatEventType::BuildingDamaged:
			if (E.buildingState >= 3 && Subsystem->GetMap() && E.building < Subsystem->GetMap()->buildings.size())
			{
				const std::vector<simcore::MapPoint>& Poly = Subsystem->GetMap()->buildings[E.building].polygon;
				FVector2f Centre(0.f);
				for (const simcore::MapPoint& P : Poly)
				{
					Centre += FVector2f(static_cast<float>(P.x), static_cast<float>(P.y));
				}
				Centre /= static_cast<float>(FMath::Max<size_t>(1, Poly.size()));
				FJob Debris;
				Debris.Kind = EJob::Debris;
				Debris.AtM = Centre;
				Debris.At = WorldAt(Centre, 400.f);
				Debris.RadiusM = 4.f;
				Debris.A = E.buildingState >= 4 ? 40 : 24;
				Debris.B = Masonry;
				Debris.Seed = Seed;
				Queue(Debris);
			}
			break;
		default:
			break;
		}
	}
}

void UContentionDestructionFxComponent::Run(const FJob& Job, float Now)
{
	AContentionMapView* View = Subsystem ? Subsystem->GetMapViewForPresentation() : nullptr;
	switch (Job.Kind)
	{
	case EJob::Dust:
		if (Vfx)
		{
			Vfx->SwapDust(Job.At, Job.RadiusM, Now, Job.Seed);
			++NumDust;
		}
		break;
	case EJob::Debris:
		SpawnDebris(Job, Now);
		break;
	case EJob::Fire:
		// fires_live is counted by FireFullS from each start: the sim can end a burn sooner (its state mesh changes), which only leaves
		// a slot unused until FireFullS is up.
		FireEnds.RemoveAll([Now](float End) { return End <= Now; });
		if (Vfx && FireEnds.Num() < Config.FiresLive) // past the cap a burning prop has no flames: its state mesh is the ember
		{
			Vfx->AddFire(Job.At, Now, Job.Seed);
			FireEnds.Add(Now + FireFullS);
			++NumFires;
		}
		break;
	case EJob::Chip:
		if (View && Config.ChipsLive > 0)
		{
			const bool bScorch = Job.A == 1; // a BuildingHit that was not a bullet (#852)
			if (UDecalComponent* D = View->AddMarkDecal(bScorch ? TEXT("soot_plume") : TEXT("shell_pocks_small"), Job.At, Job.Dir, bScorch ? 0.6f : 0.3f, 1.f, 0.f))
			{
				TArray<TWeakObjectPtr<UDecalComponent>> Out;
				Chips.Add(D, Config.ChipsLive, Out);
				for (TWeakObjectPtr<UDecalComponent>& Old : Out)
				{
					if (UDecalComponent* O = Old.Get())
					{
						O->DestroyComponent(); // the oldest goes first
					}
				}
				++NumChips;
			}
		}
		break;
	case EJob::SectionMark:
		if (View && View->MarkSection(Job.AtM, SectionMarginM))
		{
			++NumSectionMarks;
		}
		break;
	case EJob::FaceHoled:
		if (View && View->MarkFaceHoled(Job.A, Job.B))
		{
			++NumFaceHoles;
		}
		break;
	}
}

void UContentionDestructionFxComponent::SpawnDebris(const FJob& Job, float Now)
{
	AContentionMapView* View = Subsystem ? Subsystem->GetMapViewForPresentation() : nullptr;
	UStaticMesh* Cube = View ? View->DebrisCube() : nullptr;
	if (!View || !Cube || !GetWorld())
	{
		return;
	}
	const int32 Allowed = DebrisAllowed(Job.A, LiveBodies.Num(), Config.DebrisBodiesLive);
	NumDebrisSprites += Job.A - Allowed; // pieces past the cap: the swap's dust is all there is
	TObjectPtr<UMaterialInterface>* Found = DebrisMaterials.Find(KindName(Job.B));
	UMaterialInterface* Material = Found ? Found->Get() : nullptr;
	if (!Material)
	{
		Material = View->DebrisMaterial(KindColour(Job.B));
		DebrisMaterials.Add(KindName(Job.B), Material);
	}
	FRandomStream R(static_cast<int32>(Job.Seed));
	for (int32 I = 0; I < Allowed; ++I)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(GetOwner());
		C->SetStaticMesh(Cube);
		C->SetMaterial(0, Material);
		C->SetMobility(EComponentMobility::Movable);
		C->SetCastShadow(false);
		const float SizeCm = R.FRandRange(7.f, 22.f);
		C->SetWorldScale3D(FVector(SizeCm, SizeCm * R.FRandRange(0.5f, 1.2f), SizeCm * R.FRandRange(0.35f, 0.9f)) / 100.f);
		const FVector Jitter(R.FRandRange(-1.f, 1.f), R.FRandRange(-1.f, 1.f), R.FRandRange(0.f, 0.6f));
		C->SetWorldLocationAndRotation(Job.At + Jitter * Job.RadiusM * 40.f, FRotator(R.FRandRange(0.f, 360.f), R.FRandRange(0.f, 360.f), R.FRandRange(0.f, 360.f)));
		C->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly); // the ground is not a physics body: frozen where it lands (FreezeDebris)
		C->SetCollisionResponseToAllChannels(ECR_Ignore);
		C->RegisterComponent();
		C->SetSimulatePhysics(true);
		C->SetMassOverrideInKg(NAME_None, 4.f, true);
		C->SetPhysicsLinearVelocity(FVector(R.FRandRange(-1.f, 1.f), R.FRandRange(-1.f, 1.f), 0.f) * R.FRandRange(150.f, 450.f)
			+ FVector(0.f, 0.f, R.FRandRange(250.f, 700.f)));
		C->SetPhysicsAngularVelocityInDegrees(FVector(R.FRandRange(-360.f, 360.f), R.FRandRange(-360.f, 360.f), R.FRandRange(-360.f, 360.f)));
		LiveBodies.Add({C, Now});
		++NumDebrisSpawned;
	}
	PeakLiveBodies = FMath::Max(PeakLiveBodies, LiveBodies.Num());
}

void UContentionDestructionFxComponent::FreezeDebris(float Now)
{
	const AContentionMapView* View = Subsystem ? Subsystem->GetMapView() : nullptr;
	for (int32 I = LiveBodies.Num() - 1; I >= 0; --I)
	{
		UStaticMeshComponent* C = LiveBodies[I].Component.Get();
		if (!C)
		{
			LiveBodies.RemoveAtSwap(I);
			continue;
		}
		const FVector P = C->GetComponentLocation();
		const FVector2f Sim = ContentionCoords::ToSim(P);
		const float GroundCm = (View ? View->DrawnGroundM(Sim.X, Sim.Y) : 0.f) * CmPerMetre;
		const bool bLanded = P.Z <= GroundCm + 6.f; // the drawn ground, not a physics body
		if (bLanded || Now - LiveBodies[I].Born >= Config.DebrisLifeS)
		{
			C->SetSimulatePhysics(false);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			if (bLanded)
			{
				C->SetWorldLocation(FVector(P.X, P.Y, GroundCm + 3.f));
			}
			TArray<TWeakObjectPtr<UStaticMeshComponent>> Out;
			FrozenBodies.Add(C, FrozenKept, Out);
			for (TWeakObjectPtr<UStaticMeshComponent>& Old : Out)
			{
				if (UStaticMeshComponent* O = Old.Get())
				{
					O->DestroyComponent();
				}
			}
			LiveBodies.RemoveAtSwap(I);
		}
	}
}

void UContentionDestructionFxComponent::Render(float Now, float)
{
	if (!bReady || CVarDestructionFx.GetValueOnGameThread() == 0)
	{
		return;
	}
	TArray<FJob> Due;
	Jobs.Take(Config.SwapsPerFrame, Due);
	MaxJobsInFrame = FMath::Max(MaxJobsInFrame, Due.Num());
	for (const FJob& J : Due)
	{
		Run(J, Now);
		++NumJobsRun;
	}
	FreezeDebris(Now);
	Shakes.RemoveAll([&](const AContentionMapView::FShakeSource& S) { return Now - S.StartS >= Config.FoliageShakeS; });
	if (AContentionMapView* View = Subsystem ? Subsystem->GetMapViewForPresentation() : nullptr)
	{
		if (!Shakes.IsEmpty() || View->ShakenNow() > 0)
		{
			View->ShakeFoliage(Shakes, Now, Config.FoliageShakeM, Config.FoliageShakeS);
			PeakShaken = FMath::Max(PeakShaken, View->ShakenNow());
		}
	}
}

FString UContentionDestructionFxComponent::Summary() const
{
	const AContentionMapView* View = Subsystem ? Subsystem->GetMapView() : nullptr;
	return FString::Printf(
		TEXT("Destruction fx: %d jobs run (max %d in a frame, %d queued at most), dust %d, debris %d bodies (peak %d live, %d pieces over the cap: dust only), chips %d, "
			 "section marks %d, face holes %d, fires %d, shakes %d (peak %d plants); sections: %d building hits, %d section/roof events, %d pieces drawn, %d rebuilds, %d skipped off the model, %d openings on the model's storeys"),
		NumJobsRun, MaxJobsInFrame, PeakQueued, NumDust, NumDebrisSpawned, PeakLiveBodies, NumDebrisSprites, NumChips, NumSectionMarks,
		NumFaceHoles, NumFires, NumShakes, PeakShaken, NumBuildingHits, NumSectionEvents, View ? View->GetSectionPiecesDrawn() : 0,
		View ? View->GetSectionRebuilds() : 0, View ? View->GetSectionPiecesOffModel() : 0,
		View ? View->GetSectionPiecesOnStoreys() : 0);
}
