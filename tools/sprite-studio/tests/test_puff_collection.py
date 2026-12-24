"""Check the isolated review output: action contract, framing and approval safety."""
from pathlib import Path
import os
import tempfile
import unittest
from PIL import ImageOps
from rig_model import Rig
from sprite_model import SpriteDocument
from build_puff_collection import build, projects, SOURCE

ROOT=Path(__file__).resolve().parents[1]

class PuffCollectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.master=Rig.load(ROOT/"models/puff-small.rig.json")
        cls.rigs=projects(cls.master)
        cls.source=Path(os.environ.get("PUFF_TEST_SOURCE",str(SOURCE))).resolve()
        cls.temp=tempfile.TemporaryDirectory()
        cls.output=Path(cls.temp.name)/"preview"
        build(cls.source,cls.output,cls.master)
        cls.old=SpriteDocument(cls.source/"puff.sprite")
        cls.new=SpriteDocument(cls.output/"puff.sprite")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_approved_master_unchanged(self):
        for name,c in self.master.clips.items():
            for i in range(c.frames):
                self.assertEqual(self.master.render(c,i).tobytes(),
                    self.rigs["small"].render(self.rigs["small"].clips[name],i).tobytes())
        self.assertEqual(len(self.master.clips),5)

    def test_wing_palette_survives_retargeting(self):
        for label,rig in self.rigs.items():
            for name in ("asa-proxima","asa-distante"):
                im=rig.image(rig.part(name))
                for y in range(im.height):
                    for x in range(im.width):
                        r,g,b,a=im.getpixel((x,y))
                        if a:
                            self.assertLessEqual(max(r,g,b),100,(label,name,x,y))

    def test_contract_and_anchors(self):
        old,new=self.old,self.new
        self.assertEqual(set(old.actions),set(new.actions))
        self.assertEqual(len(new.actions),266)
        for name,a in new.actions.items():
            b=new.resolve(name);original=old.resolve(name)
            self.assertEqual(b.hitbox,original.hitbox,name)
            self.assertEqual(a.dependency,old.actions[name].dependency,name)
            self.assertEqual(new.load_frame(b.frames[0]).size,old.load_frame(original.frames[0]).size,name)
            if a.source_type=="mirror-action":
                r=new.resolve(a.dependency)
                self.assertEqual((b.fps,b.loop_frame,b.loops),(r.fps,r.loop_frame,r.loops),name)
                self.assertEqual(new.load_frame(b.frames[0]).tobytes(),ImageOps.mirror(new.load_frame(r.frames[0])).tobytes(),name)
        self.assertEqual((self.source/"puff.sprite").read_bytes(),old._original)

    def test_visible_frames_and_cycles(self):
        count=0
        for name,a in self.new.actions.items():
            if not a.editable:continue
            b=self.new.resolve(name)
            for i,f in enumerate(b.frames):
                im=self.new.load_frame(f)
                self.assertIsNotNone(im.getbbox(),(name,i))
                l,t,r,bt=im.getbbox()
                self.assertTrue(0<l<r<im.width and 0<t<bt<im.height,(name,i))
                count+=1
        self.assertGreater(count,450)
        for name,frames in [("small-walk-right",9),("big-walk-right",9),("small-run-right",9),
                            ("big-run-right",9),("small-swim-right",8),("big-crawl-right",8)]:
            b=self.new.resolve(name)
            self.assertEqual(len(b.frames),frames,name)
            self.assertEqual(b.loops,-1,name)
            self.assertGreater(len({self.new.load_frame(f).tobytes() for f in b.frames}),4,name)

    def test_preserved_actions_and_no_overwrite(self):
        for name in ("small-climb-right","big-climb-right","climbgrow-right","earth-stone"):
            self.assertEqual(self.old.resolve(name),self.new.resolve(name),name)
        with self.assertRaises(FileExistsError):
            build(self.source,self.output,self.master)

if __name__=="__main__":
    unittest.main()
