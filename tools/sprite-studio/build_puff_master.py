"""Build an editable Small Puff cut-out rig from the project's own sprite art.

All artwork comes from Small Puff's existing PNGs and local color samples.
The hand-authored masks and motion curves are independent of Tux artwork.
Run from tools/sprite-studio: python build_puff_master.py
"""
from pathlib import Path
import argparse
import math

from PIL import Image, ImageDraw, ImageChops, ImageEnhance

from rig_model import Rig, Clip, Transform, rotate


def mask_poly(image, points, smooth=False):
    mask=Image.new("L",image.size)
    if smooth:
        n=4
        big=Image.new("L",(image.width*n,image.height*n))
        ImageDraw.Draw(big).polygon([(round(x*n),round(y*n)) for x,y in points],fill=255)
        mask=big.resize(image.size,Image.Resampling.LANCZOS)
    else:
        ImageDraw.Draw(mask).polygon(points,fill=255)
    result=image.copy()
    result.putalpha(ImageChops.multiply(image.getchannel("A"),mask))
    return result


def rgb_at(im,x,y):
    return im.getpixel((x,y))[:3]


def add_canvas_piece(rig,name,image,world_pivot,parent=""):
    bounds=image.getbbox()
    if not bounds:
        raise ValueError(f"Empty part: {name}")
    x,y=world_pivot
    part=rig.add_part(name,image.crop(bounds),origin=bounds[:2])
    rig.change_pivot(name,x-bounds[0],y-bounds[1])
    if parent:
        rig.change_parent(name,parent)
    return part


def feet_piece(walk):
    # A single separated foot from our original Puff, not the overlapping
    # standing feet. The opposite foot reuses anatomy with darker shading.
    return mask_poly(walk,[(17,54),(19,52),(22,51),(24,53),(27,54),(28,56),(27,58),(17,58)],smooth=True)

def leg_piece(source,hip):
    # A short rounded stem, shaded with the original toe/outline palette.
    # It hides behind the torso and connects the independently rotated foot.
    im=Image.new("RGBA",(64,64))
    x,y=hip
    d=ImageDraw.Draw(im)
    dark=rgb_at(source,18,55)
    orange=rgb_at(source,22,54)
    d.rounded_rectangle((x-2,y-1,x+2,y+6),radius=2,fill=(*dark,255))
    d.rounded_rectangle((x-1,y,x+1,y+5),radius=1,fill=(*orange,255))
    return im


def build(source):
    stand=Image.open(source/"stand-0.png").convert("RGBA")
    walk=Image.open(source/"walk-0.png").convert("RGBA")
    fall=Image.open(source/"fall-0.png").convert("RGBA")
    if any(im.size!=(64,64) for im in (stand,walk,fall)):
        raise ValueError("Small Puff source canvas must be 64x64")
    rig=Rig()
    # Head/crest/beak as one joint with an overlapping neck seam.
    head_boundary=[(0,0),(63,0),(63,40),(42,40),(39,41),(34,40),(28,39),(21,39),(0,39)]
    head=mask_poly(stand,head_boundary)
    # Body without feet or protruding beak. Keep a few neck pixels as underpaint.
    torso=mask_poly(stand,[(0,35),(28,35),(32,36),(39,38),(42,40),(45,40),
                          (45,53),(39,54),(33,54),(28,53),(20,53),(0,53)])
    # Remove the near wing from its base surface by locally underpainting the
    # dark body feathers. Its exact original pixels remain in the wing layer.
    wing_outline=[(19,45),(21,42),(26,40),(31,40),(36,39),(39,39),
                  (37,43),(35,46),(33,48),(30,50),(27,51),(24,50),(21,48)]
    wing=mask_poly(stand,wing_outline)
    wing_mask=Image.new("L",stand.size)
    ImageDraw.Draw(wing_mask).polygon(wing_outline,fill=255)
    for y in range(39,52):
        for x in range(18,40):
            if not wing_mask.getpixel((x,y)):continue
            r,g,b,a=torso.getpixel((x,y))
            # Only replace dark feathers; never paint over the cream belly.
            if a and b>=r*.85 and r<110:
                # Borrow actual navy pixels from the remaining protected torso.
                sample_x=18 if y<47 else 19
                color=stand.getpixel((sample_x,y))
                if color[3]<240 or color[0]>100:
                    color=stand.getpixel((23,37))
                torso.putpixel((x,y),(*color[:3],a))
    # Reject cream pixels from the wing piece at its contact with the belly.
    # Repair the corresponding part of the torso WITHOUT deleting the belly.
    for y in range(64):
        for x in range(64):
            r,g,b,a=wing.getpixel((x,y))
            if a and r>110 and r>b*1.15:
                wing.putpixel((x,y),(0,0,0,0))
            r,g,b,a=torso.getpixel((x,y))
            if (y>=54 and a) or (y>=52 and a and r>max(55,b*1.6) and g<r*.8):
                torso.putpixel((x,y),(0,0,0,0))
    # Far wing from the original fall pose, retaining the original silhouette.
    far_wing=mask_poly(fall,[(42,40),(47,39),(52,39),(54,41),(53,44),(51,46),(48,48),(45,49),(41,49),(40,45)],smooth=True)
    for y in range(64):
        for x in range(64):
            r,g,b,a=far_wing.getpixel((x,y))
            if a and r>110 and r>b*1.15:
                far_wing.putpixel((x,y),(0,0,0,0))
    near_foot=feet_piece(walk)
    far_foot=ImageEnhance.Brightness(near_foot).enhance(.86)
    # Add layers in back-to-front order; parent assignments come afterward.
    add_canvas_piece(rig,"asa-distante",far_wing,(43,43))
    add_canvas_piece(rig,"perna-distante",leg_piece(walk,(35,50)),(35,50))
    p=add_canvas_piece(rig,"pe-distante",far_foot,(21,53));p.rest.x,p.rest.y=36,53.5
    add_canvas_piece(rig,"perna-proxima",leg_piece(walk,(26,50)),(26,50))
    add_canvas_piece(rig,"tronco",torso,(31,45))
    p=add_canvas_piece(rig,"pe-proximo",near_foot,(21,53));p.rest.x,p.rest.y=26,53.5
    add_canvas_piece(rig,"cabeca",head,(32,37))
    add_canvas_piece(rig,"asa-proxima",wing,(34,41))
    for name,parent in (("asa-distante","tronco"),("perna-distante","tronco"),("pe-distante","perna-distante"),
                        ("perna-proxima","tronco"),("pe-proximo","perna-proxima"),("cabeca","tronco"),("asa-proxima","tronco")):
        rig.change_parent(name,parent)
    # The far wing rests inside the silhouette behind the torso.
    far=rig.part("asa-distante")
    far.rest=Transform(8,-4,68)
    rig.validate()
    return rig


def place_foot(rig,clip,i,side,ankle_x,ankle_y,foot_angle):
    """Aim the shin at an art-directed ankle, keep heel/toe pose independent."""
    leg=rig.part("perna-"+side)
    foot=rig.part("pe-proximo" if side=="proxima" else "pe-distante")
    parent=rig.world(clip,i)["tronco"]
    # Convert absolute ankle positions to the torso coordinate frame.
    tx,ty=rotate(ankle_x-parent.x,ankle_y-parent.y,-parent.angle)
    dx,dy=tx-leg.rest.x,ty-leg.rest.y
    target_angle=math.degrees(math.atan2(-dx,dy))
    # Leg stays short. A small shift of the hip prevents detached feet; torso
    # occludes the upper stem. The foot child is pinned to the target ankle.
    target_angle=max(-75,min(75,target_angle))
    vx,vy=rotate(foot.rest.x,foot.rest.y,target_angle)
    leg_x,leg_y=tx-vx,ty-vy
    clip.tracks.setdefault(leg.name,{})[i]=Transform(leg_x-leg.rest.x,leg_y-leg.rest.y,target_angle-leg.rest.angle)
    clip.tracks.setdefault(foot.name,{})[i]=Transform(0,0,foot_angle-parent.angle-target_angle-foot.rest.angle)


def grounded_ankle(rig,side,angle,lift):
    name="pe-proximo" if side=="proxima" else "pe-distante"
    p=rig.part(name)
    image=rig.image(p)
    points=[rotate(x+.5-p.pivot_x,y+.5-p.pivot_y,angle)[1]+.5
            for y in range(image.height) for x in range(image.width)
            if image.getpixel((x,y))[3]>64]
    return 58-max(points)-lift


def create_actions(rig):
    # Standing preserves the designed resting pose. Minimal body motion is
    # intentionally omitted until the master model has been visually approved.
    stand=Clip("small-stand-right",1,10,1,None)
    # An entry frame and a loop of eight intentionally authored gait phases.
    # Cadence matches the existing game action; poses are Puff-specific.
    walk=Clip("small-walk-right",9,14,2,None)
    body_y=[0,0,.5,0,-.65,0,.5,0,-.65]
    body_angles=[0,0,1,0,-1,0,1,0,-1]
    near_x=[26,38,34,30,25,22,26,31,35]
    near_lift=[0,0,0,0,0,.4,3.5,3,1]
    near_angle=[0,-10,0,0,14,16,10,-6,-12]
    far_x=[36,22,26,31,35,38,34,30,25]
    far_lift=[0,.4,3.5,3,1,0,0,0,0]
    far_angle=[0,16,10,-6,-12,-10,0,0,14]
    wing_angles=[0,12,7,-4,-12,-12,-7,4,12]
    for i in range(9):
        walk.tracks.setdefault("tronco",{})[i]=Transform(0,body_y[i],body_angles[i])
        walk.tracks.setdefault("cabeca",{})[i]=Transform(0,0,-body_angles[i]*.6)
        walk.tracks.setdefault("asa-proxima",{})[i]=Transform(0,0,wing_angles[i])
        walk.tracks.setdefault("asa-distante",{})[i]=Transform(0,0,-wing_angles[i])
        place_foot(rig,walk,i,"proxima",near_x[i],grounded_ankle(rig,"proxima",near_angle[i],near_lift[i]),near_angle[i])
        place_foot(rig,walk,i,"distante",far_x[i],grounded_ankle(rig,"distante",far_angle[i],far_lift[i]),far_angle[i])
    rig.clips={stand.name:stand,walk.name:walk}
    rig.validate()
    return rig


def main():
    here=Path(__file__).resolve().parent
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source",type=Path,default=here.parents[1]/"data/images/creatures/puff/small")
    cli.add_argument("--output",type=Path,default=here/"models/puff-small.rig.json")
    cli.add_argument("--force",action="store_true",help="Allow replacing an existing output")
    args=cli.parse_args()
    if args.output.exists() and not args.force:
        cli.error("Output already exists; choose --output or explicitly use --force")
    rig=create_actions(build(args.source))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    rig.save(args.output)
    print(f"Saved {args.output}: {len(rig.parts)} layers, {len(rig.clips)} actions")


if __name__=="__main__":
    main()
