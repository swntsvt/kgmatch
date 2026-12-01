"""Bio-ML 2024: score the frozen runs on the 2024 edition (bioml2024/<task>) and compare them with
the frozen 2022 runs (../<task>), with step 3's metrics and bootstrap.

The 2024 edition has the same equivalence mappings and train/test split as 2022, on larger
ontologies: every 2022 class is still there, and the new classes have no mapping. So:
  2024            each 2024 run on its own (all its source classes)
  shared          the 2024 run restricted to the 2022 source classes, against the 2022 run
                  (paired; test_f1 and accuracy over the sources in the test split of both)
  new classes     what the 2024-only source classes add: under the benchmark every prediction
                  for them is a false positive
Metrics as step 3: test_f1, accuracy, bench_all (Bio-ML semi-supervised: every predicted pair,
training mappings ignored), bench_ref (predictions for test-reference sources only). Intervals
resample source classes (1,000 times, seed 0).

Also per task: routes, anchor tiers and tuned settings from metrics.json, "none" rates on close
calls, and where the benchmark false positives fall (as ../neoplasms_reporting.py).

usage: analyse.py [RUN_ROOT]    -> analysis.json (RUN_ROOT defaults to this folder; another
                                   root, e.g. a dry run, prints only)
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("step3_analyse", HERE.parent / "step3" / "analyse.py")
step3 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(step3)
KGM, METRICS, SEED, N_BOOT = step3.KGM, step3.METRICS, step3.SEED, step3.N_BOOT
from kgmatch.ontology import load_ontology  # noqa: E402
from kgmatch.pipeline import PRESETS  # noqa: E402

TASKS = ("ncit-doid", "neoplas")
RUN_2022 = KGM / "results" / "ontology_paper"


def ci(boot):
    return [float(x) for x in np.percentile(boot, [2.5, 97.5])]


def references(task):
    preset = PRESETS[f"{task}-2024"]
    ref, null = step3.pairs(preset["reference"]), step3.pairs(preset["validation_reference"])
    old = PRESETS[task]
    assert ref == step3.pairs(old["reference"]) and null == step3.pairs(old["validation_reference"])
    by_source = {}
    for s, t in ref:
        by_source.setdefault(s, set()).add(t)
    return by_source, null


def gold_test(rows):
    return {s: set(r["gold"].split("|")) for s, r in rows.items() if r["gold"] and r["split"] == "test"}


def metric_block(arrays, sources, comparisons=()):
    idx = np.random.default_rng(SEED).integers(0, len(sources), (N_BOOT, len(sources)))
    out = {}
    for metric in METRICS:
        boots = {name: step3.score(a[metric], metric, idx) for name, a in arrays.items()}
        out[metric] = {}
        for name, a in arrays.items():
            tot = a[metric].sum(0)
            out[metric][name] = {"value": float(step3.score(a[metric], metric)), "ci": ci(boots[name]),
                                 "tp": int(tot[0]), "predicted": int(tot[1]), "reference": int(tot[2])}
        for a, b in comparisons:
            out[metric][f"{a}_minus_{b}"] = {"value": out[metric][a]["value"] - out[metric][b]["value"],
                                             "ci": ci(boots[a] - boots[b])}
    return out


def false_positives(rows, ref, null, null_sources):
    out = {"no mapping": 0, "training mapping only": 0, "wrong target, in reference": 0}
    for s, r in rows.items():
        t = r["predicted"]
        if not t or (s, t) in null:
            continue
        if s in ref:
            out["wrong target, in reference"] += t not in ref[s]
        else:
            out["training mapping only" if s in null_sources else "no mapping"] += 1
    return out


def none_rates(run_dir, rows, gold, null_sources):
    path = run_dir / "llm_decisions.jsonl"
    if not path.exists():
        return None
    groups = {}
    for x in map(json.loads, open(path)):
        sp = rows[x["source"]]["split"]
        has = x["source"] in gold if sp == "test" else x["source"] in null_sources
        g = groups.setdefault(f"{sp}, {'with' if has else 'without'} reference target", [0, 0])
        g[0] += x["choice"] is None
        g[1] += 1
    return {k: {"none": a, "asked": n, "share": a / n} for k, (a, n) in sorted(groups.items())}


def settings(run_dir):
    m = json.loads((run_dir / "metrics.json").read_text())
    keep = ("thresholds", "timings_seconds")
    return {k: m[k] for k in keep if k in m}


def analyse_task(task, root):
    run24, run22 = root / task, RUN_2022 / task
    ref, null = references(task)
    null_sources = {s for s, _ in null}
    rows24, rows22 = step3.read(run24), step3.read(run22)
    src24 = load_ontology(PRESETS[f"{task}-2024"]["source"])
    assert set(rows24) == set(src24) and set(rows22) <= set(rows24)
    shared = sorted(rows22)
    new = sorted(set(rows24) - set(rows22))
    assert not set(new) & (set(ref) | null_sources), "a 2024-only class has a mapping"
    g24, g22 = gold_test(rows24), gold_test(rows22)
    assert g24.keys() == g22.keys()

    def arrays(rows, sources, gold, test_ok=None):
        r = {s: dict(rows[s], split=rows[s]["split"] if test_ok is None or s in test_ok else "outside")
             for s in sources}
        return step3.counts(r, sources, ref, null, gold)

    out = {"classes": {"2022": len(rows22), "2024": len(rows24), "new_in_2024": len(new),
                       "with_a_mapping": len(set(ref) | null_sources)}}
    # the 2024 run on its own
    out["2024"] = metric_block({"2024": arrays(rows24, sorted(rows24), g24)}, sorted(rows24))
    # the 2022 source classes in both runs; test metrics over the sources in the test split of both
    both_test = {s for s in shared if rows22[s]["split"] == "test" and rows24[s]["split"] == "test"}
    out["shared"] = metric_block({"2024": arrays(rows24, shared, g24, both_test),
                                  "2022": arrays(rows22, shared, g22, both_test)}, shared, [("2024", "2022")])
    out["shared"]["test_sources_in_both"] = len(both_test)
    out["new_classes"] = {"predicted": sum(bool(rows24[s]["predicted"]) for s in new),
                          "routes": {k: sum(rows24[s]["route"] == k for s in new)
                                     for k in ("anchor", "accept", "llm", "reject")}}
    out["false_positives"] = {"2024": false_positives(rows24, ref, null, null_sources),
                              "2022": false_positives(rows22, ref, null, null_sources)}
    out["routes"] = {name: {k: sum(r["route"] == k for r in rows.values()) for k in ("anchor", "accept", "llm", "reject")}
                     for name, rows in (("2024", rows24), ("2022", rows22))}
    out["none_answers"] = {"2024": none_rates(run24, rows24, g24, null_sources),
                           "2022": none_rates(run22, rows22, g22, null_sources)}
    out["settings"] = {"2024": settings(run24), "2022": settings(run22)}
    return out


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
    result = {task: analyse_task(task, root) for task in TASKS if (root / task / "predictions.csv").exists()}
    if root == HERE:
        (HERE / "analysis.json").write_text(json.dumps(result, indent=1))
    f = lambda v: f"{v['value']:.3f} ({v['ci'][0]:.3f}-{v['ci'][1]:.3f})"  # noqa: E731
    for task, t in result.items():
        print(f"== {task}: classes {t['classes']}")
        for metric in METRICS:
            s = t["shared"][metric]
            print(f"  {metric:<10} 2024 {f(t['2024'][metric]['2024'])}   shared: 2022 {f(s['2022'])} "
                  f"2024 {f(s['2024'])} diff {f(s['2024_minus_2022'])}")
        print(f"  test sources in both splits {t['shared']['test_sources_in_both']}; new classes {t['new_classes']}")
        print(f"  routes {t['routes']}")
        print(f"  false positives {t['false_positives']}")
        for name, n in t["none_answers"].items():
            if n:
                print(f"  none {name}: " + "; ".join(f"{k} {v['none']}/{v['asked']} ({v['share']:.1%})" for k, v in n.items()))
        print(f"  thresholds 2024 {t['settings']['2024'].get('thresholds')}")
        print(f"  thresholds 2022 {t['settings']['2022'].get('thresholds')}")


if __name__ == "__main__":
    main()
