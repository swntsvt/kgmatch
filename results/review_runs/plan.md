# Plan: runs that answer the likely reviewer questions (2026-12-05)

Status: **approved 2026-12-05** ("Approve and start"); committed before any run started. Nothing
below changes the frozen method or a frozen result.

## Why these runs

The critical review of the draft found gaps that only new runs can close:

1. **The central claim is untested.** The paper never tests that routing loses little against
   asking the LLM about everything. It has a cost estimate but no quality.
2. **No cost–quality trade-off.** The router's fixed settings are never varied on the ontology
   tasks.
3. **One LLM only.** There is no evidence that the result holds with another model.
4. **One split, one seed.** The bootstrap intervals cover test sampling only.
5. **No local ranking.** Bio-ML's ranking scores (Hits@1, MRR) are not reported.

## Ground rules

- **Labelled ablations only:** every result is a post-hoc ablation. The frozen method,
  configuration and numbers stay as they are whatever the outcome (no new rules, no model
  switch, no pair-specific rules). The frozen model stays gemma4:26b.
- **No change to the kgmatch package.** Each run is a script in `results/review_runs/` that calls
  the existing functions (`pipeline.prepare`, `OllamaJudge`, `kgtrack.build_questions`, the
  state and routing pickles). If a run turns out to need a change in `kgmatch/`, it stops and
  asks first.
- **Fixed solved examples.** Every prompt reuses the frozen run's solved examples, so a question
  the frozen run already asked gets an identical prompt and comes from the answer cache. New
  calls are only for entities the frozen run did not ask about.
- **How runs are started:** in tmux (`kgontopaper`) with `caffeinate`, one after another, each
  writing `run_info`-style provenance: commit, model digest, times.

## The runs

### R1. The LLM on every entity: ontology tasks

- **Tasks:**
  - Anatomy, because its reference is complete, so extra mappings are judged correctly;
  - NCIt→DOID 2024, where the LLM helps and the reference is nearly complete for mapped classes.
- **Design:** the frozen arguments and frozen shortlists, with every source that has a shortlist
  asked once with the frozen solved examples. From those answers, three variants are scored:
  - **(a) frozen:** recomputed, and it must equal the frozen run exactly;
  - **(b) router off:** anchors kept, every other source goes to the LLM;
  - **(c) everything:** anchors too.

  1:1 conflicts use the greedy filter in all three, so no new tiebreak calls are made. The frozen
  run is also reported with its LLM tiebreaks.
- **Metrics:**
  - Anatomy: whole-reference P, R and F1;
  - NCIt→DOID: benchmark P, R and F1, and F1 on reference sources;
  - test F1, with paired bootstrap differences against (a);
  - LLM questions and time.
- **New calls:** about 1,390 for Anatomy and 3,940 for NCIt→DOID, at about 1.6 s each: **about
  2.4 h.**

### R2. Cost–quality curve, with no new calls after R1

- **Design:** the router's two settings are varied through the pipeline's own validation tuning:
  - target precision for auto-accept: {0.90, 0.95, 0.97, **0.99**, 0.995, none};
  - reject loss: {0, 0.005, **0.01**, 0.02, 0.05, 0.10}.

  Bold marks the frozen values. Each setting routes the test sources, and the LLM sources take
  their answers from R1's cache.
- **Output:** test F1 (and benchmark F1) against the share of sources sent to the LLM. The frozen
  point, the no-LLM point and R1's "everything" point are marked, together with the front of
  settings that no other setting beats on both F1 and share of sources sent to the LLM.
- **Tasks:** Anatomy and NCIt→DOID 2024, the R1 tasks. **Time:** minutes, with no LLM calls.

### R3. The LLM on every page: KG track

- **Pairs:** SWTOR–SW, which sends 5% of its pages to the LLM, and SWG–SW, which sends 33%. The
  pairs share a target wiki and together cover low and high LLM shares.
- **Design:** the frozen split run's state, routing and recorded solved examples, scored as in
  R1:
  - **(a) frozen:** must equal Table 2;
  - **(b) router off:** anchors and the anchor check kept, every other page asked;
  - **(c) everything:** every page asked.

  Scored on the test split as in Table 2, with greedy 1:1. The reference is partial, so the
  share of the extra predictions that it can judge is reported too.
- **New calls:** about 3,970 (SWTOR) and 6,500 (SWG) at about 0.9 s each: **about 2.6 h.**
  Pages can come back from the cache only if their shortlist is unchanged; in (b) and (c),
  targets taken by auto-accepts are no longer excluded.
- **Optional:** Marvel, about 15,000 more calls, **about 3.7 h**. Only if you ask.

### R4. A second LLM on the same close calls

- **Model:** gemma4:31b, which is already installed (dense 31B, 19 GB), so no download is needed.
  The prompts, solved examples and decoding are identical to the frozen run's.
- **Tasks:** NCIt→DOID 2024 (2,979 questions, including tiebreaks) and Anatomy (1,360).
- **Probe first:** 50 questions to time it. If the full run would take more than 8 h, it covers
  only the test-split close calls of both tasks.
- **Metrics:**
  - close-call accuracy on test questions with a reference target;
  - benchmark and test F1 with that model's answers in place of gemma4:26b's;
  - seconds per answer.
- **Time:** about 3–6 h (the dense 31B model is slower than the 26B mixture-of-experts model).
- **Optional:** a small general model (4–8B) would answer "would a cheaper model do?", but none is
  installed. It needs a download, which you would approve separately with its name and size.

### R5. Variance across splits

- **(a) Without the LLM:** the six ontology runs (Anatomy and the five Bio-ML 2024 tasks), each
  with seeds 1–5 besides the frozen 13, run with `--no-llm`. The rerun with seed 13 must
  reproduce the frozen routing. Reported: the spread of test F1 and benchmark F1 (min–max and
  SD), against the width of the bootstrap interval. **About 1 h**, CPU only.
- **(b) With the LLM:** NCIt→DOID 2024 with seeds 1 and 2, through the full pipeline. A new split
  gives new solved examples, so every question is new. **About 2.6 h.**
- **KG track:** not planned, because each seed needs a new route and match stage of about 3 h.
  It would be optional.

### A1. Bio-ML local ranking (an analysis, no LLM)

- **Design:** for each test source in `refs_equiv/test.cands.tsv`, rank its candidates by Phase 1
  (lexical), Phase 2 (dense) and the fused score. Report Hits@1, Hits@5 and MRR for the five
  2024 tasks, and compare with published local-ranking results where the official pages list
  them.
- **Implementation:** an analysis script that reuses the TF-IDF retriever and the encoder. If it
  needs a scoring function that kgmatch lacks, it stops and asks. **Time:** about an hour, mostly
  coding.

## Checks before results are read

- **R1, R3:** variant (a), recomputed from the replay, equals the frozen metrics exactly. The
  frozen questions are all cache hits (their count equals the frozen run's question count), and
  the solved examples equal the frozen ones. Otherwise stop.
- **R2:** the frozen settings reproduce the frozen routing.
- **R5(a):** seed 13 reproduces the frozen routing and floors.
- **Dry run first:** each script runs with `--no-llm` or a 20-question limit, to check the counts
  above.

## Reporting rules (fixed before any new answer is seen)

1. **Everything is reported,** whatever the outcome, as labelled post-hoc ablations: full tables
   in the Online Resources, and one or two sentences each in the main text.
2. **R1 and R3, routing against everything:** report the paired F1 difference with its interval
   and the ratio of LLM calls.
   - If "everything" is better beyond the interval, the paper says the router trades that F1 for
     fewer calls.
   - If it is not better, the paper says routing loses nothing measurable at a fraction of the
     calls.
   - Neither outcome changes the method.
3. **R2:** the curve goes in the Online Resources, with one sentence in the main text, including
   where the frozen point sits relative to the best-trade-off front.
4. **R4:** reported as a robustness check. A better score from gemma4:31b does not change the
   frozen model.
5. **R5:** if the spread across seeds is wider than the bootstrap interval, the Limitations say
   so.
6. **A1:** a table in the Online Resources, with one sentence in §6.
7. **The page limit stays 25.** Main-text additions are paid for elsewhere: for example, by
   dropping the 2022 bars of Fig. 2, which the text-only fixes also touch.

## Order and total time

1. Dry runs.
2. R1, then R2 (needs R1's answers).
3. R3.
4. R5(a), then R5(b).
5. R4: the probe, then the run.
6. A1, at any point.

**LLM time:** about 2.4 h (R1) + 2.6 h (R3) + 2.6 h (R5b) + 3–6 h (R4) = **about 11–14 h**,
which is two overnight sessions. The optional Marvel run adds 3.7 h.

## Not in this plan

- **Fixes for the method:** pharm's product-versus-substance answers and SNOMED's twin classes
  remain for labelled ablations, and only with your OK.
- **A contamination probe of Gemma.**
- **Seeds on the KG track.**
- **The cost of a hosted API.**

## Execution notes (added 2026-12-05, before any new answer was read)

- **Scripts:** `r1_all_llm.py` and `score_r1.py` (R1), `r2_curve.py` (R2), `r3_kg_all_llm.py` (R3),
  `r4_second_llm.py` (R4), `r5_seeds.py` (R5), `a1_local_ranking.py` (A1). None changes
  `kgmatch/`; each calls the package's own functions.
- **Queue:** tmux `kgontopaper`, each step under `caffeinate` and started when the previous one
  logs its exit: R1 → R3 → R5(a) → R5(b) → R4 → A1. R2 and the R1 scores take minutes without
  the LLM and run after R1.
- **Checks passed before the runs:**
  - R1: routes and solved examples equal the frozen runs'; every frozen close call is a cache hit.
  - R3: the frozen variant, replayed through `kgtrack.match_pair`, reproduces both pairs'
    `metrics.json`, `predictions.csv` and `alignment.rdf` exactly, with every answer from the
    cache.
  - R4: routes and solved examples equal the frozen runs'.
  - R5: seed 13 without the LLM reproduces Anatomy's frozen routes (0 of 2,737 differ).
- **R3, variant (c) not run:** the KG pair scorer ranks candidates only for pages without an
  anchor (`kg_pairs.prepare_pair` builds pair features for open pages only). Anchored pages have
  no top-5 list to ask about, and making one would change the package. R3 runs (a) and (b)
  only; (b) asks about 1,808 (SWTOR) and 8,066 (SWG) pages, 6,845 of the questions new.
  Decided 2026-12-05: (c) is dropped, not approximated (a one-candidate check of each anchor
  would be a different question from the planned one). The ontology R1 (c) answers "what if
  anchors are asked too"; on Anatomy it lost 0.029 test F1.
- **R1, variant (c):** on the ontology tasks an anchored class is asked with its Phase 2
  shortlist, which may not contain the anchor's target; the scores report how often.
- **R2:** close calls take R1's answers, which were asked with the frozen solved examples; a
  real run with other settings could draw other examples. The fusion weight does not depend on
  either setting, so the shortlists stay the frozen ones (checked).
- **R4:** the full run if the probe puts both tasks under 8 h (4,339 questions, close calls plus
  the frozen runs' tiebreak counts); otherwise test-split close calls only (3,193), the rest
  keeping gemma4:26b's answers. Tiebreaks are asked of gemma4:31b, and greedy 1:1 is also
  reported.
- **R5:** on Bio-ML the validation sources are the training reference's, so the seed only moves
  unmatched classes between validation and test and redraws the solved examples; the benchmark
  scores therefore vary only through tuning and the LLM. On Anatomy the seed redraws the whole
  split.
- **A1:** the lexical score is Phase 1's (TF-IDF fitted on every target class); every reference
  target is among Bio-ML's listed candidates in a 20-row check.
- **Ollama failure (2026-12-05, 02:23):** R3, R5(b) and R4 stopped on HTTP 500 at their first
  question. Homebrew had upgraded Ollama from 0.40.16 to 0.40.19 on 30 Nov while the server
  started on 29 Nov kept running; R1 worked because gemma4:26b was already loaded, and the first
  reload (the KG client asks with a different context size) failed. A fresh 0.40.19 server cannot
  load gemma4:26b or gemma4:31b either: its loader rejects the vision weights stored in the model
  file. Every frozen run and R1 used 0.40.16 (run_info, server log). No answer was written to any
  cache by the failed runs. R1, R2, R5(a) and A1 are complete; R3, R5(b) and R4 wait for 0.40.16.
- **Ollama 0.40.16 restored (2026-12-05, 08:12, with the user's OK):** Homebrew's own 0.40.16
  bottle (ghcr.io/homebrew/core, arm64_golden_gate, 22,310,861 bytes, sha256 1d34b7e0…8619,
  checked) unpacked in `~/ollama-0.40.16`, outside Homebrew, which stays at 0.40.19. Its binaries
  link only system libraries. The server runs from there (tmux `kgontopaper:ollama`, same
  settings: 4 parallel, keep-alive forever; log `ollama_serve_0.40.16.log`).
  `engine_check.py` re-asked a seeded sample of frozen questions with the cache off: Anatomy
  99/100 and NCIt->DOID 98/100 close calls got the same choice (62 and 50 identical texts; the
  reasons are reworded); the KG pages (50 SWTOR, 50 SWG, choice only) were 100/100 identical. A
  first KG attempt left out `client.check()`, so the requests lacked think=false (3 empty
  answers, 91/100 same); it is kept in the JSON, marked invalid. Answers at temperature 0 are not word-for-word repeatable with 4
  parallel requests, so every result keeps using the cached answers and only new questions are
  asked. `requeue_0.40.16.sh` reruns R3 -> R5(b) -> R4 (from 08:46), checking the server
  version before each step; the failed logs are kept as `*.failed-ollama-0.40.19.log`.
- **Queue finished (2026-12-05, 23:18).** R3, R5(b) and R4 all exited 0 on 0.40.16. R4's probe
  timed gemma4:31b at 15.0 s per answer, so the full run (4,339 questions) would take 18 h; under
  the 8 h rule it asked only the test-split close calls (NCIt->DOID 2,022, Anatomy 1,071), the
  rest keeping gemma4:26b's answers, and settled 1:1 conflicts with gemma4:31b (82 and 20
  tiebreaks). The real rate was 9.5 and 9.2 s per answer (gemma4:26b: 1.5 s). Before Anatomy's
  questions the process sat idle for 95 min (18:57-20:31, almost no CPU, no system sleep logged;
  it resumed 14 s after the display came on; cause unknown). `llm_seconds` starts after setup,
  so the timing excludes it. `score_r5.py` now uses the frozen run as seed 13 when a mode has no
  seed-13 rerun (R5(b)); the R5(a) scores are unchanged.
- **A2 added (2026-12-06, written before any number below was computed; no new LLM answers).**
  Question (critical review, item 5): would a per-task check on validation, of the kind that
  already decides 1:1, have switched the LLM off on the Bio-ML tasks where it lowers the
  benchmark score? Data: the frozen Bio-ML 2024 runs (NCIt->DOID, neoplasms, OMIM->ORDO, pharm,
  body) and Anatomy. Validation counts are each run's `all` counts minus its `test` counts in
  metrics.json (tp, predicted and reference add up, as val and test partition the sources;
  checked against `validation.reference_sources`). Rule, fixed now: the no-LLM matcher is
  whichever of Phase 1 alone and Phase 1+2 has the higher validation F1; the LLM stays on if the
  full pipeline's validation F1 is at least that, else it is switched off and the task reports
  that no-LLM matcher. No margin, as the 1:1 rule has none. Report for every task, whatever it
  shows: the three validation F1, the decision, and the test-split F1 and benchmark F1 the
  decision gives against the frozen run's. Caveats to report with it: (1) the Bio-ML validation
  split's unmatched classes are those with no mapping in either reference
  (`split_by_reference`), so validation F1, which counts their predictions as errors, uses the
  reference's coverage and inherits the benchmark's treatment of unmapped classes; (2) the
  no-LLM matchers' thresholds and the router were tuned on the same validation split, which
  favours them there; (3) the three solved examples are validation close calls. The KG track is
  not included. Script: `a2_llm_check.py`, output `a2/scores.json`.
