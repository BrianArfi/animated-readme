# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
import json

import pytest
import readme
import scenes as S
import template_inputs as T
from describe import describe
from fixtures import DATA, fixture, png


def test_cast_file(tmp_path):
    events = [{'version': 2, 'width': 80, 'height': 24}, [0.1, 'o', '$ make\r\n'], [0.2, 'o', '\x1b[32m10%\x1b[0m'],
              [9.0, 'o', '\r\x1b[K\x1b[32mdone\x1b[0m\r\n'], [9.1, 'i', 'x']]
    (tmp_path / 'a.cast').write_text('\n'.join(json.dumps(e) for e in events), encoding='utf-8')
    data = S.scene_data({}, {'template': 'terminal', 'data': {'cast': 'a.cast'}}, tmp_path)
    last = {o['r']: ''.join(s[0] for s in o['s']) for o in data['_ops']}
    assert last[0] == '$ make' and last[1] == 'done'
    assert any(s[1] == T.ANSI[2] for o in data['_ops'] for s in o['s'])
    assert data['_end'] < 4, 'a long wait is cut short'


def test_diagram_layout():
    nodes = [{'id': str(i), 'label': 'box'} for i in range(6)]
    chain = [[str(i), str(i + 1)] for i in range(5)] + [['5', '0']]
    got = T.diagram({'nodes': nodes, 'edges': chain}, '.')
    assert got['rows'] == 2 and got['cols'] == 3 and got['path'] == [str(i) for i in range(6)]
    assert len({(n['col'], n['row']) for n in got['nodes']}) == 6


def test_code_diff_and_tokens():
    got = T.code({'before': 'a = 1\nprint(a)  # old', 'after': 'a = 2\nprint(a)  # old', 'lang': 'python'}, '.')
    assert [x['kind'] for x in got['_lines']] == ['del', 'add', 'same']
    assert ['print', 'fn'] in got['_lines'][2]['segs'] and ['# old', 'm'] in got['_lines'][2]['segs']


def test_input_checks():
    def said(template, data):
        scene = {'name': 'x', 'template': template, 'gif': 'x.gif', 'alt': 'a' * 60, 'data': data}
        return ' '.join(S.problems({'scenes': [scene]}))
    assert 'lines' in said('terminal', {}) and not said('terminal', {'lines': [{'cmd': 'ls'}]})
    assert 'source' in said('numbers', {'numbers': [{'value': 1, 'label': 'a'}] * 2})


def test_tour_and_social_checks(tmp_path):
    shot = png(tmp_path / 'a.png', 40, 30)

    def said(template, data, **out):
        out = out or {'gif': 'x.gif'}
        return ' '.join(S.problems({'scenes': [{'name': 'x', 'template': template, 'alt': 'a' * 60, 'data': data, **out}]}))

    one = {'image': shot, 'caption': 'Press send', 'click': [50, 50]}
    assert not said('tour', {'shots': [one]})
    assert '0 to 100' in said('tour', {'shots': [{**one, 'click': [640, 20]}]})
    assert not said('tour', {'shots': [one] * 8})
    assert '1 to 8' in said('tour', {'shots': [one] * 9})
    with pytest.raises(ValueError, match='shot 1: no such picture .*gone.png'):
        S.scene_data({}, {'template': 'tour', 'data': {'shots': [{**one, 'image': 'gone.png'}]}}, tmp_path)
    card = {'title': 'parcel-kit', 'repo': 'tallyfox/parcel-kit'}
    assert not said('social', card, still='s.png')
    assert 'no "gif"' in said('social', card, gif='s.gif', still='s.png')
    assert 'repo' in said('social', {'title': 'parcel-kit'}, still='s.png')
    assert not said('terminal', {'lines': [{'cmd': 'ls'}]}, still='t.png'), 'a still alone is enough'
    assert 'missing "gif"' in said('terminal', {'lines': [{'cmd': 'ls'}]}, seconds=4)


def test_stars_show_only_where_they_mark_a_word(tmp_path):
    data = {'title': 'a **b**', 'line': 'the **exact spot** on 2 ** 3', 'repo': 'x/y'}
    got = S.scene_data({}, {'template': 'social', 'data': data}, tmp_path)
    assert (got['title'], got['line']) == ('a **b**', 'the exact spot on 2 ** 3')
    code = {'title': 't', 'before': 'f(**a, **b)', 'after': 'f(a)'}
    assert S.scene_data({}, {'template': 'code', 'data': code}, tmp_path)['before'] == code['before']


def test_diagram_that_cannot_be_read_is_refused():
    nodes = [{'id': i, 'label': i} for i in 'abc']
    said = lambda edges: ' '.join(T.check_diagram({'nodes': nodes, 'edges': edges}))
    assert not said([['a', 'b', 'short']])
    assert '16 characters' in said([['a', 'b', 'a label that is far too long']])
    assert 'itself' in said([['a', 'a']])
    assert '12 or fewer' in said([['a', 'b']] * 13)


@pytest.mark.parametrize('line', ['ログを読み込みました | ok', '🚀 launched the build | ok'])
def test_wide_characters_take_two_columns(line):
    data = T.terminal({'title': 't', 'lines': [{'out': line}, {'cmd': 'echo ' + line * 8}]}, '.')
    cells = lambda op: sum(2 if len(s) == 4 else len(s[0]) for s in op['s'])
    assert cells(data['_ops'][0]) == sum(T.cell_width(c) for c in line) > len(line)
    assert [s[0] for s in data['_ops'][0]['s'] if len(s) == 4] == [c for c in line if T.cell_width(c) == 2]
    assert len(data['_ops']) > 2 and all(cells(o) <= T.COLS for o in data['_ops'])


def test_joined_emoji_and_overwrite():
    screen = T.Screen()
    screen.feed('👩\u200d💻|e\u0301|')
    assert screen.c == 5  # one emoji of two columns, then | é |
    screen.feed('\rx')
    assert [c[0] for c in screen.rows[0]][:2] == ['x', ' ']


def test_tour_each_sets_the_pace():
    shots = [{'image': 'a.png', 'caption': 'one'}, {'image': 'b.png', 'caption': 'two'}]
    assert not T.check_tour({'shots': shots, 'each': 1.5})
    assert 'each' in T.check_tour({'shots': shots, 'each': 0.2})[0]


def test_every_field_a_template_reads_is_listed():
    """A field that is missing from the list would get a false "is not shown" warning."""
    import re
    made_here = {'diagram': {'cols', 'rows'}}
    for name, spec in S.TEMPLATES.items():
        page = (S.TEMPLATE_DIR / (name + '.html')).read_text(encoding='utf-8')
        used = {k for k in re.findall(r'\bD\.([A-Za-z_]\w*)', page) if not k.startswith('_')}
        listed = {*spec['keys'].split(), 'title', 'theme'}
        assert used - listed - made_here.get(name, set()) == set(), name


def test_unknown_field_is_said_with_the_right_name():
    scene = {'name': 'n', 'template': 'numbers', 'data': {'title': 'A', 'numbers': [], 'sources': 'x', 'zzz': 1}}
    first, second = S.unknown_keys(scene)
    assert '"sources" is not a field of numbers' in first and 'Did you mean "source"?' in first
    assert 'Fields: numbers source' in second
    assert S.unknown_keys({'name': 'own', 'html': 'a.html', 'data': {'x': 1}}) == []


def test_missing_language_shows_what_to_add():
    cfg = {'scenes': [{'name': 'hero', 'template': 'hero', 'data': {}}]}
    with pytest.raises(ValueError) as e:
        S.localize(cfg, 'id')
    assert '"lang": {"id": {"hero": {"data": {"title": "..."}}}}' in str(e.value)


def test_long_terminal_lines_break_between_words():
    text = 'claude "turn the meeting notes of last Tuesday into a short list of decisions, with one owner for each of them"'
    parts = T._split(text, 60, 58)
    assert ''.join(parts) == text and len(parts) == 2 and parts[0].endswith(' ')
    assert all(sum(map(T.cell_width, p.rstrip(' '))) <= 60 for p in parts)
    assert ''.join(T._split('x' * 150, 60, 58)) == 'x' * 150                # one long word: cut at the end of the row
    rows = T._rows('  - ' + 'word ' * 30)
    assert len(rows) == 2 and rows[1].startswith('  word') and not rows[0].endswith(' ')
    assert T._rows('\x1b[31m' + 'a b ' * 40) == ['\x1b[31m' + 'a b ' * 40]     # colours: the screen itself cuts it


@pytest.mark.parametrize('name', sorted(S.TEMPLATES))
def test_alt_text_is_made_from_the_words_on_the_picture(name, tmp_path):
    scene = fixture(name, tmp_path)
    text = describe(scene)
    assert 40 <= len(text) <= 420 and text.endswith('.') and '[object' not in text and '**' not in text, text
    title = str(scene['data']['title']).replace('**', '').rstrip('.')
    assert title in text
    if name in ('hero', 'before-after', 'compare', 'numbers', 'terminal'):
        assert describe(scene, 'id') != text and title in describe(scene, 'id-ID')
    if name == 'before-after':
        assert 'After: ' in text                    # a long list before does not push out what comes after


def test_a_scene_without_alt_gets_one_in_its_language():
    scene = {'name': 'speed', 'template': 'bars', 'gif': 'a.gif', 'data': {'title': 'Start', 'bars': [
        {'label': 'old', 'value': 3}, {'label': 'new', 'value': 1}], 'unit': ' s', 'source': 'x'}}
    cfg = {'scenes': [scene, dict(scene, name='mine', alt='Written by hand.')],
           'lang': {'id': {'speed': {'data': {'title': 'Mulai'}}}}}
    assert S.problems(cfg) == []
    assert [s['alt'] for s in readme.localized(cfg, None)['scenes']] == ['Bar chart, "Start": old 3 s; new 1 s.', 'Written by hand.']
    assert readme.localized(cfg, 'id')['scenes'][0]['alt'] == 'Grafik batang, "Mulai": old 3 s; new 1 s.'
    assert readme.localized(dict(cfg, language='id'), None)['scenes'][0]['alt'].startswith('Grafik batang, "Start"')


def test_hero_takes_lines_the_way_a_terminal_scene_does(tmp_path):
    scene = {'template': 'hero', 'data': {'title': 'T', 'lines': [{'out': 'one\ntwo'}, {'cmd': 'three'}, 'four']}}
    assert S.scene_data({}, scene, tmp_path)['lines'] == ['one', 'two', 'three', 'four']
    keep = {'text': 'done', 'ok': True}
    scene = {'template': 'before-after', 'data': {'title': 'T', 'lines': [{'text': 'plain'}, keep]}}
    assert S.scene_data({}, scene, tmp_path)['lines'] == ['plain', keep]


def ready(tmp_path, template, data, **more):
    """The alt text of one scene file, read from disk the way a build does it."""
    scene = {'name': 'a', 'template': template, 'gif': 'a.gif', 'data': data, **more}
    (tmp_path / 'readme-scenes.json').write_text(json.dumps({'scenes': [scene]}), encoding='utf-8')
    return readme.localized(readme.load(tmp_path)[0], None)['scenes'][0]


@pytest.mark.parametrize('template, data, field, want', [
    ('how-it-works', {'steps': ['one', {'title': 'two', 'items': 'a\nb'}]}, 'steps', [{'title': 'one'}, {'title': 'two', 'items': ['a', 'b']}]),
    ('hero', {'result': 'done'}, 'result', {'title': 'done'}),
    ('hero', {'result': ['one', 'two']}, 'result', {'items': ['one', 'two']}),
    ('hero', {'lines': 'one\ntwo'}, 'lines', ['one', 'two']),
    ('before-after', {'before': ['one', {'tag': 'x', 'text': 'two'}], 'after': 'b'}, 'before', [{'text': 'one'}, {'tag': 'x', 'text': 'two'}]),
    ('before-after', {'before': 'a', 'after': [{'text': 'one'}, 'two']}, 'after', ['one', 'two']),
])
def test_plain_text_stands_for_a_list_a_card_or_a_step(tmp_path, template, data, field, want):
    scene = ready(tmp_path, template, {'title': 'T', **data})
    assert scene['data'][field] == want and scene['alt']


@pytest.mark.parametrize('template, data, more, told', [
    ('how-it-works', {'steps': list('abcde')}, {}, '"steps" has 5 steps and the picture shows 4'),
    ('how-it-works', {'steps': [{'name': 'a'}]}, {}, 'each step needs "title"'),
    ('before-after', {'before': list('abcdefg'), 'after': ['x']}, {}, '"before" has 7 cards and the picture shows 6'),
    ('before-after', {'before': [{'tag': 'a'}], 'after': ['x']}, {}, 'each "before" card needs "text"'),
    ('before-after', {'before': ['a'], 'after': {'title': 'x'}}, {}, '"after" must be a list'),
    ('hero', {'lines': {'a': 1}}, {}, '"lines" must be a list'),
    ('hero', {'result': {'items': 3}}, {}, '"result" is {"title": ..., "items": [...]}'),
    ('hero', {}, {'alt': ['x']}, '"alt" must be a text'),
    ('hero', {}, {'data': ['T']}, '"data" must be an object'),
])
def test_a_shape_the_picture_cannot_show_is_refused(tmp_path, template, data, more, told):
    with pytest.raises(readme.Problem) as e:
        ready(tmp_path, template, **{'data': {'title': 'T', **data}, **more})
    assert told in str(e.value)


def test_shapes_of_another_language_are_read_too(tmp_path):
    cfg = {'scenes': [{'name': 'a', 'template': 'how-it-works', 'gif': 'a.gif', 'data': {'title': 'T', 'steps': ['one']}}],
           'lang': {'id': {'a': {'data': {'steps': ['satu', 'dua']}}}, 'de': {'a': {'steps': ['eins']}}}}
    (tmp_path / 'readme-scenes.json').write_text(json.dumps(cfg), encoding='utf-8')
    got = readme.load(tmp_path)[0]
    assert readme.localized(got, 'id')['scenes'][0]['data']['steps'] == [{'title': 'satu'}, {'title': 'dua'}]
    assert readme.localized(got, 'de')['scenes'][0]['data']['steps'] == [{'title': 'eins'}]


def test_a_question_in_the_alt_text_keeps_its_mark():
    data = {'title': 'Who wrote it?', 'before': [{'text': 'Is it ok?'}], 'after': ['Yes!']}
    assert describe({'template': 'before-after', 'data': data}) == '"Who wrote it?". Before: Is it ok? After: Yes!'
