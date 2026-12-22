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
}


def fixture(name, tmp_path):
    """A fresh scene of a template, its input files written into tmp_path."""
    if name not in DATA:
        return example(name)
    return {'name': name, 'template': name, 'gif': f'out/{name}.gif', 'alt': ALT,
            'data': DATA[name](Path(tmp_path))}
