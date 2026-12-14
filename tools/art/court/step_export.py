"""Read the existing gameplay clips in the private trial. Save transforms only."""
import sys,json
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from field_snapshot import FIELD,ROOT as SHARED,independent,digest
WORK=FIELD/"Bracken"/"Steps"
ROOT=WORK/"Trial"
TEAMS=("adc","edp")

CLIPS=("Walk","Run","Idle","Kneel","Prone","Crawl","CrouchWalk","Dive","TurnLeft","TurnRight")
APE=u.AnimPoseExtensions
WS=u.AnimPoseSpaces.WORLD


def transform(t):
    p,q,s=t.translation,t.rotation,t.scale3d
    return [p.x,p.y,p.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z]


def sample(tag):
    ASSET=f"Content/Units/Soldiers/SK_Soldier_{tag}.uasset"
    FOLDER=f"Content/Units/Soldiers/Anims_{tag}/"
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=ROOT:
        raise RuntimeError("Private Steps project only")
    inputs={str(Path(__file__).resolve()):digest(Path(__file__))}
    def source(path):
        p=independent(ROOT/path,ROOT)
        if path!=ASSET and digest(p)!=digest(SHARED/path):
            raise ValueError(path)
        inputs[str(p)]=digest(p)
        obj=u.load_asset("/Game/"+path.removeprefix("Content/").removesuffix(".uasset"))
        if not obj:
            raise RuntimeError(path)
        return obj
    mesh=source(ASSET)
    source(ASSET.replace(".uasset","_Skeleton.uasset"))
    opts=u.AnimPoseEvaluationOptions()
    opts.set_editor_property("optional_skeletal_mesh",mesh)
    clips={}
    skeleton=None
    for key in CLIPS:
        anim=source(FOLDER+"A_"+key+".uasset")
        if anim.get_editor_property("skeleton")!=mesh.get_editor_property("skeleton"):
            raise ValueError("Wrong skeleton "+key)
        count=u.AnimationLibrary.get_num_frames(anim)
        frames=[]
        for j in range(count):
            pose=APE.get_anim_pose_at_frame(anim,j,opts)
            names=APE.get_bone_names(pose)
            if j==0:
                ref={str(n):transform(APE.get_ref_bone_pose(pose,n,WS)) for n in names}
                if skeleton and skeleton!=ref:
                    raise ValueError("Reference changed "+key)
                skeleton=ref
            if list(skeleton)!=list(map(str,names)):
                raise ValueError(key)
            frames.append([transform(APE.get_bone_pose(pose,n,WS)) for n in names])
        if not frames:
            raise ValueError(key)
        clips[key]=dict(duration=anim.get_play_length(),frames=frames)
        u.log("Sampled "+key+" frames "+str(count))
    out=dict(skeleton=skeleton,clips=clips,inputs=inputs)
    independent(WORK/(tag+"_poses.json"),WORK).write_text(json.dumps(out,separators=(",",":")))
    u.log("Verified poses "+tag)


for team in TEAMS:
    for i in range(4):sample(team+"_"+str(i))
u.log("Read the installed movement on all eight private models")
