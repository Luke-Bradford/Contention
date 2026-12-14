"""Isolate Nanite fallback reduction from source tangents. Only the temporary editor session changes."""
from pathlib import Path
import sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from bloom_project import FIELD,read,digest,independent
work=FIELD/"Bevel"
trial=work/"Trial"
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=trial:
    raise ValueError("Private trial required")
name="SM_village_house_4"
p=independent(trial/"Content/Bench/Field/Bevel/Reference"/(name+".uasset"),trial)
sha=digest(p)
if read(work/"result.json")[name]["sha256"]!=sha:
    raise ValueError("Reimport the reference before measuring reduction")
obj=u.load_asset("/Game/Bench/Field/Bevel/Reference/"+name)
for fraction in (1.,.35,.18,.12,.065,.045,.03):
    u.log("Testing proportion "+str(fraction))
    ns=obj.get_editor_property("nanite_settings")
    ns.set_editor_property("explicit_tangents",False)
    ns.set_editor_property("fallback_target",u.NaniteFallbackTarget.PERCENT_TRIANGLES)
    ns.set_editor_property("fallback_percent_triangles",fraction)
    obj.set_editor_property("nanite_settings",ns)
    u.log("Triangles "+str(obj.get_num_triangles(0)))
if digest(p)!=sha:
    raise ValueError("File changed")
u.log("Fallback sweep finished")
