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

#include "ContentionLightRig.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Misc/FileHelper.h"
#include "Policies/PrettyJsonPrintPolicy.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Engine/Engine.h"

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
	if (Settings && !bMatchFrozen)
	{
		// Wheel up (positive) zooms in.
		CancelDemo(); // the player's wheel takes the height back from a demo move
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
	ReleaseMatch();
	SetFollow(false);
	CancelDemo(); // a jump takes the camera back from a demo move, its hold and a squad track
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
	ReleaseMatch();
	CancelDemo();
	if (Settings)
	{
		Height = TargetHeight =
			ContentionCamera::ZoomHeight(Settings->Bands, HeightMetres, 0.f, Settings->ZoomStepFraction);
	}
}

void AContentionCameraPawn::BeginDemoMove(FVector2f SimMetres, float HeightMetres, TOptional<float> YawDegrees,
	EDemoPitch PitchMode, float PitchDegrees, float Seconds)
{
	if (!Settings)
	{
		return;
	}
	ReleaseMatch();
	SetFollow(false);
	const double Now = GetWorld()->GetTimeSeconds();
	FDemoMove Move;
	Move.Start = Now;
	Move.Seconds = Seconds;
	// From the pose the camera has now: a running move's current pose, else where it stands.
	Move.FromXY = (bDemoHold || TrackSquad != INDEX_NONE) ? DemoXY : ContentionCoords::ToSim(Focus);
	Move.ToXY = SimMetres;
	Move.FromHeight = Height;
	Move.ToHeight = ContentionCamera::ZoomHeight(Settings->Bands, HeightMetres, 0.f, Settings->ZoomStepFraction);
	Move.FromYaw = Yaw;
	Move.ToYaw = YawDegrees.IsSet() ? YawDegrees.GetValue() : Yaw;
	if (PitchMode == EDemoPitch::Value)
	{
		Move.bPitch = true;
		Move.FromPitch = GetPitchDegrees();
		Move.ToPitch = PitchDegrees;
	}
	else if (PitchMode == EDemoPitch::Bands)
	{
		PitchOverride.Reset();
	}
	DemoMove = Move;
	DemoXY = Move.FromXY;
	bDemoHold = true;
}

void AContentionCameraPawn::SetTrack(int32 Squad, FVector2f OffsetMetres)
{
	TrackSquad = Squad >= 0 ? Squad : INDEX_NONE;
	if (TrackSquad != INDEX_NONE)
	{
		SetFollow(false);
		DemoMove.Reset();
		DemoXY = OffsetMetres;
		bDemoHold = true;
	}
	else
	{
		bDemoHold = false; // the focus stays where the track left it
	}
}

void AContentionCameraPawn::CancelDemo()
{
	DemoMove.Reset();
	bDemoHold = false;
	TrackSquad = INDEX_NONE;
}

void AContentionCameraPawn::ApplyDemo()
{
	if (DemoMove.IsSet())
	{
		const FDemoMove& M = DemoMove.GetValue();
		const float A = ContentionCamera::DemoMoveAlpha(static_cast<float>(GetWorld()->GetTimeSeconds() - M.Start), M.Seconds);
		DemoXY = FMath::Lerp(M.FromXY, M.ToXY, A);
		Height = TargetHeight = FMath::Lerp(M.FromHeight, M.ToHeight, A);
		Yaw = ContentionCamera::LerpYawDegrees(M.FromYaw, M.ToYaw, A);
		if (M.bPitch)
		{
			PitchOverride = FMath::Lerp(M.FromPitch, M.ToPitch, A);
		}
		if (A >= 1.f)
		{
			DemoMove.Reset();
		}
	}
	if (TrackSquad != INDEX_NONE)
	{
		const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
		const AContentionBattleView* View = Sim ? Sim->GetBattleView() : nullptr;
		FVector At;
		if (View && View->GetSquadLocation(static_cast<uint32>(TrackSquad), At))
		{
			const FVector Offset = ContentionCoords::ToWorld(DemoXY);
			Focus.X = At.X + Offset.X;
			Focus.Y = At.Y + Offset.Y;
			bFocusPlaced = true;
		}
	}
	else if (bDemoHold)
	{
		const FVector Where = ContentionCoords::ToWorld(DemoXY);
		Focus.X = Where.X;
		Focus.Y = Where.Y;
		bFocusPlaced = true;
	}
}

void AContentionCameraPawn::FreezeMatch(const FVector& EyeCm, const FRotator& Rotation, float HorizontalFov)
{
	SetFollow(false);
	bMatchFrozen = true;
	SetActorLocation(EyeCm);
	Camera->SetWorldRotation(Rotation);
	Camera->SetFieldOfView(HorizontalFov);
}

void AContentionCameraPawn::ReleaseMatch()
{
	if (bMatchFrozen)
	{
		bMatchFrozen = false;
		if (Settings)
		{
			Camera->SetFieldOfView(Settings->FieldOfView);
		}
	}
}

FVector AContentionCameraPawn::GetEyeCm() const
{
	return Camera->GetComponentLocation();
}

FRotator AContentionCameraPawn::GetViewRotation() const
{
	return Camera->GetComponentRotation();
}

float AContentionCameraPawn::GetHorizontalFov() const
{
	return Camera->FieldOfView;
}

void AContentionCameraPawn::SetHorizontalFov(float Degrees)
{
	Camera->SetFieldOfView(Degrees);
}

float AContentionCameraPawn::GetPitchDegrees() const
{
	if (PitchOverride.IsSet())
	{
		return PitchOverride.GetValue();
	}
	return Settings ? ContentionCamera::PitchForHeight(Settings->Bands, Height) : 0.f;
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
		CancelDemo(); // the player's pan takes the focus back from a demo move or a squad track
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
	if (!Settings || bMatchFrozen)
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
	ApplyDemo();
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

// Demo camera (#893): the shot list's camera path is a list of these, each move starting from the pose the last one reached.
FAutoConsoleCommandWithWorldAndArgs CameraToCommand(TEXT("Contention.CameraTo"),
	TEXT("Contention.CameraTo <seconds> <x> <y> <height m> [yaw [pitch|bands]]: ease the RTS camera to this pose over <seconds> of "
		 "game time (0: jump). x, y are sim metres, or metres from the squad while Contention.CameraTrack is on. Yaw -90 looks north; "
		 "left out keeps the current one. Pitch -89..-2, or bands for the zoom bands' own; left out keeps the current one."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionCameraPawn* Cam = FindCamera(World);
		float Seconds = 0.f;
		FVector2f At;
		float Height = 0.f;
		float Yaw = 0.f;
		float Pitch = 0.f;
		bool bOk = Cam && Args.Num() >= 4 && Args.Num() <= 6 && LexTryParseString(Seconds, *Args[0])
			&& LexTryParseString(At.X, *Args[1]) && LexTryParseString(At.Y, *Args[2]) && LexTryParseString(Height, *Args[3]);
		bOk = bOk && FMath::IsFinite(Seconds) && Seconds >= 0.f && Seconds <= 600.f && FMath::IsFinite(At.X) && FMath::IsFinite(At.Y)
			&& FMath::Abs(At.X) <= 1e5f && FMath::Abs(At.Y) <= 1e5f && FMath::IsFinite(Height) && Height > 0.f;
		const bool bYaw = bOk && Args.Num() >= 5;
		bOk = bOk && (!bYaw || (LexTryParseString(Yaw, *Args[4]) && FMath::IsFinite(Yaw)));
		AContentionCameraPawn::EDemoPitch Mode = AContentionCameraPawn::EDemoPitch::Keep;
		if (bOk && Args.Num() == 6)
		{
			if (Args[5] == TEXT("bands"))
			{
				Mode = AContentionCameraPawn::EDemoPitch::Bands;
			}
			else if (LexTryParseString(Pitch, *Args[5]) && Pitch >= -89.f && Pitch <= -2.f)
			{
				Mode = AContentionCameraPawn::EDemoPitch::Value;
			}
			else
			{
				bOk = false;
			}
		}
		if (bOk)
		{
			Cam->BeginDemoMove(At, Height, bYaw ? TOptional<float>(Yaw) : TOptional<float>(), Mode, Pitch, Seconds);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.CameraTo <seconds 0..600> <x> <y> <height m> [yaw [-89..-2|bands]] (in a game with the RTS camera)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs CameraTrackCommand(TEXT("Contention.CameraTrack"),
	TEXT("Contention.CameraTrack <squad> [dx dy]|off: the RTS camera follows this squad's drawn position, dx, dy sim metres off "
		 "it (default 0 0); Contention.CameraTo then moves that offset. off stops it where it is."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionCameraPawn* Cam = FindCamera(World);
		int32 Squad = 0;
		FVector2f Offset = FVector2f::ZeroVector;
		if (Cam && Args.Num() == 1 && Args[0] == TEXT("off"))
		{
			Cam->SetTrack(-1, FVector2f::ZeroVector);
		}
		else if (Cam && (Args.Num() == 1 || Args.Num() == 3) && LexTryParseString(Squad, *Args[0]) && Squad >= 0
			&& (Args.Num() == 1 || (LexTryParseString(Offset.X, *Args[1]) && LexTryParseString(Offset.Y, *Args[2])))
			&& FMath::IsFinite(Offset.X) && FMath::IsFinite(Offset.Y) && FMath::Abs(Offset.X) <= 1e4f && FMath::Abs(Offset.Y) <= 1e4f)
		{
			Cam->SetTrack(Squad, Offset);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.CameraTrack <squad> [dx dy] | off (in a game with the RTS camera)"));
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
// ---- Match camera (#725) ------------------------------------------------------------------------------------------------
// A capture that rebuilds a target frame needs the camera frozen at a solved position, rotation and horizontal field of view,
// written to and read from camera.json (photoreal-art scene.md section 2). Developer commands, presentation only.
//   Contention.CameraFov <degrees>                    horizontal field of view of the eye (config's value until the next release)
//   Contention.CameraMatch <x> <y> <z> <pitch> <yaw> <hfov>   freeze: x, y sim metres, z metres above sea level (world Z / 100)
//   Contention.CameraMatch file <camera.json>         freeze at what a camera.json says (the file CameraWrite makes)
//   Contention.CameraMatch off                        release: the zoom bands move the eye again
//   Contention.CameraWrite <camera.json>              write the view as drawn now
//   Contention.CameraGame <height m>                  the real game camera at this height: the zoom bands' own pitch, no override
bool ReadNumbers(const TArray<FString>& Args, int32 First, int32 Count, double* Out)
{
	if (Args.Num() != First + Count)
	{
		return false;
	}
	for (int32 I = 0; I < Count; ++I)
	{
		if (!LexTryParseString(Out[I], *Args[First + I]))
		{
			return false;
		}
	}
	return true;
}

int32 IntCVar(const TCHAR* Name, int32 Fallback)
{
	const IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(Name);
	return Var ? Var->GetInt() : Fallback;
}

void WriteCameraJson(UWorld* World, AContentionCameraPawn* Cam, const FString& Path)
{
	const FVector Eye = Cam->GetEyeCm();
	const FRotator Rot = Cam->GetViewRotation();
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	auto Numbers = [](std::initializer_list<double> Values) {
		TArray<TSharedPtr<FJsonValue>> Out;
		for (const double V : Values)
		{
			Out.Add(MakeShared<FJsonValueNumber>(V));
		}
		return Out;
	};
	const FVector2f Sim = ContentionCoords::ToSim(Eye);
	Root->SetArrayField(TEXT("eye_sim_m"), Numbers({Sim.X, Sim.Y}));
	Root->SetNumberField(TEXT("eye_z_m"), Eye.Z / CmPerMetre);
	Root->SetArrayField(TEXT("eye_world_cm"), Numbers({Eye.X, Eye.Y, Eye.Z}));
	Root->SetNumberField(TEXT("pitch_deg"), Rot.Pitch);
	Root->SetNumberField(TEXT("yaw_deg"), Rot.Yaw);
	Root->SetNumberField(TEXT("roll_deg"), Rot.Roll);
	Root->SetNumberField(TEXT("fov_h_deg"), Cam->GetHorizontalFov());
	Root->SetStringField(TEXT("fov_axis"), TEXT("horizontal"));
	// Height above the ground under the eye, and the slant range along the view axis to the first thing it hits.
	FHitResult Hit;
	FCollisionQueryParams Params(TEXT("ContentionCameraWrite"), false, Cam);
	if (World->LineTraceSingleByChannel(Hit, Eye, Eye - FVector(0, 0, 500000.0), ECC_Visibility, Params))
	{
		Root->SetNumberField(TEXT("height_above_ground_m"), (Eye.Z - Hit.ImpactPoint.Z) / CmPerMetre);
	}
	if (World->LineTraceSingleByChannel(Hit, Eye, Eye + Rot.Vector() * 1000000.0, ECC_Visibility, Params))
	{
		Root->SetNumberField(TEXT("slant_to_centre_m"), Hit.Distance / CmPerMetre);
	}
	FIntPoint Size(0, 0);
	if (GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport)
	{
		Size = GEngine->GameViewport->Viewport->GetSizeXY();
	}
	Root->SetArrayField(TEXT("output_size"), Numbers({static_cast<double>(Size.X), static_cast<double>(Size.Y)}));
	const IConsoleVariable* Sp = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"));
	// Written as read: the capture runs of #725 read 0 here.
	Root->SetNumberField(TEXT("screen_percentage"), Sp ? Sp->GetFloat() : 100.0);
	Root->SetNumberField(TEXT("dynamic_resolution_mode"), IntCVar(TEXT("r.DynamicRes.OperationMode"), 0));
	Root->SetNumberField(TEXT("scalability_level"), IntCVar(TEXT("sg.ShadowQuality"), -1));
	const TOptional<float> Ev = ContentionLightRig::LockedEv();
	if (Ev.IsSet())
	{
		Root->SetNumberField(TEXT("ev100"), Ev.GetValue());
	}
	Root->SetStringField(TEXT("light_preset"), ContentionLightRig::CurrentRigName());
	Root->SetBoolField(TEXT("frozen"), Cam->IsMatchFrozen());
	FString Text;
	TSharedRef<TJsonWriter<TCHAR, TPrettyJsonPrintPolicy<TCHAR>>> Writer = TJsonWriterFactory<TCHAR, TPrettyJsonPrintPolicy<TCHAR>>::Create(&Text);
	FJsonSerializer::Serialize(Root, Writer);
	if (FFileHelper::SaveStringToFile(Text, *Path))
	{
		UE_LOG(LogContention, Display, TEXT("Contention.CameraWrite: %s (eye %.2f %.2f %.2f m, pitch %.2f, yaw %.2f, hfov %.2f)"), *Path, Sim.X, Sim.Y,
			Eye.Z / CmPerMetre, Rot.Pitch, Rot.Yaw, Cam->GetHorizontalFov());
	}
	else
	{
		UE_LOG(LogContention, Error, TEXT("Contention.CameraWrite: cannot write %s"), *Path);
	}
}

FAutoConsoleCommandWithWorldAndArgs CameraFovCommand(TEXT("Contention.CameraFov"),
	TEXT("Contention.CameraFov <degrees>: horizontal field of view of the RTS camera (10..120) until Contention.CameraMatch off or the next run."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		double V[1];
		AContentionCameraPawn* Cam = FindCamera(World);
		if (Cam && ReadNumbers(Args, 0, 1, V) && V[0] >= 10.0 && V[0] <= 120.0)
		{
			Cam->SetHorizontalFov(static_cast<float>(V[0]));
			UE_LOG(LogContention, Display, TEXT("Contention.CameraFov: horizontal %.2f degrees"), V[0]);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.CameraFov <10..120 degrees> (in a game with the RTS camera)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs CameraMatchCommand(TEXT("Contention.CameraMatch"),
	TEXT("Contention.CameraMatch <x> <y> <z> <pitch> <yaw> <hfov> | file <camera.json> | off: freeze the eye at a solved match camera "
		 "(x, y sim metres, z metres above sea level; pitch negative looks down; yaw -90 looks north), or release it."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionCameraPawn* Cam = FindCamera(World);
		double V[6];
		if (Cam && Args.Num() == 1 && Args[0] == TEXT("off"))
		{
			Cam->ReleaseMatch();
			UE_LOG(LogContention, Display, TEXT("Contention.CameraMatch: released"));
			return;
		}
		if (Cam && Args.Num() == 2 && Args[0] == TEXT("file"))
		{
			FString Text;
			TSharedPtr<FJsonObject> Root;
			const TArray<TSharedPtr<FJsonValue>>* Sim = nullptr;
			double Z = 0, Pitch = 0, Yaw = 0, Fov = 0;
			if (!FFileHelper::LoadFileToString(Text, *Args[1]) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root.IsValid()
				|| !Root->TryGetArrayField(TEXT("eye_sim_m"), Sim) || Sim->Num() != 2 || (*Sim)[0]->Type != EJson::Number || (*Sim)[1]->Type != EJson::Number || !Root->TryGetNumberField(TEXT("eye_z_m"), Z)
				|| !Root->TryGetNumberField(TEXT("pitch_deg"), Pitch) || !Root->TryGetNumberField(TEXT("yaw_deg"), Yaw)
				|| !Root->TryGetNumberField(TEXT("fov_h_deg"), Fov))
			{
				UE_LOG(LogContention, Error, TEXT("Contention.CameraMatch: cannot read a camera from %s (eye_sim_m, eye_z_m, pitch_deg, yaw_deg, fov_h_deg)"), *Args[1]);
				return;
			}
			V[0] = (*Sim)[0]->AsNumber();
			V[1] = (*Sim)[1]->AsNumber();
			V[2] = Z;
			V[3] = Pitch;
			V[4] = Yaw;
			V[5] = Fov;
		}
		else if (!(Cam && ReadNumbers(Args, 0, 6, V)))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.CameraMatch <x> <y> <z> <pitch> <yaw> <hfov> | file <camera.json> | off (in a game with the RTS camera)"));
			return;
		}
		if (V[5] < 10.0 || V[5] > 120.0 || V[3] < -90.0 || V[3] > 90.0)
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.CameraMatch: pitch must be -90..90 and the horizontal field of view 10..120 degrees"));
			return;
		}
		Cam->FreezeMatch(ContentionCoords::ToWorld(static_cast<float>(V[0]), static_cast<float>(V[1]), V[2] * CmPerMetre),
			FRotator(V[3], V[4], 0.0), static_cast<float>(V[5]));
		UE_LOG(LogContention, Display, TEXT("Contention.CameraMatch: frozen at %.2f %.2f %.2f m, pitch %.2f, yaw %.2f, hfov %.2f"), V[0], V[1], V[2], V[3], V[4], V[5]);
	}));

FAutoConsoleCommandWithWorldAndArgs CameraWriteCommand(TEXT("Contention.CameraWrite"),
	TEXT("Contention.CameraWrite <camera.json>: write the camera as drawn (eye, rotation, field of view, output size, screen percentage, scalability, EV100, light preset)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionCameraPawn* Cam = FindCamera(World);
		if (Cam && Args.Num() == 1)
		{
			WriteCameraJson(World, Cam, Args[0]);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.CameraWrite <path of camera.json> (in a game with the RTS camera)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs CameraGameCommand(TEXT("Contention.CameraGame"),
	TEXT("Contention.CameraGame <height m>: the game camera at this height with its zoom bands' own pitch (no override), match camera released; logs the pitch."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		double V[1];
		AContentionCameraPawn* Cam = FindCamera(World);
		if (Cam && ReadNumbers(Args, 0, 1, V))
		{
			Cam->SetPitchOverride({});
			Cam->SetHeight(static_cast<float>(V[0])); // also releases a match camera
			UE_LOG(LogContention, Display, TEXT("Contention.CameraGame: %.0f m, pitch %.1f (bands)"), V[0], Cam->GetPitchDegrees());
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.CameraGame <height m> (in a game with the RTS camera)"));
		}
	}));
} // namespace
