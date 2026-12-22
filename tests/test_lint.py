# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
import json

import lint
import readme
from projects import NODE, make

GOOD = """# tidy-notes

Sorts a folder of notes by date and topic, and can undo it.

![A terminal runs the sort command and the notes move into month folders](docs/hero.gif)

## Install

```bash
npm install -g tidy-notes
```

## Usage

See [the changes](CHANGELOG.md), [install](#install) and [the site](https://example.org/).
`TODO` in inline code is fine, so is `robust`.
"""


def project(tmp_path, text):
    return make(tmp_path, {**NODE, 'docs/hero.gif': 'GIF89a', 'README.md': text}) / 'README.md'


def test_good_readme_has_no_problem(tmp_path, capsys):
    path = project(tmp_path, GOOD)
    assert lint.check(path) == []
    assert readme.main(['lint', str(path)]) == 0
    assert capsys.readouterr().out == 'README.md: ok\n'


PLANTED = {  # code: (line appended to the good README, level)
    'alt-missing': ('<img src="docs/hero.gif">', 'error'),
    'alt-lazy': ('![screenshot](docs/hero.gif)', 'hint'),
    'dead-link': ('[guide](docs/guide.md)', 'error'),
    'anchor': ('[top](#no-such-heading)', 'error'),
    'image-budget': ('![A very large picture of the notes folder](docs/big.gif)', 'error'),
    'version': ('![Version 1.0.0](https://img.shields.io/badge/version-1.0.0-green.svg)', 'error'),
    'hype': ('It is a seamless way to sort.', 'hint'),
    'em-dash': ('Sorting \u2014 done.', 'error'),
    'fence-language': ('```\nx\n```', 'hint'),
    'todo': ('<!-- TODO: say more -->', 'error'),
}


def test_each_planted_problem_is_found_once(tmp_path):
    text = GOOD
    lines = {}
    for code, (add, _) in PLANTED.items():
        text += '\n'
        lines[code] = text.count('\n') + 1
        text += add + '\n'
    path = project(tmp_path, text)
    (tmp_path / 'docs' / 'big.gif').write_bytes(b'0' * (5 * 1024 * 1024))
    found = lint.check(path)
    assert sorted(p['code'] for p in found) == sorted(PLANTED)
    for p in found:
        assert p['line'] == lines[p['code']] and p['level'] == PLANTED[p['code']][1] and p['fix'], p


def codes(tmp_path, text):
    return [p['code'] for p in lint.check(project(tmp_path, text))]


def test_first_screen_and_install(tmp_path):
    filler = 'word\n' * 100
    assert codes(tmp_path, '# x\n\n' + filler + GOOD) == ['first-picture', 'first-statement', 'install-low']
    assert codes(tmp_path, GOOD.replace('npm install -g tidy-notes', 'ls')) == ['install-missing']


def test_more_than_four_badges(tmp_path):
    badges = ''.join('![b%d](https://img.shields.io/badge/a-%d-blue.svg)\n' % (i, i) for i in range(5))
    assert codes(tmp_path, GOOD + badges) == ['badges']


def test_hints_only_exit_0_and_json(tmp_path, capsys):
    path = project(tmp_path, GOOD + '\nA robust tool.\n')
    assert readme.main(['lint', str(path), '--json']) == 0
    d = json.loads(capsys.readouterr().out)
    assert d['errors'] == 0 and d['hints'] == 1 and d['problems'][0]['code'] == 'hype'


def test_errors_exit_1_and_list_is_capped(tmp_path, capsys):
    path = project(tmp_path, GOOD + '\nTODO\n' * 30)
    assert readme.main(['lint', str(path)]) == 1
    out = capsys.readouterr().out
    assert 'and 10 more, --all to see them' in out and out.endswith('30 errors, 0 hints\n')
    assert readme.main(['lint', str(tmp_path / 'none.md')]) == 1


def test_install_command_in_an_indented_block(tmp_path):
    page = '# Tool\n\n![A tool sorts forty files into four folders](a.png)\n\nIt sorts your files for you.\n\n## Install\n\n%s\n'
    (tmp_path / 'a.png').write_bytes(b'x')
    for block in ('    git clone https://example.com/tool', '\tpip install tool', '```bash\nnpm install tool\n```'):
        (tmp_path / 'README.md').write_text(page % block, encoding='utf-8')
        assert not [p for p in lint.check(tmp_path / 'README.md') if p['code'] == 'install-missing'], block


def test_a_project_with_nothing_to_install_is_not_an_error(tmp_path):
    page = '# Tool\n\n![A tool sorts forty files into four folders](a.png)\n\nIt sorts your files for you.\n\n%s\n'
    (tmp_path / 'a.png').write_bytes(b'x')
    (tmp_path / 'README.md').write_text(page % '```bash\npython tidy.py ~/Downloads\n```', encoding='utf-8')
    found = [p for p in lint.check(tmp_path / 'README.md') if p['code'] == 'install-missing']
    assert [p['level'] for p in found] == ['hint']
    (tmp_path / 'README.md').write_text(page % 'Read on.', encoding='utf-8')
    found = [p for p in lint.check(tmp_path / 'README.md') if p['code'] == 'install-missing']
    assert [p['level'] for p in found] == ['error'] and 'installs or starts' in found[0]['fix']
