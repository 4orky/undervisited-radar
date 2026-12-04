#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot of Roblox game records per input file and writes the
ids of the under-25k-visit games most likely to reach 100,000 visits
within the next 30 days, likeliest first (at most ten).

Method, in one line: clean one-day spikes out of each game's 14-day
history, fit a robust log-linear trend to the recent window, project it
geometrically for 30 days, and keep only the games whose projected
30-day total clears the bar -- a bar that rises when the whole
platform is in a down week.

Standard library only, no network, fully deterministic.
"""

import glob
import json
import math
import os
import sys

TARGET_VISITS = 100000
ELIGIBLE_MAX_VISITS = 25000
HORIZON_DAYS = 30
FIT_WINDOW = 10
SPIKE_FACTOR = 4.0
SPIKE_MIN = 200
SLOPE_CAP = 0.25
LEVEL_CAP_MULT = 15.0
LAUNCH_GROWTH = 0.10
PICK_RATIO = 1.7
QUIET_PICK_RATIO = 2.0
MIN_NONZERO_DAYS = 5
QUIET_MEDIAN_SLOPE = -0.015
QUIET_GROWING_SHARE = 0.35


def _median(values):
    """Median of a non-empty sequence; 0.0 for an empty one."""
    if not values:
        return 0.0
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[mid])
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def clean_spikes(daily):
    """Drop one-day blowouts so a single viral day cannot fake a trend.

    Up to three passes: each pass takes the median of the kept positive
    days and drops any kept day above 4x that median (and above 200).
    Stops early when a pass drops nothing or fewer than four positive
    days remain. Returns a list of booleans, one per day.
    """
    keep = [True] * len(daily)
    for _ in range(3):
        positives = [daily[i] for i in range(len(daily))
                     if keep[i] and daily[i] > 0]
        if len(positives) < 4:
            break
        centre = _median(positives)
        changed = False
        for i in range(len(daily)):
            if (keep[i] and daily[i] > SPIKE_FACTOR * max(centre, 1)
                    and daily[i] > SPIKE_MIN):
                keep[i] = False
                changed = True
        if not changed:
            break
    return keep


def log_fit(xs, ys):
    """Least-squares line through (xs, ys); (intercept, slope).

    Fewer than two points -> (None, None); a zero denominator (all xs
    equal) -> (mean of ys, 0.0).
    """
    if len(xs) < 2:
        return None, None
    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom == 0:
        return mean_y, 0.0
    slope = sum((x - mean_x) * (y - mean_y)
                for x, y in zip(xs, ys)) / denom
    return mean_y - slope * mean_x, slope


def _recent_fit(daily, keep):
    """Log-linear fit over the last FIT_WINDOW kept positive days.

    Returns (intercept, slope) with x = the day index inside the full
    14-day series, y = log(daily visits).
    """
    n = len(daily)
    xs = []
    ys = []
    for i in range(max(0, n - FIT_WINDOW), n):
        if keep[i] and daily[i] > 0:
            xs.append(i)
            ys.append(math.log(daily[i]))
    return log_fit(xs, ys)


def game_ratio(game):
    """Projected 30-day visits over the visits still needed to break out.

    A game breaks out at 100,000 visits, so the ratio is the projected
    30-day total divided by (100,000 - visits). Games that cannot
    plausibly get there score 0.0.
    """
    visits = game.get("visits")
    daily = game.get("daily_visits")
    if not _is_number(visits) or visits >= ELIGIBLE_MAX_VISITS:
        return 0.0
    if not isinstance(daily, list) or not daily:
        return 0.0
    nonzero_days = sum(1 for v in daily
                       if _is_number(v) and v > 0)
    if nonzero_days < MIN_NONZERO_DAYS:
        return 0.0

    keep = clean_spikes(daily)
    n = len(daily)
    intercept, slope = _recent_fit(daily, keep)

    kept_tail = [daily[i] for i in range(n - 1, -1, -1) if keep[i]][:3]
    med3 = _median(kept_tail)

    if intercept is None:
        return 0.0
    base = math.exp(intercept + slope * (n - 1))
    if nonzero_days <= 2:
        base = max(base, med3)
        growth = LAUNCH_GROWTH
    elif slope <= 0:
        return 0.0
    else:
        growth = min(slope, SLOPE_CAP)
    if base <= 0:
        return 0.0

    if not all(keep):
        last3 = [daily[i] for i in range(n) if keep[i]][-3:]
        if len(last3) == 3 and med3 < 0.7 * base and all(v > 0 for v in last3):
            _, recent_slope = log_fit([0, 1, 2],
                                      [math.log(v) for v in last3])
            if recent_slope is not None and recent_slope <= -0.15:
                base = med3

    needed = (TARGET_VISITS - visits) / HORIZON_DAYS
    if needed <= 0:
        return 0.0
    total = 0.0
    current = base
    for day in range(HORIZON_DAYS):
        if day > 0:
            current = min(current * (1.0 + growth),
                          base * LEVEL_CAP_MULT)
        total += current
    return total / (needed * HORIZON_DAYS)


def platform_quiet(games):
    """True when the platform as a whole is drifting down this week.

    Fits every eligible game with enough history and looks at the
    median slope and the share of games still growing: a down week has
    a negative median slope and few growers.
    """
    slopes = []
    for game in games:
        if not isinstance(game, dict):
            continue
        visits = game.get("visits")
        daily = game.get("daily_visits")
        if not _is_number(visits) or visits >= ELIGIBLE_MAX_VISITS:
            continue
        if not isinstance(daily, list) or not daily:
            continue
        if sum(1 for v in daily if _is_number(v) and v > 0) < MIN_NONZERO_DAYS:
            continue
        _, slope = _recent_fit(daily, clean_spikes(daily))
        if slope is not None:
            slopes.append(slope)
    if len(slopes) < 10:
        return False
    growing = sum(1 for s in slopes if s > 0) / len(slopes)
    return (_median(slopes) < QUIET_MEDIAN_SLOPE
            and growing < QUIET_GROWING_SHARE)


def rank_games(games):
    """Rank the eligible games by projected breakout ratio, best first."""
    if not isinstance(games, list):
        return []
    bar = QUIET_PICK_RATIO if platform_quiet(games) else PICK_RATIO
    seen = set()
    scored = []
    for game in games:
        if not isinstance(game, dict):
            continue
        gid = game.get("id")
        if not isinstance(gid, str) or gid in seen:
            continue
        visits = game.get("visits")
        if not _is_number(visits) or visits >= ELIGIBLE_MAX_VISITS:
            continue
        seen.add(gid)
        ratio = game_ratio(game)
        if ratio >= bar:
            scored.append((ratio, gid))
    scored.sort(key=lambda pick: (-pick[0], pick[1]))
    return [gid for _, gid in scored[:10]]


def process_file(input_path, output_path):
    """Read one snapshot, rank it, write {"ranked": [...]} + newline."""
    try:
        with open(input_path, encoding="utf-8-sig") as handle:
            snapshot = json.load(handle)
    except Exception:
        snapshot = {}
    if not isinstance(snapshot, dict):
        snapshot = {}
    ranked = rank_games(snapshot.get("games", []))
    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"ranked": ranked}) + "\n")


def main(argv):
    if len(argv) > 1:
        inputs = argv[1:]
    else:
        input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
        inputs = sorted(glob.glob(os.path.join(input_dir, "*.in")))
        if not inputs:
            inputs = sorted(glob.glob("input/*.in"))
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    for input_path in inputs:
        stem = os.path.basename(input_path)
        if stem.endswith(".in"):
            stem = stem[:-3]
        process_file(input_path,
                     os.path.join(output_dir, stem + ".out"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
