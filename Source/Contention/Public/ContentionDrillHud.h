#pragma once

#include "CoreMinimal.h"

// Squad drills made readable (docs/design/drills.md 10, H-1..H-8, #840): the pure rules behind the HUD's member rings,
// straggler lines, contact marks, wounded pips and the SCREEN button, kept apart from the canvas drawing so the
// automation tests can check them (ContentionDrillHudTests.cpp). Everything here reads what the sim already decided and
// never feeds anything back (CLAUDE.md rule 3).
namespace ContentionDrillHud
{
// H-1: a member further than this from his leader gets a line from his ring to the squad icon (metres).
inline constexpr float StragglerMetres = 25.f;
// H-3: a spotted enemy this close to the contact point is "the contact" (metres).
inline constexpr float ContactEnemyRadiusMetres = 6.f;
// H-7: the cloud glyph flashes this long after the squad's own drill threw a grenade (real seconds).
inline constexpr float ScreenFlashSeconds = 1.5f;

// --- H-1: whose man is this -------------------------------------------------------------------------------------

// One member of a squad as the ring rule sees it.
struct FRingMember
{
	uint32 Soldier = 0;
	bool bAlive = false;
	bool bDrawn = true;        // false for a passenger (not drawn, transport.md 13)
	FVector2f At = FVector2f::ZeroVector; // sim metres
};

struct FRing
{
	uint32 Soldier = 0;
	bool bStraggler = false; // more than StragglerMetres from the leader: draw a line from his ring to the icon
};

// The members that get a ground ring: every living, drawn member, in member order, while the squad is hovered or
// selected; none otherwise. LeaderAt unset (no living leader): nobody is a straggler.
CONTENTION_API TArray<FRing> MembersToRing(TConstArrayView<FRingMember> Members, TOptional<FVector2f> LeaderAt, bool bHovered,
	bool bSelected, float StragglerDistance = StragglerMetres);

// --- H-3: where the contact is ----------------------------------------------------------------------------------

// An enemy soldier the local side spots, as the contact rule sees it.
struct FSpottedEnemy
{
	uint32 Soldier = 0;
	FVector2f At = FVector2f::ZeroVector; // sim metres
};

struct FContactMark
{
	// The spotted enemy within RadiusMetres of the contact point (the nearest; ties to the earlier in the list), or
	// INDEX_NONE: then the bearing wedge.
	int32 Enemy = INDEX_NONE;
	// Unit vector from the leader toward the contact point (sim metres frame); zero when the two coincide.
	FVector2f Bearing = FVector2f::ZeroVector;
};

// hud.md 8.1: the unseen point itself is never shown, only a spotted enemy near it or the bearing to it.
CONTENTION_API FContactMark ContactMarkFor(FVector2f Leader, FVector2f ContactPoint, TConstArrayView<FSpottedEnemy> Spotted,
	float RadiusMetres = ContactEnemyRadiusMetres);

// Remembers, per squad, when its last contact was first seen (real time), so the mark shows for ContactShowSeconds
// after each new ContactReact (a new contact tick), then goes.
class CONTENTION_API FContactClock
{
public:
	void Reset() { Seen.Reset(); }
	// Called every frame for each own squad with its sim contact tick (unset: never had a contact). Returns whether the
	// mark is shown now. The first sighting of a tick starts the clock at Now.
	bool Update(uint32 Squad, TOptional<uint32> ContactTick, float Now, float ShowSeconds);

private:
	struct FSeen
	{
		int64 Tick = -1;
		float Since = 0.f;
	};
	TArray<FSeen> Seen; // by squad
};

// --- H-5: wounded, not dead -------------------------------------------------------------------------------------

enum class EPip : uint8
{
	Alive,
	Wounded, // hollow, with a red cross
	Dead,    // empty
};

// One pip per member: living first, then wounded, then dead (which member it is does not matter, how many does).
// Counts outside [0, Total] are clamped; living + wounded beyond Total keeps the living.
CONTENTION_API TArray<EPip> PipList(int32 Total, int32 Living, int32 Wounded);

// The big card's strength line tail: "· 2 wounded" (with its separator); empty for none.
CONTENTION_API FString WoundedSuffix(int32 Wounded);

// --- H-7: the SCREEN option -------------------------------------------------------------------------------------

struct FScreenSquad
{
	bool bGrenades = false; // smoke source grenade with a charge left
	bool bOn = false;       // simcore::Squad::screenMoves
};

struct FScreenButton
{
	bool bShown = false; // a selected squad carries grenades
	bool bLit = false;   // every selected squad has the option on
};

CONTENTION_API FScreenButton ScreenButtonFor(TConstArrayView<FScreenSquad> Selected);
// What a press sends to every selected squad: off when the button is lit, else on.
inline bool ScreenPressValue(const FScreenButton& Button) { return !Button.bLit; }
} // namespace ContentionDrillHud
