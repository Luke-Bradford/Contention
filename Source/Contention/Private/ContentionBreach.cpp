#include "ContentionBreach.h"

#include "simcore/grid.h"
#include "simcore/los.h"

namespace ContentionBreach
{
namespace
{
// A building the breach rules still treat as a wall of rooms: not ruined (engineers.md 3, refusal 3).
bool IsStandingBuilding(const simcore::World& World, simcore::CellXY Cell, uint32& OutBuilding)
{
	const std::optional<std::uint32_t> B = World.buildingAt(Cell);
	if (!B || World.buildingState(*B) >= static_cast<int32>(simcore::BuildingDamageState::Ruined))
	{
		return false;
	}
	OutBuilding = *B;
	return true;
}

// How far a satchel sits off A's centre toward P: just outside the wall face (walls are 0.4-0.6 m thick, hedges a metre).
constexpr float SatchelOffsetM = 0.55f;
} // namespace

bool IsBreachable(const simcore::World& World, simcore::CellXY Cell)
{
	if (!World.grid())
	{
		return false;
	}
	uint32 Building = 0;
	if (IsStandingBuilding(World, Cell, Building))
	{
		return true;
	}
	const simcore::Feature F = simcore::featureOfCell(World.grid(), Cell);
	return F == simcore::Feature::Wall || F == simcore::Feature::Hedge;
}

TOptional<simcore::CellXY> AimHint(const simcore::World& World, simcore::CellXY Cell)
{
	if (!IsBreachable(World, Cell))
	{
		return {};
	}
	uint32 Building = 0;
	if (!IsStandingBuilding(World, Cell, Building))
	{
		return Cell;
	}
	// The facade is sorted y then x, so a strict < keeps the lower y, then the lower x, as the sim's pick does.
	TOptional<simcore::CellXY> Best;
	int64 BestSq = 0;
	for (const simcore::CellXY A : World.buildingInfo(Building).facade)
	{
		const int64 Dx = static_cast<int64>(A.x) - Cell.x;
		const int64 Dy = static_cast<int64>(A.y) - Cell.y;
		if (const int64 Sq = Dx * Dx + Dy * Dy; !Best || Sq < BestSq)
		{
			Best = A;
			BestSq = Sq;
		}
	}
	return Best;
}

FString ChargesLabel(uint32 Charges)
{
	return FString::Printf(TEXT("Charges %u"), Charges);
}

FString StateLabel(simcore::BreachState State, uint32 Progress, uint32 PlaceTicks, bool bSmall)
{
	switch (State)
	{
	case simcore::BreachState::Approaching:
		return bSmall ? FString(TEXT("Breach")) : FString(TEXT("Breaching"));
	case simcore::BreachState::Placing:
	{
		const uint32 Left = PlaceTicks > Progress ? PlaceTicks - Progress : 0;
		const uint32 Seconds = (Left + simcore::kTicksPerSecond - 1) / simcore::kTicksPerSecond;
		return bSmall ? FString::Printf(TEXT("Place %u"), Seconds) : FString::Printf(TEXT("Placing %u s"), Seconds);
	}
	case simcore::BreachState::None:
		break;
	}
	return FString();
}

FString CountdownText(uint32 BlastTick, uint32 NowTick)
{
	const uint32 Left = BlastTick > NowTick ? BlastTick - NowTick : 0;
	return FString::Printf(TEXT("%u s"), (Left + simcore::kTicksPerSecond - 1) / simcore::kTicksPerSecond);
}

ContentionHud::FPointToast BreachToast(const FString& Who, bool bOurs)
{
	return bOurs ? ContentionHud::FPointToast{Who + TEXT(": breach blown"), true}
				 : ContentionHud::FPointToast{TEXT("Wall breached"), false};
}

FIntPoint FaceStep(simcore::CellXY A, const TOptional<simcore::CellXY>& P, FVector2f Toward)
{
	if (P)
	{
		return FIntPoint(P->x - A.x, P->y - A.y);
	}
	const simcore::Vec2 Centre = simcore::GameplayGrid::cellCentre(static_cast<uint32>(A.x), static_cast<uint32>(A.y));
	const float Dx = Toward.X - static_cast<float>(Centre.x);
	const float Dy = Toward.Y - static_cast<float>(Centre.y);
	if (FMath::Abs(Dx) >= FMath::Abs(Dy))
	{
		return FIntPoint(Dx >= 0.f ? 1 : -1, 0);
	}
	return FIntPoint(0, Dy >= 0.f ? 1 : -1);
}

FVector2f SatchelAt(simcore::CellXY A, FIntPoint Step)
{
	const simcore::Vec2 Centre = simcore::GameplayGrid::cellCentre(static_cast<uint32>(A.x), static_cast<uint32>(A.y));
	return FVector2f(static_cast<float>(Centre.x) + Step.X * SatchelOffsetM, static_cast<float>(Centre.y) + Step.Y * SatchelOffsetM);
}
} // namespace ContentionBreach
