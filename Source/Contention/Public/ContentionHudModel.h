#pragma once

#include "CoreMinimal.h"
#include "simcore/command.h"
#include "simcore/data.h"

// Pure rules of the player HUD (docs/design/hud.md, #138), kept apart from the canvas drawing so the automation tests
// can check them (ContentionHudModelTests.cpp, T-HUD-1..4). Everything here is presentation: it reads values the sim
// already decided and never feeds anything back (CLAUDE.md rule 3). Pixels are reference pixels (1600 x 900) unless
// stated.
namespace ContentionHud
{
// The selection green (#94): selection rings, drag box, selected outlines, normal-pace move lines (hud.md 1).
inline const FLinearColor SelectionGreen(0.35f, 0.9f, 0.47f, 1.f);

// --- Squad identity (hud.md section 4) ---------------------------------------------------------------------------

// The unit glyph inside an icon frame (simplified APP-6).
enum class EGlyph : uint8
{
	Infantry,    // crossed lines corner to corner (rifle, recon, mortar, air defence, generic squads)
	MachineGun,  // cross with a dot below the crossing
	AntiTank,    // inverted V
	Engineer,    // cross with a bar across the top
	Tracked,     // oval (mbt)
	Armoured,    // oval with a cross inside (ifv, apc)
	Letter,      // the class id's first letter (truck, artillery, aa, air)
};

struct FGlyph
{
	EGlyph Kind = EGlyph::Infantry;
	TCHAR Letter = 0; // EGlyph::Letter only, upper case
};

CONTENTION_API FGlyph GlyphFor(simcore::UnitClass Class, simcore::UnitRole Role);

// One squad as the namer sees it. UnitType simcore::kNoUnitType is a generic squad (tests, benchmarks).
struct FSquadKey
{
	uint32 Owner = 0;
	uint32 UnitType = simcore::kNoUnitType;
};

struct FSquadName
{
	FString Name;  // "Rifle Squad 2", "Weapons Team", "Squad 5"
	FString Short; // on the icon: the ordinal ("2") if there is one, else empty
};

// Display names for every squad, in squad index order (hud.md section 4): the unit's name, plus an ordinal counted in
// squad index order per owner and unit type when that owner has the type more than once. UnitName gives the
// units.csv name of a unit type.
CONTENTION_API TArray<FSquadName> DisplayNames(TConstArrayView<FSquadKey> Squads,
	TFunctionRef<FString(uint32 UnitType)> UnitName);

// --- Squad state (hud.md section 5.2) ----------------------------------------------------------------------------

enum class ESquadState : uint8
{
	Ok,
	Suppressed,
	Pinned,
	Broken,
};

// Counts over a squad's living suppressible members (infantry, engineers; for an enemy, only the spotted ones).
struct FStateCounts
{
	int32 Living = 0;
	int32 Pinned = 0;
	int32 Suppressed = 0;
};

// First that applies: broken; no suppressible member (a vehicle): OK; half or more pinned: PINNED; half or more
// pinned or suppressed: SUPPRESSED; else OK.
CONTENTION_API ESquadState SquadState(bool bBroken, const FStateCounts& Counts);
CONTENTION_API const TCHAR* StateWord(ESquadState State); // "OK", "SUPPRESSED", ...

// --- Orders as the HUD shows them (hud.md sections 5.3, 6, 7.2) --------------------------------------------------

// Mirrors of sim order state the sim does not expose yet; the HUD shows the defaults until it does.
// TODO(#118): read the squad's pace from simcore::Squad once move paces land.
enum class EPace : uint8
{
	Normal,
	Fast,
	Careful,
};

// TODO(#119): read the squad's fire mode from simcore::Squad once fire modes land.
enum class EFireMode : uint8
{
	FireAtWill,
	ReturnFire,
	HoldFire,
};

CONTENTION_API const TCHAR* FireModeWord(EFireMode Mode); // "FIRE AT WILL", ...

// No ContactHalt event seen for the squad.
inline constexpr uint32 NoContactHalt = MAX_uint32;

struct FOrderInputs
{
	bool bBroken = false;
	bool bMoving = false;
	bool bFallingBack = false; // TODO(#120): simcore::Squad::fallingBack
	EPace Pace = EPace::Normal;
	// Sim ticks since the squad's last ContactHalt event (TODO(#118): the event, with careful pace), or NoContactHalt.
	uint32 TicksSinceContactHalt = NoContactHalt;
};

// The card's order label, first that applies: "Broken: running" / "Broken"; "Falling back"; "Moving" / "Moving fast" /
// "Moving careful"; "Halted: contact" while TicksSinceContactHalt <= ContactHaltTicks; "Holding".
CONTENTION_API FString OrderLabel(const FOrderInputs& In, uint32 ContactHaltTicks);
// The small card's one word, same precedence: Broken, Back, Move/Fast/Careful, Halt, Hold.
CONTENTION_API FString OrderWord(const FOrderInputs& In, uint32 ContactHaltTicks);

// How a moving squad's line to its destination is drawn (hud.md section 7.2).
enum class EMoveLine : uint8
{
	Normal,   // selection green, solid
	Fast,     // yellow, solid, ">>" at the ring
	Careful,  // cyan, dashed
	FallBack, // orange-red, dashed (fall-back order, or a broken squad running)
};

CONTENTION_API EMoveLine MoveLineFor(const FOrderInputs& In);
CONTENTION_API bool IsDashed(EMoveLine Line);

// The order bar's buttons (hud.md section 6.1), in bar order: row 1 then row 2.
enum class EOrderButton : uint8
{
	Move,
	Fast,
	Careful,
	Stop,
	Face,
	FallBack,
	FireAtWill,
	ReturnFire,
	HoldFire,
	Count
};

CONTENTION_API const TCHAR* ButtonLabel(EOrderButton Button);
CONTENTION_API int32 ButtonRow(EOrderButton Button); // 0 or 1
// Whether the sim has this order yet. The others draw disabled until their issue lands.
CONTENTION_API bool IsButtonAvailable(EOrderButton Button);

// The part of segment A..B inside Box, as fractions [OutEnter, OutLeave] of the way from A to B (Liang-Barsky).
// False if none of it is inside.
CONTENTION_API bool ClipSegment(FVector2D A, FVector2D B, const FBox2D& Box, double& OutEnter, double& OutLeave);

// --- Icon declutter (hud.md section 7.1) -------------------------------------------------------------------------

struct FIconBox
{
	FVector2D Anchor; // screen pixels: where the icon's bottom centre wants to be
	FVector2D Size;   // the frame's box, pixels
	bool bSelected = false;
	uint32 Squad = 0;
};

// Where each icon's bottom centre goes, in input order. Selected icons are placed first, then the rest; within each,
// largest anchor y first (nearest the camera), ties by squad index. An icon whose box overlaps an already placed box
// (a selected icon: only placed selected boxes) moves up by its own height + GapPixels, at most MaxMoves times, then
// is placed anyway.
CONTENTION_API TArray<FVector2D> Declutter(TConstArrayView<FIconBox> Icons, float GapPixels, int32 MaxMoves);
} // namespace ContentionHud
