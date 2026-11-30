# Audit of the ontology pipeline for dataset-specific pieces (2026-11-30)

**Scope:**
- **Code:** `kgmatch/pipeline.py` (presets, tuning, CLI), `phase1_candidates.py`,
  `phase2_embeddings.py`, `phase3_llm.py` (prompts), `anchors.py`, `ontology.py`.
- **Runs:** `results/{anatomy,ncit-doid,neoplas}`.

**Method:** read-only; nothing in kgmatch was changed. `rule_impact.py` measures the string
rules. The question is the same one asked of the KG track: what is written for one dataset,
and what is learned from validation data?

## Summary

- **Hand-written text in every preset:** the ontology names, a domain word and examples of
  qualifiers. One task also has a hand-written rule in its tiebreak prompt.
- **One rule written for a single dataset:** the vertebra rewrite in `anchors.canonical`.
  It is used on Anatomy only, and creates 56 anchors there, all correct.
- **Two smaller hand-collected lexicon rules:** a UK-to-US spelling list and "nos" as a
  stopword. They touch at most 13 anchors in all three datasets.
- **Fixed prompt wording drafted on the Anatomy pilot:** "species" and "Latin versus
  English naming". It is the same in every preset.
- **Learned on validation, as in the KG track:** every threshold, the anchor tiers, the
  fusion weight, the encoder (Bio-ML only) and the 1:1 choice.
- **Protocol issues:**
  - Anatomy is an unsupervised track but uses 20% of its reference;
  - the Bio-ML runs are the 2022 edition, while the newest published systems report on 2024
    data;
  - on neoplasms, the LLM lowers the benchmark F1.

## Inventory

| # | Piece | Where | Per dataset? | How it was set | Generic replacement |
|---|---|---|---|---|---|
| 1 | Ontology names in the prompt ("the Adult Mouse Anatomy ontology (MA)", "the Human Disease Ontology (DOID)") | `PRESETS` `source_name`, `target_name` | yes, hand-written | by hand | options: placeholders ("the source ontology"); a name derived from the ontology IRI (`http://mouse.owl` → "mouse"), the analogue of the KG track's `names`; or the LLM's description of a class sample. Choose on validation, as in KG step 3. The files carry no usable titles (see below). |
| 2 | Domain word in the system prompt ("anatomy", "human diseases", "oncology") | `PRESETS` `domain` → `SYSTEM_PROMPT` | yes, hand-written | by hand | drop it, or take it from option 1's description |
| 3 | Examples of qualifiers ("location, side, layer, number, tissue type" etc.) | `PRESETS` `qualifiers` → both prompts | yes, hand-written | by hand | one fixed list for every dataset, like the KG track's `LOOKALIKES`; the code already has a default ("location, side, part, number, subtype") |
| 4 | Tiebreak rule "Cancer means any malignant neoplasm; carcinoma … are narrower kinds of cancer" | `PRESETS["ncit-doid"]` `tiebreak_rules` | yes, NCIt → DOID only | tried on 81 validation conflicts: 15 right / 5 wrong, against 14 / 7 without it | remove |
| 5 | "biomedical ontology alignment" in the system prompt | `SYSTEM_PROMPT` | no (fixed), but domain-specific | by hand | "ontology alignment" if the paper claims generality beyond biomedicine; otherwise keep and say so |
| 6 | "Ignore differences of species, spelling (grey/gray), word order, abbreviation and Latin versus English naming" | `build_prompt`, `build_tiebreak_prompt` | no (fixed) | drafted while revising the Anatomy prompt on validation close calls | keep as fixed text (like `QUALIFIER_EXAMPLE` in the KG track), or compare it with a neutral version on validation |
| 7 | Vertebra rewrite: "cervical vertebra 4" → "C4 vertebra" | `anchors._VERTEBRA` | Anatomy only in effect | by hand | remove; the user's rule against single-dataset rules applies |
| 8 | 28 UK→US spellings ("oesophagus", "haemangioma", …) | `anchors._SPELLING` | no (fixed), but hand-collected | by hand | drop it, or replace it with a general published UK/US list |
| 9 | "nos" (not otherwise specified) as a stopword | `anchors._STOPWORDS` | no (fixed) | by hand | drop it (measured below: neutral to slightly better without it) |
| 10 | Encoder | `PRESETS` `embedding_model` | Bio-ML: BioLORD; Anatomy: bge-large | Bio-ML: validation Hits@1 (0.944 vs 0.938; 0.950 vs 0.918). Anatomy: not checked | apply the same validation choice to every dataset, from one fixed pair of encoders |
| 11 | Thresholds: fusion weight, auto-accept (≥ 99% validation precision), margin, reject cut, anchor tiers (≥ 97%), 1:1 on or off | `pipeline.tune` | learned per dataset | validation | keep: same kind as the KG track's routing |
| 12 | Tiebreak design (anchors keep their targets, "none" drops every claimant, confidence order) | `pipeline.apply_tiebreaks` | no | piloted on NCIt → DOID validation conflicts | keep, and disclose that it was piloted on one dataset's validation split |
| 13 | Synonym properties (oboInOwl, SKOS, NCIt P90/P108, FMA `synonym`); `part_of` found by property name | `ontology.py` | no (fixed) | format support | keep and document: these are formats, not matching rules |
| 14 | Phase 1 and 2 design (char n-grams, template text, fusion) | `phase1_candidates.py`, `phase2_embeddings.py` | no | chosen in the earlier `kgcandgen` and `kgsemembed` studies on Anatomy | keep. The Bio-ML tasks were never used to design them, which helps the paper. |

**Ontology titles:**
- Anatomy's two files declare `http://mouse.owl` and `http://human.owl` with no title.
- SNOMED declares no title.
- NCIt and DOID have only a licence or description comment.
- So names would have to come from the IRI, the class sample or a placeholder.

## Measured effect of the string rules (anchors.canonical)

These are anchors in the label-variant and synonym-variant tiers that disappear (or appear)
when one rule is switched off. "Correct" means the reference confirms them (test reference
plus Bio-ML training mappings); `rule_impact.py`, `rule_impact.json`.

| Rule switched off | Anatomy | NCIt → DOID | Neoplasms |
|---|---|---|---|
| Vertebra rewrite | −56 anchors (56 correct) | 0 | 0 |
| UK→US spelling list | −6 (6 correct) | −3 (2 correct) | 0 |
| "nos" stopword | 0 | −2 (1 correct), +1 (1 correct) | −7 (4 correct), +6 (6 correct) |

- **The vertebra rule is a pure Anatomy rule.** Its 56 anchors are 3.7% of Anatomy's 1,516
  reference pairs. Without it, phases 1–3 may still find some of them, so the true loss is
  smaller. Only a rerun can tell.
- **The spelling list and "nos" barely matter.** Dropping "nos" is if anything slightly
  better on neoplasms.

## Differences from the KG-track pipeline

The paper can present both as one design (anchors → candidates → re-ranking → a router
learned from labels → LLM on the uncertain middle → 1:1). The two implementations still differ:

| Part | Ontology pipeline | KG track |
|---|---|---|
| Candidates | char n-grams over labels and synonyms, top 20 | lexical + links between pages, top 20 + link-based |
| Re-ranking | fused lexical/dense score, weight tuned | the same fusion plus a learned pair scorer (19 features) |
| Routing | thresholds on the fused score: accept at ≥ 99% validation precision with a margin; reject at the 1% quantile | learned router; accept at 97% precision; reject within a 2% budget; pooled over pairs |
| Anchors | four tiers, each gated by validation precision | exact label and label variant, plus the anchor check |
| LLM prompt | names, domain, qualifiers; a one-sentence reason plus the choice; no solved examples | names; choice only; 3 solved examples from validation (+6.5 points in step 3) |
| 1:1 | LLM tiebreak on conflicts, or greedy, chosen on validation | greedy |
| Context | 4,096 tokens | 8,192 tokens |

## Protocol issues for the paper

1. **Anatomy** is an unsupervised OAEI track, but kgmatch tuned on 20% of its reference. As
   recommended for the paper's scope, keep it in an appendix, marked.
2. **Bio-ML edition.** The local data is the 2022 edition; its official entries are
   Matcha-DL, BERTMap and LogMap. BioGITOM, HybridOM and MILA report on the 2024 data, so
   comparing with them crosses editions. The README notes systems score within 0.01 across
   editions, but a journal reviewer may ask for 2024. Running on it needs a download, which
   needs your permission.
3. **Neoplasms.**
   - Under the benchmark protocol, the full pipeline (0.763) is below its first phase alone
     (0.815), because the reference covers only a third of the source classes.
   - The KG error analysis found the same blind spot. This needs a decision on how the paper
     reports it: as a finding about partial references, as a routing change chosen on
     validation, or both.
4. **Official scoring.** Bio-ML has its own evaluator (DeepOnto). kgmatch re-implements the
   benchmark's formula (the README: "re-scored the way each benchmark scores them"), but
   that has not been checked against DeepOnto itself, as MELT was for the KG track. Running
   DeepOnto would need a package download.

## Proposed plan (for approval; it mirrors the KG track's steps 1–5)

1. **Generic text** (items 1–4, 7–9):
   - drop the hand-written names, domain words, qualifier lists and the NCIt tiebreak rule;
   - remove the vertebra rule, the spelling list and the "nos" stopword;
   - keep today's presets as a `curated` option for an ablation, as in the KG track.
2. **Choose on validation only,** with the decision rules written before running, on
   Bio-ML's training mappings:
   - the name text (placeholder, IRI-derived or LLM-described);
   - the fixed wording of item 6, against a neutral version;
   - solved examples from the training mappings, which gained +6.5 points in the KG track;
   - the encoder rule applied to every dataset.
3. **Freeze** (config file and a `ontology-paper-v1` tag), then run NCIt → DOID and neoplasms.
   The current runs took 2,842 + 76 calls (55 min) and 4,426 calls (1 h 37 min) uncached.
   New prompts mean few cache hits, so expect about 2.5 hours, plus the validation
   comparisons in step 2.
4. **The same error analysis and bootstrap intervals** as for the KG track.
5. **Anatomy:** rerun it with the generic pipeline for the appendix (minutes of LLM time), or
   report its old numbers with the vertebra rule disclosed.

Steps 1 and 2 change kgmatch code, so each needs your go-ahead, as before. The edition
question (protocol issue 2) and the neoplasms reporting (3) are yours to decide. Neither
blocks step 1.
