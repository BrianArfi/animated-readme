# Security

## What the scripts can touch

- They read the project folder you point them at, and files named in `readme-scenes.json`.
- They write the output files named there, and a folder `.readme` next to the config with a contact
  sheet and a small cache (git ignores it). `build` also writes the alt text of those pictures into
  your README. `init` writes `readme-scenes.json` and `README.draft.md`.
- They start the Chrome or Edge that is already installed, headless, with a temporary profile.
- They start `git` to read the project and `ffmpeg` for `webp`, `mp4` or `--encoder ffmpeg`.
- They send nothing. A template render needs no network.
- Your own `html` page is run in that browser. Render only pages you trust.

## Report a problem

Use GitHub private vulnerability reporting: the "Security" tab of this repository, then
"Report a vulnerability". Please do not open a public issue for it.
