# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""Templates, styles, config checks and page filling. No browser here.

A template is one HTML file in assets/templates/ plus one entry in TEMPLATES:

    'name': {'size': (width, height), 'seconds': 9, 'need': [('key', 'message')],
             'keys': 'the other fields of "data" it reads',
             'seconds_from': fn(data) -> float,          # optional: length follows the data
             'prepare': fn(data, base_dir) -> data}      # optional: read files, inline them

`prepare` runs before the cache key is made, so a changed input file renders the scene again.
The page contract is in references/engine.md.
"""
import base64
import difflib
import hashlib
import json
import mimetypes
import re
from pathlib import Path

import template_inputs as T
from facts import ME

SKILL = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = SKILL / 'assets' / 'templates'
FONT_DIR = SKILL / 'assets' / 'fonts'
SKINS = TEMPLATE_DIR / 'skins.css'

TEMPLATES = {
    'hero': {'size': (1600, 800), 'seconds': 9, 'need': [('title', 'hero needs a "title"')],
             'keys': 'eyebrow subtitle app prompt lines result footnote'},
    'before-after': {'size': (1200, 680), 'seconds': 12,
                     'keys': 'before after beforeLabel afterLabel app time prompt lines caption',
                     'need': [('before', 'before-after needs "before" cards and "after" outcomes'),
                              ('after', 'before-after needs "before" cards and "after" outcomes')]},
    'how-it-works': {'size': (1200, 660), 'seconds': 12, 'need': [('steps', 'how-it-works needs "steps"')],
                     'keys': 'steps loop'},
}


def _spec(name, size, keys, **more):
    """A 1600 px template whose input check and schedule live in template_inputs.py."""
    return {'size': size, 'seconds': 9, 'need': [], 'keys': keys, 'still_end': True, 'check': getattr(T, 'check_' + name),
            'prepare': getattr(T, name), 'seconds_from': T.seconds, **more}


TEMPLATES.update({
    'terminal': _spec('terminal', (1600, 900), 'app lines cast speed prompt max_seconds'),
    'numbers': _spec('numbers', (1600, 700), 'numbers source source_label separator'),
    'bars': _spec('bars', (1600, 800), 'bars unit source source_label'),
    'compare': _spec('compare', (1600, 900), 'columns rows highlight words source source_label'),
    'diagram': _spec('diagram', (1600, 800), 'nodes edges path lanes'),
    'code': _spec('code', (1600, 900), 'before after before_file after_file beforeLabel afterLabel lang file'),
    'tour': _spec('tour', (1600, 900), 'shots each'),
    'social': _spec('social', (1280, 640), 'line repo image prompt subtitle', still_only=True, still_scale=1.0),
})
SIZES = {k: (*v['size'], v['seconds']) for k, v in TEMPLATES.items()}

STYLES = {  # key: display name. Same keys as the shared style gallery.
    'math': 'Math / 3Blue1Brown',
    'typographic': 'Typographic (Swiss mono)',
    'cutpaper': 'Cut paper',
    'sketchbook': 'Sketchbook / crosshatch',
    'riso': 'Risograph',
    'terminal': 'Dark terminal',
    'isometric': 'Isometric blocks',
    'blueprint': 'Blueprint',
    'brutalist': 'Neo brutalism',
    'whiteboard': 'Whiteboard marker',
    'liquid': 'Liquid morph',
    'holo': 'Holographic neon',
    'glass': 'Glass morphism',
    'clay': 'Clay 3D',
    'ascii': 'ASCII art',
    'pixel': 'Pixel art',
    'artdeco': 'Art deco',
}
NO_STYLE = ('none', 'default')  # explicit "keep the built-in look" for one scene
FORMATS = ('gif', 'webp', 'mp4')
NAME_RE = re.compile(r'^[A-Za-z0-9._-]+$')

FONTS = (  # family, file, weights, unicode range
    ('Archivo', 'Archivo-latin-ext', '100 900', 'U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2C60-2C7F,U+A720-A7FF'),
    ('Archivo', 'Archivo-latin', '100 900', 'U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD'),
    ('Inter', 'Inter-latin', '100 900', None),
    ('JetBrains Mono', 'JetBrainsMono-latin-ext', '100 800', 'U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2C60-2C7F,U+A720-A7FF'),
    ('JetBrains Mono', 'JetBrainsMono-latin', '100 800', 'U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD'),
)

# Runs before the template script. The templates animate some parts with the Web Animations API and
# a fixed easing; this lets a skin's --ease reach those too. No timers, no randomness.
SKIN_JS = ('(function(){var A=Element.prototype.animate;Element.prototype.animate=function(k,o){'
           "if(o&&o.easing==='cubic-bezier(.2,.8,.2,1)'){var e=getComputedStyle(document.documentElement)"
           ".getPropertyValue('--ease').trim();if(e)o.easing=e;}return A.call(this,k,o);};})();")

_font_css = None


def font_css():
    """@font-face rules with the bundled fonts as data URIs, so a render needs no network."""
    global _font_css
    if _font_css is None:
        rules = []
        for family, name, weights, urange in FONTS:
            data = base64.b64encode((FONT_DIR / (name + '.woff2')).read_bytes()).decode('ascii')
            rule = ('@font-face{font-family:"%s";font-style:normal;font-weight:%s;font-display:block;'
                    'src:url(data:font/woff2;base64,%s) format("woff2")' % (family, weights, data))
            if urange:
                rule += ';unicode-range:' + urange
            rules.append(rule + '}')
        _font_css = '\n'.join(rules)
    return _font_css


def data_uri(path):
    """A local file as a data URI, for a template's prepare()."""
    mime = mimetypes.guess_type(str(path))[0] or 'application/octet-stream'
    return 'data:%s;base64,%s' % (mime, base64.b64encode(Path(path).read_bytes()).decode('ascii'))


def bad_style(value):
    """Return an error message when `value` is not a usable style key, else None."""
    if value is None or value in NO_STYLE or value in STYLES:
        return None
    return (f'"style" must be one of {", ".join(sorted(STYLES))} (or "none"), got {value!r}. '
            f'See them: {ME} render --list-styles')


def pick_style(cfg, scene):
    """The style for one scene: the scene's own, else the project's. None means the built-in look."""
    value = scene['style'] if 'style' in scene else cfg.get('style')
    return None if value in (None, *NO_STYLE) else value


def merge(base, over):
    """Deep merge for language overrides: dicts merge, everything else is replaced."""
    if isinstance(base, dict) and isinstance(over, dict):
        out = dict(base)
        for k, v in over.items():
            out[k] = merge(base.get(k), v)
        return out
    return over


def shaped(cfg):
    """The config with the data of every scene, in every language, in the form its template reads."""
    if not isinstance(cfg, dict) or not isinstance(cfg.get('scenes'), list) or not all(isinstance(s, dict) for s in cfg['scenes']):
        return cfg                       # problems() says what is wrong
    kind = {s.get('name'): s.get('template') for s in cfg['scenes']}
    out = {**cfg, 'scenes': [{**s, 'data': T.shaped(s.get('template'), s['data'])} if 'data' in s else s for s in cfg['scenes']]}
    if isinstance(cfg.get('lang'), dict):
        def words(name, over):
            if not isinstance(over, dict):
                return over
            return {**over, 'data': T.shaped(kind.get(name), over['data'])} if 'data' in over else T.shaped(kind.get(name), over)
        out['lang'] = {lang: {n: words(n, over) for n, over in table.items()} if isinstance(table, dict) else table
                       for lang, table in cfg['lang'].items()}
    return out


def localize(cfg, lang):
    """The config with the data of one language applied and outputs moved to <dir>/<lang>/."""
    if not lang:
        return cfg
    table = (cfg.get('lang') or {}).get(lang)
    if table is None:
        have = ', '.join(sorted(cfg.get('lang') or {})) or 'none'
        first = cfg['scenes'][0]
        example = {'lang': {lang: {first['name']: {'data': {'title': '...'}}}}}
        raise ValueError(f'no words for "{lang}" in the scene file (languages there: {have}). Next to "scenes", add '
                         f'{json.dumps(example)[1:-1]} with only the texts that change')
    scenes = []
    for s in cfg['scenes']:
        s = dict(s)
        over = dict(table.get(s['name']) or {})
        s['alt'] = over.pop('alt', '')           # without one it is made from the words of this language
        over = over.pop('data', over)
        s['data'] = merge(s.get('data') or {}, over)
        for key in (*FORMATS, 'still'):
            if s.get(key):
                p = Path(s[key])
                s[key] = (p.parent / lang / p.name).as_posix()
        scenes.append(s)
    return {**cfg, 'scenes': scenes}


def unknown_keys(scene):
    """One warning per field of "data" that the template does not read: a typo would vanish without a word."""
    spec = TEMPLATES.get(scene.get('template'))
    if not spec:
        return []
    known = [*spec['keys'].split(), 'title', 'theme']
    out = []
    for key in scene.get('data') or {}:
        if key not in known:
            near = difflib.get_close_matches(str(key), known, 1, 0.5)
            out.append(f'"{key}" is not a field of {scene["template"]} and is not shown. '
                       + (f'Did you mean "{near[0]}"?' if near else 'Fields: ' + ' '.join(known)))
    return out


def problems(cfg):
    if not isinstance(cfg, dict) or not isinstance(cfg.get('scenes', []), list):
        return ['the config must be an object with a "scenes" list']
    out = []
    names = set()
    msg = bad_style(cfg.get('style'))
    if msg:
        out.append(f'top level: {msg}')
    for i, s in enumerate(cfg.get('scenes', [])):
        where = f'scenes[{i}]'
        if not isinstance(s, dict):
            out.append(f'{where}: must be an object')
            continue
        name = s.get('name')
        if not name:
            out.append(f'{where}: missing "name"')
        elif not NAME_RE.match(str(name)):
            out.append(f'{where}: "name" may use letters, digits, dot, dash and underscore only')
        elif name in names:
            out.append(f'{where}: duplicate name "{name}"')
        names.add(name)
        msg = bad_style(s.get('style'))
        if msg:
            out.append(f'{where}: {msg}')
        t = s.get('template')
        if t not in TEMPLATES and not s.get('html'):
            out.append(f'{where}: "template" must be one of {sorted(TEMPLATES)}, or give your own "html" page')
        if TEMPLATES.get(t, {}).get('still_only'):
            if not s.get('still') or any(s.get(f) for f in FORMATS):
                out.append(f'{where}: {t} is a still picture. Give "still": "docs/{t}.png" and no "gif".')
        elif not any(s.get(f) for f in (*FORMATS, 'still')):
            out.append(f'{where}: missing "gif" output path (or "webp", "mp4")')
        for key in (*FORMATS, 'still'):
            if s.get(key) and str(s[key]).lower().endswith('.svg'):
                out.append(f'{where}: "{key}" cannot be an svg file')
        alt, d = s.get('alt') or '', s.get('data') or {}
        if not isinstance(alt, str) or not isinstance(d, dict):
            out.append(f'{where}: ' + ('"alt" must be a text' if not isinstance(alt, str) else
                                       '"data" must be an object, like {"title": "..."}'))
            continue
        alt = alt.strip()
        if s.get('html') and t not in TEMPLATES and len(alt) < 40:
            out.append(f'{where}: "alt" is missing or too short. Describe what your page shows, '
                       'in order, for someone who cannot see it.')
        for key, message in TEMPLATES.get(t, {}).get('need', []):
            if not d.get(key):
                if f'{where}: {message}' not in out:
                    out.append(f'{where}: {message}')
        for key in ('seconds', 'fps', 'scale', 'colors', 'w', 'h'):
            v = s.get(key)
            if v is not None and (not isinstance(v, (int, float)) or v <= 0):
                out.append(f'{where}: "{key}" must be a number above 0')
        out += [f'{where}: {message}' for message in T.check_shape(t, d)]
        check = TEMPLATES.get(t, {}).get('check')
        if check:
            out += [f'{where}: {message}' for message in check(d)]
        text = json.dumps(d, ensure_ascii=False)
        dash = chr(0x2014)
        if dash in text or dash in alt:
            out.append(f'{where}: contains an em-dash. Use a comma, a colon or a full stop.')
    if not cfg.get('scenes'):
        out.append('no "scenes" in the config')
    return out


def fill(template, data, dur, style=None, dark=False, lang=None):
    html = (TEMPLATE_DIR / f'{template}.html').read_text(encoding='utf-8')
    payload = dict(data)
    payload['_dur'] = dur
    js = json.dumps(payload, ensure_ascii=False).replace('</', '<\\/')
    assert '/*DATA*/null' in html, f'{template}.html has no /*DATA*/ slot'
    for slot, name in (('/*BASE_CSS*/', 'base.css'), ('/*BASE_JS*/', 'base.js')):
        if slot in html:
            html = html.replace(slot, (TEMPLATE_DIR / name).read_text(encoding='utf-8'), 1)
    head = f'<style id="fonts">\n{font_css()}\n</style>\n'
    if style:
        assert style in STYLES, f'unknown style {style!r}'
        # Skin first, theme after: the theme colours are set inline by the template script,
        # which beats the skin's variables, so a project's own colours still win.
        css = SKINS.read_text(encoding='utf-8')
        head += f'<style id="skin">\n{css}\n</style>\n<script id="skin-js">{SKIN_JS}</script>\n'
    if dark:
        css = (TEMPLATE_DIR / 'dark.css').read_text(encoding='utf-8')
        head += f'<style id="dark">\n{css}\n</style>\n'
    assert '</head>' in html and '<html' in html
    # Replace in the template before the data goes in, so copy that says "</head>" stays copy.
    html = html.replace('</head>', head + '</head>', 1)
    attrs = (f' data-style="{style}"' if style else '') + (' data-dark' if dark else '')
    html = html.replace('<html', '<html' + attrs, 1)
    if lang:
        html = html.replace('lang="en"', f'lang="{re.sub("[^A-Za-z-]", "", lang)}"', 1)
    return html.replace('/*DATA*/null', js, 1)


def plain(value):
    """The same data without the stars of `**word**`: only the title of a scene can show a marked word."""
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [plain(v) for v in value]
    return re.sub(r'\*\*(\S(?:.*?\S)?)\*\*', r'\1', value) if isinstance(value, str) else value


def scene_data(cfg, scene, base, dark=False):
    """The data one template gets: the scene's "data", the project theme, prepared inputs."""
    spec = TEMPLATES[scene['template']]
    data = dict(scene.get('data') or {})
    if scene['template'] not in ('terminal', 'code'):       # there the stars are part of what is shown
        data = {k: v if k == 'title' else plain(v) for k, v in data.items()}
        if isinstance(data.get('lines'), list):              # {"out": "a\nb"}, the way a terminal scene takes them
            data['lines'] = [row for x in data['lines'] for row in
                             ([x] if isinstance(x, dict) and x.get('ok') else str(T.line_text(x)).split('\n'))]
    theme = data.get('theme') or cfg.get('theme') or {}
    if dark:
        # A light paper or ink would undo the dark palette; accents stay the project's own.
        theme = {k: v for k, v in theme.items() if k not in ('paper', 'ink')}
        theme.update(cfg.get('dark_theme') or {})
        theme.update(scene.get('dark_theme') or {})
    if theme:
        data['theme'] = theme
    if spec.get('prepare'):
        data = spec['prepare'](data, base)
    return data


def seconds_for(scene, data):
    spec = TEMPLATES.get(scene.get('template'), {})
    if scene.get('seconds'):
        return float(scene['seconds'])
    if spec.get('seconds_from'):
        return float(spec['seconds_from'](data))
    return float(spec.get('seconds', 8))


def local_refs(page):
    """Hashes of the local files a custom page names, so editing one renders the scene again."""
    page = Path(page)
    text = page.read_text(encoding='utf-8', errors='replace')
    out = []
    for ref in re.findall(r'''(?:src|href)\s*=\s*["']([^"'#?]+)|url\(\s*["']?([^"')#?]+)''', text):
        ref = ref[0] or ref[1]
        if '://' in ref or ref.startswith('data:'):
            continue
        p = page.parent / ref
        try:
            if p.is_file():
                out.append(ref + ':' + hashlib.sha256(p.read_bytes()).hexdigest())
        except OSError:
            pass
    return sorted(set(out))
