"""Export all native Puff frames to one transparent PNG, without resampling."""
from pathlib import Path
import argparse
import json
import math
from PIL import Image, PngImagePlugin
from sprite_model import SpriteDocument


def export_sheet(sprite, output, columns=32, padding=2):
    sprite,output=Path(sprite),Path(output)
    if output.exists():
        raise FileExistsError(f"Choose a new PNG path: {output}")
    if output.suffix.lower()!=".png" or not 1<=columns<=128 or not 0<=padding<=32:
        raise ValueError("Use a PNG output, 1–128 columns and 0–32 px padding")
    doc=SpriteDocument(sprite)
    # Clones reuse existing frames. Keep every source and mirrored action,
    # including repeated cels inside animation loops, in manifest order.
    groups=[]
    for name,a in doc.actions.items():
        if a.source_type=="clone-action":
            continue
        anim=doc.resolve(name)
        groups.append((name,[doc.load_frame(f) for f in anim.frames]))
    count=sum(len(frames) for _,frames in groups)
    if not count:raise ValueError("No sprite frames")
    width=max(im.width for _,frames in groups for im in frames)
    height=max(im.height for _,frames in groups for im in frames)
    cw,ch=width+padding*2,height+padding*2
    # Add one transparent cell between actions to maintain visual grouping.
    slots=count+len(groups)-1
    rows=math.ceil(slots/columns)
    sheet=Image.new("RGBA",(columns*cw,rows*ch),(0,0,0,0))
    index={}
    slot=0
    for name,frames in groups:
        rectangles=[]
        for im in frames:
            x=(slot%columns)*cw+padding+(width-im.width)//2
            y=(slot//columns)*ch+padding+(height-im.height)//2
            # Paste exact RGBA pixels, including source alpha and offsets.
            sheet.paste(im,(x,y))
            rectangles.append([x,y,im.width,im.height])
            slot+=1
        index[name]=rectangles
        slot+=1
    metadata=PngImagePlugin.PngInfo()
    metadata.add_text("Description","Puff animation sheet with transparent background; clone actions omitted.")
    metadata.add_text("ActionIndex",json.dumps(index,separators=(",",":")))
    output.parent.mkdir(parents=True,exist_ok=True)
    sheet.save(output,pnginfo=metadata,optimize=True)
    with Image.open(output) as saved:
        if saved.mode!="RGBA" or saved.size!=sheet.size:
            raise ValueError("PNG failed RGBA verification")
        for name,frames in groups:
            for im,(x,y,w,h) in zip(frames,index[name]):
                assert saved.crop((x,y,x+w,y+h)).tobytes()==im.tobytes(),name
    print(f"{count} frames / {len(groups)} actions; {sheet.width}x{sheet.height} RGBA — {output}")
    return count,len(groups),sheet.size


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sprite",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--columns",type=int,default=32)
    args=p.parse_args()
    try:export_sheet(args.sprite,args.output,args.columns)
    except (ValueError,OSError) as exc:p.error(str(exc))

if __name__=="__main__":main()
