#include "ContentionCameraPawn.h"

#include "Camera/CameraComponent.h"
#include "Contention.h"
#include "ContentionBattleView.h"
#include "ContentionCameraSettings.h"
#include "ContentionCoords.h"
#include "ContentionSimSubsystem.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "EnhancedPlayerInput.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "UnrealClient.h"

namespace
{
using ContentionCoords::CmPerMetre;
constexpr float MaxStepSeconds = 0.1f; // longest frame the camera moves through in one step

UInputAction* MakeAction(UObject* Outer, const TCHAR* Name, EInputActionValueType Type)
{
	UInputAction* Action = NewObject<UInputAction>(Outer, Name);
	Action->ValueType = Type;
	return Action;
}

void MapKeys(UInputMappingContext* Mapping, UInputAction* Action, const TArray<FKey>& Keys, bool bNegate)
{
	for (const FKey& Key : Keys)
	{
		FEnhancedActionKeyMapping& Map = Mapping->MapKey(Action, Key);
		if (bNegate)
		{
			Map.Modifiers.Add(NewObject<UInputModifierNegate>(Mapping));
		}
	}
}

float Ease(float Rate, float DeltaSeconds) // fraction of the remaining gap to close this frame
{
	return 1.f - FMath::Exp(-Rate * DeltaSeconds);
}
} // namespace

AContentionCameraPawn::AContentionCameraPawn()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(RootComponent);
	// The pawn places and aims itself; the controller's rotation means nothing here.
	bUseControllerRotationPitch = false;
	bUseControllerRotationYaw = false;
	bUseControllerRotationRoll = false;
	SetActorEnableCollision(false);
}

void AContentionCameraPawn::BeginPlay()
{
	Super::BeginPlay();
	const UContentionCameraSettings* Config = GetDefault<UContentionCameraSettings>();
	const FString Problem = Config->Validate();
	if (!Problem.IsEmpty())
	{
		UE_LOG(LogContention, Error, TEXT("Camera: [/Script/Contention.ContentionCameraSettings] in "
										  "Config/DefaultGame.ini is unusable (%s); the camera will not move."),
			*Problem);
		return;
	}
	Settings = Config;
	Camera->SetFieldOfView(Settings->FieldOfView);
	Yaw = Settings->StartYawDegrees;
	Height = TargetHeight = ContentionCamera::ZoomHeight(Settings->Bands, Settings->StartHeightMetres, 0.f,
		Settings->ZoomStepFraction);
	// -ContentionFollow is for unattended runs: follow on, and no edge pan, so a cursor left at the edge of the
	// window cannot pan the camera and switch follow off (keys still do).
	const bool bFollowSwitch = FParse::Param(FCommandLine::Get(), TEXT("ContentionFollow"));
	bFollow = Settings->bFollowAtStart || bFollowSwitch;
	// Nor in a capture run (#461: -unattended, -RenderOffScreen): there is no window to point at, yet the hidden
	// viewport still reports the desktop cursor, and wherever that happened to be panned the camera off its framing
	// (a look-dev lineup was 180 m out of frame 6 s after Contention.CameraLook).
	bEdgePan = ContentionCamera::EdgePanAllowed(Settings->EdgePanPixels, bFollowSwitch, FApp::IsUnattended(),
		FParse::Param(FCommandLine::Get(), TEXT("RenderOffScreen")));
	Focus = FVector::ZeroVector;
	PlaceEye();
}

void AContentionCameraPawn::PossessedBy(AController* NewController)
{
	Super::PossessedBy(NewController);
	if (APlayerController* PC = Cast<APlayerController>(NewController))
	{
		// An RTS needs the cursor (edge pan, selection) and must not trap it in the window.
		PC->bShowMouseCursor = true;
		PC->SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false).SetLockMouseToViewportBehavior(
			EMouseLockMode::DoNotLock));
	}
}

void AContentionCameraPawn::BuildInput()
{
	const UContentionCameraSettings* Config = GetDefault<UContentionCameraSettings>();
	Mapping = NewObject<UInputMappingContext>(this, TEXT("RTSCameraMapping"));
	PanXAction = MakeAction(this, TEXT("PanX"), EInputActionValueType::Axis1D);
	PanYAction = MakeAction(this, TEXT("PanY"), EInputActionValueType::Axis1D);
	RotateAction = MakeAction(this, TEXT("Rotate"), EInputActionValueType::Axis1D);
	ZoomAction = MakeAction(this, TEXT("Zoom"), EInputActionValueType::Axis1D);
	FollowAction = MakeAction(this, TEXT("ToggleFollow"), EInputActionValueType::Boolean);
	MapKeys(Mapping, PanXAction, Config->PanRightKeys, false);
	MapKeys(Mapping, PanXAction, Config->PanLeftKeys, true);
	MapKeys(Mapping, PanYAction, Config->PanForwardKeys, false);
	MapKeys(Mapping, PanYAction, Config->PanBackKeys, true);
	MapKeys(Mapping, RotateAction, Config->RotateRightKeys, false);
	MapKeys(Mapping, RotateAction, Config->RotateLeftKeys, true);
	MapKeys(Mapping, ZoomAction, {EKeys::MouseWheelAxis}, false);
	MapKeys(Mapping, FollowAction, Config->ToggleFollowKeys, false);
}

void AContentionCameraPawn::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(PlayerInputComponent);
	const APlayerController* PC = Cast<APlayerController>(GetController());
	UEnhancedInputLocalPlayerSubsystem* Subsystem =
		PC ? ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()) : nullptr;
	if (!Input || !Subsystem)
	{
		UE_LOG(LogContention, Error, TEXT("Camera: Enhanced Input is not set up (Config/DefaultInput.ini); no camera "
										  "controls."));
		return;
	}
	if (!Mapping)
	{
		BuildInput();
	}
	Subsystem->AddMappingContext(Mapping, 0);
	Input->BindAction(ZoomAction, ETriggerEvent::Triggered, this, &AContentionCameraPawn::OnZoom);
	Input->BindAction(FollowAction, ETriggerEvent::Started, this, &AContentionCameraPawn::OnToggleFollow);
}

void AContentionCameraPawn::OnZoom(const FInputActionValue& Value)
{
	if (Settings)
	{
		// Wheel up (positive) zooms in.
		TargetHeight = ContentionCamera::ZoomHeight(Settings->Bands, TargetHeight, Value.Get<float>(),
			Settings->ZoomStepFraction);
	}
}

void AContentionCameraPawn::OnToggleFollow(const FInputActionValue&)
{
	SetFollow(!bFollow);
}

void AContentionCameraPawn::SetFollow(bool bOn)
{
	if (bFollow != bOn)
	{
		bFollow = bOn;
		UE_LOG(LogContention, Display, TEXT("Camera: auto-follow %s"), bOn ? TEXT("on") : TEXT("off"));
	}
}

void AContentionCameraPawn::LookAt(FVector2f SimMetres, TOptional<float> YawDegrees)
{
	SetFollow(false);
	const FVector Where = ContentionCoords::ToWorld(SimMetres);
	Focus.X = Where.X;
	Focus.Y = Where.Y;
	bFocusPlaced = true; // do not jump back to the player's forces
	if (YawDegrees.IsSet())
	{
		Yaw = FRotator::NormalizeAxis(YawDegrees.GetValue());
	}
}

void AContentionCameraPawn::SetHeight(float HeightMetres)
{
	if (Settings)
	{
		Height = TargetHeight =
			ContentionCamera::ZoomHeight(Settings->Bands, HeightMetres, 0.f, Settings->ZoomStepFraction);
	}
}

FVector2D AContentionCameraPawn::GatherPan() const
{
	FVector2D Pan = FVector2D::ZeroVector;
	const APlayerController* PC = Cast<APlayerController>(GetController());
	if (!PC)
	{
		return Pan;
	}
	const UEnhancedPlayerInput* PlayerInput = Cast<UEnhancedPlayerInput>(PC->PlayerInput);
	if (PlayerInput && Mapping) // no mapping: input was never set up (logged in SetupPlayerInputComponent)
	{
		Pan.X = PlayerInput->GetActionValue(PanXAction).Get<float>();
		Pan.Y = PlayerInput->GetActionValue(PanYAction).Get<float>();
	}
	// Edge pan only while our window is in front: an unattended run must not drift with a stray cursor.
	const UGameViewportClient* ViewportClient = GetWorld()->GetGameViewport();
	float MouseX = 0.f;
	float MouseY = 0.f;
	int32 SizeX = 0;
	int32 SizeY = 0;
	if (bEdgePan && ViewportClient && ViewportClient->Viewport
		&& ViewportClient->Viewport->IsForegroundWindow() && PC->GetMousePosition(MouseX, MouseY))
	{
		PC->GetViewportSize(SizeX, SizeY);
		const float Edge = Settings->EdgePanPixels;
		if (SizeX > 0 && SizeY > 0)
		{
			Pan.X += (MouseX >= SizeX - Edge) ? 1.f : (MouseX <= Edge ? -1.f : 0.f);
			Pan.Y += (MouseY <= Edge) ? 1.f : (MouseY >= SizeY - Edge ? -1.f : 0.f);
		}
	}
	return Pan.ClampAxes(-1.0, 1.0);
}

bool AContentionCameraPawn::TraceGround(const FVector& Where, float& OutZ) const
{
	// Presentation only: the camera rides on the rendered ground. Nothing in the sim reads this (rule 3).
	const FVector From(Where.X, Where.Y, 500000.0);
	const FVector To(Where.X, Where.Y, -500000.0);
	FHitResult Hit;
	FCollisionQueryParams Params(TEXT("ContentionCameraGround"), false, this);
	if (const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>())
	{
		if (const AContentionBattleView* View = Sim->GetBattleView())
		{
			Params.AddIgnoredActor(View); // soldiers and vehicles are not ground
		}
	}
	if (GetWorld()->LineTraceSingleByChannel(Hit, From, To, ECC_Visibility, Params))
	{
		OutZ = static_cast<float>(Hit.ImpactPoint.Z);
		return true;
	}
	return false; // a hole or off the map: callers keep what they had
}

void AContentionCameraPawn::UpdateFocus(float DeltaSeconds, FVector2D Pan)
{
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const AContentionBattleView* View = Sim ? Sim->GetBattleView() : nullptr;
	FVector Wanted;
	if (View && !bFocusPlaced && View->GetSideCentre(0, Wanted))
	{
		// First sight of the battle: jump to the player's forces (side 0).
		Focus.X = Wanted.X;
		Focus.Y = Wanted.Y;
		bFocusPlaced = true;
	}
	if (!Pan.IsNearlyZero())
	{
		SetFollow(false);
		const float Speed = Settings->PanSpeedPerHeight * Height * CmPerMetre; // cm/s
		const FRotator Heading(0.f, Yaw, 0.f);
		const FVector Move = Heading.RotateVector(FVector(Pan.Y, Pan.X, 0.0)) * Speed * DeltaSeconds;
		Focus += Move;
	}
	else if (bFollow && View && View->GetActionFocus(Wanted))
	{
		const float A = Ease(Settings->FollowSmoothing, DeltaSeconds);
		Focus.X = FMath::Lerp(Focus.X, Wanted.X, A);
		Focus.Y = FMath::Lerp(Focus.Y, Wanted.Y, A);
	}
	const double Bound = Settings->BoundsHalfExtentMetres * CmPerMetre;
	Focus.X = FMath::Clamp(Focus.X, -Bound, Bound);
	Focus.Y = FMath::Clamp(Focus.Y, -Bound, Bound);

	// Terrain following: the focus rides the ground, eased so bumps do not shake the view. A missed trace keeps the
	// last height rather than diving to zero.
	float Ground = 0.f;
	if (TraceGround(Focus, Ground))
	{
		Focus.Z = bGroundKnown
			? FMath::Lerp(static_cast<float>(Focus.Z), Ground, Ease(Settings->GroundSmoothing, DeltaSeconds))
			: Ground;
		bGroundKnown = true;
	}
}

void AContentionCameraPawn::PlaceEye()
{
	const float Pitch = PitchOverride.IsSet() ? PitchOverride.GetValue()
											  : ContentionCamera::PitchForHeight(Settings->Bands, Height);
	const FVector Dir = FRotator(Pitch, Yaw, 0.f).Vector();
	const float Distance = Height * CmPerMetre / FMath::Sin(FMath::DegreesToRadians(-Pitch));
	FVector Eye = Focus - Dir * Distance;
	// Never below the ground under the eye (a ridge between us and the focus): lift, keep looking at the focus.
	// A missed trace (a hole, off the map) keeps the last ground seen under the eye while the eye is near where it
	// was seen; after a long jump (follow, a big pan step) that height is stale and the focus ground is used (#87).
	float HitZ = 0.f;
	const bool bHit = TraceGround(Eye, HitZ);
	const float FocusGround = bGroundKnown ? static_cast<float>(Focus.Z) : -UE_BIG_NUMBER; // no ground yet: no floor
	const float Floor = ContentionCamera::EyeFloorZ(EyeGround, FVector2D(Eye), bHit, HitZ, FocusGround,
		Settings->ClearanceMetres * CmPerMetre, Settings->EyeGroundForgetMetres * CmPerMetre);
	Eye.Z = FMath::Max(Eye.Z, static_cast<double>(Floor));
	// Camera shake from HE blasts (combat-vfx.md 5.2): A = 1 is +-0.5 degrees of pitch and yaw at 12 Hz and +-0.3 m up and
	// down. The focus does not move, so the shake never drifts the view.
	FRotator Look = (Focus - Eye).Rotation();
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const AContentionBattleView* View = Sim ? Sim->GetBattleView() : nullptr;
	if (const float Shake = View ? View->GetCameraShake() : 0.f; Shake > 0.f)
	{
		const float Phase = UE_TWO_PI * 12.f * GetWorld()->GetTimeSeconds();
		Eye.Z += Shake * 30.f * FMath::Sin(Phase);
		Look.Pitch += Shake * 0.5f * FMath::Sin(Phase * 1.07f + 1.3f);
		Look.Yaw += Shake * 0.5f * FMath::Sin(Phase * 0.93f + 2.1f);
	}
	SetActorLocation(Eye);
	Camera->SetWorldRotation(Look);

	const int32 Nearest = ContentionCamera::NearestBand(Settings->Bands, Height);
	if (Nearest != Band)
	{
		Band = Nearest;
		UE_LOG(LogContention, Display, TEXT("Camera: %s band (%.0f m, pitch %.0f)"),
			*Settings->Bands[Band].Name.ToString(), Height, Pitch);
	}
}

void AContentionCameraPawn::Tick(float RawDeltaSeconds)
{
	Super::Tick(RawDeltaSeconds);
	if (!Settings)
	{
		return;
	}
	// After a hitch, move as if it were one slow frame: no jump across the map at operational height.
	const float DeltaSeconds = FMath::Min(RawDeltaSeconds, MaxStepSeconds);
	if (const APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		const UEnhancedPlayerInput* PlayerInput = Cast<UEnhancedPlayerInput>(PC->PlayerInput);
		if (PlayerInput && Mapping)
		{
			Yaw += PlayerInput->GetActionValue(RotateAction).Get<float>() * Settings->RotateDegreesPerSecond
				* DeltaSeconds;
			Yaw = FRotator::NormalizeAxis(Yaw);
		}
	}
	Height = FMath::Lerp(Height, TargetHeight, Ease(Settings->ZoomSmoothing, DeltaSeconds));
	UpdateFocus(DeltaSeconds, GatherPan());
	PlaceEye();
}

namespace
{
AContentionCameraPawn* FindCamera(UWorld* World)
{
	APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	return PC ? Cast<AContentionCameraPawn>(PC->GetPawn()) : nullptr;
}

// Developer commands (also for -ExecCmds in unattended checks). Presentation only.
FAutoConsoleCommandWithWorldAndArgs CameraHeightCommand(TEXT("Contention.CameraHeight"),
	TEXT("Contention.CameraHeight <metres>: jump the RTS camera to this height above the ground."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		float Metres = 0.f;
		AContentionCameraPawn* Cam = FindCamera(World);
		if (Cam && Args.Num() == 1 && LexTryParseString(Metres, *Args[0]))
		{
			Cam->SetHeight(Metres);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.CameraHeight <metres> (in a game with the RTS camera)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs CameraLookCommand(TEXT("Contention.CameraLook"),
	TEXT("Contention.CameraLook <x> <y> [yaw]: centre the RTS camera on this sim point (metres; follow off). Yaw -90 "
		 "looks north."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		FVector2f At;
		float Yaw = 0.f;
		AContentionCameraPawn* Cam = FindCamera(World);
		const bool bYaw = Args.Num() == 3 && LexTryParseString(Yaw, *Args[2]);
		if (Cam && (Args.Num() == 2 || bYaw) && LexTryParseString(At.X, *Args[0]) && LexTryParseString(At.Y, *Args[1]))
		{
			Cam->LookAt(At, bYaw ? TOptional<float>(Yaw) : TOptional<float>());
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.CameraLook <x> <y> [yaw] (in a game with the RTS camera)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs CameraFollowCommand(TEXT("Contention.CameraFollow"),
	TEXT("Contention.CameraFollow <0|1>: turn the RTS camera's auto-follow of the fighting off or on."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		int32 On = 0;
		AContentionCameraPawn* Cam = FindCamera(World);
		if (Cam && Args.Num() == 1 && LexTryParseString(On, *Args[0]) && (On == 0 || On == 1))
		{
			Cam->SetFollow(On == 1);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.CameraFollow <0|1> (in a game with the RTS camera)"));
		}
	}));
FAutoConsoleCommandWithWorldAndArgs CameraPitchCommand(TEXT("Contention.CameraPitch"),
	TEXT("Contention.CameraPitch <degrees|off>: hold the RTS camera at this pitch (-89..-2, e.g. -6 for a horizon "
		 "shot) instead of its zoom band's; off returns to the bands."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		float Pitch = 0.f;
		AContentionCameraPawn* Cam = FindCamera(World);
		if (Cam && Args.Num() == 1 && Args[0] == TEXT("off"))
		{
			Cam->SetPitchOverride({});
		}
		else if (Cam && Args.Num() == 1 && LexTryParseString(Pitch, *Args[0]) && Pitch >= -89.f && Pitch <= -2.f)
		{
			Cam->SetPitchOverride(Pitch);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.CameraPitch <-89..-2|off> (in a game with the RTS camera)"));
		}
	}));

// Fixed framings for before/after screenshots (#269): every look pass shoots the same heights and pitches.
struct FCameraPreset
{
	const TCHAR* Name;
	float HeightM;
	float PitchDeg;
};
constexpr FCameraPreset CameraPresets[] = {
	{TEXT("ref100"), 100.f, -45.f}, // reference: 100 m above ground, 45 degrees (#269, hedge H4 of #260)
	{TEXT("rts150"), 150.f, -48.f}, // the default RTS framing
};

FAutoConsoleCommandWithWorldAndArgs CameraPresetCommand(TEXT("Contention.CameraPreset"),
	TEXT("Contention.CameraPreset <ref100|rts150|off>: jump to a fixed screenshot framing (height and pitch); off "
		 "returns the pitch to the zoom bands."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionCameraPawn* Cam = FindCamera(World);
		if (Cam && Args.Num() == 1 && Args[0] == TEXT("off"))
		{
			Cam->SetPitchOverride({});
			return;
		}
		for (const FCameraPreset& P : CameraPresets)
		{
			if (Cam && Args.Num() == 1 && Args[0] == P.Name)
			{
				Cam->SetHeight(P.HeightM);
				Cam->SetPitchOverride(P.PitchDeg);
				return;
			}
		}
		UE_LOG(LogContention, Warning, TEXT("usage: Contention.CameraPreset <ref100|rts150|off> (in a game with the RTS camera)"));
	}));
} // namespace
