# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b`.

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 88.8 | 75.9 | 81.8 | 86.0 | 2139 / 2408 / 2819 |
| Phase 1 + 2 (fused top-1) | 90.4 | 72.9 | 80.7 | 82.6 | 2054 / 2273 / 2819 |
| **Phase 1 + 2 + 3 (LLM on close calls)** | 76.3 | 79.6 | 77.9 | 90.2 | 2245 / 2943 / 2819 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. The 1:1 filter is off for this dataset (validation showed that its reference maps several sources to one target), so every matcher keeps all claims.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 90.0 | 0.934 | 98.8 (top 20) |
| Phase 2: fused re-rank | 93.2 | 0.953 | 98.1 (top 5) |

## Where Phase 3 was used (test split)

Routing: 1111 accepted as Phase 1 anchors, 174 auto-accepted on a clear Phase 2 lead, 3180 sent to the LLM as close calls, 3663 auto-rejected.

Of the 3180 close calls (1177 with a reference match, 2003 without), the Phase 1 + 2 matcher decided 2658 correctly (83.6%) and the LLM 2367 (74.4%); a decision is correct when it names a reference target, or abstains where there is none. The LLM kept Phase 2's top-1 1477 times, picked another candidate 181 times and answered 'none' 1522 times.

## Settings tuned on the validation split

Validation split: 3143 source classes, 962 with a reference match (from `input.rdf`); Hits@1 Phase 1 91.4, Phase 2 95.0.

- anchor tiers (on when validation precision ≥ 0.97): exact label **on** (296 at 97.6%); label variant **on** (154 at 100.0%); exact synonym off (308 at 87.0%); synonym variant off (340 at 83.8%)
- fusion weight (lexical share): 0.65
- auto-accept: fused ≥ 0.9885 and margin ≥ 0.00
- auto-reject: fused < 0.7748
- baseline thresholds: Phase 1 0.9729, Phase 1+2 0.9382
- 1:1 filter: **off** (validation F1 of the no-LLM matcher 0.792 with it, 0.871 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 89.3 | 78.4 | 83.5 | 86.4 |
| Phase 1 + 2 | 90.6 | 75.6 | 82.4 | 83.4 |
| Phase 1 + 2 + 3 | 76.5 | 82.4 | 79.3 | 90.8 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 85.3 | 78.1 | 81.5 | 96.1 | 78.1 | 86.2 |
| Phase 1 + 2 | 86.9 | 75.0 | 80.5 | 97.2 | 75.0 | 84.7 |
| Phase 1 + 2 + 3 | 69.6 | 82.4 | 75.4 | 97.6 | 82.4 | 89.3 |

Timings (s): load 11.9, phase1 15.8, phase2 1.3, phase3 7270.2, tiebreak 0.0
