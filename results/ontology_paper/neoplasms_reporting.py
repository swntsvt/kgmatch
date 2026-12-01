"""The figures behind neoplasms_reporting.md: how the paper reports SNOMED CT -> NCIt neoplasms
as a finding about partial references. Everything is read from saved outputs; no run is repeated.

Under the Bio-ML benchmark protocol (training mappings ignored; every other predicted pair
scored against reference.rdf) it counts, for the frozen run's full pipeline and Phase 1 alone:
  - how many SNOMED classes have a mapping in reference.rdf or input.rdf;
  - where the false positives fall: classes with no mapping at all, classes with only a
    training mapping, and wrong targets for classes in the reference;
  - classes in reference.rdf with several targets, and the recall cap for one target per class.
It then re-estimates the benchmark precision with the predictions for unmapped classes counted
at the hand-checked sample's equivalent rate (step4/manual_judgments.csv, 95% Wilson interval),
as step4/coverage.py does for the test split. Predictions for training-mapped classes stay wrong.

usage: neoplasms_reporting.py    -> neoplasms_reporting.json and a printed summary
"""
import csv
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("step3_analyse", HERE / "step3" / "analyse.py")
step3 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(step3)
from kgmatch.ontology import load_ontology  # noqa: E402
from kgmatch.pipeline import PRESETS  # noqa: E402


def wilson(k, n, z=1.96):  # as step4/coverage.py
    p = k / n
    centre, half = p + z * z / (2 * n), z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5
    return (centre - half) / (1 + z * z / n), (centre + half) / (1 + z * z / n)


def main():
    task = "neoplas"
    data = step3.task_data(task, {"frozen": step3.KGM / "results" / "ontology_paper"})
    rows, ref, null = data["rows"]["frozen"], data["ref_by_source"], data["null"]
    n_classes = len(load_ontology(PRESETS[task]["source"]))
    mapped = set(ref) | data["null_sources"]
    out = {"classes": n_classes, "in_test_reference": len(ref), "in_training": len(data["null_sources"]),
           "in_both": len(set(ref) & data["null_sources"]), "with_a_mapping": len(mapped),
           "with_a_mapping_share": len(mapped) / n_classes}
    pairs = sum(len(t) for t in ref.values())
    several = [s for s, t in ref.items() if len(t) > 1]
    out["several_targets"] = {"classes": len(several), "share": len(several) / len(ref),
                              "max": max(len(t) for t in ref.values()), "reference_pairs": pairs,
                              "recall_cap_one_target": len(ref) / pairs}

    # the full pipeline's predictions, split as the benchmark scores them
    fp = {"no mapping": 0, "training mapping only": 0, "wrong target, in reference": 0}
    tp = pred = 0
    for s, r in rows.items():
        t = r["predicted"]
        if not t or (s, t) in null:
            continue
        pred += 1
        if s in ref:
            tp += t in ref[s]
            fp["wrong target, in reference"] += t not in ref[s]
        else:
            fp["training mapping only" if s in data["null_sources"] else "no mapping"] += 1
    metrics = json.loads((HERE / task / "metrics.json").read_text())["benchmark"]
    full = metrics["phase1_2_3"]["all_predictions"]
    assert (tp, pred) == (full["tp"], full["predicted"])
    out["full_pipeline"] = {"tp": tp, "predicted": pred, "false_positives": pred - tp, **fp,
                            "precision_on_reference_classes": tp / (tp + fp["wrong target, in reference"])}
    p1 = metrics["phase1_only"]
    out["phase1_only"] = {"tp": p1["all_predictions"]["tp"], "predicted": p1["all_predictions"]["predicted"],
                          "outside_reference": p1["all_predictions"]["predicted"]
                          - p1["reference_sources_only"]["predicted"]}
    out["scores"] = {m: {k: {x: v[k][x] for x in ("precision", "recall", "f1")}
                         for k in ("all_predictions", "reference_sources_only")}
                     for m, v in metrics.items() if m in ("phase1_only", "phase1_2_3")}

    # benchmark precision with unmapped-class predictions counted at the sample's equivalent rate
    verdicts = [v["verdict"] for v in csv.DictReader(open(HERE / "step4" / "manual_judgments.csv"))
                if v["id"].startswith("outside_neoplas-")]
    k, n = verdicts.count("equivalent"), len(verdicts)
    lo, hi = wilson(k, n)
    est = lambda rate: (tp + rate * fp["no mapping"]) / pred  # noqa: E731
    out["estimated_benchmark_precision"] = {"sample": {"n": n, "equivalent": k, "ci": [lo, hi]},
                                            "value": est(k / n), "ci": [est(lo), est(hi)],
                                            "measured": tp / pred}
    (HERE / "neoplasms_reporting.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
