#include "ContentionSoldierAnimInstance.h"

#include "AnimationRuntime.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"

void UContentionSoldierAnimInstance::Play(const UAnimSequence* Sequence, bool bLoop, float InBlendSeconds, float Rate)
{
	if (Sequence == Current.Sequence)
	{
		Current.Rate = Rate;
		Current.bLoop = bLoop;
		return;
	}
	// Blending again mid-blend: the clip that is mostly showing becomes the one blended from.
	if (Current.Sequence && InBlendSeconds > 0.f && (CurrentWeight >= 0.5f || !Previous.Sequence))
	{
		Previous = Current;
	}
	Current = FContentionSoldierClip{Sequence, 0.f, Rate, bLoop};
	BlendSeconds = Previous.Sequence ? InBlendSeconds : 0.f;
	CurrentWeight = BlendSeconds > 0.f ? 0.f : 1.f;
	if (CurrentWeight >= 1.f)
	{
		Previous = FContentionSoldierClip();
	}
}

void UContentionSoldierAnimInstance::Restart(float InBlendSeconds)
{
	if (!Current.Sequence)
	{
		return;
	}
	if (Previous.Sequence)
	{
		// Mid-blend: the incoming clip starts over and the blend carries on at its weight (no weight jump).
		Current.Time = 0.f;
		return;
	}
	Previous = Current;
	Current.Time = 0.f;
	BlendSeconds = InBlendSeconds;
	CurrentWeight = BlendSeconds > 0.f ? 0.f : 1.f;
	if (CurrentWeight >= 1.f)
	{
		Previous = FContentionSoldierClip();
	}
}

bool UContentionSoldierAnimInstance::IsCurrentDone() const
{
	return Current.Sequence && !Current.bLoop && Current.Time >= Current.Sequence->GetPlayLength() - UE_KINDA_SMALL_NUMBER;
}

void UContentionSoldierAnimInstance::SetPose(const TArray<FTransform>& LocalByMeshBone)
{
	Pose = LocalByMeshBone;
	++PoseVersion;
}

void UContentionSoldierAnimInstance::ClearPose()
{
	if (Pose.Num() > 0)
	{
		Pose.Reset();
		++PoseVersion;
	}
}

void UContentionSoldierAnimInstance::Advance(FContentionSoldierClip& Clip, float DeltaSeconds)
{
	if (!Clip.Sequence)
	{
		return;
	}
	const float Length = Clip.Sequence->GetPlayLength();
	Clip.Time += DeltaSeconds * Clip.Rate;
	if (Length <= 0.f)
	{
		Clip.Time = 0.f;
	}
	else if (Clip.bLoop)
	{
		Clip.Time = FMath::Fmod(Clip.Time, Length);
		Clip.Time += Clip.Time < 0.f ? Length : 0.f;
	}
	else
	{
		Clip.Time = FMath::Clamp(Clip.Time, 0.f, Length);
	}
}

void UContentionSoldierAnimInstance::AdvanceClips(float DeltaSeconds)
{
	Advance(Current, DeltaSeconds);
	if (Previous.Sequence)
	{
		Advance(Previous, DeltaSeconds);
		CurrentWeight = BlendSeconds > 0.f ? FMath::Min(1.f, CurrentWeight + DeltaSeconds / BlendSeconds) : 1.f;
		if (CurrentWeight >= 1.f)
		{
			Previous = FContentionSoldierClip();
		}
	}
}

FAnimInstanceProxy* UContentionSoldierAnimInstance::CreateAnimInstanceProxy()
{
	return new FContentionSoldierAnimProxy(this);
}

void UContentionSoldierAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
	delete InProxy;
}

void FContentionSoldierAnimProxy::PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds)
{
	FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
	// Game thread, before NativeUpdateAnimation: move the clocks on here so this frame's pose uses this frame's times.
	UContentionSoldierAnimInstance* Instance = CastChecked<UContentionSoldierAnimInstance>(InAnimInstance);
	Instance->AdvanceClips(DeltaSeconds);
	Current = Instance->Current;
	Previous = Instance->Previous;
	CurrentWeight = Instance->CurrentWeight;
	if (PoseVersion != Instance->PoseVersion)
	{
		Pose = Instance->Pose; // a ragdoll moving: every frame until it settles, then never again
		PoseVersion = Instance->PoseVersion;
	}
}

namespace
{
void Sample(const FContentionSoldierClip& Clip, FPoseContext& Out)
{
	FAnimationPoseData Data(Out);
	const FAnimExtractContext Context(static_cast<double>(Clip.Time), false, FDeltaTimeRecord(), Clip.bLoop);
	Clip.Sequence->GetAnimationPose(Data, Context);
}
} // namespace

bool FContentionSoldierAnimProxy::Evaluate(FPoseContext& Output)
{
	if (Pose.Num() > 0)
	{
		const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
		for (const FCompactPoseBoneIndex Index : Output.Pose.ForEachBoneIndex())
		{
			const int32 Mesh = Bones.MakeMeshPoseIndex(Index).GetInt();
			if (Pose.IsValidIndex(Mesh))
			{
				Output.Pose[Index] = Pose[Mesh];
			}
		}
		return true;
	}
	if (!Current.Sequence)
	{
		Output.ResetToRefPose();
		return true;
	}
	Sample(Current, Output);
	if (Previous.Sequence && CurrentWeight < 1.f)
	{
		FPoseContext From(Output);
		Sample(Previous, From);
		FAnimationPoseData To(Output);
		const FAnimationPoseData FromData(From);
		// Smooth in and out of the change (a linear weight starts and stops abruptly).
		FAnimationRuntime::BlendTwoPosesTogetherInPlace(To, FromData, FMath::SmoothStep(0.f, 1.f, CurrentWeight));
	}
	return true;
}
