#pragma once

#include "CoreMinimal.h"

// Codex's Wattle916Kit (#916 / PR #1222, tools/art/court/WATTLE.md), trialled on Brodek Vale only (#1230): seven laid hedge sections
// that replace the dressing's hedge mass (hedge_0..6, the same choices per cell) and three sheared sections a breach leaves
// (hedge_cut_0..2). The kit's names are the shared dressing set's, which every map draws, so tools/unreal/import_vale_wattle.py
// imports it into Folder and the map view draws it on Vale only; every other map keeps the dressing set (and its breach fallback).
//
// Presentation only (CLAUDE.md rule 3): the sim's hedge cells are the cover, the line of sight and the movement; which cells a
// breach opened is the sim's breach list. Nothing here reads a mesh for a rule. Plain functions: no world, no asset is loaded here.
namespace ContentionValeWattle
{
inline constexpr TCHAR Folder[] = TEXT("/Game/Environment/Vale/Wattle"); // vale_wattle_rules.KIT_FOLDER

// The view's name for a kit mesh: the dressing name with this prefix (wattle_hedge_3), so it never collides with the dressing
// mesh of the same name in the caches keyed by name.
inline constexpr TCHAR Prefix[] = TEXT("wattle_");

// The kit's name for dressing mesh `DressingMesh` (hedge_3 -> wattle_hedge_3, hedge_cut_1 -> wattle_hedge_cut_1), NAME_None when
// the kit has no such mesh.
FName KitName(FName DressingMesh);

// True for a kit name (wattle_...).
bool IsKit(FName Name);

// The asset path of a kit name: wattle_hedge_3 -> /Game/Environment/Vale/Wattle/SM_hedge_3.SM_hedge_3. Empty for a name that is
// not a kit name.
FString MeshPath(FName KitName);

// True for a standing hedge-mass section, the dressing's (hedge_0..6) or the kit's (wattle_hedge_0..6); false for a sheared piece
// and anything else (hedge_standard is a tree asset, never a section).
bool IsSection(FName Mesh);

// The sheared piece the breach loader draws on blown hedge cell `Cell`: hedge_cut_<(x + 2y) mod 3>, so the three cells of a
// straight cut along either axis get three different pieces, and the same cell the same piece in every run and replay. The dressing
// name; KitName gives Vale's.
FName CutPiece(FIntPoint Cell);

// What the breach loader (AContentionMapView::SyncBreaches) draws on blown hedge cell `Cell`: CutPiece as the kit's sheared piece
// while Vale's kit is on (`bKitOn`), else the dressing name (drawn only when the dressing set has such a mesh; else sticks and leaves).
FName BreachMesh(FIntPoint Cell, bool bKitOn);
} // namespace ContentionValeWattle
