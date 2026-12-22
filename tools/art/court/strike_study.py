"""Isolated UE reconstruction of terrain contact before the second salvo."""

from math import cos, radians, sin

import unreal as ue

import alder_study
import alloy_material
import alloy_study
from alloy_grade import Grade, fringe
from ardent_import import DEST
from course_study import V, full_detail
import furrow_study
import gun_material
from muzzle_gpu import set_data, transform
from ruin_fire_import import asset
import silt_study
import sod_ground
from spur_import import DEST as SPUR
from spur_sheet import BANK, NAMES
from strike_ground import bend, compression, shoulder, verify
from tread_grade import fit
import tread_material


# Pressed leaves still show through on the firmer turf. The displaced loam
# comes from the adjoining bank. Leave the grade to carry the broad hollows.
SURFACE = """
float2 uv = AreaUV.xy;
float live = all(uv>0.) && all(uv<1.) ? saturate(Amount) : 0.;
float3 mark = saturate(float3(1.-TrackData.r,TrackData.gb))*live;
float growth = smoothstep(.018,.075,Prior.g-Prior.r+.026);
float clod = smoothstep(.04,.22,Clay.r);
float edge = mark.b*(1.-smoothstep(.24,.78,mark.r));
float press = saturate(mark.r*(.86+.56*clod));
float lost = saturate(mark.g*(1.54-.24*growth)+.2*press);
float3 sod = Prior.rgb*lerp(float3(1.,1.,1.),float3(.55,.47,.33),press);
float3 bed = lerp(Clay.rgb,Mud.rgb,.51)*float3(.36,.31,.28);
float3 used = lerp(sod,bed*(1.-.37*press),lost);
float3 lip = lerp(Clay.rgb,Prior.rgb,.55)*float3(1.25,1.06,.77);
return float4(lerp(used,lip,edge),lerp(Dry.r,.72,lost));
"""


class Passage(alloy_study.Study):
    pasture = sod_ground.PASTURE
    margin = None
    laid = sod_ground.LAID

    def arrange(self, z):
        self.grade = Grade((self.root / "lane.bin").read_bytes(), z,
                           contact=lambda x, y: compression(self.mask, x, y))

    def plant(self, batch, x, y, yaw, width, height, woody):
        load, direction = self.contact(self.mask, self.route, x, y, width, woody)
        w = width * (1. - .31 * load)
        height *= 1. - (.88 if woody else .97) * load
        level = self.grade.height(x, y) - (.048 if woody else .018)
        angle = direction if load > .55 else yaw
        batch.add_instance(transform(x, -y, level, (width, w, height), -angle))

    def scrub(self, batch, x, y, yaw, scale, z):
        self.plant(batch, x, y, yaw, scale, scale, True)

    def blades(self, batch, x, y, yaw, scale, z):
        self.plant(batch, x, y, yaw, scale, scale, False)

    def edge(self):
        groups = {}
        # Seed the identical verge first. Lower growth only under actual traffic.
        raw = Grade(self.grade.raw, self.grade.z, contact=lambda x, y: 0.)

        def place(name, x, y, a, w, h):
            if name not in groups:
                mesh = full_detail(alder_study.DEST + "/SM_Reed_" + name)
                groups[name] = self.make_batch(mesh)
                groups[name].set_cast_shadow(False)
            self.plant(groups[name], x, y, a, w, h, False)

        for tuft in fringe(raw, parked=False):
            place(*tuft)
        for tuft in shoulder(raw, self.data["instances"]):
            place(*tuft)

        if self.sod:
            for tuft in sod_ground.patches(raw, self.data["instances"]):
                place(*tuft)

        # The fallow plot has shorter tufts along its last cultivation passes.
        for key, x, y, a, w, h in self.litter:
            if not (260 < x < 460 and 710 < y < 850):
                continue
            kind = ("Seed", "Trash", "Bent", "Straw")[int(key) // 2]
            name = kind + "_" + str(int(key) % 2)
            place(name, x, y, a, w, h)
        ue.log("STRIKE low plants " + str(sum(g.get_instance_count() for g in groups.values())))

    def armour(self, spawn):
        state = self.poses[1200]
        vehicle = asset("/Game/Units/Vehicles/Run13/M_Vehicle_adc")
        gun_material.connect(vehicle)
        alloy_material.plate(vehicle)
        x, y, heading = state[:3]
        bed = fit(self.grade.height, x, y, heading)
        ue.log("STRIKE bed " + str(bed))
        pos = V(100 * x, -100 * y, 100 * (bed.height + bed.low + .0175))
        self.hull = spawn("Hull", pos, *bed.rotation(heading))
        if not self.hull.does_socket_exist("Turret"):
            raise ValueError("Turret ring")
        self.turret = spawn("Turret", self.hull.get_socket_location("Turret"), state.aim)
        if self.hull.get_material(0) != vehicle or self.turret.get_material(0) != vehicle:
            raise ValueError("Expected Run 13")
        moving = self.turret.create_dynamic_material_instance(0, vehicle)
        moving.set_scalar_parameter_value("OnTurret", 1.)
        # LEVEL bore at tick 1200. (1200 - 617) / 20 = 29.15 s since gun loss.
        moving.set_scalar_parameter_value("GunLoss", float(state.disarmed))
        drop = -6.5 * state.disarmed
        stroke = -52. * state.disarmed
        moving.set_scalar_parameter_value("GunPitch", drop)
        moving.set_vector_parameter_value("SlideCm", ue.LinearColor(
            stroke * cos(radians(drop)), 0., stroke * sin(radians(drop)), 0.))

        def batch(path):
            group = self.make_batch(full_detail(path))
            group.set_num_custom_data_floats(6)
            group.set_forced_lod_model(1)
            return group

        def seat(group, owner, xyz, yaw, seed):
            point = owner.get_actor_transform().transform_location(V(*xyz))
            angle = ue.Rotator(yaw=yaw).combine(owner.get_actor_rotation())
            pose = ue.Transform(location=point)
            pose.set_editor_property("rotation", angle.quaternion())
            index = group.add_instance(pose)
            set_data(group, index, (seed, 0., 0., 0., 0., xyz[0] * .01))
            return group, index

        owner = self.hull.get_owner()
        seat(batch(DEST + "/SM_Ardent_Rail"), owner, (0, 0, 0), -90, .17)
        seat(batch(DEST + "/SM_Ardent_Rack"), self.turret.get_owner(), (0, 0, 0), -90, .35)
        plates = [batch(SPUR + "/SM_Spur_" + name) for name in NAMES]
        self.seats = []
        for i, bank in enumerate(BANK):
            side = -1 if i < 7 else 1
            self.seats.append(seat(plates[bank], owner, (-300 + 97 * (i % 7), side * 189, 124),
                                   -90 * side, ((i * 37 + 11) % 97) / 97))

    def contact(self, mask, route, x, y, width, woody):
        load, angle = bend(mask, route, x, y, width, woody)
        if self.sod:
            load = min(1., load*1.38)
        return load, angle

    def render(self, world, frame, armour, z):
        ground, mid = self.field(world, z, contact=self.contact)
        laid = sod_ground.laid_grass(self.route, self.grade.contact) if self.sod else None
        alloy_study.refine(self.ground, self.grade, traffic=True, laid=laid, margin=self.margin)
        self.ground.set_material(0, mid)
        if self.sod:
            alloy_material.meadow(ground, self.maps["growth"], pasture=self.pasture,
                                  contact=self.laid, margin=self.margin is not None)
        else:
            alloy_material.meadow(ground, self.maps["growth"])
        mid.set_vector_parameter_value("RootArea", ue.LinearColor(240, 672, 1. / 256, 0))
        mid.set_scalar_parameter_value("RootAmount", 1.)
        scans = alloy_material.sources(ground, with_growth=self.sod)
        pins = {key: (scans[key], "RGB") for key in ("Clay", "Mud")}
        if self.sod:
            for key in ("Mask", "Lane", "Grass", "Stones", "Growth"):
                pins[key] = scans[key], "RGB"
            pins["Strip"] = alloy_material.node(ground, ue.MaterialExpressionVertexColor), ""
        tread_material.connect(ground, self.maps["traffic"], prefix="Passage",
                               surface=sod_ground.CONTACT if self.sod else SURFACE, surface_inputs=pins)
        ue.MaterialEditingLibrary.recompile_material(ground)
        mid.set_vector_parameter_value("PassageArea", ue.LinearColor(336, 752, 1. / 64, 0))
        mid.set_scalar_parameter_value("PassageAmount", float(self.loaded))
        if (mid.get_texture_parameter_value("PassageMask") != self.maps["traffic"]
                or mid.get_scalar_parameter_value("PassageAmount") != float(self.loaded)):
            raise ValueError("Missing passage layer")
        alloy_material.grass()
        self.edge()
        self.armour(armour)
        for sun in ue.GameplayStatics.get_all_actors_of_class(world, ue.DirectionalLight):
            if sun.get_component_by_class(ue.DirectionalLightComponent).get_editor_property("intensity") > 4:
                sun.set_actor_rotation(ue.Rotator(yaw=-52, pitch=-28), False)
        ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
        for name, x, y, yaw in (("Lane", 368, 785, -90), ("Pivot", 354, 778, -90), ("Impact", 380, 790, 90)):
            for h in (150, 40):
                frame(name, h, yaw, focus=(x, -y, self.grade.height(x, y)))


def record(root, dest, *, reopen=False, loaded=True, study=Passage, sod=False):
    poses, _, mask, traffic = verify(root / "Passage")
    litter = []
    maps = alloy_study.layers_for(root, reopen, litter=litter)
    maps["traffic"] = silt_study.maps({"detail": traffic}, reopen)["detail"]
    trial = study(maps, root)
    trial.sod = sod
    trial.loaded, trial.poses, trial.litter = loaded, poses, litter
    trial.route = [state[:3] for tick, state in poses.items() if tick <= 1200] if loaded else []
    trial.mask = mask if loaded else bytes((255, 0, 0, 255)) * (1024 * 1024)
    furrow_study.record(root, root.parent / "Organic", dest, travel=trial, prepare=trial.arrange)
