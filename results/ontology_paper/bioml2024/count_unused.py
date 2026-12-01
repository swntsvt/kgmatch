"""Count the Bio-ML 2024 classes marked use_in_alignment=false, with the pipeline's own loader, and
check that the classes left are exactly the 2022 ones.

usage: venv/bin/python results/ontology_paper/bioml2024/count_unused.py    -> unused_classes.json
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from kgmatch.ontology import load_ontology  # noqa: E402
from kgmatch.pipeline import PRESETS  # noqa: E402

out = {}
for task in ("ncit-doid", "neoplas"):
    out[task] = {}
    for side in ("source", "target"):
        skipped = set()
        kept = load_ontology(PRESETS[f"{task}-2024"][side], skipped=skipped)
        old = load_ontology(PRESETS[task][side])
        out[task][side] = {"classes_2024": len(kept) + len(skipped), "unused": len(skipped), "kept": len(kept),
                           "kept_equal_2022": set(kept) == set(old)}
(HERE / "unused_classes.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
