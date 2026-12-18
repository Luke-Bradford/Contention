#include "ContentionWeatherComponent.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Contention.h"
#include "ContentionBattleView.h"
#include "ContentionCoords.h"
#include "ContentionSimSubsystem.h"
#include "ContentionWeather.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "simcore/grid.h"
#include "simcore/world.h"

namespace
{
const TCHAR* const PlanePath = TEXT("/Engine/BasicShapes/Plane.Plane");       // 100 x 100 cm, normal +Z
const TCHAR* const StreakPath = TEXT("/Game/Vfx/MI_VfxStreak.MI_VfxStreak"); // the tracer streak (setup_vfx.py)
constexpr float CmPerMetre = 100.f;
// The rain box around the camera (weather.md 7.2: drops near the eye, never a curtain on the ground between units), and
// one drop's streak: about a frame's fall at 9 m/s, seen as a short line. Starting values for the look pass.
constexpr float RainBoxCm = 4000.f;
constexpr float DropFallCmPerS = 900.f;
constexpr float DropLengthCm = 90.f;
constexpr float DropWidthCm = 2.f;
// The streak material adds this much screen brightness whatever the exposure (setup_vfx.py: x 1 / eye adaptation).
const FLinearColor DropColour(0.2f, 0.21f, 0.22f);
// Ground samples across the map for its lowest point (per side).
constexpr int32 GroundSamples = 65;

// A positive modulo, for wrapping drops into the box.
float Wrap(float X, float Size)
{
	const float M = FMath::Fmod(X, Size);
	return M < 0.f ? M + Size : M;
}
} // namespace

UContentionWeatherComponent::UContentionWeatherComponent()
{
	PrimaryComponentTick.bCanEverTick = false; // AContentionBattleView::Tick calls Update
}

void UContentionWeatherComponent::Init(UContentionSimSubsystem* InSubsystem, AContentionBattleView* InView)
{
	// The view calls this once; a second call first puts the level back, so the weather's own values are never saved as
	// the level's, and drops the old rain.
	Restore();
	if (Drops)
	{
		Drops->DestroyComponent();
		Drops = nullptr;
	}
	bSpawnedFog = false;
	LoggedPreset.Reset();
	Subsystem = InSubsystem;
	View = InView;
	if (!Subsystem || !Subsystem->GetSim() || !View || !GetWorld())
	{
		return;
	}
	if (!ContentionVfx::LoadConfig(Config))
	{
		Config = ContentionVfx::FConfig(); // logged by LoadConfig: every preset draws with the defaults
	}
	// The weather fog's own height: the lowest ground of the map, so its extinction 2 m above any ground is at most the
	// cap (7.1); on higher ground it is thinner (radiation fog lies in the low ground).
	float Lowest = TNumericLimits<float>::Max();
	if (const simcore::GameplayGrid* Grid = Subsystem->GetGrid())
	{
		const float SizeX = static_cast<float>(Grid->width()) * static_cast<float>(simcore::kCellSizeM);
		const float SizeY = static_cast<float>(Grid->height()) * static_cast<float>(simcore::kCellSizeM);
		for (int32 J = 0; J < GroundSamples; ++J)
		{
			for (int32 I = 0; I < GroundSamples; ++I)
			{
				const FVector2f P(SizeX * I / (GroundSamples - 1), SizeY * J / (GroundSamples - 1));
				Lowest = FMath::Min(Lowest, View->GroundAt(P));
			}
		}
	}
	else
	{
		// The open plain and the look-dev level: the level's own ground around the origin.
		for (int32 J = -2; J <= 2; ++J)
		{
			for (int32 I = -2; I <= 2; ++I)
			{
				Lowest = FMath::Min(Lowest, View->GroundAt(FVector2f(I * 100.f, J * 100.f)));
			}
		}
	}
	BaseZ = FMath::IsFinite(Lowest) && Lowest < TNumericLimits<float>::Max() ? Lowest : 0.f;
	FindLevelLights();
	UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, PlanePath);
	UMaterialInterface* StreakMat = LoadObject<UMaterialInterface>(nullptr, StreakPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (Plane && StreakMat)
	{
		Drops = NewObject<UInstancedStaticMeshComponent>(GetOwner());
		Drops->SetStaticMesh(Plane);
		Drops->SetMaterial(0, StreakMat);
		Drops->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Drops->SetCastShadow(false);
		Drops->SetCanEverAffectNavigation(false);
		Drops->bAffectDistanceFieldLighting = false;
		Drops->SetNumCustomDataFloats(3);
		Drops->SetupAttachment(this);
		Drops->SetUsingAbsoluteLocation(true);
		Drops->SetUsingAbsoluteRotation(true);
		Drops->SetUsingAbsoluteScale(true);
		Drops->RegisterComponent();
	}
	else
	{
		UE_LOG(LogContention, Warning, TEXT("Weather: %s missing (run tools/unreal/setup_vfx.py): no rain drops are drawn"),
			StreakPath);
	}
	bReady = true;
	UE_LOG(LogContention, Display,
		TEXT("Weather: fog based at the lowest ground, z %.1f m; level fog %s (first term %.4f / falloff %.3f at z %.1f m, second "
			 "%.4f / %.3f, offset %.1f m, volumetric %s: distance %.0f m, extinction x %.2f; start %.0f m, max opacity %.2f), sun %s"),
		BaseZ / CmPerMetre, bSpawnedFog ? TEXT("added (the level has none)") : TEXT("found"), Fog ? Fog->FogDensity : 0.f,
		Fog ? Fog->FogHeightFalloff : 0.f, Fog ? Fog->GetComponentLocation().Z / CmPerMetre : 0.0, SavedSecondDensity,
		SavedSecondFalloff, SavedSecondOffset / CmPerMetre, Fog && Fog->bEnableVolumetricFog ? TEXT("on") : TEXT("off"),
		Fog ? Fog->VolumetricFogDistance / CmPerMetre : 0.f, Fog ? Fog->VolumetricFogExtinctionScale : 0.f,
		Fog ? Fog->StartDistance / CmPerMetre : 0.f, Fog ? Fog->FogMaxOpacity : 0.f, Sun ? TEXT("found") : TEXT("none"));
}

void UContentionWeatherComponent::FindLevelLights()
{
	UWorld* World = GetWorld();
	for (TActorIterator<AExponentialHeightFog> It(World); It; ++It)
	{
		Fog = It->GetComponent();
		break;
	}
	if (!Fog)
	{
		// No height fog in the level: one of ours, with no fog of its own (only the weather term below).
		FActorSpawnParameters Params;
		Params.ObjectFlags |= RF_Transient;
		if (AExponentialHeightFog* Spawned = World->SpawnActor<AExponentialHeightFog>(FVector(0.0, 0.0, BaseZ), FRotator::ZeroRotator, Params))
		{
			Fog = Spawned->GetComponent();
			Fog->SetFogDensity(0.f);
			bSpawnedFog = true;
		}
	}
	if (Fog)
	{
		SavedSecondDensity = Fog->SecondFogData.FogDensity;
		SavedSecondFalloff = Fog->SecondFogData.FogHeightFalloff;
		SavedSecondOffset = Fog->SecondFogData.FogHeightOffset;
		SavedFogColour = Fog->FogInscatteringLuminance;
		SetFogColour = SavedFogColour;
	}
	for (TActorIterator<ADirectionalLight> It(World); It; ++It)
	{
		Sun = *It;
		break;
	}
	if (Sun && Sun->GetLightComponent())
	{
		SavedSunIntensity = Sun->GetLightComponent()->Intensity;
		SetSunIntensity = SavedSunIntensity;
	}
}

float UContentionWeatherComponent::LevelSigmaAt2M() const
{
	if (!Fog)
	{
		return 0.f;
	}
	// The level's first fog term: density at the component's height, halving every 1000 / F cm.
	const float DzCm = BaseZ + 2.f * CmPerMetre - static_cast<float>(Fog->GetComponentLocation().Z);
	return ContentionWeather::SigmaOf(Fog->FogDensity) * FMath::Pow(2.f, -Fog->FogHeightFalloff / 1000.f * DzCm);
}

ContentionWeather::FFogTerm UContentionWeatherComponent::LevelSecondTerm() const
{
	ContentionWeather::FFogTerm T;
	if (!Fog || SavedSecondDensity <= 0.f)
	{
		T.SigmaBase = 0.f;
		return T;
	}
	// The saved second term sits at the component's height plus its offset; moved to BaseZ along its own falloff.
	const float DzCm = BaseZ - (static_cast<float>(Fog->GetComponentLocation().Z) + SavedSecondOffset);
	T.SigmaBase = ContentionWeather::SigmaOf(SavedSecondDensity) * FMath::Pow(2.f, -SavedSecondFalloff / 1000.f * DzCm);
	T.HeightM = FMath::Min(ContentionWeather::FalloffHeightM(SavedSecondFalloff), 1.0e6f);
	return T;
}

void UContentionWeatherComponent::Update(float Now, float DeltaSeconds)
{
	if (!bReady || !Subsystem || !Subsystem->GetSim())
	{
		return;
	}
	const simcore::World& Sim = *Subsystem->GetSim();
	const simcore::WeatherConfig* Schedule = Subsystem->GetWeather();
	if (!Schedule)
	{
		// No weather: the level's fog and sun exactly as built, no rain.
		RestoreLevel();
		DrawRain(Now, 0.f);
		return;
	}
	const float K = static_cast<float>(Sim.weather().k);
	const ContentionVfx::FWeatherLook Look =
		ContentionWeather::LookAt(*Schedule, Sim.tick(), Config.Weather, Config.WeatherDefault);
	ApplyFog(K, Look);
	ApplySun(Look);
	bApplied = true;
	DrawRain(Now, Look.Rain);
	const FString Preset(UTF8_TO_TCHAR(std::string(Sim.weather().preset).c_str()));
	if (Preset != LoggedPreset)
	{
		// Once per preset: the numbers drawn, and the readability check of 7.1 at the two fixed views (both fog terms).
		LoggedPreset = Preset;
		const float FirstH = Fog ? FMath::Min(ContentionWeather::FalloffHeightM(Fog->FogHeightFalloff), 1.0e6f) : 1.f;
		const float FirstBase = LevelSigmaAt2M() * FMath::Exp(2.f / FirstH);
		FString Views;
		for (const ContentionWeather::FFixedView& V : ContentionWeather::FixedViews)
		{
			const float L = ContentionWeather::SlantM(V);
			const float T = ContentionWeather::SlantTransmittance(Second.SigmaBase, Second.HeightM, V.HeightM, L)
				* ContentionWeather::SlantTransmittance(FirstBase, FirstH, V.HeightM, L);
			Views += FString::Printf(TEXT(", %s focus transmittance %.3f"), V.Name, T);
		}
		const float SecondAt2 = ContentionWeather::SigmaAt(Second.SigmaBase, Second.HeightM, 2.f);
		UE_LOG(LogContention, Display,
			TEXT("Weather: %s, k %.6f per m; fog at 2 m above the lowest ground %.6f per m (level %.6f, weather %.6f), "
				 "weather falloff %.0f m%s"),
			*Preset, K, LevelSigmaAt2M() + SecondAt2, LevelSigmaAt2M() + ContentionWeather::SigmaAt(LevelSecondTerm().SigmaBase,
				LevelSecondTerm().HeightM, 2.f), WeatherSigma, FalloffM, *Views);
	}
}

void UContentionWeatherComponent::ApplyFog(float K, const ContentionVfx::FWeatherLook& Look)
{
	if (!Fog)
	{
		return;
	}
	// A volumetric fog turns the same density into 0.5 x scale extinction per unit where the height fog has (ln 2)^2
	// (VolumetricFog.usf, HeightFogCommon.ush): when that is more, the weather term is divided by it so neither passes k.
	const float Volumetric =
		Fog->bEnableVolumetricFog ? FMath::Max(1.f, 0.5f * Fog->VolumetricFogExtinctionScale / ContentionWeather::HeightFogFactor) : 1.f;
	// The cap (7.1) counts both of the level's own terms; the weather gets what they leave of k at 2 m.
	const ContentionWeather::FFogTerm LevelSecond = LevelSecondTerm();
	const float Level = LevelSigmaAt2M() + ContentionWeather::SigmaAt(LevelSecond.SigmaBase, LevelSecond.HeightM, 2.f);
	FalloffM = Look.HeightFalloffM;
	WeatherSigma = ContentionWeather::WeatherSigmaAt2M(K, Level * Volumetric, Volumetric);
	ContentionWeather::FFogTerm Weather;
	Weather.SigmaBase = WeatherSigma * FMath::Exp(2.f / FalloffM); // the weather term at the lowest ground itself
	Weather.HeightM = FalloffM;
	// Unreal draws one height fog with two terms; the level may use both (the street does), so the weather joins the second
	// one. With no weather it is the level's own second term exactly.
	Second = ContentionWeather::CombineTerms(LevelSecond, Weather);
	if (Weather.SigmaBase > 0.f)
	{
		Fog->SetSecondFogDensity(ContentionWeather::UeDensity(Second.SigmaBase));
		Fog->SetSecondFogHeightFalloff(ContentionWeather::UeFalloff(Second.HeightM));
		Fog->SetSecondFogHeightOffset(BaseZ - static_cast<float>(Fog->GetComponentLocation().Z));
	}
	else
	{
		Fog->SetSecondFogDensity(SavedSecondDensity);
		Fog->SetSecondFogHeightFalloff(SavedSecondFalloff);
		Fog->SetSecondFogHeightOffset(SavedSecondOffset);
	}
	// Tint by the weather's share of the fog at 2 m; another tool's change to the level colour becomes the new base.
	if (!Fog->FogInscatteringLuminance.Equals(SetFogColour))
	{
		SavedFogColour = Fog->FogInscatteringLuminance;
	}
	const float Share = WeatherSigma > 0.f ? WeatherSigma / (WeatherSigma + Level) : 0.f;
	SetFogColour = SavedFogColour * FMath::Lerp(FLinearColor::White, Look.FogTint, Share);
	SetFogColour.A = SavedFogColour.A;
	Fog->SetFogInscatteringColor(SetFogColour);
}

void UContentionWeatherComponent::ApplySun(const ContentionVfx::FWeatherLook& Look)
{
	ULightComponent* Light = Sun ? Sun->GetLightComponent() : nullptr;
	if (!Light)
	{
		return;
	}
	if (!FMath::IsNearlyEqual(Light->Intensity, SetSunIntensity))
	{
		SavedSunIntensity = Light->Intensity; // Contention.LookSun or the light rig set a new sun
	}
	SetSunIntensity = SavedSunIntensity * (1.f - Look.SunDim);
	Light->SetIntensity(SetSunIntensity);
}

void UContentionWeatherComponent::DrawRain(float Now, float Rain)
{
	if (!Drops)
	{
		return;
	}
	const int32 Want = FMath::Clamp(FMath::RoundToInt(Rain * Config.RainDrops), 0, Config.RainDrops);
	if (Want == 0)
	{
		if (Drops->GetInstanceCount() > 0)
		{
			Drops->ClearInstances();
		}
		DropsShown = 0;
		return;
	}
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC || !PC->PlayerCameraManager)
	{
		return;
	}
	const FVector Eye = PC->PlayerCameraManager->GetCameraLocation();
	// The full set once, its colour with it; the drops not wanted now are parked as specks (no per-frame reallocation).
	if (Drops->GetInstanceCount() != Config.RainDrops)
	{
		Drops->ClearInstances();
		TArray<FTransform> All;
		All.Init(FTransform(FQuat::Identity, Eye, FVector(0.001f)), Config.RainDrops);
		Drops->AddInstances(All, false, true, false);
		TArray<float> Data;
		Data.Reserve(Config.RainDrops * 3);
		for (int32 I = 0; I < Config.RainDrops; ++I)
		{
			Data.Append({DropColour.R, DropColour.G, DropColour.B});
		}
		Drops->SetCustomData(0, Config.RainDrops - 1, Data, true);
	}
	// One array for every frame: Reset keeps its allocation, so the drops cost no per-frame heap work.
	TArray<FTransform>& Xf = DropTransforms;
	Xf.Reset(Config.RainDrops);
	const FVector Corner = Eye - FVector(RainBoxCm * 0.5f);
	const FVector Down(0.0, 0.0, -1.0);
	for (int32 I = 0; I < Config.RainDrops; ++I)
	{
		if (I >= Want)
		{
			Xf.Add(FTransform(FQuat::Identity, Eye - FVector(0.0, 0.0, 100000.0), FVector(0.001f)));
			continue;
		}
		// Each drop has a fixed place in a world lattice of boxes: the box follows the eye, the rain does not.
		const uint32 H = HashCombine(GetTypeHash(I), 0x5EEDu);
		const float X0 = static_cast<float>(H & 0x3FF) / 1024.f * RainBoxCm;
		const float Y0 = static_cast<float>((H >> 10) & 0x3FF) / 1024.f * RainBoxCm;
		const float Z0 = static_cast<float>((H >> 20) & 0x3FF) / 1024.f * RainBoxCm;
		const float Speed = DropFallCmPerS * (0.9f + 0.2f * static_cast<float>((H >> 30) & 0x3) / 3.f);
		const FVector At(Corner.X + Wrap(X0 - static_cast<float>(Corner.X), RainBoxCm),
			Corner.Y + Wrap(Y0 - static_cast<float>(Corner.Y), RainBoxCm),
			Corner.Z + Wrap(Z0 - Speed * Now - static_cast<float>(Corner.Z), RainBoxCm));
		const FVector ToEye = (Eye - At).GetSafeNormal();
		const FQuat Q = FRotationMatrix::MakeFromXZ(Down, ToEye).ToQuat();
		Xf.Add(FTransform(Q, At, FVector(DropLengthCm / 100.f, DropWidthCm / 100.f, 1.f)));
	}
	Drops->BatchUpdateInstancesTransforms(0, Xf, true, true, true);
	DropsShown = Want;
}

void UContentionWeatherComponent::RestoreLevel()
{
	if (!bApplied)
	{
		return;
	}
	bApplied = false;
	WeatherSigma = 0.f;
	// At the end of play the level's actors may already be on their way out: only live ones are touched.
	if (IsValid(Fog))
	{
		Fog->SetSecondFogDensity(SavedSecondDensity);
		Fog->SetSecondFogHeightFalloff(SavedSecondFalloff);
		Fog->SetSecondFogHeightOffset(SavedSecondOffset);
		Fog->SetFogInscatteringColor(SavedFogColour);
		SetFogColour = SavedFogColour;
	}
	if (IsValid(Sun) && Sun->GetLightComponent())
	{
		Sun->GetLightComponent()->SetIntensity(SavedSunIntensity);
		SetSunIntensity = SavedSunIntensity;
	}
}

void UContentionWeatherComponent::Restore()
{
	RestoreLevel();
	if (IsValid(Fog) && bSpawnedFog && Fog->GetOwner())
	{
		Fog->GetOwner()->Destroy();
	}
	Fog = nullptr;
	Sun = nullptr;
	bReady = false;
}

void UContentionWeatherComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	Restore();
	Super::EndPlay(Reason);
}
