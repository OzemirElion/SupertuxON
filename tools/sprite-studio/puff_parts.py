"""Consolidate Puff's current Rig 2D collection into reusable transparent PNGs."""
from pathlib import Path
import argparse
import copy
import hashlib
import json
import re
import shutil
import tempfile

from rig_collection import RigCollection
from sprite_model import SpriteDocument
from build_puff_collection import build, SOURCE, HERE, repair_big_neck_join


def safe_name(value):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", value):
        raise ValueError(f"Invalid part/group name: {value}")
    return value


def export_parts(collection, directory):
    """Write one PNG per unique anatomical layer (or legacy frame)."""
    directory=Path(directory)
    data=copy.deepcopy(collection.as_dict())
    data.update(version=3,kind="puff-parts-collection")
    shared={}
    for group,rig in collection.rigs.items():
        safe_name(group)
        for p,entry in zip(rig.parts,data["rigs"][group]["parts"]):
            safe_name(p.name)
            im=rig.image(p)
            is_frame=group in collection.frame_groups
            # Anatomically identical layers share a file across variants.
            # Keep baked frames distinct so they can be edited independently.
            digest=hashlib.sha256(im.tobytes()).hexdigest()
            key=(p.name,im.size,digest) if not is_frame else (group,p.name)
            if key not in shared:
                base="frames" if is_frame else "parts"
                rel=f"{base}/{group}/{p.name}.png"
                path=directory/rel
                path.parent.mkdir(parents=True,exist_ok=True)
                im.save(path,format="PNG")
                shared[key]=rel
            entry.pop("png")
            entry["file"]=shared[key]
            entry["size"]=list(im.size)
    path=directory/"puff-parts.rig.json"
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return path


def prune_rendered_assets(directory):
    """Remove copied legacy images not referenced by the new game manifest."""
    doc=SpriteDocument(directory/"puff.sprite")
    refs={(directory/f.path).resolve()
          for name,a in doc.actions.items() if a.editable
          for f in doc.direct_frames(name)}
    for path in directory.rglob("*.png"):
        if path.resolve() not in refs:
            path.unlink()
    for path in sorted(directory.rglob("*"),key=lambda p:len(p.parts),reverse=True):
        if path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    # The game tree's README describes the old art, not these generated atlases.
    old_readme=directory/"README.md"
    if old_readme.is_file():old_readme.unlink()


def consolidate(source, output, collection, replace=False):
    """Build and verify the entire collection, then publish the new folder."""
    source=Path(source).resolve();output=Path(output).resolve()
    if output.exists() and not (replace and (output/"puff-parts.rig.json").is_file()
                              and (output/"puff.sprite").is_file()):
        raise FileExistsError(f"Choose a new output directory: {output}")
    if output==source or output.is_relative_to(source):
        raise ValueError("Output must be outside the game asset folder")
    output.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".puff-parts-",dir=output.parent))
    try:
        rendered=stage/"rendered"
        build(source,rendered,collection=collection)
        prune_rendered_assets(rendered)
        manifest=export_parts(collection,rendered)
        # Full pixel roundtrip from individually saved PNGs.
        loaded=RigCollection.load(manifest)
        doc=SpriteDocument(rendered/"puff.sprite")
        for name in collection.actions:
            r,c=loaded.resolve(name)
            a=doc.resolve(name)
            if c.frames!=len(a.frames) or r.hitbox!=a.hitbox:
                raise ValueError(f"Changed animation geometry: {name}")
            for i,f in enumerate(a.frames):
                before=collection.render(name,i)
                after=loaded.render(name,i)
                if before.tobytes()!=after.tobytes() or after.tobytes()!=doc.load_frame(f).tobytes():
                    raise ValueError(f"PNG roundtrip differs: {name} frame {i+1}")
        # One editable source of truth: the external PNG manifest.
        shutil.rmtree(rendered/"rigs")
        backup=stage/"previous"
        if output.exists():
            if not replace:raise FileExistsError(output)
            output.rename(backup)
        try:
            rendered.rename(output)
        except OSError:
            if backup.exists():backup.rename(output)
            raise
    finally:
        # If rollback itself failed, leave the prior package recoverable.
        if (stage/"previous").exists() and not output.exists():
            print(f"Previous package preserved at {stage / 'previous'}")
        else:
            shutil.rmtree(stage)
    print(f"Current package: {output}")
    print(f"{len(list((output/'parts').rglob('*.png')))} individual anatomical PNGs; "
          f"{len(list((output/'frames').rglob('*.png')))} preserved frame PNGs.")
    return output


def cleanup_reviews(studio, current):
    """Remove only recognized generated review folders, never masters or game data."""
    studio=Path(studio).resolve();current=Path(current).resolve()
    if current.parent!=studio or current.name!="puff-current":
        raise ValueError("Cleanup requires the canonical Sprite Studio puff-current folder")
    if not (current/"puff-parts.rig.json").is_file() or not (current/"puff.sprite").is_file():
        raise ValueError("Current package is missing")
    removed=[]
    for path in studio.iterdir():
        if not re.fullmatch(r"puff-review(?:-[a-zA-Z0-9_-]+)?",path.name):
            continue
        # Do not follow symlinks/junctions, or delete unrelated projects.
        if (path.is_symlink() or path.resolve()!=path or not path.is_dir()
                or not (path/"puff.sprite").is_file()
                or not (path/"rigs").is_dir()):
            print(f"Skipped unrecognized review: {path}")
            continue
        shutil.rmtree(path)
        removed.append(path.name)
    print("Removed old reviews:",", ".join(sorted(removed)) or "none")
    return removed


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--collection",type=Path,required=True,help="Latest saved Rig 2D collection or PNG manifest")
    p.add_argument("--source",type=Path,default=SOURCE)
    p.add_argument("--output",type=Path,default=HERE/"puff-current")
    p.add_argument("--replace-current",action="store_true",help="Rebuild the existing canonical package from the edited PNGs or Rig JSON")
    p.add_argument("--repair-neck-join",action="store_true",help="Close the Big Puff head/torso seam without editing PNGs or other body parts")
    p.add_argument("--clean-old",action="store_true",help="After successful consolidation, delete generated puff-review* folders in Sprite Studio")
    args=p.parse_args()
    try:
        collection=RigCollection.load(args.collection)
        if args.clean_old and args.output.resolve()!=HERE/"puff-current":
            raise ValueError("--clean-old requires the default puff-current output")
        if args.replace_current and args.output.resolve()!=HERE/"puff-current":
            raise ValueError("--replace-current requires the default puff-current output")
        if args.repair_neck_join:
            print(f"Big neck alignment: {repair_big_neck_join(collection)} rest/clip offsets corrected.")
        output=consolidate(args.source,args.output,collection,args.replace_current)
        if args.clean_old:cleanup_reviews(HERE,output)
    except (OSError,ValueError) as exc:p.error(str(exc))


if __name__=="__main__":main()
