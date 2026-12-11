#include "ContentionDestructionFx.h"

#include "Contention.h"
#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace ContentionDestructionFx
{
namespace
{
// A number key: absent keeps the default, a non-number or a value outside [Min, Max] is an error.
bool ReadNumber(const FJsonObject& Block, const TCHAR* Key, double Min, double Max, double& InOut, FString& Error)
{
	if (!Block.HasField(Key))
	{
		return true;
	}
	double V = 0.0;
	if (!Block.TryGetNumberField(Key, V) || !FMath::IsFinite(V) || V < Min || V > Max)
	{
		Error = FString::Printf(TEXT("destruction.%s must be a number from %g to %g"), Key, Min, Max);
		return false;
	}
	InOut = V;
	return true;
}
} // namespace

bool ParseConfig(const FString& JsonText, FConfig& Out, FString& Error)
{
	TSharedPtr<FJsonObject> Root;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(JsonText), Root) || !Root.IsValid())
	{
		Error = TEXT("not a JSON object");
		return false;
	}
	const TSharedPtr<FJsonObject>* Block = nullptr;
	if (!Root->TryGetObjectField(TEXT("destruction"), Block) || !Block || !Block->IsValid())
	{
		Error = TEXT("no \"destruction\" block");
		return false;
	}
	FConfig C = Out;
	double V;
	const FJsonObject& B = **Block;
	auto Int = [&](const TCHAR* Key, int32& Field, double Min, double Max) {
		V = Field;
		if (!ReadNumber(B, Key, Min, Max, V, Error))
		{
			return false;
		}
		Field = static_cast<int32>(V);
		return true;
	};
	auto Float = [&](const TCHAR* Key, float& Field, double Min, double Max) {
		V = Field;
		if (!ReadNumber(B, Key, Min, Max, V, Error))
		{
			return false;
		}
		Field = static_cast<float>(V);
		return true;
	};
	if (!Int(TEXT("fires_live"), C.FiresLive, 0, 1000) || !Int(TEXT("debris_bodies_live"), C.DebrisBodiesLive, 0, 5000)
		|| !Float(TEXT("debris_life_s"), C.DebrisLifeS, 0.1, 600) || !Int(TEXT("swaps_per_frame"), C.SwapsPerFrame, 1, 10000)
		|| !Int(TEXT("chips_live"), C.ChipsLive, 0, 10000) || !Int(TEXT("shake_sources_live"), C.ShakeSourcesLive, 0, 100)
		|| !Float(TEXT("foliage_shake_m"), C.FoliageShakeM, 0, 500) || !Float(TEXT("foliage_shake_s"), C.FoliageShakeS, 0.1, 60)
		|| !Int(TEXT("tree_strip_points"), C.TreeStripPoints, 1, 10000) || !Float(TEXT("destruction_gpu_ms"), C.DestructionGpuMs, 0, 100))
	{
		return false;
	}
	Out = C;
	return true;
}

bool LoadConfig(FConfig& Out)
{
	const FString File = FPaths::Combine(FPaths::ProjectDir(), TEXT("data"), TEXT("vfx.json"));
	FString Text;
	FString Error = TEXT("cannot read the file");
	if (FFileHelper::LoadFileToString(Text, *File) && ParseConfig(Text, Out, Error))
	{
		return true;
	}
	UE_LOG(LogContention, Warning, TEXT("Destruction effects: %s: %s; the spec's defaults are used"), *File, *Error);
	return false;
}

int32 SectionCount(float FaceLengthM)
{
	return FMath::Max(1, FMath::RoundToInt(FaceLengthM / SectionM));
}

bool NearestSection(TConstArrayView<FVector2f> Polygon, FVector2f ImpactM, float MaxDistM, FSection& Out)
{
	const int32 N = Polygon.Num();
	if (N < 3)
	{
		return false;
	}
	int32 Best = -1;
	float BestDist = TNumericLimits<float>::Max();
	float BestT = 0.f;
	for (int32 F = 0; F < N; ++F)
	{
		const FVector2f A = Polygon[F];
		const FVector2f AB = Polygon[(F + 1) % N] - A;
		const float Len2 = AB.SizeSquared();
		const float T = Len2 > 1e-6f ? FMath::Clamp(FVector2f::DotProduct(ImpactM - A, AB) / Len2, 0.f, 1.f) : 0.f;
		const float D = FVector2f::Distance(ImpactM, A + AB * T);
		if (D < BestDist - 1e-5f) // a tie keeps the lower face (8.1)
		{
			Best = F;
			BestDist = D;
			BestT = T;
		}
	}
	if (Best < 0 || BestDist > MaxDistM)
	{
		return false;
	}
	const FVector2f A = Polygon[Best];
	const FVector2f B = Polygon[(Best + 1) % N];
	const float Length = FVector2f::Distance(A, B);
	Out.Face = Best;
	Out.Count = SectionCount(Length);
	Out.Index = FMath::Clamp(FMath::FloorToInt(BestT * Out.Count), 0, Out.Count - 1);
	Out.AlongU = Length > 1e-4f ? (B - A) / Length : FVector2f(1.f, 0.f);
	Out.WidthM = Length / Out.Count;
	Out.CentreM = A + Out.AlongU * (Out.WidthM * (Out.Index + 0.5f));
	Out.DistanceM = BestDist;
	return true;
}

int32 FSectionMarks::Hit(uint32 Key)
{
	uint8& L = Level.FindOrAdd(Key, 0);
	if (L >= 2)
	{
		return 0;
	}
	return ++L;
}

void FSectionMarks::Raise(uint32 Key, int32 ToLevel)
{
	uint8& L = Level.FindOrAdd(Key, 0);
	L = static_cast<uint8>(FMath::Max<int32>(L, FMath::Clamp(ToLevel, 1, 2)));
}

int32 TreeLookFor(int32 ForestPoints, int32 StripPoints)
{
	if (StripPoints <= 0 || ForestPoints < StripPoints)
	{
		return 0;
	}
	return ForestPoints >= 2 * StripPoints ? 2 : 1;
}

float ShakeTiltDeg(float DistM, float RadiusM, float AgeS, float DurationS, float Phase)
{
	constexpr float MaxTiltDeg = 4.f; // a wood's crown or a hedge at the blast's edge barely stirs; at its centre it leans
	if (RadiusM <= 0.f || DurationS <= 0.f || DistM < 0.f || DistM >= RadiusM || AgeS < 0.f || AgeS >= DurationS)
	{
		return 0.f;
	}
	const float Near = 1.f - DistM / RadiusM;
	const float Fade = 1.f - AgeS / DurationS;
	return MaxTiltDeg * Near * Fade * FMath::Sin(AgeS * 14.f + Phase); // 14 rad/s: about 2.2 swings a second
}

int32 DebrisAllowed(int32 Wanted, int32 Alive, int32 Cap)
{
	return FMath::Clamp(Cap - Alive, 0, FMath::Max(0, Wanted));
}
} // namespace ContentionDestructionFx
