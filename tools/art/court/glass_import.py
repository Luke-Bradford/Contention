"""Private UE 5.8 stage. One opaque, lit ISM for all released window fragments."""
import unreal as ue

from glass_chip import NAME
from ruin_fire_import import LIB, MEL, PROP, TOOLS, asset, save

ROOT = '/Game/Bench/Court/Window'
FINISH = 'M_WindowFlake'


def material():
    mat = TOOLS.create_asset(FINISH, ROOT, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property('used_with_instanced_static_meshes', True)

    def node(kind, x, y, **props):
        obj = MEL.create_material_expression(mat, kind, x, y)
        for k, v in props.items():
            obj.set_editor_property(k, v)
        return obj

    def link(a, b, pin):
        if not MEL.connect_material_expressions(a, '', b, pin):
            raise RuntimeError(pin)

    def output(a, prop):
        if not MEL.connect_material_property(a, '', prop):
            raise RuntimeError(str(prop))

    uv = node(ue.MaterialExpressionTextureCoordinate, -1080, -100)
    edge = node(ue.MaterialExpressionComponentMask, -860, -100, r=True, g=False, b=False, a=False)
    link(uv, edge, '')
    # Clouded border and a dark, more reflective face at grazing angles.
    colour = node(ue.MaterialExpressionLinearInterpolate, -320, -140)
    face = node(ue.MaterialExpressionConstant3Vector, -800, -430,
                constant=ue.LinearColor(.076, .145, .158, 1.))
    rim = node(ue.MaterialExpressionConstant3Vector, -800, -260,
               constant=ue.LinearColor(.47, .61, .62, 1.))
    link(face, colour, 'A')
    link(rim, colour, 'B')
    link(edge, colour, 'Alpha')
    rough = node(ue.MaterialExpressionLinearInterpolate, -310, 120, const_a=.19, const_b=.53)
    link(edge, rough, 'Alpha')
    output(colour, PROP.MP_BASE_COLOR)
    output(rough, PROP.MP_ROUGHNESS)
    output(node(ue.MaterialExpressionConstant, -300, 310, r=.64), PROP.MP_SPECULAR)
    MEL.recompile_material(mat)
    save(mat)
    return mat


def build(folder):
    if LIB.does_directory_exist(ROOT):
        raise FileExistsError(ROOT)
    path = folder/(NAME+'.fbx')
    if not path.is_file():
        raise FileNotFoundError(path)
    ui = ue.FbxImportUI()
    for k, v in dict(import_mesh=True, import_as_skeletal=False, import_materials=False,
                     import_textures=False, import_animations=False,
                     mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH).items():
        ui.set_editor_property(k, v)
    for k, v in dict(convert_scene_unit=True, generate_lightmap_u_vs=False, auto_generate_collision=False,
                     normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS).items():
        ui.static_mesh_import_data.set_editor_property(k, v)
    job = ue.AssetImportTask()
    for k, v in dict(filename=str(path), destination_path=ROOT, destination_name=NAME,
                     automated=True, replace_existing=False, save=False, options=ui).items():
        job.set_editor_property(k, v)
    TOOLS.import_asset_tasks([job])
    mesh, = [obj for obj in job.get_objects() if isinstance(obj, ue.StaticMesh)]
    mesh.set_material(0, material())
    save(mesh)


def check():
    mesh = asset(ROOT+'/'+NAME)
    mat = asset(ROOT+'/'+FINISH)
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    if (mesh.get_material(0) != mat or not mat.get_editor_property('used_with_instanced_static_meshes')
            or mat.get_editor_property('blend_mode') != ue.BlendMode.BLEND_OPAQUE
            or mat.get_editor_property('shading_model') != ue.MaterialShadingModel.MSM_DEFAULT_LIT):
        raise ValueError('Unexpected window material')
    points, indices, _, uvs, _ = ue.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, 0)
    if len(indices) != 60 or len(uvs) != len(points):
        raise ValueError('Unexpected fragment')
    for i, key in enumerate('xyz'):
        p = [getattr(v, key) for v in points]
        radius = (5., 5., .5)[i]
        if abs(min(p)+radius) > .001 or abs(max(p)-radius) > .001:
            raise ValueError('Incorrect axis '+key)
    if sum(uvs[i].x > .5 for i in indices) != 36:
        raise ValueError('Missing bevel mask')
    return mesh
