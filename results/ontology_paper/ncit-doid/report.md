# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b`.

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 95.0 | 83.4 | 88.8 | 84.8 | 2751 / 2897 / 3298 |
| Phase 1 + 2 (fused top-1) | 95.1 | 86.0 | 90.3 | 87.4 | 2836 / 2982 / 3298 |
| Phase 1 + 2 + 3, greedy 1:1 filter | 96.3 | 88.8 | 92.4 | 90.2 | 2927 / 3040 / 3298 |
| **Phase 1 + 2 + 3, LLM tiebreak on 1:1 conflicts** | 96.5 | 88.9 | 92.5 | 90.3 | 2931 / 3038 / 3298 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 92.3 | 0.945 | 98.6 (top 20) |
| Phase 2: fused re-rank | 94.5 | 0.963 | 98.3 (top 5) |

## Where Phase 3 was used (test split)

Routing: 1991 accepted as Phase 1 anchors, 46 auto-accepted on a clear Phase 2 lead, 1991 sent to the LLM as close calls, 762 auto-rejected.

Of the 1991 close calls (1180 with a reference match, 811 without), the Phase 1 + 2 matcher decided 1561 correctly (78.4%) and the LLM 1683 (84.5%); a decision is correct when it names a reference target, or abstains where there is none. The LLM kept Phase 2's top-1 1070 times, picked another candidate 52 times and answered 'none' 869 times.

1:1 conflicts: 145 targets were claimed by more than one source; 67 went to the anchor that claimed them and 78 were settled by the LLM, which kept the most confident claimant 56 times, picked another 16 times and rejected every claimant 6 times. Over the test claimants of those targets (57 are reference matches) the greedy filter keeps 26 right and 27 wrong pairs, the LLM tiebreak 30 right and 21 wrong.

## Settings tuned on the validation split

Validation split: 2045 source classes, 1385 with a reference match (from `input.rdf`); Hits@1 Phase 1 92.3, Phase 2 94.4.

- anchor tiers (on when validation precision ≥ 0.97): exact label **on** (767 at 99.0%); label variant **on** (76 at 100.0%); exact synonym off (353 at 88.4%); synonym variant off (385 at 88.6%)
- fusion weight (lexical share): 0.45
- auto-accept: fused ≥ 0.9905 and margin ≥ 0.10
- auto-reject: fused < 0.7429
- baseline thresholds: Phase 1 0.9788, Phase 1+2 0.8787
- 1:1 filter: **on** (validation F1 of the no-LLM matcher 0.915 with it, 0.893 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 95.3 | 83.8 | 89.2 | 84.8 |
| Phase 1 + 2 | 95.3 | 86.5 | 90.7 | 87.5 |
| Phase 1 + 2 + 3, greedy 1:1 | 96.3 | 89.2 | 92.6 | 90.3 |
| Phase 1 + 2 + 3 | 96.5 | 89.3 | 92.7 | 90.3 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 93.4 | 83.7 | 88.3 | 99.3 | 83.7 | 90.8 |
| Phase 1 + 2 | 93.4 | 86.2 | 89.7 | 99.2 | 86.2 | 92.3 |
| Phase 1 + 2 + 3, greedy 1:1 | 94.8 | 89.0 | 91.8 | 99.6 | 89.0 | 94.0 |
| Phase 1 + 2 + 3 | 95.1 | 89.1 | 92.0 | 99.6 | 89.1 | 94.1 |

Timings (s): load 6.4, phase1 4.7, phase2 0.6, phase3 3790.3, tiebreak 99.9
