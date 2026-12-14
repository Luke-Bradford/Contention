#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "InputCoreTypes.h"

#include "ContentionCameraSettings.generated.h"

// One zoom band of the RTS camera: at this height above the ground the camera looks down at this pitch.
// Between two bands the pitch eases from one to the other (smoothstep), so the camera settles into each band.
USTRUCT()
struct FContentionZoomBand
{
	GENERATED_BODY()

	UPROPERTY(Config, EditAnywhere, Category = "Camera") FName Name;
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float HeightMetres = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Camera") float PitchDegrees = 0.f; // [-89, -10]: looking down
};

// RTS camera tuning and key bindings (#10). The values live in Config/DefaultGame.ini,
// [/Script/Contention.ContentionCameraSettings], and nowhere else: C++ has no fallback copy. If the section is
// missing or invalid the camera logs why and stays still.
UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "Contention Camera"))
class CONTENTION_API UContentionCameraSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	// Ascending by height. The first band's height is the closest zoom, the last band's the farthest.
	UPROPERTY(Config, EditAnywhere, Category = "Zoom") TArray<FContentionZoomBand> Bands;
	UPROPERTY(Config, EditAnywhere, Category = "Zoom") float StartHeightMetres = 0.f;
	// Each mouse-wheel notch moves the target height by this fraction (zoom feels the same at every height).
	UPROPERTY(Config, EditAnywhere, Category = "Zoom") float ZoomStepFraction = 0.f;
	// How fast the height eases to its target, 1/s (exponential).
	UPROPERTY(Config, EditAnywhere, Category = "Zoom") float ZoomSmoothing = 0.f;

	// Pan speed in metres per second per metre of height, so a screen's worth takes the same time at any zoom.
	UPROPERTY(Config, EditAnywhere, Category = "Pan") float PanSpeedPerHeight = 0.f;
	// Pan when the mouse is within this many pixels of the viewport edge (0 = off).
	UPROPERTY(Config, EditAnywhere, Category = "Pan") float EdgePanPixels = 0.f;
	// The focus point stays inside +-this many metres of the map centre on X and Y.
	UPROPERTY(Config, EditAnywhere, Category = "Pan") float BoundsHalfExtentMetres = 0.f;

	UPROPERTY(Config, EditAnywhere, Category = "Rotate") float RotateDegreesPerSecond = 0.f;
	// Initial heading: -90 looks north (sim +y is world -Y, ContentionCoords.h), from the ADC start towards the EDP line.
	UPROPERTY(Config, EditAnywhere, Category = "Rotate") float StartYawDegrees = 0.f;

	// How fast the focus height follows the ground under it, 1/s.
	UPROPERTY(Config, EditAnywhere, Category = "Terrain") float GroundSmoothing = 0.f;
	// The eye never goes lower than this above the ground under it.
	UPROPERTY(Config, EditAnywhere, Category = "Terrain") float ClearanceMetres = 0.f;
	// Over a hole (the ground trace under the eye misses) the clearance floor keeps the last ground seen under the
	// eye, but only while the eye is within this many metres of where that ground was seen; further away it is stale
	// (another hill, another valley) and the floor falls back to the ground at the focus.
	UPROPERTY(Config, EditAnywhere, Category = "Terrain") float EyeGroundForgetMetres = 0.f;

	// Auto-follow eases the focus towards the fighting at this rate, 1/s. Any pan turns it off.
	UPROPERTY(Config, EditAnywhere, Category = "Follow") float FollowSmoothing = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Follow") bool bFollowAtStart = false;

	UPROPERTY(Config, EditAnywhere, Category = "View") float FieldOfView = 0.f;

	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> PanForwardKeys;
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> PanBackKeys;
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> PanLeftKeys;
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> PanRightKeys;
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> RotateLeftKeys;
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> RotateRightKeys;
	UPROPERTY(Config, EditAnywhere, Category = "Keys") TArray<FKey> ToggleFollowKeys;

	// Empty if the settings are usable; otherwise what is wrong with them.
	FString Validate() const;
};

// Pure camera maths, kept apart from the pawn so the automation tests can check it (ContentionCameraTests.cpp).
namespace ContentionCamera
{
// Pitch for a height: the first band's pitch below it, the last band's above it, smoothstep in between.
// Bands must be ascending by height and non-empty.
CONTENTION_API float PitchForHeight(TConstArrayView<FContentionZoomBand> Bands, float HeightMetres);
// Index of the band whose height is nearest in log scale (zoom is multiplicative); for logs and UI.
CONTENTION_API int32 NearestBand(TConstArrayView<FContentionZoomBand> Bands, float HeightMetres);
// What the eye remembers of the ground under it, for the clearance floor over a hole.
struct FEyeGroundMemory
{
	FVector2D Where = FVector2D::ZeroVector; // cm, where the ground under the eye was last seen
	float Z = 0.f;                           // cm
	bool bKnown = false;
};
// Lowest Z (cm) the eye may take. bHit/HitZ: the ground trace under the eye this frame. A hit is remembered. On a
// miss, the remembered ground is used if it was seen within ForgetCm of EyeXY; otherwise it is forgotten and the
// ground at the focus (FocusGroundZ) is used. Clearance is added on top.
CONTENTION_API float EyeFloorZ(FEyeGroundMemory& Memory, const FVector2D& EyeXY, bool bHit, float HitZ,
	float FocusGroundZ, float ClearanceCm, float ForgetCm);
// Target height after Notches wheel notches (positive = zoom in), clamped to the first and last band.
CONTENTION_API float ZoomHeight(TConstArrayView<FContentionZoomBand> Bands, float HeightMetres, float Notches,
	float StepFraction);
// Whether the cursor at the screen edge pans the camera: only with an edge width set, without -ContentionFollow, and
// with somebody at the mouse. A capture run (-unattended or -RenderOffScreen, #461) has no window to point at, yet its
// hidden viewport still reports the desktop cursor, which panned the camera off its framing.
CONTENTION_API bool EdgePanAllowed(float EdgePanPixels, bool bFollowSwitch, bool bUnattended, bool bOffScreen);
// Demo camera moves (#893): the eased share of a move done after ElapsedSeconds of DurationSeconds (smoothstep, clamped to
// 0..1; a duration of 0 or less is done at once), and a turn from one yaw to another by the shorter way round (degrees,
// result in -180..180).
CONTENTION_API float DemoMoveAlpha(float ElapsedSeconds, float DurationSeconds);
CONTENTION_API float LerpYawDegrees(float From, float To, float Alpha);
} // namespace ContentionCamera
