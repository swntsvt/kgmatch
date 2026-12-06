# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b` (disabled).

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 93.3 | 44.7 | 60.5 | 45.1 | 1170 / 1254 / 2615 |
| Phase 1 + 2 (fused top-1) | 84.7 | 59.8 | 70.1 | 60.3 | 1565 / 1848 / 2615 |
| **Phase 1 + 2 + 3 (LLM on close calls)** | 84.7 | 59.8 | 70.1 | 60.3 | 1565 / 1848 / 2615 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 74.1 | 0.795 | 90.1 (top 20) |
| Phase 2: fused re-rank | 76.4 | 0.811 | 87.1 (top 5) |

## Where Phase 3 was used (test split)

Routing: 0 accepted as Phase 1 anchors, 138 auto-accepted on a clear Phase 2 lead, 5509 sent to the LLM as close calls, 1117 auto-rejected.

Phase 3 was disabled: close calls kept the Phase 2 top-1 when it cleared the Phase 1+2 threshold.

## Settings tuned on the validation split

Validation split: 2878 source classes, 1104 with a reference match (from `input.rdf`); Hits@1 Phase 1 73.9, Phase 2 76.2.

- anchor tiers (on when validation precision ≥ 0.97): exact label off (210 at 95.2%); label variant off (277 at 94.2%); exact synonym off (449 at 92.2%); synonym variant off (512 at 92.6%)
- fusion weight (lexical share): 0.65
- auto-accept: fused ≥ 0.9841 and margin ≥ 0.00
- auto-reject: fused < 0.5674
- baseline thresholds: Phase 1 1.0000, Phase 1+2 0.8361
- 1:1 filter: **on** (validation F1 of the no-LLM matcher 0.688 with it, 0.567 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 92.8 | 44.2 | 59.9 | 44.4 |
| Phase 1 + 2 | 84.2 | 59.5 | 69.7 | 59.9 |
| Phase 1 + 2 + 3 | 84.2 | 59.5 | 69.7 | 59.9 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 90.2 | 44.9 | 59.9 | 97.7 | 44.9 | 61.5 |
| Phase 1 + 2 | 79.0 | 60.0 | 68.2 | 95.2 | 60.0 | 73.7 |
| Phase 1 + 2 + 3 | 79.0 | 60.0 | 68.2 | 95.2 | 60.0 | 73.7 |

Timings (s): load 12.8, phase1 4.8, phase2 1.4, phase3 0.0, tiebreak 0.0
