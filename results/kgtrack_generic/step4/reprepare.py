"""Step 4 ablations that need the prepare stage again: no dense scores, other hub cuts. No LLM.

usage: reprepare.py nodense | hub250 | hub4000     (states and route checks go to results/kgtrack_ablation/<variant>/)
"""
import sys
from pathlib import Path

KGM = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(KGM))
import kgmatch.kg_pairs as kp  # noqa: E402
from kgmatch import kgtrack  # noqa: E402

variant = sys.argv[1]
out = KGM / "results/kgtrack_ablation" / variant
extra = ["--no-dense", *kgtrack.discover_pairs()] if variant == "nodense" else []
if variant.startswith("hub"):
    kp.HUB_IN_LINKS = int(variant[3:])
args = kgtrack.parse_args(["--stage", "prepare", "--out", str(out), *extra])
kgtrack.stage_prepare(args)
kgtrack.stage_route(args)
print(f"REPREPARE DONE {variant} (hub cut {kp.HUB_IN_LINKS})", flush=True)
