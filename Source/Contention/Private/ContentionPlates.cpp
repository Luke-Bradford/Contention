#include "ContentionPlates.h"

#include <array>
#include <cstdint>
#include <span>

// Codex's code, used as he ships it (ARDENT.md 1-3, SPUR.md "Handoff"): the history, hinges and contact trace (ardent_sides.h),
// the Spur set (spur_sides.h), the loose-panel solver (door_flight.h) and the traced meshes (steel_surface.h), from
// tools/art/court; the generated shape tables (ardent_shape.h, spur_shape.h) from Private/Court (tools/unreal/plates_table.py).
// Both folders are on this module's private include path (Contention.Build.cs).
THIRD_PARTY_INCLUDES_START
#include "spur_sides.h"
THIRD_PARTY_INCLUDES_END

static_assert(ContentionPlates::Stations == CourtDoor::Ardent::count, "one drawn seat per plate of Codex's history");
static_assert(ContentionPlates::CustomFloats == std::tuple_size_v<decltype(CourtDoor::Ardent::Mark{}.pack(0, 0.f))>,
	"Mark::pack's floats are the batches' custom data");
static_assert(PLATFORM_LITTLE_ENDIAN, "the compiled-in meshes are little-endian words (Steel::Mesh::load reads bytes)");

namespace
{
using namespace ContentionPlates;
using CourtDoor::Flight;
using CourtDoor::Frame;
using CourtDoor::Pose;
using CourtDoor::Vec;

#include "ContentionPlatesTable.inl"

// Codex's ejection kick for a plate the hit tears off (ardent_trace.cpp: body-local {-82, -465, 182} cm/s for a left-side plate
// struck from ahead): outward, up, and a little along the round's travel.
constexpr double KickOutCmps = 465.0;
constexpr double KickUpCmps = 182.0;
constexpr double KickAlongCmps = 82.0;
// Release's limits (door_flight.h Flight::release): what the hull's own motion may carry into a loose plate.
constexpr double MaxInheritedCmps = 3900.0;
constexpr double MaxSpinRadps = 19.0;
// The drawn ground's slope under a falling plate: from heights this far either side of its pin.
constexpr double SlopeStepCm = 40.0;

Vec ToVec(const FVector& V) { return {V.X, V.Y, V.Z}; }
FVector ToF(Vec V) { return FVector(V.x, V.y, V.z); }
Pose ToPose(const FTransform& T)
{
	return {ToVec(T.GetLocation()), Frame{ToVec(T.GetUnitAxis(EAxis::X)), ToVec(T.GetUnitAxis(EAxis::Y)), ToVec(T.GetUnitAxis(EAxis::Z))}};
}
FTransform Render(const Pose& P) { return RenderTransform(ToF(P.hinge), ToF(P.axes.x), ToF(P.axes.y), ToF(P.axes.z)); }

struct FTables
{
	CourtDoor::Steel::Mesh Plate;
	CourtDoor::Spur::Set Spur;
	bool bReady = false;
};

// The tables are little-endian 32-bit words (plates_table.py packs them '<I'); reading them back as bytes gives the file's bytes only
// on a little-endian target, which the PLATFORM_LITTLE_ENDIAN static_assert above guarantees.
template <size_t N> bool Load(CourtDoor::Steel::Mesh& Mesh, const uint32 (&Words)[N])
{
	return Mesh.load(std::span<const std::uint8_t>(reinterpret_cast<const std::uint8_t*>(Words), sizeof(Words)));
}

const FTables& Tables()
{
	static const FTables T = [] {
		FTables Out;
		// SPUR.md: "Load Deep, Lift, Fold in that order in a shared CourtDoor::Spur::Set".
		Out.bReady = Load(Out.Plate, PlateRaw) && Load(Out.Spur.panels[0], DeepRaw) && Load(Out.Spur.panels[1], LiftRaw)
			&& Load(Out.Spur.panels[2], FoldRaw);
		return Out;
	}();
	return T;
}

CourtDoor::Steel::Verdict VerdictOf(bool bPenetration)
{
	return bPenetration ? CourtDoor::Steel::Verdict::penetration : CourtDoor::Steel::Verdict::bounce;
}
} // namespace

namespace ContentionPlates
{
const TCHAR* MeshName(EMesh Mesh)
{
	static const TCHAR* const Names[] = {TEXT("SM_Ardent_Rail"), TEXT("SM_Ardent_Rack"), TEXT("SM_Ardent_Plate"), TEXT("SM_Spur_Deep"),
		TEXT("SM_Spur_Lift"), TEXT("SM_Spur_Fold")};
	static_assert(UE_ARRAY_COUNT(Names) == MeshCount);
	const int32 M = static_cast<int32>(Mesh);
	return M >= 0 && M < MeshCount ? Names[M] : TEXT("");
}

FString MeshPath(EMesh Mesh)
{
	const FString Name = MeshName(Mesh);
	return Name.IsEmpty() ? FString() : FString::Printf(TEXT("%s/%s.%s"), Folder, *Name, *Name);
}

bool HasKit(const FString& UnitId)
{
	return UnitId.Equals(KitUnit, ESearchCase::IgnoreCase);
}

EMesh StationMesh(ESet Set, int32 Station)
{
	if (Station < 0 || Station >= Stations)
	{
		return EMesh::Count;
	}
	switch (Set)
	{
	case ESet::Original: return EMesh::Plate;
	case ESet::Spur: return static_cast<EMesh>(static_cast<int32>(EMesh::Deep) + CourtDoor::Spur::station[Station]);
	default: return EMesh::Count;
	}
}

const TCHAR* SetName(ESet Set)
{
	switch (Set)
	{
	case ESet::Fixed: return TEXT("fixed");
	case ESet::Original: return TEXT("original");
	case ESet::Spur: return TEXT("spur");
	default: return TEXT("?");
	}
}

bool TablesReady()
{
	return Tables().bReady;
}

FTransform HullFromRail(const FTransform& RailWorld)
{
	// The kit's local X is the physical -Y and its local Y the physical X (RenderTransform).
	const FVector X = RailWorld.GetUnitAxis(EAxis::Y);
	const FVector Y = -RailWorld.GetUnitAxis(EAxis::X);
	const FVector Z = RailWorld.GetUnitAxis(EAxis::Z);
	return FTransform(FMatrix(X, Y, Z, RailWorld.GetLocation()));
}

FTransform RenderTransform(const FVector& Hinge, const FVector& X, const FVector& Y, const FVector& Z)
{
	// ardent_study.py Sides.draw: "Physical frame to the kit's -90 yaw": the mesh's X along -Y, its Y along X, its Z along Z.
	return FTransform(FMatrix(-Y, X, Z, Hinge));
}

// --- one vehicle ---

struct FTank::FState
{
	CourtDoor::Ardent::History History;
};

struct FLoose::FState
{
	struct FPiece
	{
		Flight Body;
		EMesh Mesh = EMesh::Count;
		std::array<float, CustomFloats> Data{};
		uint64 Lifetime = 0;
	};
	struct FRest
	{
		Pose At;
		EMesh Mesh = EMesh::Count;
		std::array<float, CustomFloats> Data{};
		uint64 Lifetime = 0;
	};
	std::array<FPiece, LoosePool> Pieces;
	TArray<FRest> Rest;
	double Pending = 0.0;

	FPiece* Spare()
	{
		for (FPiece& P : Pieces)
		{
			if (P.Body.state() == Flight::State::inactive)
			{
				return &P;
			}
		}
		return nullptr;
	}
};

namespace
{
uint64 NextLifetime()
{
	static uint64 Last = 0;
	return ++Last; // nonzero, never reused in a session (History::reset wants a fresh nonzero lifetime)
}
} // namespace

FTank::FTank(ESet InSet)
	: Set(InSet)
	, Key(NextLifetime())
	, State(MakeUnique<FState>())
{
	State->History.reset(Key);
}

FTank::~FTank() = default;

void FTank::Observe(const FTransform& Hull, double Now)
{
	if (LastAt >= 0.0 && Now > LastAt)
	{
		const double Dt = Now - LastAt;
		Velocity = (Hull.GetLocation() - LastHull.GetLocation()) / Dt;
		const FQuat Turn = Hull.GetRotation() * LastHull.GetRotation().Inverse();
		FVector Axis;
		double Angle;
		Turn.ToAxisAndAngle(Axis, Angle);
		Angle = FMath::UnwindRadians(Angle);
		Spin = Axis * (Angle / Dt);
	}
	if (Now != LastAt)
	{
		LastHull = Hull;
		LastAt = Now;
	}
}

namespace
{
template <class FPlates>
CourtDoor::Ardent::Contact RecordOn(CourtDoor::Ardent::History& History, uint64 Key, uint64 Sequence, const FPlates& Plates,
	const FTransform& Hull, const FVector& From, const FVector& Wear, const FVector& WearNormal, bool bPenetration, Flight* Spare,
	const FVector& Velocity, const FVector& Spin)
{
	const Pose Body = ToPose(Hull);
	const FVector Travel = (Wear - From).GetSafeNormal();
	// Outward on the side the round comes in from (the struck seat's own outward axis; Flight::release refuses any other kick).
	const double Side = -FMath::Sign(FVector::DotProduct(Travel, Hull.GetUnitAxis(EAxis::Y)));
	const double Along = FMath::Sign(FVector::DotProduct(Travel, Hull.GetUnitAxis(EAxis::X)));
	const Vec Kick = Body.axes.world({Along * KickAlongCmps, Side * KickOutCmps, KickUpCmps});
	const FVector Arm = Wear - Hull.GetLocation();
	const Vec Inherited = ToVec((Velocity + FVector::CrossProduct(Spin, Arm)).GetClampedToMaxSize(MaxInheritedCmps));
	const CourtDoor::Steel::Face Face{ToVec(Wear), ToVec(WearNormal.GetSafeNormal())};
	return History.record(Key, Sequence, Plates, Body, CourtDoor::Steel::Part::hull, Face, ToVec(From), VerdictOf(bPenetration), Spare,
		Inherited, ToVec(Spin.GetClampedToMaxSize(MaxSpinRadps)), Kick);
}

FHit ToHit(const CourtDoor::Ardent::Contact& C)
{
	FHit Out;
	if (C.index >= 0)
	{
		Out.Station = C.index;
		Out.Point = ToF(C.face.point);
		Out.Normal = ToF(C.face.normal);
		Out.bReleased = C.released;
	}
	return Out;
}
} // namespace

FHit FTank::Record(const FTransform& Hull, const FVector& From, const FVector& Wear, const FVector& WearNormal, bool bPenetration,
	FLoose* Pool)
{
	++Sequence; // consumed even when nothing is met (ARDENT.md 2: "Record consumes an event number even if it has no panel effect")
	const FTables& T = Tables();
	if (!T.bReady || Set == ESet::Fixed)
	{
		return {};
	}
	FLoose::FState::FPiece* Spare = Pool ? Pool->State->Spare() : nullptr;
	const CourtDoor::Ardent::Contact C = Set == ESet::Spur
		? RecordOn(State->History, Key, Sequence, T.Spur, Hull, From, Wear, WearNormal, bPenetration, Spare ? &Spare->Body : nullptr,
			  Velocity, Spin)
		: RecordOn(State->History, Key, Sequence, T.Plate, Hull, From, Wear, WearNormal, bPenetration, Spare ? &Spare->Body : nullptr,
			  Velocity, Spin);
	if (C.released && Spare)
	{
		// The loose plate keeps its seat's mesh and its mark in flight (ARDENT.md: "A loose panel keeps the same material and local
		// mark during flight"; SPUR.md: "keep that index on release").
		Spare->Mesh = StationMesh(Set, C.index);
		Spare->Data = State->History.panels()[C.index].pack(C.index, 0.f);
		Spare->Lifetime = Key;
	}
	return ToHit(C);
}

FHit FTank::Predict(const FTransform& Hull, const FVector& From, const FVector& Wear, const FVector& WearNormal, bool bPenetration) const
{
	const FTables& T = Tables();
	if (!T.bReady || Set == ESet::Fixed)
	{
		return {};
	}
	CourtDoor::Ardent::History Copy = State->History;
	const CourtDoor::Ardent::Contact C = Set == ESet::Spur
		? RecordOn(Copy, Key, Sequence + 1, T.Spur, Hull, From, Wear, WearNormal, bPenetration, nullptr, Velocity, Spin)
		: RecordOn(Copy, Key, Sequence + 1, T.Plate, Hull, From, Wear, WearNormal, bPenetration, nullptr, Velocity, Spin);
	return ToHit(C);
}

void FTank::Advance(double Seconds)
{
	State->History.advance(Seconds);
}

void FTank::DrawPlates(const FTransform& Hull, float Heat, FEmit Emit) const
{
	if (Set == ESet::Fixed)
	{
		return;
	}
	const Pose Body = ToPose(Hull);
	const auto& Marks = State->History.panels();
	for (int32 I = 0; I < Stations; ++I)
	{
		if (Marks[I].gone)
		{
			continue;
		}
		FInstance Out;
		Out.Mesh = StationMesh(Set, I);
		Out.Transform = Render(State->History.mounted(Body, I));
		const std::array<float, CustomFloats> Data = Marks[I].pack(I, Heat);
		FMemory::Memcpy(Out.Data, Data.data(), sizeof(Out.Data));
		Emit(Out);
	}
}

int32 FTank::Lost() const
{
	int32 N = 0;
	for (const CourtDoor::Ardent::Mark& M : State->History.panels())
	{
		N += M.gone ? 1 : 0;
	}
	return N;
}

int32 FTank::Damage(int32 Station) const
{
	return Station >= 0 && Station < Stations ? State->History.panels()[Station].damage : 0;
}

// --- the loose plates ---

FLoose::FLoose()
	: State(MakeUnique<FState>())
{
}

FLoose::~FLoose() = default;

int32 FLoose::Tick(double Seconds, FGround Ground, TArray<FLanding>* Landed)
{
	if (!(Seconds > 0.0) || !FMath::IsFinite(Seconds))
	{
		return 0;
	}
	// A long hitch is not replayed in full (a few frames' worth at most): the pieces fall on from where they were.
	State->Pending = FMath::Min(State->Pending + Seconds, 0.25);
	int32 Strikes = 0;
	while (State->Pending >= Flight::step)
	{
		State->Pending -= Flight::step;
		for (FState::FPiece& P : State->Pieces)
		{
			if (P.Body.state() != Flight::State::moving)
			{
				continue;
			}
			// The ground's slope once per tick under the plate's pin, its height at every support (a plate is under a metre).
			const Vec Pin = P.Body.pose().hinge;
			const double Dx = Ground(Pin.x - SlopeStepCm, Pin.y) - Ground(Pin.x + SlopeStepCm, Pin.y);
			const double Dy = Ground(Pin.x, Pin.y - SlopeStepCm) - Ground(Pin.x, Pin.y + SlopeStepCm);
			const FVector Up = FVector(Dx, Dy, 2.0 * SlopeStepCm).GetSafeNormal();
			const Vec Normal = ToVec(Up);
			const auto Sample = [&](double X, double Y) { return CourtDoor::Ground{Ground(X, Y), Normal}; };
			CourtDoor::RoadHit Strike;
			const Flight::State After = P.Body.tick(Sample, &Strike);
			Strikes += Strike.impulse > 0.0 ? 1 : 0;
			if (After == Flight::State::resting)
			{
				// Kept where it came to rest; its Flight is free for the next loss.
				State->Rest.Add({P.Body.pose(), P.Mesh, P.Data, P.Lifetime});
				if (Landed)
				{
					Landed->Add({ToF(P.Body.pose().hinge), FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Up.Z, -1.0, 1.0)))});
				}
				if (State->Rest.Num() > RestingCap)
				{
					State->Rest.RemoveAt(0);
				}
				P = FState::FPiece();
			}
			else if (After == Flight::State::inactive)
			{
				P = FState::FPiece(); // no ground under it (off the map): the cosmetic piece goes
			}
		}
	}
	return Strikes;
}

void FLoose::Draw(FEmit Emit) const
{
	auto Draw = [&Emit](const Pose& At, EMesh Mesh, const std::array<float, CustomFloats>& Data) {
		FInstance Out;
		Out.Mesh = Mesh;
		Out.Transform = Render(At);
		FMemory::Memcpy(Out.Data, Data.data(), sizeof(Out.Data));
		Emit(Out);
	};
	for (const FState::FPiece& P : State->Pieces)
	{
		if (P.Body.state() == Flight::State::moving)
		{
			Draw(P.Body.pose(), P.Mesh, P.Data);
		}
	}
	for (const FState::FRest& R : State->Rest)
	{
		Draw(R.At, R.Mesh, R.Data);
	}
}

int32 FLoose::Moving() const
{
	int32 N = 0;
	for (const FState::FPiece& P : State->Pieces)
	{
		N += P.Body.state() == Flight::State::moving ? 1 : 0;
	}
	return N;
}

int32 FLoose::Resting() const
{
	return State->Rest.Num();
}

void FLoose::Retire(uint64 Lifetime)
{
	for (FState::FPiece& P : State->Pieces)
	{
		if (P.Lifetime == Lifetime)
		{
			P = FState::FPiece();
		}
	}
	State->Rest.RemoveAll([Lifetime](const FState::FRest& R) { return R.Lifetime == Lifetime; });
}

void FLoose::Reset()
{
	*State = FState();
}
} // namespace ContentionPlates
