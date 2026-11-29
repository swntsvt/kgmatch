"""Compare step-3 variants on the same validation questions: accuracy, paired bootstrap CIs.

usage: step3_compare.py A B [B ...]   (each B against A; results from step3/<variant>.json)
"""
import json
import sys
from pathlib import Path

import numpy as np

RES = Path(__file__).resolve().parent


def load(v):
    d = json.loads((RES / f"{v}.json").read_text())
    return d, {(r["pair"], r["kind"], r["source"]): r for r in d["rows"]}


def acc(rows):
    return sum(r["right"] for r in rows) / max(len(rows), 1), len(rows)


base, A = load(sys.argv[1])
print(f"{sys.argv[1]}: {base['accuracy']:.3f} on {base['questions']} ({base['seconds_per_new_question']:.2f} s/new q)")
for v in sys.argv[2:]:
    d, B = load(v)
    keys = sorted(set(A) & set(B))
    a = np.array([A[k]["right"] for k in keys], float)
    b = np.array([B[k]["right"] for k in keys], float)
    rng = np.random.default_rng(0)
    boot = [(b[i] - a[i]).mean() for i in (rng.integers(0, len(keys), len(keys)) for _ in range(2000))]
    lo, hi = np.percentile(boot, [2.5, 97.5])
    print(f"\n{v}: {b.mean():.3f} vs {sys.argv[1]} {a.mean():.3f} on {len(keys)} shared questions; "
          f"difference {100 * (b.mean() - a.mean()):+.1f} points (95% CI {100 * lo:+.1f} to {100 * hi:+.1f}); "
          f"{d['new_calls']} new calls, {d['seconds_per_new_question']:.2f} s per new question, "
          f"{d['unreadable']} unreadable")
    for label, sel in ([("pair " + p, lambda k, p=p: k[0] == p) for p in sorted({k[0] for k in keys})]
                       + [("kind " + kd, lambda k, kd=kd: k[1] == kd) for kd in ("page", "anchor")]
                       + [("Marvel episode answers", lambda k: A[k]["episode"])]):
        ks = [k for k in keys if sel(k)]
        if ks:
            print(f"   {label:44s} n={len(ks):4d}  {sys.argv[1]} {acc([A[k] for k in ks])[0]:.3f}  "
                  f"{v} {acc([B[k] for k in ks])[0]:.3f}")
