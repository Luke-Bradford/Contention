"""UE 5.8 private stage. Build the two surface responses without touching /Game/Fx."""
from hashlib import sha256
import json
from pathlib import Path

import unreal as ue

from eject import CODE, CUES, DIMS, EARTH_MOVE, MOVE, PARAMS
from muzzle_import import make, upload, volume
from ruin_fire_import import LIB, MEL, PROP, TOOLS, asset, save

ROOT = '/Game/Bench/Court/Eject'
SLOTS = {cue: PARAMS for cue in CUES}


def solid(cue, *, root=ROOT, slots=PARAMS[:2], move_code=MOVE, textures=()):
    m = TOOLS.create_asset('M_Chip_'+cue, root, ue.Material, ue.MaterialFactoryNew())
    m.set_editor_property('used_with_instanced_static_meshes', True)
    m.set_editor_property('tangent_space_normal', False)

    def node(kind, x, y, **props):
        result = MEL.create_material_expression(m, kind, x, y)
        for k, v in props.items():
            result.set_editor_property(k, v)
        return result

    def link(a, b, label=''):
        if not MEL.connect_material_expressions(a, '', b, label):
            raise ValueError(label)

    def shader(code, y, **inputs):
        expr = node(ue.MaterialExpressionCustom, -550, y, code=code,
                    output_type=ue.CustomMaterialOutputType.CMOT_FLOAT3)
        pins = []
        for name in inputs:
            pin = ue.CustomInput()
            pin.set_editor_property('input_name', name)
            pins.append(pin)
        expr.set_editor_property('inputs', pins)
        for k, v in inputs.items():
            link(v, expr, k)
        return expr

    uv = node(ue.MaterialExpressionTextureCoordinate, -940, -220, coordinate_index=0)
    flight = node(ue.MaterialExpressionTextureCoordinate, -940, -80, coordinate_index=1)
    pos = node(ue.MaterialExpressionPreSkinnedPosition, -940, -390)
    data = {key: node(ue.MaterialExpressionPerInstanceCustomData, -940, 160*i+80, data_index=i)
            for i, key in enumerate(slots)}
    for i, (name, tex, kind) in enumerate(textures):
        data[name] = node(ue.MaterialExpressionTextureObjectParameter, -940, -600-i*210,
                          texture=tex, parameter_name=name, sampler_type=kind)
    move = shader(move_code, -300, Landing=uv, Flight=flight, LocalCm=pos, **data)
    world = node(ue.MaterialExpressionTransform, -240, -280,
                 transform_source_type=ue.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                 transform_type=ue.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    link(move, world)
    colour = 'float3(.072,.065,.058)' if cue == 'road' else 'float3(.079,.038,.016)'
    paint = shader('return '+colour+'*(.43+1.24*frac(dot(Pin,float2(97.,183.))));', 70, Pin=uv)
    normal = shader('return normalize(cross(ddx(P),ddy(P)));', 310,
                    P=node(ue.MaterialExpressionWorldPosition, -940, 460))
    rough = node(ue.MaterialExpressionConstant, -240, 530, r=.86)
    for n, prop in ((world, PROP.MP_WORLD_POSITION_OFFSET), (paint, PROP.MP_BASE_COLOR),
                    (normal, PROP.MP_NORMAL), (rough, PROP.MP_ROUGHNESS)):
        if not MEL.connect_material_property(n, '', prop):
            raise ValueError(str(prop))
    MEL.recompile_material(m)
    save(m)
    return m


def import_chips(path, material, *, root=ROOT, extensions=((100., 100., 650.), (100., 100., 20.))):
    ui = ue.FbxImportUI()
    for key, value in dict(import_mesh=True, import_as_skeletal=False, import_materials=False,
                           import_textures=False, import_animations=False,
                           mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH).items():
        ui.set_editor_property(key, value)
    for key, value in dict(combine_meshes=True, convert_scene_unit=True, generate_lightmap_u_vs=False, auto_generate_collision=False,
                           normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS).items():
        ui.static_mesh_import_data.set_editor_property(key, value)
    job = ue.AssetImportTask()
    for k, v in dict(filename=str(path), destination_path=root, destination_name=path.stem,
                     automated=True, replace_existing=False, save=False, options=ui).items():
        job.set_editor_property(k, v)
    TOOLS.import_asset_tasks([job])
    mesh, = [o for o in job.get_objects() if isinstance(o, ue.StaticMesh)]
    if mesh.get_name() != path.stem:
        raise ValueError(path.name)
    mesh.set_material(0, material)
    mesh.set_editor_property('positive_bounds_extension', ue.Vector(*extensions[0]))
    mesh.set_editor_property('negative_bounds_extension', ue.Vector(*extensions[1]))
    save(mesh)


def _build(folder, world):
    # The first non-square atlas can otherwise yield a zero-byte volume until the next editor launch.
    key = 'Editor.AsyncTextureCompilation'
    previous = ue.SystemLibrary.get_console_variable_int_value(key)
    try:
        if previous:
            ue.SystemLibrary.execute_console_command(world, key+' 0')
            if ue.SystemLibrary.get_console_variable_int_value(key):
                raise RuntimeError('Could not disable async texture compilation for this import')
        for cue in CUES:
            field = volume(upload(folder, 'T_'+cue, root=ROOT), cue, root=ROOT, dims=DIMS)
            bed = upload(folder, 'T_'+cue+'Bed', root=ROOT)
            make(cue, field, root=ROOT, slots=SLOTS, shaders=CODE, fallout=bed)
            import_chips(folder/('SM_'+cue+'.fbx'), solid(cue, move_code=EARTH_MOVE if cue == 'verge' else MOVE))
    finally:
        if previous:
            ue.SystemLibrary.execute_console_command(world, f'{key} {previous}')
            if ue.SystemLibrary.get_console_variable_int_value(key) != previous:
                raise RuntimeError('Could not restore async texture compilation')


def run(folder, verify=False):
    pins = json.loads(Path(__file__).with_name('eject_release.json').read_bytes())
    names = {pattern.format(cue) for cue in CUES
             for pattern in ('{}.json', 'SM_{}.fbx', 'T_{}.png', 'T_{}Bed.png')}
    if set(pins['bake']) != names:
        raise ValueError('Incomplete impact delivery')
    for name, digest in pins['bake'].items():
        if sha256((folder/name).read_bytes()).hexdigest() != digest:
            raise ValueError(name)
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if verify:
        check(world, verify)
        return
    if LIB.does_directory_exist(ROOT):
        raise FileExistsError(f'{ROOT} exists. Use verify=True or restart in a fresh private project per EJECT.md')
    try:
        _build(folder, world)
    except Exception as exc:
        raise RuntimeError(f'Incomplete import at {ROOT}. Close without saving and retry in a fresh private '
                           'project per EJECT.md') from exc
    check(world, verify)


def check(world, verify):
    groups = {cue: [asset(f'{ROOT}/{kind}_{cue}') for kind in ('V', 'M', 'SM', 'M_Chip')] for cue in CUES}
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    for cue, (field, material, mesh, chip) in groups.items():
        size = field.blueprint_get_built_texture_size()
        if ((size.x, size.y, size.z) != DIMS[cue] or field.get_editor_property('srgb')
                or mesh.get_material(0) != chip or mesh.get_num_sections(0) != 1):
            raise ValueError(cue)
        if (field.get_editor_property('source2d_texture') != asset(ROOT+'/T_'+cue)
                or field.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_MASKS
                or field.get_editor_property('mip_gen_settings') != ue.TextureMipGenSettings.TMGS_NO_MIPMAPS
                or not all(m.get_editor_property('used_with_instanced_static_meshes') for m in (material, chip))
                or not material.get_editor_property('disable_depth_test') or not material.get_editor_property('two_sided')):
            raise ValueError('Check field or instancing flags '+cue)
        if field.blueprint_get_memory_size() <= 0:
            raise ValueError('Missing GPU texture '+cue)
        if verify and (set(map(str, MEL.get_scalar_parameter_names(material))) != set(PARAMS)
                       or not {field, asset(ROOT+'/T_'+cue+'Bed')} <= set(MEL.get_material_used_textures(material))):
            raise ValueError('Check input mapping '+cue)
        verts, indices, _, uv, _ = ue.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, 0)
        offsets = [max(abs(v.x-1600*(p.x-.5)), abs(v.y-1600*(p.y-.5))) for v, p in zip(verts, uv)]
        if len(indices) != 160*18*3 or len(uv) != len(verts) or not offsets or max(offsets) > 9.:
            raise ValueError(f'Check centimetres or landing pivots {cue} {max(offsets, default=None)}')
        ue.log(f'EJECT checked {cue} verify={verify} bytes={field.blueprint_get_memory_size()}')
