#pragma once

#include "CoreMinimal.h"

// Brodek Vale's supplemental planting (#935, #916 pass 4): Codex's plants.json (tools/art/court/VEGETATION.md), about 30,600
// cosmetic plants in map metres, drawn as instanced meshes. Presentation only: nothing here is read by the sim, the plants have
// no collision (they cannot block a click) and the surveyed trees keep their own sim state (SyncTrees). Plain functions: no
// world, no mesh is read here.
namespace ContentionValePlants
{
enum class EKind : uint8
{
	Grass,
	Rush,
	Scrub,
	Fruit,
	Alder,
	Count
};

struct FPlant
{
	EKind Kind = EKind::Grass;
	float X = 0.f, Y = 0.f;  // map metres (sim frame: x east, y north)
	float YawRad = 0.f;      // radians from east towards north (Unreal's rotator yaw is the negative, in degrees)
	float Radius = 0.f, HeightM = 0.f;
	uint32 Index = 0;        // its record in the file: a salt, so coincident plants are decided independently
};

// Parses plants.json. False with Error set for bad JSON, a record of an unknown kind, a non-finite or non-positive size, or a
// missing field.
bool Parse(const FString& Json, TArray<FPlant>& Out, FString& Error);

// The dressing meshes a kind is drawn with (SM_<name>); a plant picks one by its hash.
TArray<FName> MeshesFor(EKind Kind);

// How far (metres) a kind is drawn: it is dithered out from 0.75 of it. Short for grass (a 40 m camera sees ~60 m), long for
// the few trees.
float CullEndM(EKind Kind);

// The share of a kind kept at a density budget in 0..1 (the cvar times the foliage quality): a plant is kept when
// Keep(...) is true, chosen from its place so the same budget draws the same plants (and 0.5 is a subset of 0.75).
bool Keep(const FPlant& P, float Budget);

// Foliage quality (sg.FoliageQuality 0..3 or more) to a budget: 0.25, 0.5, 0.75, 1.
float BudgetForQuality(int32 Quality);

// Stable hash of a plant's place (to a centimetre), kind and record index.
uint32 PlaceHash(const FPlant& P);
} // namespace ContentionValePlants
