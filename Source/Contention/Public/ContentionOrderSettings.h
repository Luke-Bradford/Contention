#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "InputCoreTypes.h"

#include "ContentionOrderSettings.generated.h"

class UContentionCameraSettings;

// Selection and order tuning and key bindings (#11). The values live in Config/DefaultGame.ini,
// [/Script/Contention.ContentionOrderSettings], and nowhere else: C++ has no fallback copy. If the section is
// missing or invalid the player controller logs why and gives no orders.
UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "Contention Orders"))
class CONTENTION_API UContentionOrderSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	// The sim player this machine commands (0 = ADC in the demo battle). Only its squads can be selected.
	UPROPERTY(Config, EditAnywhere, Category = "Orders") int32 LocalPlayer = -1;
	// Orders run this many sim ticks after the tick they are given on (>= 1: always a future tick, ADR-0003).
	UPROPERTY(Config, EditAnywhere, Category = "Orders") int32 OrderDelayTicks = 0;
	// Several squads ordered to one point keep their layout around it, squeezed to fit inside this radius.
	UPROPERTY(Config, EditAnywhere, Category = "Orders") float GroupRadiusMetres = 0.f;

	// A click picks the nearest own soldier within this many pixels of the cursor.
	UPROPERTY(Config, EditAnywhere, Category = "Selection") float ClickRadiusPixels = 0.f;
	// A press that moves further than this before release is a box drag, not a click.
	UPROPERTY(Config, EditAnywhere, Category = "Selection") float DragThresholdPixels = 0.f;
	// Soldiers are picked at this height above their feet (about the chest), so a click on the body counts.
	UPROPERTY(Config, EditAnywhere, Category = "Selection") float PickHeightMetres = 0.f;

	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> SelectKeys;
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> MoveKeys;
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> StopKeys;
	// Get the selected carriers' passengers, or the selected passenger squads, out (transport.md 13, #402); required.
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> DismountKeys;
	// Arm a Breach (engineers.md 13, #450): then a left click on a wall, hedge or building sends it (Shift: fast pace);
	// required. Esc disarms.
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> BreachKeys;
	// Arm smoke (combat.md 6.8, #197): then a left click on ground throws it (a grenade, a vehicle's salvo, or a mortar's
	// smoke mission); required. Esc disarms.
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> SmokeKeys;
	// Toggle smoke on the move (drills.md 5 and 10 H-7, #840): every selected squad's screenMoves option goes on, or off
	// when all of them have it on already (the SCREEN button); required.
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> ScreenKeys;
	// Toggle carrying the wounded (crossing.md 5.2, #1257): every selected squad with wounded to carry gets its carry option
	// on, or off when all of them have it on already (the CARRY button); required.
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> CarryKeys;
	// Arm a fire mission (indirect-fire.md 9, #188): then a left click on ground sends FireMission to each selected
	// indirect squad; required. Esc or a right click disarms.
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> FireMissionKeys;
	// Fire control (orders.md 2, 4, #122): Z fire at will, C return fire, G hold fire for every selected squad; required.
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> FireAtWillKeys;
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> ReturnFireKeys;
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> HoldFireKeys;
	// Face (orders.md 5, #123): V turns every selected squad toward the ground under the cursor. Fall back (orders.md 6):
	// R sends every selected squad running from the threat. Required.
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> FaceKeys;
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> FallBackKeys;
	// Held with a right click on ground: the move is careful (orders.md 2); required. A modifier, not an action, so it
	// may not be bound to anything else here or on the camera.
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> CarefulKeys;
	// Held while selecting: add to the selection (a click on a selected squad removes it) instead of replacing it.
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> AddToSelectionKeys;
	// HUD keys (docs/design/hud.md 6.2, #138). Cancel (Esc): disarm a pace or face armed from the order bar, else clear
	// the selection; required. Held: show the move lines of every own squad. Jump: centre the camera on the newest
	// toast (hud.md 9.2, #140).
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> CancelKeys;
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> ShowAllMoveLinesKeys;
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> JumpToToastKeys;
	// End of match (hud.md 9.3, #129): restart the same battle; required. Quitting is CancelKeys (Esc) once it is over.
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> RestartKeys;
	// Restart and quit wait this long (real seconds) after the match ends, so an Esc or Enter already on its way (to
	// clear a selection, say) does not quit or restart the game the instant the banner appears.
	UPROPERTY(Config, EditAnywhere, Category = "Keys") float EndOfMatchKeyDelaySeconds = -1.f;

	// Empty if the settings are usable; otherwise what is wrong with them. Also rejects a key bound both here and
	// to the camera (Camera may be null: then only these settings are checked).
	FString Validate(const UContentionCameraSettings* Camera) const;
};
