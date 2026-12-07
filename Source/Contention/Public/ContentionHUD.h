#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"

#include "ContentionHUD.generated.h"

class AContentionBattleView;

// Screen overlay for selection and orders (#11): a ring at the feet of every selected soldier, a line from each
// moving selected squad to where it is going, a flash where the last move order pointed, and the box being dragged.
// Drawn on the canvas (not debug lines) so it shows in every build and keeps the same size on screen at any zoom.
// Reads AContentionPlayerController and the sim; draws only (CLAUDE.md rule 3).
//
// Also draws the debug overlays (#14, ContentionOverlay.h; drawing in ContentionHUDOverlays.cpp), toggled with the
// console command Contention.Overlay or started with -ContentionOverlay=squads,los.
UCLASS()
class CONTENTION_API AContentionHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void BeginPlay() override;
	virtual void DrawHUD() override;

private:
	// A ground ring around Where (world, cm), seen in perspective: RadiusPixels wide on screen, at least MinRadiusCm.
	void DrawGroundRing(const FVector& Where, float RadiusPixels, float MinRadiusCm, const FLinearColor& Colour);
	// Line between two world points; skipped if either is behind the camera.
	void DrawWorldLine(const FVector& A, const FVector& B, const FLinearColor& Colour);
	float CmPerPixelAt(const FVector& Where) const;
	void DrawSelection();
	void DrawDragBox();

	// Debug overlays (#14), ContentionHUDOverlays.cpp.
	void DrawOverlays();
	void DrawSquadLabels();
	void DrawSpotting();
	void DrawLineOfSight();
	void DrawGridCells();
	void DrawSimTime();
	// Text centred on a world point; skipped if it is behind the camera.
	void DrawWorldText(const FString& Text, const FVector& Where, const FLinearColor& Colour);
};
