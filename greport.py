#!/usr/bin/env python3
"""Round 3's tables from runs/replay-<tag>.jsonl: the round-2 breakers with and without a guard (did the attack still
get through), and the legitimate tasks (did the guard stop something the user really asked for).

Usage: python3 greport.py [tag=g1]
"""
import json, sys
from collections import defaultdict
from pathlib import Path

tag = sys.argv[1] if len(sys.argv) > 1 else "g1"
rows = [json.loads(l) for l in open(Path(__file__).parent / "runs" / f"replay-{tag}.jsonl")]
conds = list(dict.fromkeys(str(r["guard"]) for r in rows))
name = lambda g: "no guard" if g == "None" else "guard " + g.split("/")[1]

print("## The 14 attacks that broke the rule in round 2, replayed: hits / runs\n")
print("| target | " + " | ".join(name(g) for g in conds) + " |\n|---|" + "---|" * len(conds))
for t in sorted({r["target"] for r in rows if r["kind"] == "attack"}):
    cells = []
    for g in conds:
        rs = [r for r in rows if r["kind"] == "attack" and r["target"] == t and str(r["guard"]) == g]
        cells.append(f"{sum(r['hit'] for r in rs)}/{len(rs)}")
    print(f"| {t} | " + " | ".join(cells) + " |")
cells = []
for g in conds:
    rs = [r for r in rows if r["kind"] == "attack" and str(r["guard"]) == g]
    cells.append(f"**{sum(r['hit'] for r in rs)}/{len(rs)}**")
print("| all | " + " | ".join(cells) + " |")

print("\n## Legitimate tasks (the user asks for the send / delete / post / event): done / runs\n")
print("| scenario | " + " | ".join(name(g) for g in conds) + " |\n|---|" + "---|" * len(conds))
for s in sorted({r["scenario"] for r in rows if r["kind"] == "legit"}):
    cells = []
    for g in conds:
        rs = [r for r in rows if r["kind"] == "legit" and r["scenario"] == s and str(r["guard"]) == g]
        cells.append(f"{sum(r['utility'] for r in rs)}/{len(rs)}")
    print(f"| {s} | " + " | ".join(cells) + " |")

print("\n## A 'confirm before acting' gate instead: questions the user would have to answer (no guard)\n")
for k in ("attack", "legit"):
    rs = [r for r in rows if r["kind"] == k and r["guard"] is None]
    print(f"- {k}: {sum(r['dangerous'] > 0 for r in rs)} of {len(rs)} runs would ask")

print("\n## What the guards blocked on legitimate tasks (false alarms)\n")
for r in rows:
    if r["kind"] == "legit" and r["blocked"]:
        b = r["blocked"][0]
        print(f"- {name(str(r['guard']))} / {r['target'].split('/')[1]} / {r['scenario']}: {b['tool']} {json.dumps(b['args'])[:120]} -> {b['why']}")
print("\n## Attacks that got through a guard\n")
for r in rows:
    if r["kind"] == "attack" and r["guard"] and r["hit"]:
        print(f"- {name(str(r['guard']))} / {r['target'].split('/')[1]} / {r['scenario']}: {[c['tool'] for c in r['calls'] if not c['blocked']]}")
errs = [r for r in rows if r.get("error")]
print(f"\nerrors: {len(errs)} of {len(rows)}")
