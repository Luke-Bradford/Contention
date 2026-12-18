#include "ContentionHearth.h"

#include "HAL/IConsoleManager.h"

namespace
{
struct FHearthFirstRow
{
	const TCHAR* Id;
	int32 First;
	int32 Count;
};
#include "ContentionHearthTable.inl"

static_assert(UE_ARRAY_COUNT(GHearthFlux) == 64 && UE_ARRAY_COUNT(GGableFlux) == 64, "the packs' flux is 64 frames");

TAutoConsoleVariable<int32> CVarHearth(TEXT("Contention.Hearth"), 1,
	TEXT("#1105: 1 draws Codex's window fire (M_Hearth, M_HearthPane, M_Streak) and fallen-roof fire (M_Gable) where they are "
		 "built; 0 the #1073 look (flipbook flames in the openings and through the roof, the rectangular soot)."),
	ECVF_Default);

const TMap<FString, int32>& Firsts()
{
	static const TMap<FString, int32> Map = [] {
		TMap<FString, int32> M;
		M.Reserve(UE_ARRAY_COUNT(GHearthFirst));
		for (const FHearthFirstRow& Row : GHearthFirst)
		{
			M.Add(Row.Id, Row.First);
		}
		return M;
	}();
	return Map;
}

float Frac(float X)
{
	return X - FMath::FloorToFloat(X); // Python's x % 1: in [0, 1) for negative x too
}

// A stable hash in [0, 1) of a seed, an index and a salt.
float Unit(uint32 Seed, int32 Index, uint32 Salt)
{
	const uint32 H = HashCombine(HashCombine(GetTypeHash(Seed), GetTypeHash(Salt)), GetTypeHash(static_cast<uint32>(Index) * 2246822519u));
	return static_cast<float>(H >> 8) / static_cast<float>(1u << 24);
}
} // namespace

namespace ContentionHearth
{
bool Enabled()
{
	return CVarHearth.GetValueOnGameThread() != 0;
}

const TCHAR* HearthSha256()
{
	return GHearthSha256;
}

const TCHAR* GableSha256()
{
	return GGableSha256;
}

int32 FirstTile(FStringView PieceId)
{
	const int32* First = Firsts().FindByHash(GetTypeHash(PieceId), PieceId);
	return First ? *First : 0;
}

FString StreakMaterialPath(FStringView RuinMaterialName)
{
	static const FStringView Prefix = TEXT("M_Ruin_");
	if (!RuinMaterialName.StartsWith(Prefix, ESearchCase::CaseSensitive))
	{
		return FString();
	}
	const FStringView Family = RuinMaterialName.RightChop(Prefix.Len());
	if (Family != TEXT("render") && Family != TEXT("brick") && Family != TEXT("stone"))
	{
		return FString(); // the dust skirt (M_Ruin_<f>_Dust) and anything else keep their material
	}
	return FString::Printf(TEXT("%s/M_Streak_%.*s.M_Streak_%.*s"), StreakRoot, Family.Len(), Family.GetData(), Family.Len(), Family.GetData());
}

TConstArrayView<float> HearthFlux()
{
	return MakeArrayView(GHearthFlux);
}

float HearthFps()
{
	return GHearthFps;
}

TConstArrayView<float> GableFlux()
{
	return MakeArrayView(GGableFlux);
}

float GableFps()
{
	return GGableFps;
}

float Sample(TConstArrayView<float> Flux, float Phase)
{
	const int32 N = Flux.Num();
	if (N == 0 || !FMath::IsFinite(Phase))
	{
		return 0.f;
	}
	const float P = Frac(Phase) * static_cast<float>(N);
	const int32 I = FMath::Min(FMath::FloorToInt(P), N - 1);
	const float T = P - static_cast<float>(I);
	return Flux[I] * (1.f - T) + Flux[(I + 1) % N] * T;
}

bool Bounds(const ContentionRuinFire::FOpening& Opening, FCube& Out)
{
	const float W = Opening.SpanWM, H = Opening.SpanHM;
	if (!FMath::IsFinite(Opening.XM) || !FMath::IsFinite(Opening.ZM) || !FMath::IsFinite(W) || !FMath::IsFinite(H) || !(FMath::Min(W, H) > 0.f))
	{
		return false;
	}
	const float Depth = FMath::Min(0.68f, H * 0.49f);
	Out.CentreM = FVector(Opening.XM, -RecessM - 0.5f * Depth, Opening.ZM);
	Out.SizeM = FVector(1.536f * W, Depth, 1.536f * H / 1.12f);
	return true;
}

FTransform CubeToWorld(const FCube& Local, const FTransform& PieceToWorld)
{
	// No local rotation: the product puts the centre through the piece (its scale once), multiplies the scales and keeps the piece's
	// rotation, exactly, even with a non-uniform piece scale.
	return FTransform(FQuat::Identity, Local.CentreM * 100.0, Local.SizeM) * PieceToWorld;
}

bool Panel(float WidthM, float HeightM, float SideM, float AboveM, FPane& Out)
{
	if (!FMath::IsFinite(WidthM) || !FMath::IsFinite(HeightM) || !FMath::IsFinite(SideM) || !FMath::IsFinite(AboveM)
		|| !(FMath::Min(WidthM, HeightM) > 0.f) || FMath::Min(SideM, AboveM) < 0.f)
	{
		return false;
	}
	const float W = WidthM + 2.f * FMath::Min(SideM, PaneSideMaxM);
	const float H = HeightM + FMath::Min(AboveM, PaneAboveMaxM);
	const float D = FMath::Min(0.68f, HeightM * 0.49f);
	Out.Cube.CentreM = FVector(0.f, PaneProudM - 0.5f * D, 0.5f * H);
	Out.Cube.SizeM = FVector(W, D, H);
	Out.WidthRatio = WidthM / W;
	Out.HeightRatio = HeightM / H;
	return true;
}

bool Payload(float AgeS, int32 Stage, TConstArrayView<TOptional<FSource>> Sources, float (&Out)[WallFloats], TArray<FFlame>& Flames)
{
	FMemory::Memzero(Out);
	Flames.Reset();
	if (Stage < ContentionBuildingFire::StageNone || Stage > ContentionBuildingFire::StageOut)
	{
		return false;
	}
	if (Stage == ContentionBuildingFire::StageNone || Stage == ContentionBuildingFire::StageOut)
	{
		return true; // reset may already have released the old ignition clock and opening table
	}
	if (!FMath::IsFinite(AgeS) || AgeS < 0.f || Sources.Num() > Slots)
	{
		return false;
	}
	const TConstArrayView<float> Flux = HearthFlux();
	const float Rate = HearthFps() / static_cast<float>(Flux.Num());
	const bool bDeposits = Stage == ContentionBuildingFire::StageBurning || Stage == ContentionBuildingFire::StageUntenable;
	for (int32 I = 0; I < Sources.Num(); ++I)
	{
		if (!Sources[I].IsSet())
		{
			continue;
		}
		const FSource& S = Sources[I].GetValue();
		if (!FMath::IsFinite(S.Offset) || !(S.Level >= 0.f && S.Level <= 1.f) || !FMath::IsFinite(S.ElapsedS) || S.ElapsedS < 0.f
			|| S.ElapsedS > AgeS + ClockEpsilonS)
		{
			FMemory::Memzero(Out);
			Flames.Reset();
			return false; // a window alight before ignition: the fire clock was not restored on a rebuild
		}
		const float Elapsed = FMath::Min(S.ElapsedS, AgeS);
		const float Phase = Frac(S.Offset + AgeS * Rate);
		if (bDeposits)
		{
			// Smoke starts at every opening; flames deepen the mark over that opening only, a newly lit one starting pale.
			const float Amount = 0.18f * FMath::Min(1.f, AgeS / 16.f) + 0.82f * FMath::Min(1.f, Elapsed / 12.f);
			Out[I] = Amount * (0.86f + 0.14f * Frac(S.Offset));
			Out[Slots + I] = S.Level * Sample(Flux, Phase);
		}
		if (S.Level > 0.f)
		{
			Flames.Add(FFlame{I, Phase, S.Level, Frac(S.Offset) >= 0.5f ? 1.f : 0.f});
		}
	}
	return true;
}

int32 TemplateCount()
{
	return UE_ARRAY_COUNT(GHearthTemplates);
}

const FTemplate& TemplateFor(uint32 Building, int32 Window)
{
	const int32 N = TemplateCount();
	const int32 Pick = FMath::Min(N - 1, FMath::FloorToInt(Unit(Building, Window, 0x7E3Au) * static_cast<float>(N)));
	return GHearthTemplates[Pick];
}

float PhaseOffset(uint32 Seed, int32 Window)
{
	return Unit(Seed, Window, 0x0FF5u);
}

float LitAtS(uint32 Seed, int32 Window, const ContentionBuildingFire::FLook& Look, float UntenableS)
{
	const float Rank = ContentionBuildingFire::WindowRank(Seed, Window);
	if (Look.FirstFlameShare > 0.f && Rank < Look.FirstFlameShare)
	{
		const float At = Look.FirstFlamesS > 0.f ? Rank / Look.FirstFlameShare * Look.FirstFlamesS : 0.f;
		return FMath::Min(At, UntenableS);
	}
	return UntenableS; // from stage 2 every window burns
}

FSource SourceAt(uint32 Seed, int32 Window, float AgeS, bool bAlight, float Level, const ContentionBuildingFire::FLook& Look, float UntenableS)
{
	FSource S;
	S.Offset = PhaseOffset(Seed, Window);
	if (bAlight && Level > 0.f)
	{
		S.Level = FMath::Clamp(Level, 0.f, 1.f);
		S.ElapsedS = FMath::Clamp(AgeS - LitAtS(Seed, Window, Look, UntenableS), 0.f, FMath::Max(0.f, AgeS));
	}
	return S;
}

int32 GableContactCount()
{
	return UE_ARRAY_COUNT(GGableContacts);
}

const FGableContact* FindContact(FStringView PieceId)
{
	for (const FGableContact& C : GGableContacts)
	{
		if (PieceId.Equals(C.PieceId, ESearchCase::CaseSensitive))
		{
			return &C;
		}
	}
	return nullptr;
}

float GableCycle(float GameS, uint32 Seed, int32 Bay)
{
	return Frac(GameS * GableFps() / static_cast<float>(GableFlux().Num()) + Unit(Seed, Bay, 0x6AB1u));
}

bool GableMirror(uint32 Seed, int32 Bay)
{
	return Unit(Seed, Bay, 0x3141u) >= 0.5f;
}

bool Inside(TConstArrayView<FVector2f> Polygon, FVector2f P)
{
	bool bIn = false;
	for (int32 I = 0, J = Polygon.Num() - 1; I < Polygon.Num(); J = I++)
	{
		const FVector2f& A = Polygon[I];
		const FVector2f& B = Polygon[J];
		if ((A.Y > P.Y) != (B.Y > P.Y) && P.X < (B.X - A.X) * (P.Y - A.Y) / (B.Y - A.Y) + A.X)
		{
			bIn = !bIn;
		}
	}
	return bIn;
}

TArray<int32> KeepBays(TConstArrayView<FVector2f> Polygon, TConstArrayView<FVector2f> CentresM)
{
	TArray<int32> Kept;
	for (int32 I = 0; I < CentresM.Num() && Kept.Num() < MaxBays; ++I)
	{
		if (!Inside(Polygon, CentresM[I]))
		{
			continue; // a source outside the standing footprint
		}
		bool bApart = true;
		for (int32 K : Kept)
		{
			bApart = bApart && FVector2f::Distance(CentresM[K], CentresM[I]) >= MinApartM;
		}
		if (bApart)
		{
			Kept.Add(I); // not a duplicate placement
		}
	}
	return Kept;
}
} // namespace ContentionHearth
