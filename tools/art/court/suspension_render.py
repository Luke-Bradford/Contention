"""Separate the wheel vertices marked in the game FBXs and animate the sprung body only."""
from pathlib import Path
import sys
import json
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from field_studio import start, surface, light, aim, block, normal, texture, still, OUT, ARMY, CC0
from suspension import crossing, RIDES

MODELS = Path("D:/Contention/work/634/army")


def paint(team):
    mat, tree, bsdf = surface("Fleet "+team, rough=.64)
    mix = tree.nodes.new('ShaderNodeMixRGB')
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1.
    colour = tree.nodes.new('ShaderNodeVertexColor')
    colour.layer_name = 'Color'
    tree.links.new(texture(tree, ARMY/team/"basecolor.png").outputs[0], mix.inputs[1])
    tree.links.new(colour.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], bsdf.inputs["Base Color"])
    normal(tree, bsdf, ARMY/team/"normal.png", .66)
    return mat


def parts(team):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.wm.fbx_import(filepath=str(MODELS/f"{team}_ltv_intact_hull_lod0.fbx"))
    src, = bpy.context.selected_objects
    me = src.data
    xyz = np.array([v.co[:] for v in me.vertices])
    idx = np.array([v.vertex_index for v in me.loops])
    uv, pivots, spin = [np.array([v.uv[:] for v in layer.data]) for layer in me.uv_layers]
    normals = np.array([n.vector[:] for n in me.corner_normals])
    colors = me.color_attributes['Color']
    rgba = np.array([c.color[:] for c in colors.data])
    if colors.domain == 'POINT':
        rgba = rgba[idx]
    moving = spin[:,0] > .01
    labels = np.where(moving, np.sign(pivots[:,0]), 0)
    if np.any(np.ptp(labels.reshape(-1,3), axis=1)) or set(labels) != {-1,0,1}:
        raise ValueError("Wheel triangles must be separate from the chassis")
    axles = np.unique(pivots[moving], axis=0)
    if axles.shape != (2,2) or np.ptp(axles[:,1]) > .0001:
        raise ValueError("Expected two axle locations")
    material = paint(team)
    wheels = []
    for side, name in ((0, "Cab"), (1, "Front"), (-1, "Rear")):
        keep = labels == side
        used, mapped = np.unique(idx[keep], return_inverse=True)
        x, z = axles.mean(0) if not side else axles[int(side>0)]
        pivot = np.array([x, 0., z])
        mesh = bpy.data.meshes.new(name)
        local = xyz[used]-pivot
        if side:
            # The parked tyre has a flattened patch moulded into its bottom. Redistribute
            # that compression around the rolling circumference so it cannot rotate uphill.
            radius = float(-local[:,2].min())
            length = np.hypot(local[:,0],local[:,2])
            factor = np.minimum(1., radius/np.maximum(.01,length))
            local[:,[0,2]] *= factor[:,None]
        mesh.from_pydata(local.tolist(), [], mapped.reshape(-1,3).tolist())
        layer = mesh.uv_layers.new(name="Print")
        layer.data.foreach_set('uv', uv[keep].astype('f').ravel())
        attr = mesh.color_attributes.new(name="Color", domain='CORNER', type='FLOAT_COLOR')
        attr.data.foreach_set('color', rgba[keep].astype('f').ravel())
        mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), dtype=bool))
        mesh.update()
        mesh.normals_split_custom_set(normals[keep].tolist())
        mesh.materials.append(material)
        ob = bpy.data.objects.new(team+" "+name, mesh)
        bpy.context.collection.objects.link(ob)
        ob.location = pivot
        if side:
            ob.location.z = radius
            wheels.append((ob, x, radius))
        else:
            body = ob
    bpy.data.objects.remove(src, do_unlink=True)
    return body, wheels, float(np.ptp(axles[:,0]))


def stage():
    asphalt, tree, bsdf = surface("Road")
    path = CC0/"ambientcg/Asphalt031"
    tree.links.new(texture(tree,next(path.glob("*_Color.jpg"))).outputs[0],bsdf.inputs[0])
    normal(tree, bsdf, next(path.glob("*_NormalGL.jpg")), .6)
    bpy.ops.mesh.primitive_plane_add(size=60)
    road = bpy.context.object
    road.data.materials.append(asphalt)
    for corner in road.data.uv_layers[0].data:
        corner.uv *= 15
    line = surface("Chalk", (.41,.36,.27))[0]
    wall = surface("Precast", (.26,.25,.23))[0]
    foot = surface("Kerb", (.12,.12,.115))[0]
    for x in range(-12,25,2):
        block((x,-2,.0001),(1.03,.09,.0002),line)
        block((x,3.8,.1),(1.986,.34,.2),foot)
        block((x,4,2.75),(1.985,.16,5.5),wall)
        block((x,3.91,.69),(1.98,.02,.14),foot)
    light((4,-5,8),(4,0,1),6,1450)


def run(team, test):
    scene = start(1024,576,3)
    stage()
    body, wheels, wheelbase = parts(team)
    camera = aim((3.8,-14,2.5),(0,0,1.34),67)
    mid = body.location.x
    samples = list(crossing(RIDES[team],wheelbase))
    folder = OUT/team
    folder.mkdir(exist_ok=True)
    contact=[]
    for frame,(d,speed,pitch) in enumerate(samples,1):
        body.location.x = d+mid
        body.rotation_euler.y = -pitch
        camera.location.x = d+3.8
        for ob,x,r in wheels:
            ob.location.x = d+x
            ob.rotation_euler.y = d/r
        for item in [body, camera, *(w[0] for w in wheels)]:
            item.keyframe_insert(data_path="location",frame=frame)
            item.keyframe_insert(data_path="rotation_euler",frame=frame)
    scene.frame_end = len(samples)
    for ob,x,r in wheels:
        points=np.array([v.co[:] for v in ob.data.vertices])
        gaps=[]
        for frame,(d,_,_) in enumerate(samples,1):
            scene.frame_set(frame)
            mat=np.array(ob.matrix_world)
            if abs(mat[0,3]-d-x)>.0001 or abs(ob.rotation_euler.y*r-d)>.0001:
                raise ValueError("Wheel did not follow its axle")
            heights=points@mat[2,:3]+mat[2,3]
            gaps.extend(heights[points[:,1]*s>0].min() for s in (-1,1))
        if max(np.abs(gaps))>.005:
            raise ValueError(("Check contact",min(gaps),max(gaps)))
        contact.append([float(min(gaps)),float(max(gaps))])
    scene.frame_set(105)
    if test:
        still(team+"-proof")
        return
    scene.frame_set(1)
    scene.render.filepath = str(folder/"Frame")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(team+"-ride.blend")), relative_remap=False)
    (folder/"motion.json").write_text(json.dumps(dict(base=wheelbase, radii=[r for _,_,r in wheels], contact=contact, frames=samples)))
    bpy.ops.render.render(animation=True)


if __name__=="__main__":
    for team in RIDES:
        run(team, "--test" in sys.argv)
