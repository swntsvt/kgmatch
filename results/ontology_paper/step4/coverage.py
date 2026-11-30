"""Ontology step 4: how much of the frozen runs' test output the reference can confirm, and what
the hand-judged samples suggest about the rest.

On Bio-ML every prediction is scored: one for a class without a reference target counts as a
false positive. This splits each run's test predictions into those for mapped classes and
those for unmapped classes ("outside"), and estimates the precision of the outside part from
the sampled verdicts (equivalent = right; 95% Wilson interval). The whole output's precision
is then re-estimated with the outside part at that rate.

usage: coverage.py    -> coverage.json (after errors.py and manual_judgments.py)
"""
import csv
import json
from math import sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLE = {"ncit-doid": "outside_ncit", "neoplas": "outside_neoplas"}


def wilson(k, n, z=1.96):
    p = k / n
    centre, half = p + z * z / (2 * n), z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - half) / (1 + z * z / n), (centre + half) / (1 + z * z / n)


errors = json.loads((HERE / "errors.json").read_text())
verdicts = list(csv.DictReader(open(HERE / "manual_judgments.csv")))
out = {}
for task, sample in SAMPLE.items():
    t = errors[task]
    tp, pred = t["test"]["tp"], t["test"]["predicted"]
    outside = sum(v["fp"] for c, v in t["causes"].items() if c.startswith("outside"))
    mapped = pred - outside
    vs = [v["verdict"] for v in verdicts if v["id"].startswith(sample + "-")]
    k, n = vs.count("equivalent"), len(vs)
    lo, hi = wilson(k, n)
    est = lambda rate: (tp + rate * outside) / pred  # noqa: E731
    out[task] = {
        "predicted": pred, "for_mapped_classes": mapped, "for_unmapped_classes": outside,
        "unmapped_share": outside / pred, "precision_measured": tp / pred, "precision_on_mapped": tp / mapped,
        "sample": {"n": n, "equivalent": k, "rate": k / n, "ci": [lo, hi],
                   "broader_or_narrower": sum(v.startswith("target") for v in vs)},
        "precision_estimated": {"value": est(k / n), "ci": [est(lo), est(hi)]},
    }
(HERE / "coverage.json").write_text(json.dumps(out, indent=1))
for task, o in out.items():
    s, e = o["sample"], o["precision_estimated"]
    print(f"{task}: {o['predicted']} predictions, {o['for_unmapped_classes']} for unmapped classes "
          f"({o['unmapped_share']:.1%}); precision measured {o['precision_measured']:.3f}, on mapped classes "
          f"{o['precision_on_mapped']:.3f}; sample {s['equivalent']}/{s['n']} equivalent "
          f"({s['ci'][0]:.2f}-{s['ci'][1]:.2f}), {s['broader_or_narrower']} broader or narrower; "
          f"estimated precision {e['value']:.3f} ({e['ci'][0]:.3f}-{e['ci'][1]:.3f})")
