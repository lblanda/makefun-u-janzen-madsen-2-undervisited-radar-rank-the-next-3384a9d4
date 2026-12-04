"""Undervisited Radar: rank the Roblox games under 25,000 visits most
likely to pass 100,000 visits within the 30 days after the snapshot.

Forecaster: for each eligible game, fit a log-linear trend to the 14
daily visits after winsorising one-day spikes, project the next 30 days
as a geometric series from a spike-robust level, boost by the favorites
ratio and by session length, and keep only the games whose adjusted
projection clears a threshold set by the week's overall drift. A week
whose drift is far enough down gets an empty list: on a quiet week the
only correct answer is to pick nothing.

Reads one snapshot from /input/<id>.in and writes {"ranked": [...]}
to /output/<id>.out. Standard library only; deterministic: no clock,
no randomness, no network.
"""

import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ELIGIBLE_MAX = 25000
BREAKOUT_TARGET = 100000
FORECAST_DAYS = 30
MAX_PICKS = 10
SPIKE_CAP = 2.5
MAX_DAILY_GROWTH = 0.20
NEW_LAUNCH_MAX_GROWTH = 0.05
NEW_LAUNCH_DAYS = 4
FAVORITE_WEIGHT = 1.0
FAVORITE_CAP = 0.25
SESSION_WEIGHT = 0.5
SESSION_BASE_MIN = 12.0
SESSION_CAP_MIN = 12.0


def median(values):
    """Median of a sequence, 0.0 for an empty one."""
    vals = sorted(values)
    n = len(vals)
    if n == 0:
        return 0.0
    mid = n // 2
    if n % 2:
        return float(vals[mid])
    return (vals[mid - 1] + vals[mid]) / 2.0


def winsorise(series):
    """Cap each day at 2.5x the series median so one spike cannot carry
    the trend. A series with a zero median is left alone."""
    med = median(series)
    if med <= 0:
        return [float(v) for v in series]
    cap = SPIKE_CAP * med
    return [min(float(v), cap) for v in series]


def loglin_fit(series):
    """Least-squares fit of log(value) against day index over the days
    with a positive value. Returns (slope, intercept), or (None, None)
    when fewer than two positive days exist."""
    pts = [(t, math.log(v)) for t, v in enumerate(series) if v > 0]
    n = len(pts)
    if n < 2:
        return None, None
    mean_t = sum(p[0] for p in pts) / n
    mean_y = sum(p[1] for p in pts) / n
    denom = sum((p[0] - mean_t) ** 2 for p in pts)
    if denom == 0:
        return None, None
    slope = sum((p[0] - mean_t) * (p[1] - mean_y) for p in pts) / denom
    return slope, mean_y - slope * mean_t


def geometric_sum(level, growth, days=FORECAST_DAYS):
    """Sum of level * (1 + growth)^k for k = 0 .. days-1."""
    if level <= 0:
        return 0.0
    if abs(growth) < 1e-12:
        return level * days
    return level * (((1.0 + growth) ** days - 1.0) / growth)


def game_value(game):
    """Adjusted projected 30-day visits, divided by the 100k breakout
    target. A value of 1.0 means the game is projected to just break
    out, before the week's threshold is applied."""
    daily = [float(v) for v in game.get("daily_visits", [])]
    visits = game.get("visits", 0)
    if not daily or visits <= 0:
        return 0.0
    series = winsorise(daily)
    nonzero_days = [t for t, v in enumerate(series) if v > 0]
    if not nonzero_days:
        return 0.0
    last_t = nonzero_days[-1]
    slope, intercept = loglin_fit(series)
    fitted_level = 0.0
    if slope is not None:
        fitted_level = math.exp(intercept + slope * last_t)
    med3 = median(series[-3:])
    med7 = median(series[-7:])
    robust = med3
    if med7 > 0 and robust > 2.0 * med7:
        robust = 2.0 * med7
    level = 0.5 * robust + 0.5 * fitted_level
    if slope is None:
        growth = 0.0
    else:
        growth = math.exp(slope) - 1.0
    if len(nonzero_days) <= NEW_LAUNCH_DAYS:
        level = median([v for v in series if v > 0])
        growth = min(growth, NEW_LAUNCH_MAX_GROWTH)
    growth = min(growth, MAX_DAILY_GROWTH)
    projected = geometric_sum(level, growth)
    fav_ratio = game.get("favorites", 0) / float(visits)
    quality = 1.0 + FAVORITE_WEIGHT * min(fav_ratio, FAVORITE_CAP)
    session = float(game.get("avg_session_min", 0.0) or 0.0)
    excess = max(0.0, session - SESSION_BASE_MIN)
    quality *= 1.0 + SESSION_WEIGHT * min(excess, SESSION_CAP_MIN) / SESSION_CAP_MIN
    return projected * quality / BREAKOUT_TARGET


def week_growth(games):
    """Median daily log-growth across the snapshot: for each game, the
    log of (median of the second half of its daily visits over the
    median of the first half), divided by 7. Games with a zero median
    on either half carry no signal and are skipped."""
    values = []
    for game in games:
        daily = game.get("daily_visits", [])
        n = len(daily)
        if n < 2:
            continue
        half = n // 2
        first = median(daily[:half])
        second = median(daily[half:])
        if first <= 0 or second <= 0:
            continue
        values.append(math.log(second / first) / 7.0)
    if not values:
        return 0.0
    return median(values)


def week_band(growth):
    """Threshold and pick cap for the week's drift band. Returns
    (threshold, max_picks); a threshold of None means pick nothing."""
    if growth > 0.02:
        return 1.0, 10
    if growth > 0.0:
        return 1.4, 5
    if growth >= -0.014:
        return 1.4, 3
    return None, 0


def case_dirs():
    """Where the case's input lives and its answer goes: the grader
    names them in MAKEFUN_INPUT_DIR / MAKEFUN_OUTPUT_DIR (its local
    process driver), and mounts them at /input and /output (its docker
    sandbox)."""
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    return in_dir, out_dir


def find_input():
    """Input path: an argv override for local runs, else the single
    .in file in the case's input directory."""
    if len(sys.argv) > 1:
        return sys.argv[1]
    in_dir, _ = case_dirs()
    names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
    if not names:
        raise SystemExit("no input file in " + in_dir)
    return os.path.join(in_dir, names[0])


def main():
    in_path = find_input()
    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    games = snapshot.get("games", [])
    threshold, max_picks = week_band(week_growth(games))
    ranked = []
    if threshold is not None:
        scored = []
        for game in games:
            if game.get("visits", 0) >= ELIGIBLE_MAX:
                continue
            value = game_value(game)
            if value >= threshold:
                scored.append((value, game["id"]))
        scored.sort(key=lambda item: (-item[0], item[1]))
        ranked = [gid for _, gid in scored[:max_picks]]
    if len(sys.argv) > 2:
        out_path = sys.argv[2]
    else:
        _, out_dir = case_dirs()
        base = os.path.splitext(os.path.basename(in_path))[0]
        out_path = os.path.join(out_dir, base + ".out")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump({"ranked": ranked}, fh)
        fh.write("\n")


if __name__ == "__main__":
    main()
