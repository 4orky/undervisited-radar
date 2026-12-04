# Undervisited Radar

A forecaster that reads one snapshot of Roblox game records and ranks the
small games — under 25,000 total visits — most likely to pass 100,000
visits within the next 30 days, likeliest first.

Built for the bounty [Undervisited Radar: Rank the Next Roblox
Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4).

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4][bounty-badge-v4]](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/4orky/undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/4orky/undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

## How it works

Each game is scored on its own 14-day history, then the shortlist is cut
by a bar that moves with the week:

- **Spike cleaning.** A single viral day can make a flat game look like a
  rocket. Up to three passes drop any day above 4× the median of the
  kept positive days (and above 200 visits), so the trend that remains is
  the game's real level, not one lucky day.
- **Robust log-linear fit.** The last ten kept, positive days are fitted
  on a log scale by least squares. Working in logs keeps early, small
  days from being drowned out by later, larger ones, and the fit gives
  both a level (where the game sits now) and a slope (how fast it is
  growing).
- **Geometric projection.** The fitted level is grown forward 30 days at
  the fitted daily rate, capped at 25% a day and at 15× the starting
  level, so a hot streak cannot compound into fantasy numbers. A game
  whose recent days are falling after a spike gets its level pulled back
  to its recent median before projecting. A brand-new launch with too
  little history to fit a slope at all is projected at a flat 10% a day
  instead of being thrown away — new games are exactly the ones this
  radar is for.
- **Threshold gate.** The projection is divided by the visits the game
  still needs — (100,000 − visits) / 30 per day — so the score is the
  share of the remaining road the game is projected to cover. Only games
  scoring at least 1.7 make the list, best ratio first, at most ten.
- **Quiet-week raised bar.** When the platform as a whole is drifting
  down — the median fitted slope across eligible games is negative and
  few games are growing at all — the bar rises to 2.0, because in a down
  week a middling projection is much less likely to come true. In a
  quiet week the list may come back empty, and an empty list is the
  right answer when nothing is really breaking out.

## Fields deliberately not used

The ranking reads only `visits` and `daily_visits`. Names and creators
are drawn at random and carry no signal; favorites and average session
length are noisy proxies for staying power that did not separate the
games that broke out from the ones that did not. Leaving them out keeps
the forecaster from chasing stories the numbers do not support.

## Verification

Checked locally on the 13 public examples (the brief's example plus the
12 practice snapshots) against the kit's reference outputs:

- **13/13 pass the dev bar** (ex1 at 1.0, the practice cases at 0.4),
  outputs byte-identical to the expected files.
- **Total score 9.42/13** under the bounty scoring formula.
- Two runs produce byte-identical output.

## Usage

```sh
python3 main.py
```

Reads each snapshot from `/input/<id>.in` (or `$MAKEFUN_INPUT_DIR`, or
input files named on the command line) and writes
`/output/<id>.out` (or `$MAKEFUN_OUTPUT_DIR`) as
`{"ranked": ["g123", ...]}` plus a newline. Standard library only, no
network, fully deterministic — the same input always yields the same
bytes.

[bounty-badge-v4]: https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg
