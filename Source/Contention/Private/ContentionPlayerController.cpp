#include "ContentionPlayerController.h"

#include "Contention.h"
#include "ContentionBattleView.h"
#include "ContentionBreach.h"
#include "ContentionCameraPawn.h"
#include "ContentionCameraSettings.h"
#include "ContentionCoords.h"
#include "ContentionCrossingHud.h"
#include "ContentionDrillHud.h"
#include "ContentionHUD.h"
#include "ContentionHudSettings.h"
#include "ContentionOrderSettings.h"
#include "ContentionSelection.h"
#include "ContentionFireMission.h"
#include "ContentionSmoke.h"
#include "ContentionSimSubsystem.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "EnhancedPlayerInput.h"
#include "HAL/IConsoleManager.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace
{
using ContentionCoords::CmPerMetre;

UInputAction* MakeAction(UObject* Outer, const TCHAR* Name)
{
	UInputAction* Action = NewObject<UInputAction>(Outer, Name);
	Action->ValueType = EInputActionValueType::Boolean;
	return Action;
}

void MapKeys(UInputMappingContext* Mapping, UInputAction* Action, const TArray<FKey>& Keys)
{
	for (const FKey& Key : Keys)
	{
		Mapping->MapKey(Action, Key);
	}
}

FString SquadList(TConstArrayView<uint32> Squads)
{
	TArray<FString> Parts;
	for (uint32 Squad : Squads)
	{
		Parts.Add(FString::FromInt(static_cast<int32>(Squad)));
	}
	return FString::Printf(TEXT("[%s]"), *FString::Join(Parts, TEXT(", ")));
}

// Scheduled commands that write a picture (#725): the engine takes one screenshot request per frame, so two at the same game second
// must land on two ticks, not one.
bool WritesPicture(const FString& Command)
{
	return Command == TEXT("Shot") || Command.StartsWith(TEXT("Shot ")) || Command.StartsWith(TEXT("HighResShot"));
}

uint64 GStartFrame = 0;
} // namespace

void AContentionPlayerController::BeginPlay()
{
	Super::BeginPlay();
	FString At;
	if (FParse::Value(FCommandLine::Get(), TEXT("ContentionAt="), At, false))
	{
		TArray<FString> Entries;
		At.ParseIntoArray(Entries, TEXT(";"));
		for (const FString& Entry : Entries)
		{
			FString When;
			FString Command;
			float Seconds = 0.f;
			if (Entry.Split(TEXT("="), &When, &Command) && LexTryParseString(Seconds, *When.TrimStartAndEnd()))
			{
				Schedule.Add({Seconds, Command.TrimStartAndEnd()});
			}
			else
			{
				UE_LOG(LogContention, Warning, TEXT("-ContentionAt: ignoring \"%s\" (want <seconds>=<command>)"), *Entry);
			}
		}
		Schedule.StableSort([](const FScheduled& A, const FScheduled& B) { return A.Seconds < B.Seconds; });
	}
	StartSeconds = GetWorld()->GetTimeSeconds();
	GStartFrame = GFrameCounter;
	LoadSettings();
}

bool AContentionPlayerController::LoadSettings()
{
	// SetupInputComponent runs before BeginPlay, so whichever comes first validates; the answer is kept.
	if (!bSettingsChecked)
	{
		bSettingsChecked = true;
		const UContentionOrderSettings* Config = GetDefault<UContentionOrderSettings>();
		const UContentionCameraSettings* CameraConfig = GetDefault<UContentionCameraSettings>();
		const FString Problem = Config->Validate(CameraConfig);
		if (!Problem.IsEmpty())
		{
			UE_LOG(LogContention, Error, TEXT("Orders: [/Script/Contention.ContentionOrderSettings] in "
											  "Config/DefaultGame.ini is unusable (%s); no selection or orders."),
				*Problem);
		}
		else if (CameraConfig->BoundsHalfExtentMetres <= 0.f)
		{
			UE_LOG(LogContention, Error, TEXT("Orders: the camera's BoundsHalfExtentMetres (the playable area) must be "
											  "positive; no selection or orders."));
		}
		else
		{
			Settings = Config;
			BoundsHalfExtentMetres = CameraConfig->BoundsHalfExtentMetres;
		}
	}
	return Settings != nullptr;
}

void AContentionPlayerController::RunScheduled()
{
	const float Now = GetWorld()->GetTimeSeconds() - StartSeconds;
	bool bPictureThisFrame = false;
	while (!Schedule.IsEmpty() && Schedule[0].Seconds <= Now)
	{
		const FString Command = Schedule[0].Command;
		const bool bPicture = WritesPicture(Command);
		if (bPicture && bPictureThisFrame)
		{
			break; // the next frame
		}
		Schedule.RemoveAt(0);
		if (bPicture)
		{
			bPictureThisFrame = true;
			// The warm-up a still had: frames rendered since the level began (Lumen, virtual shadows and streaming settle over frames).
			UE_LOG(LogContention, Display, TEXT("-ContentionAt %.1f s: %s (capture after %llu frames of warm-up)"), Now, *Command,
				static_cast<unsigned long long>(GFrameCounter - GStartFrame));
		}
		else
		{
			UE_LOG(LogContention, Display, TEXT("-ContentionAt %.1f s: %s"), Now, *Command);
		}
		ConsoleCommand(Command);
	}
}

void AContentionPlayerController::BuildInput()
{
	const UContentionOrderSettings* Config = Settings; // validated (LoadSettings)
	Mapping = NewObject<UInputMappingContext>(this, TEXT("OrdersMapping"));
	SelectAction = MakeAction(this, TEXT("Select"));
	MoveAction = MakeAction(this, TEXT("Move"));
	StopAction = MakeAction(this, TEXT("Stop"));
	DismountAction = MakeAction(this, TEXT("Dismount"));
	FireAtWillAction = MakeAction(this, TEXT("FireAtWill"));
	ReturnFireAction = MakeAction(this, TEXT("ReturnFire"));
	HoldFireAction = MakeAction(this, TEXT("HoldFire"));
	FaceAction = MakeAction(this, TEXT("Face"));
	FallBackAction = MakeAction(this, TEXT("FallBack"));
	BreachAction = MakeAction(this, TEXT("Breach"));
	SmokeAction = MakeAction(this, TEXT("Smoke"));
	FireMissionAction = MakeAction(this, TEXT("FireMission"));
	ScreenAction = MakeAction(this, TEXT("Screen"));
	CarryAction = MakeAction(this, TEXT("Carry"));
	AddAction = MakeAction(this, TEXT("AddToSelection"));
	CancelAction = MakeAction(this, TEXT("Cancel"));
	ShowAllAction = MakeAction(this, TEXT("ShowAllMoveLines"));
	RestartAction = MakeAction(this, TEXT("Restart"));
	JumpToToastAction = MakeAction(this, TEXT("JumpToToast"));
	MapKeys(Mapping, SelectAction, Config->SelectKeys);
	MapKeys(Mapping, MoveAction, Config->MoveKeys);
	MapKeys(Mapping, StopAction, Config->StopKeys);
	MapKeys(Mapping, DismountAction, Config->DismountKeys);
	MapKeys(Mapping, FireAtWillAction, Config->FireAtWillKeys);
	MapKeys(Mapping, ReturnFireAction, Config->ReturnFireKeys);
	MapKeys(Mapping, HoldFireAction, Config->HoldFireKeys);
	MapKeys(Mapping, FaceAction, Config->FaceKeys);
	MapKeys(Mapping, FallBackAction, Config->FallBackKeys);
	MapKeys(Mapping, BreachAction, Config->BreachKeys);
	MapKeys(Mapping, SmokeAction, Config->SmokeKeys);
	MapKeys(Mapping, FireMissionAction, Config->FireMissionKeys);
	MapKeys(Mapping, ScreenAction, Config->ScreenKeys);
	MapKeys(Mapping, CarryAction, Config->CarryKeys);
	MapKeys(Mapping, AddAction, Config->AddToSelectionKeys);
	MapKeys(Mapping, CancelAction, Config->CancelKeys);
	MapKeys(Mapping, ShowAllAction, Config->ShowAllMoveLinesKeys);
	MapKeys(Mapping, RestartAction, Config->RestartKeys);
	MapKeys(Mapping, JumpToToastAction, Config->JumpToToastKeys);
}

void AContentionPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();
	if (!LoadSettings())
	{
		return; // invalid config (logged): bind no keys at all, so nothing is swallowed
	}
	UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(InputComponent);
	UEnhancedInputLocalPlayerSubsystem* Subsystem =
		ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer());
	if (!Input || !Subsystem)
	{
		UE_LOG(LogContention, Error, TEXT("Orders: Enhanced Input is not set up (Config/DefaultInput.ini); no "
										  "selection or orders."));
		return;
	}
	if (!Mapping)
	{
		BuildInput();
	}
	Subsystem->AddMappingContext(Mapping, 1);
	Input->BindAction(SelectAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnSelectPressed);
	Input->BindAction(SelectAction, ETriggerEvent::Completed, this, &AContentionPlayerController::OnSelectReleased);
	Input->BindAction(MoveAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnMove);
	Input->BindAction(MoveAction, ETriggerEvent::Completed, this, &AContentionPlayerController::OnMoveReleased);
	Input->BindAction(StopAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnStop);
	Input->BindAction(DismountAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnDismount);
	Input->BindAction(FireAtWillAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnFireAtWill);
	Input->BindAction(ReturnFireAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnReturnFire);
	Input->BindAction(HoldFireAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnHoldFire);
	Input->BindAction(FaceAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnFace);
	Input->BindAction(FallBackAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnFallBack);
	Input->BindAction(BreachAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnBreach);
	Input->BindAction(SmokeAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnSmoke);
	Input->BindAction(FireMissionAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnFireMission);
	Input->BindAction(ScreenAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnScreen);
	Input->BindAction(CarryAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnCarry);
	Input->BindAction(CancelAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnCancel);
	Input->BindAction(RestartAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnRestart);
	Input->BindAction(JumpToToastAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnJumpToToast);
}

AContentionHUD* AContentionPlayerController::GetContentionHud() const
{
	return Cast<AContentionHUD>(GetHUD());
}

bool AContentionPlayerController::IsShowAllHeld() const
{
	const UEnhancedPlayerInput* Input = Cast<UEnhancedPlayerInput>(PlayerInput);
	return bForceShowAll || (Input && ShowAllAction && Input->GetActionValue(ShowAllAction).Get<bool>());
}

FString AContentionPlayerController::GetCursorText() const
{
	switch (EngageHover)
	{
	case EEngageHover::Spotted:
		return TEXT("ENGAGE");
	case EEngageHover::Ghost:
		return TEXT("ENGAGE (last seen)");
	case EEngageHover::None:
		break;
	}
	if (bFireMissionArmed)
	{
		// indirect-fire.md 9: FIRE MISSION in range, OUT OF RANGE outside (a hint: the sim decides); nothing off the ground.
		return FireMissionCursorText;
	}
	if (bSmokeArmed)
	{
		// combat.md 6.8: SMOKE while a selected squad would accept at the cursor, else why not; nothing off the ground.
		return SmokeCursorText;
	}
	if (bBreachArmed)
	{
		// engineers.md 13: Breach over a breachable cell, No elsewhere; Shift (the add key) makes the pace fast.
		const bool bFast = IsAddHeld();
		return BreachHover.IsSet() ? FString(bFast ? TEXT("BREACH FAST") : TEXT("BREACH")) : FString(TEXT("NO"));
	}
	if (Selection.IsEmpty())
	{
		return FString();
	}
	if (bFaceArmed)
	{
		return TEXT("FACE");
	}
	if (!ArmedPace.IsSet())
	{
		return IsCarefulHeld() ? FString(TEXT("CAREFUL")) : FString(); // hud.md 6.3: beside the arrow when Ctrl is held
	}
	switch (ArmedPace.GetValue())
	{
	case ContentionHud::EPace::Fast:
		return TEXT("FAST");
	case ContentionHud::EPace::Careful:
		return TEXT("CAREFUL");
	case ContentionHud::EPace::Normal:
		break;
	}
	return FString();
}

void AContentionPlayerController::OnCancel(const FInputActionValue&)
{
	Cancel();
}

void AContentionPlayerController::Cancel()
{
	if (IsMatchOver())
	{
		if (!AreEndKeysLive())
		{
			return; // just ended: this Esc was meant for something else
		}
		// hud.md 9.3: once the match is over, Esc quits.
		UE_LOG(LogContention, Display, TEXT("Match over: quit"));
		UKismetSystemLibrary::QuitGame(this, this, EQuitPreference::Quit, false);
		return;
	}
	if (CancelMoveDrag())
	{
		return;
	}
	if (bSmokeArmed)
	{
		bSmokeArmed = false;
		UE_LOG(LogContention, Display, TEXT("Orders: smoke disarmed"));
		return;
	}
	if (bFireMissionArmed)
	{
		bFireMissionArmed = false;
		UE_LOG(LogContention, Display, TEXT("Orders: fire mission disarmed"));
		return;
	}
	if (bBreachArmed)
	{
		bBreachArmed = false;
		UE_LOG(LogContention, Display, TEXT("Orders: breach disarmed"));
		return;
	}
	if (bFaceArmed)
	{
		bFaceArmed = false;
		UE_LOG(LogContention, Display, TEXT("Orders: face disarmed"));
		return;
	}
	if (ArmedPace.IsSet())
	{
		ArmedPace.Reset();
		UE_LOG(LogContention, Display, TEXT("Orders: pace disarmed"));
		return;
	}
	SetSelection({});
}

void AContentionPlayerController::OnRestart(const FInputActionValue&)
{
	Restart();
}

void AContentionPlayerController::OnJumpToToast(const FInputActionValue&)
{
	JumpToNewestToast();
}

bool AContentionPlayerController::JumpToNewestToast()
{
	const AContentionHUD* Hud = GetContentionHud();
	const TOptional<FVector2f> Jump = Hud ? Hud->NewestToastJump() : TOptional<FVector2f>();
	if (!Jump || !GetSim())
	{
		return false;
	}
	LookAtSim(*Jump);
	return true;
}

void AContentionPlayerController::LookAtSim(FVector2f WhereMetres)
{
	if (AContentionCameraPawn* Camera = Cast<AContentionCameraPawn>(GetPawn()))
	{
		Camera->LookAt(WhereMetres, {});
	}
}

bool AContentionPlayerController::Restart()
{
	// hud.md 9.3: Enter restarts, only once the match is over (mid-match it would throw the battle away).
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Sim->IsMatchOver() || !AreEndKeysLive())
	{
		return false;
	}
	UE_LOG(LogContention, Display, TEXT("Match over: restart"));
	Sim->RestartBattle(*GetWorld());
	return true;
}

bool AContentionPlayerController::IsMatchOver() const
{
	const UContentionSimSubsystem* Sim = GetSim();
	return Sim && Sim->IsMatchOver();
}

bool AContentionPlayerController::AreEndKeysLive() const
{
	return Settings && MatchOverSince >= 0.f
		&& GetWorld()->GetRealTimeSeconds() - MatchOverSince >= Settings->EndOfMatchKeyDelaySeconds;
}

void AContentionPlayerController::CentreOnPoint(uint32 Point)
{
	const UContentionSimSubsystem* Sim = GetSim();
	AContentionCameraPawn* Camera = Cast<AContentionCameraPawn>(GetPawn());
	const simcore::VictoryConfig* Victory = Sim ? Sim->GetSim()->victory() : nullptr;
	if (Camera && Victory && Point < Victory->points.size())
	{
		const simcore::Vec2 C = Victory->points[Point].centre;
		Camera->LookAt(FVector2f(C.x, C.y), {});
	}
}

void AContentionPlayerController::ClickAt(FVector2D Pixel, bool bAdd)
{
	const AContentionHUD* Hud = GetContentionHud();
	if (!Hud || !HandleHudClick(Hud->HitTest(Pixel), bAdd))
	{
		if (bSmokeArmed)
		{
			OrderSmokeAt(Pixel); // the armed Smoke takes the click
			return;
		}
		if (bFireMissionArmed)
		{
			OrderFireMissionAt(Pixel); // the armed fire mission takes the click
			return;
		}
		if (bBreachArmed)
		{
			OrderBreachAt(Pixel, bAdd); // the armed Breach takes the click; Shift makes it fast
			return;
		}
		SelectAt(Pixel, Pixel, bAdd);
	}
}

bool AContentionPlayerController::HandleHudClick(const FContentionHudHit& Hit, bool bAdd)
{
	using EKind = FContentionHudHit::EKind;
	switch (Hit.Kind)
	{
	case EKind::None:
		return false;
	case EKind::Panel:
		return true;
	case EKind::PointChip:
		CentreOnPoint(Hit.Point); // hud.md 9.1
		return true;
	case EKind::Toast:
		if (Hit.Jump)
		{
			LookAtSim(*Hit.Jump); // hud.md 9.2: the point fixed when the toast was made
			UE_LOG(LogContention, Display, TEXT("Toast clicked: camera to (%.0f, %.0f)"), Hit.Jump->X, Hit.Jump->Y);
		}
		return true;
	case EKind::Button:
		PressButton(Hit.Button);
		return true;
	case EKind::Icon:
	case EKind::Card:
	{
		// hud.md 5.1: a click selects only that squad, Shift + click takes it out (an icon: toggles), a second click on
		// the same card soon after centres the camera on it.
		const uint32 Squad = Hit.Squads[0];
		const float Now = GetWorld()->GetRealTimeSeconds();
		const float DoubleClick = GetDefault<UContentionHudSettings>()->DoubleClickSeconds;
		if (!bAdd && LastCardSquad == static_cast<int32>(Squad) && Now - LastCardTime <= DoubleClick)
		{
			CentreOnSquad(Squad);
			LastCardSquad = INDEX_NONE;
			return true;
		}
		LastCardSquad = static_cast<int32>(Squad);
		LastCardTime = Now;
		const uint32 One[] = {Squad};
		if (bAdd && Hit.Kind == EKind::Card)
		{
			TArray<uint32> Rest = Selection;
			Rest.Remove(Squad);
			SetSelection(MoveTemp(Rest));
		}
		else
		{
			SetSelection(ContentionSelection::Combine(Selection, One, bAdd, true));
		}
		ArmedPace.Reset(); // a new selection disarms (hud.md 6.1)
		return true;
	}
	case EKind::SummaryLine:
		SetSelection(Hit.Squads);
		ArmedPace.Reset();
		return true;
	}
	return false;
}

void AContentionPlayerController::PressButton(ContentionHud::EOrderButton Button)
{
	if (IsMatchOver())
	{
		return; // hud.md 9.3: the order bar goes once the match is over
	}
	if (!ContentionHud::IsButtonAvailable(Button))
	{
		UE_LOG(LogContention, Display, TEXT("Orders: %s is not in the sim yet"), ContentionHud::ButtonLabel(Button));
		return;
	}
	if (Button != ContentionHud::EOrderButton::Smoke)
	{
		bSmokeArmed = false; // any other button press ends an armed Smoke (B pressed again toggles it below)
	}
	if (Button != ContentionHud::EOrderButton::FireMission)
	{
		bFireMissionArmed = false; // the same for a fire mission (T pressed again toggles it below)
	}
	switch (Button)
	{
	case ContentionHud::EOrderButton::Move:
		// A move needs a point: the button arms the pace for the next right click on ground (hud.md 6.1).
		bFaceArmed = false; // one armed order at a time (#123)
		bSmokeArmed = false;
		bFireMissionArmed = false;
		ArmedPace = ContentionHud::EPace::Normal;
		UE_LOG(LogContention, Display, TEXT("Orders: move armed"));
		break;
	case ContentionHud::EOrderButton::Fast:
		bFaceArmed = false;
		bSmokeArmed = false;
		bFireMissionArmed = false;
		ArmedPace = ContentionHud::EPace::Fast;
		UE_LOG(LogContention, Display, TEXT("Orders: fast move armed"));
		break;
	case ContentionHud::EOrderButton::Careful:
		bFaceArmed = false;
		bSmokeArmed = false;
		bFireMissionArmed = false;
		ArmedPace = ContentionHud::EPace::Careful;
		UE_LOG(LogContention, Display, TEXT("Orders: careful move armed"));
		break;
	case ContentionHud::EOrderButton::Stop:
		OrderStop();
		break;
	case ContentionHud::EOrderButton::FireAtWill:
		OrderSetFireMode(ContentionHud::EFireMode::FireAtWill);
		break;
	case ContentionHud::EOrderButton::ReturnFire:
		OrderSetFireMode(ContentionHud::EFireMode::ReturnFire);
		break;
	case ContentionHud::EOrderButton::HoldFire:
		OrderSetFireMode(ContentionHud::EFireMode::HoldFire);
		break;
	case ContentionHud::EOrderButton::Face:
		// A face needs a point: the button arms it for the next left click on ground (V faces the cursor at once).
		if (!Selection.IsEmpty())
		{
			bBreachArmed = false;
			bSmokeArmed = false;
			bFireMissionArmed = false;
			ArmedPace.Reset();
			bFaceArmed = true;
			UE_LOG(LogContention, Display, TEXT("Orders: face armed"));
		}
		break;
	case ContentionHud::EOrderButton::FallBack:
		OrderFallBack();
		break;
	case ContentionHud::EOrderButton::Smoke:
		ToggleSmoke();
		break;
	case ContentionHud::EOrderButton::FireMission:
		ToggleFireMission();
		break;
	case ContentionHud::EOrderButton::Screen:
		OrderScreen();
		break;
	case ContentionHud::EOrderButton::Carry:
		OrderCarry();
		break;
	default:
		break;
	}
}

void AContentionPlayerController::CentreOnSquad(uint32 Squad)
{
	const UContentionSimSubsystem* Sim = GetSim();
	AContentionCameraPawn* Camera = Cast<AContentionCameraPawn>(GetPawn());
	if (!Sim || !Camera || Squad >= Sim->GetSim()->squads().size())
	{
		return;
	}
	const uint32 Leader = Sim->GetSim()->squads()[Squad].leader;
	if (Leader != simcore::kNoSoldier)
	{
		const simcore::Vec2 P = Sim->GetSim()->soldierPosition(Leader);
		Camera->LookAt(FVector2f(P.x, P.y), {});
	}
}

TArray<ContentionSelection::FScreenMark> AContentionPlayerController::BuildOwnMarks() const
{
	TArray<ContentionSelection::FScreenMark> Marks;
	const UContentionSimSubsystem* Sim = GetSim();
	const AContentionBattleView* View = Sim ? Sim->GetBattleView() : nullptr;
	if (!View || !Settings)
	{
		return Marks;
	}
	const simcore::World& World = *Sim->GetSim();
	const auto& Squads = World.squads();
	for (uint32 Q = 0; Q < Squads.size(); ++Q)
	{
		if (static_cast<int32>(Squads[Q].owner) != Settings->LocalPlayer)
		{
			continue;
		}
		for (uint32 M : Squads[Q].members)
		{
			FVector Where;
			FVector2D Pixel;
			// Passengers are not drawn (transport.md 13): a click on the carrier picks the carrier.
			if (World.soldierAlive(M) && !World.soldierAboard(M) && View->GetSoldierLocation(M, Where)
				&& ProjectWorldLocationToScreen(Where + FVector(0, 0, Settings->PickHeightMetres * CmPerMetre), Pixel))
			{
				Marks.Add({Pixel, Q});
			}
		}
	}
	return Marks;
}

TArray<ContentionFog::FEnemyMark> AContentionPlayerController::BuildEnemyMarks() const
{
	TArray<ContentionFog::FEnemyMark> Marks;
	const UContentionSimSubsystem* Sim = GetSim();
	const AContentionBattleView* View = Sim ? Sim->GetBattleView() : nullptr;
	if (!View || !Settings)
	{
		return Marks;
	}
	const simcore::World& World = *Sim->GetSim();
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	const auto& Squads = World.squads();
	for (uint32 Q = 0; Q < Squads.size(); ++Q)
	{
		if (Squads[Q].owner == Local)
		{
			continue;
		}
		for (uint32 M : Squads[Q].members)
		{
			FVector Where;
			FVector2D Pixel;
			if (World.soldierAlive(M) && View->GetSoldierLocation(M, Where)
				&& ProjectWorldLocationToScreen(Where + FVector(0, 0, Settings->PickHeightMetres * CmPerMetre), Pixel))
			{
				Marks.Add({Pixel, Q, ContentionFog::IsShown(World, Sim->GetFog(), Local, M)});
			}
		}
	}
	return Marks;
}

int32 AContentionPlayerController::EnemyTargetAt(FVector2D Pixel, bool& bOutGhost) const
{
	bOutGhost = false;
	if (!Settings)
	{
		return INDEX_NONE;
	}
	const int32 Soldier = ContentionFog::PickEnemy(BuildEnemyMarks(), Pixel, Settings->ClickRadiusPixels);
	if (Soldier != INDEX_NONE)
	{
		return Soldier;
	}
	const AContentionHUD* Hud = GetContentionHud();
	if (!Hud)
	{
		return INDEX_NONE;
	}
	const int32 Icon = Hud->PickEnemyIcon(Pixel);
	if (Icon != INDEX_NONE)
	{
		return Icon;
	}
	const int32 Ghost = Hud->PickGhost(Pixel);
	bOutGhost = Ghost != INDEX_NONE;
	return Ghost;
}

void AContentionPlayerController::UpdateHoverAndCursor()
{
	// hud.md 6.3, first that applies: own soldier (select hand), then with a selection a spotted enemy or a ghost
	// (crosshair + ENGAGE), the ground, nothing traced (crossed out). Hidden enemies are not there at all (hud.md 8.1).
	HoverSquad = INDEX_NONE;
	MountHover = INDEX_NONE;
	BreachHover.Reset();
	SmokeHover.Reset();
	SmokeCursorText.Reset();
	FireMissionHover.Reset();
	FireMissionCursorText.Reset();
	EnterHover.Reset();
	EngageHover = EEngageHover::None;
	EMouseCursor::Type Cursor = EMouseCursor::Default;
	float X = 0.f;
	float Y = 0.f;
	if (Settings && GetSim() && GetPointerPixel(X, Y))
	{
		const FVector2D Pixel(X, Y);
		const AContentionHUD* Hud = GetContentionHud();
		const FContentionHudHit Hit = Hud ? Hud->HitTest(Pixel) : FContentionHudHit();
		if (Hit.Kind == FContentionHudHit::EKind::Icon || Hit.Kind == FContentionHudHit::EKind::Card)
		{
			HoverSquad = static_cast<int32>(Hit.Squads[0]);
			Cursor = EMouseCursor::Hand;
			if (Hit.Kind == FContentionHudHit::EKind::Icon && !GetSim()->IsMatchOver())
			{
				MountHover = CarrierTargetAt(Pixel); // the cursor shows its seats (transport.md 13)
			}
		}
		else if (Hit.Kind == FContentionHudHit::EKind::None && bSmokeArmed)
		{
			// An armed Smoke takes the left click wherever it lands: the preview follows the ground under the cursor.
			FVector Ground;
			if (PixelToGround(Pixel, Ground) && GetSim()->GetData())
			{
				const FVector2f M = ContentionCoords::ToSim(Ground);
				SmokeHover = M;
				SmokeCursorText = ContentionSmoke::CursorText(
					ContentionSmoke::CursorFor(*GetSim()->GetSim(), *GetSim()->GetData(), Selection, simcore::Vec2{M.X, M.Y}));
			}
			Cursor = SmokeHover.IsSet() ? EMouseCursor::Crosshairs : EMouseCursor::SlashedCircle;
		}
		else if (Hit.Kind == FContentionHudHit::EKind::None && bFireMissionArmed)
		{
			// An armed fire mission takes the left click wherever it lands: a reticle, white in range, red OUT OF RANGE.
			FVector Ground;
			if (PixelToGround(Pixel, Ground) && GetSim()->GetData())
			{
				const FVector2f M = ContentionCoords::ToSim(Ground);
				FireMissionHover = M;
				FireMissionCursorText = ContentionFireMission::CursorText(ContentionFireMission::CursorFor(
					*GetSim()->GetSim(), *GetSim()->GetData(), Selection, simcore::Vec2{M.X, M.Y}));
			}
			Cursor = FireMissionHover.IsSet() ? EMouseCursor::Crosshairs : EMouseCursor::SlashedCircle;
		}
		else if (Hit.Kind == FContentionHudHit::EKind::None && bBreachArmed)
		{
			// An armed Breach takes the left click wherever it lands: BREACH over a wall, hedge or building, else NO.
			simcore::CellXY Cell;
			if (PixelToBreachCell(Pixel, Cell))
			{
				BreachHover = ContentionBreach::AimHint(*GetSim()->GetSim(), Cell);
			}
			Cursor = BreachHover.IsSet() ? EMouseCursor::Crosshairs : EMouseCursor::SlashedCircle;
		}
		else if (Hit.Kind == FContentionHudHit::EKind::None)
		{
			const int32 Picked = ContentionSelection::PickSquad(BuildOwnMarks(), Pixel, Settings->ClickRadiusPixels);
			FVector Ground;
			bool bGhost = false;
			if (Picked != INDEX_NONE)
			{
				HoverSquad = Picked;
				Cursor = EMouseCursor::Hand;
				MountHover = GetSim()->IsMatchOver() ? INDEX_NONE : CarrierTargetAt(Pixel);
			}
			else if (!Selection.IsEmpty() && !GetSim()->IsMatchOver() && EnemyTargetAt(Pixel, bGhost) != INDEX_NONE)
			{
				EngageHover = bGhost ? EEngageHover::Ghost : EEngageHover::Spotted;
				Cursor = EMouseCursor::Crosshairs;
			}
			else if (!Selection.IsEmpty() && !GetSim()->IsMatchOver() && SelectedInfantryLiving() > 0)
			{
				// A building under the cursor with infantry selected: "N room" (buildings.md 13), none over a ruin.
				simcore::CellXY Cell;
				if (const TOptional<uint32> B = BuildingAtPixel(Pixel, Cell))
				{
					const simcore::World& World = *GetSim()->GetSim();
					const std::optional<simcore::PlayerId> InsideOwner = World.buildingOwner(*B);
					const int32 Own = InsideOwner && static_cast<int32>(*InsideOwner) == Settings->LocalPlayer
						? static_cast<int32>(World.buildingOccupants(*B))
						: 0; // enemy men inside are not shown (fog of war): the room counts only our own
					EnterHover = ContentionBuildingHud::EnterCursor(World.buildingState(*B), World.buildingCapacity(*B), Own,
						SelectedInfantryLiving(), World.buildingOnFire(*B)); // on fire: "ON FIRE" in red (building-fire.md 12)
				}
				if (EnterHover)
				{
					Cursor = EMouseCursor::CardinalCross;
				}
				else if (!PixelToGround(Pixel, Ground))
				{
					Cursor = EMouseCursor::SlashedCircle;
				}
			}
			else if (!Selection.IsEmpty() && !PixelToGround(Pixel, Ground))
			{
				Cursor = EMouseCursor::SlashedCircle; // nothing traced: a right click here gives no order
			}
		}
	}
	CurrentMouseCursor = Cursor;
}

UContentionSimSubsystem* AContentionPlayerController::GetSim() const
{
	UContentionSimSubsystem* Sim = GetWorld() ? GetWorld()->GetSubsystem<UContentionSimSubsystem>() : nullptr;
	return Sim && Sim->IsRunning() ? Sim : nullptr;
}

bool AContentionPlayerController::IsAddHeld() const
{
	const UEnhancedPlayerInput* Input = Cast<UEnhancedPlayerInput>(PlayerInput);
	return Input && AddAction && Input->GetActionValue(AddAction).Get<bool>();
}

bool AContentionPlayerController::IsSquadSelectable(uint32 Squad) const
{
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Squad >= Sim->GetSim()->squads().size())
	{
		return false;
	}
	const simcore::Squad& S = Sim->GetSim()->squads()[Squad];
	return static_cast<int32>(S.owner) == Settings->LocalPlayer && S.leader != simcore::kNoSoldier; // someone alive
}

void AContentionPlayerController::SetSelection(TArray<uint32> Squads)
{
	Squads.RemoveAll([this](uint32 Squad) { return !IsSquadSelectable(Squad); });
	if (Squads != Selection)
	{
		Selection = MoveTemp(Squads);
		ArmedPace.Reset(); // a new selection disarms the order bar (hud.md 6.1)
		bBreachArmed = false;
		bFaceArmed = false;
		bSmokeArmed = false;
		bFireMissionArmed = false;
		UE_LOG(LogContention, Display, TEXT("Selection: squads %s"), *SquadList(Selection));
	}
	if (const UContentionSimSubsystem* Sim = GetSim())
	{
		SelectionBattle = Sim->GetBattleSerial();
	}
}

void AContentionPlayerController::SelectSquads(TConstArrayView<uint32> Squads)
{
	SetSelection(ContentionSelection::Combine({}, Squads, false, false));
}

bool AContentionPlayerController::GetLastOrder(FVector& OutWhere, float& OutAgeSeconds) const
{
	if (LastOrderTime < 0.f)
	{
		return false;
	}
	OutWhere = LastOrderWhere;
	OutAgeSeconds = GetWorld()->GetTimeSeconds() - LastOrderTime;
	return true;
}

bool AContentionPlayerController::GetDragBox(FVector2D& OutA, FVector2D& OutB) const
{
	float X = 0.f;
	float Y = 0.f;
	if (!bPressed || !Settings || !GetMousePosition(X, Y))
	{
		return false;
	}
	OutA = PressPixel;
	OutB = FVector2D(X, Y);
	return FVector2D::Distance(OutA, OutB) > Settings->DragThresholdPixels;
}

void AContentionPlayerController::OnSelectPressed(const FInputActionValue&)
{
	float X = 0.f;
	float Y = 0.f;
	bPressed = Settings && GetMousePosition(X, Y);
	PressPixel = FVector2D(X, Y);
	bPressOnHud = false;
	const AContentionHUD* Hud = GetContentionHud();
	if (bPressed && Hud)
	{
		// The HUD acts on the press, and the release then selects nothing (no box starts on a card or button).
		bPressOnHud = HandleHudClick(Hud->HitTest(PressPixel), IsAddHeld());
		bPressed = !bPressOnHud;
	}
	if (bPressed && bSmokeArmed)
	{
		// The armed Smoke takes this click (combat.md 6.8), so the release selects nothing. A click on no ground leaves it armed.
		OrderSmokeAt(PressPixel);
		bPressed = false;
	}
	else if (bPressed && bFireMissionArmed)
	{
		// The armed fire mission takes this click (indirect-fire.md 9), so the release selects nothing.
		OrderFireMissionAt(PressPixel);
		bPressed = false;
	}
	else if (bPressed && bFaceArmed)
	{
		// The armed Face takes this click, so the release selects nothing. A click on no ground leaves it armed.
		OrderFaceAt(PressPixel);
		bPressed = false;
	}
	else if (bPressed && bBreachArmed)
	{
		// The armed Breach takes this click (engineers.md 13), so the release selects nothing.
		OrderBreachAt(PressPixel, IsAddHeld());
		bPressed = false;
	}
}

void AContentionPlayerController::OnSelectReleased(const FInputActionValue&)
{
	float X = 0.f;
	float Y = 0.f;
	const bool bHadPress = bPressed;
	bPressed = false;
	if (bHadPress && GetMousePosition(X, Y))
	{
		SelectAt(PressPixel, FVector2D(X, Y), IsAddHeld());
	}
}

void AContentionPlayerController::SelectAt(FVector2D From, FVector2D To, bool bAdd)
{
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Sim->GetBattleView() || !Settings)
	{
		return;
	}
	const TArray<ContentionSelection::FScreenMark> Marks = BuildOwnMarks();
	const bool bBox = FVector2D::Distance(From, To) > Settings->DragThresholdPixels;
	TArray<uint32> Picked;
	if (bBox)
	{
		Picked = ContentionSelection::SquadsInBox(Marks, From, To);
	}
	else if (const int32 Hit = ContentionSelection::PickSquad(Marks, To, Settings->ClickRadiusPixels);
			 Hit != INDEX_NONE)
	{
		Picked.Add(static_cast<uint32>(Hit));
	}
	SetSelection(ContentionSelection::Combine(Selection, Picked, bAdd, !bBox));
}

bool AContentionPlayerController::PixelToGround(FVector2D Pixel, FVector& OutWorld) const
{
	// Input picking: turns the cursor into the point the player means. Nothing in the sim reads this trace; the point
	// enters the sim only as the target of a Command (rule 3).
	FVector Origin;
	FVector Direction;
	if (!DeprojectScreenPositionToWorld(Pixel.X, Pixel.Y, Origin, Direction))
	{
		return false;
	}
	FCollisionQueryParams Params(TEXT("ContentionOrderGround"), false, GetPawn());
	if (const UContentionSimSubsystem* Sim = GetSim())
	{
		if (const AContentionBattleView* View = Sim->GetBattleView())
		{
			Params.AddIgnoredActor(View); // soldiers and vehicles are not ground
		}
	}
	FHitResult Hit;
	if (!GetWorld()->LineTraceSingleByChannel(Hit, Origin, Origin + Direction * 1.0e7, ECC_Visibility, Params))
	{
		return false;
	}
	OutWorld = Hit.ImpactPoint;
	return true;
}

void AContentionPlayerController::OnMove(const FInputActionValue&)
{
	if (bSmokeArmed)
	{
		bSmokeArmed = false; // combat.md 6.8: a right click cancels the armed Smoke; it is not a move order
		UE_LOG(LogContention, Display, TEXT("Orders: smoke disarmed"));
		return;
	}
	if (bFireMissionArmed)
	{
		bFireMissionArmed = false; // indirect-fire.md 9: a right click cancels the armed fire mission
		UE_LOG(LogContention, Display, TEXT("Orders: fire mission disarmed"));
		return;
	}
	// The order goes out on release (#911): a click is OrderMoveAt as before, a drag adds the final heading.
	float X = 0.f;
	float Y = 0.f;
	if (GetPointerPixel(X, Y))
	{
		BeginMoveDrag(FVector2D(X, Y));
	}
}

void AContentionPlayerController::OnMoveReleased(const FInputActionValue&)
{
	float X = 0.f;
	float Y = 0.f;
	if (bMoveDown)
	{
		// No pointer (the window lost it): release where it last was, so the order is not dropped.
		const FVector2D At = GetPointerPixel(X, Y) ? FVector2D(X, Y) : MoveLastPixel;
		EndMoveDrag(At, IsCarefulHeld(), IsAddHeld());
	}
}

bool AContentionPlayerController::IsCarefulHeld() const
{
	if (!Settings)
	{
		return false;
	}
	for (const FKey& Key : Settings->CarefulKeys)
	{
		if (IsInputKeyDown(Key))
		{
			return true;
		}
	}
	return false;
}

void AContentionPlayerController::OrderMoveAt(FVector2D Pixel, bool bCareful, bool bAdd)
{
	const AContentionHUD* Hud = GetContentionHud();
	if (Hud && Hud->HitTest(Pixel).Kind != FContentionHudHit::EKind::None)
	{
		return; // a right click on the panel or bar is not a point on the ground
	}
	if (Selection.IsEmpty())
	{
		return;
	}
	// Only a plain click on ground can be the first of a double click (set below, once it has gone out).
	const float PreviousGroundClick = LastGroundClickTime;
	LastGroundClickTime = -1.f;
	// An enemy the player can see (or its icon, or where it was last seen): Engage it (hud.md 6.3). An unspotted enemy
	// is not there for the cursor: the click falls through to a move.
	bool bGhost = false;
	const int32 Enemy = EnemyTargetAt(Pixel, bGhost);
	if (Enemy != INDEX_NONE)
	{
		ArmedPace.Reset();
		OrderEngage(static_cast<uint32>(Enemy));
		return;
	}
	// An own carrier with riders selected: they mount it (transport.md 13).
	if (const int32 Carrier = CarrierTargetAt(Pixel); Carrier != INDEX_NONE)
	{
		ArmedPace.Reset();
		OrderMount(static_cast<uint32>(Carrier));
		return;
	}
	// A standing building with infantry selected: they go in (buildings.md 13). The sim refuses what does not fit.
	simcore::CellXY BuildingCell;
	if (BuildingAtPixel(Pixel, BuildingCell) && SelectedInfantryLiving() > 0)
	{
		const simcore::Vec2 Centre = simcore::GameplayGrid::cellCentre(static_cast<uint32>(BuildingCell.x), static_cast<uint32>(BuildingCell.y));
		GarrisonClick(FVector2f(static_cast<float>(Centre.x), static_cast<float>(Centre.y)), bCareful);
		return;
	}
	FVector Ground;
	if (!PixelToGround(Pixel, Ground))
	{
		LastGroundClickTime = PreviousGroundClick; // a click that hit nothing neither starts nor ends a double click
		return;
	}
	// The second click of a double click (orders.md 2): the first has already gone out as a normal move; this one
	// replaces it at fast pace. An armed pace is spent by this click (hud.md 6.1).
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim)
	{
		return;
	}
	const float Now = GetWorld()->GetRealTimeSeconds();
	const bool bArmed = ArmedPace.IsSet();
	const bool bSecond = IsSecondGroundClick(PreviousGroundClick);
	const ContentionHud::EPace Pace = GroundMovePace(false, bCareful, bAdd, PreviousGroundClick);
	ArmedPace.Reset();
	if (OrderMove(ContentionCoords::ToSim(Ground), Pace))
	{
		LastOrderWhere = Ground; // flash only for an order that was actually given
		LastOrderTime = GetWorld()->GetTimeSeconds();
		if (Pace == ContentionHud::EPace::Normal && !bArmed && !bAdd && !bSecond)
		{
			LastGroundClickTime = Now;
			LastGroundClickBattle = Sim->GetBattleSerial();
		}
	}
}

bool AContentionPlayerController::IsSecondGroundClick(float PreviousGroundClick) const
{
	const UContentionSimSubsystem* Sim = GetSim();
	return Sim && PreviousGroundClick >= 0.f && LastGroundClickBattle == Sim->GetBattleSerial()
		&& GetWorld()->GetRealTimeSeconds() - PreviousGroundClick <= GetDefault<UContentionHudSettings>()->DoubleClickSeconds;
}

ContentionHud::EPace AContentionPlayerController::GroundMovePace(bool bDrag, bool bCareful, bool bAdd, float PreviousGroundClick) const
{
	// A drag is never the second click of a double click (EndMoveDrag).
	return ContentionHud::GroundClickPace(ArmedPace, bCareful, bAdd, !bDrag && IsSecondGroundClick(PreviousGroundClick));
}

TOptional<uint32> AContentionPlayerController::BuildingAtPixel(FVector2D Pixel, simcore::CellXY& OutCell) const
{
	const UContentionSimSubsystem* Sim = GetSim();
	// PixelToBreachCell stops at the first wall, hedge or standing building the ray passes under; a ruin is none of them.
	if (!Sim || !PixelToBreachCell(Pixel, OutCell))
	{
		return {};
	}
	const simcore::World& World = *Sim->GetSim();
	const std::optional<std::uint32_t> B = World.buildingAt(OutCell);
	if (!B || World.buildingState(*B) >= ContentionBuildingHud::RuinState)
	{
		return {};
	}
	return *B;
}

int32 AContentionPlayerController::SelectedInfantryLiving() const
{
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim)
	{
		return 0;
	}
	int32 Living = 0;
	for (uint32 Q : Selection)
	{
		if (!IsRider(Q))
		{
			continue;
		}
		for (uint32 M : Sim->GetSim()->squads()[Q].members)
		{
			Living += Sim->GetSim()->soldierAlive(M) ? 1 : 0;
		}
	}
	return Living;
}

bool AContentionPlayerController::GetPointerPixel(float& OutX, float& OutY) const
{
	if (VirtualPointer)
	{
		OutX = static_cast<float>(VirtualPointer->X);
		OutY = static_cast<float>(VirtualPointer->Y);
		return true;
	}
	return GetMousePosition(OutX, OutY);
}

void AContentionPlayerController::ArmFace()
{
	PressButton(ContentionHud::EOrderButton::Face);
}

bool AContentionPlayerController::SetVirtualPointerAtGround(FVector2f Metres)
{
	const UContentionSimSubsystem* Sim = GetSim();
	const AContentionBattleView* View = Sim ? Sim->GetBattleView() : nullptr;
	int32 W = 0;
	int32 H = 0;
	FVector2D Pixel;
	if (!View || !FMath::IsFinite(Metres.X) || !FMath::IsFinite(Metres.Y)
		|| !ProjectWorldLocationToScreen(ContentionCoords::ToWorld(Metres, View->GroundAt(Metres)), Pixel, false))
	{
		return false;
	}
	GetViewportSize(W, H);
	if (Pixel.X < 0.0 || Pixel.Y < 0.0 || Pixel.X >= W || Pixel.Y >= H)
	{
		return false;
	}
	SetVirtualPointer(Pixel);
	return true;
}

bool AContentionPlayerController::GetPointerGround(FVector2f& OutMetres) const
{
	float X = 0.f;
	float Y = 0.f;
	FVector Ground;
	if (!GetPointerPixel(X, Y) || !PixelToGround(FVector2D(X, Y), Ground))
	{
		return false;
	}
	OutMetres = ContentionCoords::ToSim(Ground);
	return true;
}

bool AContentionPlayerController::OrderGarrison(FVector2f TargetMetres, ContentionHud::EPace Pace)
{
	SetSelection(Selection);
	return SendGarrison(Selection, TargetMetres, Pace);
}

bool AContentionPlayerController::SendGarrison(const TArray<uint32>& Squads, FVector2f TargetMetres, ContentionHud::EPace Pace)
{
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Sim->IsMatchOver() || !FMath::IsFinite(TargetMetres.X) || !FMath::IsFinite(TargetMetres.Y)
		|| FMath::Abs(TargetMetres.X) > BoundsHalfExtentMetres || FMath::Abs(TargetMetres.Y) > BoundsHalfExtentMetres)
	{
		return false;
	}
	const simcore::CellXY Cell = simcore::cellOf(simcore::Vec2{TargetMetres.X, TargetMetres.Y});
	const std::optional<std::uint32_t> Building = Sim->GetSim()->buildingAt(Cell);
	if (!Building || Sim->GetSim()->buildingState(*Building) >= ContentionBuildingHud::RuinState)
	{
		return false; // no building there, or a ruin: ground, the sim would refuse it too
	}
	const TArray<uint32> Infantry = Squads.FilterByPredicate([this](uint32 Q) { return IsRider(Q); });
	TArray<uint32> Sent;
	simcore::Tick RunsOn = 0;
	const simcore::Vec2 Centre = simcore::GameplayGrid::cellCentre(static_cast<uint32>(Cell.x), static_cast<uint32>(Cell.y));
	for (uint32 Q : Infantry)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		Cmd.type = simcore::CommandType::Garrison;
		Cmd.squad = Q;
		Cmd.target = Centre;
		Cmd.pace = Pace == ContentionHud::EPace::Fast ? simcore::MovePace::Fast
			: Pace == ContentionHud::EPace::Careful   ? simcore::MovePace::Careful
													  : simcore::MovePace::Normal;
		if (const simcore::Tick On = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks); On != 0) // 0: the sim took none
		{
			RunsOn = On;
			Sent.Add(Q);
		}
	}
	if (Sent.IsEmpty())
	{
		return false;
	}
	UE_LOG(LogContention, Display, TEXT("Orders: squads %s garrison the building at cell (%d, %d) at %s pace on tick %u"),
		*SquadList(Sent), Cell.x, Cell.y, Pace == ContentionHud::EPace::Fast ? TEXT("fast") : Pace == ContentionHud::EPace::Careful ? TEXT("careful") : TEXT("normal"), RunsOn);
	return true;
}

void AContentionPlayerController::GarrisonClick(FVector2f TargetMetres, bool bCareful)
{
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim)
	{
		return;
	}
	const float Now = GetWorld()->GetRealTimeSeconds();
	const float DoubleClick = GetDefault<UContentionHudSettings>()->DoubleClickSeconds;
	const simcore::CellXY Cell = simcore::cellOf(simcore::Vec2{TargetMetres.X, TargetMetres.Y});
	const std::optional<std::uint32_t> Building = Sim->GetSim()->buildingAt(Cell);
	bool bSecond = false;
	if (PendingGarrison && Building && PendingGarrison->Battle == Sim->GetBattleSerial() && Now - PendingGarrison->Time <= DoubleClick)
	{
		const simcore::CellXY Held = simcore::cellOf(simcore::Vec2{PendingGarrison->Target.X, PendingGarrison->Target.Y});
		bSecond = Sim->GetSim()->buildingAt(Held) == Building; // the same building, wherever on it the click fell
	}
	const TOptional<ContentionHud::EPace> Pace = ContentionBuildingHud::GarrisonClickPace(ArmedPace, bCareful, bSecond);
	ArmedPace.Reset();
	if (Pace)
	{
		PendingGarrison.Reset(); // the held click is replaced, not sent twice
		OrderGarrison(TargetMetres, *Pace);
		return;
	}
	FlushGarrison(false); // another building, or one too long ago: that click goes out at normal pace first
	FPendingGarrison Held;
	Held.Target = TargetMetres;
	Held.Squads = Selection.FilterByPredicate([this](uint32 Q) { return IsRider(Q); });
	Held.Time = Now;
	Held.Battle = Sim->GetBattleSerial();
	PendingGarrison = MoveTemp(Held);
}

void AContentionPlayerController::FlushGarrison(bool bOnlyIfDue)
{
	if (!PendingGarrison)
	{
		return;
	}
	const UContentionSimSubsystem* Sim = GetSim();
	if (bOnlyIfDue && Sim && GetWorld()->GetRealTimeSeconds() - PendingGarrison->Time <= GetDefault<UContentionHudSettings>()->DoubleClickSeconds)
	{
		return;
	}
	const FPendingGarrison Held = *PendingGarrison;
	PendingGarrison.Reset();
	if (Sim && Held.Battle == Sim->GetBattleSerial())
	{
		SendGarrison(Held.Squads, Held.Target, ContentionHud::EPace::Normal);
	}
}

bool AContentionPlayerController::OrderMove(FVector2f TargetMetres, ContentionHud::EPace Pace, TOptional<FVector2f> DragTo)
{
	FlushGarrison(false); // a held first right click on a building goes out first: this order is the later one
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Sim->IsMatchOver())
	{
		return false; // no orders once the match is over (hud.md 9.3)
	}
	// Only finite points inside the playable area (the camera's bounds) become orders: a console typo ("nan") or a
	// trace that hit something far off the map must not reach the sim.
	if (!FMath::IsFinite(TargetMetres.X) || !FMath::IsFinite(TargetMetres.Y)
		|| FMath::Abs(TargetMetres.X) > BoundsHalfExtentMetres || FMath::Abs(TargetMetres.Y) > BoundsHalfExtentMetres)
	{
		UE_LOG(LogContention, Warning, TEXT("Orders: (%.1f, %.1f) m is outside the map (+-%.0f m); no order"),
			TargetMetres.X, TargetMetres.Y, BoundsHalfExtentMetres);
		return false;
	}
	SetSelection(Selection); // drop squads that died since they were selected
	if (Selection.IsEmpty())
	{
		return false;
	}
	const simcore::World& World = *Sim->GetSim();
	TArray<FVector2f> Centres;
	for (uint32 Q : Selection)
	{
		FVector2f Sum = FVector2f::ZeroVector;
		int32 N = 0;
		for (uint32 M : World.squads()[Q].members)
		{
			if (World.soldierAlive(M))
			{
				const simcore::Vec2 P = World.soldierPosition(M);
				Sum += FVector2f(P.x, P.y);
				++N;
			}
		}
		Centres.Add(N > 0 ? Sum / static_cast<float>(N) : Sum); // N > 0: IsSquadSelectable checked a leader is alive
	}
	// A drag past the click length: the heading, and for several squads the line they spread along (#911).
	const bool bDrag = DragTo.IsSet() && FMath::IsFinite(DragTo->X) && FMath::IsFinite(DragTo->Y)
		&& FMath::Abs(DragTo->X) <= BoundsHalfExtentMetres && FMath::Abs(DragTo->Y) <= BoundsHalfExtentMetres
		&& ContentionSelection::DragIsOrder(TargetMetres, *DragTo, ContentionSelection::MinDragMetres);
	const TArray<FVector2f> Targets = bDrag && Centres.Num() > 1
		? ContentionSelection::LineTargets(Centres, TargetMetres, *DragTo)
		: ContentionSelection::GroupMoveTargets(Centres, TargetMetres, Settings->GroupRadiusMetres);
	const FVector2f Facing = bDrag ? ContentionSelection::DragFacing(Centres, TargetMetres, *DragTo) : FVector2f::ZeroVector;
	simcore::Tick RunsOn = 0;
	for (int32 I = 0; I < Selection.Num(); ++I)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		Cmd.type = simcore::CommandType::Move;
		Cmd.squad = Selection[I];
		Cmd.target = {Targets[I].X, Targets[I].Y};
		Cmd.formation = simcore::Formation::Auto;
		Cmd.pace = ContentionHud::ToSim(Pace);
		Cmd.finalHeading = {Facing.X, Facing.Y}; // (0, 0) = none
		RunsOn = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks);
	}
	UE_LOG(LogContention, Display, TEXT("Orders: move squads %s to (%.1f, %.1f) m%s at %s pace on tick %u"),
		*SquadList(Selection), TargetMetres.X, TargetMetres.Y,
		bDrag ? *FString::Printf(TEXT(" facing (%.2f, %.2f)"), Facing.X, Facing.Y) : TEXT(""),
		Pace == ContentionHud::EPace::Fast ? TEXT("fast") : Pace == ContentionHud::EPace::Careful ? TEXT("careful") : TEXT("normal"),
		RunsOn);
	return true;
}

bool AContentionPlayerController::OrderEngage(uint32 EnemySquad)
{
	FlushGarrison(false); // a held first right click on a building goes out first: this order is the later one
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Sim->IsMatchOver() || EnemySquad >= Sim->GetSim()->squads().size()
		|| static_cast<int32>(Sim->GetSim()->squads()[EnemySquad].owner) == Settings->LocalPlayer)
	{
		return false;
	}
	SetSelection(Selection);
	if (Selection.IsEmpty())
	{
		return false;
	}
	simcore::Tick RunsOn = 0;
	for (uint32 Q : Selection)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		Cmd.type = simcore::CommandType::Engage;
		Cmd.squad = Q;
		Cmd.targetSquad = EnemySquad;
		RunsOn = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks);
	}
	UE_LOG(LogContention, Display, TEXT("Orders: squads %s engage squad %u on tick %u"), *SquadList(Selection), EnemySquad,
		RunsOn);
	return true;
}

void AContentionPlayerController::OnFace(const FInputActionValue&)
{
	float X = 0.f;
	float Y = 0.f;
	if (!GetPointerPixel(X, Y))
	{
		return;
	}
	const AContentionHUD* Hud = GetContentionHud();
	if (Hud && Hud->HitTest(FVector2D(X, Y)).Kind != FContentionHudHit::EKind::None)
	{
		return; // the cursor is on the panel or bar: no ground under it
	}
	OrderFaceAt(FVector2D(X, Y));
}

void AContentionPlayerController::OnFallBack(const FInputActionValue&)
{
	OrderFallBack();
}

bool AContentionPlayerController::OrderFaceAt(FVector2D Pixel)
{
	FVector Ground;
	if (!PixelToGround(Pixel, Ground))
	{
		return false;
	}
	return OrderFace(ContentionCoords::ToSim(Ground));
}

bool AContentionPlayerController::OrderFace(FVector2f TargetMetres)
{
	FlushGarrison(false); // a held first right click on a building goes out first: this order is the later one
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Sim->IsMatchOver())
	{
		return false;
	}
	if (!FMath::IsFinite(TargetMetres.X) || !FMath::IsFinite(TargetMetres.Y)
		|| FMath::Abs(TargetMetres.X) > BoundsHalfExtentMetres || FMath::Abs(TargetMetres.Y) > BoundsHalfExtentMetres)
	{
		UE_LOG(LogContention, Warning, TEXT("Orders: (%.1f, %.1f) m is outside the map (+-%.0f m); no face order"),
			TargetMetres.X, TargetMetres.Y, BoundsHalfExtentMetres);
		return false;
	}
	SetSelection(Selection);
	if (Selection.IsEmpty())
	{
		return false;
	}
	simcore::Tick RunsOn = 0;
	for (uint32 Q : Selection)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		Cmd.type = simcore::CommandType::Face;
		Cmd.squad = Q;
		Cmd.target = {TargetMetres.X, TargetMetres.Y};
		RunsOn = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks);
	}
	bFaceArmed = false;
	UE_LOG(LogContention, Display, TEXT("Orders: squads %s face (%.1f, %.1f) m on tick %u"), *SquadList(Selection),
		TargetMetres.X, TargetMetres.Y, RunsOn);
	return true;
}

bool AContentionPlayerController::OrderFallBack()
{
	FlushGarrison(false); // a held first right click on a building goes out first: this order is the later one
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Sim->IsMatchOver())
	{
		return false;
	}
	SetSelection(Selection);
	if (Selection.IsEmpty())
	{
		return false;
	}
	simcore::Tick RunsOn = 0;
	for (uint32 Q : Selection)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		Cmd.type = simcore::CommandType::FallBack;
		Cmd.squad = Q;
		RunsOn = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks);
	}
	bFaceArmed = false;
	bBreachArmed = false;
	ArmedPace.Reset();
	UE_LOG(LogContention, Display, TEXT("Orders: squads %s fall back on tick %u"), *SquadList(Selection), RunsOn);
	return true;
}

void AContentionPlayerController::OnStop(const FInputActionValue&)
{
	OrderStop();
}

void AContentionPlayerController::OnFireAtWill(const FInputActionValue&)
{
	OrderSetFireMode(ContentionHud::EFireMode::FireAtWill);
}

void AContentionPlayerController::OnReturnFire(const FInputActionValue&)
{
	OrderSetFireMode(ContentionHud::EFireMode::ReturnFire);
}

void AContentionPlayerController::OnHoldFire(const FInputActionValue&)
{
	OrderSetFireMode(ContentionHud::EFireMode::HoldFire);
}

bool AContentionPlayerController::OrderSetFireMode(ContentionHud::EFireMode Mode)
{
	FlushGarrison(false); // a held first right click on a building goes out first: this order is the later one
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Sim->IsMatchOver())
	{
		return false;
	}
	SetSelection(Selection);
	if (Selection.IsEmpty())
	{
		return false;
	}
	simcore::Tick RunsOn = 0;
	for (uint32 Q : Selection)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		Cmd.type = simcore::CommandType::SetFireMode;
		Cmd.squad = Q;
		Cmd.fireMode = ContentionHud::ToSim(Mode);
		RunsOn = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks);
	}
	UE_LOG(LogContention, Display, TEXT("Orders: squads %s fire mode %s on tick %u"), *SquadList(Selection),
		ContentionHud::FireModeWord(Mode), RunsOn);
	return true;
}

void AContentionPlayerController::OnScreen(const FInputActionValue&)
{
	OrderScreen();
}

bool AContentionPlayerController::OrderScreen(TOptional<bool> On)
{
	FlushGarrison(false); // a held first right click on a building goes out first: this order is the later one
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Sim->IsMatchOver())
	{
		return false;
	}
	SetSelection(Selection);
	const simcore::World& World = *Sim->GetSim();
	TArray<ContentionDrillHud::FScreenSquad> Squads;
	for (const uint32 Q : Selection)
	{
		const simcore::Squad& S = World.squads()[Q];
		Squads.Add({S.smokeSource == simcore::SmokeSource::Grenade && S.smokeCharges > 0, World.squadScreenMoves(Q)});
	}
	const ContentionDrillHud::FScreenButton Button = ContentionDrillHud::ScreenButtonFor(Squads);
	if (!Button.bShown)
	{
		return false; // the same rule as the button: nothing to screen with
	}
	const bool bOn = On.IsSet() ? *On : ContentionDrillHud::ScreenPressValue(Button);
	simcore::Tick RunsOn = 0;
	for (const uint32 Q : Selection)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		Cmd.type = simcore::CommandType::SetScreen;
		Cmd.squad = Q;
		Cmd.on = bOn;
		const simcore::Tick Tick = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks);
		RunsOn = Tick != 0 ? Tick : RunsOn;
	}
	if (RunsOn == 0)
	{
		UE_LOG(LogContention, Warning, TEXT("Orders: smoke on the move for squads %s was not queued"), *SquadList(Selection));
		return false;
	}
	UE_LOG(LogContention, Display, TEXT("Orders: squads %s smoke on the move %s on tick %u"), *SquadList(Selection),
		bOn ? TEXT("on") : TEXT("off"), RunsOn);
	return true;
}

void AContentionPlayerController::OnCarry(const FInputActionValue&)
{
	OrderCarry();
}

bool AContentionPlayerController::OrderCarry(TOptional<bool> On)
{
	FlushGarrison(false); // a held first right click on a building goes out first: this order is the later one
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Sim->IsMatchOver())
	{
		return false;
	}
	SetSelection(Selection);
	const simcore::World& World = *Sim->GetSim();
	// The same squads and the same rule as the CARRY button (ContentionCrossingHud::CarrySquadFor, CarryButtonFor).
	TArray<ContentionCrossingHud::FCarrySquad> Squads;
	TArray<uint32> Concerned;
	for (const uint32 Q : Selection)
	{
		Squads.Add(ContentionCrossingHud::CarrySquadFor(World, Q));
		if (Squads.Last().Concerned())
		{
			Concerned.Add(Q);
		}
	}
	const ContentionCrossingHud::FCarryButton Button = ContentionCrossingHud::CarryButtonFor(Squads);
	if (!Button.bShown)
	{
		return false; // nobody to carry
	}
	const bool bOn = On.IsSet() ? *On : ContentionCrossingHud::CarryPressValue(Button);
	simcore::Tick RunsOn = 0;
	for (const uint32 Q : Concerned)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		Cmd.type = simcore::CommandType::SetCarry;
		Cmd.squad = Q;
		Cmd.on = bOn;
		const simcore::Tick Tick = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks);
		RunsOn = Tick != 0 ? Tick : RunsOn;
	}
	if (RunsOn == 0)
	{
		UE_LOG(LogContention, Warning, TEXT("Orders: carry for squads %s was not queued"), *SquadList(Concerned));
		return false;
	}
	UE_LOG(LogContention, Display, TEXT("Orders: squads %s carry the wounded %s on tick %u"), *SquadList(Concerned),
		bOn ? TEXT("on") : TEXT("off"), RunsOn);
	return true;
}

bool AContentionPlayerController::IsRider(uint32 Squad) const
{
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || Squad >= Sim->GetSim()->squads().size())
	{
		return false;
	}
	const simcore::World& World = *Sim->GetSim();
	const simcore::Squad& S = World.squads()[Squad];
	return !S.members.empty() && !World.soldierIsVehicle(S.members[0]);
}

int32 AContentionPlayerController::CarrierTargetAt(FVector2D Pixel) const
{
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || !Selection.ContainsByPredicate([this](uint32 Q) { return IsRider(Q); }))
	{
		return INDEX_NONE;
	}
	// The carrier's own body (its one soldier), else its icon: own squads only, so an enemy carrier never mounts.
	int32 Picked = ContentionSelection::PickSquad(BuildOwnMarks(), Pixel, Settings->ClickRadiusPixels);
	if (Picked == INDEX_NONE)
	{
		const AContentionHUD* Hud = GetContentionHud();
		const FContentionHudHit Hit = Hud ? Hud->HitTest(Pixel) : FContentionHudHit();
		if (Hit.Kind == FContentionHudHit::EKind::Icon)
		{
			for (uint32 Q : Hit.Squads) // the carrier among the squads under the icon, if any
			{
				if (Sim->GetSim()->carrierSeats(Q) > 0)
				{
					Picked = static_cast<int32>(Q);
					break;
				}
			}
		}
	}
	return Picked != INDEX_NONE && Sim->GetSim()->carrierSeats(static_cast<uint32>(Picked)) > 0 ? Picked : INDEX_NONE;
}

int32 AContentionPlayerController::SelectedRidersLiving(uint32 Carrier) const
{
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim)
	{
		return 0;
	}
	const simcore::World& World = *Sim->GetSim();
	int32 Living = 0;
	for (uint32 Q : Selection)
	{
		const simcore::SquadMount Mount = World.squadMount(Q);
		if (!IsRider(Q) || (Mount.carrier == Carrier && Mount.state != simcore::MountState::Dismounting))
		{
			continue; // already on its way in (or in): it holds no new seats
		}
		for (uint32 M : World.squads()[Q].members)
		{
			Living += World.soldierAlive(M) ? 1 : 0;
		}
	}
	return Living;
}

bool AContentionPlayerController::OrderMount(uint32 Carrier)
{
	FlushGarrison(false); // a held first right click on a building goes out first: this order is the later one
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Sim->IsMatchOver() || Carrier >= Sim->GetSim()->squads().size()
		|| static_cast<int32>(Sim->GetSim()->squads()[Carrier].owner) != Settings->LocalPlayer
		|| Sim->GetSim()->carrierSeats(Carrier) == 0)
	{
		return false;
	}
	SetSelection(Selection);
	TArray<uint32> Riders = Selection.FilterByPredicate([this](uint32 Q) { return IsRider(Q); });
	if (Riders.IsEmpty())
	{
		return false;
	}
	// Vehicles in the selection get nothing from this click. Pace: normal (Mount has no fast or careful input yet).
	// Seats are not checked here: several squads may share a carrier, and the sim refuses a squad that could never fit
	// (OrderDropped) and admits men at the ramp while there is room (transport.md 4.1, 5.2). The cursor's FULL is the
	// player's warning.
	TArray<uint32> Sent;
	simcore::Tick RunsOn = 0;
	for (uint32 Q : Riders)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		Cmd.type = simcore::CommandType::Mount;
		Cmd.squad = Q;
		Cmd.targetSquad = Carrier;
		if (const simcore::Tick On = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks); On != 0)
		{
			RunsOn = On;
			Sent.Add(Q);
		}
	}
	if (Sent.IsEmpty())
	{
		return false;
	}
	UE_LOG(LogContention, Display, TEXT("Orders: squads %s sent to mount carrier %u on tick %u"), *SquadList(Sent),
		Carrier, RunsOn);
	return true;
}

void AContentionPlayerController::OnDismount(const FInputActionValue&)
{
	OrderDismount();
}

void AContentionPlayerController::OrderDismount()
{
	FlushGarrison(false); // a held first right click on a building goes out first: this order is the later one
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Sim->IsMatchOver())
	{
		return;
	}
	SetSelection(Selection);
	const simcore::World& World = *Sim->GetSim();
	// A carrier with riders on their way or aboard, or a squad with a mount state: anything else would only be dropped.
	TArray<uint32> Out = Selection.FilterByPredicate([&World](uint32 Q) {
		if (World.squadMount(Q).state != simcore::MountState::None)
		{
			return true;
		}
		if (World.carrierSeats(Q) == 0)
		{
			return false;
		}
		for (uint32 R = 0; R < World.squads().size(); ++R)
		{
			const simcore::SquadMount Mount = World.squadMount(R);
			if (Mount.carrier == Q && Mount.state != simcore::MountState::None)
			{
				return true;
			}
		}
		return false;
	});
	if (Out.IsEmpty())
	{
		return;
	}
	simcore::Tick RunsOn = 0;
	for (uint32 Q : Out)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		Cmd.type = simcore::CommandType::Dismount;
		Cmd.squad = Q;
		RunsOn = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks);
	}
	UE_LOG(LogContention, Display, TEXT("Orders: dismount squads %s on tick %u"), *SquadList(Out), RunsOn);
}

void AContentionPlayerController::OnBreach(const FInputActionValue&)
{
	ToggleBreach();
}

void AContentionPlayerController::ToggleBreach()
{
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || Sim->IsMatchOver())
	{
		return;
	}
	if (bBreachArmed)
	{
		bBreachArmed = false;
		UE_LOG(LogContention, Display, TEXT("Orders: breach disarmed"));
		return;
	}
	SetSelection(Selection);
	const simcore::World& World = *Sim->GetSim();
	if (!Selection.ContainsByPredicate([&World](uint32 Q) { return World.squadCharges(Q) > 0; }))
	{
		UE_LOG(LogContention, Display, TEXT("Orders: breach needs an engineer squad with charges selected"));
		return;
	}
	ArmedPace.Reset();
	bFaceArmed = false;
	bSmokeArmed = false;
	bFireMissionArmed = false;
	bBreachArmed = true;
	UE_LOG(LogContention, Display, TEXT("Orders: breach armed"));
}

bool AContentionPlayerController::PixelToBreachCell(FVector2D Pixel, simcore::CellXY& OutCell) const
{
	const UContentionSimSubsystem* Sim = GetSim();
	const AContentionBattleView* View = Sim ? Sim->GetBattleView() : nullptr;
	const simcore::DataTables* Data = Sim ? Sim->GetData() : nullptr;
	const simcore::LoadedMap* Map = Sim ? Sim->GetMap() : nullptr;
	FVector Origin;
	FVector Direction;
	if (!View || !Data || !Map || !DeprojectScreenPositionToWorld(Pixel.X, Pixel.Y, Origin, Direction))
	{
		return false;
	}
	const simcore::World& World = *Sim->GetSim();
	// The ray runs to the ground it meets (or a long way if it meets none) in steps well under a cell.
	constexpr float StepCm = 30.f;
	constexpr float FarCm = 2.0e5f;
	constexpr float DefaultBuildingM = 6.f;
	float EndCm = FarCm;
	FVector Ground;
	if (PixelToGround(Pixel, Ground))
	{
		EndCm = static_cast<float>(FVector::Dist(Origin, Ground)) + 2.f * StepCm;
	}
	for (float T = 0.f; T <= EndCm; T += StepCm)
	{
		const FVector P = Origin + Direction * T;
		const FVector2f M = ContentionCoords::ToSim(P);
		const simcore::CellXY C = simcore::cellOf(simcore::Vec2{M.X, M.Y});
		if (!ContentionBreach::IsBreachable(World, C))
		{
			continue;
		}
		// How tall the thing on this cell is drawn: the feature's height, or the building's.
		float HeightM = DefaultBuildingM;
		if (const std::optional<std::uint32_t> B = World.buildingAt(C))
		{
			const auto& Buildings = Map->buildings;
			HeightM = *B < Buildings.size() ? static_cast<float>(Buildings[*B].heightM) : DefaultBuildingM;
		}
		else if (const size_t F = static_cast<size_t>(simcore::featureOfCell(World.grid(), C)); F < Data->featureHeightM.size())
		{
			HeightM = static_cast<float>(Data->featureHeightM[F]);
		}
		if (P.Z <= View->GroundAt(M) + HeightM * CmPerMetre)
		{
			OutCell = C;
			return true;
		}
	}
	return false;
}

bool AContentionPlayerController::OrderBreachAt(FVector2D Pixel, bool bFast)
{
	simcore::CellXY Cell;
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !PixelToBreachCell(Pixel, Cell) || !ContentionBreach::IsBreachable(*Sim->GetSim(), Cell))
	{
		UE_LOG(LogContention, Display, TEXT("Orders: no wall, hedge or building under the cursor to breach"));
		return false;
	}
	const simcore::Vec2 Centre = simcore::GameplayGrid::cellCentre(static_cast<uint32>(Cell.x), static_cast<uint32>(Cell.y));
	return OrderBreach(FVector2f(static_cast<float>(Centre.x), static_cast<float>(Centre.y)), bFast);
}

bool AContentionPlayerController::OrderBreach(FVector2f TargetMetres, bool bFast)
{
	FlushGarrison(false); // a held first right click on a building goes out first: this order is the later one
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Sim->IsMatchOver())
	{
		return false;
	}
	if (!FMath::IsFinite(TargetMetres.X) || !FMath::IsFinite(TargetMetres.Y)
		|| FMath::Abs(TargetMetres.X) > BoundsHalfExtentMetres || FMath::Abs(TargetMetres.Y) > BoundsHalfExtentMetres)
	{
		UE_LOG(LogContention, Warning, TEXT("Orders: (%.1f, %.1f) m is outside the map (+-%.0f m); no breach"), TargetMetres.X,
			TargetMetres.Y, BoundsHalfExtentMetres);
		return false;
	}
	SetSelection(Selection);
	const simcore::World& World = *Sim->GetSim();
	// Squads with no charge left would only be refused (OrderDropped); leaving them out keeps the log honest.
	const TArray<uint32> Sappers = Selection.FilterByPredicate([&World](uint32 Q) { return World.squadCharges(Q) > 0; });
	if (Sappers.IsEmpty())
	{
		return false;
	}
	TArray<uint32> Sent;
	simcore::Tick RunsOn = 0;
	for (uint32 Q : Sappers)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		Cmd.type = simcore::CommandType::Breach;
		Cmd.squad = Q;
		Cmd.target = {TargetMetres.X, TargetMetres.Y};
		Cmd.pace = bFast ? simcore::MovePace::Fast : simcore::MovePace::Normal;
		if (const simcore::Tick On = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks); On != 0) // 0: the sim took none
		{
			RunsOn = On;
			Sent.Add(Q);
		}
	}
	if (Sent.IsEmpty())
	{
		UE_LOG(LogContention, Warning, TEXT("Orders: the sim took no breach order; still armed"));
		return false;
	}
	bBreachArmed = false;
	UE_LOG(LogContention, Display, TEXT("Orders: squads %s breach (%.1f, %.1f) m at %s pace on tick %u"), *SquadList(Sent),
		TargetMetres.X, TargetMetres.Y, bFast ? TEXT("fast") : TEXT("normal"), RunsOn);
	return true;
}

void AContentionPlayerController::OnSmoke(const FInputActionValue&)
{
	ToggleSmoke();
}

void AContentionPlayerController::DisarmAll()
{
	ArmedPace.Reset();
	bFaceArmed = false;
	bBreachArmed = false;
	bSmokeArmed = false;
	bFireMissionArmed = false;
}

void AContentionPlayerController::ToggleSmoke()
{
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || Sim->IsMatchOver())
	{
		return;
	}
	if (bSmokeArmed)
	{
		bSmokeArmed = false;
		UE_LOG(LogContention, Display, TEXT("Orders: smoke disarmed"));
		return;
	}
	SetSelection(Selection);
	if (!ContentionSmoke::ShowsButton(*Sim->GetSim(), Selection))
	{
		UE_LOG(LogContention, Display, TEXT("Orders: smoke needs a squad with smoke, or a mortar with a smoke shell, selected"));
		return;
	}
	DisarmAll();
	bSmokeArmed = true;
	UE_LOG(LogContention, Display, TEXT("Orders: smoke armed"));
}

bool AContentionPlayerController::OrderSmokeAt(FVector2D Pixel)
{
	FVector Ground;
	if (!PixelToGround(Pixel, Ground))
	{
		return false;
	}
	return OrderSmoke(ContentionCoords::ToSim(Ground));
}

bool AContentionPlayerController::OrderSmoke(FVector2f TargetMetres)
{
	FlushGarrison(false); // a held first right click on a building goes out first: this order is the later one
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Sim->IsMatchOver())
	{
		return false;
	}
	if (!FMath::IsFinite(TargetMetres.X) || !FMath::IsFinite(TargetMetres.Y)
		|| FMath::Abs(TargetMetres.X) > BoundsHalfExtentMetres || FMath::Abs(TargetMetres.Y) > BoundsHalfExtentMetres)
	{
		UE_LOG(LogContention, Warning, TEXT("Orders: (%.1f, %.1f) m is outside the map (+-%.0f m); no smoke order"), TargetMetres.X,
			TargetMetres.Y, BoundsHalfExtentMetres);
		return false;
	}
	SetSelection(Selection);
	const simcore::World& World = *Sim->GetSim();
	TArray<uint32> Sent;
	simcore::Tick RunsOn = 0;
	for (uint32 Q : Selection)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		if (!ContentionSmoke::MakeOrder(World, Q, simcore::Vec2{TargetMetres.X, TargetMetres.Y}, Cmd))
		{
			continue; // no smoke source and not a mortar with a smoke shell (or broken): the click skips it
		}
		if (const simcore::Tick On = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks); On != 0) // 0: the sim took none
		{
			RunsOn = On;
			Sent.Add(Q);
		}
	}
	if (Sent.IsEmpty())
	{
		UE_LOG(LogContention, Display, TEXT("Orders: no selected squad could take a smoke order; still armed"));
		return false;
	}
	bSmokeArmed = false;
	UE_LOG(LogContention, Display, TEXT("Orders: squads %s smoke (%.1f, %.1f) m on tick %u"), *SquadList(Sent), TargetMetres.X,
		TargetMetres.Y, RunsOn);
	return true;
}

void AContentionPlayerController::OnFireMission(const FInputActionValue&)
{
	ToggleFireMission();
}

void AContentionPlayerController::ToggleFireMission()
{
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || Sim->IsMatchOver())
	{
		return;
	}
	if (bFireMissionArmed)
	{
		bFireMissionArmed = false;
		UE_LOG(LogContention, Display, TEXT("Orders: fire mission disarmed"));
		return;
	}
	SetSelection(Selection);
	if (!ContentionFireMission::ShowsButton(*Sim->GetSim(), Selection))
	{
		UE_LOG(LogContention, Display, TEXT("Orders: a fire mission needs a mortar or gun squad selected"));
		return;
	}
	DisarmAll();
	bFireMissionArmed = true;
	UE_LOG(LogContention, Display, TEXT("Orders: fire mission armed"));
}

bool AContentionPlayerController::OrderFireMissionAt(FVector2D Pixel)
{
	FVector Ground;
	if (!PixelToGround(Pixel, Ground))
	{
		return false;
	}
	return OrderFireMission(ContentionCoords::ToSim(Ground));
}

bool AContentionPlayerController::OrderFireMission(FVector2f TargetMetres)
{
	FlushGarrison(false); // a held first right click on a building goes out first: this order is the later one
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Sim->IsMatchOver())
	{
		return false;
	}
	if (!FMath::IsFinite(TargetMetres.X) || !FMath::IsFinite(TargetMetres.Y)
		|| FMath::Abs(TargetMetres.X) > BoundsHalfExtentMetres || FMath::Abs(TargetMetres.Y) > BoundsHalfExtentMetres)
	{
		UE_LOG(LogContention, Warning, TEXT("Orders: (%.1f, %.1f) m is outside the map (+-%.0f m); no fire mission"), TargetMetres.X,
			TargetMetres.Y, BoundsHalfExtentMetres);
		return false;
	}
	SetSelection(Selection);
	const simcore::World& World = *Sim->GetSim();
	TArray<uint32> Sent;
	simcore::Tick RunsOn = 0;
	for (uint32 Q : Selection)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		if (!ContentionFireMission::MakeOrder(World, Q, simcore::Vec2{TargetMetres.X, TargetMetres.Y}, Cmd))
		{
			continue; // not an indirect squad: it ignores the click
		}
		if (const simcore::Tick On = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks); On != 0) // 0: the sim took none
		{
			RunsOn = On;
			Sent.Add(Q);
		}
	}
	if (Sent.IsEmpty())
	{
		UE_LOG(LogContention, Display, TEXT("Orders: no selected squad could take a fire mission; still armed"));
		return false;
	}
	bFireMissionArmed = false;
	UE_LOG(LogContention, Display, TEXT("Orders: squads %s fire mission (%.1f, %.1f) m on tick %u"), *SquadList(Sent), TargetMetres.X,
		TargetMetres.Y, RunsOn);
	return true;
}

void AContentionPlayerController::OrderStop()
{
	FlushGarrison(false); // a held first right click on a building goes out first: this order is the later one
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings || Sim->IsMatchOver())
	{
		return;
	}
	SetSelection(Selection);
	if (Selection.IsEmpty())
	{
		return;
	}
	simcore::Tick RunsOn = 0;
	for (uint32 Q : Selection)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		Cmd.type = simcore::CommandType::Stop;
		Cmd.squad = Q;
		RunsOn = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks);
	}
	UE_LOG(LogContention, Display, TEXT("Orders: stop squads %s on tick %u"), *SquadList(Selection), RunsOn);
}

void AContentionPlayerController::PlayerTick(float DeltaTime)
{
	Super::PlayerTick(DeltaTime);
	const UContentionSimSubsystem* Sim = GetSim();
	// When the match end was first seen, for the end keys' grace delay; before RunScheduled so a scheduled
	// Contention.Restart sees it.
	if (!Sim || !Sim->IsMatchOver())
	{
		MatchOverSince = -1.f;
	}
	else if (MatchOverSince < 0.f)
	{
		MatchOverSince = GetWorld()->GetRealTimeSeconds();
	}
	RunScheduled();
	FlushGarrison(true); // a first click on a building whose double-click time is up
	Sim = GetSim(); // a scheduled command may have started a new battle
	if (!Sim)
	{
		Selection.Reset();
		bMoveDown = false;
		return;
	}
	if (Sim->GetBattleSerial() != SelectionBattle)
	{
		// A new battle: squad indices now name other squads.
		bPressed = false;
		bMoveDown = false;
		SetSelection({});
	}
	else
	{
		SetSelection(Selection); // squads wiped out since leave the selection
	}
	if (float X = 0.f, Y = 0.f; bMoveDown && GetPointerPixel(X, Y))
	{
		UpdateMoveDrag(FVector2D(X, Y)); // the ghosts follow the mouse and the men as they move (#911)
	}
	UpdateHoverAndCursor();
}

namespace
{
AContentionPlayerController* FindController(UWorld* World)
{
	return World ? Cast<AContentionPlayerController>(World->GetFirstPlayerController()) : nullptr;
}

// Developer commands: the same orders the mouse gives (also for -ExecCmds in unattended checks).
FAutoConsoleCommandWithWorldAndArgs SelectCommand(TEXT("Contention.Select"),
	TEXT("Contention.Select <squad> [squad...]: select these squads of the local player (none: clear)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		TArray<uint32> Squads;
		for (const FString& Arg : Args)
		{
			int32 Squad = 0;
			if (!LexTryParseString(Squad, *Arg) || Squad < 0)
			{
				PC = nullptr;
				break;
			}
			Squads.Add(static_cast<uint32>(Squad));
		}
		if (PC)
		{
			PC->SelectSquads(Squads);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.Select <squad> [squad...] (in a game)"));
		}
	}));

FAutoConsoleCommandWithWorld RestartCommand(TEXT("Contention.Restart"),
	TEXT("Contention.Restart: what Enter does once the match is over (hud.md 9.3): start the same battle again."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		if (!PC || !PC->Restart())
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.Restart: only once a match is over and EndOfMatchKeyDelaySeconds have passed"));
		}
	}));

FAutoConsoleCommandWithWorld JumpToToastCommand(TEXT("Contention.JumpToToast"),
	TEXT("Contention.JumpToToast: what Space does (hud.md 9.2): centre the camera on the newest toast's jump point."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		if (!PC || !PC->JumpToNewestToast())
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.JumpToToast: no toast showing, or it has nowhere to go"));
		}
		else
		{
			UE_LOG(LogContention, Display, TEXT("Contention.JumpToToast: camera moved to the newest toast"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs EngageCommand(TEXT("Contention.Engage"),
	TEXT("Contention.Engage <squad>: order the selected squads to engage this enemy squad (orders.md 4.3)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		int32 Squad = INDEX_NONE;
		const UContentionSimSubsystem* Sim = World ? World->GetSubsystem<UContentionSimSubsystem>() : nullptr;
		// With fog on, only a squad the side has seen (an icon or a ghost): the console must not name hidden squads.
		if (!PC || !Sim || Args.Num() != 1 || !LexTryParseString(Squad, *Args[0]) || Squad < 0
			|| (ContentionFog::IsFogOn() && !Sim->GetFog().GetGhosts().IsKnown(static_cast<uint32>(Squad)))
			|| !PC->OrderEngage(static_cast<uint32>(Squad)))
		{
			UE_LOG(LogContention, Warning,
				TEXT("usage: Contention.Engage <enemy squad> (in a game, with a selection, a squad your side has seen; no order sent)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs FaceCommand(TEXT("Contention.Face"),
	TEXT("Contention.Face <x> <y>: the V key: the selected squads turn to face this sim point (metres, orders.md 5)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		float X = 0.f;
		float Y = 0.f;
		if (!PC || Args.Num() != 2 || !LexTryParseString(X, *Args[0]) || !LexTryParseString(Y, *Args[1])
			|| !PC->OrderFace(FVector2f(X, Y)))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.Face <x> <y> (metres, in a game, with a selection; no order sent)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs FallBackCommand(TEXT("Contention.FallBack"),
	TEXT("Contention.FallBack: the R key: the selected squads run away from the threat (orders.md 6)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		if (!PC || Args.Num() != 0 || !PC->OrderFallBack())
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.FallBack (in a game, with a selection; no order sent)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs MoveCommand(TEXT("Contention.Move"),
	TEXT("Contention.Move <x> <y> [fast|careful]: order the selected squads to move to this sim point (metres), at normal pace unless given one."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		float X = 0.f;
		float Y = 0.f;
		ContentionHud::EPace Pace = ContentionHud::EPace::Normal;
		const bool bPaceOk = Args.Num() == 2 || (Args.Num() == 3 && (Args[2] == TEXT("fast") || Args[2] == TEXT("careful")));
		if (Args.Num() == 3 && bPaceOk)
		{
			Pace = Args[2] == TEXT("fast") ? ContentionHud::EPace::Fast : ContentionHud::EPace::Careful;
		}
		if (PC && bPaceOk && LexTryParseString(X, *Args[0]) && LexTryParseString(Y, *Args[1]) && FMath::IsFinite(X)
			&& FMath::IsFinite(Y))
		{
			PC->OrderMove(FVector2f(X, Y), Pace);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.Move <x> <y> [fast|careful] (metres, in a game)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs FireModeCommand(TEXT("Contention.FireMode"),
	TEXT("Contention.FireMode <will|return|hold>: the Z / C / G keys: the selected squads' fire mode (orders.md 4)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		const bool bValid = Args.Num() == 1 && (Args[0] == TEXT("will") || Args[0] == TEXT("return") || Args[0] == TEXT("hold"));
		if (!PC || !bValid
			|| !PC->OrderSetFireMode(Args[0] == TEXT("will")	  ? ContentionHud::EFireMode::FireAtWill
					: Args[0] == TEXT("return") ? ContentionHud::EFireMode::ReturnFire
												: ContentionHud::EFireMode::HoldFire))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.FireMode <will|return|hold> (in a game, with a selection; no order sent)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs ScreenCommand(TEXT("Contention.Screen"),
	TEXT("Contention.Screen [on|off]: the K key: the selected squads' smoke on the move option (drills.md 5); toggles without an argument."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		const bool bValid = Args.Num() == 0 || (Args.Num() == 1 && (Args[0] == TEXT("on") || Args[0] == TEXT("off")));
		TOptional<bool> On;
		if (Args.Num() == 1)
		{
			On = Args[0] == TEXT("on");
		}
		if (!PC || !bValid || !PC->OrderScreen(On))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.Screen [on|off] (in a game, with a selection that carries grenades; no order sent)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs CarryCommand(TEXT("Contention.Carry"),
	TEXT("Contention.Carry [on|off]: the J key: the selected squads' carry the wounded option (crossing.md 5.2); toggles without an argument."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		const bool bValid = Args.Num() == 0 || (Args.Num() == 1 && (Args[0] == TEXT("on") || Args[0] == TEXT("off")));
		TOptional<bool> On;
		if (Args.Num() == 1)
		{
			On = Args[0] == TEXT("on");
		}
		if (!PC || !bValid || !PC->OrderCarry(On))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.Carry [on|off] (in a game, with a selection that has wounded to carry; no order sent)"));
		}
	}));

// Parses Count numbers, then an optional trailing "add" (the add-to-selection key held).
bool ParsePixels(const TArray<FString>& Args, int32 Count, TArray<float>& Out, bool& bAdd)
{
	bAdd = Args.Num() == Count + 1 && Args[Count] == TEXT("add");
	if (Args.Num() != Count && !bAdd)
	{
		return false;
	}
	Out.SetNum(Count);
	for (int32 I = 0; I < Count; ++I)
	{
		if (!LexTryParseString(Out[I], *Args[I]) || !FMath::IsFinite(Out[I]))
		{
			return false;
		}
	}
	return true;
}

FAutoConsoleCommandWithWorldAndArgs ClickCommand(TEXT("Contention.Click"),
	TEXT("Contention.Click <x> <y> [add]: left click at these viewport pixels, as the mouse would."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		TArray<float> P;
		bool bAdd = false;
		if (PC && ParsePixels(Args, 2, P, bAdd))
		{
			PC->ClickAt(FVector2D(P[0], P[1]), bAdd); // the HUD first (cards, buttons, icons), then the world
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.Click <x> <y> [add] (viewport pixels, in a game)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs DragCommand(TEXT("Contention.Drag"),
	TEXT("Contention.Drag <x1> <y1> <x2> <y2> [add]: left drag a selection box, as the mouse would."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		TArray<float> P;
		bool bAdd = false;
		if (PC && ParsePixels(Args, 4, P, bAdd))
		{
			PC->SelectAt(FVector2D(P[0], P[1]), FVector2D(P[2], P[3]), bAdd);
		}
		else
		{
			UE_LOG(LogContention, Warning,
				TEXT("usage: Contention.Drag <x1> <y1> <x2> <y2> [add] (viewport pixels, in a game)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs RightClickCommand(TEXT("Contention.RightClick"),
	TEXT("Contention.RightClick <x> <y> [ctrl] [shift]: right click at these viewport pixels: the selection engages the enemy there, else moves there (ctrl: careful, shift: plain move). Two within DoubleClickSeconds: the second is fast."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		float X = 0.f;
		float Y = 0.f;
		bool bCtrl = false;
		bool bShift = false;
		bool bFlags = Args.Num() >= 2 && Args.Num() <= 4;
		for (int32 I = 2; bFlags && I < Args.Num(); ++I)
		{
			bFlags = Args[I] == TEXT("ctrl") || Args[I] == TEXT("shift");
			bCtrl = bCtrl || Args[I] == TEXT("ctrl");
			bShift = bShift || Args[I] == TEXT("shift");
		}
		if (PC && bFlags && LexTryParseString(X, *Args[0]) && LexTryParseString(Y, *Args[1]) && FMath::IsFinite(X)
			&& FMath::IsFinite(Y))
		{
			PC->OrderMoveAt(FVector2D(X, Y), bCtrl, bShift);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.RightClick <x> <y> [ctrl] [shift] (viewport pixels, in a game)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs RightDragCommand(TEXT("Contention.RightDrag"),
	TEXT("Contention.RightDrag <x1> <y1> <x2> <y2> [add]: right button down at (x1, y1), dragged to (x2, y2) and released: "
		 "the selection moves there with a final heading (add: plain pace, as shift)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		TArray<float> P;
		bool bAdd = false;
		if (PC && ParsePixels(Args, 4, P, bAdd))
		{
			PC->BeginMoveDrag(FVector2D(P[0], P[1]));
			PC->EndMoveDrag(FVector2D(P[2], P[3]), false, bAdd);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.RightDrag <x1> <y1> <x2> <y2> [add] (viewport pixels, in a game)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs RightHoldCommand(TEXT("Contention.RightHold"),
	TEXT("Contention.RightHold <x1> <y1> <x2> <y2>: right button down at (x1, y1) and held at (x2, y2) (the pointer stays "
		 "there): the order preview shows until Contention.RightRelease or Contention.Cancel."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		TArray<float> P;
		bool bAdd = false;
		if (PC && ParsePixels(Args, 4, P, bAdd) && !bAdd)
		{
			PC->SetVirtualPointer(FVector2D(P[2], P[3]));
			PC->BeginMoveDrag(FVector2D(P[0], P[1]));
			PC->UpdateMoveDrag(FVector2D(P[2], P[3]));
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.RightHold <x1> <y1> <x2> <y2> (viewport pixels, in a game)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs RightHoldGroundCommand(TEXT("Contention.RightHoldGround"),
	TEXT("Contention.RightHoldGround <x> <y>: the pointer on the pixel that shows this sim point (metres), the right button "
		 "pressed and held there: the order preview of a click on that point (and a vehicle's approach cue, #1257) shows "
		 "until Contention.RightRelease or Contention.Cancel. Keep the camera still: the pixel stays put."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		TArray<float> P;
		bool bAdd = false;
		float X = 0.f;
		float Y = 0.f;
		if (PC && ParsePixels(Args, 2, P, bAdd) && !bAdd && PC->SetVirtualPointerAtGround(FVector2f(P[0], P[1]))
			&& PC->GetPointerPixel(X, Y))
		{
			PC->BeginMoveDrag(FVector2D(X, Y));
			PC->UpdateMoveDrag(FVector2D(X, Y));
		}
		else
		{
			UE_LOG(LogContention, Warning,
				TEXT("usage: Contention.RightHoldGround <x> <y> (sim metres, in a battle, a point the camera shows)"));
		}
	}));

FAutoConsoleCommandWithWorld RightReleaseCommand(TEXT("Contention.RightRelease"),
	TEXT("Contention.RightRelease: let go of the right button held by Contention.RightHold, at the pointer."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		float X = 0.f;
		float Y = 0.f;
		if (PC && PC->GetPointerPixel(X, Y))
		{
			PC->EndMoveDrag(FVector2D(X, Y));
			PC->SetVirtualPointer({});
		}
	}));

FAutoConsoleCommandWithWorldAndArgs GarrisonCommand(TEXT("Contention.Garrison"),
	TEXT("Contention.Garrison <x> <y> [fast|careful]: the selected infantry squads garrison the building on this sim point "
		 "(metres), at normal pace unless given one."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		float X = 0.f;
		float Y = 0.f;
		ContentionHud::EPace Pace = ContentionHud::EPace::Normal;
		const bool bPaceOk = Args.Num() == 2 || (Args.Num() == 3 && (Args[2] == TEXT("fast") || Args[2] == TEXT("careful")));
		if (Args.Num() == 3 && bPaceOk)
		{
			Pace = Args[2] == TEXT("fast") ? ContentionHud::EPace::Fast : ContentionHud::EPace::Careful;
		}
		if (!PC || !bPaceOk || !LexTryParseString(X, *Args[0]) || !LexTryParseString(Y, *Args[1]) || !FMath::IsFinite(X)
			|| !FMath::IsFinite(Y) || !PC->OrderGarrison(FVector2f(X, Y), Pace))
		{
			UE_LOG(LogContention, Warning,
				TEXT("usage: Contention.Garrison <x> <y> [fast|careful] (metres, on a building, in a game, infantry selected)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs CursorAtCommand(TEXT("Contention.CursorAt"),
	TEXT("Contention.CursorAt <x> <y> | off: put the pointer at these viewport pixels (the server has no mouse), so the cursor "
		 "text and hover hints can be captured; `off` gives the mouse back."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		TArray<float> P;
		bool bAdd = false;
		if (PC && Args.Num() == 1 && Args[0] == TEXT("off"))
		{
			PC->SetVirtualPointer({});
		}
		else if (PC && ParsePixels(Args, 2, P, bAdd) && !bAdd)
		{
			PC->SetVirtualPointer(FVector2D(P[0], P[1]));
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.CursorAt <x> <y> | off (viewport pixels, in a game)"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs CursorAtGroundCommand(TEXT("Contention.CursorAtGround"),
	TEXT("Contention.CursorAtGround <x> <y>: put the pointer on the pixel that shows this sim point (metres) from the camera "
		 "now, so a capture's cursor lands on a named map point (#930). The pixel stays put if the camera then moves."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		TArray<float> P;
		bool bAdd = false;
		if (!PC || !ParsePixels(Args, 2, P, bAdd) || bAdd || !PC->SetVirtualPointerAtGround(FVector2f(P[0], P[1])))
		{
			UE_LOG(LogContention, Warning,
				TEXT("usage: Contention.CursorAtGround <x> <y> (sim metres, in a battle, a point the camera shows)"));
		}
	}));

FAutoConsoleCommandWithWorld CancelCommand(TEXT("Contention.Cancel"),
	TEXT("Contention.Cancel: what Esc does (disarm the order bar's pace, else clear the selection)."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		if (AContentionPlayerController* PC = FindController(World))
		{
			PC->Cancel();
		}
	}));

FAutoConsoleCommandWithWorldAndArgs ShowAllLinesCommand(TEXT("Contention.ShowAllLines"),
	TEXT("Contention.ShowAllLines 0|1: hold (1) or release (0) the show-all-move-lines key (Alt), for unattended checks."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		if (PC && Args.Num() == 1 && (Args[0] == TEXT("0") || Args[0] == TEXT("1")))
		{
			PC->SetForceShowAll(Args[0] == TEXT("1"));
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.ShowAllLines 0|1 (in a game)"));
		}
	}));

FAutoConsoleCommandWithWorld StopCommand(TEXT("Contention.Stop"), TEXT("Contention.Stop: stop the selected squads."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		if (AContentionPlayerController* PC = FindController(World))
		{
			PC->OrderStop();
		}
	}));

FAutoConsoleCommandWithWorldAndArgs MountCommand(TEXT("Contention.Mount"),
	TEXT("Contention.Mount <carrier squad>: the selected rider squads board that own carrier (as a right click on it)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		int32 Carrier = INDEX_NONE;
		if (!PC || Args.Num() != 1 || !LexTryParseString(Carrier, *Args[0]) || Carrier < 0
			|| !PC->OrderMount(static_cast<uint32>(Carrier)))
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.Mount: no order (needs an own carrier squad and riders selected)"));
		}
	}));

FAutoConsoleCommandWithWorld BreachArmCommand(TEXT("Contention.BreachArm"),
	TEXT("Contention.BreachArm: what the N key does: arm (or disarm) a Breach for the next left click."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		if (AContentionPlayerController* PC = FindController(World))
		{
			PC->ToggleBreach();
		}
	}));

FAutoConsoleCommandWithWorld FaceArmCommand(TEXT("Contention.FaceArm"),
	TEXT("Contention.FaceArm: what the order bar's FACE button does: arm a face for the next left click (the cursor shows the fan)."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		if (AContentionPlayerController* PC = FindController(World))
		{
			PC->ArmFace();
		}
	}));

FAutoConsoleCommandWithWorld FireMissionArmCommand(TEXT("Contention.FireMissionArm"),
	TEXT("Contention.FireMissionArm: what the T key does: arm (or disarm) a fire mission for the next left click."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		if (AContentionPlayerController* PC = FindController(World))
		{
			PC->ToggleFireMission();
		}
	}));

FAutoConsoleCommandWithWorldAndArgs FireMissionCommand(TEXT("Contention.FireMission"),
	TEXT("Contention.FireMission <x> <y>: the selected indirect squads fire a mission at this sim point (metres), as an armed left click."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		if (PC && Args.Num() >= 2)
		{
			PC->OrderFireMission(FVector2f(FCString::Atof(*Args[0]), FCString::Atof(*Args[1])));
		}
	}));

FAutoConsoleCommandWithWorld SmokeArmCommand(TEXT("Contention.SmokeArm"),
	TEXT("Contention.SmokeArm: what the B key does: arm (or disarm) Smoke for the next left click."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		if (AContentionPlayerController* PC = FindController(World))
		{
			PC->ToggleSmoke();
		}
	}));

FAutoConsoleCommandWithWorldAndArgs BreachCommand(TEXT("Contention.Breach"),
	TEXT("Contention.Breach <x> <y> [fast]: the selected engineer squads breach this sim point (metres), as an armed left click."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		float X = 0.f;
		float Y = 0.f;
		const bool bFast = Args.Num() == 3 && Args[2] == TEXT("fast");
		if (!PC || (Args.Num() != 2 && !bFast) || !LexTryParseString(X, *Args[0]) || !LexTryParseString(Y, *Args[1])
			|| !FMath::IsFinite(X) || !FMath::IsFinite(Y) || !PC->OrderBreach(FVector2f(X, Y), bFast))
		{
			UE_LOG(LogContention, Warning,
				TEXT("usage: Contention.Breach <x> <y> [fast] (metres, in a game, an engineer squad with charges selected)"));
		}
	}));

FAutoConsoleCommandWithWorld DismountCommand(TEXT("Contention.Dismount"),
	TEXT("Contention.Dismount: the selected carriers or passenger squads get out (as the U key)."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		if (AContentionPlayerController* PC = FindController(World))
		{
			PC->OrderDismount();
		}
	}));
} // namespace
