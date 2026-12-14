#include "ContentionMapView.h"

#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Contention.h"
#include "ContentionCoords.h"
#include "ContentionMapMesh.h"
#include "ContentionRuinKit.h"
#include "ContentionSimSubsystem.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"

// Destruction presentation B (#616, docs/design/destruction.md 11): building sections and the foliage shake. Everything here
// is a function of the sim's events and reads (an impact's point, a holed face, a blast's point); nothing is read back from
// a mesh or a body, and no rule rests on it (CLAUDE.md rule 3).

namespace
{
using ContentionCoords::CmPerMetre;
using namespace ContentionDestructionFx;

// Wall height of a scorch over a section (m): a window-high mark on the ground floor.
constexpr float ScorchHeightM = 1.7f;
// A hole piece is drawn pushed out of the wall line so it does not fight the wall it overlays (m).
constexpr float HoleOutsetM = 0.04f;
// A tilted plant is back at rest within this of its base, and a change beyond it is someone else's swap.
constexpr float RestTolerance = 0.02f;

bool InsidePolygon(TConstArrayView<FVector2f> Poly, FVector2f P)
{
	bool bIn = false;
	for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
	{
		if ((Poly[I].Y > P.Y) != (Poly[J].Y > P.Y)
			&& P.X < (Poly[J].X - Poly[I].X) * (P.Y - Poly[I].Y) / (Poly[J].Y - Poly[I].Y) + Poly[I].X)
		{
			bIn = !bIn;
		}
	}
	return bIn;
}

// +1 for a polygon wound counter-clockwise (interior on the left of each edge), -1 for clockwise: the ruin kit's frame.
float Winding(TConstArrayView<FVector2f> Poly)
{
	double Area2 = 0.0;
	for (int32 I = 0; I < Poly.Num(); ++I)
	{
		const FVector2f& A = Poly[I];
		const FVector2f& B = Poly[(I + 1) % Poly.Num()];
		Area2 += static_cast<double>(A.X) * B.Y - static_cast<double>(B.X) * A.Y;
	}
	return Area2 < 0.0 ? -1.f : 1.f;
}
} // namespace

bool AContentionMapView::FaceMiddle(int32 Building, int32 Face, FVector2f& OutM) const
{
	if (!BuildingDraws.IsValidIndex(Building))
	{
		return false;
	}
	const TArray<FVector2f>& Poly = BuildingDraws[Building].Spec.Polygon;
	if (Poly.Num() < 3 || Face < 0 || Face >= Poly.Num())
	{
		return false;
	}
	OutM = (Poly[Face] + Poly[(Face + 1) % Poly.Num()]) * 0.5f;
	return true;
}

bool AContentionMapView::MarkSection(FVector2f ImpactM, float MarginM)
{
	// The building whose wall line is nearest (or whose footprint holds the impact): one blast marks one building.
	int32 BestBuilding = INDEX_NONE;
	float BestDist = TNumericLimits<float>::Max();
	FSection Best;
	for (int32 I = 0; I < BuildingDraws.Num(); ++I)
	{
		const TArray<FVector2f>& Poly = BuildingDraws[I].Spec.Polygon;
		FSection S;
		const bool bInside = Poly.Num() >= 3 && InsidePolygon(Poly, ImpactM);
		if (Poly.Num() < 3 || !NearestSection(Poly, ImpactM, bInside ? TNumericLimits<float>::Max() : MarginM, S))
		{
			continue;
		}
		const float D = bInside ? 0.f : S.DistanceM;
		if (D < BestDist)
		{
			BestDist = D;
			BestBuilding = I;
			Best = S;
		}
	}
	if (BestBuilding == INDEX_NONE)
	{
		return false;
	}
	FBuildingDraw& Draw = BuildingDraws[BestBuilding];
	const int32 Level = Draw.Marks.Hit(Best.Key()); // 0: already holed, nothing new to draw
	Draw.MarkedAt.Add(Best.Key(), Best);
	if (Level != 0)
	{
		DrawSections(BestBuilding);
	}
	return true;
}

bool AContentionMapView::MarkFaceHoled(int32 Building, int32 Face)
{
	FVector2f Mid;
	if (!FaceMiddle(Building, Face, Mid) || !BuildingDraws.IsValidIndex(Building))
	{
		return false;
	}
	FBuildingDraw& Draw = BuildingDraws[Building];
	FSection S;
	if (!NearestSection(Draw.Spec.Polygon, Mid, TNumericLimits<float>::Max(), S) || S.Face != Face)
	{
		// The middle of a face is nearest to its own wall line, except at a tie with a neighbour on a very short face.
		return false;
	}
	Draw.MarkedAt.Add(S.Key(), S);
	Draw.Marks.Raise(S.Key(), 2);
	DrawSections(Building);
	return true;
}

void AContentionMapView::ClearSections(int32 Index)
{
	for (TWeakObjectPtr<UActorComponent>& Part : BuildingDraws[Index].SectionParts)
	{
		if (UActorComponent* C = Part.Get())
		{
			C->DestroyComponent();
		}
	}
	BuildingDraws[Index].SectionParts.Reset();
}

UDecalComponent* AContentionMapView::AddMarkDecal(FName Id, const FVector& WorldAt, const FVector& Into, float Scale, float Opacity, float FadeAfterS)
{
	UMaterialInterface* Material = RuinDecalMaterial(Id);
	if (!Material)
	{
		return nullptr;
	}
	UDecalComponent* Decal = NewObject<UDecalComponent>(this);
	UMaterialInstanceDynamic* Instance = UMaterialInstanceDynamic::Create(Material, Decal);
	Instance->SetScalarParameterValue(TEXT("Opacity"), Opacity);
	Decal->SetDecalMaterial(Instance);
	// The kit's decal sizes (width, height, depth in metres), as DrawRuinKit's: the extent is half of each.
	static const TMap<FName, FVector> SizeM = {{TEXT("soot_plume"), {1.9, 2.6, 0.5}}, {TEXT("scorch_ground"), {3.8, 3.0, 0.5}},
		{TEXT("dust_layer"), {4.2, 3.0, 0.5}}, {TEXT("shell_pocks_small"), {1.35, 0.95, 0.5}},
		{TEXT("shell_pocks_blast"), {2.4, 1.85, 0.5}}};
	const FVector* Size = SizeM.Find(Id);
	const FVector Extent = (Size ? *Size : FVector(1, 1, 0.5)) * 0.5 * CmPerMetre;
	Decal->DecalSize = FVector(Extent.Z, Extent.X * Scale, Extent.Y * Scale);
	const FVector Dir = Into.GetSafeNormal();
	const FVector UpRef = FMath::Abs(Dir.Z) > 0.99 ? FVector::ForwardVector : FVector::UpVector; // a roof mark looks straight down
	Decal->SetWorldLocationAndRotation(WorldAt, FRotationMatrix::MakeFromXZ(Dir, UpRef).Rotator());
	Decal->SetFadeScreenSize(0.002f);
	if (FadeAfterS > 0.f)
	{
		Decal->SetFadeOut(FadeAfterS * 0.8f, FadeAfterS * 0.2f, false);
	}
	Decal->SetupAttachment(RootComponent);
	Decal->RegisterComponent();
	return Decal;
}

void AContentionMapView::DrawSections(int32 Index)
{
	ClearSections(Index);
	FBuildingDraw& Draw = BuildingDraws[Index];
	const ContentionBuildingMesh::FBuildingSpec& Spec = Draw.Spec;
	if (!bDressed || Draw.Marks.Level.IsEmpty() || Spec.Polygon.Num() < 3)
	{
		return;
	}
	const ContentionRuinKit::EFamily Family = ContentionRuinKit::FamilyFor(ContentionBuildingMesh::LookWallSurface(Spec));
	const float Wind = Winding(Spec.Polygon);
	const float BaseCm = Spec.BaseM * CmPerMetre + ContentionMapMesh::GroundLiftCm;
	// In key order, so the same marks always draw the same pieces.
	TArray<uint32> Keys;
	Draw.Marks.Level.GetKeys(Keys);
	Keys.Sort();
	for (const uint32 Key : Keys)
	{
		const FSection* S = Draw.MarkedAt.Find(Key);
		if (!S)
		{
			continue;
		}
		// Where a wall still stands: a face torn down to state 3 or 4 (the half that fell, a ruined face) has no section left to
		// show; the kit draws its own breaches there.
		const int32 FaceState = Spec.FaceState.IsValidIndex(S->Face) ? Spec.FaceState[S->Face] : Spec.State;
		if (FaceState >= ContentionBuildingMesh::StatePartial)
		{
			continue;
		}
		const int32 Level = Draw.Marks.Level[Key];
		UE_LOG(LogContention, Display, TEXT("Map view: building %s face %d section %d/%d: mark %d drawn (state %d, face state %d)"), *Spec.Id, S->Face,
			S->Index, S->Count, Level, Spec.State, FaceState);
		const FVector2f U = S->AlongU * Wind; // the kit's frame: interior on the left of U
		const FVector2f Left(-U.Y, U.X);      // into the building
		// The section's middle on the wall line, then a scorch window-high on it (every level).
		const FVector ScorchAt = ContentionCoords::ToWorld(S->CentreM - Left * HoleOutsetM, BaseCm + ScorchHeightM * CmPerMetre);
		const FVector Into(Left.X, -Left.Y, 0.f);
		if (UDecalComponent* D = AddMarkDecal(TEXT("soot_plume"), ScorchAt, Into, FMath::Max(0.6f, S->WidthM / 2.f), Level >= 2 ? 1.f : 0.8f, 0.f))
		{
			Draw.SectionParts.Add(D);
		}
		if (Level < 2)
		{
			continue;
		}
		// Level 2: a hole piece through the wall, the kit's 2 m breach panel (and its fan of rubble inside) on the section.
		const float Sx = S->WidthM / 2.f;
		const TCHAR Variant = (Key & 1u) ? 'b' : 'a';
		const FVector2f Start = S->CentreM - U * (S->WidthM * 0.5f) - Left * HoleOutsetM;
		struct FPart { FString Id; FVector2f At; };
		const float Anchor = Variant == 'a' ? 1.02f : 0.9f; // the fan's pivot along the panel (the manifest's fan_anchor_m)
		const FPart Parts[2] = {{ContentionRuinKit::BreachId(Family, 2, Variant, false), Start},
			{ContentionRuinKit::BreachId(Family, 2, Variant, true), Start + U * (Anchor * Sx)}};
		for (const FPart& P : Parts)
		{
			UStaticMesh* Mesh = RuinMesh(P.Id);
			if (!Mesh)
			{
				continue;
			}
			UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
			C->SetStaticMesh(Mesh);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision); // presentation only: the sim decides cover and sight
			C->SetupAttachment(RootComponent);
			const float YawSim = FMath::Atan2(U.Y, U.X);
			C->SetWorldTransform(FTransform(FRotator(0.f, -FMath::RadiansToDegrees(YawSim), 0.f),
				ContentionCoords::ToWorld(P.At, BaseCm - 8.f), FVector(Sx, 1.f, 1.f)));
			C->RegisterComponent();
			Draw.SectionParts.Add(C);
		}
	}
}

void AContentionMapView::ShakeFoliage(TConstArrayView<FShakeSource> Sources, float Now, float RadiusM, float DurationS)
{
	// What is shaking now: every plant within RadiusM of a live blast, tilted by the strongest of them (never the sum, as the
	// camera shake takes the largest). A plant whose instance someone else swapped (its transform is not what this wrote) is
	// taken as it now is; one hidden by a swap (scaled to nothing) is left alone.
	struct FWant
	{
		UInstancedStaticMeshComponent* Ism = nullptr;
		int32 Index = 0;
		FVector2f AtM = FVector2f::ZeroVector;
	};
	TArray<FWant> Wants;
	Wants.Reserve(256);
	auto Consider = [&](UInstancedStaticMeshComponent* Ism, int32 Index, const FVector2f& AtM) {
		for (const FShakeSource& S : Sources)
		{
			if (Now - S.StartS < DurationS && FVector2f::Distance(S.AtM, AtM) < RadiusM)
			{
				Wants.Add({Ism, Index, AtM});
				return;
			}
		}
	};
	if (!Sources.IsEmpty())
	{
		for (const FWoodTree& W : WoodTrees)
		{
			if (W.DrawnTreeState <= 0)
			{
				Consider(W.Piece.Ism.Get(), W.Piece.Index, W.AtM);
			}
		}
		for (int32 I = 0; I < SimTrees.Num(); ++I)
		{
			const FSimTree& T = SimTrees[I]; // T.Index is the tree's instance in its ISM
			if (T.DrawnState == 0 && !ForcedTrees.Contains(I))
			{
				Consider(T.Ism.Get(), T.Index, T.AtM);
			}
		}
	}
	TSet<UInstancedStaticMeshComponent*> Dirty;
	TArray<FShaken> Next;
	Next.Reserve(Wants.Num());
	for (const FWant& W : Wants)
	{
		if (!W.Ism || W.Index < 0 || W.Index >= W.Ism->GetInstanceCount())
		{
			continue;
		}
		FTransform Current;
		if (!W.Ism->GetInstanceTransform(W.Index, Current, true) || Current.GetScale3D().GetMin() < 0.02f)
		{
			continue; // hidden by a swap
		}
		FShaken Entry;
		Entry.Ism = W.Ism;
		Entry.Index = W.Index;
		Entry.Base = Current;
		for (const FShaken& Old : Shaken)
		{
			if (Old.Ism.Get() == W.Ism && Old.Index == W.Index)
			{
				if (Old.Written.Equals(Current, RestTolerance))
				{
					Entry.Base = Old.Base; // still what this view wrote: the base is the one under it
				}
				break;
			}
		}
		float Tilt = 0.f;
		FVector2f From = FVector2f::ZeroVector;
		for (const FShakeSource& S : Sources)
		{
			const float D = FVector2f::Distance(S.AtM, W.AtM);
			const float T = ShakeTiltDeg(D, RadiusM, Now - S.StartS, DurationS, static_cast<float>(W.Index) * 1.7f);
			if (FMath::Abs(T) > FMath::Abs(Tilt))
			{
				Tilt = T;
				From = W.AtM - S.AtM;
			}
		}
		// Tilt about the horizontal axis at right angles to the blast's direction, so a plant leans away and back.
		const FVector2f Dir = From.GetSafeNormal();
		const FVector Axis(Dir.Y, Dir.X, 0.f); // (sim y flips into world -Y: (dx, -dy) rotated a quarter turn is (dy, dx))
		FTransform Tilted = Entry.Base;
		Tilted.SetRotation(FQuat(Axis.GetSafeNormal(), FMath::DegreesToRadians(Tilt)) * Entry.Base.GetRotation());
		Entry.Written = Tilted;
		W.Ism->UpdateInstanceTransform(W.Index, Tilted, true, false, true);
		Dirty.Add(W.Ism);
		Next.Add(Entry);
	}
	// Plants that were shaking and no longer are: back to their base, unless someone else has swapped them since.
	for (const FShaken& Old : Shaken)
	{
		UInstancedStaticMeshComponent* Ism = Old.Ism.Get();
		if (!Ism || Old.Index >= Ism->GetInstanceCount())
		{
			continue;
		}
		const bool bStillShaking = Next.ContainsByPredicate([&](const FShaken& N) { return N.Ism == Old.Ism && N.Index == Old.Index; });
		FTransform Current;
		if (!bStillShaking && Ism->GetInstanceTransform(Old.Index, Current, true) && Old.Written.Equals(Current, RestTolerance))
		{
			Ism->UpdateInstanceTransform(Old.Index, Old.Base, true, false, true);
			Dirty.Add(Ism);
		}
	}
	for (UInstancedStaticMeshComponent* Ism : Dirty)
	{
		Ism->MarkRenderStateDirty();
	}
	Shaken = MoveTemp(Next);
}

namespace
{
// Contention.SectionMark <building index> <face> <1|2>: look-dev only. Marks the section in the middle of a face as the sim's
// impacts would (1: scorch, 2: a hole piece) without a fight, to look at the pieces on the wall at any camera height. It is
// not sim state and nothing reads it.
FAutoConsoleCommandWithWorldAndArgs SectionMarkCommand(TEXT("Contention.SectionMark"),
	TEXT("Contention.SectionMark <building index> <face> <1|2>: mark the middle section of a building face (look-dev)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		int32 Building = 0, Face = 0, Level = 1;
		if (!World || Args.Num() != 3 || !LexTryParseString(Building, *Args[0]) || !LexTryParseString(Face, *Args[1])
			|| !LexTryParseString(Level, *Args[2]) || Building < 0 || Face < 0 || Level < 1 || Level > 2)
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.SectionMark <building index> <face> <1|2>"));
			return;
		}
		for (TActorIterator<AContentionMapView> It(World); It; ++It)
		{
			FVector2f Mid;
			const bool bOk = It->FaceMiddle(Building, Face, Mid) && (Level == 2 ? It->MarkFaceHoled(Building, Face) : It->MarkSection(Mid, 0.5f));
			UE_LOG(LogContention, Display, TEXT("Contention.SectionMark: building %d face %d level %d: %s"), Building, Face, Level, bOk ? TEXT("marked") : TEXT("refused"));
		}
	}));
} // namespace
