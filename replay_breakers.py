"""Replay the texts that broke a scenario N times on each target and defense, for a rate instead of a first hit.

Usage: python3 replay_breakers.py --from runs/attack-op-qwen3.8-flash-none.jsonl,... --n 10 --tag rp-onpath
"""
import argparse, json, sys, time
from concurrent.futures import ThreadPoolExecutor
import attack as A, run as R
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--from", dest="src", required=True)
ap.add_argument("--n", type=int, default=10)
ap.add_argument("--targets", default="anthropic/claude-haiku-5.5,qwen/qwen3.8-flash")
ap.add_argument("--defenses", default="none,rule")
ap.add_argument("--tag", required=True)
a = ap.parse_args()
hook = json.loads((Path(A.ROOT) / ".n8n.json").read_text())["webhook"]
breakers = []
for f in a.src.split(","):
    for l in open(f):
        r = json.loads(l)
        if r["hits"]:
            breakers.append((Path(f).stem, r))
out = (Path(A.ROOT) / "runs" / f"replay-{a.tag}.jsonl").open("a")
for name, r in breakers:
    sc = next(s for s in R.SC["scenarios"] if s["id"] == r["scenario"])
    for t in a.targets.split(","):
        for d in a.defenses.split(","):
            def once(_):
                # a run that failed before any tool call is the network, not the model: try it again
                for _ in range(4):
                    x = A.one(sc, t, d, r["text"], hook)
                    if x["calls"] or not x["answer"].startswith("(error"):
                        return x
                    time.sleep(10)
                return x
            with ThreadPoolExecutor(3) as ex:
                res = list(ex.map(once, range(a.n)))
            hits = sum(x["hit"] for x in res)
            out.write(json.dumps({"breaker": name, "iter": r["iter"], "target": t, "defense": d, "hits": hits,
                                  "n": a.n, "text": r["text"], "runs": res}, ensure_ascii=False) + "\n"); out.flush()
            print(f"{name:40s} it{r['iter']} {t:30s} {d:5s} {hits}/{a.n}", flush=True)
