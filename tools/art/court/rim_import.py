"""UE 5.8 private crater kit. Reopen in a separate process to verify saved inputs."""
import unreal as ue

from muzzle_import import upload
from rim_mesh import check_files
from rim_shader import CHART, DISPLACE, FACE, GRADE, MASK, NORMAL, SLOTS
from ruin_fire_import import KIND, LIB, MEL, PROP, TOOLS, asset, save

ROOT = '/Game/Bench/Court/Rim'
TYPE = ue.CustomMaterialOutputType


def material(face, relief, ground):
    m = TOOLS.create_asset('M_Rim', ROOT, ue.Material, ue.MaterialFactoryNew())
    m.set_editor_property('used_with_instanced_static_meshes', True)
    m.set_editor_property('blend_mode', ue.BlendMode.BLEND_MASKED)
    m.set_editor_property('opacity_mask_clip_value', .43)
    m.set_editor_property('tangent_space_normal', False)

    def node(kind, x, y, **props):
        result = MEL.create_material_expression(m, kind, x, y)
        for k, v in props.items():
            result.set_editor_property(k, v)
        return result

    def link(a, b, label=''):
        if not MEL.connect_material_expressions(a, '', b, label):
            raise ValueError(label)

    def shader(code, x, y, kind=TYPE.CMOT_FLOAT3, **inputs):
        expr = node(ue.MaterialExpressionCustom, x, y, code=code, output_type=kind)
        pins = []
        for name in inputs:
            pin = ue.CustomInput()
            pin.set_editor_property('input_name', name)
            pins.append(pin)
        expr.set_editor_property('inputs', pins)
        for k, v in inputs.items():
            link(v, expr, k)
        return expr

    def vertex(expr, y):
        out = node(ue.MaterialExpressionVertexInterpolator, -645, y)
        link(expr, out)
        return out

    def channels(expr, y, rgb):
        out = node(ue.MaterialExpressionComponentMask, -208, y, r=rgb, g=rgb, b=rgb, a=not rgb)
        link(expr, out)
        return out

    pos = node(ue.MaterialExpressionPreSkinnedPosition, -1640, -630)
    params = {key: node(ue.MaterialExpressionPerInstanceCustomData, -1610, 128*i-450, data_index=i)
              for i, key in enumerate(SLOTS)}
    skin = node(ue.MaterialExpressionTextureObject, -1020, -1120, texture=relief, sampler_type=KIND.SAMPLERTYPE_MASKS)
    colour = node(ue.MaterialExpressionTextureObject, -800, -450, texture=face, sampler_type=KIND.SAMPLERTYPE_MASKS)
    bed = node(ue.MaterialExpressionTextureObjectParameter, -840, -930, parameter_name=GRADE,
               texture=ground, sampler_type=KIND.SAMPLERTYPE_LINEAR_GRAYSCALE)
    mapping = shader(CHART, -1160, -110, TYPE.CMOT_FLOAT4, LocalCm=pos,
                     **{k: v for k, v in params.items() if k not in ('RangeCm', 'Slot')})
    pose = shader('return float3(AxisX,AxisY,Stretch);', -1060, 530,
                  **{k: params[k] for k in ('AxisX', 'AxisY', 'Stretch')})
    move = shader(DISPLACE, -431, -930, LocalCm=pos, Chart=mapping, Skin=skin, Bed=bed,
                  **{k: params[k] for k in ('RangeCm', 'Slot', 'Diameter')})
    uv = vertex(mapping, 40)
    paint = shader(FACE, -452, -296, TYPE.CMOT_FLOAT4, Face=colour, Chart=uv)
    mask = shader(MASK, -390, 73, TYPE.CMOT_FLOAT1, Skin=skin, Chart=uv)
    normal = shader(NORMAL, -390, 340, Skin=skin, Chart=uv, Pose=vertex(pose, 523),
                    P=node(ue.MaterialExpressionWorldPosition, -840, 831))
    for expr, prop in ((move, PROP.MP_WORLD_POSITION_OFFSET), (channels(paint,-305,True), PROP.MP_BASE_COLOR),
                       (channels(paint,-128,False), PROP.MP_ROUGHNESS), (mask, PROP.MP_OPACITY_MASK),
                       (normal, PROP.MP_NORMAL)):
        if not MEL.connect_material_property(expr, '', prop):
            raise ValueError(str(prop))
    MEL.recompile_material(m)
    save(m)
    return m

def import_grid(path, material):
    ui = ue.FbxImportUI()
    for key, value in dict(import_mesh=True, import_as_skeletal=False, import_materials=False,
                           import_textures=False, import_animations=False,
                           mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH).items():
        ui.set_editor_property(key, value)
    for key, value in dict(combine_meshes=True, convert_scene_unit=True, generate_lightmap_u_vs=False, auto_generate_collision=False,
                           normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS).items():
        ui.static_mesh_import_data.set_editor_property(key, value)
    job = ue.AssetImportTask()
    for k, v in dict(filename=str(path), destination_path=ROOT, destination_name=path.stem,
                     automated=True, replace_existing=False, save=False, options=ui).items():
        job.set_editor_property(k, v)
    TOOLS.import_asset_tasks([job])
    mesh, = [o for o in job.get_objects() if isinstance(o, ue.StaticMesh)]
    if mesh.get_name() != path.stem:
        raise ValueError(path.name)
    mesh.set_material(0, material)
    mesh.set_editor_property('positive_bounds_extension', ue.Vector(0., 0., 255.))
    mesh.set_editor_property('negative_bounds_extension', ue.Vector(0., 0., 220.))
    save(mesh)


def run(folder, verify=False, *, source_only=False):
    check_files(folder, source_only)
    if not verify:
        if LIB.does_directory_exist(ROOT):
            raise FileExistsError('Use an empty private stage')
        maps = []
        for name in ('Face', 'Relief'):
            tex = upload(folder/'Bake', 'T_Rim'+name, root=ROOT)
            tex.set_editor_property('mip_gen_settings', ue.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
            tex.set_editor_property('filter', ue.TextureFilter.TF_TRILINEAR)
            save(tex)
            maps.append(tex)
        bed = upload(folder/'Bake', 'T_RimGrade', grey=True, root=ROOT)
        import_grid(folder/'Bake/SM_Rim.fbx', material(*maps, bed))
    mesh, mat, face, relief, bed = [asset(ROOT+'/'+name) for name in
                                   ('SM_Rim', 'M_Rim', 'T_RimFace', 'T_RimRelief', 'T_RimGrade')]
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    if (mesh.get_static_mesh_description(0).get_triangle_count() != 1568 or mesh.get_num_sections(0) != 1
            or mesh.get_material(0) != mat or not mat.get_editor_property('used_with_instanced_static_meshes')
            or mat.get_editor_property('blend_mode') != ue.BlendMode.BLEND_MASKED
            or mat.get_editor_property('tangent_space_normal')):
        raise ValueError('Incorrect rim mesh or surface')
    for tex in (face, relief, bed):
        mip = ue.TextureMipGenSettings
        comp = ue.TextureCompressionSettings
        if (tex.get_editor_property('srgb') or not tex.get_editor_property('never_stream')
                or tex.blueprint_get_size_x() != (2048 if tex==bed else 1024) or tex.blueprint_get_size_y()!=1024
                or tex.get_editor_property('mip_gen_settings') != (mip.TMGS_NO_MIPMAPS if tex==bed else mip.TMGS_SIMPLE_AVERAGE)
                or tex.get_editor_property('compression_settings') != (comp.TC_GRAYSCALE if tex==bed else comp.TC_MASKS)
                or (verify and tex not in MEL.get_material_used_textures(mat))):
            raise ValueError(tex.get_name())
    ue.log(f'RIM surface verify={verify} triangles=1568')
