# undervisited-radar-01

[![make.fun · undervisited-radar-01](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=undervisited-radar-01)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/mamamuda-wikwik/undervisited-radar-01/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=undervisited-radar-01)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/mamamuda-wikwik/undervisited-radar-01/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=undervisited-radar-01)

**Undervisited Radar: Rank the Next Roblox Breakout.** Given one snapshot of
Roblox games (each with 14 daily visit counts, favorites, average session
length and days since release), rank the games under 25,000 total visits most
likely to pass 100,000 visits within the next 30 days — at most 10 picks,
likeliest first, or an empty list when nothing in the snapshot is genuinely
rising.

## Method

A logistic model fitted on the competition's 13 public examples (ex1 + p01–p12).
It scores every under-25k game from growth signals in its daily counts —
recent level, trend measured inside the active window since launch, smoothness
and spike behaviour — plus its age, its favorites rate and its average session
length. Games whose breakout probability clears the threshold (0.22) are
output, strongest first, capped at 10.

Two ideas matter:

- **Trend is measured inside the active window**, from the first nonzero day
  onward — not against the first 7 days. For a game that launched mid-window,
  the first days are pre-launch zeros, and comparing the recent level against
  them would fake "growth" for a game that is merely sitting on a flat plateau
  since launch. That single fix took the dev score from 56 to 88.
- **A single-day spike that then fades is penalised**, while a sustained rise
  and a fresh launch with a strong multi-day burst are rewarded. In a snapshot
  where nothing clears the threshold, the answer is an empty list — a week
  where nothing broke out scores full marks for saying so.

## Files

- `main.py` — the entry (Python 3.13, standard library only). Reads the
  snapshot from `/input/<id>.in`, writes `{"ranked": [...]}` to
  `/output/<id>.out`. Output directory: `MAKEFUN_OUTPUT_DIR` if set, else
  `/output`, else the system temp dir — never the current directory.
- `prompt.txt` — the build brief, first line verbatim.
- `.makefun/freshness.json` — the competition anchor.
- `LICENSE` — MIT.

## Run it

```sh
python3 main.py                                   # uses /input, /output
MAKEFUN_INPUT_DIR=examples/input MAKEFUN_OUTPUT_DIR=out python3 main.py
```

Deterministic: the same input always produces the same output bytes.
Runs in ~0.2 s for a whole 13-case set, far under the 2 s per-case cap.

## Dev score (house checker, public examples)

**88 / 100** — 11 of 13 cases pass the 0.4 bar (ex1 needs a perfect answer
and its example uses a 7-day shape the hidden snapshots do not; p01 is the
hardest quiet week, its two breakouts sit below the threshold). Passes:
p02–p12 except p01, including all three no-breakout weeks (empty list,
score 1.0) and all three viral weeks.
