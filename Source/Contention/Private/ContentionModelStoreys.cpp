#include "ContentionModelStoreys.h"

#include "ContentionBuildingMesh.h"
#include "ContentionCoords.h"

namespace ContentionModelStoreys
{
namespace
{
constexpr float ShellHeadM = ContentionBuildingMesh::ShellWindowSillM + ContentionBuildingMesh::ShellWindowHeightM;

// The lower median: the middle value, or the lower of the two middle ones (deterministic, and always one of the values).
float LowerMedian(TArray<float>& Values)
{
	Values.Sort();
	return Values[(Values.Num() - 1) / 2];
}
} // namespace

FStoreys FromPanes(TConstArrayView<ContentionGarrisonWindows::FPane> Panes, float GroundCm, float StoreyM, float WallTopM)
{
	FStoreys Out;
	if (Panes.IsEmpty() || !(StoreyM > ShellHeadM + KINDA_SMALL_NUMBER))
	{
		return Out;
	}
	// PaneLevels gives one level per pane, each 0 or more (its band among the sorted sills); anything else leaves no storeys.
	const TArray<int32> Levels = ContentionGarrisonWindows::PaneLevels(Panes);
	if (Levels.Num() != Panes.Num())
	{
		return Out;
	}
	int32 NumLevels = 0;
	for (const int32 L : Levels)
	{
		if (L < 0)
		{
			return Out;
		}
		NumLevels = FMath::Max(NumLevels, L + 1);
	}
	TArray<TArray<float>> Sills, Heads;
	Sills.SetNum(NumLevels);
	Heads.SetNum(NumLevels);
	for (int32 I = 0; I < Panes.Num(); ++I)
	{
		const float Sill = (Panes[I].BottomCm - GroundCm) / ContentionCoords::CmPerMetre;
		Sills[Levels[I]].Add(Sill);
		Heads[Levels[I]].Add(Sill + FMath::Max(0.f, Panes[I].HeightM));
	}
	for (int32 K = 0; K < NumLevels; ++K)
	{
		FStorey& S = Out.Storeys.AddDefaulted_GetRef();
		if (Sills[K].IsEmpty())
		{
			Out.Storeys.Reset(); // PaneLevels gives every band a pane; a gap would leave a storey with no window to map onto
			return Out;
		}
		S.SillM = LowerMedian(Sills[K]);
		S.HeadM = FMath::Max(S.SillM, LowerMedian(Heads[K])); // the k-th smallest head is over the k-th smallest sill anyway
	}
	const float GroundSill = Out.Storeys[0].SillM; // NumLevels >= 1: Panes is not empty (the early return), so neither is Levels
	for (int32 K = 0; K < NumLevels; ++K)
	{
		FStorey& S = Out.Storeys[K];
		S.FloorM = K == 0 ? FMath::Min(0.f, S.SillM) : FMath::Clamp(S.SillM - GroundSill, 0.f, S.SillM);
	}
	for (int32 K = 0; K < NumLevels; ++K)
	{
		FStorey& S = Out.Storeys[K];
		const float Ceiling = K + 1 < NumLevels ? Out.Storeys[K + 1].FloorM : S.HeadM + (StoreyM - ShellHeadM);
		S.CeilingM = FMath::Max(S.HeadM, FMath::Min(Ceiling, WallTopM));
	}
	return Out;
}

bool MapHeight(const FStoreys& Model, int32 Storey, float LocalM, float StoreyM, float& OutM)
{
	if (!Model.Storeys.IsValidIndex(Storey) || !(StoreyM > ShellHeadM + KINDA_SMALL_NUMBER))
	{
		return false;
	}
	const FStorey& S = Model.Storeys[Storey];
	const float SillM = ContentionBuildingMesh::ShellWindowSillM;
	if (LocalM <= 0.f)
	{
		OutM = S.FloorM + LocalM;
	}
	else if (LocalM <= SillM)
	{
		OutM = FMath::Lerp(S.FloorM, S.SillM, LocalM / SillM);
	}
	else if (LocalM <= ShellHeadM)
	{
		OutM = FMath::Lerp(S.SillM, S.HeadM, (LocalM - SillM) / ContentionBuildingMesh::ShellWindowHeightM);
	}
	else if (LocalM <= StoreyM)
	{
		OutM = FMath::Lerp(S.HeadM, S.CeilingM, (LocalM - ShellHeadM) / (StoreyM - ShellHeadM));
	}
	else
	{
		OutM = S.CeilingM + (LocalM - StoreyM);
	}
	return true;
}

ESpan MapSpan(const FStoreys& Model, int32 Storey, float LowM, float HighM, float StoreyM, float& InOutLowM, float& InOutHighM)
{
	if (Model.IsEmpty())
	{
		return ESpan::SimKept;
	}
	float LowOnModelM = 0.f, HighOnModelM = 0.f;
	if (!MapHeight(Model, Storey, LowM, StoreyM, LowOnModelM) || !MapHeight(Model, Storey, HighM, StoreyM, HighOnModelM))
	{
		return ESpan::Dropped;
	}
	InOutLowM = LowOnModelM;
	InOutHighM = HighOnModelM;
	return ESpan::Mapped;
}

bool MapSimHeight(const FStoreys& Model, float SimM, float StoreyM, float& OutM)
{
	if (!(StoreyM > 0.f))
	{
		return false;
	}
	const int32 Storey = FMath::Max(0, FMath::FloorToInt(SimM / StoreyM));
	return MapHeight(Model, Storey, SimM - static_cast<float>(Storey) * StoreyM, StoreyM, OutM);
}
} // namespace ContentionModelStoreys
