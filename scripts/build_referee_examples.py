"""
Curate 10 real position-change examples for the referee mini-game, 2 from
each category (clean strict pass, lap-1 shuffle, pit-related, safety car,
retirement-involved), picked from data/races.json's passEvents so nothing
in the game is invented.
"""

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

random.seed(7)

with open(DATA_DIR / "races.json", encoding="utf-8") as f:
    data = json.load(f)

buckets = {"strict": [], "lap1": [], "pit": [], "safety_car": [], "retired": []}

for race in data["races"]:
    maxlap = race["raceLaps"]
    for e in race["passEvents"]:
        if e["positionsGained"] != 1:
            continue
        key = "strict" if e["strict"] else e["reason"]
        if key not in buckets:
            continue
        if key == "lap1":
            if e["lap"] != 1 or maxlap < 4:
                continue
            window = [1, min(4, maxlap)]
        else:
            if e["lap"] < 4 or e["lap"] > maxlap - 3:
                continue
            window = [e["lap"] - 3, e["lap"] + 3]
        buckets[key].append(
            {
                "season": race["season"],
                "round": race["round"],
                "eventName": race["eventName"],
                "lap": e["lap"],
                "driver": e["driver"],
                "rival": e["rival"],
                "positionAfter": e["positionAfter"],
                "strict": e["strict"],
                "reason": e["reason"],
                "windowStart": window[0],
                "windowEnd": window[1],
            }
        )

examples = []
picks_per_bucket = {"strict": 2, "lap1": 2, "pit": 2, "safety_car": 2, "retired": 2}
for key, n in picks_per_bucket.items():
    pool = buckets[key]
    if not pool:
        print(f"WARNING: no candidates for {key}")
        continue
    random.shuffle(pool)
    seen_pairs = set()
    chosen = []
    for cand in pool:
        pair = frozenset([cand["driver"], cand["rival"]])
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)
        chosen.append(cand)
        if len(chosen) == n:
            break
    examples.extend(chosen)

random.shuffle(examples)

out_path = DATA_DIR / "referee_examples.json"
with open(out_path, "w") as f:
    json.dump(examples, f, indent=2)

print(f"Wrote {out_path} ({len(examples)} examples)")
for e in examples:
    print(f"  {e['season']} {e['eventName']} lap {e['lap']}: {e['driver']} vs {e['rival']} -> "
          f"{'STRICT' if e['strict'] else e['reason']}")
