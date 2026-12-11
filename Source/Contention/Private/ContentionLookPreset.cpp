// Light presets for look work (#665): switch the battle map's sun and sky between the overcast day it is built with
// and a low sun, in a running game, so one launch (and one set of fixed cameras) shows both. Presentation only: the
// sim never reads a light (golden rule 3). The numbers are the preset table below; the level's own values are what
// "overcast" restores (read once, at the first use).
#include "Contention.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"

#if !UE_BUILD_SHIPPING
namespace ContentionLook
{
struct FSunPreset
{
	const TCHAR* Name;
	float Pitch;       // degrees below the horizon (negative = shining down)
	float Yaw;
	float SunLux;
	float SourceAngle; // degrees: wide = soft shadows
	float ShadowAmount;
	FLinearColor SunColour;
	float SkyIntensity;
};

// "level" is filled from the level's own lights the first time a preset is asked for.
FSunPreset LevelPreset = {TEXT("level"), 0.f, 0.f, 0.f, 0.f, 0.f, FLinearColor::White, 0.f};
bool bLevelRead = false;

const FSunPreset* FindPreset(const FString& Name)
{
	// Low sun (#665): 35 degrees, from the south-west so the village's long faces catch it and cast shadows toward
	// the camera's far side; a 0.5 degree source (real sun) for readable shadow edges; sky fill about a fifth of the
	// sun so the shadows keep colour without going black.
	static const FSunPreset LowSun = {TEXT("lowsun"), -35.f, 215.f, 8.f, 0.5f, 1.0f, FLinearColor(1.f, 0.88f, 0.74f), 1.0f};
	if (Name == TEXT("lowsun"))
	{
		return &LowSun;
	}
	if (Name == TEXT("overcast"))
	{
		return &LevelPreset;
	}
	return nullptr;
}
} // namespace ContentionLook
#endif

#if !UE_BUILD_SHIPPING
namespace
{
FAutoConsoleCommandWithWorldAndArgs LookSunCommand(TEXT("Contention.LookSun"),
	TEXT("Contention.LookSun <overcast|lowsun>: set the sun and sky light of the open level to a look preset "
		 "(overcast = the level's own values). For look captures; presentation only."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		using namespace ContentionLook;
		ADirectionalLight* Sun = nullptr;
		if (World)
		{
			for (TActorIterator<ADirectionalLight> It(World); It; ++It)
			{
				Sun = *It;
				break;
			}
		}
		ASkyLight* Sky = nullptr;
		if (World)
		{
			for (TActorIterator<ASkyLight> It(World); It; ++It)
			{
				Sky = *It;
				break;
			}
		}
		if (!Sun || !Sky || Args.Num() != 1)
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.LookSun <overcast|lowsun> (a level with a sun and a sky light)"));
			return;
		}
		UDirectionalLightComponent* SunC = Cast<UDirectionalLightComponent>(Sun->GetLightComponent());
		USkyLightComponent* SkyC = Sky->GetLightComponent();
		if (!bLevelRead)
		{
			LevelPreset = {TEXT("overcast"), static_cast<float>(Sun->GetActorRotation().Pitch), static_cast<float>(Sun->GetActorRotation().Yaw),
				static_cast<float>(SunC->Intensity), SunC->LightSourceAngle, SunC->ShadowAmount,
				FLinearColor(SunC->GetLightColor()), static_cast<float>(SkyC->Intensity)};
			bLevelRead = true;
		}
		const FSunPreset* P = FindPreset(Args[0]);
		if (!P)
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.LookSun: unknown preset %s"), *Args[0]);
			return;
		}
		Sun->SetActorRotation(FRotator(P->Pitch, P->Yaw, 0.f));
		SunC->SetIntensity(P->SunLux);
		SunC->SetLightSourceAngle(P->SourceAngle);
		SunC->SetShadowAmount(P->ShadowAmount);
		SunC->SetLightColor(P->SunColour.ToFColor(true));
		SkyC->SetIntensity(P->SkyIntensity);
		SkyC->SetLightColor(FLinearColor::White.ToFColor(true));
		SkyC->RecaptureSky();
		UE_LOG(LogContention, Display, TEXT("Contention.LookSun %s: sun %.1f lux at pitch %.0f yaw %.0f, sky %.2f"), P->Name,
			P->SunLux, P->Pitch, P->Yaw, P->SkyIntensity);
	}));
} // namespace
#endif
