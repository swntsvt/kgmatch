# kgmatch's Bio-ML scorer against DeepOnto, the official evaluator (2026-12-01)

**What was compared:**
- **DeepOnto:** `deeponto.align.oaei.matching_eval` from DeepOnto 0.9.3, Bio-ML's global
  matching evaluation for the semi-supervised setting. It:
  - scores against `refs_equiv/test.tsv`;
  - ignores `train.tsv`, removing it from both the predictions and the reference;
  - drops every prediction that involves a class annotated `use_in_alignment = false`.
    These classes come from `get_ignored_class_index` on both ontologies, loaded with
    DeepOnto's own OWLAPI loader.
- **kgmatch:** `benchmark_scores` in `kgmatch/pipeline.py`, which produces each run's
  `metrics.json` "benchmark" figures.

**How it was run:**
- `compare.py` (`comparison.json`), in the repo venv (`requirements.txt`), with
  `JAVA_HOME` set to Homebrew's OpenJDK 17.
- The reference TSVs are Zenodo's. Their pairs equal the 2022 files' pairs, which the
  script checks.
- DeepOnto rounds to 3 decimals, so the counts are compared too, taken from DeepOnto's
  own mapping objects.

## 2022: identical on every run

| Run | Task | Predictions | DeepOnto P / R / F1 | kgmatch P / R / F1 | Same counts |
|---|---|---:|---|---|---|
| first (hand-written) | NCIt → DOID | 4,356 | 0.952 / 0.898 / 0.924 | 0.952 / 0.898 / 0.924 | yes |
| | neoplasms | 3,862 | 0.728 / 0.801 / 0.763 | 0.728 / 0.801 / 0.763 | yes |
| frozen (paper) | NCIt → DOID | 4,334 | 0.951 / 0.891 / 0.920 | 0.951 / 0.891 / 0.920 | yes |
| | neoplasms | 4,093 | 0.696 / 0.824 / 0.754 | 0.696 / 0.824 / 0.754 | yes |
| no examples (ablation) | NCIt → DOID | 4,336 | 0.955 / 0.892 / 0.922 | 0.955 / 0.892 / 0.922 | yes |
| | neoplasms | 3,849 | 0.727 / 0.801 / 0.762 | 0.727 / 0.801 / 0.762 | yes |

- **Every count agrees:** true positives, scored predictions and reference size.
- **What the paper can say:** the Bio-ML figures were checked against DeepOnto 0.9.3's
  official evaluation and agree exactly.
- **Why there is no difference:** the 2022 files have no `use_in_alignment` annotation, so
  no class is ignored.

## 2024: the ignored classes

DeepOnto's evaluation removes predictions that involve a class marked
`use_in_alignment = false`. kgmatch's scorer has no such filter. In the 2024 files, the
marked classes are **exactly the classes added in 2023**:

| Task | Marked classes, source | Marked classes, target |
|---|---:|---:|
| NCIt → DOID | 8,927 | 17 |
| Neoplasms | 11,700 | 6,291 |

So the scored task is the same set of classes as in 2022. The added classes are context
only.

**A scorer check on the 2024 dry run.** The dry run covers Phases 1–2 with the LLM off, so
these are not results:

| Task | Predictions involving ignored classes | DeepOnto F1 | kgmatch F1 | kgmatch F1, ignored classes removed |
|---|---:|---:|---:|---:|
| NCIt → DOID | 46 of 4,126 | 0.886 | 0.879 | 0.886 (same counts) |
| Neoplasms | 778 of 4,012 | 0.772 | 0.669 | 0.772 (same counts) |

With the filter, kgmatch's scorer equals DeepOnto again.

## What this meant for the 2024 runs (the change below was approved and made)

**1. Scoring.**
- **The fix:** `bioml2024/analyse.py` and the 2024 figures must drop the ignored classes, as
  the official evaluation does.
- **What it corrects:** the plan expected 2024 coverage to fall to 15% and the
  partial-reference effect to grow. That is wrong under the official protocol, because
  the new classes are never scored.

**2. The pipeline.** It treats the ignored classes as ordinary sources and candidate
targets.
- **Wasted LLM time.** In the dry run about 5,050 of the 14,027 close calls are for
  ignored source classes: 3,198 on NCIt → DOID and 1,854 on neoplasms. That is about 2.4
  hours of LLM time, and the evaluation would then discard those answers.
- **Distorted tuning.** Validation counts them as unmapped, which distorts tuning. It
  caused most of the neoplasms anchor-gate failure: 200 of the 249 "unmapped" matches were
  ignored classes.
- **Lost predictions.** An ignored target class can take a source's prediction. The
  evaluation then drops that prediction, so a possible match is lost.

**With the ignored classes left out** (checked with the pipeline's own functions):
- **NCIt → DOID 2024 is exactly the 2022 task:** the same 6,835 → 8,448 classes, labels,
  synonyms and validation split (2,045), and the same anchor gates (exact label 767 @
  0.990). Only the hierarchy context from the added classes differs.
- **Neoplasms 2024 has the 2022 classes,** but the SNOMED labels carry the semantic tag.
  - Exact label finds 0 matches.
  - Exact synonym is at 0.928 (583 matches), below 0.97.
  - So it still has no anchors. That is a separate issue: any fix would be a rule chosen
    on 2024 data, so only a labelled ablation.

**The change (approved and made 2026-12-01, tag `ontology-paper-v1-bioml2024-r2`):**
- **What it does:** the pipeline honours `use_in_alignment = false`. Marked classes are
  dropped as sources and as candidate targets after loading. They stay as superclass
  labels, which is context.
- **Why it isn't post-hoc:** it follows the benchmark's own definition of the task and
  uses no test labels.
- **What doesn't change:** the 2022 and Anatomy runs. Their files mark no class, and
  every loaded entity is identical.
- **On the new 2024 dry run,** no prediction involves an ignored class, and DeepOnto and
  kgmatch agree exactly:
  - NCIt → DOID: 0.933 / 0.863 / 0.897;
  - neoplasms: 0.797 / 0.743 / 0.769.

  These are Phases 1–2 with the LLM off, so they are not results.
- **On the frozen 2024 runs (2026-12-02),** again no prediction involves an ignored class,
  and DeepOnto and kgmatch agree exactly:
  - NCIt → DOID: 0.952 / 0.892 / 0.921 (4,346 predictions);
  - neoplasms: 0.670 / 0.822 / 0.738 (4,205 predictions).

## The three added 2024 tasks (2026-12-04): identical

These are the runs of `../bioml_more_plan.md`. DeepOnto's ignored classes were dropped
before the runs, as for the other 2024 runs, so no prediction involves one.

| Task | Predictions | DeepOnto P / R / F1 | kgmatch P / R / F1 | Same counts |
|---|---:|---|---|---|
| OMIM → ORDO | 2,784 | 0.878 / 0.681 / 0.767 | 0.878 / 0.681 / 0.767 | yes |
| SNOMED → NCIt, pharm | 5,088 | 0.731 / 0.691 / 0.711 | 0.731 / 0.691 / 0.711 | yes |
| SNOMED → FMA, body | 12,334 | 0.395 / 0.821 / 0.533 | 0.395 / 0.821 / 0.533 | yes |

The eight earlier entries of `comparison.json` were unchanged when it was rewritten.

## Not covered

**Local ranking (MRR, Hits@k on `test.cands.tsv`)** is Bio-ML's second protocol. It needs
kgmatch to rank the 100 given candidates per class, which the pipeline does not output.
It is not part of this check.
