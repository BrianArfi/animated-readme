# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""Input checks and timing of the 1600 px templates. No browser here.

Each template has check(data) -> [messages] and prepare(data, base_dir) -> data. `prepare` reads the
input files and puts the schedule in the data: `_end` is when the last thing has moved, and the scene
holds that state for HOLD seconds.
"""
import json
import re
from pathlib import Path

HOLD = 2.4  # at least 1.8 s of the finished picture, then the 0.6 s fade


def seconds(data):
    return round(data['_end'] + HOLD, 2)


def number(value, what):
    try:
        return float(str(value).replace(',', ''))
    except ValueError:
        raise ValueError(f'{what} must be a number, got {value!r}')


# ------------------------------------------------------------------ terminal

COLS, CPS = 82, 28.0
ANSI = ('#9AACA6', '#FF9B8E', '#8FE388', '#F2D16B', '#93BCFF', '#E6AAF2', '#80DDE2', '#E6EDF3')
TOKEN = re.compile(r'\x1b\[([0-9;?]*)([@-~])|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b.|[\s\S]')


def _light(r, g, b):
    """A given colour, lifted until it reads on the dark terminal."""
    while 0.21 * r + 0.72 * g + 0.07 * b < 120:
        r, g, b = (int(v + (255 - v) * 0.2) + 1 for v in (r, g, b))
    return '#%02X%02X%02X' % (min(r, 255), min(g, 255), min(b, 255))


def _xterm(n):
    if n < 16:
        return ANSI[n % 8]
    if n > 231:
        v = 8 + 10 * (n - 232)
        return _light(v, v, v)
    n -= 16
    return _light(*(0 if v == 0 else 55 + 40 * v for v in (n // 36, n // 6 % 6, n % 6)))


class Screen:
    """Just enough of a terminal: text, colours, carriage return, line erase, cursor moves, clear."""

    def __init__(self):
        self.rows, self.r, self.c = [[]], 0, 0
        self.color, self.bold = '', 0
        self.dirty, self.cleared = set(), False

    def move(self, r, c=None):
        self.r = max(0, r)
        while len(self.rows) <= self.r:
            self.rows.append([])
        if c is not None:
            self.c = max(0, min(c, COLS - 1))

    def put(self, ch):
        if self.c >= COLS:
            self.move(self.r + 1, 0)
        row = self.rows[self.r]
        row.extend([(' ', '', 0)] * (self.c - len(row)))
        row[self.c:self.c + 1] = [(ch, self.color, self.bold)]
        self.c += 1
        self.dirty.add(self.r)

    def sgr(self, args):
        codes = [int(a or 0) for a in args.split(';') if a.isdigit() or not a]
        while codes:
            k = codes.pop(0)
            if k == 0:
                self.color, self.bold = '', 0
            elif k in (1, 22):
                self.bold = int(k == 1)
            elif k == 39:
                self.color = ''
            elif 30 <= k <= 37 or 90 <= k <= 97:
                self.color = ANSI[k % 10]
            elif k in (38, 48) and codes:
                mode = codes.pop(0)
                if mode == 5 and codes:
                    color = _xterm(codes.pop(0) % 256)
                elif mode == 2 and len(codes) >= 3:
                    color = _light(*(min(codes.pop(0), 255) for _ in range(3)))
                else:
                    continue
                if k == 38:
                    self.color = color

    def csi(self, args, key):
        first = args.split(';')[0]
        n = int(first) if first.isdigit() else 0
        if key == 'm':
            self.sgr(args)
        elif key == 'K':
            del self.rows[self.r][0 if n == 2 else self.c:]
            self.dirty.add(self.r)
        elif key == 'J' and n >= 2:
            self.rows, self.r, self.c, self.dirty, self.cleared = [[]], 0, 0, set(), True
        elif key in 'AB':
            self.move(self.r + (max(n, 1) if key == 'B' else -max(n, 1)))
        elif key in 'CD':
            self.move(self.r, self.c + (max(n, 1) if key == 'C' else -max(n, 1)))
        elif key == 'G':
            self.move(self.r, max(n, 1) - 1)

    def feed(self, text):
        for m in TOKEN.finditer(text):
            ch = m.group(0)
            if m.group(2):
                self.csi(m.group(1), m.group(2))
            elif ch == '\n':
                self.move(self.r + 1, 0)
                self.dirty.add(self.r - 1)
            elif ch == '\r':
                self.c = 0
            elif ch == '\b':
                self.c = max(0, self.c - 1)
            elif ch == '\t':
                for _ in range(8 - self.c % 8):
                    self.put(' ')
            elif len(ch) == 1 and ch >= ' ':
                self.put(ch)

    def ops(self, t):
        """What changed since the last call, as drawing steps at time t."""
        out = [{'t': t, 'clear': True}] if self.cleared else []
        for r in sorted(self.dirty):
            segs = []
            for ch, color, bold in self.rows[r]:
                if segs and segs[-1][1:] == [color, bold]:
                    segs[-1][0] += ch
                else:
                    segs.append([ch, color, bold])
            out.append({'t': t, 'r': r, 's': segs})
        self.dirty, self.cleared = set(), False
        return out


def read_cast(path):
    """[(seconds, text)] of the output events of an asciinema v2 file."""
    lines = Path(path).read_text(encoding='utf-8').splitlines()
    head = json.loads(lines[0]) if lines else {}
    if not isinstance(head, dict) or head.get('version') != 2:
        raise ValueError(f'{path} is not an asciinema v2 .cast file')
    events = [json.loads(x) for x in lines[1:] if x.startswith('[')]
    return [(float(e[0]), str(e[2])) for e in events if e[1] == 'o']


def check_terminal(d):
    if d.get('cast'):
        return []
    lines = d.get('lines')
    if not lines or not isinstance(lines, list):
        return ['terminal needs "lines" ({"cmd": ...} and {"out": ...}) or a "cast" file']
    if any(not isinstance(x, dict) or not ({'cmd', 'out', 'pause'} & set(x)) for x in lines):
        return ['each terminal line is {"cmd": ...}, {"out": ...} or {"pause": seconds}']
    return []


def terminal(d, base):
    screen, ops, t = Screen(), [], 0.6
    speed = number(d.get('speed', 1), '"speed"') or 1
    if d.get('cast'):
        last, shown, batch = 0.0, t, ''
        events = read_cast(Path(base) / d['cast'])
        for at, text in events:
            step = min(max(at - last, 0), 1.2) / speed  # long waits are cut short
            last = at
            if batch and t + step - shown > 0.08:
                screen.feed(batch)
                ops += screen.ops(round(shown, 3))
                batch = ''
            t += step
            if not batch:
                shown = t
            batch += text
        screen.feed(batch)
        ops += screen.ops(round(shown, 3))
        limit = number(d.get('max_seconds', 30), '"max_seconds"')
        if t > limit:
            for o in ops:
                o['t'] = round(o['t'] * limit / t, 3)
            t = limit
    else:
        prompt = str(d.get('prompt', '$'))
        typed_before = output = False
        for item in d['lines']:
            if 'pause' in item:
                t += number(item['pause'], '"pause"')
            elif 'cmd' in item:
                cmd = str(item['cmd'])
                t += 0.9 if output else 0
                # Without a title the first command stands on the first frame.
                ready = not typed_before and not d.get('title')
                dur = 0 if ready else max(0.4, len(cmd) / (CPS * speed))
                first, rest = cmd[:COLS - len(prompt) - 2], cmd[COLS - len(prompt) - 2:]
                parts = [first] + [rest[i:i + COLS - 4] for i in range(0, len(rest), COLS - 4)]
                for i, part in enumerate(parts):
                    lead = [prompt + ' ', 'p', 1] if i == 0 else ['    ', '', 0]
                    screen.move(screen.r, 0)
                    share = dur * len(part) / max(len(cmd), 1)
                    ops.append({'t': 0 if ready else round(t, 3), 'r': screen.r,
                                's': [lead, [part, 'c', 0]], 'd': round(share, 3)})
                    t += share
                    screen.move(screen.r + 1, 0)
                t += 0.5
                typed_before, output = True, False
            else:
                for line in str(item['out']).rstrip('\n').split('\n'):
                    screen.feed(line + '\n')
                    ops += screen.ops(round(t, 3))
                    t += 0.14
                output = True
    return {**d, '_ops': ops, '_end': round(t, 2)}


# ------------------------------------------------------------------ numbers

COUNT = 1.5


def check_numbers(d):
    items = d.get('numbers')
    if not isinstance(items, list) or not 2 <= len(items) <= 4:
        return ['numbers needs "numbers": 2 to 4 of {"value": ..., "label": ...}']
    out = [] if d.get('source') else ['numbers needs a "source" line']
    if any(not isinstance(n, dict) or 'value' not in n or not n.get('label') for n in items):
        out.append('each number needs "value" and "label"')
    return out


def numbers(d, base):
    items = []
    for i, n in enumerate(d['numbers']):
        value = number(n['value'], 'a "value"')
        text = str(n['value'])
        decimals = n.get('decimals', len(text.split('.')[1]) if '.' in text else 0)
        items.append({**n, 'value': value, 'decimals': int(decimals), 'at': round(0.5 + i * 0.4, 2)})
    return {**d, 'numbers': items, '_count': COUNT, '_end': round(items[-1]['at'] + COUNT, 2)}


# ------------------------------------------------------------------ bars

GROW = 1.3


def check_bars(d):
    items = d.get('bars')
    if not isinstance(items, list) or not 2 <= len(items) <= 8:
        return ['bars needs "bars": 2 to 8 of {"label": ..., "value": ...}']
    out = [] if d.get('source') else ['bars needs a "source" line']
    if any(not isinstance(b, dict) or 'value' not in b or not b.get('label') for b in items):
        out.append('each bar needs "label" and "value"')
    return out


def bars(d, base):
    items = []
    for i, b in enumerate(d['bars']):
        value = number(b['value'], 'a "value"')
        if value < 0:
            raise ValueError('bars start at zero, so a "value" cannot be negative')
        raw = b['value']
        text = b.get('text') or (f'{raw:,}' if isinstance(raw, (int, float)) else str(raw))
        unit = str(d.get('unit', ''))
        items.append({**b, 'value': value, 'text': text if b.get('text') else text + unit,
                      'at': round(0.7 + i * 0.25, 2)})
    if not any(b['value'] for b in items):
        raise ValueError('bars need at least one "value" above zero')
    return {**d, 'bars': items, '_grow': GROW, '_end': round(items[-1]['at'] + GROW, 2)}


# ------------------------------------------------------------------ compare

WORDS = {'yes': 'yes', 'no': 'no', 'partly': 'partly'}


def check_compare(d):
    columns, rows = d.get('columns'), d.get('rows')
    if not isinstance(columns, list) or not 2 <= len(columns) <= 4:
        return ['compare needs "columns": 2 to 4 names']
    if not isinstance(rows, list) or not 1 <= len(rows) <= 7:
        return ['compare needs "rows": 1 to 7 of {"label": ..., "cells": [...]}']
    if any(not isinstance(r, dict) or not r.get('label') or len(r.get('cells') or []) != len(columns) for r in rows):
        return ['each compare row needs "label" and one cell per column']
    if d.get('highlight') and d['highlight'] not in columns:
        return ['"highlight" must be one of the "columns"']
    return []


def compare(d, base):
    def cell(value):
        if isinstance(value, bool):
            return 'yes' if value else 'no'
        low = str(value).strip().lower()
        return low if low in WORDS else str(value)

    rows = [{**r, 'cells': [cell(c) for c in r['cells']]} for r in d['rows']]
    at = [round(0.6 + i * 0.6, 2) for i in range(len(rows))]
    return {**d, 'rows': rows, 'words': {**WORDS, **(d.get('words') or {})}, '_at': at,
            '_end': round(at[-1] + 0.35 + 0.12 * len(d['columns']), 2)}
