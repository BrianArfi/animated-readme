#!/usr/bin/env python3
# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""readme.py: the animations of a README, rendered from readme-scenes.json.

    readme.py facts --read [DIR]        what a README writer needs, with file and line
    readme.py build [PATH]              render the scenes, write their alt text into README.md, check it
    readme.py render [PATH] [--only NAME] [--force] [--dark] [--lang id]     only render
    readme.py lint [README.md]          only check
    readme.py init [DIR]                a scene file and a README draft to fill in
    readme.py snippets [PATH]           the image lines, with alt text

PATH is the scene file or its folder (default: here). A scene that did not change is skipped. The
folder .readme next to the scene file holds the contact sheet and the cache; git ignores it.
No network is used. Exit codes: 0 done (text warnings included), 1 something to fix, 2 bad command.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scenes as S  # noqa: E402
import facts  # noqa: E402
from describe import describe  # noqa: E402
import lint  # noqa: E402
import init  # noqa: E402
import readme_text  # noqa: E402

__version__ = '1.0.0'
BUDGET_MB = 4.0
WORK = '.readme'          # contact sheet and cache, next to the scene file; it ignores itself in git
CACHE = WORK + '/cache.json'


class Problem(Exception):
    """Something the person can fix. The message says how."""


def load(path):
    path = Path(path).resolve()
    if path.is_dir():
        path = path / 'readme-scenes.json'
    if not path.exists():
        raise Problem(f'No scene file at {path}. Write readme-scenes.json there, or name the right path.')
    try:
        cfg = json.loads(path.read_text(encoding='utf-8-sig'))
    except json.JSONDecodeError as exc:
        raise Problem(f'{path.name} line {exc.lineno}: {exc.msg}. Fix the JSON and run again.')
    cfg = S.shaped(cfg)
    issues = S.problems(cfg)
    if issues:
        raise Problem('Fix these first:\n' + '\n'.join('  - ' + p for p in issues))
    return cfg, path.parent


def localized(cfg, lang):
    """The scenes of one language. One without an alt text gets it from the words on the picture."""
    try:
        cfg = S.localize(cfg, lang)
    except ValueError as exc:
        raise Problem(str(exc))
    return {**cfg, 'scenes': [s if (s.get('alt') or '').strip() or s.get('template') not in S.TEMPLATES
                              else {**s, 'alt': describe(s, lang or cfg.get('language'))} for s in cfg['scenes']]}


def dark_name(path):
    p = Path(path)
    return (p.parent / (p.stem + '-dark' + p.suffix)).as_posix()


def wants_dark(scene, flag):
    return bool(flag or scene.get('dark'))


def snippets_text(cfg, dark=False):
    out = []
    for s in cfg['scenes']:
        if S.TEMPLATES.get(s.get('template'), {}).get('still_only'):
            continue                       # uploaded in the repository settings, not pasted in the README
        alt = ' '.join(s['alt'].split()).replace(']', ')')
        main = s.get('gif') or s.get('webp')
        if not main:                       # GitHub does not show a video from a repo path as an image
            main = s.get('still') or s.get('mp4')
        if wants_dark(s, dark) and (s.get('gif') or s.get('webp')):
            quoted = alt.replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;')
            out.append(f'<!-- {s["name"]} -->\n<picture>\n'
                       f'  <source media="(prefers-color-scheme: dark)" srcset="{dark_name(main)}">\n'
                       f'  <img alt="{quoted}" src="{main}">\n</picture>\n')
        else:
            out.append(f'<!-- {s["name"]} -->\n![{alt}]({main})\n')
    return '\n'.join(out)


def work_folder(base):
    folder = base / WORK
    if not folder.is_dir():
        folder.mkdir()
        (folder / '.gitignore').write_bytes(b'*\n')
    return folder


# ------------------------------------------------------------------ planning: what to render

def sha(data):
    return hashlib.sha256(data).hexdigest()


def engine_stamp():
    return sha(b''.join((HERE / n).read_bytes() for n in ('engine.py', 'chrome.py'))
               + (S.SKILL / 'assets' / 'gifenc.js').read_bytes()) + __version__


def plan_jobs(cfg, base, work, a):
    """One job per scene, two when it also has a dark version."""
    jobs, stamp = [], engine_stamp()
    encoder = a.encoder
    if encoder == 'auto':
        encoder = 'built-in'
    for s in cfg['scenes']:
        if a.only and s['name'] not in a.only:
            continue
        for dark in (False, True) if wants_dark(s, a.dark) else (False,):
            name = s['name'] + ('-dark' if dark else '')
            job = {'name': name, 'scene': s['name'], 'encoder': encoder}
            t = s.get('template')
            if t in S.TEMPLATES:
                try:
                    data = S.scene_data(cfg, s, base, dark)
                except (OSError, ValueError, KeyError) as exc:
                    raise Problem(f'{s["name"]}: cannot read its input: {exc}')
                w, h = S.TEMPLATES[t]['size']
                dur = S.seconds_for(s, data)
                page = work / (name + '.html')
                text = S.fill(t, data, dur, S.pick_style(cfg, s), dark, a.lang)
                page.write_bytes(text.encode('utf-8'))
                content = [sha(text.encode('utf-8'))]
            else:
                w, h, dur = 1200, 600, S.seconds_for(s, {})
                page = (base / s['html']).resolve()
                if not page.is_file():
                    raise Problem(f'{s["name"]}: no such page {page}. Fix "html" in the config.')
                content = [sha(page.read_bytes()), S.local_refs(page), 'dark' if dark else '']
            w, h = int(s.get('w', w)), int(s.get('h', h))
            outputs = {f: (dark_name(s[f]) if dark else s[f]) for f in (*S.FORMATS, 'still') if s.get(f)}
            job.update(still_scale=S.TEMPLATES.get(t, {}).get('still_scale', 2.0), upload=S.TEMPLATES.get(t, {}).get('still_only', False),
                       page=page, w=w, h=h, dur=dur, fps=s.get('fps', 12), scale=s.get('scale', 1.0),
                       colors=int(s.get('colors', 128)), hold=float(s.get('hold', 0.0)),
                       budget=float(a.budget or s.get('budget_mb') or cfg.get('budget_mb') or BUDGET_MB),
                       still_at=float(s.get('still_at', dur - 0.8 if S.TEMPLATES.get(t, {}).get('still_end') else dur * 0.75)), outputs=outputs, dark=dark)
            job['key'] = sha(json.dumps([stamp, content, w, h, dur, job['fps'], job['scale'], job['colors'],
                                         job['hold'], job['budget'], job['still_at'], outputs, encoder],
                                        sort_keys=True).encode('utf-8'))
            job['id'] = (a.lang + '/' if a.lang else '') + name
            jobs.append(job)
    return jobs


def unchanged(job, entry, base):
    if not entry or entry.get('key') != job['key']:
        return False
    if not (base / WORK / (job['id'] + '.jpg')).is_file():
        return False
    for rel in job['outputs'].values():
        f = base / rel
        if not f.is_file() or entry.get('files', {}).get(rel) != sha(f.read_bytes()):
            return False
    return True


# ------------------------------------------------------------------ rendering

def render_job(job, browser, base):
    import engine
    start = time.time()
    shooter = engine.Shooter(browser, job['page'], job['w'], job['h'], job['scale'],
                             workers=min(4, os.cpu_count() or 2), scheme='dark' if job['dark'] else None)
    try:
        parts, warnings, main_fps = [], [], job['fps']
        for fmt in S.FORMATS:
            rel = job['outputs'].get(fmt)
            if not rel:
                continue
            out = (base / rel).resolve()
            n, done, how = engine.write_animation(
                shooter, out, job['dur'], main_fps, job['colors'], job['hold'],
                job['budget'] if fmt == 'gif' else None, job['encoder'] if fmt == 'gif' else 'auto')
            mb = out.stat().st_size / 1e6
            part = f'{Path(rel).name} {mb:.1f} MB, {n} frames'
            if done:
                part += f' ({", ".join(done)} to fit {job["budget"]:g} MB)'
            parts.append(part)
            if fmt == 'gif' and mb > job['budget']:
                warnings.append(f'still over {job["budget"]:g} MB: lower "seconds" or "w"')
        rel = job['outputs'].get('still')
        if rel:
            shooter.still((base / rel).resolve(), job['still_at'], job['still_scale'])
            parts.append('still ' + Path(rel).name)
            if job['upload']:
                mb = (base / rel).stat().st_size / 1e6
                if mb > 1:
                    warnings.append(f'{mb:.1f} MB, and GitHub takes at most 1 MB: use a smaller "image"')
        warnings += shooter.check(engine.moments(job['dur']))
        engine.strip(shooter, job['name'], job['dur'], base / WORK / (job['id'] + '.jpg'))
        captured = shooter.captured
    finally:
        shooter.close()
    seconds = time.time() - start
    files = {rel: sha((base / rel).read_bytes()) for rel in job['outputs'].values()}
    return {'key': job['key'], 'files': files, 'warnings': warnings, 'line': ', '.join(parts),
            'seconds': round(seconds, 1), 'captured': captured}


def run_jobs(jobs, base):
    """Render the jobs. Returns ({id: result or exception}, an open browser for the sheet or None)."""
    import threading

    import engine
    results, lock, spare = {}, threading.Lock(), []
    queue = list(jobs)
    offline = True
    lanes = min(len(jobs), 4) if (os.cpu_count() or 1) >= 8 else 1

    def lane():
        browser = None
        try:
            browser = engine.open_browser(offline)
            while True:
                with lock:
                    if not queue:
                        return
                    job = queue.pop(0)
                try:
                    results[job['id']] = render_job(job, browser, base)
                except Exception as exc:  # noqa: BLE001  reported per scene
                    results[job['id']] = exc
        except Exception as exc:  # noqa: BLE001  the browser did not start
            with lock:
                while queue:
                    results[queue.pop(0)['id']] = exc
        finally:
            if browser:
                with lock:
                    keep = not spare        # the first lane that is done lends its browser to the sheet
                    if keep:
                        spare.append(browser)
                if not keep:
                    browser.close()

    threads = [threading.Thread(target=lane) for _ in range(lanes)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results, (spare[0] if spare else None)


def write_cache(base, cache):
    (base / CACHE).write_bytes(json.dumps(cache, indent=1, sort_keys=True, ensure_ascii=False).encode('utf-8'))


def read_cache(base):
    try:
        data = json.loads((base / CACHE).read_text(encoding='utf-8'))
        return data if isinstance(data.get('jobs'), dict) else {'jobs': {}}
    except (OSError, ValueError, AttributeError):
        return {'jobs': {}}


def make(a):
    """Render what changed. Returns the config, the report per scene, the sheet and the failures."""
    cfg, base = load(a.path or a.config)
    cfg = localized(cfg, a.lang)
    names = [s['name'] for s in cfg['scenes']]
    for n in a.only or []:
        if n not in names:
            raise Problem(f'No scene "{n}". Scenes: {", ".join(names)}.')
    folder = work_folder(base)
    work, browser = Path(tempfile.mkdtemp(prefix='scenes-')), None
    try:
        jobs = plan_jobs(cfg, base, work, a)
        cache = read_cache(base)
        todo = [j for j in jobs if a.force or not unchanged(j, cache['jobs'].get(j['id']), base)]
        results, browser = run_jobs(todo, base) if todo else ({}, None)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    failed, report = 0, []
    odd = {s['name']: S.unknown_keys(s) for s in cfg['scenes']}
    for job in jobs:
        got = results.get(job['id'])
        if isinstance(got, Exception):
            failed += 1
            text = str(got).strip().splitlines()
            report.append({'name': job['name'], 'error': text[0] if text else type(got).__name__})
            cache['jobs'].pop(job['id'], None)
            continue
        if got:
            cache['jobs'][job['id']] = got
        entry = got or cache['jobs'][job['id']]
        report.append({'name': job['name'], 'files': sorted(entry['files']), 'skipped': not got,
                       'line': entry['line'], 'seconds': entry['seconds'] if got else 0,
                       'warnings': ([] if job['dark'] else odd[job['scene']]) + entry['warnings']})
    write_cache(base, cache)

    sheet = folder / (f'sheet.{a.lang}.png' if a.lang else 'sheet.png')
    strips = []
    for s in cfg['scenes']:
        for suffix in ('', '-dark'):
            f = folder / ((a.lang + '/' if a.lang else '') + s['name'] + suffix + '.jpg')
            if f.is_file() and (not suffix or wants_dark(s, a.dark)):
                strips.append(f)
    drawn = any(not isinstance(r, Exception) for r in results.values())
    if strips and (drawn or not sheet.is_file()):
        import engine
        browser = browser or engine.open_browser()
        engine.sheet(browser, strips, sheet)
    if browser:
        browser.close()
    uploads = [rel for j, r in zip(jobs, report) if j['upload'] and not j['dark'] and 'error' not in r
               for rel in j['outputs'].values()]
    return {'cfg': cfg, 'base': base, 'cache': cache, 'failed': failed, 'report': report, 'uploads': uploads,
            'sheet': str(sheet) if sheet.is_file() else None}


def show(made, a):
    for r in made['report']:
        if 'error' in r:
            print(f'{r["name"]}: FAILED: {r["error"]}')
            continue
        print(f'{r["name"]}: unchanged' if r['skipped'] else f'{r["line"]} (made in {r["seconds"]} s)')
        shown = r['warnings'] if a.all else r['warnings'][:5]
        for w in shown:
            print(f'  ! {r["name"]}: {w}')
        if len(r['warnings']) > len(shown):
            print(f'  ! and {len(r["warnings"]) - len(shown)} more, --all to see them')
    for rel in made['uploads']:
        print(f'upload {rel} by hand: repository Settings, General, Social preview (GitHub has no API for it)')


def render(a):
    if a.list_styles:
        for key, name in S.STYLES.items():
            print(f'{key:<12} {name}')
        return 0
    if a.check:
        cfg, _ = load(a.path or a.config)
        ready = localized(cfg, a.lang)['scenes']
        print(f'OK: {len(ready)} scene(s) ready to render.')
        for s in ready:
            for w in S.unknown_keys(s):
                print(f'  ! {s["name"]}: {w}')
        return 0
    made = make(a)
    if a.json:
        print(json.dumps({'ok': not made['failed'], 'scenes': made['report'], 'sheet': made['sheet']},
                         ensure_ascii=False, separators=(',', ':')))
    else:
        show(made, a)
        if made['sheet']:
            print(f'sheet: {made["sheet"]} (look once)')
    return 1 if made['failed'] else 0


def fill_readme(made, readme, a):
    """Write the alt text of every scene picture into the README. Returns the lines to print."""
    cfg, base, cache = made['cfg'], made['base'], made['cache']
    scenes, order = {}, []
    for s in cfg['scenes']:
        if S.TEMPLATES.get(s.get('template'), {}).get('still_only'):
            continue
        files = [base / s[k] for k in (*S.FORMATS, 'still') if s.get(k)]
        main = s.get('gif') or s.get('webp') or s.get('still') or s.get('mp4')
        rel = Path(os.path.relpath(base / main, readme.parent)).as_posix()
        block = None
        if wants_dark(s, a.dark) and (s.get('gif') or s.get('webp')):
            block = (f'<picture>\n  <source media="(prefers-color-scheme: dark)" srcset="{dark_name(rel)}">\n'
                     f'  <img alt="{readme_text.in_html(s["alt"])}" src="{rel}">\n</picture>')
        scenes[s['name']] = {'files': files, 'alt': s['alt'], 'block': block}
        order.append((s['name'], rel))
    raw = readme.read_bytes().decode('utf-8-sig', 'replace')
    crlf = '\r\n' in raw
    text, wrote, unseen = readme_text.fill(raw.replace('\r\n', '\n'), readme.parent, scenes, cache.get('alts'))
    if wrote:
        readme.write_bytes((text.replace('\n', '\r\n') if crlf else text).encode('utf-8'))
    if not a.lang:
        cache['alts'] = {name: s['alt'] for name, s in scenes.items()}
        write_cache(base, cache)
    lines = [f'{readme.name}: alt text written for {", ".join(dict.fromkeys(wrote))}'] if wrote else []
    return lines + [f'  ! {name} is not in {readme.name}: add ![]({rel}) where it belongs'
                    for name, rel in order if name in unseen]


def build(a):
    a.only, a.force = None, False
    made = make(a)
    name = f'README.{a.lang}.md' if a.lang else 'README.md'
    readme = Path(a.readme).resolve() if a.readme else readme_text.find(made['base'], name)
    found, notes, missing = [], [], not readme or not readme.is_file()
    if missing:
        where = readme or made['base'] / name
        notes = [f'  ! no README at {where}: write it, each picture as ![](docs/NAME.gif), then build again']
    else:
        notes = fill_readme(made, readme, a)
        found = lint.check(readme)
    errors = sum(p['level'] == 'error' for p in found)
    if a.json:
        print(json.dumps({'ok': not (made['failed'] or errors or missing), 'scenes': made['report'], 'sheet': made['sheet'],
                          'readme': None if missing else str(readme), 'notes': [n.strip(' !') for n in notes],
                          'problems': found}, ensure_ascii=False, separators=(',', ':')))
    else:
        show(made, a)
        for line in notes:
            print(line)
        if not missing:
            lint.show(readme.name, found, a.all)
        if made['sheet']:
            print(f'look once at the sheet: {made["sheet"]}')
    return 1 if made['failed'] or errors or missing else 0


def snippets(a):
    cfg, _ = load(a.path or a.config)
    cfg = localized(cfg, a.lang)
    if a.json:
        print(json.dumps({'markdown': snippets_text(cfg, a.dark)}, ensure_ascii=False, separators=(',', ':')))
    else:
        print(snippets_text(cfg, a.dark), end='')
    return 0


def add_path(p):
    p.add_argument('path', nargs='?', help='the scene file or its folder (default: readme-scenes.json here)')
    p.add_argument('--config', default='readme-scenes.json', help='same as PATH')


def add_render_args(p):
    p.add_argument('--only', action='append', help='render only this scene (repeatable)')
    p.add_argument('--check', action='store_true', help='validate the config and stop')
    p.add_argument('--list-styles', action='store_true', help='print the style keys and names, then stop')
    p.add_argument('--force', action='store_true', help='render even when nothing changed')


def add_picture_args(p):
    p.add_argument('--dark', action='store_true', help='also write a dark version of every scene')
    p.add_argument('--lang', help='use the "lang" data of this language and write to <dir>/<lang>/')
    p.add_argument('--budget', type=float, help='largest GIF in MB (default 4)')
    p.add_argument('--encoder', choices=['auto', 'ffmpeg', 'built-in'], default='auto',
                   help='GIF encoder (auto: built-in, which is smaller and closer to the source colours)')
    p.add_argument('--all', action='store_true', help='print every warning')
    p.add_argument('--json', action='store_true')


def parser():
    ap = argparse.ArgumentParser(prog='readme.py', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--version', action='version', version=__version__)
    sub = ap.add_subparsers(dest='do', required=True)
    p = sub.add_parser('build', help='render, write the alt text into README.md, check it')
    add_path(p)
    p.add_argument('--readme', help='the README, when it is not next to the scene file or above it')
    add_picture_args(p)
    p.set_defaults(run=build)
    p = sub.add_parser('render', help='render the scenes')
    add_path(p)
    add_render_args(p)
    add_picture_args(p)
    p.set_defaults(run=render)
    p = sub.add_parser('snippets', help='print the image markdown with alt text')
    add_path(p)
    p.add_argument('--lang')
    p.add_argument('--dark', action='store_true')
    p.add_argument('--json', action='store_true')
    p.set_defaults(run=snippets)
    facts.register(sub)
    lint.register(sub)
    init.register(sub)
    return ap


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    a = parser().parse_args(argv)
    try:
        return a.run(a)
    except Problem as exc:
        print(exc, file=sys.stderr)
        return 1
    except RuntimeError as exc:              # chrome.NoBrowser and chrome.PageError
        print(f'[ERROR] {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
