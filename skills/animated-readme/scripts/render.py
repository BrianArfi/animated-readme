#!/usr/bin/env python3
# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""Old entry point, kept: render.py [--config PATH] [--only NAME] [--check] [--list-styles].

The same as `readme.py render`, and it takes the same extra flags.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import readme  # noqa: E402

if __name__ == '__main__':
    sys.exit(readme.main(['render', *sys.argv[1:]]))
