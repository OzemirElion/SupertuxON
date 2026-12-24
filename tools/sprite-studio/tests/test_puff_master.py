"""Validate the distributed master project without changing game assets."""
from pathlib import Path
import tempfile
import unittest
from PIL import Image, ImageOps
from build_puff_master import clean_wing_edge

from rig_model import Rig
from sprite_model import SpriteDocument


class PuffMasterTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(__file__).resolve().parents[1]
        self.rig=Rig.load(self.root/"models/puff-small.rig.json")

    def test_wing_cutouts_have_no_cream_fringe(self):
        for name in ("asa-proxima","asa-distante"):
            im=self.rig.image(self.rig.part(name))
            self.assertEqual(clean_wing_edge(im).tobytes(),im.tobytes(),name)
            self.assertTrue(all(max(r,g,b)<=100 for y in range(im.height) for x in range(im.width) for r,g,b,a in [im.getpixel((x,y))] if a),name)

    def test_wing_cleanup_preserves_alpha_of_dark_feathers(self):
        im=Image.new("RGBA",(4,1))
        im.putdata([(40,43,64,255),(255,245,223,253),(86,80,72,253),(38,40,60,92)])
        out=clean_wing_edge(im)
        self.assertEqual(out.size,im.size)
        self.assertEqual(out.getpixel((0,0)),im.getpixel((0,0)))
        self.assertEqual(out.getpixel((1,0)),(0,0,0,0))
        self.assertEqual(out.getpixel((2,0))[3],253)
        self.assertLessEqual(max(out.getpixel((2,0))[:3]),75)
        self.assertEqual(out.getpixel((3,0)),im.getpixel((3,0)))
        self.assertEqual(clean_wing_edge(out).tobytes(),out.tobytes())

    def test_master_hierarchy(self):
        r=self.rig
        self.assertEqual((r.width,r.height),(64,64))
        self.assertEqual(r.hitbox,(16,26,32,32))
        self.assertEqual(len(r.parts),10)
        self.assertEqual(r.part("expressao-gameover").parent,"cabeca")
        self.assertEqual(r.part("palpebra").parent,"cabeca")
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

    def test_fundamental_actions(self):
        r=self.rig
        specs={
            "small-stand-right":(40,10,1),
            "small-idle-right":(40,12,5),
            "small-walk-right":(9,14,2),
            "small-run-right":(9,15,2),
            "gameover":(4,30,1),
        }
        self.assertEqual(set(r.clips),set(specs))
        for name,expected in specs.items():
            with self.subTest(action=name):
                c=r.clips[name]
                self.assertEqual((c.frames,c.fps,c.loop_frame),expected)
                self.assertIsNone(c.loops)
                self.assertTrue(all(c.pose("expressao-gameover",i).opacity == (1 if name=="gameover" else 0) for i in range(c.frames)))
                self.assertFalse(r.possible_clipping(c))
                frames=[r.render(c,i) for i in range(c.frames)]
                self.assertTrue(all(im.size==(64,64) and im.getbbox() for im in frames))
                self.assertGreaterEqual(len({im.tobytes() for im in frames}),min(c.frames,4))
        stand=r.clips["small-stand-right"]
        self.assertEqual(stand.pose("palpebra",0).opacity,0)
        self.assertEqual(stand.pose("palpebra",13).opacity,1)
        self.assertEqual(stand.pose("palpebra",15).opacity,0)
        walk=r.clips["small-walk-right"]
        self.assertTrue(all(walk.pose("palpebra",i).opacity==0 for i in range(walk.frames)))
        gameover=r.clips["gameover"]
        self.assertGreater(gameover.pose("asa-proxima",0).angle-gameover.pose("asa-proxima",2).angle,60)
        self.assertNotEqual(gameover.pose("pe-proximo",0).angle,gameover.pose("pe-proximo",2).angle)

    def test_connected_artwork(self):
        # No disconnected visible limb or stray opaque pixel in these poses.
        for name,clip in self.rig.clips.items():
            for i in range(clip.frames):
                im=self.rig.render(clip,i)
                pixels={(x,y) for x in range(im.width) for y in range(im.height)
                        if im.getpixel((x,y))[3]>100}
                self.assertTrue(pixels,(name,i))
                stack=[pixels.pop()]
                while stack:
                    x,y=stack.pop()
                    for dx in (-1,0,1):
                        for dy in (-1,0,1):
                            coord=(x+dx,y+dy)
                            if coord in pixels:pixels.remove(coord);stack.append(coord)
                self.assertFalse(pixels,(name,i))

    def test_export_and_mirror(self):
        r=self.rig
        with tempfile.TemporaryDirectory() as temp:
            for name,c in r.clips.items():
                mirror=name.endswith("-right")
                p=r.export(c,Path(temp)/name,mirror=mirror)
                doc=SpriteDocument(p)
                direct=doc.resolve(name)
                self.assertEqual((direct.fps,direct.loop_frame,len(direct.frames)),(c.fps,c.loop_frame,c.frames))
                left=doc.resolve(name[:-6]+"-left") if mirror else None
                if left:self.assertEqual(left.loop_frame,c.loop_frame)
                for i,a in enumerate(direct.frames):
                    original=r.render(c,i)
                    self.assertEqual(doc.load_frame(a).tobytes(),original.tobytes())
                    if left:self.assertEqual(doc.load_frame(left.frames[i]).tobytes(),ImageOps.mirror(original).tobytes())


if __name__=="__main__":
    unittest.main()
