#include "ContentionGarrisonWindows.h"

#include "Algo/BinarySearch.h"
#include "ContentionCoords.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"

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
	P.HeightM = static_cast<float>(FMath::Abs(Scale.Z));
	P.BottomCm = static_cast<float>(Centre.Z - FMath::Abs(Scale.Z) * ContentionCoords::CmPerMetre * 0.5);
	const FVector2f OutSim = ContentionCoords::ToSim(Out * ContentionCoords::CmPerMetre); // a direction: same axes, no offset
	P.OutM = OutSim.GetSafeNormal();
	return P;
}

void MeshPanes(const UStaticMesh& Mesh, const FTransform& MeshToWorld, TArray<FPane>& Out)
{
	Out.Reset();
	for (int32 I = 0; I < MaxSockets; ++I)
	{
		const UStaticMeshSocket* Socket = Mesh.FindSocket(FName(*FString::Printf(TEXT("%s%02d"), SocketPrefix, I)));
		if (!Socket)
		{
			break;
		}
		Out.Add(PaneFromSocket(FTransform(Socket->RelativeRotation, Socket->RelativeLocation, Socket->RelativeScale) * MeshToWorld));
	}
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

FWindowBook::FWindowBook(TArray<FPane> InPanes, TArray<FSlot> InSlots)
	: Panes(MoveTemp(InPanes))
	, Slots(MoveTemp(InSlots))
{
	Levels = PaneLevels(Panes);
	Men.Init(0, Panes.Num());
}

FPlace FWindowBook::Place(int32 SlotIndex) const
{
	const FSlot& Slot = Slots[SlotIndex];
	// The best pane by (men there, tier, storey distance, storey, distance to the cell, index): lower is better. The men come first,
	// so any free pane beats every shared one, and a shared one with fewer men beats one with more.
	int32 Best = INDEX_NONE;
	int32 BestMen = 0, BestTier = 0, BestGap = 0, BestLevel = 0;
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
		const int32 M = Men[P];
		// Tiers 0, 1 and 3 hold one storey only, so the storey comparison never decides between their panes.
		const bool bBetter = Best == INDEX_NONE || M < BestMen || (M == BestMen && (Tier < BestTier
			|| (Tier == BestTier && (Gap < BestGap || (Gap == BestGap && (Levels[P] < BestLevel
			|| (Levels[P] == BestLevel && Dist < BestDist)))))));
		if (bBetter)
		{
			Best = P;
			BestMen = M;
			BestTier = Tier;
			BestGap = Gap;
			BestLevel = Levels[P];
			BestDist = Dist;
		}
	}
	FPlace Out;
	if (Best == INDEX_NONE)
	{
		return Out;
	}
	// The lowest spot at that pane nobody holds. Spots of one pane are unique (each was the lowest free one when it was taken), so
	// one of 0 .. men there is free.
	int32 Spot = 0;
	for (bool bTaken = true; bTaken; )
	{
		bTaken = false;
		for (const FHeld& H : Held)
		{
			if (H.Place.Pane == Best && H.Place.Spot == Spot)
			{
				bTaken = true;
				++Spot;
				break;
			}
		}
	}
	const FPane& Pane = Panes[Best];
	const FVector2f Tangent(-Pane.OutM.Y, Pane.OutM.X);
	Out.Pane = Best;
	Out.Tier = BestTier + 1;
	Out.Spot = Spot;
	Out.AtM = Pane.AtM + Pane.OutM * StandOutM + Tangent * (SpotAcross[Spot % NumSpots] * Pane.WidthM);
	Out.FeetCm = Pane.BottomCm - FeetUnderSillM * ContentionCoords::CmPerMetre;
	return Out;
}

bool FWindowBook::Update(TConstArrayView<FOccupant> Inside)
{
	if (Panes.IsEmpty())
	{
		return false;
	}
	// The men inside now, by soldier id (then slot), each once.
	TArray<FOccupant> Now;
	Now.Reserve(Inside.Num());
	for (const FOccupant& O : Inside)
	{
		if (Slots.IsValidIndex(O.Slot))
		{
			Now.Add(O);
		}
	}
	Now.Sort([](const FOccupant& A, const FOccupant& B) { return A.Soldier != B.Soldier ? A.Soldier < B.Soldier : A.Slot < B.Slot; });
	int32 Kept = 0;
	for (int32 I = 0; I < Now.Num(); ++I)
	{
		if (Kept == 0 || Now[Kept - 1].Soldier != Now[I].Soldier)
		{
			Now[Kept++] = Now[I];
		}
	}
	Now.SetNum(Kept);
	bool bChanged = false;
	// Release first: a man gone, or at another slot, frees his pane before anyone is placed.
	int32 Stay = 0;
	for (int32 H = 0; H < Held.Num(); ++H)
	{
		const int32 At = Algo::LowerBoundBy(Now, Held[H].Soldier, &FOccupant::Soldier);
		if (Now.IsValidIndex(At) && Now[At].Soldier == Held[H].Soldier && Now[At].Slot == Held[H].Slot)
		{
			Held[Stay++] = Held[H];
		}
		else
		{
			--Men[Held[H].Place.Pane];
			bChanged = true;
		}
	}
	Held.SetNum(Stay);
	// Then the newcomers, in soldier order.
	for (const FOccupant& O : Now)
	{
		const int32 At = Algo::LowerBoundBy(Held, O.Soldier, &FHeld::Soldier);
		if (Held.IsValidIndex(At) && Held[At].Soldier == O.Soldier)
		{
			continue;
		}
		FHeld New;
		New.Soldier = O.Soldier;
		New.Slot = O.Slot;
		New.Place = Place(O.Slot); // a pane is always found: Panes is not empty (the early return above)
		++Men[New.Place.Pane];
		Held.Insert(New, At);
		bChanged = true;
	}
	return bChanged;
}

const FPlace* FWindowBook::PlaceOf(uint32 Soldier) const
{
	const int32 At = Algo::LowerBoundBy(Held, Soldier, &FHeld::Soldier);
	return Held.IsValidIndex(At) && Held[At].Soldier == Soldier ? &Held[At].Place : nullptr;
}

int32 FWindowBook::PanesUsed() const
{
	int32 Used = 0;
	for (const int32 M : Men)
	{
		Used += M > 0 ? 1 : 0;
	}
	return Used;
}

int32 FWindowBook::MenSharing() const
{
	int32 Sharing = 0;
	for (const int32 M : Men)
	{
		Sharing += M > 1 ? M : 0;
	}
	return Sharing;
}
} // namespace ContentionGarrisonWindows
