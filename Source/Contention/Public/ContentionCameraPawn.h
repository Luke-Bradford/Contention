#pragma once

#include "CoreMinimal.h"
#include "ContentionCameraSettings.h"
#include "GameFramework/Pawn.h"

#include "ContentionCameraPawn.generated.h"

class UCameraComponent;
class UInputAction;
class UInputMappingContext;
struct FInputActionValue;

// The player's RTS camera (#10). Orbits a focus point on the ground: WASD/arrows or the screen edge pan it, Q/E
// rotate around it, the mouse wheel zooms through height bands (close, tactical, operational: pitch eases
// between them) and F toggles auto-follow of the fighting (any pan turns it off). The focus follows the terrain
// and the eye stays above it. Presentation only: it reads the battle view, never the sim's rules (CLAUDE.md
// rule 3). Tuning and keys: UContentionCameraSettings (Config/DefaultGame.ini).
//
// Input actions and the mapping context are built in C++ at runtime, not as assets (CLAUDE.md rule 5).
// -ContentionFollow starts with auto-follow on and edge pan off (for unattended -ContentionSeconds / -ContentionCapture
// runs). Edge pan is also off in any run with -unattended or -RenderOffScreen (#461): no window, nobody at the mouse.
UCLASS()
class CONTENTION_API AContentionCameraPawn : public APawn
{
	GENERATED_BODY()

public:
	AContentionCameraPawn();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void PossessedBy(AController* NewController) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;

	bool IsFollowing() const { return bFollow; }
	// The zoom band nearest the current height (index into the settings' Bands, 0 = close), INDEX_NONE before the
	// first frame or without valid settings.
	int32 GetBand() const { return Band; }
	void SetFollow(bool bOn);
	// Jumps the zoom straight to this height (metres above the focus), clamped to the bands. For console/tests.
	void SetHeight(float HeightMetres);
	// Jumps the focus to a sim point (metres) and turns follow off; with a yaw, turns the view to it too. For console.
	void LookAt(FVector2f SimMetres, TOptional<float> YawDegrees);
	// Overrides the band's pitch (degrees, -89..-2), e.g. for a low-angle horizon screenshot; unset = the bands' pitch.
	// For console checks only: the player's zoom never sets it.
	void SetPitchOverride(TOptional<float> PitchDegrees) { PitchOverride = PitchDegrees; }
	// The camera's height above the ground under the screen centre (metres) and that ground point (world cm): the
	// combat effects' camera bands, shake distance and drop-ladder distances (combat-vfx.md 1).
	float GetHeightMetres() const { return Height; }
	const FVector& GetFocus() const { return Focus; }

	// Match camera (#725): hold the eye at an exact world position, rotation and horizontal field of view, whatever the zoom,
	// pan, follow or terrain do, until ReleaseMatch. For capture runs that rebuild a target frame; the player's camera never
	// calls it. LookAt and SetHeight release it (they would otherwise do nothing).
	void FreezeMatch(const FVector& EyeCm, const FRotator& Rotation, float HorizontalFov);
	void ReleaseMatch();
	bool IsMatchFrozen() const { return bMatchFrozen; }
	// The view as drawn now: eye (world cm), rotation, horizontal field of view (degrees; the camera's axis constraint is
	// maintain-X, so the configured value is the horizontal one at any aspect ratio).
	FVector GetEyeCm() const;
	FRotator GetViewRotation() const;
	float GetHorizontalFov() const;
	// Sets the horizontal field of view (degrees) of the eye, until ReleaseMatch or the next BeginPlay.
	void SetHorizontalFov(float Degrees);
	// The pitch (degrees) the zoom bands give at the current height, or the console override when one is set.
	float GetPitchDegrees() const;

	// Demo camera (#893): a move to a pose over Seconds of game time, smoothstep eased (ContentionCamera::DemoMoveAlpha), from
	// wherever the camera is now; a new move starts from the pose reached. The position is a sim point (metres), or an offset from
	// the tracked squad while SetTrack is on. Yaw: unset keeps the current one. Pitch: Keep, the zoom bands' (Bands), or a value.
	// Turns auto-follow off. For the shot list's console commands (Contention.CameraTo); the player's camera never calls it.
	enum class EDemoPitch : uint8 { Keep, Bands, Value };
	void BeginDemoMove(FVector2f SimMetres, float HeightMetres, TOptional<float> YawDegrees, EDemoPitch PitchMode,
		float PitchDegrees, float Seconds);
	// Follows a squad: the camera's focus is its drawn position plus a sim-metre offset (set by Contention.CameraTo).
	// Squad -1 (or a squad with no living man) stops it; the focus stays where it was.
	void SetTrack(int32 Squad, FVector2f OffsetMetres);

private:
	void BuildInput();
	void OnZoom(const FInputActionValue& Value);
	void OnToggleFollow(const FInputActionValue& Value);
	FVector2D GatherPan() const; // x = right, y = forward, each in [-1, 1]
	bool TraceGround(const FVector& Where, float& OutZ) const; // false on a miss
	void UpdateFocus(float DeltaSeconds, FVector2D Pan);
	void PlaceEye();
	void ApplyDemo(); // the demo move and the squad track, before the focus is eased to the ground
	void CancelDemo(); // the player (pan, zoom) or a jump command takes the camera back: no demo move, hold or squad track

	UPROPERTY(VisibleAnywhere) TObjectPtr<UCameraComponent> Camera;
	UPROPERTY() TObjectPtr<UInputMappingContext> Mapping;
	UPROPERTY() TObjectPtr<UInputAction> PanXAction;
	UPROPERTY() TObjectPtr<UInputAction> PanYAction;
	UPROPERTY() TObjectPtr<UInputAction> RotateAction;
	UPROPERTY() TObjectPtr<UInputAction> ZoomAction;
	UPROPERTY() TObjectPtr<UInputAction> FollowAction;

	const UContentionCameraSettings* Settings = nullptr; // null if the config is invalid: the camera stays still
	FVector Focus = FVector::ZeroVector; // cm, on the ground
	float Yaw = 0.f;
	float Height = 0.f;       // metres above the focus, eased towards TargetHeight
	float TargetHeight = 0.f; // metres
	TOptional<float> PitchOverride; // Contention.CameraPitch
	int32 Band = INDEX_NONE;  // nearest zoom band, for the log line when it changes
	bool bFollow = false;
	bool bMatchFrozen = false; // Contention.CameraMatch: Tick leaves the eye alone
	bool bEdgePan = false;
	bool bFocusPlaced = false; // jumped to the player's forces once the battle appears
	bool bGroundKnown = false;
	ContentionCamera::FEyeGroundMemory EyeGround; // last ground seen under the eye, for the clearance floor

	// Demo camera (#893).
	struct FDemoMove
	{
		double Start = 0.0; // world time, s
		float Seconds = 0.f;
		FVector2f FromXY = FVector2f::ZeroVector, ToXY = FVector2f::ZeroVector; // sim metres (offsets while tracking)
		float FromHeight = 0.f, ToHeight = 0.f;
		float FromYaw = 0.f, ToYaw = 0.f;
		bool bPitch = false; // a pitch value is moved (else the override stays as it is)
		float FromPitch = 0.f, ToPitch = 0.f;
	};
	TOptional<FDemoMove> DemoMove;
	FVector2f DemoXY = FVector2f::ZeroVector; // where the last demo move left the position (offset while tracking)
	bool bDemoHold = false;                   // a demo move has run: the position is DemoXY until LookAt or a new move
	int32 TrackSquad = INDEX_NONE;
};
