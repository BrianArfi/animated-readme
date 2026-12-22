# The measured runs

The tables under [Measured](../README.md#measured) come from two tests.

## Rendering

The scene file is the one version 0.1.0 shipped: this repo's own hero, before and after, and how it works, 396 frames. Repeat it with the new version:

```bash
git clone https://github.com/BrianArfi/animated-readme && cd animated-readme
try=$(mktemp -d) && git show v0.1.0:readme-scenes.json > "$try/readme-scenes.json"
time python skills/animated-readme/scripts/readme.py render "$try" --force
```

8.5 s is from a quiet computer. While other programs used the whole processor, the same command took 15 s. For the old time, run `git checkout v0.1.0` in a second clone and `python scripts/render.py` there. It needs Playwright, Pillow and ffmpeg.

## The whole job, by an agent

The task: write the README of a small real project and draw its three GIFs. The project is the public repo [voiceprint](https://github.com/BrianArfi/voiceprint) at commit `53c914c`, without its README, its pictures and its tests. The words the agent got: [prompt.txt](prompt.txt).

| | 0.1.0 | 1.0.0 |
| :--- | :--- | :--- |
| Steps (`num_turns`) | 21 | 9 |
| Text the agent writes (`usage.output_tokens`) | 8,271 | 3,622 |
| Tokens processed, most of them from the cache | 554,000 | 297,000 |
| Cost (`total_cost_usd`) | $0.291 | $0.159 |
| Time | 207 s | 68 s |

One run each on 22 December 2026, on the same computer with the same model (Claude Sonnet 5.5). Two runs with unfinished states of 1.0.0 took 16 steps and $0.22, then 12 steps and $0.18. We looked at the README and the pictures of every run: all of them could be used as they were.

Repeat it with [Claude Code](https://claude.com/claude-code), signed in. A run costs $0.16 to $0.30. The agent may run commands without asking, so give it an empty folder:

```bash
repo=$PWD; run=$(mktemp -d); from=$(mktemp -d)                    # in your clone of animated-readme
mkdir -p "$run/.claude/skills" && cp -r skills/animated-readme "$run/.claude/skills/" &&
git clone -q https://github.com/BrianArfi/voiceprint "$from/voiceprint" &&
git -C "$from/voiceprint" archive --prefix=project/ 53c914c CHANGELOG.md LICENSE scripts \
  docs/how-it-works.md docs/reference.md examples/draft.md | tar -x -C "$run" && cd "$run" &&
claude -p "$(cat "$repo/evals/prompt.txt")" --model claude-sonnet-5-5 --output-format json \
  --setting-sources project --strict-mcp-config --permission-mode acceptEdits \
  --allowedTools "Read Write Edit Glob Grep Skill Bash" --max-turns 120 > result.json
```

`result.json` has `num_turns`, `usage.output_tokens` (the text the agent writes), `total_cost_usd` and `duration_ms`.
