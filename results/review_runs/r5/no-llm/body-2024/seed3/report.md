# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b` (disabled).

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 97.7 | 72.3 | 83.1 | 85.9 | 3954 / 4046 / 5467 |
| Phase 1 + 2 (fused top-1) | 97.9 | 71.7 | 82.8 | 85.2 | 3921 / 4007 / 5467 |
| **Phase 1 + 2 + 3 (LLM on close calls)** | 97.9 | 71.7 | 82.8 | 85.2 | 3921 / 4007 / 5467 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. The 1:1 filter is off for this dataset (validation showed that its reference maps several sources to one target), so every matcher keeps all claims.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 92.8 | 0.944 | 98.1 (top 20) |
| Phase 2: fused re-rank | 95.1 | 0.962 | 97.6 (top 5) |

## Where Phase 3 was used (test split)

Routing: 3887 accepted as Phase 1 anchors, 0 auto-accepted on a clear Phase 2 lead, 7903 sent to the LLM as close calls, 5848 auto-rejected.

Phase 3 was disabled: close calls kept the Phase 2 top-1 when it cleared the Phase 1+2 threshold.

## Settings tuned on the validation split

Validation split: 6544 source classes, 1708 with a reference match (from `input.rdf`); Hits@1 Phase 1 91.1, Phase 2 94.1.

- anchor tiers (on when validation precision ≥ 0.97): exact label off (0 at 0.0%); label variant off (0 at 0.0%); exact synonym **on** (1337 at 98.6%); synonym variant **on** (100 at 99.0%)
- fusion weight (lexical share): 0.65
- auto-accept: fused ≥ 1.0100 and margin ≥ 1.00
- auto-reject: fused < 0.7132
- baseline thresholds: Phase 1 1.0000, Phase 1+2 0.9717
- 1:1 filter: **off** (validation F1 of the no-LLM matcher 0.880 with it, 0.883 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 97.9 | 74.3 | 84.5 | 85.4 |
| Phase 1 + 2 | 98.0 | 73.8 | 84.2 | 84.8 |
| Phase 1 + 2 + 3 | 98.0 | 73.8 | 84.2 | 84.8 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 97.1 | 74.9 | 84.6 | 99.3 | 74.9 | 85.4 |
| Phase 1 + 2 | 97.2 | 74.3 | 84.3 | 99.5 | 74.3 | 85.1 |
| Phase 1 + 2 + 3 | 97.2 | 74.3 | 84.3 | 99.5 | 74.3 | 85.1 |

Timings (s): load 53.8, phase1 105.8, phase2 0.9, phase3 0.0, tiebreak 0.0
