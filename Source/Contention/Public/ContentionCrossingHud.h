#pragma once

#include "CoreMinimal.h"
#include "ContentionHudModel.h"

namespace simcore
{
class World;
struct MatchOutcome;
}

// The crossing test made readable (docs/design/crossing.md 7, U-CROSS #1257): the pure rules behind the HUD's exit
// zone, the listed wounded men's countdowns, the must-cross marker, the result banner and the log line that is compared
// with simcli. Everything here formats what the sim decided (World::crossing(), crossingWounded(), crossingSoldier(),
// crossingVehicleState(), matchOutcome()) and never feeds anything back (CLAUDE.md rule 3). Tests:
// ContentionCrossingHudTests.cpp.
namespace ContentionCrossingHud
{
// Below this many ticks to his deadline a pending man's countdown is drawn red (30 s).
inline constexpr uint32 UrgentTicks = 600;

// --- The log line ------------------------------------------------------------------------------------------------

// simcli's "crossing ..." line (simcore/tools/simcli/main.cpp, the `if (crossing)` block after the victory line), field
// for field: "crossing running|won|draw [player P reason R tick T] wounded W1:pending|W1:treated@T|W1:lost@T ...
// vehicles <squad>:enroute|across|lost ...". Empty for a world without a crossing. A game run that logs it can be
// compared with `simcli --scenario crossing` for the same commands (#1257's "done when").
CONTENTION_API FString CrossingLine(const simcore::World& World);

// --- The listed wounded ------------------------------------------------------------------------------------------

enum class EWoundedState : uint8
{
	Waiting, // pending, lying where he is (or being fetched or lifted)
	Carried, // pending, on a bearer's back (World::soldierCarriedBy, bearer phase Carrying)
	Aboard,  // pending, in a carrier's seat (World::soldierAboard)
	Treated, // final: he reached the exit zone
	Lost,    // final: died of wounds, or with his carrier
};

// One listed wounded man Wn as the HUD draws him.
struct FWoundedMark
{
	int32 Number = 0;                // n of Wn, 1-based (crossing.md 1)
	uint32 Soldier = MAX_uint32;     // his soldier index; MAX_uint32 if his squad does not exist
	EWoundedState State = EWoundedState::Waiting;
	bool bHasDeadline = false;       // deadline 0 = never (CrossingConfig::deadlineTicks)
	uint32 TicksLeft = 0;            // to his deadline, while pending with one; 0 otherwise
	uint32 Carrier = MAX_uint32;     // the carrier squad while Aboard
};

// What one listed man's mark says, from the sim's numbers. Now: the tick the countdown reads (the world's tick while
// the match runs, its end tick after, so the timers stop with the clock).
struct FWoundedInput
{
	int32 Number = 0;
	uint32 Soldier = MAX_uint32;
	bool bTreated = false;
	bool bLost = false;
	bool bCarried = false;
	TOptional<uint32> AboardSquad;
	uint32 DeadlineTick = 0; // 0 = never
	uint32 Now = 0;
};
CONTENTION_API FWoundedMark WoundedMarkFor(const FWoundedInput& In);
// Every listed man of the world in order W1..Wn, read through WoundedMarkFor. Empty without a crossing.
CONTENTION_API TArray<FWoundedMark> WoundedMarks(const simcore::World& World);

// "W1 1:45" (countdown rounded up to the second, as the clock), "W1" with no deadline, "W1 treated", "W1 lost".
CONTENTION_API FString WoundedLabel(const FWoundedMark& Mark);
// Red: pending with a deadline under UrgentTicks away.
CONTENTION_API bool IsUrgent(const FWoundedMark& Mark);

// --- The CARRY option (crossing.md 5.2, SetCarry) -----------------------------------------------------------------

// One selected squad as the CARRY button sees it.
struct FCarrySquad
{
	bool bWounded = false; // a member is wounded and not aboard a carrier: there is someone to carry
	bool bOn = false;      // World::squadCarry
	// The button concerns this squad: it has someone to carry, or the option is on (so it can be turned off).
	bool Concerned() const { return bWounded || bOn; }
};
// Squad Q of World, read for the button. The HUD's button and the controller's order both call this (review lesson 85).
CONTENTION_API FCarrySquad CarrySquadFor(const simcore::World& World, uint32 Squad);

struct FCarryButton
{
	bool bShown = false; // a selected squad is concerned
	bool bLit = false;   // every concerned selected squad has the option on
};
CONTENTION_API FCarryButton CarryButtonFor(TConstArrayView<FCarrySquad> Selected);
// What a press sends to every concerned selected squad: off when the button is lit, else on.
inline bool CarryPressValue(const FCarryButton& Button) { return !Button.bLit; }

// --- Counts, the vehicle and the banner -----------------------------------------------------------------------------

struct FCounts
{
	int32 Listed = 0;
	int32 Treated = 0;
	int32 Lost = 0;
	int32 Needed = 0; // CrossingConfig::woundedNeeded
};
CONTENTION_API FCounts CountsFor(TConstArrayView<FWoundedMark> Marks, int32 Needed);
// The objective panel's count line: "Wounded treated 2 of 4 (need 3) · lost 1".
CONTENTION_API FString CountsText(const FCounts& Counts);

// A listed vehicle's marker text as World::crossingVehicleState reads it: "MUST CROSS" (en route), "ACROSS", "LOST".
CONTENTION_API FString VehicleMarkText(uint8 CrossingVehicleState);

// The end banner for a crossing (hud.md 9.3's banner, crossing.md 4.2's reasons): Victory / Defeat from LocalPlayer's
// view, the reason in words with the count treated ("Across: 3 of 4 wounded treated", "Vehicle lost: ...", "Too many
// wounded lost: ...", "Out of time: ..."). Unset while the match runs.
CONTENTION_API TOptional<ContentionHud::FBanner> BannerFor(const simcore::MatchOutcome& Outcome, uint32 LocalPlayer,
	const FCounts& Counts);
} // namespace ContentionCrossingHud
