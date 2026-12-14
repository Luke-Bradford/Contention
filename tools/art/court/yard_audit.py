"""Check animated game silhouettes against fixed scene dressing, in Blender."""
import bpy,sys
from mathutils import Matrix
from mathutils.bvhtree import BVHTree
from math import radians
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pool_data import OUT

def tree(o,deps):
    obj=o.evaluated_get(deps)
    return BVHTree.FromPolygons([obj.matrix_world@v.co for v in obj.data.vertices],[p.vertices[:] for p in obj.data.polygons])


if __name__=='__main__':
    for team in ('adc','edp'):
        bpy.ops.wm.open_mainfile(filepath=str(OUT/(team+'_mbt.blend')),load_ui=False)
        sc=bpy.context.scene
        pivot=sc.objects['turret_pivot']
        fixed=[o for o in sc.objects if o.name.startswith(('Optional','Coachwork'))]
        deps=bpy.context.evaluated_depsgraph_get()
        fixed={o.name:tree(o,deps) for o in fixed}
        overlaps={k:0 for k in fixed}
        for angle in range(0,360,5):
            pivot.rotation_mode='XYZ'
            pivot.rotation_euler.z=radians(angle)
            bpy.context.view_layer.update()
            meshes=[tree(o,deps) for o in pivot.children_recursive if o.type=='MESH']
            for k,b in fixed.items():overlaps[k]+=int(any(a.overlap(b) for a in meshes))
        print(team,overlaps,flush=True)
