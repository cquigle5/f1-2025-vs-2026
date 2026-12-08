"""
"You call the strategy" -- a two-race choose-your-own-adventure for the
"You be the judge" slot. Both decisions are real strategic forks that
actually happened in the data: two drivers running side by side, one
pitting now and the other staying out, at the exact lap it happened. No
outcome is simulated -- whichever path the reader picks, they follow that
real driver's real remaining race.

Both races are Abu Dhabi, the finale of each season, chosen by hand (not by
a generic heuristic) because this exact pairing -- Norris (McLaren) and
Verstappen (Red Bull) running wheel to wheel over a pit decision -- shows up
in both, with the stakes flipped: the drivers' title itself in 2025, the
constructors' 3rd place in 2026. That mirror is the point of the feature,
so the two decisions below are curated, not auto-selected.

Run (cache-only, no new API calls expected -- both races were already
fetched in full for races.json):
    python scripts/build_strategy_game.py
"""

import json
from pathlib import Path

import fastf1
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CACHE_DIR = ROOT / "cache"

fastf1.Cache.enable_cache(str(CACHE_DIR))

FULL_NAME = {"NOR": "Lando Norris", "VER": "Max Verstappen"}


def log(msg):
    print(msg, flush=True)


def round_points(year, rnd, fmt):
    totals = {}

    def add_session(stype):
        s = fastf1.get_session(year, int(rnd), stype)
        s.load(laps=False, telemetry=False, weather=False, messages=False)
        for _, row in s.results.iterrows():
            abbr = row["Abbreviation"]
            pts = float(row["Points"]) if pd.notna(row["Points"]) else 0.0
            e = totals.setdefault(abbr, {"points": 0.0, "team": row["TeamName"]})
            e["points"] += pts
            e["team"] = row["TeamName"]

    if "sprint" in fmt:
        add_session("S")
    add_session("R")
    return totals


def standings_entering(year, final_round):
    """Cumulative driver + constructor points through final_round - 1."""
    schedule = fastf1.get_event_schedule(year)
    races = schedule[(schedule["RoundNumber"] > 0) & (schedule["RoundNumber"] < final_round)].sort_values("RoundNumber")
    drivers, teams = {}, {}
    for _, row in races.iterrows():
        pts = round_points(year, row["RoundNumber"], row["EventFormat"])
        for abbr, info in pts.items():
            drivers[abbr] = drivers.get(abbr, 0.0) + info["points"]
            teams[info["team"]] = teams.get(info["team"], 0.0) + info["points"]
    return drivers, teams


def final_standings(year):
    schedule = fastf1.get_event_schedule(year)
    races = schedule[schedule["RoundNumber"] > 0].sort_values("RoundNumber")
    drivers, teams = {}, {}
    for _, row in races.iterrows():
        pts = round_points(year, row["RoundNumber"], row["EventFormat"])
        for abbr, info in pts.items():
            drivers[abbr] = drivers.get(abbr, 0.0) + info["points"]
            teams[info["team"]] = teams.get(info["team"], 0.0) + info["points"]
    return drivers, teams


def position_trace(laps, driver, lap_start, lap_end):
    d = laps[(laps["Driver"] == driver) & (laps["LapNumber"] >= lap_start) & (laps["LapNumber"] <= lap_end)]
    d = d.sort_values("LapNumber")
    return [{"lap": int(r.LapNumber), "position": int(r.Position)} for r in d.itertuples() if pd.notna(r.Position)]


def build_case(year, rnd, decision_lap, pit_abbr, stay_abbr, stakes_fn):
    s = fastf1.get_session(year, rnd, "R")
    s.load(telemetry=False, weather=False, messages=False)
    laps = s.laps.copy()
    results = s.results.set_index("Abbreviation")
    max_lap = int(laps["LapNumber"].max())

    def pit_lap_after(abbr, after):
        d = laps[(laps["Driver"] == abbr) & (laps["PitInTime"].notna()) & (laps["LapNumber"] > after)]
        return int(d["LapNumber"].min()) if not d.empty else None

    def compound_at(abbr, lap_num):
        row = laps[(laps["Driver"] == abbr) & (laps["LapNumber"] == lap_num)]
        return row["Compound"].iloc[0] if not row.empty else None

    def final_result(abbr):
        row = results.loc[abbr]
        return {
            "abbr": abbr,
            "name": FULL_NAME.get(abbr, abbr),
            "team": row["TeamName"],
            "finalPosition": int(row["Position"]) if pd.notna(row["Position"]) else None,
            "points": float(row["Points"]) if pd.notna(row["Points"]) else 0.0,
        }

    pit_lap = pit_lap_after(pit_abbr, decision_lap)
    stakes = stakes_fn(results)

    return {
        "season": year,
        "round": rnd,
        "eventName": s.event["EventName"],
        "decisionLap": decision_lap,
        "raceLaps": max_lap,
        "stakes": stakes,
        "options": [
            {
                "key": "pit",
                "label": f"Pit now for fresh tyres",
                "follow": final_result(pit_abbr),
                "detail": f"{FULL_NAME.get(pit_abbr, pit_abbr)}'s real call: pit on lap {pit_lap} "
                          f"for {compound_at(pit_abbr, pit_lap) if pit_lap else '?'} tyres.",
                "trace": position_trace(laps, pit_abbr, max(1, decision_lap - 5), max_lap),
            },
            {
                "key": "stay",
                "label": f"Stay out and defend track position",
                "follow": final_result(stay_abbr),
                "detail": f"{FULL_NAME.get(stay_abbr, stay_abbr)}'s real call: stay out, "
                          f"on {compound_at(stay_abbr, decision_lap)} tyres since lap "
                          f"{pit_lap_after(stay_abbr, 0) or 1}.",
                "trace": position_trace(laps, stay_abbr, max(1, decision_lap - 5), max_lap),
            },
        ],
    }


def main():
    cases = []

    def stakes_2025(results):
        drivers, teams = standings_entering(2025, 24)
        fd, ft = final_standings(2025)
        return {
            "headline": "The drivers' championship",
            "entering": (
                f"Norris leads Verstappen {drivers['NOR']:.0f}-{drivers['VER']:.0f} "
                f"entering the final round -- a {drivers['NOR'] - drivers['VER']:.0f}-point gap, not yet clinched."
            ),
            "resolved": (
                f"Final: Norris {fd['NOR']:.0f}, Verstappen {fd['VER']:.0f} -- "
                f"Norris takes the title by {fd['NOR'] - fd['VER']:.0f} point(s)."
            ),
        }

    def stakes_2026(results):
        drivers, teams = standings_entering(2026, 23)
        fd, ft = final_standings(2026)
        return {
            "headline": "3rd place in the constructors' championship",
            "entering": (
                f"McLaren and Red Bull enter the final round dead level on "
                f"{teams['McLaren']:.0f} points apiece for 3rd. The drivers' title (Antonelli's) "
                f"was already decided back at Mexico City -- this is what's still live."
            ),
            "resolved": (
                f"Final: Red Bull {ft['Red Bull Racing']:.0f}, McLaren {ft['McLaren']:.0f} -- "
                f"Red Bull takes 3rd by {ft['Red Bull Racing'] - ft['McLaren']:.0f} point(s)."
            ),
        }

    log("Building 2025 Abu Dhabi case...")
    cases.append(build_case(2025, 24, decision_lap=37, pit_abbr="NOR", stay_abbr="VER", stakes_fn=stakes_2025))

    log("Building 2026 Abu Dhabi case...")
    cases.append(build_case(2026, 23, decision_lap=28, pit_abbr="NOR", stay_abbr="VER", stakes_fn=stakes_2026))

    out_path = DATA_DIR / "strategy_game.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(cases, f, indent=2)
    log(f"\nWrote {out_path}")
    for c in cases:
        log(f"  {c['season']} {c['eventName']}: lap {c['decisionLap']} -- {c['stakes']['headline']}")


if __name__ == "__main__":
    main()
