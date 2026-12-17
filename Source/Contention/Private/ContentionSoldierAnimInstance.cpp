#include "ContentionSoldierAnimInstance.h"

#include "AnimationRuntime.h"
#include "ContentionUnitArt.h"
#include "simcore/grid.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"

void UContentionSoldierAnimInstance::Play(const UAnimSequence* Sequence, bool bLoop, float InBlendSeconds, float Rate, float StartFraction)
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
	const float Start = Sequence && bLoop ? StartFraction * Sequence->GetPlayLength() : 0.f;
	Current = FContentionSoldierClip{Sequence, Start, Rate, bLoop};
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
	Wall = Instance->Wall;
	VaultPhase = Instance->VaultPhase;
	VaultScale = Instance->VaultScale;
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
// Work only on a crossing pose. The compact skeleton can lose bones at a distant LOD.
FCompactPoseBoneIndex Bone(const FCompactPose& Pose, FName Name)
{
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	const int32 Mesh = Bones.GetPoseBoneIndexForBoneName(Name);
	return Mesh == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Mesh));
}

FTransform Component(const FCompactPose& Pose, FCompactPoseBoneIndex Index)
{
	FTransform Result = FTransform::Identity;
	while (Index.GetInt() != INDEX_NONE)
	{
		Result = Result * Pose[Index];
		Index = Pose.GetParentBoneIndex(Index);
	}
	return Result;
}

// Rotate about a mesh-space axis without changing limb lengths, bone translations or the weapon grip.
void RotateBone(FCompactPose& Pose, FCompactPoseBoneIndex Index, const FQuat& Rotation)
{
	const FQuat Parent = Component(Pose, Pose.GetParentBoneIndex(Index)).GetRotation();
	Pose[Index].SetRotation((Parent.Inverse() * Rotation * Parent * Pose[Index].GetRotation()).GetNormalized());
}

void PlaceLimb(FCompactPose& Pose, FCompactPoseBoneIndex End, FVector Aim, FVector BendAxis, float Contact)
{
	if (End.GetInt() == INDEX_NONE) return;
	const auto Joint = Pose.GetParentBoneIndex(End);
	if (Joint.GetInt() == INDEX_NONE) return;
	const auto Base = Pose.GetParentBoneIndex(Joint);
	if (Base.GetInt() == INDEX_NONE) return;
	const FVector A = Component(Pose, Base).GetTranslation();
	const FVector B = Component(Pose, Joint).GetTranslation();
	const FVector C = Component(Pose, End).GetTranslation();
	const double Upper = (B - A).Size(), Lower = (C - B).Size();
	if (FMath::Min(Upper, Lower) < 1.) return;

	const FVector Reach = FMath::Lerp(C, Aim, static_cast<double>(Contact)) - A;
	const FVector Direction = Reach.GetSafeNormal();
	if (Direction.IsNearlyZero()) return;
	const double D = FMath::Clamp(Reach.Size(), FMath::Abs(Upper - Lower) + 0.1, Upper + Lower - 0.1);
	const double Along = (Upper * Upper - Lower * Lower + D * D) / (2. * D);
	const double Bend = FMath::Sqrt(FMath::Max(0., Upper * Upper - Along * Along));
	const FVector Pole = FMath::Lerp((B - A).GetSafeNormal(), BendAxis, static_cast<double>(Contact));
	const FVector Out = FVector::VectorPlaneProject(Pole, Direction).GetSafeNormal();
	if (Out.IsNearlyZero()) return;
	const FVector First = Direction * Along + Out * Bend;
	const FQuat Swing = FQuat::FindBetweenVectors(B - A, First);
	const FQuat Fold = FQuat::FindBetweenVectors(Swing.RotateVector(C - B), Direction * D - First);
	RotateBone(Pose, Base, Swing);
	RotateBone(Pose, Joint, Fold);
	RotateBone(Pose, End, (Fold * Swing).Inverse());
}

void ClearWall(FCompactPose& Pose, bool bLead, float Phase, float Weight, float Scale)
{
	// The fitted rigs face +Y with the right boot on -X. The right knee goes over
	// first, leaving the left side free to brace while the rifle stays in the right hand.
	const float Rise = bLead ? 0.32f : 0.48f;
	const float Fall = bLead ? 0.52f : 0.68f;
	const float Tuck = FMath::SmoothStep(Rise - 0.3f, Rise, Phase) * (1.f - FMath::SmoothStep(Fall, Fall + 0.3f, Phase));
	const float Contact = FMath::SmoothStep(0.f, 0.23f, Phase) * FMath::SmoothStep(0.f, 0.23f, 1.f - Phase);
	const FVector Aim(bLead ? -19. : 16., bLead ? 36. : -36.,
		11.f + 124.f * Tuck * Scale - ContentionUnitArt::VaultLiftCm * Weight);
	PlaceLimb(Pose, Bone(Pose, bLead ? TEXT("foot_r") : TEXT("foot_l")), Aim,
		FVector(bLead ? -0.65 : 0.65, 1., 0.), Contact);
}

// The bracing palm and leading boot aim at fixed places on the wall. Subtract
// the root's actual travel from their targets so a stopped climber doesn't pedal.
void ClimbWall(FCompactPose& Pose, const ContentionUnitArt::FWallPose& Wall)
{
	const float T = Wall.Phase;
	const auto Ease = [T](float Start, float End) { return FMath::SmoothStep(Start, End, T); };
	const float Over = Ease(0.17f, 0.40f) - Ease(0.59f, 0.79f);
	const float Sweep = Ease(0.30f, 0.49f) - Ease(0.56f, 0.81f);
	const float Load = Ease(0.f, 0.19f) - Ease(0.66f, 1.f);
	// Turn the right hip over first. Keep the chest over the bracing arm
	// instead of straightening the spine as the pelvis passes the cap.
	const auto Pelvis = Bone(Pose, TEXT("pelvis"));
	const auto Spine = Bone(Pose, TEXT("spine_01"));
	if (Pelvis.GetInt() != INDEX_NONE && Spine.GetInt() != INDEX_NONE)
	{
		RotateBone(Pose, Pelvis, FQuat(FVector::UpVector, -Wall.Turn));
		const float Lean = 0.83f * Load + 0.61f * Over + 0.55f * (Ease(0.66f, 0.85f) - Ease(0.85f, 1.f));
		RotateBone(Pose, Spine, FQuat(FVector::UpVector, -0.90 * Wall.Turn) *
			FQuat(FVector::RightVector, 0.15 * Over) * FQuat(FVector::ForwardVector, -Lean) *
			FQuat(FVector::UpVector, Wall.Turn));
		const auto Neck = Bone(Pose, TEXT("neck_01"));
		if (Neck.GetInt() != INDEX_NONE) RotateBone(Pose, Neck, FQuat(FVector::ForwardVector, 0.30 * Load));
	}
	const float Contact = Ease(0.f, 0.12f) - Ease(0.92f, 1.f);
	const float Lift = Wall.LiftCm;
	const float D = Wall.OffsetCm;
	const auto Lead = Bone(Pose, TEXT("foot_r"));
	const auto Rear = Bone(Pose, TEXT("foot_l"));
	PlaceLimb(Pose, Lead, FVector(-17. - 57. * Sweep, Wall.Lead.X - D, Wall.Lead.Y - Lift),
		FVector(-0.55, 1., 0.75 * Over), Contact);
	PlaceLimb(Pose, Rear, FVector(17. - 69. * Sweep, Wall.Rear.X - D, Wall.Rear.Y - Lift),
		FVector(0.5 - 1.4 * Over, 1. - 1.7 * Sweep, 0.95 * Over), Contact);
	// The grip comes back against the ribs. Cant the barrel down beside
	// the wall while the support hand is away from the fore-end.
	const auto Grip = Bone(Pose, TEXT("hand_r"));
	if (Grip.GetInt() != INDEX_NONE)
	{
		const float Fold = Ease(0.f, 0.16f) - Ease(0.80f, 1.f);
		PlaceLimb(Pose, Grip, FVector(-26. + 33. * Over, 12. + 26. * Over, 115. + 4. * Over), FVector(-1., -0.45, 0.), Fold);
		RotateBone(Pose, Grip, FQuat(FVector::UpVector, 0.90 * Fold) * FQuat(FVector::ForwardVector, -0.42 * Fold + 0.36 * Over));
	}
	PlaceLimb(Pose, Bone(Pose, TEXT("hand_l")), FVector(48., -10.f - D, Wall.HeightCm + 5.f - Lift),
		FVector(1., -0.5, 0.35), Wall.Support);
}

void Vault(FCompactPose& Pose, float Phase, float Scale)
{
	const float Weight = ContentionUnitArt::VaultWeight(Phase) * Scale;
	if (Weight <= 0.f) return;
	ClearWall(Pose, true, Phase, Weight, Scale);
	ClearWall(Pose, false, Phase, Weight, Scale);
	const auto Spine = Bone(Pose, TEXT("spine_01"));
	if (Spine.GetInt() != INDEX_NONE)
	{
		RotateBone(Pose, Spine, FQuat(FVector::UpVector, 0.43 * Weight) *
			FQuat(FVector::RightVector, 0.26 * Weight) * FQuat(FVector::ForwardVector, -0.5 * Weight));
	}
	// Unload the forward grip only on a high crossing. Keep the wrist over the centre
	// of the panel as the hips travel forward, then return it to the weapon before landing.
	const float Brace = FMath::SmoothStep(0.04f, 0.29f, Phase) * FMath::SmoothStep(0.12f, 0.42f, 1.f - Phase)
		* FMath::SmoothStep(0.7f, 1.f, Scale);
	if (Brace > 0.f)
	{
		const FVector Palm(35., (0.5 - Phase) * simcore::kCellSizeM * 100.,
			125.f * Scale - ContentionUnitArt::VaultLiftCm * Weight);
		PlaceLimb(Pose, Bone(Pose, TEXT("hand_l")), Palm, FVector(1., -0.6, 0.15), Brace);
	}
}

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
	if (Wall.Phase >= 0.f) ClimbWall(Output.Pose, Wall);
	else if (VaultPhase >= 0.f) Vault(Output.Pose, VaultPhase, VaultScale);
	return true;
}
