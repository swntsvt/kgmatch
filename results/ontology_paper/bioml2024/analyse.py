"""Bio-ML 2024: score the frozen runs on the 2024 edition (bioml2024/<task>) and compare them with
the frozen 2022 runs (../<task>), with step 3's metrics and bootstrap.

The 2024 edition has the same equivalence mappings and train/test split as 2022. Its ontologies
add context classes marked use_in_alignment=false, which the benchmark's evaluation ignores and
the pipeline leaves out (kgmatch.ontology.load_ontology, ``skipped``). The classes left are
exactly the 2022 classes, so the two editions' runs cover the same source classes with the same
split, and the comparison is paired. What differs: the hierarchy context the added classes give,
and on neoplasms the SNOMED labels, which now carry the semantic tag ("... (disorder)").

Metrics as step 3: test_f1, accuracy, bench_all (Bio-ML semi-supervised: every predicted pair,
training mappings ignored; checked against DeepOnto in ../deeponto_check), bench_ref (predictions
for test-reference sources only). Intervals resample source classes (1,000 times, seed 0); the
difference 2024 minus 2022 is paired. Also per task: routes, anchor tiers and tuned settings,
"none" rates on close calls, and where the benchmark false positives fall.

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
ROUTES = ("anchor", "accept", "llm", "reject")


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


def analyse_task(task, root):
    runs = {"2024": root / task, "2022": RUN_2022 / task}
    ref, null = references(task)
    null_sources = {s for s, _ in null}
    rows = {name: step3.read(d) for name, d in runs.items()}
    skipped = set()
    kept = load_ontology(PRESETS[f"{task}-2024"]["source"], skipped=skipped)
    sources = sorted(rows["2022"])
    assert set(rows["2024"]) == set(kept) == set(sources), "the 2024 run should cover exactly the 2022 classes"
    assert all(rows["2024"][s]["split"] == rows["2022"][s]["split"] for s in sources), "the splits differ"
    gold = gold_test(rows["2022"])
    assert gold_test(rows["2024"]) == gold
    arrays = {name: step3.counts(r, sources, ref, null, gold) for name, r in rows.items()}
    idx = np.random.default_rng(SEED).integers(0, len(sources), (N_BOOT, len(sources)))
    out = {"sources": len(sources), "left_out_as_unused": len(skipped)}
    for metric in METRICS:
        boots = {name: step3.score(a[metric], metric, idx) for name, a in arrays.items()}
        out[metric] = {}
        for name, a in arrays.items():
            tot = a[metric].sum(0)
            out[metric][name] = {"value": float(step3.score(a[metric], metric)), "ci": ci(boots[name]),
                                 "tp": int(tot[0]), "predicted": int(tot[1]), "reference": int(tot[2])}
        out[metric]["2024_minus_2022"] = {"value": out[metric]["2024"]["value"] - out[metric]["2022"]["value"],
                                          "ci": ci(boots["2024"] - boots["2022"])}
    out["routes"] = {name: {k: sum(x["route"] == k for x in r.values()) for k in ROUTES} for name, r in rows.items()}
    out["route_changes"] = {}
    for s in sources:
        a, b = rows["2022"][s]["route"], rows["2024"][s]["route"]
        if a != b:
            out["route_changes"][f"{a} -> {b}"] = out["route_changes"].get(f"{a} -> {b}", 0) + 1
    out["same_prediction"] = sum(rows["2022"][s]["predicted"] == rows["2024"][s]["predicted"] for s in sources)
    out["false_positives"] = {name: false_positives(r, ref, null, null_sources) for name, r in rows.items()}
    out["none_answers"] = {name: none_rates(runs[name], r, gold, null_sources) for name, r in rows.items()}
    out["settings"] = {name: json.loads((d / "metrics.json").read_text()).get("thresholds") for name, d in runs.items()}
    out["unused_classes"] = json.loads((runs["2024"] / "metrics.json").read_text()).get("unused_classes")
    return out


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
    result = {task: analyse_task(task, root) for task in TASKS if (root / task / "predictions.csv").exists()}
    if root == HERE:
        (HERE / "analysis.json").write_text(json.dumps(result, indent=1))
    f = lambda v: f"{v['value']:+.3f} ({v['ci'][0]:+.3f} to {v['ci'][1]:+.3f})"  # noqa: E731
    g = lambda v: f"{v['value']:.3f} ({v['ci'][0]:.3f}-{v['ci'][1]:.3f})"  # noqa: E731
    for task, t in result.items():
        print(f"== {task}: {t['sources']} source classes; left out as unused {t['left_out_as_unused']} "
              f"(metrics.json: {t['unused_classes']})")
        for metric in METRICS:
            m = t[metric]
            print(f"  {metric:<10} 2022 {g(m['2022'])}  2024 {g(m['2024'])}  diff {f(m['2024_minus_2022'])}")
        print(f"  routes {t['routes']}")
        print(f"  route changes {t['route_changes']}; same prediction {t['same_prediction']} of {t['sources']}")
        print(f"  false positives {t['false_positives']}")
        for name, n in t["none_answers"].items():
            if n:
                print(f"  none {name}: " + "; ".join(f"{k} {v['none']}/{v['asked']} ({v['share']:.1%})" for k, v in n.items()))
        for name, s in t["settings"].items():
            tiers = {k: ("on" if v["enabled"] else "off") + f" ({v['val_matches']} @ {v['val_precision']:.3f})"
                     for k, v in (s or {}).get("anchors", {}).items()}
            print(f"  {name} anchor tiers {tiers}")


if __name__ == "__main__":
    main()
