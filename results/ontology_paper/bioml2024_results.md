# Bio-ML 2024: the frozen settings on the 2024 edition (results)

Runs: `scripts/run_ontology_paper.sh ncit-doid-2024 neoplas-2024`, started 2026-12-01 at the
user's request and finished 2026-12-02 02:24 IST (80.2 and 153.2 minutes, exit 0).
- **Code:** commit ffd4923, clean tree (`ontology-paper-v1-bioml2024-r2` plus the paper move,
  which touched no code). gemma4:26b, the frozen `common_args` of `configs/ontology_paper.json`.
- **Provenance:** `run_info.ncit-doid-2024.json`, `run_info.neoplas-2024.json`.
- **Scoring:** `bioml2024/analyse.py` → `bioml2024/analysis.json`.
- **Official evaluator:** `deeponto_check/compare.py` → `deeponto_check/comparison.json`.

The plan, written before any 2024 answer was seen, is `bioml2024_plan.md`.

## The two editions on the same classes

The 2024 files keep the 2022 mappings and split. Their added classes are marked
`use_in_alignment = false`; the official evaluation ignores them, and the pipeline leaves them
out except as superclass context. So both editions score the same source classes, and the
difference is paired. Intervals: 1,000 bootstrap resamples of source classes.

| | 2022 | 2024 | 2024 − 2022 |
|---|---:|---:|---:|
| **NCIt → DOID**, benchmark F1 | 0.920 (0.913–0.927) | 0.921 (0.914–0.927) | +0.001 [−0.003, +0.004] |
| benchmark F1, ref. sources only | 0.941 | 0.941 | 0.000 [−0.003, +0.003] |
| test F1 (our protocol) | 0.925 | 0.925 | 0.000 [−0.003, +0.003] |
| **Neoplasms**, benchmark F1 | 0.754 (0.741–0.767) | 0.738 (0.726–0.750) | **−0.016 [−0.023, −0.010]** |
| benchmark F1, ref. sources only | 0.893 | 0.892 | −0.001 [−0.006, +0.003] |
| test F1 (our protocol) | 0.779 | 0.769 | −0.010 [−0.016, −0.005] |

- **NCIt → DOID 2024 is the 2022 task.** Same anchors (767 exact label, 76 label variant),
  same tuned settings, and 6,697 of 6,835 predictions unchanged. The routing moved by a few
  dozen classes, from the slightly different superclass context.
- **Neoplasms 2024 is lower by 0.016,** and the interval excludes zero. The cause is the label
  change predicted by the dry run:
  - every SNOMED label now ends in its semantic tag, so the exact-label tier finds nothing on
    validation, and exact synonym (583 @ 0.928) misses the 0.97 gate. **No anchor tier is
    on** (2022: exact label and label variant);
  - the 1,561 classes anchored in 2022 now go to the accept band (367) or the LLM (1,194);
    the LLM saw 5,781 close calls, against 4,426;
  - recall is the same (0.822 against 0.824). Precision falls from 0.696 to 0.670: the
    benchmark false positives on classes with no mapping rise from 889 to 1,008;
  - on reference sources only, nothing changes (0.892 against 0.893).
- **The partial-reference pattern holds on 2024.** Under the benchmark, Phase 1 alone scores
  above the full pipeline (0.795 against 0.738; 2022: 0.815 against 0.754). On reference
  sources only, the full pipeline is ahead (0.892 against 0.844 for Phase 1 alone).
- **"None" answers.** Neoplasms 2024, test close calls: 7.2% "none" where a reference target
  exists (2022: 12.5%), 65.7% where none exists (2022: 68.6%). The extra close calls are
  mostly easy former anchors, so these shares are not like-for-like.

## Official evaluator

DeepOnto 0.9.3's `matching_eval` gives the same precision, recall and F1 as kgmatch's scorer on
both 2024 runs, with no prediction involving an ignored class:

| Run | Predictions | DeepOnto P / R / F1 | kgmatch P / R / F1 |
|---|---:|---|---|
| NCIt → DOID 2024 | 4,346 | 0.952 / 0.892 / 0.921 | 0.952 / 0.892 / 0.921 |
| Neoplasms 2024 | 4,205 | 0.670 / 0.822 / 0.738 | 0.670 / 0.822 / 0.738 |

The six 2022 runs still agree as before.

## Against the 2024 results (semi-supervised, global matching)

| System | NCIt → DOID | Neoplasms |
|---|---:|---:|
| **kgmatch, frozen, 2024** | **0.921** (0.914–0.927) | 0.738 (0.726–0.750) |
| kgmatch, frozen, 2024, Phase 1 only | 0.883 | 0.795 |
| kgmatch, frozen, 2024, ref. sources only | 0.941 | 0.892 |
| BioGITOM (best OAEI 2024 entry, NCIt → DOID) | 0.913 | — |
| HybridOM (best OAEI 2024 entry, neoplasms) | 0.904 | 0.732 |
| LogMapBio | 0.879 | 0.729 |
| Matcha-DL 2023–24 (MILA paper) | — | 0.757 |
| MILA, Llama-3.1-70B (paper) | 0.947 | 0.893 |

- **NCIt → DOID:** above every OAEI 2024 entry; BioGITOM's 0.913 lies just below the
  interval. Below MILA's paper result, as on 2022.
- **Neoplasms:** level with the best OAEI 2024 entry, HybridOM, and with LogMapBio (both inside
  the interval). The official 2024 page has no higher semi-supervised entry (checked
  2026-12-02). Below Matcha-DL's 2023–24 figure from the MILA paper (0.757, above the interval). On 2022 the frozen run was level
  with Matcha-DL. On reference sources only it equals MILA (0.892 against 0.893), as on 2022.

## What this means for the paper

- The 2024 runs are frozen runs: nothing was chosen on 2024 test, and the method is unchanged.
- Fixing the semantic-tag effect (for example, stripping a trailing tag before the string
  tiers) would be chosen after seeing 2024 data, so it could only appear as a labelled
  ablation, and only with the user's OK.
- **Decided by the user (2026-12-02):** the paper's comparison table leads with 2024, with 2022
  alongside.
