# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
import json

import pytest

import init
import lint
import readme
import scenes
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
    # nothing but the work left for the writer: TODOs and pictures not rendered yet
    assert {p['code'] for p in lint.check(draft)} <= {'todo', 'dead-link'}


@pytest.mark.parametrize('kind', init.TYPES)
def test_every_type_and_style(tmp_path, kind):
    make(tmp_path, PROJECTS['node'])
    assert readme.main(['init', str(tmp_path), '--type', kind, '--style', 'clay']) == 0
    cfg = load(tmp_path)
    assert cfg['style'] == 'clay' and scenes.problems(cfg) == []
    assert all(s['template'] in scenes.TEMPLATES for s in cfg['scenes'])


def test_new_templates_are_used_when_they_exist(monkeypatch):
    for name in ('terminal', 'social', 'numbers'):
        monkeypatch.setitem(scenes.TEMPLATES, name, {'size': (10, 10), 'seconds': 1, 'need': []})
    assert init.scene_names('cli') == ['hero', 'terminal', 'how-it-works', 'social']
    assert init.scene_names('service') == ['hero', 'how-it-works', 'numbers', 'social']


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
