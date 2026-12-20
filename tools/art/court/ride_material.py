"""Private Unreal study. Swap only the local motion input on the Ardent body."""

from hashlib import sha256
import json
from pathlib import Path

import unreal as ue

FOLDER = "/Game/Bench/Court/Ride"
MASTER = "/Game/Units/Vehicles/Run13/M_Vehicle_adc"

# LP is the undeformed vertex in hull cm. The three motion UVs use only U.
# Keep the original graph on the turret and on all non-participating vehicles.
MOTION = """
if (Frame < 0.) return Original;
int part = (int)round(Binding.x);
if (part < 1 || part > 186) return 0.;
int bank = (part - 173) / 7;
int station = (part - 173) % 7;
int id = part <= 172 ? part-1 : 86*bank+77+station;
float2 uv = float2(2*id+.5, Frame+.5)/512.;
float4 hi = Texture2DSampleLevel(Travel, TravelSampler, uv, 0);
float4 lo = Texture2DSampleLevel(Travel, TravelSampler, uv + float2(1./512.,0), 0);
float4 pose = (hi*256.+lo)*(1./257.)*float4(8.,4.,2.,2.) - float4(4.,1.,1.,1.);
if(part>172) {
    float2 shift = Along.x * (pose.xy - float2(-2.64+.85*station,.46));
    return float3(shift.x,0.,shift.y)*100.;
}
float2 q = pose.xy + pose.zw*Along.x + float2(-pose.w,pose.z)*Elevation.x;
return float3(q.x*100.-LP.x,0.,q.y*100.-LP.z);
"""


def inputs(kit, playback, route):
    pins = json.loads(Path(__file__).with_name("ride_release.json").read_bytes())
    expected = pins.pop("playback")[playback.name]
    if pins != json.loads((kit / "ride.json").read_bytes()):
        raise ValueError("Unexpected hull manifest")
    fbx = kit / pins["file"]
    pixels = playback / "Ride.png"
    raw = (playback / "ride.json").read_bytes()
    if (
        fbx.resolve(strict=True).parent != kit.resolve(strict=True)
        or sha256(fbx.read_bytes()).hexdigest() != pins["sha256"]
        or sha256(raw).hexdigest() != expected
    ):
        raise ValueError("Unexpected Ride input")
    data = json.loads(raw)
    if (
        sha256(pixels.read_bytes()).hexdigest() != data["texture"]
        or sha256((route / "poses.txt").read_text(encoding="ascii").encode("ascii")).hexdigest()
        != data["poses"]
    ):
        raise ValueError("Wrong pose or texture")
    return fbx, pixels, sum(pins["triangles"]), data["seats"]


def install(fbx, pixels, count):
    # The only caller runs after brew.private_stage. Never reuse a partial import.
    lib = ue.EditorAssetLibrary
    if lib.does_directory_exist(FOLDER):
        raise FileExistsError(FOLDER)
    ui = ue.FbxImportUI()
    for name, value in dict(
        import_mesh=True,
        import_as_skeletal=False,
        import_materials=False,
        import_textures=False,
        import_animations=False,
        mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH,
    ).items():
        ui.set_editor_property(name, value)
    for name, value in dict(
        combine_meshes=True,
        remove_degenerates=False,
        convert_scene_unit=True,
        generate_lightmap_u_vs=False,
        auto_generate_collision=False,
        normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
        vertex_color_import_option=ue.VertexColorImportOption.REPLACE,
    ).items():
        ui.static_mesh_import_data.set_editor_property(name, value)

    def acquire(path, name, options):
        task = ue.AssetImportTask()
        for key, value in dict(
            filename=str(path),
            destination_path=FOLDER,
            destination_name=name,
            automated=True,
            replace_existing=False,
            save=False,
            options=options,
        ).items():
            task.set_editor_property(key, value)
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        obj = ue.load_asset(FOLDER + "/" + name)
        if not obj:
            raise RuntimeError(name)
        return obj

    mesh = acquire(fbx, "SM_RideHull", ui)
    # All IDs are exact in half precision. The remaining U values are
    # offsets smaller than one metre, never absolute world coordinates.
    mesh.set_material(0, ue.load_asset(MASTER))
    tex = acquire(pixels, "T_Ride", None)
    for key, value in dict(
        srgb=False,
        never_stream=True,
        compression_settings=ue.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP,
        mip_gen_settings=ue.TextureMipGenSettings.TMGS_NO_MIPMAPS,
        filter=ue.TextureFilter.TF_NEAREST,
    ).items():
        tex.set_editor_property(key, value)
    tex.modify(True)
    for obj in (mesh, tex):
        if not lib.save_loaded_asset(obj, False):
            raise RuntimeError(obj.get_name())
    verts, ids = ue.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, 0)[:2]
    stock = ue.load_asset("/Game/Units/Vehicles/SM_adc_mbt_Hull")
    original, old_ids = ue.ProceduralMeshLibrary.get_section_from_static_mesh(stock, 0, 0)[:2]
    ue.log(f"RIDE imported {len(ids) // 3}, authoring {count}, stock {len(old_ids) // 3}")
    if len(ids) != count * 3 or len(ids) != len(old_ids) or mesh.get_num_sections(0) != 1:
        raise ValueError(f"Imported {len(ids) // 3} triangles, expected {count}")

    def positions(points):
        return {(round(p.x, 2), round(p.y, 2), round(p.z, 2)) for p in points}

    reference, imported = positions(original), positions(verts)
    ue.log(f"RIDE {len(ids) // 3} triangles, {len(reference & imported)} shared positions of {len(reference)}")
    if imported != reference:
        for p in [reference, imported]:
            ue.log("RIDE bounds " + str([(min(a), max(a)) for a in zip(*p)]))
        raise ValueError("Unexpected orientation or changed hull geometry")
    return mesh, tex


def connect(tex):
    lib = ue.MaterialEditingLibrary
    mat = ue.load_asset(MASTER)
    target = lib.get_material_property_input_node(mat, ue.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    if not isinstance(target, ue.MaterialExpressionTransform):
        raise ValueError("Missing local-to-world transform")
    (original,) = lib.get_inputs_for_material_expression(mat, target)
    if not isinstance(
        original, ue.MaterialExpressionCustom
    ) or "GunPitch" not in original.get_editor_property("code"):
        raise ValueError("Missing original gun and wheel movement")

    def node(cls, y, **props):
        item = lib.create_material_expression(mat, cls, -2900, y)
        for k, v in props.items():
            item.set_editor_property(k, v)
        return item

    def uv(i):
        return node(ue.MaterialExpressionTextureCoordinate, 3000 + i * 120, coordinate_index=i)

    sources = dict(
        Original=original,
        LP=node(ue.MaterialExpressionLocalPosition, 3000),
        Binding=uv(1),
        Along=uv(2),
        Elevation=uv(3),
        Frame=node(
            ue.MaterialExpressionScalarParameter, 3500, parameter_name="RideFrame", default_value=-1.0
        ),
        Travel=node(
            ue.MaterialExpressionTextureObject,
            3670,
            texture=tex,
            sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
        ),
    )
    motion = node(
        ue.MaterialExpressionCustom, 3900, code=MOTION, output_type=ue.CustomMaterialOutputType.CMOT_FLOAT3
    )
    inputs = []
    for name in sources:
        entry = ue.CustomInput()
        entry.set_editor_property("input_name", name)
        inputs.append(entry)
    motion.set_editor_property("inputs", inputs)
    for name, src in sources.items():
        if not lib.connect_material_expressions(src, "", motion, name):
            raise RuntimeError(name)
    if not lib.connect_material_expressions(motion, "", target, ""):
        raise RuntimeError("Missing local motion")
    lib.recompile_material(mat)
