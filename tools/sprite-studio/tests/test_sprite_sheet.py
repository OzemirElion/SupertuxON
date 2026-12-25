import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image, ImageOps
from export_puff_sheet import export_sheet

class SpriteSheetTests(unittest.TestCase):
    def test_exact_rgba_and_mirror_without_duplicate_clones(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            im=Image.new("RGBA",(4,3),(0,0,0,0))
            im.putpixel((1,2),(25,45,80,180))
            im.save(d/"frame.png")
            (d/"puff.sprite").write_text('''(supertux-sprite
              (action (name "right") (images "frame.png"))
              (action (name "left") (mirror-action "right"))
              (action (name "clone") (clone-action "right")))''',encoding="utf-8")
            out=d/"sheet.png"
            self.assertEqual(export_sheet(d/"puff.sprite",out,3), (2,2,(24,7)))
            with Image.open(out) as sheet:
                idx=json.loads(sheet.info["ActionIndex"])
                self.assertEqual(set(idx),{"right","left"})
                for n,ref in (("right",im),("left",ImageOps.mirror(im))):
                    x,y,w,h=idx[n][0]
                    self.assertEqual(sheet.crop((x,y,x+w,y+h)).tobytes(),ref.tobytes())
                self.assertEqual(sheet.getchannel("A").getextrema(),(0,180))
            with self.assertRaises(FileExistsError):export_sheet(d/"puff.sprite",out)

if __name__=="__main__":unittest.main()
