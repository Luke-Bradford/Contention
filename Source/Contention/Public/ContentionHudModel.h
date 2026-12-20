#pragma once

#include "CoreMinimal.h"
#include "simcore/command.h"
#include "simcore/data.h"
#include "simcore/victory.h"

// Pure rules of the player HUD (docs/design/hud.md, #138), kept apart from the canvas drawing so the automation tests
// can check them (ContentionHudModelTests.cpp, T-HUD-1..4). Everything here is presentation: it reads values the sim
// already decided and never feeds anything back (CLAUDE.md rule 3). Pixels are reference pixels (1600 x 900) unless
// stated.
class UContentionOrderSettings;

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
	// Strategic symbols only (StrategicGlyphFor, #330): GlyphFor never returns these.
	Recon,       // one diagonal line
	Mortar,      // a ring with a dot
	Wheeled,     // an oval with a bar across it (ltv)
};

struct FGlyph
{
	EGlyph Kind = EGlyph::Infantry;
	TCHAR Letter = 0; // EGlyph::Letter only, upper case
};

CONTENTION_API FGlyph GlyphFor(simcore::UnitClass Class, simcore::UnitRole Role);

// --- Strategic zoom (campaign-battles.md 11, #330) -----------------------------------------------------------------

// The glyph of a strategic symbol: GlyphFor, except that recon, mortar and ltv squads get a glyph of their own (a
// mortar section and a scout team are not rifle squads once the 3D men are too small to tell apart).
CONTENTION_API FGlyph StrategicGlyphFor(simcore::UnitClass Class, simcore::UnitRole Role);

// Whether the camera is high enough to draw squads as symbols: at or above ThresholdMetres.
CONTENTION_API bool IsStrategicZoom(float HeightMetres, float ThresholdMetres);

// One symbol before merging: where it is on screen, whose it is, which unit type.
struct FSymbolItem
{
	FVector2D Anchor; // screen pixels
	uint32 Owner = 0;
	uint32 UnitType = simcore::kNoUnitType;
	bool bSelected = false; // a selected symbol merges only with other selected ones, so the selection stays visible
};

// Declutter by merging (campaign-battles.md 11): symbols of one owner and one unit type (and one selected state) whose
// anchors are closer than MergePixels to the group's first symbol become one group. Groups come out in the order of their
// first symbol; each lists its symbols' indexes in input order. Every input index is in exactly one group.
CONTENTION_API TArray<TArray<int32>> MergeSymbols(TConstArrayView<FSymbolItem> Items, float MergePixels);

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

// The HUD's own names for the sim's move paces and fire modes (orders.md 3, 4), with the conversions both ways.
enum class EPace : uint8
{
	Normal,
	Fast,
	Careful,
};

enum class EFireMode : uint8
{
	FireAtWill,
	ReturnFire,
	HoldFire,
};

CONTENTION_API const TCHAR* FireModeWord(EFireMode Mode); // "FIRE AT WILL", ...
CONTENTION_API EPace PaceOf(simcore::MovePace Pace);
CONTENTION_API simcore::MovePace ToSim(EPace Pace);
CONTENTION_API EFireMode FireModeOf(simcore::FireMode Mode);
CONTENTION_API simcore::FireMode ToSim(EFireMode Mode);

// The pace of a right click on ground (orders.md 2), first that applies: a pace armed from the order bar; Ctrl held:
// careful; the add key (Shift) held: normal, a plain move (no queue in M1); the second click of a double click: fast;
// else normal. The first click of a double click has already gone out as a normal move; the second replaces it.
CONTENTION_API EPace GroundClickPace(TOptional<EPace> Armed, bool bCarefulHeld, bool bAddHeld, bool bSecondClick);

// No ContactHalt event seen for the squad.
inline constexpr uint32 NoContactHalt = MAX_uint32;

// A squad's garrison state as the card shows it (simcore::GarrisonState; Approaching and Entering are both "entering").
enum class EGarrison : uint8
{
	None,
	Entering,    // walking to the door, or some men in and some out
	Garrisoned,  // every living man inside
	Exiting,     // leaving through the exit door, one man per door interval
};

struct FOrderInputs
{
	bool bBroken = false;
	bool bMoving = false;
	bool bFallingBack = false; // simcore::Squad::fallingBack
	EPace Pace = EPace::Normal;
	// Sim ticks since the squad's last ContactHalt event (TODO(#137): the event), or NoContactHalt.
	uint32 TicksSinceContactHalt = NoContactHalt;
	// Halted, and a living member with a cover cell is more than arriveRadius from its centre (formations.md 11.7).
	bool bTakingCover = false;
	// Garrison (buildings.md 13, #228): the state, the living men inside, the living men, and the building's kind ("house").
	EGarrison Garrison = EGarrison::None;
	int32 GarrisonInside = 0;
	int32 GarrisonLiving = 0;
	FString GarrisonKind;
	// Drills (drills.md 10 H-2, #840): the squad is on the ground after a contact (World::squadReacting), and a living
	// member is dragging a wounded man (World::soldierDragging) while the squad is halted.
	bool bReacting = false;
	bool bDragging = false;
	// World::squadBoundPhase (drills.md 10 H-2): 0 none, 1 team A is up (moving), 2 team B is up.
	uint8 BoundPhase = 0;
};

// The card's order label, first that applies: "Broken: running" / "Broken"; "Falling back"; the drills (drills.md 10 H-2):
// "Contact!" while bReacting, "Bounding: team A up" / "team B up" while BoundPhase is 1 / 2, "Dragging wounded" while bDragging and not moving; "Entering 3/9" (inside /
// living), "Garrisoned" (the big card adds " · house"), "Exiting 5 inside" (buildings.md 13); "Moving" / "Moving fast" /
// "Moving careful"; "Halted: contact" while TicksSinceContactHalt <= ContactHaltTicks; "Taking cover" (halted and
// bTakingCover); "Holding".
CONTENTION_API FString OrderLabel(const FOrderInputs& In, uint32 ContactHaltTicks);
// The small card's one word, same precedence: Broken, Back, Contact, Bound, Drag, Enter, Garr., Exit, Move/Fast/Careful, Halt,
// Cover, Hold.
CONTENTION_API FString OrderWord(const FOrderInputs& In, uint32 ContactHaltTicks);

// Garrison toasts (buildings.md 13, hud.md 9.2): "Rifle Squad 2 entered the church" (own GarrisonEntered, white) and
// "Rifle Squad 2 left the church" (own GarrisonExited after the squad broke, yellow). Kind is the building's kind.
CONTENTION_API FString GarrisonEnteredText(const FString& Squad, const FString& Kind);
CONTENTION_API FString GarrisonLeftText(const FString& Squad, const FString& Kind);

// --- Infantry transport (transport.md section 13, #402) -------------------------------------------------------------

// A rider squad's mount state as the card shows it (simcore::MountState: Approaching and Boarding are both "mounting").
enum class EMount : uint8
{
	None,
	Mounting,    // walking to the ramp or partly aboard
	Aboard,      // every living man aboard
	Dismounting, // getting out, one man per ramp interval
};

// The card's mount label, or empty for EMount::None: "Aboard Bulwark 1" (small "Abrd"), "Mounting 3/9" (aboard /
// living; small "Mount"), "Dismounting 5 aboard" (small "Dism"). It replaces the order label while the squad has a
// mount state.
CONTENTION_API FString MountLabel(EMount Mount, int32 Aboard, int32 Living, const FString& Carrier, bool bSmall);
// An own carrier's seats badge: "3/9" (aboard / seats).
CONTENTION_API FString SeatsBadge(int32 Aboard, int32 Seats);
// The cursor's FULL hint over an own carrier: the selected riders' living men (those not already aboard it) are more
// than its free seats. A hint only: the sim decides at the ramp (transport.md 5.2).
CONTENTION_API bool MountFull(int32 RidersLiving, int32 Aboard, int32 Seats);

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
	FireMission, // #188 (indirect-fire.md 9): row 1 after FALL BACK, drawn only while a selected squad is an indirect squad
	FireAtWill,
	ReturnFire,
	HoldFire,
	Smoke, // #197 (combat.md 6.8): row 2 after HOLD FIRE, drawn only while a selected squad can use smoke
	Screen, // #840 (drills.md 10 H-7): row 2 after SMOKE, a toggle drawn only while a selected squad carries grenades
	Carry,  // #1257 (crossing.md 5.2): row 2 after SCREEN, a toggle drawn only while a selected squad has wounded to carry
	Count
};

CONTENTION_API const TCHAR* ButtonLabel(EOrderButton Button);
CONTENTION_API int32 ButtonRow(EOrderButton Button); // 0 or 1
// Whether the sim has this order yet. The others draw disabled until their issue lands.
CONTENTION_API bool IsButtonAvailable(EOrderButton Button);

// The part of segment A..B inside Box, as fractions [OutEnter, OutLeave] of the way from A to B (Liang-Barsky).
// False if none of it is inside.
CONTENTION_API bool ClipSegment(FVector2D A, FVector2D B, const FBox2D& Box, double& OutEnter, double& OutLeave);

// --- Taking cover (formations.md 11.7, #175) ----------------------------------------------------------------------

// Ranks of a squad's living seekers (members whose class uses cover) against the squad's cover threat, from
// simcore::World::soldierCoverRank: 2 heavy cover or hidden, 1 light cover, 0 open.
struct FCoverCounts
{
	int32 Seekers = 0;
	int32 Rank2 = 0;
	int32 Rank1 = 0; // exactly rank 1
};

// The cover pip right of an own squad's icon frame.
enum class ECoverPip : uint8
{
	None,
	Outlined, // half or more of the seekers at rank >= 1
	Filled,   // half or more at rank 2
};

// One member of a halted squad is "taking cover" (formations.md 11.7) while the halt sent him to a new cell: his goal is
// that cover cell's centre (simcore writes GameplayGrid::cellCentre into it) and he is more than ArriveRadius from it. A
// man who stayed keeps the cell he stands in as his cover cell, anywhere inside it, and his goal is elsewhere: not
// taking cover. Metres. The goal is compared within GoalToleranceMetres, not bit for bit.
// TODO(#212): read a sim accessor instead once simcore exposes one.
inline constexpr float GoalToleranceMetres = 0.01f;
CONTENTION_API bool IsWalkingToCover(FVector2f At, FVector2f Goal, FVector2f CoverCellCentre, float ArriveRadius);

// Nothing while the squad moves, before it has a cover threat, or with no seekers (a vehicle). Enemy squads never get
// a pip: the caller does not ask for them.
CONTENTION_API ECoverPip CoverPip(bool bMoving, bool bHasCoverThreat, const FCoverCounts& Counts);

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

// --- Victory: top bar, points, toasts, banner (hud.md 7.5, 9; scenarios.md 7; #129) ----------------------------
// All of these format what the sim decided (simcore::World's victory API); none of them decides anything.

// The countdown clock (hud.md 9.1): "m:ss" of TicksRemaining / 20, rounded up to the second ("30:00", "2:00", "0:01").
CONTENTION_API FString ClockText(uint32 TicksRemaining);
// The clock of a scenario with no win condition: elapsed time, floor(Tick / 20) seconds, counting up.
CONTENTION_API FString ElapsedText(uint32 Tick);
// Red while fewer than RedBelowTicks remain (hud.md 9.1: 2,400).
CONTENTION_API bool IsClockRed(uint32 TicksRemaining, uint32 RedBelowTicks);

// Which side of a point's meter leans to, and how far round its ring is filled (|m| / C, 0..1).
enum class ELean : uint8
{
	None, // m == 0
	A,
	B,
};
CONTENTION_API ELean MeterLean(int32 Meter);
CONTENTION_API float MeterFill(int32 Meter, uint32 CaptureTicks);
// Both sides have a soldier on the point: the meter is frozen (scenarios.md 3.2).
inline bool IsContested(uint32 PresentA, uint32 PresentB) { return PresentA > 0 && PresentB > 0; }

// Who bleeds tickets and how fast (scenarios.md 4), shown as "-k/2s" next to that side (hud.md 9.1). Side 0 is A,
// 1 is B; Side is INDEX_NONE (and Rate 0) when the owned counts are equal.
struct FBleed
{
	int32 Side = INDEX_NONE;
	uint32 Rate = 0; // tickets per interval: the owned-points difference
};
CONTENTION_API FBleed BleedFor(uint32 OwnedByA, uint32 OwnedByB);
// "▼-1/2s": Rate tickets every IntervalTicks / 20 seconds.
CONTENTION_API FString BleedText(uint32 Rate, uint32 IntervalTicks);

// One line for a PointCaptured / PointNeutralised event, from the local player's view (hud.md 9.2).
struct FPointToast
{
	FString Text;
	bool bGoodForUs = false; // drawn in own colour if true, enemy colour if false
};
// PointCaptured: "Village captured" (we took it) / "Enemy captured Village".
CONTENTION_API FPointToast CapturedToast(const FString& PointName, bool bByUs);
// PointNeutralised: "Farm lost" (it was ours) / "Ridge neutralised" (it was theirs).
CONTENTION_API FPointToast NeutralisedToast(const FString& PointName, bool bWasOurs);

// One line of the feed (hud.md 9.2).
struct FFeedLine
{
	FString Text;
	FLinearColor Colour = FLinearColor::White;
	float BornSeconds = 0.f; // real time it was made, or last merged into
	int32 Count = 1;         // how many times the same text came within the merge window: "x2", "x3"
	// Sim metres: where a click on it, or Space while it is the newest, centres the camera. Fixed when the line is made
	// (a merged line takes the newest one's); unset for a line with nowhere to go.
	TOptional<FVector2f> Jump;
};
// The text drawn for a line: "Rifle Squad 2 under fire", then " ×2" once it has merged.
CONTENTION_API FString FeedLineText(const FFeedLine& Line);

// The toast feed (hud.md 9.2): at most MaxLines on screen, newest on top; a line lasts LifeSeconds of real time. The same
// text again within MergeSeconds of the last time it came does not add a line: the line moves to the top with a fresh
// timer, the newest colour and jump point, and its count goes up ("x2"). The window is kept for MergeSeconds even after
// the line has faded, so a repeat 8 s later still merges.
class CONTENTION_API FToastFeed
{
public:
	void Reset();
	// Line.BornSeconds is now; Line.Count is ignored (the feed counts). MaxLines below 1 keeps one line.
	void Push(const FFeedLine& Line, int32 MaxLines, float MergeSeconds);
	// Drop the lines older than LifeSeconds (BornSeconds + LifeSeconds <= Now).
	void Expire(float Now, float LifeSeconds);
	// Newest first.
	const TArray<FFeedLine>& Lines() const { return Shown; }
	// The newest line's jump point, if it has one (Space).
	TOptional<FVector2f> NewestJump() const;

private:
	struct FRecent
	{
		FString Text;
		float LastSeconds = 0.f;
		int32 Count = 0;
	};
	TArray<FFeedLine> Shown;
	TArray<FRecent> Recent; // each text that came within the last merge window
};

// --- Vehicle damage (#151, vehicles.md 8.5 and 8.6) ----------------------------------------------------------------

// What a living vehicle carries, as the sim holds it: immobilised and disarmed for good, shaken for a while.
struct FVehicleMarks
{
	bool bImmobilised = false;
	bool bDisarmed = false;
	int32 ShakenTicks = 0; // sim steps of shaken left, 0 = not shaken
	int32 MissileTicks = 0; // sim steps until the missile the crew was warned of arrives (#388), 0 = no warning

	bool Any() const { return bImmobilised || bDisarmed || ShakenTicks > 0 || MissileTicks > 0; }
};
// Steps of shaken left at step Now for a vehicle whose soldierShakenUntil() is Until (0 = never shaken): the sim's
// rule is "shaken while tick < shakenUntil".
CONTENTION_API int32 ShakenTicksLeft(uint32 Now, uint32 Until);
// The selection card's state line for a vehicle: "Missile 4 s", "Immobilised", "Gun out", "Shaken 7 s" (seconds
// rounded up), joined with " · " in that order; empty with no marks.
CONTENTION_API FString VehicleMarksText(const FVehicleMarks& Marks);
// Whether a warning sign that flashes at PulseHz is lit at RealSeconds: on for the first half of each period (the
// broken squad's flash, hud.md 5.2). Never lit for a rate that is not positive.
CONTENTION_API bool WarningLit(float RealSeconds, float PulseHz);
// The feed line for a VehicleDamaged outcome: "Tracks hit" (mobility), "Main gun knocked out" (firepower), "Crew
// shaken", "Knocked out", "Brewed up"; empty for no_effect or a value outside the enum.
CONTENTION_API FString VehicleDamageLine(simcore::VehicleOutcome Outcome);
// How an enemy vehicle is called in the feed (hud.md 9.2: never its name): "Enemy tank", "Enemy IFV", "Enemy APC",
// any other class "Enemy vehicle".
CONTENTION_API FString EnemyVehicleWord(simcore::UnitClass Class);
// One feed line for a VehicleDamaged event: "<Who>: Tracks hit". Bad for us when the vehicle is ours. Unset when
// the outcome has no line.
CONTENTION_API TOptional<FPointToast> VehicleDamageToast(const FString& Who, simcore::VehicleOutcome Outcome, bool bOurs);
// CrewBailed with no survivor: "<Who>: Crew lost". Unset when any of the crew got out (the crew squad is then on the
// map, labelled by its unit name).
CONTENTION_API TOptional<FPointToast> CrewLostToast(const FString& Who, uint32 Survived, bool bOurs);

// The end-of-match banner (hud.md 9.3), from the local player's view.
enum class EBannerResult : uint8
{
	Victory,
	Defeat,
	Draw,
};
struct FBanner
{
	EBannerResult Result = EBannerResult::Draw;
	FString Title;  // "Victory", "Defeat", "Draw"
	FString Reason; // "Held more ground", "Enemy destroyed", "Time", ...
};
// Unset while the match is running. A win is Victory if LocalPlayer is the winner, else Defeat.
CONTENTION_API TOptional<FBanner> BannerFor(const simcore::MatchOutcome& Outcome, uint32 LocalPlayer);
// --- Panel and order bar layout (hud.md 5.4, #178) ---------------------------------------------------------------

// Width of a text run in the same unit as the layout around it, at a text height of PxRef reference pixels.
using FTextWidth = TFunctionRef<float(const FString& Text, float PxRef)>;

// Top-left of small card Index of Count, in reference pixels: rows of PerRow, filled left to right, first row on
// top; the bottom row sits on the bottom margin and extra rows grow upward (hud.md 5.4).
CONTENTION_API FVector2D SmallCardTopLeft(int32 Index, int32 Count, int32 PerRow, FVector2D Card, float Gap, float Margin,
	float ScreenHeight);

// Text that fits MaxWidth: the whole text, else the longest prefix followed by "…" that fits (empty if not even "…"
// does). Trailing spaces before the "…" are dropped. Used for the tail of a summary line: counts are cut, not the name.
CONTENTION_API FString CutWithEllipsis(const FString& Text, float PxRef, float MaxWidth, FTextWidth Width);

// Label-to-key gap inside an order button, reference px: the HUD and T-HUD-11 both use it.
inline constexpr float OrderKeyGapPixels = 6.f;

struct FOrderBarMetrics
{
	float ButtonHeight = 0.f;
	float Padding = 0.f;  // either side of a label
	float Gap = 0.f;      // between buttons and between the rows
	float KeyGap = 0.f;   // label to key
	float LabelPx = 0.f;
	float KeyPx = 0.f;
	float Margin = 0.f;   // bottom screen margin
};
struct FOrderButtonRect
{
	EOrderButton Button = EOrderButton::Count;
	FBox2D Rect = FBox2D(ForceInit);
};
// The key shown in a button's corner: its first bound key; empty for Fast (a double click) and the orders still to come (#123).
CONTENTION_API FString OrderButtonKey(const UContentionOrderSettings& Orders, EOrderButton Button);
// Both rows of the bar, each centred on ScreenWidth, row 0 on top, bottom row on the margin. KeyText gives the key shown
// in a button's corner (empty for none). Every width is the label and key text plus padding, so a row's width is its
// last Rect.Max.X minus its first Rect.Min.X.
// bSmokeShown false leaves the SMOKE button out, bScreenShown false SCREEN, bCarryShown false CARRY (the other buttons
// keep their order: they are the last of row 2); bFireMissionShown false leaves FIRE MISSION out (the last of row 1).
CONTENTION_API TArray<FOrderButtonRect> LayoutOrderBar(float ScreenWidth, float ScreenHeight, const FOrderBarMetrics& Metrics,
	FTextWidth Width, TFunctionRef<FString(EOrderButton)> KeyText, bool bSmokeShown = true, bool bFireMissionShown = true,
	bool bScreenShown = true, bool bCarryShown = true);

} // namespace ContentionHud
