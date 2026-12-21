#pragma once

#include "CoreMinimal.h"
#include "ContentionCrossingHud.h"
#include "ContentionDrillHud.h"
#include "ContentionHudModel.h"
#include "ContentionSelection.h"
#include "GameFramework/HUD.h"

#include "ContentionHUD.generated.h"

class AContentionBattleView;
class UContentionHudSettings;
class UContentionSimSubsystem;
namespace simcore
{
class World;
struct CombatEvent;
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
		PointChip,   // a capture point's chip on the top bar (#129): Point has the point
		Toast,       // a line of the toast feed (#140): Jump has where it centres the camera, if anywhere
	};
	EKind Kind = EKind::None;
	TArray<uint32> Squads;
	ContentionHud::EOrderButton Button = ContentionHud::EOrderButton::Count;
	uint32 Point = 0;
	TOptional<FVector2f> Jump; // sim metres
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

	// What the player HUD drew at this viewport pixel on the last frame (topmost first: bar, panel, icons). Enemy icons
	// and ghosts are not in it (a left click there selects in the world as if they were not drawn): see below.
	FContentionHudHit HitTest(FVector2D Pixel) const;
	// The enemy squad whose icon (a spotted squad, hud.md 7.1) was drawn at this pixel on the last frame, or INDEX_NONE.
	int32 PickEnemyIcon(FVector2D Pixel) const;
	// The enemy squad whose ghost (hud.md 8.2) was drawn within GhostPickPixels of this pixel on the last frame (the
	// nearest), or INDEX_NONE.
	int32 PickGhost(FVector2D Pixel) const;
	// The newest toast's jump point (hud.md 9.2: Space), if a toast is showing and it has one.
	TOptional<FVector2f> NewestToastJump() const { return Toasts.NewestJump(); }

private:
	// A ground ring around Where (world, cm), seen in perspective: RadiusPixels wide on screen, at least MinRadiusCm.
	void DrawGroundRing(const FVector& Where, float RadiusPixels, float MinRadiusCm, const FLinearColor& Colour,
		float Thickness = 2.f);
	// Line between two world points; skipped if either is behind the camera. Dashed: DashPixels on, GapPixels off.
	void DrawWorldLine(const FVector& A, const FVector& B, const FLinearColor& Colour, float DashPixels = 0.f,
		float GapPixels = 0.f, float Thickness = 2.f);
	// The same between two screen points. Dashed: DashPixels on, GapPixels off.
	void DrawScreenLine(FVector2D From, FVector2D To, const FLinearColor& Colour, float Thickness, float DashPixels = 0.f,
		float GapPixels = 0.f);
	float CmPerPixelAt(const FVector& Where) const;
	void DrawSelection();
	// Whose man is this (drills.md 10 H-1, #840): a 1 px ground ring under every living member of each selected squad
	// (selection green) and of the hovered own squad (white), and a 1 px line from a straggler's ring (more than 25 m
	// from his leader) to the squad icon's anchor.
	void DrawMemberRings(const class AContentionPlayerController& PC, const class AContentionBattleView& View,
		const UContentionSimSubsystem& Sim);
	void DrawMoveLines(const class AContentionPlayerController& PC, const simcore::World& World);
	// Right button held on ground (#911): a ghost per man where he would halt, coloured by cover rank (green heavy, yellow
	// light, red none, blue hidden), a shield at each squad that would be in cover, the facing arrow and, for several
	// squads, the line they spread along; for a vehicle, the approach cue (#1257): its route, red where an enemy the
	// player has spotted would see it. Reads the controller's preview, which reads the sim; draws only.
	void DrawOrderPreview(const class AContentionPlayerController& PC, const class AContentionBattleView& View);
	void DrawDragBox();
	// Firing arcs (arcs.md 10, #930, ContentionHUDArcs.cpp): the selected teams' fans (H-3), vehicles' guard chevrons (H-2),
	// a selected mortar's laid sector (H-6), the Face cursor's fan (H-8) and the drag ghost's (H-7).
	// All bearings are the sim's reads. DrawArcCursorText: RE-LAY n s (H-6) and SET UP n s (H-8) by the cursor.
	void DrawArcs(const class AContentionPlayerController& PC, const class AContentionBattleView& View,
		const UContentionSimSubsystem& Sim);
	void DrawArcCursorText(const class AContentionPlayerController& PC, const UContentionSimSubsystem& Sim);
	void DrawGhostArcs(const class AContentionPlayerController& PC, const class AContentionBattleView& View,
		const UContentionSimSubsystem& Sim);
	void DrawArcFan(const class AContentionBattleView& View, FVector2f Centre, FVector2f Bearing, float ArcDeg, float RangeM,
		const FLinearColor& Colour);
	void DrawGuardChevron(const class AContentionBattleView& View, FVector2f At, FVector2f Bearing, const FLinearColor& Colour);
	// H-6: a mortar's laid sector seen from its tube: tinted between MinM and MaxM, edges dashed from the tube to MaxM.
	void DrawLaySector(const class AContentionBattleView& View, FVector2f Tube, FVector2f Lay, float HalfDeg, float MinM,
		float MaxM, const FLinearColor& Colour);
	void DrawDashedGroundRay(const class AContentionBattleView& View, FVector2f From, FVector2f Dir, float LengthM,
		const FLinearColor& Colour, float Thickness);
	FLinearColor SideColour(uint32 OwnerPlayer) const;
	// H-4: the ring round a listed team's icon, Fill 0..1 of the way round from the top.
	void DrawSetUpRing(const FBox2D& Rect, float Fill, const FLinearColor& Colour);
	// Breaching (engineers.md 13, #450): the facade cell a click would aim at while a Breach is armed, the cell each
	// selected squad's breach is aimed at, and the countdown over each own charge.
	void DrawBreach(const class AContentionPlayerController& PC, const class AContentionBattleView& View,
		const simcore::World& World);
	// Smoke armed (combat.md 6.8, #197): at the cursor, a disc for each selected squad that would get an order (a grenade's,
	// a vehicle's three, a mortar's with its scatter ring): white when one would accept, else red.
	void DrawSmokePreview(const class AContentionPlayerController& PC, const class AContentionBattleView& View,
		const UContentionSimSubsystem& Sim);
	// Fire mission (indirect-fire.md 9, #188): while armed, the selected squads' min and max range rings and the cursor's
	// reticle (white in range, red out of it); always, for each selected squad with a mission, a dashed circle of the
	// scatter at P in the squad's faction colour and a line from the tube to P.
	void DrawFireMission(const class AContentionPlayerController& PC, const class AContentionBattleView& View,
		const UContentionSimSubsystem& Sim);
	// The last 40 steps of a round in flight: a pulsing ring of the blast's outer radius at I (own rounds always, enemy
	// rounds only near an own soldier).
	void DrawIncomingRings(const class AContentionBattleView& View, const UContentionSimSubsystem& Sim);
	// A circle on the ground at Centre (sim metres), RadiusM wide, following the terrain. Dashed: every other segment.
	void DrawGroundCircle(const class AContentionBattleView& View, FVector2f Centre, float RadiusM, const FLinearColor& Colour,
		bool bDashed = false);
	// A refused order (OrderDropped, #123): a short red ring at the squad's leader.
	void DrawOrderDrops(const UContentionSimSubsystem& Sim, const class AContentionBattleView& View);
	void DrawCellBox(const class AContentionBattleView& View, int32 CellX, int32 CellY, const FLinearColor& Colour);

	// Player HUD (#138), ContentionHUDPlayer.cpp.
	struct FSquadView; // one own squad as the HUD shows it this frame
	bool LoadHudSettings();
	void RefreshIdentity(const UContentionSimSubsystem& Sim);
	void BuildSquadViews(const UContentionSimSubsystem& Sim, TArray<FSquadView>& Out) const;
	// Fog of war (#139, hud.md 7.1 and 8): enemy squads with a spotted member, and ghosts where the others were last seen.
	void BuildEnemyViews(const UContentionSimSubsystem& Sim, TArray<FSquadView>& Out) const;
	void DrawGhosts(const UContentionSimSubsystem& Sim);
	// The Engage line (hud.md 7.3, #122): from each selected squad's leader to its focus squad's enemy icon, else its ghost.
	void DrawEngageLines(const UContentionSimSubsystem& Sim);
	// A diamond (APP-6 hostile) inscribed in Rect: filled in Fill unless its alpha is 0, outlined in Line.
	void DrawDiamond(const FBox2D& Rect, const FLinearColor& Fill, const FLinearColor& Line, float Thickness);
	void DrawPlayerHud();
	void DrawIcons(const TArray<FSquadView>& Squads);
	// Strategic zoom (#330, campaign-battles.md 11): the same squads as 28 px symbols, merged under 24 px. Replaces DrawIcons
	// while the camera is at or above StrategicHeightMetres.
	void DrawSymbols(const TArray<FSquadView>& Squads);
	// A rectangle, or a diamond inscribed in Rect, drawn as dashes (a ghost at the strategic zoom).
	void DrawDashedFrame(const FBox2D& Rect, bool bDiamond, const FLinearColor& Colour, float Thickness);
	void DrawPanel(const TArray<FSquadView>& Squads);
	void DrawBigCard(const FSquadView& Q, FVector2D TopLeft);
	void DrawSmallCard(const FSquadView& Q, FVector2D TopLeft);
	void GreyIfAboard(const FSquadView& Q, const FBox2D& Card); // transport.md 13
	FString CarrierName(uint32 Carrier) const;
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
	// A vehicle's damage marks (#151) as a row of small signs, centred on and standing on BottomCentre: struck-out
	// tracks (immobilised), a struck-out barrel (gun out), a zigzag (shaken). Nothing for a sound vehicle.
	void DrawVehicleMarks(const ContentionHud::FVehicleMarks& Marks, FVector2D BottomCentre);
	void DrawCoverPip(ContentionHud::ECoverPip Pip, FVector2D LeftCentre);
	void DrawCoverDots(const class AContentionBattleView& View, const TArray<FSquadView>& Squads);
	// Drills on the ground (drills.md 10 H-5, H-6, H-8, #840), under the icons: a small red cross at the feet of each wounded
	// man (own, and enemy ones the player is shown; not at the strategic zoom) and a 1 px white line between a dragger and
	// the man he drags.
	void DrawDrillGround(const UContentionSimSubsystem& Sim);
	// Where the contact is (drills.md 10 H-3, #840), over the icons: for each own squad within ContactShowSeconds of its
	// last ContactReact, a red ring on the spotted enemy near the contact point and a line to it from the squad's icon,
	// else a red bearing wedge with "?" around the icon. Never the unseen point itself (hud.md 8.1).
	void DrawContactMarks(const UContentionSimSubsystem& Sim, const TArray<FSquadView>& Squads);
	// The SCREEN option's cloud glyph left of an own icon (drills.md 10 H-7), centred on RightCentre's left; flashing after
	// a drill throw.
	void DrawScreenGlyph(FVector2D RightCentre, bool bFlash);
	void DrawBoundGlyph(FVector2D Centre);
	void DrawBoundMarks(const UContentionSimSubsystem& Sim);
	// The icon rect drawn this frame for squad Q (own icons, or enemy icons), if any.
	TOptional<FBox2D> IconRectOf(uint32 Squad, bool bEnemy) const;
	void DrawBox(const FBox2D& Rect, const FLinearColor& Colour, float Thickness);
	// Text Px reference pixels tall at (X, Y) = its top left; returns its width in screen pixels.
	float DrawTextPx(const FString& Text, float X, float Y, float Px, const FLinearColor& Colour);
	FVector2D TextSizePx(const FString& Text, float Px) const;
	FLinearColor StateColour(ContentionHud::ESquadState State) const;
	float Px(float ReferencePixels) const { return ReferencePixels * Scale; }

	// Victory HUD (#129, hud.md 7.5 and 9), ContentionHUDVictory.cpp: capture points on the ground, the top bar with
	// tickets, clock and point chips, the toasts (point toasts, vehicle damage lines), the end-of-match banner. Reads
	// simcore's victory API and, for the vehicle lines, its VehicleDamaged / CrewBailed events.
	void DrawVictory(const UContentionSimSubsystem& Sim);
	void TakeMatchEvents(UContentionSimSubsystem& Sim);
	void DrawPointMarkers(const UContentionSimSubsystem& Sim);
	void DrawTopBar(const simcore::World& World);
	void DrawToasts();
	// The feed's own news (#140, ContentionToasts.h): own squads under fire, broken, rallied, lost; enemy vehicles
	// spotted; enemy squads destroyed in sight. Worded here (squad names, enemy class words) and pushed with their jump.
	void TakeToastNews(UContentionSimSubsystem& Sim, float Now);
	// One line on the feed with the shipped limits (MaxToasts, ToastMergeSeconds).
	void PushToast(const FString& Text, const FLinearColor& Colour, float Now, TOptional<FVector2f> Jump);
	// The centre of a building's cells (sim metres), the jump point of its toasts; unset for a bad index.
	TOptional<FVector2f> BuildingCentre(const simcore::World& World, uint32 Building) const;
	// The feed lines of a VehicleDamaged or CrewBailed event (#151): own vehicles by name, enemy ones by class and
	// only while the local side sees them.
	void TakeVehicleEvent(const UContentionSimSubsystem& Sim, const simcore::CombatEvent& Event, float Now);
	// A Breached event (#450): "<squad>: breach blown" for ours, "Wall breached" for an enemy one the player saw.
	void TakeBreachEvent(const UContentionSimSubsystem& Sim, const simcore::CombatEvent& Event, float Now);
	// A building collapsing under an own garrison (buildings.md 19.11): "<building> collapsed" (yellow) and, for each own
	// squad that lost men to it, "<squad> lost N men in the collapse" (red). The subsystem finds them in the step.
	void TakeCollapseNews(UContentionSimSubsystem& Sim, float Now);
	// An own squad all inside a building ("Rifle Squad 2 entered the church", white) or out of it after breaking ("... left
	// the church", yellow): buildings.md 13. The subsystem decides which events are news.
	void TakeGarrisonNews(UContentionSimSubsystem& Sim, float Now);
	// Building fire toasts (building-fire.md 12, #1035): "<building> is on fire" (yellow) when own men were inside or the building
	// is on screen; "<squad> driven out by fire" (red) for each own squad its stage 2 drove out.
	void TakeFireNews(UContentionSimSubsystem& Sim, float Now);
	void DrawBanner(const simcore::World& World);
	// The crossing test (crossing.md 7, #1257), ContentionHUDCrossing.cpp: the exit zone on the ground, the listed wounded
	// men's countdowns and the listed vehicle's marker (under the icons), and the objective panel under the top bar.
	void DrawCrossingGround(const UContentionSimSubsystem& Sim);
	void DrawCrossingPanel(const simcore::World& World);
	FLinearColor CrossingMarkColour(const ContentionCrossingHud::FWoundedMark& Mark) const;
	// The building badge over each roof (buildings.md 13 and 19.11), ContentionHUDBuildings.cpp: damage pips for states 1
	// to 3, the count of an own garrison against its current capacity (red when over), a mark for a holed face. A ruin has
	// none. Under the squad icons.
	void DrawBuildingBadges(const UContentionSimSubsystem& Sim);
	// The debug overlay's line per building (ContentionOverlay::Buildings): index, kind, D, SP and state.
	void DrawBuildingOverlay();
	// The smoke overlay (ContentionOverlay::Smoke, combat.md 6.8): a tint on every cell with smoke(c) > 0, alpha = smoke(c).
	// bDust: the dust overlay (ContentionOverlay::Dust, weather.md 7.5) instead, dust(c) of the blast dust clouds.
	void DrawSmokeCells(bool bDust = false);
	// The AI overlay (ContentionOverlay::Ai, #209, opponent-ai.md 9): from each commander's intent(), whatever the fog.
	void DrawAiIntent();
	// A point's chip (initial in a disc of its owner's colour, meter ring, flashing while contested) centred at Centre,
	// with its name to the right if bName. Returns the box it covers.
	FBox2D DrawPointChip(const simcore::World& World, uint32 Point, FVector2D Centre, bool bName);
	// Screen-space polygon pieces for the chips and the ground circles.
	void FillPolygon(TConstArrayView<FVector2D> Ring, FVector2D Centre, const FLinearColor& Colour);
	void DrawPolyline(TConstArrayView<FVector2D> Points, const FLinearColor& Colour, float Thickness, bool bClosed);
	FLinearColor SideColour(const simcore::World& World, int32 Side) const; // 0 = A, 1 = B
	FLinearColor PointColour(const simcore::World& World, simcore::PointOwner Holder) const; // grey if none
	int32 LocalSide(const simcore::World& World) const;                    // 0, 1, or INDEX_NONE (a spectator)
	bool IsContestedFlashOn() const;

	int32 VictoryBattle = 0;     // battle serial the toasts and pulses below belong to
	// Drills (#840): when each squad's contact mark started showing, and when its SCREEN glyph stops flashing (real time,
	// by squad). Reset with the toasts on a new battle.
	ContentionDrillHud::FContactClock ContactClock;
	TArray<float> ScreenFlashUntil;
	// Arcs (#930): the bearing each selected team's fan is drawn at (it turns to the sim's at the men's pace, H-5), by squad,
	// and when each squad's icon stops flashing after an ArcReaim (real time).
	TMap<uint32, float> ArcShownDeg;
	int32 ArcShownBattle = 0;
	TArray<float> ReaimFlashUntil;
	ContentionHud::FToastFeed Toasts;
	uint32 SeenTickets[2] = {0, 0};
	float PulseUntil[2] = {0.f, 0.f}; // real time a side's ticket bar stops pulsing

	// Debug overlays (#14), ContentionHUDOverlays.cpp.
	void DrawOverlays();
	void DrawSquadLabels();
	void DrawSpotting();
	void DrawLineOfSight();
	void DrawGridCells();
	void DrawSimTime();
	// Text centred on a world point, DownPixels lower on screen; skipped if it is behind the camera.
	void DrawWorldText(const FString& Text, const FVector& Where, const FLinearColor& Colour, float DownPixels = 0.f);

	const UContentionHudSettings* HudSettings = nullptr; // null if the config is invalid: no player HUD
	bool bHudSettingsChecked = false;
	float Scale = 1.f; // viewport height / reference height, this frame

	// Squad identity (hud.md 4), worked out once per battle.
	int32 IdentityBattle = 0;
	TArray<ContentionHud::FSquadName> Names; // by squad index
	TArray<ContentionHud::FGlyph> Glyphs;    // by squad index
	TArray<ContentionHud::FGlyph> SymbolGlyphs; // by squad index: StrategicGlyphFor, for the strategic symbols
	bool bStrategic = false;                 // this frame: the camera is at the strategic zoom
	TArray<FLinearColor> PlayerColours;      // by player id
	TArray<FString> PlayerShortIds;          // by player id ("ADC")

	// Hit areas drawn this frame, topmost last.
	struct FHitArea
	{
		FBox2D Rect;
		FContentionHudHit Hit;
	};
	TArray<FHitArea> Hits;
	TArray<FHitArea> EnemyIconHits;                   // enemy icons drawn this frame
	TArray<ContentionSelection::FScreenMark> GhostHits; // ghost centres drawn this frame, in squad order
};
