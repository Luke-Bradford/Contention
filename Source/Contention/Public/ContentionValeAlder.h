#pragma once

#include "CoreMinimal.h"

// Codex's Alder916Kit (#916 / PR #1242, tools/art/court/ALDER.md), trialled on Brodek Vale (#1251): the Vale oaks (standing and
// folded), shrubs, grass clumps, hedge sections and sheared hedge pieces that Bough (ContentionValeBough) and Wattle
// (ContentionValeWattle) draw, re-exported with a leaf mask in the vertex alpha, and materials that let the painted colour through
// thin leaves and blades (the foliage subsurface term) and nowhere else. Same names, heights and pivots as the meshes they stand in
// for, so the map view draws an Alder mesh with the very transform it gives the Bough or Wattle one: switching is a mesh swap.
// tools/unreal/import_vale_alder.py imports the 20 into Folder.
//
// Presentation only (CLAUDE.md rule 3): which plant stands where, its state and every rule it takes part in are the sim's and the
// dressing's as before; nothing here reads a mesh for a rule. Plain functions: no world, no asset is loaded here.
namespace ContentionValeAlder
{
inline constexpr TCHAR Folder[] = TEXT("/Game/Environment/Vale/Alder"); // vale_alder_rules.KIT_FOLDER

// The Alder asset path for a Bough or Wattle kit name whose mesh Alder delivers (bough_tree_oak_0, bough_tree_oak_1_down,
// bough_grass_2, wattle_hedge_cut_1 -> /Game/Environment/Vale/Alder/SM_<name>.SM_<name>); empty for any other name (the birches,
// alders, pines, a dressing name, a street model).
FString MeshPath(FName KitName);

// The counterpart of a loaded mesh's asset path, for swapping the drawn set in place: a Bough or Wattle mesh Alder delivers ->
// its Alder mesh when `bToAlder`; an Alder mesh -> the Bough or Wattle mesh it stands in for when not. Empty when there is nothing
// to swap (the path is already the wanted set's, or Alder has no such mesh). Paths are object paths (Folder/SM_x.SM_x).
FString SwapPath(const FString& ObjectPath, bool bToAlder);
} // namespace ContentionValeAlder
