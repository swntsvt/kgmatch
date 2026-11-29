# Step 3 results: prompt chosen on validation questions only

The rules were fixed before any answer was seen, in [step3_rules.md](step3_rules.md). Scripts
and per-question results are in `step3/`. The model is gemma4:26b with 4 parallel requests,
on 2026-11-29.

The split-setting questions are 558 validation questions across the five pairs: 268 page
questions and 290 anchor checks. Pages used as solved examples are left out. The
held-out setting has 723 validation questions under each pair's held-out routing. Every
difference is paired over the same questions and comes with a bootstrap 95% interval.

| # | Comparison | Accuracy | Difference (95% CI) | Rule | Chosen |
|---|---|---|---|---|---|
| 1 | Wiki text: `curated` / `generic` / `names` (3 own examples, one question per call) | 0.722 / 0.731 / **0.746** | names − generic +1.4 (+0.2 to +2.9); names − curated +2.3 (+0.9 to +3.9) | the better of generic and names unless curated is >3 points better | **`names`** |
| 2 | Solved examples, split setting: 3 own vs none (names) | **0.746** / 0.681 | −6.5 (−8.8 to −4.3) | keep unless none is within 1 point | **3 own examples** |
| 3 | One question per call vs four per call (names, examples) | **0.746** / 0.731 | −1.4 (−3.2 to +0.2); 0.93 vs 1.01 s per question | four only if within 1 point and faster | **one per call** |
| 4 | Solved examples, held-out setting: other pairs' vs none (names) | 0.739 / **0.755** | none − others +1.7 (+0.3 to +3.0) | the more accurate; within 1 point → none | **none** |

## Notes

- **Hand-written text doesn't help.** The text written for these datasets is no better
  than either generic version. The name read from the wiki's address is enough, so the
  LLM-written descriptions aren't used.
- **The Marvel episode rule isn't needed with solved examples.** All 26 Marvel validation
  questions whose answer is an episode page are right with the curated, generic and
  names text alike. The examples matter, though: without them only 0.423 of those 26 are
  right.
- **Decision 4 rests on the current held-out routing.** Under it, only 2 Marvel episode
  pages reach the LLM; the pooled reject cut rejects most of them. If label-free
  thresholds bring them back, the missing solved examples may cost Marvel those
  episodes. Decision 4 should be checked again after the threshold work.
- **Marvel accuracy is low in the held-out setting** (0.21, against 0.39 in the split
  setting). Its held-out shortlists are worse, which fits its lower best-possible F1
  (0.821, against 0.881).

## Recheck of decision 4 under the final held-out routing (2026-11-29)

After step 4, the held-out settings moved to label-free thresholds and a 97% accept target
(`routing.other-pairs.pkl`). The 99% routing used above is kept as `*.acc99.pkl`. Under the
new routing, 22 Marvel episode pages reach the LLM, against 2 before. So decision 4 was
run again on the same kind of validation questions: 620 of them, with the names text.

| Solved examples (held-out) | Accuracy | Difference (95% CI) | Marvel episode answers (22) |
|---|---:|---|---:|
| none | **0.689** | — | 0.409 |
| other pairs' examples | 0.684 | −0.5 (−2.1 to +1.1) | 0.409 |

- **Decision 4 stands: no solved examples.** The two are within 1 point, so the rule picks
  "none".
- **Without its own labels, Marvel loses the episode naming convention.** Only 9 of its 22
  episode questions are right. In the split setting, the pair's own examples get all 26
  right.
- **Other pairs' examples can't show Marvel's naming, and neither can its own
  auto-accepts.** Among Marvel's held-out auto-accepts, those whose titles share no word
  with the target are 31 of 33 right, but only one of them is an episode page. They can't
  stand in as label-free examples for this case.
