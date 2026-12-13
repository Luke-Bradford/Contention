#include "ContentionRagdoll.h"
#include "Engine/SkeletalMesh.h"
#include "Misc/AutomationTest.h"
#include "ReferenceSkeleton.h"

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

#endif
