#pragma once

#include "ContentionBuildingFire.h"
#include "ContentionRuinFire.h"
#include "CoreMinimal.h"

// Codex's window fire and fallen-roof fire (#1105, the #1035 follow-up): tools/art/court/HEARTH.md (Soot1035: M_Hearth inside a
// ruin kit opening, M_HearthPane over a procedural window panel, M_Streak_<family> on a kit wall's opaque slot for the soot
// deposits and the edge light) and GABLE.md (Gable1035: M_Gable on a fallen run-14 roof bay). Pure rules over the compiled-in
// records of hearth.json and gable.json (ContentionHearthTable.inl, written by tools/unreal/hearth_table.py) and hearth.py's
// reference payload, mirrored here. Cosmetic only: the sim decides the stages, their ages and which windows burn (the fire clock
// and WindowAlight's order); nothing here is read back (CLAUDE.md rule 3). Tested in ContentionHearthTests.cpp.
namespace ContentionHearth
{
// The lane's copies of Codex's materials (tools/unreal/setup_hearth.py builds them with Codex's builders; nothing in /Game/Bench).
inline constexpr const TCHAR* HoleMaterialPath = TEXT("/Game/Fx/Hearth/M_Hearth.M_Hearth");
inline constexpr const TCHAR* PaneMaterialPath = TEXT("/Game/Fx/Hearth/M_HearthPane.M_HearthPane");
inline constexpr const TCHAR* StreakRoot = TEXT("/Game/Fx/Hearth"); // M_Streak_<family>
inline constexpr const TCHAR* GableMaterialPath = TEXT("/Game/Fx/Gable/M_Gable.M_Gable");
// M_Streak's two scalars: the piece's first soot-mask tile and its opening count (HEARTH.md "Real openings").
inline constexpr const TCHAR* FirstTileParameter = TEXT("FirstTile");
inline constexpr const TCHAR* WindowCountParameter = TEXT("WindowCount");
// Per-instance floats: M_Hearth (Cycle, Fire, MirrorFire), M_HearthPane (those, Coat, Heat, WidthRatio, HeightRatio, MarkTile,
// TemplateX, TemplateTop), M_Streak (Coat0..4, Heat0..4), M_Gable (Cycle, Fire, MirrorFire, RoofTile).
inline constexpr int32 HoleFloats = 3;
inline constexpr int32 PaneFloats = 10;
inline constexpr int32 WallFloats = 10;
inline constexpr int32 GableFloats = 4;
inline constexpr int32 Slots = 5; // a kit piece's openings M_Streak addresses (hearth_table.py checks no piece has more)
inline constexpr float RecessM = 0.035f;     // hearth.py RECESS_M: the fire box's front this far inside the wall
inline constexpr float ClockEpsilonS = 0.001f; // hearth.py CLOCK_EPSILON_S
inline constexpr float PaneProudM = 0.024f;  // hearth.py panel(): the pane's face this far in front of the wall plane
inline constexpr float PaneSideMaxM = 0.6f;  // and its side and head margins at most these
inline constexpr float PaneAboveMaxM = 2.2f;
inline constexpr float GableLiftCm = 8.f;    // embers start this far over a fuel point (GABLE.md: "a small lift above the timber")

// Contention.Hearth: 1 (default) draws Codex's packs where their materials are built; 0 the #1073 look (flipbook flames in the
// openings and through the roof, the rectangular soot), for before/after and cost A/B.
CONTENTION_API bool Enabled();

// The packs the compiled table was written from (hearth.json's and gable.json's sha256).
CONTENTION_API const TCHAR* HearthSha256();
CONTENTION_API const TCHAR* GableSha256();

// A kit piece's first soot-mask tile (hearth.json first; opening i of the piece is tile first + i), 0 for a piece without openings.
CONTENTION_API int32 FirstTile(FStringView PieceId);
// M_Streak_<family> under StreakRoot for a kit wall's opaque slot (M_Ruin_<family>); empty for the dust skirt (M_Ruin_<f>_Dust),
// which stays as it is, and for any other material.
CONTENTION_API FString StreakMaterialPath(FStringView RuinMaterialName);

// The 64-frame light flux of each pack and its frame rate; Sample interpolates two adjacent frames at Phase (any real; wraps).
CONTENTION_API TConstArrayView<float> HearthFlux();
CONTENTION_API float HearthFps();
CONTENTION_API TConstArrayView<float> GableFlux();
CONTENTION_API float GableFps();
CONTENTION_API float Sample(TConstArrayView<float> Flux, float Phase);

// A box on /Engine/BasicShapes/Cube (100 cm): its centre and full size in metres in a local frame (+X along the wall, +Y out of it,
// +Z up for the window fire; a roof piece's own frame for the gable).
struct FCube
{
	FVector CentreM = FVector::ZeroVector;
	FVector SizeM = FVector::OneVector;
};
// hearth.py bounds(): the fire box of a kit opening, in the piece's frame; false for an opening with a non-positive span.
CONTENTION_API bool Bounds(const ContentionRuinFire::FOpening& Opening, FCube& Out);
// The cube's instance transform: the centre (cm) through the piece's world transform (scale included, once); the size times the
// piece's scale; the piece's rotation.
CONTENTION_API FTransform CubeToWorld(const FCube& Local, const FTransform& PieceToWorld);

// hearth.py panel(): a procedural window's pane over its frame (Width x Height at the sill), with Side the smaller free margin to
// the next bay or edge and Above the clear wall before the eave or the next tier. Its frame's origin is the sill's midpoint on the
// wall plane. False for a non-positive width or height or a negative margin.
struct FPane
{
	FCube Cube;
	float WidthRatio = 1.f;
	float HeightRatio = 1.f;
};
CONTENTION_API bool Panel(float WidthM, float HeightM, float SideM, float AboveM, FPane& Out);

// One opening's fire for the payload (hearth.py payload()): its stable phase offset, its flame level (0 when it smokes but is not
// alight) and how long it has been alight (seconds, 0 when not).
struct FSource
{
	float Offset = 0.f;
	float Level = 0.f;
	float ElapsedS = 0.f;
};
// A flame of the payload: its slot (the opening's index in the group) and M_Hearth's three floats.
struct FFlame
{
	int32 Slot = 0;
	float Cycle = 0.f;
	float Level = 0.f;
	float Mirror = 0.f;
};
// hearth.py payload(): from the fire's age (seconds since ignition, the sim's clock) and stage, and one optional source per opening in
// the piece's order (unset: an absent bay), the ten floats Coat0..4, Heat0..4 and the flames. Stages 0 and 4 clear all (no clock or
// slot read). False (Out zeroed, no flames) on what hearth.py raises on: a stage outside 0..4, a non-finite or negative age, more
// than Slots sources, a level outside [0, 1], a negative or non-finite elapsed or offset, or one alight longer than the fire's age
// by more than ClockEpsilonS.
CONTENTION_API bool Payload(float AgeS, int32 Stage, TConstArrayView<TOptional<FSource>> Sources, float (&Out)[WallFloats],
	TArray<FFlame>& Flames);

// A streak template a procedural pane borrows its deposit shape from (hearth.py templates()): the kit opening's mask tile, its x
// along the piece and its lintel height (metres).
struct FTemplate
{
	int32 Tile = 0;
	float XM = 0.f;
	float TopM = 0.f;
};
CONTENTION_API int32 TemplateCount();
// The template of a procedural window, chosen by its building and window (stable: the same window always gets the same one).
CONTENTION_API const FTemplate& TemplateFor(uint32 Building, int32 Window);

// The window's stable phase offset in [0, 1).
CONTENTION_API float PhaseOffset(uint32 Seed, int32 Window);
// When a window lights, in seconds after ignition, as ContentionBuildingFire::WindowAlight over LevelsAt's flame share orders it:
// in stage 1 the share grows to Look.FirstFlameShare over Look.FirstFlamesS (a window of rank r lights when the share passes r),
// from stage 2 (UntenableS) every window burns.
CONTENTION_API float LitAtS(uint32 Seed, int32 Window, const ContentionBuildingFire::FLook& Look, float UntenableS);
// The source of window Window AgeS seconds after ignition: bAlight is WindowAlight's verdict for it now (the order the flames are
// drawn in), Level that stage's flame (LevelsAt's WindowFlame); an unlit window smokes with level and elapsed 0.
CONTENTION_API FSource SourceAt(uint32 Seed, int32 Window, float AgeS, bool bAlight, float Level, const ContentionBuildingFire::FLook& Look,
	float UntenableS);

// A fallen roof piece's record (gable.json contacts): its RoofTile, the fire volume's centre and size (piece frame, metres) and its
// six fuel points, plain [0] and with the gas mirrored [1].
struct FGableContact
{
	const TCHAR* PieceId = nullptr;
	int32 Tile = 0;
	FVector CentreM = FVector::ZeroVector;
	FVector SizeM = FVector::OneVector;
	FVector SourcesM[2][6];
};
CONTENTION_API int32 GableContactCount();
// The record of a drawn roof piece (r14_brick_roof_sagged), or null (any other piece).
CONTENTION_API const FGableContact* FindContact(FStringView PieceId);
// GABLE.md: the phase is the fractional part of game seconds x fps / 64 plus a stable offset per building and bay; the mirror bit
// is seeded the same way.
CONTENTION_API float GableCycle(float GameS, uint32 Seed, int32 Bay);
CONTENTION_API bool GableMirror(uint32 Seed, int32 Bay);
// GABLE.md: one to three separated bays inside the standing footprint. Whether a bay's centre P (sim metres) is inside Polygon
// (either winding), and the bays kept of the drawn ones' centres (in drawn order): inside the footprint, at least MinApartM from
// every bay kept before it, at most MaxBays.
inline constexpr int32 MaxBays = 3;
inline constexpr float MinApartM = 1.f;
CONTENTION_API bool Inside(TConstArrayView<FVector2f> Polygon, FVector2f P);
CONTENTION_API TArray<int32> KeepBays(TConstArrayView<FVector2f> Polygon, TConstArrayView<FVector2f> CentresM);
} // namespace ContentionHearth
