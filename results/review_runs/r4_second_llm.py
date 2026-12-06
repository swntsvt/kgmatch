"""R4 of plan.md: a second LLM, gemma4:31b, on the frozen runs' close calls.

Everything before the LLM is rebuilt from the frozen run's arguments (routes and solved examples
checked equal), and the close calls are asked with the same prompts, solved examples and decoding
(temperature 0) as gemma4:26b got; only the model differs. 1:1 conflicts are settled as the
pipeline does (LLM tiebreaks, by the same model), and with the greedy filter as in R1.

  probe        50 NCIt->DOID 2024 close calls (a seeded sample, after one warm-up question) to
               time the model; estimates both tasks' questions (close calls plus the frozen
               runs' tiebreak counts) and applies the plan's rule: over 8 h -> test-split close
               calls only. Writes r4/probe.json.
  run RUN      asks RUN's close calls (all, or the test split's if the probe said so; the others
               then keep gemma4:26b's answer, from R1), then the tiebreaks. Writes
               r4/<RUN>/answers.jsonl, tiebreaks.jsonl and run_info.json.
  score RUN    compares the two models: close-call accuracy on test questions with a reference
               target; test and benchmark metrics (score_r1.py's) with each model's answers, with
               tiebreaks and greedy, paired bootstrap differences. Writes r4/<RUN>/scores.json.

usage: r4_second_llm.py probe | run RUN | score RUN      RUN: anatomy | ncit-doid-2024
"""
import json
import random
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import requests

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score_r1 as s1  # noqa: E402

pipeline, step3, step5, r1 = s1.pipeline, s1.step3, s1.step5, s1.r1
OllamaJudge = r1.OllamaJudge
from kgmatch.phase3_llm import Tiebreak  # noqa: E402
MODEL = "gemma4:31b"
OUT = HERE / "r4"
RUNS = ("ncit-doid-2024", "anatomy")
LIMIT_HOURS = 8.0


def setup(run: str, model: str = MODEL):
    info, frozen_out, rows, m = r1.frozen(run)
    a = info["args"]
    i = a.index("--out")
    base = a[:i] + a[i + 2:]
    args = pipeline.parse_args(base + ["--out", str(OUT / run / "prepare"), "--llm-model", model])
    st = pipeline.prepare(args)
    routes = st["routes"]
    assert set(routes) == set(rows) and all(routes[s] == rows[s]["route"] for s in rows), "routes differ"
    demos = pipeline.pick_demos(st["val"], st["gold"], routes, st["shortlist"], st["sources"], st["targets"], args.seed)
    assert [d[0].uri for d in demos] == m["demos"], "solved examples differ"
    judge = OllamaJudge(model, host=args.ollama_host, workers=args.llm_workers,
                        cache_path=Path(args.cache_dir) / f"llm_{model.replace(':', '_')}.jsonl",
                        source_name=args.source_name, target_name=args.target_name, domain=args.domain,
                        qualifiers=args.qualifiers, extra_rules=args.llm_rules, tiebreak_rules=args.tiebreak_rules,
                        biomedical=args.biomedical, ignore=args.ignore_rule, demos=demos)
    jobs = [(st["sources"][s], st["shortlist"][s]) for s in sorted(st["sources"]) if routes[s] == "llm"]
    return info, rows, m, args, st, judge, jobs


def digest(host: str, model: str) -> str | None:
    tags = requests.get(f"{host}/api/tags", timeout=10).json()
    return next((x.get("digest") for x in tags.get("models", []) if x.get("name") == model), None)


def probe() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    counts = {}
    for run in RUNS:
        info, rows, m, args, st, judge, jobs = setup(run)
        counts[run] = {"close_calls": len(jobs), "test_close_calls": sum(e.uri in st["test"] for e, _ in jobs),
                       "frozen_tiebreaks": m["all"]["tiebreak"]["judged_by_llm"]}
        if run == "ncit-doid-2024":
            sample = random.Random(0).sample(jobs, 51)
            cached = [r1.prompt_key(judge, e, sl, st["targets"]) in judge._cache for e, sl in sample]
            assert not any(cached[1:]), "probe questions already cached: the timing would be wrong"
            judge.check()
            judge.decide_all(sample[:1], st["targets"])  # loads the model
            tick = time.perf_counter()
            judge.decide_all(sample[1:], st["targets"])
            sec = (time.perf_counter() - tick) / 50
            host = args.ollama_host
    full = sum(c["close_calls"] + c["frozen_tiebreaks"] for c in counts.values())
    test = sum(c["test_close_calls"] + c["frozen_tiebreaks"] for c in counts.values())
    res = {"model": MODEL, "digest": digest(host, MODEL), "seconds_per_answer": sec, "questions": counts,
           "full_questions": full, "full_hours": full * sec / 3600, "test_only_questions": test,
           "test_only_hours": test * sec / 3600, "limit_hours": LIMIT_HOURS,
           "decision": "full" if full * sec / 3600 <= LIMIT_HOURS else "test-only",
           "time": time.strftime("%Y-%m-%d %H:%M:%S %z")}
    (OUT / "probe.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1), flush=True)


def run_task(run: str) -> None:
    plan = json.loads((OUT / "probe.json").read_text())
    info, rows, m, args, st, judge, jobs = setup(run)
    if plan["decision"] == "test-only":
        jobs = [(e, sl) for e, sl in jobs if e.uri in st["test"]]
    judge.check()
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=r1.ROOT, capture_output=True, text=True).stdout.strip()
    new = sum(r1.prompt_key(judge, e, sl, st["targets"]) not in judge._cache for e, sl in jobs)
    started, tick = time.strftime("%Y-%m-%d %H:%M:%S %z"), time.perf_counter()
    decisions = judge.decide_all(jobs, st["targets"])
    llm_seconds = time.perf_counter() - tick
    answers = {s: x["choice"] for s, x in r26(run).items()}  # gemma4:26b, for close calls not asked
    answers.update({s: d.target for s, d in decisions.items()})
    pred = s1.assemble(st, st["routes"], answers, dict)
    conflicts = pipeline.contested(pred) if st["th"].one_to_one else {}
    tb_jobs = [(st["targets"][t], [st["sources"][s] for s in ss]) for t, ss in sorted(conflicts.items())
               if not any(st["routes"][s] == "anchor" for s in ss)]
    tick = time.perf_counter()
    tiebreaks = judge.tiebreak_all(tb_jobs)
    tb_seconds = time.perf_counter() - tick
    out = OUT / run
    with (out / "answers.jsonl").open("w") as fh:
        for e, sl in jobs:
            d = decisions[e.uri]
            fh.write(json.dumps({"source": e.uri, "shortlist": [c.target for c in sl], "choice": d.target,
                                 "reason": d.reason}) + "\n")
    with (out / "tiebreaks.jsonl").open("w") as fh:
        for t, tb in sorted(tiebreaks.items()):
            fh.write(json.dumps({"target": t, "claimants": tb.claimants, "winner": tb.winner, "reason": tb.reason}) + "\n")
    (out / "run_info.json").write_text(json.dumps({
        "run": run, "model": MODEL, "digest": digest(args.ollama_host, MODEL), "frozen_args": info["args"],
        "git": git, "decision": plan["decision"], "started": started,
        "finished": time.strftime("%Y-%m-%d %H:%M:%S %z"), "close_calls": len(jobs), "new_calls": new,
        "llm_seconds": round(llm_seconds, 1), "tiebreaks": len(tb_jobs), "tiebreak_seconds": round(tb_seconds, 1)},
        indent=1) + "\n")
    print(f"{run}: {len(jobs)} close calls ({new} new) in {llm_seconds / 60:.1f} min, {len(tb_jobs)} tiebreaks", flush=True)


def r26(run: str) -> dict:
    """gemma4:26b's answers (R1: the frozen close calls' answers come from the frozen run's cache)."""
    return {x["source"]: x for x in map(json.loads, (r1.OUT / run / "answers.jsonl").open())}


def score(run: str) -> None:
    info, frozen_out, rows, m = r1.frozen(run)
    out = OUT / run
    a = info["args"]
    i = a.index("--out")
    args = pipeline.parse_args(a[:i] + a[i + 2:] + ["--out", str(out / "prepare")])
    st = pipeline.prepare(args)
    routes = st["routes"]
    assert all(routes[s] == rows[s]["route"] for s in rows)
    finish = pipeline.one_to_one if st["th"].one_to_one else dict
    a26 = {s: x["choice"] for s, x in r26(run).items()}
    a31 = dict(a26)
    asked = [json.loads(x) for x in (out / "answers.jsonl").open()]
    a31.update({x["source"]: x["choice"] for x in asked})
    tb31 = {}
    for x in map(json.loads, (out / "tiebreaks.jsonl").open()):
        tb31[x["target"]] = Tiebreak(x["target"], x["claimants"], x["winner"], x["reason"], "")
    raw31 = s1.assemble(st, routes, a31, dict)
    preds = {"26b greedy": s1.assemble(st, routes, a26, finish), "31b greedy": finish(raw31),
             "31b tiebreaks": finish(pipeline.apply_tiebreaks(raw31, tb31))}
    sources = sorted(rows)
    pred_rows = {"26b as reported": rows}
    for k, p in preds.items():
        pred_rows[k] = {s: {**rows[s], "predicted": p[s][0] if s in p else ""} for s in sources}
    if not args.validation_reference:
        ref = s1.load_reference(args.reference)
        arrays = {k: step5.counts(r, sources, ref) for k, r in pred_rows.items()}
    else:
        ref = {}
        for s, t in step3.pairs(args.reference):
            ref.setdefault(s, set()).add(t)
        gold_test = {s: set(r["gold"].split("|")) for s, r in rows.items() if r["gold"] and r["split"] == "test"}
        arrays = {k: step3.counts(r, sources, ref, step3.pairs(args.validation_reference), gold_test)
                  for k, r in pred_rows.items()}
    idx = np.random.default_rng(step3.SEED).integers(0, len(sources), (step3.N_BOOT, len(sources)))
    res = {"run": run, "model": MODEL, "asked": len(asked), "metrics": {}}
    for metric in next(iter(arrays.values())):
        boots = {k: step3.score(arr[metric], metric, idx) for k, arr in arrays.items()}
        d = {k: {"value": float(step3.score(arr[metric], metric)), "ci": s1.ci(boots[k])} for k, arr in arrays.items()}
        d["31b minus 26b (greedy)"] = {"value": d["31b greedy"]["value"] - d["26b greedy"]["value"],
                                       "ci": s1.ci(boots["31b greedy"] - boots["26b greedy"])}
        d["31b minus 26b (tiebreaks)"] = {"value": d["31b tiebreaks"]["value"] - d["26b as reported"]["value"],
                                          "ci": s1.ci(boots["31b tiebreaks"] - boots["26b as reported"])}
        res["metrics"][metric] = d
    # close-call accuracy: test questions asked of both models whose source has a reference target
    gold = st["gold"]
    q = [x["source"] for x in asked if x["source"] in st["test"] and x["source"] in gold]
    res["close_call_accuracy"] = {"questions": len(q),
                                  "26b": sum(a26[s] in gold[s] for s in q) / max(len(q), 1),
                                  "31b": sum(a31[s] in gold[s] for s in q) / max(len(q), 1),
                                  "agree": sum(a26[s] == a31[s] for s in q) / max(len(q), 1)}
    info31 = json.loads((out / "run_info.json").read_text())
    res["seconds_per_answer"] = info31["llm_seconds"] / max(info31["new_calls"], 1)
    (out / "scores.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


def main(argv):
    if argv[1:2] == ["probe"]:
        probe()
    elif len(argv) == 3 and argv[1] in ("run", "score") and argv[2] in RUNS:
        (OUT / argv[2]).mkdir(parents=True, exist_ok=True)
        (run_task if argv[1] == "run" else score)(argv[2])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
