# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b` (disabled).

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 95.0 | 83.4 | 88.8 | 84.8 | 2751 / 2897 / 3298 |
| Phase 1 + 2 (fused top-1) | 94.9 | 86.0 | 90.2 | 87.4 | 2836 / 2987 / 3298 |
| **Phase 1 + 2 + 3 (LLM on close calls)** | 94.9 | 86.0 | 90.2 | 87.4 | 2836 / 2987 / 3298 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 92.3 | 0.945 | 98.6 (top 20) |
| Phase 2: fused re-rank | 94.7 | 0.964 | 98.3 (top 5) |

## Where Phase 3 was used (test split)

Routing: 1991 accepted as Phase 1 anchors, 50 auto-accepted on a clear Phase 2 lead, 2022 sent to the LLM as close calls, 727 auto-rejected.

Phase 3 was disabled: close calls kept the Phase 2 top-1 when it cleared the Phase 1+2 threshold.

## Settings tuned on the validation split

Validation split: 2045 source classes, 1385 with a reference match (from `input.rdf`); Hits@1 Phase 1 92.3, Phase 2 94.6.

- anchor tiers (on when validation precision ≥ 0.97): exact label **on** (767 at 99.0%); label variant **on** (76 at 100.0%); exact synonym off (353 at 88.4%); synonym variant off (385 at 88.6%)
- fusion weight (lexical share): 0.45
- auto-accept: fused ≥ 0.9916 and margin ≥ 0.00
- auto-reject: fused < 0.7368
- baseline thresholds: Phase 1 0.9788, Phase 1+2 0.8772
- 1:1 filter: **on** (validation F1 of the no-LLM matcher 0.916 with it, 0.892 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 95.3 | 83.8 | 89.2 | 84.8 |
| Phase 1 + 2 | 95.2 | 86.5 | 90.7 | 87.6 |
| Phase 1 + 2 + 3 | 95.2 | 86.5 | 90.7 | 87.6 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 93.4 | 83.7 | 88.3 | 99.3 | 83.7 | 90.8 |
| Phase 1 + 2 | 93.3 | 86.3 | 89.7 | 99.1 | 86.3 | 92.3 |
| Phase 1 + 2 + 3 | 93.3 | 86.3 | 89.7 | 99.1 | 86.3 | 92.3 |

Timings (s): load 12.6, phase1 4.5, phase2 1.4, phase3 0.0, tiebreak 0.0
