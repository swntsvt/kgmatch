# Step 6 results: the two frozen runs (2026-11-29)

Both runs used tag `kgtrack-paper-v1` (commit 423c34d) with no uncommitted changes, and the
settings in [configs/kgtrack_paper.json](../../configs/kgtrack_paper.json). Each run's
`run_info.<run>.json` holds its arguments, the Ollama model digest, package versions and times.
`step6/replay_runs.py` rebuilds both alignments from the saved answers, matching each run's F1
exactly. It adds bootstrap 95% intervals (1,000 resamples of test-split source pages per pair)
and the anchor-check variants below, with no new LLM calls.

## Wiki pages, F1 on the test split

| Pair | Split: no LLM | **Split (20% labels)** | Held-out: no LLM | **Held-out (no own labels)** | Held-out, anchor check off (post hoc) | DogMa | TIM |
|---|---:|---:|---:|---:|---:|---:|---:|
| marvelcinematicuniverse-marvel | 0.745 | **0.809** | 0.723 | **0.616** | 0.756 | 0.80 | 0.82 |
| memoryalpha-memorybeta | 0.912 | **0.947** | 0.898 | **0.938** | 0.938 | 0.93 | 0.92 |
| memoryalpha-stexpanded | 0.946 | **0.969** | 0.941 | **0.963** | 0.963 | 0.95 | 0.95 |
| starwars-swg | 0.803 | **0.898** | 0.809 | **0.870** | 0.870 | 0.89 | 0.81 |
| starwars-swtor | 0.916 | **0.930** | 0.916 | **0.925** | 0.925 | 0.93 | 0.91 |
| Mean | 0.864 | **0.911** (0.905–0.917) | 0.857 | **0.862** (0.855–0.870) | 0.890 (0.884–0.897) | 0.90 | 0.88 |

- **Held-out minus split:** −0.048 (paired 95% CI −0.054 to −0.042).
- **F1 over all reference pages:** split 0.912, held-out 0.865. In the held-out run no page
  of the matched pair was used for learning, so all its pages are fair to score.
- **The whole alignment** (pages, classes and properties, all sources): split 0.913,
  held-out 0.866. Classes and properties are the same in both runs.
- **Cost:**

  | Run | LLM calls | LLM time | Whole run |
  |---|---:|---:|---:|
  | Split | 12,938 | 186 min | 186 min |
  | Held-out | 24,195 | 350 min | 386 min |

## What the split run shows

- **The generic prompt text costs nothing.** Every hand-written, dataset-specific piece is
  gone, yet the mean is 0.911 against 0.908 for the first run, on 634 fewer calls. The step 4
  replay predicted 0.911.
- **It is level with or ahead of DogMa and TIM on every pair but Marvel,** where TIM is 0.01
  ahead. Those two systems use no reference labels, though, and this run uses 20% of each
  pair's reference.

## What went wrong in the held-out run

**1. The pooled anchor-check gate (most of the loss).** In the held-out run, the gate counts
the anchors the check would fix and break on the training pairs' references. Those counts are
pooled over anchors, not over pairs, so whether Marvel is a training pair decides the result.

| Matched pair | Training-pair fixes / breaks | Gate | On this pair's test split |
|---|---|---|---|
| Marvel | 149 / 29 | on | re-points 344 anchors: 19 fixes, 188 breaks |
| each of the other four | 59–168 / 249–265 (Marvel's breaks dominate) | off | would have helped: +0.004 to +0.011 |

- **Marvel with the check off is 0.756,** above its no-LLM floor (0.723). With it on, it falls
  to 0.616.
- **The cause is Marvel's disambiguation pages.** Its reference prefers the plain
  disambiguation page to the Earth-199999 page, and the LLM disagrees with that convention.

**2. Marvel's LLM accuracy without its own solved examples.** On test reference questions it
falls from 0.59 to 0.35, while the right page is in the list 0.80 of the time. Episode pages
and the universe convention are what the examples taught (see step 3's recheck). The other
pairs fall less: 0.84 → 0.78, 0.79 → 0.64, 0.81 → 0.77 and 0.87 → 0.63.

**3. Over-confident auto-accepts.** Test precision of the held-out auto-accepts is 0.81–0.96
against the 0.97 target (step 4 saw the same).

**4. A thinner shortlist on swg.** The label-free reject cut sends swg 882 pages instead of
3,140, so its ceiling falls from 0.931 to 0.898 and its F1 from 0.898 to 0.870.

## A label-free signal for the anchor check (found after the runs; not part of the frozen method)

The share of a pair's anchors that the LLM would re-point separates Marvel from the rest:

| Pair | Split | Held-out |
|---|---:|---:|
| Marvel | 0.21 | 0.18 |
| The other four | 0.01–0.04 | 0.01–0.03 |

Exact-label anchors are precise, so an LLM that disagrees with a fifth of them is more likely
following a different convention than catching errors. A rule such as "re-point only if
under 10% of anchors would change" would give Marvel off and the others on:
- held-out mean 0.896;
- split mean 0.915.

This rule was found by looking at test results, so it can only be reported as post hoc or
tested on new data. The anchor check's value is small either way (+0.003 in the split run).

## Reporting decision (2026-11-30)

The paper reports the frozen runs as they are:
- **The split run is the headline** (0.911).
- **The held-out run is reported at 0.862,** with the anchor-gate failure above as error
  analysis.
- **The "anchor check off" figure and the re-point-share rule appear only as post-hoc
  ablations,** clearly labelled. The method is not revised and rerun on the same test data.

## Official scoring with MELT (2026-11-30)

`step6/melt/score_melt.sh` scores every `alignment.rdf` of the split, held-out and first
runs with MELT 3.3's own evaluator:
- **How it scores:** `ConfusionMatrixMetric` with `PARTIAL_SOURCE_COMPLETE_TARGET_COMPLETE`,
  the completeness MELT's `TrackRepository.Knowledgegraph.V4` declares.
- **Offline:** MELT and its dependencies come from the local Maven cache, and nothing is
  downloaded.
- **Entity kinds:** pages, classes and properties are told apart by the URI's
  `/resource/`, `/class/` or `/property/` segment.
- **Outputs:** `step6/melt/melt_scores.csv` holds the raw scores; `compare.py` writes
  `melt_vs_ours.json`.

**Result: MELT's F1 equals kgmatch's own for every pair, kind and run** (largest difference
0.000000). The figures above are the official ones, computed over the whole reference:

| Run | Pages | Classes | Properties | Whole alignment |
|---|---:|---:|---:|---:|
| Split (20% labels) | 0.912 | 0.882 | 0.974 | 0.913 |
| Held-out (no own labels) | 0.865 | 0.882 | 0.974 | 0.866 |
| First run (hand-written text) | 0.909 | 0.916 | 0.975 | 0.910 |

Notes:
- **The split run's whole-reference figures include its 20% labelled pages.** Its test-split
  figures above are the ones to report. The held-out figures use no labels from the matched
  pair, so they are the fair comparison with DogMa (0.90) and TIM (0.88).
- **Classes are a little worse with the names text than with the hand-written text.**
  Across the two Star Trek pairs' 27 reference classes, 2 fewer are right and 2 more are
  wrong.
- **Bug found and fixed (2026-11-30, user approved):** kgmatch's `write_alignment`
  (`ontology.py`) put URIs into `rdf:resource` attributes unescaped. The Marvel and
  memoryalpha-memorybeta files therefore were not well-formed XML: 7–12 page titles
  contain "&".
  - **The fix:** the writer now XML-escapes URIs, and a new test checks the round trip.
  - **The saved files:** `step6/rewrite_alignments.py` rewrote the six affected files in
    place: those two pairs in the split, held-out and first runs. It changed nothing else,
    and the ontology-track files needed no change.
  - **The scores:** the rewritten files are byte-identical to the escaped copies MELT first
    scored, and MELT now reads them directly. Our own scores were never affected, because
    they come from memory, not from the files.
  - **The frozen tag:** the fix is serialisation only and changes no match or score, so
    `kgtrack-paper-v1` still identifies the method.
