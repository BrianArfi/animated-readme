---
name: animated-readme
description: "Write or rewrite a GitHub README with animated GIFs and pictures rendered from HTML: headline, how it works, terminal session, screenshot tour, before and after, chart, comparison, diagram, code change, social preview. Use when someone wants a better README, a README with GIFs, a demo GIF without screen recording, or new pictures after the copy changed."
---

# animated-readme

Two files hold everything: `readme-scenes.json` (the copy of the pictures) and `README.md`.
`SKILL_DIR` is the folder that holds this SKILL.md.

## Fast path

**Copy changed, or only re-render:** edit `readme-scenes.json`, then
`python SKILL_DIR/scripts/readme.py build`. Look at the sheet it names once. Done.

**New README.** Work in the project root itself, not in a copy:

1. `python SKILL_DIR/scripts/readme.py facts --read` prints the facts and how the main files start.
   Open more only when a claim needs it.
2. In one go, write `readme-scenes.json` (1 to 3 GIFs, below) and `README.md`: name, one line on the
   outcome, one or two plain sentences, `![](docs/hero.gif)`, the moments the reader knows, who it is
   for and not for, how it works, install, quick start, licence. Keep every section that still holds.
   Leave the alt text empty, the next step writes it.
   Styles: `clay` or `brutalist` (friendly), `terminal` or `blueprint` (developer tool), `typographic`
   or `glass` (serious). To let the user choose: `SKILL_DIR/assets/style-gallery.html`.
3. `python SKILL_DIR/scripts/readme.py build` renders, fills in the alt text and checks everything.
   Fix each line it lists, then run it again.
4. Look at the sheet it names once, then show the user. Commit and push only after they approve.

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
| `tour` | screenshots: click ring, zoom, caption | `title` `shots[{image,click[x%,y%],zoom 1..3,caption}]` 1 to 8, `each` (s) |
| `numbers` | 2 to 4 numbers count up | `title` `numbers[{value,label,prefix,suffix}]` `source` |
| `bars` | 2 to 8 bars from zero | `title` `bars[{label,value,highlight}]` `unit` `source` |
| `compare` | yes, no, partly or text | `title` `columns[]` (2 to 4) `rows[{label,cells[]}]` (up to 7) `highlight` `source` |
| `diagram` | 3 to 8 boxes, a dot walks | `title` `nodes[{id,label,note,lane}]` `edges[[from,to,label]]` `path[]` `lanes[]` |
| `code` | a block before and after | `title` `before` `after` (or `before_file` `after_file`) `lang` `file` |
| `social` | 1280x640 PNG: `still`, no `gif` | `title` `line` `repo` `image` or `prompt` |

`**word**` in a title marks it. `source_label` renames the word "Source". Add `still` for a PNG.
`theme` (paper, field, ink, signal, warn) sets brand colours. For `--lang id`, add next to `"scenes"`
only the texts that change: `"lang": {"id": {"start": {"alt": "...", "data": {"title": "..."}}}}`.

## Other jobs

| Job | Command (after `python SKILL_DIR/scripts/`) |
|---|---|
| Check a README | `readme.py lint README.md` |
| Files with blanks to fill | `readme.py init` |
| One scene, or all again | `readme.py render --only NAME`, `--force` |
| Dark version, other language | `readme.py build --dark`, `--lang id` |
| Smaller GIF, ffmpeg GIF | `readme.py build --budget 2`, `--encoder ffmpeg` |
| Style keys | `readme.py render --list-styles` |
| Your own HTML page | `record_html.py page.html out.gif --w 900 --h 500 --dur 5` |

Needs Chrome or Edge; `webp` and `mp4` also ffmpeg. Exit code 1: something to fix.

## Rules

- Every claim comes from the project. A claim with no source is cut or flagged to the user.
- Problem first, in the reader's words. Planned work is not "what it does".
- A number needs its `source`. A sample screen says it is an illustration.

Read only when needed: [writing-guide](references/writing-guide.md) (weak copy),
[engine](references/engine.md) (your own page or template).
