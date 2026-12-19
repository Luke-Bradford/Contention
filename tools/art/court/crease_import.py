"""Build the static finish for the existing bent meshes in an isolated UE project."""
import unreal as ue

from crease import SIZE, SIDES, bindings, check_destination, checked, paint_width, records
from plate_import import LIB, MEL, NAMES, TOOLS, build
from ruin_fire_import import asset, save

ROOT = '/Game/Bench/Court/Crease'


def upload(source, root):
    job = ue.AssetImportTask()
    for key, val in dict(filename=str(source), destination_path=root, destination_name=source.stem,
                         automated=True, replace_existing=False, save=False).items():
        job.set_editor_property(key, val)
    TOOLS.import_asset_tasks([job])
    tex, = job.get_objects()
    if tex.get_path_name() != f'{root}/{source.stem}.{source.stem}':
        raise ValueError(source.name)
    tex.set_editor_property('srgb', False)
    tex.set_editor_property('compression_settings', ue.TextureCompressionSettings.TC_BC7)
    tex.set_editor_property('address_x', ue.TextureAddress.TA_CLAMP)
    tex.set_editor_property('address_y', ue.TextureAddress.TA_CLAMP)
    tex.set_editor_property('mip_gen_settings', ue.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
    save(tex)
    return tex


def instance(name, parent, corners, mask, root, span):
    mi = TOOLS.create_asset(name, root, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
    if not mi or mi.get_path_name() != f'{root}/{name}.{name}':
        raise ValueError(name)
    MEL.set_material_instance_parent(mi, parent)
    MEL.set_material_instance_texture_parameter_value(mi, 'Fold', mask)
    for key, point in zip(NAMES[:4], corners):
        w = span if key == NAMES[0] else 0.
        MEL.set_material_instance_vector_parameter_value(mi, key, ue.LinearColor(*point, w))
    MEL.update_material_instance(mi)
    save(mi)


def run(plates, folder, verify=False, *, scored_root=None):
    """Use a distinct destination for the optional per-hit variant."""
    scored = scored_root is not None
    root = scored_root if scored else ROOT
    if scored:
        check_destination(root, ROOT)
    parent_name = '/M_Scored_' if scored else '/M_Fold_'
    panels, maps = records(plates.read_bytes()), checked(folder)
    for side in SIDES:
        for key in ('basecolor', 'normal', 'orm'):
            asset(f'/Game/Units/Vehicles/Run13/T_{side}_{key}')
    if not verify:
        if LIB.does_directory_exist(root):
            raise FileExistsError('Use a clean project without '+root)
        textures = {s[:-4]: upload(folder/s, root) for s in maps}
        parents = {}
        for side in (*SIDES, 'char'):
            mat = build(side, fold=textures[maps[0][:-4]], folder=root, scored=scored)
            save(mat)
            parents[side] = mat
        for tag, side, pattern in bindings():
            span = paint_width(pattern) if scored else 0.
            instance('MI_'+tag[3:], parents[side], panels[tag], textures['T_Fold_'+pattern], root, span)
    # A freshly opened project can report the streaming placeholder's
    # dimensions until the actual textures have finished compiling.
    textures = {name: asset(root+'/'+name[:-4]) for name in maps}
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    if not verify:
        return
    for name, tex in textures.items():
        if ((tex.blueprint_get_size_x(), tex.blueprint_get_size_y()) != SIZE
                or tex.get_editor_property('srgb')
                or tex.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_BC7
                or tex.get_editor_property('mip_gen_settings') != ue.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE
                or any(tex.get_editor_property('address_'+k) != ue.TextureAddress.TA_CLAMP for k in 'xy')):
            raise ValueError(name)
    for side in (*SIDES, 'char'):
        parent = asset(root+parent_name+side)
        if (parent.get_editor_property('blend_mode') != ue.BlendMode.BLEND_OPAQUE
                or not parent.get_editor_property('used_with_nanite')
                or set(map(str, MEL.get_vector_parameter_names(parent))) != set(NAMES if scored else NAMES[:4])):
            raise ValueError(side)
    for tag, side, pattern in bindings():
        mi = asset(root+'/MI_'+tag[3:])
        parent = asset(root+parent_name+side)
        if (mi.get_editor_property('parent') != parent
                or MEL.get_material_instance_texture_parameter_value(mi, 'Fold') != textures['T_Fold_'+pattern+'.png']):
            raise ValueError(tag)
        span = paint_width(pattern) if scored else 0.
        for k, p in zip(NAMES[:4], panels[tag]):
            colour = MEL.get_material_instance_vector_parameter_value(mi, k)
            want = (*p, span if k == NAMES[0] else 0.)
            if max(abs(a-b) for a, b in zip((colour.r, colour.g, colour.b, colour.a), want)) > .001:
                raise ValueError((tag, k))
