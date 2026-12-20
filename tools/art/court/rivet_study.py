"""A stopped Ardent hit twice, the same battle rig and local turf as Strike."""

from math import cos, exp, radians, sin
from pathlib import Path
import unreal as ue

from brew_fittings import cross, unit
from course_study import full_detail, V
from glass_gpu import transform
import hull_fire
from muzzle_gpu import set_data, transform as box
from patina_import import NAMES
from rivet_bake import OBSERVED, check_models, read
from rivet_clock import FRAMES, streak, tick, YAW
from rivet_grass import loading, sweep
from rivet_import import DEST, SOURCE
from ruin_fire_import import asset
import strike_study


def mesh_pose(origin, row):
    # Spur's render mesh is quarter-turned relative to its physics axes.
    return transform([a+b for a, b in zip(origin, row[:3])],
                     [tuple(-v for v in row[6:9]), row[3:6], row[9:12]])


class Study(strike_study.Passage):
    def flash(self, origin):
        # One brief pool of reflected light at the first plate on this paired strike.
        entry = V(*self.hits[0][1:4])
        hull = V(*self.hits[0][4:7])
        p = origin + entry + (entry - hull)*2.5 + V(0, 0, 19)
        light = ue.get_editor_subsystem(ue.EditorActorSubsystem).spawn_actor_from_class(
            ue.PointLight, p, ue.Rotator(), transient=True)
        self.bulb = light.get_component_by_class(ue.PointLightComponent)
        self.bulb.set_mobility(ue.ComponentMobility.MOVABLE)
        self.bulb.set_cast_shadows(False)
        self.bulb.set_attenuation_radius(255.)
        self.bulb.set_light_color(ue.LinearColor(1., .385, .123, 1.))
        self.bulb.set_intensity(0.)

    def armour(self, spawn):
        if hasattr(self, "wreck"):
            raise RuntimeError("Only one rig per private scene")
        super().armour(spawn)
        self.frames, self.sparks, soil, self.paint, self.plate, self.hits = read(
            (self.root / "rivet.txt").read_text(encoding="ascii"))
        origin = self.hull.get_owner().get_actor_location()
        self.xyz = (origin.x, origin.y, origin.z)
        self.flash(origin)
        self.old = asset(SOURCE)
        self.wreck = []
        for top, name in enumerate(("burnt", "seated")):
            point = self.wreck[0].get_socket_location("Turret") if top else origin
            driver = self.turret if top else self.hull
            rot = ue.Rotator(yaw=-90).combine(driver.get_owner().get_actor_rotation())
            c = spawn("Hull", point, rot.yaw, rot.pitch, rot.roll)
            c.set_static_mesh(full_detail("/Game/Units/Vehicles/Combat/Wreck13/SM_adc_mbt_" + name))
            if c.get_material(0) != self.old:
                raise ValueError("Expected the Wreck13 char finish")
            if not top and not all(c.does_socket_exist(key) for key in ("Turret", "Smoke")):
                raise ValueError("Missing ring or outlet")
            self.wreck.append(c)
        self.hull.set_material(0, asset(DEST))
        if any(self.hull.get_custom_primitive_data_index_for_vector_parameter(label) != i*4
               for i, label in enumerate(NAMES)):
            raise ValueError("Wrong scar layout")

        def batch(material, count):
            group = self.make_batch(asset("/Engine/BasicShapes/Cube"))
            group.set_num_custom_data_floats(count)
            group.set_cast_shadow(False)
            group.set_material(0, asset("/Game/Bench/Court/" + material))
            return group

        self.steel = batch("Steel/M_Strike", 4)
        self.gas = batch("Embers/M_HullFire", 11)
        self.marks = {}
        for step, faces in soil.items():
            c = self.make_batch(None)
            pts, indices, normals, colours = [], [], [], []
            for face in faces:
                points = [origin + V(*face[k:k+3]) for k in (0, 3, 6)]
                base = len(pts)
                pts.extend(points)
                indices.extend([base, base+2, base+1])
                u, v = (tuple(face[k+i]-face[i] for i in range(3)) for k in (3, 6))
                normal = V(*unit(cross(u, v)))
                normals.extend([normal]*3)
                r, g, b, a = (round(255*v) for v in face[9:])
                colours.extend([ue.Color(r=r, g=g, b=b, a=a)]*3)
            c.set_cast_shadow(False)
            c.create_mesh_section(0, pts, indices, normals, [], colours, [], False)
            c.set_material(0, asset("/Game/Bench/Court/Skid/M_PlateScuff"))
            self.marks[step] = c

    def stems(self, world):
        # Test the low growth near the landing once. Never touch the tree canopy.
        self.grass = []
        path = list(sweep(self.frames))
        centre = V(*self.xyz) + V(*self.frames[max(self.frames)][:3])
        for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.StaticMeshActor):
            for batch in actor.get_components_by_class(ue.InstancedStaticMeshComponent):
                mesh = batch.get_editor_property("static_mesh")
                if not mesh or not mesh.get_name().startswith(("SM_grass_", "SM_shrub_", "SM_Reed_")):
                    continue
                woody = mesh.get_name().startswith(("SM_shrub_", "SM_Reed_Thorn", "SM_Reed_Briar"))
                box_size = mesh.get_bounds().box_extent
                for i in batch.get_instances_overlapping_sphere(centre, 275., True):
                    pose = batch.get_instance_transform(i, world_space=True)
                    p = pose.translation - V(*self.xyz)
                    s = pose.scale3d
                    width = max(box_size.x*s.x, box_size.y*s.y)
                    curve = loading(path, (p.x, p.y, p.z), width, 2.*box_size.z*s.z)
                    if curve:
                        self.grass.append((batch, i, pose, (s.x, s.y, s.z), curve, .61 if woody else .95))
        ue.log("RIVET compressed plants " + str(len(self.grass)))

    def draw(self, step, *, prior=False, smoke=True, hit=True):
        for batch, index, pose, (x, y, z), curve, bend in self.grass:
            force = max((v for t, v in curve.items() if t <= step), default=0.)
            pose.set_editor_property("scale3d", V(x, y, z*(1.-bend*force)))
            if not batch.update_instance_transform(index, pose, True, True, True):
                raise ValueError("Cannot press the verge")
        arrived = step >= 0
        self.bulb.set_intensity(57.*exp(-.39*step) if 0 <= step < 16 else 0.)
        for c in (self.hull, self.turret):
            c.set_visibility(not (arrived and prior), False)
        for c in self.wreck:
            c.set_visibility(arrived and prior, False)
        self.hull.set_custom_primitive_data_float_array(0, self.paint if arrived and hit else [0.]*32)

        state = self.frames[min(max(self.frames), max(0, step))]
        for k, index in enumerate((3, 2, 4)):
            group, sub = self.seats[index]
            pose = mesh_pose(self.xyz, state[12*k:12*k+12])
            if not group.update_instance_transform(sub, pose, False, True, True):
                raise ValueError("Cannot move released sheet")
            if index == 3:
                set_data(group, sub, self.plate if arrived else (self.plate[0], 0., 0., 0., 0., self.plate[5]))
        for at, mark in self.marks.items():
            mark.set_visibility(step >= at, False)
        self.steel.clear_instances()
        for hit_data, (_, east, north, *_) in zip(self.hits, OBSERVED, strict=True):
            muzzle = (east*100, -north*100, 100*(self.grade.z(east, north)+1.18))
            end = [a+b for a, b in zip(self.xyz, hit_data[1:4])]
            for p, axes, size, values in streak(muzzle, end, step):
                set_data(self.steel, self.steel.add_instance(transform(p, axes, size)), values)
        for spark in self.sparks.get(step, []):
            p = [a+b for a, b in zip(self.xyz, spark[:3])]
            pose = transform(p, [spark[j:j+3] for j in (3, 6, 9)], spark[12:15])
            set_data(self.steel, self.steel.add_instance(pose), spark[15:])

        self.gas.clear_instances()
        if step > 0 and smoke:
            # Smoke only. There is no fire or turret throw in this knockout.
            socket = self.wreck[0].get_socket_location("Smoke")
            age = step/120.
            lean = (.27, .06)
            centre, scale = hull_fire.placement((socket.x*.01, socket.y*.01, socket.z*.01), lean)
            sun = radians(18.)
            values = (0., 0., *lean, 1., (.31+age*.19) % 1., min(.255, age*.77),
                      -cos(sun), -sin(sun), 0., min(12., .42+3.15*age))
            set_data(self.gas, self.gas.add_instance(box(*centre, scale)), values)

    def render(self, world, frame, armour, z):
        super().render(world, lambda *_args, **_kwargs: None, armour, z)
        for sun in ue.GameplayStatics.get_all_actors_of_class(world, ue.DirectionalLight):
            if sun.get_component_by_class(ue.DirectionalLightComponent).get_editor_property("intensity") > 4:
                sun.set_actor_rotation(ue.Rotator(yaw=18, pitch=-28), False)
        self.stems(world)
        focus = (380., -790., self.grade.height(380., 790.))
        for h in (40, 150):
            if self.film:
                self.draw(tick(0))
                frame("Warm", h, YAW, focus=focus)
                for i in range(FRAMES):
                    self.draw(tick(i))
                    frame(f"Shot{i:03d}", h, YAW, focus=focus, moving=True)
                continue
            for name, step in (("Drive", -97), ("Hit", 0), ("Lift", 39), ("Land", 70),
                               ("Old", 378), ("New", 378), ("Clean", 378), ("Marked", 378)):
                self.draw(step, prior=name == "Old", smoke=name not in ("Clean", "Marked"),
                          hit=name != "Clean")
                frame(name, h, YAW, focus=focus)


def record(root, dest, *, film=False):
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    check_models(project / "Content")

    def create(maps, folder):
        study = Study(maps, folder)
        study.film = film
        return study

    strike_study.record(root, dest, reopen=True, study=create)
