#pragma once

#include "CoreMinimal.h"
#include "ContentionHudModel.h"

// What the player is told about a building (#297, docs/design/buildings.md 13 and 19.11): the damage pips and count
// badge over its roof, the enter cursor, the collapse toasts and the debug overlay line. Pure rules, tested in
// ContentionBuildingHudTests.cpp; AContentionHUD, AContentionPlayerController and UContentionSimSubsystem read the sim
// and call these. Nothing here is read back by the sim (CLAUDE.md rule 3).
namespace ContentionBuildingHud
{
// The building damage states of the sim (simcore::BuildingDamageState): 0 intact, 1 light, 2 structural, 3 partial
// collapse, 4 ruined. A toast needs state 3 or 4.
constexpr int32 FirstCollapseState = 3;
constexpr int32 RuinState = 4;
constexpr int32 MaxPips = 3;

// Damage pips over the roof: one crack per state 1 to 3; none for an intact building or a ruin (a ruin has no badge).
CONTENTION_API int32 PipCount(int32 State);
// A ruin is ground: no badge of any kind. Every other state may show one.
CONTENTION_API bool ShowsBadge(int32 State);
// "9/6": occupants / the current capacity (the damaged house's, not the intact one's).
CONTENTION_API FString CountText(int32 Occupants, int32 Capacity);
// The count is red when more men are inside than the current capacity holds (the garrison that was there before the
// floor went; nobody is pushed out).
CONTENTION_API bool IsOverCapacity(int32 Occupants, int32 Capacity);
// Whether the badge has anything to draw: a count for an own garrison (Occupants > 0), pips for a damaged building,
// a mark for a holed face. A ruin: never.
CONTENTION_API bool HasBadge(int32 State, int32 Occupants, int32 HoledFaces);

// The enter cursor over a building under a selection of infantry (buildings.md 13): "6 room" is the current capacity
// minus the own men inside (never below 0); bFull (red, "FULL") when the selected squads' living men exceed it. Unset
// over a ruin: it is ground, there is no door to enter.
struct FEnterCursor
{
	FString Text;
	bool bFull = false;
};
CONTENTION_API int32 FreeRoom(int32 Capacity, int32 OwnOccupants);
// bOnFire (building-fire.md 12, #1035): the building is on fire (stages 1-3): the cursor reads "ON FIRE" in red instead.
CONTENTION_API TOptional<FEnterCursor> EnterCursor(int32 State, int32 Capacity, int32 OwnOccupants, int32 SelectedLiving, bool bOnFire = false);

// Toasts (buildings.md 19.11): "village_house_1 collapsed" (yellow) and "Rifle Squad 2 lost 3 men in the collapse" (red).
CONTENTION_API FString CollapsedText(const FString& Building);
CONTENTION_API FString CollapseLossText(const FString& Squad, int32 Lost);

// One collapse the HUD tells the player of, found by the subsystem in the step that did it.
struct FCollapseNews
{
	uint32 Building = 0;
	int32 State = 0;
	TArray<TPair<uint32, int32>> Lost; // (own squad, men killed by the collapse), ascending squad
};
// Adds one dead man to Squad's count in News.Lost (kept ascending by squad).
CONTENTION_API void AddLoss(FCollapseNews& News, uint32 Squad);

// The few facts of one sim step's events that a collapse report needs (the subsystem fills them from simcore's events).
enum class EStepEvent : uint8
{
	BuildingDamaged, // Building, State: the new state
	Kill,            // Target: the man killed
	Hit,             // Target: a man a round hit
};
struct FStepEvent
{
	EStepEvent Type = EStepEvent::Hit;
	uint32 Building = 0;
	int32 State = 0;
	uint32 Target = 0;
};
// The collapse news of one step: for each BuildingDamaged to state 3 or 4 whose building held own men before the step
// (OwnGarrisonBefore[b] != 0), the own men whose Kill came in the same step with no Hit on them in it, while they stood in
// that building (a man shot dead is not the collapse's). OwnManStoodIn(Target, OutSquad, OutBuilding) says whether Target
// was an own man and fills the squad and the building he stood in before the step. In event order.
CONTENTION_API TArray<FCollapseNews> CollapseNewsOfStep(TConstArrayView<FStepEvent> Events, TConstArrayView<uint8> OwnGarrisonBefore,
	TFunctionRef<bool(uint32 Target, uint32& OutSquad, uint32& OutBuilding)> OwnManStoodIn);

// Where a garrisoned man is drawn (buildings.md 13): his slot cell's centre moved WindowInsetM toward the first of the
// cell's 4-neighbours that is outside the building, tried in the order E, N, W, S (sim x east, y north), onto the wall
// face; and WindowSillM above his floor. Presentation only: the sim keeps him at the cell centre (rule 3).
constexpr float WindowInsetM = 0.8f;
constexpr float WindowSillM = 0.5f;
// The offset in sim metres for the four neighbours' outside flags (E, N, W, S); zero when none is outside.
CONTENTION_API FVector2f WindowOffset(bool bOutsideEast, bool bOutsideNorth, bool bOutsideWest, bool bOutsideSouth);
// Height above the ground at the slot: floor x storey height + the sill. Floor 0 is the ground floor.
CONTENTION_API float WindowHeightM(int32 Floor, float StoreyM);

// The roof marker of a building (buildings.md 13): own garrisons show the count in the owner's colour; an enemy building
// shows its marker (no count) only while one of its occupants is spotted. Enemy men never raise a count here.
enum class EMarker : uint8
{
	None,
	OwnCount,
	EnemySpotted,
};
CONTENTION_API EMarker MarkerOf(int32 OwnInside, int32 EnemySpotted);

// The pace of a right click on a building (buildings.md 13, as moves in orders.md 2): an armed pace from the order bar, else
// Ctrl = careful, else the second click on the same building within the double-click time = fast; unset for a first plain
// click, which waits out the double-click time (the sim refuses a Garrison to a building the squad is already approaching, so
// the first click cannot go out as normal and be raised to fast by the second).
CONTENTION_API TOptional<ContentionHud::EPace> GarrisonClickPace(TOptional<ContentionHud::EPace> Armed, bool bCtrl, bool bSecondClick);

// Garrison toasts (buildings.md 13): an own GarrisonEntered always, an own GarrisonExited only when the squad broke (it ran
// out), never an enemy's. Whether an event is news.
CONTENTION_API bool GarrisonIsNews(bool bOwnSquad, bool bEntered, bool bLeftBroken);
// One garrison event the HUD tells the player of, found by the subsystem in the step that did it.
struct FGarrisonNews
{
	uint32 Squad = 0;
	uint32 Building = 0;
	bool bEntered = true; // false: left, after breaking
};

// Debug overlay (buildings.md 19.11): "b12 house D 48 SP 132 S2" - the building's index and kind, damage points,
// structure points and state number.
CONTENTION_API FString DebugLine(uint32 Building, const FString& Kind, int32 Damage, int32 Structure, int32 State);
} // namespace ContentionBuildingHud
