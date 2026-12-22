# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
import json
import re
import shutil
import subprocess
import sys

import pytest

from conftest import EXAMPLE, SKILL, example, small
import gifread
import readme
import scenes as S

SCRIPTS = SKILL / 'scripts'
needs_ffmpeg = pytest.mark.skipif(shutil.which('ffmpeg') is None, reason='ffmpeg is not on PATH')


def project(path, scenes, **top):
    path.mkdir(parents=True, exist_ok=True)
    (path / 'readme-scenes.json').write_text(json.dumps({**top, 'scenes': scenes}), encoding='utf-8')
    return path


def render(path, capsys, *args):
    code = readme.main(['render', '--config', str(path / 'readme-scenes.json'), '--json', *args])
    out = capsys.readouterr()
    assert code == 0, out.out + out.err
    return json.loads(out.out)


def test_config_checks():
    assert S.problems(EXAMPLE) == []
    bad = {'scenes': [{'name': 'x', 'template': 'hero', 'gif': 'x.gif', 'data': {}},
                      {'name': 'own', 'html': 'page.html', 'gif': 'own.gif', 'alt': 'short'}]}
    found = S.problems(bad)
    assert any('[0]' in p and 'title' in p for p in found) and not any('[0]' in p and 'alt' in p for p in found), found
    assert any('[1]' in p and 'alt' in p for p in found), found       # nobody else knows what your own page shows
    found = S.problems({**EXAMPLE, 'style': 'neon-unicorn'})
    assert any('neon-unicorn' in p and 'pixel' in p for p in found), found
    found = S.problems({'scenes': [dict(EXAMPLE['scenes'][0], style='nope')]})
    assert any('scenes[0]' in p and 'nope' in p for p in found), found
    for ok in ('pixel', 'none', None):
        assert S.problems({**EXAMPLE, 'style': ok}) == [], ok


def test_styles():
    assert len(S.STYLES) == 17
    css = S.SKINS.read_text(encoding='utf-8')
    assert set(re.findall(r'html\[data-style="([a-z]+)"\]\s*\{', css)) == set(S.STYLES)
    scene = EXAMPLE['scenes'][0]
    cfg = {'style': 'pixel', 'scenes': [scene, dict(scene, style='none'), dict(scene, style='clay')]}
    assert [S.pick_style(cfg, s) for s in cfg['scenes']] == ['pixel', None, 'clay']


def test_fill():
    for s in EXAMPLE['scenes']:
        plain = S.fill(s['template'], s['data'], 9)
        assert 'data-style' not in plain and 'id="skin"' not in plain
        styled = S.fill(s['template'], s['data'], 9, 'terminal')
        assert '<html data-style="terminal"' in styled and styled.count('<style id="skin">') == 1
        assert styled.split('</head>', 1)[1] == plain.split('</head>', 1)[1]
    assert '</head> stays' in S.fill('hero', {'title': '</head> stays'}, 9).replace('<\\/', '</')


def test_headline_spacing():
    for f in (S.TEMPLATE_DIR).glob('*.[hc]*'):
        for value in re.findall(r'(?:--h1-ls:|h1 \{[^}\n]*letter-spacing:|--h1-ls,)\s*-(\.\d+)em', f.read_text(encoding='utf-8')):
            assert float(value) <= 0.02, (f.name, value)


def test_command_line(tmp_path):
    def run(*args):
        return subprocess.run([sys.executable, *args], capture_output=True, text=True, encoding='utf-8',
                              cwd=tmp_path, timeout=60)
    assert run(str(SCRIPTS / 'readme.py'), '--version').stdout.strip() == readme.__version__
    for script in (['readme.py', 'render'], ['render.py']):
        got = run(str(SCRIPTS / script[0]), *script[1:], '--list-styles')
        assert got.returncode == 0 and all(k in got.stdout for k in S.STYLES), got.stderr
    got = run(str(SCRIPTS / 'readme.py'), 'render')
    assert got.returncode == 1 and 'readme-scenes.json' in got.stderr and 'Traceback' not in got.stderr


def test_cache_hit_and_miss(tmp_path, capsys):
    a, b = small(), small('before-after')
    path = project(tmp_path, [a, b])
    first = render(path, capsys)
    assert [r['skipped'] for r in first['scenes']] == [False, False]
    assert (path / '.readme/sheet.png').is_file() and (path / '.readme/.gitignore').is_file()
    assert [r['skipped'] for r in render(path, capsys)['scenes']] == [True, True]
    a['data']['title'] = 'How it really works'
    project(path, [a, b])
    assert [r['skipped'] for r in render(path, capsys)['scenes']] == [False, True]
    (path / b['gif']).write_bytes(b'touched')
    assert [r['skipped'] for r in render(path, capsys)['scenes']] == [True, False]


def test_two_renders_give_the_same_bytes(tmp_path, capsys):
    scenes = [small(), small('hero', seconds=4)]
    one, two = project(tmp_path / '1', scenes), project(tmp_path / '2', scenes)
    render(one, capsys)
    render(two, capsys)
    for s in scenes:
        assert (one / s['gif']).read_bytes() == (two / s['gif']).read_bytes(), s['name']
    got = gifread.read(one / scenes[0]['gif'])
    assert got['size'] == (1200, 660) and got['loop'] == 0 and sum(got['delays']) == 200


def test_style_dark_and_language(tmp_path, capsys):
    scene = small()
    lang = {'id': {'how-it-works': {'title': 'Cara kerjanya'}}}
    path = project(tmp_path, [scene], lang=lang)
    render(path, capsys, '--dark')
    light = (path / scene['gif']).read_bytes()
    dark = path / 'out' / 'how-it-works-dark.gif'
    assert dark.read_bytes() != light
    corner = gifread.read(dark, pixels=True)['frames'][0][:3]
    assert sum(corner) < 200, corner
    assert readme.main(['snippets', str(path), '--dark']) == 0 and '<picture>' in capsys.readouterr().out
    render(path, capsys, '--lang', 'id')
    assert (path / 'out' / 'id' / 'how-it-works.gif').read_bytes() != light
    assert (path / '.readme/sheet.id.png').is_file()
    project(path, [dict(scene, style='pixel')])
    render(path, capsys)
    assert (path / scene['gif']).read_bytes() != light


def test_size_budget(tmp_path, capsys):
    path = project(tmp_path, [small()])
    line = render(path, capsys, '--budget', '0.01')['scenes'][0]
    assert '64 colors' in line['line'] and 'px wide' in line['line'], line
    assert any('still over' in w for w in line['warnings']), line
    assert gifread.read(path / 'out' / 'how-it-works.gif')['size'][0] < 1200


PAGE = """<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff">
<div id="d" style="width:40px;height:40px;background:#c00"></div><img src="dot.svg" width="20">
<script>document.getElementById('d').animate([{marginLeft:'0px'},{marginLeft:'200px'}],
{duration:1000,fill:'both'})</script>"""


def custom(path, **over):
    path.mkdir(parents=True, exist_ok=True)
    (path / 'page.html').write_text(PAGE, encoding='utf-8')
    (path / 'dot.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="9" height="9">'
                                  '<rect width="9" height="9"/></svg>', encoding='utf-8')
    return dict({'name': 'mine', 'html': 'page.html', 'gif': 'mine.gif', 'w': 320, 'h': 120,
                 'seconds': 1, 'fps': 6, 'alt': 'A red square slides from the left edge to the middle.'}, **over)


def test_custom_page(tmp_path, capsys):
    path = project(tmp_path, [custom(tmp_path)])
    assert render(path, capsys)['scenes'][0]['warnings'] == []
    got = gifread.read(path / 'mine.gif')
    assert got['size'] == (320, 120) and len(got['delays']) == 6
    (path / 'dot.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding='utf-8')
    assert render(path, capsys)['scenes'][0]['skipped'] is False


def test_record_html(tmp_path):
    custom(tmp_path)

    def run(*args):
        got = subprocess.run([sys.executable, str(SCRIPTS / 'record_html.py'), 'page.html', *args,
                              '--w', '320', '--h', '120', '--dur', '1', '--fps', '6'],
                             capture_output=True, text=True, encoding='utf-8', cwd=tmp_path, timeout=90)
        assert got.returncode == 0, got.stdout + got.stderr
    run('rec.gif')
    assert gifread.read(tmp_path / 'rec.gif')['size'] == (320, 120)
    run('rec.png')
    assert (tmp_path / 'rec.png').read_bytes()[:8] == b'\x89PNG\r\n\x1a\n'


@needs_ffmpeg
def test_webp_mp4_and_ffmpeg_gif(tmp_path, capsys):
    scene = custom(tmp_path, webp='mine.webp', mp4='mine.mp4')
    path = project(tmp_path, [scene])
    render(path, capsys, '--encoder', 'ffmpeg')
    assert (path / 'mine.webp').read_bytes()[8:12] == b'WEBP'
    assert (path / 'mine.mp4').read_bytes()[4:8] == b'ftyp'
    assert gifread.read(path / 'mine.gif')['loop'] == 0


def test_a_long_typed_prompt_breaks_between_words(tmp_path, capsys):
    prompt = 'python3 scripts/voiceprint.py check --profile profile.json --file examples/draft.md'
    hero = {'name': 'hero', 'template': 'hero', 'still': 'hero.png', 'data': {
        'title': 'Drafts that sound like **you**', 'prompt': prompt, 'lines': [{'out': 'FAIL  Length 298 characters'}],
        'result': {'title': 'Held back', 'items': ['Too long for you']}}}
    pain = {'name': 'pain', 'template': 'before-after', 'still': 'pain.png', 'data': {
        'title': 'By hand', 'before': [{'tag': 'late', 'text': 'It takes an hour'}], 'after': ['It takes a minute'], 'prompt': prompt}}
    (tmp_path / 'readme-scenes.json').write_text(json.dumps({'scenes': [hero, pain]}), encoding='utf-8')
    got = render(tmp_path, capsys)
    assert [s['warnings'] for s in got['scenes']] == [[], []]
    page = S.fill('hero', S.scene_data({}, hero, tmp_path), 9)
    assert 'typedRows' in page and 'object Object' not in page
