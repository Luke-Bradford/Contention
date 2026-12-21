#pragma once

#include "CoreMinimal.h"

// Start-zone borders (#1137): the scenario's start zones are drawn as faction-coloured outlines for the opening of the battle
// only. Full strength until FullUntilS of battle time, a linear fade to nothing by GoneByS, then the outlines are hidden (no cost
// per frame after that). Battle time is the sim's (World::tick() / kTicksPerSecond): a paused battle holds the fade.
// A deployment phase (#286) keeps them with the one switch, AContentionMapView::SetStartZonesHeld: while held they stay at full
// strength, and on release the same fade runs again, counted from the release.
// The times are data: vfx.json "start_zones" (data/schema/vfx.schema.json). Presentation only; the sim reads none of it.
namespace ContentionStartZones
{
struct FFade
{
	float FullUntilS = 60.f; // battle seconds (from the fade's start) the outlines stay at full strength
	float GoneByS = 90.f;    // ... and by which they are gone; never below FullUntilS
};

// The outlines' opacity, 0..1, at battle second NowS for a fade counted from FromS (0: the battle's start; a deployment phase's
// release later). Held: 1 whatever the time. A time before FromS counts as FromS (full).
CONTENTION_API float Opacity(const FFade& Fade, float NowS, float FromS, bool bHeld);

// vfx.json text -> Out. Only the "start_zones" block is read; without it Out keeps its defaults. False with a reason when the text is
// not a JSON object or the block is not an object. Times are clamped where the file enters: finite, 0..3600 s, GoneByS >= FullUntilS.
CONTENTION_API bool ParseFade(const FString& JsonText, FFade& Out, FString& OutError);
// <project>/data/vfx.json. False (and logged) if it does not load: Out keeps its defaults.
CONTENTION_API bool LoadFade(FFade& Out);

// The outlines lie on the drawn ground (#1309): each edge is cut into pieces no longer than StepM, each a thin ribbon from one ground
// point to the next, tilted along it, translucent (M_ZoneLine). Drawn as one flat 40 cm kerb per edge at the higher end's ground,
// Brodek Vale's 1 km zone edge floated metres over the valley and crossed the 150 m view as a solid red band over fields, hedges
// and trees. Masked and dithered on the ground, it darkened the ground between its dithered pixels: late in the fade it still
// read as a dark bar in the 40 m view.
constexpr float StepM = 2.f;
// The pieces an edge LengthM long is cut into: none for an edge of no length (or not finite), else at least one.
CONTENTION_API int32 PieceCount(float LengthM, float PieceM = StepM);
// The transform of the unit cube (the engine's 100 cm cube, centred) for one piece from FromCm to ToCm (world cm, points on the
// drawn ground): a ribbon WidthCm wide and ThickCm thick, its underside LiftCm above the line (straight up, so neighbouring pieces
// meet edge to edge), turned along it. StartOverhangCm extends it back past FromCm (an edge's first piece, so a corner is
// covered); a piece of no length is a WidthCm square.
CONTENTION_API FTransform Piece(
	const FVector& FromCm, const FVector& ToCm, float WidthCm, float ThickCm, float LiftCm, float StartOverhangCm = 0.f);
} // namespace ContentionStartZones
