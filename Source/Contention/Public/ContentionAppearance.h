#pragma once

#include "CoreMinimal.h"

class FJsonObject;
class UPrimitiveComponent;
namespace simcore
{
class World;
struct DataTables;
}

// Stable individual appearance (#862): each soldier's look and each placed piece of scenery's look is a value resolved
// from a stable id, never from the sim's random stream and never from an actor or array order, so it is the same across
// camera and visibility changes, detail levels, actor replacement, reordering, save and load. Presentation only: nothing
// here feeds the sim (CLAUDE.md rules 2 and 3) and the sim's hashes do not move.
//
// The draws match the art side's records (docs/art/claude-brief.md, Codex's tools/art/court variation.py `seed`,
// fabric_cut.py `cut` and march_cast.py `appearance` / `assign`): the same team, role and roster key give the same Cut,
// Weather and kit there and here, so an art preview and the game show the same man.
namespace ContentionAppearance
{
// Bumped when a draw below changes meaning. A saved record of another version is resolved again (and logged), not used.
inline constexpr int32 Version = 1;

// A 32-bit draw for Channel at Address: BLAKE2s with a 4-byte digest over UTF-8 "Address\0Channel", read little-endian
// (variation.py seed). Independent channels give independent draws for the same address.
CONTENTION_API uint32 Seed(const FString& Address, const FString& Channel);
// Seed / 2^32: [0, 1).
CONTENTION_API double Draw(const FString& Address, const FString& Channel);
// Python's round(V, 4) (half to even), so the records compare equal to the art side's.
CONTENTION_API double Round4(double V);

// The carried kit choices per team, "plain" (nothing extra) first (march_cast.py KITS); a team without its own list
// gets {"plain"}. The model for a kit other than plain is SM_<team>_<kit>.
CONTENTION_API TArray<FString> KitsFor(const FString& Team);
// A roster key: non-empty, no surrounding spaces, no '/' or NUL (march_cast.py assign's check).
CONTENTION_API bool IsRosterKey(const FString& Key);

// One soldier's resolved look (march_cast.py appearance): three draws kept apart, finish (Cut: print offset in [8, 72),
// canvas dye, fading; fabric_cut.py), wear (Weather: damp, soil, tone) and fittings (Kit).
struct FSoldierLook
{
	FString Id;   // "<team>/<role>/<key>": the address every draw is made at
	FString Team; // faction id (data/factions.json), lower case
	int32 Role = 0; // ContentionUnitArt::ESoldierRole as a number (the art side's role index)
	FString Key;  // the stable roster key
	FString Kit;  // one of KitsFor(Team)
	FVector3d Cut = FVector3d::ZeroVector;
	FVector3d Weather = FVector3d::ZeroVector;
	int32 LookVersion = Version;
	// "SM_<team>_<kit>", or empty for plain.
	CONTENTION_API FString Model() const;
	// Same id, kit and version, and Cut / Weather within 1e-6 (a JSON round trip may not keep every bit).
	CONTENTION_API bool Matches(const FSoldierLook& Other) const;
};
CONTENTION_API FString SoldierAddress(const FString& Team, int32 Role, const FString& Key);
// The record for that person wearing Kit (no balancing: see FSoldierLookBook::Assign for the kit choice).
CONTENTION_API FSoldierLook SoldierLook(const FString& Team, int32 Role, const FString& Key, const FString& Kit);

// The game's roster key for a soldier: his sim index in decimal. The sim appends soldiers and never removes or reorders
// them (world.h), and a save game keeps that order (World::saveSnapshot), so the index names the same man for the
// whole battle; it is not an actor or view index. A crew that bails out is new men with new keys.
CONTENTION_API FString SoldierRosterKey(uint32 SimSoldier);

// The resolved looks of a battle, per team and roster key, kept from the first time each man is seen: a man's look
// never changes once chosen, even if his role does later or the views are rebuilt. Owned by the sim subsystem (it
// outlives the battle view) and cleared with each new battle.
class CONTENTION_API FSoldierLookBook
{
public:
	struct FPerson
	{
		FString Key;
		int32 Role = 0;
	};
	// Gives every listed person of Team without a record one (march_cast.py assign): people are taken in key order
	// (case-sensitive), and each new one gets the kit used least so far by the listed people, avoiding the kits of his
	// recorded neighbours in that order, ties broken by a per-person draw and then the kit name, so the kits stay even
	// (within one) and neighbours differ. Existing records are kept as they are. Invalid or duplicate keys are skipped
	// (logged). Returns how many records it added.
	int32 Assign(const FString& Team, TConstArrayView<FPerson> People);
	// The record, or null if he has none yet.
	const FSoldierLook* Find(const FString& Team, const FString& Key) const;
	// Assign for one man, then his record (a key that is not a roster key gets a look, not kept).
	FSoldierLook Resolve(const FString& Team, const FString& Key, int32 Role);
	int32 Num() const;
	void Reset() { Teams.Reset(); }
	// How many wear each kit, per team (teams and kits in name order).
	TMap<FString, TMap<FString, int32>> KitCounts() const;
	// A 64-bit digest of every record (team, key, id, kit, Cut, Weather, version) in key order: equal books, equal prints.
	uint64 Fingerprint() const;

	// Save and load (the art side's format: {"<team>": {"<key>": {"id", "team", "role", "kit", "cut", "weather",
	// "model", "version"}}}). Load keeps a record only if it is what SoldierLook gives for its own team, role, key and
	// kit at this Version; a corrupt or older one is dropped (and logged), so that man is resolved again when next seen.
	// Returns how many it kept.
	TSharedRef<FJsonObject> ToJson() const;
	int32 FromJson(const FJsonObject& Json);

private:
	TMap<FString, TMap<FString, FSoldierLook>> Teams;
};

// A sim soldier on foot (not a vehicle; ContentionBattleView draws vehicles apart): his faction id, or false for a vehicle
// or a soldier of no unit type.
CONTENTION_API bool SoldierOnFoot(const simcore::World& Sim, const simcore::DataTables& Data, uint32 Soldier, FString& OutFaction);
// The model role the battle view draws him with (#650): squad leader, launcher, machine gun, else rifleman
// (ContentionUnitArt::ChooseSoldierRole), as a number.
CONTENTION_API int32 SoldierRole(const simcore::World& Sim, const simcore::DataTables& Data, uint32 Soldier);
// Gives every man on foot in the battle so far a look in Book (FSoldierLookBook::Assign per faction, all of that
// faction's men listed so the kits balance across them): men who have one keep it. Returns how many were added.
CONTENTION_API int32 AssignBattle(FSoldierLookBook& Book, const simcore::World& Sim, const simcore::DataTables& Data);

// A placed piece of scenery's look (a prop, a fence panel, a building, a tree): the same three kinds of draw at
// "<map id>/<placement id>", independent of each other and of the placement's transform and state, so damage, culling
// and draw order leave it alone. The art side's materials read these as per-instance custom data (PlacementData).
struct FPlacementLook
{
	FVector3f Finish = FVector3f::ZeroVector; // [0, 1)^3: palette entry, tone, variant
	FVector3f Wear = FVector3f::ZeroVector;   // [0, 1)^3: grime, damp, fading
	uint32 Fittings = 0;                      // a draw for optional attachments (shutters, pots, stowage)
};
CONTENTION_API FString PlacementAddress(const FString& MapId, const FString& PlacementId);
CONTENTION_API FPlacementLook PlacementLook(const FString& MapId, const FString& PlacementId);
// The per-instance custom data floats a placement carries, in this order: Finish xyz, Wear xyz, Fittings / 2^32.
inline constexpr int32 PlacementDataFloats = 7;
CONTENTION_API void PlacementData(const FPlacementLook& Look, float (&Out)[PlacementDataFloats]);
// The same floats as custom primitive data 0..6 on a component that draws one placement (a building model, a car).
CONTENTION_API void SetPlacementData(UPrimitiveComponent& Component, const FString& MapId, const FString& PlacementId);

// A soldier's look as custom primitive data on his body (no material instance needed): Cut xyz (the print offset
// divided by 72, so all six are 0..~1.1), then Weather xyz.
inline constexpr int32 SoldierDataFloats = 6;
CONTENTION_API void SoldierData(const FSoldierLook& Look, float (&Out)[SoldierDataFloats]);
// The art side's material vector parameter names (claude-brief.md, 13 December): set on the soldier's materials that
// have them.
inline const FName CutParam(TEXT("Cut"));
inline const FName WeatherParam(TEXT("Weather"));
// The bone a kit model is snapped to (march_cast.py JOINT), and where the engine looks for kit models:
// /Game/Units/Kits/SM_<team>_<kit> (empty for plain).
inline const FName KitBone(TEXT("spine_03"));
CONTENTION_API FString KitModelPath(const FSoldierLook& Look);
} // namespace ContentionAppearance
