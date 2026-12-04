# The frozen settings on the other three Bio-ML 2024 equivalence tasks (results)

The runs were `scripts/run_ontology_paper.sh omim-ordo-2024 pharm-2024 body-2024`, started
2026-12-03 at 23:21 IST and finished 2026-12-04 at 10:00. All three exited with code 0.

| Run | Time | Close calls | LLM time per close call |
|---|---:|---:|---:|
| omim-ordo-2024 | 203.6 min | 7,988, plus 241 1:1 tiebreaks | 1.49 s |
| pharm-2024 | 123.3 min | 5,107 | 1.44 s |
| body-2024 | 312.2 min | 10,839 | 1.71 s |

- **Code:** tag `ontology-paper-v1-bioml-more` (622a56b), with no uncommitted changes.
- **Model:** gemma4:26b, digest 5571076f…, with the frozen `common_args` of
  `configs/ontology_paper.json`.
- **Provenance:** `run_info.<run>.json`.
- **Scoring:** `bioml2024/analyse_more.py`, which writes `bioml2024/analysis_more.json`.
- **Official evaluator:** `deeponto_check/compare.py`.
- **Plan:** `bioml_more_plan.md`, committed before any answer was seen. Its reporting rules
  apply: all three tasks are reported, and nothing is changed after these results.
- **Dry run:** `bioml_more_dryrun.md`.

## Scores

These are Bio-ML's semi-supervised global matching scores: every prediction is scored and
the training mappings are ignored. The intervals come from 1,000 bootstrap resamples of
source classes.

| Task | P | R | F1 (95% interval) | F1, reference sources only | Test F1 (our protocol) | Accuracy |
|---|---:|---:|---|---:|---:|---:|
| OMIM → ORDO | 0.878 | 0.681 | **0.767** (0.753–0.781) | 0.802 | 0.780 | 0.684 |
| SNOMED → NCIt, pharm | 0.731 | 0.691 | **0.711** (0.699–0.722) | 0.816 | 0.737 | 0.711 |
| SNOMED → FMA, body | 0.395 | 0.821 | **0.533** (0.524–0.542) | 0.897 | 0.599 | 0.942 |

**DeepOnto agrees exactly** on all three runs: the same true positives, scored predictions and
reference size. No prediction involves an ignored (`use_in_alignment = false`) class
(`deeponto_check/results.md`).

**By phase** (benchmark P / R / F1, from each run's `metrics.json`):

| Task | Phase 1 alone | Phases 1–2 | Full pipeline |
|---|---|---|---|
| OMIM → ORDO | 0.902 / 0.449 / 0.599 | 0.790 / 0.600 / 0.682 | 0.878 / 0.681 / **0.767** |
| pharm | 0.945 / 0.619 / 0.748 | 0.700 / 0.854 / 0.769 | 0.731 / 0.691 / **0.711** |
| body | 0.971 / 0.749 / **0.846** | 0.970 / 0.746 / 0.843 | 0.395 / 0.821 / 0.533 |

On reference sources only, the full pipeline is the best of the three phases on OMIM (0.802)
and body (0.897). On pharm, Phases 1–2 do best (0.916, against 0.816).

## Against published results (2024, semi-supervised)

| Task | kgmatch | Best official 2024 entry | Matcha-DL (MILA paper) | MILA (paper) |
|---|---|---|---|---|
| OMIM → ORDO | 0.878 / 0.681 / 0.767 | BioGITOM 0.951 / 0.773 / 0.853 | 0.745 / 0.732 / 0.738 | 0.874 / 0.784 / 0.827 |
| pharm | 0.731 / 0.691 / 0.711 | HybridOM 0.884 / 0.886 / 0.885 | 0.903 / 0.872 / 0.888 | 0.979 / 0.764 / 0.858 |
| body | 0.395 / 0.821 / 0.533 | BioGITOM 0.962 / 0.886 / 0.923 | 0.959 / 0.825 / 0.887 | 0.967 / 0.815 / 0.884 |

**Sources:**
- **Official entries:** the Bio-ML 2024 results pages
  (`https://krr-oxford.github.io/OAEI-Bio-ML/2024/results/equiv_match/{OMIM-ORDO,SNOMED-NCIT_Pharm,SNOMED-FMA_Body}.html`),
  semi-supervised columns, read 2026-12-04. Nine systems are listed on each page.
- **Matcha-DL and MILA:** the semi-supervised Tables 3 and 4 of MILA (arXiv 2501.11441v2),
  read word for word 2026-12-04. The official rows printed there equal the official pages.
- **GenOM (note only):** it reports only the unsupervised setting (its Table 6, Qwen2.5-32B):
  - OMIM → ORDO 0.834 / 0.643 / 0.726;
  - pharm 0.957 / 0.622 / 0.754;
  - body 0.902 / 0.674 / 0.771.

  MILA's unsupervised figures are 0.831, 0.864 and 0.894 F1.

**Rank among the nine official 2024 entries:**
- **OMIM → ORDO:** second, behind BioGITOM. The next entry is LogMapBio at 0.703. kgmatch is
  also above Matcha-DL in the MILA paper, and below MILA.
- **pharm:** below all nine; the lowest, BERTMapLt, has 0.718.
- **body:** eighth, above LogMap (0.511) and BioSTransMatch (0.464).

## What happened on each task

**OMIM → ORDO: the LLM does the work.**
- **No anchor tier passes its gate.** Exact label reaches 210 validation matches at 0.952,
  against the 0.97 gate. So 83% of the sources are close calls (7,988 of 9,642).
- **The LLM lifts F1 from 0.599 (Phase 1) to 0.767.** Recall rises from 0.449 to 0.681, and
  precision moves from 0.902 to 0.878.
- **"None" answers:** 25% on test close calls with a reference target, and 90% on those
  without one.
- **The 1:1 filter is on** (validation F1 0.692 with it, 0.557 without). The LLM judged 241
  contested targets: it kept the most confident source 165 times, picked another 24 times, and
  dropped all 52 times.
- **Prompt context:** OMIM classes have no superclass, so the prompt shows a label and
  synonyms only. ORDO's synonyms (`efo:alternative_term`, read since 4b) feed the candidates
  and the text.

**pharm: the LLM refuses "product containing X" = "X".**
- **The anchor tier:** the SNOMED semantic tag switches off both label tiers, as on neoplasms
  2024. Exact synonym passes (1,061 validation matches at 0.993) and anchors 3,522 sources.
- **The refusals:** on test close calls with a reference target, the LLM answers "none" 1,089
  times out of 1,492 (73%). 1,042 of these 1,089 sources are "Product containing X (medicinal
  product)" classes whose reference target is NCIt's "X". The LLM's reasons say a product is
  not its active substance. Bio-ML's reference counts the two as equivalent.
- **These classes are common:** 1,340 of the 3,989 test reference sources are "Product
  containing" classes.
- **The effect:** recall falls from 0.854 after Phase 2 to 0.691. This is the plan's
  granularity risk, and GenOM's false-negative example. GenOM's unsupervised recall on this
  task is similar, at 0.622.

**body: the LLM maps SNOMED's "Entire X" classes too.**
- **Anchor tiers:** exact synonym (1,343 @ 0.981) and synonym variant (100 @ 0.990) pass. The
  label tiers are off because of the semantic tag.
- **Precision collapses.** Benchmark precision falls from 0.970 after Phase 2 to 0.395. 6,333
  predictions are for source classes with no mapping:
  - 4,778 of them are "Entire X" classes and 912 are "Structure of X" classes;
  - 4,345 predict an FMA class that the reference already maps from another SNOMED class.
- **Why:** SNOMED models a body part twice, as "Structure of X" and "Entire X". The reference
  maps mostly the structure class: of the 4,604 test reference sources, 2,897 start with
  "Structure" and 125 with "Entire", while 10,357 of all 24,182 sources start with "Entire".
  The LLM accepts "Entire X" ↔ FMA "X", which is anatomically reasonable, but the benchmark
  counts it as a false positive.
- **The 1:1 filter is off.** It was chosen on validation before the LLM ran (F1 0.882 without,
  0.879 with), so both twins keep the same target.
- **On reference sources only, the full pipeline scores 0.897,** with accuracy 0.942.

**Common pattern:** as on neoplasms, but much more strongly, the LLM's answers differ from the
reference's conventions. On pharm the reference matches a product to its substance. On body it
maps one of two SNOMED classes for the same part. On both tasks the benchmark F1 falls below
Phase 1 alone.

## Fixed reporting (from the plan, unchanged)

- **The paper reports all three tasks** in one compact §6 table: benchmark P, R and F1 with
  the interval, F1 on reference sources, the best official 2024 entry and MILA. A paragraph
  explains the pharm and body patterns.
- **Table 7** (solved examples) moves to Online Resource 1.
- **The abstract and introduction** say all five Bio-ML equivalence tasks, and the "two of
  five" limitation goes.
- **Not done:** any fix aimed at these patterns, such as treating "product containing X" as
  "X" or a 1:1 rule for SNOMED twins. It would be chosen after the results, so it can only be
  a labelled ablation with the user's OK.
