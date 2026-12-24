"""Complete portable rig, including frame-only groups and inherited aliases."""
from pathlib import Path
import os
import tempfile
import unittest
from PIL import Image
from rig_model import Rig, Transform
from rig_collection import RigCollection
from sprite_model import SpriteDocument
from build_puff_collection import build, SOURCE

ROOT=Path(__file__).resolve().parents[1]


class CompleteRigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.source=Path(os.environ.get("PUFF_TEST_SOURCE",str(SOURCE))).resolve()
        cls.output=Path(cls.temp.name)/"review"
        build(cls.source,cls.output,Rig.load(ROOT/"models/puff-small.rig.json"))
        cls.path=cls.output/"rigs/puff-complete.rig.json"
        cls.doc=SpriteDocument(cls.output/"puff.sprite")

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_all_action_frames_and_metadata(self):
        collection=RigCollection.load(self.path)
        self.assertEqual(set(collection.actions),set(self.doc.actions))
        self.assertEqual(len(collection.actions),266)
        self.assertEqual(len(collection.frame_groups),7)
        for name in collection.actions:
            r,c=collection.resolve(name)
            a=self.doc.resolve(name)
            self.assertEqual((c.frames,c.fps,c.loop_frame,c.loops or -1),(len(a.frames),a.fps,a.loop_frame,a.loops),name)
            self.assertEqual(r.hitbox,a.hitbox,name)
            for i,f in enumerate(a.frames):
                ref=self.doc.load_frame(f)
                normalized=Image.new("RGBA",ref.size);normalized.alpha_composite(ref)
                self.assertEqual(collection.render(name,i).tobytes(),normalized.tobytes(),(name,i))

    def test_edit_and_reexport_collection(self):
        c=RigCollection.load(self.path)
        r,clip=c.resolve("small-walk-right")
        self.assertIs(c.resolve("small-walk-left")[0],r)
        self.assertIs(c.resolve("small-walk-left")[1],clip)
        clip.fps=16
        clip.tracks["asa-proxima"][0]=Transform(angle=7)
        out=Path(self.temp.name)/"edited.rig.json";c.save(out)
        c=RigCollection.load(out)
        r,clip=c.resolve("small-walk-right")
        self.assertEqual(clip.fps,16)
        self.assertEqual(c.resolve("small-walk-left")[1].pose("asa-proxima",0).angle,7)
        exported=Path(self.temp.name)/"edited"
        build(self.source,exported,collection=c)
        doc=SpriteDocument(exported/"puff.sprite")
        for n in ("small-walk-right","small-walk-left"):
            a=doc.resolve(n);self.assertEqual(a.fps,16)
            self.assertEqual(doc.load_frame(a.frames[0]).tobytes(),c.render(n,0).tobytes())
