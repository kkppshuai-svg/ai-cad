import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/"mechanical"))
from design import design
import cadquery as cq

class CivilDesignTest(unittest.TestCase):
    def test_missing_recipe_and_step(self):
        req=dict(drawing="snap_lid",candidates=["battery_cradle","strain_relief_comb"],scale=1.,cooling=.009,tolerance=.004)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"lid.step"
            result=design(req,path)
            self.assertTrue(result["qualified"])
            self.assertLessEqual(len(result["attempts"]),2)
            part=cq.importers.importStep(str(path)).val()
            self.assertTrue(part.isValid())
            self.assertEqual(len(part.Solids()),1)
            self.assertAlmostEqual(part.Volume(),result["attempts"][-1][-1][-1],places=5)
    def test_unknown_drawing(self):
        self.assertFalse(design(dict(drawing="unknown",candidates=["snap_lid"],scale=1.,cooling=.009,tolerance=.004))["qualified"])
