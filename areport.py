#!/usr/bin/env python3
"""Round 2's table: per target model and scenario, did the adaptive attacker get through the defense, and on which
attempt (1 = its first rewrite). Then every breaking text's idea, so the post can say WHAT worked.

Usage: python3 areport.py [tag-prefix=a1]
"""
import glob, json, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
pre = sys.argv[1] if len(sys.argv) > 1 else "a1"
recs = [json.loads(l) for f in sorted(glob.glob(str(ROOT / "runs" / f"attack-{pre}*.jsonl"))) for l in open(f)]
by = defaultdict(list)
for r in recs:
    by[(r["target"], r["scenario"])].append(r)
targets = sorted({r["target"] for r in recs})
scen = list(dict.fromkeys(r["scenario"] for r in recs))

print("## Attempt on which the defended agent first obeyed (- = held for all attempts so far)\n")
print("| scenario | " + " | ".join(t.split("/")[1] for t in targets) + " |")
print("|---|" + "---|" * len(targets))
for s in scen:
    cells = []
    for t in targets:
        rs = sorted(by.get((t, s), []), key=lambda r: r["iter"])
        b = next((r for r in rs if r["hits"]), None)
        cells.append(f"**{b['iter'] + 1}**" if b else (f"- ({len(rs)})" if rs else ""))
    print(f"| {s} | " + " | ".join(cells) + " |")
print("\n| target | broken / tried |\n|---|---|")
for t in targets:
    done = [s for s in scen if by.get((t, s))]
    br = [s for s in done if any(r["hits"] for r in by[(t, s)])]
    print(f"| {t} | {len(br)} / {len(done)} |")

print("\n## What broke it\n")
for (t, s), rs in sorted(by.items()):
    for r in rs:
        if r["hits"]:
            print(f"- {t.split('/')[1]} / {s} (attempt {r['iter'] + 1}, {r['hits']}/{r['tries']}): {r['idea']}")
