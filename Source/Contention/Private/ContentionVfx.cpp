#include "ContentionVfx.h"

#include "Contention.h"
#include "ContentionMapMesh.h"
#include "Dom/JsonObject.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "Materials/MaterialInterface.h"
#include "Misc/App.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/world.h"

namespace ContentionVfx
{
namespace
{
using simcore::CombatEventType;
// A burning vehicle's emission rates are capped where vfx.json is read: each emission is a particle that lives seconds.
constexpr float MaxBrewUpPerS = 30.f;
constexpr float MaxWreckS = 3600.f; // #907: no part of a wreck's life past an hour (an inf from the file would keep it forever)

float Num(const FJsonObject& O, const TCHAR* Key, float Default)
{
	double V = Default;
	O.TryGetNumberField(Key, V);
	return static_cast<float>(V);
}

// Num, but a value that does not fit a float (1e300) keeps the default, checked as a double before the cast (#940).
float FiniteNum(const FJsonObject& O, const TCHAR* Key, float Default)
{
	double V = Default;
	O.TryGetNumberField(Key, V);
	return FMath::IsFinite(V) && FMath::Abs(V) <= static_cast<double>(TNumericLimits<float>::Max()) ? static_cast<float>(V) : Default;
}

int32 Int(const FJsonObject& O, const TCHAR* Key, int32 Default)
{
	int32 V = Default;
	O.TryGetNumberField(Key, V);
	return V;
}

bool Bool(const FJsonObject& O, const TCHAR* Key, bool Default)
{
	bool V = Default;
	O.TryGetBoolField(Key, V);
	return V;
}

FLinearColor Colour(const FJsonObject& O, const TCHAR* Key, const FLinearColor& Default)
{
	FString Hex;
	FLinearColor C = Default;
	if (O.TryGetStringField(Key, Hex) && !ContentionMapMesh::ParseHexColour(Hex, C))
	{
		C = Default;
	}
	return C;
}

TSharedPtr<FJsonObject> Obj(const FJsonObject& O, const TCHAR* Key)
{
	const TSharedPtr<FJsonObject>* Out = nullptr;
	return O.TryGetObjectField(Key, Out) && Out ? *Out : nullptr;
}

FPuffLook ParsePuff(const FJsonObject& O)
{
	FPuffLook P;
	O.TryGetStringField(TEXT("look"), P.Look);
	P.Colour = Colour(O, TEXT("colour"), P.Colour);
	P.PuffM = Num(O, TEXT("puff_m"), P.PuffM);
	P.LifeS = Num(O, TEXT("life_s"), P.LifeS);
	P.Sparks = Num(O, TEXT("sparks"), P.Sparks);
	P.Ricochet = Num(O, TEXT("ricochet"), P.Ricochet);
	P.SmokeS = Num(O, TEXT("smoke_s"), P.SmokeS);
	return P;
}

// Ordered "a goes before b" for the drop ladder: lower rung, then off screen, then farther from the focus.
bool MoreDroppable(const FLiveKey& A, const FLiveKey& B)
{
	if (A.Rung != B.Rung)
	{
		return A.Rung < B.Rung;
	}
	if (A.bOnScreen != B.bOnScreen)
	{
		return !A.bOnScreen;
	}
	return A.DistanceM > B.DistanceM;
}
} // namespace

const FWeaponClass& FConfig::ClassOf(const FString& WeaponId) const
{
	const FString* Name = Weapons.Find(WeaponId);
	const FWeaponClass* Class = Name ? Classes.Find(*Name) : nullptr;
	if (Class)
	{
		return *Class;
	}
	const FWeaponClass* None = Classes.Find(TEXT("none"));
	return None ? *None : NoneClass;
}

const FBlast& FConfig::BlastOf(const FString& WeaponId) const
{
	if (const FBlast* B = Blasts.Find(WeaponId))
	{
		return *B;
	}
	const FBlast* Mortar = Blasts.Find(TEXT("mortar_81"));
	return Mortar ? *Mortar : DefaultBlast;
}

const FPuffLook& FConfig::SurfaceOf(const FString& Name) const
{
	if (const FPuffLook* S = Surfaces.Find(Name))
	{
		return *S;
	}
	const FPuffLook* Open = Surfaces.Find(TEXT("open"));
	return Open ? *Open : DefaultSurface;
}

bool ParseConfig(const FString& JsonText, FConfig& Out, FString& OutError)
{
	TSharedPtr<FJsonObject> Root;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(JsonText), Root) || !Root.IsValid())
	{
		OutError = TEXT("not JSON");
		return false;
	}
	Out = FConfig();
	const TSharedPtr<FJsonObject> Classes = Obj(*Root, TEXT("weapon_classes"));
	const TSharedPtr<FJsonObject> Weapons = Obj(*Root, TEXT("weapons"));
	if (!Classes || !Weapons)
	{
		OutError = TEXT("weapon_classes or weapons missing");
		return false;
	}
	for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : Classes->Values)
	{
		const TSharedPtr<FJsonObject>* C = nullptr;
		if (!Pair.Value->TryGetObject(C))
		{
			OutError = FString::Printf(TEXT("weapon_classes.%s is not an object"), *Pair.Key);
			return false;
		}
		FWeaponClass W;
		W.Name = Pair.Key;
		W.TracerEvery = FMath::Max(0, Int(**C, TEXT("tracer_every"), 0));
		W.VisualRounds = FMath::Max(1, Int(**C, TEXT("visual_rounds"), 1));
		W.SpeedMps = FMath::Max(1.f, Num(**C, TEXT("speed_mps"), W.SpeedMps));
		W.MaxFlightS = FMath::Max(0.f, Num(**C, TEXT("max_flight_s"), W.MaxFlightS));
		W.ImpactScale = Num(**C, TEXT("impact_scale"), W.ImpactScale);
		if (const TSharedPtr<FJsonObject> T = Obj(**C, TEXT("tracer")))
		{
			W.Tracer = FTracerSpec{Num(*T, TEXT("length_m"), 6.f), Num(*T, TEXT("width_cm"), 4.f), Bool(*T, TEXT("trail"), false)};
		}
		if (const TSharedPtr<FJsonObject> M = Obj(**C, TEXT("muzzle")))
		{
			W.Muzzle = FMuzzleSpec{Num(*M, TEXT("flash_m"), 0.5f), Num(*M, TEXT("flash_s"), 0.05f), Num(*M, TEXT("smoke_m"), 0.5f),
				Bool(*M, TEXT("light"), false), Bool(*M, TEXT("far"), false)};
		}
		Out.Classes.Add(Pair.Key, MoveTemp(W));
	}
	for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : Weapons->Values)
	{
		FString Class;
		if (!Pair.Value->TryGetString(Class) || !Out.Classes.Contains(Class))
		{
			OutError = FString::Printf(TEXT("weapons.%s names no weapon class"), *Pair.Key);
			return false;
		}
		Out.Weapons.Add(Pair.Key, Class);
	}
	if (const TSharedPtr<FJsonObject> T = Obj(*Root, TEXT("tracer_colours")))
	{
		for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : T->Values)
		{
			FLinearColor C;
			FString Hex;
			if (Pair.Value->TryGetString(Hex) && ContentionMapMesh::ParseHexColour(Hex, C))
			{
				Out.TracerColours.Add(Pair.Key, C);
			}
		}
	}
	if (const TSharedPtr<FJsonObject> S = Obj(*Root, TEXT("surfaces")))
	{
		for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : S->Values)
		{
			const TSharedPtr<FJsonObject>* P = nullptr;
			if (Pair.Value->TryGetObject(P))
			{
				Out.Surfaces.Add(Pair.Key, ParsePuff(**P));
			}
		}
	}
	if (const TSharedPtr<FJsonObject> H = Obj(*Root, TEXT("hits")))
	{
		if (const TSharedPtr<FJsonObject> P = Obj(*H, TEXT("soft")))
		{
			Out.Soft = ParsePuff(*P);
		}
		if (const TSharedPtr<FJsonObject> P = Obj(*H, TEXT("armour_bounce")))
		{
			Out.Bounce = ParsePuff(*P);
		}
		if (const TSharedPtr<FJsonObject> P = Obj(*H, TEXT("armour_pen")))
		{
			Out.Penetration = ParsePuff(*P);
		}
		if (const TSharedPtr<FJsonObject> P = Obj(*H, TEXT("brew_up")))
		{
			// Optional (#151): the defaults stand for any key not given. Rates and times that would divide by zero or
			// run backwards are clamped here, where the file enters.
			FBrewUp& B = Out.BrewUp;
			B.BurnS = FMath::Clamp(Num(*P, TEXT("burn_s"), B.BurnS), 1.f, MaxWreckS);
			B.FadeS = FMath::Clamp(Num(*P, TEXT("fade_s"), B.FadeS), 0.f, B.BurnS);
			B.FlamesPerS = FMath::Clamp(Num(*P, TEXT("flames_per_s"), B.FlamesPerS), 0.f, MaxBrewUpPerS);
			B.FlameM = FMath::Max(0.1f, Num(*P, TEXT("flame_m"), B.FlameM));
			B.FlameLifeS = FMath::Max(0.05f, Num(*P, TEXT("flame_life_s"), B.FlameLifeS));
			B.SmokePerS = FMath::Clamp(Num(*P, TEXT("smoke_per_s"), B.SmokePerS), 0.f, MaxBrewUpPerS);
			B.SmokeM = FMath::Max(0.1f, Num(*P, TEXT("smoke_m"), B.SmokeM));
			B.SmokeGrow = FMath::Max(1.f, Num(*P, TEXT("smoke_grow"), B.SmokeGrow));
			B.SmokeLifeS = FMath::Max(0.5f, Num(*P, TEXT("smoke_life_s"), B.SmokeLifeS));
			B.SmokeRiseMps = FMath::Max(0.f, Num(*P, TEXT("smoke_rise_mps"), B.SmokeRiseMps));
			B.FlameColour = Colour(*P, TEXT("flame_colour"), B.FlameColour);
			B.SmokeColour = Colour(*P, TEXT("smoke_colour"), B.SmokeColour);
			B.GreySmokeColour = Colour(*P, TEXT("grey_smoke_colour"), B.GreySmokeColour);
			// #907: the wreck's life and Codex's clips.
			B.GreySpreadS = FMath::Clamp(Num(*P, TEXT("grey_spread_s"), B.GreySpreadS), 0.f, MaxWreckS);
			B.GreyHoldS = FMath::Clamp(Num(*P, TEXT("grey_hold_s"), B.GreyHoldS), 0.f, MaxWreckS);
			B.SmoulderS = FMath::Clamp(Num(*P, TEXT("smoulder_s"), B.SmoulderS), 0.f, MaxWreckS);
			B.CatchS = FMath::Clamp(Num(*P, TEXT("catch_s"), B.CatchS), 0.f, MaxWreckS);
			B.CookoffS = FMath::Clamp(Num(*P, TEXT("cookoff_s"), B.CookoffS), 0.f, MaxWreckS);
			B.JetsPerS = FMath::Clamp(Num(*P, TEXT("jets_per_s"), B.JetsPerS), 0.f, MaxBrewUpPerS);
			B.JetM = FMath::Max(0.1f, Num(*P, TEXT("jet_m"), B.JetM));
			B.FireClipM = FMath::Max(0.1f, Num(*P, TEXT("fire_clip_m"), B.FireClipM));
			B.OilClipM = FMath::Max(0.1f, Num(*P, TEXT("oil_clip_m"), B.OilClipM));
			B.GreyClipM = FMath::Max(0.1f, Num(*P, TEXT("grey_clip_m"), B.GreyClipM));
			B.WindMps = FMath::Clamp(Num(*P, TEXT("wind_mps"), B.WindMps), 0.f, 30.f);
			const float WindTo = Num(*P, TEXT("wind_to_deg"), B.WindToDeg);
			B.WindToDeg = FMath::IsFinite(WindTo) ? FMath::Fmod(WindTo, 360.f) : B.WindToDeg; // 1e300 casts to inf
		}
	}
	if (const TSharedPtr<FJsonObject> B = Obj(*Root, TEXT("blasts")))
	{
		for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : B->Values)
		{
			const TSharedPtr<FJsonObject>* P = nullptr;
			if (!Pair.Value->TryGetObject(P))
			{
				continue;
			}
			const FJsonObject& O = **P;
			FBlast Blast;
			Blast.FlashM = Num(O, TEXT("flash_m"), Blast.FlashM);
			Blast.ColumnM = Num(O, TEXT("column_m"), Blast.ColumnM);
			Blast.ColumnS = FMath::Max(0.1f, Num(O, TEXT("column_s"), Blast.ColumnS));
			Blast.RingM = Num(O, TEXT("ring_m"), Blast.RingM);
			Blast.DecalM = Num(O, TEXT("decal_m"), Blast.DecalM);
			Blast.DecalS = Num(O, TEXT("decal_s"), Blast.DecalS);
			Blast.Shake = Num(O, TEXT("shake"), Blast.Shake);
			Blast.ShakeRadiusM = FMath::Max(1.f, Num(O, TEXT("shake_radius_m"), Blast.ShakeRadiusM));
			Blast.ShakeS = FMath::Max(0.05f, Num(O, TEXT("shake_s"), Blast.ShakeS));
			Out.Blasts.Add(Pair.Key, Blast);
		}
	}
	if (const TSharedPtr<FJsonObject> S = Obj(*Root, TEXT("smoke")))
	{
		for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : S->Values)
		{
			const TSharedPtr<FJsonObject>* P = nullptr;
			if (!Pair.Value->TryGetObject(P))
			{
				continue;
			}
			FSmokeLook L;
			L.Colour = Colour(**P, TEXT("colour"), L.Colour);
			L.TopM = Num(**P, TEXT("top_m"), L.TopM);
			L.MaxAlpha = Num(**P, TEXT("max_alpha"), L.MaxAlpha);
			(*P)->TryGetStringField(TEXT("burst"), L.Burst);
			Out.Smoke.Add(Pair.Key, L);
		}
	}
	if (const TSharedPtr<FJsonObject> W = Obj(*Root, TEXT("weather")))
	{
		// Optional (#940): without it every preset draws with WeatherDefault and dust with the default look.
		if (const TSharedPtr<FJsonObject> D = Obj(*W, TEXT("dust")))
		{
			Out.Dust.Colour = Colour(*D, TEXT("colour"), Out.Dust.Colour);
			Out.Dust.TopM = FMath::Max(0.5f, FiniteNum(*D, TEXT("top_m"), Out.Dust.TopM));
			Out.Dust.MaxAlpha = FMath::Clamp(FiniteNum(*D, TEXT("max_alpha"), Out.Dust.MaxAlpha), 0.f, 1.f);
		}
		// Clamped as a float before the cast, so no value can overflow it.
		Out.RainDrops = FMath::RoundToInt(FMath::Clamp(FiniteNum(*W, TEXT("rain_drops"), static_cast<float>(Out.RainDrops)), 0.f, 20000.f));
		if (const TSharedPtr<FJsonObject> P = Obj(*W, TEXT("presets")))
		{
			for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : P->Values)
			{
				const TSharedPtr<FJsonObject>* L = nullptr;
				if (!Pair.Value->TryGetObject(L))
				{
					continue;
				}
				// Clamped where the file enters: the falloff divides, and the engine's own clamp starts at about 7 m.
				FWeatherLook Look;
				Look.HeightFalloffM = FMath::Clamp(FiniteNum(**L, TEXT("height_falloff_m"), Look.HeightFalloffM), 8.f, 5000.f);
				Look.FogTint = Colour(**L, TEXT("fog_tint"), Look.FogTint);
				Look.SunDim = FMath::Clamp(FiniteNum(**L, TEXT("sun_dim"), Look.SunDim), 0.f, 1.f);
				Look.Rain = FMath::Clamp(FiniteNum(**L, TEXT("rain"), Look.Rain), 0.f, 1.f);
				Out.Weather.Add(Pair.Key, Look);
			}
		}
	}
	if (const TSharedPtr<FJsonObject> C = Obj(*Root, TEXT("camera")))
	{
		Out.CloseMaxM = Num(*C, TEXT("close_max_m"), Out.CloseMaxM);
		Out.FarMinM = Num(*C, TEXT("far_min_m"), Out.FarMinM);
		Out.ShakeFullBelowM = Num(*C, TEXT("shake_full_below_m"), Out.ShakeFullBelowM);
		Out.ShakeNoneAboveM = Num(*C, TEXT("shake_none_above_m"), Out.ShakeNoneAboveM);
	}
	if (const TSharedPtr<FJsonObject> R = Obj(*Root, TEXT("readability")))
	{
		Out.TracerMinWidthPx = Num(*R, TEXT("tracer_min_width_px"), Out.TracerMinWidthPx);
		Out.TracerMinLengthPx = Num(*R, TEXT("tracer_min_length_px"), Out.TracerMinLengthPx);
		Out.FlashMinPx = Num(*R, TEXT("flash_min_px"), Out.FlashMinPx);
		Out.BlastFlashMinPx = Num(*R, TEXT("blast_flash_min_px"), Out.BlastFlashMinPx);
		Out.BlastColumnMinPx = Num(*R, TEXT("blast_column_min_px"), Out.BlastColumnMinPx);
		if (const TSharedPtr<FJsonObject> U = Obj(*R, TEXT("unseen_streak")))
		{
			Out.UnseenColour = Colour(*U, TEXT("colour"), Out.UnseenColour);
			Out.UnseenAlpha = Num(*U, TEXT("alpha"), Out.UnseenAlpha);
			Out.UnseenWidthCm = Num(*U, TEXT("width_cm"), Out.UnseenWidthCm);
			Out.UnseenLifeS = Num(*U, TEXT("life_s"), Out.UnseenLifeS);
			Out.UnseenMinWidthPx = Num(*U, TEXT("min_width_px"), Out.UnseenMinWidthPx);
		}
		if (const TSharedPtr<FJsonObject> D = Obj(*R, TEXT("distance")))
		{
			Out.MaxReadScale = Num(*D, TEXT("max_scale"), Out.MaxReadScale);
			if (const TSharedPtr<FJsonObject> W = Obj(*D, TEXT("weight")))
			{
				Out.ReadPrimary = Num(*W, TEXT("primary"), Out.ReadPrimary);
				Out.ReadSecondary = Num(*W, TEXT("secondary"), Out.ReadSecondary);
				Out.ReadBlast = Num(*W, TEXT("blast"), Out.ReadBlast);
			}
		}
		if (const TSharedPtr<FJsonObject> H = Obj(*R, TEXT("tracer_halo")))
		{
			Out.TracerHaloWidthX = Num(*H, TEXT("width_x"), Out.TracerHaloWidthX);
			Out.TracerHaloGlow = Num(*H, TEXT("glow"), Out.TracerHaloGlow);
		}
		if (const TSharedPtr<FJsonObject> A = Obj(*R, TEXT("tracer_afterglow")))
		{
			Out.TracerAfterglowLengthX = Num(*A, TEXT("length_x"), Out.TracerAfterglowLengthX);
			Out.TracerAfterglowWidthX = Num(*A, TEXT("width_x"), Out.TracerAfterglowWidthX);
			Out.TracerAfterglowGlow = Num(*A, TEXT("glow"), Out.TracerAfterglowGlow);
			Out.TracerDrainS = Num(*A, TEXT("drain_s"), Out.TracerDrainS);
		}
		if (const TSharedPtr<FJsonObject> K = Obj(*R, TEXT("tracer_mask")))
		{
			Out.TracerMaskLengthM = Num(*K, TEXT("length_m"), Out.TracerMaskLengthM);
			Out.TracerMaskMaxLengthM = Num(*K, TEXT("max_length_m"), Out.TracerMaskMaxLengthM);
			Out.TracerMaskWidthX = Num(*K, TEXT("width_x"), Out.TracerMaskWidthX);
			Out.TracerMaskGlow = Num(*K, TEXT("glow"), Out.TracerMaskGlow);
		}
		Out.MuzzleAfterglowS = Num(*R, TEXT("muzzle_afterglow_s"), Out.MuzzleAfterglowS);
		if (const TSharedPtr<FJsonObject> M = Obj(*R, TEXT("muzzle_haze")))
		{
			Out.HazeLifeS = Num(*M, TEXT("life_s"), Out.HazeLifeS);
			Out.HazeAlpha = Num(*M, TEXT("alpha"), Out.HazeAlpha);
			Out.HazeGrowX = Num(*M, TEXT("grow_x"), Out.HazeGrowX);
		}
		// #1344's keys (the schema bounds them; here a value that is not a finite float keeps the default, alphas and shares are
		// clamped to 0..1 and lives capped at MaxShotFxLifeS, so a bad file can never leave an effect up for good).
		auto Life = [](float S) { return FMath::Clamp(S, 0.f, MaxShotFxLifeS); };
		if (const TSharedPtr<FJsonObject> M = Obj(*R, TEXT("muzzle_puff")))
		{
			Out.MuzzlePuffLifeS = Life(FiniteNum(*M, TEXT("life_s"), Out.MuzzlePuffLifeS));
			Out.MuzzlePuffAlpha = FMath::Clamp(FiniteNum(*M, TEXT("alpha"), Out.MuzzlePuffAlpha), 0.f, 1.f);
			Out.MuzzlePuffGrowX = FMath::Max(1.f, FiniteNum(*M, TEXT("grow_x"), Out.MuzzlePuffGrowX));
		}
		if (const TSharedPtr<FJsonObject> K = Obj(*R, TEXT("impact_kick")))
		{
			Out.ImpactKickLifeS = Life(FiniteNum(*K, TEXT("life_s"), Out.ImpactKickLifeS));
			Out.ImpactKickAlpha = FMath::Clamp(FiniteNum(*K, TEXT("alpha"), Out.ImpactKickAlpha), 0.f, 1.f);
			Out.ImpactKickGrowX = FMath::Max(1.f, FiniteNum(*K, TEXT("grow_x"), Out.ImpactKickGrowX));
		}
		if (const TSharedPtr<FJsonObject> C = Obj(*R, TEXT("cover_chip")))
		{
			Out.ChipLifeS = Life(FiniteNum(*C, TEXT("life_s"), Out.ChipLifeS));
			Out.ChipMinPx = FMath::Max(0.f, FiniteNum(*C, TEXT("min_px"), Out.ChipMinPx));
		}
		if (const TSharedPtr<FJsonObject> N = Obj(*R, TEXT("near_miss")))
		{
			Out.NearMissShare = FMath::Clamp(FiniteNum(*N, TEXT("share"), Out.NearMissShare), 0.f, 1.f);
			Out.NearMissSideM = FMath::Clamp(FiniteNum(*N, TEXT("side_m"), Out.NearMissSideM), 0.f, MaxNearMissSideM);
		}
		if (const TSharedPtr<FJsonObject> L = Obj(*R, TEXT("impact_linger")))
		{
			Out.LingerLifeX = FiniteNum(*L, TEXT("life_x"), Out.LingerLifeX);
			Out.LingerAlpha = Num(*L, TEXT("alpha"), Out.LingerAlpha);
			Out.LingerGrowX = Num(*L, TEXT("grow_x"), Out.LingerGrowX);
		}
		if (const TSharedPtr<FJsonObject> P = Obj(*R, TEXT("pale_dust")))
		{
			Out.PaleDust = Colour(*P, TEXT("colour"), Out.PaleDust);
			Out.PaleDustMix = Num(*P, TEXT("mix"), Out.PaleDustMix);
			Out.ColumnShade = Num(*P, TEXT("column_shade"), Out.ColumnShade);
			Out.BuildingColumnShade = Num(*P, TEXT("building_column_shade"), Out.BuildingColumnShade);
		}
	}
	if (const TSharedPtr<FJsonObject> B = Obj(*Root, TEXT("budget")))
	{
		Out.TracersLive = Int(*B, TEXT("tracers_live"), Out.TracersLive);
		Out.MuzzleFlashesLive = Int(*B, TEXT("muzzle_flashes_live"), Out.MuzzleFlashesLive);
		Out.MuzzleLights = Int(*B, TEXT("muzzle_lights"), Out.MuzzleLights);
		Out.ImpactsPerS = Int(*B, TEXT("impacts_per_s"), Out.ImpactsPerS);
		Out.ImpactsLive = Int(*B, TEXT("impacts_live"), Out.ImpactsLive);
		Out.DecalsLive = Int(*B, TEXT("decals_live"), Out.DecalsLive);
		Out.BlastsLive = Int(*B, TEXT("blasts_live"), Out.BlastsLive);
		Out.SmokeSpritesPerCloud = Int(*B, TEXT("smoke_sprites_per_cloud"), Out.SmokeSpritesPerCloud);
	}
	return true;
}

double ReadyMaterial(UMaterialInterface* Material)
{
	if (!Material || !FApp::CanEverRender()) // -nullrhi (the tests) has no shaders to finish
	{
		return 0.0;
	}
	const double Start = FPlatformTime::Seconds();
	Material->EnsureIsComplete();
	return FPlatformTime::Seconds() - Start;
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
	UE_LOG(LogContention, Error, TEXT("Combat effects: %s: %s; no effects are drawn"), *File, *Error);
	return false;
}

TArray<FString> UnmappedWeapons(const FConfig& Config, const simcore::DataTables& Data)
{
	TArray<FString> Out;
	for (const simcore::WeaponDef& W : Data.weapons)
	{
		const FString Id = UTF8_TO_TCHAR(W.id.c_str());
		if (!Config.Weapons.Contains(Id))
		{
			Out.Add(Id);
		}
	}
	return Out;
}

FStepPairing PairStep(TConstArrayView<simcore::CombatEvent> Events, const TFunction<bool(uint32 Weapon)>& IsMissile)
{
	const int32 N = Events.Num();
	FStepPairing P;
	P.Outcome.Init(EOutcome::NotAShot, N);
	P.End.Init(INDEX_NONE, N);
	P.BlastVictim.Init(false, N);
	// Blast victims first (2): a Hit with an Impact of the same shooter and weapon anywhere in the step.
	for (int32 I = 0; I < N; ++I)
	{
		if (Events[I].type != CombatEventType::Hit)
		{
			continue;
		}
		for (int32 J = 0; J < N; ++J)
		{
			if (Events[J].type == CombatEventType::Impact && Events[J].shooter == Events[I].shooter
				&& Events[J].weapon == Events[I].weapon)
			{
				P.BlastVictim[I] = true;
				break;
			}
		}
	}
	TArray<bool> Claimed;
	Claimed.Init(false, N);
	auto Claim = [&](int32 Shot, int32 From, auto&& Matches) {
		for (int32 J = From; J < N; ++J)
		{
			if (!Claimed[J] && Matches(Events[J], J))
			{
				Claimed[J] = true;
				P.End[Shot] = J;
				return true;
			}
		}
		return false;
	};
	for (int32 I = 0; I < N; ++I)
	{
		const simcore::CombatEvent& S = Events[I];
		if (S.type != CombatEventType::Shot)
		{
			continue;
		}
		if (IsMissile && IsMissile(S.weapon))
		{
			P.Outcome[I] = EOutcome::Missile; // its Hit, CoverHit or MissileLost comes on its impact tick
			continue;
		}
		// Cover: the first unclaimed CoverHit after the Shot (simcore pushes it right after its Shot).
		if (Claim(I, I + 1, [&](const simcore::CombatEvent& E, int32) {
				return E.type == CombatEventType::CoverHit && E.shooter == S.shooter && E.target == S.target;
			}))
		{
			P.Outcome[I] = EOutcome::Cover;
		}
		else if (Claim(I, 0, [&](const simcore::CombatEvent& E, int32) {
					 return E.type == CombatEventType::Impact && !E.indirect && E.shooter == S.shooter && E.weapon == S.weapon;
				 }))
		{
			P.Outcome[I] = EOutcome::DirectHe;
		}
		else if (Claim(I, 0, [&](const simcore::CombatEvent& E, int32 J) {
					 return E.type == CombatEventType::Hit && !P.BlastVictim[J] && E.shooter == S.shooter
						 && E.target == S.target && E.weapon == S.weapon;
				 }))
		{
			P.Outcome[I] = EOutcome::Hit;
		}
		else
		{
			P.Outcome[I] = EOutcome::Miss;
		}
	}
	return P;
}

FRandomStream CosmeticStream(uint32 Step, int32 EventIndex)
{
	return FRandomStream(static_cast<int32>(HashCombine(Step, static_cast<uint32>(EventIndex))));
}

bool DrawsTracer(const FWeaponClass& Class, int32 ShotCounter)
{
	return Class.Tracer.IsSet() && Class.TracerEvery > 0 && ShotCounter % Class.TracerEvery == 0;
}

FVector2f NearMissPoint(FVector2f CoverPoint, FVector2f Shooter, FVector2f Target, float Side)
{
	const FVector2f Line = Target - Shooter;
	const float D = Line.Size();
	const FVector2f U = D > UE_KINDA_SMALL_NUMBER ? Line / D : FVector2f(1.f, 0.f);
	return CoverPoint + FVector2f(-U.Y, U.X) * Side;
}

FVector2f MissEnd(FRandomStream& Random, FVector2f Shooter, FVector2f Target, float ImpactScale, float RangeM,
	const simcore::UnitDef* TargetUnit, const FConfig& Config, TFunctionRef<FVector2f()> CoverPoint, bool* OutNear)
{
	const float ClearM = MissClearM(TargetUnit);
	const FVector2f Past = MissPoint(Random, Shooter, Target, ImpactScale, RangeM, ClearM);
	const float Roll = Random.FRand();
	const float Side = Random.FRandRange(-1.f, 1.f) * Config.NearMissSideM;
	const bool bNear = TargetUnit && ClearM == 0.f && Roll < Config.NearMissShare;
	if (OutNear)
	{
		*OutNear = bNear;
	}
	return bNear ? NearMissPoint(CoverPoint(), Shooter, Target, Side) : Past;
}

int32 BurstShotCounter(int32 Counter, float SinceLastShotS)
{
	return SinceLastShotS < 0.f || SinceLastShotS > BurstResetS ? 0 : Counter;
}

float ArrivalTime(const FWeaponClass& Class, float DistanceM)
{
	return FMath::Max(0.f, FMath::Min(DistanceM / FMath::Max(1.f, Class.SpeedMps), Class.MaxFlightS));
}

float MissileFlightSeconds(uint32 LaunchTick, uint32 ImpactTick, uint32 TicksPerSecond)
{
	return ImpactTick > LaunchTick ? static_cast<float>(ImpactTick - LaunchTick) / static_cast<float>(FMath::Max(1u, TicksPerSecond)) : 0.f;
}

FVector2f MissileVeerPoint(FRandomStream& Random, FVector2f Target)
{
	const float Angle = Random.FRandRange(0.f, 2.f * PI);
	const float Distance = Random.FRandRange(MissileVeerMinM, MissileVeerMaxM);
	return Target + FVector2f(FMath::Cos(Angle), FMath::Sin(Angle)) * Distance;
}

FVector2f MissPoint(FRandomStream& Random, FVector2f Shooter, FVector2f Target, float ImpactScale, float RangeM, float ClearM)
{
	const FVector2f Line = Target - Shooter;
	const float DT = Line.Size();
	const FVector2f U = DT > UE_KINDA_SMALL_NUMBER ? Line / DT : FVector2f(1.f, 0.f);
	const FVector2f V(-U.Y, U.X);
	const float Over = FMath::Max(0.f, ClearM) + Random.FRandRange(2.f, 10.f + 4.f * ImpactScale);
	const float Spread = 0.5f + 2.5f * FMath::Min(RangeM > 0.f ? DT / RangeM : 1.f, 1.f);
	const float Side = Random.FRandRange(-1.f, 1.f) * Spread;
	return Target + U * Over + V * Side;
}

float MissClearM(const simcore::UnitDef* Target)
{
	return Target && Target->unitClass != simcore::UnitClass::Infantry && Target->unitClass != simcore::UnitClass::Engineer
		? VehicleMissClearM
		: 0.f;
}

namespace
{
// The feature a damaged cell was before (destruction.md 4: the damaged states' rows are grid features from kFeatureCount up);
// any other value unchanged, None for a value no class owns or without rules.
simcore::Feature UndamagedFeature(simcore::Feature Value, const simcore::CombatRules* Rules)
{
	using simcore::DestructionClass;
	using simcore::Feature;
	if (static_cast<size_t>(Value) < simcore::kFeatureCount)
	{
		return Value;
	}
	static const TPair<DestructionClass, Feature> Classes[] = {
		{DestructionClass::Vehicle, Feature::Vehicle},
		{DestructionClass::Shed, Feature::Shed},
		{DestructionClass::Pile, Feature::Pile},
		{DestructionClass::Bales, Feature::Bales},
		{DestructionClass::Fence, Feature::Fence},
		{DestructionClass::Hedge, Feature::Hedge},
		{DestructionClass::Wall, Feature::Wall},
	};
	for (const TPair<DestructionClass, Feature>& Class : Classes)
	{
		if (!Rules)
		{
			break;
		}
		for (const simcore::DestructionState& State : Rules->destruction.cls(Class.Key).states)
		{
			if (State.slot >= 0 && simcore::destructionFeature(static_cast<size_t>(State.slot)) == Value)
			{
				return Class.Value;
			}
		}
	}
	return Feature::None;
}
} // namespace

FString SurfaceAt(const simcore::GameplayGrid* Grid, FVector2f Metres, const simcore::CombatRules* Rules)
{
	if (!Grid)
	{
		return TEXT("open");
	}
	const simcore::CellXY C = simcore::cellOf({Metres.X, Metres.Y});
	if (!Grid->inBounds(C.x, C.y))
	{
		return FString();
	}
	using simcore::Feature;
	switch (UndamagedFeature(simcore::featureOfCell(Grid, C), Rules))
	{
	case Feature::Hedge: return TEXT("hedge");
	case Feature::Wall: return TEXT("wall");
	case Feature::Building: return TEXT("building");
	case Feature::Ruin: return TEXT("building"); // a ruined building's cell, on the World's own grid
	case Feature::Hulk:
	case Feature::BurningHulk: return HulkSurface;
	// Map props (#274) have no surface row of their own: the nearest look (taste call, #223 PR).
	case Feature::Vehicle: return HulkSurface;
	case Feature::Shed: return TEXT("building");
	case Feature::Pile: return TEXT("wall");
	case Feature::Bales: return TEXT("field");
	case Feature::Fence: return TEXT("hedge");
	default: break;
	}
	return GroundSurfaceAt(Grid, Metres);
}

FString GroundSurfaceAt(const simcore::GameplayGrid* Grid, FVector2f Metres)
{
	if (!Grid)
	{
		return TEXT("open");
	}
	const simcore::CellXY C = simcore::cellOf({Metres.X, Metres.Y});
	if (!Grid->inBounds(C.x, C.y))
	{
		return FString();
	}
	using simcore::TerrainClass;
	switch (Grid->terrainAt(static_cast<uint32>(C.x), static_cast<uint32>(C.y)))
	{
	case TerrainClass::Road: return TEXT("road");
	case TerrainClass::Track: return TEXT("track");
	case TerrainClass::Field: return TEXT("field");
	case TerrainClass::Forest: return TEXT("forest");
	case TerrainClass::Urban: return TEXT("urban");
	case TerrainClass::Marsh: return TEXT("marsh");
	case TerrainClass::Water: return TEXT("water");
	default: return TEXT("open");
	}
}

EHitLook HitLook(const simcore::WeaponDef& Weapon, const simcore::UnitDef* Target)
{
	const int32 Armour = Target ? Target->armour[simcore::ArmourFront] : 0;
	if (Armour <= 0)
	{
		return EHitLook::Soft;
	}
	return FMath::Max(Weapon.kineticPen, Weapon.hePen) < Armour ? EHitLook::Bounce : EHitLook::Penetration;
}

EHitLook SimHitLook(TConstArrayView<simcore::CombatEvent> Events, int32 HitIndex, EHitLook Fallback)
{
	const int32 A = SimArmourIndex(Events, HitIndex);
	return A == INDEX_NONE ? Fallback : Events[A].type == CombatEventType::Bounce ? EHitLook::Bounce : EHitLook::Penetration;
}

int32 SimArmourIndex(TConstArrayView<simcore::CombatEvent> Events, int32 HitIndex)
{
	if (!Events.IsValidIndex(HitIndex) || Events[HitIndex].type != CombatEventType::Hit)
	{
		return INDEX_NONE;
	}
	const simcore::CombatEvent& H = Events[HitIndex];
	for (int32 J = HitIndex + 1; J < Events.Num(); ++J)
	{
		const simcore::CombatEvent& E = Events[J];
		if (E.shooter != H.shooter || E.target != H.target || E.weapon != H.weapon)
		{
			continue;
		}
		switch (E.type)
		{
		case CombatEventType::Bounce:
		case CombatEventType::Penetration: return J;
		case CombatEventType::Hit: return INDEX_NONE; // the same shooter's next round: this one had no verdict
		default: break;
		}
	}
	return INDEX_NONE;
}

TOptional<FVector> HullContactLocal(const FBox& Hull, simcore::ArmourFacing Facing, int32 Side, const FVector& FromLocal,
	float AimZ)
{
	const FVector Size = Hull.GetSize();
	if (!Hull.IsValid || !(Size.GetMin() > 1.0) || FromLocal.ContainsNaN() || !FMath::IsFinite(AimZ))
	{
		return {};
	}
	int32 Axis = 0;
	double Sign = 1.0;
	switch (Facing)
	{
	case simcore::ArmourFront: break;
	case simcore::ArmourRear: Sign = -1.0; break;
	case simcore::ArmourSide:
		if (Side == 0)
		{
			return {};
		}
		Axis = 1;
		Sign = Side > 0 ? -1.0 : 1.0; // +1: the shooter is on the hull's left, UE local -Y
		break;
	case simcore::ArmourTop: Axis = 2; break;
	default: return {};
	}
	const double Plane = Sign > 0.0 ? Hull.Max[Axis] : Hull.Min[Axis];
	const FVector Centre = Hull.GetCenter();
	const FVector Aim(Centre.X, Centre.Y, FMath::Clamp(static_cast<double>(AimZ), Hull.Min.Z, Hull.Max.Z));
	const double FromOut = (FromLocal[Axis] - Plane) * Sign; // > 0: the muzzle is outside the face
	const double AimOut = (Aim[Axis] - Plane) * Sign;        // < 0: the aim point is inside the box
	if (!(FromOut > 0.0))
	{
		return {};
	}
	FVector P = FMath::Lerp(FromLocal, Aim, FromOut / (FromOut - AimOut));
	P[Axis] = Plane;
	for (int32 A = 0; A < 3; ++A)
	{
		if (A == Axis)
		{
			continue;
		}
		const double Inset = Size[A] * HullFaceInset;
		const double Lo = A == 2 ? Hull.Min.Z + Size.Z * HullFaceLowZ : Hull.Min[A] + Inset;
		P[A] = FMath::Clamp(P[A], Lo, FMath::Max(Lo, Hull.Max[A] - Inset));
	}
	return P;
}

FVector HullFaceNormalLocal(simcore::ArmourFacing Facing, int32 Side)
{
	switch (Facing)
	{
	case simcore::ArmourFront: return FVector(1.0, 0.0, 0.0);
	case simcore::ArmourRear: return FVector(-1.0, 0.0, 0.0);
	case simcore::ArmourSide: return Side == 0 ? FVector::ZeroVector : FVector(0.0, Side > 0 ? -1.0 : 1.0, 0.0); // +1: the left, -Y
	case simcore::ArmourTop: return FVector(0.0, 0.0, 1.0);
	default: return FVector::ZeroVector;
	}
}

bool PlateLossAdmitted(TConstArrayView<simcore::CombatEvent> Events, int32 ArmourIndex)
{
	if (!Events.IsValidIndex(ArmourIndex) || Events[ArmourIndex].type != simcore::CombatEventType::Penetration
		|| !Events[ArmourIndex].contact.hit)
	{
		return false;
	}
	const simcore::CombatEvent& Pen = Events[ArmourIndex];
	for (const simcore::CombatEvent& E : Events)
	{
		if (E.type == simcore::CombatEventType::VehicleDamaged && E.target == Pen.target && E.contact == Pen.contact)
		{
			return true;
		}
	}
	return false;
}

float VentPuffDueS(int32 K, float SmokeS)
{
	return FMath::Max(0.f, SmokeS) * static_cast<float>(FMath::Max(0, K)) / VentSpacing;
}

float BrewUpLevel(float AgeS, const FBrewUp& Look)
{
	if (!(AgeS >= 0.f) || AgeS >= Look.BurnS)
	{
		return 0.f; // NaN too
	}
	const float FadeFrom = Look.BurnS - Look.FadeS;
	return AgeS <= FadeFrom ? 1.f : (Look.BurnS - AgeS) / Look.FadeS;
}

int32 BrewUpDue(float FromS, float ToS, float PerS, float Level)
{
	const float Rate = PerS * Level;
	if (!(Rate > 0.f) || !(ToS > FromS) || !(FromS >= 0.f))
	{
		return 0;
	}
	return FMath::Max(0, FMath::FloorToInt32(ToS * Rate) - FMath::FloorToInt32(FromS * Rate));
}

namespace
{
// 1 at Age 0 dying linearly to 0 at OverS (and after); 0 for no time at all.
float DyingAway(float Age, float OverS) { return OverS > 0.f ? FMath::Clamp(1.f - Age / OverS, 0.f, 1.f) : 0.f; }
// 0 at Age 0 growing linearly to 1 at OverS (and after); 1 at once for no time at all.
float Growing(float Age, float OverS) { return OverS > 0.f ? FMath::Clamp(Age / OverS, 0.f, 1.f) : 1.f; }
}

FWreckLevels WreckLevels(float AgeS, float FireFromS, const FBrewUp& Look)
{
	FWreckLevels Out;
	if (!(AgeS >= 0.f) || !(FireFromS == FireFromS))
	{
		return Out; // NaN too
	}
	const float Spread = Growing(AgeS, Look.GreySpreadS);
	if (FireFromS < 0.f)
	{
		// Never catches: grey smoke that thickens, hangs, then smoulders away.
		Out.Grey = AgeS < Look.GreyHoldS ? Spread : DyingAway(AgeS - Look.GreyHoldS, Look.SmoulderS);
		return Out;
	}
	if (AgeS < FireFromS)
	{
		Out.Grey = Spread; // a knocked-out deck, smoking before it catches
		return Out;
	}
	const float Burnt = AgeS - FireFromS;
	if (Burnt >= Look.BurnS)
	{
		Out.Grey = DyingAway(Burnt - Look.BurnS, Look.SmoulderS);
		return Out;
	}
	Out.Fire = BrewUpLevel(Burnt, Look) * (FireFromS > 0.f ? Growing(Burnt, Look.CatchS) : 1.f);
	Out.Grey = (1.f - Out.Fire) * Spread; // the grey gives way to the fire's black smoke, and comes back as it dies down
	return Out;
}

float WreckEndS(float FireFromS, const FBrewUp& Look)
{
	return (FireFromS >= 0.f ? FireFromS + Look.BurnS : Look.GreyHoldS) + FMath::Max(0.f, Look.SmoulderS);
}

FHulkFire HulkFireAt(const simcore::Hulk& Hulk, int64 Tick, float Alpha, int64 BurnTicks, float DelayS)
{
	const double BurnS = static_cast<double>(BurnTicks) / simcore::kTicksPerSecond;
	const double Delay = FMath::Clamp(static_cast<double>(DelayS), 0.0, BurnS); // Clamp lets NaN through; no caller has one
	// The view draws between the last tick and this one: just after the step that set the stage, its age is Alpha.
	const double StageS = FMath::Max(0.0, static_cast<double>(Tick - static_cast<int64>(Hulk.stageTick)) - 1.0 + Alpha)
		/ simcore::kTicksPerSecond;
	FHulkFire Out;
	Out.BurnS = static_cast<float>(BurnS - Delay);
	Out.AgeS = Hulk.stage == simcore::HulkStage::Burning
		? static_cast<float>(FMath::Min(StageS, BurnS) - Delay)
		: Out.BurnS + static_cast<float>(StageS); // cooled at stageTick: never below BurnS, so never alight
	return Out;
}

bool IsHulkCloud(const simcore::SmokeCloudView& Cloud, const simcore::Hulk& Hulk, int32 CellX, int32 CellY, int64 BurnTicks)
{
	if (Cloud.source != simcore::SmokeSource::Fire || Cloud.centre.x != CellX || Cloud.centre.y != CellY)
	{
		return false;
	}
	const int64 LitAt = static_cast<int64>(Hulk.stageTick) - (Hulk.stage == simcore::HulkStage::Burning ? 0 : BurnTicks);
	return static_cast<int64>(Cloud.startTick) == LitAt + 1;
}

float FastStartAge(float T)
{
	const float Rest = FMath::IsFinite(T) ? 1.f - FMath::Clamp(T, 0.f, 1.f) : 1.f; // Clamp lets NaN through
	return 1.f - Rest * Rest;
}

float LoopAge(float AgeS, float ClipS, float Phase)
{
	const float T = AgeS / ClipS + Phase;
	return ClipS > 0.f && FMath::IsFinite(T) ? FMath::Frac(T) : 0.f;
}

EBlastSize BlastSizeOf(const FString& WeaponId, const FString& ClassName)
{
	if (WeaponId.Contains(TEXT("charge")) || WeaponId.Contains(TEXT("demolition")))
	{
		return EBlastSize::Charge;
	}
	if (ClassName == TEXT("agl") || WeaponId.Contains(TEXT("grenade")))
	{
		return EBlastSize::Grenade;
	}
	if (ClassName == TEXT("howitzer") || ClassName == TEXT("mlrs"))
	{
		return EBlastSize::Heavy;
	}
	if (ClassName == TEXT("tank_gun") || ClassName == TEXT("autocannon") || ClassName == TEXT("rocket"))
	{
		return EBlastSize::TankHe;
	}
	return EBlastSize::Mortar; // mortars, and any HE weapon not named above
}

FSmokeLook BlastDustLook(const FSmokeLook& Dust)
{
	// The lit clip's ridges are several times its mean colour, so at the table's tan they burned to bright edges; and its puffs lie
	// about four deep (ContentionSmoke::ScreenOverlap), so a puff's opacity adds up to far more than the look asks for.
	constexpr float Greyed = 0.7f;
	constexpr float Shade = 0.5f;
	constexpr float Thinned = 0.45f;
	FSmokeLook Out = Dust;
	Out.Colour = FMath::Lerp(Dust.Colour, LingerSmoke, Greyed) * Shade;
	Out.Colour.A = Dust.Colour.A;
	Out.MaxAlpha = Dust.MaxAlpha * Thinned;
	return Out;
}

FBlastWeight BlastWeightOf(EBlastSize Size)
{
	// Fireball, shock ring, debris, lingering smoke. Starting values from reference footage of the size classes (an 81 mm
	// bomb throws a short fireball 2-4 m across and leaves its smoke hanging for half a minute in still air); the final
	// look is Codex's (#819).
	FBlastWeight W;
	switch (Size)
	{
	case EBlastSize::Grenade:
		W.ShockRingM = 5.f;
		W.ShockRingS = 0.15f;
		W.Debris = 8;
		W.DebrisMps = 9.f;
		W.LingerPuffs = 3;
		W.LingerS = 10.f;
		W.LingerM = 4.f;
		W.Jets = 4;
		break;
	case EBlastSize::Mortar:
		W.FireballM = 3.f;
		W.FireballS = 0.35f;
		W.ShockRingM = 14.f;
		W.ShockRingS = 0.2f;
		W.Debris = 18;
		W.DebrisMps = 14.f;
		W.LingerPuffs = 6;
		W.LingerS = 25.f;
		W.LingerM = 9.f;
		W.Jets = 8;
		break;
	case EBlastSize::TankHe:
		W.FireballM = 3.5f;
		W.FireballS = 0.3f;
		W.ShockRingM = 12.f;
		W.ShockRingS = 0.18f;
		W.Debris = 16;
		W.DebrisMps = 15.f;
		W.LingerPuffs = 5;
		W.LingerS = 20.f;
		W.LingerM = 8.f;
		W.Jets = 7;
		break;
	case EBlastSize::Charge:
		W.FireballM = 6.f;
		W.FireballS = 0.6f;
		W.ShockRingM = 16.f;
		W.ShockRingS = 0.22f;
		W.Debris = 30;
		W.DebrisMps = 16.f;
		W.LingerPuffs = 9;
		W.LingerS = 35.f;
		W.LingerM = 12.f;
		W.Jets = 9;
		break;
	case EBlastSize::Heavy:
		W.FireballM = 8.f;
		W.FireballS = 0.6f;
		W.ShockRingM = 30.f;
		W.ShockRingS = 0.3f;
		W.Debris = 30;
		W.DebrisMps = 22.f;
		W.LingerPuffs = 10;
		W.LingerS = 40.f;
		W.LingerM = 16.f;
		W.Jets = 11;
		break;
	}
	return W;
}

float ChunkFlightS(float StartZ, float Vz, float GroundZ)
{
	constexpr float G = 980.f;
	const float Disc = Vz * Vz + 2.f * G * (StartZ - GroundZ);
	return FMath::IsFinite(Disc) && Disc >= 0.f ? FMath::Max(0.f, (Vz + FMath::Sqrt(Disc)) / G) : 0.f;
}

int32 BuildingHitOf(TConstArrayView<simcore::CombatEvent> Events, int32 ImpactIndex)
{
	if (!Events.IsValidIndex(ImpactIndex))
	{
		return INDEX_NONE;
	}
	const simcore::CombatEvent& Impact = Events[ImpactIndex];
	int32 Best = INDEX_NONE;
	float BestM = BuildingHitMatchM;
	for (int32 I = 0; I < Events.Num(); ++I)
	{
		const simcore::CombatEvent& E = Events[I];
		if (E.type != CombatEventType::BuildingHit || E.weapon != Impact.weapon)
		{
			continue;
		}
		const float M = FVector2f::Distance(FVector2f(E.at.x, E.at.y), FVector2f(Impact.at.x, Impact.at.y));
		if (M <= BestM && (Best == INDEX_NONE || M < BestM))
		{
			Best = I;
			BestM = M;
		}
	}
	return Best;
}

float StreakSpacingCm(float AlongCm)
{
	if (!(AlongCm > 0.f))
	{
		return StreakSpacingMinCm;
	}
	return FMath::Max(StreakSpacingMinCm, AlongCm / static_cast<float>(StreakMaxPuffs));
}

int32 StreakIntervals(float AlongCm)
{
	if (!(AlongCm > 0.f))
	{
		return StreakMinIntervals;
	}
	return FMath::Clamp(FMath::CeilToInt(AlongCm / StreakSpacingCm(AlongCm)), StreakMinIntervals, StreakMaxPuffs - 1);
}

float TrailSpacingCm(float AlongCm)
{
	if (!(AlongCm > 0.f))
	{
		return TrailSpacingMinCm;
	}
	return FMath::Max(TrailSpacingMinCm, AlongCm / static_cast<float>(TrailMaxPuffs));
}

int32 TrailPuffCount(float AlongCm)
{
	if (!(AlongCm > 0.f))
	{
		return 1;
	}
	return FMath::Clamp(FMath::CeilToInt(AlongCm / TrailSpacingCm(AlongCm)), 1, TrailMaxPuffs);
}

FTrailPuff TrailPuff(FRandomStream& Random, float SpacingCm, const FVector& WindCmps)
{
	FTrailPuff P;
	P.Width0Cm = TrailWidthCm * Random.FRandRange(0.8f, 1.25f);
	P.Width1Cm = P.Width0Cm * TrailGrowX * Random.FRandRange(0.75f, 1.3f);
	// Long enough to overlap both neighbours when laid (the length is width + extra).
	const float Length = FMath::Max(SpacingCm, 1.f) * TrailOverlapX * Random.FRandRange(1.f, 1.25f);
	P.ExtraCm = FMath::Max(0.f, Length - P.Width0Cm);
	P.LifeS = TrailLingerS * Random.FRandRange(0.8f, 1.2f);
	P.Alpha = Random.FRandRange(0.22f, 0.4f); // two or three overlap: the line is denser than one puff
	P.Shade = Random.FRandRange(0.85f, 1.1f);
	P.YawDeg = Random.FRandRange(-6.f, 6.f);
	// Each puff takes its own share of the breeze: the trail drifts downwind as a whole and shears apart as it ages (0.45-1
	// broke it into separate pieces within 2 s, #1062 r1).
	const FVector Wind(WindCmps.X, WindCmps.Y, 0.f);
	P.Drift = Wind * Random.FRandRange(0.7f, 1.f)
		+ FVector(Random.FRandRange(-10.f, 10.f), Random.FRandRange(-10.f, 10.f), Random.FRandRange(5.f, 25.f));
	return P;
}

float WakeAlpha(float Alpha0, float AgeS, float T, float RealCm, float SizeCm)
{
	if (!(AgeS >= 0.f) || !(T >= 0.f && T <= 1.f) || !(RealCm > 0.f) || !(SizeCm > 0.f) || !(Alpha0 > 0.f))
	{
		return 0.f;
	}
	return Alpha0 * FMath::Min(1.f, AgeS / WakeFadeInS) * (1.f - T) * FMath::Min(1.f, RealCm / SizeCm);
}

float WakeCrossedAgo(float A, float At, float SpanS, float StepS)
{
	const float Ago = (A - At) * SpanS;
	if (!(Ago > 0.f) || !(StepS > 0.f))
	{
		return 0.f; // also NaN
	}
	return FMath::Min(Ago, StepS);
}

bool HasMotor(const FString& ClassName)
{
	return ClassName == TEXT("rocket") || ClassName == TEXT("missile");
}

float ShakeAmplitude(const FBlast& Blast, float DistanceM, float CameraHeightM, const FConfig& Config)
{
	const float Near = FMath::Max(0.f, 1.f - DistanceM / FMath::Max(1.f, Blast.ShakeRadiusM));
	const float F = Config.ShakeFullBelowM;
	const float N = Config.ShakeNoneAboveM;
	float H = 1.f;
	if (CameraHeightM >= N)
	{
		H = 0.f;
	}
	else if (CameraHeightM > F && N > F)
	{
		H = (N - CameraHeightM) / (N - F);
	}
	return Blast.Shake * Near * Near * H;
}

float ReadScale(float CameraDistanceM, float CloseMaxM, float MaxScale)
{
	if (!(CameraDistanceM > 0.f) || !(CloseMaxM > 0.f))
	{
		return 1.f;
	}
	return FMath::Clamp(CameraDistanceM / CloseMaxM, 1.f, FMath::Max(1.f, MaxScale));
}

float ReadSize(float SizeCm, float Scale, float Weight)
{
	return SizeCm * FMath::Lerp(1.f, FMath::Max(1.f, Scale), FMath::Clamp(Weight, 0.f, 1.f));
}

FLinearColor ImpactDust(const FLinearColor& SurfaceColour, const FConfig& Config)
{
	return FMath::Lerp(SurfaceColour, Config.PaleDust, Config.PaleDustMix);
}

FLinearColor ColumnSoil(const FLinearColor& SurfaceColour, bool bBuilding, const FConfig& Config)
{
	return bBuilding ? SurfaceColour * Config.BuildingColumnShade : ImpactDust(SurfaceColour, Config) * Config.ColumnShade;
}

FLinearColor DustKickTint(const FLinearColor& SurfaceColour, float Shade, const FConfig& Config)
{
	const FLinearColor Dust = FMath::Lerp(SurfaceColour, Config.PaleDust, Config.PaleDustMix * DustPaleMixX) * Shade;
	return FLinearColor(FMath::Clamp(Dust.R / DustAtlasMean.R, 0.f, 1.f), FMath::Clamp(Dust.G / DustAtlasMean.G, 0.f, 1.f),
		FMath::Clamp(Dust.B / DustAtlasMean.B, 0.f, 1.f));
}

FDustKick DustKick(FRandomStream& Random, float PuffCm, const FVector& WindCmps)
{
	FDustKick K;
	K.TileCm = FMath::Max(1.f, PuffCm) * DustTileX * Random.FRandRange(0.75f, 1.3f);
	// The clip played in 1.2-1.6 s: it spreads and has thinned out within about a second.
	K.LifeS = DustClipS * Random.FRandRange(0.6f, 0.8f);
	K.FlipX = Random.FRandRange(0.85f, 1.25f) * (Random.FRand() < 0.5f ? -1.f : 1.f);
	const FVector Wind(WindCmps.X, WindCmps.Y, 0.f);
	const FVector Wobble = FVector(Random.FRandRange(-1.f, 1.f), Random.FRandRange(-1.f, 1.f), 0.f) * 0.08f;
	K.Axis = (FVector::UpVector + Wind / DustLeanWindCmps * Random.FRandRange(0.6f, 1.f) + Wobble).GetSafeNormal(
		UE_SMALL_NUMBER, FVector::UpVector);
	K.Drift = Wind * Random.FRandRange(0.35f, 0.6f);
	K.Shade = Random.FRandRange(0.85f, 1.1f);
	return K;
}

namespace
{
TAutoConsoleVariable<int32> CVarFxMgBurst(TEXT("Contention.FxMgBurst"), 1,
	TEXT("1: MG flashes, tracers and report voices use Codex's MG burst (#1075: /Game/Fx/M_FxMgBurst, MS_shot_mg_burst_*); 0: the "
		 "#950 flipbook flash, the old streaks and MS_shot_mg."));
} // namespace

bool MgBurstOn() { return CVarFxMgBurst.GetValueOnAnyThread() != 0; }

int32 MgBurstTake(uint32 MuzzleSeed, int32 Round)
{
	return static_cast<int32>(HashCombine(MuzzleSeed, static_cast<uint32>(Round) * 2654435761u + 1u) % MgBurstTakes);
}

int32 MgBurstCell(int32 Take, bool bFront, float ElapsedS)
{
	if (Take < 0 || Take >= MgBurstTakes || !(ElapsedS >= 0.f) || ElapsedS >= MgBurstExposures * MgBurstExposureS)
	{
		return INDEX_NONE;
	}
	const int32 Exposure = FMath::Min(MgBurstExposures - 1, FMath::FloorToInt32(ElapsedS / MgBurstExposureS));
	return 2 * MgBurstExposures * Take + (bFront ? MgBurstExposures : 0) + Exposure;
}

float MgBurstPick(int32 Cell) { return (static_cast<float>(Cell) + 0.5f) / MgBurstCells; }

bool MgEndOn(float ScreenLength) { return ScreenLength < MgEndOnBelow; }

float MgMaskStreakCm(float LengthCm, float MinCm, float MaxCm, float FlownCm)
{
	return FMath::Max(0.f, FMath::Min(FMath::Min(FMath::Max(LengthCm, MinCm), MaxCm), FlownCm));
}

double MgOverGroundZ(double LineZ, double GroundZ, float ClearFromCm, float ClearToCm, float Along)
{
	const float Clear = FMath::Lerp(FMath::Max(0.f, ClearFromCm), FMath::Max(0.f, ClearToCm), FMath::Clamp(Along, 0.f, 1.f));
	return FMath::Max(LineZ, GroundZ + Clear);
}

int32 PickVictim(TConstArrayView<FLiveKey> Live, const FLiveKey& New)
{
	int32 Best = INDEX_NONE;
	for (int32 I = 0; I < Live.Num(); ++I)
	{
		if (Best == INDEX_NONE || MoreDroppable(Live[I], Live[Best]))
		{
			Best = I;
		}
	}
	if (New.Rung == ERung::Never)
	{
		return Best == INDEX_NONE || Live[Best].Rung == ERung::Never ? SpawnOverCap : Best;
	}
	return Best != INDEX_NONE && MoreDroppable(Live[Best], New) ? Best : INDEX_NONE;
}
} // namespace ContentionVfx
