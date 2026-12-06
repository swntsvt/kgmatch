# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b` (disabled).

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 98.4 | 60.8 | 75.2 | 62.9 | 2509 / 2549 / 4125 |
| Phase 1 + 2 (fused top-1) | 78.2 | 82.5 | 80.3 | 85.3 | 3402 / 4348 / 4125 |
| **Phase 1 + 2 + 3 (LLM on close calls)** | 78.2 | 82.5 | 80.3 | 85.3 | 3402 / 4348 / 4125 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. The 1:1 filter is off for this dataset (validation showed that its reference maps several sources to one target), so every matcher keeps all claims.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 70.9 | 0.828 | 99.3 (top 20) |
| Phase 2: fused re-rank | 96.8 | 0.979 | 99.2 (top 5) |

## Where Phase 3 was used (test split)

Routing: 2457 accepted as Phase 1 anchors, 0 auto-accepted on a clear Phase 2 lead, 3635 sent to the LLM as close calls, 5232 auto-rejected.

Phase 3 was disabled: close calls kept the Phase 2 top-1 when it cleared the Phase 1+2 threshold.

## Settings tuned on the validation split

Validation split: 4721 source classes, 1663 with a reference match (from `input.rdf`); Hits@1 Phase 1 72.6, Phase 2 97.0.

- anchor tiers (on when validation precision ≥ 0.97): exact label off (0 at 0.0%); label variant off (0 at 0.0%); exact synonym **on** (1065 at 99.0%); synonym variant off (10 at 90.0%)
- fusion weight (lexical share): 0.55
- auto-accept: fused ≥ 1.0100 and margin ≥ 1.00
- auto-reject: fused < 0.6531
- baseline thresholds: Phase 1 1.0000, Phase 1+2 0.7187
- 1:1 filter: **off** (validation F1 of the no-LLM matcher 0.762 with it, 0.828 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 98.4 | 61.8 | 75.9 | 63.4 |
| Phase 1 + 2 | 78.5 | 83.7 | 81.0 | 85.9 |
| Phase 1 + 2 + 3 | 78.5 | 83.7 | 81.0 | 85.9 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 97.7 | 61.2 | 75.3 | 99.4 | 61.2 | 75.7 |
| Phase 1 + 2 | 71.8 | 83.1 | 77.0 | 98.8 | 83.1 | 90.3 |
| Phase 1 + 2 + 3 | 71.8 | 83.1 | 77.0 | 98.8 | 83.1 | 90.3 |

Timings (s): load 28.4, phase1 18.2, phase2 2.0, phase3 0.0, tiebreak 0.0
