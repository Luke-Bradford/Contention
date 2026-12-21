#include "ContentionOverlay.h"

#include "HAL/IConsoleManager.h"
#include "simcore/los.h"
#include "simcore/world.h"

namespace ContentionOverlay
{
namespace
{
uint32 GMask = None;

const FOverlayInfo GOverlays[] = {
	{Squads, TEXT("squads"), TEXT("per squad: owner, formation, moving, alive/total, firing, seen by the enemy")},
	{Spotting, TEXT("spotting"), TEXT("enemies: spotted by you (orange) or not (grey); yours: spotted (red ring)")},
	{Los, TEXT("los"), TEXT("selected squads: line of sight to enemies in spotting range, targets (yellow)")},
	{Grid, TEXT("grid"), TEXT("gameplay grid around the screen centre: terrain, features, impassable on foot")},
	{SimTime, TEXT("simtime"), TEXT("sim tick and step cost (ms: last / average / worst over the last second)")},
	{Shots, TEXT("shots"), TEXT("debug tracer lines and impact markers for every shot")},
	{Buildings, TEXT("buildings"), TEXT("per building: damage points D, structure points SP and the state number")},
	{Smoke, TEXT("smoke"), TEXT("cells with smoke(c) > 0, tinted by density: what blocks sight (combat.md 6.8)")},
	{Ai, TEXT("ai"), TEXT("opponent commanders (ignores fog): goal lines, job and phase labels, the plan's stage and target, contacts")},
	{Dust, TEXT("dust"), TEXT("cells with blast dust(c) > 0, tinted by density: blocks sight like thin smoke (weather.md 5)")},
};

const FOverlayInfo* FindOverlay(const FString& Name)
{
	for (const FOverlayInfo& Info : GOverlays)
	{
		if (Name.Equals(Info.Name, ESearchCase::IgnoreCase))
		{
			return &Info;
		}
	}
	return nullptr;
}
} // namespace

TConstArrayView<FOverlayInfo> GetOverlays()
{
	return GOverlays;
}

uint32 GetMask()
{
	return GMask;
}

void SetMask(uint32 Mask)
{
	GMask = Mask & All;
}

TOptional<uint32> ApplyTokens(TConstArrayView<FString> Tokens, uint32 Current, FString& OutError)
{
	uint32 Mask = Current & All;
	for (const FString& Raw : Tokens)
	{
		const FString Token = Raw.TrimStartAndEnd();
		if (Token.IsEmpty())
		{
			continue;
		}
		if (Token.Equals(TEXT("all"), ESearchCase::IgnoreCase))
		{
			Mask = All;
			continue;
		}
		if (Token.Equals(TEXT("none"), ESearchCase::IgnoreCase))
		{
			Mask = None;
			continue;
		}
		const TCHAR Sign = Token[0];
		const bool bSigned = Sign == TEXT('+') || Sign == TEXT('-');
		const FOverlayInfo* Info = FindOverlay(bSigned ? Token.RightChop(1) : Token);
		if (!Info)
		{
			OutError = FString::Printf(TEXT("unknown overlay \"%s\""), *Token);
			return {};
		}
		if (!bSigned)
		{
			Mask ^= Info->Bit;
		}
		else if (Sign == TEXT('+'))
		{
			Mask |= Info->Bit;
		}
		else
		{
			Mask &= ~static_cast<uint32>(Info->Bit);
		}
	}
	return Mask;
}

TArray<FString> StartupTokens(const FString& CommandLineValue)
{
	TArray<FString> Tokens;
	CommandLineValue.ParseIntoArray(Tokens, TEXT(","));
	for (FString& Token : Tokens)
	{
		Token.TrimStartAndEndInline();
		const bool bKeyword =
			Token.Equals(TEXT("all"), ESearchCase::IgnoreCase) || Token.Equals(TEXT("none"), ESearchCase::IgnoreCase);
		const bool bSigned = Token.StartsWith(TEXT("+")) || Token.StartsWith(TEXT("-"));
		if (!Token.IsEmpty() && !bKeyword && !bSigned)
		{
			Token = TEXT("+") + Token; // on, never toggled off
		}
	}
	return Tokens;
}

FString Describe(uint32 Mask)
{
	TArray<FString> Names;
	for (const FOverlayInfo& Info : GOverlays)
	{
		if (Mask & Info.Bit)
		{
			Names.Add(Info.Name);
		}
	}
	return Names.IsEmpty() ? FString(TEXT("none")) : FString::Join(Names, TEXT(" "));
}

FLinearColor SmokeCellColour(float Density)
{
	return FLinearColor(0.85f, 0.2f, 0.9f, Density > 0.f ? FMath::Min(Density, 1.f) : 0.f); // magenta: nothing else in the game is
}

FLinearColor DustCellColour(float Density)
{
	return FLinearColor(1.f, 0.6f, 0.1f, Density > 0.f ? FMath::Min(Density, 1.f) : 0.f); // amber: not the smoke overlay's magenta
}

FLinearColor TerrainColour(simcore::TerrainClass Value)
{
	using TerrainClass = simcore::TerrainClass;
	switch (Value)
	{
	case TerrainClass::Open: return FLinearColor(0.45f, 0.8f, 0.35f, 0.10f);
	case TerrainClass::Road: return FLinearColor(0.55f, 0.55f, 0.6f, 0.45f);
	case TerrainClass::Track: return FLinearColor(0.7f, 0.55f, 0.35f, 0.40f);
	case TerrainClass::Field: return FLinearColor(0.85f, 0.8f, 0.3f, 0.30f);
	case TerrainClass::Forest: return FLinearColor(0.05f, 0.45f, 0.1f, 0.50f);
	case TerrainClass::Urban: return FLinearColor(0.6f, 0.35f, 0.35f, 0.40f);
	case TerrainClass::Marsh: return FLinearColor(0.3f, 0.5f, 0.45f, 0.45f);
	case TerrainClass::Water: return FLinearColor(0.15f, 0.35f, 0.9f, 0.55f);
	}
	return FLinearColor(1.f, 0.f, 1.f, 0.5f); // a value newer than this code: obvious magenta
}

FLinearColor FeatureColour(simcore::Feature Value)
{
	using Feature = simcore::Feature;
	switch (Value)
	{
	case Feature::None: return FLinearColor(0.f, 0.f, 0.f, 0.f);
	case Feature::Hedge: return FLinearColor(0.3f, 0.95f, 0.3f, 0.9f);
	case Feature::Wall: return FLinearColor(0.85f, 0.85f, 0.85f, 0.9f);
	case Feature::Building: return FLinearColor(1.f, 0.45f, 0.2f, 0.95f);
	case Feature::Hulk: return FLinearColor(0.3f, 0.3f, 0.3f, 0.95f);
	case Feature::BurningHulk: return FLinearColor(1.f, 0.25f, 0.f, 0.95f);
	case Feature::Vehicle: return FLinearColor(0.75f, 0.12f, 0.1f, 0.95f);
	case Feature::Shed: return FLinearColor(0.6f, 0.38f, 0.18f, 0.95f);
	case Feature::Pile: return FLinearColor(0.8f, 0.68f, 0.45f, 0.9f);
	case Feature::Bales: return FLinearColor(1.f, 0.88f, 0.35f, 0.9f);
	case Feature::Fence: return FLinearColor(0.72f, 0.6f, 0.42f, 0.9f);
	case Feature::Ruin: return FLinearColor(0.5f, 0.45f, 0.4f, 0.95f);
	}
	return FLinearColor(1.f, 0.f, 1.f, 0.9f);
}

FLinearColor LosColour(float Opacity)
{
	if (!(Opacity < 1.f)) // also NaN: never claim a clear line we cannot vouch for
	{
		return FLinearColor(0.45f, 0.07f, 0.05f, 1.f); // dark: canvas lines ignore alpha
	}
	const float T = FMath::Clamp(Opacity, 0.f, 1.f);
	return FMath::Lerp(FLinearColor(0.2f, 1.f, 0.3f, 1.f), FLinearColor(1.f, 0.75f, 0.1f, 1.f), T);
}

float LosRayOpacity(const simcore::World& Sim, const simcore::GameplayGrid* Grid, const simcore::CombatRules& Rules,
	uint32 Observer, simcore::Vec2 From, uint32 Target, simcore::Vec2 To)
{
	// The pair in the call's own order (observer first), as spotting passes it. The ray is the same drawn from either end:
	// los.h, losOpacity(), "the relief test runs inside the walk, ... from the lexicographically smaller end (the heights
	// swapped with the ends)" (Contention.Overlay.LosRelief checks it).
	const simcore::LosHeights Heights{Sim.sightHeight(Observer), Sim.sightHeight(Target)};
	return simcore::losOpacity(Grid, Rules, simcore::cellOf(From), simcore::cellOf(To), {}, false, {}, Heights);
}

const TCHAR* FormationName(simcore::Formation Value)
{
	using Formation = simcore::Formation;
	switch (Value)
	{
	case Formation::Auto: return TEXT("auto");
	case Formation::Line: return TEXT("line");
	case Formation::Wedge: return TEXT("wedge");
	case Formation::Column: return TEXT("column");
	}
	return TEXT("?");
}

FString SquadLabel(const FSquadSummary& Squad)
{
	FString Out = FString::Printf(TEXT("Q%u P%u %s %s %d/%d"), Squad.Index, Squad.Owner, FormationName(Squad.Formation),
		Squad.bMoving ? TEXT("move") : TEXT("hold"), Squad.Alive, Squad.Total);
	if (Squad.Firing > 0)
	{
		Out += FString::Printf(TEXT(" fire %d"), Squad.Firing);
	}
	if (Squad.Spotted > 0)
	{
		Out += FString::Printf(TEXT(" seen %d"), Squad.Spotted);
	}
	return Out;
}

void FStepTiming::Add(double Milliseconds)
{
	if (Samples.Num() < Window)
	{
		Samples.Add(Milliseconds);
		Next = Samples.Num() % Window;
	}
	else
	{
		Samples[Next] = Milliseconds;
		Next = (Next + 1) % Window;
	}
}

void FStepTiming::Reset()
{
	Samples.Reset();
	Next = 0;
}

double FStepTiming::Average() const
{
	if (Samples.IsEmpty())
	{
		return 0.0;
	}
	double Sum = 0.0;
	for (double S : Samples)
	{
		Sum += S;
	}
	return Sum / Samples.Num();
}

double FStepTiming::Max() const
{
	double Out = 0.0;
	for (double S : Samples)
	{
		Out = FMath::Max(Out, S);
	}
	return Out;
}

namespace
{
FAutoConsoleCommandWithArgsAndOutputDevice OverlayCommand(TEXT("Contention.Overlay"),
	TEXT("Contention.Overlay [name|+name|-name|all|none ...]: toggle debug overlays (no arguments: list them). "
		 "Names: squads spotting los grid simtime shots buildings smoke."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Ar) {
		if (Args.IsEmpty())
		{
			for (const FOverlayInfo& Info : GOverlays)
			{
				Ar.Logf(TEXT("  %s %-8s %s"), (GMask & Info.Bit) ? TEXT("[on] ") : TEXT("[off]"), Info.Name,
					Info.Description);
			}
			return;
		}
		FString Error;
		if (const TOptional<uint32> Mask = ApplyTokens(Args, GMask, Error))
		{
			SetMask(*Mask);
			Ar.Logf(TEXT("Overlays: %s"), *Describe(GMask));
		}
		else
		{
			Ar.Logf(ELogVerbosity::Warning, TEXT("Contention.Overlay: %s (names: %s)"), *Error, *Describe(All));
		}
	}));

// `Contention.Debug <name> [0|1]` (combat.md 6.8: `Contention.Debug Smoke 1`): the same overlays by name, on (1, the default)
// or off (0), one at a time.
FAutoConsoleCommandWithArgsAndOutputDevice DebugCommand(TEXT("Contention.Debug"),
	TEXT("Contention.Debug <overlay> [0|1]: turn one debug overlay on (1, default) or off (0), e.g. Contention.Debug Smoke 1."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Ar) {
		if (Args.IsEmpty() || Args.Num() > 2 || (Args.Num() == 2 && Args[1] != TEXT("0") && Args[1] != TEXT("1")))
		{
			Ar.Logf(ELogVerbosity::Warning, TEXT("usage: Contention.Debug <overlay> [0|1] (overlays: %s)"), *Describe(All));
			return;
		}
		const bool bOn = Args.Num() < 2 || Args[1] == TEXT("1");
		FString Error;
		const FString Token = (bOn ? TEXT("+") : TEXT("-")) + Args[0];
		if (const TOptional<uint32> Mask = ApplyTokens(MakeArrayView(&Token, 1), GMask, Error))
		{
			SetMask(*Mask);
			Ar.Logf(TEXT("Overlays: %s"), *Describe(GMask));
		}
		else
		{
			Ar.Logf(ELogVerbosity::Warning, TEXT("Contention.Debug: %s (overlays: %s)"), *Error, *Describe(All));
		}
	}));
} // namespace
} // namespace ContentionOverlay
