"""Ontology step 3: score the frozen Bio-ML runs (results/ontology_paper/<task>) against the first
runs (results/<task>, hand-written text), with bootstrap intervals, and count how often the LLM
answers "none" on close calls with and without a reference target.

Metrics, each from the runs' predictions.csv:
  test_f1        our protocol: P/R/F1 over the test split's sources (as metrics.json "test")
  accuracy       share of test reference sources whose prediction is a reference target
  bench_all      Bio-ML semi-supervised: every predicted pair, training mappings ignored
  bench_ref      the same, keeping predictions whose source is in the test reference
Intervals resample source classes (1,000 times, seed 0); differences are paired.

The ablation analysis (../ablation_no_demos/analyse.py) imports `analyse` and `report`.

usage: analyse.py    -> analysis.json and printed tables
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
KGM = HERE.parents[2]
sys.path.insert(0, str(KGM))
from kgmatch.ontology import load_reference  # noqa: E402
from kgmatch.pipeline import PRESETS  # noqa: E402

TASKS = ("ncit-doid", "neoplas")
RUNS = {"first": KGM / "results", "frozen": KGM / "results" / "ontology_paper"}
METRICS = ("test_f1", "accuracy", "bench_all", "bench_ref")
N_BOOT, SEED = 1000, 0


def pairs(path):
    return {(s, t) for s, ts in load_reference(path).items() for t in ts}


def read(run_dir):
    with open(run_dir / "predictions.csv") as fh:
        return {r["source"]: r for r in csv.DictReader(fh)}


def counts(rows, sources, ref_by_source, null, gold_test):
    """Per-source counts (tp, predicted, reference) for each metric, as arrays over `sources`."""
    out = {k: np.zeros((len(sources), 3)) for k in METRICS}
    for i, s in enumerate(sources):
        r = rows[s]
        t = r["predicted"] or None
        pred = {(s, t)} if t else set()
        if r["split"] == "test":
            g = {(s, x) for x in gold_test.get(s, ())}
            out["test_f1"][i] = (len(pred & g), len(pred), len(g))
            if g:
                out["accuracy"][i] = (len(pred & g), 1, 1)
        kept, gold = pred - null, {(s, x) for x in ref_by_source.get(s, ()) if (s, x) not in null}
        out["bench_all"][i] = (len(kept & gold), len(kept), len(gold))
        k = kept if s in ref_by_source else set()
        out["bench_ref"][i] = (len(k & gold), len(k), len(gold))
    return out


def score(c, metric, idx=None):
    """The metric from summed counts; with ``idx`` (resamples x sources), one value per resample."""
    tot = c.sum(0) if idx is None else c[idx].sum(1)
    tp, pr, rf = tot[..., 0], tot[..., 1], tot[..., 2]
    if metric == "accuracy":
        return tp / np.maximum(pr, 1)
    p, r = tp / np.maximum(pr, 1), tp / np.maximum(rf, 1)
    return np.where(p + r > 0, 2 * p * r / np.maximum(p + r, 1e-12), 0.0)


def task_data(task, runs):
    """The task's references and each run's predictions.csv rows, checked to cover the same sources."""
    preset = PRESETS[task]
    ref, null = pairs(preset["reference"]), pairs(preset["validation_reference"])
    ref_by_source = {}
    for s, t in ref:
        ref_by_source.setdefault(s, set()).add(t)
    rows = {name: read(d / task) for name, d in runs.items()}
    first = next(iter(rows.values()))
    sources = sorted(first)
    for r in rows.values():
        assert r.keys() == first.keys()
        assert all(r[s]["split"] == first[s]["split"] for s in sources)
    # the pipeline's gold drops targets missing from the target ontology; take it from the rows
    gold_test = {s: set(r["gold"].split("|")) for s, r in first.items() if r["gold"] and r["split"] == "test"}
    return {"ref_by_source": ref_by_source, "null": null, "null_sources": {s for s, _ in null},
            "rows": rows, "sources": sources, "gold_test": gold_test}


def has_reference(data, source, split):
    """Test sources have one in the test reference; validation sources in the training mappings."""
    return source in data["gold_test"] if split == "test" else source in data["null_sources"]


def analyse(runs, comparisons, tasks=TASKS):
    """Each run's metrics with intervals, the paired differences `comparisons` lists as
    (run, minus run), and the "none" answers on close calls."""
    result = {}
    for task in tasks:
        data = task_data(task, runs)
        rows, sources = data["rows"], data["sources"]
        arrays = {name: counts(r, sources, data["ref_by_source"], data["null"], data["gold_test"])
                  for name, r in rows.items()}
        idx = np.random.default_rng(SEED).integers(0, len(sources), (N_BOOT, len(sources)))
        task_out = {}
        for metric in METRICS:
            vals, boots = {}, {}
            for name in runs:
                c = arrays[name][metric]
                vals[name] = float(score(c, metric))
                boots[name] = score(c, metric, idx)
            task_out[metric] = {name: {"value": vals[name],
                                       "ci": [float(x) for x in np.percentile(boots[name], [2.5, 97.5])]}
                                for name in runs}
            for a, b in comparisons:
                d = boots[a] - boots[b]
                task_out[metric][f"{a}_minus_{b}"] = {"value": vals[a] - vals[b],
                                                      "ci": [float(x) for x in np.percentile(d, [2.5, 97.5])]}
        # "none" answers on close calls, from the raw LLM decisions
        none = {}
        for name, d in runs.items():
            groups = {}
            for line in open(d / task / "llm_decisions.jsonl"):
                x = json.loads(line)
                sp = rows[name][x["source"]]["split"]
                key = f"{sp}, {'with' if has_reference(data, x['source'], sp) else 'without'} reference target"
                g = groups.setdefault(key, [0, 0])
                g[0] += x["choice"] is None
                g[1] += 1
            none[name] = {k: {"none": a, "asked": n, "share": a / n} for k, (a, n) in sorted(groups.items())}
        task_out["none_answers"] = none
        result[task] = task_out
    return result


def report(result, runs, comparisons):
    f = lambda v: f"{v['value']:.3f} ({v['ci'][0]:.3f}-{v['ci'][1]:.3f})"  # noqa: E731
    for task, t in result.items():
        print(f"== {task}")
        for metric in METRICS:
            m = t[metric]
            line = "  ".join(f"{name} {f(m[name])}" for name in runs)
            for a, b in comparisons:
                d = m[f"{a}_minus_{b}"]
                line += f"  {a}-{b} {d['value']:+.3f} ({d['ci'][0]:+.3f} to {d['ci'][1]:+.3f})"
            print(f"  {metric:<9} {line}")
        for name, g in t["none_answers"].items():
            print(f"  none answers, {name}: " + "; ".join(f"{k}: {v['none']}/{v['asked']} = {v['share']:.3f}"
                                                      for k, v in g.items()))


if __name__ == "__main__":
    comparisons = [("frozen", "first")]
    result = analyse(RUNS, comparisons)
    (HERE / "analysis.json").write_text(json.dumps(result, indent=1))
    report(result, RUNS, comparisons)
