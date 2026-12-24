"""Regression: no artificial bright stripe from head edge interpolation."""
from pathlib import Path
import unittest
from PIL import Image
from rig_model import Rig, resize_head_neck_safe
from build_puff_collection import projects


class NeckSeamTests(unittest.TestCase):
    def setUp(self):
        self.rig=Rig.load(Path(__file__).resolve().parents[1]/"models/puff-small.rig.json")

    def test_animated_neck_ringing(self):
        r=self.rig
        old=r.as_dict()
        c=r.clips["small-stand-right"]
        # Previously these navy pixels jumped from blue ~76 to 88–91
        # in the fractional 5th/15th frames, or 83–87 in the 10th.
        for i,y in ((5,38),(10,39),(15,38)):
            im=r.render(c,i)
            for x in range(22,28):
                rr,g,b,a=im.getpixel((x,y))
                self.assertGreaterEqual(a,250,(i,x,y))
                self.assertLessEqual(b,82,(i,x,y,rr,g,b))
        self.assertEqual(r.as_dict(),old)

    def test_resize_keeps_neck_palette_stable(self):
        # Flat navy patch with a transparent hard edge. Verify the
        # lower neck never receives a Lanczos overshoot above original blue.
        im=Image.new("RGBA",(10,12))
        im.paste((50,52,78,255),(0,0,10,8))
        result=resize_head_neck_safe(im,(10,15),5,5)
        for y in range(8,15):
            for x in range(1,9):
                rr,g,b,a=result.getpixel((x,y))
                if a>=128:
                    self.assertLessEqual(b,78,(x,y,rr,g,b))
        self.assertEqual(result.size,(10,15))

    def test_big_head_retains_dimensions_and_joint(self):
        big=projects(self.rig)["big"]
        p=big.part("cabeca")
        self.assertEqual(big.image(p).size,(39,30))
        self.assertEqual(p.pivot_x,self.rig.part("cabeca").pivot_x)
        self.assertAlmostEqual(p.pivot_y,self.rig.part("cabeca").pivot_y*30/26)

if __name__=="__main__":
    unittest.main()
