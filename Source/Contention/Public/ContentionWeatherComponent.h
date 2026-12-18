#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "ContentionVfx.h"
#include "ContentionWeather.h"
#include "ContentionWeatherComponent.generated.h"

class AContentionBattleView;
class ADirectionalLight;
class UContentionSimSubsystem;
class UExponentialHeightFogComponent;
class UInstancedStaticMeshComponent;

// Draws the sim's weather (#940, docs/design/weather.md 7): each frame it reads World::weather() and the schedule and
//  - sets the level height fog's second fog term to the weather's extinction, capped so the fog at 2 m above the map's
//    lowest ground is at most k = 1 / sight_m including the level's own fog (7.1: the drawn fog never hides what the sim
//    shows), with vfx.json's height falloff and tint for the preset (blended through a change as the sim blends k);
//  - dims the sun by the preset's sun_dim;
//  - draws rain drops in a box around the camera (7.2), never a curtain on the ground.
// Presentation only: the sim never reads any of it (golden rule 3). Everything it changes on the level's fog and sun is
// put back when it ends (a restarted battle, the end of play).
UCLASS()
class CONTENTION_API UContentionWeatherComponent : public USceneComponent
{
	GENERATED_BODY()

public:
	UContentionWeatherComponent();

	// Reads vfx.json's weather block and finds (or adds) the level's height fog. Call once the battle draws.
	void Init(UContentionSimSubsystem* InSubsystem, AContentionBattleView* InView);
	void Update(float Now, float DeltaSeconds);
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	// The weather's fog now, for logs and tests: extinction per metre at 2 m above the lowest ground (weather term only),
	// its 1/e height, and the lowest ground (world cm) the fog is based on.
	float GetWeatherSigmaAt2M() const { return WeatherSigma; }
	float GetFalloffM() const { return FalloffM; }
	float GetBaseZ() const { return BaseZ; }

private:
	void FindLevelLights();
	void ApplyFog(float K, const ContentionVfx::FWeatherLook& Look);
	void ApplySun(const ContentionVfx::FWeatherLook& Look);
	void DrawRain(float Now, float Rain);
	// Puts the level's fog and sun back as they were (when this component had changed them).
	void RestoreLevel();
	// RestoreLevel, and removes the fog this component added.
	void Restore();
	// The extinction the level's own first fog term has at 2 m above BaseZ (base e, per metre).
	float LevelSigmaAt2M() const;
	// The level's own second fog term (as saved), based at BaseZ.
	ContentionWeather::FFogTerm LevelSecondTerm() const;

	UPROPERTY() TObjectPtr<UContentionSimSubsystem> Subsystem;
	UPROPERTY() TObjectPtr<AContentionBattleView> View;
	UPROPERTY() TObjectPtr<UExponentialHeightFogComponent> Fog;
	UPROPERTY() TObjectPtr<ADirectionalLight> Sun;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Drops;
	ContentionVfx::FConfig Config;
	bool bReady = false;
	bool bApplied = false;    // the fog and sun carry the weather now (RestoreLevel undoes it)
	bool bSpawnedFog = false; // the level had no height fog: ours, destroyed at the end
	// The level's own values, put back by Restore().
	float SavedSecondDensity = 0.f;
	float SavedSecondFalloff = 0.f;
	float SavedSecondOffset = 0.f;
	FLinearColor SavedFogColour = FLinearColor::White;
	float SavedSunIntensity = 0.f;
	// What this component last set, to notice another tool (Contention.LookSun, the light rig) changing it meanwhile.
	FLinearColor SetFogColour = FLinearColor::White;
	float SetSunIntensity = -1.f;
	float BaseZ = 0.f; // the lowest ground of the map (world cm): the weather fog's own height
	float WeatherSigma = 0.f;
	ContentionWeather::FFogTerm Second; // the second fog term drawn: the level's own and the weather's together
	float FalloffM = 20.f;
	FString LoggedPreset;
	int32 DropsShown = 0;
	TArray<FTransform> DropTransforms; // DrawRain's per-frame transforms, kept between frames
};
