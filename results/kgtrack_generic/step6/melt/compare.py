"""Compare MELT's scores (melt_scores.csv) with kgmatch's own implementation of the track's rule."""
import csv
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
KGM = HERE.parents[3]
DIRS = {"split": "results/kgtrack_generic", "held-out": "results/kgtrack_generic/other-pairs", "first-run": "results/kgtrack"}
rows = list(csv.DictReader((HERE / "melt_scores.csv").open()))
out, worst = {}, 0.0
for run, d in DIRS.items():
    means = defaultdict(list)
    for r in (r for r in rows if r["run"] == run):
        m = json.loads((KGM / d / r["pair"] / "metrics.json").read_text())
        ours = {"all": m["overall_all_sources"]["f1"], "resource": m["instances"]["phase1_2_3"]["all"]["f1"],
                "class": m["schema"]["class"]["llm"]["f1"], "property": m["schema"]["property"]["llm"]["f1"]}[r["kind"]]
        melt = float(r["f1"])
        worst = max(worst, abs(melt - ours))
        means[r["kind"]].append(melt)
        out.setdefault(run, {}).setdefault(r["pair"], {})[r["kind"]] = {
            "melt": {k: float(r[k]) for k in ("precision", "recall", "f1")}, "ours_f1": ours}
    out[run]["mean"] = {k: sum(v) / len(v) for k, v in means.items()}
    print(f"{run:10s} MELT mean F1: " + "  ".join(f"{k} {v:.4f}" for k, v in out[run]["mean"].items()))
    for p in sorted(k for k in out[run] if k != "mean"):
        print(f"   {p:32s} " + "  ".join(f"{k} {v['melt']['f1']:.4f} (ours {v['ours_f1']:.4f})" for k, v in out[run][p].items()))
print(f"largest |MELT - ours| over every pair, kind and run: {worst:.6f}")
(HERE / "melt_vs_ours.json").write_text(json.dumps(out, indent=1))
