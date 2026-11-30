# Step 6: error analysis of the frozen runs (2026-11-30)

Everything here comes from the saved outputs of the two frozen runs (test split, 80% of each
pair's reference); no new LLM calls. Scripts are in `step6/`:

| Script | What it does | Output |
|---|---|---|
| `errors.py` | assigns each test-split error to a stage | `errors.json`, `errors_cases.jsonl` |
| `patterns.py` | labels each error by how the titles relate | `patterns.json` |
| `sample_cases.py`, `sample_unjudged.py` | seeded random samples for reading by hand | `sample_*.jsonl` |
| `manual_judgments.py` | the verdicts on 120 sampled cases | `manual_judgments.csv` |
| `coverage.py` | how much of the output the partial reference can judge | `coverage.json` |

The per-pair counts reproduce both runs' F1 exactly.

## 1. Which stage loses what

Misses (FN) and false positives (FP), summed over the five pairs. "Gain" is the mean F1 gain
if that cause alone were fixed, an upper bound.

| Cause | Split: FN / FP | Gain | Held-out: FN / FP | Gain |
|---|---:|---:|---:|---:|
| Anchor: the exact-label target is wrong | 275 / 275 | +0.036 | 349 / 349 | +0.035 |
| Anchor: re-pointed by the anchor check to a wrong page | 25 / 25 | +0.001 | 202 / 202 | +0.034 |
| No candidate: the reference page was never generated | 266 / 0 | +0.013 | 216 / 0 | +0.013 |
| Rejected: a candidate, but below the reject cut | 218 / 0 | +0.010 | 181 / 0 | +0.017 |
| LLM shortlist: the reference page not among the 5 shown | 81 / 17 | +0.008 | 131 / 20 | +0.010 |
| LLM answered "none" | 108 / 0 | +0.007 | 231 / 0 | +0.016 |
| LLM picked another candidate | 45 / 45 | +0.007 | 68 / 65 | +0.010 |
| Auto-accept: wrong target | 14 / 14 | +0.002 | 26 / 26 | +0.003 |
| Lost in the 1:1 step | 20 / 0 | +0.001 | 15 / 0 | +0.001 |
| A page outside the reference mapped to a reference target | 0 / 236 | +0.008 | 0 / 236 | +0.007 |
| **All** | **1,052 / 612** | | **1,419 / 898** | |

By stage:

| Stage | Split: share of FN | Split: share of FP | Held-out: share of FN | Held-out: share of FP |
|---|---:|---:|---:|---:|
| Anchors | 29% | 49% | 39% | 61% |
| Candidates and routing | 46% | 0% | 28% | 0% |
| LLM | 22% | 10% | 30% | 9% |
| Auto-accept and 1:1 | 3% | 2% | 3% | 3% |
| Pages outside the reference | 0% | 39% | 0% | 26% |

- **In the split run, the LLM accounts for only about a fifth of the misses.** The largest
  single cause is exact-label anchors on the wrong page (+0.036 if fixed). Pages that never
  reach the LLM (no candidate, or rejected) come next: 46% of the misses.
- **The held-out run adds two LLM-related losses.** The anchor check re-points 202 Marvel
  anchors wrongly (step 6 results), and the LLM answers "none" twice as often without solved
  examples (231 against 108).

## 2. What the errors look like

Each error is labelled by how its titles relate (the first matching pattern; `patterns.py`).

| Split run | Disambiguation page | Subpage variant | Qualifier variant | No shared word | Other |
|---|---:|---:|---:|---:|---:|
| Anchor: wrong exact-label target (275) | 84 | 38 | 50 | 27 | 76 |
| No candidate (266) | 6 | 0 | 120 | 96 | 44 |
| Outside page → reference target (236) | 5 | 2 | 119 | 0 | 110 |
| Rejected (218) | 7 | 0 | 18 | 73 | 119 |
| LLM: none (108) | 10 | 0 | 14 | 24 | 59 |
| LLM: shortlist miss (81) | 6 | 2 | 7 | 44 | 22 |
| LLM: other candidate (45) | 14 | 7 | 4 | 4 | 16 |

Three patterns recur across pairs:

1. **A plain title that is a disambiguation or homonym page in the target wiki.** Examples:
   "Utah" → "Utah" (disambiguation) instead of "Utah (State)"; "Aurora" → "Aurora" (disambig)
   instead of "Aurora (Thranta-class corvette)". The exact-label anchor takes the plain page.
2. **Wiki naming conventions.**
   - Marvel names MCU episodes "Marvel's <Series> Season N M". The episode "AKA 99 Friends"
     shares no word with "Marvel's Jessica Jones Season 1 4", so no candidate is generated.
   - swg's reference uses Wookieepedia's "/Legends" subpages ("Blue milk/Legends").
   - Memory Alpha writes "X (episode)" where Memory Beta writes just "X".
3. **Duplicate or near-duplicate pages in the query wiki.** "Alan Bernard" and "Alan Bernard
   (Captain)" both exist, and the reference maps only one of them. The other is scored as a
   false positive when kgmatch maps it.

## 3. Reading 120 sampled cases

These are seeded random samples (seed 0) of split-run errors: 30 per group, plus 30
predictions the reference cannot judge. Claude was the only reader, judging from titles, types
and abstract openings. **The verdicts need checking by a person before they are cited.** All
120 are in `step6/manual_judgments.csv`, with a note for each.

| Sample (30 each) | kgmatch wrong | Reference convention | Duplicate page | Both on a disambiguation page | Reference doubtful | Both defensible | Unclear |
|---|---:|---:|---:|---:|---:|---:|---:|
| Anchor: wrong exact-label target | 16 | 2 | – | 4 | 5 | 2 | 1 |
| LLM errors (none, other, shortlist miss) | 15 | 6 | – | – | 6 | 3 | – |
| Outside page → reference target | 20 | – | 7 | – | 2 | 1 | – |

- **About a half to two-thirds of the counted errors are real** (15–20 of 30 per group).
- **The rest are not clear kgmatch mistakes.** They are:
  - reference conventions: Marvel maps MCU characters to the comics name's page, often a
    disambiguation page, and swg uses Legends subpages;
  - duplicate source pages;
  - pairs where both sides point at disambiguation pages;
  - reference entries that look wrong, such as the prefix "IRW" mapped to the prefix "PWB",
    a labour camp mapped to its planet, or an empty page titled "Legends".
- **Among the LLM errors, 8 of the 15 real ones are retrieval misses** (the right page was
  not shown) and 7 are wrong answers.
- **The real outside-page errors are mostly homonyms.** A concept, real-world person or
  disambiguation page in Memory Alpha takes a plain-titled Memory Beta page about something
  else, often an episode ("Obsession", "Resurrection", "Minefield").

## 4. How much of the output the reference can judge

A prediction is scored only if its source is in the reference or its target is a reference
target.

| Run | Query pages (test) | In the reference | Predictions | Judged | Not judged |
|---|---:|---:|---:|---:|---:|
| Split | 72,208 | 12,103 (17%) | 19,347 | 60% | 7,684 |
| Held-out | 72,208 | 12,103 (17%) | 19,583 | 59% | 8,001 |

- **Judged shares by stage:** LLM picks 27–57% judged, anchors 49–70%.
- **A sample of 30 unjudged split-run predictions:**
  - 17 are correct and 8 wrong;
  - 5 are plausible only in the reference's own loose sense (a game item mapped to the thing
    it depicts);
  - so their precision is 0.57 strict (95% CI 0.39–0.73) or 0.73 lenient (0.56–0.86);
  - the 8 wrong ones are mostly anchors on disambiguation or homonym pages.
- **Judged precision is 0.948,** so the unjudged part looks clearly less precise. Weighting
  the two parts 60/40 puts the precision of the whole output at roughly 0.80–0.86, against the
  0.95 the track measures.
- **The same blind spot applies to every system scored on the track,** DogMa and TIM included.

## 5. What this suggests (not applied; the method stays frozen)

- **Anchors are the largest lever.** Generic signals could catch exact-label anchors whose
  target is a disambiguation page or has qualified namesakes: the page type, or "X (…)"
  siblings. Many of these disambiguation pages have empty abstracts, so the current
  abstract-text check misses them.
- **Candidate generation misses titles with no shared word.** For episodes, the abstract
  often states the series, season and number ("the seventh episode of the first season of
  Luke Cage"). Matching that against the target's titles would generate the candidate.
- **The LLM is not the bottleneck in the split run.** Fixing all its errors is worth about
  +0.022, about as much as fixing everything before it reaches the LLM (+0.023).
- **The partial reference hides about 40% of the output.** Its precision should be read as
  precision on the judged part.
