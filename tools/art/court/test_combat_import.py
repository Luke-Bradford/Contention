"""Exercise both paths without loading the editor."""
import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


class MaterialUsage(unittest.TestCase):
    def test_loam_usage(self):
        for exists, enabled, slot in [(False, False, 'Loam'), (True, False, 'Loam'),
                                      (True, True, 'Loam'), (True, False, 'BurntSteel')]:
            ue = MagicMock()
            lib = ue.EditorAssetLibrary
            lib.does_asset_exist.return_value = exists
            mat = (lib.load_asset.return_value if exists else
                   ue.AssetToolsHelpers.get_asset_tools().create_asset.return_value)
            mat.get_editor_property.return_value = enabled
            with patch.dict(sys.modules, unreal=ue, asset_import=MagicMock()), \
                    patch.object(sys, 'path', sys.path.copy()):
                api = runpy.run_path(str(Path(__file__).with_name('combat_import.py')))
                self.assertIs(api['paint'](slot), mat)
            if slot == 'Loam' and not enabled:
                mat.set_editor_property.assert_called_once_with('used_with_instanced_static_meshes', True)
                ue.MaterialEditingLibrary.recompile_material.assert_called_once_with(mat)
                lib.save_loaded_asset.assert_called_once_with(mat, False)
            else:
                mat.set_editor_property.assert_not_called()
                lib.save_loaded_asset.assert_not_called()
