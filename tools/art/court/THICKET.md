# Brodek Vale field margins · #916 · 21 Dec 2026

The local **West lane** view in `Saved/Art/index.html` opens on the
40 m Unreal staging capture. Compare **Tracks off** and **Tracks on**
over the same ground. At 150 m follow the hedge up the left field.
The side hit clip still uses the [previous study](RIVET.md).
The [vehicle path and launch state](STRIKE.md) come from the observed
run. Vegetation, terrain response and the falls here are presentation
trials. Sight, movement, collision, vehicle state and terrain in the
live game are unchanged.

## What changes with distance and contact

The hedge now interrupts cultivation. Each existing stool contributes
a strip of ground across the row that ends quickly along it. A second
UV on the existing grade carries its weight and the dry grass fraction.
The tillage survey supplies the smaller patches of leaf litter under
plants. A hedge tree marker keeps its measured height and position.
Its base gets an ordinary hedge section instead of scaling the whole
section up to tree height.

At 40 m the oak sprays have separate folded tips. At 150 m they
share their branch scaffold with a simpler two-triangle spray. The
standing pair costs 152,796 triangles close and 60,366 far. The view
switches meshes for the two tests. Runtime LOD transitions and cost on
a large map still need checking. The map keeps every original tree marker.

The bank has short grass among taller clumps. A strip of flattened
stems spans the low spot where one tread has little soil pressure.
The ground material still reads the same pressure mask. The control
removes the recorded drive while preserving the vehicle's final pose.

## Reproduce in a disposable project

1. Use the [west lane setup](STRIKE.md) with [Alder](ALDER.md), the
   original Dressing `SM_stump_0`, its bark material and roughness
   texture. Keep the shared editor lock and a full 60 seconds free
   between commandlets. Use a new, independent Reload project under
   the study root in `Saved/Court`.
2. The private handoff is `Saved/Court/Thicket916Kit`. Check
   `Art/alder.json` and `Art/supports.json` against
   [the release](thicket_release.json). The former pins eight FBXs and
   their matching sidecars. Blender 5.3 can rebuild a separate set with
   `--background --factory-startup --python-exit-code 1 --python tools/art/court/thicket_mesh.py -- <fresh folder>`.
   It reimports each mesh to check the leaf and wood masks. Use the
   delivered FBXs for byte checks as Blender export metadata can change.
3. In UE 5.8 Python call `thicket_study.install(root, kit / "Art")`
   once with the above dependencies loaded. Alternatively copy the
   verified [eight prepared assets](thicket_install.json) from
   `Install/Content/Bench/Court/Headland` into the same relative
   location of a fresh project. Discard a partial project if import fails.
4. Run `thicket_study.record(root, kit / "Art", dest, loaded=True)`
   with the west lane maps already imported. For a first map import
   pass `reopen=False`. Repeat in a fresh launch and destination with
   `loaded=False`. Check Lane against the original camera and light.
   Sun and Reverse rotate the key to −31° yaw and −33° pitch, reducing
   the dark join between the lane and the bushes. Sun supplies both
   states in the gallery. The study changes no battle lighting.
5. Run `python -B -m unittest discover -s tools/art/court -p test_thicket.py`
   and the same command with `test_sod.py` and DXC on PATH.
   Use `node tools/art/court/check_marl_gallery.cjs Saved/Art/index.html`
   with Playwright for the local viewer.

## Remaining checks

Fall applies one static six-cell test toward world +Y to each of the
two lane oaks. A 20 cm support grid shared by both detail meshes sets
the tilt over the actual grade. The projected trunk reach stays 12 m.
Neither tree falls in the recorded drive. This test does not establish
behaviour at other lengths, headings or on steeper banks. Flattened
branches can still form shelves. The two upright oaks remain isolated,
tips can look angular in the reverse view, shrubs overlap the gun in
projection, and the pivot arc remains regular. Grass still looks soft
at 40 m and some pale stems repeat. Keep the battle camera,
cover, damage continuity and performance checks open for the Unreal
lane and PO.
