# Undervisited Radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4][bounty-badge-v4]](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/4orky/undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/4orky/undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An entry for the [Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) bounty.

Each snapshot holds a few hundred small Roblox games with their total
visits and the last 14 days of daily visits. The program picks the games
under 25,000 total visits most likely to pass 100,000 visits within the
next 30 days, and ranks them most likely first — at most ten picks, and
an empty list when nothing in the snapshot earns a pick.

## How it works

- **Spike cleaning.** A single viral day can make a flat game look like
  a rocket. Up to three passes drop any day that is both more than four
  times the median of the kept positive days and above 200 visits, so
  one-day spikes never drive the forecast.
- **Robust log-linear fit.** The last ten kept, positive days are fitted
  on a log scale by least squares, giving a daily growth rate and a
  current level. Games with fewer than five active days, or with a flat
  or falling trend, are passed over.
- **Geometric projection.** The fitted level is grown day by day for 30
  days — daily growth capped at 25%, and the daily level capped at 15x
  its starting value — and the projected total is compared against the
  visits still needed to reach 100,000. Near-launch games with almost no
  history get a modest assumed 10% daily growth instead of a fitted one.
- **Threshold gate.** Only games whose projected 30-day total is at
  least 1.7x the visits they still need make the list, ordered by that
  ratio, best first.
- **Quiet-week raised bar.** The platform's mood is read from the
  snapshot itself: when the median fitted slope across eligible games is
  below -0.015 and fewer than 35% of them are growing, the whole week is
  drifting down and the gate rises to 2.0x, so weak candidates stay out
  instead of filling the list.
- **Fading-spike guard.** When spikes were cleaned and the last three
  kept days sit well below the fitted level and are themselves falling
  steeply, the projection restarts from their median instead of trusting
  the inflated fit.
- **What is ignored on purpose.** Names, creators, favorites and
  session length carry no signal in the simulation, so the ranking reads
  only total visits and the daily series — a game is judged purely on
  whether its recent traffic, cleaned of spikes, can credibly carry it
  to 100,000.

## Verification

Checked locally against the kit's 13 public examples (the brief's
example plus 12 practice snapshots):

- **13/13 pass their dev bar** (ex1 at 1.0, practice weeks at 0.4)
- **Total score 9.42 / 13** under the bounty scoring formula
- Output is byte-identical to the expected outputs, and two runs
  produce byte-identical results

## Usage

```sh
python3 main.py
```

The program reads each snapshot from `/input/<id>.in` and writes its
answer to `/output/<id>.out` (directories overridable with the
`MAKEFUN_INPUT_DIR` and `MAKEFUN_OUTPUT_DIR` environment variables, or
by passing input files as arguments). It uses only the Python standard
library, makes no network calls, and is fully deterministic.

[bounty-badge-v4]: https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg
