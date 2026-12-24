"""SuperTux .sprite document model. Only explicitly edited fields are rewritten."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from pathlib import Path
import json
import math
import os
import re
import tempfile
import uuid

from PIL import Image, ImageOps


class SpriteError(ValueError):
    pass


class ClippingError(SpriteError):
    pass


@dataclass(frozen=True)
class Node:
    start: int
    end: int
    value: str | None = None
    children: tuple[Node, ...] = ()

    @property
    def key(self):
        return self.children[0].value if self.children else None

    @property
    def atoms(self):
        return [n.value for n in self.children[1:]]


def parse(text: str) -> Node:
    """Parse the subset of S-expressions used by .sprite files, retaining spans."""
    stack: list[tuple[int, list[Node]]] = []
    roots: list[Node] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch == ';':
            end = text.find('\n', i)
            i = len(text) if end < 0 else end + 1
            continue
        if text.startswith('#|', i):
            depth = 1
            i += 2
            while i < len(text) and depth:
                if text.startswith('#|', i):
                    depth += 1; i += 2
                elif text.startswith('|#', i):
                    depth -= 1; i += 2
                else:
                    i += 1
            if depth:
                raise SpriteError('Comentário de bloco não fechado.')
            continue
        if ch == '(':
            stack.append((i, [])); i += 1; continue
        if ch == ')':
            if not stack:
                raise SpriteError(f'Parêntese inesperado na posição {i}.')
            start, children = stack.pop()
            node = Node(start, i + 1, children=tuple(children))
            i += 1
        else:
            start = i
            if ch == '"':
                i += 1
                while i < len(text):
                    if text[i] == '\\':
                        i += 2
                    elif text[i] == '"':
                        i += 1; break
                    else:
                        i += 1
                else:
                    raise SpriteError('Texto entre aspas não fechado.')
                try:
                    value = json.loads(text[start:i])
                except (ValueError, json.JSONDecodeError) as exc:
                    raise SpriteError(f'String inválida na posição {start}.') from exc
            else:
                while i < len(text) and not text[i].isspace() and text[i] not in '();':
                    i += 1
                value = text[start:i]
            node = Node(start, i, value=value)
        (stack[-1][1] if stack else roots).append(node)
    if stack or len(roots) != 1 or roots[0].key != 'supertux-sprite':
        raise SpriteError('Documento inválido: esperava (supertux-sprite ...).')
    return roots[0]


def quoted(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def number(value) -> str:
    value = float(value)
    if not math.isfinite(value):
        raise SpriteError('Valor numérico inválido.')
    return f'{value:g}'


@dataclass(frozen=True)
class Frame:
    path: str
    region: tuple[int, int, int, int] | None = None
    flip_x: bool = False
    flip_y: bool = False


@dataclass(frozen=True)
class Action:
    name: str
    node: Node
    fields: dict[str, Node]

    @property
    def source_type(self):
        return next((k for k in ('mirror-action', 'flip-action', 'clone-action',
                                 'regions', 'images', 'surfaces') if k in self.fields), None)

    @property
    def dependency(self):
        return self.fields[self.source_type].atoms[0] if self.source_type in (
            'mirror-action', 'flip-action', 'clone-action') else None

    @property
    def editable(self):
        return self.source_type in ('images', 'regions')


@dataclass(frozen=True)
class Animation:
    name: str
    frames: tuple[Frame, ...]
    fps: float
    loops: int
    loop_frame: int
    hitbox: tuple[float, float, float, float]
    source: str | None
    kind: str | None
    custom_loops: bool = False


class SpriteDocument:
    def __init__(self, path: Path):
        self.path = Path(path).resolve()
        self._original = self.path.read_bytes()
        self.bom = self._original.startswith(b'\xef\xbb\xbf')
        self.text = self._original.decode('utf-8-sig')
        self.saved_text = self.text
        self.newline = '\r\n' if '\r\n' in self.text else '\n'
        self.undo_stack: list[str] = []
        self.redo_stack: list[str] = []
        # Imports are staged in memory. Original PNGs are never overwritten.
        self.pending: dict[str, bytes] = {}
        self._image_cache: dict[str, tuple[int, int, Image.Image]] = {}
        self.actions = self._parse_actions(self.text)

    @staticmethod
    def _parse_actions(text):
        root = parse(text)
        result = {}
        for node in root.children[1:]:
            if node.key != 'action':
                continue
            fields = {}
            for field in node.children[1:]:
                if field.key is None:
                    continue
                if field.key in fields and field.key in ('name', 'images', 'regions', 'surfaces', 'fps', 'hitbox', 'loops', 'loop-frame', 'mirror-action', 'flip-action', 'clone-action'):
                    raise SpriteError(f'Campo duplicado: {field.key}.')
                fields[field.key] = field
            if 'name' not in fields or len(fields['name'].atoms) != 1:
                raise SpriteError('Ação sem nome válido.')
            name = fields['name'].atoms[0]
            if name in result:
                raise SpriteError(f'Ação duplicada: {name}.')
            result[name] = Action(name, node, fields)
        if not result:
            raise SpriteError('Nenhuma ação encontrada.')
        return result

    @property
    def dirty(self):
        return self.text != self.saved_text

    def _assign(self, text, record=True):
        if text == self.text:
            return False
        actions = self._parse_actions(text)
        if record:
            self.undo_stack.append(self.text)
            self.redo_stack.clear()
        self.text, self.actions = text, actions
        return True

    def undo(self):
        if not self.undo_stack:
            return False
        self.redo_stack.append(self.text)
        return self._assign(self.undo_stack.pop(), record=False)

    def redo(self):
        if not self.redo_stack:
            return False
        self.undo_stack.append(self.text)
        return self._assign(self.redo_stack.pop(), record=False)

    def _field_edit(self, name, replacements):
        action = self.actions[name]
        if not action.editable:
            raise SpriteError('Ação herdada ou formato não editável. Edite a ação de origem.')
        patches = []
        additions = []
        for key, new in replacements.items():
            old = action.fields.get(key)
            if old:
                patches.append((old.start, old.end, new or ''))
            elif new is not None:
                additions.append(new)
        if additions:
            # Insert before the closing parenthesis, without modifying other fields.
            indent = '    '
            insertion = ''.join(self.newline + indent + value for value in additions)
            patches.append((action.node.end - 1, action.node.end - 1, insertion))
        text = self.text
        for start, end, value in sorted(patches, reverse=True):
            text = text[:start] + value + text[end:]
        return self._assign(text)

    def direct_frames(self, name):
        action = self.actions[name]
        field = action.fields.get(action.source_type)
        if action.source_type == 'images':
            return tuple(Frame(path) for path in field.atoms)
        if action.source_type == 'regions':
            frames = []
            for node in field.children[1:]:
                if node.key != 'region' or len(node.atoms) != 5:
                    raise SpriteError(f'Região inválida em {name}.')
                path, *dimensions = node.atoms
                frames.append(Frame(path, tuple(map(int, dimensions))))
            return tuple(frames)
        raise SpriteError('Ação não possui quadros editáveis diretamente.')

    def _asset(self, path):
        if path in self.pending:
            with Image.open(BytesIO(self.pending[path])) as img:
                return img.convert('RGBA')
        local = self.path.parent / path
        stat = local.stat()
        cached = self._image_cache.get(path)
        if cached and cached[:2] == (stat.st_mtime_ns, stat.st_size):
            return cached[2]
        with Image.open(local) as img:
            result = img.convert('RGBA')
        self._image_cache[path] = (stat.st_mtime_ns, stat.st_size, result)
        return result

    def asset_size(self, path):
        return self._asset(path).size

    def load_frame(self, frame: Frame):
        image = self._asset(frame.path)
        if frame.region:
            x, y, w, h = frame.region
            if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > image.width or y + h > image.height:
                raise SpriteError(f'Região fora do PNG: {frame.path} {frame.region}.')
            image = image.crop((x, y, x + w, y + h))
        else:
            image = image.copy()
        if frame.flip_x:
            image = ImageOps.mirror(image)
        if frame.flip_y:
            image = ImageOps.flip(image)
        return image

    def resolve(self, name, visited=()):
        if name in visited:
            raise SpriteError('Referência circular: ' + ' → '.join((*visited, name)))
        if name not in self.actions:
            raise SpriteError(f'Ação inexistente: {name}.')
        a = self.actions[name]
        f = a.fields
        def value(key, default, convert):
            return convert(f[key].atoms[0]) if key in f else default
        fps = value('fps', 10.0, float)
        loops = value('loops', -1, int)
        custom_loops = 'loops' in f
        loop_frame = value('loop-frame', 1, int)
        hitbox = tuple(map(float, f['hitbox'].atoms)) if 'hitbox' in f else ()
        if a.dependency:
            source = self.resolve(a.dependency, (*visited, name))
            if a.source_type == 'clone-action':
                return Animation(name, source.frames, source.fps, source.loops,
                                 source.loop_frame, source.hitbox, a.dependency,
                                 a.source_type, source.custom_loops)
            frames = tuple(Frame(fr.path, fr.region,
                                 fr.flip_x ^ (a.source_type == 'mirror-action'),
                                 fr.flip_y ^ (a.source_type == 'flip-action')) for fr in source.frames)
            if fps == 0:
                fps = source.fps
            if not custom_loops and source.custom_loops:
                loops, custom_loops = source.loops, True
            if len(hitbox) < 4 or (hitbox[2] < 1 and hitbox[3] < 1):
                hitbox = source.hitbox
        elif a.editable:
            frames = self.direct_frames(name)
        else:
            raise SpriteError('Formato surfaces ou fonte desconhecida: preservado, mas sem prévia nesta versão.')
        if not frames:
            raise SpriteError(f'Ação sem quadros: {name}.')
        if len(hitbox) != 4 or hitbox[2] < 1 or hitbox[3] < 1:
            x, y = (hitbox[:2] if len(hitbox) >= 2 else (0., 0.))
            sizes = [self.load_frame(fr).size for fr in frames]
            w = hitbox[2] if len(hitbox) == 4 and hitbox[2] >= 1 else max(i[0] for i in sizes) - x
            h = hitbox[3] if len(hitbox) == 4 and hitbox[3] >= 1 else max(i[1] for i in sizes) - y
            hitbox = (x, y, w, h)
        return Animation(name, frames, fps, loops, max(1, min(loop_frame, len(frames))),
                         hitbox, a.dependency, a.source_type, custom_loops)

    def set_properties(self, name, fps, loops, loop_frame, hitbox):
        fps, loop_frame = float(fps), int(loop_frame)
        loops = None if loops is None else int(loops)
        if not math.isfinite(fps) or fps <= 0 or fps > 240:
            raise SpriteError('FPS deve estar entre 0 e 240, sem incluir zero.')
        if loops is not None and (loops == 0 or loops < -1):
            raise SpriteError('Repetições: -1 (infinito) ou inteiro positivo.')
        if not 1 <= loop_frame <= len(self.direct_frames(name)):
            raise SpriteError('Quadro de retorno deve estar dentro da animação (base 1).')
        hitbox = tuple(map(float, hitbox))
        if len(hitbox) != 4 or not all(math.isfinite(x) for x in hitbox) or min(hitbox[2:]) <= 0:
            raise SpriteError('Hitbox deve ter largura e altura positivas.')
        return self._field_edit(name, {
            'fps': f'(fps {number(fps)})', 'loops': None if loops is None else f'(loops {loops})',
            'loop-frame': f'(loop-frame {loop_frame})',
            'hitbox': '(hitbox ' + ' '.join(number(v) for v in hitbox) + ')',
        })

    def set_hitbox(self, name, hitbox):
        """Change only hitbox/anchor, preserving timing and unknown fields."""
        box = tuple(map(float, hitbox))
        if len(box) != 4 or not all(math.isfinite(x) for x in box) or min(box[2:]) <= 0:
            raise SpriteError('Hitbox deve ter largura e altura positivas.')
        return self._field_edit(name, {'hitbox': '(hitbox ' + ' '.join(number(v) for v in box) + ')' })

    def set_frames(self, name, frames):
        frames = tuple(frames)
        if not frames:
            raise SpriteError('Uma ação precisa ter pelo menos um quadro.')
        if any(f.flip_x or f.flip_y for f in frames):
            raise SpriteError('Quadros espelhados devem ser editados na origem.')
        action = self.actions[name]
        if not action.editable:
            raise SpriteError('Edite a ação de origem.')
        if any(f.region for f in frames):
            rows = []
            for fr in frames:
                if fr.region:
                    self.load_frame(fr)  # validate crop before saving it
                    x, y, w, h = fr.region
                else:
                    w, h = self.asset_size(fr.path); x = y = 0
                rows.append(f'(region {quoted(fr.path)} {x} {y} {w} {h})')
            content = '(regions' + self.newline + '      ' + (self.newline + '      ').join(rows) + self.newline + '    )'
        else:
            content = '(images ' + (self.newline + '            ').join(quoted(fr.path) for fr in frames) + ')'
        replacements = {action.source_type: content}
        old_loop = action.fields.get('loop-frame')
        if old_loop and int(old_loop.atoms[0]) > len(frames):
            replacements['loop-frame'] = f'(loop-frame {len(frames)})'
        return self._field_edit(name, replacements)

    def move_frame(self, name, old, new):
        frames = list(self.direct_frames(name))
        if not 0 <= old < len(frames) or not 0 <= new < len(frames):
            raise SpriteError('Posição de quadro inválida.')
        frames.insert(new, frames.pop(old))
        return self.set_frames(name, frames)

    def _stage_image(self, img, stem):
        stem = re.sub(r'[^A-Za-z0-9_-]+', '-', stem).strip('-')[:50] or 'frame'
        path = f'editor-imports/{stem}-{uuid.uuid4().hex[:12]}.png'
        stream = BytesIO()
        img.convert('RGBA').save(stream, format='PNG')
        self.pending[path] = stream.getvalue()
        return Frame(path)

    def import_png(self, path):
        with Image.open(path) as img:
            return self._stage_image(img, Path(path).stem)

    def offset_frame(self, frame, dx, dy, allow_clip=False):
        image = self.load_frame(frame)
        dx, dy = int(dx), int(dy)
        bounds = image.getchannel('A').getbbox()
        if bounds and (bounds[0] + dx < 0 or bounds[1] + dy < 0 or bounds[2] + dx > image.width or bounds[3] + dy > image.height) and not allow_clip:
            raise ClippingError('O deslocamento cortará pixels opacos. Deseja continuar?')
        canvas = Image.new('RGBA', image.size)
        canvas.paste(image, (dx, dy))
        return self._stage_image(canvas, Path(frame.path).stem + '-offset')

    def save(self, destination=None):
        target = Path(destination).resolve() if destination else self.path
        if target.parent != self.path.parent:
            raise SpriteError('Salve uma cópia na mesma pasta para preservar os caminhos relativos.')
        if target.suffix.lower() != '.sprite':
            raise SpriteError('O arquivo precisa da extensão .sprite.')
        if target == self.path:
            if target.read_bytes() != self._original:
                raise SpriteError('O arquivo foi alterado externamente; reabra antes de sobrescrever.')
        elif target.exists():
            raise SpriteError('A cópia já existe. Escolha outro nome.')
        referenced = {fr.path for a in self.actions.values() if a.editable for fr in self.direct_frames(a.name)}
        for path in referenced & self.pending.keys():
            local = target.parent / path
            if local.exists():
                if local.read_bytes() != self.pending[path]:
                    raise SpriteError(f'Conflito ao salvar imagem: {path}.')
            else:
                local.parent.mkdir(parents=True, exist_ok=True)
                with local.open('xb') as stream:
                    stream.write(self.pending[path])
        data = self.text.encode('utf-8-sig' if self.bom else 'utf-8')
        backup = None
        if target.exists() and data != self._original:
            backup = target.with_name(target.name + '.bak-' + datetime.now().strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6])
            backup.write_bytes(self._original)
        if not target.exists() or data != self._original:
            fd, tmp = tempfile.mkstemp(prefix='.' + target.name + '.', dir=target.parent)
            try:
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(data)
                    stream.flush(); os.fsync(stream.fileno())
                os.replace(tmp, target)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
        self.path, self._original, self.saved_text = target, data, self.text
        return backup
