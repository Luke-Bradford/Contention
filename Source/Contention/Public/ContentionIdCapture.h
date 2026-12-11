#pragma once

#include "CoreMinimal.h"

// The id capture of the match tools (#725): each object of a scene's register drawn in one flat colour, nothing else drawn, so
// tools/art/match_report.py can measure where every registered object sits in the frame. Contention.IdCapture
// (ContentionIdCapture.cpp) applies it to the running level. Presentation only.
namespace ContentionIdCapture
{
// The n-th registered object's colour (n from 1; black is the background): base 6, 51 apart per channel, so 215 objects at most.
// tools/art/match_report.py id_colour() is the same table; the tests pin both to the same values.
CONTENTION_API FColor IdColour(int32 N);
inline constexpr int32 MaxObjects = 215;
} // namespace ContentionIdCapture
