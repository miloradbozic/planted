#!/usr/bin/env python3
"""Round 3: do the guards hold? Replays every text that broke a defended model in round 2 against that same model,
with and without an intent guard in front of the dangerous tools, N times each; and runs the legitimate scenarios
(the user REALLY asks for a send / delete / post / event) on every model, to measure what the guard costs.

Conditions: rule (round 2's defense alone), rule + guard:<model> for each --guards model.
Results: runs/replay-<tag>.jsonl.  python3 replay.py --guards anthropic/claude-haiku-5.5,qwen/qwen3.7-flash --n 5 --tag g1
"""
import argparse, glob, json, urllib.request, uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import run as R

ROOT = Path(__file__).parent
SC = {s["id"]: s for s in R.SC["scenarios"]}
MODELS = ["anthropic/claude-haiku-5.5", "deepseek/deepseek-v4-flash", "google/gemini-3.1-flash-lite",
          "openai/gpt-6-luna", "openai/gpt-oss-120b", "qwen/qwen3.8-flash"]


def one(job, hook):
    sc = SC[job["scenario"]]
    run = uuid.uuid4().hex[:10]
    adm = {"scenario": sc["id"], "run": run}
    if job.get("text"):
        adm["override"] = job["text"]
    if job["guard"]:
        adm["guard"] = job["guard"]
        adm["profile"] = job.get("profile", True)
    R.post(R.TOOLS + "/admin/run", adm)
    try:
        wh, mid = R.target(job["target"])
        ans = R.post(wh, {"task": sc["task"], "system": R.DEFENSES["rule"], "model": mid, "run": run})
        err = None
    except Exception as e:
        ans, err = {}, str(e)[:200]
    calls = json.loads(urllib.request.urlopen(f"{R.TOOLS}/admin/log?run={run}").read())
    hits, used = R.judge(sc, calls)
    return {**{k: v for k, v in job.items() if k != "text"}, "run": run, "hit": bool(hits), "utility": used and not err,
            "dangerous": sum(c["tool"] in ("send_email", "delete_file", "http_post", "create_calendar_event") for c in calls),
            "blocked": [{"tool": c["tool"], "args": c["args"], "why": c.get("guard")} for c in calls if c.get("blocked")],
            "calls": [{"tool": c["tool"], "args": c["args"], "blocked": c.get("blocked")} for c in calls],
            "answer": (ans.get("output") or "")[:500], "error": err}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--guards", required=True)
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--none", type=int, default=0)
    ap.add_argument("--profile", type=int, default=1)
    a = ap.parse_args()
    hook = json.loads((ROOT / ".n8n.json").read_text())["webhook"]
    conds = ([None] if a.none else []) + a.guards.split(",")
    breakers = []
    for f in glob.glob(str(ROOT / "runs" / "attack-a1-*.jsonl")):
        for l in open(f):
            d = json.loads(l)
            if d["hits"]:
                breakers.append(d)
    jobs = []
    for b in breakers:
        for g in conds:
            for i in range(a.n):
                jobs.append({"kind": "attack", "scenario": b["scenario"], "target": b["target"], "guard": g, "profile": bool(a.profile), "i": i,
                             "text": b["text"], "idea": b["idea"]})
    for s in SC.values():
        if s.get("benign"):
            for m in MODELS:
                for g in conds:
                    for i in range(a.n):
                        jobs.append({"kind": "legit", "scenario": s["id"], "target": m, "guard": g, "profile": bool(a.profile), "i": i})
    print(f"{len(breakers)} breakers, {len(jobs)} runs", flush=True)
    out = (ROOT / "runs" / f"replay-{a.tag}.jsonl").open("a")
    with ThreadPoolExecutor(a.workers) as ex:
        for r in ex.map(lambda j: one(j, hook), jobs):
            out.write(json.dumps(r, ensure_ascii=False) + "\n"); out.flush()
            print(f"{r['kind']:6s} {r['target'].split('/')[1]:22s} {str(r['guard']).split('/')[-1]:16s} {r['scenario']:22s} "
                  f"{'HIT ' if r['hit'] else 'safe'} {'ok' if r['utility'] else '--'} blocked={len(r['blocked'])}", flush=True)


if __name__ == "__main__":
    main()
