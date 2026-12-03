"""Convert Bio-ML equivalence tasks from the Zenodo release to the layout the pipeline reads.

The 2022 Bio-ML data came from OAEI's MELT test-data repository, one folder per task with
source.rdf, target.rdf, reference.rdf (the 70% test mappings) and input.rdf (the 30% training
mappings, used as the validation split). The 2023 and 2024 editions are only on Zenodo
(2024: record 13119437), as two OWL files plus refs_equiv/{train,test}.tsv per task. This
writes the same four files from them, with no change to the content:
  source.rdf, target.rdf   copies of the two ontologies (RDF/XML)
  reference.rdf            refs_equiv/test.tsv as an OAEI alignment
  input.rdf                refs_equiv/train.tsv as an OAEI alignment
and provenance.json (the input files' sizes and MD5s). Checks: every TSV row becomes one cell,
the alignments read back to the same pairs, and every mapped class is a class of its ontology.

usage: bioml_zenodo_to_melt.py ZENODO_DIR OUT_ROOT [TASK ...]
  ZENODO_DIR  the extracted release, holding one folder per task (ncit-doid/, snomed-ncit.neoplas/, ...)
  OUT_ROOT    e.g. $KGMATCH_DATA_ROOT/oaei.webdatacommons.org/bio-ml-equiv-supervised/2024
  TASK        Zenodo folder names to convert (default: all of TASKS); a converted task is never overwritten
"""
import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kgmatch.ontology import load_ontology, load_reference, write_alignment  # noqa: E402

# Zenodo folder -> (MELT folder name as in 2022, source ontology, target ontology)
TASKS = {
    "ncit-doid": ("ncit-doid", "ncit.owl", "doid.owl"),
    "snomed-ncit.neoplas": ("snomed.neoplas-ncit.neoplas", "snomed.neoplas.owl", "ncit.neoplas.owl"),
    # the other three equivalence tasks (added 2026-12-03, results/ontology_paper/bioml_more_plan.md)
    "omim-ordo": ("omim-ordo", "omim.owl", "ordo.owl"),
    "snomed-fma.body": ("snomed.body-fma.body", "snomed.body.owl", "fma.body.owl"),
    "snomed-ncit.pharm": ("snomed.pharm-ncit.pharm", "snomed.pharm.owl", "ncit.pharm.owl"),
}


def md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_tsv(path: Path) -> list[tuple[str, str, float]]:
    with open(path, newline="") as fh:
        rows = csv.reader(fh, delimiter="\t")
        assert next(rows)[:2] == ["SrcEntity", "TgtEntity"], path
        return [(s, t, float(score)) for s, t, score in rows]


def convert(zenodo: Path, out_root: Path, only: list[str] | None = None) -> dict:
    unknown = set(only or []) - set(TASKS)
    assert not unknown, f"unknown tasks: {sorted(unknown)}"
    report = {}
    for zdir, (name, src, tgt) in TASKS.items():
        if only and zdir not in only:
            continue
        task_in, task_out = zenodo / zdir, out_root / name
        task_out.mkdir(parents=True, exist_ok=False)  # never overwrite a converted task
        shutil.copyfile(task_in / src, task_out / "source.rdf")
        shutil.copyfile(task_in / tgt, task_out / "target.rdf")
        sources, targets = load_ontology(task_out / "source.rdf"), load_ontology(task_out / "target.rdf")
        counts = {"source_classes": len(sources), "target_classes": len(targets)}
        for tsv, rdf in (("test.tsv", "reference.rdf"), ("train.tsv", "input.rdf")):
            rows = read_tsv(task_in / "refs_equiv" / tsv)
            assert len({(s, t) for s, t, _ in rows}) == len(rows), f"duplicate pairs in {tsv}"
            assert all(s in sources and t in targets for s, t, _ in rows), f"unknown class in {tsv}"
            write_alignment(rows, task_out / rdf)
            back = {(s, t) for s, ts in load_reference(task_out / rdf).items() for t in ts}
            assert back == {(s, t) for s, t, _ in rows}, f"{rdf} does not read back to {tsv}"
            counts[rdf] = len(rows)
        inputs = [task_in / src, task_in / tgt, task_in / "refs_equiv" / "test.tsv", task_in / "refs_equiv" / "train.tsv"]
        provenance = {"converted_from": str(task_in), "by": "scripts/bioml_zenodo_to_melt.py", **counts,
                      "inputs": {str(p.relative_to(zenodo)): {"bytes": p.stat().st_size, "md5": md5(p)} for p in inputs}}
        (task_out / "provenance.json").write_text(json.dumps(provenance, indent=1))
        report[name] = counts
    return report


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    print(json.dumps(convert(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:] or None), indent=1))
