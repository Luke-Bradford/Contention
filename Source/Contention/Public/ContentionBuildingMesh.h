#pragma once

#include "CoreMinimal.h"
#include "simcore/grid.h"

// Geometry for map 01's buildings and walls as real objects (#222, docs/design/map01-dressing.md 2.2, 2.4, 2.5, 6).
//
// Pure functions of the sim's building polygons and wall cells plus the dressing plan's look and entrance data: no file
// is read here and nothing feeds back into the sim (CLAUDE.md rule 3). AContentionMapView turns each FSurfaces into one
// procedural mesh, one section per surface, with the material instance /Game/Environment/Dressing/MI_<surface> made by
// tools/unreal/setup_dressing.py. ContentionBuildingMeshTests.cpp checks the rules below.
//
// What matches the sim exactly:
// - building walls stand on the polygon; the eaves are at height_m, the roof is extra; only eaves and gutters reach
//   past the polygon (at most EavesOverhangM, and only above 2.5 m), steps and sills at the ground at most 0.3 m;
// - windows on every facade and every storey (storey = the sim's garrison floor height), about one per 4 m;
// - one entrance per side, centred on the dressing plan's door cell for that side;
// - walls: a wall body on every wall cell of the grid and nowhere else, piers at the wall's ends.
namespace ContentionBuildingMesh
{
// Surface names: the C++ side of setup_dressing.py's SURFACES table (material instance MI_<name>).
namespace Surface
{
inline const FName Plaster(TEXT("Plaster"));
inline const FName PlasterOld(TEXT("PlasterOld"));
inline const FName Whitewash(TEXT("Whitewash"));
inline const FName BrickRed(TEXT("BrickRed"));
inline const FName Fieldstone(TEXT("Fieldstone"));
inline const FName RoofTiles(TEXT("RoofTiles"));
inline const FName RoofSheet(TEXT("RoofSheet"));
inline const FName RoofRust(TEXT("RoofRust"));
inline const FName ChurchRoof(TEXT("ChurchRoof"));
inline const FName Boards(TEXT("Boards"));
inline const FName Door(TEXT("Door"));
inline const FName Concrete(TEXT("Concrete"));
inline const FName Frame(TEXT("Frame"));
inline const FName Glass(TEXT("Glass"));
inline const FName Opening(TEXT("Opening"));
} // namespace Surface

inline constexpr float EavesOverhangM = 0.4f;  // past the polygon, above 2.5 m (map01-dressing.md 2.4: up to 0.5)
inline constexpr float GroundOverhangMaxM = 0.3f; // steps and sills
inline constexpr float WindowSpacingM = 4.f;   // about every 2 cells
inline constexpr float ShellWindowSillM = 0.9f;   // a house window's sill over its storey's floor (#1228: ContentionModelStoreys maps it)
inline constexpr float ShellWindowHeightM = 1.4f; // and its height
inline constexpr float SinkM = 0.3f;           // walls start this far below the ground so slopes never show a gap

// One material's triangles. Positions are Unreal world space (cm, lifted by ContentionMapMesh::GroundLiftCm);
// UVs are metres along the surface (the materials tile in metres); vertex colour red is a shade (1 = clean,
// lower = grime at the foot of walls, the underside of eaves).
struct FSurfaceMesh
{
	TArray<FVector> Vertices;
	TArray<FVector> Normals;
	TArray<FVector2D> Uvs;
	TArray<FLinearColor> Colours;
	TArray<int32> Triangles;

	// A quad with corners P (sim metres: x east, y north, z up from the sim's ground), in order around its edge,
	// facing Facing (sim). Flat-shaded.
	void AddQuad(const FVector (&P)[4], const FVector2D (&Uv)[4], const FVector& Facing, const float (&Shade)[4]);
	void AddTriangle(const FVector (&P)[3], const FVector2D (&Uv)[3], const FVector& Facing, float Shade);
};
using FSurfaces = TMap<FName, FSurfaceMesh>;

// A box (sim metres) on the ground: base centre BaseCentre, length along Yaw (radians from +x toward +y), width,
// height; 5 faces (no bottom), metric UVs. Shade darkens its foot.
void AddBox(FSurfaces& Out, FName SurfaceName, const FVector& BaseCentre, float YawRad, float Length, float Width,
	float Height, float FootShade = 1.f);

enum class ESide : uint8
{
	N,
	E,
	S,
	W
};
bool ParseSide(const FString& Text, ESide& Out);
FVector2f SideNormal(ESide Side); // sim: N = +y

struct FEntrance
{
	ESide Side = ESide::N;
	FName Kind;       // door, big_door, shopfront, entry_window
	FIntPoint Cell;   // the side's middle door cell (dressing.json buildings -> entrances)
};

// Damage states (buildings.md 19.1, #295): the sim's BuildingDamageState numbers, which is what a building is drawn in.
// 0 intact, 1 light (windows out, roof holes, soot), 2 structural (upper floor and roof gone, torn crown), 3 partial
// collapse (one storey, half the house down), 4 ruined (rubble field with wall stubs).
inline constexpr int32 StateIntact = 0;
inline constexpr int32 StateLight = 1;
inline constexpr int32 StateStructural = 2;
inline constexpr int32 StatePartial = 3;
inline constexpr int32 StateRuined = 4;
inline constexpr int32 StateCount = 5;

struct FBuildingSpec
{
	FString Id;
	FString Look;              // dressing.json looks key: house_rendered, shop, church, barn_farm, workshop, shed
	TArray<FVector2f> Polygon; // sim metres, either winding
	float HeightM = 0.f;       // eaves (map.json height_m)
	int32 Floors = 1;          // the sim's floors(b)
	float StoreyM = 3.5f;      // the sim's garrison.floor_height_m
	float BaseM = 0.f;         // ground height under the lowest corner (m)
	TArray<FEntrance> Entrances;
	uint32 Seed = 0;           // from the dressing plan's seed and the building's index: colours, roof, broken glass
	int32 Variant = 0;         // index among buildings of its look: neighbours get different colours
	// What the building is drawn in (#297): the sim's buildingState(b), 0..StateCount-1 (anything else is clamped).
	int32 State = StateIntact;
	int32 FloorsKept = 1;      // floors left in State (FloorsKept() of the sim's rules); the walls of states 2 and 3 stand this high
	// A state per face, for the per-face damage of destruction.md 8 (#614). One entry per edge of Polygon, in Polygon
	// order; the entry replaces State for the wall columns of that edge. Empty: State on every face, except that state 3
	// draws one half of the house (chosen from Seed) as ruined, the half that falls (buildings.md 19.1).
	TArray<uint8> FaceState;
	// The ruin kit draws states 2 to 4 (#633, ContentionRuinKit): BuildBuilding then makes only KitBodyM of intact wall (FPlan::BodyM), not the torn columns and the rubble.
	bool bKitRuin = false;
	float KitBodyM = 0.f;
	// #1105: a burning building whose soot is Codex's (the panes' and kit walls' streaks, ContentionHearth): no rectangular soot
	// panel over the windows and no kit soot decal, so the soot is not drawn twice.
	bool bNoSoot = false;
};

// #1105: a window as drawn on a facade (every window FFacadeWriter draws, the entry windows too; no door or shopfront), for
// Codex's pane over it (HEARTH.md "Solid procedural window panels"). Sim metres: the facade's start, along and outward unit
// vectors; the sill's midpoint is A + U * AlongM at BaseM + SillM. SideM is the smaller free wall beside it (half the gap to a
// neighbouring window, the whole gap to a door or the facade's end); AboveM the clear wall over its head before the next opening
// above or the wall's top. Never negative.
struct FWindowFrame
{
	FVector2f A = FVector2f::ZeroVector;
	FVector2f U = FVector2f(1.f, 0.f);
	FVector2f N = FVector2f(0.f, -1.f);
	float BaseM = 0.f;
	float AlongM = 0.f;
	float SillM = 0.f;
	float WidthM = 0.f;
	float HeightM = 0.f;
	float SideM = 0.f;
	float AboveM = 0.f;
	bool bEntry = false; // an entry_window entrance (shutters open beside it)
};

// The state the wall column centred on P (sim metres) of edge `Edge` (index into Spec.Polygon) is drawn in; see
// FBuildingSpec::FaceState. FallenSign is +1 or -1: which side of Centre along LongAxis falls in state 3.
int32 ColumnState(const FBuildingSpec& Spec, int32 Edge, const FVector2f& P, const FVector2f& Centre,
	const FVector2f& LongAxis, float FallenSign);

// The cells (a0, t0, a1, t1) of the unit square (a along the eave, t up the plane) left when the rectangles Holes (a0, t0, da, dt)
// are cut out; a hole's edges within 1 mm of the plane's width of another's count as one. The cells never overlap and cover the
// square minus the union of the holes (to that tolerance).
void RoofCells(TConstArrayView<FVector4f> Holes, TArray<FVector4f>& Cells);

// The wall surface (Surface::Plaster ... ) the building's look has; the ruin kit's family follows it (#633).
FName LookWallSurface(const FBuildingSpec& Spec);

// +1 or -1: which side of the middle along the longest edge falls in state 3, by the building's seed (the same
// choice for the procedural ruin and the ruin kit's plan).
float FallenSignFor(uint32 Seed);

// The floors a building still has (buildings.md 19.4): min(cap, max(1, floors - lost)); a cap of 0 is no cap. The caller
// reads lost and cap from the sim's rules (combat_rules.json building_damage.states), never from here.
int32 FloorsKept(int32 Floors, int32 FloorsLost, int32 FloorsCap);

// A hole cut in a roof plane for the ruin kit's burnt bay to show through (#633): the plane's pitch and which way is uphill.
struct FRoofHole
{
	FVector2f CentreM;       // sim metres
	float ZM = 0.f;          // the roof plane at the centre, above the building's base (m)
	float UphillYawRad = 0.f; // sim yaw for a kit piece whose local +y points uphill
	float PitchRad = 0.f;
	FVector2f SizeM;         // across the plane (along the eave) and up it
};

struct FBuildingResult
{
	FSurfaces Surfaces;
	FName WallSurface;             // takes WallTint
	FLinearColor WallTint = FLinearColor::White;
	int32 Windows = 0;             // window openings drawn (entry windows not counted)
	int32 Entrances = 0;           // entrances drawn
	TArray<FRoofHole> RoofHoles;   // light damage drawn with the kit (Spec.bKitRuin): holes cut in a gable roof
	TArray<FWindowFrame> Frames;   // #1105: every window drawn, in the order drawn (entry windows too)
	int32 RubblePieces = 0;        // rubble boxes and roof sheets laid (states 2 to 4)
	float RidgeM = 0.f;            // highest roof point above BaseM
	FVector2f MinM = FVector2f(TNumericLimits<float>::Max());   // footprint of everything drawn below 2.5 m
	FVector2f MaxM = FVector2f(-TNumericLimits<float>::Max());
};

// Builds one building. False (nothing built) if the polygon has fewer than 3 points or no area.
bool BuildBuilding(const FBuildingSpec& Spec, FBuildingResult& Out);

// The roof pitch BuildBuilding gives this building's look, in degrees (its gables rise half the gable's length times its tangent).
float RoofPitchDeg(const FBuildingSpec& Spec);

// Wall looks (map01-dressing.md 2.2 table): the dressing plan's wall asset for each wall feature.
struct FWallStyle
{
	FName Body;
	FName Cap;
	float ThickM = 0.6f;
};
// The style for a dressing.json wall asset key (wall_fieldstone, wall_brick_garden, wall_churchyard); fieldstone for
// anything else.
FWallStyle WallStyleFor(const FString& Asset);

struct FWallResult
{
	FSurfaces Surfaces;
	int32 Cells = 0;
	int32 Piers = 0;
};

// Walls on every Feature::Wall cell of the grid (nothing elsewhere): a body along each wall neighbour (4-way; a
// diagonal neighbour only when no shared 4-neighbour is a wall), a cap, and a pier on each end cell (a cell with one
// wall 4-neighbour), so gaps read as ways through. HeightM is features.csv's wall height. Gaps: cells a breaching charge
// has blown open (engineers.md 7, #450): a Wall cell of Grid listed there is not built, so its neighbours end in piers.
FWallResult BuildWalls(const simcore::GameplayGrid& Grid, float HeightM, TFunctionRef<FWallStyle(FIntPoint)> StyleOf,
	TFunctionRef<float(float, float)> GroundM, const TSet<FIntPoint>& Gaps = TSet<FIntPoint>());
} // namespace ContentionBuildingMesh
