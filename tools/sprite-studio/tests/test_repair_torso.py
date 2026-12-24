from pathlib import Path
import tempfile
import unittest
from rig_model import Rig, encode_png
from build_puff_master import fix_torso_seam
from repair_puff_torso import repair


class TorsoRepairTests(unittest.TestCase):
    def setUp(self):
        self.master=Path(__file__).resolve().parents[1]/"models/puff-small.rig.json"

    def test_repair_preserves_custom_wings_and_pixels(self):
        rig=Rig.load(self.master)
        torso=rig.part("tronco")
        image=rig.image(torso).copy()
        # Recreate the original 13-pixel row using the exact old fill.
        for x in range(12,25):
            image.putpixel((x,6),(26,28,44,image.getpixel((x,6))[3]))
        torso.png=encode_png(image)
        # Simulate a user's manually modified wing.
        wing=rig.part("asa-proxima")
        custom=rig.image(wing).copy()
        x,y=next((x,y) for y in range(custom.height) for x in range(custom.width)
                 if custom.getpixel((x,y))[3]>200)
        custom.putpixel((x,y),(0,0,0,0));wing.png=encode_png(custom)
        with tempfile.TemporaryDirectory() as td:
            src=Path(td)/"manual.rig.json";dst=Path(td)/"fixed.rig.json"
            rig.save(src);original=src.read_bytes()
            self.assertEqual(repair(src,dst),13)
            after=Rig.load(dst)
            self.assertEqual(src.read_bytes(),original)
            self.assertEqual(after.clips,rig.clips)
            for p,q in zip(rig.parts,after.parts):
                if p.name!="tronco":self.assertEqual(p,q)
                else:
                    self.assertEqual((p.pivot_x,p.pivot_y,p.parent,p.rest),
                                     (q.pivot_x,q.pivot_y,q.parent,q.rest))
            fixed=after.image(after.part("tronco"))
            self.assertEqual(fixed.getchannel("A").tobytes(),image.getchannel("A").tobytes())
            self.assertEqual([(x,y) for y in range(image.height) for x in range(image.width)
                              if fixed.getpixel((x,y))!=image.getpixel((x,y))],
                             [(x,6) for x in range(12,25)])
            self.assertEqual(fix_torso_seam(fixed).tobytes(),fixed.tobytes())
            with self.assertRaises(FileExistsError):repair(src,dst)

    def test_distributed_master_already_fixed(self):
        r=Rig.load(self.master)
        im=r.image(r.part("tronco"))
        self.assertEqual(fix_torso_seam(im).tobytes(),im.tobytes())
        self.assertFalse(any(im.getpixel((x,6))[:3]==(26,28,44) for x in range(12,25)))

if __name__=="__main__":
    unittest.main()
