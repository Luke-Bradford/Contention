#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"

#include "ContentionGameMode.generated.h"

// Default game mode (Config/DefaultEngine.ini, GlobalDefaultGameMode): the player is the RTS camera (#10), and selects
// and orders squads through AContentionPlayerController (#11). With -ContentionFreeCam (play.ps1 -Street, #550) the
// player is the free camera for looking at a look-dev level instead.
UCLASS()
class CONTENTION_API AContentionGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AContentionGameMode();
	virtual UClass* GetDefaultPawnClassForController_Implementation(AController* InController) override;
};
