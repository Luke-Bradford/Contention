#include "ContentionFreeCameraPawn.h"

#include "Camera/CameraComponent.h"
#include "Contention.h"
#include "ContentionCameraSettings.h"
#include "ContentionCoords.h"
#include "ContentionStreetShots.h"
#include "Engine/World.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "InputCoreTypes.h"

namespace
{
constexpr float MaxStepSeconds = 0.1f;       // longest frame the camera moves through in one step
constexpr float WalkMetresPerSecond = 8.f;   // about a jog: the street is 240 m long
constexpr float FastFactor = 5.f;            // Shift
constexpr float SlowFactor = 0.2f;           // Ctrl
constexpr float DegreesPerMouseCount = 0.12f;
constexpr float PitchLimitDegrees = 89.f;

// Where the street's ground is under a point (world cm); false on a miss. A trace on the visibility channel, for placing
// the camera only: nothing in the sim reads it (rule 3).
bool GroundZ(const UWorld* World, const FVector& Where, double& OutZ)
{
	FHitResult Hit;
	const FVector From(Where.X, Where.Y, 500000.0);
	const FVector To(Where.X, Where.Y, -500000.0);
	if (World->LineTraceSingleByChannel(Hit, From, To, ECC_Visibility))
	{
		OutZ = Hit.ImpactPoint.Z;
		return true;
	}
	return false;
}
} // namespace

AContentionFreeCameraPawn::AContentionFreeCameraPawn()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(RootComponent);
	bUseControllerRotationPitch = false;
	bUseControllerRotationYaw = false;
	bUseControllerRotationRoll = false;
	SetActorEnableCollision(false);
}

void AContentionFreeCameraPawn::PossessedBy(AController* NewController)
{
	Super::PossessedBy(NewController);
	if (APlayerController* PC = Cast<APlayerController>(NewController))
	{
		// Mouse-look needs the cursor hidden and held in the window; Esc is the way out.
		PC->bShowMouseCursor = false;
		PC->SetInputMode(FInputModeGameOnly());
	}
	// The same field of view as the RTS camera, so the shots frame as the capture runs do.
	const float Fov = GetDefault<UContentionCameraSettings>()->FieldOfView;
	if (Fov > 0.f)
	{
		Camera->SetFieldOfView(Fov);
	}
}

bool AContentionFreeCameraPawn::JumpToShot(int32 Index)
{
	if (Index < 0 || Index >= ContentionStreetShots::ShotCount)
	{
		return false;
	}
	ContentionStreetShots::FShot Shot = ContentionStreetShots::Shots[Index];
	// The RTS camera cannot go below its lowest zoom band, so close5 is 12 m up in the capture runs, not 5: the same
	// clamp here, or the free camera would show a different picture from the sheets.
	const UContentionCameraSettings* Settings = GetDefault<UContentionCameraSettings>();
	if (Settings->Validate().IsEmpty())
	{
		Shot.HeightMetres = ContentionCamera::ZoomHeight(Settings->Bands, Shot.HeightMetres, 0.f, Settings->ZoomStepFraction);
	}
	FVector Focus = ContentionCoords::ToWorld(Shot.FocusXMetres, Shot.FocusYMetres);
	double Z = 0.0;
	if (GroundZ(GetWorld(), Focus, Z))
	{
		Focus.Z = Z;
	}
	FVector Eye = Focus + ContentionStreetShots::EyeOffsetCm(Shot);
	// Not below the ground under the eye, as the RTS camera's clearance floor.
	if (GroundZ(GetWorld(), Eye, Z))
	{
		Eye.Z = FMath::Max(Eye.Z, Z + Settings->ClearanceMetres * ContentionCoords::CmPerMetre);
	}
	const FRotator Look = (Focus - Eye).Rotation();
	Yaw = Look.Yaw;
	Pitch = Look.Pitch;
	SetActorLocation(Eye);
	Camera->SetWorldRotation(Look);
	UE_LOG(LogContention, Display, TEXT("FreeCamera: shot %d (%s)"), Index + 1, ContentionStreetShots::Shots[Index].Name);
	return true;
}

void AContentionFreeCameraPawn::Tick(float RawDeltaSeconds)
{
	Super::Tick(RawDeltaSeconds);
	APlayerController* PC = Cast<APlayerController>(GetController());
	if (!PC)
	{
		return;
	}
	if (!bPlaced)
	{
		bPlaced = true;
		JumpToShot(0);
		if (AHUD* Hud = PC->GetHUD())
		{
			Hud->bShowHUD = false; // the battle HUD has nothing to show here
		}
	}
	const float DeltaSeconds = FMath::Min(RawDeltaSeconds, MaxStepSeconds);

	if (PC->WasInputKeyJustPressed(EKeys::Escape))
	{
		FPlatformMisc::RequestExit(false, TEXT("ContentionFreeCamera"));
		return;
	}
	const FKey ShotKeys[] = {EKeys::One, EKeys::Two, EKeys::Three};
	for (int32 I = 0; I < UE_ARRAY_COUNT(ShotKeys); ++I)
	{
		if (PC->WasInputKeyJustPressed(ShotKeys[I]) && JumpToShot(I))
		{
			return;
		}
	}

	float DX = 0.f;
	float DY = 0.f;
	PC->GetInputMouseDelta(DX, DY);
	Yaw = FRotator::NormalizeAxis(Yaw + DX * DegreesPerMouseCount);
	Pitch = FMath::Clamp(Pitch + DY * DegreesPerMouseCount, -PitchLimitDegrees, PitchLimitDegrees); // mouse up = look up
	const FRotator Look(Pitch, Yaw, 0.f);
	Camera->SetWorldRotation(Look);

	auto Axis = [PC](const FKey& Plus, const FKey& Minus) {
		return (PC->IsInputKeyDown(Plus) ? 1.f : 0.f) - (PC->IsInputKeyDown(Minus) ? 1.f : 0.f);
	};
	const FVector Move = Look.Vector() * Axis(EKeys::W, EKeys::S) + FRotationMatrix(Look).GetScaledAxis(EAxis::Y) * Axis(EKeys::D, EKeys::A)
		+ FVector::UpVector * Axis(EKeys::E, EKeys::Q);
	float Speed = WalkMetresPerSecond * ContentionCoords::CmPerMetre;
	if (PC->IsInputKeyDown(EKeys::LeftShift) || PC->IsInputKeyDown(EKeys::RightShift))
	{
		Speed *= FastFactor;
	}
	if (PC->IsInputKeyDown(EKeys::LeftControl) || PC->IsInputKeyDown(EKeys::RightControl))
	{
		Speed *= SlowFactor;
	}
	SetActorLocation(GetActorLocation() + Move.GetClampedToMaxSize(1.0) * Speed * DeltaSeconds);
}

namespace
{
FAutoConsoleCommandWithWorldAndArgs StreetShotCommand(TEXT("Contention.StreetShot"),
	TEXT("Contention.StreetShot <1..3>: jump the free camera (play.ps1 -Street) to a street shot: 1 concept, 2 rts150, "
		 "3 close5."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		AContentionFreeCameraPawn* Cam = PC ? Cast<AContentionFreeCameraPawn>(PC->GetPawn()) : nullptr;
		int32 Shot = 0;
		if (!Cam || Args.Num() != 1 || !LexTryParseString(Shot, *Args[0]) || !Cam->JumpToShot(Shot - 1))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.StreetShot <1..3> (in a game with the free camera, "
												"-ContentionFreeCam)"));
		}
	}));
} // namespace
