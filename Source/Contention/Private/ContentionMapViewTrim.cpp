#include "ContentionMapView.h"

#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Contention.h"
#include "ContentionCoords.h"
#include "ContentionMapMesh.h"
#include "ContentionSimSubsystem.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

// Map view, dressing pass 2 (#293): ground decals, kerbs, post-and-wire fences in the hedges, and overhead wires. All
// presentation, placed from the sim's grid and the dressing plan; nothing here has collision or feeds the sim (rule 3).

namespace
{
using ContentionCoords::CmPerMetre;
constexpr float CellM = static_cast<float>(simcore::kCellSizeM);

// Overhead line look (presentation constants). The pole mesh (Poly Haven modular pole) is 6.13 m before scale.
constexpr float PoleMeshM = 6.13f;
constexpr float CrossarmAt = 0.93f;       // share of the pole's height where the wires hang
constexpr float CrossarmHalfM = 0.65f;    // outer wires either side of the middle one
constexpr float WireSagPerM = 0.022f;     // sag at mid-span per metre of span
constexpr float WireThickCm = 2.2f;
constexpr float MaxSpanM = 70.f;          // poles further apart than this are not joined (a gap in the line)
constexpr float ServiceDropReachM = 45.f; // a house this close to a pole gets a service drop
constexpr float ServiceDropHeightM = 5.0f;

const TCHAR* const DecalDir = TEXT("/Game/Environment/Dressing");
} // namespace

void AContentionMapView::BuildDecals()
{
	const simcore::GameplayGrid& Grid = *GetWorld()->GetSubsystem<UContentionSimSubsystem>()->GetGrid();
	const TArray<ContentionDressing::FDecal> Decals = ContentionDressing::PlaceDecals(Plan, Layout, Grid, Paint);
	TMap<FName, UMaterialInterface*> Materials; // null: missing, already reported
	TMap<FName, int32> Counts;
	for (const ContentionDressing::FDecal& D : Decals)
	{
		if (!Materials.Contains(D.Kind))
		{
			const FString Name = FString::Printf(TEXT("M_Decal_%s"), *D.Kind.ToString());
			UMaterialInterface* Loaded = LoadObject<UMaterialInterface>(nullptr,
				*FString::Printf(TEXT("%s/%s.%s"), DecalDir, *Name, *Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
			if (!Loaded)
			{
				UE_LOG(LogContention, Warning, TEXT("Map view: decal material %s missing (run tools/unreal/setup_dressing.py)"),
					*Name);
			}
			Materials.Add(D.Kind, Loaded);
		}
		UMaterialInterface* M = Materials[D.Kind];
		if (!M)
		{
			continue;
		}
		const float GroundCm = GroundM(Grid, D.AtM.X, D.AtM.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
		UDecalComponent* Decal = NewObject<UDecalComponent>(this);
		Decal->SetDecalMaterial(M);
		// The decal projects along its X axis: pitch it straight down. Its Y and Z then span the ground (half sizes, cm);
		// yaw turns its length (Z) along the sim yaw (sim y north = world -Y, so the world yaw is the negative).
		Decal->DecalSize = FVector(150.f, D.SizeM.Y * 0.5f * CmPerMetre, D.SizeM.X * 0.5f * CmPerMetre);
		Decal->SetupAttachment(RootComponent);
		Decal->SetWorldLocationAndRotation(ContentionCoords::ToWorld(D.AtM, GroundCm),
			FQuat(FVector::UpVector, FMath::DegreesToRadians(-D.YawDeg)) * FRotator(-90.f, 0.f, 0.f).Quaternion());
		Decal->FadeScreenSize = 0.f;
		Decal->RegisterComponent();
		Counts.FindOrAdd(D.Kind)++;
	}
	FString Text;
	for (const TPair<FName, int32>& C : Counts)
	{
		Text += FString::Printf(TEXT(" %s %d"), *C.Key.ToString(), C.Value);
	}
	UE_LOG(LogContention, Display, TEXT("Map view: decals%s"), *Text);
}

UInstancedStaticMeshComponent* AContentionMapView::NewTrim(UMaterialInterface* Material)
{
	UInstancedStaticMeshComponent* Ism = NewObject<UInstancedStaticMeshComponent>(this);
	Ism->SetStaticMesh(Cube);
	Ism->SetMaterial(0, Material);
	Ism->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Ism->SetupAttachment(RootComponent);
	Ism->RegisterComponent();
	return Ism;
}

void AContentionMapView::BuildTrim()
{
	const simcore::GameplayGrid& Grid = *GetWorld()->GetSubsystem<UContentionSimSubsystem>()->GetGrid();
	const int32 W = static_cast<int32>(Grid.width()), H = static_cast<int32>(Grid.height());
	auto In = [&](int32 X, int32 Y) { return X >= 0 && Y >= 0 && X < W && Y < H; };
	auto Terr = [&](int32 X, int32 Y) { return Grid.terrainAt(static_cast<uint32>(X), static_cast<uint32>(Y)); };
	auto Feat = [&](int32 X, int32 Y) { return Grid.featureAt(static_cast<uint32>(X), static_cast<uint32>(Y)); };
	auto Paving = [&](int32 I, int32 J) { return Paint.Fits(Grid) ? Paint.Layers[J * (W + 1) + I].Y : 0.f; };

	// Kerbs (dressing.json village kerb): along every road cell edge that meets paved built-up ground, 16 cm high.
	TArray<FTransform> Kerbs;
	for (int32 Y = 0; Y < H; ++Y)
	{
		for (int32 X = 0; X < W; ++X)
		{
			if (Terr(X, Y) != simcore::TerrainClass::Road)
			{
				continue;
			}
			for (const FIntPoint D : {FIntPoint(1, 0), FIntPoint(-1, 0), FIntPoint(0, 1), FIntPoint(0, -1)})
			{
				const int32 Nx = X + D.X, Ny = Y + D.Y;
				if (!In(Nx, Ny) || Terr(Nx, Ny) != simcore::TerrainClass::Urban)
				{
					continue;
				}
				// The shared edge's two corners.
				const int32 I0 = D.X > 0 ? X + 1 : X, J0 = D.Y > 0 ? Y + 1 : Y;
				const int32 I1 = D.X != 0 ? I0 : I0 + 1, J1 = D.X != 0 ? J0 + 1 : J0;
				if (Paving(I0, J0) < 0.5f || Paving(I1, J1) < 0.5f)
				{
					continue;
				}
				const FVector2f Mid((I0 + I1) * 0.5f * CellM, (J0 + J1) * 0.5f * CellM);
				const FVector2f At = Mid - FVector2f(D.X, D.Y) * 0.08f; // the kerb stone sits on the road's edge
				const float GroundCm = GroundM(Grid, At.X, At.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
				const bool bAlongY = D.X != 0;
				Kerbs.Emplace(FRotator::ZeroRotator, ContentionCoords::ToWorld(At, GroundCm + 3.f),
					FVector(bAlongY ? 0.15 : 2.0, bAlongY ? 2.0 : 0.15, 0.22));
			}
		}
	}
	// Plain tinted stone: the CC0 concrete instance is not flagged for instanced meshes, and a 15 cm strip reads the same
	// untextured from RTS heights.
	if (!Kerbs.IsEmpty())
	{
		NewTrim(Tinted(FLinearColor(0.20f, 0.195f, 0.18f)))->AddInstances(Kerbs, false);
	}

	// Post-and-wire fence inside the hedge cells, on the field side (map01-dressing.md 2.1, fence_post_wire): a post
	// every 3 m and three wires, over about 60 % of each hedge's length (stretches chosen by a smooth noise).
	TArray<FTransform> Posts, Wires;
	for (int32 Y = 0; Y < H; ++Y)
	{
		for (int32 X = 0; X < W; ++X)
		{
			if (Feat(X, Y) != simcore::Feature::Hedge)
			{
				continue;
			}
			const bool bAlongX = (In(X + 1, Y) && Feat(X + 1, Y) == simcore::Feature::Hedge)
				|| (In(X - 1, Y) && Feat(X - 1, Y) == simcore::Feature::Hedge);
			const FIntPoint Across = bAlongX ? FIntPoint(0, 1) : FIntPoint(1, 0);
			int32 Side = 0;
			if (In(X + Across.X, Y + Across.Y) && Terr(X + Across.X, Y + Across.Y) == simcore::TerrainClass::Field)
			{
				Side = 1;
			}
			else if (In(X - Across.X, Y - Across.Y) && Terr(X - Across.X, Y - Across.Y) == simcore::TerrainClass::Field)
			{
				Side = -1;
			}
			const int32 Along = bAlongX ? X : Y;
			const uint32 Run = ContentionDressing::StableHash(FString::Printf(TEXT("fence %d %d"), bAlongX ? Y : X, Along / 12), 293u);
			if (Side == 0 || (Run % 100) >= 60)
			{
				continue;
			}
			const FVector2f Centre((X + 0.5f) * CellM, (Y + 0.5f) * CellM);
			const FVector2f Out = FVector2f(Across.X, Across.Y) * (Side * 1.05f);
			const FVector2f Dir = bAlongX ? FVector2f(1.f, 0.f) : FVector2f(0.f, 1.f);
			const FVector2f Base = Centre + Out;
			const float GroundCm = GroundM(Grid, Base.X, Base.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
			if (Along % 3 != 2) // two posts per three cells: one every 3 m
			{
				const FVector2f P = Base + Dir * (Along % 3 == 0 ? -0.5f : 0.5f);
				Posts.Emplace(FRotator::ZeroRotator, ContentionCoords::ToWorld(P, GroundCm + 60.f), FVector(0.1, 0.1, 1.3));
			}
			for (const float Z : {50.f, 85.f, 115.f})
			{
				Wires.Emplace(FRotator::ZeroRotator, ContentionCoords::ToWorld(Base, GroundCm + Z),
					FVector(bAlongX ? 2.0 : 0.008, bAlongX ? 0.008 : 2.0, 0.008));
			}
		}
	}
	if (!Posts.IsEmpty())
	{
		NewTrim(Tinted(FLinearColor(0.10f, 0.075f, 0.05f)))->AddInstances(Posts, false);
		NewTrim(Tinted(FLinearColor(0.06f, 0.06f, 0.06f)))->AddInstances(Wires, false);
	}
	UE_LOG(LogContention, Display, TEXT("Map view: %d kerb stones, %d fence posts"), Kerbs.Num(), Posts.Num());
}

void AContentionMapView::BuildWires(const ContentionDressing::FScatter& Scatter)
{
	const simcore::GameplayGrid& Grid = *GetWorld()->GetSubsystem<UContentionSimSubsystem>()->GetGrid();
	struct FPole
	{
		FVector2f AtM;
		float TopCm;
		float YawDeg;
	};
	// By line number; within a line, in Scatter's emit order, which walks the line from its start (one offset per
	// pole line), so consecutive entries are neighbouring poles. A skipped pole leaves a gap that MaxSpanM drops.
	TArray<TArray<FPole>> Lines;
	TArray<FPole> All;
	for (const ContentionDressing::FInstance& I : Scatter.Instances)
	{
		if (I.Line < 0)
		{
			continue;
		}
		const float GroundCm = GroundM(Grid, I.AtM.X, I.AtM.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
		const FPole P{I.AtM, GroundCm - 5.f + PoleMeshM * CrossarmAt * I.Scale * CmPerMetre, I.YawDeg};
		if (Lines.Num() <= I.Line)
		{
			Lines.SetNum(I.Line + 1);
		}
		Lines[I.Line].Add(P);
		All.Add(P);
	}
	ContentionMapMesh::FSection Mesh;
	int32 Spans = 0, Drops = 0;
	// A sagging wire from A to B (world cm) as two crossed thin strips per segment, drawn from both sides.
	auto Wire = [&](const FVector& A, const FVector& B) {
		constexpr int32 Segments = 12;
		const float SpanM = FVector::Dist2D(A, B) / CmPerMetre;
		const float SagCm = WireSagPerM * SpanM * CmPerMetre;
		auto At = [&](int32 K) {
			const float T = static_cast<float>(K) / Segments;
			return FMath::Lerp(A, B, T) - FVector(0.f, 0.f, SagCm * 4.f * T * (1.f - T));
		};
		const FVector Side = FVector::CrossProduct(B - A, FVector::UpVector).GetSafeNormal() * (WireThickCm * 0.5f);
		const FVector Up(0.f, 0.f, WireThickCm * 0.5f);
		for (int32 K = 0; K < Segments; ++K)
		{
			const FVector P0 = At(K), P1 = At(K + 1);
			for (const FVector& O : {Side, Up})
			{
				const int32 Base = Mesh.Vertices.Num();
				Mesh.Vertices.Append({P0 - O, P0 + O, P1 + O, P1 - O});
				const FVector N = FVector::CrossProduct(P1 - P0, O).GetSafeNormal();
				Mesh.Normals.Append({N, N, N, N});
				Mesh.Triangles.Append({Base, Base + 1, Base + 2, Base, Base + 2, Base + 3});
				Mesh.Triangles.Append({Base, Base + 2, Base + 1, Base, Base + 3, Base + 2});
			}
		}
	};
	for (const TArray<FPole>& L : Lines)
	{
		for (int32 K = 0; K + 1 < L.Num(); ++K)
		{
			const FPole& A = L[K];
			const FPole& B = L[K + 1];
			if (FVector2f::Distance(A.AtM, B.AtM) > MaxSpanM)
			{
				continue;
			}
			for (const float Off : {-CrossarmHalfM, 0.f, CrossarmHalfM})
			{
				auto Arm = [&](const FPole& P) {
					const float Yaw = FMath::DegreesToRadians(P.YawDeg);
					const FVector2f O = FVector2f(FMath::Cos(Yaw), FMath::Sin(Yaw)) * Off; // along the crossarm
					return ContentionCoords::ToWorld(P.AtM + O, P.TopCm);
				};
				Wire(Arm(A), Arm(B));
			}
			++Spans;
		}
	}
	// Service drops (dressing.json main_road power_wire): from the nearest pole to each house and the shop.
	for (const TPair<FString, ContentionDressing::FBuildingPlan>& B : Plan.Buildings)
	{
		const TArray<FIntPoint>* Cells = Layout.Cells.Find(B.Key);
		if (!Cells || Cells->IsEmpty() || !(B.Value.Look.StartsWith(TEXT("house")) || B.Value.Look == TEXT("shop")))
		{
			continue;
		}
		float Best = ServiceDropReachM;
		const FPole* Pole = nullptr;
		FVector2f Near;
		for (const FPole& P : All)
		{
			for (const FIntPoint& C : *Cells)
			{
				const FVector2f Cm((C.X + 0.5f) * CellM, (C.Y + 0.5f) * CellM);
				const float D = FVector2f::Distance(Cm, P.AtM);
				if (D < Best)
				{
					Best = D;
					Pole = &P;
					Near = Cm;
				}
			}
		}
		if (!Pole)
		{
			continue;
		}
		// End at the wall: from the nearest cell centre, one cell back toward the pole.
		const FVector2f End = Near + (Pole->AtM - Near).GetSafeNormal() * (CellM * 0.5f);
		const float GroundCm = GroundM(Grid, End.X, End.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
		Wire(ContentionCoords::ToWorld(Pole->AtM, Pole->TopCm), ContentionCoords::ToWorld(End, GroundCm + ServiceDropHeightM * CmPerMetre));
		++Drops;
	}
	if (Mesh.Vertices.IsEmpty())
	{
		return;
	}
	UProceduralMeshComponent* Wires = NewObject<UProceduralMeshComponent>(this, TEXT("Wires"));
	Wires->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Wires->SetupAttachment(RootComponent);
	Wires->CreateMeshSection(0, Mesh.Vertices, Mesh.Triangles, Mesh.Normals, {}, {}, {}, false);
	Wires->SetMaterial(0, Tinted(FLinearColor(0.02f, 0.02f, 0.02f)));
	Wires->SetCastShadow(false);
	Wires->RegisterComponent();
	UE_LOG(LogContention, Display, TEXT("Map view: overhead wires: %d spans, %d service drops"), Spans, Drops);
}
