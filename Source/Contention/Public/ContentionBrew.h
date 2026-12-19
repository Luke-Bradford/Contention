#pragma once

#include "ContentionHullFire.h"
#include "CoreMinimal.h"

// Codex's ammunition fire gas (Brew907, #1173, tools/art/court/BREW.md, brew.py): for the first EndS seconds of a confirmed brew-up
// on a Wreck13 wreck the hull fire's cube is drawn with M_Brew in place of M_HullFire. Same cube, Fire socket, wind shear, heat and
// age as Hull907 (ContentionHullFire::Cue); three more per-instance floats after its eleven (brew.event) open the ammunition's gas
// over the deck. It replaces #1159's round fireball glows and their sooty puffs; the first flash, the light, the hatches and jets,
// the crew and the turret throw stay. These are the pure rules; ContentionVfxComponent draws it. Presentation only: the sim's
// BrewedUp fate is read, nothing here is read back by the sim (CLAUDE.md rule 3).
namespace ContentionBrew
{
// The material tools/unreal/setup_brew.py builds with Codex's builder (brew_import.py), reading /Game/Fx/HullFire/V_HullFire and
// /Game/Fx/RoofSmoke/V_RoofSmoke.
inline constexpr const TCHAR* MaterialPath = TEXT("/Game/Fx/Brew/M_Brew.M_Brew");
inline constexpr int32 EventFloats = 3;                                     // BurstFrame, BurstAngle, BurstScale (brew.SLOTS)
inline constexpr int32 Floats = ContentionHullFire::Floats + EventFloats; // the instance: Hull907's eleven, then these three
// brew.END: the burst's length; brew.FRAMES: the gas field's frames, the last one empty.
inline constexpr float EndS = 2.25f;
inline constexpr int32 Frames = 48;

// brew.event's three controls. Scale 0 draws no burst (the hull fire alone); a negative scale mirrors the vent pattern.
struct FBurst
{
	float Frame = 0.f; // 0 .. Frames - 1, easing out over EndS
	float Angle = 0.f; // radians
	float Scale = 0.f; // 0.81 .. 1 in size, its sign the mirror
	bool IsOn() const { return Scale != 0.f; }
};
// brew.event for Seconds since the confirmed brew-up and the wreck's saved Phase (0..1): zeros when not bBrewed or from EndS on.
// False (Out untouched) for what event refuses: a non-finite or negative age, a phase outside 0..1. No random draw: the phase is
// the wreck's own (FBurning::Phase), as BREW.md asks.
CONTENTION_API bool Event(float Seconds, float Phase, bool bBrewed, FBurst& Out);
// Appends the fourteen floats in brew.SLOTS' order: the hull fire's eleven (ContentionHullFire::Pack), then the event's three.
CONTENTION_API void Pack(const ContentionHullFire::FCue& C, const FBurst& E, TArray<float>& Out);
} // namespace ContentionBrew
