#pragma once

#include "CoreMinimal.h"

// Codex's split light-vehicle doors (#907, tools/art/court/DOORS.md): the battle view keeps an LTV on its single hull until a
// confirmed side hit strikes one of its four doors; from then on it draws the hull with four door holes (the carrier) and each
// door as its own piece, whole, with its pane broken, bent, or gone. The choice is cosmetic: the sim decides the hit, its
// verdict (Bounce / Penetration) and which side it struck (CombatEvent::contact, #1107); this picks which door the drawn line
// meets and what that does to it. Nothing in the sim reads it (rule 3).
//
// Frames: the hull frame is the vehicle's, Unreal cm, X forward, Y right, Z up, origin on the ground under the hull's centre
// (the driving carrier's own frame). A door's frame hangs on its pin: a point p of the door sits at Pin + Rotation * p.
// Data: ContentionLtvDoorsTable.inl, written by tools/unreal/ltv_doors_table.py from Codex's doors.json.
namespace ContentionLtvDoors
{
// Codex's keys: neg is the vehicle's right (+Y), pos its left (-Y). Table and array order.
enum class EKey : uint8
{
	NegFront,
	NegRear,
	PosFront,
	PosRear,
	Count
};
inline constexpr int32 KeyCount = static_cast<int32>(EKey::Count);
// A door's state, in the order damage goes: never back (no repair, no timer). Whole: as built. Broken: its pane gone, jagged
// remnants on the seal. Bent: the latch dropped and the frame twisted. Missing: no door. The first three are Codex's shapes.
enum class ESkin : uint8
{
	Whole,
	Broken,
	Bent,
	Missing
};
inline constexpr int32 ShapeCount = 3; // Whole, Broken, Bent: the skins drawn with a mesh
// The driving carrier's pose: intact, or damaged (immobilised: lowered and leaning).
enum class EPose : uint8
{
	Intact,
	Damaged,
	Count
};
// What a line meets first: nothing (a pillar, the bonnet, a door on the other side), a door's plate or its whole pane.
enum class ESurface : uint8
{
	None,
	Plate,
	Glass
};

struct FDoors
{
	ESkin Skin[KeyCount] = {ESkin::Whole, ESkin::Whole, ESkin::Whole, ESkin::Whole};
	// Drawn split: any door no longer whole. An LTV that was never struck there keeps its single hull.
	bool IsSplit() const;
	friend bool operator==(const FDoors&, const FDoors&) = default;
};

struct FContact
{
	ESurface Surface = ESurface::None;
	EKey Key = EKey::Count;
	FVector Point = FVector::ZeroVector; // hull frame, cm
	float Along = 0.f;                   // the share of From -> To where it was met (0..1)
};

// The SHA-256 of the doors.json the compiled-in table was written from (tools/unreal/ltv_doors_table.py's pin).
CONTENTION_API const TCHAR* TableSha256();
// The unit has the split kit's data (adc_ltv, edp_ltv; any case, ContentionUnitArt::AssetId).
CONTENTION_API bool HasKit(const FString& UnitId);
// Where the door of Key hangs in Pose (hull frame) and the pose's door-to-hull rotation; false without the kit.
CONTENTION_API bool DoorMount(const FString& UnitId, EPose Pose, EKey Key, FVector& OutPin, FQuat& OutRotation);

// The first door surface the line From -> To (hull frame, cm) meets, among the doors on the struck side only: the sim's
// contact side, +1 for its left (pos keys), -1 for its right (neg keys); 0 (not a side hit) meets nothing. Only a line that
// travels inward across that side counts (it entered from outside). A door's surfaces are those of its current skin at LOD0
// (Codex's faces_cm): plate and pane when whole, the plate only when broken or bent, nothing when missing.
// A line that moves more than MaxAlongPerInward cm along the hull (X) or MaxRisePerInward cm up or down (Z) per cm it travels
// inward is too grazing to pick a door, and meets nothing (tools/art/court/DOOR_CONTACT.md).
CONTENTION_API FContact Resolve(const FString& UnitId, EPose Pose, const FDoors& Doors, int32 Side, const FVector& From,
	const FVector& To);
inline constexpr double MaxAlongPerInward = 3.0;
inline constexpr double MaxRisePerInward = 1.0;
// The drawn aim point at a vehicle stops short of its hull (UContentionVfxComponent::AimPoint: VehicleHalfCm, 180 cm, out from
// its centre toward the shooter, wider than the light vehicle's 105 cm half-width), so the line a door is looked for on runs on
// along the same direction this far past it: through the whole body.
inline constexpr double ThroughHullCm = 400.0;
// To carried ThroughHullCm further along From -> To; To itself when the two points meet or either is not finite.
CONTENTION_API FVector ThroughHull(const FVector& From, const FVector& To);

// What a confirmed hit on a door does to it (cosmetic, from the sim's verdict and the weapon's weight): a bounce leaves it; a
// penetration through the pane (glass) breaks it, whatever the round (tools/art/court/DOOR_CONTACT.md 3: "glass can lose its
// pane. plate can bend or separate"); through the plate it bends the door, or tears it off for a heavy round (bHeavy: an
// anti-tank weapon or a cannon). Never back: a door is left as it is when the result would be less damaged.
CONTENTION_API ESkin Respond(ESkin Old, ESurface Surface, bool bPenetration, bool bHeavy);
// A weapon of this damage (data/weapons.csv `damage`) is heavy: the anti-tank rocket and missiles, the tank guns (7-9), not the
// machine guns and autocannon (1-3).
inline constexpr float HeavyDamage = 7.f;

// Asset names (tools/unreal/setup_ltv_doors.py); empty for an unusable unit id. Shape is Whole, Broken or Bent.
CONTENTION_API const TCHAR* KeyName(EKey Key);
CONTENTION_API FString DrivingCarrierPath(const FString& UnitId, EPose Pose);
CONTENTION_API FString DrivingPanelPath(const FString& UnitId, EKey Key, ESkin Shape);
// Codex's one-piece driving hull with the four whole doors (#1174, Closed907; tools/unreal/setup_ltv_marks.py).
CONTENTION_API FString ClosedHullPath(const FString& UnitId, EPose Pose);
// The wreck kit: Body is the Wreck13 body's label ("burnt", "disabled", "turret_off").
CONTENTION_API FString WreckCarrierPath(const FString& UnitId, const TCHAR* Body);
CONTENTION_API FString WreckPanelPath(const FString& UnitId, const TCHAR* Body, EKey Key, ESkin Shape);
// The wreck carrier's socket a panel hangs on (its mount, Door_<key>).
CONTENTION_API FName DoorSocket(EKey Key);
} // namespace ContentionLtvDoors
