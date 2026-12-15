#include "ContentionValePlants.h"

#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace ContentionValePlants
{
namespace
{
constexpr float MaxCoordM = 100000.f; // far beyond any map; keeps the placement maths finite
constexpr float MaxSizeM = 100.f;     // a plant's height or radius

bool KindOf(const FString& Name, EKind& Out)
{
	static const TCHAR* const Names[] = {TEXT("grass"), TEXT("rush"), TEXT("scrub"), TEXT("fruit"), TEXT("alder")};
	for (int32 I = 0; I < static_cast<int32>(EKind::Count); ++I)
	{
		if (Name == Names[I])
		{
			Out = static_cast<EKind>(I);
			return true;
		}
	}
	return false;
}
} // namespace

bool Parse(const FString& Json, TArray<FPlant>& Out, FString& Error)
{
	Out.Reset();
	TSharedPtr<FJsonObject> Root;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Root) || !Root.IsValid())
	{
		Error = TEXT("plants.json is not JSON");
		return false;
	}
	const TArray<TSharedPtr<FJsonValue>>* Records = nullptr;
	if (!Root->TryGetArrayField(TEXT("instances"), Records))
	{
		Error = TEXT("plants.json has no instances");
		return false;
	}
	Out.Reserve(Records->Num());
	for (int32 I = 0; I < Records->Num(); ++I)
	{
		const TSharedPtr<FJsonObject>* Obj = nullptr;
		FString Kind;
		FPlant P;
		double X, Y, Yaw, Radius, Height;
		if (!(*Records)[I]->TryGetObject(Obj) || !(*Obj)->TryGetStringField(TEXT("kind"), Kind) || !(*Obj)->TryGetNumberField(TEXT("x"), X)
			|| !(*Obj)->TryGetNumberField(TEXT("y"), Y) || !(*Obj)->TryGetNumberField(TEXT("yaw"), Yaw)
			|| !(*Obj)->TryGetNumberField(TEXT("radius"), Radius) || !(*Obj)->TryGetNumberField(TEXT("height"), Height))
		{
			Error = FString::Printf(TEXT("plant %d is missing a field"), I);
			return false;
		}
		if (!KindOf(Kind, P.Kind))
		{
			Error = FString::Printf(TEXT("plant %d has the unknown kind '%s'"), I, *Kind);
			return false;
		}
		if (!FMath::IsFinite(X) || !FMath::IsFinite(Y) || !FMath::IsFinite(Yaw) || !(Radius > 0.) || !(Height > 0.) || !FMath::IsFinite(Radius)
			|| !FMath::IsFinite(Height))
		{
			Error = FString::Printf(TEXT("plant %d has a bad number"), I);
			return false;
		}
		P.X = static_cast<float>(X);
		P.Y = static_cast<float>(Y);
		P.YawRad = static_cast<float>(Yaw);
		P.Radius = static_cast<float>(Radius);
		P.HeightM = static_cast<float>(Height);
		P.Index = static_cast<uint32>(I);
		// a finite double can still be inf as a float: check what is stored, and keep a plant inside the map's scale
		if (!FMath::IsFinite(P.X) || !FMath::IsFinite(P.Y) || !FMath::IsFinite(P.YawRad) || !FMath::IsFinite(P.Radius) || !FMath::IsFinite(P.HeightM)
			|| FMath::Abs(P.X) > MaxCoordM || FMath::Abs(P.Y) > MaxCoordM || P.Radius > MaxSizeM || P.HeightM > MaxSizeM)
		{
			Error = FString::Printf(TEXT("plant %d is out of range"), I);
			return false;
		}
		Out.Add(P);
	}
	return true;
}

TArray<FName> MeshesFor(EKind Kind)
{
	switch (Kind)
	{
	case EKind::Grass: return {TEXT("grass_0"), TEXT("grass_1"), TEXT("grass_2")};
	case EKind::Rush: return {TEXT("reeds_0"), TEXT("reeds_1")};
	case EKind::Scrub: return {TEXT("shrub_0"), TEXT("shrub_1"), TEXT("shrub_2")};
	case EKind::Fruit: return {TEXT("tree_fruit_0"), TEXT("tree_fruit_1")};
	case EKind::Alder: return {TEXT("tree_alder_0")};
	default: return {};
	}
}

float CullEndM(EKind Kind)
{
	switch (Kind)
	{
	case EKind::Grass: return 70.f;
	case EKind::Rush: return 110.f;
	case EKind::Scrub: return 150.f;
	default: return 400.f;
	}
}

uint32 PlaceHash(const FPlant& P)
{
	const uint32 Cx = static_cast<uint32>(FMath::RoundToInt(P.X * 100.f));
	const uint32 Cy = static_cast<uint32>(FMath::RoundToInt(P.Y * 100.f));
	// a negative coordinate wraps (well defined); the record index keeps two plants in one centimetre apart
	uint32 H = Cx * 73856093u ^ Cy * 19349663u ^ (static_cast<uint32>(P.Kind) + 1u) * 83492791u ^ (P.Index + 1u) * 2654435761u;
	H ^= H >> 16;
	H *= 0x7feb352du;
	H ^= H >> 15;
	H *= 0x846ca68bu;
	H ^= H >> 16;
	return H;
}

bool Keep(const FPlant& P, float Budget)
{
	if (Budget >= 1.f)
	{
		return true;
	}
	if (Budget <= 0.f)
	{
		return false;
	}
	return static_cast<double>(PlaceHash(P)) < static_cast<double>(Budget) * 4294967296.0;
}

float BudgetForQuality(int32 Quality)
{
	return Quality <= 0 ? 0.25f : Quality == 1 ? 0.5f : Quality == 2 ? 0.75f : 1.f;
}
} // namespace ContentionValePlants
