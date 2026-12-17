#pragma once

#include "ContentionUnitArt.h"
#include "CoreMinimal.h"
#include "simcore/world.h"

// Pure helpers for the firing-arc presentation (docs/design/arcs.md section 10, #930): the fan and its edges, the guard
// chevron, the set-up ring and its words, the mortar lay test and cursor words, and the gun-yaw interpolation. Everything
// here reads values the sim already decided (squadArc, squadSetUp, squadLay, soldierGunYaw, soldierGuard, unitArc) and never
// feeds anything back (CLAUDE.md rule 3). The sim alone decides who may fire where; these only show it.
namespace ContentionArcs
{
// arcs.md 10 H-3: the fan is filled to this far, its edges are dashed to the weapon's range.
inline constexpr float FanFillMetres = 40.f;
// H-2: the guard chevron's distance from the vehicle.
inline constexpr float GuardChevronMetres = 12.f;
// Fill 15 %, edges and chevron brighter (H-3, H-2).
inline constexpr float FanFillAlpha = 0.15f;
inline constexpr float GuardAlpha = 0.5f;
// H-5: the icon flash after an ArcReaim, seconds.
inline constexpr float ReaimFlashSeconds = 1.0f;
// H-6: a selected mortar's laid sector is tinted between its min and max range, a little fainter than a fan (it can fill
// the screen; 8 % was lost on the field textures at 150 m).
inline constexpr float LayFillAlpha = 0.14f;
// The tint is drawn in rings that grow by at least this ratio, at most LayBandMaxRings of them (a 200 m to 8 km band is
// about 17 rings), so near rings stay small enough to follow the ground and far ones stay few.
inline constexpr float LayBandRatio = 1.25f;
inline constexpr int32 LayBandMaxRings = 24;

// A sim-plane vector turned by Degrees (counter-clockwise looking at the map from above, x east and y north).
CONTENTION_API FVector2f Turned(FVector2f V, float Degrees);

// Points on the arc of radius RadiusM, from the edge at -ArcDeg/2 to the edge at +ArcDeg/2 about Bearing, Steps + 1 of
// them (Steps >= 1). Empty for a bearing with no length, an arc that is not in (0, 360) or a non-positive radius: 360 is
// "no cone" and draws nothing (arcs.md 2).
CONTENTION_API TArray<FVector2f> ArcPoints(FVector2f Centre, FVector2f Bearing, float ArcDeg, float RadiusM, int32 Steps);

// arcs.md 5.1: To is inside the arc about Bearing seen from From; the edge counts as inside (a hair of float slack).
CONTENTION_API bool InArc(FVector2f From, FVector2f To, FVector2f Bearing, float ArcDeg);

// The shortest signed turn from one bearing in degrees to another, -180..180.
CONTENTION_API float ShortestTurnDeg(float FromDeg, float ToDeg);
// A bearing in degrees partway (Alpha 0..1) from one to another by the short way: the gun between two ticks (H-1).
CONTENTION_API float LerpBearingDeg(float FromDeg, float ToDeg, float Alpha);

// The set-up ring (H-4): how full it is, 0..1, or unset for a unit that shows none (unlisted, or moving: "no ring =
// moving"). Setting up fills it over SetUpSeconds, packing empties it over TeardownSeconds, ready is full.
// TicksLeft is endsAt - now.

CONTENTION_API TOptional<float> RingFill(simcore::SetUpState State, int32 TicksLeft, float SetUpSeconds, float TeardownSeconds);

// The selection panel's state line (H-4): "SETTING UP 2 s" (whole seconds, rounded up), "PACKING", "READY"; empty for a unit
// that is moving or not directed.
CONTENTION_API FString StateLine(simcore::SetUpState State, int32 TicksLeft);
// The state's name for the run log (#1030): "none", "moving", "packing", "setting up", "ready".
CONTENTION_API const TCHAR* SetUpStateName(simcore::SetUpState State);
// The set-up state as the soldier clips read it (#1030): Moving and None are both None (the clips' own move rules apply).
CONTENTION_API ContentionUnitArt::ECrewSetUp CrewSetUpOf(simcore::SetUpState State);

// A bearing is inside a mortar's laid sector (H-6): the 5.1 test with the sector's half width doubled.
CONTENTION_API bool InLaySector(FVector2f Tube, FVector2f To, FVector2f Lay, float LayHalfDeg);
// The words by the cursor outside the laid sector: "RE-LAY 15 s" (H-6) and, for the Face cursor, "SET UP 3 s" (H-8).
CONTENTION_API FString RelayText(float Seconds);
CONTENTION_API FString FaceSetUpText(float Seconds);

// H-6: the radii of the laid sector's tint rings, MinM first and MaxM last, no more than MaxRings rings (the ratio grows to
// fit). Every radius but the last is at least Ratio times the one before; the last is MaxM itself, so the outermost ring
// may be thinner. A MinM below 1 m starts at 1 m. Empty for a band with no width, non-finite ends, Ratio <= 1 or
// MaxRings < 1.
CONTENTION_API TArray<float> BandRadii(float MinM, float MaxM, float Ratio, int32 MaxRings);
// H-6: whether the cursor says RE-LAY: the click is in range (a refused, out-of-range click costs nothing) and some selected
// mortar would re-lay for it (RelaySecondsAt set).
CONTENTION_API bool ShowsRelay(bool bInRange, const TOptional<float>& RelaySeconds);

// H-6: the longest re-lay a click at P would cost: the set-up seconds of the selected mortar squads whose laid sector does
// not hold P, or unset when none of them would re-lay (or none is a laid mortar). Reads the sim's lay, never decides.
CONTENTION_API TOptional<float> RelaySecondsAt(const simcore::World& World, TConstArrayView<uint32> Selection, simcore::Vec2 P);
// H-8: the set-up seconds a Face at P would cost the selected listed teams (the longest), or unset when there are none.
CONTENTION_API TOptional<float> FaceSetUpSecondsOf(const simcore::World& World, TConstArrayView<uint32> Selection);

// How far a directed team's dashed edges run: the longest range of the weapons its living men carry (0 if none).
CONTENTION_API float EdgeRangeMetres(const simcore::World& World, const simcore::DataTables& Data, uint32 Squad);
// The centroid of the squad's living men, false for a squad with none.
CONTENTION_API bool CentroidOf(const simcore::World& World, uint32 Squad, FVector2f& Out);
}
