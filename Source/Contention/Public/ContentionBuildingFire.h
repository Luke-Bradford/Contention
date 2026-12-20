#pragma once

#include "CoreMinimal.h"

// A building on fire as the player sees it (#1035, docs/design/building-fire.md 12). The sim decides everything: whether and
// when a building caught (buildingFireTick), its stage (buildingFireStage: 1 burning, 2 untenable, 3 fallen, 4 out), its fire
// points and its smoke cloud (smokeClouds(), source Fire). These are the pure rules the presentation draws it by: how much of
// each part of the fire shows at a stage, where the windows are, the HUD's words and countdown, the toasts of one step, and the
// roof contract of 8 (from stage 3 every roof cell is drawn gone). Tested in ContentionBuildingFireTests.cpp. Nothing here is
// read back by the sim (CLAUDE.md rule 3).
namespace ContentionBuildingFire
{
// building-fire.md 6: the stages of World::buildingFireStage.
constexpr int32 StageNone = 0;
constexpr int32 StageBurning = 1;
constexpr int32 StageUntenable = 2;
constexpr int32 StageFallen = 3;
constexpr int32 StageOut = 4;

// On fire: stages 1 to 3 (World::buildingOnFire). Stage 4 is out: smouldering, no flame.
CONTENTION_API bool OnFire(int32 Stage);

// --- The look (until vfx.json carries a building_fire block, these defaults) ----------------------------------------------

// Presentation numbers. Seconds and metres are cosmetic: none of them changes when a stage begins (the sim's ages do).
struct FLook
{
	float WindowSpacingM = 3.f;  // one window anchor every this many metres along a face, centred in the face
	float WindowOutsetM = 0.4f;  // anchors sit this far out of the wall line (flames lick out of the window, not inside the wall)
	float FirstFlamesS = 12.f;   // stage 1: the first flames grow over this long
	float FirstFlameShare = 0.3f; // stage 1: the share of windows alight at full first flames (2: all)
	float SmoulderS = 120.f;     // stage 4: the grey thread dies away over this long, then nothing is drawn
	// The flames' and smoke's rates per anchor (puffs or glows per second at level 1).
	float WindowSmokePerS = 0.35f;
	float RoofSmokePerS = 0.5f;
	float FlamesPerS = 3.f;
	float FlameM = 2.2f;         // a window flame's size at level 1 (a roof flame is RoofFlameScale times it)
	float RoofFlameScale = 1.8f;
	float SmokeM = 2.5f;         // a smoke puff's size at birth; it grows SmokeGrow times
	float SmokeGrow = 3.f;
	float SmokeLifeS = 8.f;
	float SmokeRiseMps = 3.f;
	// The column over the cloud's centre: drawn freely above the ground (the sim's smoke does not block above it, 9).
	float ColumnPerS = 2.f;
	float ColumnM = 6.f;
	float ColumnGrow = 3.5f;
	float ColumnLifeS = 16.f;
	float ColumnRiseMps = 4.5f;  // the column stands about ColumnLifeS x this tall; #1106's volume column rises (and lifts off) at it
	float ColumnSkylight = 1.f;  // #1106: the volume column's ambient gain (ROOF_SMOKE.md: start at 1 in daylight)
	// The roof falls in (stage 3 begins): a burst of sparks over the roof.
	int32 FallSparks = 90;
	float FallSparkSpeedCm = 900.f;
	// Ground light from the flames (as the burning wrecks of #907): this much of the wreck fire's light at level 1.
	float LightScale = 1.6f;
	// Ground smoke over the cloud's cells (combat.md 6.13, darker than the built smoke): colour, dome height, opacity cap.
	FLinearColor GroundSmokeColour = FLinearColor(0.16f, 0.15f, 0.14f);
	float GroundSmokeTopM = 9.f;
	float GroundSmokeMaxAlpha = 0.95f;
	// Smoke colours: the dark smoke of a working fire, the grey of a smoulder; flames.
	FLinearColor SmokeColour = FLinearColor(0.08f, 0.075f, 0.07f);
	FLinearColor SmoulderColour = FLinearColor(0.3f, 0.29f, 0.27f);
	FLinearColor FlameColour = FLinearColor(1.f, 0.45f, 0.12f);
	// The burnt look's fallback (8): from stage 3 a ruin kit slot wears Codex's burnt material (#1073, ContentionRuinFire); every
	// other slot's tint is multiplied by this, and a slot with neither (a kit slot whose burnt material is not imported, or with
	// Contention.BurntRuin 0) is drawn flat in CharColour instead.
	FLinearColor CharTint = FLinearColor(0.28f, 0.26f, 0.25f);
	FLinearColor CharColour = FLinearColor(0.05f, 0.045f, 0.04f);
	// The fire's body over the footprint (#1207, FlameCoverAt): flame points at least FlamePointSpacingM apart over the building's
	// cells, at most MaxFlamePoints; by the end of stage 2 VentShare of them vent through the standing roof at VentHeat; from the
	// fall every one burns at full heat until the last DieDownS of stage 3, when the heat falls to nothing and the share to
	// DieDownShare. The hull fire volume's black smoke is BodySmoke times its heat on the first SmokePoints points (where the fire
	// began; the others are flame only, which the volume draws far cheaper: no column to march), and the volume is drawn
	// BodyVolumeScale times a wreck's (about its fuel point): a burning building's flames stand taller and wider than a vehicle's.
	float FlamePointSpacingM = 4.f;
	int32 MaxFlamePoints = 6;
	float VentShare = 0.34f;
	float VentHeat = 0.55f;
	float DieDownS = 90.f;
	float DieDownShare = 0.2f;
	float BodySmoke = 0.5f;
	int32 SmokePoints = 2;
	float BodyVolumeScale = 1.3f;
};

// How much of each part of a building's fire shows, 0..1 each (12: "per stage").
struct FLevels
{
	float WindowSmoke = 0.f; // smoke out of the windows (1, less from 2)
	float WindowFlame = 0.f; // flames at the windows: the first few in 1, every window from 2
	float FlameShare = 0.f;  // the share of the windows alight (stage 1's first flames are a few of them)
	float RoofSmoke = 0.f;   // smoke through the roof (1, 2)
	float RoofFlame = 0.f;   // flames through the roof (3)
	float Column = 0.f;      // the dark column's strength (the cloud's density scales it further)
	float Smoulder = 0.f;    // stage 4's grey thread
	float Light = 0.f;       // light from the flames on the ground
};

// The levels at Stage, StageAgeS seconds after that stage began (the caller derives it from the sim's tick and t_i, so a loaded
// game draws the same). Stage 0 or out of range: all zero.
CONTENTION_API FLevels LevelsAt(int32 Stage, float StageAgeS, const FLook& Look);

// When Stage begins, in seconds after ignition, from the fire class's ages (building_fire.<class>): 0, untenable_s, fall_s,
// burn_s; 0 for any other stage.
CONTENTION_API float StageStartS(int32 Stage, int32 UntenableS, int32 FallS, int32 BurnS);

// --- How much flame a burning building shows (#1207) -------------------------------------------------------------------------

// The one rule for the fire's body over the footprint, from the sim's fire state alone (its stage and the age since t_i against
// its class's ages), whatever roof, shell, kit or model is drawn. Heat: the flame's strength, 0..1. Share: how much of the
// footprint burns, 0..1 of its flame points (FlamePoints), lit in their order. Stage 1 has none (the fire is inside: smoke and the
// windows' first flames); stage 2 vents through the roof, growing to Look.VentShare at Look.VentHeat; the fall (stage 3) sets the
// whole footprint alight at full heat; the last Look.DieDownS of stage 3 (at most half of it) the heat dies to 0 and the share to
// Look.DieDownShare; stage 4 has none (the smoulder). AgeS outside the fire, a bad stage or bad ages: none.
struct FFlameCover
{
	float Heat = 0.f;
	float Share = 0.f;
	bool IsEmpty() const { return !(Heat > 0.f) || !(Share > 0.f); }
};
CONTENTION_API FFlameCover FlameCoverAt(int32 Stage, float AgeS, float UntenableS, float FallS, float BurnS, const FLook& Look);
// Flame point Rank's own heat of Points (0 dark): the cover's heat, faded in and out over its step of the share (Share x Points
// passing Rank), so points light and go dark one by one.
CONTENTION_API float PointHeat(const FFlameCover& Cover, int32 Rank, int32 Points);
// When flame point Rank of Points lights, in seconds after ignition (FlameCoverAt's share passing Rank): during stage 2 for the
// vents, at the fall for the rest.
CONTENTION_API float PointLitAtS(int32 Rank, int32 Points, float UntenableS, float FallS, const FLook& Look);
// The flame points of a footprint from its cells' centres (sim metres, the sim's buildingInfo(b).cells): the cell nearest the
// centroid first, then each time the cell farthest from every point kept (the lowest index on a tie), while it is at least SpacingM
// from them, at most MaxPoints. Indices into CellsM in that order, which is the order they light in: the fire spreads from the
// middle out to the ends. No cells or MaxPoints < 1: none.
CONTENTION_API TArray<int32> FlamePoints(TConstArrayView<FVector2f> CellsM, float SpacingM, int32 MaxPoints);
// What a log line says of the drawn fire: the points alight and the heat in tenths; a change of either is a change of level.
CONTENTION_API FIntPoint DrawnLevel(const FFlameCover& Cover, int32 Points);

// --- Where the fire shows ---------------------------------------------------------------------------------------------------

// A window anchor: its point on the ground plane (sim metres, already moved out of the wall) and the face's outward normal.
struct FWindow
{
	FVector2f AtM = FVector2f::ZeroVector;
	FVector2f Normal = FVector2f::ZeroVector;
	int32 Face = 0;
};
// The window anchors of a footprint (either winding): along each edge, floor(length / SpacingM) anchors (at least one on an edge
// of SpacingM / 2 or more, none on a shorter one), spread evenly with half a step at each end, each moved OutsetM along the edge's
// outward normal. Fewer than 3 points or SpacingM <= 0: none.
CONTENTION_API TArray<FWindow> WindowPoints(TConstArrayView<FVector2f> Polygon, float SpacingM, float OutsetM);

// A window's fire at a pane of glass the building draws (#1231): a procedural window's frame (#1105) or a run-20 model's Window_
// socket (#1226, #1231; ContentionGarrisonWindows::PaneFromSocket). The #1073 flame's foot is a quarter up the glass and OutsetM out
// of it (world cm), its smoke starts SmokeLiftCm over the foot, Out is the glass's outward unit normal (world). Cube and Ratio are
// Codex's M_HearthPane (ContentionHearth::Panel over the glass, its frame +X along the wall, +Y out, +Z up from the bottom of the
// glass's midpoint); Cube stays the identity when Panel has none (a non-positive size), so HearthDraws falls back to the flame.
struct FGlassFire
{
	FVector Foot = FVector::ZeroVector;
	FVector Smoke = FVector::ZeroVector;
	FVector Out = FVector::ZeroVector;
	FTransform Cube = FTransform::Identity;
	FVector2f Ratio = FVector2f::UnitVector;
};
// Glass: the pane's centre on the wall (sim metres), its bottom (world cm), width, height (m) and outward direction (sim; normalised
// here). SideM and AboveM are a frame's free wall margins (Panel's); a model's socket is the glass alone (0, 0).
CONTENTION_API FGlassFire GlassFire(FVector2f AtM, float BottomCm, FVector2f OutM, float WidthM, float HeightM, float SideM, float AboveM,
	float OutsetM, float SmokeLiftCm);

// Whether window I of a building (stable cosmetic Seed) is alight when Share of its windows are: a fixed order per building, so
// the same windows burn first and the set only grows as the share does.
CONTENTION_API bool WindowAlight(uint32 Seed, int32 Window, float Share);
// The window's rank in [0, 1): WindowAlight is true once Share passes it (#1105 reads it for when a window lit).
CONTENTION_API float WindowRank(uint32 Seed, int32 Window);

// The cell of the fire cloud's centre (building-fire.md 9): (floor((xmin + xmax) / 4), floor((ymin + ymax) / 4)) of the
// footprint's bounding box in sim metres. The column rises from that cell's centre.
CONTENTION_API FIntPoint CloudCentreCell(TConstArrayView<FVector2f> Polygon);

// --- The roof contract (8) --------------------------------------------------------------------------------------------------

// From stage 3 every roof cell is drawn gone, whatever roofState says.
CONTENTION_API bool RoofGone(int32 Stage);

// --- The HUD (12) -----------------------------------------------------------------------------------------------------------

// The badge's flame: on a building on fire (fire is seen by both sides, like smoke).
CONTENTION_API bool ShowsFlame(int32 Stage);
// Whole seconds until stage 2, rounded up, never below 0: the sim's tick against t_i + untenable_s x 20.
CONTENTION_API int32 SecondsToUntenable(int64 Tick, int64 FireTick, int32 UntenableS, int32 TicksPerSecond);
// The countdown shows on an own garrison's building in stage 1.
CONTENTION_API bool ShowsCountdown(int32 Stage, int32 OwnInside);
CONTENTION_API FString CountdownText(int32 Seconds); // "OUT IN 20 s"
// The Garrison cursor over a building on fire.
CONTENTION_API FString OnFireCursorText(); // "ON FIRE"
// Toasts: "village_house_1 is on fire" (yellow) and "Rifle Squad 2 driven out by fire" (red).
CONTENTION_API FString OnFireText(const FString& Building);
CONTENTION_API FString DrivenOutText(const FString& Squad);
// The debug overlay's part: "F 12/20 fire 0" (fire points over the class's ignite_points, the stage); empty for a building that
// cannot burn (ignite_points 0: class none, or fire off).
CONTENTION_API FString DebugText(int32 FirePoints, int32 IgnitePoints, int32 Stage);

// One building's fire news of one sim step (12): it caught (stage 1), or its garrison was driven out (stage 2).
struct FFireNews
{
	uint32 Building = 0;
	int32 Stage = 0;
	bool bOwnInside = false;   // own men were inside before the step (the "on fire" toast always shows then)
	TArray<uint32> DrivenOut;  // stage 2: the own squads that held it (entering or in) before the step and are leaving it now, ascending
};
// A squad of the local side that held a building before the step (Entering or Garrisoned).
struct FHeld
{
	uint32 Squad = 0;
	uint32 Building = 0;
};
// The news of one step from its BuildingFire events (Building, Stage), in event order: stage 1 and 2 only (3 and 4 are drawn, not
// told). OwnGarrisonBefore[b] != 0 when own men were in b before the step; HeldBefore the own squads that held a building then;
// HasLeft(Squad, Building) whether that squad was driven out of that building in the step (DrivenOut).
CONTENTION_API TArray<FFireNews> FireNewsOfStep(TConstArrayView<TPair<uint32, int32>> FireEvents, TConstArrayView<uint8> OwnGarrisonBefore,
	TConstArrayView<FHeld> HeldBefore, TFunctionRef<bool(uint32 Squad, uint32 Building)> HasLeft);
// A squad that held a building before the step, after it: driven out when it no longer holds it (Entering or Garrisoned there)
// and still has a living man. The sim's drive-out starts the exit (Exiting), and a man at the door can be out within the same step.
CONTENTION_API bool DrivenOut(bool bStillHolds, bool bAlive);
} // namespace ContentionBuildingFire
