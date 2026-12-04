"""Bio-ML 2024: score the frozen runs on the three tasks added on 2026-12-03 (omim-ordo, pharm,
body; plan: ../bioml_more_plan.md), with step 3's metrics and bootstrap.

These tasks have no 2022 run, so unlike analyse.py nothing is paired. Per task:
  metrics     step 3's test_f1, accuracy, bench_all and bench_ref, each with a 95% interval
              (source classes resampled 1,000 times, seed 0); bench_all also as precision and recall
  phases      benchmark P/R/F1 after Phase 1 alone, Phases 1-2 and the full pipeline, from metrics.json
  routes, anchor tiers, tuned settings, "none" rates on close calls, tiebreaks, where the
  benchmark false positives fall, and the run's timings
Checks: the 2024 references equal the 2022 files' pairs, and the run covers exactly the source
classes the loader keeps (use_in_alignment=false classes left out).

usage: analyse_more.py [RUN_ROOT]    -> analysis_more.json (RUN_ROOT defaults to this folder;
                                        another root only prints)
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("bioml2024_analyse", HERE / "analyse.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
step3 = base.step3
from kgmatch.ontology import load_ontology  # noqa: E402
from kgmatch.pipeline import PRESETS  # noqa: E402

TASKS = ("omim-ordo", "pharm", "body")
PHASES = ("phase1_only", "phase1_2", "phase1_2_3")


def precision_recall(c, idx=None):
    tot = c.sum(0) if idx is None else c[idx].sum(1)
    return tot[..., 0] / np.maximum(tot[..., 1], 1), tot[..., 0] / np.maximum(tot[..., 2], 1)


def analyse_task(task, root):
    run = root / task
    ref, null = base.references(task)  # asserts the 2024 pairs equal the 2022 files'
    null_sources = {s for s, _ in null}
    rows = step3.read(run)
    skipped = set()
    kept = load_ontology(PRESETS[f"{task}-2024"]["source"], skipped=skipped)
    sources = sorted(rows)
    assert set(sources) == set(kept), "the run should cover exactly the loaded source classes"
    gold = base.gold_test(rows)
    arrays = step3.counts(rows, sources, ref, null, gold)
    idx = np.random.default_rng(step3.SEED).integers(0, len(sources), (step3.N_BOOT, len(sources)))
    out = {"sources": len(sources), "left_out_as_unused": len(skipped),
           "split": {sp: sum(r["split"] == sp for r in rows.values()) for sp in ("val", "test")},
           "test_reference_sources": len(gold)}
    for metric in step3.METRICS:
        a = arrays[metric]
        tot = a.sum(0)
        out[metric] = {"value": float(step3.score(a, metric)), "ci": base.ci(step3.score(a, metric, idx)),
                       "tp": int(tot[0]), "predicted": int(tot[1]), "reference": int(tot[2])}
    for metric in ("bench_all", "bench_ref"):
        p, r = precision_recall(arrays[metric])
        bp, br = precision_recall(arrays[metric], idx)
        out[metric]["precision"] = {"value": float(p), "ci": base.ci(bp)}
        out[metric]["recall"] = {"value": float(r), "ci": base.ci(br)}
    m = json.loads((run / "metrics.json").read_text())
    stored = m["benchmark"]["phase1_2_3"]["all_predictions"]
    assert (stored["tp"], stored["predicted"], stored["reference"]) == tuple(out["bench_all"][k] for k in
                                                                            ("tp", "predicted", "reference"))
    out["phases"] = {ph: {view: {k: m["benchmark"][ph][view][k] for k in ("precision", "recall", "f1", "tp",
                                                                          "predicted", "reference")}
                          for view in ("all_predictions", "reference_sources_only")} for ph in PHASES}
    out["routes"] = {"all": m["all"]["routing"], "test": m["test"]["routing"]}
    out["llm_cases"] = {"all": m["all"]["llm_cases"], "test": m["test"]["llm_cases"]}
    out["tiebreak"] = {"all": m["all"]["tiebreak"], "test": m["test"]["tiebreak"]}
    out["false_positives"] = base.false_positives(rows, ref, null, null_sources)
    out["none_answers"] = base.none_rates(run, rows, gold, null_sources)
    out["settings"] = m["thresholds"]
    out["timings_seconds"] = m["timings_seconds"]
    out["unused_classes"] = m.get("unused_classes")
    return out


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
    result = {task: analyse_task(task, root) for task in TASKS if (root / task / "predictions.csv").exists()}
    if root == HERE:
        (HERE / "analysis_more.json").write_text(json.dumps(result, indent=1))
    g = lambda v: f"{v['value']:.3f} ({v['ci'][0]:.3f}-{v['ci'][1]:.3f})"  # noqa: E731
    for task, t in result.items():
        print(f"== {task}: {t['sources']} source classes ({t['split']}); {t['test_reference_sources']} test "
              f"reference sources; left out as unused {t['left_out_as_unused']}")
        for metric in step3.METRICS:
            line = f"  {metric:<10} {g(t[metric])}"
            if "precision" in t[metric]:
                line += f"  P {g(t[metric]['precision'])}  R {g(t[metric]['recall'])}"
            print(line)
        for ph, v in t["phases"].items():
            a, r = v["all_predictions"], v["reference_sources_only"]
            print(f"  {ph:<11} bench P/R/F1 {a['precision']:.3f}/{a['recall']:.3f}/{a['f1']:.3f}"
                  f"   ref sources F1 {r['f1']:.3f}")
        print(f"  routes {t['routes']['all']} (test {t['routes']['test']})")
        tb = t["tiebreak"]["all"]
        print(f"  tiebreak: contested {tb['contested_targets']}, by LLM {tb['judged_by_llm']}, "
              f"kept most confident {tb['llm_kept_most_confident']}, another {tb['llm_picked_another']}, "
              f"none {tb['llm_said_none']}")
        print(f"  false positives {t['false_positives']}")
        if t["none_answers"]:
            print("  none: " + "; ".join(f"{k} {v['none']}/{v['asked']} ({v['share']:.1%})"
                                         for k, v in t["none_answers"].items()))
        s = t["settings"]
        tiers = {k: ("on" if v["enabled"] else "off") + f" ({v['val_matches']} @ {v['val_precision']:.3f})"
                 for k, v in s["anchors"].items()}
        print(f"  anchor tiers {tiers}")
        print(f"  tuned: " + ", ".join(f"{k} {s[k]}" for k in s if k != "anchors"))
        print(f"  timings (s): {t['timings_seconds']}")


if __name__ == "__main__":
    main()
