#include "ContentionGameMode.h"

#include "ContentionCameraPawn.h"

AContentionGameMode::AContentionGameMode()
{
	DefaultPawnClass = AContentionCameraPawn::StaticClass();
}
