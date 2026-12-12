"""Render the exact prompt templates of the frozen runs for Online Resource 2 (generated/prompt_*.txt).

Each prompt is built by the same functions the runs used, with the frozen settings, so the text
cannot drift from the code. The entities are illustrative (named in each file's first line); in the
runs, the solved examples are three validation close calls of the task itself.

usage: <kgmatch>/venv/bin/python make_prompts.py
"""
import os
import sys
from pathlib import Path

PAPER = Path(__file__).resolve().parent
# The code and result files live in the kgmatch repository; KGMATCH_REPO overrides the default.
REPO = Path(os.environ.get("KGMATCH_REPO", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(REPO))
from kgmatch import kg_llm  # noqa: E402
from kgmatch.onto_text import GENERIC_QUALIFIERS  # noqa: E402
from kgmatch.ontology import Entity  # noqa: E402
from kgmatch.phase3_llm import build_prompt, build_tiebreak_prompt, system_prompt  # noqa: E402

OUT = PAPER / "generated"
SRC, TGT = "the source ontology", "the target ontology"  # --prompt-text placeholder


def e(label, synonyms=(), parents=(), part_of=()):
    return Entity(label, label, list(synonyms), list(parents), list(part_of))


def ontology():
    source = e("Fibrous hamartoma", parents=["Hamartoma"])
    cands = [e("Fibrous Hamartoma of Infancy", ["Fibrous Hamartoma"], ["Hamartoma"]),
             e("Hamartoma", parents=["Benign Neoplasm"]),
             e("Fibroma", parents=["Benign Fibrous Neoplasm"])]
    demo = (e("Fibroadenoma of breast", parents=["Fibroadenoma"]),
            [e("Breast Fibroadenoma", ["Fibroadenoma of the Breast"], ["Fibroadenoma"]), e("Adenoma")], 1)
    system = system_prompt(None, biomedical=False)
    prompt = build_prompt(source, cands, SRC, TGT, qualifiers=GENERIC_QUALIFIERS, ignore="neutral", demos=[demo])
    tie = build_tiebreak_prompt(e("Lip Neoplasm"), [e("Neoplasm of lip"), e("Neoplasm of upper lip")], SRC, TGT,
                                qualifiers=GENERIC_QUALIFIERS, ignore="neutral")
    (OUT / "prompt_ontology.txt").write_text(
        "Illustrative entities; one solved example shown (the runs use three).\n\n"
        f"[system]\n{system}\n\n[user]\n{prompt}\n")
    (OUT / "prompt_tiebreak.txt").write_text(
        "Illustrative entities.\n\n" f"[system]\n{system}\n\n[user]\n{tie}\n")


def kg():
    # --prompt-text names: the wikis are named only by their addresses, no description or topic
    cfg = {"examples": kg_llm.LOOKALIKES, "qual_example": kg_llm.QUALIFIER_EXAMPLE, "extra_rules": "",
           "franchise": None, "source_desc": "the Memory Alpha wiki", "source_short": "Memory Alpha",
           "target_desc": "the Memory Beta wiki", "target_short": "Memory Beta"}
    desc = {
        "s": kg_llm.describe_page(e("Utah", parents=["state"]), "Utah was a state of the United States of America."),
        "c1": kg_llm.describe_page(e("Utah"), "Utah may refer to:"),
        "c2": kg_llm.describe_page(e("Utah (State)", parents=["Location"]), "Utah was a state in North America."),
        "d": kg_llm.describe_page(e("Bound", parents=["episode"]), "\"Bound\" was the fourteenth episode of the fourth season."),
        "d1": kg_llm.describe_page(e("Bound (episode)", parents=["Episode"]), "Bound is an episode of Star Trek: Enterprise."),
        "d2": kg_llm.describe_page(e("Bound"), "Bound may refer to:"),
    }
    demos = [{"source": "d", "candidates": ["d1", "d2"], "answer": 1}]
    prompt = kg_llm.instance_prompt(cfg, demos, "s", ["c1", "c2"], desc)
    (OUT / "prompt_kg.txt").write_text(
        "Illustrative pages; one solved example shown (the runs use three).\n\n"
        f"[system]\n{kg_llm.system_prompt(cfg)}\n\n[user]\n{prompt}\n")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    ontology()
    kg()
    print("wrote", ", ".join(sorted(p.name for p in OUT.glob("prompt_*.txt"))))
