#pragma once

#include "CoreMinimal.h"
#include "ContentionLtvDoors.h"

// Lasting marks on the split light-vehicle doors (#1174; Codex's tools/art/court/PLATE_SCARS.md and DENTS.md, ported from his
// plate_scars.h `CourtDoor::Paint`). A confirmed hit on a door's plate (the sim's verdict, the door #1147 already picked) leaves a
// mark: a bounce a scrape along the round's travel, a penetration a pit. Each door keeps its four latest marks for the vehicle's
// whole life, through immobilisation, fog and knockout; the drawn door mesh reads them from its 32 custom primitive floats.
// Cosmetic only: no hole, no debris, nothing the sim reads (rule 3).
//
// A sheet is the painted plate of one panel mesh, four corners in that mesh's own frame (cm): a -> c is the diagonal both
// triangles share (a b c and a c d), a -> b runs along the bottom toward the hinge (U), a -> d up the latch edge (V). A bent
// door's sheet is folded along that diagonal. Data: ContentionLtvPaintTable.inl, written by tools/unreal/ltv_paint_table.py
// from Codex's plates.json.
namespace ContentionLtvPaint
{
using ContentionLtvDoors::EKey;
using ContentionLtvDoors::ESkin;

// A point is on a sheet within 1 mm of its plane (Codex's planeToleranceCm, matched by his shader).
inline constexpr double PlaneToleranceCm = 0.10;
// The sheet's height (V) in cm, the same on every door; its width (U) is Width(Key).
inline constexpr double SheetHeightCm = 52.0;
CONTENTION_API float Width(EKey Key);

struct FQuad
{
	FVector A = FVector::ZeroVector, B = FVector::ZeroVector, C = FVector::ZeroVector, D = FVector::ZeroVector;
	// Both halves have an area (their doubled area squared above 1 cm^4) and finite corners.
	CONTENTION_API bool IsValid() const;
	// The point at U, V (0..1) on the folded sheet: Codex's sample(), the inverse of Project's mapping.
	CONTENTION_API FVector At(double U, double V) const;
};

// The meshes a door is drawn with: the driving panels (both driving poses share them) and the three Wreck13 bodies' panels, in
// the battle view's wreck-body order (WreckDoorBody: burnt, disabled, turret off).
enum class EBody : uint8
{
	Driving,
	Burnt,
	Disabled,
	TurretOff,
	Count
};

// The SHA-256 of the plates.json the compiled-in table was written from (tools/unreal/ltv_paint_table.py's pin).
CONTENTION_API const TCHAR* TableSha256();
// The sheet of the unit's (any case, ContentionUnitArt::AssetId) panel for that body, door and shape; null for a missing door,
// an out-of-range key or a unit without the kit.
CONTENTION_API const FQuad* Sheet(const FString& UnitId, EBody Body, EKey Key, ESkin Shape);

enum class EFinish : uint8
{
	None,
	Scrape,     // a bounce: a gouge along the round's travel
	Penetration // a pit
};

// One mark: U, V on the sheet (0..1), the travel's angle on the sheet (radians, 0 along U) and the radius (cm): positive a pit,
// negative a scrape, zero no mark.
struct FSlot
{
	float U = 0.f, V = 0.f, Angle = 0.f, Radius = 0.f;
	friend bool operator==(const FSlot&, const FSlot&) = default;
};

// What a door mesh's material reads (custom primitive data 0..31): the sheet's corners at 0..15 (xyz each, the width in cm at
// 3), then the four marks at 16..31 (U, V, angle, radius each). All zeros: no marks, the mesh keeps its own material.
struct FPaintData
{
	float Values[32] = {};
	bool IsMarked() const { return Values[3] != 0.f; }
	friend bool operator==(const FPaintData&, const FPaintData&) = default;
};

// A mark on Sheet at Point (that mesh's frame, cm) from a round travelling Incoming (same frame), Codex's project(): no mark
// (radius 0) for a point off the sheet or off its plane, a non-finite input, a radius outside 0.25..14 cm, no finish, or a
// scrape whose travel has no direction along the metal.
CONTENTION_API FSlot Project(const FQuad& Sheet, EKey Key, const FVector& Point, const FVector& Incoming, EFinish Finish, double RadiusCm);

// A door's four marks, oldest first.
struct FMarks
{
	FSlot Slots[4];
	// Adds a mark: into the first empty slot, else in place of the oldest scrape (the later ones move up); a pit is only ever
	// replaced by a later pit (the oldest), never by a scrape. False for no mark, a mark already there, or a scrape when all four
	// are pits.
	CONTENTION_API bool Add(const FSlot& Mark);
};

// The marks of one vehicle's four doors, kept with the vehicle (not the pooled door components), cleared with it.
struct FHistory
{
	FMarks Doors[ContentionLtvDoors::KeyCount];

	// Records a hit on Key's plate before its shape changes: Driving is the driving sheet of the shape the contact was resolved
	// against (Observed), Current the door's skin now (a stale contact, Current != Observed, records nothing), Local and
	// Incoming the contact and the round's travel in the door's frame (ContentionLtvDoors::DoorMount). Only a plate takes paint.
	// False: nothing was added (the door's shape change, if any, goes ahead regardless). Accepted: the mark added, else zero.
	CONTENTION_API bool RecordLocal(const FQuad* Driving, ESkin Current, ContentionLtvDoors::ESurface Surface, EKey Key, ESkin Observed,
		const FVector& Local, const FVector& Incoming, EFinish Finish, double RadiusCm, FSlot* Accepted = nullptr);
	// Any door has a mark: the vehicle is drawn split (a scrape shows on a whole door).
	CONTENTION_API bool Any() const;
	// What the drawn mesh of Key reads: Drawn is that mesh's sheet (null for a missing door). Zeros if the door has no mark or
	// the sheet is degenerate.
	CONTENTION_API FPaintData Pack(const FQuad* Drawn, EKey Key) const;
};

// The art radius of a mark (cm, Codex's 0.25..14 range): a light round's (machine guns, autocannon) smaller than a heavy one's
// (ContentionLtvDoors::HeavyDamage). Codex measured his 6 cm scrape and 9 cm pit at the game camera (PLATE_SCARS.md); a heavy
// round leaves those, a light one 4 and 5 cm (a 12.7-30 mm round's gouge, still a few pixels at 150 m).
CONTENTION_API double MarkRadiusCm(EFinish Finish, bool bHeavy);

// The battle's mark for one applied door hit (DENTS.md "Use the result already in the battle"): Contact is what
// ContentionLtvDoors::Resolve found in Pose for the line From -> To (hull frame, cm), Was the door's skin then (before Respond).
// On a plate, the contact and the travel go into that door's frame (DoorMount) and are recorded against the driving sheet of
// Was; a bounce scrapes, a penetration pits (the sim's verdict), sized by MarkRadiusCm. False: no mark (a pane, no mount, off
// the sheet, the same mark again).
CONTENTION_API bool RecordHit(FHistory& History, const FString& UnitId, ContentionLtvDoors::EPose Pose,
	const ContentionLtvDoors::FContact& Contact, ESkin Was, const FVector& From, const FVector& To, bool bPenetration, bool bHeavy,
	FSlot* Accepted = nullptr);

// Asset paths (tools/unreal/setup_ltv_marks.py). Plate13: the marked whole or broken door's material, per faction on a driving
// panel (adc, edp) and the char on a wreck panel. Dent: the marked bent door's instance (fold and marks), per mesh.
CONTENTION_API FString PlateMaterialPath(const FString& UnitId, EBody Body);
CONTENTION_API FString DentInstancePath(const FString& UnitId, EBody Body, EKey Key);
} // namespace ContentionLtvPaint
