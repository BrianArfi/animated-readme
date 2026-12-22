# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""`readme.py facts [DIR]`: what a README writer needs, from files only, with file and line."""
import json
import os
import re
import sys
import time
from pathlib import Path

ME = 'python "%s"' % (Path(__file__).resolve().parent / 'readme.py')  # a command that works from any folder
LIMIT = 3800  # characters of text output, about 1,000 tokens
READ = 11000  # characters of the openings that --read adds, about 2,800 tokens
SKIP = {'.git', '.hg', '.svn', 'node_modules', 'target', 'build', 'dist', 'out', 'vendor', '__pycache__',
        '.venv', 'venv', '.tox', '.next', '.nuxt', 'coverage', '.cache', '.mypy_cache', '.pytest_cache',
        '.gradle', 'Pods', '.readme', '.readme-cache', 'bin', 'obj'}
LANGS = {'.py': 'Python', '.js': 'JavaScript', '.mjs': 'JavaScript', '.cjs': 'JavaScript', '.jsx': 'JavaScript',
         '.ts': 'TypeScript', '.tsx': 'TypeScript', '.rs': 'Rust', '.go': 'Go', '.java': 'Java', '.kt': 'Kotlin',
         '.rb': 'Ruby', '.php': 'PHP', '.cs': 'C#', '.c': 'C', '.h': 'C', '.cpp': 'C++', '.swift': 'Swift',
         '.sh': 'Shell', '.ps1': 'PowerShell', '.html': 'HTML', '.css': 'CSS', '.vue': 'Vue', '.svelte': 'Svelte'}
IMAGES = ('.gif', '.png', '.jpg', '.jpeg', '.webp', '.svg', '.mp4')
MARKS = (b'add_argument', b'add_parser', b'click.', b'@cli.', b'.option(', b'.command(', b'#[arg', b'#[clap',
         b'#[command', b'Arg::new', b'Command::new', b'derive(Subcommand')


def walk(root, cap=20000):
    """(relative posix path, size) of every file, without dependency and build folders."""
    out, stack = [], ['']
    while stack and len(out) < cap:
        rel = stack.pop()
        try:
            entries = sorted(os.scandir(os.path.join(root, rel)), key=lambda e: e.name)
        except OSError:
            continue
        for e in entries:
            path = rel + '/' + e.name if rel else e.name
            try:
                if e.is_dir(follow_symlinks=False):
                    # src/bin is where Rust keeps extra commands, so it is not a build folder
                    if e.name not in SKIP or path == 'src/bin':
                        stack.append(path)
                elif e.is_file(follow_symlinks=False):
                    out.append((path, e.stat().st_size))
            except OSError:
                continue
    return out


def read(root, rel, limit=300_000):
    try:
        with open(os.path.join(root, rel), 'rb') as f:
            return f.read(limit).decode('utf-8-sig', 'replace')
    except OSError:
        return ''


def line_of(text, pattern):
    m = re.search(pattern, text, re.M)
    return text.count('\n', 0, m.start()) + 1 if m else 1


def clip(value, n=100):
    value = ' '.join(str(value).split())
    return value if len(value) <= n else value[:n - 3].rstrip() + '...'


def toml(text):
    """The few TOML values we need: {'table.key': (string, line)} plus {'[table]': ('', line)}.
    Reads one line strings, `{workspace = true}` is ignored, arrays and the rest are skipped."""
    out, table = {}, ''
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        m = re.match(r'\[\[?\s*([^\]]+?)\s*\]\]?\s*(?:#.*)?$', s)
        if m:
            table = m.group(1).replace('"', '')
            out.setdefault('[%s]' % table, ('', n))
            continue
        m = re.match(r'("[^"]+"|[\w.-]+)\s*=\s*(.+)$', s)
        if not m:
            continue
        key, value = m.group(1).strip('"'), m.group(2)
        v = re.match(r'"((?:[^"\\]|\\.)*)"|\'([^\']*)\'', value)
        if v:
            out.setdefault((table + '.' if table else '') + key,
                           ((v.group(1) if v.group(1) is not None else v.group(2)), n))
        elif value.startswith('{'):
            for k, q in re.findall(r'(\w+)\s*=\s*"([^"]*)"', value):
                out.setdefault('%s.%s.%s' % (table, key, k), (q, n))
    return out


def fact(value, file, line):
    return {'value': value, 'at': '%s:%d' % (file, line)}


def repo_slug(url):
    m = re.search(r'github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$', str(url or ''))
    return m.group(1) if m else None


class Facts:
    def __init__(self, root):
        self.root = str(root)
        self.files = walk(self.root)
        self.names = {p for p, _ in self.files}
        self.data = {'name': None, 'about': None, 'version': None, 'license': None, 'repo': None,
                     'languages': [], 'install': [], 'commands': [], 'flags': [], 'entry': [], 'examples': [],
                     'changelog': [], 'images': [], 'readme': None, 'missing': []}

    def first(self, key, value, file, line):
        if value and not self.data[key]:
            self.data[key] = fact(clip(value, 160), file, line)

    def add(self, key, value, file, line):
        if value and all(x['value'] != value for x in self.data[key]):
            self.data[key].append(fact(value, file, line))

    # ------------------------------------------------------------ manifests

    def package_json(self):
        text = read(self.root, 'package.json')
        try:
            p = json.loads(text)
            assert isinstance(p, dict)
        except (ValueError, AssertionError):
            return
        f = 'package.json'
        at = lambda k: line_of(text, r'"%s"\s*:' % re.escape(k))
        self.first('name', p.get('name'), f, at('name'))
        self.first('about', p.get('description'), f, at('description'))
        self.first('version', p.get('version'), f, at('version'))
        self.first('license', p.get('license') if isinstance(p.get('license'), str) else None, f, at('license'))
        repo = p.get('repository')
        self.first('repo', repo_slug(repo.get('url') if isinstance(repo, dict) else repo), f, at('repository'))
        bins = p.get('bin')
        if isinstance(bins, str):
            bins = {str(p.get('name', '')).split('/')[-1]: bins}
        for k, v in (bins or {}).items():
            self.add('entry', '%s -> %s' % (k, v), f, at('bin'))
        if p.get('main'):
            self.add('entry', 'main %s' % p['main'], f, at('main'))
        if p.get('name') and not p.get('private'):
            self.add('install', 'npm install %s%s' % ('-g ' if bins else '', p['name']), f, at('name'))
        for k in ('start', 'dev'):
            if k in (p.get('scripts') or {}):
                self.add('install', 'npm run %s' % k, f, line_of(text, r'"%s"\s*:' % k))

    def pyproject(self):
        f = 'pyproject.toml'
        t = toml(read(self.root, f))
        for base in ('project', 'tool.poetry'):
            name = t.get(base + '.name')
            if not name:
                continue
            self.first('name', name[0], f, name[1])
            for key, field in (('about', 'description'), ('version', 'version'), ('license', 'license')):
                v = t.get('%s.%s' % (base, field)) or t.get('%s.%s.text' % (base, field))
                if v:
                    self.first(key, v[0], f, v[1])
            self.add('install', 'pip install %s' % name[0], f, name[1])
        for k, (v, n) in t.items():
            if k.startswith(('project.scripts.', 'tool.poetry.scripts.')):
                self.add('entry', '%s -> %s' % (k.rsplit('.', 1)[1], v), f, n)
            elif k.endswith(('urls.Repository', 'urls.Source', 'urls.Homepage', 'poetry.repository')):
                self.first('repo', repo_slug(v), f, n)

    def setup_cfg(self):
        f = 'setup.cfg'
        section, key = '', ''
        for n, line in enumerate(read(self.root, f).splitlines(), 1):
            m = re.match(r'\[(.+)\]', line)
            if m:
                section, key = m.group(1), ''
                continue
            m = re.match(r'([\w_-]+)\s*=\s*(.*)$', line)
            if m:
                key, v = m.group(1), m.group(2).strip()
                if section == 'metadata' and v and not v.startswith(('attr:', 'file:')):
                    target = {'name': 'name', 'description': 'about', 'version': 'version', 'license': 'license'}.get(key)
                    if target:
                        self.first(target, v, f, n)
                    if key == 'name':
                        self.add('install', 'pip install %s' % v, f, n)
            elif section == 'options.entry_points' and key == 'console_scripts' and '=' in line:
                k, v = line.split('=', 1)
                self.add('entry', '%s -> %s' % (k.strip(), v.strip()), f, n)
        if 'setup.py' in self.names:
            self.add('install', 'pip install .', 'setup.py', 1)

    def cargo(self):
        f = 'Cargo.toml'
        text = read(self.root, f)
        t = toml(text)
        name = t.get('package.name')
        for key, field in (('name', 'name'), ('about', 'description'), ('version', 'version'), ('license', 'license')):
            v = t.get('package.' + field) or t.get('workspace.package.' + field)
            if v:
                self.first(key, v[0], f, v[1])
        if t.get('package.repository'):
            self.first('repo', repo_slug(t['package.repository'][0]), f, t['package.repository'][1])
        if not name:
            return
        is_bin = 'src/main.rs' in self.names or '[bin]' in t
        self.add('install', 'cargo %s %s' % ('install' if is_bin else 'add', name[0]), f, name[1])
        if 'src/main.rs' in self.names:
            self.add('entry', '%s -> src/main.rs' % name[0], f, name[1])
        if t.get('bin.name'):
            self.add('entry', '%s -> %s' % (t['bin.name'][0], t.get('bin.path', ('src/bin',))[0]), f, t['bin.name'][1])

    def go_mod(self):
        text = read(self.root, 'go.mod')
        m = re.search(r'^module\s+(\S+)', text, re.M)
        if not m:
            return
        n = line_of(text, r'^module\s')
        module = m.group(1)
        self.first('name', module.rstrip('/').split('/')[-1], 'go.mod', n)
        self.first('repo', repo_slug('https://' + module if module.startswith('github.com') else ''), 'go.mod', n)
        mains = [p for p in self.names if p == 'main.go' or re.match(r'cmd/[^/]+/main\.go$', p)]
        for p in sorted(mains):
            self.add('entry', p, p, 1)
            sub = '' if p == 'main.go' else '/' + p.rsplit('/', 1)[0]
            self.add('install', 'go install %s%s@latest' % (module, sub), 'go.mod', n)
        if not mains:
            self.add('install', 'go get %s' % module, 'go.mod', n)

    def plugin(self):
        f = '.claude-plugin/plugin.json'
        text = read(self.root, f)
        try:
            p = json.loads(text)
            assert isinstance(p, dict)
        except (ValueError, AssertionError):
            return
        at = lambda k: line_of(text, r'"%s"\s*:' % k)
        for key, field in (('name', 'name'), ('about', 'description'), ('version', 'version'), ('license', 'license')):
            self.first(key, p.get(field) if isinstance(p.get(field), str) else None, f, at(field))
        self.first('repo', repo_slug(p.get('repository')), f, at('repository'))
        slug = self.data['repo']['value'] if self.data['repo'] else None
        if p.get('name') and slug:
            self.add('install', 'claude plugin install %s --marketplace %s' % (p['name'], slug), f, at('name'))

    def skills(self):
        found = sorted((p for p in self.names if p.rsplit('/', 1)[-1] == 'SKILL.md'), key=lambda p: (p.count('/'), p))
        for f in found[:5]:
            text = read(self.root, f)
            front = text.split('---')[1] if text.startswith('---') and text.count('---') > 1 else ''
            name = re.search(r'^name:\s*(.+)$', front, re.M)
            about = re.search(r'^description:\s*["\']?(.+?)["\']?$', front, re.M)
            self.add('entry', 'skill %s' % (name.group(1).strip() if name else f), f, line_of(text, r'^name:'))
            if len(found) == 1:
                if name:
                    self.first('name', name.group(1).strip(), f, line_of(text, r'^name:'))
                if about:
                    self.first('about', about.group(1), f, line_of(text, r'^description:'))
        if found and self.data['repo']:
            self.add('install', 'npx skills add %s' % self.data['repo']['value'], found[0], 1)

    def other_builds(self):
        docker = read(self.root, 'Dockerfile')
        if docker:
            tag = self.data['name']['value'].split('/')[-1] if self.data['name'] else 'app'
            self.add('install', 'docker build -t %s .' % tag, 'Dockerfile', line_of(docker, r'^FROM\s'))
            for m in re.finditer(r'^(ENTRYPOINT|CMD|EXPOSE)\s+(.+)$', docker, re.M):
                self.add('entry', clip('%s %s' % m.groups(), 60), 'Dockerfile', docker.count('\n', 0, m.start()) + 1)
        make = read(self.root, 'Makefile')
        for m in re.finditer(r'^([A-Za-z][\w.-]*)\s*:(?!=)', make, re.M):
            if m.group(1) in ('install', 'run', 'build', 'setup', 'test', 'dev'):
                self.add('install', 'make ' + m.group(1), 'Makefile', make.count('\n', 0, m.start()) + 1)

    # ------------------------------------------------------------ source

    def source(self, budget=0.35):
        def rank(item):
            p = item[0]
            base = p.rsplit('/', 1)[-1].rsplit('.', 1)[0]
            return (base not in ('cli', 'main', '__main__', 'index', 'commands', 'args'), p.count('/'), p)

        todo = [(p, s) for p, s in self.files
                if p.endswith(('.py', '.js', '.mjs', '.cjs', '.ts', '.rs')) and s < 300_000
                and not re.search(r'(^|/)(tests?|__tests__|examples?|fixtures|docs)/|(^|/)test_|\.(test|spec|min|d)\.', p)]
        end = time.perf_counter() + budget
        for path, _ in sorted(todo, key=rank)[:400]:
            if time.perf_counter() > end:
                break
            try:
                with open(os.path.join(self.root, path), 'rb') as f:
                    raw = f.read()
            except OSError:
                continue
            if any(m in raw for m in MARKS):
                self.scan(path, raw.decode('utf-8', 'replace'))

    def scan(self, path, text):
        lang = path.rsplit('.', 1)[1]
        rules = []  # (key, regex, make)
        if lang == 'py':
            rules = [('commands', r'\.add_parser\(\s*["\']([\w:-]+)', str),
                     ('flags', r'\.add_argument\(\s*(?:["\']-\w["\']\s*,\s*)?["\'](--[\w-]+)', str),
                     ('flags', r'@[\w.]*option\(\s*(?:["\']-\w["\']\s*,\s*)?["\'](--[\w-]+)', str),
                     ('commands', r'@\w+\.command\(\s*["\']([\w:-]+)', str),
                     ('commands', r'@(?:click|cli|app|main)\.(?:command|group)\([^)]*\)\s*(?:@[^\n]*\s*)*def\s+(\w+)',
                      lambda s: s.replace('_', '-'))]
        elif lang in ('js', 'mjs', 'cjs', 'ts'):
            if not re.search(r'commander|yargs|\bprogram\b', text):
                return
            rules = [('commands', r'\.command\(\s*["\'`]([\w:-]+)', str),
                     ('flags', r'\.(?:option|requiredOption)\(\s*["\'`](?:-\w,\s*)?(--[\w-]+)', str)]
        else:
            rules = [('flags', r'#\[(?:arg|clap)\([^\]]*\blong\s*=\s*"([\w-]+)"', lambda s: '--' + s),
                     ('flags', r'#\[(?:arg|clap)\((?:[^\]]*,)?\s*long\s*(?:,[^\]]*)?\)\]\s*(?:#\[[^\]]*\]\s*|///[^\n]*\n\s*)*(?:pub\s+)?(\w+)\s*:',
                      lambda s: '--' + s.replace('_', '-')),
                     ('flags', r'\.long\(\s*"([\w-]+)"', lambda s: '--' + s),
                     ('commands', r'Command::new\(\s*"([\w-]+)"\s*\)\s*\.about', str)]
            self.clap_subcommands(path, text)
        for key, pattern, make in rules:
            for m in re.finditer(pattern, text):
                self.add(key, make(m.group(1)), path, text.count('\n', 0, m.start(1)) + 1)

    def clap_subcommands(self, path, text):
        for m in re.finditer(r'derive\([^)]*\bSubcommand\b[^)]*\)\][^{]*?enum\s+\w+\s*\{', text):
            depth, pos = 1, m.end()
            for line in text[m.end():].split('\n'):
                if depth == 1:
                    v = re.match(r'\s*([A-Z]\w*)\s*(?:[({,]|$)', line)
                    if v:
                        name = re.sub(r'(?<!^)(?=[A-Z])', '-', v.group(1)).lower()
                        self.add('commands', name, path, text.count('\n', 0, pos) + 1)
                pos += len(line) + 1
                depth += line.count('{') - line.count('}')
                if depth <= 0:
                    break

    # ------------------------------------------------------------ the rest

    def readme(self):
        name = next((p for p in sorted(self.names) if p.lower() == 'readme.md'), None)
        if not name:
            return
        text = read(self.root, name)
        heads, fence = [], False
        for n, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith(('```', '~~~')):
                fence = not fence
                continue
            m = None if fence else re.match(r'(#{1,3})\s+(.+?)\s*#*$', line)
            if m:
                heads.append({'title': clip(m.group(2), 50), 'level': len(m.group(1)), 'line': n, 'words': 0})
            elif heads:
                heads[-1]['words'] += len(re.sub(r'!?\[[^\]]*\]\([^)]*\)|<[^>]+>', ' ', line).split())
        self.data['readme'] = {'file': name, 'words': len(text.split()), 'headings': heads}

    def changelog(self):
        name = next((p for p in sorted(self.names)
                     if '/' not in p and p.lower().startswith(('changelog', 'history', 'changes'))), None)
        if not name:
            return
        lines = read(self.root, name).splitlines()
        heads = [i for i, s in enumerate(lines) if re.match(r'##\s+\S', s)]
        for i, at in enumerate(heads[:3]):
            end = heads[i + 1] if i + 1 < len(heads) else len(lines)
            bullet = next((s.strip()[2:] for s in lines[at + 1:end] if s.strip().startswith(('- ', '* '))), '')
            title = lines[at].lstrip('# ').strip()
            self.data['changelog'].append(fact(clip(title + (': ' + bullet if bullet else ''), 110), name, at + 1))

    def collect(self):
        for f, run in (('package.json', self.package_json), ('pyproject.toml', self.pyproject),
                       ('setup.cfg', self.setup_cfg), ('Cargo.toml', self.cargo), ('go.mod', self.go_mod),
                       ('.claude-plugin/plugin.json', self.plugin)):
            if f in self.names:
                run()
        self.skills()
        self.other_builds()
        lic = next((p for p in sorted(self.names) if '/' not in p and p.upper().startswith(('LICENSE', 'LICENCE', 'COPYING'))), None)
        if lic:
            text = read(self.root, lic, 2000)
            kind = next((k for k, pat in (('MIT', r'MIT License|Permission is hereby granted, free of charge'),
                                          ('Apache-2.0', r'Apache License'), ('GPL', r'GNU GENERAL PUBLIC'),
                                          ('MPL-2.0', r'Mozilla Public'), ('BSD', r'Redistribution and use'))
                         if re.search(pat, text)), 'see file')
            self.first('license', kind, lic, 1)
        readme = next((p for p in sorted(self.names) if p.lower() == 'readme.md'), None)
        top = list(enumerate(read(self.root, readme).splitlines()[:40], 1)) if readme else []
        if not self.data['about']:
            for n, line in top:
                if re.match(r'[A-Za-z*>]', line) and len(line.split()) >= 5:
                    self.first('about', line.lstrip('> '), readme, n)
                    break
        if not self.data['name']:
            title = next(((n, line[2:]) for n, line in top if line.startswith('# ')), None)
            if title:   # "# [Relay](url): shift notes" names the project Relay
                name = re.split(r': | - | \| ', re.sub(r'!?\[([^\]]*)\]\([^)]*\)|[`*]', r'\1', title[1]))[0].strip()
                if 0 < len(name) <= 40:
                    self.data['name'] = fact(name, readme, title[0])
        if not self.data['name']:
            self.data['name'] = fact(Path(self.root).resolve().name, '.', 1)
        sizes = {}
        for p, s in self.files:
            lang = LANGS.get(os.path.splitext(p)[1].lower())
            if lang:
                sizes[lang] = sizes.get(lang, 0) + s
        total = sum(sizes.values()) or 1
        self.data['languages'] = [{'name': k, 'percent': round(100 * v / total)}
                                  for k, v in sorted(sizes.items(), key=lambda kv: -kv[1])[:4]]
        self.source()
        for p, _ in sorted(self.files):
            if re.match(r'(examples?|demos?|samples?)/', p, re.I):
                self.data['examples'].append(p)
        self.data['images'] = [{'file': p, 'kb': max(1, round(s / 1024))}
                               for p, s in sorted(self.files) if p.lower().endswith(IMAGES)]
        self.changelog()
        self.readme()
        self.data['missing'] = self.missing(lic)
        return self.data

    def missing(self, lic):
        d, out = self.data, []
        r = d['readme']
        if not r:
            out.append('README.md')
        else:
            titles = ' '.join(h['title'].lower() for h in r['headings'])
            text = read(self.root, r['file'])
            if not re.search(r'!\[|<img\s', text):
                out.append('picture in README')
            if not re.search(r'install|quick ?start|getting started', titles):
                out.append('install section in README')
        for label, ok in (('LICENSE file', lic), ('CHANGELOG', d['changelog']), ('version', d['version']),
                          ('one-line description', d['about']), ('install command', d['install']),
                          ('examples', d['examples']), ('images', d['images']),
                          ('tests', any(re.search(r'(^|/)(tests?|__tests__)/|_test\.|\.test\.', p) for p in self.names))):
            if not ok:
                out.append(label)
        return out


    # ------------------------------------------------------------ --read

    def openings(self, budget=READ):
        """(title, text) of the parts a README writer opens next: README, changelog, docs, command help, an example."""
        d, want, names = self.data, [], sorted(self.names)
        if d['readme']:
            want.append((d['readme']['file'], 1, None, 2600))
        skill = [p for p in names if p.rsplit('/', 1)[-1] == 'SKILL.md']
        if len(skill) == 1:
            want.append((skill[0], 1, None, 1800))
        docs = [p for p in names if re.match(r'(docs?|documentation|guides?|wiki)/', p, re.I)
                and p.lower().endswith(('.md', '.mdx', '.rst', '.txt'))]
        docs.sort(key=lambda p: (not re.search(r'how|overview|intro|guide|usage|start|about', p, re.I), p.count('/'), p))
        want += [(p, 1, None, 1500) for p in docs[:2]]
        at = [x['at'].rsplit(':', 1) for k in ('commands', 'flags') for x in d[k]]
        main = at[0][0] if at else None
        if not main:                                     # no command line: the entry file, else the largest source
            named = [w for x in d['entry'] for w in x['value'].split() if w in self.names]
            code = [(s, p) for p, s in self.files if os.path.splitext(p)[1].lower() in LANGS
                    and not re.search(r'(^|/)(tests?|__tests__|examples?|fixtures|docs)/|(^|/)test_|\.(css|html)$', p)]
            main = named[0] if named else max(code)[1] if code else None
        if main:
            want.append((main, 1, 'head', 1300))
        if at:
            lines = [int(n) for f, n in at if f == main]
            want.append((main, max(1, min(lines) - 1), max(lines) + 1, 2800))
        if d['changelog']:
            file, line = d['changelog'][0]['at'].rsplit(':', 1)
            want.append((file, int(line), None, 900))
        want += [(p, 1, None, 600) for p in d['examples'] if not p.lower().endswith(IMAGES)][:1]
        out = []
        for path, first, last, cap in want:
            lines = read(self.root, path).splitlines()
            if last == 'head':
                first, last = head_comment(lines)
            part = lines[first - 1:last or len(lines)]
            cap, kept = min(cap, budget), []
            for line in part:
                line = line.rstrip()[:240]
                if cap < len(line) + 1:
                    break
                cap -= len(line) + 1
                kept.append(line)
            while kept and not kept[-1]:
                kept.pop()
            text = '\n'.join(kept)
            if text:
                budget -= len(text)
                end = first + len(kept) - 1
                out.append(('%s, lines %d to %d of %d' % (path, first, end, len(lines)), text))
        return out


def head_comment(lines):
    """(first, last) line of the text at the top of a source file: a docstring or a comment block."""
    i = 0
    while i < len(lines) and i < 12 and (not lines[i].strip() or re.match(r'#!|#\s*(-\*-|python-ok)|["\']use strict', lines[i])):
        i += 1
    if i >= len(lines):
        return 1, 0
    quote = re.match(r'[rRuU]?("""|\'\'\')', lines[i])
    end = i
    if quote:
        rest = lines[i][quote.end():]
        while quote.group(1) not in rest and end + 1 < len(lines):
            end += 1
            rest = lines[end]
    elif re.match(r'\s*(#|//|/\*|\*|--)', lines[i]):
        while end + 1 < len(lines) and re.match(r'\s*(#(?!\[)|//|/\*|\*|--)', lines[end + 1]):
            end += 1
    else:
        return 1, 0
    return i + 1, end + 1


def collect(root):
    return Facts(root).collect()


def listing(rows, cap, show_all, sep='\n  '):
    rows = list(rows)
    more = len(rows) - cap
    if more > 0 and not show_all:
        rows = rows[:cap] + ['and %d more, --all to see them' % more]
    return sep.join(rows)


def text_of(d, show_all=False):
    out = []
    for key, label in (('name', 'name'), ('about', 'about'), ('version', 'version'), ('license', 'licence'),
                       ('repo', 'repo')):
        if d[key]:
            out.append('%s: %s  [%s]' % (label, d[key]['value'], d[key]['at']))
    if d['languages']:
        out.append('languages by size: ' + ', '.join('%s %d%%' % (x['name'], x['percent']) for x in d['languages']))

    def block(title, rows, cap, sep='\n  '):
        if rows:
            out.append('%s:%s%s' % (title, sep if sep == '\n  ' else ' ', listing(rows, cap, show_all, sep)))

    with_at = lambda key: ['%s  [%s]' % (clip(x['value'], 90), x['at']) for x in d[key]]
    block('install (from manifests; check that it is published)', with_at('install'), 7)
    block('entry points', with_at('entry'), 6)
    for key, cap in (('commands', 14), ('flags', 20)):
        files = {}
        for x in d[key]:
            file, line = x['at'].rsplit(':', 1)
            files.setdefault(file, []).append('%s:%s' % (x['value'], line))
        if files:
            left, rows = cap, []
            for file, items in files.items():
                take = items if show_all else items[:left]
                if take:
                    rows.append('%s  %s' % (file, ' '.join(take)))
                left -= len(take)
            more = len(d[key]) - cap
            if more > 0 and not show_all:
                rows.append('and %d more, --all to see them' % more)
            out.append('%s (name:line):\n  %s' % (key, '\n  '.join(rows)))
    block('examples', d['examples'], 5, ', ')
    block('changelog', with_at('changelog'), 3)
    block('images', ['%s %dKB' % (x['file'], x['kb']) for x in d['images']], 6, ', ')
    r = d['readme']
    if r:
        block('%s, %d words; headings (line, words)' % (r['file'], r['words']),
              ['%s %s (%d, %d)' % ('#' * h['level'], h['title'], h['line'], h['words']) for h in r['headings']], 14)
    out.append('missing: ' + (', '.join(d['missing']) or 'nothing found'))
    text = '\n'.join(out)
    if len(text) > LIMIT and not show_all:
        tail = '\n(cut, --all or --json for the rest)\n' + out[-1]
        text = text[:LIMIT - len(tail)].rsplit('\n', 1)[0] + tail
    return text


def run(a):
    if not os.path.isdir(a.dir):
        print('No folder at %s. Type: %s facts PATH_TO_PROJECT' % (a.dir, ME), file=sys.stderr)
        return 1
    scan = Facts(a.dir)
    d = scan.collect()
    if a.read and a.json:
        d['read'] = [{'part': t, 'text': x} for t, x in scan.openings()]
    if a.json:
        if not a.all:
            for k in ('flags', 'commands', 'examples', 'images', 'entry'):
                if len(d[k]) > 20:
                    d[k + '_more'] = len(d[k]) - 20
                    d[k] = d[k][:20]
        print(json.dumps(d, ensure_ascii=False, separators=(',', ':')))
    else:
        print(text_of(d, a.all))
        for title, text in scan.openings() if a.read else ():
            print('\n=== %s\n%s' % (title, text))
    return 0


def register(sub):
    p = sub.add_parser('facts', help='print what a README writer needs, with file and line')
    p.add_argument('dir', nargs='?', default='.')
    p.add_argument('--json', action='store_true')
    p.add_argument('--all', action='store_true', help='no caps on the lists')
    p.add_argument('--read', action='store_true', help='add the openings of the files that matter for the text')
    p.set_defaults(run=run)
