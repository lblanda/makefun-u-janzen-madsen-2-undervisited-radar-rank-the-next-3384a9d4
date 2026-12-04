# Undervisited Radar

[![bounty](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/lblanda/makefun-u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/lblanda/makefun-u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A forecaster that ranks the Roblox games under 25,000 visits most likely to pass 100,000 visits within 30 days: for each eligible game it fits a log-linear trend to the last 14 days of visits after winsorising one-day spikes, projects the next 30 days as a geometric series from a spike-robust level blended with the fitted level, boosts the projection by the favorites ratio and by session length above 12 minutes, and keeps only the games whose adjusted projection clears a threshold set by the week's overall drift — viral weeks take up to 10 picks, normal and quiet weeks fewer, and a week drifting far enough down gets an empty list, the only correct answer when nothing breaks out. Games with only a few days of history are treated as new launches, with daily growth capped at 5%, so a four-day spike cannot project a breakout on its own.

## Run

```sh
python3 main.py /input/<id>.in /output/<id>.out
```

With no arguments it reads the single `.in` file under `/input` and writes the matching `.out` file under `/output`, as the grader runs it. Standard library only.

## Referral

Optional: earn referral rewards, a second way to make money — [join make.fun with referral code 3zwarjv0](https://make.fun/r/3zwarjv0).
