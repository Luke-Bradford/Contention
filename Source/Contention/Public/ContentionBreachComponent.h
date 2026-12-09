#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "simcore/world.h"

#include "ContentionBreachComponent.generated.h"

class UContentionSimSubsystem;
class UMaterialInstanceDynamic;
class UStaticMesh;
class UStaticMeshComponent;

// The local player's placed breaching charges as props (docs/design/engineers.md 13, #450): a satchel on A's wall face on
// the placing side, with the countdown the HUD writes above it. Own charges only: the enemy sees the placer kneeling at
// the wall and never the countdown (it is not a unit, so fog of war has nothing to spot). The props follow
// World::charges() every frame: one appears when the sim lists a charge, and goes when the blast removes it from the list.
// Presentation only (CLAUDE.md rule 3); the blast itself is the Impact event of the combat effects.
UCLASS()
class CONTENTION_API UContentionBreachComponent : public USceneComponent
{
	GENERATED_BODY()

public:
	// One own charge for the HUD's countdown.
	struct FMark
	{
		FVector Where = FVector::ZeroVector; // world, cm: just above the satchel
		FString Text;                        // "12 s"
	};

	// Loads the engine's basic cube and material; false (logged) if they are missing: no props.
	bool Init(UContentionSimSubsystem* InSubsystem);
	// Brings the props in line with the sim's charge list at the sim's current tick.
	void Sync();
	// Own charges not gone off yet, in the order they were placed.
	const TArray<FMark>& GetOwnMarks() const { return Marks; }
	int32 GetPropCount() const { return Props.Num(); }

private:
	struct FProp
	{
		uint32 Squad = 0;
		simcore::CellXY Aim;
		uint32 BlastTick = 0;
		TObjectPtr<UStaticMeshComponent> Body;
		TObjectPtr<UStaticMeshComponent> Flap;
	};
	UStaticMeshComponent* NewPart(UMaterialInstanceDynamic* Material);

	UPROPERTY() TObjectPtr<UContentionSimSubsystem> Subsystem;
	UPROPERTY() TObjectPtr<UStaticMesh> Cube;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> BodyMaterial;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> FlapMaterial;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Parts; // every component made, so none is collected early
	TArray<FProp> Props;
	TArray<FMark> Marks;
	// Where each squad was last seen placing: the sim forgets the placing cell P once the charge is set, but the satchel
	// sits on P's side of A. Keyed by squad; a charge first seen with no entry (a loaded battle) takes the side its
	// squad's leader is on.
	TMap<uint32, TPair<simcore::CellXY, simcore::CellXY>> SeenPlacing;
};
