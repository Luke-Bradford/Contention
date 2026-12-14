"""Rebind the existing barn's timber instance only in the private worked farmyard."""
from pathlib import Path
import json,sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import import_court as c
from boards_project import APRON,WORK,TRIAL,BASE,SLOT,BARN,DEST,independent,digest,read

MP=u.MaterialProperty
ROOT="/Game/"+DEST[8:]


def load(path):
    obj=u.load_asset(path)
    if not obj:
        raise ValueError(path)
    return obj


def build(name):
    if c.LIB.does_asset_exist(ROOT+"/"+name):
        return load(ROOT+"/"+name)
    mat=c.TOOLS.create_asset(name,ROOT,u.Material,u.MaterialFactoryNew())
    c.rig.setp(mat,used_with_nanite=True,used_with_instanced_static_meshes=True)
    g=c.G(mat)
    def put(p,prop):
        if not c.MEL.connect_material_property(*p,prop):
            raise ValueError(str(prop))
    def vec(name,values):
        return g.vec(name,(*values,1))
    def fraction(q):
        return g._unary(u.MaterialExpressionFrac,q)
    uv=g.n(u.MaterialExpressionTextureCoordinate),""
    atlas=g.n(u.MaterialExpressionTextureCoordinate,coordinate_index=1),""
    tdir="/Game/Environment/Buildings/Textures/T_B_"
    def mask(label,file):
        return g.tex(label,c.ST.SAMPLERTYPE_MASKS,load(tdir+file),atlas)
    age=mask("Ageing","farm_barn_Age")
    late=mask("Ageing2","farm_barn_Age2")
    # Each course occupies one eighth of a 1.39 m tile along U. Keep the
    # second UV set continuous over openings so the runoff still lines up.
    along=g.mul(g.mask(uv,"r"),8.)
    height=g.mask(uv,"g")
    plank=g._unary(u.MaterialExpressionFloor,along)
    # Different walls start their station at zero. Distinguish their orientations.
    normal=g.n(u.MaterialExpressionVertexNormalWS),""
    wall=g.add(g.mul(g.mask(normal,"r"),117.),g.mul(g.mask(normal,"g"),231.))
    board=g.add(plank,g._unary(u.MaterialExpressionRound,wall))
    def choice(multiplier,phase):
        h=g.add(g.mul(board,multiplier),phase)
        return fraction(g.mul(g._unary(u.MaterialExpressionSine,h),37.313))
    grain,light,repair=choice(.18913,1.41),choice(.27679,2.754),choice(.35941,.468)
    # Offset by a whole number of boards to keep the grooves coincident.
    move=g._unary(u.MaterialExpressionFloor,g.mul(grain,8.))
    shift=g.add(g.mask(uv,"r"),g.mul(move,.125))
    v=g.add(g.mul(height,g.add(.412,g.mul(light,.23))),grain)
    timber=g.append2(shift,v)
    flake=g.tex("BC",c.ST.SAMPLERTYPE_COLOR,load(tdir+"TimberBoard_BC"),timber)
    relief=g.tex("N",c.ST.SAMPLERTYPE_NORMAL,load(tdir+"TimberBoard_N"),timber)
    orm=g.tex("ORM",c.ST.SAMPLERTYPE_MASKS,load(tdir+"TimberBoard_ORM"),timber)
    # Horizontal grain in the raw scan runs along the length of each upright.
    raw=g.append2(g.add(g.mul(height,.679),light),g.add(g.mul(shift,.93),grain))
    scan=load("/Game/Bench/Court/Proof/T_Wood098_Color")
    wood=g.tex("Seasoned",c.ST.SAMPLERTYPE_COLOR,scan,raw)
    chip=g.sat(g.mul(g.add((flake,"G"),-.125),5.86))
    replace=g.sat(g.mul(g.add(repair,-.934),23.))
    silver=vec("Silver",(.557,.687,.845))
    brown=vec("Cut timber",(.745,.713,.645))
    hue=g.lerp(silver,brown,replace)
    base=g.lerp((wood,"RGB"),(flake,"RGB"),g.add(.22,g.mul(chip,.36)))
    base=g.mul(g.mul(base,hue),g.add(.677,g.mul(light,.478)))
    paint=g.n(u.MaterialExpressionVertexColor),""
    base=g.mul(base,g.lerp(paint,vec("Sun bleach",(.782,.767,.733)),.57))
    # Preserve the mapped age fields and leave crisp narrow shadow lines
    # where the boards meet, including at the large barn doors.
    joint=g._unary(u.MaterialExpressionAbs,g.add(fraction(along),-.5))
    groove=g.sat(g.mul(g.add(joint,-.433),15.4))
    weather=g.sat(g.add(g.mul((age,"R"),.922),g.mul((late,"B"),.701)))
    weight=g.mul(weather,g.add(.648,g.mul(chip,.289)))
    colour=g.lerp(base,vec("Runoff",(.036,.028,.022)),weight)
    moss=g.mul((age,"G"),g.add(.306,g.mul(grain,.407)))
    colour=g.lerp(colour,vec("Moss",(.043,.052,.025)),moss)
    colour=g.mul(colour,g.add(1.,g.mul(groove,-.63)))
    rough=g.add(.332,g.add(g.mul((orm,"G"),.64),g.mul(weight,-.161)))
    put(colour,MP.MP_BASE_COLOR)
    put((orm,"R"),MP.MP_AMBIENT_OCCLUSION)
    put(rough,MP.MP_ROUGHNESS)
    put(g.lerp(vec("Level",(0,0,1)),(relief,"RGB"),.657),MP.MP_NORMAL)
    c.finish(mat)
    return mat


def main():
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:
        raise ValueError("Only run on the private barn")
    source=independent(TRIAL/SLOT,TRIAL)
    dest=independent(TRIAL/DEST,TRIAL)
    if digest(source)!=digest(BASE/SLOT) and digest(source)!=read(WORK/"packages.json")["files"][SLOT]:
        raise ValueError("Inspect the previous change")
    mi=load("/Game/"+SLOT[8:-7])
    mesh=load("/Game/"+BARN[8:-7])
    if [s.material_interface for s in mesh.static_materials].count(mi)!=1:
        raise ValueError("Check timber binding")
    parent=build("M_BarnBoard_"+digest(Path(__file__))[:10])
    mi.set_editor_property("parent",parent)
    c.MEL.update_material_instance(mi)
    mi.modify(True)
    if not c.LIB.save_loaded_asset(mi,False) or mi.get_editor_property("parent")!=parent:
        raise ValueError("Resave timber")
    sources=[HERE/f for f in ("boards_import.py","boards_project.py","barn_boards.py","import_court.py")]
    pack=[source]+[p for p in dest.rglob("*") if p.is_file()]
    data=dict(apron=digest(APRON/"packages.json"),parent=parent.get_path_name(),slot=mi.get_path_name(),
              sources={str(p):digest(p) for p in sources},
              files={p.relative_to(TRIAL).as_posix():digest(independent(p,TRIAL)) for p in pack})
    (WORK/"packages.json").write_text(json.dumps(data,indent=1))
    u.log("Verified barn boards")


main()
