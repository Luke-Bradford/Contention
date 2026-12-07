#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "ContentionBattleView.generated.h"

class UAnimSequence;
class UMaterialInstanceDynamic;
class USceneComponent;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;
class USkeletalMesh;
class UContentionSimSubsystem;

// Draws the battle in UContentionSimSubsystem: one animated mannequin with a rifle per soldier, a
// placeholder hull, turret and gun per vehicle, and tracers from the sim's Shot events. Visual
// state only follows the sim (positions interpolated between ticks, facing toward the current
// target); nothing here feeds back into it (CLAUDE.md rule 3). Placeholder art: the engine's
// template mannequins and basic shapes until the faction models (#43) exist.
//
// The camera is the player's (AContentionCameraPawn); this view tells it where the fighting is.
//
// -ContentionSeconds=<n> quits after n game seconds and logs the real frame rate (default: run until
// closed). -ContentionCapture=<dir> also writes one PNG per frame into <dir> (a developer switch on
// your own command line; run with -UseFixedTimeStep -FPS=30 for an even frame rate).
UCLASS()
class CONTENTION_API AContentionBattleView : public AActor
{
	GENERATED_BODY()

public:
	AContentionBattleView();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	// Where the fighting is: the centre of where shots landed in the last few seconds; before contact, the
	// centre of side 0's living soldiers. World space, cm. False if there is nothing to look at.
	bool GetActionFocus(FVector& Out) const;
	// Centre of a side's living soldiers (world space, cm). False if it has none (or the battle is not drawn).
	bool GetSideCentre(int32 Side, FVector& Out) const;
	// Where a soldier is drawn this frame: feet on the ground, interpolated between sim ticks (world space, cm). False
	// if it is not drawn (yet). For selection and order markers; presentation only.
	bool GetSoldierLocation(uint32 Soldier, FVector& Out) const;

private:
	enum class EPose : uint8 { None, Idle, Walk, Fire, Dead };

	struct FSoldierView
	{
		USkeletalMeshComponent* Body = nullptr; // infantry
		USceneComponent* Vehicle = nullptr;     // vehicles: hull, turret and gun under this
		TArray<UMaterialInstanceDynamic*> Paint;
		EPose Pose = EPose::None;
		float PoseUntil = 0.f; // a one-shot pose (Fire) holds until this time
		float Yaw = 0.f;
		float GroundZ = 0.f;
		FVector Location = FVector::ZeroVector; // as drawn this frame
		bool bPlaced = false;
		FVector2f LastTraced = FVector2f(1e9f, 1e9f);
	};

	void CreateViews();
	void UpdateSoldier(int32 Index, float Now, float DeltaSeconds);
	void SetPose(FSoldierView& View, EPose Pose, int32 Index);
	float GroundAt(FVector2f Metres) const;
	void DrawEvents(float Now);

	UPROPERTY() TObjectPtr<UContentionSimSubsystem> Subsystem;
	UPROPERTY() TArray<TObjectPtr<UObject>> Loaded; // keeps the assets below alive

	USkeletalMesh* BodyMeshes[2] = {};
	UStaticMesh* RifleMesh = nullptr;
	UStaticMesh* Cube = nullptr;
	UStaticMesh* Cylinder = nullptr;
	UMaterialInterface* ShapeMaterial = nullptr;
	UAnimSequence* IdleAnim = nullptr;
	UAnimSequence* WalkAnim = nullptr;
	TArray<UAnimSequence*> DeathAnims;

	TArray<FSoldierView> Views;
	float StartTime = 0.f;
	struct FShotMark { float Time; FVector Where; };
	TArray<FShotMark> RecentShots; // where the fighting is, for the camera
	FString CaptureDir;
	float CaptureSeconds = 0.f; // 0 = run until closed
	bool bAssetsReady = false;
	int32 CaptureFrame = 0;
	int32 FrameCount = 0;
	double WallStart = 0.0;
};
