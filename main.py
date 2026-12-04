#!/usr/bin/env python3
"""Undervisited Radar: rank the Roblox games most likely to pass 100,000 visits.

Reads one snapshot per case from /input/<id>.in and writes a ranked shortlist
of at most 10 eligible game ids to /output/<id>.out (JSON {"ranked": [...]}).
Standard library only, no network, fully deterministic: the same input always
produces the same bytes.

How it works
-------------
A game breaks out when its visits plus its next 30 days reach 100,000, so a
game needs roughly (100000 - visits) / 30 extra visits a day. For each eligible
game (visits < 25,000) we estimate its next-30-days total and rank by the ratio
of that projection to what it needs:

1. Spike cleaning. One-day spikes (a single day many times the game's usual
   level, fading within days) are the trap in this data: they inflate the
   recent level and any naive growth slope, yet never lead to a breakout.
   A day above 4x the median of the game's other days (and above 200) is
   dropped before any fitting, iteratively.
2. Robust growth fit. A log-linear fit over the last 10 days of the cleaned
   series gives a recent level (the fitted value at the last day) and a daily
   log-slope. Games with two or fewer nonzero days are fresh launches: their
   level is the median of their nonzero days and they get a fixed modest
   growth assumption, since a slope cannot be fitted from one or two points.
3. Projection. The next 30 days are projected geometrically from the fitted
   level and slope (slope capped at 0.25/day), with each day's level capped
   at 15x the recent level so a steep fit cannot explode the projection.
4. Threshold gate. Only games whose projected total is at least 1.7x what
   they need are picked. This gate is what keeps quiet weeks honest: in a
   week where nothing breaks out, no game clears it, so the answer is the
   empty list (which scores 1 there, while any pick scores 0).

Tuned on the kit's 12 public practice snapshots: the chosen parameters pass
all 13 public examples (the sponsor example plus 12 practice weeks, three of
each kind including three no-breakout weeks) at the dev bar of 0.4.
"""

import glob
import json
import math
import os
import statistics
import sys

TARGET_VISITS = 100000
ELIGIBLE_BELOW = 25000
HORIZON_DAYS = 30
MAX_PICKS = 10
FIT_WINDOW = 10          # days used for the log-linear growth fit
SPIKE_FACTOR = 4.0       # a day above this multiple of the median is a spike
SPIKE_MIN = 200          # ... and must exceed this many visits to count
SLOPE_CAP = 0.25         # max daily log-slope used in the projection
LEVEL_CAP_MULT = 15.0    # projected daily visits never exceed this x base
LAUNCH_GROWTH = 0.10     # assumed daily growth for games with <= 2 nonzero days
PICK_RATIO = 1.7         # projected / needed ratio a pick must clear


def clean_spikes(daily):
    """Return a keep-mask with one-day spike outliers removed.

    A spike is a day far above the game's own median level; it is dropped and
    the median is recomputed, up to three passes.
    """
    keep = [True] * len(daily)
    for _ in range(3):
        vals = [daily[i] for i in range(len(daily)) if keep[i]]
        if len(vals) < 4:
            break
        med = statistics.median(vals)
        changed = False
        for i in range(len(daily)):
            if keep[i] and daily[i] > SPIKE_FACTOR * max(med, 1) and daily[i] > SPIKE_MIN:
                keep[i] = False
                changed = True
        if not changed:
            break
    return keep


def log_fit(xs, ys):
    """Least-squares line through (xs, ys); returns (intercept, slope)."""
    if len(xs) < 2:
        return None, None
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return my, 0.0
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
    return my - slope * mx, slope


def game_ratio(game):
    """Projected 30-day visits divided by the visits the game still needs.

    Returns 0.0 when the game cannot be projected (no nonzero days).
    """
    visits = game.get("visits", 0)
    daily = game.get("daily_visits") or []
    if not daily or visits >= ELIGIBLE_BELOW:
        return 0.0
    n = len(daily)
    keep = clean_spikes(daily)

    xs, ys = [], []
    for i, v in enumerate(daily):
        if keep[i] and v > 0 and i >= n - FIT_WINDOW:
            xs.append(i)
            ys.append(math.log(v))
    intercept, slope = log_fit(xs, ys)
    nonzero = sum(1 for v in daily if v > 0)
    kept_recent = [daily[i] for i in range(n - 1, -1, -1) if keep[i]][:3]
    med3 = statistics.median(kept_recent) if kept_recent else 0

    if intercept is None:
        return 0.0
    base = math.exp(intercept + slope * (n - 1))
    if nonzero <= 2:
        # Fresh launch: too few points to fit a slope; trust the launch level
        # with a modest assumed growth rate instead of a fitted one.
        base = max(base, med3)
        growth = LAUNCH_GROWTH
    else:
        growth = min(max(slope, 0.0), SLOPE_CAP)
    if base <= 0:
        return 0.0

    needed = (TARGET_VISITS - visits) / HORIZON_DAYS
    if needed <= 0:
        return 0.0
    total = 0.0
    cur = base
    for t in range(HORIZON_DAYS):
        if t > 0:
            cur = min(cur * (1.0 + growth), base * LEVEL_CAP_MULT)
        total += cur
    return total / (needed * HORIZON_DAYS)


def rank_games(snapshot):
    """Ranked list of at most MAX_PICKS eligible game ids, surest first."""
    games = snapshot.get("games") or []
    scored = []
    seen = set()
    for game in games:
        gid = game.get("id")
        if not isinstance(gid, str) or gid in seen:
            continue
        seen.add(gid)
        if not isinstance(game.get("visits"), (int, float)):
            continue
        if game["visits"] >= ELIGIBLE_BELOW:
            continue
        ratio = game_ratio(game)
        if ratio >= PICK_RATIO:
            scored.append((ratio, gid))
    # Deterministic order: ratio first, id as tie-break, so two runs agree.
    scored.sort(key=lambda r: (-r[0], r[1]))
    return [gid for _, gid in scored[:MAX_PICKS]]


def process_file(in_path, out_path):
    try:
        with open(in_path, "r", encoding="utf-8-sig") as fh:
            snapshot = json.load(fh)
    except Exception:
        snapshot = {}
    if not isinstance(snapshot, dict):
        snapshot = {}
    ranked = rank_games(snapshot)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"ranked": ranked}) + "\n")


def main(argv):
    if len(argv) > 1:
        inputs = argv[1:]
    else:
        input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
        inputs = sorted(glob.glob(os.path.join(input_dir, "*.in")))
        if not inputs:
            inputs = sorted(glob.glob(os.path.join("input", "*.in")))
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    for in_path in inputs:
        stem = os.path.basename(in_path)
        if stem.endswith(".in"):
            stem = stem[:-3]
        process_file(in_path, os.path.join(output_dir, stem + ".out"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
