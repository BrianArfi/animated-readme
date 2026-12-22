# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""`readme.py init [DIR]`: a scene config and a README draft, prefilled from the facts."""
import json
import os
import re
import sys
from pathlib import Path

import facts as F
import scenes as S

TYPES = ('cli', 'library', 'app', 'service', 'skill', 'course', 'template')
WANT = {  # the scenes that fit each type, in README order
    'cli': ('hero', 'terminal', 'how-it-works'),
    'library': ('hero', 'code', 'how-it-works'),
    'app': ('hero', 'tour', 'compare'),
    'service': ('hero', 'diagram', 'numbers'),
    'skill': ('hero', 'before-after', 'how-it-works'),
    'course': ('hero', 'how-it-works', 'numbers'),
    'template': ('hero', 'tour', 'before-after'),
}
# used while a template is not in scenes.TEMPLATES
FALLBACK = {'terminal': 'how-it-works', 'code': 'before-after', 'tour': 'how-it-works', 'compare': 'before-after',
            'diagram': 'how-it-works', 'numbers': 'before-after', 'bars': 'before-after', 'social': None}
HEADINGS = {'hero': None, 'before-after': 'Before and after', 'how-it-works': 'How it works',
            'terminal': 'See it run', 'code': 'The code, before and after', 'tour': 'A short tour',
            'compare': 'How it compares', 'diagram': 'How it works', 'numbers': 'In numbers', 'bars': 'Results',
            'social': None}


def detect(d):
    """A guess of the project type from the facts. --type overrides it."""
    entry = ' '.join(x['value'] for x in d['entry'])
    if any(x['value'].startswith('skill ') for x in d['entry']):
        return 'skill'
    if 'EXPOSE' in entry:
        return 'service'
    if d['commands'] or d['flags'] or ' -> ' in entry:
        return 'cli'
    if any(x['value'].startswith('npm run ') for x in d['install']):
        return 'app'
    return 'library'


def scene_names(kind):
    out = []
    for want in (*WANT[kind], 'social'):
        name = want if want in S.TEMPLATES else FALLBACK.get(want)
        if name and name not in out:
            out.append(name)
    if len(out) < 3 and 'before-after' not in out:
        out.insert(1, 'before-after')
    return out


def scene_data(name, d):
    title = d['name']['value'] if d['name'] else 'TODO: name'
    about = d['about']['value'] if d['about'] else 'TODO: one sentence on what it does'
    install = d['install'][0]['value'] if d['install'] else 'TODO: install command'
    commands = [x['value'] for x in d['commands']][:3]
    todo_steps = [{'title': 'TODO: step %d' % i, 'items': ['TODO: what happens']} for i in (1, 2, 3)]
    if name == 'hero':
        return {'eyebrow': title, 'title': 'TODO: the outcome for the user, with **the key words**',
                'subtitle': about, 'prompt': 'TODO: what the user types first',
                'lines': ['TODO: first thing that happens', 'TODO: second thing'],
                'result': {'title': 'TODO: what they get', 'items': ['TODO', 'TODO']}}
    if name == 'before-after':
        return {'title': 'Without %s' % title, 'caption': 'Illustration.',
                'before': [{'tag': 'TODO', 'text': 'TODO: one real frustration'} for _ in range(3)],
                'prompt': 'TODO: the command or request', 'lines': ['TODO: what it does'],
                'after': ['TODO: what is better, one line per frustration'] * 3}
    if name == 'how-it-works':
        steps = todo_steps
        steps[0] = {'title': 'Install', 'items': ['`%s`' % install]}
        if commands:
            steps[1] = {'title': 'TODO: step 2', 'items': ['`%s`' % c for c in commands]}
        steps[2]['highlight'] = True
        return {'title': 'How it works', 'steps': steps}
    # The shapes below follow the 1.0 plan of the newer templates.
    if name == 'terminal':
        lines = [{'cmd': install}]
        lines += [{'cmd': '%s %s' % (title, c)} for c in commands] or [{'cmd': 'TODO: a real command'}]
        return {'title': title, 'lines': lines + [{'out': 'TODO: paste the real output'}]}
    if name == 'code':
        return {'title': title, 'lang': (d['languages'][0]['name'].lower() if d['languages'] else 'text'),
                'before': 'TODO: the code without it', 'after': 'TODO: the code with it'}
    if name == 'tour':
        images = [x['file'] for x in d['images'] if x['file'].lower().endswith(('.png', '.jpg', '.jpeg'))]
        return {'steps': [{'image': p, 'click': [50, 50], 'caption': 'TODO: what this screen shows'}
                          for p in images[:3] or ['TODO: path of a real screenshot']]}
    if name == 'compare':
        return {'title': 'How %s compares' % title, 'columns': [title, 'TODO: the other way'],
                'rows': [{'label': 'TODO: what matters', 'cells': ['TODO', 'TODO']} for _ in range(3)]}
    if name == 'diagram':
        return {'title': 'How it works',
                'nodes': [{'id': i, 'label': 'TODO: %s' % i} for i in ('input', 'service', 'output')],
                'edges': [['input', 'service'], ['service', 'output']]}
    if name == 'numbers':
        return {'numbers': [{'value': 'TODO', 'label': 'TODO: a measured number'} for _ in range(2)],
                'source': 'TODO: how to measure it again'}
    if name == 'bars':
        return {'bars': [{'label': 'TODO', 'value': 'TODO'} for _ in range(2)], 'source': 'TODO: how to measure it'}
    return {'title': title, 'subtitle': about}  # social


def config(d, kind, style=None):
    scenes = []
    for name in scene_names(kind):
        data = scene_data(name, d)
        for key, _ in S.TEMPLATES.get(name, {}).get('need', []):
            data.setdefault(key, 'TODO')
        scene = {'name': name, 'template': name, 'gif': 'docs/%s.gif' % name}
        if name in ('hero', 'social'):
            scene['still'] = 'docs/%s.png' % name
        scene['alt'] = 'TODO: describe what this picture shows, in order, for someone who cannot see it.'
        scene['data'] = data
        scenes.append(scene)
    return {'style': style, 'scenes': scenes} if style else {'scenes': scenes}


def fence(lines, lang='bash'):
    return ['```%s' % lang, *lines, '```', '']


def draft(d, kind, cfg):
    title = d['name']['value'] if d['name'] else 'TODO: name'
    names = [s['name'] for s in cfg['scenes']]

    def picture(name):
        return ['![TODO: alt text for the %s picture](docs/%s.gif)' % (name, name), '']

    out = ['# %s' % title, '', 'TODO: one line about the outcome for the user.', '',
           d['about']['value'] if d['about'] else 'TODO: one or two sentences on what it does.', '']
    if 'hero' in names:
        out += picture('hero')
    out += ['## Sound familiar?', '', '- TODO: a moment the user already lives through', '- TODO', '- TODO', '',
            '## Who it is for', '', 'TODO: who it is for, and who should not use it.', '']
    # before and after comes first, then how it works, as in the writing guide
    for name in sorted((n for n in names if HEADINGS.get(n)), key=lambda n: n != 'before-after'):
        head = '## ' + HEADINGS[name]
        if head in out:
            out += picture(name)
            continue
        out += [head, '', *picture(name)]
        if name in ('how-it-works', 'diagram'):
            out += ['1. TODO', '2. TODO', '3. TODO', '']
        if name in ('before-after', 'compare'):
            out += ['TODO: say that this is an illustration, if it is one.', '']
    install = [x['value'] for x in d['install'] if not x['value'].startswith(('npm run', 'make '))]
    out += ['## Install', '', *fence(install[:3] or ['TODO: install command'])]
    out += ['## Quick start', '']
    if d['commands']:
        out += fence(['%s %s' % (title, x['value']) for x in d['commands'][:5]])
    else:
        out += fence(['TODO: the shortest way to see it work'])
    if d['flags'] and kind == 'cli':
        out += ['## Options', '', '| option | what it does |', '|---|---|']
        out += ['| `%s` | TODO |' % x['value'] for x in d['flags'][:10]] + ['']
    if d['examples']:
        out += ['## Examples', '', *['- [%s](%s): TODO' % (p, p.replace(' ', '%20')) for p in d['examples'][:5]], '']
    if d['changelog']:
        log = d['changelog'][0]['at'].rsplit(':', 1)[0]
        out += ['## Changes', '', 'See [%s](%s).' % (log, log), '']
    out += ['## Licence', '']
    lic = next((n for n in ('LICENSE', 'LICENSE.md', 'LICENSE.txt', 'COPYING', 'LICENCE') if n in d['_files']), None)
    value = d['license']['value'] if d['license'] else 'TODO: licence'
    out += ['%s, see [%s](%s).' % (value, lic, lic) if lic else '%s.' % value, '']
    return '\n'.join(out)


def run(a):
    root = Path(a.dir)
    if not root.is_dir():
        print('No folder at %s. Type: python readme.py init PATH_TO_PROJECT' % a.dir, file=sys.stderr)
        return 1
    if a.style and a.style not in S.STYLES:
        print('Unknown style "%s". Type: python readme.py render --list-styles' % a.style, file=sys.stderr)
        return 1
    scan = F.Facts(root)
    d = scan.collect()
    d['_files'] = scan.names
    kind = a.type or detect(d)
    cfg = config(d, kind, a.style)
    files = (('readme-scenes.json', json.dumps(cfg, ensure_ascii=False, indent=2) + '\n'),
             ('README.draft.md', draft(d, kind, cfg)))
    written, kept = [], []
    for name, text in files:
        path = root / name
        if os.path.lexists(path) and not a.force:
            kept.append(name)
            continue
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        written.append('%s (%d TODO)' % (name, len(re.findall(r'\bTODO\b', text))))
    if not written:
        print('Nothing written: %s exist. To replace them: python readme.py init %s --force'
              % (' and '.join(kept), a.dir), file=sys.stderr)
        return 1
    print('type: %s%s' % (kind, '' if a.type else ' (guessed, change with --type)'))
    print('wrote: ' + ', '.join(written))
    if kept:
        print('kept: %s (exists, --force replaces it)' % ', '.join(kept))
    else:
        print('scenes: ' + ', '.join(s['name'] for s in cfg['scenes']))
    print('next: fill every TODO, then python readme.py render')
    return 0


def register(sub):
    p = sub.add_parser('init', help='write readme-scenes.json and README.draft.md from the facts')
    p.add_argument('dir', nargs='?', default='.')
    p.add_argument('--style')
    p.add_argument('--type', choices=TYPES)
    p.add_argument('--force', action='store_true', help='replace files that exist')
    p.set_defaults(run=run)
