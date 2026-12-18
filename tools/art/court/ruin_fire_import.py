"""UE 5.8 Python. Build and reopen burnt ruin surfaces under Bench/Court/RuinFire."""
from hashlib import sha256
import json
import os
from pathlib import Path

import unreal as ue


BASE = '/Game/Environment/Ruins'
OUT = '/Game/Bench/Court/RuinFire'
FAMILIES = ('render', 'brick', 'stone')
LIB = ue.EditorAssetLibrary
MEL = ue.MaterialEditingLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
PROP = ue.MaterialProperty
KIND = ue.MaterialSamplerType
INDEX = '10986c43b030b16b67e794b4896fcd1a46fabb2f7105182528284e5070fb7944'
BOUNDS_TOLERANCE_CM = .2  # Allow 2 mm for import and bounds rounding.
CORE = """
// Chamber surfaces retain their original tangent normal, AO and vertex shading.
float2 cell = floor(saturate(UV) * 3.999);
float face = (cell.x < 2 && cell.y < 2);
float2 tile = float2(fmod(floor(TileNumber), 16.0), floor(TileNumber / 16.0));
float2 st = (LocalCm.xz * 0.01 + float2(0.25,0.45)) / float2(4.5,9.4);
// Clamp both trilinear footprints to this piece, including grazing angles.
float2 dx = ddx(st * 128.0), dy = ddy(st * 128.0);
float mip = min(3.0, 0.5 * log2(max(1.0, max(dot(dx,dx), dot(dy,dy)))));
float pad = 0.501 * exp2(ceil(mip)) / 128.0;
float2 uvPatch = (tile + clamp(st, pad, 1.0-pad)) / 16.0;
float3 veil = Texture2DSampleLevel(Lintel, LintelSampler, uvPatch, mip).rgb;
float3 metre = WorldCm * 0.01;
float2 grainUV = float2(dot(metre,float3(0.81,0.58,0.14)),dot(metre,float3(-0.31,0.78,1.27)));
float3 grain = Texture2DSample(Grain, GrainSampler, grainUV/9.7).rgb;
float3 fine = Texture2DSample(Grain, GrainSampler, (grainUV.yx + metre.xz * 0.29)/2.7).rgb;
// Atlas roles from run 14. Charred wood, iron, plaster and fallen tiles cool differently.
float wood = (all(cell == float2(3,1)) || all(cell == float2(0,2)));
float iron = all(cell == float2(3,2));
float room = all(cell == float2(2,2));
float glass = all(cell == float2(3,3));
float grit = saturate(grain.g*0.56 + fine.r*0.44);
float heat = saturate(0.18 + 0.61*grain.r + 0.42*veil.g + 0.28*room);
float tongue = smoothstep(0.08,0.86, veil.r + (grit-0.5)*0.27);
float soot = saturate(0.12 + 0.73*smoothstep(0.34,0.93,heat) + 0.84*tongue);
float ash = smoothstep(0.67,0.96,0.5*grain.g + 0.27*fine.g + 0.34*(1.0-grain.r));
float3 skin = Original * lerp(float3(0.67,0.62,0.58),float3(0.27,0.25,0.24),heat);
float3 bare = lerp(float3(0.077,0.049,0.032),float3(0.15,0.122,0.094),grit);
skin = lerp(skin, bare, face * Plaster * smoothstep(0.41,0.94,veil.b)*0.66);
skin = lerp(skin, Original*float3(0.14,0.105,0.084),wood);
skin = lerp(skin, float3(0.095,0.034,0.012)*grit,iron*0.85);
float3 coal = float3(0.011,0.009,0.008)*(0.46+grit) + skin*0.083;
float3 result = lerp(skin, coal, saturate(soot + 0.26*wood + glass));
result = lerp(result,float3(0.20,0.19,0.17),ash*(1.0-tongue)*0.42);
float cracks = saturate(grain.b + fine.b*0.53) * heat;
result *= (1.0 - cracks*(0.38 + face*0.39)) * Shade;
float rough = lerp(Surface.g,0.94,saturate(soot+wood+ash+glass));
"""
STREET = """
// Preserve pale outer masonry between openings. Tile zero is used for
// debris and roofs. Stone shares UV cells on both sides, so use depth
// as well as the atlas role. Render can expose the brick under the skin.
float backing = Plaster * all(cell == float2(2,0));
float street = (TileNumber >= 1.) * max(face,backing) * smoothstep(-6.,-2.,LocalCm.y);
float plume = saturate((veil.r-.015)*1.02);
// Keep the thinner upper trail as the opening mask gives way to the wall mask.
float depth = plume*(4.9+2.35*(1.-plume)+1.35*(grit-.5));
float cover = 1.-exp2(-depth);
float singe = saturate(veil.g*(.72+.56*grit));
float flake = smoothstep(.36,.91,veil.b)*singe*Plaster;
float3 masonry = Original*lerp(.97,.83,grain.r);
masonry *= lerp(float3(1,1,1),float3(.69,.56,.46),singe);
masonry = lerp(masonry,min(masonry,bare),flake*.74);
float3 carbon = min(masonry,float3(.006,.0045,.0035)*(.65+.7*grit));
float3 outer = lerp(masonry,carbon,cover);
outer *= 1.-saturate(grain.b+.53*fine.b)*(.06+.56*singe);
result = lerp(result,outer*Shade,street);
rough = lerp(rough,lerp(Surface.g,.94,max(cover,singe)),street);
"""
FINISH = "return float4(result, rough);"
CODE = CORE + STREET + FINISH
DUST = CORE + FINISH


def asset(path):
    result = LIB.load_asset(path)
    if not result:
        raise ValueError(path)
    return result


def save(obj):
    if not LIB.save_loaded_asset(obj, False):
        raise ValueError(obj.get_name())


def upload(path):
    t = ue.AssetImportTask()
    for k, v in dict(filename=str(path), destination_path=OUT, destination_name=path.stem,
                     automated=True, replace_existing=False, save=False).items():
        t.set_editor_property(k, v)
    TOOLS.import_asset_tasks([t])
    tex, = t.get_objects()
    if tex.get_name() != path.stem:
        raise ValueError(path.name)
    tex.set_editor_property('srgb', False)
    tex.set_editor_property('compression_settings', ue.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property('mip_gen_settings', ue.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
    tex.set_editor_property('filter', ue.TextureFilter.TF_TRILINEAR)
    tex.set_editor_property('never_stream', True)
    save(tex)


def material(name, family, dust, maps):
    m = TOOLS.create_asset(name, OUT, ue.Material, ue.MaterialFactoryNew())
    m.set_editor_property('used_with_instanced_static_meshes', True)
    m.set_editor_property('used_with_nanite', not dust)
    if dust:
        m.set_editor_property('blend_mode', ue.BlendMode.BLEND_TRANSLUCENT)

    def node(kind, x, y, **props):
        n = MEL.create_material_expression(m, kind, x, y)
        for k, val in props.items():
            n.set_editor_property(k, val)
        return n

    def link(a, b, label='', pin=''):
        if not MEL.connect_material_expressions(a, pin, b, label):
            raise ValueError(f'Cannot connect {label}')

    def export(a, prop, pin=''):
        if not MEL.connect_material_property(a, pin, prop):
            raise ValueError(str(prop))

    def texture(i, sampler):
        cls = ue.MaterialExpressionTextureSample if i < 3 else ue.MaterialExpressionTextureObject
        return node(cls, -1080, 260*i, texture=maps[i], sampler_type=sampler)

    normal = texture(1, KIND.SAMPLERTYPE_NORMAL)
    orm = texture(2, KIND.SAMPLERTYPE_MASKS)
    vertex = node(ue.MaterialExpressionVertexColor, -960, -260)
    local = node(ue.MaterialExpressionVertexInterpolator, -810, -650)
    link(node(ue.MaterialExpressionPreSkinnedPosition, -1130, -650), local)
    inputs = [
        ('LocalCm', local),
        ('WorldCm', node(ue.MaterialExpressionWorldPosition, -1120, -870)),
        ('UV', node(ue.MaterialExpressionTextureCoordinate, -1100, -460)),
        ('Original', texture(0, KIND.SAMPLERTYPE_COLOR)),
        ('Surface', orm),
        ('Shade', vertex),
        ('Lintel', texture(3, KIND.SAMPLERTYPE_MASKS)),
        ('Grain', texture(4, KIND.SAMPLERTYPE_MASKS)),
        ('TileNumber', node(ue.MaterialExpressionScalarParameter, -660, 910,
                            parameter_name='BurnTile', default_value=0.)),
        ('Plaster', node(ue.MaterialExpressionConstant, -660, 1070, r=float(family == 'render'))),
    ]
    code = node(ue.MaterialExpressionCustom, -500, -120, code=DUST if dust else CODE, description='Burnt ruin surface',
                output_type=ue.CustomMaterialOutputType.CMOT_FLOAT4)
    pins = []
    for slot, _ in inputs:
        pin = ue.CustomInput()
        pin.set_editor_property('input_name', slot)
        pins.append(pin)
    code.set_editor_property('inputs', pins)
    for label, src in inputs:
        link(src, code, label)
    for rgb, prop in ((True, PROP.MP_BASE_COLOR), (False, PROP.MP_ROUGHNESS)):
        mask = node(ue.MaterialExpressionComponentMask, -225, -80 if rgb else 120,
                    r=rgb, g=rgb, b=rgb, a=not rgb)
        link(code, mask)
        export(mask, prop)
    export(normal, PROP.MP_NORMAL)
    export(orm, PROP.MP_AMBIENT_OCCLUSION, 'R')
    export(orm, PROP.MP_METALLIC, 'B')
    if dust:
        mlt = node(ue.MaterialExpressionMultiply, -265, 550)
        opacity = node(ue.MaterialExpressionScalarParameter, -660, 710,
                       parameter_name='DustOpacity', default_value=.5)
        link(vertex, mlt, 'A', 'A')
        link(opacity, mlt, 'B')
        export(mlt, PROP.MP_OPACITY)
    MEL.recompile_material(m)
    save(m)


def check_kit(doc):
    """Check the placement axes and material slots of the installed run-14 kit."""
    kit = os.environ.get('CONTENTION_RUIN_KIT')
    if not kit or not (Path(kit)/'manifest.json').is_file():
        raise ValueError(f'Set CONTENTION_RUIN_KIT to the run-14 directory with manifest.json, got {kit!r}')
    raw = (Path(kit)/'manifest.json').read_bytes()
    if sha256(raw).hexdigest() != doc['r14_manifest']:
        raise ValueError('Unexpected kit')
    walls = 0
    pieces = json.loads(raw)['assets']
    for row in pieces:
        key = row['id']
        mesh = asset(f'{BASE}/Pieces/{key}/{key}/StaticMeshes/SM_{key}')
        family = row['family']
        slots = mesh.get_editor_property('static_materials')
        if not slots or mesh.get_num_lods() != 3:
            raise ValueError(key)
        for index, slot in enumerate(slots):
            dust = 'residue' in str(slot.get_editor_property('material_slot_name'))
            expect = f'{BASE}/Materials/M_Ruin_{family}'+('_Dust' if dust else '')
            if mesh.get_material(index) != asset(expect):
                raise ValueError(f'Unexpected material {key} {index}')
        if row['kind'] in ('wall', 'breach'):
            bounds = mesh.get_bounding_box()
            lo, hi = bounds.min, bounds.max
            r = row['LODs'][0]
            a, b = r['bounds_min_m'], r['bounds_max_m']
            expected_cm = tuple(100*v for v in (a[0], -b[1], a[2], b[0], -a[1], b[2]))
            got_cm = (lo.x, lo.y, lo.z, hi.x, hi.y, hi.z)
            error_cm = max(abs(x-y) for x, y in zip(got_cm, expected_cm))
            if key not in doc['pieces'] or error_cm > BOUNDS_TOLERANCE_CM:
                raise ValueError(f'Unexpected dimensions in cm {key} {got_cm} {expected_cm}')
            walls += 1
    ue.log(f'ASH1035 checked {len(pieces)} kit meshes, {walls} wall and breach bounds')


def run(root, verify):
    raw = (root/'ruin_fire.json').read_bytes()
    if sha256(raw).hexdigest() != INDEX:
        raise ValueError('Unexpected release')
    doc = json.loads(raw)
    for path, pin in doc['textures'].items():
        if sha256((root/path).read_bytes()).hexdigest() != pin:
            raise ValueError(path)
    maps = {f: [asset(f'{BASE}/Textures/T_Ruin_{f}_{kind}') for kind in ('basecolor', 'normal', 'orm')]
            for f in FAMILIES}
    plan = [(f'M_BurntRuin_{f}'+('_Dust' if dust else ''), f, dust)
            for f in FAMILIES for dust in (False, True)]
    extra = ['T_Lintel', 'T_AshGrain']
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    if not verify:
        if any(LIB.does_asset_exist(OUT+'/'+name) for name in extra+[row[0] for row in plan]):
            raise ValueError('Use a fresh stage')
        for name in extra:
            upload(root/(name+'.png'))
    fields = [asset(OUT+'/'+n) for n in extra]
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncTextureCompilationFinishAll')
    for size, t in zip((2048, 1024), fields):
        if (t.blueprint_get_size_x() != size or t.blueprint_get_size_y() != size or t.get_editor_property('srgb')
                or t.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_MASKS
                or not t.get_editor_property('never_stream')):
            raise ValueError(t.get_name())
    if not verify:
        for name, f, dust in plan:
            material(name, f, dust, maps[f]+fields)
    mats = [asset(OUT+'/'+name) for name, _, _ in plan]
    if verify:
        check_kit(doc)
        registry = ue.AssetRegistryHelpers.get_asset_registry()
        registry.scan_paths_synchronous([OUT], True)
        options = ue.AssetRegistryDependencyOptions(include_hard_package_references=True,
                                                    include_soft_package_references=False)
        ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    for (name, f, dust), m in zip(plan, mats):
        blend = ue.BlendMode.BLEND_TRANSLUCENT if dust else ue.BlendMode.BLEND_OPAQUE
        if (not m.get_editor_property('used_with_instanced_static_meshes')
                or m.get_editor_property('used_with_nanite') != (not dust)
                or m.get_editor_property('blend_mode') != blend):
            raise ValueError(name)
        if verify:
            params = {str(k) for k in MEL.get_scalar_parameter_names(m)}
            if 'BurnTile' not in params or (dust and 'DustOpacity' not in params):
                raise ValueError(f'{name} parameters {params}')
            # The translucent skirt can compile without normal sampling. Match the installed
            # material's active inputs and require all five hard references in the saved graph.
            saved = set(map(str, registry.get_dependencies(OUT+'/'+name, options) or []))
            for t in maps[f]+fields:
                if t.get_path_name().split('.')[0] not in saved:
                    raise ValueError(f'Missing {t.get_name()} in {name}')
            old = asset(f'{BASE}/Materials/M_Ruin_{f}'+('_Dust' if dust else ''))
            original = list(MEL.get_material_used_textures(old))
            used = MEL.get_material_used_textures(m)
            required = [maps[f][0], maps[f][2]] if dust else maps[f]
            if any(t not in original for t in required) or any(t not in used for t in original+fields):
                raise ValueError(f'{name} baseline {original} burnt {used}')
            before = MEL.get_statistics(old).get_editor_property('num_pixel_shader_instructions')
            after = MEL.get_statistics(m).get_editor_property('num_pixel_shader_instructions')
            ue.log(f'ASH1035 {name} textures {len(original)} to {len(used)} '
                   f'pixel instructions {before} to {after}')
    ue.log(f'ASH1035 checked {len(mats)} materials and two masks verify={verify}')


if __name__ == '__main__':
    run(Path(os.environ['CONTENTION_RUIN_FIRE']), os.environ.get('CONTENTION_RUIN_FIRE_VERIFY') == '1')
