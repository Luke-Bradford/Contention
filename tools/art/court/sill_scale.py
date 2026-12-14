"""Check projected coverage in Blender, using the three saved Battle game lenses and poses."""
import json,sys
from math import cos,sin,tan,radians,floor,ceil
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rose_project import NAME,SURVEY,WORK,digest,read
from rose_house import BASE
from sill_distance import far

ROOT=WORK/"Sills"
GRID=4


def tree(obj):
    data=obj.data
    data.calc_loop_triangles()
    pts=[obj.matrix_world@v.co for v in data.vertices]
    return pts,BVHTree.FromPolygons(pts,[list(t.vertices) for t in data.loop_triangles],all_triangles=True)


def pixels(house,full,simple,cam):
    # Coordinates are relative to the studio ground at z=.2. The reflected Y axis
    # takes UE +right into the model's map coordinate system.
    w,h=cam["output_size"]
    if (w,h)!=(1920,1080) or abs(cam["roll_deg"])>.001 or cam["screen_percentage"]!=100:
        raise ValueError("Check saved camera")
    pitch,yaw=map(radians,(cam["pitch_deg"],cam["yaw_deg"]))
    focus=w/(2*tan(radians(cam["fov_h_deg"])*.5))
    f=Vector((cos(yaw)*cos(pitch),-sin(yaw)*cos(pitch),sin(pitch)))
    r=Vector((-sin(yaw),-cos(yaw),0))
    up=r.cross(f)
    x,y=cam["eye_sim_m"]
    eye=Vector((x-BASE[0],y-BASE[1],cam["height_above_ground_m"]+.2))
    def project(p):
        d=p-eye
        if d.dot(f)<=0:
            raise ValueError("Check camera direction")
        return w/2+focus*d.dot(r)/d.dot(f),h/2-focus*d.dot(up)/d.dot(f)
    screen=[project(p) for p in full[0]+simple[0]]
    def extent(i,size):
        coords=[p[i] for p in screen]
        if min(coords)<0 or max(coords)>size:
            raise ValueError("Check crop")
        return range(floor(min(coords)*GRID),ceil(max(coords)*GRID))
    xs,ys=extent(0,w),extent(1,h)
    a=b=common=0
    for x in xs:
        for y in ys:
            ray=(f*focus+r*((x+.5)/GRID-w/2)+up*(h/2-(y+.5)/GRID)).normalized()
            front=house.ray_cast(eye,ray)[3]
            hits=[]
            for _,shape in (full,simple):
                z=shape.ray_cast(eye,ray)[3]
                hits.append(z is not None and (front is None or z<front))
            a+=hits[0]
            b+=hits[1]
            common+=all(hits)
    def area(n):
        return round(n/(GRID*GRID),4)
    return dict(full=area(a),simple=area(b),overlap=area(common),difference=area(a+b-2*common))


def main():
    source=ROOT/"RoseSills.blend"
    meta=read(ROOT/"set.json")
    if digest(source)!=meta["scene"]:
        raise ValueError("Rebuild the plant scene")
    bpy.ops.wm.open_mainfile(filepath=str(source))
    site=read(SURVEY/"walls.json")["address"]
    sc=bpy.context.scene
    group=bpy.data.collections.new("Sills at a distance")
    sc.collection.children.link(group)
    paint=bpy.data.materials.new("Plant colour")
    paint.use_nodes=True
    attr=paint.node_tree.nodes.new("ShaderNodeVertexColor")
    attr.layer_name="Tint"
    bsdf=paint.node_tree.nodes.get("Principled BSDF")
    paint.node_tree.links.new(attr.outputs[0],bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value=.77
    cams={h:WORK/"Rose"/f"game{h}.json" for h in (40,90,150)}
    record=dict(scene=digest(source),cameras={h:digest(path) for h,path in cams.items()},samples=GRID**2,
                sources={p:digest(HERE/p) for p in ("sill_distance.py","sill_scale.py","sill_form.py","home_mesh.py")},plants={})
    house=tree(bpy.data.objects[NAME])[1]
    for spec in meta["plots"]:
        k=spec["kind"]
        if k=="empty":
            continue
        src=bpy.data.objects["Sill_"+k]
        m=far(site,spec["code"])
        data=bpy.data.meshes.new("Distance_"+k)
        data.from_pydata(m.points,[],[f[0] for f in m.faces])
        if data.validate():
            raise ValueError("Invalid plant "+k)
        data.materials.append(paint)
        tint=data.color_attributes.new("Tint","FLOAT_COLOR","CORNER")
        for f,entry in zip(data.polygons,m.faces,strict=True):
            for i in f.loop_indices:
                tint.data[i].color=(*entry[2],1.)
        low=bpy.data.objects.new(data.name,data)
        group.objects.link(low)
        low.matrix_world=src.matrix_world
        bpy.context.view_layer.update()
        full,simple=tree(src),tree(low)
        if len(src.data.loop_triangles)!=spec["triangles"] or len(data.loop_triangles)!=sum(m.tags.values()):
            raise ValueError("Check triangulation")
        check={h:pixels(house,full,simple,read(path)) for h,path in cams.items()}
        print(k,check,flush=True)
        record["plants"][k]=dict(triangles=sum(m.tags.values()),pixels=check)
        src.hide_render=True
        src.hide_set(True)
    path=ROOT/"RoseDistance.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    record["file"]=digest(path)
    (ROOT/"distance.json").write_text(json.dumps(record,indent=1))


if __name__=="__main__":
    main()
