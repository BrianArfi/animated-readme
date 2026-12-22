# The page contract

The renderer opens one HTML page, seeks it to each frame time, and takes a picture.
It never uses the network for templates and custom `html` scenes.

## Animations

- Use finite CSS animations or Web Animations only. Timers and `requestAnimationFrame` are not
  seen, so what they draw does not move in the GIF.
- `window.__seek(ms)` is optional, for pages that draw by script. It returns a JSON value that
  describes what it shows. Equal values share one picture. Return `undefined` to capture every frame.

## Marks the text checks read

- `id="cover"`: the end fade. Checks are skipped while it shows.
- `data-scroll` on a scrolling box. `data-nocheck` on text the checks should ignore.

## A new template

Copy `assets/templates/bars.html` and its functions. Five places change:

1. `assets/templates/<name>.html`: `<html lang="en">`, `</head>`, `/*BASE_CSS*/` inside `<style>`,
   then `const D = /*DATA*/null;` and `/*BASE_JS*/` in the script. The renderer fills both marks
   from `assets/templates/base.css` and `base.js`.
2. In the script call `page(build, frame)`. `build()` runs once, after the fonts load.
   `frame(seconds)` is optional and returns a key: equal keys share one picture. Helpers: `make`,
   `esc`, `anim`, `appear`, `fit(element, minPx)`. Use `header h1#title` and `div.cover#cover`.
3. `scripts/template_inputs.py`: `check_<name>(data)` returns a list of messages (empty is fine),
   `<name>(data, base_dir)` returns the data with `_end`, the second the last thing appears. Read
   and inline input files here.
4. `scripts/scenes.py`: add `'<name>': _spec('<name>', (1600, 900), 'fields it reads')` to
   `TEMPLATES.update`. A field that is not in that list gets a warning.
5. `scripts/describe.py`: a function in `MAKE` that tells the picture in words. It is the alt text of
   every scene that has no `alt` of its own. Phrases are there in English and Indonesian
   (`"language": "id"` in the scene file, or `--lang id`).

Then add a made-up scene to `tests/fixtures.py`: the tests render it in all styles and check
its text. Check your work with `python scripts/readme.py render --check`, then `render`, and look
at the contact sheet once, also with `--dark`. A style colours `.card` itself, so set no text
colour inside a card.

`D._dur` is the length in seconds. `D.theme` holds CSS variables. The fonts "Archivo", "Inter"
and "JetBrains Mono" are added by the renderer. Dark mode variables: `assets/templates/dark.css`.
