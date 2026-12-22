# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / 'skills' / 'animated-readme'
sys.path.insert(0, str(SKILL / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import engine  # noqa: E402

EXAMPLE = json.loads((ROOT / 'docs/src/readme-scenes.json').read_text(encoding='utf-8'))
# The README shows no before-after any more; its example scene lives with the tests.
BEFORE_AFTER = json.loads((ROOT / 'tests/before-after.json').read_text(encoding='utf-8'))['scenes']


def example(name):
    """A fresh copy of one example scene."""
    return json.loads(json.dumps(next(s for s in EXAMPLE['scenes'] + BEFORE_AFTER if s['name'] == name)))


def small(name='how-it-works', **over):
    """A short, cheap version of a scene, without a still."""
    s = example(name)
    s.pop('still', None)
    s.update(gif='out/%s.gif' % name, seconds=2, fps=5)
    s.update(over)
    return s


@pytest.fixture(scope='session')
def browser():
    with engine.open_browser() as b:
        yield b
