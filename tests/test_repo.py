# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
import json
import re
import subprocess
import sys

import pytest

from conftest import ROOT, SKILL
import readme

LIMIT = 256 * 1024
IMAGES = ('.png', '.gif', '.jpg', '.webp')
FILES = [f for f in subprocess.run(['git', 'ls-files', '-z', '-co', '--exclude-standard'], cwd=ROOT,
                                   capture_output=True, text=True, encoding='utf-8', timeout=30).stdout.split('\0')
         if f and (ROOT / f).is_file()]
TEXT = [f for f in FILES if not f.endswith(IMAGES + ('.woff2',))]


def read(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


def test_one_version_everywhere():
    version = read('VERSION').strip()
    plugin = json.loads(read('.claude-plugin/plugin.json'))
    market = json.loads(read('.claude-plugin/marketplace.json'))
    assert plugin['version'] == readme.__version__ == version
    for entry in (market.get('metadata', {}), *market['plugins']):
        assert entry.get('version', version) == version
    top = re.search(r'^## \[(\d[^\]]*)\]', read('CHANGELOG.md'), re.M).group(1)
    assert top == version, f'CHANGELOG top entry is {top}, VERSION is {version}'


def test_directory_rules():
    for f in FILES:
        if not f.endswith(IMAGES):
            assert (ROOT / f).stat().st_size < LIMIT, f
        assert not (ROOT / f).is_symlink(), f
    for f in TEXT:                               # fonts (.woff2) are the one allowed kind of binary
        data = (ROOT / f).read_bytes()
        assert b'\0' not in data, f
        data.decode('utf-8')
    modes = subprocess.run(['git', 'ls-files', '-s'], cwd=ROOT, capture_output=True, text=True, timeout=30).stdout
    assert not [line for line in modes.splitlines() if line.startswith(('120000', '160000'))]
    assert not (ROOT / '.gitmodules').exists()
    assert 'export-ignore' not in read('.gitattributes')
    for name in ('plugin.json', 'marketplace.json'):
        assert '..' not in read('.claude-plugin/' + name), name
    for name in ('README.md', 'CHANGELOG.md', 'LICENSE', 'NOTICE', 'skills/animated-readme/LICENSE'):
        assert name in FILES, name


def test_skill_map():
    text = (SKILL / 'SKILL.md').read_text(encoding='utf-8')
    assert len(text.encode('utf-8')) <= 4800, len(text.encode('utf-8'))
    front = text.split('---')[1]
    assert re.search(r'^name: animated-readme$', front, re.M)
    description = re.search(r'^description: (.+)$', front, re.M).group(1)
    assert len(description) <= 500 and 'Use when' in description
    named = set(re.findall(r'SKILL_DIR/([\w./-]+\.\w+)', text))
    named |= {p for p in re.findall(r'(?<!!)\[[^\]]+\]\(([^)#]+)\)', text) if '://' not in p}
    named |= {'scripts/' + p for p in re.findall(r'`(\w+\.py)[ `]', text)}
    assert len(named) >= 5
    for path in named:
        assert (SKILL / path).is_file(), path
    assert '.claude/skills' not in text and '.agent/skills' not in text


def test_every_python_file_says_why():
    for f in FILES:
        if f.endswith('.py'):
            assert '# python-ok:' in '\n'.join(read(f).splitlines()[:2]), f


def test_no_dashes():
    bad = [f for f in TEXT if f.endswith(('.md', '.py', '.html', '.css', '.json', '.js'))
           and (chr(0x2014) in read(f) or chr(0x2013) in read(f))]
    assert not bad, bad


def test_nothing_private():
    patterns = [r'/ho' r'me/\w', r'[A-Za-z]:\\+Us' r'ers', r'@gm' r'ail',
                r'\b(sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35})\b',
                r'-----BEGIN [A-Z ]*PRIVATE KEY']
    found = [(f, p) for f in TEXT for p in patterns if re.search(p, read(f))]
    assert not found, found


def test_evals():
    data = json.loads(read('evals/evals.json'))
    assert data['skill_name'] == 'animated-readme' and 6 <= len(data['evals']) <= 10
    assert all(e['prompt'] and e['expected'] for e in data['evals'])
    assert len({e['id'] for e in data['evals']}) == len(data['evals'])


def test_readme_install_block():
    block = re.search(r'<!-- install:start -->(.*?)<!-- install:end -->', read('README.md'), re.S).group(1)
    for line in ('claude plugin install animated-readme --marketplace BrianArfi/animated-readme',
                 'npx skills add BrianArfi/animated-readme', 'claude.ai/customize/skills'):
        assert line in block, line


def test_links_and_pictures_exist():
    for f in FILES:
        if not f.endswith('.md') or f.startswith('tests/'):
            continue
        text = re.sub(r'```.*?```|`[^`\n]*`', '', read(f), flags=re.S)
        for target in re.findall(r'\]\(([^)\s#]+)', text) + re.findall(r'(?:src|srcset)="([^"]+)"', text):
            if '://' not in target and not target.startswith('mailto:'):
                assert ((ROOT / f).parent / target).exists(), f'{f}: {target}'


@pytest.mark.parametrize('script', ['readme.py', 'record_html.py', 'render.py'])
def test_help_from_another_folder(tmp_path, script):
    run = subprocess.run([sys.executable, str(SKILL / 'scripts' / script), '--help'], cwd=tmp_path,
                         capture_output=True, timeout=30)
    assert run.returncode == 0, run.stderr
