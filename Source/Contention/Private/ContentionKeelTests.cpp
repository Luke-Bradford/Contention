#include "ContentionKeel.h"
#include "ContentionPlates.h"

#include "Misc/AutomationTest.h"

#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Units.Keel;Quit"
// -unattended -nullrhi -nosplash -log
// Codex's detached-turret ground contact (#1236; tools/art/court/KEEL.md, keel_flight.h): the compiled ring is the pinned one's
// (its sockets); a top dropped on level ground lands upright on its ring and comes to rest; its contacts are each a strike above
// ContactImpulse, at least ContactMergeTicks apart, delivered once and only when the drawn age reaches them; the frame split and a
// rewind change nothing; it rests on a slope; it stops off the map, and the release refuses no ground and a scaled mesh; the spin
// the battle's throw gives it; its contacts mark the ground through the plates' pool (ContentionPlates::FLoose::MarkTurret) only
// when seen, and the marks go with their vehicle. An inverted throw (KEEL.md: "check that case before use in battle") is reported.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionKeelTest, "Contention.Units.Keel",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace
{
using namespace ContentionKeel;

double Level(double, double)
{
	return 0.0;
}

// A slope falling to +X, 20 % (11.3 degrees).
double Slope(double X, double)
{
	return -0.2 * X;
}

// The top's mesh with its ring RingCm above the origin, level and unturned.
FTransform Mounted(double RingCm)
{
	return FTransform(FQuat::Identity, FVector(0.0, 0.0, RingCm) - TopSocket());
}

struct FRun
{
	TArray<FContact> Contacts;
	TArray<double> DeliveredAt; // the age each contact was delivered at
	FTransform End;
	FThrow::EState State = FThrow::EState::Flying;
	int32 EndTick = 0;
};

// Advances a released throw in steps of StepS up to UntilS, collecting its contacts.
void Play(FThrow& T, double StepS, double UntilS, FRun& Out, double FromS = 0.0)
{
	for (double Age = FromS; Age <= UntilS + 1e-9; Age += StepS)
	{
		TArray<FContact> Now;
		T.Advance(Age, Now);
		for (const FContact& C : Now)
		{
			Out.Contacts.Add(C);
			Out.DeliveredAt.Add(Age);
		}
	}
	Out.End = T.MeshAt(UntilS);
	Out.State = T.State();
	Out.EndTick = T.EndTick();
}

bool SameContacts(const TArray<FContact>& A, const TArray<FContact>& B)
{
	if (A.Num() != B.Num())
	{
		return false;
	}
	for (int32 I = 0; I < A.Num(); ++I)
	{
		if (A[I].Tick != B[I].Tick || A[I].Impulse != B[I].Impulse || !A[I].Point.Equals(B[I].Point, 0.0))
		{
			return false;
		}
	}
	return true;
}

FVector RingOf(const FTransform& Mesh)
{
	return Mesh.TransformPosition(TopSocket());
}
} // namespace

bool FContentionKeelTest::RunTest(const FString& Parameters)
{
	// The compiled ring is the pinned one (KEEL.md: the hull and detached Turret sockets head the file).
	TestTrue(TEXT("the ring's body socket"), BodySocket().Equals(FVector(0.0, 35.0, 187.0), 1e-9));
	TestTrue(TEXT("the ring matches its own sockets"), Matches(BodySocket(), TopSocket()));
	TestFalse(TEXT("another top's socket does not match"), Matches(BodySocket(), TopSocket() + FVector(0.0, 0.1, 0.0)));
	TestFalse(TEXT("another body's socket does not match"), Matches(BodySocket() + FVector(0.0, 0.0, 1.0), TopSocket()));

	// Dropped on level ground, moving a little and turning about the vertical: it lands upright on its ring and rests.
	const FVector Velocity(150.0, -60.0, 400.0);
	const FVector Turn(0.0, 0.0, 1.2);
	FRun Flat;
	{
		FThrow T;
		TestTrue(TEXT("released"), T.Release(Mounted(300.0), Velocity, Turn, &Level));
		Play(T, 1.0 / 60.0, 10.0, Flat);
		const FStats& S = T.Stats();
		AddInfo(FString::Printf(TEXT("level: rest at tick %d, %d contacts of %d strikes, %lld ticks, %lld ground nodes, %.2f ms, %.1f KiB"),
			Flat.EndTick, S.Contacts, S.Strikes, S.Ticks, S.GroundNodes, S.SolverSeconds * 1000.0, T.Bytes() / 1024.0));
		TestTrue(TEXT("level: rests"), Flat.State == FThrow::EState::Resting);
		TestTrue(TEXT("level: rests before the cap"), Flat.EndTick > 0 && Flat.EndTick < MaxTicks);
		TestTrue(TEXT("level: the solver stops at rest"), S.Ticks == Flat.EndTick);
	}
	TestTrue(TEXT("level: at least one contact"), Flat.Contacts.Num() >= 1);
	for (int32 I = 0; I < Flat.Contacts.Num(); ++I)
	{
		const FContact& C = Flat.Contacts[I];
		TestTrue(FString::Printf(TEXT("contact %d: above the threshold"), I), C.Impulse > ContactImpulse);
		TestTrue(FString::Printf(TEXT("contact %d: on the ground"), I), FMath::Abs(C.Point.Z) < 1.0);
		TestTrue(FString::Printf(TEXT("contact %d: the ground's normal"), I), C.Normal.Equals(FVector::UpVector, 1e-6));
		TestTrue(FString::Printf(TEXT("contact %d: delivered once the drawn age reached it"), I),
			C.Tick <= Flat.DeliveredAt[I] * Hz + 1e-6 && Flat.DeliveredAt[I] * Hz < C.Tick + Hz / 60.0 + 1.0);
		TestTrue(FString::Printf(TEXT("contact %d: force and gain in 0..1"), I),
			C.Force() > 0.0 && C.Force() <= 1.0 && C.Gain() > 0.0 && C.Gain() <= 1.0);
		if (I > 0)
		{
			TestTrue(FString::Printf(TEXT("contact %d: at least %d ticks after the last"), I, ContactMergeTicks),
				C.Tick - Flat.Contacts[I - 1].Tick >= ContactMergeTicks);
		}
	}
	{
		const FVector Ring = RingOf(Flat.End);
		const FVector Up = Flat.End.GetRotation().GetAxisZ();
		AddInfo(FString::Printf(TEXT("level: the ring rests at (%.1f, %.1f, %.2f) cm, up (%.3f, %.3f, %.3f)"), Ring.X, Ring.Y, Ring.Z,
			Up.X, Up.Y, Up.Z));
		// Upright: its lowest supports (53.5 cm under the centre, 52 cm above the ring) on the ground, so the ring just above it.
		TestTrue(TEXT("level: upright"), Up.Z > 0.95);
		TestTrue(TEXT("level: the ring just above the ground"), Ring.Z > -0.5 && Ring.Z < 10.0);
		TestTrue(TEXT("level: it moved the way it was thrown"), Ring.X > 0.0 && Ring.Y < 0.0);
	}

	// The contacts' marks (#1229's pool): a seen contact strong enough marks the soil under it with its vehicle's lifetime; an unseen
	// one makes none; retiring the vehicle drops its turret's marks and no other vehicle's.
	{
		using namespace ContentionPlates;
		// The battle's throw (#1236 Vale run: launch ~1000 cm/s up, impulses 354 and 382), so at least one strike passes MarkImpulse.
		FRun Hard;
		{
			FThrow T;
			TestTrue(TEXT("marks: released"), T.Release(Mounted(300.0), FVector(130.0, -350.0, 1000.0), Turn, &Level));
			Play(T, 1.0 / 60.0, 10.0, Hard);
		}
		FLoose Pool;
		bool bSeen = true;
		const auto Soil = [](double, double) { return FMarkGround{EGround::Soil, 0.0}; };
		const auto Height = [](double X, double Y) { return Level(X, Y); };
		const auto Seen = [&bSeen](uint64) { return bSeen; };
		const FMarkInput In{Soil, Height, Seen};
		int32 Made = 0, Strong = 0;
		for (const FContact& C : Hard.Contacts)
		{
			Strong += C.Impulse > MarkImpulse ? 1 : 0;
			Made += Pool.MarkTurret(7, 11, C.Seconds(), C.Point, C.Normal, C.Incoming, C.Impulse, In) ? 1 : 0;
		}
		AddInfo(FString::Printf(TEXT("marks: %d of %d contacts above %.0f marked"), Made, Strong, MarkImpulse));
		TestTrue(TEXT("marks: a strong contact marks"), Strong >= 1 && Made >= 1 && Made <= MarksPerPiece);
		TestEqual(TEXT("marks: each held"), Pool.Marks().Num(), Made);
		for (const FMark& M : Pool.Marks())
		{
			TestEqual(TEXT("marks: the vehicle's"), M.Lifetime, static_cast<uint64>(7));
			TestTrue(TEXT("marks: on the ground"), FMath::Abs(M.Origin.Z) < 1.0);
		}
		bSeen = false;
		const FMarkStats Before = Pool.MarkStats();
		for (const FContact& C : Hard.Contacts)
		{
			TestFalse(TEXT("marks: unseen makes none"), Pool.MarkTurret(8, 11, C.Seconds(), C.Point, C.Normal, C.Incoming, C.Impulse, In));
		}
		TestEqual(TEXT("marks: unseen counted hidden"), Pool.MarkStats().Hidden - Before.Hidden, Strong);
		bSeen = true;
		for (const FContact& C : Hard.Contacts)
		{
			Pool.MarkTurret(9, 11, C.Seconds(), C.Point + FVector(500.0, 0.0, 0.0), C.Normal, C.Incoming, C.Impulse, In);
		}
		Pool.Retire(7);
		TestEqual(TEXT("marks: retired with their vehicle, the other's kept"), Pool.Marks().Num(), Made);
		for (const FMark& M : Pool.Marks())
		{
			TestEqual(TEXT("marks: only the other vehicle's left"), M.Lifetime, static_cast<uint64>(9));
		}
	}

	// The frame split changes nothing: the same contacts, the same resting pose.
	{
		FThrow T;
		T.Release(Mounted(300.0), Velocity, Turn, &Level);
		FRun Coarse;
		Play(T, 1.0 / 23.0, 10.0, Coarse);
		TestTrue(TEXT("frame split: the same contacts"), SameContacts(Flat.Contacts, Coarse.Contacts));
		TestTrue(TEXT("frame split: the same rest"), Coarse.End.Equals(Flat.End, 0.0) && Coarse.EndTick == Flat.EndTick);
		// One long step: everything at once.
		FThrow Once;
		Once.Release(Mounted(300.0), Velocity, Turn, &Level);
		FRun Jump;
		Play(Once, 10.0, 10.0, Jump);
		TestTrue(TEXT("one step: the same contacts"), SameContacts(Flat.Contacts, Jump.Contacts));
	}

	// Offer merges a strike only into a contact not yet delivered; that is safe because a contact is delivered only once the solver is
	// ContactMergeTicks past it. Delivering each contact as early as it can be (240 Hz frames) gives the same contacts as solving
	// the whole throw first (one long step). Three throws: the Vale battle's launch and spin on level ground, the Vale slope throw on
	// the slope, and the inverted one; at least one has strikes merged, so the rule is exercised.
	{
		struct FCase
		{
			const TCHAR* Name;
			FVector Velocity, Spin;
			double (*Ground)(double, double);
		};
		const FCase Cases[] = {
			{TEXT("battle"), FVector(134.0, -350.0, 1004.0), FVector(-0.03, -1.58, -2.23), &Level},
			{TEXT("slope"), FVector(-298.0, -141.0, 1463.0), FVector(-0.04, 0.06, -4.46), &Slope},
			{TEXT("inverted"), FVector(0.0, 0.0, 1100.0), FVector(UE_DOUBLE_PI / 2.45, 0.0, 0.0), &Level},
		};
		int32 Merged = 0;
		for (const FCase& Case : Cases)
		{
			FThrow Early;
			TestTrue(FString::Printf(TEXT("merge %s: released"), Case.Name), Early.Release(Mounted(300.0), Case.Velocity, Case.Spin, Case.Ground));
			FRun Fine;
			Play(Early, 1.0 / Hz, 10.0, Fine);
			FThrow Late;
			Late.Release(Mounted(300.0), Case.Velocity, Case.Spin, Case.Ground);
			FRun Whole;
			Play(Late, 10.0, 10.0, Whole);
			AddInfo(FString::Printf(TEXT("merge %s: %d contacts of %d strikes"), Case.Name, Early.Stats().Contacts, Early.Stats().Strikes));
			Merged += Early.Stats().Strikes > Early.Stats().Contacts ? 1 : 0;
			TestTrue(FString::Printf(TEXT("merge %s: earliest delivery, the same contacts"), Case.Name), SameContacts(Fine.Contacts, Whole.Contacts));
			for (int32 I = 0; I < Fine.Contacts.Num(); ++I)
			{
				TestTrue(FString::Printf(TEXT("merge %s: contact %d delivered on its own frame"), Case.Name, I),
					Fine.DeliveredAt[I] * Hz < Fine.Contacts[I].Tick + 1.0 + 1e-6);
			}
		}
		TestTrue(TEXT("merge: some throw had strikes merged"), Merged >= 1);
	}

	// A rewind replays from the release: the same contacts again, the same rest.
	{
		FThrow T;
		T.Release(Mounted(300.0), Velocity, Turn, &Level);
		FRun First;
		Play(T, 1.0 / 60.0, 4.0, First);
		FRun Again;
		Play(T, 1.0 / 60.0, 10.0, Again, 0.25);
		TestEqual(TEXT("rewind: replayed once"), T.Stats().Replays, 1);
		TestEqual(TEXT("rewind: the counts start again"), T.Stats().Ticks, static_cast<int64>(Again.EndTick));
		TestEqual(TEXT("rewind: the contacts counted once"), T.Stats().Contacts, Again.Contacts.Num());
		TestTrue(TEXT("rewind: the same contacts"), SameContacts(Flat.Contacts, Again.Contacts));
		TestTrue(TEXT("rewind: the same rest"), Again.End.Equals(Flat.End, 0.0));
	}

	// On a slope: it rests on it (its grip holds an 11 degree slope), upright to the slope.
	{
		FThrow T;
		TestTrue(TEXT("slope: released"), T.Release(Mounted(300.0), FVector(0.0, 0.0, 300.0), FVector::ZeroVector, &Slope));
		FRun Run;
		Play(T, 1.0 / 60.0, 10.0, Run);
		const FVector Ring = RingOf(Run.End);
		const FVector Up = Run.End.GetRotation().GetAxisZ();
		const FVector Normal = FVector(0.2, 0.0, 1.0).GetSafeNormal();
		AddInfo(FString::Printf(TEXT("slope: %s at tick %d, ring %.2f cm above the slope at x %.1f, up . normal %.4f, %d contacts"),
			Run.State == FThrow::EState::Resting ? TEXT("rest") : TEXT("stop"), Run.EndTick, Ring.Z - Slope(Ring.X, Ring.Y), Ring.X,
			FVector::DotProduct(Up, Normal), Run.Contacts.Num()));
		TestTrue(TEXT("slope: rests"), Run.State == FThrow::EState::Resting);
		TestTrue(TEXT("slope: lies along the slope"), FVector::DotProduct(Up, Normal) > 0.98);
		TestTrue(TEXT("slope: the ring just above the slope"), Ring.Z - Slope(Ring.X, Ring.Y) > -0.5 && Ring.Z - Slope(Ring.X, Ring.Y) < 12.0);
		for (const FContact& C : Run.Contacts)
		{
			TestTrue(TEXT("slope: a contact's normal is the slope's"), C.Normal.Equals(Normal, 1e-6));
		}
	}

	// Off the map: the ground ends 2 m east; thrown east, it stops when a support has no ground under it.
	{
		const auto Edge = [](double X, double) { return X < 200.0 ? 0.0 : std::numeric_limits<double>::quiet_NaN(); };
		FThrow T;
		TestTrue(TEXT("edge: released"), T.Release(Mounted(300.0), FVector(800.0, 0.0, 300.0), FVector::ZeroVector, Edge));
		FRun Run;
		Play(T, 1.0 / 60.0, 10.0, Run);
		TestTrue(TEXT("edge: stops"), Run.State == FThrow::EState::Stopped && Run.EndTick > 0);
		FThrow None;
		TestFalse(TEXT("no ground: refused"), None.Release(Mounted(300.0), Velocity, Turn,
			[](double, double) { return std::numeric_limits<double>::quiet_NaN(); }));
		FThrow Scaled;
		FTransform Big = Mounted(300.0);
		Big.SetScale3D(FVector(2.0));
		TestFalse(TEXT("a scaled mesh: refused"), Scaled.Release(Big, Velocity, Turn, &Level));
		FThrow Wild;
		TestFalse(TEXT("spin past Codex's limit: refused"), Wild.Release(Mounted(300.0), Velocity, FVector(0.0, 0.0, 13.0), &Level));
	}

	// The battle throw's spin: the old arc's turn to its resting rotation over its flight.
	{
		const FVector S = Spin(FRotator(10.0, 90.0, 180.0), 1, 2.f);
		TestTrue(TEXT("spin: roll, pitch and yaw over the flight"),
			S.Equals(FVector(-UE_DOUBLE_PI, -FMath::DegreesToRadians(10.0), FMath::DegreesToRadians(450.0)) / 2.0, 1e-9));
		TestTrue(TEXT("spin: no flight, no spin"), Spin(FRotator(10.0, 90.0, 180.0), 1, 0.f).IsZero());
	}

	// Inverted (KEEL.md: "An inverted throw could land on accessories"): half a roll over a 2.45 s flight, as the old arc's
	// over-the-roof quarter of throws (TurretThrow: Rest.Roll 180) turns it.
	{
		FThrow T;
		TestTrue(TEXT("inverted: released"), T.Release(Mounted(300.0), FVector(0.0, 0.0, 1100.0), FVector(UE_DOUBLE_PI / 2.45, 0.0, 0.0), &Level));
		FRun Run;
		Play(T, 1.0 / 60.0, 10.0, Run);
		const FVector Ring = RingOf(Run.End);
		const FVector Up = Run.End.GetRotation().GetAxisZ();
		AddInfo(FString::Printf(TEXT("inverted: %s at tick %d, ring at %.1f cm, up z %.3f, %d contacts"),
			Run.State == FThrow::EState::Resting ? TEXT("rest") : TEXT("stop"), Run.EndTick, Ring.Z, Up.Z, Run.Contacts.Num()));
		TestTrue(TEXT("inverted: not flying after 10 s"), Run.State != FThrow::EState::Flying);
		TestFalse(TEXT("inverted: a finite pose"), Run.End.ContainsNaN());
	}
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
