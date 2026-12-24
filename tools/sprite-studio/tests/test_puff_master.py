"""Validate the distributed master project without changing game assets."""
from pathlib import Path
import tempfile
import unittest
from PIL import ImageOps

from rig_model import Rig
from sprite_model import SpriteDocument


class PuffMasterTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(__file__).resolve().parents[1]
        self.rig=Rig.load(self.root/"models/puff-small.rig.json")

    def test_master_hierarchy(self):
        r=self.rig
        self.assertEqual((r.width,r.height),(64,64))
        self.assertEqual(r.hitbox,(16,26,32,32))
        self.assertEqual(len(r.parts),8)
        self.assertEqual(r.part("pe-proximo").parent,"perna-proxima")
        self.assertEqual(r.part("pe-distante").parent,"perna-distante")
        for name in ("cabeca","asa-proxima","asa-distante","perna-proxima","perna-distante"):
            self.assertEqual(r.part(name).parent,"tronco")
        self.assertEqual(r.part("tronco").parent,"")
        self.assertTrue(r.render(r.clips["small-stand-right"],0).getbbox())

    def test_walk_alternation_and_ground(self):
        r=self.rig;c=r.clips["small-walk-right"]
        self.assertEqual((c.frames,c.fps,c.loop_frame),(9,14,2))
        self.assertEqual(r.possible_clipping(c),[])
        frames=[r.render(c,i) for i in range(c.frames)]
        self.assertEqual(len({im.tobytes() for im in frames}),9)
        self.assertTrue(all(im.size==(64,64) and im.getbbox() for im in frames))
        for i in range(1,9):
            world=r.world(c,i)
            self.assertLess(abs(world["pe-proximo"].y-54),6)
            self.assertLess(abs(world["pe-distante"].y-54),6)
        for i in (1,5):
            world=r.world(c,i)
            near=world["pe-proximo"].x
            far=world["pe-distante"].x
            self.assertGreater((near-far)*(1 if i==1 else -1),10)
        self.assertEqual(c.frame_at(9/14+0.001),1)

    def test_export_and_mirror(self):
        r=self.rig;c=r.clips["small-walk-right"]
        with tempfile.TemporaryDirectory() as temp:
            p=r.export(c,Path(temp)/"test",mirror=True)
            doc=SpriteDocument(p)
            right=doc.resolve(c.name)
            left=doc.resolve("small-walk-left")
            self.assertEqual((right.fps,right.loop_frame),(14,2))
            self.assertEqual(left.loop_frame,2)
            for i,(a,b) in enumerate(zip(right.frames,left.frames)):
                original=r.render(c,i)
                self.assertEqual(doc.load_frame(a).tobytes(),original.tobytes())
                self.assertEqual(doc.load_frame(b).tobytes(),ImageOps.mirror(original).tobytes())


if __name__=="__main__":
    unittest.main()
