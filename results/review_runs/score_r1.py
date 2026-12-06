"""Score R1 of plan.md: routing against asking the LLM about every source.

From the frozen run's rebuilt routes and shortlists (checked equal to the frozen run's) and R1's
answers (results/review_runs/r1/<RUN>/answers.jsonl: every source with a shortlist, asked once
with the frozen solved examples), three variants are assembled as pipeline.run does, with the
greedy 1:1 filter and no LLM tiebreaks:

  frozen      the frozen routes: anchors, auto-accepts, the LLM's answer on close calls, rejects.
              Must equal the frozen run's greedy matcher exactly (phase1_2_3_greedy, or
              phase1_2_3 when it made no tiebreaks).
  router-off  anchors kept; every other source takes the LLM's answer (no auto-accept, no reject)
  everything  every source takes the LLM's answer, anchored ones too

Metrics as the paper's step 3 (Bio-ML: test_f1, accuracy, bench_all, bench_ref) and step 5
(Anatomy: test_f1, accuracy, oaei_all, oaei_ref), from per-source counts; intervals resample
source classes (1,000 times, seed 0) and differences against "frozen" are paired. The frozen
run as reported (with its LLM tiebreaks) is scored too. Also: LLM questions per variant, what
the LLM said on each frozen route, and how much of each variant's extra output the reference
can judge.

usage: score_r1.py RUN [RUN ...]     -> results/review_runs/r1/<RUN>/scores.json and a printed table
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


step3 = _load("step3_analyse", ROOT / "results" / "ontology_paper" / "step3" / "analyse.py")
step5 = _load("step5_analyse", ROOT / "results" / "ontology_paper" / "step5" / "analyse.py")
r1 = _load("r1_all_llm", HERE / "r1_all_llm.py")
from kgmatch import pipeline  # noqa: E402
from kgmatch.ontology import load_reference  # noqa: E402

VARIANTS = ("frozen", "router-off", "everything")


def ci(boot):
    return [float(x) for x in np.percentile(boot, [2.5, 97.5])]


def assemble(st, routes, answers, finish):
    """pipeline.run's assembly for the given routes, LLM answers in place of decisions."""
    shortlist, anchors = st["shortlist"], st["anchors"]
    out = {}
    for s, cands in shortlist.items():
        r = routes[s]
        if r == "anchor":
            out[s] = (anchors[s][0], 1.0, "anchor")
        elif r == "accept":
            out[s] = (cands[0].target, cands[0].fused, "accept")
        elif r == "llm" and answers.get(s):
            chosen = next(c for c in cands if c.target == answers[s])
            out[s] = (chosen.target, chosen.fused, "llm")
    return finish(out)


def score_run(run: str) -> dict:
    info, frozen_out, rows, m = r1.frozen(run)
    out = r1.OUT / run
    a = info["args"]
    i = a.index("--out")
    args = pipeline.parse_args(a[:i] + a[i + 2:] + ["--out", str(out / "prepare")])
    st = pipeline.prepare(args)
    routes0 = st["routes"]
    assert all(routes0[s] == rows[s]["route"] for s in rows) and set(routes0) == set(rows)
    answers = {}
    for x in map(json.loads, (out / "answers.jsonl").open()):
        answers[x["source"]] = x["choice"]
        assert x["shortlist"] == [c.target for c in st["shortlist"][x["source"]]], "shortlist changed"
    info1 = json.loads((out / "run_info.json").read_text())
    assert info1["complete"], "R1 did not finish for this run"
    with_sl = {s for s, c in st["shortlist"].items() if c}
    assert set(answers) == with_sl, "R1 should have asked every source with a shortlist"
    finish = pipeline.one_to_one if st["th"].one_to_one else dict

    routes = {
        "frozen": routes0,
        "router-off": {s: r if r == "anchor" else ("llm" if s in with_sl else r) for s, r in routes0.items()},
        "everything": {s: "llm" if s in with_sl else r for s, r in routes0.items()},
    }
    preds = {v: assemble(st, routes[v], answers, finish) for v in VARIANTS}

    # check: "frozen" equals the frozen run's greedy matcher
    key = "phase1_2_3_greedy" if "phase1_2_3_greedy" in m["test"]["matching"] else "phase1_2_3"
    for pop in ("test", "all"):
        pop_set = st["test"] if pop == "test" else set(st["sources"])
        mine = pipeline.ev.precision_recall_f1({s: v[0] for s, v in preds["frozen"].items()}, st["gold"], pop_set)
        ref = m[pop]["matching"][key]
        assert all(abs(mine[k] - ref[k]) < 1e-12 for k in ("precision", "recall", "f1")), (pop, mine, ref)

    # per-source counts and bootstrap, as the paper's analyses
    sources = sorted(rows)
    anatomy = not args.validation_reference
    pred_rows = {"as reported": rows}
    for v in VARIANTS:
        pred_rows[v] = {s: {**rows[s], "predicted": preds[v][s][0] if s in preds[v] else ""} for s in sources}
    if anatomy:
        ref = load_reference(args.reference)
        metrics_names = step5.METRICS
        arrays = {k: step5.counts(r, sources, ref) for k, r in pred_rows.items()}
        ref_sources = set(ref)
    else:
        ref_pairs, null = step3.pairs(args.reference), step3.pairs(args.validation_reference)
        ref = {}
        for s, t in ref_pairs:
            ref.setdefault(s, set()).add(t)
        gold_test = {s: set(r["gold"].split("|")) for s, r in rows.items() if r["gold"] and r["split"] == "test"}
        metrics_names = step3.METRICS
        arrays = {k: step3.counts(r, sources, ref, null, gold_test) for k, r in pred_rows.items()}
        ref_sources = set(ref)
    idx = np.random.default_rng(step3.SEED).integers(0, len(sources), (step3.N_BOOT, len(sources)))
    res = {"run": run, "sources": len(sources), "one_to_one": bool(st["th"].one_to_one), "checked_against": key,
           "metrics": {}}
    for metric in metrics_names:
        boots = {k: step3.score(arr[metric], metric, idx) for k, arr in arrays.items()}
        res["metrics"][metric] = {}
        for k, arr in arrays.items():
            tot = arr[metric].sum(0)
            res["metrics"][metric][k] = {"value": float(step3.score(arr[metric], metric)), "ci": ci(boots[k]),
                                         "tp": int(tot[0]), "predicted": int(tot[1]), "reference": int(tot[2])}
        for v in ("router-off", "everything"):
            res["metrics"][metric][f"{v} minus frozen"] = {
                "value": res["metrics"][metric][v]["value"] - res["metrics"][metric]["frozen"]["value"],
                "ci": ci(boots[v] - boots["frozen"])}

    # LLM questions per variant (tiebreaks: the frozen run's own count)
    sec = info1["llm_seconds"] / max(info1["new"], 1)
    res["questions"] = {v: sum(r == "llm" for r in routes[v].values()) for v in VARIANTS}
    res["seconds_per_new_answer"] = sec
    res["r1_run"] = {k: info1[k] for k in ("asked", "cached", "new", "llm_seconds", "started", "finished")}

    # what the LLM said on each frozen route (against the frozen prediction on that route)
    said = {}
    for r in pipeline.ROUTES:
        group = [s for s in sources if routes0[s] == r and s in answers]
        top = {s: st["shortlist"][s][0].target for s in group}
        anchor_t = {s: st["anchors"][s][0] for s in group if s in st["anchors"]}
        d = {"asked": len(group), "none": sum(answers[s] is None for s in group),
             "top1": sum(answers[s] == top[s] for s in group),
             "other": sum(answers[s] not in (None, top[s]) for s in group)}
        if r == "anchor":
            d["anchor_target"] = sum(answers[s] == anchor_t[s] for s in group)
            d["anchor_not_shortlisted"] = sum(anchor_t[s] not in [c.target for c in st["shortlist"][s]]
                                              for s in group)
        said[r] = d
    res["llm_said_by_frozen_route"] = said

    # extra output: predictions a variant makes for sources the frozen variant leaves unmatched
    res["extra_output"] = {}
    for v in ("router-off", "everything"):
        new = [s for s in preds[v] if s not in preds["frozen"]]
        changed = [s for s in preds[v] if s in preds["frozen"] and preds[v][s][0] != preds["frozen"][s][0]]
        dropped = [s for s in preds["frozen"] if s not in preds[v]]
        judged = [s for s in new if s in ref_sources]
        res["extra_output"][v] = {"new_sources": len(new), "judgeable": len(judged),
                                  "judgeable_right": sum(preds[v][s][0] in ref[s] for s in judged),
                                  "changed": len(changed), "dropped": len(dropped)}
    return res


def main(argv):
    runs = argv[1:] or ["anatomy", "ncit-doid-2024"]
    for run in runs:
        res = score_run(run)
        (r1.OUT / run / "scores.json").write_text(json.dumps(res, indent=1) + "\n")
        print(f"\n{run}: {res['sources']} sources; frozen variant equals the frozen run's {res['checked_against']}")
        print(f"  questions: " + ", ".join(f"{v} {n}" for v, n in res["questions"].items()))
        for metric, d in res["metrics"].items():
            row = "  ".join(f"{k} {x['value']:.3f}" + (f" [{x['ci'][0]:+.3f}, {x['ci'][1]:+.3f}]" if "minus" in k else "")
                            for k, x in d.items())
            print(f"  {metric:10s} {row}")
        print(f"  LLM said, by frozen route: {res['llm_said_by_frozen_route']}")
        print(f"  extra output: {res['extra_output']}")


if __name__ == "__main__":
    main(sys.argv)
