"""UE 5.8. Build only the replacement solids in a blank staging project."""
from hashlib import sha256
import json
from pathlib import Path

import unreal as ue

from eject import CUES
from eject_import import import_chips, solid
from landing_shader import GROUND, MOVE, SKIN, SLOTS
from rim_import import ROOT as RIM
from rim_mesh import check_files
from ruin_fire_import import KIND, LIB, MEL, asset

ROOT = '/Game/Bench/Court/Landing'
BOUNDS = ((500., 500., 1300.), (500., 500., 300.))


def run(court, *, verify=False):
    check_files(court/'Rim904')
    bake = court/'Eject904/Bake'
    pins = json.loads(Path(__file__).with_name('eject_release.json').read_bytes())['bake']
    paths = {cue: bake/('SM_'+cue+'.fbx') for cue in CUES}
    for path in paths.values():
        if sha256(path.read_bytes()).hexdigest()!=pins[path.name]:
            raise ValueError(path.name)
    grade = asset(RIM+'/T_RimGrade')
    relief = asset(RIM+'/T_RimRelief')
    if not verify:
        if LIB.does_directory_exist(ROOT):
            raise FileExistsError('Use a private stage without Landing')
        textures = [(GROUND, grade, KIND.SAMPLERTYPE_LINEAR_GRAYSCALE),
                    (SKIN, relief, KIND.SAMPLERTYPE_MASKS)]
        for cue, path in paths.items():
            m = solid(cue, root=ROOT, slots=SLOTS, move_code=MOVE, textures=textures)
            import_chips(path, m, root=ROOT, extensions=BOUNDS)
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    for cue in CUES:
        mesh = asset(ROOT+'/SM_'+cue)
        mat = asset(ROOT+'/M_Chip_'+cue)
        if (mesh.get_material(0)!=mat or mesh.get_num_sections(0)!=1
                or not mat.get_editor_property('used_with_instanced_static_meshes')
                or mat.get_editor_property('tangent_space_normal')
                or mesh.get_editor_property('positive_bounds_extension')!=ue.Vector(*BOUNDS[0])
                or mesh.get_editor_property('negative_bounds_extension')!=ue.Vector(*BOUNDS[1])
                or (verify and not {grade, relief}<=set(MEL.get_material_used_textures(mat)))):
            raise ValueError(cue)
        verts, indices, _, uv, _ = ue.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, 0)
        pins = {(v.x, v.y) for v in uv}
        radius = max(1600.*((x-.5)**2+(y-.5)**2)**.5 for x,y in pins)
        if (len(indices)!=160*18*3 or len(uv)!=len(verts) or len(pins)!=160 or radius>800.
                or max(abs(v.x-1600.*(p.x-.5)) for v,p in zip(verts,uv))>9.
                or max(abs(v.y-1600.*(p.y-.5)) for v,p in zip(verts,uv))>9.):
            raise ValueError(cue+' pivots')
        ue.log(f'LANDING {cue} verify={verify} pieces={len(pins)} radius_cm={radius:.2f}')
