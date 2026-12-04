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
