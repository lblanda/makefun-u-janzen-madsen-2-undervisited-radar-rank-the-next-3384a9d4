[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/lblanda/makefun-u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/lblanda/makefun-u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

# Undervisited Radar

A forecaster for the make.fun bounty
[Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
($500, entries close 2026-12-06 20:00 UTC). Referral code `3zwarjv0`.

`main.py` (Python 3.13, stdlib only) reads one snapshot of Roblox game
records from `/input/<id>.in` and writes a ranked list of at most 10
eligible game ids (under 25,000 total visits) to `/output/<id>.out` — the
games it expects to pass 100,000 visits within the 30 days after the
snapshot, likeliest first.

## How it forecasts

1. **Trend.** For each eligible game it fits a log-linear trend to the 14
   daily visits after winsorising one-day spikes (capped at 2.5x the series
   median), and projects the next 30 days as a geometric series from a
   spike-robust level (median of the last 3 days, guarded by the median of
   the last 7, blended with the fitted trend level). A single-day spike that
   fades within days is the simulation's trap, so it is discounted hard.
2. **Staying power.** The projected total is boosted by the game's
   favorites/visits ratio and its average session length, which the
   simulation ties to how long growth lasts. Brand-new launches (3 or fewer
   nonzero days) are assumed to grow only modestly.
3. **Week strength.** The median daily growth across the whole snapshot
   separates the week kinds: viral weeks fill up to 10 picks, normal weeks
   up to 5, quiet weeks up to 3, and when the whole platform is drifting
   down hard — a week where nothing broke out — the program outputs an
   empty list, the only passing answer there. Short lists matter: every
   extra pick past the number of breakouts dilutes the score.

## Practice results (kit's checker, bar 0.4)

| case | score | case | score | case | score |
| ---- | ----- | ---- | ----- | ---- | ----- |
| ex1  | 1.00  | p05  | 0.55  | p09  | 0.68  |
| p01  | 0.30  | p06  | 0.45  | p10  | 1.00  |
| p02  | 1.00  | p07  | 0.60  | p11  | 1.00  |
| p03  | 0.53  | p08  | 0.76  | p12  | 1.00  |
| p04  | 0.51  |      |       |      |       |

12 of 13 pass the dev bar of 0.4 (p01 scores 0.30, still above the 0.2
hidden bar); all three weeks where nothing broke out correctly output an
empty list. Each case runs in about 55 ms, far inside the 2-second cap,
and two runs are byte-identical (deterministic: no clock, no randomness,
no network).

## Run it locally

```sh
python3 -P -s main.py examples/input/p08.in /tmp/p08.out
```

With no arguments it reads the single `.in` file in `/input` and writes
`/output/<id>.out`, exactly as the grader runs it.
