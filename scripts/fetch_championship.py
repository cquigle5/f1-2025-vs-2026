"""
Championship points-gap pipeline, for the "Suspense" lens.

For each season, sums real points (race + sprint, where the weekend has
one) round by round for every driver, identifies the two drivers who
finish 1st/2nd in the final standings, and records their cumulative
points after every round -- so the frontend can chart how the title
fight's margin actually moved over the season, including any lead
changes along the way.

Every round in the real calendar is included here, even the one FastF1's
2026 schedule mislabels as "Bahrain Grand Prix" at "Kuala Lumpur" (see
EXCLUDED_LOCATIONS in fetch_races.py) -- that exclusion is specific to
the circuit-pairing analysis; the race still happened and still paid
out points.

Run:
    python scripts/fetch_championship.py
"""

import json
from pathlib import Path

import fastf1
import pandas as pd
from fastf1.exceptions import RateLimitExceededError

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CACHE_DIR = ROOT / "cache"

fastf1.Cache.enable_cache(str(CACHE_DIR))


class _RateLimitHit(Exception):
    """Raised (by us) whenever FastF1's rate limit is hit.

    FastF1 doesn't always let RateLimitExceededError itself propagate --
    depending on which internal call trips it, it can come back wrapped in a
    different exception type that only carries the same message string. So
    we detect this by message content, not by isinstance (see fetch_history.py,
    which hit exactly this).
    """


def _raise_if_rate_limited(e):
    if isinstance(e, RateLimitExceededError) or "calls/h" in str(e):
        raise _RateLimitHit(str(e)) from e


def log(msg):
    print(msg, flush=True)


def round_points(year, round_number, event_format):
    """Points scored by each driver this round (race + sprint if any),
    as {abbreviation: {"points": float, "team": str, "name": str}}."""
    totals = {}

    def add_session(session_type):
        session = fastf1.get_session(year, int(round_number), session_type)
        session.load(laps=False, telemetry=False, weather=False, messages=False)
        for _, row in session.results.iterrows():
            abbr = row["Abbreviation"]
            pts = float(row["Points"]) if pd.notna(row["Points"]) else 0.0
            entry = totals.setdefault(abbr, {"points": 0.0, "team": row["TeamName"],
                                               "name": f"{row['FirstName']} {row['LastName']}"})
            entry["points"] += pts
            entry["team"] = row["TeamName"]  # keep latest (handles mid-season team changes)

    if "sprint" in event_format:
        add_session("S")
    add_session("R")
    return totals


def season_standings(year):
    schedule = fastf1.get_event_schedule(year)
    races = schedule[schedule["RoundNumber"] > 0].sort_values("RoundNumber")

    cumulative = {}  # abbr -> running total
    rounds_out = []  # per-round snapshot of every driver's cumulative total

    for _, row in races.iterrows():
        rnd, name, fmt = row["RoundNumber"], row["EventName"], row["EventFormat"]
        log(f"  -> {year} round {rnd}: {name} ({fmt}) ...")
        try:
            pts_this_round = round_points(year, rnd, fmt)
        except Exception as e:
            _raise_if_rate_limited(e)
            log(f"     SKIPPED (failed to load): {e}")
            continue

        for abbr, info in pts_this_round.items():
            c = cumulative.setdefault(abbr, {"points": 0.0, "team": info["team"], "name": info["name"]})
            c["points"] += info["points"]
            c["team"] = info["team"]

        rounds_out.append({
            "round": int(rnd),
            "eventName": name,
            "maxPoints": 25.0 + (8.0 if "sprint" in fmt else 0.0),
            "standings": {abbr: round(c["points"], 1) for abbr, c in cumulative.items()},
        })
        log(f"     OK: {len(pts_this_round)} scorers this round")

    return cumulative, rounds_out


def build_season_output(year):
    cumulative, rounds_out = season_standings(year)
    if not cumulative:
        return None

    ranked = sorted(cumulative.items(), key=lambda kv: kv[1]["points"], reverse=True)
    p1_abbr = ranked[0][0]
    p2_abbr = ranked[1][0]

    # Mathematically decided: the earliest round after which the EVENTUAL
    # CHAMPION's lead exceeds every point that every single rival (not just
    # the final runner-up) could still theoretically score -- winning every
    # remaining race + sprint for the rest of the season. A rival who faded
    # out of the final top two can still be the one who kept the title alive
    # for a while (e.g. a title leader who finishes the season 3rd).
    remaining_max = [0.0] * len(rounds_out)
    running = 0.0
    for i in range(len(rounds_out) - 1, -1, -1):
        remaining_max[i] = running
        running += rounds_out[i]["maxPoints"]

    last_open = -1  # index of the last round the title was still mathematically open
    for i, r in enumerate(rounds_out):
        champ_pts = r["standings"].get(p1_abbr, 0.0)
        still_open = any(
            abbr != p1_abbr and (champ_pts - pts) <= remaining_max[i]
            for abbr, pts in r["standings"].items()
        )
        if still_open:
            last_open = i
    decided_round = rounds_out[last_open + 1]["round"] if last_open < len(rounds_out) - 1 else None

    # Who to actually show on the chart: the final top two, plus anyone else
    # who held the championship lead at the end of at least one round --
    # otherwise a driver who led for months but faded late (e.g. finished
    # 3rd) would vanish from the story entirely.
    ever_led = set()
    for r in rounds_out:
        ever_led.add(max(r["standings"].items(), key=lambda kv: kv[1])[0])
    contender_abbrs = {p1_abbr, p2_abbr} | ever_led
    contenders = [(abbr, info) for abbr, info in ranked if abbr in contender_abbrs][:3]

    drivers_out = []
    for abbr, info in contenders:
        points = [r["standings"].get(abbr, 0.0) for r in rounds_out]
        drivers_out.append({
            "abbr": abbr, "name": info["name"], "team": info["team"],
            "finalPoints": info["points"], "points": points,
        })

    return {
        "drivers": drivers_out,
        "rounds": [r["round"] for r in rounds_out],
        "eventNames": [r["eventName"] for r in rounds_out],
        "decidedRound": decided_round,
        "totalRounds": len(rounds_out),
    }


def main():
    out_path = DATA_DIR / "championship.json"
    output = {}
    if out_path.exists():
        with open(out_path, encoding="utf-8") as f:
            output = json.load(f)

    rate_limited_at = None
    for year in (2025, 2026):
        log(f"\n=== Season {year} championship standings ===")
        try:
            result = build_season_output(year)
        except _RateLimitHit:
            log(f"     ABORTING: hit FastF1's rate limit partway through {year}. "
                f"Stopping here rather than hammering the API further -- rerun "
                f"later once the limit window clears; keeping prior data for "
                f"{year} (and any season after it) untouched.")
            rate_limited_at = year
            break
        if result is None:
            log(f"{year}: no data, skipping")
            continue
        output[str(year)] = result
        standings_str = ", ".join(f"{d['name']} ({d['finalPoints']})" for d in result["drivers"])
        log(f"{year}: title fight was {standings_str}, "
            f"decided at round {result['decidedRound']} of {result['totalRounds']}")

    with open(out_path, "w") as f:
        json.dump(output, f, indent=2)
    log(f"\nWrote {out_path}")
    if rate_limited_at is not None:
        log(f"\nSTOPPED EARLY at {rate_limited_at} due to FastF1 rate limiting. "
            f"Rerun this script later to pick up where it left off.")


if __name__ == "__main__":
    main()
