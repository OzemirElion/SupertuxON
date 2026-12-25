"""Big Puff neck must not inherit the cheek stripe from the short torso."""
from pathlib import Path
import copy
import unittest
from PIL import Image
from rig_model import Rig, encode_png
from rig_collection import RigCollection
from build_puff_collection import clean_big_torso_neck, projects, repair_big_neck_collection

ROOT=Path(__file__).resolve().parents[1]


class BigNeckTests(unittest.TestCase):
    def setUp(self):
        self.small=Rig.load(ROOT/"models/puff-small.rig.json")
        self.original=self.small.image(self.small.part("tronco")).resize(
            (34,33),Image.Resampling.LANCZOS)

    def test_retouch_preserves_alpha_and_chest(self):
        fixed=clean_big_torso_neck(self.original)
        self.assertEqual(fixed.size,self.original.size)
        self.assertEqual(fixed.getchannel("A").tobytes(),self.original.getchannel("A").tobytes())
        changed=0
        for y in range(33):
            for x in range(34):
                if fixed.getpixel((x,y))!=self.original.getpixel((x,y)):
                    self.assertTrue(15<=x<27 and y<8)
                    changed+=1
        self.assertGreater(changed,10)
        self.assertEqual(clean_big_torso_neck(fixed).tobytes(),fixed.tobytes())
        self.assertEqual(clean_big_torso_neck(self.original,0).tobytes(),self.original.tobytes())

    def test_shared_variants_and_saved_edits(self):
        rigs=projects(self.small)
        fixed=clean_big_torso_neck(self.original)
        for label in ("big","big-wide"):
            r=rigs[label]
            self.assertEqual(r.image(r.part("tronco")).tobytes(),fixed.tobytes())
            r.part("tronco").png=encode_png(self.original)
        rigs["big"].clips["big-walk-right"].fps=19
        actions={"big-walk-right":dict(group="big",clip="big-walk-right",flip_x=False,flip_y=False)}
        collection=RigCollection(rigs,actions)
        expected=copy.deepcopy(collection.as_dict())
        self.assertGreater(repair_big_neck_collection(collection),20)
        for label in ("big","big-wide"):
            for p in expected["rigs"][label]["parts"]:
                if p["name"]=="tronco":
                    p["png"]=rigs[label].part("tronco").png
        self.assertEqual(collection.as_dict(),expected)
        self.assertEqual(repair_big_neck_collection(collection),0)
