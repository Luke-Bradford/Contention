#include "ContentionBreachComponent.h"

#include "Components/StaticMeshComponent.h"
#include "Contention.h"
#include "ContentionBattleView.h"
#include "ContentionBreach.h"
#include "ContentionCoords.h"
#include "ContentionSimSubsystem.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
using ContentionCoords::CmPerMetre;

// A satchel charge, metres: a canvas bag with a flap, hung on the wall face about hip height.
constexpr float BagAlongM = 0.40f;  // along the wall
constexpr float BagThickM = 0.16f;  // out from the wall
constexpr float BagHighM = 0.30f;
constexpr float BagCentreHighM = 0.55f;
constexpr float FlapHighM = 0.04f;
constexpr float CountdownUpM = 0.45f; // the countdown floats this far above the bag's top
} // namespace

bool UContentionBreachComponent::Init(UContentionSimSubsystem* InSubsystem)
{
	Subsystem = InSubsystem;
	Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UMaterialInterface* Base =
		LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (!Cube || !Base)
	{
		UE_LOG(LogContention, Error, TEXT("Breach charges: engine basic shapes missing; no charge props"));
		return false;
	}
	BodyMaterial = UMaterialInstanceDynamic::Create(Base, this);
	BodyMaterial->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.30f, 0.29f, 0.15f)); // olive canvas
	FlapMaterial = UMaterialInstanceDynamic::Create(Base, this);
	FlapMaterial->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.16f, 0.15f, 0.08f));
	return true;
}

UStaticMeshComponent* UContentionBreachComponent::NewPart(UMaterialInstanceDynamic* Material)
{
	UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(GetOwner());
	Part->SetStaticMesh(Cube);
	Part->SetMaterial(0, Material);
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision); // never blocks a click, the camera or a soldier
	Part->SetCastShadow(false);
	Part->SetupAttachment(this);
	Part->RegisterComponent();
	Parts.Add(Part);
	return Part;
}

void UContentionBreachComponent::Sync()
{
	Marks.Reset();
	const AContentionBattleView* View = Cast<AContentionBattleView>(GetOwner());
	const simcore::World* World = Subsystem && Subsystem->IsRunning() ? Subsystem->GetSim() : nullptr;
	if (!Cube || !View || !World)
	{
		return;
	}
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	for (uint32 S = 0; S < World->squads().size(); ++S)
	{
		const simcore::SquadBreach B = World->squadBreach(S);
		if (B.state != simcore::BreachState::None)
		{
			SeenPlacing.Add(S, TPair<simcore::CellXY, simcore::CellXY>(B.aim, B.placing));
		}
	}
	const uint32 Now = World->tick();
	TArray<FProp> Kept;
	for (const simcore::PlacedCharge& C : World->charges())
	{
		if (C.owner != Local) // the enemy's charge is not ours to see (engineers.md 13)
		{
			continue;
		}
		// Each listed charge takes its own prop: one already taken by an earlier charge of this pass is not matched again.
		FProp* Found = Props.FindByPredicate([&C, &Kept](const FProp& P) {
			return P.Squad == C.squad && P.Aim == C.aim && P.BlastTick == C.blastTick
				&& !Kept.ContainsByPredicate([&P](const FProp& K) { return K.Body == P.Body; });
		});
		const TPair<simcore::CellXY, simcore::CellXY>* Seen = SeenPlacing.Find(C.squad);
		TOptional<simcore::CellXY> Placing;
		if (Seen && Seen->Key == C.aim)
		{
			Placing = Seen->Value;
		}
		FVector2f Toward(0.f, 0.f);
		if (!Placing && C.squad < World->squads().size() && World->squads()[C.squad].leader != simcore::kNoSoldier)
		{
			const simcore::Vec2 P = World->soldierPosition(World->squads()[C.squad].leader);
			Toward = FVector2f(P.x, P.y);
		}
		const FIntPoint Step = ContentionBreach::FaceStep(C.aim, Placing, Toward);
		const FVector2f At = ContentionBreach::SatchelAt(C.aim, Step);
		const float GroundCm = View->GroundAt(At);
		if (Found)
		{
			Kept.Add(*Found);
		}
		else
		{
			FProp P;
			P.Squad = C.squad;
			P.Aim = C.aim;
			P.BlastTick = C.blastTick;
			P.Body = NewPart(BodyMaterial);
			P.Flap = NewPart(FlapMaterial);
			Kept.Add(P);
			Found = &Kept.Last();
		}
		// The thin side faces the wall: a step along x means the wall runs north-south.
		const bool bAlongY = Step.X != 0;
		const FVector Size = bAlongY ? FVector(BagThickM, BagAlongM, BagHighM) : FVector(BagAlongM, BagThickM, BagHighM);
		const FVector Centre = ContentionCoords::ToWorld(At, GroundCm + BagCentreHighM * CmPerMetre);
		Found->Body->SetWorldLocationAndRotation(Centre, FRotator::ZeroRotator);
		Found->Body->SetWorldScale3D(Size);
		Found->Flap->SetWorldLocationAndRotation(Centre + FVector(0.f, 0.f, (BagHighM + FlapHighM) * 0.5f * CmPerMetre), FRotator::ZeroRotator);
		Found->Flap->SetWorldScale3D(FVector(Size.X * 1.05f, Size.Y * 1.05f, FlapHighM));
		FMark Mark;
		Mark.Where = Centre + FVector(0.f, 0.f, (BagHighM * 0.5f + CountdownUpM) * CmPerMetre);
		Mark.Text = ContentionBreach::CountdownText(C.blastTick, Now);
		Marks.Add(Mark);
	}
	// A prop whose charge is no longer listed has gone off: the blast's own effects take over.
	for (const FProp& P : Props)
	{
		if (!Kept.ContainsByPredicate([&P](const FProp& K) { return K.Body == P.Body; }))
		{
			Parts.Remove(P.Body);
			Parts.Remove(P.Flap);
			if (P.Body)
			{
				P.Body->DestroyComponent();
			}
			if (P.Flap)
			{
				P.Flap->DestroyComponent();
			}
		}
	}
	Props = MoveTemp(Kept);
	// A squad that is not breaching and has no charge waiting needs no memory of where it stood.
	for (auto It = SeenPlacing.CreateIterator(); It; ++It)
	{
		const uint32 Squad = It.Key();
		if (World->squadBreach(Squad).state == simcore::BreachState::None
			&& !Props.ContainsByPredicate([Squad](const FProp& P) { return P.Squad == Squad; }))
		{
			It.RemoveCurrent();
		}
	}
}
