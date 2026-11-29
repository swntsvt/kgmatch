"""Summarise the re-prepared ablations' route checks against the default (split setting, test split)."""
import json
from pathlib import Path

import numpy as np

KGM = Path(__file__).resolve().parents[3]
rows = {"default (dense, hub cut 1,000)": KGM / "results/kgtrack_generic/state/route_check.json"}
for v, name in (("nodense", "without dense scores"), ("hub250", "hub cut 250 in-links"), ("hub4000", "hub cut 4,000 in-links")):
    rows[name] = KGM / f"results/kgtrack_ablation/{v}/state/route_check.json"
out = {}
for name, path in rows.items():
    if not path.exists():
        print(f"{name}: not run yet")
        continue
    c = json.loads(path.read_text())["pairs"]
    floor = np.mean([x["floor_f1"] for x in c.values()])
    ceil = np.mean([x["ceiling_f1"] for x in c.values()])
    calls = sum(x["llm_calls"] + x["anchor_checks"] for x in c.values())
    out[name] = {"floor": floor, "ceiling": ceil, "calls": calls,
                 "pairs": {p: (x["floor_f1"], x["ceiling_f1"]) for p, x in c.items()}}
    print(f"{name:34s} floor {floor:.3f}  ceiling {ceil:.3f}  calls {calls:6d}  | " + "  ".join(
        f"{p.split('-')[-1][:6]} {x['floor_f1']:.3f}/{x['ceiling_f1']:.3f}" for p, x in c.items()))
(Path(__file__).resolve().parent / "ablation_summary.json").write_text(json.dumps(out, indent=1, default=float))
