"""UE Python. Import and reopen one #904 texture and additive material in Bench/Court only."""
import hashlib
import json
import os
from pathlib import Path
import sys

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from combat_import import FOLDER, LIB, MEL, TOOLS, texture


NAME = 'M_MG_Burst'
SHEET = 'mg_burst.png'
# Input 4 takes (cell + .5) / 64, compatible with the existing flip material's 63.99 multiplier.
# Compute derivatives before the clamp. Restrict both trilinear taps to the chosen tile.
SAMPLE = """
float cell = floor(saturate(Pick) * 63.99);
float2 tile = float2(fmod(cell,8.0),floor(cell/8.0));
float2 dx = ddx(LocalUV * 256.0);
float2 dy = ddy(LocalUV * 256.0);
float level = min(5.0, 0.5 * log2(max(1.0,max(dot(dx,dx),dot(dy,dy)))));
float margin = 0.501 * exp2(ceil(level)) / 256.0;
float2 uv = (tile + clamp(LocalUV, margin, 1.0-margin)) * 0.125;
float4 sampleRGBA = Texture2DSampleLevel(Sheet, SheetSampler, uv, level);
return sampleRGBA * float4(GainR, GainG, GainB, Strength);
"""


def make(sheet):
    mat = TOOLS.create_asset(NAME, FOLDER, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property('blend_mode', ue.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property('shading_model', ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property('used_with_instanced_static_meshes', True)

    def node(cls, x, y, **props):
        n = MEL.create_material_expression(mat, cls, x, y)
        for key, value in props.items():
            n.set_editor_property(key, value)
        return n

    def link(src, dst, key):
        if not MEL.connect_material_expressions(src, '', dst, key):
            raise ValueError(key)

    sources = [
        ('Sheet', node(ue.MaterialExpressionTextureObject, -920, -330, texture=sheet,
                       sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_MASKS)),
        ('LocalUV', node(ue.MaterialExpressionTextureCoordinate, -920, -120)),
    ]
    for i, name in enumerate(('GainR', 'GainG', 'GainB', 'Strength', 'Pick')):
        sources.append((name, node(ue.MaterialExpressionPerInstanceCustomData, -920, i*120, data_index=i,
                                   const_default_value=1.0 if i < 4 else 0.)))
    expr = node(ue.MaterialExpressionCustom, -550, -110, code=SAMPLE, description='MG flash and trace',
                output_type=ue.CustomMaterialOutputType.CMOT_FLOAT4)
    pins = []
    for name, _ in sources:
        pin = ue.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
    expr.set_editor_property('inputs', pins)
    for name, src in sources:
        link(src, expr, name)
    for rgb, prop in ((True, ue.MaterialProperty.MP_EMISSIVE_COLOR), (False, ue.MaterialProperty.MP_OPACITY)):
        mask = node(ue.MaterialExpressionComponentMask, -260, 0 if rgb else 230, r=rgb, g=rgb, b=rgb, a=not rgb)
        link(expr, mask, '')
        if not MEL.connect_material_property(mask, '', prop):
            raise ValueError(str(prop))
    MEL.recompile_material(mat)
    if not LIB.save_loaded_asset(mat, False):
        raise RuntimeError(NAME)


def run(root, verify):
    target = FOLDER+'/Textures/T_mg_burst'
    path = FOLDER+'/'+NAME
    source = root/SHEET
    doc = json.loads((root/'burst.json').read_bytes())
    if doc['texture'] != SHEET or hashlib.sha256(source.read_bytes()).hexdigest() != doc['sha256']:
        raise ValueError('Changed atlas')
    mips = ue.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE
    filtering = ue.TextureFilter.TF_TRILINEAR
    if not verify:
        if LIB.does_asset_exist(path) or LIB.does_asset_exist(target):
            raise ValueError('Use a fresh stage or verify the installed pair')
        sheet = LIB.load_asset(texture(source, True))
        sheet.set_editor_property('never_stream', True)
        sheet.set_editor_property('mip_gen_settings', mips)
        sheet.set_editor_property('filter', filtering)
        if not LIB.save_loaded_asset(sheet, False):
            raise RuntimeError(target)
        make(sheet)
    sheet, mat = LIB.load_asset(target), LIB.load_asset(path)
    # GPU-enabled commandlets can see the placeholder size while Oodle is encoding the atlas.
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncTextureCompilationFinishAll')
    if (not sheet or sheet.blueprint_get_size_x() != 2048 or sheet.blueprint_get_size_y() != 2048
            or sheet.get_editor_property('srgb') or not sheet.get_editor_property('never_stream')
            or sheet.get_editor_property('compression_settings') != ue.TextureCompressionSettings.TC_MASKS
            or sheet.get_editor_property('filter') != filtering or sheet.get_editor_property('mip_gen_settings') != mips):
        raise ValueError(target)
    if (not mat or not mat.get_editor_property('used_with_instanced_static_meshes')
            or mat.get_editor_property('blend_mode') != ue.BlendMode.BLEND_ADDITIVE
            or mat.get_editor_property('shading_model') != ue.MaterialShadingModel.MSM_UNLIT):
        raise ValueError(path)
    if verify:
        # A headless commandlet has no rendered texture list. Check the saved package dependency.
        registry = ue.AssetRegistryHelpers.get_asset_registry()
        registry.scan_paths_synchronous([FOLDER], True)
        options = ue.AssetRegistryDependencyOptions(include_hard_package_references=True,
                                                    include_soft_package_references=False)
        deps = registry.get_dependencies(path, options) or []
        if target not in map(str, deps):
            raise ValueError(f'{path} missing {target} in {deps}')
    ue.log(f'MG904 checked linear 2048 atlas and additive ISM material, verify={verify}')


if __name__ == '__main__':
    run(Path(os.environ['CONTENTION_BURST']), os.environ.get('CONTENTION_BURST_VERIFY') == '1')
