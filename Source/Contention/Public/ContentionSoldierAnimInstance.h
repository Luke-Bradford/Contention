#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "ContentionUnitArt.h"

#include "ContentionSoldierAnimInstance.generated.h"

class UAnimSequence;

// One clip playing on a soldier: the sequence, where it is and how fast it runs.
struct FContentionSoldierClip
{
	const UAnimSequence* Sequence = nullptr;
	float Time = 0.f;
	float Rate = 1.f;
	bool bLoop = true;
};

// The proxy samples the current clip and, while a change of clip blends in, the previous one (worker thread).
struct CONTENTION_API FContentionSoldierAnimProxy : public FAnimInstanceProxy
{
	FContentionSoldierAnimProxy() = default;
	explicit FContentionSoldierAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override;
	virtual bool Evaluate(FPoseContext& Output) override;

	FContentionSoldierClip Current;
	FContentionSoldierClip Previous;
	ContentionUnitArt::FWallPose Wall;
	float VaultPhase = -1.f;
	float VaultScale = 1.f;
	float CurrentWeight = 1.f; // 1: only Current
	TArray<FTransform> Pose;   // set: drawn instead of the clips (local transform per mesh bone)
	float PoseWeight = 1.f;    // under 1: blended with them
	uint32 PoseVersion = 0;
};

// The battle view's soldier animation (#378): plays one sequence at a time like a single-node instance, but cross-fades
// from the last one, so a man kneels, drops prone or gets up instead of popping between poses. No Blueprint: the battle
// view picks the clip from sim state each frame (presentation only, CLAUDE.md rule 3) and calls Play.
UCLASS(Transient, NotBlueprintable)
class CONTENTION_API UContentionSoldierAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	// Switch to Sequence, blending from what plays now over BlendSeconds (0: cut). Playing the clip already playing only
	// updates the rate. Non-looping clips hold their last frame.
	void Play(const UAnimSequence* Sequence, bool bLoop, float BlendSeconds, float Rate = 1.f, float StartFraction = 0.f);
	void SetCrossing(float Phase, float Scale, const ContentionUnitArt::FWallPose& Climb)
	{
		VaultPhase = Phase;
		VaultScale = Scale;
		Wall = Climb;
	}
	void SetRate(float Rate) { Current.Rate = Rate; }
	// Start the current clip over, blending from where it was over BlendSeconds (a second hit mid-flinch); mid-blend it
	// only starts over and the running blend carries on.
	void Restart(float BlendSeconds);
	const UAnimSequence* GetSequence() const { return Current.Sequence; }
	// Seconds into the current clip.
	float GetTime() const { return Current.Time; }
	// True once a clip that does not loop has reached its end (and holds its last frame).
	bool IsCurrentDone() const;
	// A fixed pose drawn instead of the clips (the ragdoll, #818): each mesh bone's local transform, in mesh bone order.
	// Setting a clip again (Play) does not clear it; ClearPose does.
	void SetPose(const TArray<FTransform>& LocalByMeshBone);
	void ClearPose();
	bool HasPose() const { return Pose.Num() > 0; }
	// How much of the fixed pose is drawn over the clips playing under it (1: only the pose). A man knocked down who lives eases
	// back into his clip with it (#1345).
	void SetPoseWeight(float Weight) { PoseWeight = FMath::Clamp(Weight, 0.f, 1.f); }

	// Moves the clip times on: Clip by DeltaSeconds (looping or holding the end), blend weight toward 1.
	static void Advance(FContentionSoldierClip& Clip, float DeltaSeconds);

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
	friend struct FContentionSoldierAnimProxy;
	// Both clips' times and the blend weight on by DeltaSeconds (the proxy's PreUpdate calls it, on the game thread).
	void AdvanceClips(float DeltaSeconds);
	FContentionSoldierClip Current;
	FContentionSoldierClip Previous;
	ContentionUnitArt::FWallPose Wall;
	float VaultPhase = -1.f;
	float VaultScale = 1.f;
	float BlendSeconds = 0.f;
	float CurrentWeight = 1.f;
	TArray<FTransform> Pose;
	float PoseWeight = 1.f;
	uint32 PoseVersion = 0; // bumped on every SetPose / ClearPose: the proxy copies the pose only when it changed
};
