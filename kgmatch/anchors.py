"""Phase 1 anchors: string-identity rules that accept a match before any scoring.

Four tiers, from strictest to loosest. Each is switched on per dataset only
when its precision on the validation split reaches ``--anchor-precision``
(see :func:`kgmatch.pipeline.tune`), because no single rule is safe
everywhere: regex label variants are 98-100% precise on Anatomy and NCIt-DOID
but 21-35% on the SNOMED pairs, and exact synonyms the reverse.

    exact label      normalised labels are equal (target side unique)
    label variant    labels are equal after :func:`canonical` (unique on both sides)
    exact synonym    a label or exact synonym is equal (unique on both sides)
    synonym variant  the same after :func:`canonical` (unique on both sides)

Edit-distance anchors are deliberately absent: within 8% of the string length
they were 10-77% precise on every dataset measured, because one character
often matters (C4/C5, type 1/type 2, drug salts).

``rules`` picks the string rules of :func:`canonical`:

    curated  the first runs' rules: also rewrites "cervical vertebra 4" to "C4 vertebra"
             (an Anatomy-only rule), maps 28 hand-collected UK spellings to US ones and
             drops "nos" as a stopword. The default, so the frozen KG track is unchanged.
    generic  without those three; the ontology pipeline's default (--string-rules)
"""

from __future__ import annotations

import re
from collections.abc import Callable

from kgmatch.ontology import Entity, normalise

TIERS = ("exact label", "label variant", "exact synonym", "synonym variant")
STRING_RULES = ("curated", "generic")

_SPELLING = {
    "grey": "gray", "tumour": "tumor", "tumours": "tumors", "oesophagus": "esophagus",
    "oesophageal": "esophageal", "haemorrhage": "hemorrhage", "oedema": "edema",
    "foetal": "fetal", "foetus": "fetus", "anaemia": "anemia", "leukaemia": "leukemia",
    "haematoma": "hematoma", "colour": "color", "fibre": "fiber", "fibres": "fibers",
    "centre": "center", "paediatric": "pediatric", "oestrogen": "estrogen",
    "ischaemia": "ischemia", "ischaemic": "ischemic", "haemoglobin": "hemoglobin",
    "sulphate": "sulfate", "aluminium": "aluminum", "haemangioma": "hemangioma",
    "oesophagitis": "esophagitis", "caecum": "cecum", "faeces": "feces",
}
_ROMAN = {"ii": "2", "iii": "3", "iv": "4", "vi": "6", "vii": "7", "viii": "8", "ix": "9",
          "xi": "11", "xii": "12"}
_STOPWORDS = {"of", "the", "and", "in", "to", "a", "an", "for", "by", "with", "on", "or", "nos"}
_VERTEBRA = re.compile(r"\b(cervical|thoracic|lumbar|sacral) vertebra (\d+)\b")


def _singular(token: str) -> str:
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 3 and token.endswith("s") and not token.endswith(("ss", "us", "is", "os")):
        return token[:-1]
    return token


def canonical(name: str, rules: str = "curated") -> str:
    """Order- and inflection-free key: drops stopwords and possessives, singularises,
    maps roman to arabic numerals, sorts the tokens. The ``curated`` rules also rewrite
    vertebrae, map UK to US spelling and drop "nos" (see the module docstring)."""
    text = normalise(re.sub(r"'s\b", "", name))
    curated = rules == "curated"
    if curated:
        text = _VERTEBRA.sub(lambda m: f"{m.group(1)[0]}{m.group(2)} vertebra", text)
    spelling = _SPELLING if curated else {}
    stopwords = _STOPWORDS if curated else _STOPWORDS - {"nos"}
    tokens = [_ROMAN.get(t, spelling.get(t, t)) for t in text.split()]
    return " ".join(sorted(_singular(t) for t in tokens if t not in stopwords))


def _match(sources: dict[str, Entity], targets: dict[str, Entity],
           names: Callable[[Entity], list[str]], key: Callable[[str], str],
           mutual: bool) -> dict[str, str]:
    """Sources whose keys hit exactly one target (and, if *mutual*, no other source)."""
    def index(entities):
        out: dict[str, set[str]] = {}
        for uri, entity in entities.items():
            for name in names(entity):
                k = key(name)
                if k:
                    out.setdefault(k, set()).add(uri)
        return out

    t_index = index(targets)
    s_index = index(sources) if mutual else {}
    matches = {}
    for uri, entity in sources.items():
        keys = {k for k in map(key, names(entity)) if k in t_index}
        hits = set().union(*(t_index[k] for k in keys)) if keys else set()
        if len(hits) == 1 and (not mutual or all(s_index[k] == {uri} for k in keys)):
            matches[uri] = next(iter(hits))
    return matches


def anchor_candidates(sources: dict[str, Entity], targets: dict[str, Entity],
                      rules: str = "curated") -> dict[str, dict[str, str]]:
    """Every tier's matches, computed independently: ``{tier: {source: target}}``."""
    def key(name):
        return canonical(name, rules)
    return {
        "exact label": _match(sources, targets, lambda e: [e.label], normalise, mutual=False),
        "label variant": _match(sources, targets, lambda e: [e.label], key, mutual=True),
        "exact synonym": _match(sources, targets, lambda e: e.exact_names, normalise, mutual=True),
        "synonym variant": _match(sources, targets, lambda e: e.exact_names, key, mutual=True),
    }


def combine(tiers: dict[str, dict[str, str]], enabled: list[str]) -> dict[str, tuple[str, str]]:
    """Anchors from the enabled tiers, earlier tiers first: ``{source: (target, tier)}``."""
    out: dict[str, tuple[str, str]] = {}
    for tier in TIERS:
        if tier in enabled:
            for s, t in tiers[tier].items():
                out.setdefault(s, (t, tier))
    return out
