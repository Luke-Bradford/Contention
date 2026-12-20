"""Private west lane lighting and material comparison, with the same camera and exposure."""

import json
from math import radians

import unreal as ue
import alder_study
from gun_observe import verify
import reed_study
import till_study
import tread_material

# Preserve the colour carried by the Vale scans. Separate the dark wheel
# hollows from dry litter using the existing roughness, cover and relief.
SURFACE = """
float2 uv = AreaUV.xy;
float active = all(uv>0.) && all(uv<1.) ? saturate(Amount) : 0.;
float bank = TrackData.r - .5;
float roots = TrackData.g;
float growth = TrackData.b;
float green = smoothstep(.50,.84,growth);
float bare = 1. - smoothstep(.05,.35,growth);
float wet = saturate((.92 - Dry.r)*4.5) * bare;
float3 source = Prior.rgb;
float mean = dot(source,float3(.26,.60,.14));
float3 cut = lerp(source, mean.xxx, .22) * float3(.86,.87,.91);
float3 stems = lerp(float3(.31,.36,.32), float3(.64,.55,.44),green);
float3 field = cut * lerp(float3(.77,.77,.77),stems,smoothstep(.20,.62,growth));
field *= max(.19,1.+bank*.94-.61*roots);
float3 earth = cut * float3(.76,.68,.65) * (1.-.30*wet);
field=lerp(field,earth,bare);
float rough = clamp(Dry.r+.34*bank-.19*wet-.12*roots,.29,.98);
return float4(lerp(source,field,active),lerp(Dry.r,rough,active));
"""


# All three channels are neutral at the study boundary. Keep the map's
# variations at the feet of banks. Add a broken clay lip beside each tyre.
RUTS = """
float2 uv = AreaUV.xy;
float3 old = Prior.rgb;
float enable = all(uv > 0.) && all(uv < 1.) ? saturate(Amount) : 0.;
float coarse = TrackData.b;
float damp = TrackData.g;
float ridge = (255. * TrackData.r - 128.) / 100.;
float rut = saturate(-ridge);
float coverage = enable * smoothstep(0.,.23,coarse+.78*rut);
float grain = saturate(.38+1.54*(coarse-.28)+.81*ridge);
float3 clay = float3(.069,.046,.026)*(.54+1.02*grain);
float3 bank = lerp(old,clay,.34)*(1.+.27*ridge);
bank = lerp(bank,float3(.077,.076,.044),.74*smoothstep(.52,.85,coarse));
float3 pressed = float3(.044,.028,.017)*(.92+.52*grain-.51*damp);
float3 colour = lerp(bank,pressed,smoothstep(.19,.82,rut)*(.48+.52*damp));
float rough = clamp(.85+.08*ridge-.48*damp,.31,.94);
return float4(lerp(old,colour,coverage),lerp(Dry.r,rough,coverage));
"""
HEIGHT = "float heightM=(TrackData.r*255.-128.)/1600.;"


def road(root, wanted):
    shoulder, image, digest = verify(root / "Weather", wanted)
    return shoulder, till_study.load_maps({"detail": (image, "T_WestLane_" + digest[:16])})["detail"]


def daylight(world):
    for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.DirectionalLight):
        light = actor.get_component_by_class(ue.DirectionalLightComponent)
        intensity = light.get_editor_property("intensity")
        if intensity > 4:
            actor.set_actor_rotation(ue.Rotator(yaw=-27, pitch=-33), False)
            light.set_intensity(5.84)
            light.set_light_color(ue.LinearColor(1.0, 0.935, 0.849, 1.0), True)
            light.set_editor_property("light_source_angle", 1.34)
            # Screen-space contact rays self-shadow the steep road cut in a
            # crosshatch. Keep the sun's cast shadows and ambient occlusion.
            light.set_editor_property("contact_shadow_length", 0.0)
        else:
            light.set_intensity(intensity * 0.655)
            light.set_light_color(ue.LinearColor(0.60, 0.765, 1.0, 1.0), True)
    for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.ExponentialHeightFog):
        haze = actor.get_component_by_class(ue.ExponentialHeightFogComponent)
        haze.set_start_distance(4800.0)
        haze.set_fog_density(0.035)
    camera, = ue.GameplayStatics.get_all_actors_of_class(world, ue.SceneCapture2D)
    capture = camera.capture_component2d
    post = capture.get_editor_property("post_process_settings")
    for k, v in dict(ambient_occlusion_intensity=1.25, ambient_occlusion_radius=90.0,
                     ambient_occlusion_radius_in_ws=True, ambient_occlusion_power=1.7).items():
        post.set_editor_property("override_" + k, True)
        post.set_editor_property(k, v)
    capture.set_editor_property("post_process_settings", post)


def field(study, world, z):
    # Standing hull only. No incoming drive, invented tracks or prior combat.
    study.route = [(g[0].x, g[0].y, radians(-g[0].hull)) for g in study.groups]
    study.mask = bytes([255]) * (1024 * 1024 * 4)
    reed_study.Study.meadow(study, study.data, z)
    alder_study.replace_plants(world)
    till_study.Study.seed(study, z, lambda _: None)
    mat = study.ground.get_material(0)
    tread_material.connect(mat, study.detail, prefix="Reed", surface=SURFACE, height=reed_study.RELIEF)
    tread_material.connect(mat, study.ruts, prefix="Lane", surface=RUTS, height=HEIGHT)
    ue.MaterialEditingLibrary.recompile_material(mat)
    mid = study.ground.create_dynamic_material_instance(0, mat)
    mid.set_vector_parameter_value("LaneArea", ue.LinearColor(304, 720, 1.0 / 128, 0))
    study.field_mat = mid
    mid.set_vector_parameter_value("ReedArea", ue.LinearColor(240, 672, 1.0 / 256, 0))
    mid.set_scalar_parameter_value("ReedAmount", 1.0)


def plants(study, root, wanted, plants, trees, *, verge=None):
    info = json.loads((root / "Shoulder/reed_field.json").read_bytes())
    if info["map_sha256"] not in wanted:
        raise ValueError("Plant map")
    if verge is None:
        verge, study.ruts = road(root, wanted)
    study.data = info
    study.data['instances'].extend(verge)
    study.hedges = json.loads((root.parent / "Organic/edges.json").read_bytes())["hedge"]
    study.canopies = [
        (*t["at"], t["height_m"]) for t in trees if 254 < t["at"][0] < 480 and 710 < t["at"][1] < 866
    ]
    study.bushes = [
        (p["x"], p["y"], p["radius"], p["height"]) for p in plants
        if p["kind"] == "scrub" and 254 < p["x"] < 480 and 710 < p["y"] < 866
    ]
