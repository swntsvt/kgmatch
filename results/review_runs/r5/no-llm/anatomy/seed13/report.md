# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b` (disabled).

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 98.0 | 70.4 | 82.0 | 71.0 | 848 / 865 / 1204 |
| Phase 1 + 2 (fused top-1) | 97.7 | 87.0 | 92.0 | 87.7 | 1047 / 1072 / 1204 |
| **Phase 1 + 2 + 3 (LLM on close calls)** | 97.7 | 87.0 | 92.0 | 87.7 | 1047 / 1072 / 1204 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 86.2 | 0.901 | 98.0 (top 20) |
| Phase 2: fused re-rank | 94.4 | 0.960 | 98.0 (top 5) |

## Where Phase 3 was used (test split)

Routing: 755 accepted as Phase 1 anchors, 0 auto-accepted on a clear Phase 2 lead, 1071 sent to the LLM as close calls, 364 auto-rejected.

Phase 3 was disabled: close calls kept the Phase 2 top-1 when it cleared the Phase 1+2 threshold.

## Settings tuned on the validation split

Validation split: 547 source classes, 303 with a reference match; Hits@1 Phase 1 85.8, Phase 2 95.0.

- anchor tiers (on when validation precision ≥ 0.97): exact label **on** (184 at 100.0%); label variant off (8 at 100.0%); exact synonym off (0 at 0.0%); synonym variant off (8 at 100.0%)
- fusion weight (lexical share): 0.10
- auto-accept: fused ≥ 1.0100 and margin ≥ 1.00
- auto-reject: fused < 0.7226
- baseline thresholds: Phase 1 0.9842, Phase 1+2 0.8801
- 1:1 filter: **on** (validation F1 of the no-LLM matcher 0.900 with it, 0.874 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 98.0 | 70.3 | 81.9 | 71.2 |
| Phase 1 + 2 | 97.7 | 86.2 | 91.6 | 87.3 |
| Phase 1 + 2 + 3 | 97.7 | 86.2 | 91.6 | 87.3 |

## Benchmark scoring: OAEI (whole reference)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 98.0 | 70.3 | 81.9 | 99.7 | 70.3 | 82.5 |
| Phase 1 + 2 | 97.7 | 86.2 | 91.6 | 99.6 | 86.2 | 92.4 |
| Phase 1 + 2 + 3 | 97.7 | 86.2 | 91.6 | 99.6 | 86.2 | 92.4 |

Timings (s): load 1.0, phase1 0.3, phase2 0.2, phase3 0.0, tiebreak 0.0
