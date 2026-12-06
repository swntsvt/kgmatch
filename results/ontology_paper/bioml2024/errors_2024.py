"""Ontology step 4's error attribution (step4/errors.py), applied to the frozen Bio-ML 2024 runs.

step4/errors.py assigns each test-split error of the 2022 runs to a stage. This script runs its
analyse() unchanged on the 2024 runs: it swaps in each run's own arguments (run_info.<run>.json)
and folder, rebuilds the state before the LLM (Phases 1-2, tuning, routing; embeddings from
.cache, no LLM calls), and keeps errors.py's checks that the routes and the test counts equal the
frozen run's. No sample is drawn and nothing is judged here; the paper's sampled judgements stay
on the 2022 runs (step4/manual_judgments.csv).

usage: errors_2024.py SCRATCH_DIR [TASK ...]   -> errors.json, cases.jsonl (in this folder)
"""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ONTO = HERE.parent
TASKS = ("ncit-doid", "neoplas", "omim-ordo", "pharm", "body")

work = Path(sys.argv[1])
tasks = tuple(sys.argv[2:]) or TASKS
sys.argv = sys.argv[:2]  # errors.py reads its scratch folder from argv[1] when imported
_spec = importlib.util.spec_from_file_location("step4_errors", ONTO / "step4" / "errors.py")
errors = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(errors)

runs = {}
for task in tasks:
    args = json.loads((ONTO / f"run_info.{task}-2024.json").read_text())["args"]
    i = args.index("--out")
    assert (errors.KGM / args[i + 1]).resolve() == (HERE / task).resolve(), (task, args[i + 1])
    runs[task] = {"args": args[:i] + args[i + 2:]}
errors.CONFIG = {"common_args": [], "runs": runs}
errors.RESULTS = HERE  # analyse() reads RESULTS / task: the 2024 run folders

if __name__ == "__main__":
    out, all_cases = {}, []
    for task in tasks:
        out[task], cases = errors.analyse(task)
        all_cases += cases
        print(f"== {task}: test tp {out[task]['test']['tp']} / predicted {out[task]['test']['predicted']} / "
              f"reference {out[task]['test']['reference']}, F1 {out[task]['test']['f1']:.4f}", flush=True)
        for c, v in out[task]["causes"].items():
            print(f"  {c:<15} FN {v['fn']:>5}  FP {v['fp']:>5}  gain {v['gain']:+.4f}", flush=True)
    (HERE / "errors.json").write_text(json.dumps(out, indent=1))
    with open(HERE / "cases.jsonl", "w") as fh:
        for c in all_cases:
            fh.write(json.dumps(c) + "\n")
