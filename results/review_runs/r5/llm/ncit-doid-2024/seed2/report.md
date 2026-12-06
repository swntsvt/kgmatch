# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b`.

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 95.2 | 83.9 | 89.2 | 85.2 | 2766 / 2905 / 3298 |
| Phase 1 + 2 (fused top-1) | 95.7 | 84.4 | 89.7 | 85.7 | 2782 / 2907 / 3298 |
| Phase 1 + 2 + 3, greedy 1:1 filter | 95.7 | 89.2 | 92.3 | 90.6 | 2941 / 3074 / 3298 |
| **Phase 1 + 2 + 3, LLM tiebreak on 1:1 conflicts** | 96.0 | 89.4 | 92.6 | 90.8 | 2947 / 3070 / 3298 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 92.3 | 0.945 | 98.6 (top 20) |
| Phase 2: fused re-rank | 94.7 | 0.964 | 98.3 (top 5) |

## Where Phase 3 was used (test split)

Routing: 1985 accepted as Phase 1 anchors, 0 auto-accepted on a clear Phase 2 lead, 2074 sent to the LLM as close calls, 731 auto-rejected.

Of the 2074 close calls (1228 with a reference match, 846 without), the Phase 1 + 2 matcher decided 1597 correctly (77.0%) and the LLM 1758 (84.8%); a decision is correct when it names a reference target, or abstains where there is none. The LLM kept Phase 2's top-1 1161 times, picked another candidate 67 times and answered 'none' 846 times.

1:1 conflicts: 162 targets were claimed by more than one source; 62 went to the anchor that claimed them and 100 were settled by the LLM, which kept the most confident claimant 79 times, picked another 14 times and rejected every claimant 7 times. Over the test claimants of those targets (74 are reference matches) the greedy filter keeps 37 right and 42 wrong pairs, the LLM tiebreak 43 right and 32 wrong.

## Settings tuned on the validation split

Validation split: 2045 source classes, 1385 with a reference match (from `input.rdf`); Hits@1 Phase 1 92.3, Phase 2 94.6.

- anchor tiers (on when validation precision ≥ 0.97): exact label **on** (771 at 98.4%); label variant **on** (78 at 97.4%); exact synonym off (355 at 87.9%); synonym variant off (388 at 87.9%)
- fusion weight (lexical share): 0.45
- auto-accept: fused ≥ 1.0100 and margin ≥ 1.00
- auto-reject: fused < 0.7368
- baseline thresholds: Phase 1 0.9604, Phase 1+2 0.8972
- 1:1 filter: **on** (validation F1 of the no-LLM matcher 0.907 with it, 0.892 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 95.2 | 84.4 | 89.5 | 85.4 |
| Phase 1 + 2 | 95.8 | 84.8 | 90.0 | 85.8 |
| Phase 1 + 2 + 3, greedy 1:1 | 96.0 | 89.8 | 92.8 | 90.9 |
| Phase 1 + 2 + 3 | 96.3 | 89.9 | 93.0 | 91.0 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 93.3 | 84.1 | 88.5 | 99.3 | 84.1 | 91.1 |
| Phase 1 + 2 | 94.1 | 84.6 | 89.1 | 99.3 | 84.6 | 91.4 |
| Phase 1 + 2 + 3, greedy 1:1 | 94.4 | 89.4 | 91.8 | 99.5 | 89.4 | 94.2 |
| Phase 1 + 2 + 3 | 94.8 | 89.6 | 92.1 | 99.5 | 89.6 | 94.3 |

Timings (s): load 13.0, phase1 4.7, phase2 1.5, phase3 4803.3, tiebreak 27.8
