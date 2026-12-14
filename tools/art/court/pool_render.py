"""Shared Blender road scene for the vehicle proofs."""
import sys
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from depot_parts import scene,aim


def environment(test):
    sc=scene(1024 if test else 1440,600 if test else 864,4 if test else 7,True)
    sc.render.image_settings.compression=15
    sc.view_settings.exposure=-.11
    for ob in sc.objects:
        if ob.type=='LIGHT' and ob.data.type=='AREA':ob.hide_render=True
    ground=bpy.data.objects['Verge']
    ground.scale=(3.2,2.75,1)
    for c in ground.data.uv_layers.active.data:
        c.uv.x*=2
        c.uv.y*=3.6
    return sc


if __name__=='__main__':
    from yard_data import NEW,models
    from yard_render import render
    from yard_check import restore_base
    for row in models():
        key=row['id']
        if '--only' in sys.argv and not set((key,row['team'],row['family'],row['role'])).intersection(sys.argv):continue
        if key in NEW:render(row)
        elif '--test' not in sys.argv:restore_base(key)
