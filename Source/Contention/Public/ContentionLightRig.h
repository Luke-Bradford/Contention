#pragma once

#include "CoreMinimal.h"

// The two light rigs of the material and light proof (#705) as plain data, so a test can read them: Contention.LightRig (look captures
// only, ContentionLightRig.cpp) applies one to the open battle level. Presentation only; the sim never reads a light (golden rule 3).
// The numbers start from REVIEW.md section 4 (D:/Contention/work/gpt-critique); the PR records where measurement moved them.
namespace ContentionLightRig
{
struct FRig
{
	const TCHAR* Name;
	float SunLux, SunPitch, SunYaw, SourceAngle, SunShadowAmount;
	float SkyIntensity, CloudShadow, CloudAo;
	float CloudBottomKm, CloudHeightKm;
	float AerialScale, AerialStartKm;
	float FogDensity, FogFalloff, VolFogDistanceM, VolScatter;
	float FixedEv;        // EV100, min = max on the volume's exposure: no auto exposure
	FLinearColor SkyTint; // sky light colour: a captured clear sky is blue; an overcast one is grey
	float SkyLuminance;   // SkyAtmosphere SkyLuminanceFactor: the sky (and so the sky light) brighter without touching the sun
	FLinearColor FogInscatter = FLinearColor(-1.f, -1.f, -1.f, 1.f); // height fog inscattering luminance per channel; a negative channel keeps the level's own (the fogr/fogg/fogb keys, #735)
	float FogMaxOpacity = -1.f;                                   // height fog max opacity; negative = keep the level's own (fogmax key)
	// Sky atmosphere aerosol (Mie) for a hazy day (#754): scattering and absorption scale (1 = the engine's clear-air default), anisotropy, and the altitude in km
	// at which aerosol falls to 40 %. A negative value keeps the level's own (mie, mieabs, mieaniso, miedist keys); 0 is a value (no aerosol, isotropic).
	float MieScale = -1.f, MieAbsorptionScale = -1.f, MieAnisotropy = -1.f, MieDistKm = -1.f;
};

CONTENTION_API const FRig& Overcast();
CONTENTION_API const FRig& LowSun();

// What a capture run has set (#725, written to camera.json): the EV100 fixed by Contention.ExposureLock or a rig (unset: automatic exposure), and the
// last rig applied ("none" before any, or after Contention.LightRig off).
CONTENTION_API TOptional<float> LockedEv();
CONTENTION_API FString CurrentRigName();

// The preset with the "key=number" arguments of Contention.LightRig applied (Args[0] is the preset's name and is skipped). Keys: sun,
// pitch, yaw, angle, shadow, sky, skylum, tintg, tintb, cloudshadow, fog, fogfalloff, aerial, fogr, fogg, fogb, fogmax, mie, mieabs, mieaniso, miedist, ev. A malformed argument or an unknown key is ignored and
// logged; the preset's own value stays.
CONTENTION_API FRig WithOverrides(FRig Rig, const TArray<FString>& Args);
} // namespace ContentionLightRig
