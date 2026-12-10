#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "ContentionSmokePlume.generated.h"

class UInstancedStaticMeshComponent;

// A level-placed column of black smoke (#605): a burning point that feeds a tall plume which drifts down the wind and
// thins as it rises. Cosmetic only (CLAUDE.md rule 3): nothing here reads or writes the sim, and the smoke blocks
// no line of sight. Used by the look-dev street (tools/unreal/street_plume.py places it); a battle's own smoke is
// UContentionVfxComponent's.
//
// The look is a fixed ring of camera-facing puffs in one instanced static mesh (one draw): puff I sits at a phase of
// the plume's life, so the column is steady however long it burns and costs the same every frame. Each puff rises
// to HeightM, is carried along WindYawDeg by up to DriftM (more the higher it is: the column leans, then streams out
// at the top), grows from the base radius to the top radius, darkest at the foot, and fades out over its last part.
// It is drawn with the combat effects' puff material (/Game/Vfx/M_VfxPuff, setup_vfx.py).
UCLASS()
class CONTENTION_API AContentionSmokePlume : public AActor
{
	GENERATED_BODY()

public:
	AContentionSmokePlume();

	// How high the top of the column is above the actor, in metres.
	UPROPERTY(EditAnywhere, Category = "Plume", meta = (ClampMin = "1"))
	float HeightM = 60.f;
	// How far the top is carried sideways by the wind, in metres, and the world yaw it goes toward (0 = +X, east).
	UPROPERTY(EditAnywhere, Category = "Plume")
	float DriftM = 35.f;
	UPROPERTY(EditAnywhere, Category = "Plume")
	float WindYawDeg = 8.f;
	// A puff's radius at the foot and at the top of the column, in metres.
	UPROPERTY(EditAnywhere, Category = "Plume", meta = (ClampMin = "0.1"))
	float BaseRadiusM = 3.f;
	UPROPERTY(EditAnywhere, Category = "Plume", meta = (ClampMin = "0.1"))
	float TopRadiusM = 12.f;
	// Seconds one puff takes from the foot to the top.
	UPROPERTY(EditAnywhere, Category = "Plume", meta = (ClampMin = "1"))
	float LifeS = 24.f;
	UPROPERTY(EditAnywhere, Category = "Plume", meta = (ClampMin = "1", ClampMax = "400"))
	int32 PuffCount = 90;
	// Opacity of the densest puff (0-1), and the smoke's colour at the foot and the top (linear, before the sprite's
	// baked light): near black, greying as it thins.
	UPROPERTY(EditAnywhere, Category = "Plume", meta = (ClampMin = "0", ClampMax = "1"))
	float Opacity = 0.8f;
	UPROPERTY(EditAnywhere, Category = "Plume")
	FLinearColor FootColour = FLinearColor(0.02f, 0.02f, 0.02f);
	UPROPERTY(EditAnywhere, Category = "Plume")
	FLinearColor TopColour = FLinearColor(0.10f, 0.10f, 0.11f);
	// How broken the column is (0 = a smooth even column, 1 = ragged): puffs differ in size, some thin out so the column
	// has gaps, and the scatter across the wind widens as the smoke rises (#606: a thin ribbon, not a pillar).
	UPROPERTY(EditAnywhere, Category = "Plume", meta = (ClampMin = "0", ClampMax = "1"))
	float Raggedness = 0.f;
	// Seeds the puffs' scatter: two plumes with different seeds do not repeat each other.
	UPROPERTY(EditAnywhere, Category = "Plume")
	int32 Seed = 605;

	virtual void Tick(float DeltaSeconds) override;

protected:
	virtual void BeginPlay() override;

private:
	struct FPuff
	{
		float Phase;      // 0-1, where in its life it is at time 0
		FVector2D Scatter; // sideways offset at the foot, in units of the foot radius (-1..1)
		float Roll;       // degrees
		float Spin;       // degrees per second
		int32 Cell;       // atlas cell 0-3
		float Wobble;     // phase of the sideways sway
		float Size;       // radius multiplier at full raggedness
		float Lift;       // -1..1: vertical wander at full raggedness, drawn apart from Scatter
		float Gap;        // 0-1: below the raggedness, the puff is thinned out (a gap in the column)
	};

	UPROPERTY(VisibleAnywhere, Category = "Plume")
	TObjectPtr<UInstancedStaticMeshComponent> Ism;
	TArray<FPuff> Puffs;
};
