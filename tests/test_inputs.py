# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
import json

import scenes as S
import template_inputs as T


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
