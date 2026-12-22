---
name: animated-readme
description: Write or rewrite a GitHub README so a visitor gets it in ten seconds, with animated GIFs rendered from HTML (hero, before and after, how it works) and alt text for each. Use when someone wants a better README, a README with GIFs or a demo, a project page that shows what the project does, or to re-render README animations after the copy changed.
---

# animated-readme

Read the project, write the copy, fill `readme-scenes.json`, render, show the user.
`SKILL_DIR` is the folder that holds this SKILL.md.

## Fast path

Copy changed, or asked to `render`:

```
python SKILL_DIR/scripts/readme.py render
```

It draws only what changed, and writes `readme-snippets.md` (image lines with alt text) and one
contact sheet, `readme-sheet.png`. Look at the sheet once.

## New README

1. **Read the project first**: README, docs, package file, entry points, CHANGELOG. Note who uses
   it, what they do with it, and what is true today. Planned or half done is not "what it does".
2. **Write the copy** by [references/writing-guide.md](references/writing-guide.md). Draft it in
   the chat first.
3. **Ask which style.** Give the user `SKILL_DIR/assets/style-gallery.html` to open (copy it
   where they can reach it, give the full path). Put their pick in `"style"`. If they ask you to
   choose: developer tool `terminal` or `blueprint`, friendly product `clay` or `brutalist`,
   serious product `typographic` or `glass`. No `"style"` keeps the original look.
4. **Write `readme-scenes.json`** in the project root:

```json
{"style": "clay", "scenes": [{"name": "hero", "template": "hero", "gif": "docs/hero.gif",
  "alt": "what happens, in order, for someone who cannot see it", "data": {"title": "..."}}]}
```

| template | shows | data |
|---|---|---|
| `hero` | headline, typed prompt, result card | `eyebrow` `title` `subtitle` `prompt` `lines` `result{title,items}` `footnote` |
| `before-after` | up to 6 problem cards, then up to 5 results | `title` `before[{tag,text}]` `after[]` `prompt` `lines` `caption` |
| `how-it-works` | 3 or 4 steps, then a loop line | `title` `steps[{title,items,highlight}]` `loop` |
| `terminal` | a real session, typed and scrolled | `title` `app` `lines[{cmd}/{out}/{pause}]` or `cast` (asciinema v2 file) `speed` |
| `numbers` | 2 to 4 numbers that count up | `title` `numbers[{value,label,prefix,suffix}]` `source` |
| `bars` | results to scale from zero | `title` `bars[{label,value,highlight}]` `unit` `source` |
| `compare` | yes, no, partly or text per row | `title` `columns[]` `rows[{label,cells}]` `highlight` `source` |
| `diagram` | 3 to 8 boxes, a dot walks the arrows | `title` `nodes[{id,label,note,lane}]` `edges[[from,to,label]]` `path[]` |
| `code` | a block before and after | `title` `before` `after` (or `_file`) `lang` `file` |
| `tour` | screenshots: click ring, zoom, caption | `title` `shots[{image,click[x%,y%],zoom,caption}]` |
| `social` | 1280x640 PNG, `still` only, no `gif` | `title` `line` `repo` `image` or `prompt` |

`theme` (paper, field, ink, signal, warn) wins over the style: keep it only for brand colours.
5. **Render** (fast path). Fix each `!` warning by shortening copy, not by shrinking a template.
6. **Assemble** the README from `readme-snippets.md`. Keep working install and usage sections.
7. **Show the user.** Commit and push only after they approve.

## Other jobs

| Job | Command (after `python SKILL_DIR/scripts/`) |
|---|---|
| Check the config only | `readme.py render --check` |
| One scene, or everything again | `readme.py render --only NAME`, `--force` |
| Dark version, other language | `readme.py render --dark`, `--lang id` |
| Smaller GIF, ffmpeg GIF | `readme.py render --budget 2`, `--encoder ffmpeg` |
| Image lines only | `readme.py snippets` |
| Your own HTML page | `record_html.py page.html out.gif --w W --h H --dur S` (`--still S` for a PNG) |

`webp` and `mp4` outputs need ffmpeg. GIF and PNG need only Chrome or Edge.
Exit codes: 0 done, 1 something to fix (the message says what).
Writing a page or template: [references/engine.md](references/engine.md).

## Rules

- Every claim comes from the repo. A claim with no source is cut or flagged to the user.
- Copy lives in `readme-scenes.json`, never in the templates.
- No em-dash and no hype words.
- Every GIF has alt text that says what happens, not "demo" or "screenshot".
- A sample situation says it is an illustration. Never present a drawing as a real screen.
- The user chooses the style, unless they ask you to.
- Nothing is pushed without approval.
