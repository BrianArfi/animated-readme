# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""Input checks and timing of the 1600 px templates. No browser here.

Each template has check(data) -> [messages] and prepare(data, base_dir) -> data. `prepare` reads the
input files and puts the schedule in the data: `_end` is when the last thing has moved, and the scene
holds that state for HOLD seconds.
"""
import json
import re
import unicodedata
from pathlib import Path

HOLD = 2.4  # at least 1.8 s of the finished picture, then the 0.6 s fade


def seconds(data):
    return round(data['_end'] + HOLD, 2)


def number(value, what):
    try:
        return float(str(value).replace(',', ''))
    except ValueError:
        raise ValueError(f'{what} must be a number, got {value!r}')


# ------------------------------------------------------------------ hero, before-after, how-it-works

def line_text(item):
    """A line given as text, or as {"cmd"}, {"out"} or {"text"} the way a terminal scene takes it."""
    return next((item[k] for k in ('text', 'out', 'cmd') if item.get(k)), '') if isinstance(item, dict) else item


def _list(value):
    return value.strip('\n').split('\n') if isinstance(value, str) else value


def _each(value, change):
    value = _list(value)
    return [change(x) for x in value] if isinstance(value, list) else value


def _named(key, item):
    """{"title": ..., "items": [...]}, also when it was given as plain text."""
    item = {key: item} if isinstance(item, (str, int, float)) else item
    return {**item, 'items': _list(item['items'])} if isinstance(item, dict) and 'items' in item else item


SHAPE = {
    'hero': {'lines': _list, 'result': lambda v: _named('title', {'items': v} if isinstance(v, list) else v)},
    'before-after': {'before': lambda v: _each(v, lambda x: _named('text', x)), 'after': lambda v: _each(v, line_text), 'lines': _list},
    'how-it-works': {'steps': lambda v: _each(v, lambda x: _named('title', x))},
}
SHOWN = {'before': (6, 'cards'), 'after': (5, 'results'), 'steps': (4, 'steps')}


def shaped(template, data):
    """The data the way the picture reads it: a text also stands for a list of lines, a card or a step."""
    if not isinstance(data, dict):
        return data
    return {k: SHAPE.get(template, {}).get(k, lambda v: v)(v) for k, v in data.items()}


def check_shape(template, d):
    out = []
    for key in SHAPE.get(template, {}):
        value, (most, what) = d.get(key), SHOWN.get(key, (0, ''))
        if value is None:
            continue
        if key == 'result':
            if not isinstance(value, dict) or not isinstance(value.get('items', []), list):
                out.append('"result" is {"title": ..., "items": [...]}')
        elif not isinstance(value, list):
            out.append(f'"{key}" must be a list')
        elif key in ('before', 'steps') and not all(
                isinstance(x, dict) and x.get('text' if key == 'before' else 'title') and isinstance(x.get('items', []), list) for x in value):
            out.append('each "before" card needs "text" (and a "tag" if you like)' if key == 'before'
                       else 'each step needs "title" (and "items": [...] if you like)')
        elif most and len(value) > most:
            out.append(f'"{key}" has {len(value)} {what} and the picture shows {most}. Merge or cut some.')
    return out


# ------------------------------------------------------------------ terminal

COLS, CPS = 82, 28.0
ANSI = ('#9AACA6', '#FF9B8E', '#8FE388', '#F2D16B', '#93BCFF', '#E6AAF2', '#80DDE2', '#E6EDF3')
TOKEN = re.compile(r'\x1b\[([0-9;?]*)([@-~])|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b.|[\s\S]')


def cell_width(ch):
    """Columns one character takes: 2 for CJK and emoji, 0 for marks that sit on the one before."""
    if unicodedata.combining(ch) or unicodedata.category(ch) in ('Mn', 'Me', 'Cf') or '\U0001F3FB' <= ch <= '\U0001F3FF':
        return 0
    return 2 if unicodedata.east_asian_width(ch) in 'WF' else 1


def _split(text, first, rest):
    """text cut into rows of at most `first`, then `rest` columns, between words where it can."""
    parts, used, room = [''], 0, first
    for ch in text:
        w = cell_width(ch)
        if used + w > room:
            if ch == ' ':                       # not seen at the end of a row, odd at the start of one
                parts[-1] += ch
                continue
            row = parts[-1]
            cut = row.rfind(' ') + 1
            tail = row[cut:] if cut > len(row) // 2 else ''  # a very long word is cut where the row ends
            parts[-1] = row[:len(row) - len(tail)]
            parts.append(tail)
            used, room = sum(map(cell_width, tail)), rest
        parts[-1] += ch
        used += w
    return parts


def _rows(line):
    """One line of plain output as the rows the picture has room for, set in like the first one."""
    if '\x1b' in line or '\r' in line or sum(map(cell_width, line)) <= COLS:
        return [line]
    pad = line[:len(line) - len(line.lstrip(' '))][:COLS // 2]
    first, *more = _split(line, COLS, COLS - len(pad))
    return [first.rstrip(' '), *(pad + part.rstrip(' ') for part in more)]


def _segments(text, color, bold):
    """[text, colour, bold] runs; a wide character is a run of its own, marked so it is drawn 2 columns wide."""
    out = []
    for ch in text:
        w = cell_width(ch)
        if w == 2:
            out.append([ch, color, bold, 1])
        elif out and (w == 0 or len(out[-1]) == 3):
            out[-1][0] += ch
        else:
            out.append([ch, color, bold])
    return out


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
        w = cell_width(ch)
        row = self.rows[self.r]
        if not w or (row and self.c and self._joined(row)):  # an accent, or the next part of a joined emoji
            i = min(self.c, len(row)) - 1
            while i > 0 and not row[i][0]:
                i -= 1
            if i >= 0:
                row[i] = (row[i][0] + ch, *row[i][1:])
                self.dirty.add(self.r)
            return
        if self.c + w > COLS:
            self.move(self.r + 1, 0)
            row = self.rows[self.r]
        row.extend([(' ', '', 0)] * (self.c - len(row)))
        if self.c < len(row) and not row[self.c][0]:  # writing on the second half of a wide one
            row[self.c - 1] = (' ', '', 0)
        end = self.c + w
        if end < len(row) and not row[end][0]:
            row[end] = (' ', '', 0)
        # A wide character is followed by an empty cell, so columns stay in line.
        row[self.c:end] = [(ch, self.color, self.bold), ('', self.color, self.bold)][:w]
        self.c = end
        self.dirty.add(self.r)

    def _joined(self, row):
        """The cell before the cursor ends in a zero width joiner."""
        for i in range(min(self.c, len(row)) - 1, -1, -1):
            if row[i][0]:
                return row[i][0].endswith('\u200d')
        return False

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
                for seg in _segments(ch, color, bold):
                    if segs and len(seg) == 3 and segs[-1][1:] == [color, bold]:
                        segs[-1][0] += seg[0]
                    else:
                        segs.append(seg)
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
                parts = _split(cmd, COLS - len(prompt) - 2, COLS - 4)
                for i, part in enumerate(parts):
                    lead = [prompt + ' ', 'p', 1] if i == 0 else ['    ', '', 0]
                    screen.move(screen.r, 0)
                    share = dur * len(part) / max(len(cmd), 1)
                    ops.append({'t': 0 if ready else round(t, 3), 'r': screen.r,
                                's': [lead, *_segments(part, 'c', 0)], 'd': round(share, 3)})
                    t += share
                    screen.move(screen.r + 1, 0)
                t += 0.5
                typed_before, output = True, False
            else:
                for line in str(item['out']).rstrip('\n').split('\n'):
                    screen.feed('\n'.join(_rows(line)) + '\n')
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


# ------------------------------------------------------------------ diagram

MOVE, REST = 0.9, 0.45


def _edges(d):
    out = []
    for e in d.get('edges') or []:
        if isinstance(e, dict):
            out.append(dict(e))
        else:
            out.append({'from': e[0], 'to': e[1], **({'label': e[2]} if len(e) > 2 else {})})
    return out


def check_diagram(d):
    nodes = d.get('nodes')
    if not isinstance(nodes, list) or not 3 <= len(nodes) <= 8:
        return ['diagram needs "nodes": 3 to 8 of {"id": ..., "label": ...}']
    if any(not isinstance(n, dict) or not n.get('id') or not n.get('label') for n in nodes):
        return ['each diagram node needs "id" and "label"']
    ids = [n['id'] for n in nodes]
    if len(set(ids)) != len(ids):
        return ['diagram node ids must be different']
    try:
        edges = _edges(d)
        used = [x for e in edges for x in (e['from'], e['to'])] + list(d.get('path') or [])
    except (IndexError, KeyError, TypeError):
        return ['each diagram edge is ["from", "to"] or {"from": ..., "to": ..., "label": ...}']
    if not edges:
        return ['diagram needs "edges"']
    unknown = sorted({str(x) for x in used if x not in ids})
    if unknown:
        return [f'diagram edges or path name unknown nodes: {", ".join(unknown)}']
    out = []
    if len(edges) > 12:
        out.append(f'diagram with {len(edges)} edges cannot be read. Keep 12 or fewer, or split it in two scenes.')
    if any(e['from'] == e['to'] for e in edges):
        out.append('a diagram edge from a node to itself cannot be drawn. Put the words in the node "note".')
    long = [str(e['label']) for e in edges if len(str(e.get('label') or '')) > 16]
    if long:
        out.append(f'edge label "{long[0]}" is over 16 characters. Make it shorter, or move the words to a node "note".')
    return out


def diagram(d, base):
    nodes, edges = [dict(n) for n in d['nodes']], _edges(d)
    ids = [n['id'] for n in nodes]
    out = {i: [e for e in edges if e['from'] == i] for i in ids}
    # An edge that closes a loop is a "back" edge: it does not push its target to the right.
    state, order = {}, []

    def visit(i):
        state[i] = 1
        for e in out[i]:
            if state.get(e['to']) == 1:
                e['back'] = True
            elif e['to'] not in state:
                visit(e['to'])
        state[i] = 2
        order.insert(0, i)

    for i in ids:
        if i not in state:
            visit(i)
    by_id = {n['id']: n for n in nodes}
    names = list(d.get('lanes') or [])
    for n in nodes:
        if n.get('lane') and n['lane'] not in names:
            names.append(n['lane'])
    if names and any(not n.get('lane') for n in nodes):
        raise ValueError('give every node a "lane", or none of them')
    col, taken = {i: 0 for i in ids}, set()
    for i in order:
        lane = by_id[i].get('lane')
        # In lanes an arrow to another lane can go straight down, which keeps the picture narrow.
        while names and (lane, col[i]) in taken:
            col[i] += 1
        taken.add((lane, col[i]))
        for e in out[i]:
            if not e.get('back'):
                step = 0 if names and by_id[e['to']].get('lane') != lane else 1
                col[e['to']] = max(col[e['to']], col[i] + step)
    cols = max(col.values()) + 1
    lanes, row, rows = [], {}, 0
    for name in names or [None]:
        stack = {}
        for i in ids:
            if (by_id[i].get('lane') if names else None) == name:
                row[i] = rows + stack.get(col[i], 0)
                stack[col[i]] = stack.get(col[i], 0) + 1
        high = max(stack.values(), default=1)
        if name:
            lanes.append({'name': name, 'row': rows, 'rows': high})
        rows += high
    if not names and rows == 1 and cols > 4:  # a long chain turns back on a second row
        half = (cols + 1) // 2
        for i in ids:
            if col[i] >= half:
                col[i], row[i] = 2 * half - 1 - col[i], 1
        cols, rows = half, 2
    path = list(d.get('path') or [])
    if len(path) < 2:
        path, seen = [order[0]], {order[0]}
        while True:
            nxt = [e['to'] for e in out[path[-1]] if e['to'] not in seen]
            if not nxt:
                break
            path.append(nxt[0])
            seen.add(nxt[0])
        if len(path) < 2:
            path = [edges[0]['from'], edges[0]['to']]
    for n in nodes:
        n['col'], n['row'] = col[n['id']], row[n['id']]
    return {**d, 'nodes': nodes, 'edges': edges, 'lanes': lanes, 'cols': cols, 'rows': rows, 'path': path,
            '_start': 0.8, '_move': MOVE, '_rest': REST,
            '_end': round(0.8 + (len(path) - 1) * (MOVE + REST), 2)}


# ------------------------------------------------------------------ code

MAX_LINES, MAX_COLS = 18, 96
EXT = {'.py': 'python', '.js': 'javascript', '.mjs': 'javascript', '.ts': 'typescript', '.tsx': 'typescript',
       '.jsx': 'javascript', '.go': 'go', '.rs': 'rust', '.java': 'java', '.c': 'c', '.h': 'c', '.cpp': 'c',
       '.cs': 'java', '.rb': 'ruby', '.sh': 'shell', '.sql': 'sql', '.yml': 'yaml', '.yaml': 'yaml',
       '.toml': 'toml', '.json': 'json'}
WORDLIST = ('and as assert async await break case catch class const continue def default defer del do elif else '
            'end enum except export extends false False finally fn for from func function go if impl implements '
            'import in interface is lambda let match mod mut new nil None not null of or package pass pub raise '
            'return select self static struct super switch this throw trait true True try type typeof use var '
            'void while with yield echo then fi done').split()
SQL_WORDS = ('select from where join left right inner on group by order limit insert into values update set delete '
             'create table index and or not null as having union distinct').split()


def _pattern(lang):
    if lang in ('python', 'ruby', 'shell', 'yaml', 'toml'):
        comment = r'(?<![\w$])#[^\n]*'
    elif lang == 'sql':
        comment = r'--[^\n]*|/\*[\s\S]*?\*/'
    else:
        comment = r'//[^\n]*|/\*[\s\S]*?\*/'
    string = r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\])*`|'
    string += r"'(?:\\.|[^'\\\n])'" if lang == 'rust' else r"'(?:\\.|[^'\\\n])*'"
    return re.compile(rf'(?P<m>{comment})|(?P<q>{string})|(?P<n>\b\d[\d_.xXa-fA-F]*\b)|(?P<w>[A-Za-z_]\w*)')


def tokens(text, lang):
    """The text as lines of [piece, class]: k keyword, q string, n number, m comment, fn call."""
    words = set(SQL_WORDS if lang == 'sql' else WORDLIST)
    lines, pos = [[]], 0

    def add(piece, cls):
        for i, part in enumerate(piece.split('\n')):
            if i:
                lines.append([])
            if not part:
                continue
            if lines[-1] and lines[-1][-1][1] == cls:
                lines[-1][-1][0] += part
            else:
                lines[-1].append([part, cls])

    for m in _pattern(lang).finditer(text):
        add(text[pos:m.start()], '')
        kind, piece = m.lastgroup, m.group(0)
        if kind == 'w':
            if (piece.lower() if lang == 'sql' else piece) in words:
                kind = 'k'
            else:
                kind = 'fn' if text[m.end():m.end() + 1] == '(' else ''
        add(piece, kind)
        pos = m.end()
    add(text[pos:], '')
    return lines


def _block(d, key, base):
    if d.get(key + '_file'):
        text = (Path(base) / d[key + '_file']).read_text(encoding='utf-8')
    else:
        text = d.get(key) or ''
        text = '\n'.join(text) if isinstance(text, list) else str(text)
    return text.replace('\r', '').replace('\t', '    ').strip('\n')


def check_code(d):
    if all(d.get(k) or d.get(k + '_file') for k in ('before', 'after')):
        return []
    return ['code needs "before" and "after" (text), or "before_file" and "after_file"']


def code(d, base):
    import difflib
    lang = d.get('lang') or EXT.get(Path(d.get('after_file') or d.get('file') or '').suffix.lower(), '')
    old, new = _block(d, 'before', base), _block(d, 'after', base)
    a, b = old.split('\n'), new.split('\n')
    if max(len(a), len(b)) > MAX_LINES or max(map(len, a + b)) > MAX_COLS:
        raise ValueError(f'code shows at most {MAX_LINES} lines of {MAX_COLS} characters. Cut to the part that changed.')
    ta, tb = tokens(old, lang), tokens(new, lang)
    lines = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == 'equal':
            lines += [{'kind': 'same', 'segs': s} for s in tb[j1:j2]]
        else:
            lines += [{'kind': 'del', 'segs': s} for s in ta[i1:i2]]
            lines += [{'kind': 'add', 'segs': s} for s in tb[j1:j2]]
    mark = 1.4  # the old code is read first
    gone = mark + 1.0
    t = gone + (0.6 if any(x['kind'] == 'del' for x in lines) else 0)
    for x in lines:
        if x['kind'] == 'del':
            x['at'] = gone
        elif x['kind'] == 'add':
            x['at'] = round(t, 2)
            t += 0.3
    return {**d, 'lang': lang, '_lines': lines, '_mark': mark, '_turn': gone, '_wide': max(map(len, a + b)),
            '_tall': max(len(a), len(b)), '_end': round(t + 0.2, 2)}


# ------------------------------------------------------------------ tour

def picture(base, name, what):
    """A local picture as a data URI, or a message that says which one is missing."""
    import scenes  # imported here: scenes imports this module
    path = Path(base) / str(name)
    if not path.is_file():
        raise ValueError(f'{what}: no such picture {path}. Fix "image" (the path starts at the config folder).')
    if path.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.svg'):
        raise ValueError(f'{what}: {path.name} is not a picture. Use png, jpg or webp.')
    return scenes.data_uri(path)


def check_tour(d):
    shots = d.get('shots')
    if not isinstance(shots, list) or not 1 <= len(shots) <= 8:
        return ['tour needs "shots": 1 to 8 of {"image": ..., "click": [x%, y%], "caption": ...}']
    out = []
    each = d.get('each', 2.6)
    if not (isinstance(each, (int, float)) and 1 <= each <= 6):
        out.append(f'tour "each" is the seconds per shot without a click, 1 to 6, got {each!r}')
    for i, s in enumerate(shots, 1):
        if not isinstance(s, dict) or not s.get('image') or not s.get('caption'):
            out.append(f'shot {i}: needs "image" and "caption"')
            continue
        click = s.get('click')
        if click is not None:
            ok = (isinstance(click, list) and len(click) == 2
                  and all(isinstance(v, (int, float)) and 0 <= v <= 100 for v in click))
            if not ok:
                out.append(f'shot {i}: "click" is [x, y] in percent of the picture, 0 to 100, got {click!r}')
        zoom = s.get('zoom')
        if zoom is not None and not (isinstance(zoom, (int, float)) and 1 <= zoom <= 3):
            out.append(f'shot {i}: "zoom" is a number from 1 (none) to 3, got {zoom!r}')
    return out


def tour(d, base):
    shots, t = [], 0.0
    for i, s in enumerate(d['shots'], 1):
        click = s.get('click')
        shots.append({**s, 'image': picture(base, s['image'], f'shot {i}'), 'at': round(t, 2),
                      'zoom': s.get('zoom', 1.6) if click else 1})
        end = t + (2.0 if click else 0.4)  # when the last thing of this shot has moved
        t += 3.6 if click else d.get('each', 2.6)
    return {**d, 'shots': shots, '_end': round(end, 2)}


# ------------------------------------------------------------------ social

def check_social(d):
    out = [f'social needs "{k}"' for k in ('title', 'repo') if not d.get(k)]
    for key, limit in (('title', 70), ('line', 110), ('repo', 60), ('prompt', 60)):
        if len(str(d.get(key) or '')) > limit:
            out.append(f'social "{key}" holds {limit} characters. Make it shorter.')
    return out


def social(d, base):
    out = {**d, '_end': 0}
    if d.get('image'):
        out['image'] = picture(base, d['image'], 'social')
    return out
