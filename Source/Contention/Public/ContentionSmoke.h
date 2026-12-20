#pragma once

#include "CoreMinimal.h"
#include "simcore/world.h"

// Pure helpers for the Smoke order's presentation (docs/design/combat.md section 6.8, #197): the order a click sends, what
// the cursor preview says, what the card says and how big a cloud is drawn. Everything here reads values the sim already
// decided (squads()[q].smokeSource / smokeCharges / smokeReadyTick, smokeClouds()) and never feeds anything back (CLAUDE.md
// rule 3). The sim alone accepts or refuses a Smoke or a smoke FireMission (combat.md 6.3, 6.5): Judge and Combine are only
// the cursor's hint, and a refusal shows up as an OrderDropped from the sim.
namespace ContentionSmoke
{
// --- Clouds as they are drawn (combat.md 6.8, "Matching the sim") -------------------------------------------------------

// A cloud's drawn footprint radius in metres: 2 r + 1 with r the sim's current radius in cells. Smoke covers cell (cx, cy)
// when its distance to the centre cell is at most r cells, so this reaches the far edge of the outermost covered cell and
// no further.
CONTENTION_API float FootprintRadiusMetres(uint32 RadiusCells);

// Opacity of the drawn smoke from the sim's density d (0..1): proportional, capped at MaxAlpha (vfx.json
// smoke.<source>.max_alpha), 0 for d <= 0 and for a value that is not a number.
CONTENTION_API float CloudAlpha(float Density, float MaxAlpha);

// A drawn sprite of half-size HalfSpriteMetres must stay inside the footprint: the largest distance from the cloud's centre
// its centre may sit at. Never negative.
CONTENTION_API float MaxSpriteOffsetMetres(float FootprintMetres, float HalfSpriteMetres);

// --- Screens drawn with the lit grey smoke clip (#1220) ----------------------------------------------------------------------
// A grenade, discharger or mortar smoke cloud, or a blast's dust cloud, is drawn as overlapping puffs of Codex's six-way lit
// building_smoke loop (the clip wreck smoke uses, #965), each standing on its foot and leaning with the cosmetic breeze. Every puff's whole drawn extent stays inside
// the sim's footprint (FootprintRadiusMetres of the current r, as eased), so no dense smoke is drawn over a clear cell; a puff
// creeps to and fro along the breeze at most ScreenDriftM / 2 from its home and fades in and out over its cycle, the cycles
// staggered so the wall's overall cover stays steady. Opacity follows the sim's d (CloudAlpha).

// Codex's building_smoke tile, measured over its 64 frames (alpha > 0.05): the widest half width from the tile's centre is 0.436
// of the tile (the column sits a little right of centre), and the smoke reaches from the foot (v 0.96) up to v 0.05.
inline constexpr float ScreenClipHalfWidth = 0.44f;
inline constexpr float ScreenClipHeight = 0.91f;
// Its dense core: the mean half width where alpha >= 0.5 is 0.31 of the tile (0.35 at the widest frame).
inline constexpr float ScreenClipCoreHalfWidth = 0.31f;
// A puff's foot moves along the breeze between Home - ScreenDriftM / 2 and Home + ScreenDriftM / 2 (one cell of travel: never
// more than half a cell from its home) over about ScreenCycleS; the rim's puffs drift less (ScreenPuffs).
inline constexpr float ScreenDriftM = 2.f;
inline constexpr float ScreenCycleS = 8.f;
// The clip's axis leans downwind by at most this much horizontal per vertical (a screen hugs the ground; a wreck's column leans
// by its wind over its rise, 0.5 in the slice's breeze). More lean costs the downwind rim's puffs their size.
inline constexpr float ScreenMaxLean = 0.15f;
// A cloud's wall rises to its full height over this long after it starts (the sim's radius grows over build_s, 2-6 s).
inline constexpr float ScreenBuildS = 6.f;
// Puffs per cloud at most. A puff too small to read as part of the wall (a lone ball at the rim) is left out: one under
// ScreenMinSizeM, or under ScreenMinShare of the middle's size.
inline constexpr int32 ScreenMaxPuffs = 40;
inline constexpr float ScreenMinSizeM = 2.f;
inline constexpr float ScreenMinShare = 0.3f;
// How many deep the puffs overlap at full size, by default (ScreenPuffCount): fewer read as separate columns, the clip's own shape.
inline constexpr float ScreenOverlap = 4.f;

// One cloud as the screen layout reads it. Offsets and Wind are in one horizontal frame (the sim's metres).
struct FScreenCloud
{
	uint32 Id = 0;          // seeds the layout: the same cloud is laid out the same way every frame
	float FullM = 0.f;      // footprint radius at the cloud's full size (FootprintRadiusMetres of its source's rc)
	float DrawnM = 0.f;     // footprint radius drawn now: no part of any puff reaches past it
	float Density = 0.f;    // the sim's d
	float MaxAlpha = 0.95f; // vfx.json smoke.<source>.max_alpha
	float TopM = 6.f;       // vfx.json smoke.<source>.top_m: the wall's height at its middle
	float AgeS = 0.f;       // since the cloud started
	float NowS = 0.f;       // presentation clock: the drift cycle
	FVector2f Wind = FVector2f(0.f, 1.f); // unit: the cosmetic breeze's direction
	float Lean = 0.f;       // horizontal per vertical of the clip's axis, 0..ScreenMaxLean
	float Overlap = ScreenOverlap; // ScreenPuffCount's
};

struct FScreenPuff
{
	FVector2f Home = FVector2f::ZeroVector; // metres from the cloud's centre
	FVector2f Foot = FVector2f::ZeroVector; // Home plus this frame's drift along the breeze
	float SizeM = 0.f;                      // the clip's tile, metres a side
	float Alpha = 0.f;
	float Phase = 0.f;                      // 0..1: where in the loop the puff's clip starts
};

// How many puffs a cloud of full footprint FullM and height TopM is drawn with: enough that their cores overlap about Overlap deep
// at full size, 6..ScreenMaxPuffs. Fixed for the cloud's life, so no puff pops in or out as it grows.
CONTENTION_API int32 ScreenPuffCount(float FullM, float TopM, float Overlap = ScreenOverlap);

// The largest tile a puff at Home may have and stay inside a footprint of radius FootprintM wherever its drift (DriftHalfM either
// way along Wind) takes it, the lean included. 0 when even a point would not fit.
CONTENTION_API float ScreenMaxSizeM(FVector2f Home, float FootprintM, FVector2f Wind, float Lean, float DriftHalfM);

// The farthest any drawn part of the puff reaches from the cloud's centre (horizontal metres), at its foot this frame.
CONTENTION_API float ScreenReachM(const FScreenPuff& Puff, FVector2f Wind, float Lean);

// The cloud's puffs this frame (Out is reset). None for d <= 0, NaN or a footprint of nothing.
CONTENTION_API void ScreenPuffs(const FScreenCloud& Cloud, TArray<FScreenPuff>& Out);

// The share (0..1) of the cells a cloud of RadiusCells covers (combat.md 6.2) whose centre lies under some drawn puff: within
// HalfWidth x its size of its foot (ScreenClipCoreHalfWidth: the dense core; ScreenClipHalfWidth: any of its smoke). 0 for no puffs.
// OutCells, when given, gets how many cells the cloud covers (also with no puffs).
CONTENTION_API float ScreenCoverage(TConstArrayView<FScreenPuff> Puffs, uint32 RadiusCells, float HalfWidth,
	int32* OutCells = nullptr);

// The clip's axis in Unreal world space (unit): up, leaning downwind by Lean horizontal per vertical, Wind being the breeze's
// direction in the sim's metres (the frame ScreenPuffs bounds the lean in) taken through ContentionCoords::ToWorld, the same
// conversion that places each puff's foot. Lean is clamped to 0..ScreenMaxLean as ScreenPuffs clamps it.
CONTENTION_API FVector ScreenAxisWorld(FVector2f Wind, float Lean);

// --- Who gets which order, and what the cursor says ------------------------------------------------------------------------

// What a squad throws or fires as smoke, as the cursor needs it.
enum class EKind : uint8
{
	None,       // no smoke: the squad gets nothing from the SMOKE order
	Grenade,    // simcore::SmokeSource::Grenade: thrown, `Smoke(P)`
	Discharger, // simcore::SmokeSource::Discharger: a vehicle's salvo toward P, `Smoke(P)`
	Mortar,     // an indirect squad whose tube has a smoke round: `FireMission(P, Smoke)`
};

// Why a squad would refuse the order, in the order the cursor prefers them (combat.md 6.8): the first that applies to every
// refusing squad is shown.
enum class ERefusal : uint8
{
	None,
	NoSmokeLeft,
	Reloading,
	OutOfRange,
};

// Everything the verdict reads about one selected squad.
struct FSquadSmoke
{
	EKind Kind = EKind::None;
	uint32 Charges = 0;    // Grenade, Discharger
	uint32 ReadyTick = 0;  // Grenade, Discharger: first tick it may use smoke again
	float DistanceM = 0.f; // Grenade: nearest living member to P. Discharger, Mortar: the leader to P
	float ThrowRangeM = 0.f; // Grenade: smoke.sources.grenade.throw_range_m
	float MinRangeM = 0.f;   // Mortar: the tube's minimum range (he.weapons.<w>.min_range_m)
	float MaxRangeM = 0.f;   // Mortar: the weapon's range_m
};

// A discharger needs a direction: the click must be this far from the vehicle (combat.md 6.3 rule 5).
inline constexpr float MinDischargerClickM = 1.f;

struct FVerdict
{
	bool bAccept = false;
	ERefusal Reason = ERefusal::None;
	uint32 ReloadTicks = 0; // Reloading: ticks until the squad may use smoke again
};

// combat.md 6.3 and 6.5 as a hint, first failing rule wins: no source (EKind::None): refused with NoSmokeLeft; charges 0:
// NoSmokeLeft; Tick < ReadyTick: Reloading; Grenade farther than ThrowRangeM, Discharger nearer than MinDischargerClickM,
// Mortar outside [MinRangeM, MaxRangeM]: OutOfRange. Mortars have no charges and no cooldown. Broken squads and the map
// edge are left to the sim (an OrderDropped).
CONTENTION_API FVerdict Judge(const FSquadSmoke& Squad, uint32 Tick);

// The cursor's verdict over every squad that would get an order.
struct FCursor
{
	bool bAny = false;    // at least one squad would get an order: false draws nothing
	bool bAccept = false; // white: at least one would accept
	ERefusal Reason = ERefusal::None;
	uint32 ReloadTicks = 0; // Reloading: the shortest wait among the squads that reload
};

// White when any squad accepts. Else red with the first reason (NoSmokeLeft, Reloading, OutOfRange) that applies to all of
// them; when the squads refuse for different reasons, the first of those reasons that any of them has.
CONTENTION_API FCursor Combine(TConstArrayView<FVerdict> Verdicts);

// The text beside the cursor: "SMOKE" when accepted, else "NO SMOKE LEFT", "RELOADING 7 s" (seconds rounded up) or
// "OUT OF RANGE". Empty when no squad would get an order.
CONTENTION_API FString CursorText(const FCursor& Cursor);

// --- The order, the button and the card ------------------------------------------------------------------------------------

// How the squad takes part in a SMOKE click: its kind (None for a squad the click skips: a squad with no source that is not
// a mortar, and a broken squad, which the sim refuses outright, combat.md 6.3 rule 1).
CONTENTION_API EKind KindOf(const simcore::World& World, uint32 Squad);

// The footprint radius (m) a cloud reaches at full size: FootprintRadiusMetres of its source's rc (the grenade's or discharger's
// radius_m, the shell's smoke.shells row, a blast dust cloud's blast_dust.weapons row). Its current footprint for a source without
// a rule (fire) or without combat rules, and never less than it.
CONTENTION_API float FullFootprintMetres(const simcore::World& World, const simcore::DataTables& Data,
	const simcore::SmokeCloudView& Cloud);

// The order's inputs for one squad and the point P (sim metres): kind, charges, readiness, distance, ranges.
CONTENTION_API FSquadSmoke SquadSmokeAt(const simcore::World& World, const simcore::DataTables& Data, uint32 Squad,
	simcore::Vec2 P);

// The SMOKE button shows when a selected squad has smoke charges or is an indirect squad with a smoke shell (combat.md 6.8).
// A broken squad still counts: the button follows what the squad carries, not its morale.
CONTENTION_API bool ShowsButton(const simcore::World& World, TConstArrayView<uint32> Selection);

// Fills Out with the order for the squad: `FireMission` with shell Smoke for a mortar, `Smoke` for a source. Player and
// tick are the caller's. False for a squad the click skips (KindOf is None).
CONTENTION_API bool MakeOrder(const simcore::World& World, uint32 Squad, simcore::Vec2 P, simcore::Command& Out);

// The card's smoke text: "Smoke 2" (big) or "S2" (small) for a squad with a source, empty for any other squad.
CONTENTION_API FString CardLabel(simcore::SmokeSource Source, uint32 Charges, bool bSmall);

// A mortar section's mission label while it fires smoke (combat.md 6.8): "Ranging smoke 1/2" while it adjusts (k rounds
// ranged of Adjust), else "Firing smoke 2 left". Empty when the mission is not a smoke mission or none runs.
CONTENTION_API FString MissionLabel(bool bActive, simcore::Shell Shell, bool bRanging, uint32 RangedCount, uint32 AdjustRounds,
	uint32 RoundsLeft);

// --- The preview discs ----------------------------------------------------------------------------------------------------

// One disc drawn at the cursor: centre (sim metres, the centre of the cloud's centre cell), the radius of the full cloud, and
// for a mortar the scatter ring round it (0 for none).
struct FDisc
{
	simcore::Vec2 Centre{};
	float RadiusM = 0.f;
	float SpreadM = 0.f;
};

// The centre cells of a discharger salvo from a vehicle at From toward P (combat.md 6.4): u = normalise(P - From),
// v = (-u.y, u.x), one centre per [forward, side] offset, in list order, clamped into a map of MapCells cells a side.
// Empty when P is less than MinDischargerClickM from From.
CONTENTION_API TArray<simcore::CellXY> DischargerCells(simcore::Vec2 From, simcore::Vec2 P,
	TConstArrayView<simcore::Vec2> OffsetsM, int32 MapCellsX, int32 MapCellsY);

// The discs for every squad in Squads that would get an order, at P. Reads the sim's smoke rules.
CONTENTION_API TArray<FDisc> PreviewDiscs(const simcore::World& World, const simcore::DataTables& Data, TConstArrayView<uint32> Squads,
	simcore::Vec2 P);

// Judges every squad in Squads that the click would reach and combines the verdicts.
CONTENTION_API FCursor CursorFor(const simcore::World& World, const simcore::DataTables& Data, TConstArrayView<uint32> Squads,
	simcore::Vec2 P);
} // namespace ContentionSmoke
