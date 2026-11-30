"""Ontology step 4: seeded random samples of cases.jsonl for reading by hand (seed 0, 30 each).

  sample_outside_neoplas.jsonl    neoplasms: predictions for test classes without a reference target
  sample_outside_ncit.jsonl       NCIt -> DOID: the same
  sample_wrong.jsonl              both tasks: a wrong target for a class the reference maps
  sample_none.jsonl               both tasks: the LLM answered none with a reference target shown

usage: sample_cases.py    (after errors.py and patterns.py)
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
N, SEED = 30, 0
WRONG = {"anchor_wrong", "accept_wrong", "llm_other", "llm_shortlist"}
GROUPS = {
    "outside_neoplas": lambda c: c["task"] == "neoplas" and c["cause"].startswith("outside"),
    "outside_ncit": lambda c: c["task"] == "ncit-doid" and c["cause"].startswith("outside"),
    "wrong": lambda c: c["predicted"] is not None and c["cause"] in WRONG,
    "none": lambda c: c["cause"] == "llm_none",
}


def brief(e):
    return None if e is None else {k: e[k] for k in ("label", "synonyms", "parents")}


cases = [json.loads(line) for line in open(HERE / "cases.jsonl")]
for name, keep in GROUPS.items():
    pool = sorted((c for c in cases if keep(c)), key=lambda c: (c["task"], c["source"]["uri"]))
    picked = random.Random(SEED).sample(pool, min(N, len(pool)))
    with open(HERE / f"sample_{name}.jsonl", "w") as fh:
        for i, c in enumerate(picked, 1):
            fh.write(json.dumps({
                "id": f"{name}-{i:02d}", "task": c["task"], "cause": c["cause"], "pattern": c["pattern"],
                "source_uri": c["source"]["uri"], "source": brief(c["source"]),
                "predicted": brief(c["predicted"]), "gold": [brief(g) for g in c["gold"]],
                "shortlist": [s[1] for s in c["shortlist"]], "llm_reason": c["llm_reason"]}) + "\n")
    print(f"{name}: {len(picked)} of {len(pool)}")
