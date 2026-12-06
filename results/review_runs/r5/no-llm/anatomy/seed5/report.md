# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b` (disabled).

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 97.4 | 76.1 | 85.5 | 77.1 | 914 / 938 / 1201 |
| Phase 1 + 2 (fused top-1) | 98.5 | 82.5 | 89.8 | 83.6 | 991 / 1006 / 1201 |
| **Phase 1 + 2 + 3 (LLM on close calls)** | 98.5 | 82.5 | 89.8 | 83.6 | 991 / 1006 / 1201 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 86.8 | 0.904 | 98.0 (top 20) |
| Phase 2: fused re-rank | 95.2 | 0.964 | 98.0 (top 5) |

## Where Phase 3 was used (test split)

Routing: 750 accepted as Phase 1 anchors, 0 auto-accepted on a clear Phase 2 lead, 861 sent to the LLM as close calls, 579 auto-rejected.

Phase 3 was disabled: close calls kept the Phase 2 top-1 when it cleared the Phase 1+2 threshold.

## Settings tuned on the validation split

Validation split: 547 source classes, 312 with a reference match; Hits@1 Phase 1 83.3, Phase 2 93.3.

- anchor tiers (on when validation precision ≥ 0.97): exact label **on** (189 at 100.0%); label variant off (8 at 100.0%); exact synonym off (0 at 0.0%); synonym variant off (8 at 100.0%)
- fusion weight (lexical share): 0.15
- auto-accept: fused ≥ 1.0100 and margin ≥ 1.00
- auto-reject: fused < 0.7671
- baseline thresholds: Phase 1 0.9072, Phase 1+2 0.8983
- 1:1 filter: **on** (validation F1 of the no-LLM matcher 0.894 with it, 0.878 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 97.4 | 75.6 | 85.1 | 76.6 |
| Phase 1 + 2 | 98.7 | 82.3 | 89.7 | 83.3 |
| Phase 1 + 2 + 3 | 98.7 | 82.3 | 89.7 | 83.3 |

## Benchmark scoring: OAEI (whole reference)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 97.4 | 75.6 | 85.1 | 99.5 | 75.6 | 85.9 |
| Phase 1 + 2 | 98.7 | 82.3 | 89.7 | 99.7 | 82.3 | 90.1 |
| Phase 1 + 2 + 3 | 98.7 | 82.3 | 89.7 | 99.7 | 82.3 | 90.1 |

Timings (s): load 1.0, phase1 0.3, phase2 0.2, phase3 0.0, tiebreak 0.0
