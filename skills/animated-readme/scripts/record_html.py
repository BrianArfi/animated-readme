#!/usr/bin/env python3
# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""Render an animated HTML page to a looping GIF, frame by frame. No screen recording.

The page animates with CSS animations or the Web Animations API. Every animation is paused and
sought to t = 0, 1/fps, 2/fps ... and the frames become the GIF. Same input, same GIF.

Usage:
    python record_html.py page.html out.gif --w 1200 --h 600 --dur 8 [--fps 12] [--colors 128]
    python record_html.py page.html out.png --w 1200 --h 600 --still 6.5     # one frame, 2x

Page contract:
    - Fixed-size body: width and height equal --w and --h in CSS px.
    - Every animation has a finite duration and runs once. Choreograph with delays, so the whole
      piece runs once in --dur seconds and the GIF loops it.
    - Optional: window.__seek(ms) if the page drives something from JS. Return a value that
      describes what it shows, so frames that look the same are captured once.

Needs Chrome, Edge, Brave or Chromium. ffmpeg on PATH is used when there; without it the built-in
encoder makes the GIF. An output of .webp or .mp4 needs ffmpeg.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402


def record(html, out, w, h, dur, fps=12, scale=1.0, colors=128, hold=0.0, encoder='auto'):
    with engine.open_browser(offline=False) as browser:   # your own page may load what it likes
        shooter = engine.Shooter(browser, html, w, h, scale)
        n, _, how = engine.write_animation(shooter, out, dur, fps, colors, hold, encoder=encoder)
        shooter.close()
    return how, n


def still(html, out, w, h, at, scale=2.0):
    with engine.open_browser(offline=False) as browser:
        engine.Shooter(browser, html, w, h, scale).still(out, at, scale)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('html')
    ap.add_argument('out')
    ap.add_argument('--w', type=int, default=1200)
    ap.add_argument('--h', type=int, default=600)
    ap.add_argument('--dur', type=float, default=8.0, help='seconds')
    ap.add_argument('--fps', type=int, default=12)
    ap.add_argument('--scale', type=float, default=1.0, help='device scale factor (2 = sharper, bigger file)')
    ap.add_argument('--colors', type=int, default=128)
    ap.add_argument('--hold', type=float, default=0.0, help='extra seconds to hold the last frame')
    ap.add_argument('--still', type=float, default=None, help='write one PNG at this second instead of a GIF')
    a = ap.parse_args()
    out = Path(a.out)
    if out.suffix.lower() == '.svg':
        sys.exit('SVG is not an output. Use .gif, .webp, .mp4, or .png with --still.')
    if out.suffix.lower() == '.png' and a.still is None:
        a.still = a.dur * 0.75
    try:
        if a.still is not None:
            still(a.html, out, a.w, a.h, a.still)
            print('wrote', out)
            return
        how, n = record(a.html, out, a.w, a.h, a.dur, a.fps, a.scale, a.colors, a.hold)
    except RuntimeError as exc:
        sys.exit(f'[ERROR] {exc}')
    print('wrote', out, round(out.stat().st_size / 1e6, 2), 'MB,', n, 'frames, via', how)


if __name__ == '__main__':
    main()
