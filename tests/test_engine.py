# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
import base64

from conftest import engine, example
from fixtures import fixture
import gifread
import scenes as S

FLAT = """<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:#F1F3EE}
div{position:absolute;top:10px;width:40px;height:40px;background:#0D453E}
i{position:absolute;left:100px;top:60px;width:30px;height:30px;background:#C8F751}</style>
<div id="d"></div><i></i><script>document.getElementById('d').animate(
[{left:'0px'},{left:'120px'}],{duration:1000,easing:'steps(4,end)',fill:'both'})</script>"""


def px(frame, width, x, y):
    at = (y * width + x) * 3
    return tuple(frame[at:at + 3])


def test_built_in_gif(browser, tmp_path):
    page = tmp_path / 'flat.html'
    page.write_text(FLAT, encoding='utf-8')
    shooter = engine.Shooter(browser, page, 160, 100)
    n, _, how = engine.write_animation(shooter, tmp_path / 'f.gif', 1.5, fps=8, hold=0.5)
    shooter.close()
    got = gifread.read(tmp_path / 'f.gif', pixels=True)
    assert (how, n) == ('built-in', 12)
    assert got['size'] == (160, 100) and got['loop'] == 0
    assert sum(got['delays']) == 200                      # 1.5 s of frames plus 0.5 s hold
    assert len(got['frames']) == 5                        # equal neighbours are one frame
    first, last = got['frames'][0], got['frames'][-1]
    assert px(first, 160, 5, 20) == (0x0D, 0x45, 0x3E)
    assert px(first, 160, 110, 70) == (0xC8, 0xF7, 0x51)
    assert px(first, 160, 80, 5) == (0xF1, 0xF3, 0xEE)
    assert px(last, 160, 125, 20) == (0x0D, 0x45, 0x3E)
    assert px(last, 160, 5, 20) == (0xF1, 0xF3, 0xEE)


DIFFER = """(a, b) => Promise.all([a, b].map(s => { const i = new Image(); i.src = 'data:image/png;base64,' + s;
return i.decode().then(() => { const c = new OffscreenCanvas(i.width, i.height).getContext('2d');
c.drawImage(i, 0, 0); return c.getImageData(0, 0, i.width, i.height).data; }); })).then(([p, q]) => {
let n = 0; for (let k = 0; k < p.length; k += 4)
if (Math.max(Math.abs(p[k] - q[k]), Math.abs(p[k+1] - q[k+1]), Math.abs(p[k+2] - q[k+2])) > 48) n++;
return n / (p.length / 4); })"""


def test_dedupe_equals_full_capture(browser, tmp_path):
    scene = example('how-it-works')
    page = tmp_path / 'p.html'
    data = S.scene_data({}, scene, tmp_path)
    dur = S.seconds_for(scene, data)
    page.write_text(S.fill('how-it-works', data, dur), encoding='utf-8')
    times = engine.frame_times(dur, 5)
    one = engine.Shooter(browser, page, 1200, 660)
    two = engine.Shooter(browser, page, 1200, 660)
    short = one.frames(times)
    full = two.frames(times, dedupe=False)
    assert one.captured < two.captured == len(times)
    tab = one.tab()
    pairs = {(a, b) for a, b in zip(short, full) if a != b}
    worst = max((tab.eval(DIFFER, base64.b64encode(a).decode(), base64.b64encode(b).decode())
                 for a, b in pairs), default=0)
    one.close()
    two.close()
    assert worst < 0.002, worst            # only text edges may be drawn differently


def test_every_template_in_every_style(browser, tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    jobs = []
    for name in S.TEMPLATES:
        scene = fixture(name, tmp_path)
        for scheme in (None, 'dark'):
            data = S.scene_data({}, scene, tmp_path, dark=bool(scheme))
            dur = S.seconds_for(scene, data)
            for style in (None, *S.STYLES):
                page = tmp_path / f'{name}-{style}-{scheme}.html'
                page.write_text(S.fill(name, data, dur, style, dark=bool(scheme)), encoding='utf-8')
                jobs.append((f'{name} {style} {scheme}', page, *S.TEMPLATES[name]['size'], dur, scheme))

    def check(job):
        label, page, w, h, dur, scheme = job
        shooter = engine.Shooter(browser, page, w, h, scheme=scheme)
        try:
            return [f'{label}: {line}' for line in shooter.check(engine.moments(dur))]
        finally:
            shooter.close()

    with ThreadPoolExecutor(4) as pool:
        found = [line for lines in pool.map(check, jobs) for line in lines]
    assert len(jobs) == len(S.TEMPLATES) * 36
    assert not found, '\n'.join(found)


def test_a_highlighted_step_reads_well_in_every_style(browser, tmp_path):
    """Any of four steps may be the highlighted one, and a style may colour the steps by their place in the row."""
    from concurrent.futures import ThreadPoolExecutor
    w, h = S.TEMPLATES['how-it-works']['size']
    jobs = []
    for at in range(4):
        steps = [{'title': 'Step %d' % (n + 1), 'items': ['A line of text', 'One more line'], 'highlight': n == at}
                 for n in range(4)]
        scene = {'template': 'how-it-works', 'data': {'title': 'Four steps', 'steps': steps, 'loop': 'And again'}}
        for style in (None, 'dark', *S.STYLES):
            page = tmp_path / f'{style}-{at}.html'
            page.write_text(S.fill('how-it-works', scene['data'], 12, None if style == 'dark' else style,
                                   dark=style == 'dark'), encoding='utf-8')
            jobs.append((f'{style}, step {at + 1}', page))

    def check(job):
        shooter = engine.Shooter(browser, job[1], w, h)
        try:
            return [f'{job[0]}: {line}' for line in shooter.check(engine.moments(12))]
        finally:
            shooter.close()

    with ThreadPoolExecutor(4) as pool:
        found = [line for lines in pool.map(check, jobs) for line in lines]
    assert not found, '\n'.join(found)


def test_checker_reports_real_problems(browser, tmp_path):
    page = tmp_path / 'bad.html'
    page.write_text('<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff">'
                    '<div style="width:50px;overflow:hidden;white-space:nowrap">a long line that is cut</div>'
                    '<p style="color:#eee">pale words</p>', encoding='utf-8')
    shooter = engine.Shooter(browser, page, 300, 100)
    found = ' | '.join(shooter.check([0]))
    shooter.close()
    assert 'cut off' in found and 'low contrast' in found, found
