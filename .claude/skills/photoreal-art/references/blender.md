# Blender craft (headless bpy) for Contention assets

Sources for every number: `docs/research/art/02-blender-craft.md`. Prior art and tool notes:
`docs/research/art/01-existing-skills.md`.

## Before you build
- **Read before you generate.** Inspect the scene or file first: objects, dimensions, materials, modifiers and tris.
- **Pin the Blender version.** Check the bpy API for that version; don't rely on memory.
  - 4.1+ removed `use_auto_smooth`. Use `shade_smooth_by_angle` or the Smooth by Angle modifier.
  - GN sockets are made with `node_group.interface.new_socket`.
- **Work in small steps, stated in metres.** One object per step. Seed all randomness from a stable id, so output is reproducible and diffable.
- **Write generators, not meshes.** Parametric scripts, kits and modifiers produce variants and damage states (intact, damaged, ruin). When two fixes in a row create new problems, change parameters and regenerate.
- **Hard-surface and architecture are AI strengths. Organics are not.** Trees, foliage and humans come from our own dedicated generators, never from third-party model libraries.

## Form (what reads from 40-150 m)
1. **Build from large to small:**
   1. Massing.
   2. Roofline and silhouette breakers: chimneys, dormers, annexes, overhangs, porches.
   3. Openings with depth.
   4. Trim.

   Check the silhouette against the photo before any detail.
2. **The recess is the biggest single change.** Set windows and doors 10-25 cm into the wall, with projecting sills and lintels. A flat box with window decals is the "4-year-old" look.
3. **Spend polys on metre-scale relief.** At 100 m one pixel is about 10 cm, so fine grain below that belongs in height, normal, roughness or albedo; a sill, reveal, lip or rib that casts a readable shadow stays geometry (`material-light.md` section 5).
4. **Bevel every visible hard edge.** Use a constant world-space width: masonry 1-3 cm, timber 0.5-1.5 cm, metal 2-5 mm. Apply scale first, then add Weighted Normal (Face Area, Keep Sharp).
5. **Damage is geometry.** Broken edges, offset boards, an inner layer (lath, brick, insulation) behind holes. Decals only supplement it.

## Kits and variety
6. **Grid and pivots.**
   - 0.25 m snap.
   - Bays 2.5-3.5 m.
   - Storey modules 3.0 m, and 4.0 m for a shop ground floor.
   - Pivot bottom-left-front, so bays chain along +X.
   - Freeze pivot, footprint and portal sizes before anything uses the kit.
   - Names end `_01`.
7. **No mirroring.** Split façades into left and right modules. Use corner wrap strips about 40 cm wide, cut per brick course.
8. **Two-level randomness: style per street, variant per house.**
   - Neighbouring windows share a style.
   - Every balcony has a door.
   - Large modules overwrite neighbours.
   - Vary per lot: width, storeys, ±5° pitch, eave height and colour.
   - Never align windows across adjacent houses.
9. **Owner story.** At least 2 per building: repaint, shutters, signage (fictional), dish, patched render, extension, garden use.
10. **Repetition test.** Lay out a 3x3 grid, or a 40-house street for kits. If a tile or module is obvious at 100 m, add variation.

## Materials
11. **Base layer:** our own generated sets with a height map (`material-light.md` section 2), or generic CC0 surface scans (ambientCG / Poly Haven) at calibrated albedo. Log the licence per asset.
12. **Albedo 30-240 sRGB** (50+ for dielectrics where possible).
    - No baked light or AO in base colour.
    - Metallic is 0 or 1; rust and dirt are 0. Raw metal albedo 180-255.
    - Saturation no higher than the reference photo.
13. **Roughness varies everywhere.** No constant roughness on any surface.
14. **Wear has causes.**
    - Gravity streaks under sills, cornices and fixings.
    - Splash zone 0-0.5 m.
    - Clean contact points.
    - Moss on north and shaded faces.
    - Soot above chimneys and burnt openings.
    - Dust on top faces.

    Drive wear with masks (cavity, curvature, up-facing, height, AO), not hand-painted colour. Cut the dirt pass about 30% after the first try.
15. **Texel density.**
    - Buildings 512 px/m.
    - Hero props 1024 px/m.
    - Never below 256 px/m.
    - Trim islands within ±25%.

    Tileables cover large surfaces. A shared trim sheet covers frames, cornices and edges. Unique textures only for unique props. At most 3 atlases per family.
16. **Vertex colour (RGBA = damp, moss, plaster loss, soot)** is baked in Blender per building. UE blends it in a height-blend material, because Nanite can't be vertex-painted in the editor.
17. **Bake every procedural material** to texture maps. Only Principled BSDF inputs survive export.

## Export to Unreal
18. **FBX settings:**
    - Scale 1.0, Apply Scalings "FBX Units Scale".
    - -Z forward / Y up.
    - Smoothing = Face.
    - Apply Modifiers.
    - Transforms applied; origin = pivot.

    glTF is fine for review and for the existing import manifests.
19. **Collision and LODs.** Collision is `UCX_<exact mesh name>_00`, closed convex, parented to the render mesh. LODs share pivot and position. If shading differs in UE, check the importer's recomputed normals first.
20. **Budgets.**
    - Assembled house LOD0 5-15k tris.
    - Prop LOD0 1-8k tris.
    - LOD1 about 50%, LOD2 about 20%, plus a far LOD for 300 m+.
    - Static buildings go to Nanite in UE, so LODs matter most for non-Nanite and for review.

## Rendering checks in Blender
21. **Headless, on CPU.** Run `blender -b --factory-startup -P script.py -- args`. Cycles on CPU only (the GPU volume crash on the 2080 Ti).
22. **The check scene is fixed and shared.**
    - Overcast HDRI and a sunny HDRI with recorded exposure.
    - A ground with real relief (our own sets or generic CC0 scans).
    - Contact shadows.
    - A 1.8 m figure and a 1 m staff.
    - The camera band from `review.md`.

    Re-import the exported file for the check render, so you judge what ships.
