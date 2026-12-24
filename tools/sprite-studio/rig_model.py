"""Offline cut-out rig, hierarchical poses and SuperTux sprite export."""
from __future__ import annotations

import base64
from dataclasses import dataclass, field, asdict
from io import BytesIO
import json
import math
from pathlib import Path
import re
import tempfile
import os

from PIL import Image, ImageDraw, ImageChops


class RigError(ValueError):
    pass


def finite(value):
    value = float(value)
    if not math.isfinite(value):
        raise RigError("Valor precisa ser finito.")
    return value


def rotate(x, y, angle):
    """Screen coordinates: positive angles turn clockwise."""
    a = math.radians(angle)
    c, s = math.cos(a), math.sin(a)
    return c*x-s*y, s*x+c*y


def angular_lerp(a, b, t):
    delta = (b-a+180) % 360-180
    return a+delta*t


def neck_blend_mask(size, pivot_x, pivot_y):
    """Weight bilinear sampling near the head/torso joint only."""
    width,height=size
    band=Image.new("L",size)
    band.putdata([round(255*max(0,min(1,(y-pivot_y+2)/3))
                        *max(0,min(1,(pivot_x+8-x)/3)))
                  for y in range(height) for x in range(width)])
    return band


def resize_head_neck_safe(image,size,pivot_x,pivot_y):
    """Avoid baking a ringing fringe into enlarged or growing Puff heads."""
    detail=image.resize(size,Image.Resampling.LANCZOS)
    seam=image.resize(size,Image.Resampling.BILINEAR)
    weight=neck_blend_mask(image.size,pivot_x,pivot_y).resize(size,Image.Resampling.BILINEAR)
    return Image.composite(seam,detail,weight)


def encode_png(image):
    buffer = BytesIO()
    image.convert("RGBA").save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def decode_png(data):
    try:
        with Image.open(BytesIO(base64.b64decode(data, validate=True))) as src:
            if src.format != "PNG" or max(src.size) > 2048:
                raise RigError("A camada deve ser um PNG de até 2048 × 2048.")
            return src.convert("RGBA")
    except (OSError, ValueError) as exc:
        raise RigError("PNG de camada inválido.") from exc


def cut_polygon(image, vertices):
    """User-selected polygon on existing artwork; returns cutout and origin."""
    image = image.convert("RGBA")
    if len(vertices) < 3:
        raise RigError("Selecione pelo menos três pontos.")
    points = [(max(0,min(image.width-1,round(x))), max(0,min(image.height-1,round(y)))) for x,y in vertices]
    mask = Image.new("L", image.size)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    image.putalpha(ImageChops.multiply(image.getchannel("A"), mask))
    bounds = image.getbbox()
    if not bounds:
        raise RigError("O recorte não contém pixels visíveis.")
    return image.crop(bounds), bounds[:2]


@dataclass
class Transform:
    x: float = 0
    y: float = 0
    angle: float = 0
    opacity: float = 1

    def validate(self):
        self.x, self.y, self.angle, self.opacity = map(finite, (self.x, self.y, self.angle, self.opacity))
        if not 0 <= self.opacity <= 1:
            raise RigError("Opacidade deve estar entre 0 e 1.")
        if max(abs(self.x),abs(self.y)) > 8192 or abs(self.angle)>36000:
            raise RigError("Transformação fora dos limites.")


@dataclass
class Part:
    name: str
    png: str
    parent: str = ""
    pivot_x: float = 0
    pivot_y: float = 0
    rest: Transform = field(default_factory=Transform)


@dataclass
class Clip:
    name: str
    frames: int = 9
    fps: float = 14
    loop_frame: int = 2
    loops: int | None = None
    # Each part is independently keyed, indexed by zero-based frame.
    tracks: dict[str, dict[int, Transform]] = field(default_factory=dict)

    def validate(self, parts):
        if not self.name.strip():
            raise RigError("Nome da ação obrigatório.")
        if type(self.frames) is not int or not 1 <= self.frames <= 360:
            raise RigError("Quantidade de quadros: 1–360.")
        self.fps = finite(self.fps)
        if not 0 < self.fps <= 120:
            raise RigError("FPS: maior que zero e até 120.")
        if type(self.loop_frame) is not int or not 1 <= self.loop_frame <= self.frames:
            raise RigError("Retorno fora da animação.")
        if self.loops is not None and (type(self.loops) is not int or self.loops < -1 or self.loops == 0):
            raise RigError("Repetições: auto, -1 ou inteiro positivo.")
        for part, keys in self.tracks.items():
            if part not in parts:
                raise RigError(f"Camada ausente: {part}")
            for f, pose in keys.items():
                if type(f) is not int or not 0 <= f < self.frames:
                    raise RigError("Keyframe fora da animação.")
                pose.validate()

    def pose(self, part, frame):
        keys = self.tracks.get(part, {})
        if not keys:
            return Transform()
        if frame in keys:
            return keys[frame]
        start = self.loop_frame-1
        loop_keys = sorted(k for k in keys if k >= start)
        if frame >= start and self.loops != 1 and loop_keys:
            span = self.frames-start
            before = [k for k in loop_keys if k < frame]
            after = [k for k in loop_keys if k > frame]
            left_key = max(before) if before else loop_keys[-1]
            right_key = min(after) if after else loop_keys[0]
            left = left_key if before else left_key-span
            right = right_key if after else right_key+span
            a,b = keys[left_key],keys[right_key]
        else:
            lower = [k for k in keys if k < frame]
            upper = [k for k in keys if k > frame]
            if not lower:
                return keys[min(keys)]
            if not upper:
                return keys[max(keys)]
            left,right=max(lower),min(upper)
            a,b=keys[left],keys[right]
        t = (frame-left)/(right-left)
        return Transform(a.x+(b.x-a.x)*t, a.y+(b.y-a.y)*t, angular_lerp(a.angle,b.angle,t),
                         a.opacity+(b.opacity-a.opacity)*t)

    def frame_at(self, seconds):
        n = max(0, int(seconds*self.fps))
        if n < self.frames:
            return n
        start = self.loop_frame-1
        span = self.frames-start
        if self.loops is not None and self.loops > 0 and n >= self.frames + (self.loops-1)*span:
            return self.frames-1
        return start+(n-self.frames)%span


class Rig:
    def __init__(self, width=64, height=64, hitbox=(16,26,32,32)):
        self.width, self.height = width, height
        self.hitbox = tuple(hitbox)
        self.parts: list[Part] = []
        self.clips = {"small-walk-right": Clip("small-walk-right")}
        self._cache = {}

    def part(self, name):
        for p in self.parts:
            if p.name == name:
                return p
        raise RigError("Camada inexistente: "+name)

    def image(self, part):
        if part.png not in self._cache:
            self._cache[part.png] = decode_png(part.png)
        return self._cache[part.png]

    def validate(self):
        if any(type(n) is not int or not 1 <= n <= 512 for n in (self.width,self.height)):
            raise RigError("Tela: dimensões inteiras de 1–512 px.")
        if len(self.hitbox)!=4:
            raise RigError("Hitbox incorreta.")
        x,y,w,h=map(finite,self.hitbox)
        if x<0 or y<0 or w<=0 or h<=0 or x+w>self.width or y+h>self.height:
            raise RigError("Hitbox fora da tela.")
        self.hitbox=(x,y,w,h)
        names = [p.name for p in self.parts]
        if len(names)!=len(set(names)) or any(not n.strip() for n in names):
            raise RigError("Nomes de camada devem ser únicos e não vazios.")
        for p in self.parts:
            im=self.image(p)
            p.pivot_x,p.pivot_y=finite(p.pivot_x),finite(p.pivot_y)
            if not (-im.width<=p.pivot_x<=im.width*2 and -im.height<=p.pivot_y<=im.height*2):
                raise RigError("Pivot muito distante da camada.")
            p.rest.validate()
            seen={p.name}
            parent=p.parent
            while parent:
                if parent not in names or parent in seen:
                    raise RigError("Hierarquia inválida ou circular.")
                seen.add(parent)
                parent=self.part(parent).parent
        if not self.clips:
            raise RigError("O rig precisa de pelo menos uma ação.")
        for name,clip in self.clips.items():
            if name!=clip.name:
                raise RigError("Nome de ação inconsistente.")
            clip.validate(names)

    def add_part(self, name, img, parent="", origin=None):
        name=name.strip()
        if not name or any(p.name==name for p in self.parts):
            raise RigError("Escolha um nome único para a camada.")
        img=img.convert("RGBA")
        if not img.getbbox() or max(img.size)>2048:
            raise RigError("Imagem vazia ou maior que 2048 px.")
        if parent:
            self.part(parent)
        px,py=img.width/2,img.height/2
        x,y=(self.width/2,self.height/2) if origin is None else (origin[0]+px,origin[1]+py)
        if parent:
            world=self.world(None,0)[parent]
            x,y=rotate(x-world.x,y-world.y,-world.angle)
        p=Part(name,encode_png(img),parent,px,py,Transform(x,y))
        self.parts.append(p)
        return p

    def change_parent(self,name,new_parent):
        """Reparent in rest pose without jumping in world space."""
        p=self.part(name)
        if p.parent==new_parent:return
        ancestor=new_parent
        while ancestor:
            if ancestor==name:
                raise RigError("Uma camada não pode ser filha de si própria ou de descendente.")
            ancestor=self.part(ancestor).parent
        world=self.world(None,0)
        t=world[name]
        if new_parent:
            parent=world[new_parent]
            x,y=rotate(t.x-parent.x,t.y-parent.y,-parent.angle)
            angle=t.angle-parent.angle
        else:
            x,y,angle=t.x,t.y,t.angle
        p.parent=new_parent
        p.rest=Transform(x,y,angle,p.rest.opacity)

    def change_pivot(self,name,x,y):
        """Move pivot without moving the visible pixels in the rest pose."""
        p=self.part(name)
        x,y=finite(x),finite(y)
        dx,dy=rotate(x-p.pivot_x,y-p.pivot_y,p.rest.angle)
        p.rest.x+=dx;p.rest.y+=dy
        p.pivot_x,p.pivot_y=x,y

    def world(self, clip, frame):
        result={}
        def visit(p):
            if p.name in result:
                return result[p.name]
            offset=clip.pose(p.name,frame) if clip else Transform()
            x,y,a=p.rest.x+offset.x,p.rest.y+offset.y,p.rest.angle+offset.angle
            opacity=p.rest.opacity*offset.opacity
            if p.parent:
                parent=visit(self.part(p.parent))
                x,y=rotate(x,y,parent.angle)
                x,y,a=parent.x+x,parent.y+y,parent.angle+a
                opacity*=parent.opacity
            result[p.name]=Transform(x,y,a,opacity)
            return result[p.name]
        for p in self.parts:
            visit(p)
        return result

    def render(self, clip, frame):
        """Inverse affine resampling, one composite pass per layer."""
        canvas=Image.new("RGBA",(self.width,self.height))
        world=self.world(clip,frame)
        for p in self.parts:  # back to front
            t=world[p.name]
            if t.opacity<=0:continue
            a=math.radians(t.angle)
            c,s=math.cos(a),math.sin(a)
            coefficients=(c,s,p.pivot_x-c*t.x-s*t.y,-s,c,p.pivot_y+s*t.x-c*t.y)
            source=self.image(p)
            if (p.name.startswith("quadro-") and not p.parent and t.opacity==1
                    and abs(t.angle)%360<1e-9 and source.size==canvas.size
                    and abs(t.x-p.pivot_x)<1e-9 and abs(t.y-p.pivot_y)<1e-9):
                # Original frame stack: avoid needless premultiplication
                # roundoff in a full-canvas identity transform.
                canvas.alpha_composite(source)
                continue
            im=source.transform(canvas.size,Image.Transform.AFFINE,coefficients,
                                resample=Image.Resampling.BICUBIC)
            # Puff head and torso overlap at the neck. Bicubic ringing on
            # the hard lower cutout edge can brighten the last opaque row
            # during fractional translation/rotation. Use non-overshooting
            # bilinear interpolation only in the neck band, leaving eyes,
            # beak, crest and all unrelated layers rendered as before.
            if p.name=="cabeca" and p.parent=="tronco":
                neck=source.transform(canvas.size,Image.Transform.AFFINE,coefficients,
                                      resample=Image.Resampling.BILINEAR)
                # Relative to the joint, including scaled Big Puff heads.
                band=neck_blend_mask(source.size,p.pivot_x,p.pivot_y)
                weight=band.transform(canvas.size,Image.Transform.AFFINE,coefficients,
                                      resample=Image.Resampling.BILINEAR)
                im=Image.composite(neck,im,weight)
            if t.opacity<1:
                im.putalpha(im.getchannel("A").point(lambda v: round(v*t.opacity)))
            canvas.alpha_composite(im)
        return canvas

    def possible_clipping(self, clip):
        """Conservative bounds of visible layers; rotated transparent corners may overestimate."""
        result=[]
        for i in range(clip.frames):
            world=self.world(clip,i)
            for p in self.parts:
                t=world[p.name]
                bounds=self.image(p).getbbox()
                if not bounds or t.opacity<=0:continue
                x0,y0,x1,y1=bounds
                corners=[rotate(x-p.pivot_x,y-p.pivot_y,t.angle) for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1))]
                if any(t.x+x < -1e-6 or t.y+y < -1e-6 or t.x+x > self.width+1e-6 or t.y+y > self.height+1e-6 for x,y in corners):
                    result.append(i+1);break
        return result

    def as_dict(self):
        return dict(version=1,width=self.width,height=self.height,hitbox=self.hitbox,
                    parts=[asdict(p) for p in self.parts],clips={n:asdict(c) for n,c in self.clips.items()})

    @classmethod
    def from_dict(cls, data):
        if data.get("version")!=1:
            raise RigError("Versão de projeto não suportada.")
        rig=cls(data["width"],data["height"],data["hitbox"])
        rig.parts=[Part(**(p | {"rest":Transform(**p["rest"])})) for p in data["parts"]]
        rig.clips={}
        for n,c in data["clips"].items():
            tracks={part:{int(f):Transform(**v) for f,v in keys.items()} for part,keys in c["tracks"].items()}
            rig.clips[n]=Clip(**(c|{"tracks":tracks}))
        rig.validate()
        return rig

    @classmethod
    def load(cls,path):
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    def save(self,path):
        self.validate()
        path=Path(path)
        raw=json.dumps(self.as_dict(),ensure_ascii=False,indent=2).encode("utf-8")+b"\n"
        fd,tmp=tempfile.mkstemp(prefix=".rig-",dir=path.parent)
        try:
            with os.fdopen(fd,"wb") as stream:
                stream.write(raw)
            os.replace(tmp,path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def export(self,clip,directory,mirror=False):
        """Export a self-contained standalone sprite into a NEW folder."""
        self.validate()
        if not self.parts:
            raise RigError("Adicione pelo menos uma camada antes de exportar.")
        if not re.fullmatch(r"[a-zA-Z0-9_-]+",clip.name):
            raise RigError("Nome da ação para exportar: letras, números, hífen ou underscore.")
        if mirror and not clip.name.endswith("-right"):
            raise RigError("Espelhamento requer nome terminado em -right.")
        directory=Path(directory)
        if directory.exists():
            raise RigError("Escolha uma pasta de exportação que ainda não existe.")
        frames=[self.render(clip,i) for i in range(clip.frames)]
        if any(not im.getbbox() for im in frames):
            raise RigError("Uma ou mais poses estão totalmente fora da tela.")
        stage=Path(tempfile.mkdtemp(prefix=".rig-export-",dir=directory.parent))
        try:
            files=[]
            for i,im in enumerate(frames,1):
                filename=f"frame-{i:03}.png"
                im.save(stage/filename)
                files.append(json.dumps(filename))
            box=" ".join(f"{v:g}" for v in self.hitbox)
            lines=["(supertux-sprite","  (action",f'    (name "{clip.name}")',
                   f"    (fps {clip.fps:g})",f"    (loop-frame {clip.loop_frame})",f"    (hitbox {box})"]
            if clip.loops is not None:
                lines.append(f"    (loops {clip.loops})")
            lines.append("    (images "+" ".join(files)+"))")
            if mirror:
                # SuperTux mirror retains its own loop-frame and hitbox metadata.
                lines.extend(["  (action",f'    (name "{clip.name[:-6]}-left")',
                              f"    (fps {clip.fps:g})",f"    (loop-frame {clip.loop_frame})",
                              f"    (hitbox {self.width-self.hitbox[0]-self.hitbox[2]:g} {self.hitbox[1]:g} {self.hitbox[2]:g} {self.hitbox[3]:g})"])
                if clip.loops is not None:
                    lines.append(f"    (loops {clip.loops})")
                lines.append(f'    (mirror-action "{clip.name}"))')
            lines.append(")")
            (stage/"animation.sprite").write_bytes(("\n".join(lines)+"\n").encode("utf-8"))
            if directory.exists():
                raise RigError("A pasta de exportação já existe.")
            stage.rename(directory)
        finally:
            if stage.exists():
                import shutil
                shutil.rmtree(stage)
        return directory/"animation.sprite"


def reference_frame(clip, frame, animation):
    """Map introduction and looping portions separately by normalized phase."""
    astart=clip.loop_frame-1
    bstart=max(0,min(animation.loop_frame-1,len(animation.frames)-1))
    if frame<astart:
        return min(max(0,bstart-1),int(frame*max(1,bstart)/max(1,astart)))
    count=clip.frames-astart
    other=len(animation.frames)-bstart
    return min(len(animation.frames)-1,bstart+int((frame-astart)*other/count))
