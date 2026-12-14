"""Pose the project's ADC figures as a team surveying the street. Preserve a rigged source."""
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

SOURCE = Path(r"D:\Contention\work\assets-r15-soldiers-b")
FIGURES = ("SM_CourtLeader", "SM_CourtScout")


def update():
    bpy.context.view_layer.update()


def rotate(bone, matrix):
    bone.matrix = Matrix.Translation(bone.head) @ matrix.to_4x4() @ bone.matrix.to_3x3().to_4x4()
    update()


def aim(bone, target):
    rotate(bone,(bone.tail-bone.head).rotation_difference(Vector(target)-bone.head).to_matrix())


def bend(bones, names, goal, pole):
    a,b,c = [bones[n] for n in names]
    target = Vector(goal)
    d = target-a.head
    u = d.normalized()
    pole = Vector(pole)-a.head
    v = (pole-u*u.dot(pole)).normalized()
    l1,l2 = (b.head-a.head).length,(c.head-b.head).length
    dist = min(l1+l2-.001,d.length)
    f = (l1*l1-l2*l2+dist*dist)/(2*dist)
    aim(a,a.head+u*f+v*math.sqrt(max(0,l1*l1-f*f)))
    aim(b,target)


def pose(b,leader):
    pelvis = b["pelvis"]
    pelvis.matrix = Matrix.Translation((0,0,-.034 if leader else -.025)) @ pelvis.matrix
    update()
    for side,s in (("l",1),("r",-1)):
        foot = b["foot_"+side]
        rest = foot.matrix.to_3x3()
        bend(b,[n+"_"+side for n in ("thigh","calf","foot")],
             (s*.205,-.04-s*(.107 if leader else -.213),.081),(s*.255,-.62,.49))
        foot.matrix = Matrix.Translation(foot.head) @ Matrix.Rotation(s*.195,4,"Z") @ rest.to_4x4()
        update()
    rotate(b["spine_02"],Matrix.Rotation(.035 if leader else .107,3,"X"))
    rotate(b["head"],Matrix.Rotation(.28 if leader else -.27,3,"Z") @ Matrix.Rotation(-.28,3,"X"))
    for side,s in (("l",1),("r",-1)):
        up = leader and s==1
        touch = s==-1 and not leader
        eye = b["head"].head
        goal = (eye+Vector((.29,-.512,.049)) if up else eye+Vector((-.148,-.013,-.091))
                if touch else (s*.34,-.166,eye.z-.701))
        bend(b,[n+"_"+side for n in ("upperarm","lowerarm","hand")],goal,(s*.44,-.06,1.19))
        hand = b["hand_"+side]
        mid = b["middle_01_"+side]
        direction = Vector((.31,-.86,.48) if up else (.12,-.29,.96) if touch else (-s*.22,-.14,-.96))
        rotate(hand,(mid.head-hand.head).rotation_difference(direction).to_matrix())
        for finger in ("index","middle","ring","pinky"):
            for j in (1,2,3):
                bone = b[f"{finger}_0{j}_{side}"]
                if finger=="index" and up:
                    continue
                axis = (bone.tail-bone.head).cross(b["thumb_02_"+side].head-bone.head)
                if axis.length>.00001:
                    rotate(bone,Matrix.Rotation(.49 if up else .22,3,axis.normalized()))


def save(out, leader):
    name = FIGURES[0 if leader else 1]
    tag = "adc_2" if leader else "adc_0"
    source = SOURCE / "work" / tag
    specs = json.loads(source.with_suffix(".json").read_text())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(source.with_suffix(".blend")),link=False) as (_,dst):
        dst.objects = ["Rig_"+tag, "soldier_"+tag+"_lod0"]
    rig, body = dst.objects
    for obj in dst.objects:
        bpy.context.collection.objects.link(obj)
    for img in bpy.data.images:
        path = SOURCE / "textures" / Path(img.filepath).name
        if path.is_file():
            img.filepath = str(path)
            img.reload()
        elif img.users:
            raise FileNotFoundError(img.filepath)
    update()
    pose(rig.pose.bones, leader)
    update()
    dg = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(body.evaluated_get(dg),depsgraph=dg)
    mesh.transform(body.matrix_world)
    z = min(v.co.z for v in mesh.vertices)
    mesh.transform(Matrix.Translation((0,0,-z)))
    rig.location.z -= z
    body.data.materials[1].name = mesh.materials[1].name = "Face"+tag
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(name+".blend")))
    fixed = bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(fixed)
    bpy.ops.object.select_all(action="DESELECT")
    fixed.select_set(True)
    bpy.context.view_layer.objects.active = fixed
    update()
    assert 1.7 < fixed.dimensions.z < 2.32
    bpy.ops.export_scene.fbx(filepath=str(out/(name+".fbx")),use_selection=True, mesh_smooth_type="FACE",
                             axis_forward="-Y",axis_up="Z",apply_scale_options="FBX_SCALE_NONE",
                             path_mode="STRIP",bake_anim=False)
    info = dict(name=name, size=list(fixed.dimensions), pivot_m=[0,0,0], units="metres", front="-Y",
                triangles=len(mesh.loop_triangles), slots=[m.name for m in mesh.materials], source=tag,
                textures=specs["materials"], pose="indicating" if leader else "observing")
    (out/(name+".json")).write_text(json.dumps(info,indent=2))
    print(name,info)


if __name__=="__main__":
    folder = Path(__file__).resolve().parents[3] / "Saved/Court/Proof"
    for leader in (True,False):
        save(folder,leader)
