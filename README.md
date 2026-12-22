# animated-readme

**Turn your README into a demo people watch.**

For anyone with a GitHub project and a coding agent (Claude Code, Codex, Cursor): your agent reads the project, writes the copy, and renders short GIFs from HTML. No screen recorder, no video editor.

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Version 1.0.0](https://img.shields.io/badge/version-1.0.0-green.svg)](CHANGELOG.md)
[![Agent skill](https://img.shields.io/badge/agent-skill-orange.svg)](#install)

![Animated. On the left, the headline "Turn your README into a demo people watch". On the right, a terminal types "Make an animated README for this repo.", then reads the project, writes the copy, fills three scenes and renders hero.gif at 0.6 MB. A card lands: README ready for your review, with a headline and a Sound familiar section, three GIFs with alt text, and two claims flagged because the repo has no source for them. Last line: nothing is pushed until you approve it.](docs/hero.gif)

## Sound familiar?

- The first screen of your README is install steps. A visitor still doesn't know what the project does.
- Not one picture shows it working, or the one screen recording you have is three versions old.
- Recording the demo again means setting everything up and clicking through it by hand.
- The tagline reads "a composable, extensible framework for..." and means nothing to the person you built it for.
- Screen readers get "demo.gif" and nothing else.

**What it does:** turns one file of copy, `readme-scenes.json`, into GIFs, still pictures and image lines with alt text.

## Install

<!-- install:start -->
```text
Claude Code                   claude plugin install animated-readme --marketplace BrianArfi/animated-readme
Codex, Cursor and 40+ agents  npx skills add BrianArfi/animated-readme
claude.ai                     download animated-readme.zip from https://github.com/BrianArfi/animated-readme/releases/latest and upload it at claude.ai/customize/skills
```
<!-- install:end -->

Rendering needs Python 3.9 or newer and an installed Chrome or Edge.

Then say:

- "Make an animated README for this repo."
- "Add a terminal GIF to the README that shows the install and the first run."
- "The copy in the README changed. Render the GIFs again."

## 60 second start

Render this README's own pictures from a fresh clone:

```bash
git clone https://github.com/BrianArfi/animated-readme
cd animated-readme
python skills/animated-readme/scripts/readme.py render docs/src --force
```

The GIFs land in `docs/`. A contact sheet, `docs/src/.readme/sheet.png`, shows four moments of each.

For your own project, run these in its root folder, with the path to your clone:

```bash
python /path/to/animated-readme/skills/animated-readme/scripts/readme.py init --style clay
python /path/to/animated-readme/skills/animated-readme/scripts/readme.py build
```

`init` writes `readme-scenes.json` and `README.draft.md` with blanks marked for you. The draft holds every section your README has now, word for word. Fill in the blanks, save the draft as `README.md`, then run `build`: it renders the pictures, writes their alt text into the README and lists what is still wrong.

## What you can show

![A tour of six kinds of scenes: a terminal session, a bar chart of 53 seconds against 8.5, a comparison table of two versions, a diagram from project to README, a retry function that shrinks from seven lines to three, and two numbers.](docs/kinds.gif)

| Scene | Good for | Say to your agent |
| :--- | :--- | :--- |
| `hero` | The first screen: headline, a typed request, the result | "Make a hero GIF that shows what goes in and what comes out." |
| `before-after` | The problem your reader has, then the fix | "Show the pain of releasing by hand, then the same job with my tool." |
| `how-it-works` | Three or four steps | "Draw how it works in four steps." |
| `terminal` | A command line tool, typed and scrolled | "Run the quick start and turn the real output into a GIF." |
| `tour` | An app or a site, from 1 to 8 screenshots | "Make a tour of these screenshots and zoom on each click." |
| `numbers` | Two to four results worth remembering | "Count up our benchmark results, with the source." |
| `bars` | A difference in speed or size | "Chart cold start against the old version." |
| `compare` | Which tool or plan fits | "Compare my tool with doing it by hand, row by row." |
| `diagram` | How the parts connect | "Draw the path of one upload, with a dot that walks it." |
| `code` | A change in the API | "Show the retry code before and after my library." |
| `social` | The 1280x640 link preview, a still | "Make the social preview picture." |
| your own HTML | Anything else | "Record this page as a GIF." |

There are 17 styles to pick from (see [the gallery page](skills/animated-readme/assets/style-gallery.html), open it from your clone). `--dark` also writes a dark version. `--lang id` renders the texts you add for another language under `"lang"` in the scene file.

## Measured

Three pictures (hero, before and after, how it works; 396 frames), rendered by both versions on a quiet computer:

| | 0.1.0 | 1.0.0 |
| :--- | :--- | :--- |
| Render all three | 53 s | 8.5 s |
| Render when nothing changed | | 0.2 s |
| What must be installed besides Python | Playwright, Pillow, ffmpeg | Chrome or Edge |
| GIF sizes | 0.83, 1.04, 0.71 MB | 0.6, 0.7, 0.5 MB |

Two renders give identical bytes. With the built-in encoder, the mean colour error against the source frames is 0.08 to 0.17 of 255 (0.78 to 1.21 with ffmpeg).

The whole job, given to the same agent (Claude Sonnet 5.5 in Claude Code) with both versions: write the README of a small real project and draw its three GIFs. One run each:

| | 0.1.0 | 1.0.0 |
| :--- | :--- | :--- |
| Steps the agent takes | 21 | 9 |
| Text the agent writes | 8,271 tokens | 3,622 tokens |
| Cost and time of the whole run | $0.29, 207 s | $0.16, 68 s |

One project on one busy computer, so your numbers will differ. [Repeat the runs](evals/measured.md).

## How it works

![Animated diagram of four steps, left to right. 1, read the project: README.md, docs and code, who it is for, what is true today. 2, write the copy: problem first in plain words, a before and an after, every claim from the repo. 3, fill the scenes: readme-scenes.json, 11 kinds of scenes, 17 styles. 4, highlighted, build: readme.py build, GIFs and still pictures, the alt text written, links and sizes checked. A loop line: copy changed? Edit readme-scenes.json and build again, and the GIFs follow.](docs/how-it-works.gif)

1. **Read.** `readme.py facts --read` lists what the project can prove and shows the opening of the files that matter.
2. **Write.** Two files: the copy of the pictures and the README. The problem first, in plain words. A claim with no source in the project is cut or flagged.
3. **Build.** `readme.py build` renders, writes the alt text into the README, and checks links, pictures and the first screen. Every animation is paused and seeked frame by frame in a headless browser. No screen is recorded.
4. **Review.** You look, then you approve.

## What it runs, sends and keeps

- Reads the project folder you point it at.
- Writes the pictures and, with `build`, their alt text in your README. A folder `.readme` next to the scene file holds a contact sheet and a cache, and git ignores it. `init` also writes the two starter files.
- Starts your installed Chrome or Edge with a temporary profile, `git` to read the project, and `ffmpeg` only for `webp`, `mp4` or `--encoder ffmpeg`.
- Sends nothing. Template renders need no network. Details in [SECURITY.md](SECURITY.md).

## Limits

- The scenes are drawn from HTML. They do not record your real app; `tour` animates screenshots you take.
- GIFs have no sound. This is not a video tool.
- Long copy does not fit. The render prints a `!` line, and you shorten the text.
- `webp` and `mp4` need ffmpeg.
- A custom HTML page runs in your browser. Render only pages you trust.

## FAQ

**Do I need an agent?** No. Edit `readme-scenes.json` yourself and run `readme.py build`. The agent saves you the writing.

**Do I need ffmpeg?** Not for GIF or PNG.

**The copy changed. Now what?** Edit `readme-scenes.json` and build again. Unchanged scenes are skipped, and the alt text follows. Alt text you wrote by hand stays.

**Who writes the alt text?** The build makes it from the words on each picture, in English or Indonesian (`"language": "id"`). Give a scene its own `"alt"` for other languages, or to say it better.

**How big are the files?** The default limit is 4 MB per GIF; `--budget` changes it.

**Can I use my brand colours?** Yes, with `theme` in the config.

**Will it push to my repo?** The skill tells the agent to show you the result and wait for your approval.

## Coming from 0.1.0

The scripts moved, Playwright and Pillow are gone, and Chrome or Edge is required: see the [CHANGELOG](CHANGELOG.md).

## Related skills

- [deck-visuals](https://github.com/BrianArfi/deck-visuals): write a short text file (74 lines for nine slides), get a deck that shows ideas as pictures
- [ai-prototype-kit](https://github.com/BrianArfi/ai-prototype-kit): describe screens in plain text, get a clickable prototype or a page to share
- [artifact-comments](https://github.com/BrianArfi/artifact-comments): pin comments to the exact spot on any HTML page
- [gdoc-surgical](https://github.com/BrianArfi/gdoc-surgical): edit a live Google Doc without wiping other people's edits
- [voiceprint](https://github.com/BrianArfi/voiceprint): measure how you really write, hold every AI draft to it
- [id-voice-gate](https://github.com/BrianArfi/id-voice-gate): catch AI Indonesian that reads like a translation

All seven: https://github.com/BrianArfi/skills

## Licence

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Made by [Brian Arfi](https://brianarfi.com/skills).
