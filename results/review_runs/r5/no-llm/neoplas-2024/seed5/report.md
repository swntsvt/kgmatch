# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b` (disabled).

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 87.2 | 74.4 | 80.3 | 84.2 | 2096 / 2404 / 2819 |
| Phase 1 + 2 (fused top-1) | 86.7 | 70.0 | 77.5 | 79.3 | 1973 / 2275 / 2819 |
| **Phase 1 + 2 + 3 (LLM on close calls)** | 86.7 | 70.0 | 77.5 | 79.3 | 1973 / 2275 / 2819 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. The 1:1 filter is off for this dataset (validation showed that its reference maps several sources to one target), so every matcher keeps all claims.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 90.0 | 0.934 | 98.8 (top 20) |
| Phase 2: fused re-rank | 93.8 | 0.958 | 98.2 (top 5) |

## Where Phase 3 was used (test split)

Routing: 0 accepted as Phase 1 anchors, 1012 auto-accepted on a clear Phase 2 lead, 3516 sent to the LLM as close calls, 3600 auto-rejected.

Phase 3 was disabled: close calls kept the Phase 2 top-1 when it cleared the Phase 1+2 threshold.

## Settings tuned on the validation split

Validation split: 3143 source classes, 962 with a reference match (from `input.rdf`); Hits@1 Phase 1 91.4, Phase 2 95.4.

- anchor tiers (on when validation precision ≥ 0.97): exact label off (0 at 0.0%); label variant off (0 at 0.0%); exact synonym off (591 at 91.5%); synonym variant off (644 at 90.7%)
- fusion weight (lexical share): 0.50
- auto-accept: fused ≥ 0.9672 and margin ≥ 0.01
- auto-reject: fused < 0.7744
- baseline thresholds: Phase 1 0.9729, Phase 1+2 0.9129
- 1:1 filter: **off** (validation F1 of the no-LLM matcher 0.778 with it, 0.843 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 87.4 | 76.6 | 81.7 | 84.5 |
| Phase 1 + 2 | 87.4 | 72.6 | 79.3 | 80.0 |
| Phase 1 + 2 + 3 | 87.4 | 72.6 | 79.3 | 80.0 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 82.9 | 76.5 | 79.5 | 94.3 | 76.5 | 84.4 |
| Phase 1 + 2 | 82.8 | 71.9 | 77.0 | 97.0 | 71.9 | 82.6 |
| Phase 1 + 2 + 3 | 82.8 | 71.9 | 77.0 | 97.0 | 71.9 | 82.6 |

Timings (s): load 24.8, phase1 23.7, phase2 0.4, phase3 0.0, tiebreak 0.0
