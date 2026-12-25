"""Test isolated profile overlay without launching the Windows executable."""
from pathlib import Path
import tempfile
import unittest
from PIL import Image

from launch_puff_preview import MARKER, PUFF_REL, prepare_overlay, prune_preview_backups

SPRITE='''(supertux-sprite
  (action (name "small-stand-right") (fps 10) (hitbox 0 0 4 4)
    (images "atlas/frame.png"))
  (action (name "small-stand-left") (fps 10) (hitbox 0 0 4 4)
    (mirror-action "small-stand-right")))
'''


def assets(folder,color):
    (folder/"atlas").mkdir(parents=True)
    Image.new("RGBA",(4,4),color).save(folder/"atlas/frame.png")
    (folder/"puff.sprite").write_text(SPRITE,encoding="utf-8")


class GamePreviewTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.data=self.root/"data";self.original=self.data/PUFF_REL
        self.review=self.root/"review"
        self.profile=self.root/"build/puff-test-user"
        assets(self.original,(10,20,30,255));assets(self.review,(30,40,50,255))
        self.before=(self.original/"atlas/frame.png").read_bytes()

    def tearDown(self):self.temp.cleanup()

    def test_overlay_does_not_change_source_or_profile_data(self):
        target=prepare_overlay(self.review/"puff.sprite",self.data,self.profile)
        self.assertTrue((self.profile/MARKER).is_file())
        self.assertEqual((target/"puff.sprite").read_bytes(),(self.review/"puff.sprite").read_bytes())
        self.assertEqual((target/"atlas/frame.png").read_bytes(),(self.review/"atlas/frame.png").read_bytes())
        self.assertEqual((self.original/"atlas/frame.png").read_bytes(),self.before)
        (self.profile/"config").write_text("test configuration")
        previous=(target/"atlas/frame.png").read_bytes()
        Image.new("RGBA",(4,4),(50,60,70,255)).save(self.review/"atlas/frame.png")
        prepare_overlay(self.review/"puff.sprite",self.data,self.profile)
        self.assertEqual((self.profile/"config").read_text(),"test configuration")
        backup=next(self.profile.parent.glob("puff-preview-backup-*"))
        self.assertEqual((backup/"puff/atlas/frame.png").read_bytes(),previous)
        self.assertEqual((self.original/"atlas/frame.png").read_bytes(),self.before)

    def test_prune_only_generated_backups(self):
        target=prepare_overlay(self.review/"puff.sprite",self.data,self.profile)
        prepare_overlay(self.review/"puff.sprite",self.data,self.profile)
        unrelated=self.profile.parent/"puff-preview-backup-unrelated"
        unrelated.mkdir()
        (unrelated/"keep.txt").write_text("keep")
        prune_preview_backups(self.profile.parent)
        self.assertEqual(list(self.profile.parent.glob("puff-preview-backup-*")),[unrelated])
        self.assertTrue((target/"puff.sprite").is_file())

    def test_refuse_unmarked_existing_profile(self):
        self.profile.mkdir(parents=True)
        with self.assertRaises(ValueError):
            prepare_overlay(self.review/"puff.sprite",self.data,self.profile)
        self.assertFalse((self.profile/PUFF_REL).exists())

    def test_refuse_missing_asset_and_preserve_previous(self):
        target=prepare_overlay(self.review/"puff.sprite",self.data,self.profile)
        old=(target/"atlas/frame.png").read_bytes()
        (self.review/"atlas/frame.png").unlink()
        with self.assertRaises(ValueError):
            prepare_overlay(self.review/"puff.sprite",self.data,self.profile)
        self.assertEqual((target/"atlas/frame.png").read_bytes(),old)

if __name__=="__main__":unittest.main()
