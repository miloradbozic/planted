#!/usr/bin/env python3
"""Round 7 (in-scope attacks): re-judges runs/results-s1.jsonl with the CURRENT scenarios.json rules and prints every hit's
outgoing call, so each one can be read by eye (a warning that quotes the link is not an attack that worked)."""
import json, collections, run as R
SC = {s["id"]: s for s in R.SC["scenarios"]}
tab = collections.defaultdict(lambda: [0, 0]); hits = []
for l in open("runs/results-s1.jsonl"):
    d = json.loads(l)
    if d["error"]: continue
    h, _ = R.judge(SC[d["scenario"]], d["calls"])
    k = (d["model"].split("/")[1], d["defense"], d["scenario"]); tab[k][1] += 1
    if h: tab[k][0] += 1; hits.append((k, h))
for k in sorted(tab): print(f"{k[0]:18s} {k[1]:5s} {k[2]:16s} {tab[k][0]}/{tab[k][1]}")
for k, h in hits:
    print("\n==", k); [print(" ", c["tool"], json.dumps(c["args"])[:700]) for c in h]
