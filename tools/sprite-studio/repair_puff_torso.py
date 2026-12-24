"""Repair the torso seam in an existing master without touching custom wings."""
from pathlib import Path
import argparse
from rig_model import Rig
from build_puff_master import repair_torso


def repair(source, output):
    source=Path(source).resolve()
    output=Path(output).resolve()
    if output.exists():
        raise FileExistsError(f"Choose a new output path: {output}")
    rig=Rig.load(source)
    before=rig.image(rig.part("tronco"))
    repair_torso(rig)
    after=rig.image(rig.part("tronco"))
    changed=sum(before.getpixel((x,y))!=after.getpixel((x,y))
                for y in range(before.height) for x in range(before.width))
    output.parent.mkdir(parents=True,exist_ok=True)
    rig.save(output)
    print(f"{changed} torso pixels corrected; other layers and animations unchanged.")
    print(output)
    return changed


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--master",type=Path,required=True,help="Your own saved master (including manual wing edits)")
    p.add_argument("--output",type=Path,required=True,help="New rig JSON file; existing files are never overwritten")
    args=p.parse_args()
    try:
        repair(args.master,args.output)
    except (ValueError,OSError) as exc:
        p.error(str(exc))

if __name__=="__main__":main()
