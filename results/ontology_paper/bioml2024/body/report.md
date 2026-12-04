# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b`.

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 97.9 | 72.3 | 83.2 | 85.9 | 3954 / 4040 / 5467 |
| Phase 1 + 2 (fused top-1) | 97.8 | 72.0 | 82.9 | 85.5 | 3936 / 4024 / 5467 |
| **Phase 1 + 2 + 3 (LLM on close calls)** | 48.2 | 79.3 | 59.9 | 94.2 | 4338 / 9006 / 5467 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. The 1:1 filter is off for this dataset (validation showed that its reference maps several sources to one target), so every matcher keeps all claims.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 92.8 | 0.944 | 98.1 (top 20) |
| Phase 2: fused re-rank | 95.1 | 0.962 | 97.6 (top 5) |

## Where Phase 3 was used (test split)

Routing: 3881 accepted as Phase 1 anchors, 0 auto-accepted on a clear Phase 2 lead, 7923 sent to the LLM as close calls, 5834 auto-rejected.

Of the 7923 close calls (710 with a reference match, 7213 without), the Phase 1 + 2 matcher decided 7325 correctly (92.5%) and the LLM 3175 (40.1%); a decision is correct when it names a reference target, or abstains where there is none. The LLM kept Phase 2's top-1 4720 times, picked another candidate 405 times and answered 'none' 2798 times.

## Settings tuned on the validation split

Validation split: 6544 source classes, 1708 with a reference match (from `input.rdf`); Hits@1 Phase 1 91.1, Phase 2 94.1.

- anchor tiers (on when validation precision ≥ 0.97): exact label off (0 at 0.0%); label variant off (0 at 0.0%); exact synonym **on** (1343 at 98.1%); synonym variant **on** (100 at 99.0%)
- fusion weight (lexical share): 0.65
- auto-accept: fused ≥ 1.0100 and margin ≥ 1.00
- auto-reject: fused < 0.7132
- baseline thresholds: Phase 1 1.0000, Phase 1+2 0.9674
- 1:1 filter: **off** (validation F1 of the no-LLM matcher 0.879 with it, 0.882 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 97.9 | 74.3 | 84.5 | 85.4 |
| Phase 1 + 2 | 97.9 | 74.0 | 84.3 | 85.1 |
| Phase 1 + 2 + 3 | 48.1 | 81.8 | 60.6 | 94.1 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 97.1 | 74.9 | 84.6 | 99.3 | 74.9 | 85.4 |
| Phase 1 + 2 | 97.0 | 74.6 | 84.3 | 99.5 | 74.6 | 85.3 |
| Phase 1 + 2 + 3 | 39.5 | 82.1 | 53.3 | 98.9 | 82.1 | 89.7 |

Timings (s): load 52.5, phase1 104.7, phase2 0.9, phase3 18568.8, tiebreak 0.0
