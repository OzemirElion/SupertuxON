import tempfile
import unittest
from pathlib import Path
from PIL import Image
from sprite_model import SpriteDocument, SpriteError, ClippingError, Frame

SOURCE = """; preserved comment
(supertux-sprite
  (action (name "walk") (fps 8) (hitbox 2 2 4 4)
    (unrecognized-field "keep")
    (regions (region "atlas.png" 0 0 8 8)
             (region "atlas.png" 8 0 8 8)))
  (action (name "left") (fps 0) (mirror-action "walk"))
  (action (name "power") (clone-action "walk"))
  (action (name "stand") (images "atlas.png"))
)
"""

class ModelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.path = self.root / "puff.sprite"
        self.path.write_bytes(SOURCE.encode("utf-8"))
        png = Image.new("RGBA", (16, 8))
        png.putpixel((2, 3), (255, 0, 0, 255))
        png.putpixel((10, 3), (0, 255, 0, 255))
        png.save(self.root / "atlas.png")
        self.doc = SpriteDocument(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_regions_and_aliases(self):
        walk = self.doc.resolve("walk")
        left = self.doc.resolve("left")
        self.assertEqual(left.fps, 8)
        self.assertEqual(left.hitbox, walk.hitbox)
        self.assertEqual(self.doc.load_frame(left.frames[0]).getpixel((5, 3)), (255, 0, 0, 255))
        self.assertEqual(self.doc.resolve("power").frames, walk.frames)

    def test_order_history_and_metadata(self):
        first, second = self.doc.direct_frames("walk")
        self.doc.move_frame("walk", 0, 1)
        self.assertEqual(self.doc.resolve("power").frames, (second, first))
        self.doc.undo()
        self.assertEqual(self.doc.text, SOURCE)
        self.doc.redo()
        self.doc.set_properties("walk", 6, None, 2, (1, 2, 4, 4))
        self.assertFalse(self.doc.resolve("walk").custom_loops)
        self.assertIn('(unrecognized-field "keep")', self.doc.text)
        self.assertIn('; preserved comment', self.doc.text)
        backup = self.doc.save()
        self.assertEqual(backup.read_bytes(), SOURCE.encode("utf-8"))
        self.assertEqual(SpriteDocument(self.path).resolve("walk").fps, 6)
        self.assertFalse(self.doc.dirty)

    def test_staged_image_and_offset(self):
        original = (self.root / "atlas.png").read_bytes()
        frame = self.doc.direct_frames("walk")[0]
        with self.assertRaises(ClippingError):
            self.doc.offset_frame(frame, -3, 0)
        new = self.doc.offset_frame(frame, 1, 0)
        self.assertFalse((self.root / new.path).exists())
        self.doc.set_frames("walk", [new, frame])
        self.assertEqual(self.doc.load_frame(new).getpixel((3, 3)), (255, 0, 0, 255))
        self.doc.save()
        self.assertTrue((self.root / new.path).exists())
        self.assertEqual((self.root / "atlas.png").read_bytes(), original)
        self.assertEqual(SpriteDocument(self.path).resolve("walk").frames[0].region, (0, 0, 8, 8))

    def test_crop_and_conflict(self):
        with self.assertRaises(SpriteError):
            self.doc.set_frames("walk", [Frame("atlas.png", (15, 0, 4, 4))])
        self.assertEqual(self.doc.text, SOURCE)
        self.doc.set_frames("stand", [Frame("atlas.png", (0, 0, 8, 8))])
        self.assertEqual(self.doc.actions["stand"].source_type, "regions")
        self.path.write_bytes((SOURCE + "; external change").encode("utf-8"))
        with self.assertRaises(SpriteError):
            self.doc.save()

    def test_preserve_crlf_and_lf(self):
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=repr(newline)):
                original = SOURCE.replace("\n", newline)
                self.path.write_bytes(original.encode("utf-8"))
                doc = SpriteDocument(self.path)
                self.assertEqual(doc.text, original)
                doc.move_frame("walk", 0, 1)
                doc.undo()
                self.assertEqual(doc.text, original)
                doc.redo()
                backup = doc.save()
                self.assertEqual(backup.read_bytes(), original.encode("utf-8"))
                saved = self.path.read_bytes().decode("utf-8")
                self.assertEqual(saved, doc.text)
                if newline == "\r\n":
                    self.assertNotIn("\n", saved.replace("\r\n", ""))
                else:
                    self.assertNotIn("\r", saved)
                self.assertFalse(doc.dirty)

    def test_copy_and_loops(self):
        self.doc.set_properties("walk", 10, 2, 1, (2,2,4,4))
        self.assertTrue(self.doc.resolve("left").custom_loops)
        self.doc.set_properties("walk", 10, None, 1, (2,2,4,4))
        self.assertFalse(self.doc.resolve("left").custom_loops)
        copy = self.root / "copy.sprite"
        self.doc.save(copy)
        self.assertEqual(self.path.read_bytes(), SOURCE.encode("utf-8"))
        self.assertEqual(SpriteDocument(copy).resolve("walk").fps, 10)

if __name__ == "__main__":
    unittest.main()
