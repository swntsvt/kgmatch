# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b` (disabled).

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 97.8 | 75.7 | 85.3 | 76.7 | 915 / 936 / 1209 |
| Phase 1 + 2 (fused top-1) | 98.0 | 84.4 | 90.7 | 85.5 | 1020 / 1041 / 1209 |
| **Phase 1 + 2 + 3 (LLM on close calls)** | 98.0 | 84.4 | 90.7 | 85.5 | 1020 / 1041 / 1209 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 86.1 | 0.899 | 97.9 (top 20) |
| Phase 2: fused re-rank | 94.8 | 0.962 | 97.9 (top 5) |

## Where Phase 3 was used (test split)

Routing: 782 accepted as Phase 1 anchors, 197 auto-accepted on a clear Phase 2 lead, 669 sent to the LLM as close calls, 542 auto-rejected.

Phase 3 was disabled: close calls kept the Phase 2 top-1 when it cleared the Phase 1+2 threshold.

## Settings tuned on the validation split

Validation split: 547 source classes, 304 with a reference match; Hits@1 Phase 1 86.2, Phase 2 94.7.

- anchor tiers (on when validation precision ≥ 0.97): exact label **on** (192 at 99.5%); label variant **on** (11 at 100.0%); exact synonym off (0 at 0.0%); synonym variant off (0 at 0.0%)
- fusion weight (lexical share): 0.15
- auto-accept: fused ≥ 0.9106 and margin ≥ 0.07
- auto-reject: fused < 0.7560
- baseline thresholds: Phase 1 0.9076, Phase 1+2 0.8849
- 1:1 filter: **on** (validation F1 of the no-LLM matcher 0.927 with it, 0.918 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 97.4 | 75.5 | 85.1 | 76.5 |
| Phase 1 + 2 | 98.2 | 85.0 | 91.1 | 86.0 |
| Phase 1 + 2 + 3 | 98.2 | 85.0 | 91.1 | 86.0 |

## Benchmark scoring: OAEI (whole reference)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 97.4 | 75.5 | 85.1 | 99.5 | 75.5 | 85.9 |
| Phase 1 + 2 | 98.2 | 85.0 | 91.1 | 99.6 | 85.0 | 91.7 |
| Phase 1 + 2 + 3 | 98.2 | 85.0 | 91.1 | 99.6 | 85.0 | 91.7 |

Timings (s): load 1.0, phase1 0.3, phase2 0.2, phase3 0.0, tiebreak 0.0
