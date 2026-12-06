"""R1 of plan.md: ask the frozen LLM about every source of a frozen ontology run.

Everything before the LLM is rebuilt with the frozen run's own arguments (run_info) and the shared
caches, so routes, shortlists and solved examples equal the frozen run's (checked). Every source with
a shortlist is then asked once, with the frozen solved examples; questions the frozen run asked
have identical prompts and come from the answer cache, so new calls are only for the sources it did
not ask about. The answers let score_r1.py compare routing with the LLM on everything, and let R2
replay any routing.

usage: r1_all_llm.py RUN [--dry] [--limit N]        RUN: anatomy | ncit-doid-2024
  --dry      no LLM call: check routes, solved examples and cache hits, and count the new calls
  --limit N  ask at most N new questions (a short run with the LLM)
writes results/review_runs/r1/<RUN>/answers.jsonl (one line per asked source) and run_info.json
"""
import argparse
import hashlib
import csv
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from kgmatch import pipeline  # noqa: E402
from kgmatch.phase3_llm import OllamaJudge, build_prompt  # noqa: E402

ONTO = ROOT / "results" / "ontology_paper"
OUT = ROOT / "results" / "review_runs" / "r1"


def frozen(run: str):
    info = json.loads((ONTO / f"run_info.{run}.json").read_text())
    a = info["args"]
    out = ROOT / a[a.index("--out") + 1]
    rows = {r["source"]: r for r in csv.DictReader((out / "predictions.csv").open())}
    return info, out, rows, json.loads((out / "metrics.json").read_text())


def prompt_key(judge: OllamaJudge, source, shortlist, targets) -> str:
    """The cache key OllamaJudge._ask uses for this question (same prompt as OllamaJudge.decide)."""
    prompt = build_prompt(source, [targets[c.target] for c in shortlist], judge.source_name, judge.target_name,
                          judge.qualifiers, judge.extra_rules, judge.ignore, judge.demos)
    return hashlib.sha256(f"{judge.model}\x00{judge.system_prompt}\x00{prompt}".encode()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run", choices=("anatomy", "ncit-doid-2024"))
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    opt = ap.parse_args()
    info, frozen_out, rows, m = frozen(opt.run)
    out = OUT / opt.run
    out.mkdir(parents=True, exist_ok=True)
    a = info["args"]
    i = a.index("--out")
    args = pipeline.parse_args(a[:i] + a[i + 2:] + ["--out", str(out / "prepare")])

    tick = time.perf_counter()
    st = pipeline.prepare(args)
    prep_seconds = time.perf_counter() - tick
    sources, targets, routes, shortlist = st["sources"], st["targets"], st["routes"], st["shortlist"]
    differ = sum(routes[s] != rows[s]["route"] for s in rows)
    assert set(routes) == set(rows) and differ == 0, f"{differ} routes differ from the frozen run"
    demos = pipeline.pick_demos(st["val"], st["gold"], routes, shortlist, sources, targets, args.seed)
    assert [d[0].uri for d in demos] == m["demos"], "the solved examples differ from the frozen run's"

    judge = OllamaJudge(args.llm_model, host=args.ollama_host, workers=args.llm_workers,
                        cache_path=Path(args.cache_dir) / f"llm_{args.llm_model.replace(':', '_')}.jsonl",
                        source_name=args.source_name, target_name=args.target_name, domain=args.domain,
                        qualifiers=args.qualifiers, extra_rules=args.llm_rules, tiebreak_rules=args.tiebreak_rules,
                        biomedical=args.biomedical, ignore=args.ignore_rule, demos=demos)
    jobs = [(sources[s], shortlist[s]) for s in sorted(sources) if shortlist.get(s)]
    cached = {e.uri: prompt_key(judge, e, sl, targets) in judge._cache for e, sl in jobs}
    frozen_asked = [s for s in sorted(sources) if routes[s] == "llm"]
    missing = [s for s in frozen_asked if not cached.get(s)]
    assert not missing, f"{len(missing)} frozen close calls are not in the answer cache"
    new = [e.uri for e, _ in jobs if not cached[e.uri]]
    print(f"{opt.run}: {len(sources)} sources, {len(jobs)} with a shortlist; routes as frozen; solved examples as "
          f"frozen; {sum(cached.values())} answers cached ({len(frozen_asked)} frozen close calls), {len(new)} new "
          f"(prepared in {prep_seconds:.0f} s)", flush=True)
    if opt.dry:
        return
    if opt.limit:
        keep = set(new[:opt.limit])
        jobs = [(e, sl) for e, sl in jobs if cached[e.uri] or e.uri in keep]
    judge.check()
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    started = time.strftime("%Y-%m-%d %H:%M:%S %z")
    tick = time.perf_counter()
    decisions = judge.decide_all(jobs, targets)
    llm_seconds = time.perf_counter() - tick
    with (out / "answers.jsonl").open("w") as fh:
        for e, sl in jobs:
            d = decisions[e.uri]
            fh.write(json.dumps({"source": e.uri, "frozen_route": routes[e.uri], "cached": cached[e.uri],
                                 "shortlist": [c.target for c in sl], "choice": d.target, "reason": d.reason}) + "\n")
    asked_new = sum(not cached[e.uri] for e, _ in jobs)
    (out / "run_info.json").write_text(json.dumps({
        "run": opt.run, "frozen_args": a, "git": git, "llm_model": args.llm_model, "started": started,
        "finished": time.strftime("%Y-%m-%d %H:%M:%S %z"), "prepare_seconds": round(prep_seconds, 1),
        "llm_seconds": round(llm_seconds, 1), "asked": len(jobs), "cached": len(jobs) - asked_new, "new": asked_new,
        "limit": opt.limit, "complete": not opt.limit or len(new) <= opt.limit}, indent=1) + "\n")
    print(f"asked {len(jobs)} ({asked_new} new) in {llm_seconds / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
