#include "ContentionFilm.h"

#include "Contention.h"
#include "ContentionArcs.h"
#include "ContentionBattleView.h"
#include "ContentionCameraPawn.h"
#include "ContentionCoords.h"
#include "ContentionSimSubsystem.h"
#include "Dom/JsonObject.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMisc.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UnrealClient.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/world.h"

namespace ContentionFilm
{
namespace
{
constexpr const TCHAR* OutcomeNames[simcore::kVehicleOutcomeCount] = {
	TEXT("no effect"), TEXT("shaken"), TEXT("mobility"), TEXT("firepower"), TEXT("knocked out"), TEXT("brewed up")};

bool ParseNumber(const FString& Text, double& Out)
{
	return !Text.IsEmpty() && LexTryParseString(Out, *Text) && FMath::IsFinite(Out);
}

// A JSON number field, strictly (the reader would also take a string of digits): false when absent or not a number.
bool NumberField(const FJsonObject& O, const TCHAR* Name, double& Out)
{
	const TSharedPtr<FJsonValue>* V = O.Values.Find(Name);
	if (!V || !V->IsValid() || (*V)->Type != EJson::Number)
	{
		return false;
	}
	Out = (*V)->AsNumber();
	return FMath::IsFinite(Out);
}

bool PairField(const FJsonObject& O, const TCHAR* Name, FVector2f& Out)
{
	const TSharedPtr<FJsonValue>* V = O.Values.Find(Name);
	if (!V || !V->IsValid() || (*V)->Type != EJson::Array)
	{
		return false;
	}
	const TArray<TSharedPtr<FJsonValue>>& A = (*V)->AsArray();
	if (A.Num() != 2 || !A[0].IsValid() || !A[1].IsValid() || A[0]->Type != EJson::Number || A[1]->Type != EJson::Number)
	{
		return false;
	}
	const double X = A[0]->AsNumber(), Y = A[1]->AsNumber();
	if (!FMath::IsFinite(X) || !FMath::IsFinite(Y) || FMath::Abs(X) > 1e5 || FMath::Abs(Y) > 1e5)
	{
		return false;
	}
	Out = FVector2f(static_cast<float>(X), static_cast<float>(Y));
	return true;
}

AContentionCameraPawn* FindCam(UWorld& World)
{
	APlayerController* PC = World.GetFirstPlayerController();
	return PC ? Cast<AContentionCameraPawn>(PC->GetPawn()) : nullptr;
}

FVector2f ToF(const simcore::Vec2& P)
{
	return FVector2f(static_cast<float>(P.x), static_cast<float>(P.y));
}
} // namespace

bool ParseSettings(const TCHAR* CommandLine, FSettings& Out, FString& Error)
{
	Out = FSettings();
	Error.Reset();
	if (!FParse::Value(CommandLine, TEXT("ContentionFilm="), Out.Dir) || Out.Dir.IsEmpty())
	{
		Out.Dir.Reset();
		return true; // no film
	}
	FString From, To, Fps;
	FParse::Value(CommandLine, TEXT("ContentionFilmFrom="), From);
	FParse::Value(CommandLine, TEXT("ContentionFilmTo="), To);
	if (!From.IsEmpty() && (!ParseNumber(From, Out.FromSeconds) || Out.FromSeconds < 0.0 || Out.FromSeconds > 36000.0))
	{
		Error = FString::Printf(TEXT("-ContentionFilmFrom=%s: want sim seconds, 0 or more"), *From);
		return false;
	}
	if (!ParseNumber(To, Out.ToSeconds) || Out.ToSeconds <= Out.FromSeconds || Out.ToSeconds > 36000.0)
	{
		Error = FString::Printf(TEXT("-ContentionFilmTo=%s: want sim seconds after -ContentionFilmFrom (%.1f)"), *To, Out.FromSeconds);
		return false;
	}
	if (FParse::Value(CommandLine, TEXT("ContentionFilmFps="), Fps))
	{
		// Digits only (LexTryParseString alone takes a sign or "5abc"), at most two of them.
		bool bDigits = !Fps.IsEmpty() && Fps.Len() <= 2;
		for (int32 I = 0; bDigits && I < Fps.Len(); ++I)
		{
			bDigits = FChar::IsDigit(Fps[I]);
		}
		if (!bDigits || !LexTryParseString(Out.Fps, *Fps) || Out.Fps < 1 || Out.Fps > static_cast<int32>(TicksPerSecond)
			|| TicksPerSecond % static_cast<uint32>(Out.Fps) != 0)
		{
			Error = FString::Printf(TEXT("-ContentionFilmFps=%s: want a frame rate that divides the sim's %u ticks a second (1, 2, 4, 5, 10, 20)"),
				*Fps, TicksPerSecond);
			return false;
		}
	}
	FParse::Value(CommandLine, TEXT("ContentionFilmCamera="), Out.CameraFile);
	Out.bHud = FParse::Param(CommandLine, TEXT("ContentionFilmHud"));
	return true;
}

uint32 TicksPerFrame(int32 Fps)
{
	return Fps >= 1 ? FMath::Max(1u, TicksPerSecond / static_cast<uint32>(Fps)) : TicksPerSecond;
}

uint32 TickAt(double Seconds)
{
	return Seconds <= 0.0 ? 0u : static_cast<uint32>(FMath::CeilToDouble(Seconds * TicksPerSecond - 1e-6));
}

const TCHAR* KindName(EKind Kind)
{
	switch (Kind)
	{
	case EKind::Shot: return TEXT("shots");
	case EKind::Hit: return TEXT("hits");
	case EKind::Kill: return TEXT("kill");
	case EKind::BuildingHit: return TEXT("building hits");
	case EKind::BuildingDamaged: return TEXT("building damaged");
	case EKind::SectionDamaged: return TEXT("wall sections");
	case EKind::FloorLost: return TEXT("floor lost");
	case EKind::BuildingFire: return TEXT("building fire");
	case EKind::Bounce: return TEXT("vehicle hit, bounced");
	case EKind::Penetration: return TEXT("vehicle hit, penetrated");
	case EKind::VehicleDamaged: return TEXT("vehicle damaged");
	case EKind::CrewBailed: return TEXT("crew bailed");
	case EKind::RoundLaunched: return TEXT("rounds fired");
	case EKind::FireImpact: return TEXT("fire mission impact");
	case EKind::Blast: return TEXT("blasts");
	case EKind::Smoke: return TEXT("smoke");
	case EKind::Breached: return TEXT("breach");
	case EKind::WoundedLost: return TEXT("wounded lost");
	case EKind::WoundedTreated: return TEXT("wounded out");
	case EKind::Count: break;
	}
	return TEXT("?");
}

bool IsNotable(EKind Kind)
{
	return Priority(Kind) > 0;
}

int32 Priority(EKind Kind)
{
	switch (Kind)
	{
	case EKind::Breached: return 7;
	case EKind::BuildingDamaged: return 6;
	case EKind::FloorLost: return 6;
	case EKind::VehicleDamaged: return 5;
	case EKind::Penetration: return 4;
	case EKind::FireImpact: return 3;
	case EKind::BuildingFire: return 3;
	case EKind::Kill: return 2;
	case EKind::WoundedLost: return 2;
	case EKind::WoundedTreated: return 2;
	default: return 0;
	}
}

bool IsCounted(EKind Kind)
{
	// tools/unreal/film_sheets.py COUNTED lists these kinds' names (KindName) to tell the counts from the listed events.
	return Kind == EKind::Shot || Kind == EKind::Hit || Kind == EKind::BuildingHit || Kind == EKind::SectionDamaged
		|| Kind == EKind::RoundLaunched || Kind == EKind::Blast;
}

FString EventsLine(TConstArrayView<FFilmEvent> Events, int32 MaxDetail)
{
	// Counted kinds first, in EKind order; then the listed events in the order they were stepped.
	constexpr EKind CountedOrder[] = {EKind::Shot, EKind::Hit, EKind::RoundLaunched, EKind::Blast, EKind::BuildingHit, EKind::SectionDamaged};
	TArray<FString> Parts;
	TArray<FString> Counts;
	for (EKind K : CountedOrder)
	{
		int32 N = 0;
		for (const FFilmEvent& E : Events)
		{
			N += E.Kind == K ? 1 : 0;
		}
		if (N > 0)
		{
			Counts.Add(FString::Printf(TEXT("%s %d"), KindName(K), N));
		}
	}
	if (Counts.Num() > 0)
	{
		Parts.Add(FString::Join(Counts, TEXT(", ")));
	}
	int32 Listed = 0, More = 0;
	for (const FFilmEvent& E : Events)
	{
		if (IsCounted(E.Kind))
		{
			continue;
		}
		if (Listed < MaxDetail)
		{
			Parts.Add(E.Text.IsEmpty() ? FString(KindName(E.Kind)) : FString::Printf(TEXT("%s: %s"), KindName(E.Kind), *E.Text));
			++Listed;
		}
		else
		{
			++More;
		}
	}
	if (More > 0)
	{
		Parts.Add(FString::Printf(TEXT("+%d more"), More));
	}
	return Parts.Num() > 0 ? FString::Join(Parts, TEXT(" | ")) : FString(TEXT("-"));
}

FString Clock(uint32 Tick)
{
	const uint32 Tenths = Tick * 10u / TicksPerSecond; // 20 ticks a second: every tenth is a whole number of ticks apart
	return FString::Printf(TEXT("%u:%02u.%u"), Tenths / 600u, (Tenths / 10u) % 60u, Tenths % 10u);
}

bool ParseCameraScript(const FString& Json, TArray<FCameraKey>& Out, FString& Error)
{
	Out.Reset();
	Error.Reset();
	TSharedPtr<FJsonObject> Root;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Root) || !Root.IsValid())
	{
		Error = TEXT("not a JSON object");
		return false;
	}
	for (const TPair<FString, TSharedPtr<FJsonValue>>& Field : Root->Values)
	{
		if (Field.Key != TEXT("keys") && Field.Key != TEXT("note"))
		{
			Error = FString::Printf(TEXT("unknown field \"%s\" (want keys, note)"), *Field.Key);
			return false;
		}
	}
	const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
	if (!Root->TryGetArrayField(TEXT("keys"), List) || List->Num() == 0)
	{
		Error = TEXT("want a non-empty \"keys\" list");
		return false;
	}
	static const TSet<FString> Allowed = {TEXT("t"), TEXT("at"), TEXT("follow"), TEXT("offset"), TEXT("height"), TEXT("pitch"),
		TEXT("yaw"), TEXT("move"), TEXT("ease_s"), TEXT("note")};
	for (int32 I = 0; I < List->Num(); ++I)
	{
		auto Fail = [&](const FString& Why) {
			Error = FString::Printf(TEXT("keys[%d]: %s"), I, *Why);
			Out.Reset();
			return false;
		};
		const TSharedPtr<FJsonObject>* KeyObject = nullptr;
		if (!(*List)[I].IsValid() || !(*List)[I]->TryGetObject(KeyObject) || !KeyObject || !KeyObject->IsValid())
		{
			return Fail(TEXT("want an object"));
		}
		const FJsonObject& O = **KeyObject;
		for (const TPair<FString, TSharedPtr<FJsonValue>>& Field : O.Values)
		{
			if (!Allowed.Contains(Field.Key))
			{
				return Fail(FString::Printf(TEXT("unknown field \"%s\""), *Field.Key));
			}
		}
		FCameraKey K;
		if (!NumberField(O, TEXT("t"), K.T) || K.T < 0.0 || K.T > 36000.0)
		{
			return Fail(TEXT("\"t\": want sim seconds, 0 or more"));
		}
		if (Out.Num() > 0 && K.T <= Out.Last().T)
		{
			return Fail(TEXT("\"t\": keys go forward in time"));
		}
		const bool bAt = O.Values.Contains(TEXT("at")), bFollow = O.Values.Contains(TEXT("follow"));
		if (bAt == bFollow)
		{
			return Fail(TEXT("want one of \"at\": [x, y] or \"follow\": <force index>"));
		}
		if (bAt)
		{
			if (!PairField(O, TEXT("at"), K.At))
			{
				return Fail(TEXT("\"at\": want [x, y] in sim metres"));
			}
			if (O.Values.Contains(TEXT("offset")))
			{
				return Fail(TEXT("\"offset\" goes with \"follow\""));
			}
		}
		else
		{
			double Squad = 0.0;
			if (!NumberField(O, TEXT("follow"), Squad) || Squad < 0.0 || Squad > 100000.0 || Squad != FMath::RoundToDouble(Squad))
			{
				return Fail(TEXT("\"follow\": want a force index (a whole number, 0 or more)"));
			}
			K.bFollow = true;
			K.Squad = static_cast<int32>(Squad);
			if (O.Values.Contains(TEXT("offset")) && !PairField(O, TEXT("offset"), K.At))
			{
				return Fail(TEXT("\"offset\": want [dx, dy] in sim metres"));
			}
		}
		double Value = 0.0;
		if (O.Values.Contains(TEXT("height")))
		{
			if (!NumberField(O, TEXT("height"), Value) || Value < MinHeightMetres || Value > MaxHeightMetres)
			{
				return Fail(FString::Printf(TEXT("\"height\": want %.0f..%.0f metres"), MinHeightMetres, MaxHeightMetres));
			}
			K.Height = static_cast<float>(Value);
		}
		if (const TSharedPtr<FJsonValue>* P = O.Values.Find(TEXT("pitch")))
		{
			if ((*P)->Type == EJson::String && (*P)->AsString() == TEXT("bands"))
			{
				K.bBandsPitch = true;
			}
			else if (NumberField(O, TEXT("pitch"), Value) && Value >= -89.0 && Value <= -2.0)
			{
				K.bBandsPitch = false;
				K.Pitch = static_cast<float>(Value);
			}
			else
			{
				return Fail(TEXT("\"pitch\": want -89..-2 degrees or \"bands\""));
			}
		}
		if (O.Values.Contains(TEXT("yaw")))
		{
			if (!NumberField(O, TEXT("yaw"), Value) || Value < -360.0 || Value > 360.0)
			{
				return Fail(TEXT("\"yaw\": want -360..360 degrees (-90 looks north)"));
			}
			K.Yaw = static_cast<float>(Value);
		}
		FString Move = TEXT("cut");
		if (O.Values.Contains(TEXT("move")) && (!O.TryGetStringField(TEXT("move"), Move) || (Move != TEXT("cut") && Move != TEXT("ease"))))
		{
			return Fail(TEXT("\"move\": want \"cut\" or \"ease\""));
		}
		if (Move == TEXT("ease"))
		{
			K.EaseSeconds = 2.f;
			if (O.Values.Contains(TEXT("ease_s")))
			{
				if (!NumberField(O, TEXT("ease_s"), Value) || Value < 0.2 || Value > 10.0)
				{
					return Fail(TEXT("\"ease_s\": want 0.2..10 seconds"));
				}
				K.EaseSeconds = static_cast<float>(Value);
			}
		}
		else if (O.Values.Contains(TEXT("ease_s")))
		{
			return Fail(TEXT("\"ease_s\" goes with \"move\": \"ease\""));
		}
		Out.Add(K);
	}
	return true;
}

FString DescribeKey(const FCameraKey& Key)
{
	const FString Where = Key.bFollow ? FString::Printf(TEXT("follow force %d %+.0f %+.0f"), Key.Squad, Key.At.X, Key.At.Y)
									  : FString::Printf(TEXT("at (%.0f, %.0f)"), Key.At.X, Key.At.Y);
	const FString Pitch = Key.bBandsPitch ? FString(TEXT("bands")) : FString::Printf(TEXT("%.0f"), Key.Pitch);
	const FString Move = Key.EaseSeconds > 0.f ? FString::Printf(TEXT("ease %.1f s"), Key.EaseSeconds) : FString(TEXT("cut"));
	return FString::Printf(TEXT("%s h%.0f pitch %s, %s"), *Where, Key.Height, *Pitch, *Move);
}

void FDirector::Offer(const FFilmEvent& E)
{
	if (!IsNotable(E.Kind) || !E.bHasAt)
	{
		return;
	}
	if (!bHasLatest || E.Tick > Latest.Tick || (E.Tick == Latest.Tick && Priority(E.Kind) > Priority(Latest.Kind)))
	{
		Latest = E;
		bHasLatest = true;
	}
}

bool FDirector::Update(uint32 NowTick)
{
	if (!bHasLatest)
	{
		return false;
	}
	const bool bHoldOver = NowTick < ShotSince || NowTick - ShotSince >= HoldTicks;
	const bool bNewer = !bHasShot || Latest.Tick != Shot.Tick || Latest.Seq != Shot.Seq;
	if (bNewer && (!bHasShot || bHoldOver))
	{
		Shot = Latest;
		bHasShot = true;
		ShotSince = NowTick;
		return true;
	}
	return false;
}

int32 NearestToEnemy(TConstArrayView<FSquadAt> Squads, int32 Current)
{
	// Each living squad's distance to its nearest living enemy squad (squared; max with none).
	TArray<float> Near;
	Near.Init(TNumericLimits<float>::Max(), Squads.Num());
	int32 Best = INDEX_NONE;
	for (int32 I = 0; I < Squads.Num(); ++I)
	{
		for (int32 J = 0; J < Squads.Num() && Squads[I].bAlive; ++J)
		{
			if (Squads[J].bAlive && Squads[J].Owner != Squads[I].Owner)
			{
				Near[I] = FMath::Min(Near[I], FVector2f::DistSquared(Squads[I].At, Squads[J].At));
			}
		}
		if (Near[I] < TNumericLimits<float>::Max() && (Best == INDEX_NONE || Near[I] < Near[Best])) // strictly: a tie keeps the lower index
		{
			Best = I;
		}
	}
	if (Best != INDEX_NONE && Squads.IsValidIndex(Current) && Near[Current] < TNumericLimits<float>::Max()
		&& FMath::Sqrt(Near[Current]) <= FMath::Sqrt(Near[Best]) + KeepMetres)
	{
		return Current;
	}
	return Best;
}

float MoveSeconds(FVector2f From, FVector2f To)
{
	return FVector2f::Distance(From, To) > CutMetres ? 0.f : EaseSeconds;
}

TUniquePtr<FRecorder> FRecorder::FromCommandLine(UContentionSimSubsystem& Subsystem)
{
	FSettings Settings;
	FString Error;
	if (!ParseSettings(FCommandLine::Get(), Settings, Error) || Settings.Dir.IsEmpty())
	{
		if (!Error.IsEmpty())
		{
			UE_LOG(LogContention, Error, TEXT("Film: %s"), *Error);
			FPlatformMisc::RequestExitWithStatus(false, 3, TEXT("ContentionFilm"));
		}
		return nullptr;
	}
	TUniquePtr<FRecorder> R(new FRecorder());
	if (!Settings.CameraFile.IsEmpty())
	{
		FString Json;
		if (!FFileHelper::LoadFileToString(Json, *Settings.CameraFile) || !ParseCameraScript(Json, R->Keys, Error))
		{
			UE_LOG(LogContention, Error, TEXT("Film: camera script %s: %s"), *Settings.CameraFile,
				Error.IsEmpty() ? TEXT("cannot read it") : *Error);
			FPlatformMisc::RequestExitWithStatus(false, 3, TEXT("ContentionFilm"));
			return nullptr;
		}
	}
	IFileManager::Get().MakeDirectory(*Settings.Dir, true);
	// Readable while the game writes it (a long film can be followed as it runs).
	R->Text.Reset(IFileManager::Get().CreateFileWriter(*FPaths::Combine(Settings.Dir, TEXT("film.txt")), FILEWRITE_AllowRead));
	if (!R->Text)
	{
		UE_LOG(LogContention, Error, TEXT("Film: cannot write %s/film.txt"), *Settings.Dir);
		FPlatformMisc::RequestExitWithStatus(false, 3, TEXT("ContentionFilm"));
		return nullptr;
	}
	R->Settings = Settings;
	R->FromTick = TickAt(Settings.FromSeconds);
	R->ToTick = TickAt(Settings.ToSeconds);
	R->Step = TicksPerFrame(Settings.Fps);
	R->NextFrameTick = R->FromTick;
	R->Mode = R->Keys.Num() > 0 ? TEXT("script: before its first key") : TEXT("auto: not started");
	// The run as the command line names it, so a film.txt says what it is a film of.
	auto Switch = [](const TCHAR* Name, const TCHAR* Default) {
		FString V;
		return FParse::Value(FCommandLine::Get(), Name, V, false) ? V : FString(Default); // false: keep a comma (-ContentionAI=0,1)
	};
	const FString Ai = FParse::Param(FCommandLine::Get(), TEXT("ContentionNoAI")) ? FString(TEXT("none")) : Switch(TEXT("ContentionAI="), TEXT("default"));
	R->WriteLine(FString::Printf(TEXT("# Contention film (#1321): map %s, scenario %s, seed %s, AI %s, %d fps (every %u ticks), from %s (tick %u) to %s (tick %u), camera %s%s"),
		*Switch(TEXT("ContentionMap="), TEXT("greybox_01")), *Switch(TEXT("ContentionScenario="), TEXT("demo")),
		*Switch(TEXT("ContentionSeed="), TEXT("1")), *Ai, Settings.Fps, R->Step, *Clock(R->FromTick), R->FromTick, *Clock(R->ToTick), R->ToTick,
		Settings.CameraFile.IsEmpty() ? TEXT("auto-director") : *Settings.CameraFile, Settings.bHud ? TEXT(", HUD in the frames") : TEXT("")));
	for (int32 I = 0; I < R->Keys.Num(); ++I)
	{
		R->WriteLine(FString::Printf(TEXT("# key %d at %s: %s"), I, *Clock(TickAt(R->Keys[I].T)), *DescribeKey(R->Keys[I])));
	}
	R->WriteLine(TEXT("# frame\ttick\ttime\tcamera\tevents since the frame before"));
	Subsystem.EnableFilmTap();
	UE_LOG(LogContention, Display, TEXT("Film: %d fps from tick %u to %u into %s (%s)"), Settings.Fps, R->FromTick, R->ToTick,
		*Settings.Dir, Settings.CameraFile.IsEmpty() ? TEXT("auto-director") : *Settings.CameraFile);
	return R;
}

FRecorder::~FRecorder()
{
	if (Text && !bDone)
	{
		WriteLine(FString::Printf(TEXT("# stopped before the end: %d frames"), Frames));
	}
}

void FRecorder::WriteLine(const FString& Line)
{
	if (Text)
	{
		const FTCHARToUTF8 Utf8(*(Line + TEXT("\n")));
		Text->Serialize(const_cast<ANSICHAR*>(Utf8.Get()), Utf8.Length());
		Text->Flush();
	}
}

void FRecorder::Note(const simcore::World& Sim, const UContentionSimSubsystem& Subsystem, const simcore::CombatEvent& E)
{
	const simcore::DataTables* Data = Subsystem.GetData();
	const simcore::LoadedMap* Map = Subsystem.GetMap();
	const uint32 Men = static_cast<uint32>(Sim.soldierCount());
	auto Squad = [&](uint32 Soldier) -> FString {
		if (Soldier >= Men)
		{
			return TEXT("?");
		}
		const uint32 Unit = Sim.soldierUnitType(Soldier);
		const FString Id = Data && Unit < Data->units.size() ? FString(UTF8_TO_TCHAR(Data->units[Unit].id.c_str())) : FString(TEXT("?"));
		return FString::Printf(TEXT("sq %u %s"), Sim.soldierSquad(Soldier), *Id);
	};
	auto Weapon = [&](uint32 W) -> FString {
		return Data && W < Data->weapons.size() ? FString(UTF8_TO_TCHAR(Data->weapons[W].id.c_str())) : FString(TEXT("?"));
	};
	auto Building = [&](uint32 B) -> FString {
		return Map && B < Map->buildings.size() ? FString::Printf(TEXT("%s (b%u)"), UTF8_TO_TCHAR(Map->buildings[B].id.c_str()), B)
												: FString::Printf(TEXT("b%u"), B);
	};
	auto BuildingAt = [&](uint32 B, FVector2f& Out) {
		if (B >= Sim.buildingCount() || Sim.buildingInfo(B).cells.empty())
		{
			return false;
		}
		FVector2f Sum = FVector2f::ZeroVector;
		for (const simcore::CellXY& C : Sim.buildingInfo(B).cells)
		{
			Sum += ToF(simcore::GameplayGrid::cellCentre(static_cast<uint32>(C.x), static_cast<uint32>(C.y)));
		}
		Out = Sum / static_cast<float>(Sim.buildingInfo(B).cells.size());
		return true;
	};
	auto ManAt = [&](uint32 Soldier, FVector2f& Out) {
		if (Soldier >= Men)
		{
			return false;
		}
		Out = ToF(Sim.soldierPosition(Soldier));
		return true;
	};
	FFilmEvent F;
	F.Tick = E.tick;
	F.Seq = E.seq;
	using T = simcore::CombatEventType;
	switch (E.type)
	{
	case T::Shot: F.Kind = EKind::Shot; break;
	case T::Hit: F.Kind = EKind::Hit; break;
	case T::Kill:
		F.Kind = EKind::Kill;
		F.bHasAt = ManAt(E.target, F.At);
		F.Text = FString::Printf(TEXT("%s by %s (%s)"), *Squad(E.target), *Squad(E.shooter), *Weapon(E.weapon));
		break;
	case T::BuildingHit: F.Kind = EKind::BuildingHit; break;
	case T::SectionDamaged: F.Kind = EKind::SectionDamaged; break;
	case T::BuildingDamaged:
		F.Kind = EKind::BuildingDamaged;
		F.bHasAt = BuildingAt(E.building, F.At);
		F.Text = FString::Printf(TEXT("%s state %d"), *Building(E.building), E.buildingState);
		break;
	case T::FloorLost:
		F.Kind = EKind::FloorLost;
		F.bHasAt = BuildingAt(E.building, F.At);
		F.Text = FString::Printf(TEXT("%s storey %d"), *Building(E.building), E.storey);
		break;
	case T::BuildingFire:
		F.Kind = EKind::BuildingFire;
		F.bHasAt = E.fireStage == 1 && BuildingAt(E.building, F.At); // the director cuts to a fire as it starts
		F.Text = FString::Printf(TEXT("%s stage %d"), *Building(E.building), E.fireStage);
		break;
	case T::Bounce:
	case T::Penetration:
		F.Kind = E.type == T::Bounce ? EKind::Bounce : EKind::Penetration;
		F.bHasAt = ManAt(E.target, F.At);
		F.Text = FString::Printf(TEXT("%s by %s (%s)"), *Squad(E.target), *Squad(E.shooter), *Weapon(E.weapon));
		break;
	case T::VehicleDamaged:
		F.Kind = EKind::VehicleDamaged;
		F.bHasAt = ManAt(E.target, F.At);
		F.Text = FString::Printf(TEXT("%s %s"), *Squad(E.target),
			static_cast<size_t>(E.outcome) < simcore::kVehicleOutcomeCount ? OutcomeNames[static_cast<size_t>(E.outcome)] : TEXT("?"));
		break;
	case T::CrewBailed:
		F.Kind = EKind::CrewBailed;
		F.bHasAt = ManAt(E.target, F.At);
		F.Text = FString::Printf(TEXT("%s, %u men out"), *Squad(E.target), E.survived);
		break;
	case T::RoundLaunched: F.Kind = EKind::RoundLaunched; break;
	case T::Impact:
		if (!E.indirect)
		{
			F.Kind = EKind::Blast;
			break;
		}
		F.Kind = EKind::FireImpact;
		F.bHasAt = true;
		F.At = ToF(E.at);
		F.Text = FString::Printf(TEXT("%s at (%.0f, %.0f) from %s"), E.shell == simcore::Shell::Smoke ? TEXT("smoke") : TEXT("HE"), F.At.X,
			F.At.Y, *Squad(E.shooter));
		break;
	case T::SmokeLaunched:
		F.Kind = EKind::Smoke;
		F.bHasAt = true;
		F.At = ToF(E.at);
		F.Text = FString::Printf(TEXT("at (%.0f, %.0f) by %s%s"), F.At.X, F.At.Y, *Squad(E.shooter), E.drill ? TEXT(" (drill)") : TEXT(""));
		break;
	case T::Breached:
		F.Kind = EKind::Breached;
		F.bHasAt = true;
		F.At = ToF(simcore::GameplayGrid::cellCentre(static_cast<uint32>(E.cell.x), static_cast<uint32>(E.cell.y)));
		F.Text = FString::Printf(TEXT("at (%.0f, %.0f), %u cells"), F.At.X, F.At.Y, E.cells);
		break;
	case T::WoundedLost:
	case T::WoundedTreated:
		F.Kind = E.type == T::WoundedLost ? EKind::WoundedLost : EKind::WoundedTreated;
		F.bHasAt = ManAt(E.target, F.At);
		F.Text = FString::Printf(TEXT("%s, soldier %u"), *Squad(E.target), E.target);
		break;
	default:
		return; // not a kind the film names
	}
	if (Keys.Num() == 0 && F.Tick + HoldTicks >= FromTick)
	{
		Director.Offer(F); // the director starts on the events of the hold before the first frame
	}
	if (F.Tick + Step > FromTick && F.Tick <= ToTick)
	{
		Pending.Add(F);
		Totals.FindOrAdd(static_cast<uint8>(F.Kind))++;
	}
}

void FRecorder::ApplyKey(const FCameraKey& Key, AContentionCameraPawn& Cam, AContentionBattleView& View)
{
	const AContentionCameraPawn::EDemoPitch Pitch =
		Key.bBandsPitch ? AContentionCameraPawn::EDemoPitch::Bands : AContentionCameraPawn::EDemoPitch::Value;
	Mode = FString::Printf(TEXT("script key %d: %s"), NextKey - 1, *DescribeKey(Key));
	++Cuts;
	if (Key.bFollow)
	{
		FVector SquadAt;
		if (!View.GetSquadLocation(static_cast<uint32>(Key.Squad), SquadAt))
		{
			UE_LOG(LogContention, Warning, TEXT("Film: key %d follows force %d, which has nobody drawn; the camera stays"), NextKey - 1, Key.Squad);
			Mode += TEXT(" (nobody drawn: the camera stayed)");
			return;
		}
		// An ease starts from where the camera is now, as an offset from the squad, and moves that offset to the key's.
		const FVector2f From = Key.EaseSeconds > 0.f ? ContentionCoords::ToSim(Cam.GetFocus()) - ContentionCoords::ToSim(SquadAt) : Key.At;
		Cam.SetTrack(Key.Squad, From);
	}
	else
	{
		Cam.SetTrack(INDEX_NONE, FVector2f::ZeroVector);
	}
	Cam.BeginDemoMove(Key.At, Key.Height, Key.Yaw, Pitch, Key.Pitch, Key.EaseSeconds);
}

void FRecorder::FollowNearest(const simcore::World& Sim, const UContentionSimSubsystem& Subsystem, AContentionCameraPawn& Cam, uint32 Now)
{
	if (NearestSquad != INDEX_NONE && Now >= NearestSince && Now - NearestSince < HoldTicks)
	{
		return;
	}
	NearestSince = Now;
	TArray<FSquadAt> Squads;
	Squads.SetNum(static_cast<int32>(Sim.squads().size()));
	for (int32 Q = 0; Q < Squads.Num(); ++Q)
	{
		Squads[Q].Owner = Sim.squads()[Q].owner;
		Squads[Q].bAlive = ContentionArcs::CentroidOf(Sim, static_cast<uint32>(Q), Squads[Q].At);
	}
	const int32 Nearest = NearestToEnemy(Squads, NearestSquad);
	if (Nearest == INDEX_NONE || Nearest == NearestSquad)
	{
		return;
	}
	NearestSquad = Nearest;
	Cam.SetTrack(Nearest, FVector2f::ZeroVector);
	Cam.BeginDemoMove(FVector2f::ZeroVector, AutoHeightMetres, TOptional<float>(), AContentionCameraPawn::EDemoPitch::Bands, 0.f, 0.f);
	const simcore::DataTables* Data = Subsystem.GetData();
	const std::vector<uint32>& Members = Sim.squads()[Nearest].members;
	const uint32 Unit = Members.empty() ? UINT32_MAX : Sim.soldierUnitType(Members[0]);
	Mode = FString::Printf(TEXT("auto: following sq %d %s, the squad nearest the enemy (no event yet)"), Nearest,
		Data && Unit < Data->units.size() ? UTF8_TO_TCHAR(Data->units[Unit].id.c_str()) : TEXT("?"));
	++Cuts;
}

void FRecorder::ApplyShot(const FFilmEvent& E, AContentionCameraPawn& Cam)
{
	Cam.SetTrack(INDEX_NONE, FVector2f::ZeroVector); // the squad followed before the first event, if any
	const float Seconds = MoveSeconds(ContentionCoords::ToSim(Cam.GetFocus()), E.At);
	Cam.BeginDemoMove(E.At, AutoHeightMetres, TOptional<float>(), AContentionCameraPawn::EDemoPitch::Bands, 0.f, Seconds);
	Mode = FString::Printf(TEXT("auto: %s at (%.0f, %.0f) from %s (%s)"), KindName(E.Kind), E.At.X, E.At.Y, *Clock(E.Tick),
		Seconds > 0.f ? TEXT("ease") : TEXT("cut"));
	++Cuts;
}

FString FRecorder::CameraText(const AContentionCameraPawn* Cam) const
{
	if (!Cam)
	{
		return Mode + TEXT("; no RTS camera");
	}
	const FVector2f F = ContentionCoords::ToSim(Cam->GetFocus());
	return FString::Printf(TEXT("%s; focus (%.0f, %.0f) h%.0f"), *Mode, F.X, F.Y, Cam->GetHeightMetres());
}

void FRecorder::Update(UWorld& World, UContentionSimSubsystem& Subsystem, AContentionBattleView& View)
{
	const simcore::World* Sim = Subsystem.GetSim();
	if (bDone || !Sim || !Text)
	{
		return;
	}
	for (const simcore::CombatEvent& E : Subsystem.ConsumeFilmEvents())
	{
		Note(*Sim, Subsystem, E);
	}
	const uint32 Now = Sim->tick();
	AContentionCameraPawn* Cam = FindCam(World);
	if (Cam && Keys.Num() > 0)
	{
		while (NextKey < Keys.Num() && Now >= TickAt(Keys[NextKey].T))
		{
			++NextKey;
			ApplyKey(Keys[NextKey - 1], *Cam, View);
		}
	}
	else if (Cam && Now + LeadTicks >= FromTick)
	{
		if (Director.Update(Now))
		{
			ApplyShot(Director.Current(), *Cam);
		}
		else if (!Director.HasShot())
		{
			FollowNearest(*Sim, Subsystem, *Cam, Now);
		}
	}
	// After the match ends the sim no longer steps (its tick stays), so the tail's frames are paced in game time.
	const double WorldNow = World.GetTimeSeconds();
	const bool bTail = TailEnd >= 0.0;
	if (bTail ? WorldNow >= NextTailFrame : (Now >= NextFrameTick && Now <= ToTick))
	{
		const FString Name = FString::Printf(TEXT("frame_%05d.png"), Frames);
		FScreenshotRequest::RequestScreenshot(FPaths::Combine(Settings.Dir, Name), Settings.bHud, false);
		const FString After = bTail ? FString::Printf(TEXT(" (after the match ended, +%.1f s)"), WorldNow - TailStart) : FString();
		WriteLine(FString::Printf(TEXT("%d\t%u\t%s\t%s%s\t%s"), Frames, Now, *Clock(Now), *CameraText(Cam), *After, *EventsLine(Pending)));
		Pending.Reset();
		++Frames;
		if (bTail)
		{
			NextTailFrame += 1.0 / Settings.Fps;
		}
		while (NextFrameTick <= Now)
		{
			NextFrameTick += Step;
		}
	}
	// The match ending comes before the end of the film: a match that ends on To itself still gets its tail.
	if (bTail)
	{
		if (WorldNow >= TailEnd)
		{
			Finish(*Sim, TEXT("the match ended"));
		}
	}
	else if (Subsystem.IsMatchOver())
	{
		// The match ended inside the film: MatchTailSeconds more of frames, so the shot that ended it plays out.
		TailStart = WorldNow;
		TailEnd = WorldNow + MatchTailSeconds;
		NextTailFrame = WorldNow + 1.0 / Settings.Fps;
	}
	else if (Now >= ToTick) // the last frame at or before To is written (above, on this very call when To is on a frame)
	{
		Finish(*Sim, TEXT("the end of the film"));
	}
}

void FRecorder::Finish(const simcore::World& Sim, const TCHAR* Why)
{
	TArray<FString> Parts;
	for (uint8 K = 0; K < static_cast<uint8>(EKind::Count); ++K)
	{
		if (const int32* N = Totals.Find(K))
		{
			Parts.Add(FString::Printf(TEXT("%s %d"), KindName(static_cast<EKind>(K)), *N));
		}
	}
	WriteLine(FString::Printf(TEXT("# end (%s): tick %u (%s), hash %016llx, %d frames, %d camera moves; over the film: %s"), Why, Sim.tick(),
		*Clock(Sim.tick()), static_cast<unsigned long long>(Sim.stateHash()), Frames, Cuts,
		Parts.Num() > 0 ? *FString::Join(Parts, TEXT(", ")) : TEXT("no events")));
	UE_LOG(LogContention, Display, TEXT("Film: ended at tick %u (%s), %d frames"), Sim.tick(), Why, Frames);
	bDone = true;
	Text.Reset();
}

FString FRecorder::Summary() const
{
	return FString::Printf(TEXT("Film (#1321): %d frames, every %u ticks from tick %u, %d camera moves, %s, in %s"), Frames, Step, FromTick, Cuts,
		bDone ? TEXT("finished") : TEXT("not finished"), *Settings.Dir);
}
} // namespace ContentionFilm
