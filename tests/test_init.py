# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
import json
import os
import re

import pytest

import init
import lint
import readme
import scenes
from fixtures import png
from projects import PROJECTS, make

KINDS = {'node': 'cli', 'python': 'cli', 'rust': 'cli', 'skill': 'skill'}


def load(root):
    return json.loads((root / 'readme-scenes.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('project', sorted(PROJECTS))
def test_init_writes_a_valid_config_and_draft(tmp_path, project):
    make(tmp_path, PROJECTS[project])
    assert readme.main(['init', str(tmp_path)]) == 0
    cfg = load(tmp_path)
    assert scenes.problems(cfg) == []
    assert [s['name'] for s in cfg['scenes']] == init.scene_names(KINDS[project])
    draft = tmp_path / 'README.draft.md'
    text = draft.read_text(encoding='utf-8')
    heads = [s for s in text.splitlines() if s.startswith('## ')]
    assert heads.index('## Sound familiar?') < heads.index('## How it works') < heads.index('## Install')
    # nothing but the work left: TODOs for the writer, pictures and alt text for `build`
    assert {p['code'] for p in lint.check(draft)} <= {'todo', 'dead-link', 'alt-missing'}


@pytest.mark.parametrize('kind', init.TYPES)
def test_every_type_and_style(tmp_path, kind):
    make(tmp_path, PROJECTS['node'])
    assert readme.main(['init', str(tmp_path), '--type', kind, '--style', 'clay']) == 0
    cfg = load(tmp_path)
    assert cfg['style'] == 'clay' and scenes.problems(cfg) == []
    assert all(s['template'] in scenes.TEMPLATES for s in cfg['scenes'])


SCENES = {
    'cli': ['hero', 'terminal', 'how-it-works', 'social'],
    'library': ['hero', 'code', 'how-it-works', 'social'],
    'app': ['hero', 'tour', 'compare', 'social'],
    'service': ['hero', 'diagram', 'numbers', 'social'],
    'skill': ['hero', 'before-after', 'how-it-works', 'social'],
    'course': ['hero', 'how-it-works', 'numbers', 'social'],
    'template': ['hero', 'tour', 'before-after', 'social'],
}


def fill(value, shot, key=None):
    """Every TODO replaced by a sample value of the right kind."""
    if isinstance(value, dict):
        return {k: fill(v, shot, k) for k, v in value.items()}
    if isinstance(value, list):
        return [fill(v, shot, key) for v in value]
    if not isinstance(value, str) or 'TODO' not in value:
        return value
    if key == 'value':
        return 12
    if key == 'image':
        return shot
    if key == 'alt':
        return 'A made-up picture that shows the project from its first step to its last one.'
    return 'sample text'


@pytest.mark.parametrize('kind', init.TYPES)
def test_filled_config_is_accepted(tmp_path, kind):
    make(tmp_path, PROJECTS['node'])
    assert readme.main(['init', str(tmp_path), '--type', kind]) == 0
    shot = png(tmp_path / 'shot.png', 160, 100)
    cfg = fill(load(tmp_path), shot)
    assert [s['name'] for s in cfg['scenes']] == SCENES[kind] == init.scene_names(kind)
    assert 'TODO' not in json.dumps(cfg) and scenes.problems(cfg) == []
    for s in cfg['scenes']:
        scenes.scene_data(cfg, s, tmp_path)   # reads the inputs, as render does


def test_filled_config_renders(tmp_path, capsys):
    make(tmp_path, PROJECTS['node'])
    assert readme.main(['init', str(tmp_path), '--type', 'app']) == 0
    cfg = fill(load(tmp_path), png(tmp_path / 'shot.png', 160, 100))
    for s in cfg['scenes']:
        s.update(fps=4, seconds=2)
    (tmp_path / 'readme-scenes.json').write_text(json.dumps(cfg), encoding='utf-8')
    capsys.readouterr()
    assert readme.main(['render', '--config', str(tmp_path / 'readme-scenes.json')]) == 0
    out = capsys.readouterr().out
    assert 'Social preview' in out and '!' not in out
    assert not (tmp_path / 'docs' / 'social.gif').exists() and (tmp_path / 'docs' / 'social.png').is_file()
    capsys.readouterr()
    assert readme.main(['snippets', str(tmp_path)]) == 0 and 'social' not in capsys.readouterr().out


def test_never_overwrites_without_force(tmp_path, capsys):
    make(tmp_path, {**PROJECTS['python'], 'README.draft.md': 'mine\n'})
    assert readme.main(['init', str(tmp_path)]) == 0
    assert (tmp_path / 'README.draft.md').read_text(encoding='utf-8') == 'mine\n'
    assert 'kept: README.draft.md' in capsys.readouterr().out
    (tmp_path / 'readme-scenes.json').write_text('{}', encoding='utf-8')
    assert readme.main(['init', str(tmp_path)]) == 1
    assert load(tmp_path) == {} and '--force' in capsys.readouterr().err
    assert readme.main(['init', str(tmp_path), '--force']) == 0
    assert load(tmp_path)['scenes']
    assert readme.main(['init', str(tmp_path), '--style', 'nope']) == 1


OLD = """<p align="center"><img src="logo.png" alt="Logo of the small cash desk"></p>

# Kasir Kecil: for one shop

A cash desk for one small shop, on an old laptop.

## Requirements

Python 3.9.

## Pakai

```bash
# a comment, not a heading
python kasir.py --toko "Warung"
```

### When the printer stops

Pull the plug.

## How it works

It writes to `kasir.db`.

## Lisensi

MIT
"""


def test_the_old_readme_is_in_the_draft(tmp_path, capsys):
    make(tmp_path, {'README.md': OLD, 'kasir.py': 'import argparse\nargparse.ArgumentParser().add_argument("--toko")\n'})
    assert readme.main(['init', str(tmp_path)]) == 0
    said = capsys.readouterr().out
    assert 'its sections (4) are in the draft' in said
    text = (tmp_path / 'README.draft.md').read_text(encoding='utf-8')
    kept = [s for s in OLD.splitlines() if s.strip()]
    lines = text.splitlines()
    assert [s for s in kept if s not in lines] == []       # nothing the README says is lost
    assert '# Kasir Kecil: for one shop' in lines and lines.count('## How it works') == 1
    order = [lines.index(s) for s in ('## How it works', '![](docs/how-it-works.gif)', 'It writes to `kasir.db`.',
                                      '## Install', '## Pakai', 'Pull the plug.', '## Requirements', '## Lisensi')]
    assert order == sorted(order)
    assert '## Quick start' not in lines and '## Licence' not in lines   # it has its own
    cfg = load(tmp_path)
    assert cfg['scenes'][0]['data']['eyebrow'] == 'Kasir Kecil'


def test_a_readme_without_headings_stays_whole(tmp_path):
    make(tmp_path, {'README.md': 'Just one paragraph with a few plain words.\n\nAnd a second one.\n', 'a.py': 'x = 1\n'})
    assert readme.main(['init', str(tmp_path)]) == 0
    text = (tmp_path / 'README.draft.md').read_text(encoding='utf-8')
    assert 'Just one paragraph with a few plain words.\n\nAnd a second one.\n' in text


def test_printed_commands_work_from_any_folder(tmp_path, capsys):
    assert readme.main(['init', str(tmp_path / 'nope')]) == 1
    assert readme.main(['facts', str(tmp_path / 'nope')]) == 1
    assert readme.main(['lint', str(tmp_path / 'nope.md')]) == 1
    said = capsys.readouterr().err
    paths = re.findall(r'python "([^"]+)"', said)
    assert len(paths) == 3 and all(os.path.isfile(p) for p in paths)
    assert 'python readme.py' not in said
