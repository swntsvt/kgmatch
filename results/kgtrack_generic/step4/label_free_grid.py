"""Label-free thresholds in the held-out setting: expected-loss budget and accept target.
Bounds on the validation split (for choosing) and the test split (for reporting). No LLM."""
import json
import pickle
import sys
from pathlib import Path

import numpy as np

KGM = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(KGM))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kgmatch.kgtrack import bounds, discover_pairs  # noqa: E402

SD = KGM / "results/kgtrack_generic/state"
pairs = discover_pairs()
states = {p: pickle.load((SD / f"{p}.pkl").open("rb")) for p in pairs}
split = pickle.load((SD / "routing.pkl").open("rb"))
src = (Path(__file__).resolve().parent / "bounds.py").read_text()
ns = {}
exec(src[src.index("def label_free"):src.index("split = pickle.load")], {"np": np}, ns)  # the same rule
label_free = ns["label_free"]
out = {}
for setting in ("other-pairs",):
    ho = pickle.load((SD / f"routing.{setting}.pkl").open("rb"))
    print(f"{'setting':44s} {'val floor/ceil':>15s} {'test floor/ceil':>16s} {'calls':>7s}   cuts (label-free | own split | pooled)")
    for target in (0.97, 0.99):
        for budget in (0.02, 0.05, 0.10):
            row = {}
            for p in pairs:
                r = label_free(states[p], ho[p], target, budget)
                v = bounds(states[p], r, states[p]["val"])
                t = bounds(states[p], r)
                row[p] = (v["floor_f1"], v["ceiling_f1"], t["floor_f1"], t["ceiling_f1"],
                          t["llm_calls"] + t["anchor_checks"], len(r["accepted"]), r["reject_threshold"])
            m = [np.mean([row[p][i] for p in pairs]) for i in range(4)]
            calls = sum(row[p][4] for p in pairs)
            cuts = " ".join(f"{row[p][6]:.3f}|{split[p]['reject_threshold']:.3f}|{ho[p]['reject_threshold']:.3f}"
                            for p in pairs)
            name = f"{setting} label-free, accept {target:.0%}, loss {budget:.0%}"
            out[name] = {p: dict(zip(("val_floor", "val_ceiling", "test_floor", "test_ceiling", "calls", "accepted",
                                      "cut"), row[p])) for p in pairs}
            print(f"{name:44s} {m[0]:.3f}/{m[1]:.3f}     {m[2]:.3f}/{m[3]:.3f}  {calls:7d}   {cuts}")
    v = {p: bounds(states[p], ho[p], states[p]["val"]) for p in pairs}
    t = {p: bounds(states[p], ho[p]) for p in pairs}
    print(f"{setting + ' thresholds from training pairs':44s} {np.mean([v[p]['floor_f1'] for p in pairs]):.3f}/"
          f"{np.mean([v[p]['ceiling_f1'] for p in pairs]):.3f}     {np.mean([t[p]['floor_f1'] for p in pairs]):.3f}/"
          f"{np.mean([t[p]['ceiling_f1'] for p in pairs]):.3f}  {sum(t[p]['llm_calls'] + t[p]['anchor_checks'] for p in pairs):7d}")
v = {p: bounds(states[p], split[p], states[p]["val"]) for p in pairs}
t = {p: bounds(states[p], split[p]) for p in pairs}
print(f"{'split, own thresholds (as run)':44s} {np.mean([v[p]['floor_f1'] for p in pairs]):.3f}/"
      f"{np.mean([v[p]['ceiling_f1'] for p in pairs]):.3f}     {np.mean([t[p]['floor_f1'] for p in pairs]):.3f}/"
      f"{np.mean([t[p]['ceiling_f1'] for p in pairs]):.3f}  {sum(t[p]['llm_calls'] + t[p]['anchor_checks'] for p in pairs):7d}")
(Path(__file__).resolve().parent / "label_free_grid.json").write_text(json.dumps(out, indent=1, default=float))
