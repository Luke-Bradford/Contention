#include "ContentionWeather.h"

#include "ContentionHudModel.h"

namespace ContentionWeather
{
namespace
{
constexpr float Ln2 = 0.69314718f;
// A change starting this soon is announced (weather.md 6: "a change starting in the next 60 s").
constexpr simcore::Tick AnnounceTicks = 60 * simcore::kTicksPerSecond;
constexpr float MaxReadoutSightM = 1.0e6f;

// A preset key as the HUD shows it: "heavy_rain" -> "heavy rain".
FString Name(std::string_view Preset)
{
	return FString(UTF8_TO_TCHAR(std::string(Preset).c_str())).Replace(TEXT("_"), TEXT(" "));
}

const ContentionVfx::FWeatherLook& Find(const TMap<FString, ContentionVfx::FWeatherLook>& Looks, const std::string& Preset,
	const ContentionVfx::FWeatherLook& Default)
{
	const ContentionVfx::FWeatherLook* L = Looks.Find(UTF8_TO_TCHAR(Preset.c_str()));
	return L ? *L : Default;
}

ContentionVfx::FWeatherLook Blend(const ContentionVfx::FWeatherLook& A, const ContentionVfx::FWeatherLook& B, float T)
{
	ContentionVfx::FWeatherLook Out;
	Out.HeightFalloffM = FMath::Lerp(A.HeightFalloffM, B.HeightFalloffM, T);
	Out.FogTint = FMath::Lerp(A.FogTint, B.FogTint, T);
	Out.SunDim = FMath::Lerp(A.SunDim, B.SunDim, T);
	Out.Rain = FMath::Lerp(A.Rain, B.Rain, T);
	return Out;
}
} // namespace

FString Readout(const simcore::WeatherConfig* Config, simcore::Tick Tick)
{
	if (!Config)
	{
		return FString();
	}
	// The change under way, if any (weather.md 3.1: T_i <= t < T_i + D_i), and the preset it started from.
	std::string_view From = Config->start;
	std::string_view Now = Config->start;
	bool bUnderWay = false;
	for (const simcore::WeatherChange& C : Config->changes)
	{
		if (Tick < C.at)
		{
			break;
		}
		if (Tick < C.at + C.over)
		{
			From = Now;
			bUnderWay = true;
		}
		Now = C.to;
	}
	const float K = static_cast<float>(simcore::weatherAt(*Config, Tick).k);
	TArray<FString> Parts;
	if (K > 0.f)
	{
		// Capped before rounding: a tiny k would overflow the int (shown as 1,000,000 m, far past any map).
		const int32 Sight = FMath::RoundToInt(FMath::Min(1.f / K, MaxReadoutSightM) / 10.f) * 10;
		const FString What = bUnderWay ? FString::Printf(TEXT("%s \u2192 %s"), *Name(From), *Name(Now)) : Name(Now);
		Parts.Add(FString::Printf(TEXT("%s, sight %s m"), *What, *FString::FormatAsNumber(Sight)));
	}
	if (const simcore::WeatherChange* Next = simcore::nextWeatherChange(*Config, Tick); Next && Next->at - Tick <= AnnounceTicks)
	{
		Parts.Add(FString::Printf(TEXT("%s in %s"), *Name(Next->to), *ContentionHud::ClockText(Next->at - Tick)));
	}
	return FString::Join(Parts, TEXT(", "));
}

float SightRingM(float EyeM, float SightM)
{
	return SightM > 0.f && EyeM > 0.f ? EyeM * SightM / (EyeM + SightM) : EyeM;
}

float ObservedRangeM(float EyeM, float SightM)
{
	return SightM > 0.f ? FMath::Min(EyeM, SightM) : EyeM;
}

float SightM(const simcore::WeatherNow& Now)
{
	return Now.sightM ? static_cast<float>(*Now.sightM) : 0.f;
}

ContentionVfx::FWeatherLook LookAt(const simcore::WeatherConfig& Config, simcore::Tick Tick,
	const TMap<FString, ContentionVfx::FWeatherLook>& Looks, const ContentionVfx::FWeatherLook& Default)
{
	ContentionVfx::FWeatherLook X = Find(Looks, Config.start, Default);
	for (const simcore::WeatherChange& C : Config.changes)
	{
		const ContentionVfx::FWeatherLook& To = Find(Looks, C.to, Default);
		if (Tick >= C.at + C.over)
		{
			X = To; // done
		}
		else if (Tick >= C.at)
		{
			// Under way (over > 0 here: a change of 0 is done at its own tick).
			X = Blend(X, To, static_cast<float>(Tick - C.at) / static_cast<float>(C.over));
			break;
		}
		else
		{
			break;
		}
	}
	return X;
}

float UeDensity(float SigmaPerM)
{
	return SigmaPerM / (HeightFogFactor * 0.1f);
}

float SigmaOf(float UeDensityValue)
{
	return UeDensityValue * HeightFogFactor * 0.1f;
}

float UeFalloff(float HeightM)
{
	return 10.f / (FMath::Max(HeightM, 1.f) * Ln2);
}

float FalloffHeightM(float UeFalloffValue)
{
	return UeFalloffValue > 0.f ? 10.f / (UeFalloffValue * Ln2) : TNumericLimits<float>::Max();
}

float SigmaAt(float SigmaPerM, float HeightM, float DzM)
{
	return SigmaPerM * FMath::Exp(-DzM / FMath::Max(HeightM, 1.f));
}

float WeatherSigmaAt2M(float K, float LevelSigmaAt2M, float VolumetricScale)
{
	return FMath::Max(0.f, K - FMath::Max(0.f, LevelSigmaAt2M)) / FMath::Max(1.f, VolumetricScale);
}

FFogTerm CombineTerms(const FFogTerm& Level, const FFogTerm& Weather)
{
	const float A = FMath::Max(0.f, Level.SigmaBase);
	const float B = FMath::Max(0.f, Weather.SigmaBase);
	if (B <= 0.f)
	{
		return Level;
	}
	if (A <= 0.f)
	{
		return Weather;
	}
	const float HA = FMath::Max(Level.HeightM, 1.f);
	const float HB = FMath::Max(Weather.HeightM, 1.f);
	FFogTerm Out;
	Out.HeightM = (A * HA + B * HB) / (A + B);
	const float SumAt2 = A * FMath::Exp(-2.f / HA) + B * FMath::Exp(-2.f / HB);
	Out.SigmaBase = FMath::Min(A + B, SumAt2 * FMath::Exp(2.f / Out.HeightM));
	return Out;
}

float SlantTransmittance(float SigmaGround, float FalloffM, float HeightM, float SlantMetres)
{
	if (SigmaGround <= 0.f || SlantMetres <= 0.f)
	{
		return 1.f;
	}
	const float H = FMath::Max(FalloffM, 1.f);
	// A level ray (no height gained) sees the ground's extinction all the way.
	const float Optical = HeightM > 0.01f
		? SlantMetres / HeightM * SigmaGround * H * (1.f - FMath::Exp(-HeightM / H))
		: SigmaGround * SlantMetres;
	return FMath::Exp(-Optical);
}

float SlantM(const FFixedView& View)
{
	return View.HeightM / FMath::Sin(FMath::DegreesToRadians(FMath::Abs(View.PitchDeg)));
}
} // namespace ContentionWeather
