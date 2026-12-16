"""Build two independent mesh candidates and inspect the FBXs after a clean reimport."""
import json
from math import cos, radians, sin
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from combat_export import array_mesh
from court_fbx import save_json, write_fbx
from game_camera import config, framing
from wreck_shape import LEVELS, META, NAME, SOURCE, VIEWS, cluster, compare, report, verify


def load(path, record):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if bpy.ops.wm.fbx_import(filepath=str(path), import_colors='LINEAR', use_anim=False) != {'FINISHED'}:
        raise ValueError(path)
    obj, = bpy.context.scene.objects
    mesh = obj.data
    if (obj.name != record['name'] or not np.allclose(obj.matrix_world, np.eye(4), atol=1e-5)
            or mesh.materials.keys() != record['slots'] or mesh.uv_layers.keys() != ['Surface']
            or len(mesh.polygons) != record['triangles'] or len(mesh.loops) != 3*len(mesh.polygons)):
        raise ValueError('Wrong import transform, topology or attributes')
    xyz, tri, paint = arrays(mesh)
    if not np.allclose([xyz.min(0), xyz.max(0)], record['bounds'], atol=2e-5):
        raise ValueError('Bounds changed on import')
    uv = np.empty(len(mesh.loops)*2, 'f')
    mesh.uv_layers['Surface'].data.foreach_get('uv', uv)
    if not np.isfinite(uv).all() or np.ptp(uv) < 1. or paint.min() < 0 or np.ptp(paint) < .045:
        raise ValueError('Missing UV or paint variation')
    return obj, (xyz, tri, paint)


def arrays(mesh):
    xyz = np.empty((len(mesh.vertices), 3), 'f')
    mesh.vertices.foreach_get('co', xyz.ravel())
    tri = np.empty((len(mesh.polygons), 3), 'i')
    mesh.loops.foreach_get('vertex_index', tri.ravel())
    attr = mesh.color_attributes['Paint']
    colour = np.empty((len(attr.data), 4), 'f')
    attr.data.foreach_get('color', colour.ravel())
    if attr.domain == 'CORNER':
        flat = tri.ravel()
        denom = np.bincount(flat, minlength=len(xyz))
        if not denom.all():
            raise ValueError('Unused vertex')
        colour = np.stack([np.bincount(flat, v)/denom for v in colour.T], 1)
    if (colour.shape != (len(xyz), 4) or not np.isfinite(colour).all()
            or not np.isfinite(xyz).all() or not np.allclose(colour[:, 3], 1.)):
        raise ValueError('Wrong vertex channels')
    return xyz, tri, colour[:, :3].astype('f')


def depth(tree, bounds, height, angle):
    """Cast one pixel-centre ray per pixel, skipping back faces on thin panels."""
    bands, _, fov = config()
    back, lens, _ = framing(height, bands, fov)
    focal = lens*1920/36
    a = radians(angle)
    camera = Vector((sin(a)*back, -cos(a)*back, height))
    front = -camera.normalized()
    right = Vector((cos(a), sin(a), 0))
    up = right.cross(front)
    corners = np.array([[x, y, z] for x in bounds[:, 0] for y in bounds[:, 1] for z in bounds[:, 2]])
    relative = corners-np.array(camera)
    projected = (relative@np.array([right, up]).T)*(focal/(relative@np.array(front)))[:, None]
    x, y = np.floor(projected.min(0)).astype(int)-1
    xmax, ymax = np.ceil(projected.max(0)).astype(int)+1
    rows = np.zeros((ymax-y, xmax-x), 'f')
    forward = front*focal
    cols = [right*(i+.5) for i in range(x, xmax)]
    for j in range(y, ymax):
        base = forward+up*(j+.5)
        for i, offset in enumerate(cols):
            ray = (base+offset).normalized()
            point = camera
            for _ in range(24):
                hit, normal, _, dist = tree.ray_cast(point, ray)
                if dist is None:
                    break
                if normal.dot(ray) <= 0:
                    rows[j-y, i] = (hit-camera).length
                    break
                point = hit+ray*.0001
    return rows


def build(src, dest):
    original = json.loads((src/(NAME+'.json')).read_bytes())
    obj, source = load(verify(src, original), original)
    tree = BVHTree.FromObject(obj, bpy.context.evaluated_depsgraph_get())
    bounds = np.array(original['bounds'])
    dest.mkdir(parents=True, exist_ok=False)
    levels = []
    for height, (step, target) in LEVELS.items():
        reduced = array_mesh(NAME+f'_view{height}', [cluster(*source, step)], 'BurntSteel')
        rec = write_fbx(reduced, dest, unit=original['unit'], state=original['state'],
                        attach_m=original['attach_m'])
        if rec['triangles'] > target or np.max(np.abs(bounds-rec['bounds'])) > step*.5:
            raise ValueError('Check simplification or extents')
        obj, _ = load(dest/(rec['name']+'.fbx'), rec)
        new = BVHTree.FromObject(obj, bpy.context.evaluated_depsgraph_get())
        views = {yaw: compare(depth(tree, bounds, height, yaw), depth(new, bounds, height, yaw))
                 for yaw in VIEWS}
        print(height, rec['triangles'], min(v['iou'] for v in views.values()),
              max(v['depth_p95_m'] for v in views.values()), flush=True)
        levels.append(dict(asset=rec, cell_m=step, **report(height, views)))
    save_json(dest/'wreck_lod.json', dict(source=NAME, source_sha256=SOURCE, sidecar_sha256=META,
                                          source_triangles=original['triangles'], width_px=1920, levels=levels))


if __name__ == '__main__':
    a, b = sys.argv[sys.argv.index('--')+1:]
    build(Path(a).resolve(), Path(b).resolve())
