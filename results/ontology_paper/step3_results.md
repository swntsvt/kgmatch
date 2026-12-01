# Ontology pipeline, step 3: frozen runs on Bio-ML

Both runs used the frozen settings in `configs/ontology_paper.json` (tag `ontology-paper-v1`,
commit 13a30c0, a clean tree):
- placeholder prompt text;
- the neutral "ignore" line;
- three of each task's own solved examples;
- generic string rules;
- BioLORD-2023;
- gemma4:26b, digest 5571076f…, on Ollama 0.40.16.

`scripts/run_ontology_paper.sh` started them on 2026-11-30:

| Run | Started | Minutes | Exit |
|---|---|---:|---:|
| NCIt → DOID | 11:44 | 65.0 | 0 |
| SNOMED CT → NCIt neoplasms | 12:49 | 121.7 | 0 |

Each run's provenance is in `run_info.<run>.json`. Intervals and differences come from
`step3/analyse.py` (`step3/analysis.json`), which resamples source classes 1,000 times
(seed 0). Its point estimates equal the runs' own `metrics.json`.

## Test results (our protocol)

Test split only, scored against the test reference (Bio-ML's `reference.rdf`):

| Task | Matcher | Precision | Recall | F1 | Accuracy |
|---|---|---:|---:|---:|---:|
| NCIt → DOID | Phase 1 only | 0.950 | 0.834 | 0.888 | 0.848 |
| | Phase 1 + 2 | 0.951 | 0.860 | 0.903 | 0.874 |
| | **Phase 1 + 2 + 3** | 0.965 | 0.889 | **0.925** (0.918–0.932) | **0.903** (0.893–0.914) |
| | Phase 1 + 2 + 3, greedy 1:1 | 0.963 | 0.888 | 0.924 | 0.902 |
| Neoplasms | Phase 1 only | 0.888 | 0.759 | **0.818** | 0.860 |
| | Phase 1 + 2 | 0.904 | 0.729 | 0.807 | 0.826 |
| | Phase 1 + 2 + 3 | 0.763 | 0.796 | 0.779 (0.767–0.791) | **0.902** (0.890–0.914) |

The Phase 1 and Phase 1 + 2 rows equal the first runs' to three decimals:
- **Neoplasms:** the generic string rules changed no route.
- **NCIt → DOID:** they moved a single test source from the anchors to the LLM. "Adult
  Astrocytic Tumor" lost its UK-spelling anchor, and the LLM then picked the same target.

## Benchmark protocol (Bio-ML semi-supervised)

Every predicted pair is scored and the training mappings are ignored. *Ref. sources only*
keeps predictions whose source is in the test reference.

| Task | Matcher | Precision | Recall | F1 | F1, ref. sources only |
|---|---|---:|---:|---:|---:|
| NCIt → DOID | Phase 1 + 2 + 3 | 0.951 | 0.891 | **0.920** (0.913–0.927) | 0.941 (0.934–0.947) |
| Neoplasms | Phase 1 only | 0.853 | 0.781 | **0.815** | 0.862 |
| | Phase 1 + 2 + 3 | 0.696 | 0.824 | 0.754 (0.741–0.767) | **0.893** (0.883–0.904) |

**Against the published results** (README, "Comparison with published results"):
- **NCIt → DOID:** 0.920 is above every official Bio-ML entry. The best are BioGITOM
  0.913 (2024) and Matcha-DL 0.871 (2022). It is below MILA's paper result of 0.947, which
  uses a 70B LLM (ref. sources only: 0.941 against 0.947).
- **Neoplasms:** the full pipeline (0.754) is level with the best 2022 entry, Matcha-DL
  0.748, which is inside its interval. Phase 1 alone (0.815) is above every official entry.
  With ref. sources only, the full pipeline equals MILA's paper result (0.893).

## Frozen against the first runs

The first runs (`results/<task>/`) used the hand-written text, the fixed "ignore" line, no
solved examples and the curated string rules. The encoder was the same. Paired differences,
frozen minus first:

| Task | Metric | First | Frozen | Difference (95% interval) |
|---|---|---:|---:|---|
| NCIt → DOID | test F1 | 0.928 | 0.925 | −0.003 (−0.007 to +0.001) |
| | accuracy | 0.910 | 0.903 | −0.006 (−0.013 to −0.001) |
| | benchmark F1 | 0.924 | 0.920 | −0.004 (−0.008 to 0.000) |
| | benchmark F1, ref. sources | 0.944 | 0.941 | −0.003 (−0.007 to 0.000) |
| Neoplasms | test F1 | 0.783 | 0.779 | −0.004 (−0.011 to +0.003) |
| | accuracy | 0.879 | 0.902 | **+0.024** (+0.015 to +0.032) |
| | benchmark F1 | 0.763 | 0.754 | **−0.009** (−0.016 to −0.002) |
| | benchmark F1, ref. sources | 0.879 | 0.893 | **+0.014** (+0.009 to +0.019) |

**What the comparison shows:**
- **NCIt → DOID:** the generic settings lose at most 0.6 points against the hand-written
  ones, on every metric.
- **Neoplasms:** the frozen run is better on reference sources (accuracy +2.4, ref.-sources
  F1 +1.4). It is worse under the full benchmark protocol (−0.9), as step 2 warned.

## "None" answers on close calls

How often the LLM answers "none", from each run's `llm_decisions.jsonl`. A source has a
reference target when it is in the test reference (test) or in the training mappings
(validation).

| Task | Close calls | Asked | First | Frozen |
|---|---|---:|---:|---:|
| NCIt → DOID | test, with reference target | 1,180 | 15.8% | 16.5% |
| | test, without | 811 | 83.1% | 83.1% |
| | validation, with | 495 | 17.2% | 17.0% |
| | validation, without | 357 | 81.2% | 82.4% |
| Neoplasms | test, with reference target | 1,177 | 17.3% | 12.5% |
| | test, without | 2,003 | 74.7% | 68.6% |
| | validation, with | 428 | 12.6% | 9.8% |
| | validation, without | 818 | 75.6% | 70.5% |

**The neoplasms trade-off on test:**
- **Sources with a reference target:** 57 fewer "none" answers (204 → 147), which is where
  the accuracy gain comes from.
- **Sources without one:** 121 fewer (1,496 → 1,375). Under the benchmark protocol each of
  those predictions is a false positive, so precision falls from 0.728 to 0.696.

The validation close calls without a reference target, which step 2 could not score, show
the same drop (75.6% → 70.5%). On NCIt → DOID the rates hardly move.

**A limit of this comparison:** the first and frozen runs differ in three prompt settings,
not only the solved examples. Step 2's validation questions separate them, one step at a
time:

| Task | Step | Accuracy | "None" answers |
|---|---|---:|---:|
| Neoplasms | hand-written text → placeholder | −3.3 | 12.5% → 14.6% |
| | fixed → neutral "ignore" line | +0.5 | 14.6% → 15.1% |
| | no examples → own examples | +5.0 | 15.1% → 9.6% |
| NCIt → DOID | hand-written text → placeholder | +2.2 | 16.9% → 14.8% |
| | fixed → neutral "ignore" line | −0.2 | 14.8% → 15.2% |
| | no examples → own examples | −2.2 | 15.2% → 16.7% |

On both tasks the text and the examples pull in opposite directions:
- **NCIt → DOID:** they cancel, as on test.
- **Neoplasms:** the examples win, and they drive the fall in "none" answers, partly offset
  by the plainer text.

**The ablation** (`ablation_no_demos/results.md`, labelled, run afterwards) reran the
frozen settings with `--demos none`:
- **On neoplasms the examples alone account for the change above:** +0.026 accuracy,
  −0.008 benchmark F1 and +0.015 on reference sources.
- **On NCIt → DOID they change nothing on test.**
- **The text and "ignore" line move no test metric by more than 0.6 points** on either
  task. Their roughly 2-point validation effects above did not hold on test.

## Open for the paper

- **How to report neoplasms: decided 2026-12-01 as a finding about partial references**
  (`neoplasms_reporting.md`). Under the benchmark protocol Phase 1 alone (0.815) beats the
  full pipeline (0.754), because only 31% of the SNOMED classes have a mapping:
  - 889 of the full pipeline's 960 false positives are predictions for classes with no
    mapping;
  - on reference classes the full pipeline is 97.6% precise.

  The method stays frozen, with no routing change after test. The official score stays
  the reported one.
- **Anatomy** (step 5, appendix): done. See `step5_anatomy.md`.

## Cost

About 6,350 new close-call answers plus the NCIt → DOID 1:1 tiebreaks (78 judged by the
LLM), 3 h 7 min in all. That is about 1.8 s per answer with 4 parallel requests; the solved
examples make every prompt longer.
