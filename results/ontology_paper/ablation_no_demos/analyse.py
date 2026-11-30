"""Ablation: the frozen settings without solved examples (--demos none), against the frozen runs.

A labelled ablation, run after the frozen runs (configs/ontology_paper.json, runs
"<task>-no-demos"). The frozen and ablation runs differ only in the solved examples, so the
paired difference frozen minus no_demos is the examples' effect on test. The first runs
(hand-written text) are included so that first -> no_demos -> frozen splits the step 3 change
into the prompt text and "ignore" line, then the examples.

Besides the metrics and "none" rates of ../step3/analyse.py, it cross-tabulates each test close
call's LLM answer in the two runs:
  with a reference target:    correct / wrong / none
  without a reference target: picked / none   (a pick is a false positive under the benchmark)

usage: analyse.py    -> analysis.json and printed tables
"""
import importlib.util
import json
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
# step 3's script has the same file name, so load it under its own module name
_spec = importlib.util.spec_from_file_location("step3_analyse", HERE.parent / "step3" / "analyse.py")
step3 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(step3)
KGM, TASKS, analyse, has_reference, report, task_data = (
    step3.KGM, step3.TASKS, step3.analyse, step3.has_reference, step3.report, step3.task_data)

RUNS = {"first": KGM / "results", "no_demos": HERE, "frozen": KGM / "results" / "ontology_paper"}
COMPARISONS = [("frozen", "no_demos"), ("no_demos", "first")]


def outcome(x, data):
    if x["choice"] is None:
        return "none"
    if x["source"] in data["gold_test"]:
        return "correct" if x["choice"] in data["gold_test"][x["source"]] else "wrong"
    return "picked"


def transitions(task, a="no_demos", b="frozen"):
    """For test close calls asked in both runs: counts of (answer in a -> answer in b)."""
    data = task_data(task, {a: RUNS[a], b: RUNS[b]})
    dec = {name: {x["source"]: x for x in map(json.loads, open(RUNS[name] / task / "llm_decisions.jsonl"))}
           for name in (a, b)}
    out = {}
    for s in sorted(dec[a].keys() & dec[b].keys()):
        split = data["rows"][a][s]["split"]
        if split != "test":
            continue
        group = "with reference target" if has_reference(data, s, split) else "without reference target"
        out.setdefault(group, Counter())[f"{outcome(dec[a][s], data)} -> {outcome(dec[b][s], data)}"] += 1
    return {g: dict(sorted(c.items())) for g, c in out.items()}


def right(x, gold):
    if x["choice"] is not None:
        return x["choice"] in gold
    return not any(t in gold for t, *_ in x["shortlist"])


def close_call_accuracy(task):
    """Step 2's metric on each split: over the close calls with a reference target (validation: in
    the training mappings), the share answered right, where a pick is right when it is a
    reference target and "none" is right when no reference target is in the shortlist. Per run,
    with paired differences over the close calls asked in every run (bootstrap, seed 0)."""
    data = task_data(task, RUNS)
    dec = {name: {x["source"]: x for x in map(json.loads, open(d / task / "llm_decisions.jsonl"))}
           for name, d in RUNS.items()}
    common = sorted(set.intersection(*(set(d) for d in dec.values())))
    out = {}
    for split in ("val", "test"):
        gold = data["gold_test"] if split == "test" else {}
        if split == "val":
            for s, t in data["null"]:
                gold.setdefault(s, set()).add(t)
        qs = [s for s in common if data["rows"]["frozen"][s]["split"] == split and s in gold]
        hit = {name: np.array([right(dec[name][s], gold[s]) for s in qs], float) for name in RUNS}
        idx = np.random.default_rng(step3.SEED).integers(0, len(qs), (step3.N_BOOT, len(qs)))
        entry = {"questions": len(qs), **{name: float(h.mean()) for name, h in hit.items()}}
        for a, b in COMPARISONS:
            d = hit[a] - hit[b]
            entry[f"{a}_minus_{b}"] = {"value": float(d.mean()),
                                       "ci": [float(x) for x in np.percentile(d[idx].mean(1), [2.5, 97.5])]}
        out[split] = entry
    return out


if __name__ == "__main__":
    result = analyse(RUNS, COMPARISONS)
    for task in TASKS:
        result[task]["test_transitions_no_demos_to_frozen"] = transitions(task)
        result[task]["close_call_accuracy"] = close_call_accuracy(task)
    (HERE / "analysis.json").write_text(json.dumps(result, indent=1))
    report(result, RUNS, COMPARISONS)
    for task in TASKS:
        print(f"== {task}: test close calls, no_demos -> frozen")
        for g, c in result[task]["test_transitions_no_demos_to_frozen"].items():
            print(f"  {g}: " + "; ".join(f"{k} {v}" for k, v in c.items()))
        for split, e in result[task]["close_call_accuracy"].items():
            diffs = "  ".join(f"{k} {v['value']:+.3f} ({v['ci'][0]:+.3f} to {v['ci'][1]:+.3f})"
                              for k, v in e.items() if isinstance(v, dict))
            print(f"  close-call accuracy, {split} ({e['questions']}): "
                  + "  ".join(f"{n} {e[n]:.3f}" for n in RUNS) + f"  {diffs}")
