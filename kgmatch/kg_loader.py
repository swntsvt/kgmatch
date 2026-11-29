"""Load OAEI Knowledge Graph track wikis (DBkWik) for instance and schema matching.

Each wiki dump is streamed once with pyoxigraph. For every wiki page (instance)
the loader keeps its label, ``skos:altLabel`` names, ``rdf:type`` classes, the start
of its abstract and its wiki links to other pages. Classes and properties keep
their label plus a few examples of use, which the schema prompt shows the LLM.

Pages outside the article namespace (Category:, File:, Template:, User:, ...) are
not matchable and are dropped, like properties without a label.
"""

from __future__ import annotations

import os
import random
import re
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

from kgmatch.ontology import Entity

DATA_ROOT = Path(os.environ.get("KGMATCH_DATA_ROOT", Path.home() / "oaei_track_cache"))
KG_ROOT = DATA_ROOT / "oaei.webdatacommons.org" / "knowledgegraph" / "v4"

RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
LABEL = "http://www.w3.org/2000/01/rdf-schema#label"
ALT = "http://www.w3.org/2004/02/skos/core#altLabel"
ABSTRACT = "http://dbkwik.webdatacommons.org/ontology/abstract"
LINK = "http://dbkwik.webdatacommons.org/ontology/wikiPageWikiLink"
OWL_THING = "http://www.w3.org/2002/07/owl#Thing"
NON_ARTICLE = {"Category", "File", "Template", "User", "Forum", "Help", "MediaWiki", "Board", "Thread",
               "Message_Wall", "Portal"}  # standard MediaWiki and Fandom namespaces, the same for every wiki
ABSTRACT_CHARS = 600  # kept per page; the prompt shows 300, the dense text 200
N_EXAMPLES = 3        # examples of use kept per class and property
SAMPLE_PAGES = 40     # pages shown to the LLM when it describes a wiki


def kind_of(uri: str) -> str:
    """class, property, instance (an article page), resource:<namespace> or other."""
    if "/class/" in uri:
        return "class"
    if "/property/" in uri:
        return "property"
    if "/resource/" in uri:
        local = unquote(uri.rsplit("/resource/", 1)[1])
        head = local.split(":", 1)[0] if ":" in local else ""
        return f"resource:{head}" if head in NON_ARTICLE else "instance"
    return "other"


def local_name(uri: str) -> str:
    return " ".join(unquote(re.split(r"[#/]", uri.rstrip("/#"))[-1]).replace("_", " ").split())


def domain_of(uri: str) -> str:
    """The wiki's address in a DBkWik URI (``memory-alpha.wikia.com``), else the URI's host."""
    for marker in ("/resource/", "/class/", "/property/"):
        if marker in uri:
            return uri.split(marker, 1)[0].rstrip("/").rsplit("/", 1)[-1]
    return uri.split("//", 1)[-1].split("/", 1)[0]


def name_from_domain(domain: str) -> str:
    """A readable wiki name from its address alone: ``memory-alpha.wikia.com`` -> ``Memory Alpha``."""
    head = domain.split(".", 1)[0]
    return " ".join(w[:1].upper() + w[1:] for w in re.split(r"[-_]+", head) if w) or domain


@dataclass
class Page:
    """What a wiki page carries besides its names."""

    abstract: str = ""
    out: set[str] = field(default_factory=set)       # linked instance pages
    inl: set[str] = field(default_factory=set)       # instance pages linking here
    rawtypes: set[str] = field(default_factory=set)  # rdf:type URIs (owl:Thing dropped)


@dataclass
class Wiki:
    name: str
    instances: dict[str, Entity]   # parents = local names of the page's rdf:types
    pages: dict[str, Page]         # same keys as ``instances``
    classes: dict[str, Entity]
    properties: dict[str, Entity]
    examples: dict[str, list[str]]  # class or property -> a few examples of use


def wiki_path(name: str, root: Path = KG_ROOT) -> Path:
    return Path(root) / "ontologies" / f"{name}.rdf"


def load_wiki(name: str, root: Path = KG_ROOT, path: Path | None = None, verbose: bool = True) -> Wiki:
    """Parse one DBkWik dump (RDF/XML) into a :class:`Wiki`."""
    from pyoxigraph import Literal, NamedNode, RdfFormat, parse

    tick = time.perf_counter()
    raw: dict[str, dict] = defaultdict(lambda: {"alt": [], "types": [], "links": []})
    prop_uses: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for quad in parse(path=str(path or wiki_path(name, root)), format=RdfFormat.RDF_XML, lenient=True):
        s = quad.subject
        if not isinstance(s, NamedNode):
            continue
        p, o = quad.predicate.value, quad.object
        if p == LABEL and isinstance(o, Literal):
            raw[s.value].setdefault("label", o.value)
        elif p == ALT and isinstance(o, Literal):
            raw[s.value]["alt"].append(o.value)
        elif p == RDF_TYPE and isinstance(o, NamedNode):
            raw[s.value]["types"].append(o.value)
        elif p == ABSTRACT and isinstance(o, Literal):
            raw[s.value]["abstract"] = o.value[:ABSTRACT_CHARS]
        elif p == LINK and isinstance(o, NamedNode):
            raw[s.value]["links"].append(o.value)
        elif "/property/" in p and len(prop_uses[p]) < N_EXAMPLES:
            value = o.value if isinstance(o, Literal) else local_name(o.value)
            value = " ".join(value.split())[:60]
            if value:
                prop_uses[p].append((s.value, value))

    instances: dict[str, Entity] = {}
    pages: dict[str, Page] = {}
    classes: dict[str, Entity] = {}
    properties: dict[str, Entity] = {}
    for uri, e in raw.items():
        kind = kind_of(uri)
        if kind == "instance" and "label" in e:
            types = sorted({t.rsplit("/", 1)[-1] for t in e["types"]} - {"owl#Thing"})
            instances[uri] = Entity(uri, " ".join(e["label"].split()), sorted(set(e["alt"]) - {e["label"]}), types)
            pages[uri] = Page(e.get("abstract", ""), set(e["links"]), set(), set(e["types"]) - {OWL_THING})
        elif kind in ("class", "property") and (kind == "class" or "label" in e):
            label = " ".join(e.get("label", "").split()) or local_name(uri)
            alt = sorted({local_name(uri)} - {label})
            (classes if kind == "class" else properties)[uri] = Entity(uri, label, alt)
    del raw
    for uri, page in pages.items():  # keep links between instance pages only
        page.out = {n for n in page.out if n in pages and n != uri}
    for uri, page in pages.items():
        for n in page.out:
            pages[n].inl.add(uri)

    examples: dict[str, list[str]] = {}
    members: dict[str, list[str]] = defaultdict(list)
    for uri in sorted(pages):
        for c in pages[uri].rawtypes:
            if c in classes and len(members[c]) < N_EXAMPLES:
                members[c].append(instances[uri].label)
    examples.update(members)
    for p, uses in prop_uses.items():
        if p in properties:
            examples[p] = [f"{instances[s].label if s in instances else local_name(s)} → {v}" for s, v in uses]
    if verbose:
        print(f"  loaded {name} in {time.perf_counter() - tick:.0f}s: {len(instances)} pages, "
              f"{len(classes)} classes, {len(properties)} properties", flush=True)
    return Wiki(name, instances, pages, classes, properties, examples)


def wiki_sample(wiki: Wiki, n: int = SAMPLE_PAGES, seed: int = 0) -> dict:
    """A seeded random sample of a wiki's pages (title, infobox types, start of the text),
    which the LLM turns into a one-line description of the wiki. Nothing in it is chosen
    by hand, so every wiki is described the same way."""
    uris = sorted(wiki.instances)
    picked = random.Random(seed).sample(uris, min(n, len(uris)))
    pages = [{"title": wiki.instances[u].label, "types": wiki.instances[u].parents[:2],
              "text": " ".join(wiki.pages[u].abstract.split())[:120]} for u in picked]
    return {"wiki": wiki.name, "domain": domain_of(uris[0]) if uris else wiki.name, "pages": len(uris),
            "sample": pages}
