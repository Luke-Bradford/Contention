#include "ContentionGarrisonWindows.h"

#include "ContentionCoords.h"

namespace ContentionGarrisonWindows
{
namespace
{
constexpr float FacingDot = 0.7f; // a pane faces a slot's way when their outward directions are within about 45 degrees

bool OnLine(const FPane& P, const FSlot& S)
{
	const FVector2f Along = S.FaceToM - S.FaceFromM;
	const float Length = Along.Size();
	if (Length <= KINDA_SMALL_NUMBER || FVector2f::DotProduct(P.OutM, S.OutM) < FacingDot)
	{
		return false;
	}
	const FVector2f Rel = P.AtM - S.FaceFromM;
	const float T = FVector2f::DotProduct(Rel, Along / Length);
	return FMath::Abs(FVector2f::DotProduct(Rel, S.OutM)) <= OnLineM && T >= -OnLineM && T <= Length + OnLineM;
}
} // namespace

FPane PaneFromSocket(const FTransform& SocketWorld)
{
	FPane P;
	const FVector Centre = SocketWorld.GetLocation();
	const FVector Scale = SocketWorld.GetScale3D();
	const FVector Out = SocketWorld.GetRotation().GetForwardVector();
	P.AtM = ContentionCoords::ToSim(Centre);
	P.WidthM = static_cast<float>(FMath::Abs(Scale.X));
	P.BottomCm = static_cast<float>(Centre.Z - FMath::Abs(Scale.Z) * ContentionCoords::CmPerMetre * 0.5);
	const FVector2f OutSim = ContentionCoords::ToSim(Out * ContentionCoords::CmPerMetre); // a direction: same axes, no offset
	P.OutM = OutSim.GetSafeNormal();
	return P;
}

TArray<int32> PaneLevels(TConstArrayView<FPane> Panes)
{
	// Banded by sill: every pane of one storey of a run-20 model shares its sill to within a few cm (an entry window's is 5 cm up),
	// while their heights differ (a gable light is half a window's).
	TArray<float> Bottoms;
	for (const FPane& P : Panes)
	{
		Bottoms.Add(P.BottomCm);
	}
	Bottoms.Sort();
	TArray<float> BandStarts;
	for (const float B : Bottoms)
	{
		if (BandStarts.IsEmpty() || B - BandStarts.Last() > LevelToleranceM * ContentionCoords::CmPerMetre)
		{
			BandStarts.Add(B);
		}
	}
	TArray<int32> Levels;
	for (const FPane& P : Panes)
	{
		int32 Level = 0;
		for (int32 I = 0; I < BandStarts.Num(); ++I)
		{
			if (P.BottomCm >= BandStarts[I])
			{
				Level = I;
			}
		}
		Levels.Add(Level);
	}
	return Levels;
}

TArray<FPlace> Assign(TConstArrayView<FPane> Panes, TConstArrayView<FSlot> Slots)
{
	TArray<FPlace> Places;
	Places.SetNum(Slots.Num());
	if (Panes.IsEmpty())
	{
		return Places;
	}
	const TArray<int32> Levels = PaneLevels(Panes);
	for (int32 S = 0; S < Slots.Num(); ++S)
	{
		const FSlot& Slot = Slots[S];
		// The best pane by (tier, storey distance, storey, distance to the cell, index): lower is better.
		int32 Best = INDEX_NONE;
		int32 BestTier = 0, BestGap = 0, BestLevel = 0;
		float BestDist = 0.f;
		for (int32 P = 0; P < Panes.Num(); ++P)
		{
			const FPane& Pane = Panes[P];
			const bool bLine = OnLine(Pane, Slot);
			const bool bFacing = FVector2f::DotProduct(Pane.OutM, Slot.OutM) >= FacingDot;
			const bool bLevel = Levels[P] == Slot.Floor;
			const int32 Tier = bLine && bLevel ? 0 : bFacing && bLevel ? 1 : bLine ? 2 : bLevel ? 3 : 4;
			const int32 Gap = Tier == 2 || Tier == 4 ? FMath::Abs(Levels[P] - Slot.Floor) : 0;
			const float Dist = FVector2f::DistSquared(Pane.AtM, Slot.CellM);
			const bool bBetter = Best == INDEX_NONE || Tier < BestTier
				|| (Tier == BestTier && (Gap < BestGap || (Gap == BestGap && (Levels[P] < BestLevel
				|| (Levels[P] == BestLevel && Dist < BestDist)))));
			// Tiers 0, 1 and 3 hold one storey only, so the storey comparison never decides between their panes.
			if (bBetter)
			{
				Best = P;
				BestTier = Tier;
				BestGap = Gap;
				BestLevel = Levels[P];
				BestDist = Dist;
			}
		}
		Places[S].Pane = Best;
		Places[S].Tier = BestTier + 1;
	}
	// Slots sharing a pane stand across its width: n men, one every width / n, centred.
	TArray<int32> Count, Taken;
	Count.Init(0, Panes.Num());
	Taken.Init(0, Panes.Num());
	for (const FPlace& Place : Places)
	{
		++Count[Place.Pane];
	}
	for (FPlace& Place : Places)
	{
		const FPane& Pane = Panes[Place.Pane];
		const int32 N = Count[Place.Pane];
		const int32 J = Taken[Place.Pane]++;
		const float Step = Pane.WidthM / static_cast<float>(N);
		const float Offset = (static_cast<float>(J) - 0.5f * static_cast<float>(N - 1)) * Step;
		const FVector2f Tangent(-Pane.OutM.Y, Pane.OutM.X);
		Place.AtM = Pane.AtM + Pane.OutM * StandOutM + Tangent * Offset;
		Place.FeetCm = Pane.BottomCm - FeetUnderSillM * ContentionCoords::CmPerMetre;
	}
	return Places;
}
} // namespace ContentionGarrisonWindows
