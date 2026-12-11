# Unreal 5.8 look rules for Contention

Sources: `docs/research/art/03-unreal-photoreal.md`. Lines marked [practice] there are recommendations to test,
not Epic facts.

Unreal only presents. The sim owns state; PCG and materials never decide gameplay.

## Light and exposure (fix this before judging any asset)
1. **Sun and sky.**
   - Sun about 100k lux on a clear day; 10-20k lux behind overcast.
   - Sky Atmosphere with Atmosphere Sun Light on.
   - Sky Light set to Real Time Capture.
   - Sun:sky about 5:1 when clear. Too much sky fill flattens everything.
2. **Turn on "Extend default luminance range" and pre-exposure once.** Never change them later; that breaks every exposure value.
3. **Use fixed exposure:** Min = Max EV100, about 14-15 sunny and 12-13 overcast, in one unbound Post Process Volume. No eye adaptation drift while panning. Keep Local Exposure on with Lumen (contrast 0.6-1).
4. **Set the tonemapper once, project-wide.** Grade only in Color Grading. Bloom and vignette stay subtle.
5. **Aerial perspective and height fog are always on.** Distance must desaturate and lighten, or the map reads as a miniature from 150 m.
6. **Keep the sun static during a battle,** so the VSM and Lumen caches hold.

## Geometry at scale
7. **Nanite on everything static:** buildings, rubble, rocks.
   - Nanite instances go in **ISM**. HISM is only for non-Nanite meshes.
   - Buildings are one actor each (City Sample pattern). Scatter goes in ISM.
8. **Trees use Nanite Foliage** (assemblies + Voxelize, skinned wind; 5.7+ experimental).
   - Set an animation min screen size so distant trees freeze.
   - No WPO wind on anything that casts VSM shadows. One report saw 2 ms become 20 ms.
9. **Grass and clutter** cast no VSM shadows and are not visible in ray tracing. Give them a WPO disable distance.
10. **No Nanite tessellation or displacement on the ground** at RTS height (it roughly halves fps). Use normal and parallax detail.
11. **World Partition** grid about 128 m, with HLODs for the far ring. FastGeo (5.8 experimental) is only for static, non-destructible scenery.

## Ground (the biggest giveaway at 150 m is visible texture repeat)
12. **Stay on Landscape.** Mesh Terrain is experimental, slow to load and has no water.
13. **Material.**
    - 4-6 height-blended layers from our own sets or generic CC0 scans.
    - Two-scale sampling.
    - World-XY macro noise at 50-200 m.
    - A data-driven **field tint texture**, so each field differs.

    No visible 2-4 m repeat from 150 m. Never "camouflage blotches" (#592).
14. **Runtime virtual texture.** Put the shaded landscape in a world-space-normal RVT.
    - Rocks, building bases, road edges and rubble blend into it.
    - Roads, tracks, ruts and craters are written into it, not added as hundreds of decal actors.
15. **Layer weights come from map JSON, never hand-painted.** Python rasterises the class polygons into feathered, noised PNGs, and a C++ editor tool imports them (`FLandscapeImportLayerInfo`). Scatter density comes from the same masks.

## Buildings, variation, destruction
16. **One master material per surface family.** Variation (tint, dirt, damage, moss) comes through **per-instance custom data** written from C++ when the sim state changes. No per-building material instances.
17. **Base dressing on every building.**
    - A height-from-ground grime gradient.
    - Vertex-colour edge wear from Blender.
    - 1-3 stain or damage decals.

    Bare modules never ship.
18. **PCG (5.4+ Shape Grammar)** may assemble façades from footprint and style. It is seeded from map data and presents only. Runtime generation is allowed only for grass and clutter near the camera. Hierarchical and partitioned grids: big meshes on big cells, grass on small cells.
19. **Destruction** = sim-owned damage-state mesh swaps (intact, damaged, ruin), plus a short, seeded, cosmetic debris burst that settles into static rubble. Never one big Geometry Collection per building. Debris has a lifetime. Small or moving props have *Affects Distance Field Lighting* off.

## Budgets and profiling
20. **Profile** with `stat gpu` / `ProfileGPU` at the 150 m view over the densest village before accepting density. Targets:
    - Lumen ≤ 4 ms (try Lumen Lite).
    - Shadow depths ≤ 2-3 ms.
    - Hardware RT instances < 100k.
21. **Lumen settings.** Lower Lumen Scene Detail moderately and raise view and trace distance for the 150 m camera. Set `MaxRoughnessToTraceForFoliage 0`.

## Captures for review
22. **Use the quiet launcher (#461):** off-screen, BelowNormal priority, named shot list. Movie Render Queue/Graph from a Python executor with temporal AA samples for review sheets. `HighResShot` is only for quick checks, with several ticks between shots.
23. **Judge in engine, not in the editor viewport.** A stale Nanite build lies. Use the gameplay camera band (40, 90 and 150 m at 45-60°) beside the reference, plus the same named cameras before and after in every PR.
24. **The UE import gate for new assets:** scale (1 uu = 1 cm), collision, LODs/Nanite, material slots, then one in-engine shot beside the Blender sheet.
