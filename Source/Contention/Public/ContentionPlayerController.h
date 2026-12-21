#pragma once

#include "CoreMinimal.h"
#include "ContentionBuildingHud.h"
#include "ContentionFog.h"
#include "ContentionHudModel.h"
#include "ContentionSelection.h"
#include "GameFramework/PlayerController.h"
#include "simcore/los.h"

#include "ContentionPlayerController.generated.h"

class UInputAction;
class UInputMappingContext;
class AContentionHUD;
struct FContentionHudHit;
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
	// The own squad under the cursor (a soldier within ClickRadiusPixels, or its icon), or INDEX_NONE (#138).
	int32 GetHoverSquad() const { return HoverSquad; }
	// The show-all-move-lines key (Alt) is held, or Contention.ShowAllLines 1 forces it.
	bool IsShowAllHeld() const;
	// Text beside the cursor (hud.md 6.3): ENGAGE over an enemy a right click would engage, else the armed pace if not
	// normal; empty otherwise.
	FString GetCursorText() const;
	// What a right click under the cursor would engage (hud.md 6.3), for the cursor and its text.
	enum class EEngageHover : uint8
	{
		None,
		Spotted, // a spotted enemy soldier or its squad's icon
		Ghost,   // where an enemy squad was last seen (hud.md 8.2)
	};
	EEngageHover GetEngageHover() const { return EngageHover; }
	// The move pace armed from the order bar for the next right click, if any.
	TOptional<ContentionHud::EPace> GetArmedPace() const { return ArmedPace; }

	// Garrison (buildings.md 13, #297): a right click on a building with infantry selected sends them in (fast on a
	// double click, careful with Ctrl: GarrisonClick); the cursor over one shows "6 room" (red FULL when the selected men exceed it), and nothing over a ruin.
	// The sim alone accepts or refuses it (OrderDropped); the cursor is only a hint.
	TOptional<ContentionBuildingHud::FEnterCursor> GetEnterHover() const { return EnterHover; }
	// Every selected infantry squad garrisons the building on this sim point (metres). False (nothing sent) without a
	// battle, infantry in the selection, a finite point inside the map, or a building (a ruin included) on it.
	// Pace: normal, fast (double right click) or careful (Ctrl + right click), as moves.
	bool OrderGarrison(FVector2f TargetMetres, ContentionHud::EPace Pace = ContentionHud::EPace::Normal);
	// Where the pointer is: the mouse, or the pixel Contention.CursorAt set for an unattended capture (no mouse on the
	// server). False with neither.
	bool GetPointerPixel(float& OutX, float& OutY) const;
	// The ground point (sim metres) under the pointer, false if it is off the window or over no ground (#930: the Face cursor's fan).
	bool GetPointerGround(FVector2f& OutMetres) const;
	void SetVirtualPointer(TOptional<FVector2D> Pixel) { VirtualPointer = Pixel; }
	// The virtual pointer on the pixel that shows this ground point (sim metres) from the camera now (Contention.CursorAtGround,
	// #930: a capture puts the cursor on a named map point, whatever the camera). False, pointer unchanged, without a battle
	// or when the point is behind the camera or off the window.
	bool SetVirtualPointerAtGround(FVector2f Metres);

	// A left click at Pixel as the mouse gives it: on the player HUD (cards, buttons, icons) it acts there, else it
	// selects in the world (SelectAt). bAdd: the add key is held.
	void ClickAt(FVector2D Pixel, bool bAdd);
	// Esc (hud.md 6.2): disarm an armed pace, else clear the selection. Once the match is over: quit (hud.md 9.3).
	void Cancel();
	// Enter once the match is over (hud.md 9.3): start the same battle again. False (nothing done) mid-match.
	bool Restart();
	// The camera looks at capture point Point (a click on its top-bar chip, hud.md 9.1).
	void CentreOnPoint(uint32 Point);
	// Space (hud.md 9.2): the camera looks at the newest toast's jump point. False (nothing done) with no toast showing,
	// or one with nowhere to go.
	bool JumpToNewestToast();
	void SetForceShowAll(bool bOn) { bForceShowAll = bOn; }

	// What the mouse and keys do, callable by console commands for unattended checks (viewport pixels). A press at
	// From released at To: a click if they are within DragThresholdPixels, else a box. bAdd: the add key is held.
	void SelectAt(FVector2D From, FVector2D To, bool bAdd);
	// Right click at Pixel: the selection engages the enemy squad there (a shown soldier, its icon or its ghost, hud.md
	// 6.3), else moves to the ground under it (orders.md 2): fast on the second click of a double click, careful with a
	// careful key (Ctrl) held, a plain move with the add key (Shift) held. bCareful and bAdd: those keys are held (the
	// mouse path reads them; console checks pass them).
	void OrderMoveAt(FVector2D Pixel, bool bCareful = false, bool bAdd = false);

	// Right button held on ground (#911, ContentionMoveDrag.cpp): while it is down the preview shows where every man of the
	// selected squads would halt (the sim's planHalts, read only) and, past DragThresholdPixels, the facing arrow or the
	// line the squads spread along. Release sends the order (a click that never became a drag is OrderMoveAt as before);
	// Esc cancels it. These are what the mouse does, callable by console for unattended checks.
	struct FGhostMan
	{
		FVector2f Stand = FVector2f::ZeroVector; // where he ends (sim metres)
		ContentionSelection::ECoverGhost Cover = ContentionSelection::ECoverGhost::None;
	};
	struct FGhostSquad
	{
		uint32 Squad = 0;
		FVector2f Destination = FVector2f::ZeroVector;
		FVector2f Facing = FVector2f::ZeroVector;
		TArray<FGhostMan> Men;
		int32 Seekers = 0;
		int32 Heavy = 0; // seekers at rank 2 (heavy or hidden)
		int32 Covered = 0; // seekers at rank >= 1
	};
	struct FOrderPreview
	{
		bool bDragging = false; // past the click threshold: Facing and the line are shown
		FVector2f A = FVector2f::ZeroVector; // the press point
		FVector2f B = FVector2f::ZeroVector; // where the mouse is (only while dragging)
		FVector2f Facing = FVector2f::ZeroVector;
		bool bLine = false; // several squads: A -> B is the line they spread along
		TArray<FGhostSquad> Squads;
	};
	const FOrderPreview* GetOrderPreview() const { return bMoveDown && !bMoveCancelled && bMoveEligible ? &Preview : nullptr; }
	// The approach cue (#1257, crossing.md 7, ContentionApproachCue.h): for each previewed squad that is one vehicle, the
	// route its Move would take (World::previewRoute) sampled every cell, and for each sample whether an enemy the local
	// player has spotted now would see the vehicle there at the move's pace (World::knownEnemySees). Kept while the
	// preview shows; the route is asked again when the target or the vehicle moves (ContentionApproachCue::RerouteMetres),
	// the verdicts every sim tick and whenever the pace changes.
	struct FCueLine
	{
		uint32 Squad = 0;
		uint32 Vehicle = 0;
		FVector2f Target = FVector2f::ZeroVector;
		FVector2f AskedFrom = FVector2f::ZeroVector; // where the vehicle stood when the route was asked
		TArray<FVector2f> Route; // the vehicle's position then, then previewRoute()'s waypoints
		TArray<FVector2f> Samples; // the drawn line: where the vehicle stands now, then Route past it
		TArray<bool> Seen; // one per sample
		uint32 SeenTick = MAX_uint32;
		ContentionHud::EPace Pace = ContentionHud::EPace::Normal;
		FString Logged; // what the last logged line said (target, pace, seen stretches): logged again only when it changes
	};
	const TArray<FCueLine>* GetApproachCue() const { return GetOrderPreview() ? &CueLines : nullptr; }
	void BeginMoveDrag(FVector2D Pixel);
	void UpdateMoveDrag(FVector2D Pixel);
	// Release at Pixel: sends the order unless cancelled. bCareful and bAdd: the keys held, as OrderMoveAt.
	void EndMoveDrag(FVector2D Pixel, bool bCareful = false, bool bAdd = false);
	// Esc during a drag: nothing is sent on release. False when no right button is down.
	bool CancelMoveDrag();
	// The same orders without the screen. Squads that are not the local player's, or have nobody left alive, are
	// dropped from a selection.
	void SelectSquads(TConstArrayView<uint32> Squads);
	// False (nothing sent) if there is no battle or selection, or the point is not finite or is off the map.
	// DragTo (#911, orders.md 5.1): the point the right button was dragged to. From a drag of DragIsOrder length every
	// selected squad gets a final heading: one squad faces along TargetMetres -> DragTo; several spread along that line
	// (LineTargets) and face its normal. Without it, or after a drag too short to count, a plain move.
	bool OrderMove(FVector2f TargetMetres, ContentionHud::EPace Pace = ContentionHud::EPace::Normal,
		TOptional<FVector2f> DragTo = {});
	void OrderStop();
	// SetFireMode (orders.md 4): every selected squad takes this fire mode. False (nothing sent) without a battle or selection.
	bool OrderSetFireMode(ContentionHud::EFireMode Mode);
	// Face (orders.md 5, #123): every selected squad turns where it stands to face this sim point (metres). False
	// (nothing sent) without a battle or selection, or for a point that is not finite or is off the map. The sim alone
	// refuses a point on the leader (OrderDropped).
	bool OrderFace(FVector2f TargetMetres);
	// The ground under the cursor (key V), or under Pixel: Face for the selection. False if the ray hits no ground.
	bool OrderFaceAt(FVector2D Pixel);
	// FallBack (orders.md 6, key R): every selected squad runs away from the threat. False (nothing sent) without a
	// battle or selection.
	bool OrderFallBack();
	// The order bar's FACE button arms a face point: the next left click on ground sends it, Esc disarms.
	bool IsFaceArmed() const { return bFaceArmed; }
	// What the order bar's FACE button does (the console's Contention.FaceArm, #930): arm a face for the next left click.
	void ArmFace();
	// Engage (orders.md 4.3): the selection shoots EnemySquad first. The sim accepts it for a squad it cannot see yet and
	// applies it once spotted (a ghost). False (nothing sent) without a battle or selection, or for a non-enemy squad.
	bool OrderEngage(uint32 EnemySquad);
	// Mount (transport.md 4.1, 13): every selected rider squad (not a vehicle) boards own carrier Carrier. False (nothing
	// sent) without a battle, a carrier of the local player with seats, or a rider in the selection.
	bool OrderMount(uint32 Carrier);
	// Dismount (transport.md 4.2): selected carriers let their passengers out; selected passenger squads get out.
	void OrderDismount();
	// The own carrier under the cursor while the selection holds riders (the cursor shows its seats), else INDEX_NONE.
	int32 GetMountHover() const { return MountHover; }
	// Living men of the selected rider squads not already aboard or boarding Carrier (the cursor's FULL hint).
	int32 SelectedRidersLiving(uint32 Carrier) const;

	// Breach (engineers.md 4, 13; #450). Key N arms it (only with an engineer squad that has charges selected); a left
	// click on a wall, hedge or building then sends it (Shift: fast pace) and disarms; Esc disarms. The sim alone accepts
	// or refuses it (OrderDropped); the cursor's BREACH / NO is only a hint from the same cell tests.
	void ToggleBreach();
	bool IsBreachArmed() const { return bBreachArmed; }
	// The cell the cursor would aim a Breach at while armed (a facade cell for a building), unset over anything else.
	TOptional<simcore::CellXY> GetBreachHover() const { return BreachHover; }
	// A left click at Pixel while armed: the cell under it as the player sees it (a ray against the walls, hedges and
	// buildings), else the ground. False (nothing sent, stays armed) over anything that cannot be breached.
	bool OrderBreachAt(FVector2D Pixel, bool bFast);
	// Every selected squad with charges breaches the point (sim metres). False (nothing sent) without a battle, such a
	// squad, or for a point that is not finite or is off the map; a point on no wall, hedge or building is sent anyway
	// (the sim refuses it: OrderDropped), which is how a console check shows the refusal.
	bool OrderBreach(FVector2f TargetMetres, bool bFast);

	// Smoke (combat.md 6.8, #197). Key B (or the SMOKE button) arms it, only while a selected squad carries smoke or is a
	// mortar section with a smoke shell; the next left click on ground sends `FireMission(P, Smoke)` to each selected
	// indirect squad with a smoke shell and `Smoke(P)` to each other squad with a source. Esc or a right click disarms; the
	// click disarms it. The sim alone accepts or refuses each order (OrderDropped); the preview is only a hint.
	void ToggleSmoke();
	bool IsSmokeArmed() const { return bSmokeArmed; }
	// Fire mission (indirect-fire.md 9, #188). Key T (or the FIRE MISSION button) arms it, only while a selected squad is an
	// indirect squad; the next left click on ground sends `FireMission(P)` to each selected indirect squad (the others
	// ignore it). Esc or a right click disarms.
	void ToggleFireMission();
	bool IsFireMissionArmed() const { return bFireMissionArmed; }
	// The ground point under the cursor (sim metres) while armed, unset when it is over no ground or the HUD.
	TOptional<FVector2f> GetFireMissionHover() const { return FireMissionHover; }
	bool OrderFireMissionAt(FVector2D Pixel);
	bool OrderFireMission(FVector2f TargetMetres);
	// The ground point under the cursor (sim metres) while armed over ground, else unset: where the preview discs go.
	TOptional<FVector2f> GetSmokeHover() const { return SmokeHover; }
	// A left click at Pixel while armed: the ground under it. False (nothing sent, stays armed) over no ground.
	bool OrderSmokeAt(FVector2D Pixel);
	// Every selected squad that carries smoke or is a mortar with a smoke shell gets its order at the point (sim metres).
	// False (nothing sent) without a battle, such a squad, or for a point that is not finite or is off the map.
	bool OrderSmoke(FVector2f TargetMetres);
	// Smoke on the move (drills.md 5, 10 H-7, #840). Key K (or the SCREEN button) sends `SetScreen` to every selected squad:
	// off when every one of them has the option on already (the button is lit), else on. On forces the value (the console
	// command). False (nothing sent) without a battle or a selection, or when no selected squad carries grenades (the
	// button is not shown then).
	bool OrderScreen(TOptional<bool> On = {});
	// The CARRY button and key (crossing.md 5.2, #1257): SetCarry to every selected squad with wounded to carry (or with the
	// option on): On, or without it the button's press value (on, or off when all of them have it on). False if there is
	// none or nothing was queued.
	bool OrderCarry(TOptional<bool> On = {});

private:
	bool LoadSettings(); // validates the config once; false (logged) if unusable
	void BuildInput();
	void OnSelectPressed(const FInputActionValue& Value);
	void OnSelectReleased(const FInputActionValue& Value);
	void OnMove(const FInputActionValue& Value);
	void OnMoveReleased(const FInputActionValue& Value);
	void RebuildPreview();
	// Refreshes CueLines for the preview's squads at Pace (RebuildPreview, every frame the right button is down).
	void UpdateApproachCue(ContentionHud::EPace Pace);
	// The pace a ground Move sent now would carry (orders.md 2, ContentionHud::GroundClickPace): the release's own rule,
	// shared by OrderMoveAt, EndMoveDrag and the approach cue. bDrag: a drag is never the second click of a double click.
	// PreviousGroundClick: the last plain ground click's real time (LastGroundClickTime before the click resets it).
	ContentionHud::EPace GroundMovePace(bool bDrag, bool bCareful, bool bAdd, float PreviousGroundClick) const;
	bool IsSecondGroundClick(float PreviousGroundClick) const; // within DoubleClickSeconds, in this battle
	// A right click on a standing building with infantry selected (buildings.md 13): see GarrisonClickPace. A plain first
	// click is held until the double-click time has passed (FlushGarrison, PlayerTick), then goes out at normal pace.
	void GarrisonClick(FVector2f TargetMetres, bool bCareful);
	// Sends the held first click, if any (a later order, or its time up).
	void FlushGarrison(bool bOnlyIfDue);
	// Submits Garrison for these squads (rider squads only): the shared end of OrderGarrison and a held first click.
	bool SendGarrison(const TArray<uint32>& Squads, FVector2f TargetMetres, ContentionHud::EPace Pace);
	void OnStop(const FInputActionValue& Value);
	void OnFireAtWill(const FInputActionValue& Value);
	void OnReturnFire(const FInputActionValue& Value);
	void OnHoldFire(const FInputActionValue& Value);
	void OnFace(const FInputActionValue& Value);
	void OnFallBack(const FInputActionValue& Value);
	bool IsCarefulHeld() const; // a CarefulKeys key (Ctrl) is down
	void OnDismount(const FInputActionValue& Value);
	void OnBreach(const FInputActionValue& Value);
	void OnSmoke(const FInputActionValue& Value);
	void OnFireMission(const FInputActionValue& Value);
	void OnScreen(const FInputActionValue& Value);
	void OnCarry(const FInputActionValue& Value);
	// Disarms every armed order but the one about to be armed (one at a time, #123).
	void DisarmAll();
	// The wall, hedge or building cell under the cursor: a ray from the camera in steps, the first breachable cell whose
	// drawn height it passes under. Input picking only: the sim never reads it (rule 3).
	bool PixelToBreachCell(FVector2D Pixel, simcore::CellXY& OutCell) const;
	// The standing building under the pixel (a ruin is none: it is ground), with the cell the ray met. Same picking.
	TOptional<uint32> BuildingAtPixel(FVector2D Pixel, simcore::CellXY& OutCell) const;
	// Living men of the selected infantry squads (the enter cursor's FULL hint).
	int32 SelectedInfantryLiving() const;
	void OnCancel(const FInputActionValue& Value);
	void OnRestart(const FInputActionValue& Value);
	void OnJumpToToast(const FInputActionValue& Value);
	void LookAtSim(FVector2f WhereMetres); // the camera looks at this sim point
	bool IsMatchOver() const; // no orders, order bar or cursor orders once it is (hud.md 9.3)
	// The match is over and EndOfMatchKeyDelaySeconds have passed since: Enter and Esc restart and quit.
	bool AreEndKeysLive() const;
	AContentionHUD* GetContentionHud() const;
	bool HandleHudClick(const FContentionHudHit& Hit, bool bAdd); // true if the HUD took the click
	void PressButton(ContentionHud::EOrderButton Button);
	void CentreOnSquad(uint32 Squad);
	void UpdateHoverAndCursor();
	// One mark per living own soldier, where it is drawn (chest height), in squad then member order.
	TArray<ContentionSelection::FScreenMark> BuildOwnMarks() const;
	// The same for living enemy soldiers, each marked shown or hidden by the fog of war.
	TArray<ContentionFog::FEnemyMark> BuildEnemyMarks() const;
	// The enemy squad a right click at Pixel engages (first that applies: a shown enemy soldier within
	// ClickRadiusPixels, an enemy icon, a ghost), or INDEX_NONE; bOutGhost if it was the ghost.
	int32 EnemyTargetAt(FVector2D Pixel, bool& bOutGhost) const;
	// The own carrier (a squad with seats) a right click at Pixel mounts, with riders selected, or INDEX_NONE.
	int32 CarrierTargetAt(FVector2D Pixel) const;
	bool IsRider(uint32 Squad) const; // an infantry squad: may mount (the sim checks the rest)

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
	UPROPERTY() TObjectPtr<UInputAction> DismountAction;
	UPROPERTY() TObjectPtr<UInputAction> FireAtWillAction;
	UPROPERTY() TObjectPtr<UInputAction> ReturnFireAction;
	UPROPERTY() TObjectPtr<UInputAction> HoldFireAction;
	UPROPERTY() TObjectPtr<UInputAction> FaceAction;
	UPROPERTY() TObjectPtr<UInputAction> FallBackAction;
	UPROPERTY() TObjectPtr<UInputAction> BreachAction;
	UPROPERTY() TObjectPtr<UInputAction> SmokeAction;
	UPROPERTY() TObjectPtr<UInputAction> FireMissionAction;
	UPROPERTY() TObjectPtr<UInputAction> ScreenAction;
	UPROPERTY() TObjectPtr<UInputAction> CarryAction;
	UPROPERTY() TObjectPtr<UInputAction> AddAction;
	UPROPERTY() TObjectPtr<UInputAction> CancelAction;
	UPROPERTY() TObjectPtr<UInputAction> ShowAllAction;
	UPROPERTY() TObjectPtr<UInputAction> RestartAction;
	UPROPERTY() TObjectPtr<UInputAction> JumpToToastAction;

	const UContentionOrderSettings* Settings = nullptr; // null if the config is invalid: no keys, selection or orders
	bool bSettingsChecked = false;
	float BoundsHalfExtentMetres = 0.f; // playable area, from the camera settings: orders outside it are dropped
	TArray<uint32> Selection; // squad indices, ascending
	int32 SelectionBattle = 0; // UContentionSimSubsystem::GetBattleSerial() the selection belongs to
	FVector2D PressPixel = FVector2D::ZeroVector;
	bool bPressed = false;
	// Right button (#911): down, where it went down (pixel and ground metres), whether the press can start a drag (own
	// squads selected, ground under it, no enemy, carrier or building there), Esc'd, and the pixel it last moved to.
	bool bMoveDown = false;
	bool bMoveEligible = false;
	bool bMoveCancelled = false;
	FVector2D MovePressPixel = FVector2D::ZeroVector;
	FVector2D MoveLastPixel = FVector2D::ZeroVector;
	FVector2f MovePressGround = FVector2f::ZeroVector;
	FVector MovePressWorld = FVector::ZeroVector;
	TOptional<FVector2f> MoveDragGround; // set once the pointer is past the threshold and over ground
	FOrderPreview Preview;
	TArray<FCueLine> CueLines;
	FVector LastOrderWhere = FVector::ZeroVector;
	float LastOrderTime = -1.f;
	bool bPressOnHud = false; // the left press landed on the HUD: its release selects nothing
	int32 HoverSquad = INDEX_NONE;
	int32 MountHover = INDEX_NONE; // GetMountHover
	EEngageHover EngageHover = EEngageHover::None;
	TOptional<ContentionHud::EPace> ArmedPace;
	// The last plain ground right click (real seconds, battle serial): a second one within DoubleClickSeconds is fast.
	float LastGroundClickTime = -1.f;
	int32 LastGroundClickBattle = 0;
	// A first right click on a building, held for the double-click time (GarrisonClick).
	struct FPendingGarrison
	{
		FVector2f Target = FVector2f::ZeroVector;
		TArray<uint32> Squads;
		float Time = 0.f;
		int32 Battle = 0;
	};
	TOptional<FPendingGarrison> PendingGarrison;
	bool bBreachArmed = false;
	bool bFaceArmed = false; // the FACE button waits for a left click on ground (#123)
	TOptional<simcore::CellXY> BreachHover; // GetBreachHover
	bool bSmokeArmed = false;
	bool bFireMissionArmed = false;
	TOptional<FVector2f> FireMissionHover; // GetFireMissionHover
	FString FireMissionCursorText;         // GetCursorText while armed
	TOptional<FVector2f> SmokeHover; // GetSmokeHover
	FString SmokeCursorText;         // GetCursorText while armed
	TOptional<ContentionBuildingHud::FEnterCursor> EnterHover; // GetEnterHover
	TOptional<FVector2D> VirtualPointer; // SetVirtualPointer
	bool bForceShowAll = false;
	int32 LastCardSquad = INDEX_NONE; // for double clicks on a card
	float LastCardTime = -1.f;
	float MatchOverSince = -1.f; // real time this controller first saw the match over; -1 while it runs

	// -ContentionAt="<seconds>=<console command>;...": run console commands at these game times (unattended checks).
	struct FScheduled
	{
		float Seconds;
		FString Command;
	};
	TArray<FScheduled> Schedule; // ascending by time
	float StartSeconds = 0.f;
};
