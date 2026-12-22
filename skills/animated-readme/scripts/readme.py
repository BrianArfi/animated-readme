#!/usr/bin/env python3
# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""readme.py: render the animations of a README from readme-scenes.json.

    readme.py render [--config PATH] [--only NAME] [--force] [--dark] [--lang id] [--json]
    readme.py render --check            validate the config, render nothing
    readme.py render --list-styles      the 17 styles you can set as "style"
    readme.py snippets [--config PATH] [--lang id]     the image markdown, with alt text

Writes the files named in each scene, readme-snippets.md and readme-sheet.png (four moments of
every scene) next to the config. A scene that did not change is skipped. No network is used.
Exit codes: 0 done (text warnings included), 1 bad config or failed render, 2 bad command.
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
import lint  # noqa: E402
import init  # noqa: E402

__version__ = '1.0.0'
BUDGET_MB = 4.0
CACHE = '.readme-cache.json'
STRIPS = '.readme-cache'


class Problem(Exception):
    """Something the person can fix. The message says how."""


def load(path):
    path = Path(path).resolve()
    if not path.exists():
        raise Problem(f'No config at {path}. Make readme-scenes.json there, or pass --config PATH.')
    try:
        cfg = json.loads(path.read_text(encoding='utf-8-sig'))
    except json.JSONDecodeError as exc:
        raise Problem(f'{path.name} line {exc.lineno}: {exc.msg}. Fix the JSON and run again.')
    issues = S.problems(cfg)
    if issues:
        raise Problem('Fix these first:\n' + '\n'.join('  - ' + p for p in issues))
    return cfg, path.parent


def localized(cfg, lang):
    try:
        return S.localize(cfg, lang)
    except ValueError as exc:
        raise Problem(str(exc))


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


def write_snippets(cfg, base, lang=None, dark=False):
    path = base / (f'readme-snippets.{lang}.md' if lang else 'readme-snippets.md')
    path.write_text('# Paste these into your README\n\nEach line carries its alt text. Keep it when you move the line.\n\n'
                    + snippets_text(cfg, dark), encoding='utf-8', newline='\n')
    return path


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
                page.write_text(text, encoding='utf-8', newline='\n')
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
    if not (base / STRIPS / (job['id'] + '.jpg')).is_file():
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
        engine.strip(shooter, job['name'], job['dur'], base / STRIPS / (job['id'] + '.jpg'))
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


def read_cache(base):
    try:
        data = json.loads((base / CACHE).read_text(encoding='utf-8'))
        return data if isinstance(data.get('jobs'), dict) else {'jobs': {}}
    except (OSError, ValueError, AttributeError):
        return {'jobs': {}}


def render(a):
    if a.list_styles:
        for key, name in S.STYLES.items():
            print(f'{key:<12} {name}')
        return 0
    cfg, base = load(a.config)
    cfg = localized(cfg, a.lang)
    if a.check:
        print(f'OK: {len(cfg["scenes"])} scene(s) ready to render.')
        return 0
    names = [s['name'] for s in cfg['scenes']]
    for n in a.only or []:
        if n not in names:
            raise Problem(f'No scene "{n}". Scenes: {", ".join(names)}.')
    work, browser = Path(tempfile.mkdtemp(prefix='scenes-')), None
    try:
        jobs = plan_jobs(cfg, base, work, a)
        cache = read_cache(base)
        todo = [j for j in jobs if a.force or not unchanged(j, cache['jobs'].get(j['id']), base)]
        results, browser = run_jobs(todo, base) if todo else ({}, None)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    failed, report = 0, []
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
                       'warnings': entry['warnings']})
    (base / CACHE).write_text(json.dumps(cache, indent=1, sort_keys=True), encoding='utf-8', newline='\n')

    sheet = base / (f'readme-sheet.{a.lang}.png' if a.lang else 'readme-sheet.png')
    strips = []
    for s in cfg['scenes']:
        for suffix in ('', '-dark'):
            f = base / STRIPS / ((a.lang + '/' if a.lang else '') + s['name'] + suffix + '.jpg')
            if f.is_file() and (not suffix or wants_dark(s, a.dark)):
                strips.append(f)
    drawn = any(not isinstance(r, Exception) for r in results.values())
    if strips and (drawn or not sheet.is_file()):
        import engine
        browser = browser or engine.open_browser()
        engine.sheet(browser, strips, sheet)
    if browser:
        browser.close()
    snippets = write_snippets(cfg, base, a.lang, a.dark)

    if a.json:
        print(json.dumps({'ok': not failed, 'scenes': report, 'sheet': str(sheet) if sheet.is_file() else None,
                          'snippets': str(snippets)}, ensure_ascii=False, separators=(',', ':')))
    else:
        for r in report:
            if 'error' in r:
                print(f'{r["name"]}: FAILED: {r["error"]}')
                continue
            print(f'{r["name"]}: unchanged' if r['skipped'] else f'{r["line"]}, {r["seconds"]} s')
            shown = r['warnings'] if a.all else r['warnings'][:5]
            for w in shown:
                print(f'  ! {r["name"]}: {w}')
            if len(r['warnings']) > len(shown):
                print(f'  ! and {len(r["warnings"]) - len(shown)} more, --all to see them')
        uploads = [rel for j, r in zip(jobs, report) if j['upload'] and not j['dark'] and 'error' not in r
                   for rel in j['outputs'].values()]
        for rel in uploads:
            print(f'upload {rel} by hand: repository Settings, General, Social preview (GitHub has no API for it)')
        if sheet.is_file():
            print(f'sheet: {sheet} (look once)')
        print(f'snippets: {snippets}')
    return 1 if failed else 0


def snippets(a):
    cfg, base = load(a.config)
    cfg = localized(cfg, a.lang)
    if a.json:
        print(json.dumps({'markdown': snippets_text(cfg, a.dark)}, ensure_ascii=False, separators=(',', ':')))
    else:
        print(snippets_text(cfg, a.dark), end='')
    return 0


def add_render_args(p):
    p.add_argument('--config', default='readme-scenes.json')
    p.add_argument('--only', action='append', help='render only this scene (repeatable)')
    p.add_argument('--check', action='store_true', help='validate the config and stop')
    p.add_argument('--list-styles', action='store_true', help='print the style keys and names, then stop')
    p.add_argument('--force', action='store_true', help='render even when nothing changed')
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
    p = sub.add_parser('render', help='render the scenes')
    add_render_args(p)
    p.set_defaults(run=render)
    p = sub.add_parser('snippets', help='print the image markdown with alt text')
    p.add_argument('--config', default='readme-scenes.json')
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
