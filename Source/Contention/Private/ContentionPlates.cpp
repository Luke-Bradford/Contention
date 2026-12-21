#include "ContentionPlates.h"

#include <array>
#include <cstdint>
#include <span>

#include "HAL/PlatformTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "simcore/grid.h"
#include "simcore/los.h"

// Codex's code, used as he ships it (ARDENT.md 1-3, SPUR.md "Handoff"): the history, hinges and contact trace (ardent_sides.h),
// the Spur set (spur_sides.h), the loose-panel solver (door_flight.h) and the traced meshes (steel_surface.h), from
// tools/art/court; the generated shape tables (ardent_shape.h, spur_shape.h) from Private/Court (tools/unreal/plates_table.py).
// Both folders are on this module's private include path (Contention.Build.cs).
THIRD_PARTY_INCLUDES_START
#include "pannier_contact.h"
#include "plate_scuff.h"
#include "spur_sides.h"
THIRD_PARTY_INCLUDES_END

static_assert(ContentionPlates::Stations == CourtDoor::Ardent::count, "one drawn seat per plate of Codex's history");
static_assert(ContentionPlates::CustomFloats == std::tuple_size_v<decltype(CourtDoor::Ardent::Mark{}.pack(0, 0.f))>,
	"Mark::pack's floats are the batches' custom data");
static_assert(ContentionPlates::CustomFloats == std::tuple_size_v<decltype(CourtDoor::Pannier::Load{}.pack(0.f, 0.f))>,
	"Load::pack's floats are the batches' custom data (PANNIER.md: \"Six instance floats\")");
static_assert(ContentionPlates::MarksPerPiece == CourtDoor::Scuff::Trail::limit, "a sheet keeps as many marks as Codex's trail makes");
static_assert(ContentionPlates::MarkFaceCap == CourtDoor::Scuff::Patch::capacity, "a mark holds as many faces as Codex's patch");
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

// #1250: the stowage's traced shapes (PANNIER.md: "Load the table once as a shared CourtDoor::Steel::Mesh"), read from Content.
struct FPannierTables
{
	CourtDoor::Steel::Mesh Load, Hull, Turret;
	bool bReady = false;
};

bool LoadPannierTable(CourtDoor::Steel::Mesh& Mesh, const TCHAR* File, const uint32 (&Counts)[2])
{
	TArray<uint8> Bytes;
	const FString Path = FPaths::Combine(FPaths::ProjectContentDir(), PannierTableDir, File);
	if (!FFileHelper::LoadFileToArray(Bytes, *Path, FILEREAD_Silent) || Bytes.Num() < 8)
	{
		return false;
	}
	// The header's counts (Steel::Mesh::load: vertices, then indices): the pinned table's, or refused.
	uint32 Header[2];
	FMemory::Memcpy(Header, Bytes.GetData(), sizeof(Header));
	return Header[0] == Counts[0] && Header[1] == Counts[1] * 3
		&& Mesh.load(std::span<const std::uint8_t>(Bytes.GetData(), static_cast<size_t>(Bytes.Num())));
}

const FPannierTables& PannierTables()
{
	static const FPannierTables T = [] {
		FPannierTables Out;
		Out.bReady = LoadPannierTable(Out.Load, PannierLoadFile, PannierLoadCounts)
			&& LoadPannierTable(Out.Hull, PannierHullFile, PannierHullCounts)
			&& LoadPannierTable(Out.Turret, PannierTurretFile, PannierTurretCounts);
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
		TEXT("SM_Spur_Lift"), TEXT("SM_Spur_Fold"), TEXT("SM_Pannier_Carrier"), TEXT("SM_Pannier_Cage"), TEXT("SM_Pannier_Load")};
	static_assert(UE_ARRAY_COUNT(Names) == MeshCount);
	const int32 M = static_cast<int32>(Mesh);
	return M >= 0 && M < MeshCount ? Names[M] : TEXT("");
}

FString MeshPath(EMesh Mesh)
{
	const FString Name = MeshName(Mesh);
	return Name.IsEmpty() ? FString() : FString::Printf(TEXT("%s/%s.%s"), Folder, *Name, *Name);
}

bool IsPannier(EMesh Mesh)
{
	return Mesh == EMesh::Carrier || Mesh == EMesh::Cage || Mesh == EMesh::Load;
}

EMesh Stowed(EMesh Mesh, bool bPannier)
{
	return !bPannier ? Mesh : Mesh == EMesh::Rail ? EMesh::Carrier : Mesh == EMesh::Rack ? EMesh::Cage : Mesh;
}

bool PannierTablesReady()
{
	return PannierTables().bReady;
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
	CourtDoor::Pannier::Load Cargo; // #1250: the turret stowage's one mark (PANNIER.md: "one Load per vehicle")
};

struct FLoose::FState
{
	struct FPiece
	{
		Flight Body;
		EMesh Mesh = EMesh::Count;
		std::array<float, CustomFloats> Data{};
		uint64 Lifetime = 0;
		// #1229 (SKID.md 2): the sheet's own number (its marks carry it), whether it marks the ground (a Spur sheet), its trail,
		// its 120 Hz steps since release (in the air too) and its cosmetic seed. All set afresh at release.
		uint64 Piece = 0;
		bool bMarks = false;
		CourtDoor::Scuff::Trail Trail;
		int32 Steps = 0;
		uint32 Seed = 0;
	};
	struct FRest
	{
		Pose At;
		EMesh Mesh = EMesh::Count;
		std::array<float, CustomFloats> Data{};
		uint64 Lifetime = 0;
		uint64 Piece = 0;
	};
	std::array<FPiece, LoosePool> Pieces;
	TArray<FRest> Rest;
	double Pending = 0.0;
	uint64 LastPiece = 0;
	// The marks, oldest first (FMark and its sheet), and one scratch patch reused for every strike (SKID.md: "Reuse one scratch
	// buffer across contacts"; about 10 kB, so on the heap).
	TArray<FMark> Marks;
	TArray<uint64> MarkPiece; // the sheet of each mark, same order
	TUniquePtr<CourtDoor::Scuff::Patch> Scratch = MakeUnique<CourtDoor::Scuff::Patch>();
	// #1236: each thrown turret's trail, by its vehicle (FTank::Lifetime), and the piece number its marks carry.
	struct FTurretTrail
	{
		CourtDoor::Scuff::Trail Trail;
		uint64 Piece = 0;
	};
	TMap<uint64, FTurretTrail> TurretTrails;
	uint64 LastMark = 0;
	uint64 Serial = 0;
	FMarkStats Stats;

	// Drops every mark of a sheet (it left, or was pushed out, or its vehicle was retired).
	void DropMarks(uint64 Piece)
	{
		if (Piece == 0)
		{
			return;
		}
		int32 Kept = 0;
		for (int32 I = 0; I < Marks.Num(); ++I)
		{
			if (MarkPiece[I] != Piece)
			{
				if (Kept != I)
				{
					Marks[Kept] = MoveTemp(Marks[I]);
					MarkPiece[Kept] = MarkPiece[I];
				}
				++Kept;
			}
		}
		const int32 Gone = Marks.Num() - Kept;
		if (Gone > 0)
		{
			Marks.SetNum(Kept);
			MarkPiece.SetNum(Kept);
			Stats.Dropped += Gone;
			++Serial;
		}
	}

	// One ground strike of a released sheet (SKID.md 2-5): offered to its trail on the ground under it, kept as a mark when the
	// trail draws one. Before the piece is cleared (the rest callback has lost the impact).
	void Mark(FPiece& P, const CourtDoor::RoadHit& Strike, const FMarkInput& In)
	{
		if (P.bMarks)
		{
			MarkOn(P.Trail, P.Steps, P.Seed, P.Lifetime, P.Piece, Strike, In);
		}
	}

	// One strike offered to a trail (a sheet's, or a thrown turret's: #1236), kept as a mark of Piece when the trail draws one.
	bool MarkOn(CourtDoor::Scuff::Trail& Trail, int32 Steps, uint32 Seed, uint64 Lifetime, uint64 Piece,
		const CourtDoor::RoadHit& Strike, const FMarkInput& In)
	{
		if (!(Strike.impulse > MarkImpulse))
		{
			return false;
		}
		++Stats.Offered;
		if (!In.Seen(Lifetime))
		{
			++Stats.Hidden;
			return false;
		}
		const double Start = FPlatformTime::Seconds();
		++Stats.SurfaceQueries;
		const FMarkGround G = In.Surface(Strike.point.x, Strike.point.y);
		const CourtDoor::Scuff::Receiver Receiver = G.Ground == EGround::Soil ? CourtDoor::Scuff::Receiver::soil
			: G.Ground == EGround::Paving                                      ? CourtDoor::Scuff::Receiver::paving
																			   : CourtDoor::Scuff::Receiver::none;
		if (Receiver == CourtDoor::Scuff::Receiver::none)
		{
			++Stats.NoGround;
			Stats.RecordSeconds += FPlatformTime::Seconds() - Start;
			return false;
		}
		const double Wet = FMath::IsFinite(G.Wet) ? FMath::Clamp(G.Wet, 0.0, 1.0) : 0.0;
		const auto Height = [this, &In](double X, double Y) {
			++Stats.HeightQueries;
			return In.Height(X, Y);
		};
		CourtDoor::Scuff::Patch& Patch = *Scratch;
		const bool bKept = Trail.record(Steps, Strike, Receiver, Wet, Seed, Height, Patch);
		Stats.RecordSeconds += FPlatformTime::Seconds() - Start;
		if (!bKept || Patch.count <= 0)
		{
			return false;
		}
		if (Marks.Num() >= MarkCap && MarkPiece.Num() > 0) // MarkPiece runs beside Marks, so it is not empty here
		{
			// Every sheet that can exist keeps at most its own three, so only thrown turrets' marks (#1236) can fill the pool: the
			// oldest piece's go.
			DropMarks(MarkPiece[0]);
		}
		FMark& M = Marks.AddDefaulted_GetRef();
		MarkPiece.Add(Piece);
		M.Id = ++LastMark;
		M.Lifetime = Lifetime;
		M.Origin = ToF(Strike.point);
		M.Corners.Reserve(Patch.count * 3);
		M.Colours.Reserve(Patch.count);
		const auto Byte = [](double V) { return static_cast<uint8>(FMath::Clamp(FMath::RoundToInt32(V * 255.0), 0, 255)); };
		for (int32 I = 0; I < Patch.count; ++I)
		{
			const CourtDoor::Scuff::Face& F = Patch.faces[I];
			// SKID.md: "Emit indices 0,2,1 for UE" (Codex's faces wind counterclockwise seen from above).
			for (const Vec& V : {F.a, F.c, F.b})
			{
				M.Corners.Emplace(FVector3f(ToF(V) - M.Origin));
			}
			M.Colours.Emplace(Byte(F.colour.x), Byte(F.colour.y), Byte(F.colour.z), Byte(F.roughness));
		}
		++Stats.Made;
		++Serial;
		return true;
	}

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
	State->Cargo.reset(Key); // PANNIER.md: "reset on a new nonzero lifetime"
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
		// #1229: a fresh trail and step count, Codex's marks on the Spur sheets only (SKID.md: "on each released Spur sheet"), and a
		// cosmetic seed fixed by the vehicle and the seat.
		Spare->Piece = ++Pool->State->LastPiece;
		Spare->bMarks = Set == ESet::Spur;
		Spare->Trail = CourtDoor::Scuff::Trail();
		Spare->Steps = 0;
		Spare->Seed = HashCombineFast(GetTypeHash(Key), GetTypeHash(C.index));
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

FCargoHit FTank::RecordCargo(const FTransform& HullMesh, const FTransform& Turret, const FVector& From, const FVector& Wear,
	bool bPenetration)
{
	FCargoHit Out;
	Out.Mark = CargoMark();
	const FPannierTables& T = PannierTables();
	const FVector Line = Wear - From;
	const double Reach = Line.Size();
	// The traced poses are unit axes (ToPose): a scaled component would put the steel elsewhere than it is drawn.
	if (!T.bReady || Set == ESet::Fixed || !(Reach > 1.0) || !FMath::IsFinite(Reach) || From.ContainsNaN()
		|| !HullMesh.GetScale3D().Equals(FVector::OneVector, 1e-3) || !Turret.GetScale3D().Equals(FVector::OneVector, 1e-3))
	{
		return Out;
	}
	// The steel the line meets first, as Codex's Steel::Tank::trace takes it (each later part's intersect only takes a nearer face).
	// No barrel: it is ahead of the turret, and the load behind it, so a line that meets the barrel first never runs through the load
	// before the turret steel, and one that runs through the load meets the turret's rear before any barrel.
	const Vec Start = ToVec(From);
	const Vec Dir = ToVec(Line / Reach);
	double Range = Reach + CargoThroughCm;
	Vec Normal;
	const Pose Mount = ToPose(Turret);
	CourtDoor::Steel::Part Part = CourtDoor::Steel::Part::none;
	if (T.Hull.intersect(ToPose(HullMesh), Start, Dir, Range, Normal))
	{
		Part = CourtDoor::Steel::Part::hull;
	}
	if (T.Turret.intersect(Mount, Start, Dir, Range, Normal))
	{
		Part = CourtDoor::Steel::Part::turret;
	}
	if (Part == CourtDoor::Steel::Part::none)
	{
		return Out;
	}
	Out.Part = Part == CourtDoor::Steel::Part::turret ? FCargoHit::EPart::Turret : FCargoHit::EPart::Hull;
	const CourtDoor::Steel::Face Face{Start + Dir * Range, Normal};
	Out.Face = ToF(Face.point);
	// One event number per hit offered while the load is drawn (Load::record: "strictly increasing positive sequence"); a hull hit
	// goes to record too, which refuses it (only a turret path can mark).
	++CargoSequence;
	Out.bChanged = State->Cargo.record(Key, CargoSequence, T.Load, Mount, Part, Start, Face, VerdictOf(bPenetration));
	Out.Mark = CargoMark();
	return Out;
}

void FTank::CargoData(float Heat, float (&Out)[CustomFloats]) const
{
	const std::array<float, CustomFloats> Data = State->Cargo.pack(CargoSeed, Heat);
	for (int32 I = 0; I < CustomFloats; ++I)
	{
		Out[I] = Data[I];
	}
}

int32 FTank::CargoMark() const
{
	return FMath::RoundToInt32(State->Cargo.pack(0.f, 0.f)[1]); // pack's second float is the damage: 0, 1 or 2
}

// --- the loose plates ---

FLoose::FLoose()
	: State(MakeUnique<FState>())
{
}

FLoose::~FLoose() = default;

int32 FLoose::Tick(double Seconds, FGround Ground, TArray<FLanding>* Landed, const FMarkInput* Marks)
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
			++P.Steps; // SKID.md 2: every 120 Hz step since release, in the air too (the first is 1: Trail::record wants a tick > 0)
			const Flight::State After = P.Body.tick(Sample, &Strike);
			Strikes += Strike.impulse > 0.0 ? 1 : 0;
			if (Marks)
			{
				State->Mark(P, Strike, *Marks); // before the piece is cleared below: the strike that stopped it counts too
			}
			if (After == Flight::State::resting)
			{
				// Kept where it came to rest, with its marks; its Flight is free for the next loss.
				State->Rest.Add({P.Body.pose(), P.Mesh, P.Data, P.Lifetime, P.Piece});
				if (Landed)
				{
					Landed->Add({ToF(P.Body.pose().hinge), FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Up.Z, -1.0, 1.0)))});
				}
				if (State->Rest.Num() > RestingCap)
				{
					State->DropMarks(State->Rest[0].Piece); // its marks go with it
					State->Rest.RemoveAt(0);
				}
				P = FState::FPiece();
			}
			else if (After == Flight::State::inactive)
			{
				State->DropMarks(P.Piece);
				P = FState::FPiece(); // no ground under it (off the map): the cosmetic piece goes, its marks with it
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

bool FLoose::MarkTurret(uint64 Lifetime, uint32 Seed, double SinceRelease, const FVector& Point, const FVector& Normal, const FVector& Incoming,
	double Impulse, const FMarkInput& In)
{
	if (Lifetime == 0 || !(SinceRelease >= 0.0 && SinceRelease < 3600.0))
	{
		return false;
	}
	// Trail::record counts a sheet's 120 Hz Flight steps since release, a strike on step k at k steps (the first is 1; SKID.md 2):
	// the contact's time in those.
	const int32 Steps = FMath::Max(1, FMath::RoundToInt32(SinceRelease / Flight::step));
	FState::FTurretTrail* T = State->TurretTrails.Find(Lifetime);
	if (!T)
	{
		T = &State->TurretTrails.Add(Lifetime);
		T->Piece = ++State->LastPiece; // a piece number of its own: its marks drop with it, never with a sheet's
	}
	CourtDoor::RoadHit Strike;
	Strike.point = ToVec(Point);
	Strike.normal = ToVec(Normal);
	Strike.incoming = ToVec(Incoming);
	Strike.impulse = Impulse;
	return State->MarkOn(T->Trail, Steps, Seed, Lifetime, T->Piece, Strike, In);
}

void FLoose::Retire(uint64 Lifetime)
{
	if (const FState::FTurretTrail* T = State->TurretTrails.Find(Lifetime))
	{
		State->DropMarks(T->Piece);
		State->TurretTrails.Remove(Lifetime);
	}
	for (FState::FPiece& P : State->Pieces)
	{
		if (P.Lifetime == Lifetime)
		{
			State->DropMarks(P.Piece);
			P = FState::FPiece();
		}
	}
	for (const FState::FRest& R : State->Rest)
	{
		if (R.Lifetime == Lifetime)
		{
			State->DropMarks(R.Piece);
		}
	}
	State->Rest.RemoveAll([Lifetime](const FState::FRest& R) { return R.Lifetime == Lifetime; });
}

void FLoose::Reset()
{
	// The serial and the numbers keep rising (a batch drawn from the old marks sees the change; FMark::Id is never reused), and the
	// counts run on with the cleared marks counted as dropped, so Made - Dropped is always the marks held.
	const uint64 Serial = State->Serial + 1;
	const uint64 LastPiece = State->LastPiece;
	const uint64 LastMark = State->LastMark;
	FMarkStats Stats = State->Stats;
	Stats.Dropped += State->Marks.Num();
	*State = FState();
	State->Serial = Serial;
	State->LastPiece = LastPiece;
	State->LastMark = LastMark;
	State->Stats = Stats;
}

TConstArrayView<FMark> FLoose::Marks() const
{
	return State->Marks;
}

uint64 FLoose::MarkSerial() const
{
	return State->Serial;
}

SIZE_T FLoose::MarkBytes() const
{
	SIZE_T Bytes = State->Marks.GetAllocatedSize() + State->MarkPiece.GetAllocatedSize() + sizeof(CourtDoor::Scuff::Patch)
		+ State->TurretTrails.GetAllocatedSize();
	for (const FMark& M : State->Marks)
	{
		Bytes += M.Corners.GetAllocatedSize() + M.Colours.GetAllocatedSize();
	}
	return Bytes;
}

const FMarkStats& FLoose::MarkStats() const
{
	return State->Stats;
}

EGround GroundUnder(const simcore::GameplayGrid* Grid, FVector2f AtM)
{
	if (!Grid)
	{
		return EGround::Soil; // the look-dev plain: grass
	}
	if (!FMath::IsFinite(AtM.X) || !FMath::IsFinite(AtM.Y))
	{
		return EGround::None;
	}
	const simcore::CellXY C = simcore::cellOf({AtM.X, AtM.Y});
	if (!Grid->inBounds(C.x, C.y) || simcore::featureOfCell(Grid, C) != simcore::Feature::None)
	{
		return EGround::None;
	}
	using simcore::TerrainClass;
	switch (Grid->terrainAt(static_cast<uint32>(C.x), static_cast<uint32>(C.y)))
	{
	case TerrainClass::Open:
	case TerrainClass::Track:
	case TerrainClass::Field:
	case TerrainClass::Forest: return EGround::Soil;
	case TerrainClass::Road:
	case TerrainClass::Urban: return EGround::Paving;
	default: return EGround::None; // marsh, water, a class added later
	}
}
} // namespace ContentionPlates

namespace ContentionPlates
{
FIntPoint MarkTile(const FVector& Origin)
{
	return FIntPoint(FMath::FloorToInt32(Origin.X / MarkTileCm), FMath::FloorToInt32(Origin.Y / MarkTileCm));
}

FVector MarkTileOrigin(FIntPoint Tile)
{
	return FVector(Tile.X * MarkTileCm, Tile.Y * MarkTileCm, 0.0);
}

void BuildMarkSection(TConstArrayView<const FMark*> Marks, const FVector& TileOrigin, FMarkSection& Out)
{
	Out.Reset();
	for (const FMark* M : Marks)
	{
		const FVector Offset = M->Origin - TileOrigin; // the batch origin subtracted once (SKID.md 4)
		for (int32 F = 0; F < M->Colours.Num() && 3 * F + 2 < M->Corners.Num(); ++F)
		{
			const FVector A = Offset + FVector(M->Corners[3 * F]);
			const FVector B = Offset + FVector(M->Corners[3 * F + 1]);
			const FVector C = Offset + FVector(M->Corners[3 * F + 2]);
			// Codex's (b - a) x (c - a) of his own winding; the corners are stored a, c, b, so here (C - A) x (B - A): up.
			const FVector Normal = FVector::CrossProduct(C - A, B - A).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
			for (const FVector& V : {A, B, C})
			{
				Out.Triangles.Add(Out.Vertices.Add(V));
				Out.Normals.Add(Normal);
				Out.Colours.Add(M->Colours[F]);
			}
		}
	}
}
} // namespace ContentionPlates
