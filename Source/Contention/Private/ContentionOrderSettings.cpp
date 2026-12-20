#include "ContentionOrderSettings.h"

#include "ContentionCameraSettings.h"

namespace
{
// The first key in both lists, or an invalid key if they share none.
FKey SharedKey(const TArray<FKey>& A, const TArray<FKey>& B)
{
	for (const FKey& Key : A)
	{
		if (B.Contains(Key))
		{
			return Key;
		}
	}
	return FKey();
}
} // namespace

FString UContentionOrderSettings::Validate(const UContentionCameraSettings* Camera) const
{
	if (LocalPlayer < 0 || LocalPlayer > 255)
	{
		return TEXT("LocalPlayer must be a sim player id in [0, 255]");
	}
	if (OrderDelayTicks < 1)
	{
		return TEXT("OrderDelayTicks must be at least 1 (orders run on a future tick)");
	}
	if (GroupRadiusMetres <= 0.f || ClickRadiusPixels <= 0.f || DragThresholdPixels <= 0.f)
	{
		return TEXT("GroupRadiusMetres, ClickRadiusPixels and DragThresholdPixels must be positive");
	}
	if (!(EndOfMatchKeyDelaySeconds >= 0.f))
	{
		return TEXT("EndOfMatchKeyDelaySeconds must not be negative");
	}
	if (PickHeightMetres < 0.f)
	{
		return TEXT("PickHeightMetres must not be negative");
	}
	if (SelectKeys.IsEmpty() || MoveKeys.IsEmpty() || StopKeys.IsEmpty() || DismountKeys.IsEmpty() || BreachKeys.IsEmpty() || SmokeKeys.IsEmpty() || ScreenKeys.IsEmpty() || CarryKeys.IsEmpty() || FireMissionKeys.IsEmpty()
		|| FireAtWillKeys.IsEmpty() || ReturnFireKeys.IsEmpty() || HoldFireKeys.IsEmpty() || FaceKeys.IsEmpty() || FallBackKeys.IsEmpty()
		|| CarefulKeys.IsEmpty()
		|| CancelKeys.IsEmpty()
		|| RestartKeys.IsEmpty())
	{
		return TEXT("SelectKeys, MoveKeys, StopKeys, DismountKeys, BreachKeys, SmokeKeys, ScreenKeys, CarryKeys, FireMissionKeys, FireAtWillKeys, ReturnFireKeys, HoldFireKeys, FaceKeys, FallBackKeys, CarefulKeys, "
					"CancelKeys and RestartKeys need at least one key each");
	}
	// One key, one meaning: a key that both pans the camera and stops a squad would do both at once.
	struct FNamedKeys
	{
		const TCHAR* Name;
		const TArray<FKey>* Keys;
	};
	TArray<FNamedKeys> All = {{TEXT("SelectKeys"), &SelectKeys}, {TEXT("MoveKeys"), &MoveKeys},
		{TEXT("StopKeys"), &StopKeys}, {TEXT("DismountKeys"), &DismountKeys}, {TEXT("BreachKeys"), &BreachKeys},
		{TEXT("SmokeKeys"), &SmokeKeys}, {TEXT("ScreenKeys"), &ScreenKeys}, {TEXT("CarryKeys"), &CarryKeys},
		{TEXT("FireMissionKeys"), &FireMissionKeys},
		{TEXT("FireAtWillKeys"), &FireAtWillKeys}, {TEXT("ReturnFireKeys"), &ReturnFireKeys},
		{TEXT("HoldFireKeys"), &HoldFireKeys},
		{TEXT("FaceKeys"), &FaceKeys}, {TEXT("FallBackKeys"), &FallBackKeys}, {TEXT("CarefulKeys"), &CarefulKeys},
		{TEXT("AddToSelectionKeys"), &AddToSelectionKeys},
		{TEXT("CancelKeys"), &CancelKeys}, {TEXT("ShowAllMoveLinesKeys"), &ShowAllMoveLinesKeys},
		{TEXT("JumpToToastKeys"), &JumpToToastKeys}, {TEXT("RestartKeys"), &RestartKeys}};
	const int32 OrderLists = All.Num(); // the camera's lists are appended after these
	if (Camera)
	{
		All.Append({{TEXT("camera PanForwardKeys"), &Camera->PanForwardKeys},
			{TEXT("camera PanBackKeys"), &Camera->PanBackKeys}, {TEXT("camera PanLeftKeys"), &Camera->PanLeftKeys},
			{TEXT("camera PanRightKeys"), &Camera->PanRightKeys},
			{TEXT("camera RotateLeftKeys"), &Camera->RotateLeftKeys},
			{TEXT("camera RotateRightKeys"), &Camera->RotateRightKeys},
			{TEXT("camera ToggleFollowKeys"), &Camera->ToggleFollowKeys}});
	}
	for (int32 I = 0; I < OrderLists; ++I) // each order list against every list after it (camera vs camera: #10)
	{
		for (int32 J = I + 1; J < All.Num(); ++J)
		{
			const FKey Shared = SharedKey(*All[I].Keys, *All[J].Keys);
			if (Shared.IsValid())
			{
				return FString::Printf(TEXT("key %s is bound to both %s and %s"), *Shared.ToString(), All[I].Name,
					All[J].Name);
			}
		}
	}
	return FString();
}
