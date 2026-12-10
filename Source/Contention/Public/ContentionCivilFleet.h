#pragma once

#include "CoreMinimal.h"
#include "Contention.h"

// The civilian fleet on the map's vehicle props (#628): nine fictional bodies (Codex runs 12-civ and 12-civ-b), each in
// seven states, imported by tools/unreal/import_street_assets.py as /Game/Environment/Street/Assets/<body>_<state>. A map's
// car prop (data/props.json `vehicle`, asset car_parked or car_burnt) draws one body, chosen by its id's hash to fit its
// footprint, in the state the sim holds for it (World::propState, destruction.md 4): parked -> shot_up -> burning -> husk,
// flipped or crushed. Pure functions: nothing here reads a file or feeds the sim (CLAUDE.md rule 3); AContentionMapView
// loads the meshes and swaps them, ContentionCivilFleetTests.cpp tests the rules.
namespace ContentionCivilFleet
{
struct FBody
{
	const TCHAR* Id;
	float LengthM; // the parked body's length: tools/unreal/street_roadside_plan.py FOOTPRINT
};

CONTENTION_API TConstArrayView<FBody> Bodies();

// A vehicle prop's `asset` that is a car (tractors and trailers keep their dressing meshes).
CONTENTION_API bool IsCarAsset(const FString& PropAsset);

// The fleet's state for a sim state id of combat_rules.json -> destruction.classes.vehicle ("burning" is drawn as the
// burnt body: the ash look, with the fire from the VFX layer); empty for an id the fleet has no look for.
CONTENTION_API FString FleetState(const FString& SimStateId);

// The states to try for a fleet state, first the state itself: a missing mesh falls back as destruction.md 13 says
// (flipped -> husk -> shot_up -> parked, crushed -> husk -> shot_up -> parked).
CONTENTION_API TArray<FString> StateFallbacks(const FString& State);

// "saloon" + "shot_up" -> "saloon_shot_up"; empty if either part has anything but lower-case letters, digits and _.
CONTENTION_API FString AssetId(const FString& Body, const FString& State);

// The object path of the imported mesh of an asset id; empty for an id with anything but lower-case letters, digits and _.
CONTENTION_API FString MeshPath(const FString& AssetId);

// Which body (index into Bodies()) a prop whose footprint is LongSideM long wears: among those that fit
// (BodyFitBelowM shorter .. BodyFitAboveM longer), Hash picks, so the same prop always looks the same; if none fits, the
// closest in length.
inline constexpr float BodyFitBelowM = 2.0f;
inline constexpr float BodyFitAboveM = 0.6f; // = 2 * ContentionProps::OverhangM: the body is not squeezed
CONTENTION_API int32 PickBody(uint32 Hash, float LongSideM);
} // namespace ContentionCivilFleet
