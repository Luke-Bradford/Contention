#pragma once

#include "CoreMinimal.h"

// Pure selection and order maths (#11), kept apart from the player controller so the automation tests can check it
// (ContentionSelectionTests.cpp). Screen positions are pixels; ground positions are sim metres.
namespace ContentionSelection
{
// A point on screen that belongs to a squad: one per living own soldier.
struct FScreenMark
{
	FVector2D Pixel;
	uint32 Squad = 0;
};

// The squad of the mark nearest Cursor within RadiusPixels, or INDEX_NONE if none is that close. Ties go to the
// earlier mark (stable: marks come in soldier index order).
CONTENTION_API int32 PickSquad(TConstArrayView<FScreenMark> Marks, FVector2D Cursor, float RadiusPixels);

// Every squad with at least one mark inside the box spanned by corners A and B (any two opposite corners),
// ascending and without repeats.
CONTENTION_API TArray<uint32> SquadsInBox(TConstArrayView<FScreenMark> Marks, FVector2D A, FVector2D B);

// Applies a click or box result to the current selection (ascending, no repeats; the result is too).
// Replace: the picked squads become the selection (an empty pick clears it).
// Add (a modifier held): a box adds its squads; a click on one squad toggles it.
CONTENTION_API TArray<uint32> Combine(TConstArrayView<uint32> Current, TConstArrayView<uint32> Picked, bool bAdd,
	bool bToggle);

// Where each of several squads goes when they are all ordered to Target: their layout around their common centre is
// kept, shrunk if needed so no squad is further than MaxRadius from Target. One squad goes exactly to Target.
CONTENTION_API TArray<FVector2f> GroupMoveTargets(TConstArrayView<FVector2f> SquadCentres, FVector2f Target,
	float MaxRadius);

// A right drag shorter than this on the ground is a click (#911).
inline constexpr float MinDragMetres = 1.f;

// Right-drag orders (#911). A drag from A to B (sim metres, A = the destination, B = where the mouse is).
// Drags shorter than MinMetres are a plain click: no facing, no line.
CONTENTION_API bool DragIsOrder(FVector2f A, FVector2f B, float MinMetres);

// Where several squads (two or more) stand when the drag A -> B draws the line they spread along: evenly from A to
// B, the first and last squad on the ends. Each squad takes the point nearest its own place along the line, so the
// squads never cross over: squads sort by how far along A -> B their centre projects (ties: the lower index), and the
// k-th goes to point k. Result[i] is squad i's point. One squad goes to A; no squads give nothing.
CONTENTION_API TArray<FVector2f> LineTargets(TConstArrayView<FVector2f> SquadCentres, FVector2f A, FVector2f B);

// The unit direction the squads face on arrival. One squad: the drag direction (A -> B). Several: the line's normal,
// on the side away from where the squads are now (they face forward, not back at where they came from); a line that
// leaves the squads on neither side faces the drag's left (the drag west to east faces north). Zero when the drag has
// no length.
CONTENTION_API FVector2f DragFacing(TConstArrayView<FVector2f> SquadCentres, FVector2f A, FVector2f B);

// What a ghost man shows (formations.md 11.1, simcore HaltPlanMember): Hidden (the threat cannot see his cell),
// Heavy (rank 2 by heavy cover), Light (rank 1), None (rank 0). Rank 2 with bHidden is Hidden.
enum class ECoverGhost : uint8
{
	None,
	Light,
	Heavy,
	Hidden,
};
CONTENTION_API ECoverGhost CoverGhost(uint32 Rank, bool bHidden);
} // namespace ContentionSelection
