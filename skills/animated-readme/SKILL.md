---
name: animated-readme
description: "Write or rewrite a GitHub README with animated GIFs and pictures rendered from HTML: headline, before and after, how it works, terminal session, screenshot tour, charts, comparison, diagram, code change, social preview. Use when someone asks for a better README, a README with GIFs, a demo GIF without screen recording, or to re-render after the copy changed. Not for videos with sound or for recording a real screen."
---

# animated-readme

Write the copy into `readme-scenes.json`, render, check, show the user.
`SKILL_DIR` is the folder that holds this SKILL.md.

## Fast path

**Copy changed, or only re-render:** edit `readme-scenes.json`, run
`python SKILL_DIR/scripts/readme.py render`, look at `readme-sheet.png` once. Done.

**New README** (in the project root, no reference needed):

1. `python SKILL_DIR/scripts/readme.py facts` then read the README and what the facts point to.
2. `python SKILL_DIR/scripts/readme.py init --style clay` writes `readme-scenes.json` and
   `README.draft.md` with TODO marks. Styles: `clay` or `brutalist` (friendly), `terminal` or `blueprint`
   (developer tool), `typographic` or `glass` (serious). If the user wants to choose, give them
   `SKILL_DIR/assets/style-gallery.html`.
3. Fill every TODO with real copy (below). Keep 1 to 3 GIFs.
4. `python SKILL_DIR/scripts/readme.py render`. Fix every `!` line by shortening the copy.
   Look at `readme-sheet.png` once.
5. Write `README.md` with the lines from `readme-snippets.md`. Keep working install and usage
   sections. Then `python SKILL_DIR/scripts/readme.py lint README.md`.
6. Show the user. Commit and push only after they approve.

## The scene file

```json
{"style": "clay", "scenes": [
 {"name": "start", "template": "terminal", "gif": "docs/start.gif",
  "alt": "A terminal runs tidy sort. It moves 40 files into four folders and says done.",
  "data": {"title": "One command", "lines": [{"cmd": "tidy sort ~/Downloads"}, {"out": "40 files, 4 folders\ndone"}]}}]}
```

Paths are relative to this file. `alt` needs 40 characters or more: say what happens.

| template | shows | data |
|---|---|---|
| `hero` | headline, typed prompt, result card | `eyebrow` `title` `subtitle` `prompt` `lines[]` `result{title,items[]}` `footnote` |
| `before-after` | up to 6 problems, then up to 5 results | `title` `before[{tag,text}]` `after[]` `prompt` `lines[]` `caption` |
| `how-it-works` | 3 or 4 steps, then a loop line | `title` `steps[{title,items[],highlight}]` `loop` |
| `terminal` | a session, typed and scrolled | `title` `app` `lines[{cmd} or {out} or {pause}]`, or `cast` (asciinema v2), `speed` |
| `tour` | screenshots: click ring, zoom, caption | `title` `shots[{image,click[x%,y%],zoom 1..3,caption}]` 1 to 6, `each` (s) |
| `numbers` | 2 to 4 numbers count up | `title` `numbers[{value,label,prefix,suffix}]` `source` |
| `bars` | 2 to 8 bars from zero | `title` `bars[{label,value,highlight}]` `unit` `source` |
| `compare` | yes, no, partly or text | `title` `columns[]` (2 to 4) `rows[{label,cells[]}]` (up to 7) `highlight` `source` |
| `diagram` | 3 to 8 boxes, a dot walks | `title` `nodes[{id,label,note,lane}]` `edges[[from,to,label]]` `path[]` `lanes[]` |
| `code` | a block before and after | `title` `before` `after` (or `before_file` `after_file`) `lang` `file` |
| `social` | 1280x640 PNG: `still`, no `gif` | `title` `line` `repo` `image` or `prompt` |

`**word**` in a title marks it. `source_label` renames the word "Source". Add `still` for a PNG.
`theme` (paper, field, ink, signal, warn) overrides style colours, for a brand.

## Other jobs

| Job | Command (after `python SKILL_DIR/scripts/`) |
|---|---|
| Check the config only | `readme.py render --check` |
| One scene, or all again | `readme.py render --only NAME`, `--force` |
| Dark version, other language | `readme.py render --dark`, `--lang id` |
| Smaller GIF, ffmpeg GIF | `readme.py render --budget 2`, `--encoder ffmpeg` |
| Style keys, image lines | `readme.py render --list-styles`, `readme.py snippets` |
| Your own HTML page | `record_html.py page.html out.gif --w 900 --h 500 --dur 5` |

`webp`, `mp4` need ffmpeg; GIF and PNG need only Chrome or Edge.
Exit codes: 0 done, 1 something to fix (the message says what), 2 wrong command.

## Rules

- Every claim comes from the project. A claim with no source is cut or flagged to the user.
- Problem first, in the reader's words. Planned work is not "what it does".
- A number needs its `source`. A sample screen says it is an illustration.
- No em-dash and no hype words. Alt text never says just "demo".
- Nothing is pushed without approval.

Read only when needed: [writing-guide](references/writing-guide.md) (weak copy),
[engine](references/engine.md) (your own page or template).
