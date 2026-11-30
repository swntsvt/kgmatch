"""Copy alignment.rdf files with their entity URIs XML-escaped, for MELT.

kgmatch's write_alignment (ontology.py) writes URIs into rdf:resource attributes unescaped, so
a page title with "&" (e.g. "Blood_&_Honor") makes the file malformed XML. This writes a fixed
copy of every file: each `<entity1|2 rdf:resource="..."/>` line is re-escaped; nothing else
changes.

usage: escape_alignments.py OUT_DIR RUN_NAME=RUN_DIR ...
"""
import re
import sys
from pathlib import Path
from xml.dom import minidom
from xml.sax.saxutils import escape

ENTITY = re.compile(r'^(\s*<entity[12] rdf:resource=")(.*)("/>)$')
out_root = Path(sys.argv[1])
for arg in sys.argv[2:]:
    name, run = arg.split("=", 1)
    for src in sorted(Path(run).glob("*/alignment.rdf")):
        lines, fixed = [], 0
        for line in src.read_text(encoding="utf-8").split("\n"):
            m = ENTITY.match(line)
            if m:
                new = m.group(1) + escape(m.group(2), {'"': "&quot;"}) + m.group(3)
                fixed += new != line
                line = new
            lines.append(line)
        dst = out_root / name / src.parent.name / "alignment.rdf"
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text("\n".join(lines), encoding="utf-8")
        minidom.parse(str(dst))  # must now be well-formed
        print(f"{name}/{src.parent.name}: {fixed} URIs escaped")
