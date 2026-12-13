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
