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

1. Add `assets/templates/<name>.html` with `const D = /*DATA*/null;`, `<html lang="en">` and `</head>`.
2. Add an entry to `TEMPLATES` in `scripts/scenes.py`: `size`, `seconds`, `need`, and when needed
   `seconds_from(data)` and `prepare(data, base_dir)` (read input files, inline them with `data_uri`).
3. `D._dur` is the length in seconds. `D.theme` holds CSS variables. The fonts "Archivo", "Inter"
   and "JetBrains Mono" are added by the renderer.
4. Dark mode: see the variables in `assets/templates/dark.css`.
