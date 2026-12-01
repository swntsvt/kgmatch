# Ontology step 5 (appendix): the frozen pipeline on OAEI Anatomy

**What was run.** The frozen settings of `configs/ontology_paper.json`, run `anatomy`.
That is placeholder text, the neutral "ignore" line, three own solved examples, generic
string rules, BioLORD-2023 and gemma4:26b (digest 5571076f…).

**Provenance.**
- `scripts/run_ontology_paper.sh anatomy` started it on 2026-11-30 at 23:17. It took 32.8
  minutes and exited with code 0.
- Code: commit fa38206 (`ontology-paper-v1-3`, a clean tree). The pipeline is unchanged
  since the tag.
- `run_info.anatomy.json` holds the rest.

**Anatomy is an unsupervised OAEI track.** kgmatch tunes on 20% of the source classes
(their reference pairs), so the whole-reference score is not like-for-like with OAEI
systems. That is why Anatomy goes in an appendix.

The numbers come from `step5/analyse.py` (`step5/analysis.json`), with the same bootstrap
as step 3: source classes resampled 1,000 times with seed 0, and paired differences. The
first run (`results/anatomy/`) used the hand-written Anatomy text, the vertebra rewrite and
UK-to-US spelling list, no solved examples and bge-large.

## Test split (80% of the source classes)

| Matcher | First: P | R | F1 | Accuracy | Frozen: P | R | F1 | Accuracy |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 0.982 | 0.753 | 0.852 | 0.760 | 0.980 | 0.704 | 0.820 | 0.710 |
| Phase 1 + 2 | 0.968 | 0.860 | 0.911 | 0.868 | 0.977 | 0.870 | 0.920 | 0.877 |
| **Phase 1 + 2 + 3** | 0.980 | 0.917 | **0.948** | **0.925** | 0.984 | 0.895 | **0.937** | **0.902** |

Frozen minus first, Phase 1 + 2 + 3:
- **F1:** −0.011 (−0.019 to −0.003);
- **accuracy:** −0.023 (−0.037 to −0.010).

## Whole reference (OAEI protocol, 1,516 pairs)

| System | Precision | Recall | F1 | Recall+ |
|---|---:|---:|---:|---:|
| kgmatch, first run (hand-written text and rules) | 0.981 | 0.914 | 0.946 | 0.774 |
| **kgmatch, frozen (generic)** | **0.982** | 0.885 | **0.931** (0.921–0.940) | 0.700 |
| kgmatch, frozen, ref. sources only | 0.996 | 0.885 | 0.937 | – |
| Matcha (best in each year, 2022–2025) | 0.951 | 0.931 | 0.941 | 0.82 |
| MILA, Llama-3.1-70B (paper) | 0.974 | 0.875 | 0.922 | – |
| Agent-OM (LLM agent) | 0.959 | 0.883 | 0.920 | 0.698 |
| ALIN | 0.942 | 0.884 | 0.912 | 0.70 |
| LogMapLLM | 0.964 | 0.842 | 0.899 | 0.588 |
| StringEquiv baseline | 0.997 | 0.622 | 0.766 | 0 |

The other systems' rows are the README's, copied from the official OAEI pages and the
papers. Frozen minus first on the whole reference is −0.015 (−0.023 to −0.008). Recall+ is
measured against our StringEquiv: 939 pairs at P 0.997, R 0.617. It reproduces the first
run's 0.774.

**Against published systems:**
- **The frozen pipeline is 1 point below Matcha** (0.931 against 0.941). It is above MILA's
  70B result (0.922) and every other 2025 entry listed.
- **Its precision is still the highest:** 0.982.
- **Its recall+ (0.700) is now level with Agent-OM and ALIN,** below Matcha's 0.82.

## What changed from the first run

**Phase 1: fewer anchors** (Phase 1 F1 0.852 → 0.820).
- The label-variant tier is now off. With the generic string rules it finds only 8
  validation matches, below the gate's minimum of 10.
- The first run's vertebra rewrite and spelling list gave it 19, so it was on.
- Anchored test sources fell from 813 to 755. The rest go to the LLM: 1,071 test close
  calls, against 881.
- The candidate ranking itself is unchanged: R@20 0.980, Hits@1 0.862.

**Phase 2: better with BioLORD** (Phase 1 + 2 F1 0.911 → 0.920). Hits@1 rises from 0.925
to 0.944 and R@5 from 0.974 to 0.980, as step 2 found on validation (0.950 against
0.927).

**Phase 3: more "none" answers** (F1 0.948 → 0.937).
- On test close calls with a reference target, the LLM answers "none" for 22.6% (98 of
  434), against 13.4% (47 of 352) in the first run.
- It answers right on 76.5%, against 84.9%. The close-call sets differ, because more
  sources reach the LLM.
- Step 2's Anatomy check (113 validation questions, not deciding) predicted this:
  - the placeholder text was 4.4 points below the hand-written text;
  - the solved examples lost another 5.3 points.
- On Bio-ML the examples made the LLM answer "none" less often. On Anatomy they make it
  answer "none" more often.

**Net effect.** Phase 2 gains about 1 point. Phase 1 loses about 3, and Phase 3 recovers
less of the gap than before, so the full pipeline ends 1.1 points lower on test.

## For the paper's appendix

- **Report the frozen Anatomy run:** whole-reference F1 0.931 (0.921–0.940), the highest
  precision of the systems listed, below Matcha by 1 point.
- **The hand-written first run (0.946) used the vertebra rewrite and spelling list.** It
  should appear only as a labelled comparison, with those rules disclosed.
- **The no-examples ablation** (labelled, run 2026-12-01; `ablation_no_demos/results.md`,
  section "Anatomy") shows that the examples cause about half of the drop, not most of it:
  - **Whole-reference F1** is 0.938 without the examples. Frozen minus no examples is
    −0.007 (−0.012 to −0.001).
  - **On test,** Phases 1 and 2 gain 0.9 points, the plainer text and different close calls
    cost 1.5, and the examples cost 0.5.
  - **On the 350 shared test close calls,** the examples raise the "none" rate from 18.3%
    to 21.1%. The rest of the change raises it from 12.9% to 18.3%.
