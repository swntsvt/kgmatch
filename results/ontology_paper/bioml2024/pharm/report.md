# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b`.

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 95.7 | 61.5 | 74.9 | 63.6 | 2536 / 2651 / 4125 |
| Phase 1 + 2 (fused top-1) | 76.6 | 84.8 | 80.5 | 87.6 | 3496 / 4564 / 4125 |
| **Phase 1 + 2 + 3 (LLM on close calls)** | 79.5 | 68.8 | 73.7 | 71.1 | 2836 / 3568 / 4125 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. The 1:1 filter is off for this dataset (validation showed that its reference maps several sources to one target), so every matcher keeps all claims.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 70.9 | 0.828 | 99.3 (top 20) |
| Phase 2: fused re-rank | 96.8 | 0.979 | 99.2 (top 5) |

## Where Phase 3 was used (test split)

Routing: 2461 accepted as Phase 1 anchors, 0 auto-accepted on a clear Phase 2 lead, 3646 sent to the LLM as close calls, 5217 auto-rejected.

Of the 3646 close calls (1492 with a reference match, 2154 without), the Phase 1 + 2 matcher decided 2210 correctly (60.6%) and the LLM 1848 (50.7%); a decision is correct when it names a reference target, or abstains where there is none. The LLM kept Phase 2's top-1 1030 times, picked another candidate 77 times and answered 'none' 2539 times.

## Settings tuned on the validation split

Validation split: 4721 source classes, 1663 with a reference match (from `input.rdf`); Hits@1 Phase 1 72.6, Phase 2 97.0.

- anchor tiers (on when validation precision ≥ 0.97): exact label off (0 at 0.0%); label variant off (0 at 0.0%); exact synonym **on** (1061 at 99.3%); synonym variant off (9 at 100.0%)
- fusion weight (lexical share): 0.55
- auto-accept: fused ≥ 1.0100 and margin ≥ 1.00
- auto-reject: fused < 0.6531
- baseline thresholds: Phase 1 0.9181, Phase 1+2 0.7116
- 1:1 filter: **off** (validation F1 of the no-LLM matcher 0.762 with it, 0.830 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 96.2 | 62.5 | 75.7 | 64.1 |
| Phase 1 + 2 | 77.0 | 85.9 | 81.2 | 88.2 |
| Phase 1 + 2 + 3 | 79.7 | 69.9 | 74.5 | 71.8 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 94.5 | 61.9 | 74.8 | 99.1 | 61.9 | 76.2 |
| Phase 1 + 2 | 70.0 | 85.4 | 76.9 | 98.7 | 85.4 | 91.6 |
| Phase 1 + 2 + 3 | 73.1 | 69.1 | 71.1 | 99.8 | 69.1 | 81.6 |

Timings (s): load 28.6, phase1 18.0, phase2 2.0, phase3 7345.7, tiebreak 0.0
