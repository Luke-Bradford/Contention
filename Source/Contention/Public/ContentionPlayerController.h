#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"

#include "ContentionPlayerController.generated.h"

class UInputAction;
class UInputMappingContext;
class UContentionOrderSettings;
class UContentionSimSubsystem;
struct FInputActionValue;

// Selection and orders (#11). Left click selects the own squad under the cursor, a left drag box-selects, Shift
// adds (a Shift-click on a selected squad removes it); right click orders the selection to move there, X stops it.
// Selection is presentation state (which squads the player is looking at): it lives here, never in the sim.
// Orders reach the sim only as simcore::Commands for a future tick (UContentionSimSubsystem::SubmitOrder,
// ADR-0003). Tuning and keys: UContentionOrderSettings (Config/DefaultGame.ini). The camera keys stay on the pawn.
//
// AContentionHUD draws the selection: rings at selected soldiers' feet, a line to where a moving squad is going.
//
// -ContentionAt="5=Contention.Drag 100 300 1200 700;9=Contention.RightClick 640 300;14=Contention.Stop" runs console
// commands at those game seconds, so the mouse paths can be checked without a person at the keyboard (add
// HighResShot 1 for a screenshot). Developer switch on your own command line.
UCLASS()
class CONTENTION_API AContentionPlayerController : public APlayerController
{
	GENERATED_BODY()

public:
	virtual void BeginPlay() override;
	virtual void SetupInputComponent() override;
	virtual void PlayerTick(float DeltaTime) override;

	const TArray<uint32>& GetSelection() const { return Selection; }
	// The box being dragged, in viewport pixels; false when there is none (not pressed, or still a click).
	bool GetDragBox(FVector2D& OutA, FVector2D& OutB) const;
	// Where the last right-click move order pointed (world, cm) and how long ago; false before the first.
	bool GetLastOrder(FVector& OutWhere, float& OutAgeSeconds) const;

	// What the mouse and keys do, callable by console commands for unattended checks (viewport pixels). A press at
	// From released at To: a click if they are within DragThresholdPixels, else a box. bAdd: the add key is held.
	void SelectAt(FVector2D From, FVector2D To, bool bAdd);
	// Right click at Pixel: the selection moves to the ground under it.
	void OrderMoveAt(FVector2D Pixel);
	// The same orders without the screen. Squads that are not the local player's, or have nobody left alive, are
	// dropped from a selection.
	void SelectSquads(TConstArrayView<uint32> Squads);
	// False (nothing sent) if there is no battle or selection, or the point is not finite or is off the map.
	bool OrderMove(FVector2f TargetMetres);
	void OrderStop();

private:
	bool LoadSettings(); // validates the config once; false (logged) if unusable
	void BuildInput();
	void OnSelectPressed(const FInputActionValue& Value);
	void OnSelectReleased(const FInputActionValue& Value);
	void OnMove(const FInputActionValue& Value);
	void OnStop(const FInputActionValue& Value);

	UContentionSimSubsystem* GetSim() const; // null unless a battle is running
	bool IsAddHeld() const;
	bool IsSquadSelectable(uint32 Squad) const;
	void SetSelection(TArray<uint32> Squads);
	bool PixelToGround(FVector2D Pixel, FVector& OutWorld) const;
	void RunScheduled();

	UPROPERTY() TObjectPtr<UInputMappingContext> Mapping;
	UPROPERTY() TObjectPtr<UInputAction> SelectAction;
	UPROPERTY() TObjectPtr<UInputAction> MoveAction;
	UPROPERTY() TObjectPtr<UInputAction> StopAction;
	UPROPERTY() TObjectPtr<UInputAction> AddAction;

	const UContentionOrderSettings* Settings = nullptr; // null if the config is invalid: no keys, selection or orders
	bool bSettingsChecked = false;
	float BoundsHalfExtentMetres = 0.f; // playable area, from the camera settings: orders outside it are dropped
	TArray<uint32> Selection; // squad indices, ascending
	int32 SelectionBattle = 0; // UContentionSimSubsystem::GetBattleSerial() the selection belongs to
	FVector2D PressPixel = FVector2D::ZeroVector;
	bool bPressed = false;
	FVector LastOrderWhere = FVector::ZeroVector;
	float LastOrderTime = -1.f;

	// -ContentionAt="<seconds>=<console command>;...": run console commands at these game times (unattended checks).
	struct FScheduled
	{
		float Seconds;
		FString Command;
	};
	TArray<FScheduled> Schedule; // ascending by time
	float StartSeconds = 0.f;
};
