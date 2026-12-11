// Light presets for look work (#665): switch the battle map's sun and sky between the overcast day it is built with
// and a low sun, in a running game, so one launch (and one set of fixed cameras) shows both. Presentation only: the
// sim never reads a light (golden rule 3). The numbers are the preset table below; the level's own values are what
// "overcast" restores (read from each world at its first use).
#include "Contention.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/SkyLight.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "UObject/WeakObjectPtr.h"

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
	FColor SunColour;
	float SkyIntensity;
	FColor SkyColour;
	float FogDensity;  // height fog density; 0 in the level preset means "leave it" until read from the level
	FColor FogColour;  // its in-scattering colour
};

// The level's own values ("overcast"), read from the world the first time a preset is asked for there. Keyed by the
// world: a new world (another map, a restarted play session) reads its own lights, never the previous one's.
FSunPreset LevelPreset = {TEXT("overcast"), 0.f, 0.f, 0.f, 0.f, 0.f, FColor::White, 0.f, FColor::White, 0.f, FColor::White};
TWeakObjectPtr<UWorld> LevelPresetWorld;

const FSunPreset* FindPreset(const FString& Name)
{
	// Low sun (#665): 35 degrees, from the south-west so the village's long faces catch it; a 0.5 degree source (real
	// sun) for readable shadow edges. #697: the sky fill was an eighth of the sun and building shadows went solid black; it is
	// now a blue sky bounce at about a third of the sun, and the height fog is a little denser and warm, so a 150 m view has
	// the haze of a low sun (the 40 m view barely changes: fog starts 40 m out).
	static const FSunPreset LowSun = {TEXT("lowsun"), -35.f, 215.f, 8.f, 0.5f, 0.85f, FColor(255, 224, 189), 3.0f, FColor(190, 212, 255),
		0.011f, FColor(214, 200, 180)};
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

namespace
{
FAutoConsoleCommandWithWorldAndArgs LookSunCommand(TEXT("Contention.LookSun"),
	TEXT("Contention.LookSun <overcast|lowsun>: set the sun and sky light of the open level to a look preset "
		 "(overcast = the level's own values). For look captures; presentation only."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		using namespace ContentionLook;
		const FSunPreset* Wanted = Args.Num() == 1 ? FindPreset(Args[0]) : nullptr;
		if (!World || !Wanted)
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.LookSun <overcast|lowsun> (in a game)"));
			return;
		}
		ADirectionalLight* Sun = nullptr;
		for (TActorIterator<ADirectionalLight> It(World); It; ++It)
		{
			Sun = *It;
			break;
		}
		ASkyLight* Sky = nullptr;
		for (TActorIterator<ASkyLight> It(World); It; ++It)
		{
			Sky = *It;
			break;
		}
		UDirectionalLightComponent* SunC = Sun ? Cast<UDirectionalLightComponent>(Sun->GetLightComponent()) : nullptr;
		USkyLightComponent* SkyC = Sky ? Sky->GetLightComponent() : nullptr;
		if (!SunC || !SkyC)
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.LookSun: the level has no directional light or no sky light"));
			return;
		}
		if (LevelPresetWorld.Get() != World)
		{
			// First use in this world: its lights are still the level's own (nothing else changes them).
			LevelPreset = {TEXT("overcast"), static_cast<float>(Sun->GetActorRotation().Pitch),
				static_cast<float>(Sun->GetActorRotation().Yaw), static_cast<float>(SunC->Intensity), static_cast<float>(SunC->LightSourceAngle),
				static_cast<float>(SunC->ShadowAmount), FLinearColor(SunC->GetLightColor()).ToFColor(true), static_cast<float>(SkyC->Intensity),
				FLinearColor(SkyC->GetLightColor()).ToFColor(true)};
			LevelPresetWorld = World;
		}
		const FSunPreset* P = Wanted;
		Sun->SetActorRotation(FRotator(P->Pitch, P->Yaw, 0.f));
		SunC->SetIntensity(P->SunLux);
		SunC->SetLightSourceAngle(P->SourceAngle);
		SunC->SetShadowAmount(P->ShadowAmount);
		SunC->SetLightColor(P->SunColour);
		SkyC->SetIntensity(P->SkyIntensity);
		SkyC->SetLightColor(P->SkyColour);
		SkyC->RecaptureSky();
		UE_LOG(LogContention, Display, TEXT("Contention.LookSun %s: sun %.1f lux at pitch %.0f yaw %.0f, sky %.2f"), P->Name,
			P->SunLux, P->Pitch, P->Yaw, P->SkyIntensity);
	}));
} // namespace
#endif
