#include "ContentionPlayerController.h"

#include "Contention.h"
#include "ContentionBattleView.h"
#include "ContentionCameraSettings.h"
#include "ContentionCoords.h"
#include "ContentionOrderSettings.h"
#include "ContentionSelection.h"
#include "ContentionSimSubsystem.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "EnhancedPlayerInput.h"
#include "HAL/IConsoleManager.h"
#include "InputAction.h"
#include "InputMappingContext.h"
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
	while (!Schedule.IsEmpty() && Schedule[0].Seconds <= Now)
	{
		const FString Command = Schedule[0].Command;
		Schedule.RemoveAt(0);
		UE_LOG(LogContention, Display, TEXT("-ContentionAt %.1f s: %s"), Now, *Command);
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
	AddAction = MakeAction(this, TEXT("AddToSelection"));
	MapKeys(Mapping, SelectAction, Config->SelectKeys);
	MapKeys(Mapping, MoveAction, Config->MoveKeys);
	MapKeys(Mapping, StopAction, Config->StopKeys);
	MapKeys(Mapping, AddAction, Config->AddToSelectionKeys);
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
	Input->BindAction(StopAction, ETriggerEvent::Started, this, &AContentionPlayerController::OnStop);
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
	const AContentionBattleView* View = Sim ? Sim->GetBattleView() : nullptr;
	if (!View || !Settings)
	{
		return;
	}
	// One mark per living own soldier, where it is drawn (chest height), in squad then member order.
	TArray<ContentionSelection::FScreenMark> Marks;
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
			if (World.soldierAlive(M) && View->GetSoldierLocation(M, Where)
				&& ProjectWorldLocationToScreen(Where + FVector(0, 0, Settings->PickHeightMetres * CmPerMetre), Pixel))
			{
				Marks.Add({Pixel, Q});
			}
		}
	}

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
	float X = 0.f;
	float Y = 0.f;
	if (GetMousePosition(X, Y))
	{
		OrderMoveAt(FVector2D(X, Y));
	}
}

void AContentionPlayerController::OrderMoveAt(FVector2D Pixel)
{
	FVector Ground;
	if (Selection.IsEmpty() || !PixelToGround(Pixel, Ground))
	{
		return;
	}
	if (OrderMove(ContentionCoords::ToSim(Ground)))
	{
		LastOrderWhere = Ground; // flash only for an order that was actually given
		LastOrderTime = GetWorld()->GetTimeSeconds();
	}
}

bool AContentionPlayerController::OrderMove(FVector2f TargetMetres)
{
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings)
	{
		return false;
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
	const TArray<FVector2f> Targets =
		ContentionSelection::GroupMoveTargets(Centres, TargetMetres, Settings->GroupRadiusMetres);
	simcore::Tick RunsOn = 0;
	for (int32 I = 0; I < Selection.Num(); ++I)
	{
		simcore::Command Cmd;
		Cmd.player = static_cast<simcore::PlayerId>(Settings->LocalPlayer);
		Cmd.type = simcore::CommandType::Move;
		Cmd.squad = Selection[I];
		Cmd.target = {Targets[I].X, Targets[I].Y};
		Cmd.formation = simcore::Formation::Auto;
		RunsOn = Sim->SubmitOrder(Cmd, Settings->OrderDelayTicks);
	}
	UE_LOG(LogContention, Display, TEXT("Orders: move squads %s to (%.1f, %.1f) m on tick %u"), *SquadList(Selection),
		TargetMetres.X, TargetMetres.Y, RunsOn);
	return true;
}

void AContentionPlayerController::OnStop(const FInputActionValue&)
{
	OrderStop();
}

void AContentionPlayerController::OrderStop()
{
	UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Settings)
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
	RunScheduled();
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim)
	{
		Selection.Reset();
		return;
	}
	if (Sim->GetBattleSerial() != SelectionBattle)
	{
		// A new battle: squad indices now name other squads.
		bPressed = false;
		SetSelection({});
	}
	else
	{
		SetSelection(Selection); // squads wiped out since leave the selection
	}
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

FAutoConsoleCommandWithWorldAndArgs MoveCommand(TEXT("Contention.Move"),
	TEXT("Contention.Move <x> <y>: order the selected squads to move to this sim point (metres)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		float X = 0.f;
		float Y = 0.f;
		if (PC && Args.Num() == 2 && LexTryParseString(X, *Args[0]) && LexTryParseString(Y, *Args[1])
			&& FMath::IsFinite(X) && FMath::IsFinite(Y))
		{
			PC->OrderMove(FVector2f(X, Y));
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.Move <x> <y> (metres, in a game)"));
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
			PC->SelectAt(FVector2D(P[0], P[1]), FVector2D(P[0], P[1]), bAdd);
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
	TEXT("Contention.RightClick <x> <y>: right click at these viewport pixels: the selection moves there."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		AContentionPlayerController* PC = FindController(World);
		TArray<float> P;
		bool bAdd = false;
		if (PC && ParsePixels(Args, 2, P, bAdd) && !bAdd)
		{
			PC->OrderMoveAt(FVector2D(P[0], P[1]));
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.RightClick <x> <y> (viewport pixels, in a game)"));
		}
	}));

FAutoConsoleCommandWithWorld StopCommand(TEXT("Contention.Stop"), TEXT("Contention.Stop: stop the selected squads."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World) {
		if (AContentionPlayerController* PC = FindController(World))
		{
			PC->OrderStop();
		}
	}));
} // namespace
