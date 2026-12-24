import math
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageOps

from rig_model import Rig, RigError, Clip, Transform, cut_polygon, reference_frame, rotate
from sprite_model import SpriteDocument


def square(color=(255,0,0,255)):
    return Image.new("RGBA",(6,6),color)


class RigTests(unittest.TestCase):
    def setUp(self):
        self.rig=Rig()
        self.body=self.rig.add_part("body",square(),origin=(20,30))
        self.wing=self.rig.add_part("wing",square((0,255,0,255)),parent="body",origin=(30,30))
        self.clip=self.rig.clips["small-walk-right"]

    def test_hierarchy_and_layer_order(self):
        world=self.rig.world(None,0)
        self.assertEqual((world["body"].x,world["body"].y),(23,33))
        self.assertEqual((world["wing"].x,world["wing"].y),(33,33))
        rest=self.rig.render(None,0)
        self.assertEqual(rest.getpixel((22,32)),(255,0,0,255))
        self.assertEqual(rest.getpixel((32,32)),(0,255,0,255))
        self.clip.tracks["body"]={0:Transform(0,0,90)}
        world=self.rig.world(self.clip,0)
        self.assertAlmostEqual(world["wing"].x,23)
        self.assertAlmostEqual(world["wing"].y,43)
        rotated=self.rig.render(self.clip,0)
        self.assertEqual(rotated.getpixel((22,42)),(0,255,0,255))
        self.assertEqual(rotated.getpixel((32,32)),(0,0,0,0))

    def test_change_pivot_and_parent_preserve_rest_artwork(self):
        before=self.rig.render(None,0).tobytes()
        self.rig.change_pivot("wing",1,2)
        self.assertEqual(self.rig.render(None,0).tobytes(),before)
        self.rig.change_parent("wing","")
        self.assertEqual(self.rig.render(None,0).tobytes(),before)
        self.rig.change_parent("wing","body")
        self.assertEqual(self.rig.render(None,0).tobytes(),before)
        with self.assertRaises(RigError):self.rig.change_parent("body","wing")

    def test_loop_pose_interpolation(self):
        self.clip.frames=9;self.clip.loop_frame=2
        self.clip.tracks["wing"]={0:Transform(100,0,0),1:Transform(0,0,350),
                                  5:Transform(8,0,10)}
        self.assertEqual(self.clip.pose("wing",0).x,100)
        self.assertAlmostEqual(self.clip.pose("wing",3).x,4)
        self.assertAlmostEqual(self.clip.pose("wing",3).angle%360,0)
        self.assertAlmostEqual(self.clip.pose("wing",7).x,4)
        self.assertEqual(self.clip.frame_at(9/self.clip.fps+0.00001),1)
        self.clip.loops=1
        self.assertEqual(self.clip.pose("wing",8).x,8)
        self.assertEqual(self.clip.frame_at(10),8)

    def test_opacity_and_cycles(self):
        self.clip.tracks["body"]={0:Transform(opacity=0)}
        self.assertFalse(self.rig.render(self.clip,0).getbbox())
        self.wing.parent="wing"
        with self.assertRaises(RigError):self.rig.validate()
        self.wing.parent="body"
        self.clip.tracks["body"][0].opacity=float("nan")
        with self.assertRaises(RigError):self.rig.validate()

    def test_cut_polygon(self):
        im=Image.new("RGBA",(16,16))
        im.paste(square(),(4,5))
        piece,origin=cut_polygon(im,[(4,5),(10,5),(10,11),(4,11)])
        self.assertEqual(origin,(4,5))
        self.assertEqual(piece.size,(6,6))
        self.assertEqual(im.size,(16,16))
        with self.assertRaises(RigError):cut_polygon(im,[(0,0),(1,0),(0,1)])

    def test_saved_project_and_native_export(self):
        self.clip.tracks["body"]={1:Transform(0,0,0),5:Transform(0,-4,0)}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=root/"model.rig.json"
            self.rig.save(p)
            reloaded=Rig.load(p)
            self.assertEqual(self.rig.as_dict(),reloaded.as_dict())
            clip=reloaded.clips[self.clip.name]
            manifest=reloaded.export(clip,root/"out",mirror=True)
            doc=SpriteDocument(manifest)
            a=doc.resolve("small-walk-right");b=doc.resolve("small-walk-left")
            self.assertEqual(len(a.frames),9);self.assertEqual(a.loop_frame,2)
            self.assertEqual(b.loop_frame,2);self.assertEqual(a.fps,b.fps)
            for idx,fr in enumerate(a.frames):
                self.assertEqual(doc.load_frame(fr).tobytes(),reloaded.render(clip,idx).tobytes())
                self.assertEqual(doc.load_frame(b.frames[idx]).tobytes(),ImageOps.mirror(doc.load_frame(fr)).tobytes())
            self.assertEqual(reference_frame(clip,1,b),1)
            self.assertEqual(reference_frame(clip,8,b),8)
            self.assertEqual(reference_frame(Clip("test",5,10,2),4,b),7)
            with self.assertRaises(RigError):reloaded.export(clip,root/"out")

    def test_clipping_and_invalid_metadata(self):
        self.clip.tracks["wing"]={1:Transform(100,0,0)}
        self.assertIn(2,self.rig.possible_clipping(self.clip))
        self.clip.frames=1
        with self.assertRaises(RigError):self.rig.validate()

    def test_loop_without_key_on_return(self):
        self.clip.tracks["wing"]={0:Transform(100,0),3:Transform(0,0),7:Transform(8,0)}
        self.assertAlmostEqual(self.clip.pose("wing",1).x,4)
        self.assertAlmostEqual(self.clip.pose("wing",8).x,6)
        self.assertAlmostEqual(self.clip.pose("wing",2).x,2)


if __name__=="__main__":
    unittest.main()
