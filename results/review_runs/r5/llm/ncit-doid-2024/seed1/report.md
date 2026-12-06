# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b`.

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 95.2 | 83.9 | 89.2 | 85.2 | 2766 / 2904 / 3298 |
| Phase 1 + 2 (fused top-1) | 95.7 | 83.6 | 89.2 | 84.9 | 2756 / 2881 / 3298 |
| Phase 1 + 2 + 3, greedy 1:1 filter | 96.0 | 88.9 | 92.3 | 90.4 | 2933 / 3056 / 3298 |
| **Phase 1 + 2 + 3, LLM tiebreak on 1:1 conflicts** | 96.3 | 89.1 | 92.5 | 90.5 | 2937 / 3049 / 3298 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 92.3 | 0.945 | 98.6 (top 20) |
| Phase 2: fused re-rank | 94.7 | 0.964 | 98.3 (top 5) |

## Where Phase 3 was used (test split)

Routing: 1984 accepted as Phase 1 anchors, 68 auto-accepted on a clear Phase 2 lead, 2026 sent to the LLM as close calls, 712 auto-rejected.

Of the 2026 close calls (1165 with a reference match, 861 without), the Phase 1 + 2 matcher decided 1527 correctly (75.4%) and the LLM 1715 (84.6%); a decision is correct when it names a reference target, or abstains where there is none. The LLM kept Phase 2's top-1 1071 times, picked another candidate 61 times and answered 'none' 894 times.

1:1 conflicts: 148 targets were claimed by more than one source; 63 went to the anchor that claimed them and 85 were settled by the LLM, which kept the most confident claimant 65 times, picked another 14 times and rejected every claimant 6 times. Over the test claimants of those targets (61 are reference matches) the greedy filter keeps 28 right and 34 wrong pairs, the LLM tiebreak 32 right and 23 wrong.

## Settings tuned on the validation split

Validation split: 2045 source classes, 1385 with a reference match (from `input.rdf`); Hits@1 Phase 1 92.3, Phase 2 94.6.

- anchor tiers (on when validation precision ≥ 0.97): exact label **on** (773 at 98.2%); label variant **on** (77 at 98.7%); exact synonym off (351 at 88.9%); synonym variant off (387 at 88.1%)
- fusion weight (lexical share): 0.45
- auto-accept: fused ≥ 0.9909 and margin ≥ 0.00
- auto-reject: fused < 0.7368
- baseline thresholds: Phase 1 0.9604, Phase 1+2 0.9044
- 1:1 filter: **on** (validation F1 of the no-LLM matcher 0.905 with it, 0.893 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 95.2 | 84.4 | 89.5 | 85.4 |
| Phase 1 + 2 | 96.0 | 84.0 | 89.6 | 85.1 |
| Phase 1 + 2 + 3, greedy 1:1 | 96.2 | 89.5 | 92.7 | 90.6 |
| Phase 1 + 2 + 3 | 96.4 | 89.7 | 92.9 | 90.8 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 93.3 | 84.1 | 88.5 | 99.3 | 84.1 | 91.1 |
| Phase 1 + 2 | 94.3 | 83.8 | 88.8 | 99.3 | 83.8 | 90.9 |
| Phase 1 + 2 + 3, greedy 1:1 | 94.6 | 89.2 | 91.8 | 99.6 | 89.2 | 94.1 |
| Phase 1 + 2 + 3 | 94.9 | 89.3 | 92.0 | 99.6 | 89.3 | 94.1 |

Timings (s): load 12.9, phase1 4.7, phase2 1.5, phase3 4566.9, tiebreak 28.0
