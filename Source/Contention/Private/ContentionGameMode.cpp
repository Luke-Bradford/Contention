#include "ContentionGameMode.h"

#include "ContentionCameraPawn.h"
#include "ContentionHUD.h"
#include "ContentionPlayerController.h"

AContentionGameMode::AContentionGameMode()
{
	DefaultPawnClass = AContentionCameraPawn::StaticClass();
	PlayerControllerClass = AContentionPlayerController::StaticClass();
	HUDClass = AContentionHUD::StaticClass();
}
