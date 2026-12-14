"""Round-trip the staged cast and both vehicle chassis through GLB."""
from pathlib import Path
import sys
import json
import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from column_cast import imported,bearing,place,start,OUT,view
from column_fleet import build,R,aim
from column_drive import set_up
from patrol_pose import vectors


def save(key,objects):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.export_scene.gltf(filepath=str(OUT/(key+'.glb')),export_format='GLB',use_selection=True,
                              export_animations=False,export_tangents=key.endswith("-section"))
    return sum(len(ob.data.loop_triangles) for ob in objects)


def reopen(key,expected):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.gltf(filepath=str(OUT/(key+'.glb')))
    objects=list(bpy.context.selected_objects)
    count=sum(len(ob.data.loop_triangles) for ob in objects)
    if count!=expected or any(not np.isfinite(vectors(ob.data)).all() for ob in objects):
        raise ValueError((key,count,expected))
    return objects


def fleet(team):
    key=team+'-transport'
    start(32,32,1)
    body,wheels=build(team)
    # glTF accepts tangent normals. The renderer's scalar bump shader
    # would otherwise be exported as the RGB paint in the normal slot.
    for mat in body.data.materials:
        tree=mat.node_tree
        for link in list(tree.nodes['Principled BSDF'].inputs['Normal'].links):
            tree.links.remove(link)
    count=save(key,[body]+[wheel for wheel,_ in wheels])
    scene=set_up(1440,880,7)
    models=reopen(key,count)
    if len(models)!=3 or not np.allclose(sorted(ob.location.x for ob in models),[-1.61,0,1.61],atol=.0001):
        raise ValueError('Axle spacing')
    pictures=set()
    for ob in models:
        if abs(ob.location.z-R)>.0001:
            raise ValueError('Pivot height')
        for m in ob.data.materials:
            if m and m.node_tree:
                if m.node_tree.nodes['Principled BSDF'].inputs['Normal'].is_linked:
                    raise ValueError('Unexpected normal texture on '+m.name)
                pictures.update(n.image.name for n in m.node_tree.nodes if n.type=='TEX_IMAGE')
    if len(pictures)<2:
        raise ValueError('Check fleet material')
    aim((-6.4,-6.1,3.65),(0,0,1),45)
    view(scene,team+'-rear')
    return count


def section(team):
    start(32,32,1)
    actors=[]
    summary=[]
    for i,style in enumerate(('step','stand','stride')):
        fig=imported(team,i)
        place(fig,(i-1)*.859,(.27,.02,.16)[i],(17,-20,24)[i])
        bearing(fig,team,i,style)
        deps=bpy.context.evaluated_depsgraph_get()
        worst=0.
        soles=[]
        for ob in fig.children:
            if ob.type!='MESH':
                continue
            evaluated=ob.evaluated_get(deps)
            mesh=bpy.data.meshes.new_from_object(evaluated,preserve_all_data_layers=True,depsgraph=deps)
            pts=vectors(mesh)
            base=vectors(ob.data)
            edges=np.array([e.vertices[:] for e in mesh.edges])
            def lengths(x):
                return np.linalg.norm(x[edges[:,0]]-x[edges[:,1]],axis=1)
            worst=max(worst,float(np.max(lengths(pts)-lengths(base))))
            world=np.array(ob.matrix_world)
            soles.append(float((pts@world[2,:3]+world[2,3]).min()))
            item=bpy.data.objects.new(ob.name+' | Field',mesh)
            bpy.context.scene.collection.objects.link(item)
            item.matrix_world=ob.matrix_world
            actors.append(item)
        summary.append(dict(index=i,max_extension_mm=round(worst*1000,2),sole_mm=round(min(soles)*1000,2)))
        print(team,summary[-1],flush=True)
        if worst>.055 or abs(min(soles))>.002:
            raise ValueError('Check cloth weighting or foot contact')
    key=team+'-section'
    count=save(key,actors)
    start(32,32,1)
    if len(reopen(key,count))!=9:
        raise ValueError('Lost a section mesh')
    return dict(triangles=count,figures=summary)


if __name__=='__main__':
    report={team:dict(section=section(team),transport=fleet(team)) for team in ('adc','edp')}
    print(report)
    (OUT/'verified.json').write_text(json.dumps(report,indent=2))
