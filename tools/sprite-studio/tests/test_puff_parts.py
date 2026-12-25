from pathlib import Path
import json
import os
import tempfile
import unittest

from PIL import Image
from build_puff_collection import build, SOURCE
from puff_parts import consolidate, cleanup_reviews
from rig_collection import RigCollection
from rig_model import Rig
from sprite_model import SpriteDocument

ROOT=Path(__file__).resolve().parents[1]


class PuffPartsTests(unittest.TestCase):
    def test_full_consolidation_and_cleanup(self):
        source=Path(os.environ.get("PUFF_TEST_SOURCE",str(SOURCE))).resolve()
        with tempfile.TemporaryDirectory() as tmp:
            studio=Path(tmp)
            old=studio/"puff-review-big-neck-fix"
            build(source,old,Rig.load(ROOT/"models/puff-small.rig.json"))
            collection=RigCollection.load(old/"rigs/puff-complete.rig.json")
            current=studio/"puff-current"
            consolidate(source,current,collection)
            manifest=current/"puff-parts.rig.json"
            data=json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual(data["version"],3)
            # One identical part file reused across motions and groups.
            def file(group,name):
                return next(p["file"] for p in data["rigs"][group]["parts"] if p["name"]==name)
            self.assertEqual(file("small","tronco"),file("small-wide","tronco"))
            self.assertNotEqual(file("small","tronco"),file("big","tronco"))
            self.assertEqual(len(data["actions"]),266)
            self.assertFalse((current/"small").exists())
            self.assertFalse((current/"rigs").exists())
            self.assertTrue((current/"review-atlas").is_dir())
            self.assertGreater(len(list((current/"parts").rglob("*.png"))),10)
            # PNG edits become the new rig source without modifying keyframes.
            path=current/file("small","tronco")
            with Image.open(path) as im:
                image=im.convert("RGBA")
            x,y=next((x,y) for y in range(image.height) for x in range(image.width)
                     if image.getpixel((x,y))[3]==255)
            image.putpixel((x,y),(255,0,255,255));image.save(path)
            edited=RigCollection.load(manifest)
            for group in ("small","small-wide","big-compact"):
                rig=edited.rigs[group]
                self.assertEqual(rig.image(rig.part("tronco")).getpixel((x,y)),(255,0,255,255))
            self.assertEqual(edited.actions,collection.actions)
            self.assertEqual(edited.rigs["small"].clips,collection.rigs["small"].clips)
            consolidate(source,current,edited,replace=True)
            self.assertEqual(RigCollection.load(manifest).render("small-stand-right",0).tobytes(),
                edited.render("small-stand-right",0).tobytes())
            # Cleanup explicitly scoped to review packages.
            (studio/"puff-review-unrelated").mkdir()
            (studio/"models").mkdir()
            self.assertEqual(cleanup_reviews(studio,current),[old.name])
            self.assertFalse(old.exists())
            self.assertTrue((studio/"models").exists())
            self.assertTrue((studio/"puff-review-unrelated").exists())
            self.assertTrue(manifest.exists())
            review=SpriteDocument(current/"puff.sprite")
            refs={f.path for n,a in review.actions.items() if a.editable for f in review.direct_frames(n)}
            self.assertEqual(len(refs),46)

    def test_bad_external_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"bad.rig.json"
            path.write_text(json.dumps(dict(version=3,kind="puff-parts-collection",rigs={
                "x":{"parts":[{"file":"../external.png","size":[1,1]}]}})))
            with self.assertRaises(ValueError):RigCollection.load(path)
