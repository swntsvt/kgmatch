"""R2 of plan.md: cost-quality curve of the router's two settings, with no new LLM call.

For each target precision of the auto-accept region {0.90, 0.95, 0.97, 0.99, 0.995, none} and
each reject quantile {0, 0.005, 0.01, 0.02, 0.05, 0.10}, the pipeline's own validation tuning
(pipeline.prepare with --target-precision / --reject-quantile changed, everything else frozen)
routes the sources. Close calls take R1's answer for that source (asked with the frozen solved
examples; a real run with other settings could pick other solved examples, so this is a replay)
and 1:1 conflicts use the greedy filter, as R1's variants do. "none" (no auto-accept) is a target
precision above 1. The fusion weight does not depend on these settings, so the shortlists stay the
frozen ones (checked).

Reported per setting: share of sources (all, and test) sent to the LLM, and the same metrics as
score_r1.py. Marked: the frozen setting (0.99, 0.01), the no-LLM pipeline (the frozen run's
phase1_2) and R1's "everything"; and the settings no other setting beats on both F1 and LLM share.

usage: r2_curve.py RUN [RUN ...]   -> results/review_runs/r2/<RUN>.json and a printed table
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score_r1 as s1  # noqa: E402

pipeline, step3, step5, r1 = s1.pipeline, s1.step3, s1.step5, s1.r1
TARGET_PRECISION = (0.90, 0.95, 0.97, 0.99, 0.995, None)
REJECT_QUANTILE = (0.0, 0.005, 0.01, 0.02, 0.05, 0.10)
FROZEN = (0.99, 0.01)
OUT = HERE / "r2"


def values(rows, sources, ref, null, gold_test, anatomy) -> dict:
    if anatomy:
        arr = step5.counts(rows, sources, ref)
    else:
        arr = step3.counts(rows, sources, ref, null, gold_test)
    return {k: float(step3.score(a, k)) for k, a in arr.items()}


def curve(run: str) -> dict:
    info, frozen_out, rows, m = r1.frozen(run)
    a = info["args"]
    i = a.index("--out")
    base = a[:i] + a[i + 2:]
    for flag in ("--target-precision", "--reject-quantile"):
        assert flag not in base, f"the frozen run set {flag}; this script assumes the defaults"
    answers = {x["source"]: x["choice"] for x in map(json.loads, (r1.OUT / run / "answers.jsonl").open())}
    assert json.loads((r1.OUT / run / "run_info.json").read_text())["complete"]
    sources = sorted(rows)
    probe = pipeline.parse_args(base + ["--out", str(OUT / run / "prepare")])
    anatomy = not probe.validation_reference
    if anatomy:
        ref, null, gold_test = s1.load_reference(probe.reference), None, None
    else:
        null = step3.pairs(probe.validation_reference)
        ref = {}
        for s, t in step3.pairs(probe.reference):
            ref.setdefault(s, set()).add(t)
        gold_test = {s: set(r["gold"].split("|")) for s, r in rows.items() if r["gold"] and r["split"] == "test"}
    frozen_shortlist = None
    points = []
    for tp in TARGET_PRECISION:
        for rq in REJECT_QUANTILE:
            args = pipeline.parse_args(base + ["--out", str(OUT / run / "prepare"),
                                               "--target-precision", str(1.01 if tp is None else tp),
                                               "--reject-quantile", str(rq)])
            st = pipeline.prepare(args)
            sl = {s: [c.target for c in cs] for s, cs in st["shortlist"].items()}
            frozen_shortlist = frozen_shortlist or sl
            assert sl == frozen_shortlist, "the shortlists changed with the router settings"
            routes = st["routes"]
            if (tp, rq) == FROZEN:
                assert all(routes[s] == rows[s]["route"] for s in sources), "the frozen setting must reproduce the routes"
            missing = [s for s in sources if routes[s] == "llm" and s not in answers]
            assert not missing, f"{len(missing)} close calls have no R1 answer"
            finish = pipeline.one_to_one if st["th"].one_to_one else dict
            pred = s1.assemble(st, routes, answers, finish)
            prow = {s: {**rows[s], "predicted": pred[s][0] if s in pred else ""} for s in sources}
            n_llm = sum(r == "llm" for r in routes.values())
            n_llm_test = sum(routes[s] == "llm" for s in st["test"])
            points.append({"target_precision": tp, "reject_quantile": rq, "frozen": (tp, rq) == FROZEN,
                           "accept": st["th"].accept, "margin": st["th"].margin, "reject": st["th"].reject,
                           "routes": {r: sum(v == r for v in routes.values()) for r in pipeline.ROUTES},
                           "llm_share": n_llm / len(sources), "llm_share_test": n_llm_test / len(st["test"]),
                           **values(prow, sources, ref, null, gold_test, anatomy)})
    metric = "oaei_all" if anatomy else "bench_all"
    for p in points:
        p["front"] = not any(q["test_f1"] >= p["test_f1"] and q["llm_share"] <= p["llm_share"]
                             and (q["test_f1"] > p["test_f1"] or q["llm_share"] < p["llm_share"]) for q in points)
    s1_scores = json.loads((r1.OUT / run / "scores.json").read_text()) if (r1.OUT / run / "scores.json").exists() else None
    marks = {"no_llm_test_f1": m["test"]["matching"]["phase1_2"]["f1"],
             "no_llm_benchmark_f1": m["benchmark"]["phase1_2"]["all_predictions"]["f1"],
             "everything": None if s1_scores is None else {k: s1_scores["metrics"][k]["everything"]["value"]
                                                           for k in s1_scores["metrics"]}}
    return {"run": run, "benchmark_metric": metric, "points": points, "marks": marks,
            "note": "close calls take R1's answers (frozen solved examples); greedy 1:1"}


def main(argv):
    OUT.mkdir(parents=True, exist_ok=True)
    for run in argv[1:] or ["anatomy", "ncit-doid-2024"]:
        res = curve(run)
        (OUT / f"{run}.json").write_text(json.dumps(res, indent=1) + "\n")
        metric = res["benchmark_metric"]
        print(f"\n{run}: target precision x reject quantile -> LLM share, test F1, {metric}  (* frozen, + front)")
        for p in res["points"]:
            tp = "none" if p["target_precision"] is None else p["target_precision"]
            print(f"  {tp!s:>5} {p['reject_quantile']:<6} {p['llm_share']:.3f}  {p['test_f1']:.3f}  {p[metric]:.3f}"
                  f" {'*' if p['frozen'] else ' '}{'+' if p['front'] else ' '}  routes {p['routes']}")
        print(f"  marks: {res['marks']}")


if __name__ == "__main__":
    main(sys.argv)
