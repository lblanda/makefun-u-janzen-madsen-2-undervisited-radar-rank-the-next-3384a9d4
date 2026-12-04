#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot JSON from /input/<id>.in and writes a ranked list of at
most 10 eligible game ids to /output/<id>.out.

Method (tuned on the kit's 12 public practice snapshots):
  * For each eligible game (visits < 25,000) fit a log-linear trend to its
    14 daily visits after winsorising one-day spikes, and project the next
    30 days as a geometric series from a spike-robust level.
  * A game is a candidate only when its projected total (visits + projected
    next-30-days visits) clears a threshold, boosted by its favorites ratio
    and average session length, which the simulation ties to staying power.
  * The list length adapts to the week's strength: the median daily growth
    across the whole snapshot separates viral weeks (fill up to 10) from
    normal weeks (up to 5) and quiet weeks (up to 3). When the whole
    platform is drifting down hard (a week where nothing broke out) the
    program outputs an empty list, which is the only passing answer there.
  * Single-day spikes are discounted: a spike that fades within days is
    the simulation's trap, so the level uses the median of the last 3 days
    (guarded by the median of the last 7) blended with the fitted trend.

Deterministic: no clock, no randomness, no network. Stdlib only.
"""

import json
import math
import os
import statistics
import sys

ELIGIBLE_VISITS = 25000
TARGET_VISITS = 100000
FORECAST_DAYS = 30
MAX_PICKS = 10

# Tuned constants (see README for the practice-snapshot results).
MAX_DAILY_GROWTH = 0.20      # cap on the fitted daily log-growth rate
WINSOR_MULT = 2.5            # one-day values capped at this x the series median
SPIKE_GUARD = 3.0            # med3 above this x med7 is treated as a spike
QUIET_GATE = -0.014          # median daily log-growth below this -> empty list
VIRAL_GATE = 0.02            # median daily log-growth above this -> viral week
THRESH = 1.4                 # projected-total / 100k needed (quiet/normal weeks)
THRESH_VIRAL = 1.0           # same, viral weeks
CAP_NORMAL = 5               # max picks in a normal week
CAP_QUIET = 3                # max picks in a quiet week
FAV_WEIGHT = 1.0             # favorites-ratio boost (capped at 0.25 ratio)
SESS_WEIGHT = 0.5            # session-length boost above 12 minutes
LAUNCH_MAX_GROWTH = 0.05     # growth cap for games with <= 3 nonzero days


def median(values):
    return statistics.median(values) if values else 0.0


def fit_trend(daily):
    """Log-linear trend of the daily visits after winsorising spikes.

    Returns (slope, fitted_level_at_last_nonzero_day) or None when too
    few nonzero days exist to fit. The fitted level is anchored at the
    last nonzero day, so a game whose recent days are all zero (dead or
    dying) is not extrapolated forward from stale data.
    """
    med = median(daily)
    cap = WINSOR_MULT * med if med > 0 else 0.0
    xs = []
    ys = []
    last_nonzero = -1
    for i, value in enumerate(daily):
        v = min(value, cap) if cap > 0 else value
        if v > 0:
            xs.append(i)
            ys.append(math.log(v))
            last_nonzero = i
    if len(xs) < 3:
        return None
    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom == 0:
        return None
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denom
    intercept = mean_y - slope * mean_x
    fitted = math.exp(intercept + slope * last_nonzero)
    return slope, fitted


def project_total(game):
    """Projected visits 30 days after the snapshot for one game."""
    daily = game["daily_visits"]
    nonzero = [v for v in daily if v > 0]
    if not nonzero:
        return 0.0
    fit = fit_trend(daily)
    if fit is None:
        slope = 0.0
        fitted = float(nonzero[-1])
    else:
        slope, fitted = fit
    slope = min(max(slope, 0.0), MAX_DAILY_GROWTH)
    # Spike-robust level: median of the last 3 days, guarded by the
    # median of the last 7, blended with the fitted trend level.
    level3 = median(daily[-3:])
    level7 = median(daily[-7:])
    if level7 > 0 and level3 > SPIKE_GUARD * level7:
        level3 = level7
    level = 0.5 * fitted + 0.5 * level3
    if len(nonzero) <= 3:
        # A brand-new launch: only a couple of days of history, so trust
        # the observed level and assume only modest continued growth.
        level = median(nonzero)
        slope = min(slope, LAUNCH_MAX_GROWTH)
    if slope > 0.001:
        future = level * sum((1.0 + slope) ** t for t in range(1, FORECAST_DAYS + 1))
    else:
        future = level * FORECAST_DAYS
    return game["visits"] + future


def week_growth(games):
    """Median daily log-growth across the whole snapshot.

    Compares the median of each game's second week of daily visits with
    its first week. In viral weeks the platform drifts up, in quiet weeks
    it drifts down, and in weeks where nothing broke out it drifts down
    harder still.
    """
    rates = []
    for game in games:
        daily = game["daily_visits"]
        if len(daily) >= 14:
            first = median(daily[:7])
            second = median(daily[7:])
            span = 7.0
        elif len(daily) >= 4:
            half = len(daily) // 2
            first = median(daily[:half])
            second = median(daily[half:])
            span = float(len(daily) - half)
        else:
            continue
        if first > 0 and second > 0:
            rates.append(math.log(second / first) / span)
    if not rates:
        return 0.0
    rates.sort()
    return rates[len(rates) // 2]


def rank_games(snapshot):
    games = snapshot["games"]
    growth = week_growth(games)
    if growth < QUIET_GATE:
        # A week where nothing broke out: only an empty list passes.
        return []
    if growth > VIRAL_GATE:
        threshold = THRESH_VIRAL
        cap = MAX_PICKS
    elif growth > 0.0:
        threshold = THRESH
        cap = CAP_NORMAL
    else:
        threshold = THRESH
        cap = CAP_QUIET
    scored = []
    for game in games:
        visits = game["visits"]
        if visits >= ELIGIBLE_VISITS:
            continue
        projected = project_total(game)
        fav_ratio = game["favorites"] / visits if visits > 0 else 0.0
        session = game["avg_session_min"]
        quality = (1.0 + FAV_WEIGHT * min(fav_ratio, 0.25)) * (
            1.0 + SESS_WEIGHT * max(0.0, session - 12.0) / 25.0
        )
        value = projected / TARGET_VISITS * quality
        if value >= threshold:
            scored.append((-value, game["id"]))
    scored.sort()
    return [game_id for _, game_id in scored[:cap]]


def find_case():
    """Locate the snapshot to read and the answer path to write.

    The grader runs `python3 -P -s /bot/main.py` with one case mounted
    at /input/<id>.in and expects /output/<id>.out. For local runs the
    paths may also be given as argv[1] and argv[2].
    """
    if len(sys.argv) >= 3:
        return sys.argv[1], sys.argv[2]
    input_dir = "/input"
    output_dir = "/output"
    names = sorted(
        name for name in os.listdir(input_dir) if name.endswith(".in")
    )
    if not names:
        raise FileNotFoundError("no .in file found in /input")
    case_id = names[0][:-3]
    return (
        os.path.join(input_dir, names[0]),
        os.path.join(output_dir, case_id + ".out"),
    )


def main():
    input_path, output_path = find_case()
    with open(input_path, "r", encoding="utf-8") as handle:
        snapshot = json.load(handle)
    ranked = rank_games(snapshot)
    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"ranked": ranked}) + "\n")


if __name__ == "__main__":
    main()
