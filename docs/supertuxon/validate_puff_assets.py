#!/usr/bin/env python3
"""Static asset-contract check for the Puff playable prototype (stdlib only)."""
from pathlib import Path
import argparse
import json
import re
import struct
import sys


def parse_sexp(text):
    tokens = iter(re.findall(r';[^\n]*|"(?:\\.|[^"\\])*"|[()]|[^\s();]+', text))
    stack = []
    roots = []
    for token in tokens:
        if token.startswith(';'):
            continue
        if token == '(':
            node = []
            (stack[-1] if stack else roots).append(node)
            stack.append(node)
        elif token == ')':
            if not stack:
                raise ValueError("Unexpected closing parenthesis")
            stack.pop()
        else:
            if not stack:
                raise ValueError("Unexpected atom outside list")
            stack[-1].append(json.loads(token) if token.startswith('"') else token)
    if stack or len(roots) != 1:
        raise ValueError("Unbalanced or invalid sprite document")
    return roots[0]


def action_nodes(path):
    root = parse_sexp(path.read_text(encoding="utf-8"))
    if not root or root[0] != "supertux-sprite":
        raise ValueError(f"{path}: invalid root")
    result = {}
    for action in root[1:]:
        if not isinstance(action, list) or not action or action[0] != "action":
            raise ValueError(f"{path}: unexpected action")
        props = {}
        for field in action[1:]:
            if not isinstance(field, list) or not field:
                raise ValueError(f"{path}: invalid action property")
            if field[0] in props:
                raise ValueError(f"{path}: duplicate field {field[0]}")
            props[field[0]] = field[1:]
        name, = props.pop("name")
        if name in result:
            raise ValueError(f"{path}: duplicate action {name}")
        result[name] = props
    return result


def png_size(path):
    with path.open("rb") as stream:
        header = stream.read(29)
    if len(header) != 29 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError(f"{path}: not a PNG")
    width, height, depth, color = struct.unpack(">IIBB", header[16:26])
    if not width or not height or color != 6 or depth != 8:
        raise ValueError(f"{path}: expected non-empty 8-bit RGBA PNG")
    return width, height


def validate(root):
    images = root / "data/images/creatures"
    reference = action_nodes(images / "tux/tux.sprite")
    puff = images / "puff"
    actions = action_nodes(puff / "puff.sprite")
    missing, extra = set(reference) - set(actions), set(actions) - set(reference)
    if missing or extra:
        raise ValueError(f"Action contract mismatch: missing={sorted(missing)}, extra={sorted(extra)}")
    resolved = {}
    pngs = {}
    used_regions = set()
    types = {"direct": 0, "mirror": 0, "clone": 0}

    def asset(name):
        path = (puff / name).resolve()
        if not path.is_relative_to(puff.resolve()):
            raise ValueError(f"Asset outside Puff folder: {name}")
        if path not in pngs:
            pngs[path] = png_size(path)
        return pngs[path]

    for name, fields in actions.items():
        sources = [s for s in ("images", "regions", "mirror-action", "clone-action") if s in fields]
        if len(sources) != 1:
            raise ValueError(f"{name}: expected exactly one frame source")
        source, = sources
        if source in ("mirror-action", "clone-action"):
            dependency, = fields[source]
            if dependency not in resolved:
                raise ValueError(f"{name}: dependency {dependency} is missing or not yet defined")
            dims, count, fps, loops = resolved[dependency]
            if source == "mirror-action":
                mirror_fps, = fields["fps"]
                if float(mirror_fps) != fps:
                    raise ValueError(f"{name}: mirror FPS differs from right-facing counterpart")
                if int(fields.get("loops", [loops])[0]) != loops:
                    raise ValueError(f"{name}: mirror loops differ")
                types["mirror"] += 1
            else:
                types["clone"] += 1
        else:
            frames = fields[source]
            if re.fullmatch(r"(small|big)-(walk|climb)-right", name):
                expected = 10 if name.startswith("small-walk-") else 8 if "-walk-" in name else 4
                unique_frames = {tuple(f) if isinstance(f, list) else f for f in frames}
                if len(frames) != expected or len(unique_frames) != expected:
                    raise ValueError(f"{name}: expected {expected} distinct cycle frames")
            if name == "small-run-right" and (len(frames) != 6 or len(set(frames)) != 6):
                raise ValueError(f"{name}: expected 6 distinct cycle frames")
            sizes = []
            for f in frames:
                if source == "images":
                    width, height = asset(f)
                    used_regions.add((f, 0, 0, width, height))
                else:
                    if not isinstance(f, list) or len(f) != 6 or f[0] != "region":
                        raise ValueError(f"{name}: malformed region: {f}")
                    _, file, x, y, width, height = f
                    x, y, width, height = map(int, (x, y, width, height))
                    aw, ah = asset(file)
                    if min(x, y) < 0 or min(width, height) < 1 or x + width > aw or y + height > ah:
                        raise ValueError(f"{name}: region outside atlas {file}: {f}")
                    used_regions.add((file, x, y, width, height))
                sizes.append((width, height))
            if not sizes or len(set(sizes)) != 1:
                raise ValueError(f"{name}: missing frames or inconsistent canvas sizes")
            dims, count = sizes[0], len(sizes)
            fps = float(fields["fps"][0])
            loops = int(fields.get("loops", [-1])[0])
            if fps <= 0 or loops == 0 or loops < -1:
                raise ValueError(f"{name}: invalid animation timing")
            types["direct"] += 1

        if source != "clone-action":
            x, y, w, h = map(int, fields["hitbox"])
            if min(x, y) < 0 or min(w, h) < 1 or x + w > dims[0] or y + h > dims[1]:
                raise ValueError(f"{name}: hitbox outside sprite canvas")
        if not 1 <= int(fields.get("loop-frame", [1])[0]) <= count:
            raise ValueError(f"{name}: invalid loop-frame")
        if name.startswith(("grow-", "swimgrow-", "climbgrow-", "slidegrow-")):
            if loops != 1 or count < 3:
                raise ValueError(f"{name}: growth must be finite and use multiple frames")
        if re.fullmatch(r"(small|big|fire|ice|air|earth)-(walk|climb)-(left|right)", name):
            expected = 10 if name.startswith("small-walk-") else 8 if "-walk-" in name else 4
            if count != expected or loops != -1:
                raise ValueError(f"{name}: cycle must contain {expected} frames and loop indefinitely")
        if name in ("small-run-right", "small-run-left"):
            if count != 6 or loops != -1:
                raise ValueError(f"{name}: cycle must contain 6 frames and loop indefinitely")
        resolved[name] = dims, count, fps, loops
    print(f"PASS — {len(actions)}/{len(reference)} actions; "
          f"{types['direct']} direct, {types['mirror']} mirrored, {types['clone']} cloned; "
          f"{len(pngs)} PNGs, {len(used_regions)} distinct referenced frame regions.")
    print("Static contract only; renderer, animation quality and gameplay require in-game tests.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = cli.parse_args()
    try:
        validate(args.root.resolve())
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)
