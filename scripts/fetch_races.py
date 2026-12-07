"""
F1 2025 vs 2026 regulation comparison - data pipeline.

Pulls every 2025 Grand Prix and every completed 2026 Grand Prix so far,
matches races across seasons by circuit location, and computes pass counts
(loose/strict), close-lap counts, and lap-by-lap position data. Writes
everything to data/races.json. Races from the 2026 schedule that haven't
been run yet simply fail to load and are skipped -- no hardcoded cutoff.

Run modes:
    python scripts/fetch_races.py --test     # 3 races, fast sanity check
    python scripts/fetch_races.py            # full 2025 + 2026 field
"""

import argparse
import json
import sys
from pathlib import Path

import fastf1
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"
DATA_DIR = ROOT / "data"
CLOSE_GAP_THRESHOLD = 1.0  # seconds
SC_VSC_STATUSES = {"4", "6", "7"}  # SafetyCar, VSC, VSCEnding (FastF1 TrackStatus codes)

# FastF1's schedule sometimes labels the same circuit differently across
# seasons (e.g. Monaco is "Monaco" in 2025 but "Monte Carlo" in 2026).
# Normalize known aliases to one canonical name so circuit matching works.
LOCATION_ALIASES = {
    "Monte Carlo": "Monaco",
    "Yas Marina": "Yas Island",
}

# Excluded outright: FastF1's 2026 schedule lists round 16 as a "Bahrain Grand
# Prix" located at "Kuala Lumpur" -- a schedule data anomaly, not a real
# relocation of the Bahrain GP. It isn't comparable to the 2025 Bahrain GP
# (Sakhir), so both are dropped rather than left in as a misleading "unpaired"
# pair.
EXCLUDED_LOCATIONS = {
    2025: {"Sakhir"},
    2026: {"Kuala Lumpur"},
}

CACHE_DIR.mkdir(exist_ok=True)
DATA_DIR.mkdir(exist_ok=True)
fastf1.Cache.enable_cache(str(CACHE_DIR))


def log(msg):
    print(msg, flush=True)


def get_season_races(year, through_event_name_substr=None):
    """Return schedule rows for real Grands Prix only (no testing), as a DataFrame.
    If through_event_name_substr is given, truncate to rounds <= the round whose
    EventName contains that substring (used to cap 2026 at Las Vegas)."""
    schedule = fastf1.get_event_schedule(year)
    races = schedule[schedule["RoundNumber"] > 0].copy()
    races = races.sort_values("RoundNumber")
    races["Location"] = races["Location"].replace(LOCATION_ALIASES)
    excluded = EXCLUDED_LOCATIONS.get(year, set())
    if excluded:
        races = races[~races["Location"].isin(excluded)]

    if through_event_name_substr:
        mask = races["EventName"].str.contains(through_event_name_substr, case=False, na=False)
        if not mask.any():
            raise RuntimeError(f"Could not find an event matching '{through_event_name_substr}' in {year} schedule")
        cutoff_round = races.loc[mask, "RoundNumber"].iloc[0]
        races = races[races["RoundNumber"] <= cutoff_round]

    return races


def match_circuits(races_2025, races_2026):
    """Match races across seasons by circuit Location. Returns
    (paired list of (loc, row2025, row2026), unpaired_2025 list, unpaired_2026 list)."""
    loc_2025 = {row["Location"]: row for _, row in races_2025.iterrows()}
    loc_2026 = {row["Location"]: row for _, row in races_2026.iterrows()}

    paired = []
    unpaired_2025 = []
    unpaired_2026 = []

    for loc, row in loc_2025.items():
        if loc in loc_2026:
            paired.append((loc, row, loc_2026[loc]))
        else:
            unpaired_2025.append(row)

    for loc, row in loc_2026.items():
        if loc not in loc_2025:
            unpaired_2026.append(row)

    return paired, unpaired_2025, unpaired_2026


def print_pairing_report(paired, unpaired_2025, unpaired_2026):
    log("\n=== Circuit matching report ===")
    log(f"Paired circuits (raced in both 2025 and 2026): {len(paired)}")
    for loc, r25, r26 in sorted(paired, key=lambda x: x[0]):
        log(f"  {loc:25s}  2025: {r25['EventName']:35s}  2026: {r26['EventName']}")

    log(f"\nUnpaired 2025-only circuits: {len(unpaired_2025)}")
    for row in unpaired_2025:
        log(f"  {row['Location']:25s}  {row['EventName']}")

    log(f"\nUnpaired 2026-only circuits: {len(unpaired_2026)}")
    for row in unpaired_2026:
        log(f"  {row['Location']:25s}  {row['EventName']}")
    log("")


def load_race_session(year, round_number):
    session = fastf1.get_session(year, int(round_number), "R")
    session.load(laps=True, telemetry=False, weather=False, messages=False)
    return session


def driver_final_status(session):
    """Map abbreviation -> True if the driver was classified at the finish
    (this includes being lapped -- a lapped car still finished the race),
    False if retired/DNS/DSQ/not classified.

    ClassifiedPosition is a number (as a string) for anyone classified, or a
    letter ("R" retired, "W" withdrawn/DNS, "D" disqualified, "N" not
    classified) otherwise -- unlike the free-text Status column, whose
    wording for a lapped-but-classified car isn't consistent ("+1 Lap" in
    most seasons, but "Lapped" in this project's data), ClassifiedPosition
    is the reliable signal.
    """
    results = session.results
    status = {}
    for _, row in results.iterrows():
        cp = str(row.get("ClassifiedPosition", ""))
        status[row["Abbreviation"]] = cp.isdigit()
    return status


def grid_positions(session):
    """Map abbreviation -> starting grid position, as a baseline for lap 1."""
    grid = {}
    for _, row in session.results.iterrows():
        gp = row.get("GridPosition")
        if pd.notna(gp):
            grid[row["Abbreviation"]] = int(gp)
    return grid


def compute_pass_counts_and_lap_data(session, grid=None):
    laps = session.laps.copy()
    if laps.empty:
        return None

    finished_map = driver_final_status(session)

    # track status per lap number: does this lap number overlap any SC/VSC period?
    # FastF1 track_status has Time + Status columns describing transitions.
    # We approximate by checking, for each lap row, laps['TrackStatus'] which
    # already lists the status codes active during that lap for that driver.
    laps["TrackStatus"] = laps["TrackStatus"].fillna("")

    def had_sc_vsc(status_str):
        return any(code in SC_VSC_STATUSES for code in str(status_str))

    laps["is_sc_vsc"] = laps["TrackStatus"].apply(had_sc_vsc)
    laps["pitted"] = laps["PitInTime"].notna() | laps["PitOutTime"].notna()

    max_lap = int(laps["LapNumber"].max())
    drivers = laps["Driver"].unique().tolist()

    # Build per-lap position -> driver, and driver -> row lookups for fast access
    by_lap = {}
    for lap_num in range(1, max_lap + 1):
        lap_rows = laps[laps["LapNumber"] == lap_num]
        by_lap[lap_num] = lap_rows.set_index("Driver")

    # Lap 0 = starting grid, so lap-1 position changes can be measured too
    # (they always count toward "loose" and are always excluded from "strict").
    if grid:
        by_lap[0] = pd.DataFrame(
            {
                "Position": pd.Series(grid, dtype="float64"),
                "pitted": False,
                "is_sc_vsc": False,
            }
        )

    loose_count = 0
    strict_count = 0
    close_lap_count = 0
    driver_lap_records = []  # for the lap-by-lap chart
    pass_events = []  # for the referee mini-game: every loose-counted position gain
    strict_pass_laps = {d: set() for d in drivers}
    close_behind_laps = {d: set() for d in drivers}

    for lap_num in range(1, max_lap + 1):
        cur = by_lap.get(lap_num)
        prev = by_lap.get(lap_num - 1)

        if cur is None or cur.empty:
            continue

        # --- close laps: gap to car ahead within this lap, via finishing order ---
        valid = cur[cur["Position"].notna() & cur["Time"].notna()].copy()
        valid = valid[~valid["pitted"]]
        valid = valid.sort_values("Time")
        times = valid["Time"].tolist()
        idxs = valid.index.tolist()
        for i in range(1, len(times)):
            gap = (times[i] - times[i - 1]).total_seconds()
            if 0 <= gap <= CLOSE_GAP_THRESHOLD:
                close_lap_count += 1
                close_behind_laps[idxs[i]].add(lap_num)

        # --- position gains (passes) ---
        if prev is not None:
            for drv in cur.index:
                if drv not in prev.index:
                    continue
                pos_cur = cur.loc[drv, "Position"]
                pos_prev = prev.loc[drv, "Position"]
                if pd.isna(pos_cur) or pd.isna(pos_prev):
                    continue
                gain = int(pos_prev) - int(pos_cur)
                if gain <= 0:
                    continue  # no position gained

                loose_count += gain

                # strict exclusions
                exclude = False
                if lap_num == 1:
                    exclude = True
                if bool(cur.loc[drv, "pitted"]) or bool(prev.loc[drv, "pitted"]):
                    exclude = True
                if bool(cur.loc[drv, "is_sc_vsc"]) or bool(prev.loc[drv, "is_sc_vsc"]):
                    exclude = True
                if not finished_map.get(drv, True):
                    exclude = True

                # identify rival(s): driver(s) whose position this driver's gain passed through
                rival_positions = range(int(pos_cur), int(pos_prev))
                for rp in rival_positions:
                    rival_rows_prev = prev[prev["Position"] == rp]
                    if rival_rows_prev.empty:
                        continue
                    rival = rival_rows_prev.index[0]
                    if rival == drv:
                        continue
                    if rival in cur.index:
                        if bool(cur.loc[rival, "pitted"]) or bool(prev.loc[rival, "pitted"]):
                            exclude = True
                    if not finished_map.get(rival, True):
                        exclude = True

                if not exclude:
                    strict_count += gain
                    strict_pass_laps[drv].add(lap_num)

                # record one representative event for the referee mini-game:
                # the rival whose position this driver now occupies
                primary_rival_rows = prev[prev["Position"] == int(pos_cur)]
                primary_rival = primary_rival_rows.index[0] if not primary_rival_rows.empty else None

                reason = None
                if exclude:
                    if lap_num == 1:
                        reason = "lap1"
                    elif not finished_map.get(drv, True) or (
                        primary_rival and not finished_map.get(primary_rival, True)
                    ):
                        reason = "retired"
                    elif bool(cur.loc[drv, "pitted"]) or bool(prev.loc[drv, "pitted"]) or (
                        primary_rival in cur.index
                        and (bool(cur.loc[primary_rival, "pitted"]) or bool(prev.loc[primary_rival, "pitted"]))
                    ):
                        reason = "pit"
                    elif bool(cur.loc[drv, "is_sc_vsc"]) or bool(prev.loc[drv, "is_sc_vsc"]):
                        reason = "safety_car"
                    else:
                        reason = "other"

                pass_events.append(
                    {
                        "lap": lap_num,
                        "driver": drv,
                        "rival": primary_rival,
                        "positionsGained": gain,
                        "positionAfter": int(pos_cur),
                        "strict": not exclude,
                        "reason": reason,
                    }
                )

        # record per-driver lap data for the lap chart
        for drv in cur.index:
            pos = cur.loc[drv, "Position"]
            if pd.isna(pos):
                continue
            driver_lap_records.append(
                {
                    "driver": drv,
                    "lap": lap_num,
                    "position": int(pos),
                }
            )

    # attach strict-pass / close-behind flags now that we know the full sets
    for rec in driver_lap_records:
        rec["strictPass"] = rec["lap"] in strict_pass_laps.get(rec["driver"], set())
        rec["closeBehind"] = rec["lap"] in close_behind_laps.get(rec["driver"], set())

    return {
        "loosePassCount": int(loose_count),
        "strictPassCount": int(strict_count),
        "closeLaps": int(close_lap_count),
        "raceLaps": max_lap,
        "driverLaps": driver_lap_records,
        "passEvents": pass_events,
        "driverFinished": finished_map,
    }


def driver_teams(session):
    """Map abbreviation -> team name for every driver in the session."""
    teams = {}
    for _, row in session.results.iterrows():
        teams[row["Abbreviation"]] = row["TeamName"]
    return teams


def summarize_results(session):
    results = session.results.sort_values("Position")
    podium = []
    for _, row in results.head(3).iterrows():
        podium.append(
            {
                "position": int(row["Position"]) if pd.notna(row["Position"]) else None,
                "driver": row["Abbreviation"],
                "fullName": f"{row['FirstName']} {row['LastName']}",
                "team": row["TeamName"],
            }
        )
    winner = podium[0] if podium else None
    return winner, podium


def process_race(year, round_number, event_name, location, country, event_date):
    log(f"  -> loading {year} round {round_number}: {event_name} ...")
    try:
        session = load_race_session(year, round_number)
    except Exception as e:
        log(f"     SKIPPED ({event_name} {year}): failed to load session: {e}")
        return None

    try:
        pass_data = compute_pass_counts_and_lap_data(session, grid=grid_positions(session))
        if pass_data is None:
            log(f"     SKIPPED ({event_name} {year}): no lap data available")
            return None
        winner, podium = summarize_results(session)
        teams = driver_teams(session)
    except Exception as e:
        log(f"     SKIPPED ({event_name} {year}): failed to process: {e}")
        return None

    record = {
        "season": year,
        "round": int(round_number),
        "eventName": event_name,
        "location": location,
        "country": country,
        "date": str(event_date),
        "winner": winner,
        "podium": podium,
        "driverTeams": teams,
        **pass_data,
    }
    log(
        f"     OK: {pass_data['raceLaps']} laps, "
        f"loose={pass_data['loosePassCount']}, strict={pass_data['strictPassCount']}, "
        f"close={pass_data['closeLaps']}"
    )
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true", help="run only a small test subset of races")
    args = parser.parse_args()

    log("Fetching 2025 and 2026 event schedules...")
    races_2025 = get_season_races(2025)
    races_2026 = get_season_races(2026)

    paired, unpaired_2025, unpaired_2026 = match_circuits(races_2025, races_2026)
    print_pairing_report(paired, unpaired_2025, unpaired_2026)

    jobs = []  # (year, round, name, location, country, date)
    for _, row in races_2025.iterrows():
        jobs.append((2025, row["RoundNumber"], row["EventName"], row["Location"], row["Country"], row["EventDate"]))
    for _, row in races_2026.iterrows():
        jobs.append((2026, row["RoundNumber"], row["EventName"], row["Location"], row["Country"], row["EventDate"]))

    if args.test:
        # pick 2 paired races (one circuit, both seasons) + 1 unpaired to exercise all code paths
        test_jobs = []
        if paired:
            loc, r25, r26 = paired[0]
            test_jobs.append((2025, r25["RoundNumber"], r25["EventName"], r25["Location"], r25["Country"], r25["EventDate"]))
            test_jobs.append((2026, r26["RoundNumber"], r26["EventName"], r26["Location"], r26["Country"], r26["EventDate"]))
        if unpaired_2025:
            row = unpaired_2025[0]
            test_jobs.append((2025, row["RoundNumber"], row["EventName"], row["Location"], row["Country"], row["EventDate"]))
        jobs = test_jobs
        log(f"TEST MODE: running {len(jobs)} races only\n")

    results = []
    skipped = []
    for year, rnd, name, loc, country, date in jobs:
        rec = process_race(year, rnd, name, loc, country, date)
        if rec is None:
            skipped.append(f"{year} {name}")
        else:
            results.append(rec)

    log("\n=== Summary: loose vs strict pass counts per race ===")
    log(f"{'Season':6s} {'Race':35s} {'Laps':5s} {'Loose':6s} {'Strict':7s} {'Close':6s}")
    for rec in sorted(results, key=lambda r: (r["season"], r["round"])):
        log(
            f"{rec['season']:<6d} {rec['eventName'][:35]:35s} {rec['raceLaps']:<5d} "
            f"{rec['loosePassCount']:<6d} {rec['strictPassCount']:<7d} {rec['closeLaps']:<6d}"
        )

    if skipped:
        log(f"\nSkipped races ({len(skipped)}):")
        for s in skipped:
            log(f"  - {s}")
    else:
        log("\nNo races were skipped.")

    output = {
        "generatedFrom": "FastF1",
        "pairing": {
            "paired": [loc for loc, _, _ in paired],
            "unpaired2025": [row["Location"] for row in unpaired_2025],
            "unpaired2026": [row["Location"] for row in unpaired_2026],
        },
        "races": results,
    }

    out_path = DATA_DIR / ("races.test.json" if args.test else "races.json")
    with open(out_path, "w") as f:
        json.dump(output, f, indent=2, default=str)
    log(f"\nWrote {out_path} ({len(results)} races)")


if __name__ == "__main__":
    main()
