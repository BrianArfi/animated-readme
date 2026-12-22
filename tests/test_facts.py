# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
import json
import re
import time

import pytest

import facts
import readme
from projects import NODE, PROJECTS, make


def values(d, key):
    return [x['value'] for x in d[key]]


def test_node(tmp_path):
    d = facts.collect(make(tmp_path, NODE))
    assert d['name'] == {'value': 'tidy-notes', 'at': 'package.json:2'}
    assert d['version']['value'] == '1.2.0' and d['license']['value'] == 'MIT'
    assert d['repo']['value'] == 'example-org/tidy-notes'
    assert 'npm install -g tidy-notes' in values(d, 'install')
    assert values(d, 'commands') == ['sort', 'undo']
    assert d['flags'] == [{'value': '--dry-run', 'at': 'src/cli.js:3'}]
    assert [x['at'] for x in d['changelog']] == ['CHANGELOG.md:3', 'CHANGELOG.md:7', 'CHANGELOG.md:11']
    assert d['examples'] == ['examples/basic.sh']
    assert d['readme']['headings'][1] == {'title': 'Usage', 'level': 2, 'line': 5, 'words': 7}
    assert 'install section in README' in d['missing'] and 'LICENSE file' in d['missing']


def test_python(tmp_path):
    d = facts.collect(make(tmp_path, PROJECTS['python']))
    assert d['name']['value'] == 'pantry-list' and d['license']['value'] == 'Apache-2.0'
    assert d['version'] == {'value': '0.3.1', 'at': 'pyproject.toml:3'}
    assert 'pip install pantry-list' in values(d, 'install')
    assert 'pantry -> pantry.cli:main' in values(d, 'entry')
    assert {'plan', 'shop-list'} <= set(values(d, 'commands'))
    assert {'--days', '--verbose'} <= set(values(d, 'flags'))


def test_rust(tmp_path):
    d = facts.collect(make(tmp_path, PROJECTS['rust']))
    assert d['name']['value'] == 'loglens' and d['version']['value'] == '2.0.0'
    assert 'cargo install loglens' in values(d, 'install')
    assert set(values(d, 'flags')) == {'--max-lines', '--since'}
    assert values(d, 'commands') == ['group', 'tail-file']


def test_skill(tmp_path):
    d = facts.collect(make(tmp_path, PROJECTS['skill']))
    assert values(d, 'install') == ['claude plugin install recipe-cards --marketplace example-org/recipe-cards',
                                    'npx skills add example-org/recipe-cards']
    assert values(d, 'entry') == ['skill recipe-cards']


def test_other_manifests(tmp_path):
    d = facts.collect(make(tmp_path, {
        'go.mod': 'module github.com/example-org/portmap\n', 'cmd/portmap/main.go': 'package main\n',
        'Dockerfile': 'FROM alpine\nEXPOSE 80\n', 'Makefile': 'install:\n\techo\n',
        'setup.cfg': '[flake8]\nmax-line-length = 100\n'}))
    assert values(d, 'install') == ['go install github.com/example-org/portmap/cmd/portmap@latest',
                                    'docker build -t portmap .', 'make install']


def test_broken_manifest_and_empty_folder(tmp_path):
    d = facts.collect(make(tmp_path, {'package.json': '{oops'}))
    assert d['name']['value'] == tmp_path.name and 'README.md' in d['missing']


def test_command_output_is_short(tmp_path, capsys):
    many = 'import argparse\n' + ''.join("p.add_argument('--option-number-%d')\n" % i for i in range(300))
    make(tmp_path, {'cli.py': many, 'README.md': ''.join('## Heading %d\n' % i for i in range(200))})
    assert readme.main(['facts', str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert len(out) <= facts.LIMIT + 1 and 'and 280 more' in out and 'missing:' in out
    readme.main(['facts', str(tmp_path), '--json'])
    d = json.loads(capsys.readouterr().out)
    assert len(d['flags']) == 20 and d['flags_more'] == 280
    assert readme.main(['facts', str(tmp_path / 'nope')]) == 1


def test_read_adds_the_openings_that_matter(tmp_path, capsys):
    make(tmp_path, {**PROJECTS['python'], 'README.md': '# old\n\nThe old text of this README.\n',
                    'docs/zebra.md': 'Last by name.\n', 'docs/how-it-works.md': '# How it works\n\nIt walks.\n',
                    'CHANGELOG.md': '# Changes\n\n## [1.2.0]\n\n- Added the walk.\n' + '- more\n' * 900})
    assert readme.main(['facts', '--read', str(tmp_path)]) == 0
    out = capsys.readouterr().out
    parts = re.findall(r'^=== (\S+), lines (\d+) to (\d+) of (\d+)$', out, re.M)
    names = [p[0] for p in parts]
    assert names[:3] == ['README.md', 'docs/how-it-works.md', 'docs/zebra.md'] and 'CHANGELOG.md' in names, parts
    assert 'The old text of this README.' in out and 'It walks.' in out and '- Added the walk.' in out
    assert len(out) < facts.LIMIT + facts.READ + 1500
    plain = readme.main(['facts', str(tmp_path)]) or capsys.readouterr().out
    assert '===' not in plain


@pytest.mark.parametrize('text, lines', [
    ('#!/usr/bin/env python3\n"""One line."""\nimport x\n', (2, 2)),
    ('"""Two\nlines."""\nimport x\n', (1, 2)),
    ("'use strict';\n/**\n * What it does.\n */\nconst a = 1\n", (2, 4)),
    ('//! A crate.\n//! More.\nuse std::io;\n', (1, 2)),
    ('import x\n', (1, 0)), ('', (1, 0))])
def test_head_comment(text, lines):
    assert facts.head_comment(text.splitlines()) == lines


def test_fast_on_5000_files(tmp_path):
    for i in range(50):
        make(tmp_path, {'pkg%d/m%d.py' % (i, j): 'x = 1\n' for j in range(100)})
    facts.collect(tmp_path)  # warm the file system cache
    start = time.perf_counter()
    d = facts.collect(tmp_path)
    took = time.perf_counter() - start
    print('facts on 5000 files: %.2f s' % took)
    assert d['languages'][0]['name'] == 'Python'
    if took >= 5:                                        # usually 0.3 s; a busy computer is no failure
        pytest.fail('took %.2f s' % took)
