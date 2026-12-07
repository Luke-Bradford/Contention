#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"

#include "ContentionGameMode.generated.h"

// Default game mode (Config/DefaultEngine.ini, GlobalDefaultGameMode): the player is the RTS camera (#10), and selects
// and orders squads through AContentionPlayerController (#11).
UCLASS()
class CONTENTION_API AContentionGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AContentionGameMode();
};
