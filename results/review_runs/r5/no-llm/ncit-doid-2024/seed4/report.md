# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b` (disabled).

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 95.1 | 83.0 | 88.6 | 84.4 | 2738 / 2880 / 3298 |
| Phase 1 + 2 (fused top-1) | 95.7 | 83.2 | 89.0 | 84.5 | 2743 / 2865 / 3298 |
| **Phase 1 + 2 + 3 (LLM on close calls)** | 95.7 | 83.2 | 89.0 | 84.5 | 2743 / 2865 / 3298 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 92.3 | 0.945 | 98.6 (top 20) |
| Phase 2: fused re-rank | 94.7 | 0.964 | 98.3 (top 5) |

## Where Phase 3 was used (test split)

Routing: 1824 accepted as Phase 1 anchors, 41 auto-accepted on a clear Phase 2 lead, 2184 sent to the LLM as close calls, 741 auto-rejected.

Phase 3 was disabled: close calls kept the Phase 2 top-1 when it cleared the Phase 1+2 threshold.

## Settings tuned on the validation split

Validation split: 2045 source classes, 1385 with a reference match (from `input.rdf`); Hits@1 Phase 1 92.3, Phase 2 94.6.

- anchor tiers (on when validation precision ≥ 0.97): exact label **on** (765 at 99.2%); label variant off (79 at 96.2%); exact synonym off (380 at 89.7%); synonym variant off (463 at 89.6%)
- fusion weight (lexical share): 0.45
- auto-accept: fused ≥ 0.9941 and margin ≥ 0.00
- auto-reject: fused < 0.7368
- baseline thresholds: Phase 1 0.9788, Phase 1+2 0.9054
- 1:1 filter: **on** (validation F1 of the no-LLM matcher 0.901 with it, 0.891 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 95.2 | 83.5 | 89.0 | 84.5 |
| Phase 1 + 2 | 95.9 | 83.6 | 89.3 | 84.6 |
| Phase 1 + 2 + 3 | 95.9 | 83.6 | 89.3 | 84.6 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 93.3 | 83.3 | 88.0 | 99.2 | 83.3 | 90.6 |
| Phase 1 + 2 | 94.2 | 83.4 | 88.5 | 99.2 | 83.4 | 90.7 |
| Phase 1 + 2 + 3 | 94.2 | 83.4 | 88.5 | 99.2 | 83.4 | 90.7 |

Timings (s): load 12.8, phase1 4.6, phase2 1.4, phase3 0.0, tiebreak 0.0
