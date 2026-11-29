# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b`.

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 95.0 | 83.4 | 88.8 | 84.8 | 2752 / 2898 / 3298 |
| Phase 1 + 2 (fused top-1) | 95.1 | 86.0 | 90.3 | 87.4 | 2836 / 2982 / 3298 |
| Phase 1 + 2 + 3, greedy 1:1 filter | 96.3 | 89.3 | 92.7 | 90.8 | 2946 / 3060 / 3298 |
| **Phase 1 + 2 + 3, LLM tiebreak on 1:1 conflicts** | 96.4 | 89.5 | 92.8 | 91.0 | 2952 / 3061 / 3298 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 92.3 | 0.945 | 98.6 (top 20) |
| Phase 2: fused re-rank | 94.5 | 0.963 | 98.3 (top 5) |

## Where Phase 3 was used (test split)

Routing: 1992 accepted as Phase 1 anchors, 46 auto-accepted on a clear Phase 2 lead, 1990 sent to the LLM as close calls, 762 auto-rejected.

Of the 1990 close calls (1179 with a reference match, 811 without), the Phase 1 + 2 matcher decided 1560 correctly (78.4%) and the LLM 1702 (85.5%); a decision is correct when it names a reference target, or abstains where there is none. The LLM kept Phase 2's top-1 1082 times, picked another candidate 48 times and answered 'none' 860 times.

1:1 conflicts: 134 targets were claimed by more than one source; 62 went to the anchor that claimed them and 72 were settled by the LLM, which kept the most confident claimant 55 times, picked another 14 times and rejected every claimant 3 times. Over the test claimants of those targets (53 are reference matches) the greedy filter keeps 28 right and 24 wrong pairs, the LLM tiebreak 34 right and 19 wrong.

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
| Phase 1 + 2 + 3, greedy 1:1 | 96.4 | 89.6 | 92.9 | 90.7 |
| Phase 1 + 2 + 3 | 96.6 | 89.8 | 93.1 | 90.9 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 93.4 | 83.7 | 88.3 | 99.3 | 83.7 | 90.8 |
| Phase 1 + 2 | 93.4 | 86.2 | 89.7 | 99.2 | 86.2 | 92.3 |
| Phase 1 + 2 + 3, greedy 1:1 | 94.9 | 89.6 | 92.1 | 99.6 | 89.6 | 94.3 |
| Phase 1 + 2 + 3 | 95.2 | 89.8 | 92.4 | 99.6 | 89.8 | 94.4 |

Timings (s): load 6.2, phase1 4.6, phase2 0.6, phase3 0.1, tiebreak 0.0
