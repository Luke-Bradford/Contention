// Developer command for frame-time isolation in the look-dev street (#609): hide a class of level actors in a
// running game, so one launch line can be repeated with each suspect switched off. Presentation only.
#include "Contention.h"
#include "Components/PrimitiveComponent.h"
#include "ContentionSmokePlume.h"
#include "EngineUtils.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"

#if !UE_BUILD_SHIPPING
namespace
{
FAutoConsoleCommandWithWorldAndArgs StreetHideCommand(TEXT("Contention.StreetHide"),
	TEXT("Contention.StreetHide <plume|tag NAME> [0|1]: hide (1, default) or show (0) every smoke plume, or every "
		 "actor with this tag (the look-dev street's yard clutter is tagged StreetFought). Frame-time isolation only."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		const bool bPlume = Args.Num() >= 1 && Args[0] == TEXT("plume");
		const bool bTag = Args.Num() >= 2 && Args[0] == TEXT("tag");
		if (!World || !(bPlume || bTag))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.StreetHide <plume|tag NAME> [0|1]"));
			return;
		}
		const int32 FlagAt = bPlume ? 1 : 2;
		const bool bHide = !(Args.Num() > FlagAt && Args[FlagAt] == TEXT("0"));
		const FName Tag = bTag ? FName(*Args[1]) : NAME_None;
		int32 Changed = 0;
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			AActor* Actor = *It;
			if ((bPlume && Actor->IsA<AContentionSmokePlume>()) || (bTag && Actor->ActorHasTag(Tag)))
			{
				Actor->SetActorHiddenInGame(bHide);
				++Changed;
			}
		}
		UE_LOG(LogContention, Display, TEXT("Contention.StreetHide: %d actors %s"), Changed, bHide ? TEXT("hidden") : TEXT("shown"));
	}));

FAutoConsoleCommandWithWorldAndArgs StreetShadowCommand(TEXT("Contention.StreetShadow"),
	TEXT("Contention.StreetShadow <tag> <0|1>: set whether the primitives of every actor with this tag cast shadows."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		if (!World || Args.Num() != 2 || (Args[1] != TEXT("0") && Args[1] != TEXT("1")))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.StreetShadow <tag> <0|1>"));
			return;
		}
		const FName Tag(*Args[0]);
		int32 Changed = 0;
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			if (!It->ActorHasTag(Tag))
			{
				continue;
			}
			TInlineComponentArray<UPrimitiveComponent*> Prims(*It);
			for (UPrimitiveComponent* Prim : Prims)
			{
				Prim->SetCastShadow(Args[1] == TEXT("1"));
				++Changed;
			}
		}
		UE_LOG(LogContention, Display, TEXT("Contention.StreetShadow: %d primitives set"), Changed);
	}));
} // namespace
#endif
