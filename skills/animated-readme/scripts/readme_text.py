# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""The README side of `readme.py build`: find the README, give every scene picture its alt text."""
import os
import re
from pathlib import Path

FENCE = re.compile(r'(?ms)^[ ]{0,3}(`{3,}|~{3,}).*?(?:^[ ]{0,3}\1[`~]*[ \t]*$|\Z)')
PICTURE = re.compile(r'!\[((?:[^\[\]\\]|\\.)*)\]\((<[^>\n]*>|[^()\s]+)((?:\s+"[^"\n]*")?)\)')
IMG = re.compile(r'<img\b[^>]*>', re.I | re.S)
ALT = re.compile(r'(?<![\w-])alt\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', re.I)
SRC = re.compile(r'(?<![\w-])src\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', re.I)


def find(base, name='README.md'):
    """The README next to the scene file, or in a folder above it inside the same repository."""
    base = Path(base).resolve()
    for folder in [base, *base.parents][:5]:
        hit = next((p for p in sorted(folder.glob('*.md')) if p.name.lower() == name.lower()), None)
        if hit:
            return hit
        if (folder / '.git').exists():
            break
    return None


def one_line(alt):
    return ' '.join(alt.split())


def in_markdown(alt):
    return one_line(alt).replace('[', '(').replace(']', ')')


def in_html(alt):
    return one_line(alt).replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;')


def fill(text, folder, scenes, before=None):
    """(new text, pictures written, names of the scenes that no picture shows).

    scenes: {name: {'files': [absolute paths], 'alt': text, 'block': markdown or None}}. An alt text is
    written when it is empty, a TODO, or the one a former build wrote (`before`, {name: alt}). Words
    somebody typed by hand stay. `block` replaces the whole picture, for a scene with a dark version.
    """
    before = before or {}
    where = {os.path.normcase(str(Path(f).resolve())): name for name, s in scenes.items() for f in s['files']}
    seen, wrote = set(), []

    def scene_at(target):
        target = target.strip('<>').split('#')[0].split('?')[0]
        if not target or re.match(r'([a-z][\w+.-]+:|//|/)', target, re.I):
            return None
        return where.get(os.path.normcase(str((Path(folder) / target).resolve())))

    def ours(alt, name):
        old = before.get(name, '')
        return (not alt.strip() or re.match(r'\s*TODO\b', alt)
                or one_line(alt) in (one_line(old), in_markdown(old), in_html(old)))

    def picture(m):
        name = scene_at(m.group(2))
        if not name:
            return m.group(0)
        seen.add(name)
        s = scenes[name]
        if not ours(m.group(1), name):
            return m.group(0)
        if s.get('block'):
            wrote.append(name)
            return s['block']
        new = '![%s](%s%s)' % (in_markdown(s['alt']), m.group(2), m.group(3))
        if new != m.group(0):
            wrote.append(name)
        return new

    def img(m):
        tag = m.group(0)
        src = SRC.search(tag)
        name = scene_at((src.group(1) or src.group(2) or '') if src else '')
        if not name:
            return tag
        seen.add(name)
        alt, want = ALT.search(tag), 'alt="%s"' % in_html(scenes[name]['alt'])
        if alt and not ours(alt.group(1) or alt.group(2) or '', name):
            return tag
        new = tag[:alt.start()] + want + tag[alt.end():] if alt else tag[:4] + ' ' + want + tag[4:]
        if new != tag:
            wrote.append(name)
        return new

    def prose(part):
        return IMG.sub(img, PICTURE.sub(picture, part))

    out, at = [], 0
    for m in FENCE.finditer(text):                 # a picture inside a code block is an example
        out += [prose(text[at:m.start()]), m.group(0)]
        at = m.end()
    out.append(prose(text[at:]))
    return ''.join(out), wrote, [n for n in scenes if n not in seen]
