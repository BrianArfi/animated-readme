# Changelog

## [1.0.0] - 2026-12-22

### Added
- `readme.py build`: one step that renders what changed, writes the alt text into `README.md` and checks it.
- Alt text is made from the words on the picture when a scene has no `alt`, in English or Indonesian.
- `readme.py facts`, `init` and `lint`. `facts --read` adds the openings of the files a README writer needs, so one call is enough. The draft that `init` writes keeps every section your README has now.
- Eight templates: `terminal`, `tour`, `bars`, `compare`, `diagram`, `code`, `numbers` and `social` (a still for the social preview). A scene may have only a `still`.
- `readme.py render` and `readme.py snippets`. Unchanged scenes are skipped, one contact sheet is written.
- A GIF encoder that needs no ffmpeg, size budget, dark versions (`--dark`), other languages (`--lang`), `webp` and `mp4` outputs (ffmpeg).
- Plugin manifests, so the repo installs as a plugin.
- `tour` takes `each`, the seconds per shot without a click.
- `source_label` sets the word before a source (default "Source").
- `evals/evals.json` and `SECURITY.md`.
- Fonts ship with the skill. A template render uses no network.
- 17 styles for the scenes, chosen with a new `style` key in `readme-scenes.json`: math, typographic, cutpaper, sketchbook, riso, terminal, isometric, blueprint, brutalist (neo brutalism), whiteboard, liquid, holo, glass, clay, ascii, pixel, artdeco. Without `style` the original look is unchanged.
- `assets/style-gallery.html`: one static page with a live sample of every style, to choose from by eye. The skill suggests a style for each kind of project.

### Changed
- Scripts moved to `skills/animated-readme/scripts/`. Type `python SKILL_DIR/scripts/readme.py render`. `render.py` and `record_html.py` still work from that folder.
- The `commands/animated-readme.md` file is gone. The skill itself answers `/animated-readme`, also with `render`.
- Custom `html` scenes render without network.
- Playwright and Pillow are no longer used. Chrome or Edge must be installed.
- `readme-snippets.md` is gone: `build` writes the image lines' alt text into the README, `readme.py snippets` prints them. The contact sheet and the cache live in a folder `.readme` that git ignores.
- GIFs are made by the built-in encoder. `--encoder ffmpeg` uses ffmpeg.

### Fixed
- `**word**` in a title now marks the word in every template, not only in `hero`.
- A long typed prompt was reported as cut off, or shrunk until nobody could read it. It breaks between words now.
- Plain words where a picture expects cards or steps, or more cards than fit, gave a picture with parts missing. Plain words are taken now, and the rest is refused with one line that says what to change.
- In some styles the text of a highlighted step could not be read, depending on its place in the row. Every place is tested in every style now.
- Words in headlines stood too close together.
- Cards in `how-it-works` were half empty.
- The art deco style no longer gets false low contrast reports.

## [0.1.0] - 2026-10-02

### Added
- The `animated-readme` skill and `/animated-readme` command: read the project, write the copy, render the GIFs, show the README for approval.
- Three scene templates: hero, before-after and how-it-works, filled from `readme-scenes.json`.
- `scripts/render.py`: renders every scene, writes still PNGs, warns over 4 MB, writes `readme-snippets.md` with alt text.
- `scripts/record_html.py`: deterministic frame-by-frame GIF recording, ffmpeg or Pillow.
- A writing guide for README copy and alt text.
- This README, with GIFs rendered by the kit itself.
