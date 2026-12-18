#include "ContentionStartZones.h"

#include "Contention.h"
#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace ContentionStartZones
{
namespace
{
constexpr float MaxS = 3600.f; // no opening longer than an hour: an inf or a typo in the file cannot keep the outlines forever

// A number field as a float in 0..MaxS; Default when it is missing, not finite or past a float.
float Seconds(const FJsonObject& O, const TCHAR* Key, float Default)
{
	double V = Default;
	if (!O.TryGetNumberField(Key, V) || !FMath::IsFinite(V))
	{
		return Default;
	}
	return static_cast<float>(FMath::Clamp(V, 0.0, static_cast<double>(MaxS)));
}
} // namespace

float Opacity(const FFade& Fade, float NowS, float FromS, bool bHeld)
{
	if (bHeld)
	{
		return 1.f;
	}
	const float T = FMath::Max(0.f, NowS - FromS);
	if (T <= Fade.FullUntilS)
	{
		return 1.f;
	}
	if (T >= Fade.GoneByS)
	{
		return 0.f; // also GoneByS == FullUntilS: a cut, not a fade
	}
	return 1.f - (T - Fade.FullUntilS) / (Fade.GoneByS - Fade.FullUntilS);
}

bool ParseFade(const FString& JsonText, FFade& Out, FString& OutError)
{
	TSharedPtr<FJsonObject> Root;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(JsonText), Root) || !Root.IsValid())
	{
		OutError = TEXT("not a JSON object");
		return false;
	}
	if (!Root->HasField(TEXT("start_zones")))
	{
		return true; // optional: the defaults
	}
	const TSharedPtr<FJsonObject>* Block = nullptr;
	if (!Root->TryGetObjectField(TEXT("start_zones"), Block))
	{
		OutError = TEXT("start_zones is not an object");
		return false;
	}
	Out.FullUntilS = Seconds(**Block, TEXT("full_until_s"), Out.FullUntilS);
	Out.GoneByS = FMath::Max(Out.FullUntilS, Seconds(**Block, TEXT("gone_by_s"), Out.GoneByS));
	return true;
}

bool LoadFade(FFade& Out)
{
	const FString File = FPaths::Combine(FPaths::ProjectDir(), TEXT("data"), TEXT("vfx.json"));
	FString Text;
	FString Error = TEXT("cannot read the file");
	if (FFileHelper::LoadFileToString(Text, *File) && ParseFade(Text, Out, Error))
	{
		return true;
	}
	UE_LOG(LogContention, Warning, TEXT("Start zones: %s: %s; the outlines fade on the default times"), *File, *Error);
	return false;
}
} // namespace ContentionStartZones
