# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b` (disabled).

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 95.1 | 83.9 | 89.2 | 85.2 | 2766 / 2907 / 3298 |
| Phase 1 + 2 (fused top-1) | 95.8 | 83.5 | 89.2 | 84.9 | 2755 / 2877 / 3298 |
| **Phase 1 + 2 + 3 (LLM on close calls)** | 95.8 | 83.5 | 89.2 | 84.9 | 2755 / 2877 / 3298 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 92.3 | 0.945 | 98.6 (top 20) |
| Phase 2: fused re-rank | 94.7 | 0.964 | 98.3 (top 5) |

## Where Phase 3 was used (test split)

Routing: 1986 accepted as Phase 1 anchors, 263 auto-accepted on a clear Phase 2 lead, 1811 sent to the LLM as close calls, 730 auto-rejected.

Phase 3 was disabled: close calls kept the Phase 2 top-1 when it cleared the Phase 1+2 threshold.

## Settings tuned on the validation split

Validation split: 2045 source classes, 1385 with a reference match (from `input.rdf`); Hits@1 Phase 1 92.3, Phase 2 94.6.

- anchor tiers (on when validation precision ≥ 0.97): exact label **on** (771 at 98.4%); label variant **on** (77 at 98.7%); exact synonym off (346 at 90.2%); synonym variant off (382 at 89.3%)
- fusion weight (lexical share): 0.45
- auto-accept: fused ≥ 0.9778 and margin ≥ 0.08
- auto-reject: fused < 0.7368
- baseline thresholds: Phase 1 0.9604, Phase 1+2 0.9054
- 1:1 filter: **on** (validation F1 of the no-LLM matcher 0.904 with it, 0.896 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 95.2 | 84.4 | 89.5 | 85.4 |
| Phase 1 + 2 | 96.0 | 84.0 | 89.6 | 85.0 |
| Phase 1 + 2 + 3 | 96.0 | 84.0 | 89.6 | 85.0 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 93.3 | 84.1 | 88.5 | 99.3 | 84.1 | 91.1 |
| Phase 1 + 2 | 94.3 | 83.8 | 88.8 | 99.3 | 83.8 | 90.9 |
| Phase 1 + 2 + 3 | 94.3 | 83.8 | 88.8 | 99.3 | 83.8 | 90.9 |

Timings (s): load 12.7, phase1 4.5, phase2 1.4, phase3 0.0, tiebreak 0.0
