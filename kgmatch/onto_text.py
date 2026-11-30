"""Prompt text for the ontology pipeline (``--prompt-text``).

The LLM prompts name the two ontologies, may name a domain in the system prompt, give
examples of qualifiers that make a class broader or narrower, and may add rules to the
1:1 tiebreak prompt. Four styles fill them in:

    placeholder  "the source ontology" / "the target ontology"; no domain
    names        a short name read from each ontology's class IRIs (name_from_iris); no domain
    generic      the LLM's own name and topic for each ontology, from a seeded sample of
                 SAMPLE_CLASSES classes (the analogue of the KG track's ``generic``)
    curated      the hand-written text of the first runs (CURATED), kept for ablation only

Every style except ``curated`` uses the same fixed qualifier examples (GENERIC_QUALIFIERS)
and no extra tiebreak rules, and its system prompt drops the word "biomedical".
"""

from __future__ import annotations

import random
import re
from collections import Counter
from collections.abc import Iterable

from kgmatch.ontology import Entity

PROMPT_TEXT = ("placeholder", "names", "generic", "curated")
GENERIC_QUALIFIERS = "location, side, part, number, subtype"  # the pipeline's default for custom pairs
SAMPLE_CLASSES = 40
# IRI path segments and host labels that say nothing about the ontology itself
GENERIC_WORDS = {"obo", "id", "owl", "xml", "evs", "rdf", "ontology", "ontologies", "class", "classes",
                 "resource", "resources", "entity", "www", "purl", "org", "com", "net", "info", "http", "https"}

# The hand-written text of the first runs (formerly in pipeline.PRESETS).
CURATED = {
    "anatomy": {
        "source_name": "the Adult Mouse Anatomy ontology (MA)",
        "target_name": "the NCI Thesaurus anatomy branch (human)",
        "domain": "anatomy",
        "qualifiers": "location, side, layer, number, tissue type",
        "tiebreak_rules": (),
    },
    "ncit-doid": {
        "source_name": "the NCI Thesaurus (NCIt), disease branch",
        "target_name": "the Human Disease Ontology (DOID)",
        "domain": "human diseases",
        "qualifiers": "subtype, stage, grade, location, age of onset, cause",
        # Tiebreak prompt only; on the validation conflicts it took the LLM-judged
        # pairs from 14 right / 7 wrong to 15 / 5 (greedy filter: 13 / 11).
        "tiebreak_rules": ("Cancer means any malignant neoplasm; carcinoma, sarcoma, lymphoma "
                           "and melanoma are narrower kinds of cancer.",),
    },
    "neoplas": {
        "source_name": "SNOMED CT, neoplasm branch",
        "target_name": "the NCI Thesaurus (NCIt), neoplasm branch",
        "domain": "oncology",
        "qualifiers": "benign, malignant or in situ behaviour, primary or metastatic, histology, "
                      "location, side, age group",
        "tiebreak_rules": (),
    },
}


def _namespace(uri: str) -> str:
    return re.sub(r"[^#/]*$", "", uri)


def name_from_iris(uris: Iterable[str]) -> str:
    """A short name for an ontology, read from its class IRIs.

    Of the most common namespace, it takes the last path segment (without a file extension)
    unless that is a generic word; else the prefix the local names share before "_" (OBO
    style, e.g. "DOID_0001816" -> "DOID"); else the first host label that is not generic.
    For example: http://mouse.owl#MA_0000001 -> "MA"; .../EVS/Thesaurus.owl#C100051 ->
    "Thesaurus"; http://purl.obolibrary.org/obo/DOID_4 -> "DOID"; http://snomed.info/id/1003
    -> "snomed".
    """
    uris = list(uris)
    if not uris:
        return "unnamed"
    ns = Counter(map(_namespace, uris)).most_common(1)[0][0]
    rest = re.sub(r"^[a-z]+://", "", ns).strip("/#")
    host, _, path = rest.partition("/")
    for seg in reversed([s for s in path.split("/") if s]):
        word = re.sub(r"\.\w+$", "", seg)
        if word and word.casefold() not in GENERIC_WORDS and not word.isdigit():
            return word
    locals_ = [u[len(ns):] for u in uris if u.startswith(ns)]
    prefixes = Counter(m.group(1) for u in locals_ if (m := re.match(r"([A-Za-z]{2,})_", u)))
    if prefixes:
        prefix, count = prefixes.most_common(1)[0]
        if count >= 0.5 * len(locals_):
            return prefix
    for label in re.sub(r"\.\w+$", "", host).split("."):
        if label and label.casefold() not in GENERIC_WORDS:
            return label
    return host or "unnamed"


def class_sample(entities: dict[str, Entity], n: int = SAMPLE_CLASSES, seed: int = 0) -> list[dict]:
    """A seeded random sample of classes: label and up to two superclass labels."""
    uris = sorted(entities)
    picked = random.Random(seed).sample(uris, min(n, len(uris)))
    return [{"label": entities[u].label, "parents": entities[u].parents[:2]} for u in sorted(picked)]


PROFILE_SYSTEM = "You describe ontologies briefly and accurately."


def profile_prompt(entities: dict[str, Entity], n: int = SAMPLE_CLASSES, seed: int = 0) -> str:
    """Ask the LLM to name one ontology from a random sample of its classes."""
    sample = class_sample(entities, n, seed)
    ns = Counter(map(_namespace, entities)).most_common(1)[0][0] if entities else ""
    lines = [f"- {c['label']}" + (f" [{'; '.join(c['parents'])}]" if c["parents"] else "") for c in sample]
    return (f"Below are {len(sample)} classes picked at random from one ontology (namespace: {ns}, "
            f"{len(entities)} classes in all), with up to two superclasses in brackets.\n\n"
            + "\n".join(lines) + "\n\n"
            "Describe this ontology.\n"
            "- name: the ontology's name as its users would call it.\n"
            "- description: what it covers, in at most 10 words, without repeating the name.\n"
            "- topic: its subject in 1 to 4 words (as in \"plant anatomy\").\n"
            'Reply in JSON: {"name": "...", "description": "...", "topic": "..."}')


def _the(name: str) -> str:
    return name if name.lower().startswith("the ") else f"the {name}"


def prompt_text(style: str, preset: str | None, sources: dict[str, Entity], targets: dict[str, Entity],
                profiles: dict[str, dict] | None = None) -> dict:
    """The prompt text for one ontology pair: source_name, target_name, domain (None for none),
    qualifiers, tiebreak_rules and ``biomedical`` (whether the system prompt says so).

    ``profiles`` holds the LLM's answers for the ``generic`` style: {"source": {...}, "target": {...}},
    each with name, description and topic (kg_llm.parse_profile).
    """
    if style == "curated":
        if preset not in CURATED:
            raise ValueError("--prompt-text curated exists only for the presets " + ", ".join(CURATED))
        return {**CURATED[preset], "biomedical": True}
    out = {"qualifiers": GENERIC_QUALIFIERS, "tiebreak_rules": (), "biomedical": False, "domain": None}
    if style == "placeholder":
        return {**out, "source_name": "the source ontology", "target_name": "the target ontology"}
    if style == "names":
        return {**out, "source_name": f"the {name_from_iris(sources)} ontology",
                "target_name": f"the {name_from_iris(targets)} ontology"}
    if style == "generic":
        if not profiles:
            raise ValueError("--prompt-text generic needs the LLM's profiles of both ontologies")
        s, t = profiles["source"], profiles["target"]
        topics = list(dict.fromkeys(x["topic"] for x in (s, t) if x.get("topic")))
        name = lambda p: _the(p["name"]) + (f" ({p['description']})" if p.get("description") else "")  # noqa: E731
        return {**out, "source_name": name(s), "target_name": name(t),
                "domain": " and ".join(topics) or None}
    raise ValueError(f"unknown prompt text {style!r}; choose from {', '.join(PROMPT_TEXT)}")
