#pragma once

#include "CoreMinimal.h"

// Where a building's damage dust rolls out (#1227). A building reaching a damage state used to throw up a ring of round puffs over
// its whole footprint, the intact walls too. The dust now rolls out low from the wall spans that failed, pushed outward along each
// span's normal and sitting on the ground there. Which spans failed is the sim's: the fallen half at state 3 (destruction.md 8.3),
// every face at state 4, the holed faces (8.2) at states 1 and 2. Pure functions, tested; nothing here is read back by the sim
// (CLAUDE.md rule 3).
namespace ContentionCollapseDust
{
// A stretch of a building's wall that failed: from A to B along face Face of the polygon (sim metres, x east, y north), with the
// face's outward unit normal (the sim's faceNormal: away from the polygon's interior, either winding).
struct FSpan
{
	FVector2f A = FVector2f::ZeroVector;
	FVector2f B = FVector2f::ZeroVector;
	FVector2f Normal = FVector2f(0.f, -1.f);
	int32 Face = 0;
	float LengthM() const { return FVector2f::Distance(A, B); }
};

// The spans of Polygon (sim metres, either winding; a closing vertex equal to the first adds no face, as in the sim's buildFaces)
// that failed when the building reached State:
// - 4 (ruined): every face, whole.
// - 3 (half fallen): the part of every face inside the fallen half (FallenHalf: ContentionBuildingModel::HalfLow / HalfHigh; the
//   sim's split of 8.3, across the polygon's bounding box). A face crossing the split line is cut at it; a face on the standing half
//   gives nothing. With no half known (HalfNone: look-dev without one) the low half, the sim's tie.
// - 1 and 2: the faces the sim reports holed (Holed, one entry per face); with none holed, the face holding the most points
//   (Points, one per face; a tie to the lower index), if any holds one. A face neither holed nor most hit gives nothing.
// - 0 or less: nothing.
// Holed and Points that do not have one entry per face count as none. Spans shorter than MinSpanM are dropped.
inline constexpr float MinSpanM = 0.1f;
void FailedSpans(TConstArrayView<FVector2f> Polygon, int32 State, uint8 FallenHalf, TConstArrayView<uint8> Holed,
	TConstArrayView<int32> Points, TArray<FSpan>& Out);

// One roll of dust: its foot on the ground just outside the failed wall (sim metres) and the way it rolls (the span's outward
// normal).
struct FRollSite
{
	FVector2f AtM = FVector2f::ZeroVector;
	FVector2f Normal = FVector2f(0.f, -1.f);
	int32 Face = 0;
};
// How far outside the wall line a roll's foot stands (m): past the wall's thickness, so it does not start inside the masonry.
inline constexpr float RollOffsetM = 0.4f;
// The rolls along Spans: their total length L cut into N equal steps (N = max(span count, ceil(L / SpacingM)), at most MaxSites),
// one roll at the middle of each step, walking the spans in order (a span much shorter than the step may get none). Each sits
// RollOffsetM out along its span's normal.
// Returns the step (m): L / N, the distance between neighbouring rolls on one span (0 with no rolls). A roll's size is drawn from
// it so neighbours overlap however long the walls are.
float LayRolls(TConstArrayView<FSpan> Spans, float SpacingM, int32 MaxSites, TArray<FRollSite>& Out);

// Per damage state (index 0..4): how many roll sites at most and how far apart they are wanted (m). A village house's whole
// perimeter (about 36 m) at state 4 gives 23 sites, two rolls each with a skin and a structure colour (46 particles; the ring
// it replaces had up to 64 puffs).
inline constexpr int32 MaxSitesByState[] = {0, 10, 16, 22, 32};
inline constexpr float SpacingM = 1.6f;

// A roll's full size across (m) for a step between rolls (LayRolls) at damage state State (clamped to 1..4): 2.6 steps, so
// neighbours overlap, but at least MinRollM and at most MaxRollByStateM[State] (a light hit's dust stays small however few
// rolls a long wall gets).
inline constexpr float RollStepsAcross = 2.6f;
inline constexpr float MinRollM = 2.5f;
inline constexpr float MaxRollByStateM[] = {0.f, 3.f, 4.f, 5.f, 6.f};
float RollSizeM(float StepM, int32 State);

// A roll as the effects component lays it: Foot on the drawn ground (world cm), Out the horizontal unit direction it rolls (world),
// StepCm its distance to the next roll (LayRolls' step).
struct FRoll
{
	FVector Foot = FVector::ZeroVector;
	FVector Out = FVector::ForwardVector;
	float StepCm = 160.f;
};

// A site as drawn: its foot at GroundM (metres) over the site, the direction its normal points and the step, all through the one
// ContentionCoords::ToWorld (sim y north is world -Y), so the drawn roll rolls the way the sim's wall faces (lesson 163).
FRoll MakeRoll(const FRollSite& Site, float StepM, float GroundM);

// The face list of Polygon as the sim builds it (the closing duplicate dropped): its edge count.
int32 FaceCount(TConstArrayView<FVector2f> Polygon);
} // namespace ContentionCollapseDust
