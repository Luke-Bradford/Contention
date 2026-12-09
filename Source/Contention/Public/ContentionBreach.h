#pragma once

#include "CoreMinimal.h"
#include "ContentionHudModel.h"
#include "simcore/world.h"

// Pure helpers for the Breach order's presentation (docs/design/engineers.md section 13, #450): what the cursor and the
// card say, where a charge prop sits, the countdown and the toasts. Everything here reads values the sim already decided
// (World::squadBreach, charges(), breaches()) and never feeds anything back (CLAUDE.md rule 3). The sim alone accepts or
// refuses a Breach (engineers.md 4): IsBreachable and AimHint are only the cursor's hint, and a refused order shows up as
// an OrderDropped in the sim, not as anything decided here.
namespace ContentionBreach
{
// The cursor's Breach / No: the cell is a wall or hedge cell, or a cell of a building that is not ruined (engineers.md 3,
// refusal 3). The free-neighbour and ownership refusals are left to the sim.
CONTENTION_API bool IsBreachable(const simcore::World& World, simcore::CellXY Cell);

// The cell to highlight for a click on Cell: the cell itself for a wall or hedge; for a building, the facade cell
// nearest Cell (engineers.md 3.1 also wants a free neighbour, which only the sim checks: once the order is accepted the
// card and the charge use the sim's own A from squadBreach). Unset when Cell is not breachable.
CONTENTION_API TOptional<simcore::CellXY> AimHint(const simcore::World& World, simcore::CellXY Cell);

// "Charges 2": an engineer squad's card line.
CONTENTION_API FString ChargesLabel(uint32 Charges);

// The card's order label while a Breach runs: "Breaching" (walking to the wall, Approaching), "Placing 9 s" (seconds of
// work left, rounded up), small card "Breach" / "Place 9". Empty for BreachState::None.
CONTENTION_API FString StateLabel(simcore::BreachState State, uint32 Progress, uint32 PlaceTicks, bool bSmall);

// The owner's countdown above a charge: "12 s", seconds to the blast rounded up; "0 s" once due.
CONTENTION_API FString CountdownText(uint32 BlastTick, uint32 NowTick);

// One line of the feed: "<Who>: breach blown" for an own breach (Who: the squad's name), "Wall breached" for an enemy
// one the player saw. Good for us only when it is ours.
CONTENTION_API ContentionHud::FPointToast BreachToast(const FString& Who, bool bOurs);

// The side of the wall the charge is set on, as a unit step in sim cells from A to P. P is the placing cell (a
// 4-neighbour of A) while the squad works; once the charge is placed the sim forgets it, so the view keeps what it saw.
// Fallback for a charge first seen with no placing cell (a loaded snapshot): the 4-neighbour of A on the side of Toward
// (sim metres, the placer's squad): the larger axis of the offset, ties to x.
CONTENTION_API FIntPoint FaceStep(simcore::CellXY A, const TOptional<simcore::CellXY>& P, FVector2f Toward);

// Where a satchel sits, sim metres: on A's wall face on the Step side (a little off the face so it does not sink in).
CONTENTION_API FVector2f SatchelAt(simcore::CellXY A, FIntPoint Step);
} // namespace ContentionBreach
