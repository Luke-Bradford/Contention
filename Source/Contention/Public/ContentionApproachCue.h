#pragma once

#include "CoreMinimal.h"
#include "ContentionHudModel.h"

namespace simcore
{
class World;
}

// The approach cue (docs/design/crossing.md 7, #1257): while the player previews a vehicle's move, the stretch of its
// route that an enemy his side has spotted now would see is drawn red. Every answer is the sim's: the route is
// World::previewRoute() (the request orderMove() builds, searched at once) and each point's verdict is
// World::knownEnemySees() at the moving posture of the previewed pace (#1306), so the cue uses the player's knowledge
// only and never an unspotted enemy. Presentation never decides (CLAUDE.md rule 3). Tests: ContentionApproachCueTests.cpp.
namespace ContentionApproachCue
{
// One sample a cell (grid.h kCellSizeM): sight is decided per cell, so a finer step adds no answer.
inline constexpr float SampleMetres = 2.f;
// The cached route is asked again once the vehicle has moved this far from where it was asked, or the target has moved
// more than half a cell. The line is always drawn from where the vehicle stands now.
inline constexpr float RerouteMetres = 10.f;
inline constexpr float RetargetMetres = SampleMetres * 0.5f;

// The man the cue speaks for in squad Squad: its living vehicle, or INDEX_NONE for a squad without one (infantry, a
// knocked-out vehicle, an index that is not a squad). Vehicle squads are one vehicle (units.csv size 1), so he is the
// squad's only living member and the leader orderMove() would use, without restating its rule (review lesson 82).
CONTENTION_API int64 CueVehicle(const simcore::World& World, uint32 Squad);

// The route a Move of Squad to Target would take now (World::previewRoute), led by where the cue vehicle stands. Empty
// without a cue vehicle, or when the Move would be dropped or would not path.
CONTENTION_API TArray<FVector2f> CueRoute(const simcore::World& World, uint32 Squad, FVector2f Target);

// Route's points with more between them, every StepMetres along each leg from its start, so no two samples are further
// apart than a step and every corner is one. A point equal to the one before it is dropped. Empty for an empty route.
CONTENTION_API TArray<FVector2f> SampleRoute(const TArray<FVector2f>& Route, float StepMetres = SampleMetres);

// For each sample: World::knownEnemySees(Side, Vehicle, sample, ToSim(Pace)), the projected form (#1306).
CONTENTION_API TArray<bool> SeenAt(const simcore::World& World, uint8 Side, uint32 Vehicle, const TArray<FVector2f>& Samples,
	ContentionHud::EPace Pace);

// The drawn stretches: runs of consecutive segments (sample I to I + 1) with the same verdict. A segment is seen when
// either end is: the cue warns, so a cell on the edge of an enemy's sight counts. First and Last are sample indices.
struct FCueRun
{
	int32 First = 0;
	int32 Last = 0;
	bool bSeen = false;
};
CONTENTION_API TArray<FCueRun> Runs(const TArray<bool>& Seen);

// Metres of Samples (polyline) inside seen runs.
CONTENTION_API float SeenMetres(const TArray<FVector2f>& Samples, const TArray<bool>& Seen);
CONTENTION_API float RouteMetres(const TArray<FVector2f>& Samples);

// The seen stretches as "(x, y)-(x, y)" (whole metres, first and last sample of each seen run), in route order.
CONTENTION_API TArray<FString> SeenStretches(const TArray<FVector2f>& Samples, const TArray<bool>& Seen);

// The log line for unattended checks: "Cue: squad 3 to (510.0, 500.0) m at normal pace: route 412 m, seen 96 m in 1
// stretch: (514, 742)-(512, 618)". "no route" for an empty route.
CONTENTION_API FString CueLine(uint32 Squad, FVector2f Target, ContentionHud::EPace Pace, const TArray<FVector2f>& Samples,
	const TArray<bool>& Seen);
} // namespace ContentionApproachCue
