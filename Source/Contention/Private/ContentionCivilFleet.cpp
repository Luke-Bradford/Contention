#include "ContentionCivilFleet.h"

namespace ContentionCivilFleet
{
namespace
{
const FBody BodyTable[] = {
	{TEXT("saloon"), 4.3f},   {TEXT("hatch"), 3.65f}, {TEXT("panel_van"), 5.2f},
	{TEXT("box_lorry"), 7.0f}, {TEXT("mpv"), 4.6f},    {TEXT("estate"), 4.7f},
	{TEXT("minibus"), 5.5f},  {TEXT("pickup"), 4.9f}, {TEXT("city_bus"), 10.8f},
};

bool IsPlainId(const FString& S)
{
	if (S.IsEmpty())
	{
		return false;
	}
	for (const TCHAR C : S)
	{
		if (!((C >= TEXT('a') && C <= TEXT('z')) || (C >= TEXT('0') && C <= TEXT('9')) || C == TEXT('_')))
		{
			return false;
		}
	}
	return true;
}
} // namespace

TConstArrayView<FBody> Bodies()
{
	return MakeArrayView(BodyTable);
}

bool IsCarAsset(const FString& PropAsset)
{
	return PropAsset == TEXT("car_parked") || PropAsset == TEXT("car_burnt");
}

FString FleetState(const FString& SimStateId)
{
	if (SimStateId == TEXT("parked") || SimStateId == TEXT("shot_up") || SimStateId == TEXT("husk")
		|| SimStateId == TEXT("flipped") || SimStateId == TEXT("crushed"))
	{
		return SimStateId;
	}
	return SimStateId == TEXT("burning") ? FString(TEXT("burnt")) : FString();
}

TArray<FString> StateFallbacks(const FString& State)
{
	TArray<FString> Out{State};
	if (State == TEXT("flipped") || State == TEXT("crushed"))
	{
		Out.Add(TEXT("husk"));
	}
	if (State != TEXT("parked") && State != TEXT("shot_up"))
	{
		Out.Add(TEXT("shot_up"));
	}
	if (State != TEXT("parked"))
	{
		Out.Add(TEXT("parked"));
	}
	return Out;
}

FString AssetId(const FString& Body, const FString& State)
{
	return IsPlainId(Body) && IsPlainId(State) ? Body + TEXT("_") + State : FString();
}

FString MeshPath(const FString& Id)
{
	return IsPlainId(Id) ? FString::Printf(TEXT("/Game/Environment/Street/Assets/%s/%s/StaticMeshes/SM_%s.SM_%s"), *Id, *Id, *Id, *Id)
						 : FString();
}

int32 PickBody(uint32 Hash, float LongSideM)
{
	TArray<int32, TInlineAllocator<9>> Fits;
	int32 Closest = 0;
	for (int32 I = 0; I < UE_ARRAY_COUNT(BodyTable); ++I)
	{
		const float Length = BodyTable[I].LengthM;
		if (Length >= LongSideM - BodyFitBelowM && Length <= LongSideM + BodyFitAboveM)
		{
			Fits.Add(I);
		}
		if (FMath::Abs(Length - LongSideM) < FMath::Abs(BodyTable[Closest].LengthM - LongSideM))
		{
			Closest = I;
		}
	}
	return Fits.IsEmpty() ? Closest : Fits[Hash % static_cast<uint32>(Fits.Num())];
}
} // namespace ContentionCivilFleet
