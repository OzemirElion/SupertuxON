"""Build an editable Small Puff cut-out rig from the project's own sprite art.

All artwork comes from Small Puff's existing PNGs and local color samples.
The hand-authored masks and motion curves are independent of Tux artwork.
Run from tools/sprite-studio: python build_puff_master.py
"""
from pathlib import Path
import argparse
import math

from PIL import Image, ImageDraw, ImageChops, ImageEnhance

from rig_model import Rig, Clip, Transform, rotate, encode_png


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


def alarm_eye(stand):
    """Local facial variant: preserve Puff's face contour and palette.

    Only the visible eye and brow are retouched: more sclera, a contracted
    pupil and a raised, inward-sloping brow. No new source artwork.
    """
    from PIL import ImageFilter
    # Cover the original eye with a piece of its own cream cheek palette.
    # The edge fades on cream pixels, preserving head and beak silhouette.
    mask=Image.new("L",stand.size)
    ImageDraw.Draw(mask).polygon([(33,25),(35,24),(38,24),(40,25),
                                  (41,27),(41,32),(40,34),(34,34),(32,31),(32,27)],fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(.38))
    patch=Image.new("RGBA",stand.size)
    for y in range(64):
        for x in range(64):
            a=mask.getpixel((x,y))
            if a:
                color=stand.getpixel((31 if y<33 else 32,max(25,min(35,y))))
                patch.putpixel((x,y),(*color[:3],a))
    # Retain pixel-art softness at native 64x64 by supersampling only this
    # little eye layer. All colors are sampled from the original Puff.
    n=8
    mark=Image.new("RGBA",(64*n,64*n))
    d=ImageDraw.Draw(mark)
    def ellipse(box,fill):
        d.ellipse(tuple(round(v*n) for v in box),fill=fill)
    def line(points,fill,width):
        d.line([(round(x*n),round(y*n)) for x,y in points],fill=fill,width=round(width*n),joint="curve")
    outline=stand.getpixel((35,26))[:3]+(255,)
    eye_white=stand.getpixel((36,30))[:3]+(255,)
    pupil=stand.getpixel((38,30))[:3]+(255,)
    eyebrow=stand.getpixel((36,25))[:3]+(255,)
    ellipse((33.8,25.5,41.0,33.6),outline)
    ellipse((34.5,26.15,40.3,32.95),eye_white)
    ellipse((37.5,27.5,39.15,30.65),pupil)
    ellipse((37.62,27.62,38.0,28.03),eye_white)
    line([(33.8,25.1),(35.2,24.5),(36.7,23.9),(38.2,24.15)],eyebrow,1.15)
    # Small dark opening at the existing upper/lower beak seam, giving
    # the expression a gasp without replacing the original beak silhouette.
    mouth=stand.getpixel((48,36))[:3]+(255,)
    d.polygon([(round(x*n),round(y*n)) for x,y in
               [(41.6,35.2),(43.7,35.05),(46.8,35.35),(48.1,35.7),
                (46.2,36.8),(43.5,37.25),(42.1,36.65)]],fill=mouth)
    patch.alpha_composite(mark.resize(stand.size,Image.Resampling.LANCZOS))
    return patch


def clean_wing_edge(image):
    """Remove cream belly/neck contamination from a dark Puff wing cutout.

    The original art has navy feathers with RGB channel maxima <= 100
    inside these cutouts. Bright pixels at the seam are from the cream
    body/neck, not highlights on the wing. Dark warm edge pixels are mixed
    outline colours; restore their navy tone without changing their alpha.
    Never change the cutout canvas size or joint position.
    """
    source=image.convert("RGBA")
    result=source.copy()
    palette=[]
    for y in range(source.height):
        for x in range(source.width):
            r,g,b,a=source.getpixel((x,y))
            if a>=128 and b>r and b>g and b<=75:
                palette.append((x,y,(r,g,b)))
    if not palette:
        raise ValueError("No dark navy wing palette found")
    for y in range(source.height):
        for x in range(source.width):
            r,g,b,a=source.getpixel((x,y))
            if not a or max(r,g,b)>100:
                result.putpixel((x,y),(0,0,0,0))
            elif r>=b and max(r,g,b)>=50:
                # Pick an actual nearby outline/feather colour, preferring
                # similar brightness; do not paint new opaque pixels.
                brightness=(r+g+b)/3
                _,_,rgb=min(palette,key=lambda p:
                    2*abs(sum(p[2])/3-brightness)+abs(p[0]-x)+abs(p[1]-y))
                result.putpixel((x,y),(*rgb,a))
    return result


def clean_wings(rig):
    for name in ("asa-proxima","asa-distante"):
        part=rig.part(name)
        part.png=encode_png(clean_wing_edge(rig.image(part)))
    return rig


def fix_torso_seam(image):
    """Remove the horizontal fill artefact from the original 34x19 torso.

    The old underpainting copied a dark outline sample across row 6.
    Interpolate the two adjacent navy rows only where that exact fill
    colour is still present. Keep alpha, contour, belly and all other
    pixels intact; custom edits elsewhere are not touched.
    """
    result=image.convert("RGBA").copy()
    if result.size!=(34,19):
        raise ValueError("Expected the original 34x19 Small Puff torso")
    for x in range(12,25):
        r,g,b,a=result.getpixel((x,6))
        if not a or (r,g,b)!=(26,28,44):
            continue
        above=image.getpixel((x,5))
        below=image.getpixel((x,7))
        if not (above[3] and below[3] and max(above[:3]+below[:3])<=100):
            continue
        rgb=tuple(round((u+v)/2) for u,v in zip(above[:3],below[:3]))
        result.putpixel((x,6),(*rgb,a))
    return result


def repair_torso(rig):
    part=rig.part("tronco")
    source=rig.image(part)
    image=fix_torso_seam(source)
    if source.tobytes()!=image.tobytes():
        part.png=encode_png(image)
    return rig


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
    # Existing closed-eye art from the Puff idle atlas. The patch follows
    # the head pivot, so it can blink in any animated pose.
    with Image.open(source.parent/"atlas/special.png") as atlas:
        idle=atlas.crop((2,2,66,66)).convert("RGBA")
    blink=Image.new("RGBA",(64,64))
    blink.paste(idle.crop((31,22,42,35)),(32,23))
    blink=mask_poly(blink,[(33,24),(36,23),(39,24),(41,26),(41,33),
                           (39,35),(34,35),(32,32),(32,26)],smooth=True)
    add_canvas_piece(rig,"palpebra",blink,(37,30),"cabeca")
    add_canvas_piece(rig,"expressao-gameover",alarm_eye(stand),(37,30),"cabeca")
    clean_wings(rig)
    repair_torso(rig)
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
    # Newly added facial overlay must never change the approved walk cels.
    set_blinks(walk,())
    stand=build_stand(rig)
    idle=build_idle(rig)
    run=build_run(rig)
    gameover=build_gameover(rig)
    rig.clips={c.name:c for c in (stand,idle,walk,run,gameover)}
    rig.validate()
    return rig


def set_keys(clip,name,rows):
    clip.tracks[name]={i:Transform(x,y,a) for i,x,y,a in rows}


def set_blinks(clip,closed):
    # Explicit adjacent opacity keys prevent an unwanted double-eye dissolve.
    closed=set(closed)
    clip.tracks["palpebra"]={i:Transform(opacity=1 if i in closed else 0)
                              for i in range(clip.frames)}
    clip.tracks["expressao-gameover"]={0:Transform(opacity=0)}


def pin_standing_feet(rig,clip):
    anchors=rig.world(None,0)
    for i in range(clip.frames):
        for side,key in (("proxima","pe-proximo"),("distante","pe-distante")):
            a=anchors[key]
            place_foot(rig,clip,i,side,a.x,a.y,0)


def build_stand(rig):
    """Subtle breathing with occasional blinks, feet planted throughout."""
    c=Clip("small-stand-right",40,10,1,None)
    set_keys(c,"tronco",[(0,0,0,0),(5,0,-.6,-.4),(10,0,.35,.4),
                         (15,0,-.65,-.3),(20,0,.4,.5),(25,0,-.5,-.3),
                         (30,0,.25,.3),(35,0,-.55,-.4),(39,0,0,0)])
    set_keys(c,"cabeca",[(0,0,0,0),(9,0,0,1.3),(18,0,0,-.8),
                         (29,0,-.3,.8),(39,0,0,0)])
    set_keys(c,"asa-proxima",[(0,0,0,0),(5,0,0,2.5),(10,0,0,-1.5),
                              (15,0,0,2.5),(20,0,0,-1.5),(25,0,0,2.5),
                              (30,0,0,-1.5),(35,0,0,2.5),(39,0,0,0)])
    set_blinks(c,(13,14,32))
    pin_standing_feet(rig,c)
    return c


def build_idle(rig):
    """A patient bird settles, dozes briefly and perks up."""
    c=Clip("small-idle-right",40,12,5,None)
    set_keys(c,"tronco",[(0,0,0,0),(3,0,.4,-.7),(4,0,.3,-.5),
                         (10,0,1.0,-1.4),(16,0,.6,-.8),(22,0,1.1,-1.4),
                         (29,0,.4,-.2),(33,.2,-1.3,1.7),(37,0,.1,0),(39,0,.2,-.4)])
    set_keys(c,"cabeca",[(0,0,0,0),(4,0,.2,1.5),(10,0,.8,4.5),
                         (17,0,.6,3.5),(23,0,1,5),(29,0,.3,2),
                         (33,0,-.5,-4),(37,0,0,0),(39,0,.2,1.3)])
    set_keys(c,"asa-proxima",[(0,0,0,0),(4,0,0,1),(10,0,0,4),
                              (22,0,0,1),(29,0,0,-7),(33,0,0,32),
                              (36,0,0,12),(39,0,0,2)])
    set_keys(c,"asa-distante",[(0,0,0,0),(4,0,0,0),(29,0,0,0),
                               (33,0,0,-25),(36,0,0,-10),(39,0,0,0)])
    set_blinks(c,(*range(10,16),*range(21,26),31,32))
    pin_standing_feet(rig,c)
    return c


def build_run(rig):
    """Two flight phases, push-offs and alternating contacts."""
    c=Clip("small-run-right",9,15,2,None)
    body_y=[0,.3,.5,-1.5,-2.0,.3,.5,-1.5,-2.0]
    body_x=[0,1.0,1.6,1.4,1.2,1.0,1.6,1.4,1.2]
    body_angle=[0,6,8,9,7,6,8,9,7]
    near_x=[26,40,34,26,22,22,27,33,38]
    far_x=[36,22,27,33,38,40,34,26,22]
    near_lift=[0,0,0,.8,2.8,1.7,3.8,4.2,2.7]
    far_lift=[0,1.7,3.8,4.2,2.7,0,0,.8,2.8]
    near_angle=[0,-13,0,17,31,26,5,-15,-18]
    far_angle=[0,26,5,-15,-18,-13,0,17,31]
    wing=[0,22,12,-10,-27,-22,-12,10,27]
    for i in range(c.frames):
        c.tracks.setdefault("tronco",{})[i]=Transform(body_x[i],body_y[i],body_angle[i])
        c.tracks.setdefault("cabeca",{})[i]=Transform(0,0,-body_angle[i]*.7)
        c.tracks.setdefault("asa-proxima",{})[i]=Transform(0,0,wing[i])
        c.tracks.setdefault("asa-distante",{})[i]=Transform(0,0,-wing[i])
        place_foot(rig,c,i,"proxima",near_x[i],grounded_ankle(rig,"proxima",near_angle[i],near_lift[i]),near_angle[i])
        place_foot(rig,c,i,"distante",far_x[i],grounded_ankle(rig,"distante",far_angle[i],far_lift[i]),far_angle[i])
    set_blinks(c,())
    return c


def build_gameover(rig):
    """Frantic wing beats and alternating foot kicks, in a looping falling pose."""
    c=Clip("gameover",4,30,1,None)
    # Keep the falling character centered on its original 64x64 canvas.
    for i,(bob,body_angle,near_wing,far_wing,nx,ny,na,fx,fy,fa) in enumerate([
        (-3,-7,54,-60,26,52,22,36,50,-25),
        (-2,-4,13,-32,28,51,-9,34,53,16),
        (-3,-6,-35,8,29,50,-25,35,52,26),
        (-2,-4,13,-32,27,53,19,36,51,-10),
    ]):
        c.tracks.setdefault("tronco",{})[i]=Transform(0,bob,body_angle)
        c.tracks.setdefault("cabeca",{})[i]=Transform(0,0,4-body_angle*.3)
        c.tracks.setdefault("asa-proxima",{})[i]=Transform(0,0,near_wing)
        c.tracks.setdefault("asa-distante",{})[i]=Transform(0,0,far_wing)
        place_foot(rig,c,i,"proxima",nx,ny,na)
        place_foot(rig,c,i,"distante",fx,fy,fa)
    set_blinks(c,())
    c.tracks["expressao-gameover"]={0:Transform(opacity=1)}
    return c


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
