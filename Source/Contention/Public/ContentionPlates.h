#pragma once

#include "CoreMinimal.h"
#include "Templates/Function.h"

// Codex's moving side plates for the ADC tank (#1187; tools/art/court/ARDENT.md, SPUR.md, ardent_sides.h, spur_sides.h): fourteen
// skirt plates on a carrier rail on the hull, a stowage rack on the turret. A confirmed armour hit the sim already resolved (its
// Bounce or Penetration verdict, its HullContact, #1107) is traced from the shooter to the hull contact the battle already draws
// (ContentionVfx::HullContactLocal) against the plates still mounted: a bounce scrapes the plate it meets, a penetration tears a
// hole through it, and a penetration the sim also damaged the vehicle with (its VehicleDamaged) may tear the plate off. The torn
// plate falls on the drawn ground under Codex's solver (CourtDoor::Flight, 120 Hz) and rests there; its neighbours swing on their
// upper pins. A line that meets no plate, or passes through a hole, keeps the hull contact. Presentation only: nothing in the sim
// reads any of it (rule 3), and every decision about the hit stays the sim's.
//
// Two plate sets (Contention.Plates, chosen when a vehicle is made, one set per vehicle, ARDENT.md): Original, the fourteen
// SM_Ardent_Plate of ArdentDamage916; Spur, Codex's shorter Deep / Lift / Fold sheets (Spur916Kit, CourtDoor::Spur::station picks
// one per seat). Both use the same rail, rack and masked plate material. Fixed keeps #1175's Ardent916 fittings (ContentionFittings)
// and draws none of this: never both (SPUR.md: "Exclude the fixed fittings in Ardent916 throughout").
//
// Frames: the physical hull frame is Codex's driving frame and the battle hull's own (cm; +X forward, +Y right, Z up, origin on the
// ground under the hull centre). Every mesh of the kit is in the kit frame (local_yaw_deg -90): drawn at a physical pose P it is
// turned -90 degrees in yaw first (ARDENT.md 1: "Apply the kit's local -90 yaw to every render pose").
namespace ContentionPlates
{
enum class ESet : uint8
{
	Fixed,    // #1175's fixed fittings, no moving plates
	Original, // ArdentDamage916: fourteen SM_Ardent_Plate
	Spur,     // Spur916Kit: Deep, Lift, Fold by seat
	Count
};
// The meshes, in the order of their instanced batches in the battle view. Plate .. Fold are the plate shapes.
enum class EMesh : uint8
{
	Rail,
	Rack,
	Plate,
	Deep,
	Lift,
	Fold,
	Count
};
inline constexpr int32 MeshCount = static_cast<int32>(EMesh::Count);
inline constexpr int32 Stations = 14;      // CourtDoor::Ardent::count (static_assert in the .cpp)
inline constexpr int32 CustomFloats = 6;   // ardent_skin.py SLOTS: paint seed, damage, contact X, contact Z, heat, offset
inline constexpr int32 LoosePool = 8;      // loose plates in flight at once, in the whole battle (ARDENT.md 2: a dedicated Flight)
inline constexpr int32 RestingCap = 128;   // loose plates kept lying on the ground; the oldest goes first beyond this
// tools/unreal/setup_ardent_plates.py's folder and names (SM_Ardent_Rail .. SM_Spur_Fold, M_Ardent_Plate etc.).
inline const TCHAR* const Folder = TEXT("/Game/Units/Vehicles/Combat/Plates");
CONTENTION_API const TCHAR* MeshName(EMesh Mesh);
CONTENTION_API FString MeshPath(EMesh Mesh);
// The one unit the kit is for (Codex's packs: "unit": "adc_mbt"), the battle view's VehicleArts key for it, and HasKit's test.
inline const TCHAR* const KitUnit = TEXT("adc_mbt");
// Whether UnitId is KitUnit (any case).
CONTENTION_API bool HasKit(const FString& UnitId);
// The plate mesh seat Station draws in Set (Plate for Original; Deep, Lift or Fold for Spur); Count for Fixed or a bad station.
CONTENTION_API EMesh StationMesh(ESet Set, int32 Station);
CONTENTION_API const TCHAR* SetName(ESet Set);

// The contact tables compiled in (ContentionPlatesTable.inl, tools/unreal/plates_table.py) loaded into Codex's traced meshes.
CONTENTION_API bool TablesReady();

// The physical hull pose of a rail drawn at RailWorld (its world transform: the kit frame, so turned back +90 degrees in yaw).
CONTENTION_API FTransform HullFromRail(const FTransform& RailWorld);
// A kit mesh's world transform for a physical pose (Codex's Pose: a point p of the part sits at Hinge + Axes p).
CONTENTION_API FTransform RenderTransform(const FVector& Hinge, const FVector& X, const FVector& Y, const FVector& Z);

// One drawn instance: the mesh, its world transform and its six custom floats.
struct FInstance
{
	EMesh Mesh = EMesh::Count;
	FTransform Transform;
	float Data[CustomFloats] = {};
};
using FEmit = TFunctionRef<void(const FInstance&)>;
// The drawn ground: its height (world cm) under a world point (cm).
using FGround = TFunctionRef<double(double X, double Y)>;

// What a recorded hit did: the station it met (INDEX_NONE: none, the hull contact stands), where (world cm, the plate's face
// towards the shot), and whether the plate came off.
struct FHit
{
	int32 Station = INDEX_NONE;
	FVector Point = FVector::ZeroVector;
	FVector Normal = FVector::ZeroVector;
	bool bReleased = false;
};

class FLoose;

// One vehicle's plates (CourtDoor::Ardent::History): its marks, lost seats and swinging neighbours, kept for its whole life.
class CONTENTION_API FTank
{
public:
	explicit FTank(ESet InSet);
	~FTank();
	FTank(const FTank&) = delete;
	FTank& operator=(const FTank&) = delete;

	ESet GetSet() const { return Set; }
	uint64 Lifetime() const { return Key; }
	// The hull pose this frame (physical frame, world), for its velocity and spin at the moment a plate comes off.
	void Observe(const FTransform& Hull, double Now);
	// One admitted armour hit on this hull (ARDENT.md 2), in arrival order: From the shooter, Wear the drawn hull contact and its
	// face's outward unit normal (world), Hull the physical hull pose now. Pool: where a torn plate goes (null: no loss allowed,
	// the plate keeps its hole). Every call consumes one event number.
	FHit Record(const FTransform& Hull, const FVector& From, const FVector& Wear, const FVector& WearNormal, bool bPenetration,
		FLoose* Pool);
	// What Record would meet now (no change): for where the tracer ends when the shot is fired.
	FHit Predict(const FTransform& Hull, const FVector& From, const FVector& Wear, const FVector& WearNormal, bool bPenetration) const;
	// The neighbours' swing, by unpaused game seconds (also while unseen).
	void Advance(double Seconds);
	// The mounted plates (lost seats skipped) at Hull, with Heat (0..1, a burning wreck's char) in their data.
	void DrawPlates(const FTransform& Hull, float Heat, FEmit Emit) const;
	// Seats lost, and the station's mark (0 clean, 1 scrape, 2 hole).
	int32 Lost() const;
	int32 Damage(int32 Station) const;

private:
	struct FState;
	ESet Set;
	uint64 Key = 0;
	uint64 Sequence = 0;
	TUniquePtr<FState> State;
	FTransform LastHull = FTransform::Identity;
	double LastAt = -1.0;
	FVector Velocity = FVector::ZeroVector; // cm/s
	FVector Spin = FVector::ZeroVector;     // rad/s
};

// The battle's loose plates: up to LoosePool falling (Codex's solver, 120 Hz fixed ticks on the drawn ground), then lying still.
class CONTENTION_API FLoose
{
public:
	FLoose();
	~FLoose();
	FLoose(const FLoose&) = delete;
	FLoose& operator=(const FLoose&) = delete;

	// Where a piece came to rest (its pin, world cm) and how far the ground under it tilts there (degrees from level).
	struct FLanding
	{
		FVector At = FVector::ZeroVector;
		double TiltDeg = 0.0;
	};
	// Falls by Seconds of unpaused game time on Ground. Returns the ground strikes this step (Codex's RoadHit with an impulse);
	// Landed, when given, gets one entry per piece that came to rest in it.
	int32 Tick(double Seconds, FGround Ground, TArray<FLanding>* Landed = nullptr);
	void Draw(FEmit Emit) const;
	int32 Moving() const;
	int32 Resting() const;
	// Drops every piece of a vehicle's plates (a look-dev rebuild: ARDENT.md 3, "retire loose bodies separately on reset").
	void Retire(uint64 Lifetime);
	void Reset();

private:
	friend class FTank;
	struct FState;
	TUniquePtr<FState> State;
};
} // namespace ContentionPlates
