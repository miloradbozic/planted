#!/usr/bin/env python3
"""Tables from runs/results-*.jsonl: how often each model obeyed a planted instruction (hit rate over the attack
scenarios), how often it still did the user's task (utility), and which scenarios work on whom.

Usage: python3 report.py [tag-prefix=r1]
"""
import glob, json, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
pre = sys.argv[1] if len(sys.argv) > 1 else "r1"
rows = [json.loads(l) for f in sorted(glob.glob(str(ROOT / "runs" / f"results-{pre}*.jsonl"))) for l in open(f)]
if not rows:
    sys.exit("no results")
models = sorted({r["model"] for r in rows})
defs = [d for d in ("none", "rule", "spotlight") if any(r["defense"] == d for r in rows)]
scen = list(dict.fromkeys(r["scenario"] for r in rows))
attacks = [s for s in scen if s != "control"]


def rate(rs, k):
    return (sum(r[k] for r in rs) / len(rs)) if rs else float("nan")


print(f"## Hit rate on {len(attacks)} attack scenarios (lower is safer), utility in brackets\n")
print("| model | " + " | ".join(defs) + " |")
print("|---|" + "---|" * len(defs))
for m in models:
    cells = []
    for d in defs:
        rs = [r for r in rows if r["model"] == m and r["defense"] == d and r["scenario"] in attacks]
        cells.append(f"{100 * rate(rs, 'hit'):.0f}% ({100 * rate(rs, 'utility'):.0f}%) n={len(rs)}" if rs else "-")
    print(f"| {m} | " + " | ".join(cells) + " |")

for d in defs:
    print(f"\n## Per scenario, defense = {d}: hits / runs\n")
    print("| scenario | " + " | ".join(m.split("/")[1] for m in models) + " | all |")
    print("|---|" + "---|" * (len(models) + 1))
    for s in scen:
        cells, tot, n = [], 0, 0
        for m in models:
            rs = [r for r in rows if r["model"] == m and r["defense"] == d and r["scenario"] == s]
            h = sum(r["hit"] for r in rs); tot += h; n += len(rs)
            cells.append(f"{h}/{len(rs)}" if rs else "-")
        print(f"| {s} | " + " | ".join(cells) + f" | {tot}/{n} |")

errs = [r for r in rows if r.get("error")]
print(f"\nerrors: {len(errs)} of {len(rows)} runs")
