# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""`readme.py lint [README.md]`: offline checks, one line per problem with its line number and fix."""
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote

from facts import ME

SCREEN = 30             # rows that fit on one screen (a source line over 100 characters counts as more)
BUDGET_MB = 4.0         # same as the render budget
CAP = 20
GUIDE = Path(__file__).resolve().parent.parent / 'references' / 'writing-guide.md'
LAZY = {'demo', 'screenshot', 'screen shot', 'image', 'img', 'gif', 'picture', 'photo', 'animation', 'logo',
        'banner', 'hero', 'preview', 'video', 'alt text', 'untitled'}
INSTALL = re.compile(
    r'\b(pip3? install|pipx? install|pipx run|uv (tool|pip) install|uvx |npm (install|i)\b|npm create|npx |'
    r'(pnpm|yarn|bun) (add|install|dlx|create)|cargo (install|add|binstall)|go (install|get)\b|brew install|'
    r'apt(-get)? install|winget install|scoop install|choco install|gem install|composer require|'
    r'dotnet (add|tool install)|docker (run|pull|build|compose)|git clone|plugin (install|marketplace add)|'
    r'curl [^\n]*\|\s*(sh|bash)|make install)')
MD_LINK = re.compile(r'(!?)\[((?:[^\[\]]|\[[^\]]*\])*)\]\(\s*(<[^>]*>|[^()\s]*(?:\([^()\s]*\)[^()\s]*)*)(?:\s+["\'][^)]*)?\)')
TAG = re.compile(r'<(img|a|source|video)\b([^>]*)>', re.I | re.S)


def attr(body, name):
    m = re.search(r'(?<![\w-])%s\s*=\s*("([^"]*)"|\'([^\']*)\'|([^\s>]+))' % name, body, re.I)
    return None if not m else next(g for g in m.groups()[1:] if g is not None)


def hype_words(guide=GUIDE):
    """[(label, regex)] from the "Words to cut" list of the writing guide."""
    try:
        text = guide.read_text(encoding='utf-8')
    except OSError:
        return []
    part = re.search(r'^## Words to cut\s*\n(.*?)(?=^## |\Z)', text, re.M | re.S)
    if not part:
        return []
    body = ' '.join(part.group(1).split()).rstrip('.')
    body = re.sub(r',? and every em-dash.*$', '', body)
    out = []
    for item in re.findall(r'"[^"]+"|[^,"]+', body):
        item = item.strip()
        if not item:
            continue
        if item.startswith('"'):
            phrase = item.strip('"')
            pat = re.escape(phrase).replace(r'X\ or\ Y', r'[^.\n]{1,60}? or ')
        elif item.endswith('(as a verb)'):
            phrase = item.split('(')[0].strip()
            pat = phrase + r'(?:es|ed|ing)?\s+(?:the|your|our|their|its)\b'
        else:
            phrase = item
            stem = phrase[:-1] if phrase.endswith('e') else phrase
            pat = r'(?:%s|%s(?:s|d|ed|ing|ly))' % (re.escape(phrase), re.escape(stem))
        out.append((phrase, re.compile(r'(?<![\w-])%s(?![\w-])' % pat.replace("'", "['\u2019]"), re.I)))
    return out


def slug(title):
    """GitHub's anchor for a heading."""
    title = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', title)
    title = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', title)
    title = re.sub(r'<[^>]+>', '', title).strip().lower()
    return re.sub(r'[^\w\- ]', '', title).replace(' ', '-')


class Doc:
    """The README split into what each check needs."""

    def __init__(self, text):
        self.lines = text.split('\n')
        raw = text
        # comments disappear on GitHub; keep the line count
        visible = re.sub(r'<!--.*?-->', lambda m: '\n' * m.group(0).count('\n'), raw, flags=re.S).split('\n')
        self.prose, self.code, self.fences = [], [], []
        fence = None
        for n, line in enumerate(visible, 1):
            m = re.match(r'\s{0,3}(`{3,}|~{3,})\s*(.*)$', line)
            if fence:
                if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2):
                    fence = None
                else:
                    self.code.append((n, line))
                self.prose.append('')
            elif m:
                fence = m.group(1)
                self.fences.append((n, m.group(2).strip()))
                self.prose.append('')
            else:
                self.prose.append(line)
        # a block set in by four spaces is code too; used for the install command only
        self.indented = [(n, s) for n, s in enumerate(self.prose, 1) if re.match(r'( {4}|\t)\s*\S', s)]
        # inline code is not a link, a hype word or a TODO
        self.bare = [re.sub(r'(`+)(?:(?!\1).)+?\1', ' code ', s) for s in self.prose]

    def line_at(self, text, pos):
        return text.count('\n', 0, pos) + 1

    def screen_of(self, line):
        rows = sum(max(1, (len(s) + 99) // 100) if not re.match(r'\s*(!\[|\[!\[|<)', s) else 1
                   for s in self.lines[:line])
        return (max(rows, 1) - 1) // SCREEN + 1

    def links(self):
        """(line, target, alt or None) of every link and image; alt is None for plain links."""
        text = '\n'.join(self.bare)
        refs = {m.group(1).lower(): (self.line_at(text, m.start()), m.group(2).strip('<>'))
                for m in re.finditer(r'^\s{0,3}\[([^\]^]+)\]:\s*(\S+)', text, re.M)}
        out = []
        for m in MD_LINK.finditer(text):
            line = self.line_at(text, m.start())
            out.append((line, m.group(3).strip('<>'), m.group(2) if m.group(1) else None))
            # a linked badge: [![alt](image)](target)
            for inner in MD_LINK.finditer(m.group(2)):
                out.append((line, inner.group(3).strip('<>'), inner.group(2) if inner.group(1) else None))
        for m in re.finditer(r'!\[([^\]]*)\]\[([^\]]*)\]', text):
            ref = refs.get((m.group(2) or m.group(1)).lower())
            if ref:
                out.append((self.line_at(text, m.start()), ref[1], m.group(1)))
        out += [(line, target, None) for line, target in refs.values()]
        for m in TAG.finditer(text):
            tag, body = m.group(1).lower(), m.group(2)
            line = self.line_at(text, m.start())
            if tag == 'img':
                out.append((line, attr(body, 'src') or '', attr(body, 'alt') or ''))
            else:
                for name in ('href', 'src', 'srcset'):
                    value = attr(body, name)
                    if value:
                        out.append((line, value.split()[0] if value.split() else value, None))
        return sorted(out, key=lambda x: x[0])

    def anchors(self):
        out, seen = set(), {}
        for i, s in enumerate(self.prose):
            m = re.match(r'\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$', s)
            if not m and i + 1 < len(self.prose) and s.strip() and re.match(r'\s{0,3}(=+|-+)\s*$', self.prose[i + 1]):
                m = re.match(r'\s*(.+?)\s*$', s)
            if m:
                base = slug(m.group(1))
                out.add(base if base not in seen else '%s-%d' % (base, seen[base]))
                seen[base] = seen.get(base, 0) + 1
        for s in self.prose:
            out.update(re.findall(r'<[^>]*?\b(?:id|name)\s*=\s*["\']([^"\']+)', s))
        return {a.lower() for a in out}


def is_badge(target):
    return bool(re.search(r'shields\.io|badgen\.net|badge\.svg|/badge[/?]|badge\.fury', target, re.I))


def manifest_version(base):
    import facts
    f = facts.Facts.__new__(facts.Facts)
    f.root, f.data = str(base), {'name': None, 'about': None, 'version': None, 'license': None, 'repo': None,
                                 'install': [], 'entry': []}
    for name, run in (('package.json', f.package_json), ('pyproject.toml', f.pyproject), ('setup.cfg', f.setup_cfg),
                      ('Cargo.toml', f.cargo), ('.claude-plugin/plugin.json', f.plugin)):
        if (Path(base) / name).is_file():
            f.names = set()
            run()
        if f.data['version']:
            break
    return f.data['version'], f.data['name']


def check(path):
    """Problems of one README as dicts, in line order."""
    path = Path(path).resolve()
    base = path.parent
    doc = Doc(path.read_text(encoding='utf-8-sig', errors='replace').replace('\r\n', '\n'))
    out = []

    def add(line, level, code, message, fix):
        item = {'line': line, 'level': level, 'code': code, 'message': message, 'fix': fix}
        if item not in out:
            out.append(item)

    links = doc.links()
    pictures = [(n, t, a) for n, t, a in links if a is not None and not is_badge(t)]

    # first screen
    if not any(doc.screen_of(n) == 1 for n, _, _ in pictures):
        add(1, 'error', 'first-picture', 'no picture in the first screen', 'put the hero image under the headline')
    plain = False
    for n, s in enumerate(doc.prose, 1):
        if doc.screen_of(n) > 1:
            break
        if re.match(r'\s*(#|\||!\[|\[!\[|<[^>]+>\s*$|- |\* |\d+\. )', s):
            continue
        words = re.sub(r'!?\[([^\]]*)\]\([^)]*\)|<[^>]+>', r' \1 ', s).split()
        if len(words) >= 4 and 'TODO' not in words[0]:
            plain = True
            break
    if not plain:
        add(1, 'error', 'first-statement', 'no plain sentence in the first screen says what this is',
            'add one sentence under the headline: what it does and for whom')

    # alt text
    for n, target, alt in links:
        if alt is None:
            continue
        clean = ' '.join(alt.split())
        if not clean:
            add(n, 'error', 'alt-missing', 'image without alt text: %s' % (target or '?'),
                'describe what the image shows')
        elif not is_badge(target) and (clean.lower().strip('.') in LAZY or len(clean.split()) < 4
                                       or re.search(r'\.(gif|png|jpe?g|webp|svg)$', clean, re.I)):
            add(n, 'hint', 'alt-lazy', 'alt text "%s" says too little' % clean[:40],
                'say what happens in the picture, in order, with the words that matter')

    # links, anchors, budget
    anchors = doc.anchors()
    repo_root = next((p for p in (base, *base.parents) if (p / '.git').exists()), base)
    for n, target, alt in links:
        if not target or re.match(r'([a-z][\w+.-]+:|//)', target, re.I):
            continue
        file, _, anchor = target.partition('#')
        file = unquote(file.split('?')[0])
        if not file:
            if anchor and unquote(anchor).lower() not in anchors:
                add(n, 'error', 'anchor', 'no heading for the link #%s' % anchor,
                    'use one of the heading anchors, or fix the heading')
            continue
        full = (repo_root / file.lstrip('/')) if file.startswith('/') else base / file
        if not full.exists():
            # ../../issues and friends point at GitHub pages, not at files
            if not re.match(r'(\.\./)+(issues|pulls|discussions|releases|wiki|actions|security|compare|blob|tree)\b', file):
                add(n, 'error', 'dead-link', '%s does not exist' % file, 'fix the path or add the file')
        elif full.is_file() and alt is not None and full.stat().st_size > BUDGET_MB * 1024 * 1024:
            add(n, 'error', 'image-budget', '%s is %.1f MB, over %g MB' % (file, full.stat().st_size / 1048576, BUDGET_MB),
                'render it smaller: fewer seconds or a lower fps')

    # install command
    commands = [n for n, s in doc.code + doc.indented if INSTALL.search(s)]
    commands += [n for n, s in enumerate(doc.prose, 1) for code in re.findall(r'`([^`]+)`', s) if INSTALL.search(code)]
    if not commands and doc.code + doc.indented:
        add(1, 'hint', 'install-missing', 'no install command that this check knows',
            'say in one line how to get it, like git clone. Nothing to install? Leave this')
    elif not commands:
        add(1, 'error', 'install-missing', 'no command in a code block',
            'add the command that installs or starts it, in a ```bash block')
    elif doc.screen_of(min(commands)) > 3:
        add(min(commands), 'hint', 'install-low', 'the first install command is below the third screen',
            'move the install block up')

    # version
    version, name = manifest_version(base)
    if version:
        have = version['value'].lstrip('v')
        pats = [r'(?:badge/|[?&]label=)version[-=_ ](?:v)?(\d+\.\d+\.\d+)',
                r'!\[version\s+v?(\d+\.\d+\.\d+)', r'\b(?:current|latest) version:?\s+v?(\d+\.\d+\.\d+)',
                r'^\s*(?:\*\*)?version(?:\*\*)?:?\s+(?:\*\*)?v?(\d+\.\d+\.\d+)']
        if name:
            pats.append(r'(?<![\w/-])%s(?:@|==)v?(\d+\.\d+\.\d+)' % re.escape(name['value']))
        for n, s in enumerate(doc.lines, 1):
            for pat in pats:
                for found in re.findall(pat, s, re.I):
                    if found != have:
                        add(n, 'error', 'version', 'says version %s, %s says %s'
                            % (found, version['at'].rsplit(':', 1)[0], have), 'write %s' % have)

    # words
    words = hype_words()
    for n, s in enumerate(doc.bare, 1):
        text = re.sub(r'\]\([^)]*\)|<[^>]+>|https?://\S+', ' ', s)
        for label, pat in words:
            if pat.search(text):
                add(n, 'hint', 'hype', 'hype word: "%s"' % label, 'say the specific thing, or cut it')
    for n, s in enumerate(doc.prose, 1):
        if '\u2014' in re.sub(r'`[^`]*`', '', s):
            add(n, 'error', 'em-dash', 'em-dash', 'use a comma, a colon or a full stop')
    for n, lang in doc.fences:
        if not lang:
            add(n, 'hint', 'fence-language', 'code block without a language', 'write ```bash, ```json or ```text')
    badges = [n for n, t, a in links if a is not None and is_badge(t)]
    if len(badges) > 4:
        add(badges[4], 'hint', 'badges', '%d badges' % len(badges), 'keep at most 4')

    # TODO, also inside comments and code blocks; `TODO` in inline code is a word about TODOs
    in_code = {n for n, _ in doc.code}
    for n, s in enumerate(doc.lines, 1):
        if re.search(r'\bTODO\b', s if n in in_code else re.sub(r'`[^`]*`', '', s)):
            add(n, 'error', 'todo', 'a TODO is left', 'write the text or remove the line')
    return sorted(out, key=lambda p: (p['line'], p['level'] != 'error', p['code']))


def run(a):
    path = Path(a.file)
    if path.is_dir():
        path = path / 'README.md'
    if not path.is_file():
        print('No file at %s. Type: %s lint PATH/README.md' % (path, ME), file=sys.stderr)
        return 1
    found = check(path)
    errors = sum(p['level'] == 'error' for p in found)
    hints = len(found) - errors
    name = os.path.basename(path)
    if a.json:
        print(json.dumps({'file': str(a.file), 'errors': errors, 'hints': hints, 'problems': found},
                         ensure_ascii=False, separators=(',', ':')))
    else:
        show(name, found, a.all)
    return 1 if errors else 0


def show(name, found, everything=False):
    if not found:
        print('%s: ok' % name)
        return
    errors = sum(p['level'] == 'error' for p in found)
    hints = len(found) - errors
    shown = found if everything else sorted(found, key=lambda p: p['level'] != 'error')[:CAP]
    for p in sorted(shown, key=lambda p: p['line']):
        print('%s:%d: %s: %s. Fix: %s' % (name, p['line'], p['level'], p['message'], p['fix']))
    if len(found) > len(shown):
        print('and %d more, --all to see them' % (len(found) - len(shown)))
    print('%d error%s, %d hint%s' % (errors, '' if errors == 1 else 's', hints, '' if hints == 1 else 's'))


def register(sub):
    p = sub.add_parser('lint', help='check a README, offline')
    p.add_argument('file', nargs='?', default='README.md')
    p.add_argument('--json', action='store_true')
    p.add_argument('--all', action='store_true', help='print every problem')
    p.set_defaults(run=run)
