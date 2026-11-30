"""Ontology step 4: label each error in cases.jsonl by how the class names relate.

Names are each class's label and synonyms (as cases.jsonl holds them, up to 6 synonyms),
normalised as the pipeline does. The first matching label applies:
  same name        a name of the source equals a name of the other class
  extra words      one name's words are a strict subset of the other's (a qualifier added or dropped)
  no shared word   no word in common across all names
  partial overlap  anything else

"The other class" is the reference target for misses and the predicted target for wrong
targets and outside predictions. Wrong targets also get the hierarchy relation of the
predicted target to the reference target in the target ontology (from rdfs:subClassOf with
labelled superclasses; the Bio-ML files keep only part of the hierarchy, so "not related" means
no link was found): broader, narrower, sibling (a shared parent) or not related. Outside
predictions record whether their target is also a test source's reference target.

usage: patterns.py    -> patterns.json and printed tables (reads cases.jsonl)
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
KGM = HERE.parents[2]
sys.path.insert(0, str(KGM))
from kgmatch.ontology import load_ontology, normalise  # noqa: E402
from kgmatch.pipeline import parse_args  # noqa: E402

STOP = {"of", "the", "and", "or", "in", "with", "a", "an", "nos", "by", "to", "on"}
WRONG = {"anchor_wrong", "accept_wrong", "llm_other", "llm_shortlist"}


def names(e):
    return {normalise(n) for n in [e["label"], *e["synonyms"]]}


def words(name):
    return {w for w in re.findall(r"[a-z0-9]+", name) if w not in STOP}


def lexical(a, b):
    na, nb = names(a), names(b)
    if na & nb:
        return "same name"
    wa, wb = [words(n) for n in na], [words(n) for n in nb]
    if any(x and y and (x < y or y < x) for x in wa for y in wb):
        return "extra words"
    if not (set().union(*wa) & set().union(*wb)):
        return "no shared word"
    return "partial overlap"


class Hierarchy:
    """Ancestors by superclass label (Entity.parents holds labels)."""

    def __init__(self, path):
        onto = load_ontology(path)
        self.parents = {u: e.parents for u, e in onto.items()}
        by_label = defaultdict(set)
        for u, e in onto.items():
            by_label[e.label].add(u)
        self.by_label = by_label
        self.label = {u: e.label for u, e in onto.items()}

    def ancestors(self, uri, depth=20):
        seen, frontier = set(), {uri}
        for _ in range(depth):
            frontier = {p for u in frontier for lab in self.parents.get(u, ()) for p in self.by_label[lab]} - seen
            if not frontier:
                break
            seen |= frontier
        return seen

    def relation(self, pred, gold):
        if pred in self.ancestors(gold):
            return "broader"
        if gold in self.ancestors(pred):
            return "narrower"
        if set(self.parents.get(pred, ())) & set(self.parents.get(gold, ())):
            return "sibling"
        return "not related"


def main():
    cases = [json.loads(line) for line in open(HERE / "cases.jsonl")]
    hier = {t: Hierarchy(parse_args(["--preset", t, "--out", "/dev/null"]).target) for t in {c["task"] for c in cases}}
    ref_targets = defaultdict(set)  # every test reference target, from the runs' predictions.csv
    for task in hier:
        for r in csv.DictReader(open(KGM / "results" / "ontology_paper" / task / "predictions.csv")):
            if r["split"] == "test" and r["gold"]:
                ref_targets[task].update(r["gold"].split("|"))
    out = {}
    for c in cases:
        task, cause = c["task"], c["cause"]
        if cause.startswith("outside"):
            c["pattern"] = lexical(c["source"], c["predicted"])
            c["target_claimed"] = c["predicted"]["uri"] in ref_targets[task]
        elif c["predicted"] and cause in WRONG:
            c["pattern"] = lexical(c["source"], c["predicted"])
            c["hierarchy"] = min((hier[task].relation(c["predicted"]["uri"], g["uri"]) for g in c["gold"]),
                                 key=["broader", "narrower", "sibling", "not related"].index)
        else:
            c["pattern"] = min((lexical(c["source"], g) for g in c["gold"]),
                               key=["same name", "extra words", "partial overlap", "no shared word"].index)
        t = out.setdefault(task, {}).setdefault(cause, {"n": 0, "pattern": Counter(), "hierarchy": Counter(),
                                                        "target_claimed": 0})
        t["n"] += 1
        t["pattern"][c["pattern"]] += 1
        if "hierarchy" in c:
            t["hierarchy"][c["hierarchy"]] += 1
        t["target_claimed"] += bool(c.get("target_claimed"))
    with open(HERE / "cases.jsonl", "w") as fh:  # the labels are added to each case
        for c in cases:
            fh.write(json.dumps(c) + "\n")
    (HERE / "patterns.json").write_text(json.dumps(out, indent=1))
    for task, causes in out.items():
        print(f"== {task}")
        for cause, t in sorted(causes.items(), key=lambda kv: -kv[1]["n"]):
            extra = f"  hierarchy {dict(t['hierarchy'])}" if t["hierarchy"] else ""
            extra += f"  target claimed {t['target_claimed']}" if cause.startswith("outside") else ""
            print(f"  {cause:<15} {t['n']:>4}  {dict(t['pattern'])}{extra}")


if __name__ == "__main__":
    main()
