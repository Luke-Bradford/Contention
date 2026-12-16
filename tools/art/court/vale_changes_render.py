"""Render paired Vale studies with the two art exports over the same survey."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

import bpy

SHOTS = dict(cottage=(484, 481, 26, 40), barn=(474, 382, 145, 40),
             east=(900, 501, 93, 150))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def finish(root):
    """Use the existing Homes CC0 scans on the reimported plot meshes."""
    library = Path(os.environ['CONTENTION_CC0'])
    package = root/'Farmsteads'
    plots = json.loads((package/'farmsteads.json').read_bytes())['plots']
    for key, plot in plots.items():
        family = root/'Homes'/('SM_'+plot['source']+'.json')
        surfaces = json.loads(family.read_bytes())['surfaces']
        mesh = bpy.context.scene.objects[key].data
        for i, original in enumerate(mesh.materials):
            slot = original.name.split('.')[0]
            if slot not in surfaces or not surfaces[slot][0]:
                continue
            scan, _, tint, rough, metal = surfaces[slot]
            mat = mesh.materials[i] = original.copy()
            tree = mat.node_tree
            new, link = tree.nodes.new, tree.links.new
            shader = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
            uv = new('ShaderNodeUVMap')
            uv.uv_map = mesh.uv_layers[0].name

            def sample(channel):
                tex = new('ShaderNodeTexImage')
                path = library/scan/f'{scan}_2K-JPG_{channel}.jpg'
                tex.image = bpy.data.images.load(str(path), check_existing=True)
                if channel != 'Color':
                    tex.image.colorspace_settings.name = 'Non-Color'
                link(uv.outputs[0], tex.inputs[0])
                return tex.outputs[0]

            colour = new('ShaderNodeVectorMath')
            colour.operation = 'MULTIPLY'
            link(sample('Color'), colour.inputs[0])
            colour.inputs[1].default_value = tint
            vertex = new('ShaderNodeVertexColor')
            vertex.layer_name = mesh.color_attributes[0].name
            painted = new('ShaderNodeVectorMath')
            painted.operation = 'MULTIPLY'
            link(colour.outputs[0], painted.inputs[0])
            link(vertex.outputs[0], painted.inputs[1])
            target = shader.inputs['Base Color']
            if slot in ('Stone', 'Tile', 'Sheet', 'Render', 'Brick', 'Ash'):
                # The last multiply is the per-plot ValeWash stage from #953.
                wash = target.links[0].from_node
                if wash.type != 'VECT_MATH' or wash.operation != 'MULTIPLY':
                    raise ValueError('Missing ValeWash on '+key)
                target = wash.inputs[1]
            link(painted.outputs[0], target)
            scale = new('ShaderNodeMath')
            scale.operation = 'MULTIPLY'
            link(sample('Roughness'), scale.inputs[0])
            scale.inputs[1].default_value = rough
            link(scale.outputs[0], shader.inputs['Roughness'])
            shader.inputs['Metallic'].default_value = metal
            normal = new('ShaderNodeNormalMap')
            normal.uv_map = uv.uv_map
            normal.inputs[0].default_value = .55
            link(sample('NormalGL'), normal.inputs['Color'])
            link(normal.outputs[0], shader.inputs['Normal'])


def main(out, farm_scripts, copse_scripts):
    sys.path[:0] = [str(farm_scripts.resolve()), str(copse_scripts.resolve())]
    import vale_proof
    from vale_farmsteads_proof import replace
    from vale_copse_stage import apply

    scene = bpy.context.scene
    original = Path(bpy.data.filepath)
    root = original.parent
    if original.name != 'ValeOrganic.blend':
        raise ValueError('Expected the original Vale study')
    out.mkdir(parents=True, exist_ok=False)
    data = {'scene': digest(original), 'sources': {}, 'views': {}}
    for k in ('Farmsteads', 'Copse'):
        data['sources'][k] = digest(root/k/(k.lower()+'.json'))
    vale_proof.SHOTS.update(SHOTS)

    def quality(sc, _graph):
        sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
        sc.render.resolution_percentage = 100
        sc.cycles.samples = 16
        sc.cycles.seed = 916
        sc.cycles.use_animated_seed = False
        sc.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
        sc.render.use_simplify = False
        sc.cycles.filter_width = 1.15

    bpy.app.handlers.render_init.append(quality)
    try:
        for phase in ('before', 'after'):
            if phase == 'after':
                replace(root/'Farmsteads')
                finish(root)
                apply(root/'Copse')
            dest = out/phase
            dest.mkdir()
            for name, (_, _, _, height) in SHOTS.items():
                vale_proof.render(dest, [name])
                cam = scene.camera
                pose = dict(matrix=[list(row) for row in cam.matrix_world], lens=cam.data.lens)
                shot = data['views'].setdefault(name, dict(pose=pose, height=height))
                if shot['pose'] != pose or scene.cycles.samples != 16:
                    raise ValueError('Unmatched camera or quality settings')
                png = dest/f'{name}-{height}.png'
                webp = png.with_suffix('.webp')
                fmt = scene.render.image_settings
                previous = fmt.file_format, fmt.quality
                try:
                    fmt.file_format, fmt.quality = 'WEBP', 90
                    bpy.data.images['Render Result'].save_render(str(webp), scene=scene)
                finally:
                    fmt.file_format, fmt.quality = previous
                shot[phase] = {p.suffix[1:]: digest(p) for p in (png, webp)}
                print(phase, name, png.stat().st_size, webp.stat().st_size, flush=True)
    finally:
        bpy.app.handlers.render_init.remove(quality)
    (out/'views.json').write_text(json.dumps(data, indent=2, allow_nan=False)+'\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for key in ('out', 'farm_scripts', 'copse_scripts'):
        parser.add_argument(key, type=Path)
    main(**vars(parser.parse_args(sys.argv[sys.argv.index('--')+1:])))
