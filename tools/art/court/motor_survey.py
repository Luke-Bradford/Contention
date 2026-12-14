"""Probe the existing vehicle body for true window positions and UV continuity."""
from pathlib import Path
from collections import Counter
import sys
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from motor_project import FBX


def rows(i):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(FBX/f"adc_ltv_intact_hull_lod{i}.fbx"))
    ob,=bpy.context.scene.objects
    me=ob.data
    print(i,ob.name,tuple(ob.dimensions),tuple(ob.scale),tuple(ob.rotation_euler),len(me.polygons),
          [m.name for m in me.materials],list(me.uv_layers.keys()),list(me.color_attributes.keys()))
    print(Counter(round(x.uv[0],4) for x in me.uv_layers[2].data))
    points=[]
    for f in me.polygons:
        pts=[tuple(round(v,4) for v in ob.matrix_world@me.vertices[j].co) for j in f.vertices]
        if min(p[2] for p in pts)>1.66 and max(p[2] for p in pts)<2.185 and (
              max(p[0] for p in pts)-min(p[0] for p in pts)>.53 or
              max(p[1] for p in pts)-min(p[1] for p in pts)>.52):
            points.append(pts)
    if i==0:
        print(*points,sep="\n")
    print(len(points),"candidates")


for n in range(3):
    rows(n)
