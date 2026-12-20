#include "ContentionKeel.h"

#include "HAL/PlatformTime.h"

#include <limits>

// Codex's turret solver as he ships it (tools/art/court/keel_flight.h and door_flight.h, Contention.Build.cs adds the folder), and
// his ring table (Private/Court/keel_ring.inl, tools/unreal/keel_table.py). Only this file includes them.
#include "keel_flight.h"

namespace
{
#include "keel_ring.inl"

using CourtDoor::Frame;
using CourtDoor::Pose;
using CourtDoor::TurretFlight;
using CourtDoor::Vec;

static_assert(ContentionKeel::Hz == 240, "keel_flight.h: TurretFlight ticks at 240 Hz");
static_assert(KeelRingCount <= CourtDoor::Turret::capacity, "the ring fits Codex's Turret");

Vec ToVec(const FVector& V)
{
	return {V.X, V.Y, V.Z};
}

FVector ToF(const Vec& V)
{
	return FVector(V.x, V.y, V.z);
}

FVector Row(const double (&V)[3])
{
	return FVector(V[0], V[1], V[2]);
}

// Codex's Turret from the ring table, built once (about 23 kB).
const CourtDoor::Turret& Ring()
{
	static const CourtDoor::Turret Body = [] {
		CourtDoor::Turret T;
		T.count = KeelRingCount;
		T.centre = ToVec(Row(KeelRingCentre));
		T.inverse = ToVec(Row(KeelRingInverse));
		for (int32 I = 0; I < KeelRingCount; ++I)
		{
			T.points[I] = ToVec(Row(KeelRingPoints[I]));
		}
		return T;
	}();
	return Body;
}

// A frame's rotation as a quaternion (its axes are the images of the mesh's X, Y and Z).
FQuat QuatOf(const Frame& F)
{
	FQuat Q(FMatrix(ToF(F.x), ToF(F.y), ToF(F.z), FVector::ZeroVector));
	Q.Normalize();
	return Q;
}

constexpr double NaN = std::numeric_limits<double>::quiet_NaN();
constexpr int32 PoseRing = 64; // poses kept: the drawn tick to the solver's, Lookahead + 1 apart, with room
static_assert(PoseRing > ContentionKeel::Lookahead + 2, "the pose ring holds the drawn pose and the solver's");
constexpr int32 BlockCells = 4; // the above() test's squares: 4 x 4 lattice cells (1 m)
// The squares' highest nodes are kept in a dense window of RoofWindow x RoofWindow squares around the release point (32 kB): every
// support asks once a tick, so a hash lookup there cost most of the solver's time. Squares outside it use the map.
constexpr int32 RoofWindow = 64;
constexpr double Unread = std::numeric_limits<double>::infinity(); // a window square not read yet
} // namespace

namespace ContentionKeel
{
FVector BodySocket()
{
	return Row(KeelRingHullSocket);
}

FVector TopSocket()
{
	return Row(KeelRingTopSocket);
}

bool Matches(const FVector& BodySocketCm, const FVector& TopSocketCm)
{
	return BodySocketCm.Equals(BodySocket(), 0.05) && TopSocketCm.Equals(TopSocket(), 0.05);
}

FVector Spin(const FRotator& Rest, int32 Turns, float FlightS)
{
	if (!(FlightS > 0.f) || !FMath::IsFinite(FlightS))
	{
		return FVector::ZeroVector;
	}
	// FRotator::Quaternion turns by +yaw about Z, -pitch about Y and -roll about X (UE's rotator signs), so its rotation vector
	// for small angles is (-roll, -pitch, yaw).
	const double Per = 1.0 / FlightS;
	return FVector(-FMath::DegreesToRadians(Rest.Roll), -FMath::DegreesToRadians(Rest.Pitch),
			   FMath::DegreesToRadians(Rest.Yaw + 360.0 * Turns))
		* Per;
}

struct FThrow::FState
{
	struct FPose
	{
		FVector Location = FVector::ZeroVector;
		FQuat Rotation = FQuat::Identity;
	};

	TurretFlight Flight;
	FHeight Height;
	FTransform Mesh = FTransform::Identity;
	FVector Velocity = FVector::ZeroVector;
	FVector Turn = FVector::ZeroVector;
	bool bReleased = false;
	EState Mode = EState::Stopped;
	int32 Solved = 0;
	int32 End = 0;
	double LastAge = 0.0;
	FPose Poses[PoseRing];
	TArray<FContact> Contacts; // merged, in tick order
	int32 Delivered = 0;
	// The ground lattice: node heights, and each 1 m square's highest node (an upper bound on the bilinear ground inside it).
	TMap<FIntPoint, double> Nodes;
	TMap<FIntPoint, double> Roofs;
	TArray<double> RoofNear; // RoofWindow^2, from RoofCorner; Unread until read
	FIntPoint RoofCorner = FIntPoint::ZeroValue;
	FStats Stats;

	double Node(int32 I, int32 J)
	{
		if (const double* H = Nodes.Find(FIntPoint(I, J)))
		{
			return *H;
		}
		++Stats.GroundNodes;
		const double H = Height ? Height(I * LatticeCm, J * LatticeCm) : NaN;
		const double Kept = FMath::IsFinite(H) && FMath::Abs(H) < 1e8 ? H : NaN;
		Nodes.Add(FIntPoint(I, J), Kept);
		return Kept;
	}

	double Roof(int32 BI, int32 BJ)
	{
		const int32 WI = BI - RoofCorner.X, WJ = BJ - RoofCorner.Y;
		double* Near = WI >= 0 && WI < RoofWindow && WJ >= 0 && WJ < RoofWindow && RoofNear.Num() == RoofWindow * RoofWindow
			? &RoofNear[WJ * RoofWindow + WI]
			: nullptr;
		if (Near && *Near != Unread)
		{
			return *Near;
		}
		const double* Far = Near ? nullptr : Roofs.Find(FIntPoint(BI, BJ));
		if (Far)
		{
			return *Far;
		}
		double Top = -std::numeric_limits<double>::infinity();
		bool bKnown = true;
		for (int32 J = BJ * BlockCells; J <= (BJ + 1) * BlockCells && bKnown; ++J)
		{
			for (int32 I = BI * BlockCells; I <= (BI + 1) * BlockCells; ++I)
			{
				const double H = Node(I, J);
				if (!FMath::IsFinite(H))
				{
					bKnown = false; // unknown ground: never skipped, so the solver reads it and stops
					break;
				}
				Top = FMath::Max(Top, H);
			}
		}
		Top = bKnown ? Top : NaN;
		if (Near)
		{
			*Near = Top;
		}
		else
		{
			Roofs.Add(FIntPoint(BI, BJ), Top);
		}
		return Top;
	}

	// The ground and its upward normal at a world point: bilinear between the four nodes around it (the normal from the same
	// patch's slope). NaN height where a node has no ground.
	CourtDoor::Ground Ground(double X, double Y)
	{
		const double U = X / LatticeCm, V = Y / LatticeCm;
		const double FI = FMath::FloorToDouble(U), FJ = FMath::FloorToDouble(V);
		if (!(FMath::Abs(FI) < 1e8 && FMath::Abs(FJ) < 1e8))
		{
			return {NaN, {0, 0, 1}};
		}
		const int32 I = static_cast<int32>(FI), J = static_cast<int32>(FJ);
		const double Fu = U - FI, Fv = V - FJ;
		const double H00 = Node(I, J), H10 = Node(I + 1, J), H01 = Node(I, J + 1), H11 = Node(I + 1, J + 1);
		const double Z = (H00 * (1 - Fu) + H10 * Fu) * (1 - Fv) + (H01 * (1 - Fu) + H11 * Fu) * Fv;
		if (!FMath::IsFinite(Z))
		{
			return {NaN, {0, 0, 1}};
		}
		const double Dx = ((H10 - H00) * (1 - Fv) + (H11 - H01) * Fv) / LatticeCm;
		const double Dy = ((H01 - H00) * (1 - Fu) + (H11 - H10) * Fu) / LatticeCm;
		const Vec N{-Dx, -Dy, 1.0};
		return {Z, N * (1.0 / FMath::Sqrt(N.square()))};
	}

	// What TurretFlight::tick samples: the ground, and keel_flight.h's optional conservative skip of supports well above it.
	struct FSampler
	{
		FState* S;
		bool above(const Vec& P) const
		{
			const double R = S->Roof(static_cast<int32>(FMath::FloorToDouble(P.x / (LatticeCm * BlockCells))),
				static_cast<int32>(FMath::FloorToDouble(P.y / (LatticeCm * BlockCells))));
			return FMath::IsFinite(R) && P.z > R + 0.15; // only supports the solver would pass over (depth < -0.15) anyway
		}
		CourtDoor::Ground operator()(double X, double Y) const { return S->Ground(X, Y); }
	};

	FPose PoseNow() const
	{
		const Pose P = Flight.pose(); // hinge: the ring
		const FQuat Q = QuatOf(P.axes);
		return {ToF(P.hinge) - Q.RotateVector(TopSocket()), Q};
	}

	bool Start()
	{
		bReleased = false;
		Mode = EState::Stopped;
		Solved = End = Delivered = 0;
		LastAge = 0.0;
		Contacts.Reset();
		const FQuat Q = Mesh.GetRotation().GetNormalized();
		const Frame Axes{ToVec(Q.GetAxisX()), ToVec(Q.GetAxisY()), ToVec(Q.GetAxisZ())};
		const Pose AtRing{ToVec(Mesh.TransformPosition(TopSocket())), Axes};
		Flight = TurretFlight();
		if (!Flight.release(Ring(), AtRing, ToVec(Velocity), ToVec(Turn)))
		{
			return false;
		}
		// keel_trace.cpp: ground under the ring and under the centre, or no throw (the caller draws the old one).
		const Vec Centre = AtRing.hinge + Axes.world(Ring().centre);
		if (!FMath::IsFinite(Ground(AtRing.hinge.x, AtRing.hinge.y).height) || !FMath::IsFinite(Ground(Centre.x, Centre.y).height))
		{
			return false;
		}
		Poses[0] = {Mesh.GetLocation(), Q};
		bReleased = true;
		Mode = EState::Flying;
		return true;
	}

	// keel_take.py Landing: a strike above ContactImpulse within ContactMergeTicks of the last contact replaces it if stronger.
	void Offer(const CourtDoor::RoadHit& Hit)
	{
		if (!(Hit.impulse > ContactImpulse))
		{
			return;
		}
		++Stats.Strikes;
		FContact C;
		C.Tick = Solved;
		C.Impulse = Hit.impulse;
		C.Point = ToF(Hit.point);
		C.Normal = ToF(Hit.normal);
		C.Incoming = ToF(Hit.incoming);
		if (Contacts.Num() > Delivered && Solved - Contacts.Last().Tick < ContactMergeTicks)
		{
			if (Contacts.Last().Impulse < C.Impulse)
			{
				Contacts.Last() = C;
			}
			return;
		}
		// The last one delivered is final by then: no strike can come within ContactMergeTicks of it (Advance's lookahead).
		Contacts.Add(C);
	}
};

FThrow::FThrow()
	: Impl(MakeUnique<FState>())
{
}

FThrow::~FThrow() = default;

bool FThrow::Release(const FTransform& Mesh, const FVector& VelocityCmps, const FVector& SpinRadps, FHeight Height)
{
	FState& S = *Impl;
	S.bReleased = false;
	// Every cache of an earlier release goes first, so a refused release leaves none of it behind.
	S.Nodes.Reset();
	S.Roofs.Reset();
	S.RoofNear.Reset();
	S.Height = MoveTemp(Height);
	S.Mesh = Mesh;
	S.Velocity = VelocityCmps;
	S.Turn = SpinRadps;
	const FVector At = Mesh.GetLocation();
	if (!Mesh.GetScale3D().Equals(FVector::OneVector, 1e-3) || At.ContainsNaN() || Mesh.GetRotation().ContainsNaN() || At.GetAbsMax() >= 1e8)
	{
		return false;
	}
	// The roof window centred on the release point (the throw lands within a few metres to about 20 m of it).
	const double BlockCm = LatticeCm * BlockCells;
	S.RoofCorner = FIntPoint(static_cast<int32>(FMath::FloorToDouble(At.X / BlockCm)) - RoofWindow / 2,
		static_cast<int32>(FMath::FloorToDouble(At.Y / BlockCm)) - RoofWindow / 2);
	S.RoofNear.Init(Unread, RoofWindow * RoofWindow);
	return S.Start();
}

void FThrow::Advance(double AgeS, TArray<FContact>& OutContacts)
{
	FState& S = *Impl;
	if (!S.bReleased || !FMath::IsFinite(AgeS))
	{
		return;
	}
	AgeS = FMath::Max(0.0, AgeS);
	if (AgeS + 1e-9 < S.LastAge)
	{
		// A rewind: the solver only runs forward, so start again from the release (the same ticks, the same contacts). The run's
		// counts start again with it; the time spent and the ground nodes (cached, never read twice) are kept.
		const FStats Before = S.Stats;
		S.Stats = FStats();
		S.Stats.GroundNodes = Before.GroundNodes;
		S.Stats.SolverSeconds = Before.SolverSeconds;
		S.Stats.Replays = Before.Replays + 1;
		S.Start();
	}
	S.LastAge = AgeS;
	const double Ticks = AgeS * Hz;
	const int32 Want = static_cast<int32>(FMath::Min(FMath::FloorToDouble(Ticks) + 1.0 + Lookahead, static_cast<double>(MaxTicks)));
	if (S.Mode == EState::Flying && S.Solved < Want)
	{
		const double Start = FPlatformTime::Seconds();
		const FState::FSampler Sampler{&S};
		while (S.Mode == EState::Flying && S.Solved < Want)
		{
			CourtDoor::RoadHit Hit;
			const TurretFlight::State After = S.Flight.tick(Sampler, &Hit);
			++S.Solved;
			++S.Stats.Ticks;
			S.Poses[S.Solved % PoseRing] = S.PoseNow();
			S.Offer(Hit);
			if (After == TurretFlight::State::resting)
			{
				S.Mode = EState::Resting;
				S.End = S.Solved;
			}
			else if (After == TurretFlight::State::inactive || S.Solved >= MaxTicks)
			{
				S.Mode = EState::Stopped;
				S.End = S.Solved;
			}
		}
		S.Stats.SolverSeconds += FPlatformTime::Seconds() - Start;
	}
	while (S.Delivered < S.Contacts.Num())
	{
		const FContact& C = S.Contacts[S.Delivered];
		const bool bFinal = S.Mode != EState::Flying || S.Solved - C.Tick >= ContactMergeTicks;
		if (!bFinal || C.Tick > Ticks)
		{
			break;
		}
		OutContacts.Add(C);
		++S.Delivered;
		++S.Stats.Contacts;
	}
}

FTransform FThrow::MeshAt(double AgeS) const
{
	const FState& S = *Impl;
	if (!S.bReleased)
	{
		return S.Mesh;
	}
	const double T = FMath::Max(0.0, FMath::IsFinite(AgeS) ? AgeS * Hz : 0.0);
	if (T >= S.Solved)
	{
		const FState::FPose& P = S.Poses[S.Solved % PoseRing];
		return FTransform(P.Rotation, P.Location);
	}
	// Within the ring (Advance keeps the drawn tick and the solver's Lookahead + 1 apart).
	const int32 I = FMath::Max(static_cast<int32>(FMath::FloorToDouble(T)), S.Solved - PoseRing + 2);
	const double Alpha = FMath::Clamp(T - I, 0.0, 1.0);
	const FState::FPose& A = S.Poses[I % PoseRing];
	const FState::FPose& B = S.Poses[(I + 1) % PoseRing];
	return FTransform(FQuat::Slerp(A.Rotation, B.Rotation, Alpha), FMath::Lerp(A.Location, B.Location, Alpha));
}

FThrow::EState FThrow::State() const
{
	return Impl->Mode;
}

int32 FThrow::EndTick() const
{
	return Impl->End;
}

const FStats& FThrow::Stats() const
{
	return Impl->Stats;
}

SIZE_T FThrow::Bytes() const
{
	return sizeof(FState) + Impl->Contacts.GetAllocatedSize() + Impl->Nodes.GetAllocatedSize() + Impl->Roofs.GetAllocatedSize()
		+ Impl->RoofNear.GetAllocatedSize();
}
} // namespace ContentionKeel
