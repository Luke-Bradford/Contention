// Light rigs for the material and light proof (#705): two fixed presets (overcast, low sun) applied to a running
// battle map on top of the level's own lights, plus a locked exposure, grey cards and a coat-loss switch. Look captures only;
// presentation only, the sim never reads a light (golden rule 3).
//
//   Contention.LightRig <overcast|lowsun|off> [key=value ...]   apply a rig (off = the level's own values, read at the first use)
//   Contention.ExposureLock <ev100>              fixed EV100 on the level's unbound post-process volume (min = max)
//   Contention.Cards <ax> <ay> <bx> <by>         two grey cards on the ground (sim metres), B with a shade board up-sun of it;
//                                                read from a PreTonemapHDRColor dump by run_705_meter.ps1 / exr_read.py
//   Contention.CoatLoss <x> <y> <z> <r>          the layered building material's render coat is lost within r metres (look-dev)
//
// The numbers are REVIEW.md section 4 (D:/Contention/work/gpt-critique) as a start, with the deviations and the measured card
// ratios recorded in the PR (#705). The sun, sky and fog values are physical units, the level's own are the project's
// relative ones, so a rig always sets the exposure too.
#include "ContentionLightRig.h"

#include "Contention.h"

#include "ContentionCoords.h"
#include "ContentionMapView.h"
#include "ContentionSimSubsystem.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Math/RotationMatrix.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Materials/MaterialInterface.h"
#include "UObject/WeakObjectPtr.h"

namespace ContentionLightRig
{
namespace
{
TOptional<float> GLockedEv;
FString GRigName = TEXT("none");
} // namespace

TOptional<float> LockedEv()
{
	return GLockedEv;
}

FString CurrentRigName()
{
	return GRigName;
}

// Overcast: a bright diffuse sky with the sun as a wide soft source (cloud layer at 1.2 km, thick low haze; the cloud coverage itself is
// the engine cloud material's and is not set here). Low sun: 16 degrees, a real-sized source, a higher thinner cloud layer, long shadows. Sky intensity, SkyLuminance and SkyTint are what the grey-card meter
// (run_705_meter.ps1) moved from the review's 1.0 / 1.0 / white: the captured sky was too weak and too blue for the target ratios.
const FRig& Overcast()
{
	static const FRig Rig = {TEXT("overcast"), 1500.f, -45.f, 145.f, 10.f, 0.5f, 8.f, 0.5f, 0.5f, 1.2f, 0.7f, 1.4f, 0.02f, 0.022f, 0.18f, 350.f, 0.2f,
		12.3f, FLinearColor(1.f, 0.60f, 0.33f), 45.f};
	return Rig;
}

const FRig& LowSun()
{
	static const FRig Rig = {TEXT("lowsun"), 55000.f, -16.f, 215.f, 0.55f, 1.0f, 3.f, 0.25f, 0.2f, 1.8f, 0.7f, 1.f, 0.05f, 0.008f, 0.23f, 350.f, 0.45f,
		12.0f, FLinearColor(1.f, 1.f, 1.f), 1.f};
	return Rig;
}

FRig WithOverrides(FRig R, const TArray<FString>& Args)
{
	for (int32 I = 1; I < Args.Num(); ++I)
	{
		FString Key, Value;
		float V = 0.f;
		if (!Args[I].Split(TEXT("="), &Key, &Value) || !LexTryParseString(V, *Value))
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.LightRig: ignoring '%s' (key=number)"), *Args[I]);
			continue;
		}
		if (Key == TEXT("sun")) R.SunLux = V;
		else if (Key == TEXT("sky")) R.SkyIntensity = V;
		else if (Key == TEXT("ev")) R.FixedEv = V;
		else if (Key == TEXT("pitch")) R.SunPitch = V;
		else if (Key == TEXT("yaw")) R.SunYaw = V;
		else if (Key == TEXT("skylum")) R.SkyLuminance = V;
		else if (Key == TEXT("tintg")) R.SkyTint.G = V;
		else if (Key == TEXT("tintb")) R.SkyTint.B = V;
		else if (Key == TEXT("angle")) R.SourceAngle = V;
		else if (Key == TEXT("shadow")) R.SunShadowAmount = V;
		else if (Key == TEXT("cloudshadow")) R.CloudShadow = V;
		else if (Key == TEXT("fog")) R.FogDensity = V;
		else if (Key == TEXT("fogfalloff")) R.FogFalloff = V;
		else if (Key == TEXT("aerial")) R.AerialScale = V;
		else if (Key == TEXT("fogr")) R.FogInscatter.R = V;
		else if (Key == TEXT("fogg")) R.FogInscatter.G = V;
		else if (Key == TEXT("fogb")) R.FogInscatter.B = V;
		else if (Key == TEXT("fogmax")) R.FogMaxOpacity = V;
		else if (Key == TEXT("mie")) R.MieScale = V;
		else if (Key == TEXT("mieabs")) R.MieAbsorptionScale = V;
		else if (Key == TEXT("mieaniso")) R.MieAnisotropy = V;
		else if (Key == TEXT("miedist")) R.MieDistKm = V;
		else UE_LOG(LogContention, Warning, TEXT("Contention.LightRig: unknown key '%s'"), *Key);
	}
	return R;
}

} // namespace ContentionLightRig

#if !UE_BUILD_SHIPPING
namespace
{
using ContentionLightRig::FRig;
using ContentionLightRig::Overcast;
using ContentionLightRig::LowSun;
using ContentionLightRig::WithOverrides;

struct FSaved
{
	bool bValid = false;
	float SunLux, SourceAngle, ShadowAmount, SkyIntensity, CloudShadow, CloudAo, FogDensity, FogFalloff, VolDist, VolScatter, AerialScale, AerialStart;
	float CloudBottom, CloudHeight;
	FRotator SunRot;
	FLinearColor SunColour, SkyColour;
	float FogMaxOpacity = 1.f;
	FLinearColor FogInscatter = FLinearColor::Black;
	bool bMie = false; // the aerosol values below were read from the level's atmosphere; restore only then
	float MieScale = 1.f, MieAbsorptionScale = 1.f, MieAnisotropy = 0.8f, MieDistKm = 1.2f;
};
FSaved Saved;
TWeakObjectPtr<UWorld> SavedWorld;
// The volume is saved on its first touch by either ExposureLock or a rig, so a rig applied after an exposure lock still restores the level's own.
FPostProcessSettings SavedPost;
TWeakObjectPtr<UWorld> SavedPostWorld;

void SavePostOnce(UWorld* World, const APostProcessVolume* Volume)
{
	if (SavedPostWorld.Get() != World)
	{
		SavedPost = Volume->Settings;
		SavedPostWorld = World;
	}
}

APostProcessVolume* FindVolume(UWorld* World)
{
	for (TActorIterator<APostProcessVolume> It(World); It; ++It)
	{
		if (It->bUnbound)
		{
			return *It;
		}
	}
	return nullptr;
}

void LockExposure(UWorld* World, float Ev)
{
	APostProcessVolume* Volume = FindVolume(World);
	if (!Volume)
	{
		UE_LOG(LogContention, Warning, TEXT("Contention.ExposureLock: no unbound post-process volume"));
		return;
	}
	SavePostOnce(World, Volume);
	FPostProcessSettings& S = Volume->Settings;
	S.bOverride_AutoExposureMethod = true;
	S.AutoExposureMethod = AEM_Histogram;
	S.bOverride_AutoExposureMinBrightness = S.bOverride_AutoExposureMaxBrightness = true;
	S.AutoExposureMinBrightness = S.AutoExposureMaxBrightness = Ev;
	S.bOverride_AutoExposureBias = true;
	S.AutoExposureBias = 0.f;
	S.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
	S.AutoExposureApplyPhysicalCameraExposure = false;
	ContentionLightRig::GLockedEv = Ev;
	UE_LOG(LogContention, Display, TEXT("Contention.ExposureLock: EV100 %.2f fixed"), Ev);
}

void ApplyRig(UWorld* World, const FRig& R)
{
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
	UExponentialHeightFogComponent* Fog = nullptr;
	for (TActorIterator<AExponentialHeightFog> It(World); It; ++It)
	{
		Fog = It->GetComponent();
		break;
	}
	USkyAtmosphereComponent* Atmo = nullptr;
	for (TActorIterator<AActor> It(World); It && !Atmo; ++It)
	{
		Atmo = It->FindComponentByClass<USkyAtmosphereComponent>();
	}
	UVolumetricCloudComponent* Cloud = nullptr;
	for (TActorIterator<AActor> It(World); It && !Cloud; ++It)
	{
		Cloud = It->FindComponentByClass<UVolumetricCloudComponent>();
	}
	APostProcessVolume* Volume = FindVolume(World);
	if (!SunC || !SkyC || !Fog || !Volume)
	{
		UE_LOG(LogContention, Warning, TEXT("Contention.LightRig: the level lacks a sun, sky light, height fog or unbound volume"));
		return;
	}
	if (SavedWorld.Get() != World)
	{
		Saved = {true, SunC->Intensity, SunC->LightSourceAngle, SunC->ShadowAmount, SkyC->Intensity, SunC->CloudShadowStrength, SkyC->CloudAmbientOcclusionStrength,
			Fog->FogDensity, Fog->FogHeightFalloff, Fog->VolumetricFogDistance, Fog->VolumetricFogScatteringDistribution,
			Atmo ? Atmo->AerialPespectiveViewDistanceScale : 1.f, Atmo ? Atmo->AerialPerspectiveStartDepth : 0.f,
			Cloud ? Cloud->LayerBottomAltitude : 0.f, Cloud ? Cloud->LayerHeight : 0.f, Sun->GetActorRotation(),
			SunC->GetLightColor(), SkyC->GetLightColor()};
		Saved.FogMaxOpacity = Fog->FogMaxOpacity;
		Saved.FogInscatter = Fog->FogInscatteringLuminance;
		if (Atmo)
		{
			Saved.bMie = true;
			Saved.MieScale = Atmo->MieScatteringScale;
			Saved.MieAbsorptionScale = Atmo->MieAbsorptionScale;
			Saved.MieAnisotropy = Atmo->MieAnisotropy;
			Saved.MieDistKm = Atmo->MieExponentialDistribution;
		}
		SavedWorld = World;
	}
	SavePostOnce(World, Volume);
	Sun->SetActorRotation(FRotator(R.SunPitch, R.SunYaw, 0.f));
	SunC->SetIntensity(R.SunLux);
	SunC->SetLightSourceAngle(R.SourceAngle);
	SunC->SetShadowAmount(R.SunShadowAmount);
	SunC->SetLightColor(FLinearColor::White);
	SunC->CloudShadowStrength = R.CloudShadow;
	SkyC->SetIntensity(R.SkyIntensity);
	SkyC->SetLightColor(R.SkyTint);
	SkyC->CloudAmbientOcclusionStrength = R.CloudAo;
	Fog->SetFogDensity(R.FogDensity);
	Fog->SetFogHeightFalloff(R.FogFalloff);
	{
		// a channel the rig does not name keeps the level's own, so fogr alone changes red and nothing else
		FLinearColor Own = Fog->FogInscatteringLuminance;
		Fog->FogInscatteringLuminance = FLinearColor(R.FogInscatter.R >= 0.f ? R.FogInscatter.R : Own.R, R.FogInscatter.G >= 0.f ? R.FogInscatter.G : Own.G,
			R.FogInscatter.B >= 0.f ? R.FogInscatter.B : Own.B, 1.f);
	}
	if (R.FogMaxOpacity >= 0.f) Fog->SetFogMaxOpacity(R.FogMaxOpacity);
	Fog->SetVolumetricFogDistance(R.VolFogDistanceM * 100.f);
	Fog->SetVolumetricFogScatteringDistribution(R.VolScatter);
	if (Atmo)
	{
		Atmo->SetAerialPespectiveViewDistanceScale(R.AerialScale);
		Atmo->SetSkyLuminanceFactor(FLinearColor(R.SkyLuminance, R.SkyLuminance, R.SkyLuminance));
		Atmo->SetAerialPerspectiveStartDepth(R.AerialStartKm);
		if (R.MieScale >= 0.f) Atmo->SetMieScatteringScale(R.MieScale);
		if (R.MieAbsorptionScale >= 0.f) Atmo->SetMieAbsorptionScale(R.MieAbsorptionScale);
		if (R.MieAnisotropy >= 0.f) Atmo->SetMieAnisotropy(R.MieAnisotropy);
		if (R.MieDistKm >= 0.f) Atmo->SetMieExponentialDistribution(R.MieDistKm);
	}
	if (Cloud)
	{
		Cloud->SetLayerBottomAltitude(R.CloudBottomKm);
		Cloud->SetLayerHeight(R.CloudHeightKm);
	}
	// Film: neutral, so the light is the light (the level's grade made the village greyer and lower in contrast).
	FPostProcessSettings& S = Volume->Settings;
	S.bOverride_ColorSaturation = S.bOverride_ColorContrast = S.bOverride_ColorGain = true;
	S.ColorSaturation = S.ColorContrast = S.ColorGain = FVector4(1, 1, 1, 1);
	S.bOverride_BloomIntensity = true;
	S.BloomIntensity = 0.1f;
	S.bOverride_VignetteIntensity = true;
	S.VignetteIntensity = 0.f;
	// Lumen, REVIEW.md section 4: detail, quality, final gather, view distance 400 m, trace distance 150 m, screen traces on.
	S.bOverride_LumenSceneDetail = S.bOverride_LumenSceneLightingQuality = S.bOverride_LumenFinalGatherQuality = true;
	S.LumenSceneDetail = S.LumenSceneLightingQuality = S.LumenFinalGatherQuality = 1.f;
	S.bOverride_LumenSceneViewDistance = true;
	S.LumenSceneViewDistance = 40000.f;
	S.bOverride_LumenMaxTraceDistance = true;
	S.LumenMaxTraceDistance = 15000.f;
	S.bOverride_LumenFinalGatherScreenTraces = true;
	S.LumenFinalGatherScreenTraces = true;
	LockExposure(World, R.FixedEv);
	Volume->MarkComponentsRenderStateDirty();
	SunC->MarkRenderStateDirty();
	Fog->MarkRenderStateDirty();
	SkyC->RecaptureSky();
	ContentionLightRig::GRigName = R.Name;
	UE_LOG(LogContention, Display, TEXT("Contention.LightRig %s: sun %.0f lux pitch %.0f, sky %.2f, fog %.4f, EV100 %.1f"), R.Name, R.SunLux, R.SunPitch,
		R.SkyIntensity, R.FogDensity, R.FixedEv);
}

void RestoreLevel(UWorld* World)
{
	ContentionLightRig::GLockedEv.Reset();
	ContentionLightRig::GRigName = TEXT("none");
	// The volume first: ExposureLock alone also saved it, and "off" undoes that without a rig having been applied.
	bool bRestoredVolume = false;
	if (SavedPostWorld.Get() == World)
	{
		if (APostProcessVolume* Volume = FindVolume(World))
		{
			Volume->Settings = SavedPost;
			Volume->MarkComponentsRenderStateDirty();
			bRestoredVolume = true;
		}
	}
	if (SavedWorld.Get() != World || !Saved.bValid)
	{
		UE_LOG(LogContention, Display, TEXT("Contention.LightRig off: no rig was applied here%s"), bRestoredVolume ? TEXT("; the exposure lock was undone") : TEXT(""));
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
	if (SunC && SkyC)
	{
		Sun->SetActorRotation(Saved.SunRot);
		SunC->SetIntensity(Saved.SunLux);
		SunC->SetLightSourceAngle(Saved.SourceAngle);
		SunC->SetShadowAmount(Saved.ShadowAmount);
		SunC->SetLightColor(Saved.SunColour);
		SunC->CloudShadowStrength = Saved.CloudShadow;
		SkyC->SetIntensity(Saved.SkyIntensity);
		SkyC->SetLightColor(Saved.SkyColour);
		SkyC->CloudAmbientOcclusionStrength = Saved.CloudAo;
		SunC->MarkRenderStateDirty();
		SkyC->RecaptureSky();
	}
	for (TActorIterator<AExponentialHeightFog> It(World); It; ++It)
	{
		UExponentialHeightFogComponent* Fog = It->GetComponent();
		if (!Fog)
		{
			break;
		}
		Fog->SetFogDensity(Saved.FogDensity);
		Fog->SetFogHeightFalloff(Saved.FogFalloff);
		Fog->SetVolumetricFogDistance(Saved.VolDist);
		Fog->SetVolumetricFogScatteringDistribution(Saved.VolScatter);
		Fog->SetFogMaxOpacity(Saved.FogMaxOpacity);
		Fog->FogInscatteringLuminance = Saved.FogInscatter;
		Fog->MarkRenderStateDirty();
		break;
	}
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		if (UVolumetricCloudComponent* Cloud = It->FindComponentByClass<UVolumetricCloudComponent>())
		{
			Cloud->SetLayerBottomAltitude(Saved.CloudBottom);
			Cloud->SetLayerHeight(Saved.CloudHeight);
			break;
		}
	}
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		if (USkyAtmosphereComponent* Atmo = It->FindComponentByClass<USkyAtmosphereComponent>())
		{
			Atmo->SetSkyLuminanceFactor(FLinearColor::White);
			Atmo->SetAerialPespectiveViewDistanceScale(Saved.AerialScale);
			Atmo->SetAerialPerspectiveStartDepth(Saved.AerialStart);
			if (Saved.bMie)
			{
				Atmo->SetMieScatteringScale(Saved.MieScale);
				Atmo->SetMieAbsorptionScale(Saved.MieAbsorptionScale);
				Atmo->SetMieAnisotropy(Saved.MieAnisotropy);
				Atmo->SetMieExponentialDistribution(Saved.MieDistKm);
			}
			break;
		}
	}
	UE_LOG(LogContention, Display, TEXT("Contention.LightRig off: the level's own light restored"));
}

float GroundCm(UWorld* World, float X, float Y)
{
	const UContentionSimSubsystem* Sim = World->GetSubsystem<UContentionSimSubsystem>();
	const AContentionMapView* View = Sim ? Sim->GetMapView() : nullptr;
	return View ? View->DrawnGroundM(X, Y) * 100.f : 0.f;
}

FAutoConsoleCommandWithWorldAndArgs LightRigCommand(TEXT("Contention.LightRig"),
	TEXT("Contention.LightRig <overcast|lowsun|off> [sun=lux] [pitch=deg] [yaw=deg] [sky=x] [skylum=x] [ev=x] [angle=deg] [shadow=x] [cloudshadow=x] [fog=x] [fogfalloff=x] [aerial=x] [fogr|fogg|fogb=x] [fogmax=x] [mie|mieabs|mieaniso|miedist=x]: apply a light rig of #705 "
		 "(sun, sky, clouds, fog, fixed exposure, Lumen) to the open level; the keys override one value of the preset (tuning runs)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		if (!World || Args.Num() < 1)
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.LightRig <overcast|lowsun|off>"));
		}
		else if (Args[0] == TEXT("overcast") || Args[0] == TEXT("lowsun"))
		{
			ApplyRig(World, WithOverrides(Args[0] == TEXT("overcast") ? Overcast() : LowSun(), Args));
		}
		else if (Args[0] == TEXT("off"))
		{
			RestoreLevel(World);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.LightRig <overcast|lowsun|off>"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs ExposureLockCommand(TEXT("Contention.ExposureLock"),
	TEXT("Contention.ExposureLock <ev100>: fix the exposure (min = max EV100) of the level's unbound post-process volume."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		float Ev = 0.f;
		if (World && Args.Num() == 1 && LexTryParseString(Ev, *Args[0]))
		{
			LockExposure(World, Ev);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.ExposureLock <ev100>"));
		}
	}));

FAutoConsoleCommandWithWorldAndArgs CardsCommand(TEXT("Contention.Cards"),
	TEXT("Contention.Cards <ax> <ay> <bx> <by>: two grey cards (reflectance 0.18, 1 m square) on the ground at two sim points, A in the open; "
		 "B has a 6 m tall, 8 m wide shade board placed up-sun of it so the sun cannot reach it while most of the sky stays open (the board is "
		 "6 m / tan(sun elevation) away). Read them from a HighResShot HDR dump (run_705_meter.ps1)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		float P[4] = {0, 0, 0, 0};
		bool bOk = World && Args.Num() == 4;
		for (int32 I = 0; bOk && I < 4; ++I)
		{
			bOk = LexTryParseString(P[I], *Args[I]);
		}
		UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
		UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
		UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
		ADirectionalLight* Sun = nullptr;
		for (TActorIterator<ADirectionalLight> It(World); bOk && It; ++It)
		{
			Sun = *It;
			break;
		}
		if (!bOk || !Plane || !Cube || !Base || !Sun)
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.Cards <ax> <ay> <bx> <by> (engine plane, cube, material and a sun needed)"));
			return;
		}
		for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
		{
			if (It->Tags.Contains(TEXT("ContentionCard")) || It->Tags.Contains(TEXT("ContentionBoard")))
			{
				It->Destroy();
			}
		}
		const FVector Forward = Sun->GetActorForwardVector(); // the way the light travels
		const FVector2D Horizontal = FVector2D(Forward.X, Forward.Y).GetSafeNormal();
		const double Elevation = FMath::Asin(FMath::Clamp(-Forward.Z, 0.01, 1.0));
		const double BoardHeightCm = 600.0;
		const double Back = BoardHeightCm / FMath::Tan(Elevation);
		auto Spawn = [&](UStaticMesh* Mesh, const FVector& At, const FRotator& Rot, const FVector& Scale, const FLinearColor& Colour, bool bShadow) {
			AStaticMeshActor* Actor = World->SpawnActor<AStaticMeshActor>(At, Rot);
			if (!Actor)
			{
				return Actor;
			}
			Actor->SetMobility(EComponentMobility::Movable);
			UStaticMeshComponent* M = Actor->GetStaticMeshComponent();
			M->SetStaticMesh(Mesh);
			Actor->SetActorScale3D(Scale);
			UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Base, Actor);
			Mid->SetVectorParameterValue(TEXT("Color"), Colour);
			M->SetMaterial(0, Mid);
			M->SetCastShadow(bShadow);
			return Actor;
		};
		for (int32 I = 0; I < 2; ++I)
		{
			const FVector At = ContentionCoords::ToWorld(P[I * 2], P[I * 2 + 1], GroundCm(World, P[I * 2], P[I * 2 + 1]) + 40.f);
			if (AStaticMeshActor* Card = Spawn(Plane, At, FRotator::ZeroRotator, FVector(2, 2, 1), FLinearColor(0.18f, 0.18f, 0.18f), false))
			{
				Card->Tags.Add(TEXT("ContentionCard"));
			}
			if (I == 1)
			{
				const FVector Board = At - FVector(Horizontal.X, Horizontal.Y, 0.0) * Back + FVector(0, 0, BoardHeightCm / 2);
				if (AStaticMeshActor* BoardActor = Spawn(Cube, Board, FRotator(0.f, FMath::RadiansToDegrees(FMath::Atan2(Horizontal.Y, Horizontal.X)), 0.f),
						FVector(0.3, 8.0, BoardHeightCm / 100.0), FLinearColor(0.2f, 0.2f, 0.2f), true))
				{
					BoardActor->Tags.Add(TEXT("ContentionBoard"));
				}
			}
		}
		UE_LOG(LogContention, Display, TEXT("Contention.Cards: cards placed, shade board %.1f m up-sun of B (sun elevation %.1f degrees, travelling %.2f %.2f)"), Back / 100.0,
			FMath::RadiansToDegrees(Elevation), Horizontal.X, Horizontal.Y);
	}));

// Contention.LightCards <x> <y> [<x> <y> ...] | off (#748): grey-card sets for metering the light of a scene. One set per sim point: a row of six 2 m
// square matte cards 3 m apart along the line at right angles to the sun's horizontal direction (so no card's shadow falls on another): reflectance 0.18 and
// 0.80, each facing up, facing the sun (vertical) and facing away from it (vertical). Every card is a one-sided plane on a matte material (roughness 1,
// no specular: M_LightCard from tools/unreal/setup_light_cards.py), tagged ContentionLightCard so a capture can remove them with `off`. They sit in the
// level only while a metering run wants them, so look captures never see them. Presentation only; the sim never reads them.
FAutoConsoleCommandWithWorldAndArgs LightCardsCommand(TEXT("Contention.LightCards"),
	TEXT("Contention.LightCards <x> <y> [<x> <y> ...] | off: grey-card sets (18 % and 80 %, facing up, the sun and away from it) at sim points; off removes them."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		if (!World)
		{
			return;
		}
		for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
		{
			if (It->Tags.Contains(TEXT("ContentionLightCard")))
			{
				It->Destroy();
			}
		}
		if (Args.Num() == 1 && Args[0] == TEXT("off"))
		{
			UE_LOG(LogContention, Display, TEXT("Contention.LightCards: removed"));
			return;
		}
		UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
		UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/TownEdge/M_LightCard.M_LightCard"));
		ADirectionalLight* Sun = nullptr;
		for (TActorIterator<ADirectionalLight> It(World); It; ++It)
		{
			Sun = *It;
			break;
		}
		if (Args.Num() < 2 || Args.Num() % 2 != 0 || !Plane || !Base || !Sun)
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.LightCards <x> <y> [<x> <y> ...] | off (engine plane, /Game/TownEdge/M_LightCard from setup_light_cards.py and a sun needed)"));
			return;
		}
		const FVector Forward = Sun->GetActorForwardVector(); // the way the light travels
		const FVector2D H = FVector2D(Forward.X, Forward.Y).GetSafeNormal();
		const FVector ToSun(-H.X, -H.Y, 0.0);
		const FVector Across(-H.Y, H.X, 0.0);
		const float Reflectance[2] = {0.18f, 0.80f};
		int32 Placed = 0;
		for (int32 P = 0; P + 1 < Args.Num(); P += 2)
		{
			float X = 0.f, Y = 0.f;
			if (!LexTryParseString(X, *Args[P]) || !LexTryParseString(Y, *Args[P + 1]))
			{
				UE_LOG(LogContention, Warning, TEXT("Contention.LightCards: '%s' '%s' are not numbers"), *Args[P], *Args[P + 1]);
				return;
			}
			const FVector Centre = ContentionCoords::ToWorld(X, Y, 0.0);
			// ground height under the set: the first hit of a vertical trace through the middle of the row
			double GroundZ = 0.0;
			FHitResult Hit;
			if (World->LineTraceSingleByChannel(Hit, Centre + FVector(0, 0, 5000.0), Centre - FVector(0, 0, 5000.0), ECC_Visibility))
			{
				GroundZ = Hit.ImpactPoint.Z;
			}
			// the six cards: orientation 0 up, 1 sun, 2 away; reflectance 0.18 then 0.80
			for (int32 Slot = 0; Slot < 6; ++Slot)
			{
				const int32 Facing = Slot / 2;
				const FVector Normal = Facing == 0 ? FVector::UpVector : (Facing == 1 ? ToSun : -ToSun);
				FVector At = Centre + Across * ((Slot - 2.5) * 300.0);
				At.Z = GroundZ + (Facing == 0 ? 15.0 : 100.0);
				AStaticMeshActor* Card = World->SpawnActor<AStaticMeshActor>(At, FRotationMatrix::MakeFromZ(Normal).Rotator());
				if (!Card)
				{
					continue;
				}
				Card->SetMobility(EComponentMobility::Movable);
				UStaticMeshComponent* M = Card->GetStaticMeshComponent();
				M->SetStaticMesh(Plane);
				Card->SetActorScale3D(FVector(2.0, 2.0, 1.0));
				UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Base, Card);
				const float R = Reflectance[Slot % 2];
				Mid->SetVectorParameterValue(TEXT("Color"), FLinearColor(R, R, R));
				M->SetMaterial(0, Mid);
				M->SetCastShadow(false);
				Card->Tags.Add(TEXT("ContentionLightCard"));
#if WITH_EDITOR // actor labels exist only in the editor (#798)
				Card->SetActorLabel(FString::Printf(TEXT("LightCard_%d_%s_%d"), P / 2, Facing == 0 ? TEXT("up") : (Facing == 1 ? TEXT("sun") : TEXT("away")), FMath::RoundToInt(R * 100)));
#endif
				++Placed;
			}
		}
		// One 2 m probe sphere (base colour 0.5, so the card meter never mistakes it for a card) beside each row, 10.5 m along Across: its shading shows the light
		// that arrives from every direction (#754): a metered normal against its colour gives the sky's direction and what the ground bounces up (normals facing
		// down are lit by the ground alone).
		UStaticMesh* Ball = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
		for (int32 P = 0; Ball && P + 1 < Args.Num(); P += 2)
		{
			float X = 0.f, Y = 0.f;
			LexTryParseString(X, *Args[P]);
			LexTryParseString(Y, *Args[P + 1]);
			const FVector Centre = ContentionCoords::ToWorld(X, Y, 0.0) + Across * 1050.0;
			double GroundZ = 0.0;
			FHitResult Hit;
			if (World->LineTraceSingleByChannel(Hit, Centre + FVector(0, 0, 5000.0), Centre - FVector(0, 0, 5000.0), ECC_Visibility))
			{
				GroundZ = Hit.ImpactPoint.Z;
			}
			if (AStaticMeshActor* Probe = World->SpawnActor<AStaticMeshActor>(Centre + FVector(0, 0, GroundZ + 150.0), FRotator::ZeroRotator))
			{
				Probe->SetMobility(EComponentMobility::Movable);
				UStaticMeshComponent* M = Probe->GetStaticMeshComponent();
				M->SetStaticMesh(Ball);
				Probe->SetActorScale3D(FVector(2.0, 2.0, 2.0));
				UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Base, Probe);
				Mid->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.5f, 0.5f, 0.5f));
				M->SetMaterial(0, Mid);
				M->SetCastShadow(false);
				Probe->Tags.Add(TEXT("ContentionLightCard"));
#if WITH_EDITOR
				Probe->SetActorLabel(FString::Printf(TEXT("LightProbe_%d"), P / 2));
#endif
			}
		}
		UE_LOG(LogContention, Display, TEXT("Contention.LightCards: %d cards at %d places, sun travelling %.2f %.2f"), Placed, Args.Num() / 2, H.X, H.Y);
	}));

// Contention.CoatLoss <x> <y> <z> <r>: look-dev switch of the layered building material (#705): inside r metres of the sim point (x, y)
// at height z the render coat is treated as lost, so the brick under it shows with its own colour, relief and roughness. r = 0 puts the
// coat back. Presentation only; it changes no model, state or sim value.
FAutoConsoleCommandWithWorldAndArgs CoatLossCommand(TEXT("Contention.CoatLoss"),
	TEXT("Contention.CoatLoss <x> <y> <z> <r>: (look-dev) the render coat of the layered building material is lost within r metres of this sim point; r = 0 restores it."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		float V[4] = {0, 0, 0, 0};
		bool bOk = World && Args.Num() == 4;
		for (int32 I = 0; bOk && I < 4; ++I)
		{
			bOk = LexTryParseString(V[I], *Args[I]);
		}
		UMaterialParameterCollection* Collection = bOk ? LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Environment/Buildings/Materials/MPC_Look705.MPC_Look705")) : nullptr;
		if (!Collection)
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.CoatLoss <x> <y> <z> <r> (metres; needs MPC_Look705 from setup_material_705.py)"));
			return;
		}
		const FVector At = ContentionCoords::ToWorld(V[0], V[1], V[2] * 100.0);
		World->GetParameterCollectionInstance(Collection)->SetVectorParameterValue(TEXT("CoatLoss"), FLinearColor(At.X, At.Y, At.Z, V[3] * 100.f));
		UE_LOG(LogContention, Display, TEXT("Contention.CoatLoss: render coat lost within %.2f m of (%.1f, %.1f, %.1f)"), V[3], V[0], V[1], V[2]);
	}));
} // namespace
#endif
