# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""One made-up scene per template. The three first templates come from this repo's own config."""
import json
from pathlib import Path

from conftest import example

ALT = 'A made-up scene that shows this template from its first step to its finished state.'

DATA = {
    'terminal': lambda tmp: {'title': 'Ship notes in one command', 'app': 'zsh: ~/parcel-kit', 'lines': [
        {'cmd': 'parcel-kit build --release'},
        {'out': '\x1b[36mreading\x1b[0m 42 modules\n\x1b[33mwarn\x1b[0m  2 unused exports\n\x1b[32mdone\x1b[0m  dist/app.js \x1b[1m184 kB\x1b[0m in 1.3 s'},
        {'cmd': 'parcel-kit test'},
        {'out': '\x1b[32m118 passed\x1b[0m, \x1b[31m0 failed\x1b[0m \x1b[90m(4.2 s)\x1b[0m'}]},
    'numbers': lambda tmp: {'title': 'What changed in version 3', 'numbers': [
        {'value': 4.2, 'suffix': ' s', 'label': 'full test run, was 19 s'},
        {'value': 12400, 'label': 'files checked per run'},
        {'value': 38, 'suffix': '%', 'label': 'smaller release build'}],
        'source': 'bench/results.csv in this repo, 2031-04-02'},
    'bars': lambda tmp: {'title': 'Cold start, median of 30 runs', 'unit': ' ms', 'bars': [
        {'label': 'parcel-kit 3', 'value': 180, 'highlight': True}, {'label': 'parcel-kit 2', 'value': 640},
        {'label': 'shell script', 'value': 1250}, {'label': 'container image', 'value': 2900}],
        'source': 'bench/coldstart.csv, laptop with 8 cores, 2031-04-02'},
    'compare': lambda tmp: {'title': 'Which one fits a small team?', 'columns': ['parcel-kit', 'Make', 'CI only'],
        'highlight': 'parcel-kit', 'rows': [
            {'label': 'Works offline', 'cells': ['yes', 'yes', 'no']},
            {'label': 'Cache between machines', 'cells': ['yes', 'no', 'partly']},
            {'label': 'Setup time', 'cells': ['2 min', '1 hour', 'half a day']},
            {'label': 'Windows without extra tools', 'cells': ['yes', 'partly', 'yes']},
            {'label': 'Config file needed', 'cells': ['no', 'yes', 'yes']}],
        'source': 'each project documentation, read 2031-04-02'},
    'diagram': lambda tmp: {'title': 'What happens to one upload', 'lanes': ['Browser', 'Server', 'Storage'],
        'nodes': [{'id': 'pick', 'label': 'Pick a file', 'lane': 'Browser'},
                  {'id': 'check', 'label': 'Check size', 'note': 'max 2 GB', 'lane': 'Server'},
                  {'id': 'split', 'label': 'Split', 'note': '8 MB parts', 'lane': 'Server'},
                  {'id': 'store', 'label': 'Object store', 'lane': 'Storage'},
                  {'id': 'index', 'label': 'Index', 'note': 'one row each', 'lane': 'Storage'},
                  {'id': 'done', 'label': 'Show link', 'lane': 'Browser'}],
        'edges': [['pick', 'check'], ['check', 'split'], ['split', 'store'], ['store', 'index'], ['index', 'done']]},
    'code': lambda tmp: {'title': 'Retries without the boilerplate', 'file': 'fetch.py', 'lang': 'python',
        'before': 'def fetch(url):\n    for attempt in range(5):\n        try:\n            return get(url, timeout=10)\n'
                  '        except NetworkError:\n            sleep(2 ** attempt)\n    raise GiveUp(url)',
        'after': '@retry(times=5, backoff=2)  # waits 1, 2, 4, 8 s\ndef fetch(url):\n    return get(url, timeout=10)'},
}


def fixture(name, tmp_path):
    """A fresh scene of a template, its input files written into tmp_path."""
    if name not in DATA:
        return example(name)
    return {'name': name, 'template': name, 'gif': f'out/{name}.gif', 'alt': ALT,
            'data': DATA[name](Path(tmp_path))}
