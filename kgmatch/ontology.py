"""Load OWL ontologies and OAEI reference alignments into plain Python records."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from rdflib import BNode, Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import OWL, RDF, RDFS, SKOS

OBO = "http://www.geneontology.org/formats/oboInOwl#"
NCIT = "http://ncicb.nci.nih.gov/xml/owl/EVS/Thesaurus.owl#"
# Bio-ML (2023 and later) marks with this annotation, set to false, the classes it adds as context
# only; its evaluation ignores every mapping that involves one.
USE_IN_ALIGNMENT = URIRef("http://oaei.ontologymatching.org/bio-ml/ann/use_in_alignment")
# Synonyms that name the same concept (used by the exact-synonym anchor tier) ...
EXACT_SYNONYM_PREDICATES = [
    URIRef(OBO + "hasExactSynonym"),
    SKOS.prefLabel,
    SKOS.altLabel,
    URIRef(NCIT + "P90"),   # NCIt FULL_SYN
    URIRef(NCIT + "P108"),  # NCIt Preferred_Name
    URIRef("http://purl.org/sig/ont/fma/synonym"),
    URIRef("http://www.ebi.ac.uk/efo/alternative_term"),  # ORDO (added 2026-12-03)
]
# ... and looser ones, which only feed candidate generation and the text views.
RELATED_SYNONYM_PREDICATES = [
    URIRef(OBO + name)
    for name in ("hasRelatedSynonym", "hasNarrowSynonym", "hasBroadSynonym", "hasSynonym")
]
LABEL_PREDICATES = [RDFS.label, SKOS.prefLabel]
RDF_NS = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"


@dataclass
class Entity:
    """One ontology class with the text the three phases use."""

    uri: str
    label: str
    synonyms: list[str] = field(default_factory=list)
    parents: list[str] = field(default_factory=list)
    part_of: list[str] = field(default_factory=list)
    exact_synonyms: list[str] = field(default_factory=list)  # subset of ``synonyms``

    @property
    def names(self) -> list[str]:
        """Label first, then synonyms, without duplicates (case-insensitive)."""
        return _dedupe([self.label, *self.synonyms])

    @property
    def exact_names(self) -> list[str]:
        """Label first, then exact synonyms only."""
        return _dedupe([self.label, *self.exact_synonyms])


def _dedupe(names: list[str]) -> list[str]:
    seen, out = set(), []
    for name in names:
        key = normalise(name)
        if key and key not in seen:
            seen.add(key)
            out.append(name)
    return out


def normalise(text: str) -> str:
    """Lowercase, split camelCase and underscores, drop punctuation."""
    text = text.replace("_", " ")
    text = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)
    text = re.sub(r"[^\w\s]", " ", text.lower())
    return " ".join(text.split())


def _display(text: str) -> str:
    return " ".join(text.replace("_", " ").split())


def _local_name(uri: str) -> str:
    return re.split(r"[#/]", uri.rstrip("/#"))[-1]


def _namespace(uri: str) -> str:
    return uri[: len(uri) - len(_local_name(uri))]


def load_ontology(path: str | Path, skipped: set[str] | None = None) -> dict[str, Entity]:
    """Return the named ``owl:Class``es in *path* keyed by URI: those in its most common
    namespace, and labelled ones in any other (unlabelled imports such as oboInOwl's are left out).

    Labels come from ``rdfs:label``/``skos:prefLabel``; synonyms from the
    oboInOwl synonym properties (literal or a node carrying an ``rdfs:label``,
    as in the OAEI Anatomy files), SKOS labels, NCIt ``P90``/``P108``, FMA
    ``synonym`` and ORDO's ``efo:alternative_term``. ``parents`` holds the labels of named superclasses, including
    the named members of an ``owl:equivalentClass`` intersection (NCIt's
    defined classes); ``part_of`` the labels of the wholes in ``part_of``
    some-values-from restrictions.

    With ``skipped`` (a set), classes annotated ``use_in_alignment`` false (``USE_IN_ALIGNMENT``)
    are left out and their URIs added to it. They still count as superclasses in ``parents``.
    """
    graph = Graph()
    graph.parse(str(path), format="xml")
    unused = {s for s, o in graph.subject_objects(USE_IN_ALIGNMENT) if str(o).strip().lower() == "false"}

    def text_of(node) -> str | None:
        if isinstance(node, Literal):
            return str(node)
        for predicate in LABEL_PREDICATES:
            for value in graph.objects(node, predicate):
                return str(value)
        return None

    classes = {
        s for s in graph.subjects(RDF.type, OWL.Class) if isinstance(s, URIRef) and s != OWL.Thing
    }
    # Keep the ontology's own classes (its most common namespace) and every other class with a
    # label: imported vocabulary classes such as oboInOwl:ObsoleteClass or oboInOwl:Synonym have
    # none and are not matchable entities, while a labelled class in a second namespace (OMIM's
    # phenotypic series, http://www.omim.org/phenotypicSeries/) is a class of the ontology itself.
    namespaces = Counter(_namespace(str(c)) for c in classes)
    if namespaces:
        own = namespaces.most_common(1)[0][0]
        classes = {c for c in classes if _namespace(str(c)) == own
                   or any(graph.value(c, predicate) is not None for predicate in LABEL_PREDICATES)}
    classes = sorted(classes)
    labels = {c: _display(text_of(c) or _local_name(str(c))) for c in classes}

    entities: dict[str, Entity] = {}
    def synonyms_of(c, predicates) -> set[str]:
        out = set()
        for predicate in predicates:
            for obj in graph.objects(c, predicate):
                text = text_of(obj)
                if text:
                    out.add(_display(text))
        return out - {labels[c]}

    for c in classes:
        if skipped is not None and c in unused:
            skipped.add(str(c))
            continue
        exact = synonyms_of(c, EXACT_SYNONYM_PREDICATES)
        related = synonyms_of(c, RELATED_SYNONYM_PREDICATES)
        parents, part_of = [], []
        for sup in graph.objects(c, RDFS.subClassOf):
            if isinstance(sup, URIRef) and sup in labels:
                parents.append(labels[sup])
            elif isinstance(sup, BNode):
                prop = graph.value(sup, OWL.onProperty)
                filler = graph.value(sup, OWL.someValuesFrom)
                if prop is not None and "part_of" in str(prop).lower() and filler in labels:
                    part_of.append(labels[filler])
        for eq in graph.objects(c, OWL.equivalentClass):
            members = graph.value(eq, OWL.intersectionOf)
            if members is not None:
                parents.extend(labels[m] for m in Collection(graph, members)
                               if isinstance(m, URIRef) and m in labels and m != c)
        entities[str(c)] = Entity(
            uri=str(c),
            label=labels[c],
            synonyms=sorted(exact | related),
            parents=sorted(set(parents)),
            part_of=sorted(set(part_of)),
            exact_synonyms=sorted(exact),
        )
    return entities


def load_reference(path: str | Path) -> dict[str, set[str]]:
    """Parse an OAEI alignment file into ``{source_uri: {target_uri, ...}}`` (``=`` cells only)."""
    gold: dict[str, set[str]] = {}
    for cell in ET.parse(str(path)).getroot().iter():
        if not cell.tag.endswith("Cell"):
            continue
        fields = {child.tag.split("}")[-1]: child for child in cell}
        if "entity1" not in fields or "entity2" not in fields:
            continue
        relation = fields.get("relation")
        if relation is not None and (relation.text or "=").strip() != "=":
            continue
        source = fields["entity1"].attrib.get(f"{{{RDF_NS}}}resource")
        target = fields["entity2"].attrib.get(f"{{{RDF_NS}}}resource")
        if source and target:
            gold.setdefault(source, set()).add(target)
    return gold


def write_alignment(pairs: list[tuple[str, str, float]], path: str | Path) -> None:
    """Write ``(source, target, confidence)`` triples as an OAEI alignment RDF file.

    URIs are XML-escaped: page titles such as "Blood_&_Honor" keep a literal "&" in their URI.
    """
    quote = {'"': "&quot;"}
    cells = "\n".join(
        "<map>\n\t<Cell>\n"
        f'\t\t<entity1 rdf:resource="{escape(s, quote)}"/>\n'
        f'\t\t<entity2 rdf:resource="{escape(t, quote)}"/>\n'
        f'\t\t<measure rdf:datatype="xsd:float">{score:.4f}</measure>\n'
        "\t\t<relation>=</relation>\n"
        "\t</Cell>\n</map>"
        for s, t, score in pairs
    )
    Path(path).write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<rdf:RDF xmlns="http://knowledgeweb.semanticweb.org/heterogeneity/alignment"\n'
        '\t xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"\n'
        '\t xmlns:xsd="http://www.w3.org/2001/XMLSchema#">\n'
        "<Alignment>\n<xml>yes</xml>\n<level>0</level>\n<type>11</type>\n"
        f"{cells}\n</Alignment>\n</rdf:RDF>\n",
        encoding="utf-8",
    )
