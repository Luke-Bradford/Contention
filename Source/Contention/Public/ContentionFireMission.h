#pragma once

#include "CoreMinimal.h"
#include "simcore/world.h"

// Pure helpers for the fire mission order's presentation (docs/design/indirect-fire.md section 9, #188): the order a click
// sends, the armed cursor's verdict and range band, the card's mission words, the incoming-round ring and the shellfire
// news. Everything here reads values the sim already decided (squads()[q].mission*, missionSpread(q), roundsInFlight(),
// the he rules) and never feeds anything back (CLAUDE.md rule 3). The sim alone accepts or refuses a FireMission
// (indirect-fire.md 3.1): CursorFor is only a hint, and a refusal shows up as an OrderDropped flash.
namespace ContentionFireMission
{
// --- The incoming warning (section 9, "Incoming") ------------------------------------------------------------------------

// A round shows its ring for its last this-many steps (2 s).
inline constexpr int32 IncomingSteps = 40;

// Whether a round in flight draws its ring now. Own rounds always do. An enemy round does only when its impact is within
// its supp_radius_m of an own soldier (NearestOwnSoldierM, from the impact point; negative or NaN means none), so a round
// landing far from our men leaks nothing. Both need StepsToLand in 0..IncomingSteps (a round due this step still shows).
CONTENTION_API bool ShowsIncomingRing(bool bOwnRound, float NearestOwnSoldierM, float SuppRadiusM, int32 StepsToLand);

// One ring to draw this frame: the impact point I (sim metres), the radius (the weapon's outer_m) and how far into its
// last IncomingSteps the round is, 0 (just started) to 1 (lands now), for the pulse.
struct FIncomingRing
{
	FVector2f At = FVector2f::ZeroVector;
	float RadiusM = 0.f;
	float Progress = 0.f;
	bool bOwn = false;
};

// Every ring due for the local side's player, in the sim's launch order. HE rounds only: a smoke round has no blast.
CONTENTION_API TArray<FIncomingRing> IncomingRings(const simcore::World& World, simcore::PlayerId Local);

// --- Who gets the order, and what the cursor says -----------------------------------------------------------------------

// The squad's living tube: its leader if alive, else its first living member, else simcore::kNoSoldier.
CONTENTION_API uint32 TubeOf(const simcore::World& World, uint32 Squad);

// An indirect squad (indirect-fire.md 1): its tube's weapon has delivery indirect.
CONTENTION_API bool IsIndirectSquad(const simcore::World& World, uint32 Squad);

// The FIRE MISSION button shows when a selected squad is an indirect squad (broken ones too: the button follows what the
// squad carries, not its morale).
CONTENTION_API bool ShowsButton(const simcore::World& World, TConstArrayView<uint32> Selection);

// The distances a tube may fire to, both ends inclusive (indirect-fire.md 3.1).
struct FBand
{
	float MinM = 0.f;
	float MaxM = 0.f;
};

CONTENTION_API bool InBand(const FBand& Band, float DistanceM);

// The tube's set-up seconds (the weapon's setup_s): what a re-lay waits (arcs.md 6, 10 H-6). 0 for a squad that is not an
// indirect squad.
CONTENTION_API float SetUpSecondsOf(const simcore::World& World, uint32 Squad);

// The squad's band: the weapon's min_range_m to range_m. False for a squad that is not an indirect squad.
CONTENTION_API bool BandOf(const simcore::World& World, const simcore::DataTables& Data, uint32 Squad, FBand& Out);

// The cursor's verdict over every selected indirect squad.
struct FCursor
{
	bool bAny = false;     // at least one selected squad is an indirect squad: false draws nothing
	bool bInRange = false; // P is inside every one of their bands: white; else red with OUT OF RANGE
};

// In range only when every squad's distance to P is inside its band (DistancesM and Bands are parallel arrays).
CONTENTION_API FCursor Combine(TConstArrayView<FBand> Bands, TConstArrayView<float> DistancesM);
CONTENTION_API FCursor CursorFor(const simcore::World& World, const simcore::DataTables& Data, TConstArrayView<uint32> Squads,
	simcore::Vec2 P);

// The text beside the cursor: "FIRE MISSION" in range, "OUT OF RANGE" outside, empty when no squad would get an order.
CONTENTION_API FString CursorText(const FCursor& Cursor);

// Fills Out with FireMission (HE) at P for an indirect squad; player and tick are the caller's. False for any other squad.
CONTENTION_API bool MakeOrder(const simcore::World& World, uint32 Squad, simcore::Vec2 P, simcore::Command& Out);

// --- The card's words (section 9, "Own mission marker") -----------------------------------------------------------------

struct FLabelInput
{
	bool bActive = false;     // missionActive
	bool bHasRanging = false; // hasRanging
	bool bReady = false;      // the tube is halted and set-up is done
	bool bObserved = false;   // P is observed by the squad's side
	uint32 RangedCount = 0;   // k
	uint32 AdjustRounds = 0;  // n
	uint32 RoundsLeft = 0;
};

// "Setting up" before the tube is ready, "Ranging k/n" while it adjusts on an observed point, "Firing N left", "Firing
// blind N left" when P is not observed, and "Holding" once a mission has ended (ranging kept). Empty before any mission.
CONTENTION_API FString MissionLabel(const FLabelInput& In);

// The inputs for one squad from the sim. The observed flag is the sight-range test (see ObservedByRange).
CONTENTION_API FLabelInput LabelInput(const simcore::World& World, uint32 Squad);

// True when a living own ground soldier is within its eye of P. The sim's `observed` also needs a clear line (opacity < 1);
// it is private, so the presentation uses the range alone until the sim lane exposes it (follow-up issue).
CONTENTION_API bool ObservedByRange(const simcore::World& World, simcore::PlayerId Side, simcore::Vec2 P);

// --- The shellfire news (section 9, "Toast") ----------------------------------------------------------------------------

// Whether an indirect Impact at I news a squad: some living member within SuppRadiusM of I.
CONTENTION_API bool ImpactNewsFor(const simcore::World& World, uint32 Squad, simcore::Vec2 I, float SuppRadiusM);
} // namespace ContentionFireMission
