#include "ContentionAudioComponent.h"

#include "AssetRegistry/AssetRegistryModule.h"
#include "AssetRegistry/IAssetRegistry.h"
#include "Components/AudioComponent.h"
#include "Contention.h"
#include "ContentionBattleView.h"
#include "ContentionCameraPawn.h"
#include "ContentionCoords.h"
#include "ContentionFog.h"
#include "ContentionHudSettings.h"
#include "ContentionSimSubsystem.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundConcurrency.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/world.h"

using namespace ContentionAudio;
using simcore::CombatEvent;
using simcore::CombatEventType;

namespace
{
constexpr float CmPerMetre = ContentionCoords::CmPerMetre;
constexpr float SourceUpCm = 150.f;       // a source point stands this far above the ground (pan only; heights are ignored, 3.1)
constexpr float IncomingSteps = 40.f;     // indirect-fire.md 9: the whistle covers a round's last 40 steps (2 s)
constexpr float VehicleFadeS = 0.5f;      // 8: a vehicle's Kill fades its loops over 0.5 s
constexpr float LoopEaseS = 0.2f;         // 8: pitch, gain and filter eased over 0.2 s
constexpr float SilentDb = -100.f;
constexpr int32 MaxPending = 4096;        // a guard: far more than a frame's worth; the oldest go first
constexpr float DefaultVoiceS = 3.f;      // a voice whose file has no duration is counted this long
const FString AudioRoot(TEXT("/Game/Audio"));

// units.csv class -> audio.json vehicles.by_class key; empty for classes that do not drive on the ground.
const TCHAR* VehicleClassKey(simcore::UnitClass C)
{
	switch (C)
	{
	case simcore::UnitClass::Mbt: return TEXT("mbt");
	case simcore::UnitClass::Ifv: return TEXT("ifv");
	case simcore::UnitClass::Apc: return TEXT("apc");
	case simcore::UnitClass::Truck: return TEXT("truck");
	case simcore::UnitClass::Artillery: return TEXT("artillery");
	case simcore::UnitClass::AirDefence: return TEXT("aa");
	default: return TEXT("");
	}
}

TAutoConsoleVariable<int32> CVarAudio(TEXT("Contention.Audio"), 1,
	TEXT("Combat audio (#353): 1 plays it (default), 0 starts nothing new (scheduling and tallies go on)."));

TAutoConsoleVariable<int32> CVarAudioDryRun(TEXT("Contention.AudioDryRun"), 0,
	TEXT("Combat audio (#353), for measuring the voice budget before the sets have files: 1 counts a one-shot of a set with no ")
	TEXT("files as a voice for 3 s (nothing is heard); 0 (default) plays nothing for it (combat-audio.md T-AUD-12)."));
} // namespace

UContentionAudioComponent::UContentionAudioComponent()
{
	PrimaryComponentTick.bCanEverTick = false; // the battle view drives it
}

bool UContentionAudioComponent::Init(UContentionSimSubsystem* InSubsystem, AContentionBattleView* InView)
{
	Subsystem = InSubsystem;
	BattleView = InView;
	bReady = false;
	if (!Subsystem || !Subsystem->GetSim() || !Subsystem->GetData() || !ContentionAudio::LoadConfig(Config)
		|| !ContentionVfx::LoadConfig(Vfx))
	{
		UE_LOG(LogContention, Warning, TEXT("Combat audio: data/audio.json or data/vfx.json did not load: no sound"));
		return false;
	}
	for (const FString& Problem : CheckConfig(Config, Vfx))
	{
		UE_LOG(LogContention, Warning, TEXT("Combat audio: %s"), *Problem);
	}
	const simcore::DataTables& Data = *Subsystem->GetData();
	WeaponClass.Reset();
	WeaponId.Reset();
	for (const simcore::WeaponDef& W : Data.weapons)
	{
		WeaponId.Add(UTF8_TO_TCHAR(W.id.c_str()));
		WeaponClass.Add(&Vfx.ClassOf(WeaponId.Last()));
	}
	PanOnly = NewObject<USoundAttenuation>(this);
	PanOnly->Attenuation.bAttenuate = false; // distance loss, low-pass and delay are ours (3)
	PanOnly->Attenuation.bSpatialize = true;
	PanOnly->Attenuation.bAttenuateWithLPF = false;
	PanOnly->Attenuation.bEnableListenerFocus = false;
	Concurrency.Reset();
	for (int32 C = 0; C < CategoryCount; ++C)
	{
		const int32 Cap = Config.Budget.Voices[C];
		USoundConcurrency* Group = nullptr;
		if (Cap > 0)
		{
			// The engine-side net under our own budget (11): never more than the group's voices, the quietest stopped.
			Group = NewObject<USoundConcurrency>(this);
			Group->Concurrency.MaxCount = Cap;
			Group->Concurrency.bLimitToOwner = false;
			Group->Concurrency.ResolutionRule = EMaxConcurrentResolutionRule::StopQuietest;
		}
		Concurrency.Add(Group);
	}
	BedShare.Init(0.f, Config.Beds.Num());
	BedTarget.Init(0.f, Config.Beds.Num());
	IndexFiles();
	bReady = true;
	int32 SetsWithFiles = 0;
	for (const TPair<FString, FSetFiles>& F : Files)
	{
		SetsWithFiles += F.Value.bAny ? 1 : 0;
	}
	UE_LOG(LogContention, Display, TEXT("Combat audio: %d of %d sets have files under %s (%d files)"), SetsWithFiles,
		Config.Sets.Num(), *AudioRoot, LoadedSounds.Num());
	return true;
}

void UContentionAudioComponent::IndexFiles()
{
	Files.Reset();
	LoadedSounds.Reset();
	IAssetRegistry& Registry = FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry")).Get();
	FARFilter Filter;
	Filter.PackagePaths.Add(FName(*AudioRoot));
	Filter.bRecursivePaths = true;
	Filter.ClassPaths.Add(USoundBase::StaticClass()->GetClassPathName());
	Filter.bRecursiveClasses = true;
	TArray<FAssetData> Assets;
	Registry.GetAssets(Filter, Assets);
	Assets.Sort([](const FAssetData& A, const FAssetData& B) { return A.PackageName.LexicalLess(B.PackageName); });
	for (const FAssetData& A : Assets)
	{
		// /Game/Audio/<set>/[<layer>/][single|volley/]<file>
		TArray<FString> Parts;
		A.PackagePath.ToString().RightChop(AudioRoot.Len()).ParseIntoArray(Parts, TEXT("/"));
		if (Parts.Num() == 0 || !Config.Sets.Contains(Parts[0]))
		{
			continue;
		}
		USoundBase* Sound = Cast<USoundBase>(A.GetAsset());
		if (!Sound)
		{
			continue;
		}
		const FAudioAssetPlace Place = PlaceAudioAsset(Parts, A.AssetName.ToString());
		if (Place.Kind == EAudioAsset::Skip)
		{
			continue; // a burst MetaSound's wave: it plays inside its MetaSound
		}
		FSetFiles& Set = Files.FindOrAdd(Parts[0]);
		LoadedSounds.Add(Sound);
		Set.bAny = true;
		switch (Place.Kind)
		{
		case EAudioAsset::SetMetaSound:
			Set.MetaSound = Sound;
			break;
		case EAudioAsset::BurstMetaSound:
			Set.Burst.Add(Sound); // in name order: the assets are sorted by package name
			break;
		default:
			Set.Files[Place.Layer][Place.Variant].Add(Sound);
			break;
		}
	}
}

USoundBase* UContentionAudioComponent::PickFile(const FString& Set, int32 Layer, bool bVolley, FRandomStream& Random,
	bool* bOutMetaSound)
{
	FSetFiles* F = Files.Find(Set);
	if (!F || !F->bAny)
	{
		if (Missing.Report(Set))
		{
			UE_LOG(LogContention, Display, TEXT("Combat audio: set %s has no files under %s/%s: it plays nothing"), *Set,
				*AudioRoot, *Set);
		}
		return nullptr;
	}
	if (F->Burst.Num() > 0 && Layer != INDEX_NONE && ContentionVfx::MgBurstOn())
	{
		// #1075: one edit cut to the visual burst per voice, never the last NoRepeat played.
		const int32 Pick = PickVariant(Random, F->Burst.Num(), F->RecentBurst);
		F->RecentBurst.Insert(Pick, 0);
		F->RecentBurst.SetNum(FMath::Min(F->RecentBurst.Num(), Config.NoRepeat));
		if (bOutMetaSound)
		{
			*bOutMetaSound = true;
		}
		return F->Burst[Pick];
	}
	if (F->MetaSound && Layer != INDEX_NONE)
	{
		if (bOutMetaSound)
		{
			*bOutMetaSound = true;
		}
		return F->MetaSound;
	}
	// The layer's folder, the variant asked for first; then any folder of the set.
	TArray<USoundBase*>* Folder = nullptr;
	const int32 L = Layer == INDEX_NONE ? LayerCount : Layer;
	for (const int32 V : {bVolley ? 1 : 0, bVolley ? 0 : 1})
	{
		if (!Folder && F->Files[L][V].Num() > 0)
		{
			Folder = &F->Files[L][V];
		}
	}
	for (int32 Any = 0; !Folder && Any <= LayerCount; ++Any)
	{
		for (int32 V = 0; V < 2 && !Folder; ++V)
		{
			Folder = F->Files[Any][V].Num() > 0 ? &F->Files[Any][V] : nullptr;
		}
	}
	if (!Folder)
	{
		return F->MetaSound; // only a MetaSound and no layer asked: play it anyway
	}
	const int32 Pick = PickVariant(Random, Folder->Num(), F->Recent);
	F->Recent.Insert(Pick, 0);
	F->Recent.SetNum(FMath::Min(F->Recent.Num(), Config.NoRepeat));
	return (*Folder)[Pick];
}

FVector UContentionAudioComponent::Ground(FVector2f Metres, float AboveCm) const
{
	return ContentionCoords::ToWorld(Metres, (BattleView ? BattleView->GroundAt(Metres) : 0.f) + AboveCm);
}

float UContentionAudioComponent::HeardFromFocus(FVector2f Source2) const
{
	return HeardDistance(FVector2f::Distance(Source2, Focus2), CameraHeightM, Config.Prop);
}

void UContentionAudioComponent::UpdateListener()
{
	const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	if (const AContentionCameraPawn* Pawn = PC ? Cast<AContentionCameraPawn>(PC->GetPawn()) : nullptr)
	{
		Focus = Pawn->GetFocus();
		CameraHeightM = FMath::Max(1.f, Pawn->GetHeightMetres());
		ListenerRotation = FRotator(0.f, Pawn->GetViewRotation().Yaw, 0.f);
	}
	else if (PC && PC->PlayerCameraManager)
	{
		const FVector Eye = PC->PlayerCameraManager->GetCameraLocation();
		Focus = FVector(Eye.X, Eye.Y, BattleView ? BattleView->GroundAt(ContentionCoords::ToSim(Eye)) : 0.f);
		CameraHeightM = FMath::Max(1.f, static_cast<float>((Eye.Z - Focus.Z) / CmPerMetre));
		ListenerRotation = FRotator(0.f, PC->PlayerCameraManager->GetCameraRotation().Yaw, 0.f);
	}
	Focus2 = ContentionCoords::ToSim(Focus);
	// combat-audio.md 1: the listener is the focus, not the camera (a listener at the camera makes everything far when
	// zoomed out). Stereo pan follows the camera's yaw.
	if (APlayerController* Mutable = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr)
	{
		Mutable->SetAudioListenerOverride(nullptr, Focus + FVector(0.f, 0.f, SourceUpCm), ListenerRotation);
	}
}

void UContentionAudioComponent::ScheduleAt(const FString& Set, FVector2f Source2, float HeardM, float LevelDb, float StartAt,
	const float* LayersM, uint32 Step, int32 EventIndex, bool bVolleyFiles, bool bPenetration, float MaxM)
{
	if (Set.IsEmpty())
	{
		return;
	}
	const ECategory Cat = Config.CategoryOf(Set);
	FRandomStream R = ContentionVfx::CosmeticStream(Step, EventIndex + 31337);
	const float Variation = R.FRandRange(-Config.VariationGainDb, Config.VariationGainDb);
	const float Base = LevelDb + DistanceDb(HeardM, Config.Prop) + Variation;
	if (!Audible(HeardM, MaxM, Base + MixDb(Config, Cat, CameraHeightM), Config.Prop))
	{
		++NumInaudible;
		return;
	}
	FPending P;
	P.Set = Set;
	P.Category = Cat;
	P.At = Ground(Source2, SourceUpCm);
	P.StartAt = StartAt;
	P.HeardM = HeardM;
	P.BaseDb = Base;
	P.bLayered = LayersM != nullptr;
	if (LayersM)
	{
		P.Gains = LayerGains(HeardM, LayersM, Config.Prop.XfadeFrac);
	}
	P.bVolleyFiles = bVolleyFiles;
	P.bPenetration = bPenetration;
	P.Pitch = 1.f + R.FRandRange(-Config.PitchPct, Config.PitchPct) / 100.f;
	P.Step = Step;
	P.EventIndex = EventIndex;
	P.Seed = HashCombine(Step, static_cast<uint32>(EventIndex) + 977u);
	Schedule(MoveTemp(P));
}

void UContentionAudioComponent::GroundContact(FVector2f AtM, float Gain, float ContactAt, uint32 Seed)
{
	if (!bReady || !(Gain > 0.f))
	{
		return;
	}
	UpdateListener();
	const float Heard = HeardFromFocus(AtM);
	const float StartAt = ContactAt + Delay(Heard, Config.Prop);
	const float GainDb = 20.f * FMath::LogX(10.f, FMath::Min(Gain, 1.f));
	// Seeded like a sim event's sounds (ScheduleAt's file pick and variation), by the contact: no two turrets ring alike.
	if (const FString* Steel = Config.Surfaces.Find(ContentionVfx::HulkSurface))
	{
		ScheduleAt(*Steel, AtM, Heard, Config.ImpactLevelDb + GainDb, StartAt, nullptr, Seed, 0, false, false, Config.ImpactMaxM);
	}
	if (Heard <= Config.Debris.MaxM)
	{
		ScheduleAt(Config.Debris.Set, AtM, Heard, Config.Debris.LevelDb + 2.f * GainDb, StartAt, nullptr, Seed, 1, false, false,
			Config.Debris.MaxM);
	}
}

void UContentionAudioComponent::PresentStep(TConstArrayView<CombatEvent> Events, TConstArrayView<bool> ShooterSeen,
	uint32 Step, float Now)
{
	if (!bReady)
	{
		return;
	}
	UpdateListener(); // distance, delay, layers and gain are fixed when the sound is scheduled (3.4)
	const simcore::World& Sim = *Subsystem->GetSim();
	const simcore::DataTables& Data = *Subsystem->GetData();
	const simcore::GameplayGrid* Grid = Subsystem->GetLiveGrid();
	const simcore::CombatRules* Rules = Data.combat.has_value() ? &*Data.combat : nullptr;
	const uint32 Soldiers = static_cast<uint32>(Sim.soldierCount());
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	const bool bFog = ContentionFog::IsFogOn();
	const float Clip = FMath::Max(0.f, GetDefault<UContentionHudSettings>()->TracerClipMetres);
	const FPropagation& Prop = Config.Prop;
	auto Valid = [&](uint32 S) { return S < Soldiers; };
	auto Pos = [&](uint32 S) {
		const simcore::Vec2 P = Sim.soldierPosition(S);
		return FVector2f(P.x, P.y);
	};
	auto UnitOf = [&](uint32 S) -> const simcore::UnitDef* {
		const uint32 Type = Sim.soldierUnitType(S);
		return Type < Data.units.size() ? &Data.units[Type] : nullptr;
	};
	auto SeenShooter = [&](int32 I) { return !bFog || (ShooterSeen.IsValidIndex(I) && ShooterSeen[I]); };
	auto IsMissileWeapon = [&](uint32 W) { return W < Data.weapons.size() && Sim.weaponMissile(W) != nullptr; };
	// The same pairing as the effects (combat-vfx.md 2): no second one.
	const ContentionVfx::FStepPairing Pair = ContentionVfx::PairStep(Events, IsMissileWeapon);
	TArray<float> EndAt; // per event: when a Shot's round arrives (its end event plays then); Now for the rest
	EndAt.Init(Now, Events.Num());
	TArray<bool> Ended;
	Ended.Init(false, Events.Num());

	for (int32 I = 0; I < Events.Num(); ++I)
	{
		const CombatEvent& E = Events[I];
		if (E.type == CombatEventType::Shot)
		{
			ShotTimes.Add(Now); // every Shot counts for the battle bed, heard or not (9, 11)
		}
		if (Pair.Outcome[I] == ContentionVfx::EOutcome::NotAShot || !Valid(E.shooter) || !Valid(E.target)
			|| E.weapon >= Data.weapons.size())
		{
			continue;
		}
		if (Pair.End[I] != INDEX_NONE)
		{
			Ended[Pair.End[I]] = true;
		}
		const ContentionVfx::FWeaponClass& VClass = *WeaponClass[E.weapon];
		const FWeaponSound* Sound = Config.ClassSound(VClass.Name);
		if (!Sound)
		{
			continue; // a silent class (`none`): nothing at all (2)
		}
		const FVector2f S2 = Pos(E.shooter);
		const FVector2f T2 = Pos(E.target);
		// The round's end point, found exactly as the effects find it (combat-vfx.md 2.2): the same cosmetic stream draws
		// the same miss point.
		FVector2f End2 = T2;
		FString Surface;
		switch (Pair.Outcome[I])
		{
		case ContentionVfx::EOutcome::Cover:
			End2 = Data.combat.has_value() ? ContentionImpacts::CoverImpactPoint(Grid, *Data.combat, S2, T2) : T2;
			Surface = ContentionVfx::SurfaceAt(Grid, End2, Rules);
			Surface = Surface.IsEmpty() ? FString(TEXT("wall")) : Surface;
			break;
		case ContentionVfx::EOutcome::DirectHe:
			End2 = FVector2f(Events[Pair.End[I]].at.x, Events[Pair.End[I]].at.y);
			break;
		case ContentionVfx::EOutcome::Miss:
		{
			FRandomStream R = ContentionVfx::CosmeticStream(Step, I);
			End2 = ContentionVfx::MissEnd(R, S2, T2, VClass.ImpactScale, static_cast<float>(Data.weapons[E.weapon].rangeM),
				UnitOf(E.target), Vfx, [&] { return Data.combat.has_value() ? ContentionImpacts::CoverImpactPoint(Grid, *Data.combat, S2, T2) : T2; });
			Surface = ContentionVfx::SurfaceAt(Grid, End2, Rules);
			break;
		}
		default: break;
		}
		const bool bMissile = Pair.Outcome[I] == ContentionVfx::EOutcome::Missile;
		const float Flight = ContentionVfx::ArrivalTime(VClass, FVector2f::Distance(S2, End2));
		EndAt[I] = Now + Flight;
		if (Pair.End[I] != INDEX_NONE)
		{
			EndAt[Pair.End[I]] = Now + Flight;
		}
		const bool bShown = SeenShooter(I);
		// 4.2: an unseen shooter is heard from the start of the unseen streak, at least unseen_min_m away.
		const FVector2f A = bShown ? S2 : ContentionFog::TracerStart(S2, End2, false, Clip);
		float Heard = HeardFromFocus(A);
		Heard = bShown ? Heard : UnseenDistance(Heard, Prop);
		if (ShotDisturbs(A, End2, Focus2, Config.Birds))
		{
			Birds.Disturb();
		}
		// 4.1 / 5: the report, alone or in a volley.
		if (JoinsVolley(*Sound, Heard, Config.Volley))
		{
			FVolleyEntry& V = VolleyPending.AddDefaulted_GetRef();
			V.Shot.Class = VClass.Name;
			V.Shot.bUnseen = !bShown;
			V.Shot.Source = A;
			V.Shot.Step = Step;
			V.Shot.EventIndex = I;
			V.Shot.T0 = Now;
		}
		else
		{
			ScheduleAt(Sound->Report.Set, A, Heard, Sound->Report.LevelDb, Now + Delay(Heard, Prop), Sound->Report.LayersM, Step,
				I, false, false, Sound->Report.MaxM);
		}
		// 4.4: the crack, from the stretch of path the player may know (the unseen streak for a hidden shooter).
		if (Sound->Crack && !bMissile)
		{
			const float Full = FVector2f::Distance(S2, End2);
			const float Along = FVector2f::Distance(S2, A); // 0 for a shown shooter
			const float Share = Full > 0.f ? FMath::Clamp((Full - Along) / Full, 0.f, 1.f) : 0.f;
			const TOptional<float> T = CrackTime(A, End2, Focus2, Flight * Share, Sound->Crack->RadiusM, Prop);
			if (T.IsSet())
			{
				const FVector2f U = (End2 - A).GetSafeNormal();
				const FVector2f Off = (Focus2 - A) - FVector2f::DotProduct(Focus2 - A, U) * U;
				++NumCracks;
				ScheduleAt(Sound->Crack->Set, Focus2 - Off, Off.Size(), Sound->Report.LevelDb, Now + Flight * (1.f - Share) + *T,
					nullptr, Step, I + 50000);
			}
		}
		// 6: the impact or hit at the end point, when the round arrives plus the end point's delay.
		const float EndHeard = HeardFromFocus(End2);
		const float EndStart = Now + Flight + Delay(EndHeard, Prop);
		switch (Pair.Outcome[I])
		{
		case ContentionVfx::EOutcome::Miss:
		case ContentionVfx::EOutcome::Cover:
			if (const FString* Set = Surface.IsEmpty() ? nullptr : Config.Surfaces.Find(Surface))
			{
				ScheduleAt(*Set, End2, EndHeard, Config.ImpactLevelDb, EndStart, nullptr, Step, I + 100000, false, false,
					Config.ImpactMaxM);
			}
			break;
		case ContentionVfx::EOutcome::Hit:
		{
			const ContentionVfx::EHitLook Look = ContentionVfx::SimHitLook(Events, Pair.End[I],
				ContentionVfx::HitLook(Data.weapons[E.weapon], UnitOf(E.target)));
			const FSound& Hit = Look == ContentionVfx::EHitLook::Bounce ? Config.HitBounce
				: Look == ContentionVfx::EHitLook::Penetration          ? Config.HitPen
																		: Config.HitSoft;
			// A soft hit on a man the player cannot see is not heard (its puff is not drawn either).
			if (Look != ContentionVfx::EHitLook::Soft
				|| ContentionFog::IsShown(Sim, Subsystem->GetFog(), Local, E.target))
			{
				ScheduleAt(Hit.Set, T2, EndHeard, Hit.LevelDb, EndStart, nullptr, Step, I + 100000, false,
					Look == ContentionVfx::EHitLook::Penetration, Hit.MaxM);
			}
			break;
		}
		case ContentionVfx::EOutcome::DirectHe:
			if (const FLayered* Blast = Config.Blasts.Find(WeaponId[E.weapon]))
			{
				ScheduleAt(Blast->Set, End2, EndHeard, Blast->LevelDb, EndStart, Blast->LayersM, Step, I + 100000, false, false,
					Blast->MaxM);
				if (EndHeard <= Config.Debris.MaxM)
				{
					ScheduleAt(Config.Debris.Set, End2, EndHeard, Config.Debris.LevelDb, EndStart + Config.DebrisDelayS, nullptr,
						Step, I + 150000, false, false, Config.Debris.MaxM);
				}
			}
			break;
		default: break; // a missile's strike is heard when the sim resolves it (below)
		}
	}

	for (int32 I = 0; I < Events.Num(); ++I)
	{
		const CombatEvent& E = Events[I];
		switch (E.type)
		{
		case CombatEventType::Impact:
		{
			ImpactTimes.Add(Now);
			const FVector2f At(E.at.x, E.at.y);
			if (ImpactDisturbs(At, Focus2, Config.Birds))
			{
				Birds.Disturb();
			}
			if (Ended[I] || E.weapon >= Data.weapons.size())
			{
				break; // a direct round's blast is played with its Shot
			}
			const float Heard = HeardFromFocus(At);
			const FString& Weapon = WeaponId[E.weapon];
			if (E.shell == simcore::Shell::Smoke)
			{
				if (const FSound* S = Config.Smoke.Find(Weapon)) // no entry: silent (7.2)
				{
					ScheduleAt(S->Set, At, Heard, S->LevelDb, Now + Delay(Heard, Prop), nullptr, Step, I, false, false, S->MaxM);
				}
			}
			else if (const FLayered* Blast = Config.Blasts.Find(Weapon))
			{
				// Indirect blasts at t0 + delay(I), heard whatever the fog (7.1).
				if (PlaysBlast(SeenShooter(I)))
				{
					ScheduleAt(Blast->Set, At, Heard, Blast->LevelDb, Now + Delay(Heard, Prop), Blast->LayersM, Step, I, false,
						false, Blast->MaxM);
					if (Heard <= Config.Debris.MaxM)
					{
						ScheduleAt(Config.Debris.Set, At, Heard, Config.Debris.LevelDb, Now + Delay(Heard, Prop) + Config.DebrisDelayS,
							nullptr, Step, I + 150000, false, false, Config.Debris.MaxM);
					}
				}
			}
			break;
		}
		case CombatEventType::RoundLaunched:
			// 4.3: from an own or spotted tube only.
			if (Valid(E.shooter) && E.weapon < Data.weapons.size() && PlaysLaunch(SeenShooter(I)))
			{
				if (const FWeaponSound* S = Config.ClassSound(WeaponClass[E.weapon]->Name))
				{
					const FVector2f At = Pos(E.shooter);
					const float Heard = HeardFromFocus(At);
					ScheduleAt(S->Report.Set, At, Heard, S->Report.LevelDb, Now + Delay(Heard, Prop), S->Report.LayersM, Step, I,
						false, false, S->Report.MaxM);
				}
			}
			break;
		case CombatEventType::SmokeLaunched:
			if (E.smokeSource == simcore::SmokeSource::Discharger && Valid(E.shooter) && SeenShooter(I))
			{
				if (const FSound* S = Config.Smoke.Find(TEXT("discharger")))
				{
					const FVector2f At = Pos(E.shooter);
					const float Heard = HeardFromFocus(At);
					ScheduleAt(S->Set, At, Heard, S->LevelDb, Now + Delay(Heard, Prop), nullptr, Step, I, false, false, S->MaxM);
				}
			}
			break;
		case CombatEventType::Hit:
		case CombatEventType::CoverHit:
			// A guided missile resolved on this tick (#388): its Shot was the launch, on an earlier step.
			if (!Ended[I] && !Pair.BlastVictim[I] && IsMissileWeapon(E.weapon) && Valid(E.shooter) && Valid(E.target))
			{
				const FVector2f At = Pos(E.target);
				const float Heard = HeardFromFocus(At);
				if (E.type == CombatEventType::CoverHit)
				{
					const FVector2f End2 = Data.combat.has_value()
						? ContentionImpacts::CoverImpactPoint(Grid, *Data.combat, Pos(E.shooter), At) : At;
					const FString Surface = ContentionVfx::SurfaceAt(Grid, End2, Rules);
					if (const FString* Set = Config.Surfaces.Find(Surface.IsEmpty() ? FString(TEXT("wall")) : Surface))
					{
						ScheduleAt(*Set, End2, HeardFromFocus(End2), Config.ImpactLevelDb, Now + Delay(Heard, Prop), nullptr, Step, I,
							false, false, Config.ImpactMaxM);
					}
				}
				else
				{
					const ContentionVfx::EHitLook Look = ContentionVfx::SimHitLook(Events, I,
						ContentionVfx::HitLook(Data.weapons[E.weapon], UnitOf(E.target)));
					const FSound& Hit = Look == ContentionVfx::EHitLook::Bounce ? Config.HitBounce
						: Look == ContentionVfx::EHitLook::Penetration          ? Config.HitPen
																				: Config.HitSoft;
					if (Look != ContentionVfx::EHitLook::Soft || ContentionFog::IsShown(Sim, Subsystem->GetFog(), Local, E.target))
					{
						ScheduleAt(Hit.Set, At, Heard, Hit.LevelDb, Now + Delay(Heard, Prop), nullptr, Step, I, false,
							Look == ContentionVfx::EHitLook::Penetration, Hit.MaxM);
					}
				}
			}
			break;
		default: break; // Kill plays no sound (2); blast victims are covered by the blast
		}
	}
	FlushVolleys(Step);
}

void UContentionAudioComponent::FlushVolleys(uint32 UpToStep)
{
	// 5: a window's voice is made once its last step has been read.
	const int32 W = Config.Volley.WindowSteps;
	TArray<FVolleyShot> Closed;
	for (int32 I = VolleyPending.Num() - 1; I >= 0; --I)
	{
		const int64 LastStep = (VolleyWindow(VolleyPending[I].Shot.Step, Config.Volley) + 1) * W - 1;
		if (LastStep <= static_cast<int64>(UpToStep))
		{
			Closed.Insert(VolleyPending[I].Shot, 0);
			VolleyPending.RemoveAt(I, EAllowShrinking::No);
		}
	}
	if (Closed.Num() == 0)
	{
		return;
	}
	for (const FVolleyVoice& V : GroupVolleys(Closed, Config.Volley))
	{
		const FWeaponSound* Sound = Config.ClassSound(V.Class);
		if (!Sound)
		{
			continue;
		}
		++NumVolleys;
		NumVolleyShots += V.Count;
		float Heard = HeardFromFocus(V.Source);
		Heard = V.bUnseen ? UnseenDistance(Heard, Config.Prop) : Heard;
		ScheduleAt(Sound->Report.Set, V.Source, Heard, Sound->Report.LevelDb + V.BoostDb, V.FirstT0 + Delay(Heard, Config.Prop),
			Sound->Report.LayersM, V.FirstStep, V.FirstEvent, V.bVolleyFiles, false, Sound->Report.MaxM);
	}
}

bool UContentionAudioComponent::CanStart(const FString& Set)
{
	if (CVarAudio.GetValueOnGameThread() == 0)
	{
		return false;
	}
	const FSetFiles* F = Files.Find(Set);
	if (F && F->bAny)
	{
		return true;
	}
	++NumSilent;
	if (Missing.Report(Set))
	{
		UE_LOG(LogContention, Display, TEXT("Combat audio: set %s has no files under %s/%s: it plays nothing"), *Set, *AudioRoot,
			*Set);
	}
	return CVarAudioDryRun.GetValueOnGameThread() != 0;
}

bool UContentionAudioComponent::StartVoice(const FPending& P, float Now)
{
	FRandomStream R(static_cast<int32>(P.Seed));
	bool bMetaSound = false;
	const int32 Layer = P.bLayered ? static_cast<int32>(P.Gains.Strongest()) : INDEX_NONE;
	USoundBase* Sound = PickFile(P.Set, Layer, P.bVolleyFiles, R, &bMetaSound);
	if ((!Sound && CVarAudioDryRun.GetValueOnGameThread() == 0) || CVarAudio.GetValueOnGameThread() == 0)
	{
		return false; // CanStart said no already; kept so StartVoice is safe on its own
	}
	const float Lowpass = LowpassHz(P.HeardM, Config.Prop);
	const float Volume = DbToGain(P.BaseDb + MixDb(Config, P.Category, CameraHeightM));
	// No file (dry run) or no audio device (-nosound): the voice is only counted, for its file's length or DefaultVoiceS.
	UAudioComponent* C = Sound ? UGameplayStatics::SpawnSoundAtLocation(this, Sound, P.At, FRotator::ZeroRotator, Volume, P.Pitch,
									 0.f, PanOnly, Concurrency[static_cast<int32>(BudgetGroup(P.Category))], true)
							   : nullptr;
	if (C && bMetaSound)
	{
		C->SetFloatParameter(TEXT("GainClose"), P.Gains.Of(ELayer::Close));
		C->SetFloatParameter(TEXT("GainMid"), P.Gains.Of(ELayer::Mid));
		C->SetFloatParameter(TEXT("GainFar"), P.Gains.Of(ELayer::Far));
		C->SetFloatParameter(TEXT("GainDistant"), P.Gains.Of(ELayer::Distant));
		C->SetFloatParameter(TEXT("LowpassHz"), Lowpass);
	}
	else if (C)
	{
		C->SetLowPassFilterEnabled(true);
		C->SetLowPassFilterFrequency(Lowpass);
	}
	FVoice V;
	V.Comp = C;
	V.bHasComp = C != nullptr;
	V.Category = P.Category;
	V.BaseDb = P.BaseDb;
	V.Key = {P.BaseDb + MixDb(Config, P.Category, CameraHeightM), P.Step, P.EventIndex,
		P.bForceNeverDrop || NeverDrops(P.Category, P.bPenetration, P.BaseDb + MixDb(Config, P.Category, CameraHeightM), Config.Budget),
		Now};
	const float Duration = Sound ? Sound->GetDuration() : 0.f;
	V.EndAt = Now + (Duration > 0.f && Duration < INDEFINITELY_LOOPING_DURATION ? Duration / FMath::Max(0.1f, P.Pitch) : DefaultVoiceS);
	Voices.Add(V);
	return true;
}

void UContentionAudioComponent::StartDue(float Now)
{
	// Voices that ended (or were stopped by the engine) leave their group.
	Voices.RemoveAll([Now](const FVoice& V) {
		return Now >= V.EndAt || (V.bHasComp && (!V.Comp.IsValid() || !V.Comp->IsPlaying()));
	});
	// The camera-height mix follows the camera live, as a submix would (10).
	for (FVoice& V : Voices)
	{
		V.Key.TotalDb = V.BaseDb + MixDb(Config, V.Category, CameraHeightM);
		if (V.Comp.IsValid())
		{
			V.Comp->SetVolumeMultiplier(DbToGain(V.Key.TotalDb));
		}
	}
	TArray<int32> DueIdx;
	TArray<FVoiceKey> Due;
	for (int32 I = 0; I < Pending.Num(); ++I)
	{
		const FPending& P = Pending[I];
		if (P.StartAt <= Now)
		{
			const float Total = P.BaseDb + MixDb(Config, P.Category, CameraHeightM);
			DueIdx.Add(I);
			Due.Add({Total, P.Step, P.EventIndex, P.bForceNeverDrop || NeverDrops(P.Category, P.bPenetration, Total, Config.Budget), Now});
		}
	}
	if (DueIdx.Num() == 0)
	{
		return;
	}
	const TArray<int32> Go = PickStarts(Due, Config.Budget);
	NumDroppedFrame += Due.Num() - Go.Num();
	for (const int32 G : Go)
	{
		const FPending& P = Pending[DueIdx[G]];
		if (!CanStart(P.Set))
		{
			continue; // nothing would play: never evict a playing voice for it
		}
		const int32 Group = static_cast<int32>(BudgetGroup(P.Category));
		TArray<FVoiceKey> Playing;
		TArray<int32> PlayingIdx;
		for (int32 V = 0; V < Voices.Num(); ++V)
		{
			if (static_cast<int32>(BudgetGroup(Voices[V].Category)) == Group)
			{
				Playing.Add(Voices[V].Key);
				PlayingIdx.Add(V);
			}
		}
		const int32 Cap = Config.Budget.Voices[Group];
		const int32 Pick = PickReplace(Playing, Cap, Due[G], Config.Budget);
		if (Pick == DropNew)
		{
			++NumDroppedFull;
			continue;
		}
		if (Pick >= 0)
		{
			FVoice& Victim = Voices[PlayingIdx[Pick]];
			if (Victim.Comp.IsValid())
			{
				Victim.Comp->Stop();
			}
			Voices.RemoveAt(PlayingIdx[Pick]);
			++NumReplaced;
		}
		if (StartVoice(P, Now))
		{
			++NumStarted;
			++StartedByCategory[static_cast<int32>(P.Category)];
		}
	}
	// Late sound is worse than none: whatever was due and did not start is gone (11).
	for (int32 I = DueIdx.Num() - 1; I >= 0; --I)
	{
		Pending.RemoveAtSwap(DueIdx[I], EAllowShrinking::No);
	}
}

void UContentionAudioComponent::WantLoop(const FString& Key, const FString& Set, ECategory Category, const FVector* At,
	float TargetDb, float Pitch, float Lowpass, float EaseS)
{
	FLoop& L = Loops.FindOrAdd(Key);
	if (L.Set.IsEmpty())
	{
		L.Set = Set;
		L.Category = Category;
		L.Db = TargetDb; // a new loop starts at its level
		L.Pitch = Pitch;
	}
	L.b2D = At == nullptr;
	L.At = At ? *At : FVector::ZeroVector;
	L.TargetDb = TargetDb;
	L.TargetPitch = Pitch;
	L.LowpassHz = Lowpass;
	L.EaseS = EaseS;
	L.bWanted = true;
}

void UContentionAudioComponent::UpdateLoops(float Now, float DeltaSeconds)
{
	const simcore::World& Sim = *Subsystem->GetSim();
	const simcore::DataTables& Data = *Subsystem->GetData();
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	for (TPair<FString, FLoop>& L : Loops)
	{
		L.Value.bWanted = false;
	}
	// 8: engines and tracks of shown, living vehicles (a dead one fades over 0.5 s: it is no longer wanted).
	const uint32 Soldiers = static_cast<uint32>(Sim.soldierCount());
	for (uint32 S = 0; S < Soldiers; ++S)
	{
		const uint32 Type = Sim.soldierUnitType(S);
		if (Type >= Data.units.size() || !Data.units[Type].drives())
		{
			continue;
		}
		const simcore::UnitDef& Unit = Data.units[Type];
		const FString Chassis = ChassisOf(Config, VehicleClassKey(Unit.unitClass), Unit.mobility == simcore::Mobility::Tracked);
		const FChassis* Ch = Config.Chassis.Find(Chassis);
		const bool bAlive = Sim.soldierAlive(S);
		if (!Ch || !PlaysVehicle(ContentionFog::IsShown(Sim, Subsystem->GetFog(), Local, S), bAlive))
		{
			SpeedHistory.Remove(S);
			continue;
		}
		const float Speed = FMath::Abs(static_cast<float>(Sim.soldierSpeed(S)));
		TArray<FSpeedSample>& Hist = SpeedHistory.FindOrAdd(S);
		Hist.Add({Now, Speed});
		float Ago = Hist[0].Speed;
		for (const FSpeedSample& H : Hist)
		{
			if (Now - H.Time >= Config.LoadWindowS)
			{
				Ago = H.Speed;
			}
		}
		Hist.RemoveAll([&](const FSpeedSample& H) { return Now - H.Time > Config.LoadWindowS * 2.f; });
		const simcore::Vec2 P = Sim.soldierPosition(S);
		const FVector2f P2(P.x, P.y);
		const float Heard = HeardFromFocus(P2);
		if (Heard > Ch->MaxM)
		{
			continue;
		}
		const FEngineMix Mix = EngineMix(*Ch, Speed, static_cast<float>(Unit.speedRoadKmh) / 3.6f, Ago, Config.LoadMinDvMps);
		const float Dist = DistanceDb(Heard, Config.Prop) + MixDb(Config, ECategory::Vehicles, CameraHeightM);
		const FVector At = Ground(P2, SourceUpCm);
		const float Lowpass = LowpassHz(Heard, Config.Prop);
		WantLoop(FString::Printf(TEXT("engine %u"), S), Ch->Engine, ECategory::Vehicles, &At, Mix.EngineDb + Dist, Mix.Pitch, Lowpass,
			LoopEaseS);
		if (Mix.TracksDb.IsSet())
		{
			WantLoop(FString::Printf(TEXT("tracks %u"), S), Ch->Tracks, ECategory::Vehicles, &At, *Mix.TracksDb + Dist, 1.f, Lowpass,
				LoopEaseS);
		}
	}
	// 9: ambience, all 2D.
	Birds.Step(DeltaSeconds, Config.Birds);
	WantLoop(TEXT("wind"), Config.Wind.Set, ECategory::Wind, nullptr,
		Config.Wind.LevelDb + MixDb(Config, ECategory::Wind, CameraHeightM), 1.f, Config.Prop.LowpassMaxHz, LoopEaseS);
	WantLoop(TEXT("birds"), Config.Birds.Sound.Set, ECategory::Ambience, nullptr,
		Birds.M > 0.f ? Config.Birds.Sound.LevelDb + 20.f * FMath::LogX(10.f, Birds.M) + MixDb(Config, ECategory::Ambience, CameraHeightM)
					  : SilentDb,
		1.f, Config.Prop.LowpassMaxHz, 0.05f);
	ShotTimes.RemoveAll([&](float T) { return Now - T > Config.BattleBed.WindowS; });
	ImpactTimes.RemoveAll([&](float T) { return Now - T > Config.BattleBed.WindowS; });
	const TOptional<float> Bed = BattleBedDb(ShotTimes.Num(), ImpactTimes.Num(), Config.BattleBed);
	WantLoop(TEXT("battle_bed"), Config.BattleBed.Sound.Set, ECategory::BattleBed, nullptr,
		Bed ? *Bed + MixDb(Config, ECategory::BattleBed, CameraHeightM) : SilentDb, 1.f, Config.Prop.LowpassMaxHz, 0.5f);
	UpdateBeds(Now);
	for (int32 B = 0; B < Config.Beds.Num(); ++B)
	{
		BedShare[B] = FMath::FInterpConstantTo(BedShare[B], BedTarget[B], DeltaSeconds, 1.f / Config.BedXfadeS);
		const TOptional<float> Db = BedDb(Config.Beds[B].Sound.LevelDb, BedShare[B]);
		WantLoop(TEXT("bed ") + Config.Beds[B].Name, Config.Beds[B].Sound.Set, ECategory::Ambience, nullptr,
			Db ? *Db + MixDb(Config, ECategory::Ambience, CameraHeightM) : SilentDb, 1.f, Config.Prop.LowpassMaxHz, 0.05f);
	}

	// Ease every loop toward its target; unwanted ones toward silence (a killed vehicle over 0.5 s), then forget them.
	TArray<FString> Gone;
	for (TPair<FString, FLoop>& Pair : Loops)
	{
		FLoop& L = Pair.Value;
		const float Target = L.bWanted ? L.TargetDb : SilentDb;
		const float Ease = L.bWanted ? L.EaseS : VehicleFadeS;
		// dB move at a constant rate that crosses the audible range (cutoff_db to 0, plus 20 dB) in Ease seconds.
		const float Rate = (20.f - Config.Prop.CutoffDb) / FMath::Max(0.01f, Ease);
		L.Db = FMath::FInterpConstantTo(FMath::Max(L.Db, Config.Prop.CutoffDb - 1.f), Target, DeltaSeconds, Rate);
		L.Pitch = FMath::FInterpTo(L.Pitch, L.TargetPitch, DeltaSeconds, 1.f / FMath::Max(0.01f, Ease));
		if (!L.bWanted && L.Db <= Config.Prop.CutoffDb)
		{
			Gone.Add(Pair.Key);
		}
	}
	for (const FString& K : Gone)
	{
		if (FLoop* L = Loops.Find(K); L && L->Comp.IsValid())
		{
			L->Comp->Stop();
			L->Comp->DestroyComponent(); // spawned without auto-destroy: ours to remove
		}
		Loops.Remove(K);
	}
	// 11: per group, the loudest loops within the group's voices play; the rest are virtual (silent, tracked).
	TArray<FLoop*> ByGroup[CategoryCount];
	for (TPair<FString, FLoop>& Pair : Loops)
	{
		ByGroup[static_cast<int32>(BudgetGroup(Pair.Value.Category))].Add(&Pair.Value);
	}
	int32 LoopsPlaying = 0;
	for (int32 G = 0; G < CategoryCount; ++G)
	{
		TArray<FLoop*>& List = ByGroup[G];
		List.Sort([](const FLoop& A, const FLoop& B) { return A.Db > B.Db; });
		// A group's loops share its voices with its one-shots (vehicles have no one-shots; ambience has none).
		const int32 Cap = Config.Budget.Voices[G];
		for (int32 I = 0; I < List.Num(); ++I)
		{
			FLoop& L = *List[I];
			const bool bPlay = I < Cap && L.Db >= Config.Prop.CutoffDb && CVarAudio.GetValueOnGameThread() != 0;
			if (bPlay && !L.Comp.IsValid())
			{
				FRandomStream R(static_cast<int32>(GetTypeHash(L.Set)));
				if (USoundBase* Sound = PickFile(L.Set, INDEX_NONE, false, R))
				{
					L.Comp = L.b2D ? UGameplayStatics::CreateSound2D(this, Sound, DbToGain(L.Db), L.Pitch, 0.f, nullptr, false, false)
								   : UGameplayStatics::SpawnSoundAtLocation(this, Sound, L.At, FRotator::ZeroRotator, DbToGain(L.Db),
									   L.Pitch, 0.f, PanOnly, nullptr, false);
					if (L.Comp.IsValid())
					{
						L.Comp->SetLowPassFilterEnabled(true);
						L.Comp->Play(); // CreateSound2D does not start it
					}
				}
			}
			if (L.Comp.IsValid())
			{
				if (!bPlay)
				{
					L.Comp->Stop();
					L.Comp->DestroyComponent();
					L.Comp.Reset();
					L.bVirtual = true;
					continue;
				}
				if (!L.Comp->IsPlaying())
				{
					L.Comp->Play(); // a loop file that is not set to loop: start it again
				}
				L.Comp->SetVolumeMultiplier(DbToGain(L.Db));
				L.Comp->SetPitchMultiplier(L.Pitch);
				L.Comp->SetLowPassFilterFrequency(L.LowpassHz);
				if (!L.b2D)
				{
					L.Comp->SetWorldLocation(L.At);
				}
				L.bVirtual = false;
				++LoopsPlaying;
			}
		}
	}
	PeakLoops = FMath::Max(PeakLoops, LoopsPlaying);
}

void UContentionAudioComponent::UpdateBeds(float Now)
{
	if (Now < NextBedSample || Config.Beds.Num() == 0)
	{
		return;
	}
	NextBedSample = Now + Config.BedUpdateS;
	const simcore::GameplayGrid* Grid = Subsystem->GetLiveGrid();
	const simcore::DataTables* Data = Subsystem->GetData();
	const simcore::CombatRules* Rules = Data && Data->combat ? &*Data->combat : nullptr;
	TArray<FString> Surfaces;
	const float Cell = static_cast<float>(simcore::kCellSizeM);
	const float R = Config.BedSampleRadiusM;
	for (float Y = -R; Y <= R; Y += Cell)
	{
		for (float X = -R; X <= R; X += Cell)
		{
			if (X * X + Y * Y <= R * R)
			{
				const FString S = ContentionVfx::SurfaceAt(Grid, Focus2 + FVector2f(X, Y), Rules);
				if (!S.IsEmpty())
				{
					Surfaces.Add(S);
				}
			}
		}
	}
	BedTarget = BedShares(Surfaces, Config);
}

void UContentionAudioComponent::UpdateIncoming(float Now)
{
	// 7.3 (indirect-fire.md 9): an enemy round landing within its supp_radius_m of an own soldier, for its last 40 steps.
	const simcore::World& Sim = *Subsystem->GetSim();
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	const uint32 Soldiers = static_cast<uint32>(Sim.soldierCount());
	for (const simcore::RoundInFlight& Round : Sim.roundsInFlight())
	{
		if (Round.owner == Local || IncomingPlayed.Contains(Round.id) || Round.landTick < Sim.tick()
			|| static_cast<float>(Round.landTick - Sim.tick()) > IncomingSteps || !WeaponClass.IsValidIndex(Round.weapon))
		{
			continue;
		}
		const simcore::HeWeaponRule* Rule = Sim.heRule(Round.weapon);
		const float Radius = Rule ? static_cast<float>(Rule->suppRadiusM) : 0.f;
		const FVector2f I2(Round.impact.x, Round.impact.y);
		bool bNear = false;
		for (uint32 S = 0; S < Soldiers && !bNear; ++S)
		{
			if (Sim.soldierOwner(S) == Local && Sim.soldierAlive(S))
			{
				const simcore::Vec2 P = Sim.soldierPosition(S);
				bNear = FVector2f::Distance(FVector2f(P.x, P.y), I2) <= Radius;
			}
		}
		if (!bNear)
		{
			continue;
		}
		IncomingPlayed.Add(Round.id);
		const FSound* S = Config.Incoming.Find(WeaponClass[Round.weapon]->Name);
		if (!S)
		{
			continue;
		}
		++NumIncoming;
		// Started at once, no distance delay: it is the warning (fun first); never dropped (11).
		const float Heard = HeardFromFocus(I2);
		FPending P;
		P.Set = S->Set;
		P.Category = Config.CategoryOf(S->Set);
		P.At = Ground(I2, SourceUpCm);
		P.StartAt = Now;
		P.HeardM = Heard;
		P.BaseDb = S->LevelDb + DistanceDb(Heard, Config.Prop);
		P.bForceNeverDrop = true;
		P.Step = static_cast<uint32>(Round.landTick);
		P.EventIndex = static_cast<int32>(Round.id);
		P.Seed = HashCombine(Round.id, 4243u);
		Schedule(MoveTemp(P));
	}
}

void UContentionAudioComponent::UpdateClouds(float Now)
{
	// 7.2: a new grenade cloud pops and hisses at its centre when it starts.
	const simcore::World& Sim = *Subsystem->GetSim();
	const FSound* S = Config.Smoke.Find(TEXT("grenade"));
	for (const simcore::SmokeCloudView& C : Sim.smokeClouds())
	{
		if (C.density <= 0 || KnownClouds.Contains(C.id))
		{
			continue;
		}
		KnownClouds.Add(C.id);
		if (C.source != simcore::SmokeSource::Grenade || !S)
		{
			continue;
		}
		const simcore::Vec2 Centre = simcore::GameplayGrid::cellCentre(static_cast<uint32>(FMath::Max(0, C.centre.x)),
			static_cast<uint32>(FMath::Max(0, C.centre.y)));
		const FVector2f At(Centre.x, Centre.y);
		const float Heard = HeardFromFocus(At);
		ScheduleAt(S->Set, At, Heard, S->LevelDb, Now + Delay(Heard, Config.Prop), nullptr, static_cast<uint32>(C.startTick),
			static_cast<int32>(C.id), false, false, S->MaxM);
	}
}

void UContentionAudioComponent::Update(float Now, float DeltaSeconds)
{
	if (!bReady)
	{
		return;
	}
	UpdateListener();
	// Volley windows whose last step has passed with no event of its own (PresentStep sees only steps with events).
	const simcore::World& Sim = *Subsystem->GetSim();
	if (Sim.tick() > 0)
	{
		FlushVolleys(static_cast<uint32>(Sim.tick() - 1));
	}
	UpdateIncoming(Now);
	UpdateClouds(Now);
	if (Pending.Num() > MaxPending)
	{
		Pending.Sort([](const FPending& A, const FPending& B) { return A.StartAt < B.StartAt; });
		NumDroppedFrame += Pending.Num() - MaxPending;
		Pending.RemoveAt(0, Pending.Num() - MaxPending);
	}
	StartDue(Now);
	UpdateLoops(Now, DeltaSeconds);
	int32 ByCat[CategoryCount] = {};
	for (const FVoice& V : Voices)
	{
		++ByCat[static_cast<int32>(V.Category)];
	}
	for (int32 C = 0; C < CategoryCount; ++C)
	{
		PeakByCategory[C] = FMath::Max(PeakByCategory[C], ByCat[C]);
	}
	PeakVoices = FMath::Max(PeakVoices, Voices.Num());
}

FString UContentionAudioComponent::Summary() const
{
	FString PerCat;
	for (int32 C = 0; C < CategoryCount; ++C)
	{
		if (StartedByCategory[C] > 0 || PeakByCategory[C] > 0)
		{
			PerCat += FString::Printf(TEXT(" %s %d/%d"), CategoryName(static_cast<ECategory>(C)), StartedByCategory[C], PeakByCategory[C]);
		}
	}
	return FString::Printf(
		TEXT("Combat audio: %d scheduled (%d volleys of %d Shots, %d cracks, %d incoming), %d started, %d silent (no files, %d "
			 "sets), %d too quiet, %d dropped per frame, %d dropped full, %d replaced; peak %d one-shot voices + %d loops; "
			 "started/peak by category:%s"),
		NumScheduled, NumVolleys, NumVolleyShots, NumCracks, NumIncoming, NumStarted, NumSilent, Missing.Num(), NumInaudible,
		NumDroppedFrame, NumDroppedFull, NumReplaced, PeakVoices, PeakLoops, PerCat.IsEmpty() ? TEXT(" none") : *PerCat);
}
