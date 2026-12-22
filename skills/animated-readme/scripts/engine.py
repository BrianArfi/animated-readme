# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""Frames, GIF, size budget, text checks and the contact sheet. Drives the browser in chrome.py.

Frames are captured by state, not by time: each animation's progress (plus what window.__seek
returns) makes a signature, and two moments with the same signature share one screenshot.
"""
import base64
import html as htmllib
import json
import math
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from chrome import Browser, PageError

ASSETS = Path(__file__).resolve().parent.parent / 'assets'
# A render never touches the network: every host name resolves to nothing.
OFFLINE = ('--host-resolver-rules=MAP * ~NOTFOUND',)
# The same page state gives the same pixels: finish every drawing stage before the picture is taken.
STEADY = ('--run-all-compositor-stages-before-draw', '--disable-new-content-rendering-timeout',
          '--disable-threaded-animation', '--disable-checker-imaging', '--disable-partial-raster',
          '--disable-image-animation-resync', '--disable-lcd-text')

# Installed in every tab after the page loads. Animations are kept in a set, because a finished
# animation without fill drops out of document.getAnimations() and could not be sought back.
SETUP = r"""
(() => {
  const root = document.documentElement;
  if (root.hasAttribute('data-dark') && root.hasAttribute('data-style')) {
    // A skin that is already dark stays as it is. A light one is turned dark, hues kept.
    const c = (getComputedStyle(document.body).backgroundColor.match(/[\d.]+/g) || [255, 255, 255]).map(Number);
    if (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2] > 110) {
      root.style.background = getComputedStyle(document.body).backgroundColor;
      root.style.filter = 'invert(0.92) hue-rotate(180deg)';
    }
  }
  const all = new Set();
  const gather = ms => {
    for (const a of document.getAnimations()) all.add(a);
    for (const a of all) { a.pause(); a.currentTime = ms; }
  };
  const live = !document.querySelector(
    'canvas, video, animate, animateTransform, animateMotion, set, marquee, img[src$=".gif" i], img[src^="data:image/gif"]');
  window.__ar = {
    seek(ms) {
      this.thaw();
      gather(ms);
      let r = null, own = false;
      if (window.__seek) { r = window.__seek(ms); own = true; gather(ms); }
      // null means "cannot tell": that frame is always captured.
      if (!live || (own && r === undefined) || (!own && !all.size)) return null;
      let s = JSON.stringify(r) + '|';
      for (const a of all) {
        const t = a.effect && a.effect.getComputedTiming();
        s += !t || t.progress == null ? '-,' : Math.round(t.progress * 1e4) + '.' + t.currentIteration + ',';
      }
      return s;
    },
    // For a screenshot: every animated value becomes a plain style and the animation lets go of its
    // element. The browser then draws the page as still content. With a paused animation attached it
    // draws the element in a layer of its own, and that text depends on what the layer held before.
    freeze() {
      this.thaw();
      const hold = [];
      for (const a of all) {
        const e = a.effect;
        if (!e || !e.target || e.pseudoElement) continue;
        hold.push([a, e, e.target]);
      }
      const styles = new Map();
      for (const h of hold) if (!styles.has(h[2])) styles.set(h[2], h[2].getAttribute('style'));
      for (const h of hold) { try { h[0].commitStyles(); } catch (x) { styles.delete(h[2]); h[1] = null; } }
      for (const h of hold) if (h[1]) h[1].target = null;
      this.held = { hold, styles };
    },
    thaw() {
      if (!this.held) return;
      for (const [el, css] of this.held.styles) css === null ? el.removeAttribute('style') : el.setAttribute('style', css);
      for (const h of this.held.hold) if (h[1]) h[1].target = h[2];
      this.held = null;
    },
    moving() {
      const out = new Set();
      for (const a of all) {
        const t = a.effect && a.effect.getComputedTiming();
        if (t && t.iterations !== Infinity && t.progress > 0.001 && t.progress < 0.999 && a.effect.target) out.add(a.effect.target);
      }
      return out;
    }
  };
  return true;
})()
"""

LOADED = "Promise.all([...document.fonts].map(f => f.load().catch(() => 0))).then(() => document.fonts.ready).then(() => Promise.all([...document.images].map(i => i.decode().catch(() => 0)))).then(() => true)"

# Text checks on the frame that is showing. Elements that are still moving are left alone.
CHECK = r"""
(() => {
  const W = innerWidth, H = innerHeight, out = [];
  const cover = document.getElementById('cover');
  if (cover && +getComputedStyle(cover).opacity > 0.05) return out;
  const moving = window.__ar.moving();
  const rgba = c => { const m = c.match(/[\d.]+/g); return !c.startsWith('rgb') || !m ? null : [+m[0], +m[1], +m[2], m[3] === undefined ? 1 : +m[3]]; };
  const lum = c => { const f = v => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const background = el => {
    const layers = [];
    for (let e = el; e; e = e.parentElement) {
      const s = getComputedStyle(e);
      // A ::before drawn behind the content covers the element's own background (framed cards).
      const under = getComputedStyle(e, '::before');
      const u = under.content !== 'none' && under.position === 'absolute' && +under.zIndex < 0 && under.backgroundImage === 'none' && rgba(under.backgroundColor);
      if (u && u[3] > 0) { layers.push(u); if (u[3] >= 1) break; }
      if (s.backgroundImage !== 'none') return null;
      const c = rgba(s.backgroundColor);
      if (!c) return null;
      if (c[3] > 0) layers.push(c);
      if (c[3] >= 1) break;
    }
    let base = [255, 255, 255];
    for (const c of layers.reverse()) base = base.map((v, i) => c[i] * c[3] + v * (1 - c[3]));
    return base;
  };
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const range = document.createRange();
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    const text = n.textContent.trim();
    const el = n.parentElement;
    if (!text || !el || /^(SCRIPT|STYLE|TITLE|NOSCRIPT)$/.test(el.tagName) || el.closest('svg defs, [data-nocheck]')) continue;
    let seen = 1, busy = false;
    for (let e = el; e; e = e.parentElement) {
      const s = getComputedStyle(e);
      if (s.display === 'none' || s.visibility === 'hidden') seen = 0;
      seen *= +s.opacity;
      if (moving.has(e)) busy = true;
    }
    if (seen < 0.9 || busy) continue;
    range.selectNodeContents(n);
    const r = range.getBoundingClientRect();
    if (r.width < 1) continue;
    const s = getComputedStyle(el);
    const size = parseFloat(s.fontSize);
    const say = what => out.push(what + ': "' + (text.length > 48 ? text.slice(0, 45) + '...' : text) + '"');
    if (/(^|\s)(undefined|NaN)($|\s)|\[object Object\]/.test(text)) say('missing data shows');
    const tx = 3, ty = 3 + size * 0.25;
    const past = b => r.right > b.right + tx || r.left < b.left - tx || r.bottom > b.bottom + ty || r.top < b.top - ty;
    let cut = past({ left: 0, top: 0, right: W, bottom: H });
    let boxed = null;
    for (let e = el; e && e !== document.body && !cut; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (/hidden|clip|auto|scroll/.test(cs.overflowX + cs.overflowY) && !e.hasAttribute('data-scroll') && past(e.getBoundingClientRect())) cut = true;
      const bg = rgba(cs.backgroundColor);
      if (!boxed && cs.display !== 'inline' && ((bg && bg[3] > 0.5) || parseFloat(cs.borderLeftWidth) > 0 && parseFloat(cs.borderTopWidth) > 0)) boxed = e;
    }
    if (cut) say('text cut off');
    else if (boxed && past(boxed.getBoundingClientRect())) say('text outside its box');
    const fg = rgba(s.color), bg = background(el);
    if (fg && bg && fg[3] > 0.6 && s.webkitTextFillColor === s.color) {
      const a = lum(fg), b = lum(bg), ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
      const large = size >= 24 || (size >= 18.6 && +s.fontWeight >= 700);
      if (ratio < (large ? 2 : 2.5)) say('low contrast ' + ratio.toFixed(1) + ':1');
    }
  }
  return out;
})()
"""


class Shooter:
    """One page in one browser. Screenshots are cached by state, tabs are reused."""

    def __init__(self, browser, page, w, h, scale=1.0, workers=4, scheme=None):
        self.browser, self.page, self.w, self.h, self.scale = browser, page, w, h, scale
        self.workers, self.scheme = max(1, workers), scheme
        self.tabs, self.cache, self.sigs, self.captured = [], {}, {}, 0

    def tab(self, i=0):
        while len(self.tabs) <= i:
            self.tabs.append(self._open(self.scale))
        return self.tabs[i]

    def _open(self, scale):
        tab = self.browser.tab(self.w, self.h, scale)
        if self.scheme:
            tab.media(self.scheme)
        tab.goto(self.page)
        tab.eval(LOADED)
        tab.eval(SETUP)
        return tab

    def signatures(self, times):
        todo = [t for t in times if t not in self.sigs]
        if todo:
            got = self.tab().eval('(ts) => ts.map(t => window.__ar.seek(t))', todo)
            for t, sig in zip(todo, got):
                self.sigs[t] = sig if sig is not None else 't%r' % t

    def frames(self, times_ms, dedupe=True):
        """PNG bytes for every time, in order. Equal states share one capture."""
        times = [round(t, 3) for t in times_ms]
        if dedupe:
            self.signatures(times)
            keys = [self.sigs[t] for t in times]
        else:
            keys = ['t%r' % t for t in times]
        need = {}
        for k, t in zip(keys, times):
            if k not in self.cache:
                need.setdefault(k, t)
        if need:
            self._capture(list(need.items()))
        return [self.cache[k] for k in keys]

    def _capture(self, items):
        """Take the screenshots that are missing. Which tab draws which frame depends only on the
        frame's place in the list: the browser rasters moving text a little differently after a
        different frame, and the same input must give the same bytes on every run."""
        count = max(1, min(self.workers, math.ceil(len(items) / 6)))
        errors = []
        while len(self.tabs) < count:
            self.tabs.append(None)

        def run(i):
            try:
                if self.tabs[i] is None:
                    self.tabs[i] = self._open(self.scale)
                tab = self.tabs[i]
                for key, t in items[i::count]:
                    if errors:
                        return
                    tab.eval('(t) => { window.__ar.seek(t); window.__ar.freeze(); }', t)
                    self.cache[key] = tab.shot(fast=True)
            except Exception as exc:  # noqa: BLE001  raised again in the caller
                errors.append(exc)

        threads = [threading.Thread(target=run, args=(i,), daemon=True) for i in range(count)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        if errors:
            raise errors[0]
        self.captured += len(items)

    def check(self, times_ms):
        """Text problems at these moments, each one once."""
        tab, found = self.tab(), []
        for t in times_ms:
            tab.eval('(t) => { window.__ar.seek(t); }', t)
            for line in tab.eval(CHECK):
                if line not in found:
                    found.append(line)
        for line in tab.logs:
            line = 'page ' + line
            if line not in found:
                found.append(line)
        return found

    def still(self, path, at_s, scale=2.0):
        tab = self._open(scale)
        try:
            tab.eval('(t) => { window.__ar.seek(t); }', at_s * 1000.0)
            tab.shot(path)
        finally:
            tab.close()

    def close(self):
        for t in self.tabs:
            if t:
                t.close()
        self.tabs = []


def moments(dur):
    """Four times (ms) worth looking at. The last is just before the end fade."""
    last = max(dur - 0.8, dur * 0.8)
    return [round(t * 1000.0, 1) for t in (dur * 0.22, dur * 0.45, dur * 0.68, last)]


def frame_times(dur, fps):
    return [i * 1000.0 / fps for i in range(max(1, int(round(dur * fps))))]


# ------------------------------------------------------------------ encoders

def has_ffmpeg():
    return shutil.which('ffmpeg') is not None


def _ffmpeg(frames, out, fps, width, colors, hold):
    work = Path(tempfile.mkdtemp(prefix='rec-'))
    try:
        first = {}
        for i, data in enumerate(frames):
            f = work / ('f%05d.png' % i)
            if data in first:
                try:
                    os.link(first[data], f)
                    continue
                except OSError:
                    pass
            f.write_bytes(data)
            first[data] = f
        tail = f',tpad=stop_mode=clone:stop_duration={hold}' if hold else ''
        kind = out.suffix.lower()
        cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', str(work / 'f%05d.png')]
        if kind == '.gif':
            fc = (f'[0:v]fps={fps},scale={width}:-1:flags=lanczos{tail},split[x][y];'
                  f'[x]palettegen=max_colors={colors}:stats_mode=full[pl];'
                  '[y][pl]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle')
            cmd += ['-filter_complex', fc, '-loop', '0']
        elif kind == '.webp':
            cmd += ['-vf', f'scale={width}:-1:flags=lanczos{tail}', '-c:v', 'libwebp_anim', '-lossless', '1',
                    '-compression_level', '4', '-loop', '0']
        else:
            even = width // 2 * 2
            cmd += ['-vf', f'scale={even}:-2:flags=lanczos{tail}', '-c:v', 'libx264', '-crf', '20',
                    '-pix_fmt', 'yuv420p', '-movflags', '+faststart']
        r = subprocess.run(cmd + [str(out)], capture_output=True, text=True, errors='replace', timeout=600)
        if r.returncode:
            raise PageError('ffmpeg failed: ' + (r.stderr.strip().splitlines() or ['no message'])[-1])
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _builtin(browser, frames, out, fps, width, colors, hold):
    """Encode inside the browser with assets/gifenc.js."""
    tab = browser.tab(64, 64)
    try:
        tab.eval((ASSETS / 'gifenc.js').read_text(encoding='utf-8') + '\n;true')
        tab.eval('(w, c) => { GIFENC.start(w, c); }', width, colors)
        ids, sequence = {}, []
        for data in frames:
            if data not in ids:
                ids[data] = tab.eval('(b) => GIFENC.add(b)', base64.b64encode(data).decode('ascii'))
            sequence.append(ids[data])
        tab.eval('GIFENC.palette()')
        runs = []                                    # [frame id, centiseconds]
        for i, fid in enumerate(sequence):
            cs = round((i + 1) * 100 / fps) - round(i * 100 / fps)
            if runs and runs[-1][0] == fid:
                runs[-1][1] += cs
            else:
                runs.append([fid, cs])
        runs[-1][1] += round(hold * 100)
        for fid, cs in runs:
            tab.eval('(i, c) => GIFENC.frame(i, c)', fid, cs)
        size = tab.eval('GIFENC.finish()')
        step = 5 * 1024 * 1024                       # under 8 MB per message once in base64
        parts = [base64.b64decode(tab.eval('(a, b) => GIFENC.chunk(a, b)', at, step)) for at in range(0, size, step)]
        out.write_bytes(b''.join(parts))
    finally:
        tab.close()


def encode(browser, frames, out, fps, width, colors=128, hold=0.0, encoder='auto'):
    """Write `out` (.gif, .webp or .mp4) from PNG frames. Returns the encoder's name."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    kind = out.suffix.lower()
    use_ffmpeg = encoder == 'ffmpeg'
    if kind != '.gif' or use_ffmpeg:
        if not has_ffmpeg():
            raise PageError(f'{out.name} needs ffmpeg on PATH. Install ffmpeg, or ask for a .gif.')
        _ffmpeg(frames, out, fps, width, colors, hold)
        return 'ffmpeg'
    _builtin(browser, frames, out, fps, width, colors, hold)
    return 'built-in'


def write_animation(shooter, out, dur, fps=12, colors=128, hold=0.0, budget_mb=None, encoder='auto'):
    """Capture and encode one file. A GIF over budget gets fewer colors, then 10 fps, then 0.85 width.

    Returns (frame count, list of what was done to fit, name of the encoder).
    """
    width = int(shooter.w * shooter.scale)
    frames = shooter.frames(frame_times(dur, fps))
    how = encode(shooter.browser, frames, out, fps, width, colors, hold, encoder)
    done = []
    if budget_mb and Path(out).suffix.lower() == '.gif':
        for step in ('colors', 'fps', 'width'):
            if Path(out).stat().st_size <= budget_mb * 1e6:
                break
            if step == 'colors' and colors > 64:
                colors = 64
                done.append('64 colors')
            elif step == 'fps' and fps > 10:
                fps = 10
                frames = shooter.frames(frame_times(dur, fps))
                done.append('10 fps')
            elif step == 'width':
                width = int(width * 0.85)
                done.append('%d px wide' % width)
            else:
                continue
            how = encode(shooter.browser, frames, out, fps, width, colors, hold, encoder)
    return len(frames), done, how


# ------------------------------------------------------------------ the contact sheet

def _compose(browser, body, width, work, out, fmt='png'):
    page = Path(work) / 'sheet.html'
    page.write_text('<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:#777;'
                    'font:700 15px system-ui,sans-serif;color:#fff}img{display:block}</style>'
                    f'<body style="width:{width}px">{body}</body>', encoding='utf-8')
    tab = browser.tab(width, 200)
    try:
        tab.goto(page)
        tab.eval(LOADED)
        h = tab.eval('Math.ceil(document.body.getBoundingClientRect().height)')
        tab.size(width, h)
        tab.shot(out, fmt=fmt, quality=88)
    finally:
        tab.close()


def strip(shooter, label, dur, out):
    """One row of the sheet: four moments of a scene, side by side."""
    times = moments(dur)
    frames = shooter.frames(times)
    cell = 400
    high = round(cell * shooter.h / shooter.w)
    work = Path(tempfile.mkdtemp(prefix='sheet-'))
    try:
        cells = []
        for i, (t, data) in enumerate(zip(times, frames)):
            (work / f'{i}.png').write_bytes(data)
            cells.append(f'<div style="width:{cell - 4}px;margin:0 2px"><div style="background:#222;padding:2px 6px">'
                         f'{htmllib.escape(label)} {t / 1000:.1f} s</div>'
                         f'<img src="{i}.png" width="{cell - 4}" height="{high}" style="object-fit:contain"></div>')
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        _compose(shooter.browser, '<div style="display:flex;padding:2px 0">%s</div>' % ''.join(cells),
                 cell * 4, work, out, 'jpeg')
    finally:
        shutil.rmtree(work, ignore_errors=True)


def sheet(browser, strips, out):
    work = Path(tempfile.mkdtemp(prefix='sheet-'))
    try:
        body = ''.join(f'<img src="{Path(p).resolve().as_uri()}" width="1600">' for p in strips)
        _compose(browser, body, 1600, work, out)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def open_browser(offline=True):
    return Browser(args=STEADY + (OFFLINE if offline else ()))
