"""Build a separate, complete Puff review package from the approved master.

No game files are written, and no new artwork is downloaded or generated.
Run with the Sprite Studio virtual environment: python build_puff_collection.py
"""
from pathlib import Path
import argparse
import copy
import math
import shutil
import tempfile
from PIL import Image
from rig_model import Rig, Clip, Transform, rotate, encode_png, resize_head_neck_safe
from build_puff_master import place_foot, grounded_ankle, set_blinks, pin_standing_feet, clean_wing_edge
from sprite_model import SpriteDocument, number, quoted
from rig_collection import make_collection, RigCollection

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "data/images/creatures/puff"

# Pose: torso x/y/angle, head angle, near/far wing angles,
# near foot x/y/angle, far foot x/y/angle. Ankles relative to torso.
# Grounded actions interpret foot y as lift above the ground instead.
UPRIGHT = {
    "scratch": (12, 1, True, [
        (0,0,0,0,0,0,-5,0,0,5,0,0),
        (-.5,0,-3,-7,48,0,-5,0,0,5,0,0),
        (-.5,-.5,-4,-10,110,-10,-5,0,0,5,0,0),
        (-.5,0,-4,-8,85,-10,-5,0,0,5,0,0),
        (-.5,-.4,-4,-10,110,-10,-5,0,0,5,0,0),
        (-.5,0,-3,-7,85,0,-5,0,0,5,0,0),
        (0,0,0,0,0,0,-5,0,0,5,0,0)],13),
    "jump": (15, 1, False, [
        (0,0,7,-4,-18,12,-6,8,10,5,8,-5),
        (0,-1,-5,1,43,-35,-7,6,28,5,7,-13),
        (0,-2,-7,2,60,-50,-6,5,20,5,6,-20)],3),
    "fall": (15, 1, False, [
        (0,-2,-7,2,60,-50,-6,5,20,5,6,-20),
        (0,-1,-3,2,35,-36,-6,7,14,5,7,-12),
        (0,0,0,3,18,-20,-6,9,10,5,9,-8),
        (0,0,2,0,35,-25,-5,10,0,5,10,10)],5),
    "walljump": (20, 1, False, [
        (-2,0,-15,7,50,-25,-7,7,35,3,5,15),
        (-1,-1,-8,4,64,-45,-9,6,30,4,8,-12),
        (1,-2,7,-2,27,-18,-8,8,20,4,5,-15),
        (2,-2,12,-4,-15,12,-6,8,13,5,7,-8)],4),
    "skid": (20, 1, True, [
        (1,.5,6,-4,20,-20,4,0,-13,-7,0,12),
        (-1,.7,-11,7,53,-28,8,0,-8,-5,0,0),
        (-2,.5,-13,8,35,-20,6,0,0,-3,0,0),
        (0,0,-5,3,15,-10,2,0,0,-3,0,0)],4),
    "kick": (20, 1, True, [
        (0,0,0,0,0,0,-5,0,0,5,0,0),
        (-1,.5,-6,3,25,-15,-8,3,35,3,0,0),
        (-1,0,-8,5,50,-24,2,8,5,2,0,0),
        (0,-.4,-5,3,40,-12,12,5,-22,1,0,0),
        (0,0,0,0,12,0,6,2,0,2,0,0),
        (0,0,0,0,0,0,-5,0,0,5,0,0)],6),
    "buttjump": (30,1,False,[
        (0,0,0,0,0,0,-5,8,0,5,8,0),
        (0,-2,-7,6,40,-25,5,4,-20,9,5,-20),
        (0,-2,-12,10,65,-50,8,2,-30,10,6,-18)],6),
    "stomp": (20,1,False,[
        (0,-2,-12,10,65,-50,8,2,-30,10,6,-18),
        (0,-1,0,2,32,-25,-4,7,8,5,7,-8),
        (0,0,0,0,12,-10,-5,10,0,5,10,0),
        (0,.5,1,0,0,0,-5,10,0,5,10,0)],6),
}

def upright_clip(rig, name, spec, big=False):
    fps, loops, ground, keys, count = spec
    clip = Clip(name,count,fps,1,loops)
    base = rig.part("tronco").rest
    for i in range(count):
        q = i*(len(keys)-1)/max(1,count-1)
        k=min(int(q),len(keys)-2); t=q-k
        vals=[a+(b-a)*t for a,b in zip(keys[k],keys[k+1])]
        x,y,a,h,wn,wf,nx,ny,na,fx,fy,fa=vals
        for part,pose in (("tronco",Transform(x,y,a)),("cabeca",Transform(0,0,h)),
                          ("asa-proxima",Transform(0,0,wn)),("asa-distante",Transform(0,0,wf))):
            clip.tracks.setdefault(part,{})[i]=pose
        body=rig.world(clip,i)["tronco"]
        for side,xx,yy,ang in (("proxima",nx,ny,na),("distante",fx,fy,fa)):
            if ground:
                ax=base.x+xx; ay=grounded_ankle(rig,side,ang,yy)+(20 if big else 0)
            else:
                dx,dy=rotate(xx,yy+(6 if big else 0),a)
                ax,ay=body.x+dx,body.y+dy
            place_foot(rig,clip,i,side,ax,ay,ang)
    set_blinks(clip,range(3,count-3) if "scratch" in name else ())
    return clip

def clean_big_torso_neck(image, strength=1.0):
    """Remove the duplicate cheek stripe exposed by lengthening Small Puff.

    Only the upper, interior navy portion of the torso is retouched.
    The cream breast starts at the right of the neck; preserve its edge,
    all alpha values, and the source geometry. Intermediate growth cels
    progressively introduce the correction.
    """
    if image.width!=34 or not 19<=image.height<=33:
        raise ValueError("Expected Puff torso artwork (34 px wide, 19–33 px high)")
    strength=max(0,min(1,strength))
    result=image.copy()
    rows=round(4*image.height/19)+1
    for y in range(rows):
        sample=image.getpixel((13,y))
        if not sample[3] or max(sample[:3])>100:
            continue
        for x in range(15,27):
            r,g,b,a=image.getpixel((x,y))
            # Cream and mixed cream/navy edge pixels, not original feathers.
            if a and r>80 and r>b*.9:
                rgb=tuple(round(v+(target-v)*strength)
                          for v,target in zip((r,g,b),sample[:3]))
                result.putpixel((x,y),(*rgb,a))
    return result


def repair_big_neck_collection(collection):
    """Retouch only the shared Big torso layers in a saved collection."""
    changed=0
    for label in ("big","big-wide"):
        rig=collection.rigs[label]
        part=rig.part("tronco")
        original=rig.image(part)
        repaired=clean_big_torso_neck(original)
        count=sum(original.getpixel((x,y))!=repaired.getpixel((x,y))
                  for y in range(original.height) for x in range(original.width))
        if count:
            part.png=encode_png(repaired)
        changed+=count
    return changed



def close_big_neck_joint(rig):
    """Close the throat seam using the existing modular head/torso geometry.

    The last opaque cream chin pixel (27,29) in the enlarged head must
    overlap the leading cream breast pixels in the 34x33 torso. Work
    entirely in torso-local coordinates so this holds during rotation.
    Keep the animation's original angular and translational variation:
    only a constant, necessary offset is added to the head per clip.
    """
    head=rig.part("cabeca")
    torso=rig.part("tronco")
    if (head.parent!="tronco" or rig.image(head).size!=(39,30)
            or rig.image(torso).size!=(34,33)):
        raise ValueError("Expected the modular Big Puff head (39x30) and torso (34x33)")
    def chin(pose):
        x,y=rotate(27.5-head.pivot_x,29.5-head.pivot_y,head.rest.angle+pose.angle)
        return (torso.pivot_x+head.rest.x+pose.x+x,
                torso.pivot_y+head.rest.y+pose.y+y)
    def shift(poses):
        points=[chin(p) for p in poses]
        # Land the chin inside the narrow upper breast instead of merely
        # touching its antialiased edge. A tiny horizontal correction is
        # needed for strongly tilted (swim/slide/boost) poses only.
        dx=min(0.0,28.0-max(x for x,y in points))
        dy=max(0.0,6.75-min(y for x,y in points))
        return (0.0 if abs(dx)<1e-8 else dx,0.0 if dy<1e-8 else dy)
    dx,dy=shift([Transform()])
    head.rest.x+=dx;head.rest.y+=dy
    changed=int(bool(dx or dy))
    for clip in rig.clips.values():
        dx,dy=shift([clip.pose("cabeca",i) for i in range(clip.frames)])
        if not (dx or dy):continue
        keys=clip.tracks.setdefault("cabeca",{})
        if not keys:keys[0]=Transform()
        for index,pose in keys.items():
            keys[index]=Transform(pose.x+dx,pose.y+dy,pose.angle,pose.opacity)
        changed+=1
    return changed


def repair_big_neck_join(collection):
    """Apply the seam repair to both articulated enlarged groups only."""
    return sum(close_big_neck_joint(collection.rigs[name])
               for name in ("big","big-wide"))


def big_master(small):
    """Keep the approved Puff anatomy, lengthen the torso rather than feet."""
    rig=Rig.from_dict(small.as_dict()); rig.clips={}
    # World joint heights: same crest level, larger chest, same foot design.
    ymap={"tronco":60,"cabeca":42,"asa-proxima":51,"asa-distante":51,
          "perna-proxima":70,"perna-distante":70,"pe-proximo":73.5,
          "pe-distante":73.5,"palpebra":34,"expressao-gameover":34}
    stretch={"tronco":1.75,"cabeca":1.15,"asa-proxima":1.35,"asa-distante":1.35,
             "palpebra":1.15,"expressao-gameover":1.15}
    rig.height=88;rig.hitbox=(16,14,32,64)
    for p in rig.parts:
        s=stretch.get(p.name,1)
        im=small.image(small.part(p.name))
        if s!=1:
            size=(im.width,round(im.height*s))
            new=(resize_head_neck_safe(im,size,p.pivot_x,p.pivot_y) if p.name=="cabeca"
                 else im.resize(size,Image.Resampling.LANCZOS))
            p.pivot_y*=new.height/im.height
            if p.name in ("asa-proxima","asa-distante"):
                new=clean_wing_edge(new)
            if p.name=="tronco":
                new=clean_big_torso_neck(new)
            p.png=encode_png(new)
        p.rest.y=ymap[p.name]-ymap[p.parent] if p.parent else ymap[p.name]
    # Retarget each approved standing/gait phase with independent foot anchors.
    for n in ("stand","idle","walk","run"):
        source=small.clips[f"small-{n}-right"]
        clip=copy.deepcopy(source);clip.name=f"big-{n}-right"
        if n=="idle":
            clip.frames=56;clip.loop_frame=1
            clip.tracks={part:{i:source.pose(part,i*39/55) for i in range(56)} for part in source.tracks}
        for i in range(clip.frames):
            w=small.world(source,i*39/55 if n=="idle" else i)
            for side,foot in (("proxima","pe-proximo"),("distante","pe-distante")):
                f=w[foot]
                place_foot(rig,clip,i,side,f.x,f.y+20,f.angle)
        rig.clips[clip.name]=clip
    return rig

def wide_master(base, big, compact=False):
    rig=Rig.from_dict(base.as_dict());rig.clips={}
    rig.width,rig.height=96,64;rig.hitbox=(32,16,32,32)
    p=rig.part("tronco");p.rest.x=43 if big and not compact else 47;p.rest.y=35
    # All legs use the same approved bone mechanics in their new orientation.
    specs={"slide":(5,30,1),"slidejump":(6,18,None),"float":(10,10,None),
           "swim":(8,12,None),"boost":(6,18,None),"swimjump":(3,15,1)}
    if compact:specs={"duck":(6,30,1),"crawl":(8,12,None),"backflip":(6,18,None)}
    for name,(count,fps,loops) in specs.items():
        c=Clip(f'{"big" if big else "small"}-{name}-right',count,fps,1,loops)
        for i in range(count):
            phase=2*math.pi*i/count; wave=math.sin(phase); other=math.cos(phase); t=i/max(count-1,1)
            x=0;y=0;a=73;h=-47;wn=-10;wf=5;nx=-5;ny=7;fx=5;fy=7;na=0;fa=0
            if name=="slide":
                a=78+4*t; h=-58-3*t;y=2;wn=-8+6*t;wf=10
            elif name=="slidejump":
                a=65+7*wave;h=-42;y=-2+wave;wn=35*wave;wf=-30*wave
                ny+=2*wave;fy-=2*wave
            elif name=="float":
                a=24+4*wave;h=-14;y=1.5*wave;wn=18+15*wave;wf=-18-15*wave
            elif name=="swim":
                a=78+4*wave;h=-48;y=.8*wave;wn=35*wave;wf=-42*wave
                nx+=3*other;fx-=3*other;na=20*wave;fa=-20*wave
            elif name=="boost":
                a=89+3*wave;h=-64;wn=-46+26*wave;wf=45-27*wave;na=16*wave;fa=-16*wave
            elif name=="swimjump":
                a=60-36*t;h=-a*.6;y=1-2*t;wn=18+35*t;wf=-wn
            elif name in ("duck","crawl"):
                a=32+5*(t if name=="duck" else wave);h=-22;y=2
                # A folded leg and low chest, not a scaled standing image.
                nx+=3*wave if name=="crawl" else 0;fx-=3*wave if name=="crawl" else 0
                ny=5+2*max(0,wave);fy=5+2*max(0,-wave);wn=8*wave;wf=-wn
            elif name=="backflip":
                a=-360*i/count;h=0;wn=12;wf=-12;nx=1;ny=4;fx=7;fy=5
                # Big body needs its middle, rather than its chest, as spin center.
                x,y=rotate(0,10,a);x+=5;y-=3
            if big and not compact:
                # Keep the crest inside the 64-high horizontal canvas.
                if name=="float":a+=30;h-=10
                if name=="swimjump":a=max(58,a)
            c.tracks.setdefault("tronco",{})[i]=Transform(x,y,a)
            c.tracks.setdefault("cabeca",{})[i]=Transform(0,0,h)
            c.tracks.setdefault("asa-proxima",{})[i]=Transform(0,0,wn)
            c.tracks.setdefault("asa-distante",{})[i]=Transform(0,0,wf)
            b=rig.world(c,i)["tronco"]
            for side,xx,yy,angle in (("proxima",nx,ny,na),("distante",fx,fy,fa)):
                if name in ("duck","crawl"):
                    # Feet stay under the chest; crawl alternates contact and lift.
                    sign=1 if side=="proxima" else -1
                    lift=2*max(0,sign*wave) if name=="crawl" else 0
                    ax=b.x+sign*5+(3*other*sign if name=="crawl" else 0)
                    ay=grounded_ankle(rig,side,0,lift)-10
                    place_foot(rig,c,i,side,ax,ay,0)
                else:
                    dx,dy=rotate(xx,yy+(7 if big and not compact else 0),a)
                    place_foot(rig,c,i,side,b.x+dx,b.y+dy,a+angle)
        set_blinks(c,())
        fit_wide(rig,c,name in ("slide","duck","crawl"))
        rig.clips[c.name]=c
    return rig

def fit_wide(rig,clip,ground):
    # Inspect on a padded canvas to avoid measuring already-clipped pixels.
    padded=copy.deepcopy(rig);padded.width=224;padded.height=192
    root=padded.part("tronco");root.rest.x+=64;root.rest.y+=64
    for i in range(clip.frames):
        box=padded.render(clip,i).getbbox()
        left,top,right,bottom=[v-64 for v in box]
        if right-left>92 or bottom-top>60:
            raise ValueError(f"Pose too large: {clip.name} {i+1}: {box}")
        pose=clip.tracks["tronco"][i]
        # Grounded poses use hitbox baseline. Underwater poses keep their body
        # near its original anchor while leaving a safe margin on both sides.
        pose.x+=max(2-left,0)+min(94-right,0)
        if ground:
            pose.y+=48-bottom
        else:
            pose.y+=max(2-top,0)+min(62-bottom,0)
        if top+(48-bottom if ground else 0)<0 and ground:
            raise ValueError(f"Ground pose too tall: {clip.name}:{i+1}")

def projects(master):
    small=Rig.from_dict(master.as_dict())
    big=big_master(master)
    for label,r in (("small",small),("big",big)):
        for key,spec in UPRIGHT.items():
            if label=="small" and key in ("stomp","buttjump"):continue
            name=f"{label}-{key}-right"
            r.clips[name]=upright_clip(r,name,spec,label=="big")
    # Credits: a slow greeting with an independent wing/body cycle.
    c=Clip("credits-right",79,10,1,None)
    c.tracks["asa-proxima"]={i:Transform(0,0,ang) for i,ang in [(0,0),(12,0),(22,47),(29,72),(36,40),(43,72),(50,40),(57,67),(69,0),(78,0)]}
    c.tracks["tronco"]={i:Transform(0,y,a) for i,y,a in [(0,0,0),(22,-.5,-2),(45,-.5,-2),(69,0,0),(78,0,0)]}
    set_blinks(c,(10,11,61,62));pin_standing_feet(big,c);big.clips[c.name]=c
    rigs={"small":small,"big":big,"small-wide":wide_master(small,False),"big-wide":wide_master(big,True),"big-compact":wide_master(small,True,compact=True)}
    for name in ("big","big-wide"):close_big_neck_joint(rigs[name])
    return rigs

def lerp(a,b,t):
    return a+(b-a)*t

def growth_frames(small,big,action,count,wide=False):
    """Interpolate pivots, bone lengths and artwork size, not opaque frames."""
    result=[]
    a=small.clips[f"small-{action}-right"]
    b=big.clips[f"big-{action}-right"]
    for i in range(count):
        t=i/(count-1)
        # Smooth acceleration/deceleration of the transformation.
        t=t*t*(3-2*t)
        rig=copy.deepcopy(small)
        rig.width,rig.height=big.width,big.height
        c=Clip("transition",1)
        for p in rig.parts:
            q=big.part(p.name)
            im=small.image(small.part(p.name))
            target=big.image(q)
            size=(round(lerp(im.width,target.width,t)),round(lerp(im.height,target.height,t)))
            if size!=im.size:
                resized=(resize_head_neck_safe(im,size,p.pivot_x,p.pivot_y) if p.name=="cabeca"
                         else im.resize(size,Image.Resampling.LANCZOS))
                if p.name in ("asa-proxima","asa-distante"):
                    resized=clean_wing_edge(resized)
                if p.name=="tronco" and size[1]>im.height:
                    resized=clean_big_torso_neck(resized,t)
                p.png=encode_png(resized)
            p.pivot_x=lerp(p.pivot_x,q.pivot_x,t);p.pivot_y=lerp(p.pivot_y,q.pivot_y,t)
            p.rest=Transform(*(lerp(getattr(p.rest,k),getattr(q.rest,k),t) for k in ("x","y","angle","opacity")))
            if p.name=="tronco" and not wide:p.rest.y+=20*(1-t)
            aa=a.pose(p.name,0);bb=b.pose(p.name,0)
            c.tracks[p.name]={0:Transform(*(lerp(getattr(aa,k),getattr(bb,k),t) for k in ("x","y","angle","opacity")))}
        if wide:fit_wide(rig,c,action=="slide")
        result.append(rig.render(c,0))
    return result

def atlas(name, frames, out):
    w,h=frames[0].size
    path=f"review-atlas/{name}.png"
    cols=min(8,len(frames));rows=math.ceil(len(frames)/cols)
    sheet=Image.new("RGBA",(cols*(w+4),rows*(h+4)))
    regions=[]
    for i,im in enumerate(frames):
        if im.size!=(w,h) or not im.getbbox():raise ValueError(f"Invalid frame {name}:{i}")
        x=(i%cols)*(w+4)+2;y=(i//cols)*(h+4)+2
        sheet.alpha_composite(im,(x,y))
        regions.append(f'(region {quoted(path)} {x} {y} {w} {h})')
    sheet.save(out/path)
    return "(regions\n      "+"\n      ".join(regions)+"\n    )"

def build(source, output, master=None, collection=None):
    if output==source or source in output.parents:raise ValueError("Output must be outside the game asset folder")
    if output.exists():raise FileExistsError(f"Choose a new output directory: {output}")
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".puff-review-",dir=output.parent))
    try:
        # Preserve source files/aliases intact; write replacement atlases only into review.
        shutil.copytree(source,stage,dirs_exist_ok=True)
        (stage/"review-atlas").mkdir()
        (stage/"rigs").mkdir()
        doc=SpriteDocument(stage/"puff.sprite")
        specs={}
        if collection is None:
            rigs=projects(master)
            for label,rig in rigs.items():
                rig.validate();rig.save(stage/"rigs"/f"puff-{label}.rig.json")
                for name,c in rig.clips.items():
                    orig=doc.resolve(name)
                    im0=doc.load_frame(orig.frames[0])
                    frames=[rig.render(c,i) for i in range(c.frames)]
                    if name=="gameover":
                        # Keep existing 96x64 anchor while preserving approved 64x64 pixels.
                        padded=[]
                        for im in frames:
                            canvas=Image.new("RGBA",im0.size);canvas.alpha_composite(im,(16,-10));padded.append(canvas)
                        frames=padded
                    if frames[0].size!=im0.size:raise ValueError(f"Canvas mismatch {name}")
                    specs[name]=dict(fps=c.fps,loops=c.loops,loop=c.loop_frame,frames=frames)
            for name,action,count,wide in (("grow-right","stand",8,False),
                                           ("swimgrow-right","swim",8,True),
                                           ("slidegrow-right","slide",6,True)):
                sr=rigs["small-wide" if wide else "small"];br=rigs["big-wide" if wide else "big"]
                specs[name]=dict(fps=16,loops=1,loop=1,frames=growth_frames(sr,br,action,count,wide))
            # Preserve the approved rear-view climbing, its associated growth,
            # and the deliberately static earth stone, with original art/timing.
            preserved={n for n,a in doc.actions.items() if a.editable and n not in specs}
            expected={"small-climb-right","big-climb-right","climbgrow-right","earth-stone"}
            if preserved!=expected:raise ValueError(f"Unexpected direct actions: {preserved ^ expected}")
        else:
            collection.validate()
            if set(collection.actions)!=set(doc.actions):
                raise ValueError("Collection action names differ from the game sprite")
            for name,a in doc.actions.items():
                if not a.editable:continue
                r,c=collection.resolve(name)
                orig=doc.resolve(name)
                if r.hitbox!=orig.hitbox or (r.width,r.height)!=doc.load_frame(orig.frames[0]).size:
                    raise ValueError(f"Changed game canvas/hitbox: {name}. Restore original geometry for this review export.")
                specs[name]=dict(fps=c.fps,loops=c.loops,loop=c.loop_frame,
                                 frames=[collection.render(name,i) for i in range(c.frames)])
            preserved=set()
        patches=[]
        for name,s in specs.items():
            a=doc.actions[name]
            content=atlas(name,s["frames"],stage)
            f=a.fields[a.source_type];patches.append((f.start,f.end,content))
        # Mirrors specify their own timing in SuperTux. Update alongside sources.
        for name,a in doc.actions.items():
            target=name if name in specs else a.dependency
            if target not in specs or (name not in specs and a.source_type not in ("mirror-action","flip-action")):continue
            s=specs[target];fields={"fps":f'(fps {number(s["fps"])})',"loop-frame":f'(loop-frame {s["loop"]})',
                "loops":f'(loops {s["loops"]})' if s["loops"] is not None else ""}
            additions=[]
            for key,val in fields.items():
                old=a.fields.get(key)
                if old:patches.append((old.start,old.end,val))
                elif val:additions.append(val)
            if additions:patches.append((a.node.end-1,a.node.end-1,"\n    "+"\n    ".join(additions)))
        new=doc.text
        for start,end,val in sorted(patches,reverse=True):new=new[:start]+val+new[end:]
        (stage/"puff.sprite").write_bytes(new.encode("utf-8"))
        after=SpriteDocument(stage/"puff.sprite")
        if set(after.actions)!=set(doc.actions):raise ValueError("Action set changed")
        for name in after.actions:
            before=doc.resolve(name);result=after.resolve(name)
            if before.hitbox!=result.hitbox:raise ValueError(f"Hitbox changed: {name}")
            for fr in result.frames:after.load_frame(fr)
        if collection is None:collection=make_collection(rigs,after)
        collection.save(stage/"rigs"/"puff-complete.rig.json")
        if output.exists():raise FileExistsError(output)
        stage.rename(output)
        print(f"{len(specs)} rebuilt direct actions, {len(preserved)} preserved, {len(after.actions)} total. {output/'puff.sprite'}")
    finally:
        if stage.exists():shutil.rmtree(stage)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,default=SOURCE)
    inputs=p.add_mutually_exclusive_group()
    inputs.add_argument("--master",type=Path)
    inputs.add_argument("--collection",type=Path,help="Export a complete Rig 2D collection, preserving edits to its groups")
    p.add_argument("--repair-big-neck",action="store_true",help="Retouch Big torso layers in an existing collection; preserve baked frame groups")
    p.add_argument("--output",type=Path,default=HERE/"puff-review")
    args=p.parse_args()
    if args.repair_big_neck and not args.collection:
        p.error("--repair-big-neck requires --collection")
    if args.collection:
        collection=RigCollection.load(args.collection)
        if args.repair_big_neck:
            print(f"{repair_big_neck_collection(collection)} Big torso pixels corrected across shared groups.")
        build(args.source.resolve(),args.output.resolve(),collection=collection)
    else:
        build(args.source.resolve(),args.output.resolve(),Rig.load(args.master or HERE/"models/puff-small.rig.json"))
if __name__=="__main__":main()
