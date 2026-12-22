#include "ContentionRagdoll.h"

#include "ReferenceSkeleton.h"

namespace ContentionRagdoll
{
namespace
{
constexpr float AirDamping = 0.995f;   // velocity kept per substep in the air
constexpr float GroundFriction = 0.6f; // share of a point's sideways velocity the ground takes per substep
constexpr float OnGroundCm = 0.5f;     // a point this close above its floor is on the ground (friction)
constexpr float KneeGiveCmPerSec = 20.f; // the knees' first push forward
constexpr float Big = 1e9f;
// The ankle's hinge (#861), as the angle between shin and foot (knee to ankle, ankle to toe; ~70 degrees standing): toes
// pointed at most ~50 degrees, the shin over the foot at most ~45, and the foot out of the leg's plane at most 25 degrees
// of roll and twist (a real ankle gives some 20-30).
constexpr float FootFlexMinDeg = 20.f;
constexpr float FootFlexMaxDeg = 115.f;
constexpr float FootSideDeg = 25.f;
constexpr float BentKneeCm = 4.f; // the knee this far off the hip-ankle line: the leg has a plane (~10 degrees of bend)

// The orientation of a frame with its X along Side and Z along Up (Up made square to Side); identity if degenerate.
FQuat Frame(const FVector& Side, const FVector& Up)
{
	const FVector X = Side.GetSafeNormal();
	const FVector Z = (Up - X * FVector::DotProduct(Up, X)).GetSafeNormal();
	if (X.IsZero() || Z.IsZero())
	{
		return FQuat::Identity;
	}
	const FVector Y = FVector::CrossProduct(Z, X);
	return FMatrix(X, Y, Z, FVector::ZeroVector).ToQuat();
}

// Delta, then the extra swing that takes the start direction (turned by Delta) onto the direction now.
FQuat Swing(const FQuat& Delta, const FVector& StartDir, const FVector& NowDir)
{
	const FVector From = Delta.RotateVector(StartDir).GetSafeNormal();
	const FVector To = NowDir.GetSafeNormal();
	if (From.IsZero() || To.IsZero())
	{
		return Delta;
	}
	return FQuat::FindBetweenNormals(From, To) * Delta;
}

// The way the knees bend: forward of the pelvis, which faces where the toes point.
FVector PelvisForward(const FVector (&P)[PointCount], float Sign)
{
	const FVector Side = P[HipL] - P[HipR];
	const FVector Up = P[Chest] - P[Pelvis];
	return (FVector::CrossProduct(Side, Up) * Sign).GetSafeNormal();
}
} // namespace

const TCHAR* PointBoneName(EPoint Point)
{
	switch (Point)
	{
	case Pelvis: return TEXT("pelvis");
	case Chest: return TEXT("spine_03"); // FRig prefers spine_05 / spine_04 when the skeleton has them
	case Neck: return TEXT("neck_01");
	case Head: return TEXT("head");
	case ShoulderL: return TEXT("upperarm_l");
	case ElbowL: return TEXT("lowerarm_l");
	case HandL: return TEXT("hand_l");
	case ShoulderR: return TEXT("upperarm_r");
	case ElbowR: return TEXT("lowerarm_r");
	case HandR: return TEXT("hand_r");
	case HipL: return TEXT("thigh_l");
	case KneeL: return TEXT("calf_l");
	case AnkleL: return TEXT("foot_l");
	case ToeL: return TEXT("ball_l");
	case HipR: return TEXT("thigh_r");
	case KneeR: return TEXT("calf_r");
	case AnkleR: return TEXT("foot_r");
	case ToeR: return TEXT("ball_r");
	default: return TEXT("");
	}
}

float ThrowReachCm(const FVector& Body)
{
	return Body.Z > 0.0 ? static_cast<float>(Body.Size2D() * 2.0 * Body.Z / GravityCmPerS2) : 0.f;
}

FBlastThrow BlastThrow(const FVector& Away, float DistM, float InnerM, float ClearCm)
{
	FBlastThrow Out;
	if (!FMath::IsFinite(DistM) || !(InnerM > 0.f) || !FMath::IsFinite(InnerM))
	{
		return Out;
	}
	const float Size = FMath::Clamp(FMath::Sqrt(InnerM / 5.f), 0.5f, 1.3f);
	const float Near = 1.f - FMath::Clamp(DistM / (ThrowInnerX * InnerM), 0.f, 1.f);
	const float Speed = Near > 0.f ? Size * FMath::Lerp(0.55f, 1.f, Near) : 0.f;
	Out.Body = Away * ThrowOutCmPerSec * Speed + FVector(0.f, 0.f, ThrowUpCmPerSec * Speed);
	const float Reach = ThrowReachCm(Out.Body);
	const float Clear = FMath::Max(0.f, ClearCm);
	if (Reach > Clear)
	{
		Out.Body.X *= Clear / Reach;
		Out.Body.Y *= Clear / Reach;
	}
	Out.Push = Away * BlastKnockCmPerSec * Size;
	return Out;
}

float PointRadius(EPoint Point)
{
	switch (Point)
	{
	case Pelvis: return 11.f;
	case Chest: return 12.f;
	case Head: return 10.f;
	case Neck:
	case ShoulderL:
	case ShoulderR: return 8.f;
	case HipL:
	case HipR:
	case KneeL:
	case KneeR: return 6.f;
	case ElbowL:
	case ElbowR:
	case AnkleL:
	case AnkleR: return 5.f;
	default: return 3.f; // hands, toes
	}
}

void FBody::Init(const FVector (&Points)[PointCount], const FVector& Velocity, const FVector& Push)
{
	Sticks.Reset();
	auto Dist = [&Points](EPoint A, EPoint B) { return FVector::Dist(Points[A], Points[B]); };
	auto Add = [this, &Dist](EPoint A, EPoint B, float MinShare, float MaxShare) {
		const float Rest = Dist(A, B);
		Sticks.Add({static_cast<uint8>(A), static_cast<uint8>(B), Rest * MinShare, MaxShare >= Big ? Big : Rest * MaxShare});
	};
	auto Rigid = [&Add](EPoint A, EPoint B) { Add(A, B, 1.f, 1.f); };
	// The hips and the shoulders are each one rigid block; the spine between them bends and twists a little.
	Rigid(Pelvis, HipL);
	Rigid(Pelvis, HipR);
	Rigid(HipL, HipR);
	Rigid(Chest, ShoulderL);
	Rigid(Chest, ShoulderR);
	Rigid(ShoulderL, ShoulderR);
	Rigid(Chest, Neck);
	Rigid(Neck, ShoulderL);
	Rigid(Neck, ShoulderR);
	Add(Pelvis, Chest, 0.9f, 1.f);
	Add(Pelvis, Neck, 0.88f, 1.02f);
	Add(HipL, ShoulderL, 0.85f, 1.05f);
	Add(HipR, ShoulderR, 0.85f, 1.05f);
	Add(HipL, ShoulderR, 0.85f, 1.05f);
	Add(HipR, ShoulderL, 0.85f, 1.05f);
	// The head on its neck: nods and turns, but not into the chest or off the shoulders.
	Rigid(Neck, Head);
	Add(Head, ShoulderL, 0.8f, 1.2f);
	Add(Head, ShoulderR, 0.8f, 1.2f);
	Add(Head, Pelvis, 0.85f, 1.02f);
	// Arms and legs: bones rigid; the elbow and knee fold, but not shut flat, and the limb stays out of the body.
	static const EPoint Limbs[][3] = {{ShoulderL, ElbowL, HandL}, {ShoulderR, ElbowR, HandR}, {HipL, KneeL, AnkleL}, {HipR, KneeR, AnkleR}};
	for (const EPoint(&Limb)[3] : Limbs)
	{
		Rigid(Limb[0], Limb[1]);
		Rigid(Limb[1], Limb[2]);
		const float Reach = Dist(Limb[0], Limb[1]) + Dist(Limb[1], Limb[2]);
		const float Now = FMath::Max(Dist(Limb[0], Limb[2]), 1.f);
		Add(Limb[0], Limb[2], 0.35f * Reach / Now, Reach / Now);
	}
	Rigid(AnkleL, ToeL);
	Rigid(AnkleR, ToeR);
	Add(KneeL, ToeL, 0.85f, 1.15f);
	Add(KneeR, ToeR, 0.85f, 1.15f);
	Add(ElbowL, Chest, 0.6f, Big);
	Add(ElbowR, Chest, 0.6f, Big);
	// The hips fold only so far from the pose he died in: a body lies out at length, not in a heap on its knees.
	Add(KneeL, Chest, 0.8f, Big);
	Add(KneeR, Chest, 0.8f, Big);
	Add(AnkleL, Chest, 0.85f, Big);
	Add(AnkleR, Chest, 0.85f, Big);
	Sticks.Add({static_cast<uint8>(KneeL), static_cast<uint8>(KneeR), 10.f, Big});
	Sticks.Add({static_cast<uint8>(AnkleL), static_cast<uint8>(AnkleR), 10.f, Big});

	for (int32 I = 0; I < PointCount; ++I)
	{
		P[I] = Points[I];
		FVector V = Velocity;
		switch (I)
		{
		case Chest:
		case Neck:
		case Head:
		case ShoulderL:
		case ShoulderR: V += Push; break;
		case Pelvis:
		case ElbowL:
		case ElbowR: V += Push * 0.5f; break;
		default: break;
		}
		Prev[I] = P[I] - V * StepSeconds;
	}
	// The knees give first: a small push forward so the legs fold the way knees do, not straight back.
	const FVector Forward = PelvisForward(P, 1.f);
	const float Sign = FVector::DotProduct(Forward, (P[ToeL] - P[AnkleL]) + (P[ToeR] - P[AnkleR])) >= 0.f ? 1.f : -1.f;
	Prev[KneeL] -= Forward * Sign * KneeGiveCmPerSec * StepSeconds;
	Prev[KneeR] -= Forward * Sign * KneeGiveCmPerSec * StepSeconds;
	Accumulated = StillFor = Age = 0.f;
	bSettled = false;
}

void FBody::Advance(float DeltaSeconds, const FGround& Ground)
{
	if (bSettled)
	{
		return;
	}
	Accumulated = FMath::Min(Accumulated + FMath::Max(0.f, DeltaSeconds), StepSeconds * MaxStepsPerFrame);
	while (Accumulated >= StepSeconds && !bSettled)
	{
		Accumulated -= StepSeconds;
		Step(Ground);
	}
}

void FBody::Step(const FGround& Ground)
{
	const FVector Gravity(0.f, 0.f, -GravityCmPerS2 * StepSeconds * StepSeconds);
	for (int32 I = 0; I < PointCount; ++I)
	{
		const FVector Velocity = (P[I] - Prev[I]) * AirDamping;
		Prev[I] = P[I];
		P[I] += Velocity + Gravity;
	}
	// The forward the knees bend toward, from the toes (fixed per step: the hinge pass uses it).
	const FVector Ahead = (P[ToeL] - P[AnkleL]) + (P[ToeR] - P[AnkleR]);
	const FVector Raw = PelvisForward(P, 1.f);
	const FVector Forward = FVector::DotProduct(Raw, Ahead) >= 0.f ? Raw : -Raw;
	for (int32 Pass = 0; Pass < Iterations; ++Pass)
	{
		for (const FStick& S : Sticks)
		{
			const FVector D = P[S.B] - P[S.A];
			const float Len = D.Size();
			if (Len < UE_KINDA_SMALL_NUMBER)
			{
				continue;
			}
			const float Want = FMath::Clamp(Len, S.Min, S.Max);
			if (Want == Len)
			{
				continue;
			}
			const FVector Fix = D * (0.5f * (Len - Want) / Len);
			P[S.A] += Fix;
			P[S.B] -= Fix;
		}
		// Knees: a knee behind the line from hip to ankle (bending backward) is pushed back onto it, the hip and ankle
		// taking the other half of the push (momentum kept: a one-sided fix would drive the body along the ground).
		static const EPoint Legs[][3] = {{HipL, KneeL, AnkleL}, {HipR, KneeR, AnkleR}};
		for (const EPoint(&Leg)[3] : Legs)
		{
			const FVector Axis = (P[Leg[2]] - P[Leg[0]]).GetSafeNormal();
			const FVector Off = P[Leg[1]] - (P[Leg[0]] + P[Leg[2]]) * 0.5f;
			const float Behind = FVector::DotProduct(Off - Axis * FVector::DotProduct(Off, Axis), Forward);
			if (Behind < 0.f)
			{
				const FVector Fix = Forward * -Behind;
				P[Leg[1]] += Fix * 0.5f;
				P[Leg[0]] -= Fix * 0.25f;
				P[Leg[2]] -= Fix * 0.25f;
			}
		}
		// The ground: no point below it (by its radius).
		for (int32 I = 0; I < PointCount; ++I)
		{
			P[I].Z = FMath::Max(P[I].Z, Ground.HeightAt(P[I].X, P[I].Y) + PointRadius(static_cast<EPoint>(I)));
		}
		// Ankles (#861), after the ground so the ground cannot undo them: the toe stays on the ankle's hinge, pointing the
		// way the knee does (out of the leg's plane by at most FootSideDeg), the ankle neither folded flat nor bent over
		// the foot. The toe moves; where that puts it under the ground, the whole foot comes up (a toe dug in props the
		// leg). The stick to the ankle alone let the foot swing round in any direction, and a boot rolled sideways or
		// turned back behind the shin read as a broken ankle.
		static const EPoint Feet[][4] = {{HipL, KneeL, AnkleL, ToeL}, {HipR, KneeR, AnkleR, ToeR}};
		for (const EPoint(&Leg)[4] : Feet)
		{
			const FVector Shin = (P[Leg[2]] - P[Leg[1]]).GetSafeNormal();
			const FVector Axis = (P[Leg[2]] - P[Leg[0]]).GetSafeNormal();
			const FVector KneeOff = P[Leg[1]] - P[Leg[0]];
			const FVector KneeOut = KneeOff - Axis * FVector::DotProduct(KneeOff, Axis);
			const FVector Toward = KneeOut.Size() > BentKneeCm ? KneeOut : Forward; // a straight leg: the body's forward
			const FVector KneeWay = (Toward - Shin * FVector::DotProduct(Toward, Shin)).GetSafeNormal();
			const FVector D = P[Leg[3]] - P[Leg[2]];
			const float Len = D.Size();
			if (Shin.IsZero() || KneeWay.IsZero() || Len < UE_KINDA_SMALL_NUMBER)
			{
				continue;
			}
			const FVector Side = FVector::CrossProduct(Shin, KneeWay);
			const float Flex = FMath::Acos(FMath::Clamp(FVector::DotProduct(D, Shin) / Len, -1.f, 1.f));
			const float Turn = FMath::Atan2(FVector::DotProduct(D, Side), FVector::DotProduct(D, KneeWay));
			const float FlexOk = FMath::Clamp(Flex, FMath::DegreesToRadians(FootFlexMinDeg), FMath::DegreesToRadians(FootFlexMaxDeg));
			const float TurnOk = FMath::Clamp(Turn, -FMath::DegreesToRadians(FootSideDeg), FMath::DegreesToRadians(FootSideDeg));
			if (FlexOk != Flex || TurnOk != Turn)
			{
				P[Leg[3]] = P[Leg[2]] +
							(Shin * FMath::Cos(FlexOk) + (KneeWay * FMath::Cos(TurnOk) + Side * FMath::Sin(TurnOk)) * FMath::Sin(FlexOk)) * Len;
				const float Under = Ground.HeightAt(P[Leg[3]].X, P[Leg[3]].Y) + PointRadius(Leg[3]) - P[Leg[3]].Z;
				if (Under > 0.f)
				{
					P[Leg[3]].Z += Under;
					P[Leg[2]].Z += Under;
				}
			}
		}
	}
	// A point on the ground loses most of its sideways speed.
	for (int32 I = 0; I < PointCount; ++I)
	{
		if (P[I].Z <= Ground.HeightAt(P[I].X, P[I].Y) + PointRadius(static_cast<EPoint>(I)) + OnGroundCm)
		{
			Prev[I].X = FMath::Lerp(Prev[I].X, P[I].X, GroundFriction);
			Prev[I].Y = FMath::Lerp(Prev[I].Y, P[I].Y, GroundFriction);
		}
	}
	float Moved = 0.f;
	for (int32 I = 0; I < PointCount; ++I)
	{
		Moved = FMath::Max(Moved, FVector::DistSquared(P[I], Prev[I]));
	}
	Age += StepSeconds;
	StillFor = Moved < StillCm * StillCm ? StillFor + StepSeconds : 0.f;
	bSettled = StillFor >= SettleSeconds || Age >= MaxSeconds;
}

FRig::FRig()
{
	for (int32& B : PointBone)
	{
		B = INDEX_NONE;
	}
}

void FRig::Build(const FReferenceSkeleton& Skeleton)
{
	bValid = false;
	SpineBetween.Reset();
	const int32 Num = Skeleton.GetNum();
	Parent.SetNumUninitialized(Num);
	for (int32 B = 0; B < Num; ++B)
	{
		Parent[B] = Skeleton.GetParentIndex(B);
	}
	for (int32 I = 0; I < PointCount; ++I)
	{
		PointBone[I] = Skeleton.FindBoneIndex(FName(PointBoneName(static_cast<EPoint>(I))));
	}
	for (const TCHAR* Upper : {TEXT("spine_05"), TEXT("spine_04")})
	{
		const int32 B = Skeleton.FindBoneIndex(FName(Upper));
		if (B != INDEX_NONE)
		{
			PointBone[Chest] = B;
			break;
		}
	}
	for (int32 I = 0; I < PointCount; ++I)
	{
		if (PointBone[I] == INDEX_NONE)
		{
			return;
		}
	}
	// The spine bones between pelvis and chest; the chest must hang under the pelvis.
	for (int32 B = Parent[PointBone[Chest]]; B != PointBone[Pelvis]; B = Parent[B])
	{
		if (B == INDEX_NONE)
		{
			SpineBetween.Reset();
			return;
		}
		SpineBetween.Insert(B, 0);
	}
	bValid = true;
}

void SolvePose(const FRig& Rig, const TArray<FTransform>& Start, const FVector (&StartPoints)[PointCount],
	const FVector (&Points)[PointCount], TArray<FTransform>& OutLocal)
{
	const int32 Num = Rig.Parent.Num();
	if (!Rig.IsValid() || Start.Num() != Num)
	{
		return;
	}
	const FVector(&S)[PointCount] = StartPoints;
	const FVector(&N)[PointCount] = Points;
	TArray<FQuat> Delta;
	Delta.Init(FQuat::Identity, Num);
	TArray<bool> Driven;
	Driven.Init(false, Num);
	auto Drive = [&](EPoint Point, const FQuat& D) {
		Delta[Rig.PointBone[Point]] = D;
		Driven[Rig.PointBone[Point]] = true;
	};
	const FQuat Hips = Frame(N[HipL] - N[HipR], N[Chest] - N[Pelvis]) * Frame(S[HipL] - S[HipR], S[Chest] - S[Pelvis]).Inverse();
	const FQuat Shoulders = Frame(N[ShoulderL] - N[ShoulderR], N[Neck] - N[Chest]) *
							Frame(S[ShoulderL] - S[ShoulderR], S[Neck] - S[Chest]).Inverse();
	Drive(Pelvis, Hips);
	Drive(Chest, Shoulders);
	for (int32 I = 0; I < Rig.SpineBetween.Num(); ++I)
	{
		Delta[Rig.SpineBetween[I]] = FQuat::Slerp(Hips, Shoulders, static_cast<float>(I + 1) / (Rig.SpineBetween.Num() + 1));
		Driven[Rig.SpineBetween[I]] = true;
	}
	const FQuat HeadTurn = Swing(Shoulders, S[Head] - S[Neck], N[Head] - N[Neck]);
	Drive(Neck, HeadTurn);
	Drive(Head, HeadTurn);
	static const EPoint Limbs[][4] = {
		{ShoulderL, ElbowL, HandL, Chest}, {ShoulderR, ElbowR, HandR, Chest}, {HipL, KneeL, AnkleL, Pelvis}, {HipR, KneeR, AnkleR, Pelvis}};
	for (const EPoint(&Limb)[4] : Limbs)
	{
		const FQuat Base = Limb[3] == Chest ? Shoulders : Hips;
		const FQuat Upper = Swing(Base, S[Limb[1]] - S[Limb[0]], N[Limb[1]] - N[Limb[0]]);
		const FQuat Lower = Swing(Upper, S[Limb[2]] - S[Limb[1]], N[Limb[2]] - N[Limb[1]]);
		Drive(Limb[0], Upper);
		Drive(Limb[1], Lower);
		Drive(Limb[2], Lower); // the hand follows the forearm; the foot is turned below
	}
	static const EPoint Feet[][2] = {{AnkleL, ToeL}, {AnkleR, ToeR}};
	for (const EPoint(&Foot)[2] : Feet)
	{
		Drive(Foot[0], Swing(Delta[Rig.PointBone[Foot[0]]], S[Foot[1]] - S[Foot[0]], N[Foot[1]] - N[Foot[0]]));
	}

	TArray<FTransform> Now;
	Now.SetNum(Num);
	OutLocal.SetNum(Num);
	const int32 PelvisBone = Rig.PointBone[Pelvis];
	for (int32 B = 0; B < Num; ++B)
	{
		const int32 P = Rig.Parent[B];
		if (P == INDEX_NONE)
		{
			Now[B] = Start[B];
			OutLocal[B] = Start[B];
			continue;
		}
		// Undriven bones keep their place under the parent; driven ones take the turn on their start rotation.
		FTransform T = Start[B].GetRelativeTransform(Start[P]) * Now[P];
		if (Driven[B])
		{
			T.SetRotation((Delta[B] * Start[B].GetRotation()).GetNormalized());
		}
		if (B == PelvisBone)
		{
			T.SetTranslation(N[Pelvis]);
		}
		Now[B] = T;
		OutLocal[B] = T.GetRelativeTransform(Now[P]);
	}
}
} // namespace ContentionRagdoll
