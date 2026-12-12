"""Meshes for map dressing (#222), built in Blender by script and exported as one FBX per mesh for
tools/unreal/setup_dressing.py to import (CLAUDE.md rule 5: assets made by script, never committed).

Run with Blender 5.x (headless, ~1-2 min):
    blender -b -P tools/unreal/dressing_meshes.py -- --out Saved/Dressing [--cc0 D:/Contention/tools/cc0]

Everything is self-made (ADR-0010 addendum) except the Poly Haven props (CC0, from <cc0>/polyhaven/models, fetched by
tools/assets/fetch_polyhaven.py). Same seed, same meshes. Each mesh stands on its origin (z = 0 is the ground), +Z up,
metres. Material slot names are what setup_dressing.py binds its materials to:
    bark, bark_birch, bark_pine, needles, leaves_dry, hedge, stone, grass, weeds, bracken, reed, soil, the props'
    (setup_dressing.py PROPS: paint_red, paint_blue, rust, glass, tin, boards, straw, ...), and the Poly Haven models' own.

Meshes (docs/design/map01-dressing.md, data/maps/greybox_01/dressing.json -> assets):
    tree_birch_0..2, tree_oak_0..1, tree_hornbeam_0..1, tree_lime_0..1, tree_fruit_0..1, tree_willow_0, tree_alder_0
        bare deciduous trees from tools/art/vegetation/bare_tree.py; oaks keep clumps of dry brown leaves
    tree_pine_0..2    Scots pine: tall bare trunk, orange upper bark, an irregular flat-topped crown of needle masses
    snag_0..1         dead standing trunk, broken top, a few stubs
    shrub_0..2        multi-stemmed bare hazel/elder clumps, ~2 m (scaled per band in the game)
    hedge_0..3        one 2 m hedge cell: a dense, lumpy twig-and-ivy mass, 2 m wide, ~2 m tall, with twigs poking out
    hedge_4..5        the same, in copper (beech / hornbeam holding its dead leaves); hedge_6 dark evergreen (holly) (#697)
    gravestone_0..2   upright stones, thin along Y (#697): a slab, a round-headed slab, a cross; all on a low plinth, ~0.9-1.1 m
    pole_0            a timber power pole from the Poly Haven kit (one of its presets, joined)
    lamp_0, barrel_0, tyre_0, bin_0, utility_box_0   Poly Haven props, joined
    grass_0..2, tussock_0, weeds_0..1, bracken_0..1, reeds_0..1   ground cover clumps (#293), thin two-sided blades
    log_0..1, stump_0..1, molehill_0, rock_0..1                    small soft objects on the forest floor and in fields
    prop_<asset>_N    map props (#307): car_parked_0..2 (two saloons, one Poly Haven covered car), car_burnt_0, tractor_0,
                      trailer_0, garden_shed_0, bus_shelter_0, woodpile_0..1, manure_heap_0, hay_bales_0, fence_garden_0
"""
from __future__ import annotations

import argparse
import math
import pathlib
import random
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector, noise

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "art" / "vegetation"))
import bare_tree  # noqa: E402


def material(name: str, rgb=(0.3, 0.3, 0.3)):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1.0)
    return m


def new_object(name: str, me):
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def join(objects, name: str):
    """Joins mesh objects into one named object (transforms applied)."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    if len(objects) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    ob.name = name
    ob.data.name = name
    return ob


def set_material(ob, name: str):
    ob.data.materials.clear()
    ob.data.materials.append(material(name))


# ---- trees ------------------------------------------------------------------------------------------------------

def blob(bm, centre: Vector, radius: Vector, rng: random.Random, subdiv=2, rough=0.35, mat_index=0):
    """A lumpy, noise-displaced ellipsoid added to bm (crown masses, leaf clumps, hedge lumps)."""
    ret = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    seed = Vector((rng.uniform(-50, 50), rng.uniform(-50, 50), rng.uniform(-50, 50)))
    for v in ret["verts"]:
        d = v.co.normalized()
        n = noise.fractal(d * 1.7 + seed, 0.5, 2.0, 3)
        v.co = centre + Vector((d.x * radius.x, d.y * radius.y, d.z * radius.z)) * (1.0 + rough * n)
    for f in {f for v in ret["verts"] for f in v.link_faces}:
        f.material_index = mat_index
        f.smooth = True
    return ret["verts"]


def cylinder(bm, a: Vector, b: Vector, ra: float, rb: float, sides=8, mat_index=0):
    """Tapered open cylinder from a (radius ra) to b (radius rb) with a cap at b."""
    axis = (b - a)
    rot = axis.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    ring_a, ring_b = [], []
    for i in range(sides):
        ang = 2 * math.pi * i / sides
        d = rot @ Vector((math.cos(ang), math.sin(ang), 0))
        ring_a.append(bm.verts.new(a + d * ra))
        ring_b.append(bm.verts.new(b + d * rb))
    for i in range(sides):
        j = (i + 1) % sides
        f = bm.faces.new((ring_a[i], ring_a[j], ring_b[j], ring_b[i]))
        f.material_index = mat_index
        f.smooth = True
    cap = bm.faces.new(ring_b)
    cap.material_index = mat_index


def deciduous(name: str, seed: int, height: float, bark: str = "bark", dry_leaves: float = 0.0):
    ob = bare_tree.tree(name, seed, height)
    set_material(ob, bark)
    if dry_leaves > 0:
        # Oaks hold dry brown leaves into winter: clumps near branch tips in the upper crown.
        rng = random.Random(seed * 7 + 3)
        bm = bmesh.new()
        verts = [ob.matrix_world @ v.co for v in ob.data.vertices]
        high = [v for v in verts if v.z > height * 0.45]
        for _ in range(int(dry_leaves)):
            c = rng.choice(high)
            blob(bm, c, Vector((0.7, 0.7, 0.45)) * rng.uniform(0.6, 1.2), rng, subdiv=1, rough=0.5)
        me = bpy.data.meshes.new(name + "_leaves")
        bm.to_mesh(me)
        bm.free()
        lv = new_object(name + "_leaves", me)
        set_material(lv, "leaves_dry")
        ob = join([ob, lv], name)
    return ob


def pine(name: str, seed: int, height: float):
    """Scots pine: straight trunk (grey-brown low, orange high), branches in the top third, needle masses at their
    ends forming an irregular, flat-topped crown."""
    rng = random.Random(seed)
    bm = bmesh.new()
    lean = Vector((rng.gauss(0, 0.03), rng.gauss(0, 0.03), 1)).normalized()
    top = lean * height
    r0 = 0.012 * height + 0.06
    cylinder(bm, Vector((0, 0, -0.2)), lean * height * 0.55, r0, r0 * 0.6, 10, 0)
    cylinder(bm, lean * height * 0.55, top, r0 * 0.6, 0.03, 8, 1)
    crown_base = height * rng.uniform(0.58, 0.68)
    whorls = rng.randint(9, 13)
    for w in range(whorls):
        t = w / (whorls - 1)
        z = crown_base + (height * 0.97 - crown_base) * t
        reach = (1.0 - 0.55 * t) * rng.uniform(1.8, 2.8)  # wide, then flat-topped (little taper)
        for _ in range(rng.randint(2, 4)):
            ang = rng.uniform(0, 2 * math.pi)
            out = Vector((math.cos(ang), math.sin(ang), rng.uniform(0.05, 0.35))).normalized()
            start = lean * z
            end = start + out * reach
            cylinder(bm, start, end, 0.05 * (1 - t) + 0.02, 0.015, 5, 1)
            for k in range(rng.randint(1, 3)):
                c = start + out * reach * rng.uniform(0.55, 1.0) + Vector((0, 0, rng.uniform(0.0, 0.3)))
                blob(bm, c, Vector((1.0, 1.0, 0.5)) * rng.uniform(0.7, 1.15), rng, subdiv=2, rough=0.45,
                     mat_index=2)
    blob(bm, top - Vector((0, 0, 0.3)), Vector((1.1, 1.1, 0.6)), rng, subdiv=2, rough=0.4, mat_index=2)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = new_object(name, me)
    for m in ("bark", "bark_pine", "needles"):
        me.materials.append(material(m))
    return ob


def snag(name: str, seed: int, height: float):
    rng = random.Random(seed)
    bm = bmesh.new()
    r0 = 0.03 * height + 0.05
    top = Vector((rng.gauss(0, 0.2), rng.gauss(0, 0.2), height))
    cylinder(bm, Vector((0, 0, -0.2)), top, r0, r0 * 0.45, 9)
    for _ in range(rng.randint(3, 6)):
        z = rng.uniform(0.35, 0.9) * height
        ang = rng.uniform(0, 2 * math.pi)
        a = Vector((top.x * z / height, top.y * z / height, z))
        b = a + Vector((math.cos(ang), math.sin(ang), rng.uniform(0.2, 0.8))).normalized() * rng.uniform(0.4, 1.5)
        cylinder(bm, a, b, r0 * 0.3, 0.02, 5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = new_object(name, me)
    me.materials.append(material("bark"))
    return ob


def shrub(name: str, seed: int):
    rng = random.Random(seed)
    stems = []
    for i in range(rng.randint(3, 5)):
        t = bare_tree.tree(f"{name}_{i}", seed * 31 + i, rng.uniform(1.6, 2.4))
        t.location = (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), 0)
        t.rotation_euler = (rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(0, 6.28))
        stems.append(t)
    ob = join(stems, name)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    set_material(ob, "bark")
    return ob


# ---- hedge ------------------------------------------------------------------------------------------------------

def hedge(name: str, seed: int, leaf: str = "hedge"):
    """One hedge cell: a dense, continuous mass filling the 2 m cell, 1.8-2.3 m tall, built so that cells laid end to end
    run together (#665: the old nine separate lumps read as a string of balls from the game camera). A core of three
    overlapping masses runs through the cell and out past both ends; the crown lumps are periodic along X (a lump near one
    end has a copy a cell length away, so the neighbour's mesh starts inside the same crown); twigs poke out of the top
    and sides. Laid along X; the game rotates and jitters it."""
    rng = random.Random(seed)
    bm = bmesh.new()
    cell = 2.0
    # Core: three fat masses along the cell, wider than the lumps above, so there is no daylight under the crown.
    for cx in (-0.8, 0.0, 0.8):
        blob(bm, Vector((cx, rng.uniform(-0.1, 0.1), rng.uniform(0.8, 0.9))),
             Vector((rng.uniform(0.8, 0.95), rng.uniform(0.7, 0.85), rng.uniform(0.7, 0.85))), rng, subdiv=3, rough=0.22)
    # Crown lumps: varied size and height, so the top is lumpy and a little uneven; periodic copies across the cell ends.
    for _ in range(11):
        x = rng.uniform(-1.0, 1.0)
        c = Vector((x, rng.uniform(-0.4, 0.4), rng.uniform(1.05, 1.4)))
        r = Vector((rng.uniform(0.5, 0.8), rng.uniform(0.5, 0.72), rng.uniform(0.45, 0.65)))
        sd = rng.randrange(1 << 30)
        copies = [0.0] + ([-cell] if x > 0.3 else [cell] if x < -0.3 else [])
        for dx in copies:
            blob(bm, c + Vector((dx, 0, 0)), r, random.Random(sd), subdiv=3, rough=0.35)
    # Twigs: thin spikes out of the mass (bare hawthorn/blackthorn tips).
    for _ in range(90):
        ang = rng.uniform(0, 2 * math.pi)
        a = Vector((rng.uniform(-1.0, 1.0), math.sin(ang) * 0.6, rng.uniform(1.1, 1.8)))
        d = Vector((rng.gauss(0, 0.4), math.sin(ang) * 0.8, rng.uniform(0.3, 1.0))).normalized()
        cylinder(bm, a, a + d * rng.uniform(0.25, 0.6), 0.015, 0.004, 4, 1)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = new_object(name, me)
    me.materials.append(material(leaf))
    me.materials.append(material("bark"))
    return ob


def gravestone(name: str, seed: int, kind: int = 0):
    """An upright churchyard stone, thin along Y (the game faces every stone the same way, in rows): a low plinth, then a
    slab (kind 0), a round-headed slab (1) or a cross (2). Before #697 the plinth was 0.9 m deep and the slab stood at its
    back edge: from above it read as a chair."""
    rng = random.Random(seed)
    bm = bmesh.new()

    def box(cx, cy, cz, sx, sy, sz):
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.LocRotScale(Vector((cx, cy, cz)), None, Vector((sx, sy, sz))))

    w = rng.uniform(0.5, 0.62)
    box(0, 0, 0.05, w + 0.14, 0.26, 0.10)  # plinth
    if kind == 0:
        h = rng.uniform(0.8, 1.0)
        box(0, 0, 0.10 + h / 2, w, 0.10, h)
    elif kind == 1:
        h = rng.uniform(0.75, 0.9)
        box(0, 0, 0.10 + h / 2, w, 0.10, h)
        # Round head: a half-cylinder (12 sides) across the top of the slab, radius w / 2.
        bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=w / 2, radius2=w / 2, depth=0.10,
                                    matrix=Matrix.LocRotScale(Vector((0, 0, 0.10 + h)), None, None) @
                                    Matrix.Rotation(math.pi / 2, 4, "X"))
    else:
        h = rng.uniform(1.0, 1.2)
        box(0, 0, 0.10 + h / 2, 0.14, 0.12, h)           # shaft
        box(0, 0, 0.10 + h * 0.72, w * 0.95, 0.12, 0.13)  # arms
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = new_object(name, me)
    me.materials.append(material("stone"))
    return ob


# ---- ground cover (#293) ----------------------------------------------------------------------------------------
# Soft cover (map01-dressing.md 2: walked through or stepped over): drawn near the camera only, fading out with distance.
# Thin blades are single-sided strips; their materials are two-sided.

def blades(bm, rng: random.Random, count: int, h_range, spread: float, width: float, lean: float, mat_index=0):
    """Tapered, leaning blades from a clump's foot: a quad and a tip triangle each."""
    for _ in range(count):
        ang = rng.uniform(0, 2 * math.pi)
        r = spread * math.sqrt(rng.random())
        out = Vector((math.cos(ang), math.sin(ang), 0))
        base = out * r + Vector((0, 0, -0.02))
        h = rng.uniform(*h_range)
        bend = out * rng.uniform(0.2, 1.0) * lean
        face = rng.uniform(0, math.pi)
        sv = Vector((math.cos(face), math.sin(face), 0)) * (width / 2)
        mid = base + Vector((0, 0, h * 0.55)) + bend * h * 0.3
        tip = base + Vector((0, 0, h)) + bend * h * 1.2
        v = [bm.verts.new(c) for c in (base - sv, base + sv, mid + sv * 0.65, mid - sv * 0.65, tip)]
        for f in (bm.faces.new((v[0], v[1], v[2], v[3])), bm.faces.new((v[3], v[2], v[4]))):
            f.material_index = mat_index


def finish(bm, name: str, slots):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = new_object(name, me)
    for m in slots:
        me.materials.append(material(m))
    return ob


def grass_tuft(name: str, seed: int, count: int, h_range, spread: float):
    rng = random.Random(seed)
    bm = bmesh.new()
    blades(bm, rng, count, h_range, spread, 0.05, 0.45)
    return finish(bm, name, ["grass"])


def weeds(name: str, seed: int):
    """Dry fallow weeds: a few tall stalks with seed heads over a low tuft."""
    rng = random.Random(seed)
    bm = bmesh.new()
    blades(bm, rng, 10, (0.15, 0.35), 0.15, 0.04, 0.5)
    for _ in range(rng.randint(5, 8)):
        a = Vector((rng.gauss(0, 0.08), rng.gauss(0, 0.08), -0.02))
        top = a + Vector((rng.gauss(0, 0.1), rng.gauss(0, 0.1), rng.uniform(0.45, 0.85)))
        cylinder(bm, a, top, 0.008, 0.004, 3)
        blob(bm, top, Vector((0.035, 0.035, 0.06)) * rng.uniform(0.7, 1.3), rng, subdiv=1, rough=0.3)
    return finish(bm, name, ["weeds"])


def bracken(name: str, seed: int):
    """Dead bracken: arched fronds from one foot, flattened by autumn, rusty brown."""
    rng = random.Random(seed)
    bm = bmesh.new()
    for _ in range(rng.randint(5, 8)):
        ang = rng.uniform(0, 2 * math.pi)
        out = Vector((math.cos(ang), math.sin(ang), 0))
        side = Vector((-out.y, out.x, 0))
        length = rng.uniform(0.6, 1.0)
        rise = rng.uniform(0.35, 0.7)
        prev = None
        for k in range(6):
            t = k / 5
            centre = out * length * t + Vector((0, 0, rise * math.sin(math.pi * 0.85 * t)))
            half = 0.16 * (1 - t) + 0.02
            pair = (bm.verts.new(centre - side * half + Vector((0, 0, 0.03 * t))),
                    bm.verts.new(centre + side * half + Vector((0, 0, 0.03 * t))))
            if prev:
                bm.faces.new((prev[0], prev[1], pair[1], pair[0]))
            prev = pair
    return finish(bm, name, ["bracken"])


def reeds(name: str, seed: int):
    """Low reeds (capped at 1.2 m, map01-dressing.md 4): upright narrow blades and a few plumes."""
    rng = random.Random(seed)
    bm = bmesh.new()
    blades(bm, rng, 28, (0.6, 1.15), 0.3, 0.025, 0.2)
    for _ in range(4):
        a = Vector((rng.gauss(0, 0.12), rng.gauss(0, 0.12), -0.02))
        top = a + Vector((rng.gauss(0, 0.05), rng.gauss(0, 0.05), rng.uniform(0.9, 1.15)))
        cylinder(bm, a, top, 0.007, 0.004, 3)
        blob(bm, top, Vector((0.04, 0.04, 0.11)), rng, subdiv=1, rough=0.2)
    return finish(bm, name, ["reed"])


def log(name: str, seed: int):
    rng = random.Random(seed)
    bm = bmesh.new()
    r = rng.uniform(0.14, 0.22)
    half = rng.uniform(1.2, 1.8)
    cylinder(bm, Vector((-half, 0, r * 0.8)), Vector((half, 0, r * 0.7)), r, r * 0.8, 9)
    cylinder(bm, Vector((half, 0, r * 0.7)), Vector((-half, 0, r * 0.8)), r * 0.8, r, 9)  # caps both ends
    for _ in range(3):
        x = rng.uniform(-half, half)
        a = Vector((x, 0, r * 0.8))
        cylinder(bm, a, a + Vector((rng.gauss(0, 0.2), rng.choice((-1, 1)) * 0.4, rng.uniform(0.05, 0.2))), r * 0.3,
                 0.02, 5)
    return finish(bm, name, ["bark"])


def stump(name: str, seed: int):
    rng = random.Random(seed)
    bm = bmesh.new()
    r = rng.uniform(0.2, 0.3)
    cylinder(bm, Vector((0, 0, -0.1)), Vector((0, 0, rng.uniform(0.25, 0.45))), r * 1.25, r, 10)
    return finish(bm, name, ["bark"])


def molehill(name: str, seed: int):
    rng = random.Random(seed)
    bm = bmesh.new()
    blob(bm, Vector((0, 0, -0.05)), Vector((0.24, 0.22, 0.16)), rng, subdiv=2, rough=0.25)
    return finish(bm, name, ["soil"])


def rock(name: str, seed: int):
    rng = random.Random(seed)
    bm = bmesh.new()
    blob(bm, Vector((0, 0, 0.05)), Vector((0.5, 0.38, 0.28)), rng, subdiv=2, rough=0.45)
    return finish(bm, name, ["stone"])


# ---- map props (#307, docs/design/props.md 8) -------------------------------------------------------------------
# One mesh per dressing.json asset of class "bulky" with a "prop" (variants _0, _1, ...). Each stands centred on its
# footprint, long side along x, front (a shed's door, the open side of a shelter) toward +y: the game turns it to fit its
# cells (ContentionProps::Fit). Sizes follow the asset's height_m and footprint_m. Fictional, unbadged shapes only.

class Parts:
    """A bmesh plus named material slots: box(), drum() and wedge() add faces to the slot given by name."""

    def __init__(self, name: str):
        self.name = name
        self.bm = bmesh.new()
        self.slots: list[str] = []

    def slot(self, mat: str) -> int:
        if mat not in self.slots:
            self.slots.append(mat)
        return self.slots.index(mat)

    def _tag(self, faces, mat: str, smooth=False):
        i = self.slot(mat)
        for f in faces:
            f.material_index = i
            f.smooth = smooth

    def box(self, mat: str, centre, size, rot_z=0.0, rot_y=0.0):
        before = set(self.bm.faces)
        m = Matrix.LocRotScale(Vector(centre), Matrix.Rotation(rot_z, 3, "Z") @ Matrix.Rotation(rot_y, 3, "Y"),
                               Vector(size))
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        self._tag(set(self.bm.faces) - before, mat)

    def drum(self, mat: str, centre, radius: float, length: float, axis="Y", sides=14, cap_mat=None):
        """A closed cylinder (wheel, bale, log) along axis x, y or z."""
        c = Vector(centre)
        d = Vector({"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[axis]) * (length / 2)
        rot = d.normalized().to_track_quat("Z", "Y").to_matrix()
        ring_a, ring_b = [], []
        for i in range(sides):
            ang = 2 * math.pi * i / sides
            r = rot @ Vector((math.cos(ang), math.sin(ang), 0)) * radius
            ring_a.append(self.bm.verts.new(c - d + r))
            ring_b.append(self.bm.verts.new(c + d + r))
        side = [self.bm.faces.new((ring_a[i], ring_a[(i + 1) % sides], ring_b[(i + 1) % sides], ring_b[i]))
                for i in range(sides)]
        self._tag(side, mat, smooth=True)
        caps = [self.bm.faces.new(list(reversed(ring_a))), self.bm.faces.new(ring_b)]
        self._tag(caps, cap_mat or mat)

    def wedge(self, mat: str, x0, x1, y0, y1, z0, z1_front, z1_back):
        """A box whose top slopes from z1_front (at y1, the +y side) to z1_back (at y0): a pent-roof shed's walls."""
        v = [self.bm.verts.new(p) for p in (
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1_back), (x1, y0, z1_back), (x1, y1, z1_front), (x0, y1, z1_front))]
        faces = [self.bm.faces.new((v[0], v[3], v[2], v[1])), self.bm.faces.new((v[4], v[5], v[6], v[7])),
                 self.bm.faces.new((v[0], v[1], v[5], v[4])), self.bm.faces.new((v[2], v[3], v[7], v[6])),
                 self.bm.faces.new((v[1], v[2], v[6], v[5])), self.bm.faces.new((v[3], v[0], v[4], v[7]))]
        self._tag(faces, mat)

    def done(self):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        return finish(self.bm, self.name, self.slots)


def car(name: str, paint: str, burnt=False):
    """Small saloon, ~4.2 x 1.75 x 1.45 m, nose toward +x. Burnt: rust and char, no glass, sitting on its rims."""
    p = Parts(name)
    body = "rust" if burnt else paint
    cabin = "char" if burnt else "glass"
    sink = 0.14 if burnt else 0.0
    # Lower body: a long box with a lower nose and boot, bumpers.
    p.box(body, (0.0, 0, 0.58 - sink), (3.4, 1.74, 0.56))
    p.box(body, (1.85, 0, 0.52 - sink), (0.5, 1.7, 0.44))   # bonnet front
    p.box(body, (-1.85, 0, 0.56 - sink), (0.5, 1.7, 0.5))   # boot end
    p.box("rubber", (2.12, 0, 0.42 - sink), (0.08, 1.72, 0.16))
    p.box("rubber", (-2.12, 0, 0.42 - sink), (0.08, 1.72, 0.16))
    # Cabin: glass sides under a roof panel, raked screens (a narrower box between two tilted ones).
    p.box(cabin, (-0.25, 0, 1.08 - sink), (1.6, 1.5, 0.48))
    p.box(cabin, (0.72, 0, 1.0 - sink), (0.55, 1.48, 0.34), rot_y=0.55)
    p.box(cabin, (-1.2, 0, 1.0 - sink), (0.45, 1.48, 0.34), rot_y=-0.6)
    p.box("char" if burnt else body, (-0.25, 0, 1.36 - sink), (1.75, 1.42, 0.07))
    for x in (1.3, -1.3):
        for y in (0.78, -0.78):
            if burnt:
                p.drum("rust", (x, y, 0.22), 0.2, 0.16)
            else:
                p.drum("rubber", (x, y, 0.31), 0.31, 0.2, cap_mat="tin")
    return p.done()


def tractor(name: str):
    """Old small tractor, ~3.5 x 1.9 x 2.45 m: big rear wheels, bonnet toward +x, open cab frame with a roof."""
    p = Parts(name)
    p.box("paint_tractor", (0.75, 0, 1.05), (1.7, 0.75, 0.7))        # bonnet
    p.box("rubber", (0.0, 0, 0.75), (1.4, 0.6, 0.5))                 # engine and gearbox, dark
    p.box("tin", (1.62, 0, 1.05), (0.06, 0.65, 0.55))                # grille
    for y in (0.78, -0.78):
        p.drum("rubber", (-0.7, y, 0.72), 0.72, 0.42, sides=18, cap_mat="paint_tractor")
        p.drum("rubber", (1.15, y * 0.8, 0.4), 0.4, 0.24, cap_mat="paint_tractor")
        p.box("paint_tractor", (-0.7, y, 1.48), (1.3, 0.48, 0.05))   # mudguard over the rear wheel
    p.box("rubber", (-0.65, 0, 1.1), (1.0, 1.0, 0.1))                # cab floor
    p.box("rubber", (-0.65, 0, 1.4), (0.45, 0.5, 0.5))               # seat
    for x in (-1.12, -0.18):
        for y in (0.55, -0.55):
            p.box("paint_tractor", (x, y, 1.75), (0.06, 0.06, 1.3))  # cab posts
    p.box("paint_tractor", (-0.65, 0, 2.42), (1.15, 1.3, 0.06))      # roof
    p.drum("rust", (1.1, 0.25, 1.8), 0.05, 0.9, axis="Z", sides=6)   # exhaust
    return p.done()


def trailer(name: str):
    """Two-axle farm trailer, ~5.0 x 2.1 x 1.4 m: a planked bed with low sides, drawbar toward +x."""
    p = Parts(name)
    p.box("rust", (-0.5, 0, 0.78), (4.0, 2.0, 0.12))                  # bed
    for y in (0.97, -0.97):
        p.box("paint_green", (-0.5, y, 1.08), (4.0, 0.06, 0.5))       # sides
    for x in (1.47, -2.47):
        p.box("paint_green", (x, 0, 1.08), (0.06, 2.0, 0.5))          # ends
    for x in (0.2, -1.2):
        for y in (0.75, -0.75):
            p.drum("rubber", (x, y, 0.4), 0.4, 0.24, cap_mat="rust")
    p.box("rust", (1.95, 0, 0.62), (1.0, 0.08, 0.08), rot_y=0.12)     # drawbar
    return p.done()


def garden_shed(name: str):
    """Board shed, ~2.0 x 2.0 x 2.3 m, tin pent roof falling to the back, door on the +y side."""
    p = Parts(name)
    p.wedge("boards", -0.92, 0.92, -0.92, 0.92, 0.0, 2.2, 1.95)
    before = set(p.bm.verts)
    p.box("rust", (0, 0.0, 2.1), (2.1, 2.15, 0.04))                   # rusty tin roof
    for v in set(p.bm.verts) - before:
        v.co.z += (v.co.y / 0.92) * 0.125  # follows the walls' 2.2 -> 1.95 m fall from +y to -y
    p.box("paint_green", (0.1, 0.935, 0.92), (0.8, 0.04, 1.8))        # door
    p.box("concrete", (0, 1.15, 0.04), (1.0, 0.4, 0.08))              # step
    for x in (-0.92, 0.92):
        for y, top in ((-0.92, 1.95), (0.92, 2.2)):
            p.box("fence_wood", (x, y, top / 2), (0.08, 0.08, top))   # corner battens, paler than the boards
    p.box("glass", (0.945, 0.1, 1.45), (0.03, 0.55, 0.4))             # small side window
    p.box("fence_wood", (0.928, 0.1, 1.45), (0.02, 0.65, 0.5))        # its frame, behind the glass
    return p.done()


def bus_shelter(name: str):
    """Concrete bus shelter, ~3.0 x 1.5 x 2.5 m: back and side walls, a flat roof, a bench; open toward +y."""
    p = Parts(name)
    p.box("concrete", (0, -0.68, 1.15), (3.0, 0.14, 2.3))
    for x in (1.43, -1.43):
        p.box("concrete", (x, -0.1, 1.15), (0.14, 1.3, 2.3))
    p.box("concrete", (0, -0.05, 2.38), (3.2, 1.6, 0.16))
    p.box("boards", (0, -0.4, 0.45), (2.4, 0.4, 0.06))
    p.box("concrete", (0, -0.1, 0.03), (3.0, 1.5, 0.06))
    return p.done()


def woodpile(name: str, seed: int):
    """Stacked split firewood, ~3.0 x 1.0 x 1.4 m, under a tin sheet."""
    rng = random.Random(seed)
    p = Parts(name)
    r = 0.075
    rows = 9
    for row in range(rows):
        z = r + row * r * 1.7
        x = -1.45 + rng.uniform(0, r)
        while x < 1.45:
            for y in (-0.25, 0.25):
                p.drum("firewood", (x, y + rng.uniform(-0.04, 0.04), z), r * rng.uniform(0.8, 1.1),
                       0.48 + rng.uniform(-0.04, 0.04), axis="Y", sides=5)
            x += r * 2.05
    p.box("tin", (0, 0, rows * r * 1.7 + 0.1), (3.2, 1.25, 0.03), rot_y=0.03)
    return p.done()


def manure_heap(name: str, seed: int):
    """Manure heap, ~3.4 x 2.4 x 1.2 m, on a 4 x 3 m concrete pad."""
    rng = random.Random(seed)
    p = Parts(name)
    p.box("concrete", (0, 0, 0.06), (4.0, 3.0, 0.12))
    verts = blob(p.bm, Vector((0, 0, 0.1)), Vector((1.7, 1.2, 1.1)), rng, subdiv=3, rough=0.2,
                 mat_index=p.slot("manure"))
    for v in verts:
        v.co.z = max(v.co.z, 0.1)
    return p.done()


def hay_bales(name: str):
    """Round bales in pale plastic wrap (dressing.json hay_bales), 1.3 m across: three on the ground, two on top, along
    x (~3.9 x 1.2 x 2.4 m)."""
    p = Parts(name)
    d = 1.3
    for x in (-d, 0.0, d):
        p.drum("bale_wrap", (x, 0, d / 2), d / 2, 1.2, sides=18)
    for x in (-d / 2, d / 2):
        p.drum("bale_wrap", (x, 0.05, d / 2 + d * 0.866), d / 2, 1.2, sides=18)
    return p.done()


def fence_garden(name: str):
    """One 2 m garden fence panel along x: posts at both ends, two rails, pickets 1.1 m tall. Stretched per run."""
    p = Parts(name)
    for x in (-0.97, 0.97):
        p.box("fence_wood", (x, 0, 0.62), (0.08, 0.08, 1.24))
    for z in (0.3, 0.9):
        p.box("fence_wood", (0, -0.05, z), (2.0, 0.025, 0.07))
    x = -0.86
    while x < 0.9:
        p.box("fence_wood", (x, 0.0, 0.6), (0.08, 0.02, 1.1))
        x += 0.143
    return p.done()


# ---- Poly Haven props -------------------------------------------------------------------------------------------

def polyhaven(cc0: pathlib.Path, model: str, name: str, prefix: str | None = None):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(cc0 / "polyhaven" / "models" / model / f"{model}.gltf"))
    new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    if prefix:
        new = [o for o in new if o.name.startswith(prefix)]
    for o in bpy.data.objects:
        if o not in before and o not in new:
            o.select_set(False)
    ob = join(new, name)
    # Re-centre on its footprint, base at z = 0.
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    vs = [v.co for v in ob.data.vertices]
    cx = (min(v.x for v in vs) + max(v.x for v in vs)) / 2
    cy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2
    z0 = min(v.z for v in vs)
    ob.data.transform(Matrix.Translation((-cx, -cy, -z0)))
    for o in [o for o in bpy.data.objects if o not in before and o is not ob]:
        bpy.data.objects.remove(o)
    return ob


# ---- export -----------------------------------------------------------------------------------------------------

def export(ob, out: pathlib.Path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    ob.location = (0, 0, 0)
    bpy.ops.export_scene.fbx(filepath=str(out / f"{ob.name}.fbx"), use_selection=True, apply_unit_scale=True,
                             bake_space_transform=True, mesh_smooth_type="FACE", path_mode="COPY",
                             embed_textures=True, add_leaf_bones=False)
    print(f"[dressing] {ob.name}: {len(ob.data.polygons)} faces, height {ob.dimensions.z:.2f} m", flush=True)
    bpy.data.objects.remove(ob)


def export_hedges(out):
    for i in range(4):
        export(hedge(f"hedge_{i}", 2100 + i), out)
    for i in (4, 5):
        export(hedge(f"hedge_{i}", 2100 + i, "hedge_dry"), out)
    export(hedge("hedge_6", 2106, "hedge_holly"), out)


def export_gravestones(out):
    for i in range(3):
        export(gravestone(f"gravestone_{i}", 2200 + i, i), out)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--cc0", default="D:/Contention/tools/cc0")
    ap.add_argument("--only", choices=["hedge", "gravestone"], help="export just this family (a re-run of one family, #665)")
    a = ap.parse_args(argv)
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cc0 = pathlib.Path(a.cc0)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    if a.only == "hedge":
        export_hedges(out)
        print("[dressing] hedges done", flush=True)
        return
    if a.only == "gravestone":
        export_gravestones(out)
        print("[dressing] gravestones done", flush=True)
        return

    for i in range(3):
        export(deciduous(f"tree_birch_{i}", 1100 + i, 12.0 + i, "bark_birch"), out)
    for i in range(2):
        export(deciduous(f"tree_oak_{i}", 1200 + i, 13.0 + i, "bark", dry_leaves=40), out)
        export(deciduous(f"tree_hornbeam_{i}", 1300 + i, 10.0 + i), out)
        export(deciduous(f"tree_lime_{i}", 1400 + i, 13.0 + i), out)
        export(deciduous(f"tree_fruit_{i}", 1500 + i, 5.0 + i), out)
    export(deciduous("tree_willow_0", 1600, 8.0), out)
    export(deciduous("tree_alder_0", 1700, 10.0), out)
    for i in range(3):
        export(pine(f"tree_pine_{i}", 1800 + i, 18.0 + 2 * i), out)
        export(shrub(f"shrub_{i}", 2000 + i), out)
    for i in range(2):
        export(snag(f"snag_{i}", 1900 + i, 7.0 + 2 * i), out)
    export_hedges(out)
    export_gravestones(out)
    for i in range(3):
        export(grass_tuft(f"grass_{i}", 2300 + i, 30, (0.15, 0.45), 0.2), out)
    for i in range(2):
        export(weeds(f"weeds_{i}", 2400 + i), out)
        export(bracken(f"bracken_{i}", 2500 + i), out)
        export(reeds(f"reeds_{i}", 2600 + i), out)
        export(log(f"log_{i}", 2700 + i), out)
        export(stump(f"stump_{i}", 2800 + i), out)
        export(rock(f"rock_{i}", 3000 + i), out)
    export(grass_tuft("tussock_0", 2350, 40, (0.25, 0.5), 0.18), out)
    export(molehill("molehill_0", 2900), out)

    export(polyhaven(cc0, "modular_electricity_poles", "pole_0", "preset_03_"), out)
    export(polyhaven(cc0, "street_lamp_01", "lamp_0"), out)
    export(polyhaven(cc0, "Barrel_01", "barrel_0"), out)
    export(polyhaven(cc0, "old_tyre", "tyre_0"), out)
    export(polyhaven(cc0, "metal_trash_can", "bin_0"), out)
    export(polyhaven(cc0, "utility_box_01", "utility_box_0"), out)

    export(car("prop_car_parked_0", "paint_red"), out)
    export(car("prop_car_parked_1", "paint_blue"), out)
    export(polyhaven(cc0, "covered_car", "prop_car_parked_2"), out)
    export(car("prop_car_burnt_0", "rust", burnt=True), out)
    export(tractor("prop_tractor_0"), out)
    export(trailer("prop_trailer_0"), out)
    export(garden_shed("prop_garden_shed_0"), out)
    export(bus_shelter("prop_bus_shelter_0"), out)
    for i in range(2):
        export(woodpile(f"prop_woodpile_{i}", 3100 + i), out)
    export(manure_heap("prop_manure_heap_0", 3200), out)
    export(hay_bales("prop_hay_bales_0"), out)
    export(fence_garden("prop_fence_garden_0"), out)
    print("[dressing] done", flush=True)


if __name__ == "__main__":
    main()
