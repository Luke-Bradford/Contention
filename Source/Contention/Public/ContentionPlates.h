#pragma once

#include "CoreMinimal.h"
#include "Templates/Function.h"

namespace simcore
{
class GameplayGrid;
}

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
// The meshes, in the order of their instanced batches in the battle view. Plate .. Fold are the plate shapes; Carrier, Cage and
// Load are Codex's stowage (#1250, below), drawn in place of Rail and Rack while Contention.Pannier is on.
enum class EMesh : uint8
{
	Rail,
	Rack,
	Plate,
	Deep,
	Lift,
	Fold,
	Carrier,
	Cage,
	Load,
	Count
};
inline constexpr int32 MeshCount = static_cast<int32>(EMesh::Count);
// #1187's six meshes (Rail .. Fold): the plates need every one of them. The stowage meshes after them are optional (without them a
// tank keeps the rail and rack).
inline constexpr int32 PlateKitMeshes = static_cast<int32>(EMesh::Carrier);
// Whether Mesh is one of the stowage meshes (Carrier, Cage, Load).
CONTENTION_API bool IsPannier(EMesh Mesh);
inline constexpr int32 Stations = 14;      // CourtDoor::Ardent::count (static_assert in the .cpp)
inline constexpr int32 CustomFloats = 6;   // ardent_skin.py SLOTS: paint seed, damage, contact X, contact Z, heat, offset
inline constexpr int32 LoosePool = 8;      // loose plates in flight at once, in the whole battle (ARDENT.md 2: a dedicated Flight)
inline constexpr int32 RestingCap = 128;   // loose plates kept lying on the ground; the oldest goes first beyond this
// tools/unreal/setup_ardent_plates.py's folder and names (SM_Ardent_Rail .. SM_Spur_Fold, M_Ardent_Plate etc.); the stowage meshes
// (SM_Pannier_Carrier, SM_Pannier_Cage, SM_Pannier_Load, M_Pannier_*) are tools/unreal/setup_pannier.py's, in the same folder.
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
// The stowage mesh drawn in place of Mesh while the stowage is on (Rail -> Carrier, Rack -> Cage); Mesh itself otherwise.
CONTENTION_API EMesh Stowed(EMesh Mesh, bool bPannier);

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

// --- Turret stowage (#1250; tools/art/court/PANNIER.md, pannier_contact.h) ---
// Codex's Pannier916Kit: SM_Pannier_Carrier in place of the rail on the hull pivot, SM_Pannier_Cage in place of the rack and
// SM_Pannier_Load (masked canvas) on the same turret pose, all three turned by the kit's -90 degrees (PANNIER.md: "Never stack the
// two racks"). The load tears where a confirmed hit's line runs through it to the turret steel behind it
// (CourtDoor::Pannier::Load): a bounce scuffs it, a penetration cuts and slumps it, once per vehicle (a first penetration replaces a
// scuff, later shots keep that tear). Drawn on the live intact turret only (PANNIER.md: "This test covers the seated intact mesh"):
// not on the damaged turret, a wreck's top or a thrown one ("Do not extend the fixed-gravity cloth effect to a flying turret or
// reuse the intact support surface on the bent model"). Presentation only: never in the sim, sight, cover or collision.
//
// The traced shapes, read once from the project's Content (tools/unreal/setup_pannier.py copies them there after checking every
// hash against pannier_release.json and steel_release.json): Codex's load table (ring frame) and the Steel907 tables of the ADC
// tank's own intact hull and turret meshes (each mesh's own frame; their source uassets' hashes are the ones steel_release.json
// pins). The turret mesh's frame is the physical ring frame (+X forward, origin on the ring; intact pose: ContentionFittings's
// identity delta), so one pose serves both turret tables.
inline const TCHAR* const PannierTableDir = TEXT("Units/Vehicles/Combat/Plates/Pannier"); // under FPaths::ProjectContentDir()
inline const TCHAR* const PannierLoadFile = TEXT("load.raw");
inline const TCHAR* const PannierHullFile = TEXT("adc_mbt_Hull.raw");
inline const TCHAR* const PannierTurretFile = TEXT("adc_mbt_Turret.raw");
// The tables' vertex and triangle counts (their headers): a file that does not match is refused.
inline constexpr uint32 PannierLoadCounts[2] = {13388, 6960};
inline constexpr uint32 PannierHullCounts[2] = {25157, 43276};
inline constexpr uint32 PannierTurretCounts[2] = {2460, 4484};
// The three tables loaded (once, on first use, from any thread that asks first).
CONTENTION_API bool PannierTablesReady();
// pannier_study.py: the paint seeds of the carrier (the rail's) and of the cage and load (the rack's).
inline constexpr float CarrierSeed = 0.17f;
inline constexpr float CargoSeed = 0.35f;
// How far past the drawn hull contact a hit's line is traced for the steel it meets first (cm): the contact is on the hull's box,
// outside the drawn steel, and the line runs on through the whole tank (the hull table is 759 cm long, 359 cm wide, 283 cm high).
inline constexpr double CargoThroughCm = 1000.0;
// What a hit did to the load: the steel the line met first (none, hull or turret: Codex's Steel::Part), where (world cm), and the
// load's mark after it (0 clean, 1 scuff, 2 tear) and whether this hit made or changed it.
struct FCargoHit
{
	enum class EPart : uint8
	{
		None,
		Hull,
		Turret,
	};
	EPart Part = EPart::None;
	FVector Face = FVector::ZeroVector;
	int32 Mark = 0;
	bool bChanged = false;
};

// --- Ground marks (#1229; tools/art/court/SKID.md, plate_scuff.h) ---
// A released Spur sheet that strikes the drawn ground leaves Codex's scuff (CourtDoor::Scuff::Trail): a torn cut in soil, a rub
// and chips on paving, darker and glossier when wet. At most MarksPerPiece per sheet; each goes with its sheet (a resting plate
// pushed out past RestingCap, one that left the map, a retired vehicle's). Presentation only: never in the sim or in collision.
enum class EGround : uint8
{
	None,   // water, marsh, a feature's cell (hedge, wall, building, prop, ruin), off the map: no mark
	Soil,   // open ground, fields, tracks, woods; the look-dev plain
	Paving, // roads and built-up ground
};
// The ground under a point (sim metres) of the sim's grid; null grid: the look-dev plain (soil).
CONTENTION_API EGround GroundUnder(const simcore::GameplayGrid* Grid, FVector2f AtM);
// tools/unreal/setup_plate_marks.py's copy of Codex's M_PlateScuff (opaque, vertex colour = linear RGB + roughness).
inline const TCHAR* const MarkMaterialPath = TEXT("/Game/Units/Vehicles/Combat/Plates/M_PlateScuff.M_PlateScuff");
inline constexpr int32 MarksPerPiece = 3;  // CourtDoor::Scuff::Trail::limit (static_assert in the .cpp)
inline constexpr int32 MarkFaceCap = 96;   // CourtDoor::Scuff::Patch::capacity (static_assert in the .cpp)
inline constexpr double MarkImpulse = 75.0; // SKID.md: only strikes above this (cm/s per unit mass) are offered to the trail
// Every sheet that can exist at once (in flight or lying) times its marks: the pool can never hold more.
inline constexpr int32 MarkCap = (LoosePool + RestingCap) * MarksPerPiece;

// What a mark lies on at a point (world cm): its ground and wetness (0 dry .. 1 wet).
struct FMarkGround
{
	EGround Ground = EGround::None;
	double Wet = 0.0;
};
// How FLoose::Tick makes marks: the ground class and wetness, the drawn ground's height (world cm, NaN where there is none:
// the whole mark is then dropped) and whether the vehicle a sheet came off is shown to the local player now (fog of war: a
// strike the player cannot see leaves no mark, SKID.md "skip hidden events").
struct FMarkInput
{
	TFunctionRef<FMarkGround(double X, double Y)> Surface;
	TFunctionRef<double(double X, double Y)> Height;
	TFunctionRef<bool(uint64 Lifetime)> Seen;
};
// One mark: Codex's faces, three corners each in Unreal's winding (front face up), relative to Origin (the strike, world cm),
// and one colour per face (linear RGB, A the roughness; SKID.md "no sRGB transfer").
struct FMark
{
	uint64 Id = 0;       // rising, never reused in a session
	uint64 Lifetime = 0; // the vehicle the sheet came off (FTank::Lifetime)
	FVector Origin = FVector::ZeroVector;
	TArray<FVector3f> Corners;
	TArray<FColor> Colours;
};
// What the mark pass did, for the summary line and the on/off measurements: counts since the pool was made (Reset keeps them and
// counts the marks it clears as dropped, so Made - Dropped is always the marks held).
struct FMarkStats
{
	int32 Offered = 0;      // strikes above MarkImpulse from a sheet that can mark
	int32 Hidden = 0;       // of them, from a vehicle not shown (fog)
	int32 NoGround = 0;     // on no ground (EGround::None: water, marsh, a feature's cell, off the map)
	int32 Made = 0;         // the trail kept a mark
	int32 Dropped = 0;      // marks gone with their sheet
	int64 SurfaceQueries = 0;
	int64 HeightQueries = 0;
	double RecordSeconds = 0.0; // inside the trail and the ground lookups
};

// The battle draws the marks one opaque mesh per square of MarkTileCm of ground (SKID.md 4: "one bounded batch per visible area"),
// rebuilt only when a mark in it is made or dropped, vertices relative to the square's corner (MarkTileOrigin).
inline constexpr double MarkTileCm = 6400.0; // 64 m
CONTENTION_API FIntPoint MarkTile(const FVector& Origin);
CONTENTION_API FVector MarkTileOrigin(FIntPoint Tile);
// One square's mesh section: three vertices a face (each with the face's colour and its geometric normal, SKID.md 4), no UVs.
struct FMarkSection
{
	TArray<FVector> Vertices;
	TArray<int32> Triangles;
	TArray<FVector> Normals;
	TArray<FColor> Colours;
	void Reset()
	{
		Vertices.Reset();
		Triangles.Reset();
		Normals.Reset();
		Colours.Reset();
	}
};
CONTENTION_API void BuildMarkSection(TConstArrayView<const FMark*> Marks, const FVector& TileOrigin, FMarkSection& Out);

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

	// #1250: one admitted armour hit offered to the turret stowage's load, in arrival order, while the load is drawn. From the
	// shooter and Wear the drawn hull contact (world cm): the line From -> Wear, run on CargoThroughCm past Wear, is traced against
	// the drawn hull steel at HullMesh (the hull component's world transform) and the turret steel at Turret (the live intact
	// turret's world transform, which is also the physical ring pose); only a line whose first steel is the turret's, and which runs
	// through the load before it, marks the load (pannier_contact.h). Nothing when the tables did not load, the set is Fixed, or a
	// pose is scaled.
	FCargoHit RecordCargo(const FTransform& HullMesh, const FTransform& Turret, const FVector& From, const FVector& Wear,
		bool bPenetration);
	// The load's six instance floats (Load::pack: seed, mark, tear x, tear z, Heat, tear y; ring cm), and its mark (0, 1, 2).
	void CargoData(float Heat, float (&Out)[CustomFloats]) const;
	int32 CargoMark() const;

private:
	struct FState;
	ESet Set;
	uint64 Key = 0;
	uint64 Sequence = 0;
	uint64 CargoSequence = 0;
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
	// Landed, when given, gets one entry per piece that came to rest in it. Marks, when given, turns a released Spur sheet's
	// strikes into ground marks (#1229); without it no mark is made (the ones already made stay).
	int32 Tick(double Seconds, FGround Ground, TArray<FLanding>* Landed = nullptr, const FMarkInput* Marks = nullptr);
	void Draw(FEmit Emit) const;
	int32 Moving() const;
	int32 Resting() const;
	// The marks, oldest first; MarkSerial changes whenever one is made or dropped (nothing else changes a mark).
	TConstArrayView<FMark> Marks() const;
	uint64 MarkSerial() const;
	// The marks' own memory (their arrays and the scratch patch), in bytes.
	SIZE_T MarkBytes() const;
	const FMarkStats& MarkStats() const;
	// #1236: a contact of a vehicle's thrown turret (ContentionKeel, 240 Hz) offered to that turret's own trail, as a sheet's strike
	// is (Codex's keel_study.py marks the turret's contacts with the same scuff as the sheets'). SinceRelease is the contact's time
	// after the throw (s), counted in the trail's own steps (the sheets' solver ticks). The mark joins the sheets' (same pool, counts
	// and squares) and goes with the vehicle (Retire, Reset). False when no mark was made (too light, too soon after the last, no
	// ground there, unseen: In.Seen(Lifetime)).
	bool MarkTurret(uint64 Lifetime, uint32 Seed, double SinceRelease, const FVector& Point, const FVector& Normal, const FVector& Incoming,
		double Impulse, const FMarkInput& In);
	// Drops every piece of a vehicle's plates (a look-dev rebuild: ARDENT.md 3, "retire loose bodies separately on reset"), and its
	// thrown turret's marks.
	void Retire(uint64 Lifetime);
	void Reset();

private:
	friend class FTank;
	struct FState;
	TUniquePtr<FState> State;
};
} // namespace ContentionPlates
