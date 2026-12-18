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
} // namespace ContentionStartZones
