"""Export just the static cab faces for paint wear projection in metres."""
from pathlib import Path
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from nose_export import load
from fleet_cab import data
from enamel_project import BUILD,WORK,rim,read,digest,independent


def extract():
    independent(BUILD,WORK).mkdir(exist_ok=True,parents=True)
    path=rim.BUILD/"Roll0.fbx"
    if digest(path)!=read(rim.BUILD/"wheels.json")["files"][str(path)]:raise ValueError(path)
    obj,mesh=load(path)
    np.testing.assert_allclose(np.array(obj.matrix_world),np.eye(4),atol=.00001)
    pts,idx,uv=data(mesh)
    fixed=uv[2,:,0].reshape(-1,3)<.01
    if not (fixed==fixed[:,:1]).all() or np.sum(~fixed[:,0])!=26720:raise ValueError("Wheel boundary")
    slots=np.array([p.material_index for p in mesh.polygons])
    # Omit windows. Keep seals, frames and door handles in the height field.
    chosen=fixed[:,0]&(slots!=2)
    faces=pts[idx[chosen]]
    print("Bounds",faces.min((0,1)),faces.max((0,1)),len(faces))
    dest=independent(BUILD/"faces.npy",WORK)
    np.save(dest,faces,allow_pickle=False)
    (BUILD/"faces.json").write_text(json.dumps({str(p):digest(p) for p in (path,dest,HERE/"enamel_faces.py")},indent=1))


if __name__=="__main__":extract()
