# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""`readme.py build`: one step from the two files to a checked README."""
import json

import pytest

from conftest import small
import readme
import readme_text

ALT = 'A robot walks from the left edge to a door, opens it and waves at the reader.'
HEAD = '# parcel-kit\n\nShips a parcel from your terminal, for people who hate post offices.\n\n'
TAIL = '\n## Install\n\n```bash\nnpm install -g parcel-kit\n```\n'


def fill(text, tmp_path, before=None, **scene):
    (tmp_path / 'docs').mkdir(exist_ok=True)
    scenes = {'hero': dict({'files': [tmp_path / 'docs/hero.gif', tmp_path / 'docs/hero.png'], 'alt': ALT}, **scene)}
    return readme_text.fill(text, tmp_path, scenes, before)


@pytest.mark.parametrize('line, want', [
    ('![](docs/hero.gif)', f'![{ALT}](docs/hero.gif)'),
    ('![TODO: alt](./docs/hero.gif)', f'![{ALT}](./docs/hero.gif)'),
    ('[![](docs/hero.png)](https://example.com)', f'[![{ALT}](docs/hero.png)](https://example.com)'),
    ('<img src="docs/hero.gif" width="600">', f'<img alt="{ALT}" src="docs/hero.gif" width="600">'),
    ("<img width='9' alt='' src='docs/hero.gif'>", f"<img width='9' alt=\"{ALT}\" src='docs/hero.gif'>"),
])
def test_empty_alt_is_filled(tmp_path, line, want):
    assert fill(line, tmp_path) == (want, ['hero'], [])


@pytest.mark.parametrize('line', [
    '![Words somebody wrote by hand](docs/hero.gif)', '<img alt="By hand" src="docs/hero.gif">',
    f'![{ALT}](docs/hero.gif)'])
def test_a_written_alt_stays(tmp_path, line):
    assert fill(line, tmp_path) == (line, [], [])


def test_the_alt_of_the_last_build_is_replaced(tmp_path):
    old = 'What it said [before]'
    text = '![What it said (before)](docs/hero.gif)'
    assert fill(text, tmp_path, {'hero': old})[0] == f'![{ALT}](docs/hero.gif)'


def test_code_blocks_and_other_pictures_are_left_alone(tmp_path):
    text = '```markdown\n![](docs/hero.gif)\n```\n![](docs/other.gif) ![](https://example.com/docs/hero.gif)\n'
    assert fill(text, tmp_path) == (text, [], ['hero'])


def test_brackets_in_the_alt_cannot_end_the_picture(tmp_path):
    got = fill('![](docs/hero.gif)', tmp_path, alt='A list [three rows] appears, one row at a time, then "done".')[0]
    assert got == '![A list (three rows) appears, one row at a time, then "done".](docs/hero.gif)'


def test_find_goes_up_to_the_repository(tmp_path):
    base = tmp_path / 'repo' / 'docs' / 'src'
    base.mkdir(parents=True)
    (tmp_path / 'README.md').write_text('outside', encoding='utf-8')
    (tmp_path / 'repo' / '.git').mkdir()
    assert readme_text.find(base) is None
    (tmp_path / 'repo' / 'readme.md').write_text('inside', encoding='utf-8')
    assert readme_text.find(base).read_text(encoding='utf-8') == 'inside'


def project(path, scenes, text=None):
    (path / 'docs').mkdir(exist_ok=True)
    (path / 'readme-scenes.json').write_text(json.dumps({'scenes': scenes}), encoding='utf-8')
    if text:
        (path / 'README.md').write_bytes(text.encode('utf-8'))
    return path


def build(path, capsys, *args):
    code = readme.main(['build', str(path), *args])
    return code, capsys.readouterr().out


def test_build_from_two_files(tmp_path, capsys):
    how = small()
    path = project(tmp_path, [how], HEAD + '![](out/how-it-works.gif)\n' + TAIL)
    code, out = build(path, capsys)
    text = (path / 'README.md').read_text(encoding='utf-8')
    assert code == 0 and 'README.md: ok' in out and 'alt text written for how-it-works' in out, out
    assert f'![{how["alt"]}](out/how-it-works.gif)' in text
    assert (path / '.readme/sheet.png').is_file() and (path / '.readme/.gitignore').read_text() == '*\n'
    assert sorted(p.name for p in path.iterdir()) == ['.readme', 'README.md', 'docs', 'out', 'readme-scenes.json']

    code, again = build(path, capsys)
    assert code == 0 and 'unchanged' in again and 'alt text' not in again, again
    how['alt'] = 'Three steps light up one after the other, and the third one shows the finished README.'
    project(path, [how])
    code, out = build(path, capsys, '--dark')
    text = (path / 'README.md').read_text(encoding='utf-8')
    assert code == 0 and how['alt'] in text and 'srcset="out/how-it-works-dark.gif"' in text, out


def test_build_says_what_is_left_to_do(tmp_path, capsys):
    path = project(tmp_path, [small()])
    code, out = build(path, capsys)
    assert code == 1 and 'no README at' in out and '![](docs/NAME.gif)' in out, out
    (path / 'README.md').write_bytes((HEAD + 'TODO\n' + TAIL).replace('\n', '\r\n').encode('utf-8'))
    code, out = build(path, capsys, '--json')
    got = json.loads(out)
    assert code == 1 and not got['ok'] and got['notes'] == [
        'how-it-works is not in README.md: add ![](out/how-it-works.gif) where it belongs']
    assert {p['code'] for p in got['problems']} == {'first-picture', 'todo'}
    (path / 'README.md').write_bytes((HEAD + '![](out/how-it-works.gif)\n' + TAIL).replace('\n', '\r\n').encode('utf-8'))
    code, out = build(path, capsys)
    raw = (path / 'README.md').read_bytes()
    assert code == 0 and raw.count(b'\r\n') == raw.count(b'\n'), out
