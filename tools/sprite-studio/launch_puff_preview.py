"""Launch the existing SuperTuxON build using a separate Puff test profile.

SuperTux mounts --userdir at the front of its PhysFS search path. The
test profile overlays only the selected Puff .sprite and its referenced
local images; levels, other assets, and the normal user profile remain
in their original locations.
"""
from pathlib import Path
import argparse
import shutil
import re
import subprocess
import tempfile

from sprite_model import SpriteDocument

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PUFF_REL=Path("images/creatures/puff")
MARKER=".supertuxon-puff-test-profile"


def safe_asset(base, name):
    # Validate POSIX game paths before reading any referenced file.
    relative=Path(name)
    if not name or relative.is_absolute() or ".." in relative.parts or "\\" in name or ":" in name:
        raise ValueError(f"Unsafe sprite asset path: {name}")
    path=(base/relative).resolve()
    if not path.is_relative_to(base.resolve()) or not path.is_file():
        raise ValueError(f"Missing or external sprite image: {name}")
    return path


def validate_review(sprite,original):
    review=SpriteDocument(sprite)
    original=SpriteDocument(original)
    if set(review.actions)!=set(original.actions):
        missing=set(original.actions)-set(review.actions)
        extra=set(review.actions)-set(original.actions)
        raise ValueError(f"Action contract mismatch: missing={sorted(missing)}, extra={sorted(extra)}")
    assets=set()
    for name,a in review.actions.items():
        if a.editable:
            for f in review.direct_frames(name):
                safe_asset(review.path.parent,f.path)
                assets.add(f.path)
    for name in review.actions:
        animation=review.resolve(name)
        old=original.resolve(name)
        if animation.hitbox!=old.hitbox:
            raise ValueError(f"Hitbox differs from original game: {name}")
        if animation.fps<=0 or animation.loops==0 or animation.loops< -1:
            raise ValueError(f"Invalid timing: {name}")
        dimensions=original.load_frame(old.frames[0]).size
        for frame in animation.frames:
            im=review.load_frame(frame)
            if im.size!=dimensions or not im.getchannel("A").getbbox():
                raise ValueError(f"Invalid frame size/empty frame: {name}")
    return review,assets


def prepare_overlay(sprite, data, profile):
    sprite=Path(sprite).resolve();data=Path(data).resolve();profile=Path(profile).resolve()
    original=data/PUFF_REL/"puff.sprite"
    if profile==data or profile.is_relative_to(data) or data.is_relative_to(profile):
        raise ValueError("Test profile must be outside the original data folder")
    if profile==sprite.parent or sprite.is_relative_to(profile):
        raise ValueError("Test profile must be separate from the review source")
    review,assets=validate_review(sprite,original)
    if profile.exists():
        if not (profile/MARKER).is_file():
            raise ValueError(f"Refusing to use an existing non-test profile: {profile}")
    else:
        profile.mkdir(parents=True)
        (profile/MARKER).write_text("SupertuxON Puff preview profile\n",encoding="utf-8")
    target=profile/PUFF_REL
    # Do not follow a manually created junction/symlink into the live game.
    if not target.resolve().is_relative_to(profile):
        raise ValueError("Test overlay points outside the test profile")
    target.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".puff-preview-",dir=target.parent))
    backup=None
    try:
        shutil.copy2(sprite,stage/"puff.sprite")
        for name in assets:
            destination=stage/name
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(safe_asset(sprite.parent,name),destination)
        # Validate the staged directory independently before activation.
        validate_review(stage/"puff.sprite",original)
        if target.exists():
            # Keep a previous version outside the mounted profile.
            backup=Path(tempfile.mkdtemp(prefix="puff-preview-backup-",dir=profile.parent))
            target.rename(backup/"puff")
        try:
            stage.rename(target)
        except OSError:
            if backup is not None:
                (backup/"puff").rename(target)
                backup.rmdir()
            raise
        if backup:print(f"Previous test sprites: {backup}")
    finally:
        if stage.exists():shutil.rmtree(stage)
    print(f"Prepared {len(review.actions)} actions and {len(assets)} image files in {target}")
    return target


def prune_preview_backups(parent):
    """Remove only backups made by the test overlay launcher."""
    parent=Path(parent).resolve()
    for path in parent.iterdir():
        if (not re.fullmatch(r"puff-preview-backup-[a-zA-Z0-9_-]+",path.name)
                or path.is_symlink() or path.resolve()!=path or not path.is_dir()):
            continue
        if {p.name for p in path.iterdir()}!={"puff"}:continue
        puff=path/"puff"
        if puff.is_symlink() or puff.resolve()!=puff or not (puff/"puff.sprite").is_file():
            continue
        shutil.rmtree(path)
        print(f"Removed old preview backup: {path}")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sprite",type=Path,required=True,help="Exact review .sprite opened in the editor")
    p.add_argument("--exe",type=Path,default=ROOT/"build/Debug/supertux2.exe")
    p.add_argument("--data",type=Path,default=ROOT/"data")
    p.add_argument("--profile",type=Path,default=ROOT/"build/puff-test-user")
    p.add_argument("--prune-backups",action="store_true",help="After validation, remove old generated test overlay backups")
    p.add_argument("--prepare-only",action="store_true",help="Prepare the overlay without launching the game")
    args=p.parse_args()
    try:
        exe=args.exe.resolve()
        if not args.prepare_only and not exe.is_file():
            raise ValueError(f"Executable not found: {exe}; use --exe to specify it")
        prepare_overlay(args.sprite,args.data,args.profile)
        if args.prune_backups:prune_preview_backups(args.profile.resolve().parent)
        if not args.prepare_only:
            print(f"Launching with isolated test profile: {args.profile.resolve()}",flush=True)
            result=subprocess.run([str(exe),"--userdir",str(args.profile.resolve())],cwd=exe.parent)
            if result.returncode!=0:raise SystemExit(result.returncode)
    except (OSError,ValueError) as exc:p.error(str(exc))

if __name__=="__main__":main()
