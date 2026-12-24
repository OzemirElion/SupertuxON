from pathlib import Path
import unittest
from PIL import Image
from pixel_edit import PixelEdit
from rig_model import Rig, encode_png
from build_puff_collection import projects


class PixelEditTests(unittest.TestCase):
    def test_erase_restore_and_history(self):
        original=Image.new("RGBA",(5,5),(10,20,30,255))
        edit=PixelEdit(original)
        edit.begin();edit.stroke((0,0),(4,4));edit.end()
        self.assertEqual([edit.image.getpixel((i,i))[3] for i in range(5)],[0]*5)
        self.assertEqual(original.getpixel((0,0))[3],255)
        edit.begin();edit.stroke((2,2),(2,2),True);edit.end()
        self.assertEqual(edit.image.getpixel((2,2)),original.getpixel((2,2)))
        edit.undo();self.assertEqual(edit.image.getpixel((2,2))[3],0)
        edit.redo();self.assertEqual(edit.image.getpixel((2,2))[3],255)
        edit.reset();self.assertFalse(edit.changed)
        edit.undo();self.assertTrue(edit.changed)
        self.assertEqual(edit.image.size,original.size)

    def test_master_layer_edit_propagates_without_new_keyframes(self):
        rig=Rig.load(Path(__file__).resolve().parents[1]/"models/puff-small.rig.json")
        baseline=rig.as_dict()
        p=rig.part("asa-proxima")
        edit=PixelEdit(rig.image(p))
        opaque=next((x,y) for y in range(edit.image.height) for x in range(edit.image.width)
                    if edit.image.getpixel((x,y))[3]>200)
        edit.begin();edit.stroke(opaque,opaque);edit.end()
        p.png=encode_png(edit.image);rig.validate()
        after=rig.as_dict()
        self.assertEqual(baseline["clips"],after["clips"])
        for before,new in zip(baseline["parts"],after["parts"]):
            self.assertEqual({k:v for k,v in before.items() if k!="png"},
                             {k:v for k,v in new.items() if k!="png"})
            if before["name"]!="asa-proxima":self.assertEqual(before["png"],new["png"])
        derived=projects(rig)
        for name in ("small","small-wide","big-compact"):
            self.assertEqual(derived[name].image(derived[name].part("asa-proxima")).tobytes(),edit.image.tobytes())
        previous=projects(Rig.from_dict(baseline))
        for name in ("big","big-wide"):
            self.assertNotEqual(derived[name].part("asa-proxima").png,
                                previous[name].part("asa-proxima").png)

if __name__=="__main__":
    unittest.main()
