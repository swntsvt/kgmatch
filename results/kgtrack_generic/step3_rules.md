# Step 3: choosing the prompt on validation only (rules fixed before any answer was seen)

Written 2026-11-29, before running any of the comparisons below.

## Question set

- **Split setting** (`results/kgtrack_generic/state/routing.pkl`). Every validation-split
  question whose source page is in the reference:
  - pages routed to the LLM;
  - flagged anchors (anchor checks).

  All five pairs are included. Pages used as a solved example in any variant are left
  out, so every variant answers the same questions.
- **Held-out setting** (`routing.other-pairs.pkl`). The same kinds of question, from each
  pair's validation split under its held-out routing.
- **An answer is right** when it gives the reference page's position in the list, or 0
  when the reference page isn't listed.
- **No test-split page is asked.**

## Decisions, in this order

1. **Wiki text.** Compare `curated`, `generic` (LLM-written descriptions) and `names`. Each
   uses 3 solved examples from the pair's own validation split, one question per call.
   - Between `generic` and `names`, take the more accurate one. If they're within 1 point,
     take `names`, which needs no extra LLM step.
   - Use that one unless `curated` beats it by more than 3 points. In that case, report it
     and stop for a decision.
2. **Solved examples (split setting).** Three examples or none, with the text from 1. Keep
   the examples unless "none" is within 1 point; then take none (shorter, faster).
3. **Batching.** One question per call, or four per call, with the text and examples from
   1–2. Keep one per call unless four per call is within 1 point and faster per question.
4. **Solved examples (held-out setting).** The training pairs' examples or none, with the
   text from 1. Take the more accurate one; if they're within 1 point, take none.

## Reported

- Accuracy overall, per pair and per kind (page questions or anchor checks).
- Paired bootstrap 95% intervals for each difference: 2,000 resamples of questions, seed 0.
- Seconds per question for newly asked questions.
- Marvel's validation questions whose answer is an episode page, separately. The
  `generic` and `names` prompts have no episode rule.
