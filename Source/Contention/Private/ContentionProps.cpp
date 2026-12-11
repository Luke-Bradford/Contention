#include "ContentionProps.h"

#include "Algo/AnyOf.h"
#include "simcore/grid.h"

namespace ContentionProps
{
namespace
{
constexpr float CellM = static_cast<float>(simcore::kCellSizeM);

FVector2f Centre(FIntPoint C)
{
	return FVector2f((static_cast<float>(C.X) + 0.5f) * CellM, (static_cast<float>(C.Y) + 0.5f) * CellM);
}

bool Touch(FIntPoint A, FIntPoint B)
{
	return A != B && FMath::Abs(A.X - B.X) <= 1 && FMath::Abs(A.Y - B.Y) <= 1;
}
} // namespace

TArray<FSegment> FenceSegments(TConstArrayView<FIntPoint> Cells)
{
	TArray<FSegment> Out;
	const int32 Num = Cells.Num();
	if (Num == 0)
	{
		return Out;
	}
	const float HalfM = CellM * 0.5f;
	FVector2f Overall = Centre(Cells[Num - 1]) - Centre(Cells[0]);
	Overall = Overall.IsNearlyZero() ? FVector2f(1.f, 0.f) : Overall.GetSafeNormal();
	for (int32 Start = 0; Start < Num;)
	{
		int32 End = Start;
		while (End + 1 < Num && Touch(Cells[End], Cells[End + 1]))
		{
			++End;
		}
		if (End == Start)
		{
			const FVector2f C = Centre(Cells[Start]);
			Out.Add({C - Overall * HalfM, C + Overall * HalfM});
		}
		else
		{
			const int32 First = Out.Num();
			for (int32 I = Start; I < End; ++I)
			{
				Out.Add({Centre(Cells[I]), Centre(Cells[I + 1])});
			}
			FSegment& Head = Out[First];
			Head.From -= (Head.To - Head.From).GetSafeNormal() * HalfM;
			FSegment& Tail = Out.Last();
			Tail.To += (Tail.To - Tail.From).GetSafeNormal() * HalfM;
		}
		Start = End + 1;
	}
	return Out;
}

FBox2f CellBox(TConstArrayView<FIntPoint> Cells)
{
	FBox2f Box(ForceInit);
	for (const FIntPoint& C : Cells)
	{
		Box += FVector2f(static_cast<float>(C.X), static_cast<float>(C.Y)) * CellM;
		Box += FVector2f(static_cast<float>(C.X + 1), static_cast<float>(C.Y + 1)) * CellM;
	}
	return Box;
}

bool NearestRoad(const simcore::GameplayGrid& Grid, TConstArrayView<FIntPoint> Cells, int32 ReachCells, FVector2f& Out)
{
	if (Cells.IsEmpty())
	{
		return false;
	}
	FIntPoint Lo = Cells[0], Hi = Cells[0];
	for (const FIntPoint& C : Cells)
	{
		Lo = Lo.ComponentMin(C);
		Hi = Hi.ComponentMax(C);
	}
	const FVector2f BoxCentre = CellBox(Cells).GetCenter();
	const int32 W = static_cast<int32>(Grid.width()), H = static_cast<int32>(Grid.height());
	float Best = TNumericLimits<float>::Max();
	for (int32 Y = FMath::Max(0, Lo.Y - ReachCells); Y <= FMath::Min(H - 1, Hi.Y + ReachCells); ++Y)
	{
		for (int32 X = FMath::Max(0, Lo.X - ReachCells); X <= FMath::Min(W - 1, Hi.X + ReachCells); ++X)
		{
			const simcore::TerrainClass T = Grid.terrainAt(static_cast<uint32>(X), static_cast<uint32>(Y));
			if (T != simcore::TerrainClass::Road && T != simcore::TerrainClass::Track)
			{
				continue;
			}
			const bool bInReach = Algo::AnyOf(Cells, [&](const FIntPoint& C) {
				return FMath::Max(FMath::Abs(C.X - X), FMath::Abs(C.Y - Y)) <= ReachCells;
			});
			const float D = FVector2f::DistSquared(Centre(FIntPoint(X, Y)), BoxCentre);
			if (bInReach && D < Best)
			{
				Best = D;
				Out = Centre(FIntPoint(X, Y));
			}
		}
	}
	return Best < TNumericLimits<float>::Max();
}

FPlacement Fit(const FBox2f& Box, FVector2f MeshSizeM, uint32 Hash, const FVector2f* FaceToward)
{
	FPlacement Out;
	if (!Box.bIsValid)
	{
		return Out;
	}
	Out.CentreM = Box.GetCenter();
	const FVector2f Size = Box.GetSize();
	const bool bSquare = FMath::IsNearlyEqual(Size.X, Size.Y, 0.01f);
	const bool bBoxAlongX = Size.X >= Size.Y;
	const bool bMeshAlongX = MeshSizeM.X >= MeshSizeM.Y;
	// Quarter turns (0..3, counter-clockwise seen from above) that lay the mesh's long side along the box's long side.
	TArray<int32, TInlineAllocator<4>> Turns;
	if (bSquare)
	{
		Turns = {0, 1, 2, 3};
	}
	else
	{
		const int32 Base = bBoxAlongX == bMeshAlongX ? 0 : 1;
		Turns = {Base, Base + 2};
	}
	int32 Pick = static_cast<int32>(Hash % static_cast<uint32>(Turns.Num()));
	if (FaceToward)
	{
		const FVector2f Toward = *FaceToward - Out.CentreM;
		if (!Toward.IsNearlyZero())
		{
			// The front (+y at turn 0) after each turn, exactly: no trig, so equal dot products are exact ties and go to
			// the first turn in the list.
			static const FVector2f Fronts[4] = {{0.f, 1.f}, {-1.f, 0.f}, {0.f, -1.f}, {1.f, 0.f}};
			float Best = -TNumericLimits<float>::Max();
			for (int32 I = 0; I < Turns.Num(); ++I)
			{
				const float Dot = FVector2f::DotProduct(Fronts[Turns[I]], Toward);
				if (Dot > Best)
				{
					Best = Dot;
					Pick = I;
				}
			}
		}
	}
	Out.YawDeg = 90.f * static_cast<float>(Turns[Pick]);
	const bool bQuarter = Turns[Pick] % 2 == 1;
	const float ExtX = bQuarter ? MeshSizeM.Y : MeshSizeM.X;
	const float ExtY = bQuarter ? MeshSizeM.X : MeshSizeM.Y;
	if (ExtX > 0.f)
	{
		Out.Scale = FMath::Min(Out.Scale, (Size.X + 2.f * OverhangM) / ExtX);
	}
	if (ExtY > 0.f)
	{
		Out.Scale = FMath::Min(Out.Scale, (Size.Y + 2.f * OverhangM) / ExtY);
	}
	return Out;
}

EStateLook StateLook(const FString& StateId, bool bGone, float HeightRatio)
{
	if (bGone || StateId == TEXT("burnt"))
	{
		return EStateLook::Hide;
	}
	if (StateId == TEXT("flipped"))
	{
		return EStateLook::Flip;
	}
	return HeightRatio < 0.95f ? EStateLook::Squash : EStateLook::Stand;
}

FTransform StateTransform(const FTransform& Base, EStateLook Look, float HeightRatio, const FBoxSphereBounds& LocalBounds)
{
	FTransform At = Base;
	const FVector Scale = Base.GetScale3D();
	switch (Look)
	{
	case EStateLook::Hide:
		At.SetScale3D(FVector(KINDA_SMALL_NUMBER));
		break;
	case EStateLook::Squash:
	{
		const float Spread = 1.f + (1.f - HeightRatio) * 0.25f;
		At.SetScale3D(FVector(Scale.X * Spread, Scale.Y * Spread, Scale.Z * HeightRatio));
		break;
	}
	case EStateLook::Flip:
	{
		// Half a turn about the horizontal axis along the mesh's longer side, through the middle of the mesh: the bounds'
		// middle stays where it was, so the roof ends where the wheels were and the height is unchanged.
		const FVector Axis = LocalBounds.BoxExtent.X >= LocalBounds.BoxExtent.Y ? FVector::XAxisVector : FVector::YAxisVector;
		const FVector Middle = LocalBounds.Origin * Scale;
		const FQuat Turned = Base.GetRotation() * FQuat(Axis, UE_PI);
		At.SetRotation(Turned);
		At.SetTranslation(Base.GetTranslation() + Base.GetRotation().RotateVector(Middle) - Turned.RotateVector(Middle));
		break;
	}
	default:
		break;
	}
	return At;
}
} // namespace ContentionProps
