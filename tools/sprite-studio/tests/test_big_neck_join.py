"""Regression for the open seam between the Big Puff chin and chest."""
from pathlib import Path
import copy
import unittest
from unittest.mock import patch

from rig_model import Rig, rotate
from rig_collection import RigCollection
from build_puff_collection import projects, repair_big_neck_join


class BigNeckJoinTests(unittest.TestCase):
    def setUp(self):
        master=Rig.load(Path(__file__).resolve().parents[1]/"models/puff-small.rig.json")
        with patch("build_puff_collection.close_big_neck_joint"):
            self.rigs=projects(master)
        self.collection=RigCollection(self.rigs,{"big-walk-right":{
            "group":"big","clip":"big-walk-right","flip_x":False,"flip_y":False}})

    def test_seam_overlap_all_frames_and_only_head_changes(self):
        before=copy.deepcopy(self.collection.as_dict())
        self.assertGreater(repair_big_neck_join(self.collection),0)
        after=self.collection.as_dict()
        for group,rig in self.rigs.items():
            if group not in ("big","big-wide"):
                self.assertEqual(after["rigs"][group],before["rigs"][group])
                continue
            head=rig.part("cabeca");torso=rig.part("tronco")
            for name,c in rig.clips.items():
                old=Rig.from_dict(before["rigs"][group]).clips[name]
                delta=None
                for i in range(c.frames):
                    p=c.pose("cabeca",i);q=old.pose("cabeca",i)
                    x,y=rotate(27.5-head.pivot_x,29.5-head.pivot_y,head.rest.angle+p.angle)
                    x+=torso.pivot_x+head.rest.x+p.x
                    y+=torso.pivot_y+head.rest.y+p.y
                    self.assertLessEqual(x,28.000001,(group,name,i))
                    self.assertGreaterEqual(y,6.749999,(group,name,i))
                    self.assertEqual((p.angle,p.opacity),(q.angle,q.opacity))
                    offset=(round(p.x-q.x,8),round(p.y-q.y,8))
                    if delta is None:delta=offset
                    self.assertEqual(offset,delta)
                # Original non-head keys and animation metadata unchanged.
                if "cabeca" in after["rigs"][group]["clips"][name]["tracks"]:
                    before["rigs"][group]["clips"][name]["tracks"]["cabeca"]=after["rigs"][group]["clips"][name]["tracks"]["cabeca"]
            for p,q in zip(before["rigs"][group]["parts"],after["rigs"][group]["parts"]):
                if p["name"]=="cabeca":p["rest"]=q["rest"]
        self.assertEqual(before,after)
        self.assertEqual(repair_big_neck_join(self.collection),0)
        self.assertEqual(self.collection.as_dict(),after)
