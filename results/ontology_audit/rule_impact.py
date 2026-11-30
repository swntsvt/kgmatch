"""Ontology-track audit: how much each hand-written string rule in anchors.canonical changes.

For each preset, the label-variant and synonym-variant anchor tiers are recomputed with one
rule switched off at a time (the vertebra rewrite, the UK-to-US spelling list, the "nos"
stopword). It counts the anchors that appear or disappear and how many of them the
reference (test plus Bio-ML training mappings) confirms. It also prints each ontology's own
title, if the file declares one. No LLM.

usage: rule_impact.py      -> results/ontology_audit/rule_impact.json
"""
import json
import re
import sys
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import DC, DCTERMS, OWL, RDF, RDFS

KGM = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KGM))
import kgmatch.anchors as A  # noqa: E402
from kgmatch.ontology import load_ontology, load_reference  # noqa: E402
from kgmatch.pipeline import PRESETS  # noqa: E402

ORIG = (A._VERTEBRA, dict(A._SPELLING), set(A._STOPWORDS))
VARIANTS = {"as is": {}, "no vertebra rule": {"vertebra": True}, "no spelling list": {"spelling": True},
            "no 'nos' stopword": {"nos": True}}


def set_rules(vertebra=False, spelling=False, nos=False):
    A._VERTEBRA = re.compile(r"(?!x)x") if vertebra else ORIG[0]
    A._SPELLING = {} if spelling else ORIG[1]
    A._STOPWORDS = ORIG[2] - {"nos"} if nos else ORIG[2]


def title(path):
    g = Graph()
    g.parse(str(path), format="xml")
    for o in g.subjects(RDF.type, OWL.Ontology):
        for p in (DC.title, DCTERMS.title, RDFS.label, RDFS.comment):
            for v in g.objects(o, p):
                return f"{p.split('/')[-1].split('#')[-1]}: {str(v)[:100]}"
        return f"(owl:Ontology {o} has no title)"
    return "(no owl:Ontology node)"


out = {}
for name, cfg in PRESETS.items():
    S, T = load_ontology(cfg["source"]), load_ontology(cfg["target"])
    gold = load_reference(cfg["reference"])
    if cfg.get("validation_reference"):
        for s, ts in load_reference(cfg["validation_reference"]).items():
            gold.setdefault(s, set()).update(ts)
    base = None
    res = {"titles": {"source": title(cfg["source"]), "target": title(cfg["target"])}}
    for v, flags in VARIANTS.items():
        set_rules(**flags)
        tiers = A.anchor_candidates(S, T)
        pairs = {(tier, s, t) for tier in ("label variant", "synonym variant") for s, t in tiers[tier].items()}
        if base is None:
            base = pairs
            res["as is"] = {"anchors": len(pairs)}
            continue
        lost, gained = base - pairs, pairs - base
        ok = lambda ps: sum(1 for _, s, t in ps if t in gold.get(s, ()))  # noqa: E731
        judged = lambda ps: sum(1 for _, s, _ in ps if s in gold)  # noqa: E731
        res[v] = {"anchors lost": len(lost), "lost and correct": ok(lost), "lost and judged": judged(lost),
                  "anchors gained": len(gained), "gained and correct": ok(gained),
                  "gained and judged": judged(gained)}
    set_rules()
    out[name] = res
    print(name, json.dumps(res, indent=1), flush=True)
(Path(__file__).parent / "rule_impact.json").write_text(json.dumps(out, indent=1))
