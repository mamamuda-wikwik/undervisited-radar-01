#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one JSON snapshot of Roblox game records and writes a ranked list of
at most 10 game ids (only games under 25,000 total visits) most likely to
pass 100,000 visits within the 30 days after the snapshot.

Entry point: main.py, Python 3.13, standard library only.

I/O contract (per the competition rules):
  - reads the snapshot from /input/<id>.in
  - writes {"ranked": [...]} to /output/<id>.out
  - standard input is closed, standard output is not read

The output directory is resolved as: MAKEFUN_OUTPUT_DIR if set, else
/output if it exists and is writable, else the system temp dir. The
current directory (".") is never used as an output directory.

Method: a logistic model fitted on the competition's public examples. It
scores every game under 25,000 visits from growth signals in its 14 daily
visit counts (recent level, trend measured inside the active window since
launch, smoothness, spike behaviour), its age, its favorites rate and its
average session length, then outputs the games whose breakout probability
clears a threshold, strongest first, at most 10. A single-day spike that
then fades is penalised; a sustained rise, and a fresh launch with a strong
multi-day burst, are rewarded. A game that merely sits on a flat plateau
since launch is not credited with growth from its pre-launch zeros. In a
snapshot where nothing clears the threshold, the answer is an empty list.
"""

import json
import math
import os
import statistics
import sys
import tempfile

# --- fitted logistic model (raw coefficients) ---
# logit = B0 + sum(B[i] * x[i]);  p = sigmoid(logit)
# Fitted on the competition's 13 public examples (ex1 + p01..p12).
B0 = -10.849787
# feature order:
#   log_visits, log_med7, log_last3, log_min3, last_ratio, trend,
#   momentum, cv, max_ratio, fav_rate, sess, log_days, zeros, active, burst
B = [
    +0.377998,   # log_visits
    +0.152200,   # log_med7
    +0.757412,   # log_last3
    +0.114563,   # log_min3
    +3.185979,   # last_ratio
    +0.638739,   # trend
    -0.142277,   # momentum
    +0.280468,   # cv
    -0.262783,   # max_ratio
    +10.673121,  # fav_rate
    +1.107388,   # sess
    -0.483307,   # log_days
    +0.343532,   # zeros
    -0.039181,   # active
    +0.156660,   # burst
]

THRESHOLD = 0.22
MAX_PICKS = 10
VISIT_CAP = 25000


def _median(xs):
    return statistics.median(xs)


def features(game):
    """Growth-signal features for one game record."""
    d = game.get("daily_visits") or []
    n = len(d)
    if n == 0:
        d = [0]
        n = 1
    visits = game.get("visits", 0) or 0
    favs = game.get("favorites", 0) or 0
    sess = game.get("avg_session_min", 0) or 0
    days = game.get("days_since_release", 0) or 0

    last3 = sum(d[-3:]) / 3.0
    last7 = d[-7:]
    med7 = _median(last7)
    mean = statistics.mean(d)
    sd = statistics.pstdev(d) if n > 1 else 0.0
    cv = sd / max(mean, 1.0)
    # Trend is measured inside the ACTIVE window (from the first nonzero
    # day onward), not against the first 7 days: for a game that launched
    # mid-window, the first days are pre-launch zeros, and comparing the
    # recent level against them would fake "growth" for a game that is
    # merely sitting on a flat plateau since launch.
    nz = [i for i, v in enumerate(d) if v > 0]
    first_nz = nz[0] if nz else n
    act = d[first_nz:]
    med_first_act = _median(act[:3]) if act else 0
    med_last_act = _median(act[-3:]) if act else 0
    if med_first_act > 0:
        trend = med_last_act / med_first_act
    else:
        trend = 2.0 if med_last_act > 0 else 1.0
    trend = max(min(trend, 5.0), 0.2)

    med_last3 = _median(d[-3:])
    med_prev3 = _median(d[-6:-3]) if n >= 6 else _median(d[:3])
    if med_prev3 > 0:
        momentum = med_last3 / med_prev3
    else:
        momentum = 2.0 if med_last3 > 0 else 1.0
    momentum = max(min(momentum, 5.0), 0.2)

    max_ratio = max(d) / max(last3, 1.0)
    active = n - first_nz
    min_last3 = min(d[-3:])
    last_ratio = d[-1] / max(max(d[-3:]), 1.0)

    return [
        math.log10(visits + 1),
        math.log10(med7 + 1),
        math.log10(last3 + 1),
        math.log10(min_last3 + 1),
        last_ratio,
        trend,
        momentum,
        min(cv, 4.0),
        min(max_ratio, 5.0),
        min(favs / visits, 0.3) if visits > 0 else 0.0,
        min(sess, 40.0) / 40.0,
        math.log10(days + 1),
        sum(1 for v in d if v == 0) / n,
        float(active),
        1.0 if (days <= 5 and med7 > 150) else 0.0,
    ]


def breakout_probability(game):
    """Probability (0..1) that the game passes 100,000 visits in 30 days."""
    x = features(game)
    logit = B0 + sum(b * v for b, v in zip(B, x))
    logit = max(min(logit, 30.0), -30.0)
    return 1.0 / (1.0 + math.exp(-logit))


def rank_snapshot(snapshot):
    """Return the ranked list of game ids for one snapshot dict."""
    games = snapshot.get("games") or []
    scored = []
    for game in games:
        visits = game.get("visits", 0) or 0
        if visits >= VISIT_CAP:
            continue
        p = breakout_probability(game)
        if p >= THRESHOLD:
            scored.append((p, game.get("id")))
    # strongest first; game id breaks ties so the order is deterministic
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [gid for _, gid in scored[:MAX_PICKS]]


def resolve_input_files():
    """Find the snapshot files to process.

    The grader mounts one case at /input/<id>.in. Also accept an explicit
    input path or case id on the command line, for local runs.
    """
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if args:
        first = args[0]
        if os.path.isfile(first):
            return [first]
        cand = os.path.join("/input", first if first.endswith(".in") else first + ".in")
        if os.path.isfile(cand):
            return [cand]
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    if os.path.isdir(in_dir):
        files = sorted(
            os.path.join(in_dir, f)
            for f in os.listdir(in_dir)
            if f.endswith(".in")
        )
        if files:
            return files
    # local fallback: any *.in next to this script or in the cwd
    for base in (os.path.dirname(os.path.abspath(__file__)), os.getcwd()):
        files = sorted(
            os.path.join(base, f)
            for f in os.listdir(base)
            if f.endswith(".in")
        )
        if files:
            return files
    return []


def resolve_output_dir():
    """Where to write answers. Never the current directory."""
    for cand in (os.environ.get("MAKEFUN_OUTPUT_DIR"), "/output"):
        if cand:
            try:
                os.makedirs(cand, exist_ok=True)
                if os.access(cand, os.W_OK):
                    return cand
            except OSError:
                pass
    return tempfile.gettempdir()


def main():
    inputs = resolve_input_files()
    if not inputs:
        print("undervisited-radar: no input snapshot found", file=sys.stderr)
        return 1
    out_dir = resolve_output_dir()
    for path in inputs:
        case_id = os.path.splitext(os.path.basename(path))[0]
        with open(path, "r", encoding="utf-8") as fh:
            snapshot = json.load(fh)
        ranked = rank_snapshot(snapshot)
        answer = {"ranked": ranked}
        out_path = os.path.join(out_dir, case_id + ".out")
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(answer, separators=(",", ":")))
            fh.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
