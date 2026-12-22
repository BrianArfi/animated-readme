# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
import json

import pytest
import scenes as S
import template_inputs as T
from fixtures import png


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
