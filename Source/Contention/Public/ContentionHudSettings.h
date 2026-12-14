#pragma once

#include "CoreMinimal.h"
#include "ContentionFog.h"
#include "Engine/DeveloperSettings.h"

#include "ContentionHudSettings.generated.h"

// Player HUD sizes, colours and timings (docs/design/hud.md, #138). The values live in Config/DefaultGame.ini,
// [/Script/Contention.ContentionHudSettings], and nowhere else: C++ has no fallback copy. If the section is missing or
// invalid the HUD logs why and draws no player HUD (the debug overlays still draw).
//
// Sizes are pixels at the reference viewport height ReferenceHeightPixels (900, i.e. 1600 x 900) and scale with the
// real viewport height. Colours are sRGB bytes, as written in hud.md (#E8C547 = (R=232,G=197,B=71,A=255)).
UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "Contention HUD"))
class CONTENTION_API UContentionHudSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	UPROPERTY(Config, EditAnywhere, Category = "Scale") float ReferenceHeightPixels = 0.f;

	// Status colours (hud.md section 1); OK has none.
	UPROPERTY(Config, EditAnywhere, Category = "Colours") FColor SuppressedColour = FColor::Transparent;
	UPROPERTY(Config, EditAnywhere, Category = "Colours") FColor PinnedColour = FColor::Transparent;
	UPROPERTY(Config, EditAnywhere, Category = "Colours") FColor BrokenColour = FColor::Transparent;
	// Move lines by pace (hud.md section 7.2). Normal pace uses the selection green.
	UPROPERTY(Config, EditAnywhere, Category = "Colours") FColor FastColour = FColor::Transparent;
	UPROPERTY(Config, EditAnywhere, Category = "Colours") FColor CarefulColour = FColor::Transparent;
	UPROPERTY(Config, EditAnywhere, Category = "Colours") FColor FallBackColour = FColor::Transparent;
	// Fire-mode words (hud.md section 5.1): FIRE AT WILL is white.
	UPROPERTY(Config, EditAnywhere, Category = "Colours") FColor ReturnFireColour = FColor::Transparent;
	UPROPERTY(Config, EditAnywhere, Category = "Colours") FColor HoldFireColour = FColor::Transparent;
	// A squad that cannot be told apart by faction (no faction colour in data/factions.json).
	UPROPERTY(Config, EditAnywhere, Category = "Colours") FColor NoFactionColour = FColor::Transparent;
	// Panel and button backgrounds.
	UPROPERTY(Config, EditAnywhere, Category = "Colours") FColor PanelColour = FColor::Transparent;
	UPROPERTY(Config, EditAnywhere, Category = "Colours") FColor DisabledColour = FColor::Transparent;
	// Icon frame fill opacity over the faction colour, 0..1.
	UPROPERTY(Config, EditAnywhere, Category = "Colours") float FrameOpacity = 0.f;
	// Move lines of unselected squads while Alt is held, 0..1.
	UPROPERTY(Config, EditAnywhere, Category = "Colours") float AllLinesOpacity = 0.f;

	// Squad icon (hud.md section 7.1).
	UPROPERTY(Config, EditAnywhere, Category = "Icon") FVector2D IconFramePixels = FVector2D::ZeroVector;
	UPROPERTY(Config, EditAnywhere, Category = "Icon") FVector2D PipPixels = FVector2D::ZeroVector;
	UPROPERTY(Config, EditAnywhere, Category = "Icon") float PipGapPixels = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Icon") FVector2D HpBarPixels = FVector2D::ZeroVector;
	UPROPERTY(Config, EditAnywhere, Category = "Icon") float StateGlyphPixels = 0.f;
	// Taking cover (formations.md 11.7): the shield right of an own icon's frame, and the dot under each own soldier
	// in heavy cover or hidden at the close band.
	UPROPERTY(Config, EditAnywhere, Category = "Icon") FVector2D CoverPipPixels = FVector2D::ZeroVector;
	UPROPERTY(Config, EditAnywhere, Category = "Icon") float CoverDotPixels = 0.f;
	// More members than this: a bar instead of pips.
	UPROPERTY(Config, EditAnywhere, Category = "Icon") int32 MaxPips = 0;
	// Anchor: the leader's drawn position, this far up (metres).
	UPROPERTY(Config, EditAnywhere, Category = "Icon") float AnchorUpMetres = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Icon") float VehicleAnchorUpMetres = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Icon") float DeclutterGapPixels = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Icon") int32 DeclutterMaxMoves = 0;
	// "Under fire" brackets: a Shot at a member within this many sim steps.
	UPROPERTY(Config, EditAnywhere, Category = "Icon") int32 UnderFireTicks = 0;
	UPROPERTY(Config, EditAnywhere, Category = "Icon") float BrokenFlashHz = 0.f;
	// A refused order (OrderDropped, #123) flashes red at the squad's leader for this many sim steps; required.
	UPROPERTY(Config, EditAnywhere, Category = "Icon") int32 OrderDroppedFlashTicks = 0;
	// Drills (drills.md 10 H-3, #840): a squad's contact mark (a ring on the spotted enemy, or the bearing wedge) shows for
	// this many real seconds after each ContactReact; required.
	UPROPERTY(Config, EditAnywhere, Category = "Icon") float ContactShowSeconds = 0.f;

	// Strategic zoom (campaign-battles.md 11, #330): at or above this camera height every squad is drawn as a symbol (own
	// rectangle, hostile diamond; the men left as a number) and symbols of one side and type closer than
	// SymbolMergePixels merge into one "xN" symbol.
	UPROPERTY(Config, EditAnywhere, Category = "Strategic") float StrategicHeightMetres = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Strategic") FVector2D SymbolPixels = FVector2D::ZeroVector;
	UPROPERTY(Config, EditAnywhere, Category = "Strategic") FVector2D SymbolEnemyPixels = FVector2D::ZeroVector;
	UPROPERTY(Config, EditAnywhere, Category = "Strategic") float SymbolMergePixels = 0.f;
	// Ghosts at the strategic zoom are dashed frames: this long on, this long off.
	UPROPERTY(Config, EditAnywhere, Category = "Strategic") float SymbolDashPixels = 0.f;

	// Text heights (hud.md section 3).
	UPROPERTY(Config, EditAnywhere, Category = "Text") float TextPixels = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Text") float NamePixels = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Text") float CardTitlePixels = 0.f;

	// Selection panel (hud.md section 5).
	UPROPERTY(Config, EditAnywhere, Category = "Panel") float MarginPixels = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Panel") FVector2D BigCardPixels = FVector2D::ZeroVector;
	UPROPERTY(Config, EditAnywhere, Category = "Panel") FVector2D SmallCardPixels = FVector2D::ZeroVector;
	UPROPERTY(Config, EditAnywhere, Category = "Panel") float SmallCardGapPixels = 0.f;
	// Up to this many squads selected: small cards; more: one summary line per unit type.
	UPROPERTY(Config, EditAnywhere, Category = "Panel") int32 MaxSmallCards = 0;
	// Small cards wrap after this many, so a full row stays clear of the centred order bar (8 x 100 px would not).
	UPROPERTY(Config, EditAnywhere, Category = "Panel") int32 SmallCardsPerRow = 0;
	UPROPERTY(Config, EditAnywhere, Category = "Panel") float SummaryLinePixels = 0.f;
	// Width of the summary panel, so a line is at most this wide; text past it is cut with an ellipsis (hud.md 5.4).
	UPROPERTY(Config, EditAnywhere, Category = "Panel") float SummaryMaxWidthPixels = 0.f;
	// "Halted: contact" shows for this many sim steps after the event (hud.md 5.3).
	UPROPERTY(Config, EditAnywhere, Category = "Panel") int32 ContactHaltTicks = 0;
	// Two clicks on the same card within this many seconds: centre the camera on its leader.
	UPROPERTY(Config, EditAnywhere, Category = "Panel") float DoubleClickSeconds = 0.f;

	// Order bar (hud.md section 6.1).
	UPROPERTY(Config, EditAnywhere, Category = "Order bar") float ButtonHeightPixels = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Order bar") float ButtonPaddingPixels = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Order bar") float ButtonGapPixels = 0.f;

	// Cursor text offset from the hotspot (hud.md section 6.3).
	UPROPERTY(Config, EditAnywhere, Category = "Cursor") float CursorTextOffsetPixels = 0.f;

	// Capture points on the ground (hud.md 7.5, #129). The circle is world size; the outline and meter ring are lines.
	// A point nobody owns, and a meter leaning nowhere.
	UPROPERTY(Config, EditAnywhere, Category = "Points") FColor NeutralPointColour = FColor::Transparent;
	// Opacity of the owner's colour filling the circle, 0..1.
	UPROPERTY(Config, EditAnywhere, Category = "Points") float PointFillOpacity = 0.f;
	// The meter ring sits this fraction of the radius inside the outline.
	UPROPERTY(Config, EditAnywhere, Category = "Points") float MeterRingInset = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Points") float PointLinePixels = 0.f;
	// The outline flashes at this rate while the point is contested.
	UPROPERTY(Config, EditAnywhere, Category = "Points") float ContestedFlashHz = 0.f;
	// The point's chip and name (screen space) float this far above its centre (metres).
	UPROPERTY(Config, EditAnywhere, Category = "Points") float PointLabelUpMetres = 0.f;

	// Top bar (hud.md 9.1): full width, TopBarPixels tall, then a row of point chips.
	UPROPERTY(Config, EditAnywhere, Category = "Top bar") float TopBarPixels = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Top bar") float ChipRowPixels = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Top bar") FVector2D TicketBarPixels = FVector2D::ZeroVector;
	UPROPERTY(Config, EditAnywhere, Category = "Top bar") float ClockPixels = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Top bar") float ChipPixels = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Top bar") float ChipGapPixels = 0.f;
	// The clock turns red (BrokenColour) while fewer than this many sim steps remain.
	UPROPERTY(Config, EditAnywhere, Category = "Top bar") int32 ClockRedTicks = 0;
	// A bleeding side's ticket bar brightens for this long each time it loses tickets (real seconds).
	UPROPERTY(Config, EditAnywhere, Category = "Top bar") float BleedPulseSeconds = 0.f;

	// The toast feed (hud.md 9.2, #140): left edge, under the top bar, newest on top, MaxToasts at most; each lasts
	// ToastSeconds of real time, fading over the last ToastFadeSeconds; the same text again within ToastMergeSeconds is
	// one line ("x2"). An own squad is "under fire" on its first Shot or the first after UnderFireQuietTicks sim steps
	// without one; an enemy vehicle is "spotted" the first time or after EnemyVehicleUnspottedTicks steps unspotted.
	UPROPERTY(Config, EditAnywhere, Category = "Toasts") FVector2D ToastPixels = FVector2D::ZeroVector;
	UPROPERTY(Config, EditAnywhere, Category = "Toasts") float ToastTopPixels = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Toasts") int32 MaxToasts = 0;
	UPROPERTY(Config, EditAnywhere, Category = "Toasts") float ToastSeconds = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Toasts") float ToastFadeSeconds = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Toasts") float ToastMergeSeconds = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Toasts") int32 UnderFireQuietTicks = 0;
	UPROPERTY(Config, EditAnywhere, Category = "Toasts") int32 EnemyVehicleUnspottedTicks = 0;

	// Fog of war (hud.md 8, #139). Ghosts: an enemy squad's last known position, at GhostStartOpacity when just lost,
	// fading by GhostFadeOpacity over GhostFadeTicks sim steps, gone at GhostLifeTicks. A right click within
	// GhostPickPixels of one engages that squad.
	// An enemy squad's icon and ghost: a diamond in this box (hud.md 7.1: 22 x 22).
	UPROPERTY(Config, EditAnywhere, Category = "Fog") FVector2D EnemyFramePixels = FVector2D::ZeroVector;
	UPROPERTY(Config, EditAnywhere, Category = "Fog") float GhostStartOpacity = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Fog") float GhostFadeOpacity = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Fog") int32 GhostFadeTicks = 0;
	UPROPERTY(Config, EditAnywhere, Category = "Fog") int32 GhostLifeTicks = 0;
	UPROPERTY(Config, EditAnywhere, Category = "Fog") float GhostPickPixels = 0.f;
	// A tracer from a shooter the player cannot see is drawn only over this last stretch before its target (hud.md 8.3).
	UPROPERTY(Config, EditAnywhere, Category = "Fog") float TracerClipMetres = 0.f;
	// The ENGAGE cursor text (hud.md 6.3): this colour over a spotted enemy, dimmed to EngageDimOpacity over a ghost.
	UPROPERTY(Config, EditAnywhere, Category = "Fog") FColor EngageColour = FColor::Transparent;
	UPROPERTY(Config, EditAnywhere, Category = "Fog") float EngageDimOpacity = 0.f;
	// A squad card while every living man rides a carrier (transport.md 13): the panel colour laid over it at this opacity.
	UPROPERTY(Config, EditAnywhere, Category = "Transport") float AboardCardDim = 0.f;

	ContentionFog::FGhostRules GetGhostRules() const
	{
		return {GhostStartOpacity, GhostFadeOpacity, static_cast<uint32>(FMath::Max(0, GhostFadeTicks)),
			static_cast<uint32>(FMath::Max(0, GhostLifeTicks))};
	}

	// End-of-match banner (hud.md 9.3).
	UPROPERTY(Config, EditAnywhere, Category = "Banner") float BannerTitlePixels = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Banner") float BannerReasonPixels = 0.f;

	// Soldier side tint (#380): the model soldiers' camouflage melts into the ground at RTS distance, so a living
	// soldier wears an overlay of his side's colour (data/factions.json) that fades in with camera depth, from nothing
	// at SoldierTintNearMetres to full at SoldierTintFarMetres: SoldierTintOpacity over the body plus up to
	// SoldierTintRimOpacity toward the silhouette's edge, at SoldierTintGlow screen brightness (1 ~ the colour at full
	// brightness, whatever the lighting). Close up he is the plain model.
	// SoldierTintTopOpacity (#659) adds a side-coloured cap on the up-facing surfaces (helmet, shoulders, pack: what an
	// overhead camera sees) so the side reads at range while the camouflage stays visible on the rest of the body.
	UPROPERTY(Config, EditAnywhere, Category = "Soldiers") float SoldierTintNearMetres = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Soldiers") float SoldierTintFarMetres = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Soldiers") float SoldierTintOpacity = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Soldiers") float SoldierTintRimOpacity = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Soldiers") float SoldierTintTopOpacity = 0.f;
	UPROPERTY(Config, EditAnywhere, Category = "Soldiers") float SoldierTintGlow = 0.f;

	// Empty if the settings are usable; otherwise what is wrong with them.
	FString Validate() const;
};
