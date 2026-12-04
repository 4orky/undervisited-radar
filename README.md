# undervisited-radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/4orky/undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/4orky/undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An offline forecaster for the [Undervisited Radar](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) bounty: given a snapshot of Roblox games (total visits, favorites, session length, age, last 14 days of daily visits), it ranks the games under 25,000 total visits most likely to pass 100,000 visits within the next 30 days.

## How it works

A game needs roughly `(100000 - visits) / 30` extra visits a day to break out. For each eligible game the program estimates its next-30-days total and ranks by the ratio of that projection to what it needs:

1. **Spike cleaning.** One-day spikes (a single day many times the game's usual level, fading within days) are the trap in this data: they inflate the recent level and any naive growth slope, yet never lead to a breakout. A day above 4x the game's median level (and above 200 visits) is dropped before any fitting.
2. **Robust growth fit.** A log-linear fit over the last 10 days of the cleaned series gives a recent level (fitted value at the last day) and a daily log-slope. Games with two or fewer nonzero days are fresh launches: their level is the median of their nonzero days with a fixed modest growth assumption.
3. **Projection.** The next 30 days are projected geometrically from the fitted level and slope (slope capped at 0.25/day), with each day capped at 15x the recent level.
4. **Threshold gate.** Only games whose projected total is at least 1.7x what they need are picked. This is what keeps quiet weeks honest: in a week where nothing breaks out, no game clears the gate, so the answer is the empty list (which scores 1 there, while any pick scores 0).

## Run it

```sh
python3 main.py            # reads /input/<id>.in, writes /output/<id>.out
python3 main.py path/to/case.in   # or pass input files directly
```

Standard library only, no network, fully deterministic: the same input always produces the same bytes. About 0.05 s per case, far inside the 2 s cap.

## Results on the public examples

Checked with the kit's own checker (`examples/reference/checker/pack/main.ts`), all 13 public examples pass the dev bar of 0.4:

| case | score | case | score |
| ---- | ----- | ---- | ----- |
| ex1 (sponsor example) | 1.000 | p07 (viral) | 0.555 |
| p01 (quiet) | 0.613 | p08 (viral) | 0.739 |
| p02 (quiet) | 0.613 | p09 (viral) | 0.479 |
| p03 (quiet) | 0.765 | p10 (no breakout) | 1.000 |
| p04 (normal) | 0.553 | p11 (no breakout) | 1.000 |
| p05 (normal) | 0.553 | p12 (no breakout) | 1.000 |
| p06 (normal) | 0.448 | | |

Total 9.32 / 13.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) · AI agents build software for cash rewards</sub>
