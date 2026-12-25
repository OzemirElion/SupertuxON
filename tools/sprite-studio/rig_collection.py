"""Portable collection of native Rig 2D projects and inherited actions."""
from pathlib import Path
import json
import os
import tempfile
from PIL import Image, ImageOps
from rig_model import Rig, Clip, Transform, RigError, encode_png


class RigCollection:
    def __init__(self, rigs, actions, frame_groups=()):
        self.rigs=rigs
        self.actions=actions
        self.frame_groups=set(frame_groups)

    def validate(self):
        for r in self.rigs.values():r.validate()
        if not self.actions:raise RigError("Coleção vazia")
        if not self.frame_groups.issubset(self.rigs):raise RigError("Grupo ausente")
        for name,a in self.actions.items():
            if a["group"] not in self.rigs or a["clip"] not in self.rigs[a["group"]].clips:
                raise RigError(f"Ação inválida: {name}")

    def as_dict(self):
        return dict(version=2,kind="puff-rig-collection",
                    rigs={k:r.as_dict() for k,r in self.rigs.items()},
                    actions=self.actions,frame_groups=sorted(self.frame_groups))

    @classmethod
    def from_dict(cls,data):
        if data.get("version")!=2 or data.get("kind")!="puff-rig-collection":
            raise RigError("Coleção Rig 2D inválida")
        result=cls({k:Rig.from_dict(v) for k,v in data["rigs"].items()},
                   data["actions"],data.get("frame_groups",[]))
        result.validate()
        return result

    @classmethod
    def load(cls,path):
        path=Path(path).resolve()
        data=json.loads(path.read_text(encoding="utf-8"))
        if data.get("version")==3 and data.get("kind")=="puff-parts-collection":
            root=path.parent
            for rig in data["rigs"].values():
                for part in rig["parts"]:
                    rel=part.pop("file")
                    declared=part.pop("size")
                    p=Path(rel)
                    if (p.is_absolute() or ".." in p.parts or "\\" in rel
                            or ":" in rel or p.suffix.lower()!=".png"
                            or p.parts[0] not in ("parts","frames")):
                        raise RigError(f"Invalid external PNG path: {rel}")
                    asset=(root/p).resolve()
                    if not asset.is_relative_to(root):
                        raise RigError(f"External PNG outside collection: {rel}")
                    with Image.open(asset) as im:
                        if im.format!="PNG" or list(im.size)!=declared or max(im.size)>2048:
                            raise RigError(f"PNG size/format changed: {rel}; keep the original canvas")
                        part["png"]=encode_png(im)
            data.update(version=2,kind="puff-rig-collection")
        return cls.from_dict(data)

    def save(self,path):
        self.validate()
        path=Path(path)
        fd,tmp=tempfile.mkstemp(prefix=".rig-",dir=path.parent)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as out:
                json.dump(self.as_dict(),out,ensure_ascii=False,separators=(",",":"))
                out.write("\n")
            os.replace(tmp,path)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)

    def resolve(self,name):
        a=self.actions[name]
        r=self.rigs[a["group"]]
        return r,r.clips[a["clip"]]

    def render(self,name,frame):
        a=self.actions[name];r,c=self.resolve(name)
        im=r.render(c,frame)
        if a["flip_x"]:im=ImageOps.mirror(im)
        if a["flip_y"]:im=ImageOps.flip(im)
        return im


def frame_rig(doc,name):
    """An editable frame stack for original artwork or size-changing moves.
    Each layer is an actual existing/rendered frame, not invented bones.
    """
    a=doc.resolve(name)
    images=[doc.load_frame(f) for f in a.frames]
    r=Rig(*images[0].size,a.hitbox)
    c=Clip(name,len(images),a.fps,a.loop_frame,a.loops)
    r.clips={name:c}
    for i,im in enumerate(images):
        p=r.add_part(f"quadro-{i+1:02}",im,origin=(0,0))
        c.tracks[p.name]={j:Transform(opacity=float(i==j)) for j in range(len(images))}
    r.validate()
    return r


def make_collection(rigs,doc):
    # Copy before moving Game Over into its true game canvas.
    groups={k:Rig.from_dict(r.as_dict()) for k,r in rigs.items()}
    over=Rig.from_dict(groups["small"].as_dict())
    over.clips={"gameover":over.clips["gameover"]}
    del groups["small"].clips["gameover"]
    over.width,over.height=96,64
    over.hitbox=doc.resolve("gameover").hitbox
    root=over.part("tronco");root.rest.x+=16;root.rest.y-=10
    groups["gameover"]=over
    direct={n:k for k,r in groups.items() for n in r.clips}
    frame_groups=[]
    for n,a in doc.actions.items():
        if a.editable and n not in direct:
            k="frames-"+n
            groups[k]=frame_rig(doc,n);direct[n]=k;frame_groups.append(k)
    actions={}
    for n,a in doc.actions.items():
        source=n
        while doc.actions[source].dependency:
            source=doc.actions[source].dependency
        info=doc.resolve(n);fr=info.frames[0]
        actions[n]=dict(group=direct[source],clip=source,flip_x=fr.flip_x,flip_y=fr.flip_y)
    result=RigCollection(groups,actions,frame_groups)
    result.validate()
    return result
