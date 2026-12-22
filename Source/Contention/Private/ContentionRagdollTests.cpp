#include "ContentionRagdoll.h"
#include "Engine/SkeletalMesh.h"
#include "Misc/AutomationTest.h"
#include "ReferenceSkeleton.h"
#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Ragdoll;Quit"
// -unattended -nullrhi -nosplash -log

using namespace ContentionRagdoll;

namespace
{
// A man standing at the origin facing +X (cm, world): roughly the soldier model's joints.
void Standing(FVector (&P)[PointCount])
{
	P[Pelvis] = FVector(0, 0, 94);
	P[Chest] = FVector(0, 0, 125);
	P[Neck] = FVector(0, 0, 150);
	P[Head] = FVector(2, 0, 160);
	P[ShoulderL] = FVector(0, 18, 140);
	P[ElbowL] = FVector(8, 24, 115);
	P[HandL] = FVector(30, 12, 108);
	P[ShoulderR] = FVector(0, -18, 140);
	P[ElbowR] = FVector(6, -26, 115);
	P[HandR] = FVector(25, -10, 105);
	P[HipL] = FVector(0, 11, 93);
	P[KneeL] = FVector(3, 13, 50);
	P[AnkleL] = FVector(0, 15, 7);
	P[ToeL] = FVector(13, 15, 1);
	P[HipR] = FVector(0, -11, 93);
	P[KneeR] = FVector(3, -13, 50);
	P[AnkleR] = FVector(0, -15, 7);
	P[ToeR] = FVector(13, -15, 1);
}

bool AllFinite(const FBody& B)
{
	for (const FVector& V : B.P)
	{
		if (V.ContainsNaN())
		{
			return false;
		}
	}
	return true;
}

// Falls for up to Seconds at 30 fps; returns how long it took to settle (or Seconds).
float Fall(FBody& B, const FGround& G, float Seconds)
{
	float T = 0.f;
	while (T < Seconds && !B.bSettled)
	{
		B.Advance(1.f / 30.f, G);
		T += 1.f / 30.f;
	}
	return T;
}

// Component space of every bone of the reference pose (parents come before children).
TArray<FTransform> ComponentSpace(const FReferenceSkeleton& Skeleton, const TArray<FTransform>& Local)
{
	TArray<FTransform> Out;
	Out.SetNum(Local.Num());
	for (int32 B = 0; B < Local.Num(); ++B)
	{
		const int32 P = Skeleton.GetParentIndex(B);
		Out[B] = P == INDEX_NONE ? Local[B] : Local[B] * Out[P];
	}
	return Out;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionRagdollFallTest, "Contention.Ragdoll.Fall",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionRagdollFallTest::RunTest(const FString&)
{
	// #818: a man shot from behind (pushed toward +X) falls onto flat ground, ends lying, settles and stays.
	FVector Start[PointCount];
	Standing(Start);
	FBody Body;
	Body.Init(Start, FVector::ZeroVector, FVector(160, 0, 0));
	const FGround Flat;
	const float Took = Fall(Body, Flat, 10.f);
	TestTrue(TEXT("no NaN"), AllFinite(Body));
	TestTrue(TEXT("settled"), Body.bSettled);
	TestTrue(TEXT("settled within the cap"), Took <= MaxSeconds + 0.1f);
	TestTrue(TEXT("lying: the pelvis is down"), Body.P[Pelvis].Z < 30.f);
	TestTrue(TEXT("lying: the head is down"), Body.P[Head].Z < 35.f);
	TestTrue(TEXT("fell the way he was pushed"), Body.P[Head].X > 40.f);
	TestTrue(TEXT("stayed near where he stood"), FVector2D(Body.P[Pelvis]).Size() < 150.f);
	const FVector Feet = (Body.P[AnkleL] + Body.P[AnkleR]) * 0.5f;
	TestTrue(TEXT("lies at length, not in a heap"), FVector2D(Body.P[Head] - Feet).Size() > 110.f);
	for (int32 I = 0; I < PointCount; ++I)
	{
		TestTrue(FString::Printf(TEXT("point %d not under the ground"), I),
			Body.P[I].Z >= PointRadius(static_cast<EPoint>(I)) - 0.5f);
	}
	// The bones kept their lengths.
	TestTrue(TEXT("thigh length kept"),
		FMath::IsNearlyEqual(FVector::Dist(Body.P[HipL], Body.P[KneeL]), FVector::Dist(Start[HipL], Start[KneeL]), 2.0));
	TestTrue(TEXT("forearm length kept"),
		FMath::IsNearlyEqual(FVector::Dist(Body.P[ElbowR], Body.P[HandR]), FVector::Dist(Start[ElbowR], Start[HandR]), 2.0));
	// Settled: nothing moves again.
	FVector Lying[PointCount];
	FMemory::Memcpy(Lying, Body.P, sizeof(Lying));
	Body.Advance(1.f, Flat);
	bool bStill = true;
	for (int32 I = 0; I < PointCount; ++I)
	{
		bStill &= Body.P[I] == Lying[I];
	}
	TestTrue(TEXT("a settled body never moves"), bStill);

	// Pushed the other way, he falls the other way.
	FBody Back;
	Back.Init(Start, FVector::ZeroVector, FVector(-160, 0, 0));
	Fall(Back, Flat, 10.f);
	TestTrue(TEXT("pushed back, falls back"), Back.P[Head].X < -40.f);

	// On a slope and raised off it (a man at a window): no point ends under the slope.
	FGround Slope;
	Slope.Origin = FVector(0, 0, -300);
	Slope.SlopeX = 0.2f;
	FBody High;
	High.Init(Start, FVector(50, 0, 0), FVector(0, 160, 0));
	Fall(High, Slope, 10.f);
	TestTrue(TEXT("slope: settled"), High.bSettled);
	bool bAbove = AllFinite(High);
	for (int32 I = 0; I < PointCount; ++I)
	{
		bAbove &= High.P[I].Z >= Slope.HeightAt(High.P[I].X, High.P[I].Y) + PointRadius(static_cast<EPoint>(I)) - 1.f;
	}
	TestTrue(TEXT("slope: every point on or above the ground"), bAbove);
	TestTrue(TEXT("slope: came down from the window"), High.P[Pelvis].Z < Slope.HeightAt(High.P[Pelvis].X, High.P[Pelvis].Y) + 40.f);

	// A heavy round throws him up first.
	FBody Thrown;
	Thrown.Init(Start, FVector::ZeroVector, FVector(450, 0, 300));
	Thrown.Advance(0.1f, Flat);
	TestTrue(TEXT("thrown: the chest rises at first"), Thrown.P[Chest].Z > Start[Chest].Z);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionRagdollBlastThrowTest, "Contention.Ragdoll.BlastThrow",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionRagdollBlastThrowTest::RunTest(const FString&)
{
	// #1345: a 120 mm round (inner_m 5): thrown away from the blast, hardest beside it; past twice inner_m only knocked over.
	const FVector East(1, 0, 0);
	constexpr float Open = 1000.f;
	const FBlastThrow Beside = BlastThrow(East, 1.f, 5.f, Open);
	const FBlastThrow Edge = BlastThrow(East, 9.f, 5.f, Open);
	const FBlastThrow Far = BlastThrow(East, 10.f, 5.f, Open);
	TestTrue(TEXT("beside it: off the ground, away"), Beside.Body.X > 0.0 && Beside.Body.Z > 0.0 && Beside.Body.Y == 0.0);
	TestTrue(TEXT("nearer is harder"), Beside.Body.X > Edge.Body.X && Edge.Body.X > 0.0);
	TestTrue(TEXT("past twice inner_m he stays on the ground"), Far.Body.IsZero());
	TestTrue(TEXT("but is knocked away from the blast"), Far.Push.X > 0.0 && Far.Push.Z == 0.0);
	TestTrue(TEXT("a grenade throws less than a mortar round"), BlastThrow(East, 0.5f, 1.f, Open).Body.X < Beside.Body.X);
	// A wall 1 m off: up as before, along the ground no further than the wall.
	const FBlastThrow Wall = BlastThrow(East, 1.f, 5.f, 100.f);
	TestEqual(TEXT("the wall stops the throw"), ThrowReachCm(Wall.Body), 100.f, 0.1f);
	TestEqual(TEXT("not the lift"), Wall.Body.Z, Beside.Body.Z);
	TestTrue(TEXT("no room: straight up"), BlastThrow(East, 1.f, 5.f, 0.f).Body.X == 0.0);
	const float NaN = std::numeric_limits<float>::quiet_NaN();
	TestTrue(TEXT("no blast radius: nothing"), BlastThrow(East, 1.f, 0.f, Open).Push.IsZero());
	TestTrue(TEXT("NaN distance: nothing"), BlastThrow(East, NaN, 5.f, Open).Body.IsZero());

	// The body itself: it lands about where the throw says, settles and stays whole.
	FVector Start[PointCount];
	Standing(Start);
	FBody Body;
	Body.Init(Start, Beside.Body, Beside.Push);
	const FGround Flat;
	float Highest = 0.f;
	for (int32 I = 0; I < 300 && !Body.bSettled; ++I)
	{
		Body.Advance(1.f / 30.f, Flat);
		Highest = FMath::Max(Highest, static_cast<float>(FMath::Min(Body.P[AnkleL].Z, Body.P[AnkleR].Z)));
	}
	TestTrue(TEXT("no NaN"), AllFinite(Body));
	TestTrue(TEXT("both feet left the ground"), Highest > 30.f);
	TestTrue(TEXT("settled"), Body.bSettled);
	TestTrue(FString::Printf(TEXT("thrown metres, not tens of metres (%.0f cm)"), Body.P[Pelvis].X),
		Body.P[Pelvis].X > 200.0 && Body.P[Pelvis].X < 800.0);
	TestTrue(TEXT("lying"), Body.P[Chest].Z < 45.0 && Body.P[Pelvis].Z < 45.0);

	// A wounded man knocked down: all ragdoll while he falls, all clip at the end, never a step between.
	TestEqual(TEXT("falling"), KnockWeight(KnockFallS), 1.f);
	TestEqual(TEXT("half way back"), KnockWeight(KnockFallS + 0.5f * KnockEaseS), 0.5f, 0.001f);
	TestEqual(TEXT("his clip"), KnockWeight(KnockFallS + KnockEaseS), 0.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionRagdollPoseTest, "Contention.Ragdoll.Pose",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionRagdollPoseTest::RunTest(const FString&)
{
	// #818: the bones follow the points, on the soldier model (100x root scale) and on the template mannequin.
	const TCHAR* Meshes[] = {TEXT("/Game/Units/Soldiers/SK_Soldier_adc_0.SK_Soldier_adc_0"),
		TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple")};
	int32 Checked = 0;
	for (const TCHAR* Path : Meshes)
	{
		const USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, Path, nullptr, LOAD_NoWarn);
		if (!Mesh)
		{
			continue;
		}
		++Checked;
		const FReferenceSkeleton& Skeleton = Mesh->GetRefSkeleton();
		FRig Rig;
		Rig.Build(Skeleton);
		if (!TestTrue(FString::Printf(TEXT("%s: every ragdoll bone found"), Path), Rig.IsValid()))
		{
			continue;
		}
		const TArray<FTransform>& RefLocal = Skeleton.GetRefBonePose();
		const TArray<FTransform> Start = ComponentSpace(Skeleton, RefLocal);
		FVector StartPoints[PointCount];
		for (int32 I = 0; I < PointCount; ++I)
		{
			StartPoints[I] = Start[Rig.PointBone[I]].GetLocation();
		}
		// Points where they started: the pose is the start pose.
		TArray<FTransform> Local;
		SolvePose(Rig, Start, StartPoints, StartPoints, Local);
		const TArray<FTransform> Same = ComponentSpace(Skeleton, Local);
		float Worst = 0.f;
		for (int32 B = 0; B < Same.Num(); ++B)
		{
			Worst = FMath::Max(Worst, FVector::Dist(Same[B].GetLocation(), Start[B].GetLocation()));
		}
		TestTrue(FString::Printf(TEXT("%s: unchanged points keep the pose (worst bone %.2f cm)"), Path, Worst), Worst < 0.5f);

		// The whole body laid flat (turned 90 degrees about the pelvis, face down) and moved: every point's bone ends near
		// its point.
		const FQuat Lay(FVector::YAxisVector, FMath::DegreesToRadians(90.f));
		const FVector Pivot = StartPoints[Pelvis];
		const FVector Move(40.f, -20.f, -70.f);
		FVector Points[PointCount];
		for (int32 I = 0; I < PointCount; ++I)
		{
			Points[I] = Pivot + Lay.RotateVector(StartPoints[I] - Pivot) + Move;
		}
		SolvePose(Rig, Start, StartPoints, Points, Local);
		const TArray<FTransform> Laid = ComponentSpace(Skeleton, Local);
		Worst = 0.f;
		for (int32 I = 0; I < PointCount; ++I)
		{
			Worst = FMath::Max(Worst, FVector::Dist(Laid[Rig.PointBone[I]].GetLocation(), Points[I]));
		}
		TestTrue(FString::Printf(TEXT("%s: laid flat, every bone on its point (worst %.2f cm)"), Path, Worst), Worst < 1.f);

		// A bent knee and a raised arm: the limb bones aim at the moved points.
		FMemory::Memcpy(Points, StartPoints, sizeof(Points));
		const FVector Thigh = StartPoints[KneeL] - StartPoints[HipL];
		const FQuat Raise(FVector::XAxisVector, FMath::DegreesToRadians(70.f));
		Points[KneeL] = StartPoints[HipL] + Raise.RotateVector(Thigh);
		Points[AnkleL] = Points[KneeL] + (StartPoints[AnkleL] - StartPoints[KneeL]);
		Points[ToeL] = Points[AnkleL] + (StartPoints[ToeL] - StartPoints[AnkleL]);
		SolvePose(Rig, Start, StartPoints, Points, Local);
		const TArray<FTransform> Bent = ComponentSpace(Skeleton, Local);
		TestTrue(FString::Printf(TEXT("%s: knee follows its point"), Path),
			FVector::Dist(Bent[Rig.PointBone[KneeL]].GetLocation(), Points[KneeL]) < 1.f);
		TestTrue(FString::Printf(TEXT("%s: the other leg stays"), Path),
			FVector::Dist(Bent[Rig.PointBone[KneeR]].GetLocation(), StartPoints[KneeR]) < 0.5f);
	}
	if (Checked == 0)
	{
		AddWarning(TEXT("no soldier or mannequin mesh (Content/ not linked): pose solve not checked"));
	}
	return true;
}

namespace
{
// #861: how a foot sits on its shin, for a bent leg: the toe's angle out of the leg's plane (hip, knee, ankle) and its
// share pointing the way the knee does, square to the shin (negative: the foot turned back behind the shin; a foot
// pointed along the shin is 0); bBent false for a straight leg.
struct FFootLie
{
	bool bBent = false;
	float OffPlaneDeg = 0.f;
	float Ahead = 1.f;
	float FlexDeg = 0.f; // shin to foot, as tools/unreal/foot_rules.py: ~70 standing
};

FFootLie FootLie(const FBody& B, EPoint Hip, EPoint Knee, EPoint Ankle, EPoint Toe)
{
	FFootLie Out;
	const FVector Shin = B.P[Ankle] - B.P[Knee];
	const FVector Foot = (B.P[Toe] - B.P[Ankle]).GetSafeNormal();
	Out.FlexDeg = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Shin.GetSafeNormal(), Foot), -1.f, 1.f)));
	const FVector Axis = (B.P[Ankle] - B.P[Hip]).GetSafeNormal();
	const FVector Off = B.P[Knee] - B.P[Hip];
	const FVector KneeOut = Off - Axis * FVector::DotProduct(Off, Axis);
	if (KneeOut.Size() < 4.f) // under ~10 degrees of bend: no plane to measure in
	{
		return Out;
	}
	const FVector Normal = FVector::CrossProduct(B.P[Knee] - B.P[Hip], Shin).GetSafeNormal();
	Out.OffPlaneDeg = FMath::RadiansToDegrees(FMath::Asin(FMath::Min(1.f, FMath::Abs(FVector::DotProduct(Foot, Normal)))));
	const FVector ShinDir = Shin.GetSafeNormal();
	Out.Ahead = FVector::DotProduct(Foot, (KneeOut - ShinDir * FVector::DotProduct(KneeOut, ShinDir)).GetSafeNormal());
	Out.bBent = true;
	return Out;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionRagdollFeetTest, "Contention.Ragdoll.Feet",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionRagdollFeetTest::RunTest(const FString&)
{
	// #861 ("troops look like they had broken ankles"): while a body falls and once it lies, each foot stays on its ankle's
	// hinge: near the leg's plane, pointing the way the knee does, the ankle neither folded flat nor bent over. Pushed
	// from eight sides, lightly and hard, on flat ground and on a slope.
	constexpr float MaxOffPlaneDeg = 40.f; // a real ankle gives some 20-30 degrees of roll and twist
	constexpr float MinFlexDeg = 15.f;     // toes pointed fully: ~55 degrees from standing
	constexpr float MaxFlexDeg = 125.f;    // shin bent over the foot: ~50 degrees from standing
	constexpr float MinAhead = 0.2f;       // the foot's share pointing the knee's way (0.31 measured, #861)
	FVector Start[PointCount];
	Standing(Start);
	FGround Slope;
	Slope.SlopeY = 0.15f;
	static const EPoint Legs[][4] = {{HipL, KneeL, AnkleL, ToeL}, {HipR, KneeR, AnkleR, ToeR}};
	float WorstOff = 0.f, WorstAhead = 1.f, MinFlex = 180.f, MaxFlex = 0.f;
	int32 BentSamples = 0; // frames where a leg had a plane: the off-plane and ahead checks saw something
	for (const FGround& G : {FGround(), Slope})
	{
		for (int32 Dir = 0; Dir < 8; ++Dir)
		{
			for (const float Speed : {160.f, 450.f})
			{
				const float A = Dir * UE_PI / 4.f;
				FBody B;
				B.Init(Start, FVector::ZeroVector, FVector(FMath::Cos(A), FMath::Sin(A), Speed > 200.f ? 0.4f : 0.f) * Speed);
				for (float T = 0.f; T < 10.f && !B.bSettled; T += 1.f / 30.f)
				{
					B.Advance(1.f / 30.f, G);
					for (const EPoint(&L)[4] : Legs)
					{
						const FFootLie F = FootLie(B, L[0], L[1], L[2], L[3]);
						MinFlex = FMath::Min(MinFlex, F.FlexDeg);
						MaxFlex = FMath::Max(MaxFlex, F.FlexDeg);
						if (F.bBent)
						{
							WorstOff = FMath::Max(WorstOff, F.OffPlaneDeg);
							WorstAhead = FMath::Min(WorstAhead, F.Ahead);
							++BentSamples;
						}
					}
				}
				TestTrue(FString::Printf(TEXT("settled (push %d, %.0f cm/s)"), Dir, Speed), B.bSettled);
			}
		}
	}
	AddInfo(FString::Printf(TEXT("feet: %d bent-leg samples, off the leg's plane up to %.1f deg, ahead share down to %.2f, flex %.1f-%.1f deg"),
		BentSamples, WorstOff, WorstAhead, MinFlex, MaxFlex));
	TestTrue(TEXT("the legs bent (the hinge checks measured something)"), BentSamples > 0);
	TestTrue(TEXT("no foot turned off its hinge"), WorstOff <= MaxOffPlaneDeg);
	TestTrue(TEXT("no foot turned back toward the shin"), WorstAhead >= MinAhead);
	TestTrue(TEXT("no ankle folded flat"), MinFlex >= MinFlexDeg);
	TestTrue(TEXT("no ankle bent over"), MaxFlex <= MaxFlexDeg);
	return true;
}

#endif
