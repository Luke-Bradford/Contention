#pragma once

#include "CoreMinimal.h"
#include "ContentionHudModel.h"
#include "GameFramework/HUD.h"

#include "ContentionHUD.generated.h"

class AContentionBattleView;
class UContentionHudSettings;
class UContentionSimSubsystem;
namespace simcore
{
class World;
} // namespace simcore

// What a screen pixel of the player HUD is (for clicks and the cursor).
struct FContentionHudHit
{
	enum class EKind : uint8
	{
		None,
		Icon,        // a squad icon: Squads has the squad
		Card,        // a big or small selection card: Squads has the squad
		SummaryLine, // a summary line of the selection panel: Squads has its squads
		Button,      // an order bar button: Button
		Panel,       // the panel or bar background: swallows the click, does nothing
	};
	EKind Kind = EKind::None;
	TArray<uint32> Squads;
	ContentionHud::EOrderButton Button = ContentionHud::EOrderButton::Count;
};

// Screen overlay for selection and orders (#11): a ring at the feet of every selected soldier, a line from each
// moving selected squad to where it is going, a flash where the last move order pointed, and the box being dragged.
// Drawn on the canvas (not debug lines) so it shows in every build and keeps the same size on screen at any zoom.
// Reads AContentionPlayerController and the sim; draws only (CLAUDE.md rule 3).
//
// Player HUD (#138, docs/design/hud.md "U-HUD1", ContentionHUDPlayer.cpp): squad icons with declutter, the selection
// panel (big card, small cards, summary lines), the order bar, cursor text, move lines coloured by pace (Alt shows all
// own squads). Sizes and colours: UContentionHudSettings (Config/DefaultGame.ini). Rules: ContentionHudModel.h.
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

	// What the player HUD drew at this viewport pixel on the last frame (topmost first: bar, panel, icons).
	FContentionHudHit HitTest(FVector2D Pixel) const;

private:
	// A ground ring around Where (world, cm), seen in perspective: RadiusPixels wide on screen, at least MinRadiusCm.
	void DrawGroundRing(const FVector& Where, float RadiusPixels, float MinRadiusCm, const FLinearColor& Colour);
	// Line between two world points; skipped if either is behind the camera. Dashed: DashPixels on, GapPixels off.
	void DrawWorldLine(const FVector& A, const FVector& B, const FLinearColor& Colour, float DashPixels = 0.f,
		float GapPixels = 0.f);
	float CmPerPixelAt(const FVector& Where) const;
	void DrawSelection();
	void DrawMoveLines(const class AContentionPlayerController& PC, const simcore::World& World);
	void DrawDragBox();

	// Player HUD (#138), ContentionHUDPlayer.cpp.
	struct FSquadView; // one own squad as the HUD shows it this frame
	bool LoadHudSettings();
	void RefreshIdentity(const UContentionSimSubsystem& Sim);
	void BuildSquadViews(const UContentionSimSubsystem& Sim, TArray<FSquadView>& Out) const;
	void DrawPlayerHud();
	void DrawIcons(const TArray<FSquadView>& Squads);
	void DrawPanel(const TArray<FSquadView>& Squads);
	void DrawBigCard(const FSquadView& Q, FVector2D TopLeft);
	void DrawSmallCard(const FSquadView& Q, FVector2D TopLeft);
	void DrawSummary(const TArray<const FSquadView*>& Selected, FVector2D BottomLeft);
	void DrawOrderBar(const TArray<const FSquadView*>& Selected);
	void DrawCursorText();
	// Frame (filled in Colour) with the glyph and short label inside; Rect in pixels.
	void DrawUnitFrame(const FBox2D& Rect, const ContentionHud::FGlyph& Glyph, const FString& Short,
		const FLinearColor& Colour);
	void DrawGlyph(const ContentionHud::FGlyph& Glyph, const FBox2D& Rect, const FLinearColor& Colour);
	// Pips (one per member, filled = alive) or, past MaxPips or for a vehicle, a bar; centred on CentreX, top at Top.
	void DrawStrength(const FSquadView& Q, float CentreX, float Top, float PipScale);
	void DrawStateGlyph(ContentionHud::ESquadState State, FVector2D BottomCentre);
	void DrawBox(const FBox2D& Rect, const FLinearColor& Colour, float Thickness);
	// Text Px reference pixels tall at (X, Y) = its top left; returns its width in screen pixels.
	float DrawTextPx(const FString& Text, float X, float Y, float Px, const FLinearColor& Colour);
	FVector2D TextSizePx(const FString& Text, float Px) const;
	FLinearColor StateColour(ContentionHud::ESquadState State) const;
	float Px(float ReferencePixels) const { return ReferencePixels * Scale; }

	// Debug overlays (#14), ContentionHUDOverlays.cpp.
	void DrawOverlays();
	void DrawSquadLabels();
	void DrawSpotting();
	void DrawLineOfSight();
	void DrawGridCells();
	void DrawSimTime();
	// Text centred on a world point; skipped if it is behind the camera.
	void DrawWorldText(const FString& Text, const FVector& Where, const FLinearColor& Colour);

	const UContentionHudSettings* HudSettings = nullptr; // null if the config is invalid: no player HUD
	bool bHudSettingsChecked = false;
	float Scale = 1.f; // viewport height / reference height, this frame

	// Squad identity (hud.md 4), worked out once per battle.
	int32 IdentityBattle = 0;
	TArray<ContentionHud::FSquadName> Names; // by squad index
	TArray<ContentionHud::FGlyph> Glyphs;    // by squad index
	TArray<FLinearColor> PlayerColours;      // by player id
	TArray<FString> PlayerShortIds;          // by player id ("ADC")

	// Hit areas drawn this frame, topmost last.
	struct FHitArea
	{
		FBox2D Rect;
		FContentionHudHit Hit;
	};
	TArray<FHitArea> Hits;
};
