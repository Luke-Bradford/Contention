#pragma once

#include "CoreMinimal.h"
#include "simcore/command.h"
#include "simcore/grid.h"

namespace simcore
{
class World;
struct CombatRules;
}

// Debug overlays (#14): toggleable views of the sim's own data, so AI and rules can be judged by eye without reading
// code. Everything shown is read from simcore (positions, squads, spotting, line of sight through simcore/los.h, the
// gameplay grid); nothing is measured from meshes or the rendered scene (CLAUDE.md rule 3). AContentionHUD draws them
// (ContentionHUDOverlays.cpp); this header is the pure, testable part (ContentionOverlayTests.cpp).
//
// Toggle in the console: `Contention.Overlay` lists them; `Contention.Overlay los grid` toggles those two;
// `+name` turns one on, `-name` off; `all` / `none`. Start with some on: -ContentionOverlay=squads,los.
namespace ContentionOverlay
{
enum EOverlay : uint32
{
	None = 0,
	Squads = 1 << 0,   // a label per squad: owner, formation, moving, alive, firing, seen by the enemy
	Spotting = 1 << 1, // per soldier: is this enemy spotted by the local player / is this own soldier spotted
	Los = 1 << 2,      // selected squads: line of sight to every enemy in spotting range, current targets
	Grid = 1 << 3,     // gameplay grid cells around the screen centre: terrain class, features, foot-impassable
	SimTime = 1 << 4,  // sim tick, cost of a sim step (last / average / worst over the last second)
	Shots = 1 << 5,    // debug tracer lines and impact markers (off by default: the game view has none, #221)
	Buildings = 1 << 6, // per building: D / SP and the state number (buildings.md 19.11)
	Smoke = 1 << 7,     // every cell with smoke(c) > 0, tinted by its density (combat.md 6.8, #197)
	Ai = 1 << 8,        // each commander's squads: goal line, job and phase; plan stage and target; contacts (#209)
	Dust = 1 << 9,      // every cell with dust(c) > 0, tinted by its density (weather.md 7.5, #940)
	All = Squads | Spotting | Los | Grid | SimTime | Shots | Buildings | Smoke | Ai | Dust,
};

// Name and one-line description of each overlay, in display order.
struct FOverlayInfo
{
	EOverlay Bit;
	const TCHAR* Name;
	const TCHAR* Description;
};
CONTENTION_API TConstArrayView<FOverlayInfo> GetOverlays();

// The overlays on in this process (presentation state: never read by the sim).
CONTENTION_API uint32 GetMask();
CONTENTION_API void SetMask(uint32 Mask);
inline bool IsOn(EOverlay Overlay) { return (GetMask() & Overlay) != 0; }

// Applies console tokens to Current: `name` toggles, `+name` on, `-name` off, `all`, `none`, in order. Unknown
// tokens: returns unset and says which in OutError (Current is not partly changed).
CONTENTION_API TOptional<uint32> ApplyTokens(TConstArrayView<FString> Tokens, uint32 Current, FString& OutError);
// The tokens for a -ContentionOverlay=a,b command-line value: comma-separated, each overlay name turned on (`+name`,
// never toggled), `all` / `none` kept as they are.
CONTENTION_API TArray<FString> StartupTokens(const FString& CommandLineValue);
// "squads los" (the names of the overlays on, in display order), or "none".
CONTENTION_API FString Describe(uint32 Mask);

// The tint of a cell with smoke density d (0..1] in the smoke overlay: alpha = d, as combat.md 6.8 has it; alpha 0 for
// d <= 0 or NaN.
CONTENTION_API FLinearColor SmokeCellColour(float Density);
// The same for the dust overlay (weather.md 7.5): alpha = dust(c), in amber so it never reads as the smoke overlay.
CONTENTION_API FLinearColor DustCellColour(float Density);
// Fill colour for a gameplay grid cell's terrain class (translucent).
CONTENTION_API FLinearColor TerrainColour(simcore::TerrainClass Terrain);
// Outline colour for a cell's feature; alpha 0 for Feature::None.
CONTENTION_API FLinearColor FeatureColour(simcore::Feature Feature);
// Line of sight ray colour from simcore::losOpacity: clear (< 1) is green, fading towards yellow as it thickens;
// blocked (>= 1) is a dark red. Opaque: canvas lines ignore alpha.
CONTENTION_API FLinearColor LosColour(float Opacity);
// The opacity of the LOS overlay's ray from soldier Observer standing at From to soldier Target at To (U-HLOS, #1325;
// height-sight.md 2.1-2.4): simcore::losOpacity between their cells with the sim's own sight height of each end,
// World::sightHeight() (h(s): stance, vehicle sights, floor), read through the World and never recomputed here. These
// are the heights spotting and canEngage pass, so a ray is relief-blocked (exactly 1) where the sim's is. With height in
// sight off both heights are negative and the ray is the 2D one, the same bits as before. As the overlay always has, it
// leaves out smoke, weather and the upstairs rule (buildings.md 7.2). From and To are parameters so a test can ask about
// a soldier at a point he does not stand on (the crossing cue's road samples).
CONTENTION_API float LosRayOpacity(const simcore::World& Sim, const simcore::GameplayGrid* Grid,
	const simcore::CombatRules& Rules, uint32 Observer, simcore::Vec2 From, uint32 Target, simcore::Vec2 To);
CONTENTION_API const TCHAR* FormationName(simcore::Formation Formation);

// What the squad label shows; filled from simcore::World by the HUD.
struct FSquadSummary
{
	uint32 Index = 0;
	uint32 Owner = 0;
	simcore::Formation Formation = simcore::Formation::Auto;
	bool bMoving = false;
	int32 Alive = 0;
	int32 Total = 0;
	int32 Firing = 0;  // living members with a target
	int32 Spotted = 0; // living members spotted by at least one other side
};
// "Q3 P0 wedge move 5/6 fire 2 seen 3": firing and seen are left out when zero.
CONTENTION_API FString SquadLabel(const FSquadSummary& Squad);

// Cost of recent sim steps in milliseconds over a fixed window of samples (the oldest drops out).
class CONTENTION_API FStepTiming
{
public:
	explicit FStepTiming(int32 InWindow = 20) : Window(FMath::Max(1, InWindow)) {}
	void Add(double Milliseconds);
	void Reset();
	int32 Num() const { return Samples.Num(); }
	double Last() const { return Samples.IsEmpty() ? 0.0 : Samples[(Next + Samples.Num() - 1) % Samples.Num()]; }
	double Average() const;
	double Max() const;

private:
	int32 Window;
	TArray<double> Samples; // a ring once full
	int32 Next = 0;
};
} // namespace ContentionOverlay
