#include "ContentionAudio.h"

#include "Contention.h"
#include "ContentionVfx.h"
#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace ContentionAudio
{
namespace
{
const TCHAR* const CategoryNames[CategoryCount] = {TEXT("shots"), TEXT("cracks"), TEXT("impacts"), TEXT("blasts"),
	TEXT("launches"), TEXT("incoming"), TEXT("vehicles"), TEXT("ambience"), TEXT("wind"), TEXT("battle_bed")};
const TCHAR* const LayerNames[LayerCount] = {TEXT("close"), TEXT("mid"), TEXT("far"), TEXT("distant")};

bool CategoryFromName(const FString& Name, ECategory& Out)
{
	for (int32 I = 0; I < CategoryCount; ++I)
	{
		if (Name == CategoryNames[I])
		{
			Out = static_cast<ECategory>(I);
			return true;
		}
	}
	return false;
}

float Num(const FJsonObject& O, const TCHAR* Key, float Default)
{
	double V = Default;
	O.TryGetNumberField(Key, V);
	return static_cast<float>(V);
}

int32 Int(const FJsonObject& O, const TCHAR* Key, int32 Default)
{
	int32 V = Default;
	O.TryGetNumberField(Key, V);
	return V;
}

TSharedPtr<FJsonObject> Obj(const FJsonObject& O, const TCHAR* Key)
{
	const TSharedPtr<FJsonObject>* Out = nullptr;
	return O.TryGetObjectField(Key, Out) && Out ? *Out : nullptr;
}

FString Str(const FJsonObject& O, const TCHAR* Key)
{
	FString S;
	O.TryGetStringField(Key, S);
	return S;
}

FSound ParseSound(const FJsonObject& O)
{
	FSound S;
	S.Set = Str(O, TEXT("set"));
	S.LevelDb = Num(O, TEXT("level_db"), 0.f);
	S.MaxM = Num(O, TEXT("max_m"), 0.f);
	return S;
}

bool ParseLayers(const FJsonObject& O, float Out[3])
{
	const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
	if (!O.TryGetArrayField(TEXT("layers_m"), A) || A->Num() != 3)
	{
		return false;
	}
	for (int32 I = 0; I < 3; ++I)
	{
		Out[I] = static_cast<float>((*A)[I]->AsNumber());
	}
	return Out[0] > 0.f && Out[0] < Out[1] && Out[1] < Out[2];
}

bool ParseLayered(const FJsonObject& O, FLayered& Out)
{
	Out.Set = Str(O, TEXT("set"));
	Out.LevelDb = Num(O, TEXT("level_db"), 0.f);
	Out.MaxM = Num(O, TEXT("max_m"), Out.MaxM);
	return !Out.Set.IsEmpty() && ParseLayers(O, Out.LayersM);
}

bool ParseCurve(const FJsonObject& O, const TCHAR* Key, float Out[3])
{
	const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
	if (!O.TryGetArrayField(Key, A) || A->Num() != 3)
	{
		return false;
	}
	for (int32 I = 0; I < 3; ++I)
	{
		Out[I] = static_cast<float>((*A)[I]->AsNumber());
	}
	return true;
}

// Orders voices "a is more droppable than b": quieter, then later (step, then event index). Ties broken this way so
// the same replay sounds the same (11).
bool Quieter(const FVoiceKey& A, const FVoiceKey& B)
{
	if (A.TotalDb != B.TotalDb)
	{
		return A.TotalDb < B.TotalDb;
	}
	if (A.Step != B.Step)
	{
		return A.Step > B.Step;
	}
	return A.EventIndex > B.EventIndex;
}
} // namespace

const TCHAR* CategoryName(ECategory Category)
{
	const int32 I = static_cast<int32>(Category);
	return I >= 0 && I < CategoryCount ? CategoryNames[I] : TEXT("?");
}

ECategory BudgetGroup(ECategory Category)
{
	return Category == ECategory::Wind || Category == ECategory::BattleBed ? ECategory::Ambience : Category;
}

const TCHAR* LayerName(ELayer Layer)
{
	const int32 I = static_cast<int32>(Layer);
	return I >= 0 && I < LayerCount ? LayerNames[I] : TEXT("?");
}

ECategory FConfig::CategoryOf(const FString& Set) const
{
	const FSetInfo* Info = Sets.Find(Set);
	return Info ? Info->Category : ECategory::Shots;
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
	const TSharedPtr<FJsonObject> Prop = Obj(*Root, TEXT("propagation"));
	const TSharedPtr<FJsonObject> Classes = Obj(*Root, TEXT("weapon_classes"));
	const TSharedPtr<FJsonObject> Sets = Obj(*Root, TEXT("sets"));
	const TSharedPtr<FJsonObject> Mix = Obj(*Root, TEXT("mix"));
	if (!Prop || !Classes || !Sets || !Mix)
	{
		OutError = TEXT("propagation, weapon_classes, sets or mix missing");
		return false;
	}
	FPropagation& P = Out.Prop;
	P.SpeedOfSoundMps = FMath::Max(1.f, Num(*Prop, TEXT("speed_of_sound_mps"), P.SpeedOfSoundMps));
	P.CameraHeightFrac = Num(*Prop, TEXT("camera_height_frac"), P.CameraHeightFrac);
	P.MaxDelayS = Num(*Prop, TEXT("max_delay_s"), P.MaxDelayS);
	P.UnseenMinM = Num(*Prop, TEXT("unseen_min_m"), P.UnseenMinM);
	P.RefM = FMath::Max(0.01f, Num(*Prop, TEXT("ref_m"), P.RefM));
	P.Rolloff = Num(*Prop, TEXT("rolloff"), P.Rolloff);
	P.CutoffDb = Num(*Prop, TEXT("cutoff_db"), P.CutoffDb);
	P.XfadeFrac = FMath::Clamp(Num(*Prop, TEXT("xfade_frac"), P.XfadeFrac), 0.f, 1.9f);
	if (const TSharedPtr<FJsonObject> Lp = Obj(*Prop, TEXT("lowpass")))
	{
		P.LowpassFullM = FMath::Max(0.01f, Num(*Lp, TEXT("full_m"), P.LowpassFullM));
		P.LowpassExponent = Num(*Lp, TEXT("exponent"), P.LowpassExponent);
		P.LowpassMinHz = Num(*Lp, TEXT("min_hz"), P.LowpassMinHz);
		P.LowpassMaxHz = Num(*Lp, TEXT("max_hz"), P.LowpassMaxHz);
	}

	for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : Classes->Values)
	{
		if (!Pair.Value.IsValid() || Pair.Value->IsNull())
		{
			Out.SilentClasses.Add(Pair.Key);
			continue;
		}
		const TSharedPtr<FJsonObject>* C = nullptr;
		FWeaponSound W;
		if (!Pair.Value->TryGetObject(C) || !ParseLayered(**C, W.Report))
		{
			OutError = FString::Printf(TEXT("weapon_classes.%s: needs set and three rising layers_m"), *Pair.Key);
			return false;
		}
		(*C)->TryGetBoolField(TEXT("volley"), W.bVolley);
		if (const TSharedPtr<FJsonObject> Crack = Obj(**C, TEXT("crack")))
		{
			W.Crack = FCrack{Str(*Crack, TEXT("set")), Num(*Crack, TEXT("radius_m"), 20.f)};
		}
		Out.Classes.Add(Pair.Key, MoveTemp(W));
	}

	if (const TSharedPtr<FJsonObject> V = Obj(*Root, TEXT("volley")))
	{
		FVolleyRules& R = Out.Volley;
		R.CellM = FMath::Max(1.f, Num(*V, TEXT("cell_m"), R.CellM));
		R.WindowSteps = FMath::Max(1, Int(*V, TEXT("window_steps"), R.WindowSteps));
		R.MinDistanceM = Num(*V, TEXT("min_distance_m"), R.MinDistanceM);
		R.GroupMin = FMath::Max(1, Int(*V, TEXT("group_min"), R.GroupMin));
		R.BoostDbPerDecade = Num(*V, TEXT("boost_db_per_decade"), R.BoostDbPerDecade);
		R.BoostMaxDb = Num(*V, TEXT("boost_max_db"), R.BoostMaxDb);
	}
	if (const TSharedPtr<FJsonObject> S = Obj(*Root, TEXT("surfaces")))
	{
		for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : S->Values)
		{
			Out.Surfaces.Add(Pair.Key, Pair.Value->AsString());
		}
	}
	if (const TSharedPtr<FJsonObject> I = Obj(*Root, TEXT("impacts")))
	{
		Out.ImpactLevelDb = Num(*I, TEXT("level_db"), Out.ImpactLevelDb);
		Out.ImpactMaxM = Num(*I, TEXT("max_m"), Out.ImpactMaxM);
	}
	if (const TSharedPtr<FJsonObject> H = Obj(*Root, TEXT("hits")))
	{
		if (const TSharedPtr<FJsonObject> X = Obj(*H, TEXT("soft"))) { Out.HitSoft = ParseSound(*X); }
		if (const TSharedPtr<FJsonObject> X = Obj(*H, TEXT("armour_bounce"))) { Out.HitBounce = ParseSound(*X); }
		if (const TSharedPtr<FJsonObject> X = Obj(*H, TEXT("armour_pen"))) { Out.HitPen = ParseSound(*X); }
	}
	if (const TSharedPtr<FJsonObject> B = Obj(*Root, TEXT("blasts")))
	{
		for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : B->Values)
		{
			const TSharedPtr<FJsonObject>* X = nullptr;
			FLayered L;
			if (!Pair.Value->TryGetObject(X) || !ParseLayered(**X, L))
			{
				OutError = FString::Printf(TEXT("blasts.%s: needs set and three rising layers_m"), *Pair.Key);
				return false;
			}
			Out.Blasts.Add(Pair.Key, L);
		}
	}
	if (const TSharedPtr<FJsonObject> D = Obj(*Root, TEXT("debris")))
	{
		Out.Debris = ParseSound(*D);
		Out.DebrisDelayS = Num(*D, TEXT("delay_s"), Out.DebrisDelayS);
	}
	for (const TCHAR* Block : {TEXT("smoke"), TEXT("incoming")})
	{
		if (const TSharedPtr<FJsonObject> S = Obj(*Root, Block))
		{
			TMap<FString, FSound>& Into = FCString::Strcmp(Block, TEXT("smoke")) == 0 ? Out.Smoke : Out.Incoming;
			for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : S->Values)
			{
				const TSharedPtr<FJsonObject>* X = nullptr;
				if (Pair.Value->TryGetObject(X))
				{
					Into.Add(Pair.Key, ParseSound(**X));
				}
			}
		}
	}
	if (const TSharedPtr<FJsonObject> Veh = Obj(*Root, TEXT("vehicles")))
	{
		if (const TSharedPtr<FJsonObject> Ch = Obj(*Veh, TEXT("chassis")))
		{
			for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : Ch->Values)
			{
				const TSharedPtr<FJsonObject>* X = nullptr;
				if (!Pair.Value->TryGetObject(X))
				{
					continue;
				}
				FChassis C;
				C.Engine = Str(**X, TEXT("engine"));
				C.Tracks = Str(**X, TEXT("tracks")); // null -> empty
				C.IdleDb = Num(**X, TEXT("idle_db"), C.IdleDb);
				C.FullDb = Num(**X, TEXT("full_db"), C.FullDb);
				C.LoadDb = Num(**X, TEXT("load_db"), C.LoadDb);
				C.IdlePitch = Num(**X, TEXT("idle_pitch"), C.IdlePitch);
				C.FullPitch = Num(**X, TEXT("full_pitch"), C.FullPitch);
				C.TracksDb = Num(**X, TEXT("tracks_db"), C.TracksDb);
				C.TracksFullMps = FMath::Max(0.01f, Num(**X, TEXT("tracks_full_mps"), C.TracksFullMps));
				C.MaxM = Num(**X, TEXT("max_m"), C.MaxM);
				Out.Chassis.Add(Pair.Key, C);
			}
		}
		if (const TSharedPtr<FJsonObject> By = Obj(*Veh, TEXT("by_class")))
		{
			for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : By->Values)
			{
				const TSharedPtr<FJsonObject>* X = nullptr;
				if (Pair.Value->TryGetObject(X))
				{
					Out.ChassisTracked.Add(Pair.Key, Str(**X, TEXT("tracked")));
					Out.ChassisWheeled.Add(Pair.Key, Str(**X, TEXT("wheeled")));
				}
			}
		}
		Out.LoadWindowS = Num(*Veh, TEXT("load_window_s"), Out.LoadWindowS);
		Out.LoadMinDvMps = Num(*Veh, TEXT("load_min_dv_mps"), Out.LoadMinDvMps);
	}
	if (const TSharedPtr<FJsonObject> A = Obj(*Root, TEXT("ambience")))
	{
		if (const TSharedPtr<FJsonObject> W = Obj(*A, TEXT("wind"))) { Out.Wind = ParseSound(*W); }
		if (const TSharedPtr<FJsonObject> B = Obj(*A, TEXT("birds")))
		{
			FBirdRules& R = Out.Birds;
			R.Sound = ParseSound(*B);
			R.ShotRadiusM = Num(*B, TEXT("shot_radius_m"), R.ShotRadiusM);
			R.ImpactRadiusM = Num(*B, TEXT("impact_radius_m"), R.ImpactRadiusM);
			R.FadeOutS = FMath::Max(0.001f, Num(*B, TEXT("fade_out_s"), R.FadeOutS));
			R.HoldS = Num(*B, TEXT("hold_s"), R.HoldS);
			R.RecoverS = FMath::Max(0.001f, Num(*B, TEXT("recover_s"), R.RecoverS));
		}
		if (const TSharedPtr<FJsonObject> B = Obj(*A, TEXT("battle_bed")))
		{
			FBattleBedRules& R = Out.BattleBed;
			R.Sound = ParseSound(*B);
			R.WindowS = FMath::Max(0.01f, Num(*B, TEXT("window_s"), R.WindowS));
			R.FullPerS = FMath::Max(0.01f, Num(*B, TEXT("full_per_s"), R.FullPerS));
			R.ImpactWeight = Num(*B, TEXT("impact_weight"), R.ImpactWeight);
		}
		if (const TSharedPtr<FJsonObject> Beds = Obj(*A, TEXT("beds")))
		{
			for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : Beds->Values)
			{
				const TSharedPtr<FJsonObject>* X = nullptr;
				if (!Pair.Value->TryGetObject(X))
				{
					continue;
				}
				FBed Bed;
				Bed.Name = Pair.Key;
				Bed.Sound = ParseSound(**X);
				(*X)->TryGetStringArrayField(TEXT("surfaces"), Bed.Surfaces);
				Out.Beds.Add(MoveTemp(Bed));
			}
		}
		Out.BedSampleRadiusM = Num(*A, TEXT("sample_radius_m"), Out.BedSampleRadiusM);
		Out.BedUpdateS = FMath::Max(0.05f, Num(*A, TEXT("update_s"), Out.BedUpdateS));
		Out.BedXfadeS = FMath::Max(0.01f, Num(*A, TEXT("xfade_s"), Out.BedXfadeS));
	}

	if (!ParseCurve(*Mix, TEXT("anchors_m"), Out.MixAnchorsM) || !(Out.MixAnchorsM[0] > 0.f)
		|| !(Out.MixAnchorsM[0] < Out.MixAnchorsM[1] && Out.MixAnchorsM[1] < Out.MixAnchorsM[2]))
	{
		OutError = TEXT("mix.anchors_m: three rising heights above 0");
		return false;
	}
	if (const TSharedPtr<FJsonObject> Cats = Obj(*Mix, TEXT("categories")))
	{
		for (int32 I = 0; I < CategoryCount; ++I)
		{
			if (!ParseCurve(*Cats, CategoryNames[I], Out.Mix[I]))
			{
				OutError = FString::Printf(TEXT("mix.categories.%s: three gains"), CategoryNames[I]);
				return false;
			}
		}
	}
	if (const TSharedPtr<FJsonObject> V = Obj(*Root, TEXT("variation")))
	{
		Out.PitchPct = Num(*V, TEXT("pitch_pct"), Out.PitchPct);
		Out.VariationGainDb = Num(*V, TEXT("gain_db"), Out.VariationGainDb);
		Out.NoRepeat = FMath::Max(0, Int(*V, TEXT("no_repeat"), Out.NoRepeat));
	}
	if (const TSharedPtr<FJsonObject> B = Obj(*Root, TEXT("budget")))
	{
		FBudget& R = Out.Budget;
		R.RealVoices = Int(*B, TEXT("real_voices"), R.RealVoices);
		R.StartsPerFrame = FMath::Max(1, Int(*B, TEXT("starts_per_frame"), R.StartsPerFrame));
		R.ReplaceMarginDb = Num(*B, TEXT("replace_margin_db"), R.ReplaceMarginDb);
		R.NeverDropDb = Num(*B, TEXT("never_drop_db"), R.NeverDropDb);
		if (const TSharedPtr<FJsonObject> Voices = Obj(*B, TEXT("voices")))
		{
			for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : Voices->Values)
			{
				ECategory C;
				if (CategoryFromName(Pair.Key, C))
				{
					R.Voices[static_cast<int32>(C)] = FMath::Max(0, static_cast<int32>(Pair.Value->AsNumber()));
				}
			}
		}
	}
	for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : Sets->Values)
	{
		const TSharedPtr<FJsonObject>* X = nullptr;
		FSetInfo Info;
		if (!Pair.Value->TryGetObject(X) || !CategoryFromName(Str(**X, TEXT("category")), Info.Category))
		{
			OutError = FString::Printf(TEXT("sets.%s: needs a known category"), *Pair.Key);
			return false;
		}
		(*X)->TryGetBoolField(TEXT("layered"), Info.bLayered);
		(*X)->TryGetBoolField(TEXT("loop"), Info.bLoop);
		Out.Sets.Add(Pair.Key, Info);
	}
	return true;
}

bool LoadConfig(FConfig& Out)
{
	const FString File = FPaths::Combine(FPaths::ProjectDir(), TEXT("data"), TEXT("audio.json"));
	FString Text;
	FString Error = TEXT("cannot read the file");
	if (FFileHelper::LoadFileToString(Text, *File) && ParseConfig(Text, Out, Error))
	{
		return true;
	}
	UE_LOG(LogContention, Error, TEXT("Combat audio: %s: %s; no sound is played"), *File, *Error);
	return false;
}

TArray<FString> CheckConfig(const FConfig& Audio, const ContentionVfx::FConfig& Vfx)
{
	TArray<FString> Problems;
	TArray<FString> VfxClasses;
	Vfx.Classes.GetKeys(VfxClasses);
	VfxClasses.Sort();
	for (const FString& C : VfxClasses)
	{
		if (!Audio.Classes.Contains(C) && !Audio.SilentClasses.Contains(C))
		{
			Problems.Add(FString::Printf(TEXT("vfx.json class %s has no audio.json weapon_classes entry"), *C));
		}
	}
	auto Need = [&](const FString& Set, const FString& Where) {
		if (!Set.IsEmpty() && !Audio.Sets.Contains(Set))
		{
			Problems.Add(FString::Printf(TEXT("%s names set %s, not in sets"), *Where, *Set));
		}
	};
	for (const TPair<FString, FWeaponSound>& C : Audio.Classes)
	{
		Need(C.Value.Report.Set, TEXT("weapon_classes.") + C.Key);
		if (C.Value.Crack)
		{
			Need(C.Value.Crack->Set, TEXT("weapon_classes.") + C.Key + TEXT(".crack"));
		}
	}
	for (const TPair<FString, FString>& S : Audio.Surfaces)
	{
		Need(S.Value, TEXT("surfaces.") + S.Key);
	}
	Need(Audio.HitSoft.Set, TEXT("hits.soft"));
	Need(Audio.HitBounce.Set, TEXT("hits.armour_bounce"));
	Need(Audio.HitPen.Set, TEXT("hits.armour_pen"));
	for (const TPair<FString, FLayered>& B : Audio.Blasts)
	{
		Need(B.Value.Set, TEXT("blasts.") + B.Key);
	}
	Need(Audio.Debris.Set, TEXT("debris"));
	for (const TPair<FString, FSound>& S : Audio.Smoke)
	{
		Need(S.Value.Set, TEXT("smoke.") + S.Key);
	}
	for (const TPair<FString, FSound>& S : Audio.Incoming)
	{
		Need(S.Value.Set, TEXT("incoming.") + S.Key);
	}
	for (const TPair<FString, FChassis>& C : Audio.Chassis)
	{
		Need(C.Value.Engine, TEXT("vehicles.chassis.") + C.Key);
		Need(C.Value.Tracks, TEXT("vehicles.chassis.") + C.Key + TEXT(".tracks"));
	}
	for (const TMap<FString, FString>* By : {&Audio.ChassisTracked, &Audio.ChassisWheeled})
	{
		for (const TPair<FString, FString>& C : *By)
		{
			if (!Audio.Chassis.Contains(C.Value))
			{
				Problems.Add(FString::Printf(TEXT("vehicles.by_class.%s names chassis %s, not in chassis"), *C.Key, *C.Value));
			}
		}
	}
	Need(Audio.Wind.Set, TEXT("ambience.wind"));
	Need(Audio.Birds.Sound.Set, TEXT("ambience.birds"));
	Need(Audio.BattleBed.Sound.Set, TEXT("ambience.battle_bed"));
	for (const FBed& B : Audio.Beds)
	{
		Need(B.Sound.Set, TEXT("ambience.beds.") + B.Name);
	}
	return Problems;
}

float HeardDistance(float D2, float CameraHeightM, const FPropagation& Prop)
{
	const float H = Prop.CameraHeightFrac * FMath::Max(0.f, CameraHeightM);
	return FMath::Sqrt(D2 * D2 + H * H);
}

float UnseenDistance(float HeardM, const FPropagation& Prop)
{
	return FMath::Max(HeardM, Prop.UnseenMinM);
}

float Delay(float HeardM, const FPropagation& Prop)
{
	return FMath::Clamp(HeardM / Prop.SpeedOfSoundMps, 0.f, Prop.MaxDelayS);
}

float DistanceDb(float HeardM, const FPropagation& Prop)
{
	return -20.f * Prop.Rolloff * FMath::LogX(10.f, FMath::Max(HeardM, Prop.RefM) / Prop.RefM);
}

bool Audible(float HeardM, float MaxM, float TotalDb, const FPropagation& Prop)
{
	return (MaxM <= 0.f || HeardM <= MaxM) && TotalDb >= Prop.CutoffDb;
}

float LowpassHz(float HeardM, const FPropagation& Prop)
{
	const float Ratio = Prop.LowpassFullM / FMath::Max(HeardM, Prop.LowpassFullM);
	return FMath::Clamp(Prop.LowpassMaxHz * FMath::Pow(Ratio, Prop.LowpassExponent), Prop.LowpassMinHz, Prop.LowpassMaxHz);
}

ELayer FLayerGains::Strongest() const
{
	int32 Best = 0;
	for (int32 I = 1; I < LayerCount; ++I)
	{
		if (G[I] > G[Best])
		{
			Best = I;
		}
	}
	return static_cast<ELayer>(Best);
}

FLayerGains LayerGains(float HeardM, const float LayersM[3], float XfadeFrac)
{
	FLayerGains Out;
	const float W = XfadeFrac;
	// Which layer the distance is in, outside the cross-fades: the count of crossovers it has passed.
	for (int32 I = 0; I < 3; ++I)
	{
		const float B = LayersM[I];
		const float Lo = B * (1.f - W / 2.f);
		const float Hi = B * (1.f + W / 2.f);
		if (W > 0.f && HeardM > Lo && HeardM < Hi)
		{
			const float U = (HeardM - Lo) / (B * W);
			Out.G[I] = FMath::Cos(HALF_PI * U);
			Out.G[I + 1] = FMath::Sin(HALF_PI * U);
			return Out;
		}
	}
	int32 Layer = 0;
	for (int32 I = 0; I < 3; ++I)
	{
		Layer += HeardM >= LayersM[I] ? 1 : 0;
	}
	Out.G[Layer] = 1.f;
	return Out;
}

TOptional<float> CrackTime(FVector2f A, FVector2f E, FVector2f F, float FlightS, float RadiusM, const FPropagation& Prop)
{
	const float Dist = FVector2f::Distance(A, E);
	if (Dist <= 0.f || FlightS <= 0.f)
	{
		return {};
	}
	const FVector2f U = (E - A) / Dist;
	const FVector2f AF = F - A;
	const float Sc = FVector2f::DotProduct(AF, U);
	const float Rc = (AF - Sc * U).Size();
	const float V = Dist / FlightS;
	const float M = V / Prop.SpeedOfSoundMps;
	if (M <= 1.f || Rc > RadiusM)
	{
		return {};
	}
	const float Se = Sc - Rc * FMath::Sqrt(M * M - 1.f);
	if (Se < 0.f || Se > Dist)
	{
		return {};
	}
	return Se / V + Rc * M / Prop.SpeedOfSoundMps;
}

int64 VolleyWindow(uint32 Step, const FVolleyRules& Rules)
{
	return static_cast<int64>(Step) / FMath::Max(1, Rules.WindowSteps);
}

FIntPoint VolleyCell(FVector2f Source, const FVolleyRules& Rules)
{
	return FIntPoint(FMath::FloorToInt32(Source.X / Rules.CellM), FMath::FloorToInt32(Source.Y / Rules.CellM));
}

float VolleyBoostDb(int32 Count, const FVolleyRules& Rules)
{
	return Count <= 1 ? 0.f : FMath::Min(Rules.BoostMaxDb, Rules.BoostDbPerDecade * FMath::LogX(10.f, static_cast<float>(Count)));
}

bool JoinsVolley(const FWeaponSound& Class, float HeardM, const FVolleyRules& Rules)
{
	return Class.bVolley && HeardM >= Rules.MinDistanceM;
}

TArray<FVolleyVoice> GroupVolleys(TConstArrayView<FVolleyShot> Shots, const FVolleyRules& Rules)
{
	TArray<FVolleyVoice> Voices;
	TArray<FVector2f> Sum;
	for (const FVolleyShot& S : Shots)
	{
		const int64 Window = VolleyWindow(S.Step, Rules);
		const FIntPoint Cell = VolleyCell(S.Source, Rules);
		int32 Found = Voices.IndexOfByPredicate([&](const FVolleyVoice& V) {
			return V.Window == Window && V.Class == S.Class && V.bUnseen == S.bUnseen && V.Cell == Cell;
		});
		if (Found == INDEX_NONE)
		{
			FVolleyVoice& V = Voices.AddDefaulted_GetRef();
			V.Class = S.Class;
			V.bUnseen = S.bUnseen;
			V.Cell = Cell;
			V.Window = Window;
			V.FirstT0 = S.T0;
			V.FirstStep = S.Step;
			V.FirstEvent = S.EventIndex;
			Sum.Add(FVector2f::ZeroVector);
			Found = Voices.Num() - 1;
		}
		FVolleyVoice& V = Voices[Found];
		if (S.Step < V.FirstStep || (S.Step == V.FirstStep && S.EventIndex < V.FirstEvent))
		{
			V.FirstStep = S.Step;
			V.FirstEvent = S.EventIndex;
			V.FirstT0 = S.T0;
		}
		Sum[Found] += S.Source;
		++V.Count;
	}
	for (int32 I = 0; I < Voices.Num(); ++I)
	{
		FVolleyVoice& V = Voices[I];
		V.Source = Sum[I] / static_cast<float>(V.Count);
		V.BoostDb = VolleyBoostDb(V.Count, Rules);
		V.bVolleyFiles = V.Count >= Rules.GroupMin;
	}
	Voices.Sort([](const FVolleyVoice& A, const FVolleyVoice& B) {
		return A.FirstStep != B.FirstStep ? A.FirstStep < B.FirstStep : A.FirstEvent < B.FirstEvent;
	});
	return Voices;
}

FString ChassisOf(const FConfig& Config, const FString& UnitClass, bool bTracked)
{
	const FString* Name = (bTracked ? Config.ChassisTracked : Config.ChassisWheeled).Find(UnitClass);
	return Name && Config.Chassis.Contains(*Name) ? *Name : FString();
}

FEngineMix EngineMix(const FChassis& Chassis, float SpeedMps, float VMaxMps, float VAgoMps, float LoadMinDvMps)
{
	FEngineMix Out;
	const float V = FMath::Abs(SpeedMps);
	Out.S = VMaxMps > 0.f ? FMath::Clamp(V / VMaxMps, 0.f, 1.f) : 0.f;
	Out.Pitch = Chassis.IdlePitch + (Chassis.FullPitch - Chassis.IdlePitch) * Out.S;
	Out.EngineDb = Chassis.IdleDb + (Chassis.FullDb - Chassis.IdleDb) * Out.S;
	if (V - FMath::Abs(VAgoMps) >= LoadMinDvMps - KINDA_SMALL_NUMBER)
	{
		Out.EngineDb += Chassis.LoadDb;
	}
	if (!Chassis.Tracks.IsEmpty() && V > 0.f)
	{
		Out.TracksDb = Chassis.TracksDb + 20.f * FMath::LogX(10.f, FMath::Min(1.f, V / Chassis.TracksFullMps));
	}
	return Out;
}

bool ShotDisturbs(FVector2f Source, FVector2f End, FVector2f Focus, const FBirdRules& Rules)
{
	return FVector2f::Distance(Source, Focus) <= Rules.ShotRadiusM || FVector2f::Distance(End, Focus) <= Rules.ShotRadiusM;
}

bool ImpactDisturbs(FVector2f At, FVector2f Focus, const FBirdRules& Rules)
{
	return FVector2f::Distance(At, Focus) <= Rules.ImpactRadiusM;
}

void FBirdState::Step(float Dt, const FBirdRules& Rules)
{
	if (Dt <= 0.f)
	{
		return;
	}
	SinceDisturbS = SinceDisturbS >= TNumericLimits<float>::Max() - Dt ? SinceDisturbS : SinceDisturbS + Dt;
	// "while less than hold_s has passed": the frame that ends at or before hold_s still falls.
	M += SinceDisturbS <= Rules.HoldS ? -Dt / Rules.FadeOutS : Dt / Rules.RecoverS;
	M = FMath::Clamp(M, 0.f, 1.f);
}

TOptional<float> BattleBedDb(int32 Shots, int32 Impacts, const FBattleBedRules& Rules)
{
	const float I = (static_cast<float>(Shots) + Rules.ImpactWeight * static_cast<float>(Impacts)) / Rules.WindowS;
	if (I <= 0.f)
	{
		return {};
	}
	return Rules.Sound.LevelDb + 10.f * FMath::LogX(10.f, FMath::Min(1.f, I / Rules.FullPerS));
}

TArray<float> BedShares(TConstArrayView<FString> Surfaces, const FConfig& Config)
{
	TArray<float> Out;
	Out.Init(0.f, Config.Beds.Num());
	if (Surfaces.Num() == 0)
	{
		return Out;
	}
	for (const FString& S : Surfaces)
	{
		for (int32 B = 0; B < Config.Beds.Num(); ++B)
		{
			if (Config.Beds[B].Surfaces.Contains(S))
			{
				Out[B] += 1.f;
				break; // each surface is in at most one bed
			}
		}
	}
	for (float& F : Out)
	{
		F /= static_cast<float>(Surfaces.Num());
	}
	return Out;
}

TOptional<float> BedDb(float LevelDb, float Share)
{
	if (Share <= 0.f)
	{
		return {};
	}
	return LevelDb + 20.f * FMath::LogX(10.f, FMath::Min(1.f, Share));
}

float MixDb(const FConfig& Config, ECategory Category, float CameraHeightM)
{
	const int32 C = static_cast<int32>(Category);
	if (C < 0 || C >= CategoryCount)
	{
		return 0.f;
	}
	const float* G = Config.Mix[C];
	const float* A = Config.MixAnchorsM;
	if (!(CameraHeightM > A[0]))
	{
		return G[0];
	}
	if (CameraHeightM >= A[2])
	{
		return G[2];
	}
	const int32 Lo = CameraHeightM < A[1] ? 0 : 1;
	const float U = (FMath::Loge(CameraHeightM) - FMath::Loge(A[Lo])) / (FMath::Loge(A[Lo + 1]) - FMath::Loge(A[Lo]));
	return G[Lo] + U * (G[Lo + 1] - G[Lo]);
}

int32 PickVariant(FRandomStream& Random, int32 Count, TConstArrayView<int32> Recent)
{
	if (Count <= 0)
	{
		return INDEX_NONE;
	}
	TArray<int32, TInlineAllocator<16>> Allowed;
	for (int32 I = 0; I < Count; ++I)
	{
		if (!Recent.Contains(I))
		{
			Allowed.Add(I);
		}
	}
	if (Allowed.Num() == 0)
	{
		return Random.RandRange(0, Count - 1); // too few files: play what there is
	}
	return Allowed[Random.RandRange(0, Allowed.Num() - 1)];
}

bool NeverDrops(ECategory Category, bool bPenetration, float TotalDb, const FBudget& Budget)
{
	if (Category == ECategory::Incoming)
	{
		return true;
	}
	return (Category == ECategory::Blasts || bPenetration) && TotalDb >= Budget.NeverDropDb;
}

TArray<int32> PickStarts(TConstArrayView<FVoiceKey> Due, const FBudget& Budget)
{
	TArray<int32> Order;
	for (int32 I = 0; I < Due.Num(); ++I)
	{
		Order.Add(I);
	}
	Order.Sort([&](int32 A, int32 B) { return Quieter(Due[B], Due[A]); }); // loudest first
	TArray<int32> Out;
	int32 Others = 0;
	for (int32 I : Order)
	{
		if (Due[I].bNeverDrop)
		{
			Out.Add(I);
		}
		else if (Others < Budget.StartsPerFrame)
		{
			Out.Add(I);
			++Others;
		}
	}
	return Out;
}

int32 PickReplace(TConstArrayView<FVoiceKey> Playing, int32 Cap, const FVoiceKey& New, const FBudget& Budget)
{
	if (Playing.Num() < Cap)
	{
		return StartFree;
	}
	if (Playing.Num() == 0)
	{
		return New.bNeverDrop ? StartFree : DropNew; // a group with no room at all: only never-drop sounds go over it
	}
	// The quietest voice that may be replaced (never-drop voices are not, unless all are: then the oldest of them).
	int32 Quietest = INDEX_NONE;
	int32 Oldest = INDEX_NONE;
	for (int32 I = 0; I < Playing.Num(); ++I)
	{
		if (Playing[I].bNeverDrop)
		{
			if (Oldest == INDEX_NONE || Playing[I].StartedAt < Playing[Oldest].StartedAt)
			{
				Oldest = I;
			}
		}
		else if (Quietest == INDEX_NONE || Quieter(Playing[I], Playing[Quietest]))
		{
			Quietest = I;
		}
	}
	if (New.bNeverDrop)
	{
		return Quietest != INDEX_NONE ? Quietest : Oldest;
	}
	if (Quietest != INDEX_NONE && New.TotalDb >= Playing[Quietest].TotalDb + Budget.ReplaceMarginDb)
	{
		return Quietest;
	}
	return DropNew;
}

bool FMissingSets::Report(const FString& Set)
{
	bool bAlready = false;
	Reported.Add(Set, &bAlready);
	return !bAlready;
}
FString BurstMetaSoundName(const FString& Set, int32 Edit) { return FString::Printf(TEXT("MS_%s_%s_%d"), *Set, BurstFolder, Edit); }

FAudioAssetPlace PlaceAudioAsset(TConstArrayView<FString> Parts, const FString& AssetName)
{
	FAudioAssetPlace Out;
	if (Parts.Num() == 0)
	{
		return Out;
	}
	if (Parts.Num() == 1 && AssetName == TEXT("MS_") + Parts[0])
	{
		Out.Kind = EAudioAsset::SetMetaSound;
		return Out;
	}
	if (Parts.Num() >= 2 && Parts[1] == BurstFolder)
	{
		const FString Prefix = TEXT("MS_") + Parts[0] + TEXT("_") + BurstFolder + TEXT("_");
		Out.Kind = Parts.Num() == 2 && AssetName.StartsWith(Prefix, ESearchCase::CaseSensitive) ? EAudioAsset::BurstMetaSound
																								 : EAudioAsset::Skip;
		return Out;
	}
	Out.Kind = EAudioAsset::File;
	for (int32 I = 1; I < Parts.Num(); ++I)
	{
		for (int32 L = 0; L < LayerCount; ++L)
		{
			Out.Layer = Parts[I] == LayerName(static_cast<ELayer>(L)) ? L : Out.Layer;
		}
		Out.Variant = Parts[I] == TEXT("volley") ? 1 : Out.Variant;
	}
	return Out;
}
} // namespace ContentionAudio
