# Paper plan (started 2026-12-01)

**Status (end of 2026-12-01):**
- **All sections drafted.** They compile in Springer's template: 19 of 25 pages, abstract 224
  words, 6 keywords, every citation checked.
- **The checker still blocks on:**
  - 24 TODO markers: authors and affiliations, the declarations, the person who checks the
    hand verdicts and their agreement, the code link and licence, and the Bio-ML 2024 text;
  - the reference to `tab:bioml2024`.
- **After the Bio-ML 2024 runs:**
  1. `venv/bin/python results/ontology_paper/bioml2024/analyse.py`
  2. `paper/make_numbers.py`, which then writes `tab_bioml2024` and the macros
     `\BioNcitBenchTwentyFour`, `\BioNeoBenchTwentyFour` and so on
  3. `deeponto_check/compare.py`
  4. write the 2024 paragraph in §6 and update the abstract, discussion and conclusion.

**Earlier status:**
- **Drafted:** a working draft of the method and the evaluation protocol.
- **Outlined:** the other sections. Their tables are generated from the stored results.
- **Pending:**
  - Bio-ML 2024 results (the runs start tonight);
  - a person's check of the hand verdicts;
  - the target journal, which is the user's choice.

**Template and build (2026-12-01):**
- **Template:** Springer Nature's journal template (December 2024 zip from their LaTeX author
  support page). `sn-jnl.cls` and `sn-basic.bst` are in `paper/`, under the LaTeX Project
  Public License.
- **Class options:** `\documentclass[pdflatex,sn-basic,Numbered]{sn-jnl}`, which gives
  numbered citations.
- **The class wraps every table in `threeparttable`:**
  - generated tables use a plain `tabular`, with `\footnotetext` for notes;
  - don't box a tabular, and don't use `adjustbox`;
  - intervals go on their own row in `\scriptsize`.
- **Online Resources:** `esm.tex`, built separately; it holds Anatomy, the prompts and the
  reproducibility details.
- **Upload folder:** `make_submission.py` writes `submission/` (git-ignored). It inlines
  every `\input`, copies the class, style, bib, bbl, figures and PDF, compiles the folder on
  its own, and checks:
  - at most 25 pages;
  - an abstract of 150–250 words;
  - 4–6 keywords;
  - no TODO or outline text;
  - no VERIFY in `refs.bib`;
  - no undefined references.

  On 2026-12-01 it reported 13 pages, an abstract of 250 words (trim it to about 220 to be
  safe) and 6 keywords. Blocking: 30 TODO markers, 37 outline passages, 43 VERIFY fields.

The paper lives in `paper/`:
- **`main.tex`** and `sections/*.tex`.
- **`make_numbers.py`** writes `generated/*.tex`, every table and number, from the result
  files.
- **Build:** `latexmk -pdf main.tex`.

## Target: *Journal of Intelligent Information Systems* (chosen by the user, 2026-12-01)

**Order:** JIIS first; if rejected, *Knowledge and Information Systems*, then *Applied
Intelligence*.

**Journal details:**
- Springer, hybrid: the standard (subscription) route is free.
- Impact factor 3.5 (2025); median 5 days to first decision.
- Submission: <https://submission.nature.com/new-submission/10844/3>.

**JIIS's rules** (read from its submission guidelines, 2026-12-01):
- **At most 25 pages, including references, tables and figures.**
  - The Anatomy appendix, the prompts and the reproducibility details become supplementary
    "Online Resources" (ESM_1.pdf, …), which the text must cite.
- **LaTeX only.**
  - Springer Nature's LaTeX template is recommended; one older line asks for Springer's
    macro package with the "smallcondensed" option.
  - Upload all source files, style files and figures, plus the compiled PDF.
  - **No subfolders**, so the bundle must be flattened: `generated/` and `sections/` are
    inlined or moved to the top level at submission.
- **Abstract** of 150–250 words, with no undefined abbreviations; **4–6 keywords**.
- **Statements and Declarations are required.** Author contributions and competing
  interests are entered in the submission system.
- **Format details:** decimal headings at most three levels deep; numbered references
  (`sn-basic.bst`) with full DOI links; acknowledgements on the title page.
- **LLM use must be documented in the Methods section.** That covers Gemma as part of the
  method, Claude's drafting assistance, and Claude's hand verdicts. The authors stay
  accountable for all the text.
- **The page shows no anonymisation requirement, unlike IJIT.** Confirm in the submission
  system whether review is single- or double-blind.

**Page budget** (25 pages in Springer's single-column template):

| Part | Pages |
|---|---:|
| Title, abstract, keywords | 1 |
| 1 Introduction | 2 |
| 2 Related work | 2 |
| 3 Method (with one pipeline figure) | 4 |
| 4 Evaluation protocol | 2.5 |
| 5 Results: KG track (main table, ablations) | 2.5 |
| 6 Results: Bio-ML (2022, 2024, examples) | 3 |
| 7 Error analysis and partial references | 3 |
| 8 Discussion and limitations | 1.5 |
| 9 Conclusion | 0.5 |
| Statements and Declarations | 0.5 |
| References (about 40) | 2.5 |
| **Total** | **25** |

## Journal search (2026-12-01)

**The user's constraints:**
- the paper must be **accepted by April 2027**, because the PhD depends on it;
- **Scopus indexing is enough**;
- the budget is at most 60k INR, and **free is preferred**.

**Ruled out after checking (2026-12-01):**
- ***International Journal of Information Technology* (IJIT).**
  - It has published no research article since 17 January 2026; its last issue is volume 18,
    issue 1.
  - Since then it has posted 23 retraction notes (29 July – 6 August 2026), citing "tortured
    phrases", which point to paper-mill articles.
  - Taken together, this looks like a journal paused for an integrity review.
  - Its semantic-web content is also thin: about 2–4 ontology or knowledge-graph papers a
    year, and none on ontology matching since 2017.
- ***SN Computer Science.***
  - The user's own Phase 1 paper (kgcandgen) was submitted on 6 April 2026 and got its first
    reviews on 17 October (about 6.4 months).
  - It was revised on 20 November and is now at "Reviewers assigned".
  - Finding reviewers for this niche is slow there, which doesn't fit April.
- **Too expensive:**
  - *Semantic Web* (US$2,100 or more);
  - *Journal of Web Semantics* (open access since 2024, about US$1,700);
  - *IJMSO* (€1,700).
- ***TGDK*:** no fees, but its Scopus indexing is unconfirmed.

**Candidates.** All three are Springer, hybrid (so free by the subscription route), with an
impact factor (so in Web of Science) and active in knowledge-graph work. Metrics are from the
Springer journal pages, 2026-12-01:

| Journal | Impact factor (2025) | Median time to first decision | Recent related work |
|---|---:|---:|---|
| ***Journal of Intelligent Information Systems*** (JIIS) | 3.5 | 5 days | KG papers in Nov 2026 (temporal KG interpolation, multi-hop KG retrieval) |
| ***Knowledge and Information Systems*** (KAIS) | 3.6 | 12 days | 58 articles mention ontology matching, ontology alignment or entity alignment; entity resolution (Jul 2026); KG and LLM surveys (Sep 2026) |
| ***Applied Intelligence*** | 3.5 | 45 days | SciRev, 4 reports: first round about 1.1 months, about 2.6 months to acceptance |

- **None of these is a "sure shot".** They are more selective than the lower-tier venues
  the user was prepared to accept, but they are healthy and free, and they have reviewers in
  this area.
- **A fast time to first decision** means a desk rejection costs days, not months.

**How to get a decision quickly:**
- **Submit by mid-December.**
- **Suggest 4–6 independent, qualified reviewers** from the OAEI and semantic-web community.
  Springer journals allow this, and it addresses the reviewer-search delays seen at SN
  Computer Science.
- **Follow up politely with the editor** after 6–8 weeks without reviews.
- **Have the next journal's version ready.**

**The Phase 1 paper matters too.**
- If the kgcandgen paper (now in its second round at SN Computer Science) is accepted
  before April, it may already meet the PhD requirement. Check with the supervisor whether
  one accepted paper is enough.
- This paper builds on that one, so it must cite it (as under review or as a preprint) and
  must not reuse its text.

**IJIT's rules, kept for reference.** The candidates above are also Springer journals, and most of these rules are Springer-wide. Check each journal's own page before submitting. (Read from IJIT's submission guidelines on 2026-12-01.)
- **Double-blind review.** The manuscript must be anonymised:
  - no author names or affiliations;
  - no self-identifying citations or links;
  - a separate title page, with the acknowledgements on it.
- **Abstract** of 150–250 words, and **4–6 keywords**.
- **A "Statements and Declarations" section is required.** It covers funding, competing
  interests, and data, material and code availability. Without it, the submission is
  returned.
- **Format:** Word or LaTeX, with Springer Nature's LaTeX template recommended. References
  are numbered (`sn-basic.bst`), with full DOI links.
- **Headings:** decimal, at most three levels. Online appendices are submitted as
  "Online Resource" supplementary files.
- **No splitting one study across several submissions ("salami-slicing").** So the work
  goes out as **one paper**, not a KG-track paper and a Bio-ML paper.
- **LLM use must be documented in the Methods section.**
  - Copy-editing needs no declaration, but generated content does.
  - Two things need declaring:
    - the matcher's own LLM (Gemma), already described in §3;
    - **the AI-assisted drafting of this manuscript** (Claude). The authors must review all
      the text and take responsibility for it.
  - The hand verdicts in §7 were also made by Claude. The paper must say so, together with
    the person's check.
- **No length limit is stated.** Keep the main text focused, and move the prompts and the
  reproducibility details into Online Resources.

**Timeline to acceptance by April 2027:**

| When | What |
|---|---|
| by about 15 Dec 2026 | Bio-ML 2024 added; the draft complete in Springer's template; anonymised if the journal requires it; declarations written; hand verdicts checked by a person; citations verified; reviewer suggestions ready |
| mid-Dec 2026 | submit to JIIS; optionally post an arXiv preprint |
| within about 1–2 weeks | a desk decision (median 5 days); if rejected, resubmit to the next journal at once |
| Jan–Feb 2027 | reviews; follow up with the editor after 6–8 weeks without reviews |
| Feb–Mar 2027 | one revision round, answered within days, then acceptance |

Four months from submission to acceptance is tight for any legitimate journal. Everything
above aims to remove avoidable delays; it cannot guarantee the date.

## Working title

*Spending the LLM only where it matters: a routed three-phase matcher for knowledge graphs and
biomedical ontologies, evaluated with frozen, generic settings*

## Claims (each with its evidence)

1. **A matcher that calls a local 26B LLM only on close calls is competitive.**
   - **KG track (headline):** test page F1 0.911 (0.905–0.917), with 20% of each pair's
     reference as labels. Published track systems: DogMa 0.90, TIM 0.88. The comparison
     caveat is that those systems use no labels.
   - **Bio-ML 2022 NCIt → DOID:** benchmark F1 0.920, above every official entry.
   - **Bio-ML 2022 neoplasms:** 0.754, level with Matcha-DL (0.748).
   - **Anatomy (appendix):** 0.931, with the highest precision of the systems listed.
   - **Cost:** about 13k LLM calls for the five KG pairs, and 2.8k / 4.4k close calls for the
     two Bio-ML tasks, all on one laptop.
   - *Evidence:* `results/kgtrack_generic/step6_results.md`,
     `results/ontology_paper/step3_results.md`, `step5_anatomy.md`.
2. **Hand-written, dataset-specific prompt text is unnecessary.**
   - **KG:** the generic names text gives 0.911 against 0.908 for the hand-written text.
   - **Bio-ML:** replacing the hand-written text costs at most 0.6 points (ablation).
   - **Anatomy is the exception:** the frozen settings lose 1.5 points there, about half
     from the examples and half from the text and string rules.
   - *Evidence:* KG `step3_results.md`; `ablation_no_demos/results.md`.
3. **Settings chosen on validation by pre-committed rules transfer only when the effect is
   large.**
   - The 5-point neoplasms examples effect held on test.
   - The 2-point per-task effects did not.
   - Anatomy's 4–5-point check effects kept their sign.
   - *Evidence:* `ablation_no_demos/results.md`.
4. **Partial references distort the comparison of LLM matchers.** An LLM maps more classes,
   and the reference cannot judge most of the extra mappings.
   - **KG track:** only about 60% of predictions are judged.
   - **Bio-ML neoplasms:** 889 of 960 false positives are for unmapped classes, and a
     hand-checked sample puts precision near 0.86 rather than 0.70.
   - **The ranking flips:** under the benchmark Phase 1 alone beats the full pipeline, and
     on reference sources it does not.
   - *Evidence:* KG `step6_errors.md`; `neoplasms_reporting.md`.
5. **Label dependence.** With no labels from the matched pair, the KG matcher drops to 0.862.
   - **The cause:** one pooled gate decision on Marvel.
   - **Why it matters:** the honest failure analysis is a contribution in itself. Routing
     thresholds don't transfer between pairs, and the label-free thresholds do better.
   - *Evidence:* `step6_results.md`, `step4_results.md`.
6. **Reproducibility.**
   - Frozen tags and committed rules.
   - Bootstrap CIs.
   - Official scorers (MELT for the KG track, DeepOnto for Bio-ML), which agree exactly
     with our own.
   - One local model with a recorded digest, and cached answers.
   - *Evidence:* `step6/melt`, `deeponto_check/results.md`.

## Structure

| § | Section | Content | Status |
|---|---|---|---|
| 1 | Introduction | the problem (LLM cost; label use; references), the approach, the contributions (claims 1–6) | outline |
| 2 | Related work | OAEI KG track systems; Bio-ML and its systems; LLM matchers (LLMap, OLaLa, Agent-OM, LLMs4OM, MILA, GenOM, LogMap-LLM); classic BERTMap, LogMap, Matcha; evaluation with partial references | outline; citations to verify |
| 3 | Method | the three phases; routing (thresholds for ontologies; pair scorer, router and link candidates for KGs); the LLM judge and prompts; 1:1, tiebreak and anchor check; what is learned from labels; the held-out setting | **draft** |
| 4 | Evaluation protocol | datasets; splits; choosing settings on validation with committed rules; freezing; metrics and official scorers; bootstrap; hardware and model | **draft** |
| 5 | Results: KG track | the main table (split, held-out, no-LLM, DogMa/TIM); cost; component ablations (step 4) | table generated; text outline |
| 6 | Results: Bio-ML | 2022 table, our protocol and the benchmark, against published systems; **2024 table (pending)**; the examples ablation | 2022 generated; 2024 pending |
| 7 | Error analysis and partial references | stage attribution (both tracks); patterns; hand-checked samples; coverage and estimated precision | outline |
| 8 | Discussion | when the LLM helps; label dependence; recommendations for benchmark users; limitations | outline |
| 9 | Conclusion | | outline |
| A | Anatomy (appendix) | frozen run, against the first run and published systems; examples ablation | table generated |
| B | Prompts (appendix) | the exact prompt templates of both tracks | to write (from code) |
| C | Reproducibility (appendix) | tags, configs, run_info, scorers, cached answers | outline |

## Numbers come from files, never typed

`make_numbers.py` reads:

| Result | File |
|---|---|
| KG track, per pair, split / held-out / post-hoc | `results/kgtrack_generic/step6/replay_runs.json` |
| KG track, no-LLM floors, calls | `results/kgtrack_generic/<pair>/metrics.json`, `other-pairs/<pair>/metrics.json` |
| KG track, run times | `results/kgtrack_generic/run_info.*.json` |
| Bio-ML 2022 | `results/ontology_paper/step3/analysis.json`, `<task>/metrics.json` |
| Bio-ML examples ablation | `results/ontology_paper/ablation_no_demos/analysis.json` |
| Neoplasms partial reference | `results/ontology_paper/neoplasms_reporting.json` |
| Scorer checks | `results/ontology_paper/deeponto_check/comparison.json`; KG `step6/melt/melt_vs_ours.json` |
| Anatomy | `results/ontology_paper/step5/analysis.json`, `ablation_no_demos/analysis_anatomy.json` |
| Bio-ML 2024 (pending) | `results/ontology_paper/bioml2024/analysis.json` |

Published systems' scores (DogMa, TIM, Matcha-DL, MILA, …) are constants in `make_numbers.py`.
Each has its source URL, copied from the README's comparison section.

## Open decisions (the user's)

1. **Target journal: decided.** JIIS, then KAIS, then *Applied Intelligence*. All three take
   Springer Nature's LaTeX template, which needs a download (an 880.68 KB zip).
2. **Which Bio-ML edition leads the comparison table:**
   - the plan recommends 2024, where the current systems report;
   - 2022 stays alongside;
   - decide once the 2024 results are in.
3. **Authors and affiliations, acknowledgements, data and code availability statement.**
4. **Whether the KG-track held-out run goes in the main text or a section of its own.**
   The plan puts it in §5, with its failure analysis in §7.

## Must happen before submission

- **A person checks the hand verdicts:**
  - `results/ontology_paper/step4/manual_judgments.csv` (120 cases; the 30 `outside_neoplas-*`
    matter most);
  - `results/kgtrack_generic/step6/manual_judgments.csv`;
  - ideally a second reader, with agreement reported.
- **Every citation is checked** against the publisher's page (`refs.bib` marks the ones
  not yet checked).
- **Bio-ML 2024 results** are scored, DeepOnto-checked and written in.
- **The code and data release** gets a repository link and a licence statement.

## Writing order

1. §3 Method and §4 Protocol (stable).
2. §5 and §6, with the generated tables. §6's 2024 part follows after tonight.
3. §7 Error analysis.
4. §2 Related work, after checking the citations.
5. §1 Introduction, §8 Discussion and §9 Conclusion, last.
6. The appendices.
