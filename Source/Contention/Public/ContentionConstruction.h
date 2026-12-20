#pragma once

#include "CoreMinimal.h"
#include "ContentionRuinKit.h"

// What each building, part and asset is made of, for the presentation (#713, docs/design/construction.md 4, 7.3, 8.2, 9). The
// sim reads only the walls' `sim` blocks of data/constructions.json (#712); this reads the art keys too: materials (layer, burns,
// dust), walls (structure, frame, thickness), roofs (covering on structure), floors, and the `construction` keys of map.json's
// buildings and dressing.json's parts and assets. One table per map, read once at map load (AContentionMapView::LoadDressing).
//
// Cosmetic only (CLAUDE.md rule 3): nothing here is read by the sim. Which step is drawn comes from sim state (building states,
// fire stages, prop and cell states); the records only decide what it is drawn in. Tested in ContentionConstructionTests.cpp.
namespace ContentionConstruction
{
enum class ELayer : uint8
{
	Skin,
	Structure,
	Frame,
	Covering,
	Glazing
};

struct FMaterialRecord
{
	FString Id;
	ELayer Layer = ELayer::Structure;
	bool bBurns = false;
	FString Dust; // the record's words ("pale cream-grey", "none")
};

struct FWall
{
	FString Id;
	FString Structure; // a material
	FString Frame;     // a material, or empty
};

struct FRoof
{
	FString Id;
	FString Covering;  // a material
	FString Structure; // a material
};

struct FFloor
{
	FString Id;
	FString Structure; // a material
};

// A construction as written or resolved: record ids, empty where a key is absent. UpperFromM < 0: no upper course.
struct FConstruction
{
	FString Walls;
	FString UpperWalls;
	float UpperFromM = -1.f;
	FString Skin;
	FString UpperSkin;
	FString Roof;
	FString Floors;
	TArray<FString> Openings;
	bool bHasOpenings = false; // the key was given (an empty list overrides too)
};

// data/constructions.json, the keys the presentation reads.
struct FRecords
{
	float AimHeightM = 1.f;
	TMap<FString, FMaterialRecord> Materials;
	TMap<FString, FWall> Walls;
	TMap<FString, FRoof> Roofs;
	TMap<FString, FFloor> Floors;
	TSet<FString> Openings;
	TMap<FString, FConstruction> Defaults; // by building kind
};

// Parses constructions.json. False (Error says why) when the text is no JSON object, a record lacks a key the art needs, or
// aim_height_m is not a finite number from 0 to 100 m. A construction's upper_from_m that is not finite and from 0 to 100 m is read
// as absent (Check then names its upper_walls).
bool ParseRecords(const FString& Json, FRecords& Out, FString& Error);

// Over's keys replace Base's, key by key (construction.md 4: a part's override; upper_walls, upper_from_m and upper_skin go
// together, so an override that names upper_walls brings its own upper_from_m and upper_skin).
FConstruction Merge(const FConstruction& Base, const FConstruction& Over);

// Every id C names that is not a record of the right kind (a skin not of layer skin, an unknown roof, ...), as "<Where>: <key> <id>".
void Check(const FRecords& Records, const FConstruction& C, const FString& Where, TArray<FString>& Errors);

// One map's table: con(b) of every map building (its `construction`, else defaults[kind]), each dressing part's merged with
// its building's, and every dressing asset's own.
struct FTable
{
	FRecords Records;
	TMap<FString, FConstruction> Buildings;      // map building id
	TMap<FString, FString> BuildingKind;         // map building id -> kind
	TMap<FString, TArray<FConstruction>> Parts;  // map building id -> one per dressing part, in part order
	TMap<FString, FConstruction> Assets;         // dressing asset key (garden_shed, wall_brick_garden, ...)
	const FConstruction* Building(const FString& Id) const { return Buildings.Find(Id); }
	const FConstruction* Asset(const FString& Key) const { return Assets.Find(Key); }
};

// Builds a map's table from the three texts (DressingJson may be empty: no parts or assets). Errors gets every reference
// that does not resolve (Check) and every building whose kind has no default; false only when a text is unreadable.
bool BuildTable(const FString& RecordsJson, const FString& MapJson, const FString& DressingJson, FTable& Out, TArray<FString>& Errors);

// construction.md 1: the course at HeightM above the ground (upper_walls from upper_from_m up), and the structure wall, the
// course at aim height (what carries the building). Empty when C has no walls.
FString WallAt(const FConstruction& C, float HeightM);
FString StructureWall(const FRecords& Records, const FConstruction& C);
// The skin over the course at HeightM: upper_skin on the upper course, else skin. Empty: bare.
FString SkinAt(const FConstruction& C, float HeightM);

// 7.3: what a heap is made of, by volume. About 70 % the structure wall's structure material, 20 % the roof's covering, 10 % the
// frame and floor pieces (the structure wall's frame, the roof's structure, the floors' structure, shared equally); a share with
// nothing to give (no roof, no frame, no floors) is spread over the others in proportion. One entry per material, the shares
// summing to 1, in that order; empty when C has no structure wall.
struct FMixPart
{
	FString Material;
	float Share = 0.f;
};
TArray<FMixPart> RubbleMix(const FRecords& Records, const FConstruction& C);
// A map building's mix: its dressing parts' mixes averaged, part by part (each part's construction is its building's with the part's
// overrides: a brick wing, a shop's sheet-roofed store), or con(b)'s when it has no parts. Empty for an unknown building.
TArray<FMixPart> BuildingMix(const FTable& Table, const FString& BuildingId);
// The material at U (0..1) along the mix's cumulative shares: the last one for U >= 1. Empty for an empty mix.
FString PickMaterial(TConstArrayView<FMixPart> Mix, float U);

// 7.3: the collapse dust, in order: the structure wall's skin's colour first (when it has a skin with dust), then the structure
// material's. Materials whose dust is "none" give nothing.
TArray<FString> DustOrder(const FRecords& Records, const FConstruction& C);

// 8.2: a ruin of this construction shows charred timber when the roof's or the floors' structure burns (timber_frame).
bool TimberRoofOrFloor(const FRecords& Records, const FConstruction& C);

// The presentation of one material id (construction.md 7.1: one material set per id). The ruin kit has three families (render,
// brick, stone); a material without a kit of its own is drawn in the nearest family with a tint until Codex's pieces for it exist.
struct FLook
{
	ContentionRuinKit::EFamily Family = ContentionRuinKit::EFamily::Render;
	FLinearColor Tint = FLinearColor::White; // multiplies the family's base colour on rubble
	FColor Dust = FColor(0, 0, 0, 0);       // sRGB, as vfx.json's surface colours; alpha 0: no dust ("none")
};
// The look of a material id; false for an id with no entry (every material of constructions.json has one: tested).
bool LookOf(const FString& MaterialId, FLook& Out);

// The colour of a plain rubble block (walls', fences' and props' cube rubble) of a material: its dust colour, darker; a material
// with no dust (steel, felt) its tint, darker still. Linear.
FLinearColor BlockColour(const FString& MaterialId);

// "walls brick_250 / boards_on_frame from 2.5 m, roof steel_sheet_on_timber, floors timber_joists, skin -": the log's words.
FString Describe(const FConstruction& C);
} // namespace ContentionConstruction
