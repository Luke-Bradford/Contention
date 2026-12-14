"""Editor-only stencil change in the private parked copy."""
from pathlib import Path
import sys
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from footboard_project import WORK,PAINT,digest,read
from footboard_print import ink,save

TRIAL=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if TRIAL!=WORK/"Tyre/Trial" or "press" in read(TRIAL.parent/"model.json"):raise ValueError("Check parked project")
asset=u.load_asset("/Game/"+PAINT[8:-7])
mel=u.MaterialEditingLibrary
rim=mel.get_material_property_input_node(asset,u.MaterialProperty.MP_BASE_COLOR)
mask,=[q for q in mel.get_inputs_for_material_expression(asset,rim) if isinstance(q,u.MaterialExpressionComponentMask)]
body,=[q for q in mel.get_inputs_for_material_expression(asset,mask) if isinstance(q,u.MaterialExpressionCustom)]
if body.get_editor_property("description")!="Enamel":raise ValueError("Cab shader")
text=body.get_editor_property("code")
body.set_editor_property("code",ink(text))
mel.recompile_material(asset)
if not u.EditorAssetLibrary.save_loaded_asset(asset,False):raise ValueError("Save failed")
save("Tyre")
u.log("Verified open stencil on parked cab")
