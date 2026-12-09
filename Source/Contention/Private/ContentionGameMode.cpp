#include "ContentionGameMode.h"

#include "ContentionCameraPawn.h"
#include "ContentionFreeCameraPawn.h"
#include "ContentionHUD.h"
#include "ContentionPlayerController.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

AContentionGameMode::AContentionGameMode()
{
	DefaultPawnClass = AContentionCameraPawn::StaticClass();
	PlayerControllerClass = AContentionPlayerController::StaticClass();
	HUDClass = AContentionHUD::StaticClass();
}

UClass* AContentionGameMode::GetDefaultPawnClassForController_Implementation(AController* InController)
{
	if (FParse::Param(FCommandLine::Get(), TEXT("ContentionFreeCam")))
	{
		return AContentionFreeCameraPawn::StaticClass();
	}
	return Super::GetDefaultPawnClassForController_Implementation(InController);
}
