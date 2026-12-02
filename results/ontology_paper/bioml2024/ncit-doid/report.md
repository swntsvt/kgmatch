# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b`.

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 95.0 | 83.4 | 88.8 | 84.8 | 2751 / 2897 / 3298 |
| Phase 1 + 2 (fused top-1) | 94.9 | 86.0 | 90.2 | 87.4 | 2836 / 2987 / 3298 |
| Phase 1 + 2 + 3, greedy 1:1 filter | 96.3 | 88.8 | 92.4 | 90.2 | 2928 / 3041 / 3298 |
| **Phase 1 + 2 + 3, LLM tiebreak on 1:1 conflicts** | 96.4 | 88.9 | 92.5 | 90.4 | 2933 / 3043 / 3298 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 92.3 | 0.945 | 98.6 (top 20) |
| Phase 2: fused re-rank | 94.7 | 0.964 | 98.3 (top 5) |

## Where Phase 3 was used (test split)

Routing: 1991 accepted as Phase 1 anchors, 50 auto-accepted on a clear Phase 2 lead, 2022 sent to the LLM as close calls, 727 auto-rejected.

Of the 2022 close calls (1180 with a reference match, 842 without), the Phase 1 + 2 matcher decided 1586 correctly (78.4%) and the LLM 1712 (84.7%); a decision is correct when it names a reference target, or abstains where there is none. The LLM kept Phase 2's top-1 1063 times, picked another candidate 56 times and answered 'none' 903 times.

1:1 conflicts: 146 targets were claimed by more than one source; 65 went to the anchor that claimed them and 81 were settled by the LLM, which kept the most confident claimant 66 times, picked another 13 times and rejected every claimant 2 times. Over the test claimants of those targets (62 are reference matches) the greedy filter keeps 30 right and 28 wrong pairs, the LLM tiebreak 35 right and 25 wrong.

## Settings tuned on the validation split

Validation split: 2045 source classes, 1385 with a reference match (from `input.rdf`); Hits@1 Phase 1 92.3, Phase 2 94.6.

- anchor tiers (on when validation precision ≥ 0.97): exact label **on** (767 at 99.0%); label variant **on** (76 at 100.0%); exact synonym off (353 at 88.4%); synonym variant off (385 at 88.6%)
- fusion weight (lexical share): 0.45
- auto-accept: fused ≥ 0.9916 and margin ≥ 0.00
- auto-reject: fused < 0.7368
- baseline thresholds: Phase 1 0.9788, Phase 1+2 0.8772
- 1:1 filter: **on** (validation F1 of the no-LLM matcher 0.916 with it, 0.892 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 95.3 | 83.8 | 89.2 | 84.8 |
| Phase 1 + 2 | 95.2 | 86.5 | 90.7 | 87.6 |
| Phase 1 + 2 + 3, greedy 1:1 | 96.4 | 89.4 | 92.8 | 90.5 |
| Phase 1 + 2 + 3 | 96.6 | 89.6 | 92.9 | 90.6 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 93.4 | 83.7 | 88.3 | 99.3 | 83.7 | 90.8 |
| Phase 1 + 2 | 93.3 | 86.3 | 89.7 | 99.1 | 86.3 | 92.3 |
| Phase 1 + 2 + 3, greedy 1:1 | 94.9 | 89.0 | 91.9 | 99.6 | 89.0 | 94.0 |
| Phase 1 + 2 + 3 | 95.2 | 89.2 | 92.1 | 99.6 | 89.2 | 94.1 |

Timings (s): load 13.0, phase1 4.6, phase2 1.5, phase3 4698.2, tiebreak 93.2
