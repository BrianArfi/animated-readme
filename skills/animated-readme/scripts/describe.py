# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""Alt text of a scene, made from the words on the picture in the order they appear. Nothing is guessed."""
import re

LIMIT = 420
WORDS = {
    'en': {'headline': 'The headline "{}".', 'types': 'A terminal types "{}".', 'prints': 'It prints: {}.',
           'card': 'A card shows {}.', 'before': 'Before: {}.', 'after': 'After: {}.', 'steps': 'Steps of "{}": {}.',
           'then': 'Then: {}.', 'cast': 'A recorded terminal session.', 'screen': 'A screen: {}.',
           'tour': 'A tour of {} screens: {}.', 'numbers': 'Numbers, "{}": {}.', 'bars': 'Bar chart, "{}": {}.',
           'table': 'Table, "{}", with the columns {}.', 'diagram': 'Diagram, "{}": {}.', 'to': '{} to {}',
           'code': 'Code before and after, "{}".', 'yes': 'yes', 'no': 'no', 'more': 'and more'},
    'id': {'headline': 'Judulnya "{}".', 'types': 'Di terminal diketik "{}".', 'prints': 'Hasilnya: {}.',
           'card': 'Kartu hasil: {}.', 'before': 'Sebelum: {}.', 'after': 'Sesudah: {}.', 'steps': 'Langkah "{}": {}.',
           'then': 'Lalu: {}.', 'cast': 'Rekaman sesi terminal.', 'screen': 'Satu layar: {}.',
           'tour': 'Tur {} layar: {}.', 'numbers': 'Angka, "{}": {}.', 'bars': 'Grafik batang, "{}": {}.',
           'table': 'Tabel, "{}", kolomnya {}.', 'diagram': 'Diagram, "{}": {}.', 'to': '{} ke {}',
           'code': 'Kode sebelum dan sesudah, "{}".', 'yes': 'ya', 'no': 'tidak', 'more': 'dan lainnya'},
}


def clean(value):
    text = re.sub(r'\x1b\[[0-9;?]*[@-~]|\*\*|`', '', str('' if value is None else value)).replace('"', "'")
    return ' '.join(text.split()).rstrip('.')


def line_text(item):
    """A line given as text, or as {"cmd"}, {"out"} or {"text"} the way a terminal scene takes it."""
    return next((item[k] for k in ('text', 'out', 'cmd') if item.get(k)), '') if isinstance(item, dict) else item


def _rows(items, most=3):
    """The first lines of what a terminal shows."""
    out = [clean(row) for item in items for row in str(line_text(item)).split('\n')]
    return '; '.join([row for row in out if row][:most])


def some(items, w, most=3):
    """The first few of a list, so that what comes after it is still told."""
    items = [clean(line_text(x)) for x in items or []]
    return '; '.join(items[:most]) + ('; ' + w['more'] if len(items) > most else '')


def _session(d, w):
    out = [w['types'].format(clean(d['prompt']))] if d.get('prompt') else []
    return out + ([w['prints'].format(_rows(d['lines']))] if d.get('lines') else [])


def _hero(d, w):
    card = d.get('result') or {}
    items = ', '.join(clean(line_text(i)) for i in card.get('items') or [])
    told = ': '.join(x for x in ('"%s"' % clean(card.get('title')) if card.get('title') else '', items) if x)
    return [w['headline'].format(clean(d.get('title'))), *_session(d, w), w['card'].format(told) if told else '']


def _before_after(d, w):
    return ['"%s".' % clean(d['title']) if d.get('title') else '',
            w['before'].format(some(d.get('before'), w)), w['after'].format(some(d.get('after'), w))]


def _steps(d, w):
    steps = ['%d, %s%s' % (n, clean(s.get('title')), ' (%s)' % ', '.join(clean(line_text(i)) for i in s['items'])
                           if s.get('items') else '') for n, s in enumerate(d.get('steps') or [], 1)]
    return [w['steps'].format(clean(d.get('title')), '; '.join(steps)), w['then'].format(clean(d['loop'])) if d.get('loop') else '']


def _terminal(d, w):
    out = ['"%s".' % clean(d['title'])] if d.get('title') else []
    if d.get('cast'):
        return [*out, w['cast']]
    for item in d.get('lines') or []:
        if item.get('cmd'):
            out.append(w['types'].format(clean(item['cmd'])))
        elif item.get('out'):
            out.append(w['prints'].format(_rows([item])))
    return out


def _tour(d, w):
    shots = [clean(s.get('caption')) for s in d.get('shots') or []]
    told = '; '.join(s for s in shots if s)
    return ['"%s".' % clean(d['title']) if d.get('title') else '',
            (w['screen'].format(told) if len(shots) == 1 else w['tour'].format(len(shots), told)) if told else '']


def _numbers(d, w):
    return [w['numbers'].format(clean(d.get('title')), '; '.join(
        clean('%s%s%s %s' % (n.get('prefix', ''), n.get('value', ''), n.get('suffix', ''), n.get('label', '')))
        for n in d.get('numbers') or []))]


def _bars(d, w):
    return [w['bars'].format(clean(d.get('title')), '; '.join(
        clean('%s %s%s' % (b.get('label', ''), b.get('value', ''), d.get('unit', ''))) for b in d.get('bars') or []))]


def _compare(d, w):
    def cell(v):
        return w['yes'] if v is True else w['no'] if v is False else clean(v)
    return [w['table'].format(clean(d.get('title')), ', '.join(map(clean, d.get('columns') or []))),
            '; '.join('%s: %s' % (clean(r.get('label')), ', '.join(map(cell, r.get('cells') or []))) for r in d.get('rows') or []) + '.']


def _diagram(d, w):
    names = {n.get('id'): clean(n.get('label') or n.get('id')) for n in d.get('nodes') or []}
    told = []
    for e in d.get('edges') or []:
        a, b, *label = [e.get('from'), e.get('to'), e.get('label')] if isinstance(e, dict) else e
        told.append(w['to'].format(names.get(a, a), names.get(b, b)) + (' (%s)' % clean(label[0]) if label and label[0] else ''))
    return [w['diagram'].format(clean(d.get('title')), ', '.join(told or names.values()))]


def _code(d, w):
    return [w['code'].format(clean(d.get('title'))), clean(d['file']) + '.' if d.get('file') else '']


def _social(d, w):
    return [clean(d.get('title')) + '.', clean(d['line']) + '.' if d.get('line') else '']


MAKE = {'hero': _hero, 'before-after': _before_after, 'how-it-works': _steps, 'terminal': _terminal, 'tour': _tour,
        'numbers': _numbers, 'bars': _bars, 'compare': _compare, 'diagram': _diagram, 'code': _code, 'social': _social}


def describe(scene, lang=None):
    w = WORDS.get(str(lang or 'en').lower().split('-')[0], WORDS['en'])
    text = ' '.join(p for p in MAKE.get(scene.get('template'), _social)(scene.get('data') or {}, w) if p)
    if len(text) <= LIMIT:
        return text
    cut = text[:LIMIT - len(w['more']) - 3]
    at = max(cut.rfind(mark) for mark in ('; ', ', ', '. '))
    return '%s, %s.' % ((cut[:at] if at > 80 else cut).rstrip(' .,;:'), w['more'])
