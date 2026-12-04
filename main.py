"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot of game records per input file and writes a ranked
shortlist (at most ten ids) of the under-25k-visit games most likely to
pass 100,000 total visits within the 30 days after the snapshot.

Method, in brief: clean one-day spikes out of each game's 14-day history,
fit a robust log-linear trend to the recent kept days, project that trend
geometrically for 30 days with a cap, and keep only the games whose
projected total clears the visits still needed to reach the target. When
the whole platform is drifting down, the acceptance bar is raised.

Standard library only, no network, fully deterministic.
"""

import glob
import json
import math
import os
import statistics
import sys

# --- Tunables -------------------------------------------------------------

TARGET_VISITS = 100000          # breakout line
HORIZON_DAYS = 30               # days after the snapshot to project
FIT_WINDOW = 10                 # only the last 10 days feed the trend fit
SPIKE_FACTOR = 4.0              # a day counts as a spike above this x median
SPIKE_MIN = 200                 # ... and above this many visits in a day
SLOPE_CAP = 0.25                # fastest daily growth the projection allows
LEVEL_CAP_MULT = 15.0           # projected daily level never exceeds base x this
LAUNCH_GROWTH = 0.10            # assumed daily growth for near-launch games
PICK_RATIO = 1.7                # projected/needed ratio needed to pick a game
QUIET_PICK_RATIO = 2.0          # ... raised when the platform is drifting down
MIN_NONZERO_DAYS = 5            # games with fewer active days carry no signal
QUIET_MEDIAN_SLOPE = -0.015     # platform median slope below this = quiet week
QUIET_GROWING_SHARE = 0.35      # ... and fewer growers than this share
ELIGIBLE_VISITS = 25000         # a game is eligible only below this total
SPIKE_ROUNDS = 3                # most passes the spike cleaner makes


def clean_spikes(daily):
    """Flag the days to keep after stripping one-day spikes.

    Repeats up to three passes: each pass takes the median of the kept
    positive days and drops any kept day that is both more than four
    times that median and above 200 visits. Stops early when a pass
    drops nothing, or when fewer than four positive days remain.
    Returns a list of booleans, one per day, in the original order.
    """
    keep = [True] * len(daily)
    for _ in range(SPIKE_ROUNDS):
        positives = [daily[i] for i in range(len(daily)) if keep[i] and daily[i] > 0]
        if len(positives) < 4:
            break
        middle = statistics.median(positives)
        cutoff = SPIKE_FACTOR * max(middle, 1)
        changed = False
        for i in range(len(daily)):
            if keep[i] and daily[i] > cutoff and daily[i] > SPIKE_MIN:
                keep[i] = False
                changed = True
        if not changed:
            break
    return keep


def log_fit(xs, ys):
    """Least-squares straight line through (xs, ys); returns (intercept, slope).

    Fewer than two points gives (None, None); a zero denominator (all xs
    identical) gives (mean of ys, 0.0).
    """
    n = len(xs)
    if n < 2:
        return None, None
    sum_x = sum(xs)
    sum_y = sum(ys)
    sum_xx = sum(x * x for x in xs)
    sum_xy = sum(x * y for x, y in zip(xs, ys))
    denom = n * sum_xx - sum_x * sum_x
    if denom == 0:
        return sum_y / n, 0.0
    slope = (n * sum_xy - sum_x * sum_y) / denom
    intercept = (sum_y - slope * sum_x) / n
    return intercept, slope


def _recent_fit(daily, keep):
    """Fit the log trend over the recent kept positive days.

    Returns (intercept, slope, kept_recent_values) where the last item is
    the values of the three most recent kept days, newest first.
    """
    n = len(daily)
    xs = []
    ys = []
    for i in range(n):
        if i >= n - FIT_WINDOW and keep[i] and daily[i] > 0:
            xs.append(i)
            ys.append(math.log(daily[i]))
    intercept, slope = log_fit(xs, ys)
    recent = []
    for i in range(n - 1, -1, -1):
        if keep[i]:
            recent.append(daily[i])
            if len(recent) == 3:
                break
    return intercept, slope, recent


def _nonzero_days(daily):
    return sum(1 for v in daily if v > 0)


def game_ratio(game):
    """Projected 30-day visits divided by the visits still needed.

    0.0 means the game shows no credible path to the target: ineligible,
    too little history, flat or falling, or projected short of the line.
    """
    visits = game.get("visits")
    daily = game.get("daily_visits")
    if not isinstance(visits, (int, float)) or isinstance(visits, bool):
        return 0.0
    if visits >= ELIGIBLE_VISITS:
        return 0.0
    if not isinstance(daily, list) or not daily:
        return 0.0
    nonzero = _nonzero_days(daily)
    if nonzero < MIN_NONZERO_DAYS:
        return 0.0

    n = len(daily)
    keep = clean_spikes(daily)
    intercept, slope, recent = _recent_fit(daily, keep)
    med3 = statistics.median(recent) if recent else 0
    if intercept is None:
        return 0.0

    base = math.exp(intercept + slope * (n - 1))
    if nonzero <= 2:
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
            _, recent_slope = log_fit(
                [0, 1, 2], [math.log(v) for v in last3]
            )
            if recent_slope is not None and recent_slope <= -0.15:
                base = med3

    needed = (TARGET_VISITS - visits) / HORIZON_DAYS
    if needed <= 0:
        return 0.0
    total = 0.0
    current = base
    for t in range(HORIZON_DAYS):
        if t > 0:
            current = min(current * (1 + growth), base * LEVEL_CAP_MULT)
        total += current
    return total / (needed * HORIZON_DAYS)


def platform_quiet(games):
    """True when the platform as a whole is drifting down this week.

    Fits the same log trend for every eligible game with enough active
    days; quiet means the median slope is below -0.015 while fewer than
    35% of those games are growing at all. Needs at least ten slopes
    to say anything.
    """
    slopes = []
    for game in games:
        visits = game.get("visits")
        daily = game.get("daily_visits")
        if not isinstance(visits, (int, float)) or isinstance(visits, bool):
            continue
        if visits >= ELIGIBLE_VISITS:
            continue
        if not isinstance(daily, list) or not daily:
            continue
        if _nonzero_days(daily) < MIN_NONZERO_DAYS:
            continue
        keep = clean_spikes(daily)
        _, slope, _ = _recent_fit(daily, keep)
        if slope is not None:
            slopes.append(slope)
    if len(slopes) < 10:
        return False
    growing = sum(1 for s in slopes if s > 0) / len(slopes)
    return statistics.median(slopes) < QUIET_MEDIAN_SLOPE and growing < QUIET_GROWING_SHARE


def rank_games(games):
    """Rank eligible games by projected-to-needed ratio, best first."""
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
        if not isinstance(visits, (int, float)) or isinstance(visits, bool):
            continue
        if visits >= ELIGIBLE_VISITS:
            continue
        # Only an id that clears the eligibility gates claims its slot, so
        # a malformed or ineligible first copy can never shadow a good
        # later record carrying the same id.
        seen.add(gid)
        ratio = game_ratio(game)
        if ratio >= bar:
            scored.append((ratio, gid))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [gid for _, gid in scored[:10]]


def process_file(in_path, out_path):
    """Read one snapshot, rank it, write the answer file."""
    try:
        with open(in_path, "r", encoding="utf-8-sig") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    ranked = rank_games(data.get("games") if isinstance(data.get("games"), list) else [])
    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"ranked": ranked}) + "\n")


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


if __name__ == "__main__":
    main(sys.argv)
