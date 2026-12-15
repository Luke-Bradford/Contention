#include "ContentionRelief.h"

#include "Dom/JsonObject.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace ContentionRelief
{
void FRelief::Sample(float XMetres, float YMetres, float& OutTarget, float& OutWeight) const
{
	if (!IsValid())
	{
		OutTarget = 0.f;
		OutWeight = 0.f;
		return;
	}
	const float FX = FMath::Clamp(XMetres / SpacingM, 0.f, static_cast<float>(Side - 1));
	const float FY = FMath::Clamp(YMetres / SpacingM, 0.f, static_cast<float>(Side - 1));
	const int32 I = FMath::Min(static_cast<int32>(FX), Side - 2);
	const int32 J = FMath::Min(static_cast<int32>(FY), Side - 2);
	const float U = FX - I;
	const float V = FY - J;
	auto Mix = [&](const TArray<float>& Values) {
		const float H00 = Values[J * Side + I];
		const float H11 = Values[(J + 1) * Side + I + 1];
		if (U >= V) // triangle (I, J), (I + 1, J), (I + 1, J + 1)
		{
			const float H10 = Values[J * Side + I + 1];
			return H00 + U * (H10 - H00) + V * (H11 - H10);
		}
		const float H01 = Values[(J + 1) * Side + I]; // triangle (I, J), (I + 1, J + 1), (I, J + 1)
		return H00 + V * (H01 - H00) + U * (H11 - H01);
	};
	OutTarget = Mix(Target);
	OutWeight = FMath::Clamp(Mix(Weight), 0.f, 1.f);
}

bool Parse(TConstArrayView<uint8> Raw, int32 Side, float SpacingM, FRelief& Out, FString& Error)
{
	if (Side < 2 || Side > 8193 || !(SpacingM > 0.f) || !FMath::IsFinite(SpacingM))
	{
		Error = FString::Printf(TEXT("side %d / spacing %f out of range"), Side, SpacingM);
		return false;
	}
	const int64 Count = static_cast<int64>(Side) * Side;
	if (Raw.Num() != Count * 2 * static_cast<int64>(sizeof(float)))
	{
		Error = FString::Printf(TEXT("%d bytes, expected %lld for %d x %d float pairs"), Raw.Num(),
			Count * 2 * static_cast<int64>(sizeof(float)), Side, Side);
		return false;
	}
	FRelief Made;
	Made.Side = Side;
	Made.SpacingM = SpacingM;
	Made.Target.SetNumUninitialized(static_cast<int32>(Count));
	Made.Weight.SetNumUninitialized(static_cast<int32>(Count));
	const uint8* Bytes = Raw.GetData();
	for (int64 K = 0; K < Count; ++K)
	{
		float Pair[2];
		FMemory::Memcpy(Pair, Bytes + K * sizeof(Pair), sizeof(Pair)); // little-endian file, little-endian hosts only (Windows)
		if (!FMath::IsFinite(Pair[0]) || !FMath::IsFinite(Pair[1]) || Pair[1] < 0.f || Pair[1] > 1.f)
		{
			Error = FString::Printf(TEXT("sample %lld is not a finite height with a weight in 0..1"), K);
			return false;
		}
		Made.Target[static_cast<int32>(K)] = Pair[0];
		Made.Weight[static_cast<int32>(K)] = Pair[1];
	}
	Out = MoveTemp(Made);
	return true;
}

bool CheckInfo(double Side, double SpacingM, int32& OutSide, float& OutSpacingM, FString& Error)
{
	// grade.json numbers arrive as doubles: check them before any cast (a huge or fractional side must not reach an int32).
	if (!FMath::IsFinite(Side) || Side != FMath::FloorToDouble(Side) || Side < 2.0 || Side > 8193.0)
	{
		Error = TEXT("grade.json side is not a whole number from 2 to 8193");
		return false;
	}
	if (!FMath::IsFinite(SpacingM) || SpacingM <= 0.0 || SpacingM > 1000.0)
	{
		Error = TEXT("grade.json spacing_m is not a number above 0 and up to 1000");
		return false;
	}
	OutSide = static_cast<int32>(Side);
	OutSpacingM = static_cast<float>(SpacingM);
	return true;
}

bool LoadStaged(FRelief& Out, FString& Error)
{
	const FString Dir = FPaths::Combine(FPaths::ProjectContentDir(), StagedDir);
	FString InfoText;
	if (!FFileHelper::LoadFileToString(InfoText, *FPaths::Combine(Dir, InfoName)))
	{
		Error = FString::Printf(TEXT("%s not staged (tools/unreal/stage_vale_grade.py)"), *FPaths::Combine(Dir, InfoName));
		return false;
	}
	TSharedPtr<FJsonObject> Info;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(InfoText), Info) || !Info.IsValid())
	{
		Error = TEXT("grade.json is not JSON");
		return false;
	}
	double Side = 0.0;
	double Spacing = 0.0;
	const TArray<TSharedPtr<FJsonValue>>* Origin = nullptr;
	if (!Info->TryGetNumberField(TEXT("side"), Side) || !Info->TryGetNumberField(TEXT("spacing_m"), Spacing)
		|| !Info->TryGetArrayField(TEXT("origin_m"), Origin) || Origin->Num() != 2 || !(*Origin)[0].IsValid()
		|| !(*Origin)[1].IsValid() || (*Origin)[0]->AsNumber() != 0.0 || (*Origin)[1]->AsNumber() != 0.0)
	{
		Error = TEXT("grade.json needs side, spacing_m and origin_m [0, 0]");
		return false;
	}
	int32 CheckedSide = 0;
	float CheckedSpacing = 0.f;
	if (!CheckInfo(Side, Spacing, CheckedSide, CheckedSpacing, Error))
	{
		return false;
	}
	TArray<uint8> Raw;
	if (!FFileHelper::LoadFileToArray(Raw, *FPaths::Combine(Dir, RawName)))
	{
		Error = FString::Printf(TEXT("%s missing"), *FPaths::Combine(Dir, RawName));
		return false;
	}
	return Parse(Raw, CheckedSide, CheckedSpacing, Out, Error);
}
} // namespace ContentionRelief
