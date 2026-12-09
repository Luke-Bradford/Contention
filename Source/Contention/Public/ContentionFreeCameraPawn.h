#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"

#include "ContentionFreeCameraPawn.generated.h"

class UCameraComponent;

// A free-flying camera for looking at the look-dev street in game (#550, play.ps1 -Street; the game mode picks it
// with -ContentionFreeCam). W A S D fly along the view, Q / E down and up, the mouse looks, Shift is fast (and Ctrl
// slow), keys 1 to 3 jump to the street's shot cameras (ContentionStreetShots), Esc quits. It starts at shot 1.
// No sim, no battle, no HUD: presentation only (CLAUDE.md rule 3). Keys are read from the controller, not mapped
// actions: there is nothing to configure and no asset.
UCLASS()
class CONTENTION_API AContentionFreeCameraPawn : public APawn
{
	GENERATED_BODY()

public:
	AContentionFreeCameraPawn();
	virtual void Tick(float DeltaSeconds) override;
	virtual void PossessedBy(AController* NewController) override;

	// Jumps to shot Index (0-based, ContentionStreetShots::Shots). False if out of range.
	bool JumpToShot(int32 Index);

private:
	UPROPERTY(VisibleAnywhere) TObjectPtr<UCameraComponent> Camera;
	float Yaw = 0.f;
	float Pitch = 0.f;
	bool bPlaced = false; // the first frame puts the eye on shot 1, once the level's collision is up
};
