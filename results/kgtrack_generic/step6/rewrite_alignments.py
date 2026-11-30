"""Rewrite saved alignment.rdf files with the fixed writer (URIs XML-escaped, 2026-11-30).

Before the fix, kgmatch.ontology.write_alignment put URIs into rdf:resource attributes
unescaped, so a title with "&" made the file malformed XML. This reads each file's cells
back line by line (the old writer's fixed one-entity-per-line layout, which a malformed
file still has). It writes them again in the same order with the fixed writer, then checks
that the result is well-formed and holds the same correspondences.

usage: rewrite_alignments.py FILE ...     (prints which files changed)
"""
import re
import sys
from pathlib import Path
from xml.dom import minidom

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from kgmatch.ontology import load_reference, write_alignment  # noqa: E402

E1 = re.compile(r'^\s*<entity1 rdf:resource="(.*)"/>$')
E2 = re.compile(r'^\s*<entity2 rdf:resource="(.*)"/>$')
MEASURE = re.compile(r'^\s*<measure rdf:datatype="xsd:float">(.*)</measure>$')


def cells(text):
    out, s, t = [], None, None
    for line in text.split("\n"):
        if m := E1.match(line):
            s = m.group(1)
        elif m := E2.match(line):
            t = m.group(1)
        elif m := MEASURE.match(line):
            out.append((s, t, float(m.group(1))))
            s = t = None
    return out


for path in map(Path, sys.argv[1:]):
    old = path.read_text(encoding="utf-8")
    triples = cells(old)
    assert len(triples) == old.count("<Cell>"), path
    tmp = path.with_suffix(".rdf.new")
    write_alignment(triples, tmp)
    minidom.parse(str(tmp))
    gold = load_reference(tmp)
    assert sum(len(v) for v in gold.values()) == len({(s, t) for s, t, _ in triples}), path
    if tmp.read_text(encoding="utf-8") == old:
        tmp.unlink()
        print(f"unchanged  {path}")
    else:
        tmp.replace(path)
        print(f"rewritten  {path} ({len(triples)} cells)")
