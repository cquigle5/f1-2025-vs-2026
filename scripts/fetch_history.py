"""
Historical overtakes-per-race pipeline, for the regulation-era timeline.

Two sources, kept visually distinct because their counting methods differ:
  - 2011-2018: published figures (de Groote, 2021), dry races only. Hardcoded.
  - 2019-2026: this project's own strict-count pipeline via FastF1, dry races
    only, to match methodology as closely as possible.

2022-2024 full season data loads from FastF1 without any F1 account login.
2025-2026 lap/timing data is already in data/races.json from fetch_races.py;
this script only needs their weather data (to flag wet races), which DOES
require the F1 account login (env vars F1_USERNAME / F1_PASSWORD) -- see
fetch_races.py for why.

Run:
    python scripts/fetch_history.py              # both parts
    python scripts/fetch_history.py --skip-2025-2026   # just 2022-2024 (no login needed)
"""

import argparse
import json
from pathlib import Path

import fastf1
import pandas as pd
from fastf1.exceptions import RateLimitExceededError

from fetch_races import (
    CACHE_DIR,
    LOCATION_ALIASES,
    compute_pass_counts_and_lap_data,
)

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

fastf1.Cache.enable_cache(str(CACHE_DIR))


class _RateLimitHit(Exception):
    """Raised (by us) whenever FastF1's rate limit is hit.

    FastF1 doesn't always let RateLimitExceededError itself propagate --
    depending on which internal call trips it, it can come back wrapped in a
    different exception type that only carries the same message string. So
    we detect this by message content, not by isinstance, and funnel every
    case through this single exception the rest of the script can rely on.
    """


def _raise_if_rate_limited(e):
    if isinstance(e, RateLimitExceededError) or "calls/h" in str(e):
        raise _RateLimitHit(str(e)) from e


# Published figures, dry races only (de Groote, 2021).
HISTORICAL_OVERTAKES = {
    2011: 59.1,
    2012: 53.6,
    2013: 52.0,
    2014: 43.6,
    2015: 30.2,
    2016: 52.2,
    2017: 24.4,
    2018: 32.2,
}


def log(msg):
    print(msg, flush=True)


def is_wet_session(session):
    """True/False if any weather sample during the race recorded rainfall,
    or None if weather data couldn't be loaded at all (e.g. the F1 account
    sign-in failed for just that request) -- distinct from "not wet"."""
    try:
        wd = session.weather_data
    except Exception as e:
        _raise_if_rate_limited(e)
        return None
    if wd is None or wd.empty or "Rainfall" not in wd.columns:
        return False
    return bool(wd["Rainfall"].astype(bool).any())


def season_average_strict_dry(year, through_event_name_substr=None):
    """Average strict pass count per race for a season, dry races only."""
    schedule = fastf1.get_event_schedule(year)
    races = schedule[schedule["RoundNumber"] > 0].copy().sort_values("RoundNumber")
    races["Location"] = races["Location"].replace(LOCATION_ALIASES)

    if through_event_name_substr:
        mask = races["EventName"].str.contains(through_event_name_substr, case=False, na=False)
        if mask.any():
            cutoff = races.loc[mask, "RoundNumber"].iloc[0]
            races = races[races["RoundNumber"] <= cutoff]

    strict_counts = []
    wet_skipped = []
    unknown_weather = []
    failed = []

    for _, row in races.iterrows():
        rnd, name = row["RoundNumber"], row["EventName"]
        log(f"  -> {year} round {rnd}: {name} ...")
        try:
            session = fastf1.get_session(year, int(rnd), "R")
            session.load(laps=True, telemetry=False, weather=True, messages=False)
        except Exception as e:
            _raise_if_rate_limited(e)
            log(f"     SKIPPED (failed to load): {e}")
            failed.append(f"{year} {name}")
            continue

        try:
            wet = is_wet_session(session)
            if wet is True:
                log("     SKIPPED (wet race)")
                wet_skipped.append(f"{year} {name}")
                continue
            if wet is None:
                log("     WARNING: weather unknown (assuming dry)")
                unknown_weather.append(f"{year} {name}")
            pass_data = compute_pass_counts_and_lap_data(session)
            if pass_data is None:
                failed.append(f"{year} {name}")
                continue
            strict_counts.append(pass_data["strictPassCount"])
            log(f"     OK: strict={pass_data['strictPassCount']}")
        except Exception as e:
            _raise_if_rate_limited(e)
            log(f"     SKIPPED (failed to process): {e}")
            failed.append(f"{year} {name}")

    avg = sum(strict_counts) / len(strict_counts) if strict_counts else None
    return avg, len(strict_counts), wet_skipped, failed, unknown_weather


def season_average_strict_dry_from_existing(year, races_json):
    """For 2025/2026: reuse races.json's strictPassCount, only fetch weather."""
    races = [r for r in races_json["races"] if r["season"] == year]
    strict_counts = []
    wet_skipped = []
    unknown_weather = []
    failed = []

    for r in races:
        log(f"  -> {year} round {r['round']}: {r['eventName']} (weather only) ...")
        try:
            session = fastf1.get_session(year, r["round"], "R")
            session.load(laps=False, telemetry=False, weather=True, messages=False)
        except Exception as e:
            _raise_if_rate_limited(e)
            log(f"     SKIPPED (weather fetch failed): {e}")
            failed.append(f"{year} {r['eventName']}")
            continue

        wet = is_wet_session(session)
        if wet is True:
            log("     SKIPPED (wet race)")
            wet_skipped.append(f"{year} {r['eventName']}")
            continue
        if wet is None:
            log("     WARNING: weather unknown (assuming dry)")
            unknown_weather.append(f"{year} {r['eventName']}")
        strict_counts.append(r["strictPassCount"])
        log(f"     OK: strict={r['strictPassCount']}")

    avg = sum(strict_counts) / len(strict_counts) if strict_counts else None
    return avg, len(strict_counts), wet_skipped, failed, unknown_weather


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-2025-2026", action="store_true",
                         help="skip the weather-only pass for 2025/2026 (needs F1 login)")
    args = parser.parse_args()

    out_path = DATA_DIR / "history.json"
    prior = {}
    prior_notes = []
    if out_path.exists():
        with open(out_path, encoding="utf-8") as f:
            prior_doc = json.load(f)
        prior = {
            int(y): v for y, v in prior_doc.get("overtakesPerRace", {}).items()
            if y.isdigit() and int(y) >= 2019
        }
        prior_notes = prior_doc.get("notes", [])

    computed = dict(prior)
    notes = []
    rate_limited_at = None

    for year in (2019, 2020, 2021, 2022, 2023, 2024):
        log(f"\n=== Season {year} (full fetch, no login needed) ===")
        try:
            avg, n, wet, failed, unknown = season_average_strict_dry(year)
        except _RateLimitHit:
            log(f"     ABORTING: hit FastF1's rate limit partway through {year}. "
                f"Stopping here rather than hammering the API further -- rerun "
                f"later once the limit window clears; already-fetched seasons "
                f"and races stay cached.")
            rate_limited_at = year
            break
        computed[year] = avg
        log(f"{year}: {n} races averaged, {len(wet)} wet skipped, {len(unknown)} unknown-weather, {len(failed)} failed")
        if wet:
            notes.append(f"{year}: skipped wet races - {', '.join(wet)}")
        if unknown:
            notes.append(f"{year}: weather unknown, assumed dry - {', '.join(unknown)}")
        if failed:
            notes.append(f"{year}: failed to load - {', '.join(failed)}")

    if rate_limited_at is None and not args.skip_2025_2026:
        races_path = DATA_DIR / "races.json"
        with open(races_path, encoding="utf-8") as f:
            races_json = json.load(f)

        for year in (2025, 2026):
            log(f"\n=== Season {year} (weather-only, needs F1 login) ===")
            try:
                avg, n, wet, failed, unknown = season_average_strict_dry_from_existing(year, races_json)
            except _RateLimitHit:
                log(f"     ABORTING: hit FastF1's rate limit partway through {year}. "
                    f"Stopping here -- rerun later once the limit window clears.")
                rate_limited_at = year
                break
            computed[year] = avg
            log(f"{year}: {n} races averaged, {len(wet)} wet skipped, {len(unknown)} unknown-weather, {len(failed)} failed")
            if wet:
                notes.append(f"{year}: skipped wet races - {', '.join(wet)}")
            if unknown:
                notes.append(f"{year}: weather unknown, assumed dry - {', '.join(unknown)}")
            if failed:
                notes.append(f"{year}: failed to load weather - {', '.join(failed)}")
    elif rate_limited_at is None:
        log("\nSkipping 2025/2026 weather pass (--skip-2025-2026).")

    if rate_limited_at is not None:
        notes.append(
            f"Rate-limited partway through {rate_limited_at}; stopped early and "
            f"kept prior values for {rate_limited_at} onward. Rerun this script "
            f"once FastF1's hourly API limit window clears to continue."
        )

    output = {
        "source": {
            "2011-2018": "de Groote (2021), dry races only, published figures",
            "2019-2026": "this project's strict-pass pipeline (FastF1), dry races only",
        },
        "overtakesPerRace": {
            **{str(y): v for y, v in HISTORICAL_OVERTAKES.items()},
            **{str(y): v for y, v in computed.items()},
        },
        "notes": notes,
    }

    with open(out_path, "w") as f:
        json.dump(output, f, indent=2)
    log(f"\nWrote {out_path}")
    log(json.dumps(output["overtakesPerRace"], indent=2))
    if notes:
        log("\nNotes:")
        for n in notes:
            log(f"  - {n}")
    if rate_limited_at is not None:
        log(f"\nSTOPPED EARLY at {rate_limited_at} due to FastF1 rate limiting. "
            f"Rerun this script later to pick up where it left off.")


if __name__ == "__main__":
    main()
