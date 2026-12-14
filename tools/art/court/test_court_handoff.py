"""Small synthetic reports for the integration material gate."""
import unittest
from unittest.mock import patch

import court_handoff as gate


class TestProofFolder(unittest.TestCase):
    def setUp(self):
        self.report=[]
        for state,(record,package) in gate.MODELS.items():
            self.report.append(dict(state=state,record=record,nanite=True,unbound_slots=[],
                asset="/Game/Environment/Buildings/Meshes/"+package+"."+package,
                slots=["Pane","Drape"],materials=[
                    gate.FOLDER+"/M_Court_"+s+".M_Court_"+s for s in ("Pane","Drape")]))

    def issues(self):
        with patch.object(gate,"read",return_value={"slots":["Pane","Drape"]}), \
             patch.object(gate.Path,"is_file",return_value=True):
            return gate.problems(self.report)

    def test_same_material_name_in_wrong_folder(self):
        self.assertFalse(self.issues())
        self.report[0]["materials"][1]=self.report[0]["materials"][1].replace("/Proof","")
        self.assertIn("outside",self.issues()[0])

    def test_even_unreported_grid_fails(self):
        self.report[1]["materials"][0]="/Engine/EngineMaterials/WorldGridMaterial.WorldGridMaterial"
        errors=" ".join(self.issues())
        self.assertIn("Pane",errors)
        self.assertIn("disagrees",errors)

    def test_duplicate_or_missing_state(self):
        self.report[1]["state"]=0
        self.assertTrue(self.issues())
        self.report.pop()
        self.assertTrue(self.issues())
