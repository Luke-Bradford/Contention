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
} // namespace ContentionSelection
