"""Score R5 of plan.md: how much the split seed moves the results, against the bootstrap interval.

Reads results/review_runs/r5/<MODE>/<TASK>/seed<k>/metrics.json (r5_seeds.py's runs; seed 13 is the
frozen seed). Per task and seed: test-split F1 and benchmark F1 (Anatomy: OAEI whole reference;
Bio-ML: all predictions, training mappings ignored) of the no-LLM pipeline (phase1_2), or of the
full pipeline for MODE llm (phase1_2_3), and the tuned weight, accept and reject thresholds, the
1:1 filter choice and the threshold the no-LLM pipeline applies to close calls (phase2_only).
Summary per task: mean, sample standard deviation and range over the seeds, next to the width of
the 95% bootstrap interval of the seed-13 run (per-source counts resampled 1,000 times with
seed 0, as results/ontology_paper/step3 and step5 do). Seed 13 must equal the frozen run's numbers;
where a mode has no seed-13 rerun (R5(b) ran seeds 1 and 2 only), seed 13 is the frozen run itself.

On Anatomy the seed draws a new validation/test split, so the test-split F1 is measured on a
different test set per seed while the benchmark F1 is not. On Bio-ML the matched validation
sources are the training mappings, but the seed changes which sources without one join
validation, so the tuned thresholds still move.

usage: score_r5.py   -> results/review_runs/r5/scores.json and a printed table
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score_r1 as s1  # noqa: E402

pipeline, step3, step5, r1 = s1.pipeline, s1.step3, s1.step5, s1.r1
OUT = HERE / "r5"
PHASE = {"no-llm": "phase1_2", "llm": "phase1_2_3"}


def seed_values(m: dict, phase: str) -> dict:
    th = m["thresholds"]
    return {"test_f1": m["test"]["matching"][phase]["f1"],
            "benchmark_f1": m["benchmark"][phase]["all_predictions"]["f1"],
            "weight": th["weight"], "accept": th["accept"], "reject": th["reject"],
            "one_to_one": bool(th["one_to_one"]), "phase2_only": th["phase2_only"]}


def interval(task: str, seed_dir: Path, values: dict) -> dict:
    """95% bootstrap intervals of the seed-13 run's test and benchmark F1."""
    info, _, _, _ = r1.frozen(task)
    a = info["args"]
    i = a.index("--out")
    args = pipeline.parse_args(a[:i] + a[i + 2:] + ["--out", str(seed_dir)])
    rows = step3.read(seed_dir)
    sources = sorted(rows)
    if not args.validation_reference:
        arr, bench = step5.counts(rows, sources, s1.load_reference(args.reference)), "oaei_all"
    else:
        ref = {}
        for s, t in step3.pairs(args.reference):
            ref.setdefault(s, set()).add(t)
        gold_test = {s: set(r["gold"].split("|")) for s, r in rows.items() if r["gold"] and r["split"] == "test"}
        arr = step3.counts(rows, sources, ref, step3.pairs(args.validation_reference), gold_test)
        bench = "bench_all"
    idx = np.random.default_rng(step3.SEED).integers(0, len(sources), (step3.N_BOOT, len(sources)))
    out = {}
    for name, metric in (("test_f1", "test_f1"), ("benchmark_f1", bench)):
        value = float(step3.score(arr[metric], metric))
        assert abs(value - values[name]) < 1e-9, (task, name, value, values[name])
        lo, hi = s1.ci(step3.score(arr[metric], metric, idx))
        out[name] = {"ci": [lo, hi], "width": hi - lo}
    return out


def seed_dirs(mode: str, task: str) -> dict:
    """Run directory per seed; the frozen run stands in for seed 13 when it was not rerun."""
    dirs = {int(d.name[4:]): d for d in (OUT / mode / task).glob("seed*") if (d / "metrics.json").exists()}
    if 13 not in dirs:
        dirs[13] = r1.frozen(task)[1]
    return dict(sorted(dirs.items()))


def summarise(mode: str, task: str) -> dict:
    phase = PHASE[mode]
    dirs = seed_dirs(mode, task)
    per_seed = {s: seed_values(json.loads((d / "metrics.json").read_text()), phase) for s, d in dirs.items()}
    _, _, _, fm = r1.frozen(task)
    frozen = seed_values(fm, phase)
    for k in ("test_f1", "benchmark_f1"):
        assert abs(per_seed[13][k] - frozen[k]) < 1e-12, f"{mode} {task}: seed 13 differs from the frozen run ({k})"
    res = {"mode": mode, "task": task, "phase": phase, "seeds": per_seed,
           "seed13_dir": str(dirs[13].relative_to(HERE.parents[1])),
           "seed13_interval": interval(task, dirs[13], per_seed[13])}
    for k in ("test_f1", "benchmark_f1"):
        v = np.array([x[k] for x in per_seed.values()])
        res[k] = {"n": len(v), "mean": float(v.mean()), "sd": float(v.std(ddof=1)) if len(v) > 1 else 0.0,
                  "min": float(v.min()), "max": float(v.max()), "range": float(v.max() - v.min()),
                  "ci_width": res["seed13_interval"][k]["width"]}
    return res


def main(argv):
    out = {}
    for mode in PHASE:
        for d in sorted((OUT / mode).glob("*")) if (OUT / mode).exists() else []:
            if d.is_dir() and any(d.glob("seed*/metrics.json")):
                out[f"{mode}/{d.name}"] = summarise(mode, d.name)
    (OUT / "scores.json").write_text(json.dumps(out, indent=1) + "\n")
    print("task                      metric        seeds  mean   sd     range  (min-max)       95% CI width (seed 13)")
    for key, r in out.items():
        for k in ("test_f1", "benchmark_f1"):
            x = r[k]
            print(f"{key:25} {k:13} {x['n']:5}  {x['mean']:.3f}  {x['sd']:.4f} {x['range']:.4f} "
                  f"({x['min']:.3f}-{x['max']:.3f})  {x['ci_width']:.4f}")
        th = {s: (v["weight"], round(v["accept"], 4), round(v["reject"], 4), int(v["one_to_one"]), round(v["phase2_only"], 4))
              for s, v in r["seeds"].items()}
        print(f"{'':25} weight, accept, reject, 1:1, no-LLM cut by seed: {th}")


if __name__ == "__main__":
    main(sys.argv)
