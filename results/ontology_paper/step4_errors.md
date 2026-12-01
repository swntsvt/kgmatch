# Ontology step 4: error analysis of the frozen Bio-ML runs (2026-11-30)

Everything here comes from the saved outputs of the two frozen runs (`ncit-doid/`, `neoplas/`)
and their Phase 1–2 state, rebuilt from the cache with no new LLM calls. It covers the test
split only, scored against the test reference. The scripts are in `step4/`:

| Script | What it does | Output |
|---|---|---|
| `errors.py` | assigns each test-split error to a stage | `errors.json`, `cases.jsonl` |
| `patterns.py` | labels each error by how the class names relate | `patterns.json` |
| `sample_cases.py` | seeded random samples for reading by hand (seed 0, 30 each) | `sample_*.jsonl` |
| `manual_judgments.py` | the verdicts on the 120 sampled cases | `manual_judgments.csv` |
| `coverage.py` | how much of the output the reference can confirm | `coverage.json` |

**Checks:**
- The rebuilt state routes every source exactly as the frozen runs did.
- The counts reproduce both runs' test F1 exactly: 0.925 and 0.779.

## 1. Which stage loses what

Misses (FN) and false positives (FP) on test. "Gain" is the F1 if that cause alone were
fixed, an upper bound.

| Cause | NCIt → DOID: FN / FP | Gain | Neoplasms: FN / FP | Gain |
|---|---:|---:|---:|---:|
| Anchor: wrong target | 3 / 3 | +0.001 | 13 / 13 | +0.005 |
| Auto-accept: wrong target | 0 / 0 | 0 | 4 / 4 | +0.001 |
| No candidate: no reference target among the 20 | 25 / 0 | +0.004 | 11 / 0 | +0.002 |
| Rejected: a candidate, but below the reject cut | 38 / 0 | +0.006 | 30 / 0 | +0.006 |
| LLM shortlist: no reference target among the 5 shown | 25 / 0 | +0.004 | 31 / 11 | +0.008 |
| LLM answered "none" with a reference target shown | 171 / 0 | **+0.028** | 127 / 0 | **+0.026** |
| LLM picked another candidate | 16 / 9 | +0.004 | 27 / 27 | +0.009 |
| Lost in the 1:1 step | 36 / 0 | +0.006 | – (1:1 off) | – |
| Several reference targets; kgmatch predicts one | 53 / 0 | +0.009 | 331 / 0 | **+0.066** |
| A class without a reference target was mapped | 0 / 95 | +0.014 | 0 / 643 | **+0.098** |
| **All** | **367 / 107** | | **574 / 698** | |

Of the predictions for classes without a reference target, anchors made 34 on NCIt → DOID
and 13 on neoplasms, auto-accept 1 and 2, and the LLM 60 and 628.

By stage:

| Stage | NCIt → DOID: share of FN | Share of FP | Neoplasms: share of FN | Share of FP |
|---|---:|---:|---:|---:|
| Anchors and auto-accept | 1% | 3% | 3% | 2% |
| Candidates and routing (no candidate, rejected) | 17% | 0% | 7% | 0% |
| LLM | 58% | 8% | 32% | 5% |
| 1:1 step | 10% | 0% | 0% | 0% |
| Several reference targets | 14% | 0% | 58% | 0% |
| Classes without a reference target | 0% | 89% | 0% | 92% |

**What the tables show:**
- **On NCIt → DOID, the LLM's "none" answers are the largest single cause** (171 misses,
  +0.028). The stages before the LLM lose little: anchors and auto-accept make 3 wrong
  targets, and no candidate or rejection costs 63 misses.
- **On neoplasms, two properties of the reference dominate.**
  - **Several targets per class.** 240 of its 2,488 test classes (9.6%) have 2 to 7
    reference targets, so a matcher that predicts one target can reach recall 0.883 at most.
    On NCIt → DOID it is 49 classes (1.5%).
    - **These counts are under our test protocol.** Its reference also includes the
      training mappings of test classes. 134 neoplasms classes are in both `reference.rdf`
      and `input.rdf`.
    - **The Bio-ML benchmark ignores the training mappings.** Under it, 139 classes (5.6%)
      have several targets in `reference.rdf`, and the one-target cap is 0.934 (see
      `neoplasms_reporting.md`).
  - **Predictions for unmapped classes:** 643 of the 698 false positives.
  - Of the LLM's own errors, the "none" answers again count most (+0.026).
- **Almost every false positive on both tasks is a prediction for a class the reference
  leaves unmapped:** 89% and 92%. Wrong targets for mapped classes are rare: 12 on NCIt →
  DOID and 55 on neoplasms.

## 2. What the errors look like

Each error is labelled by how the class names relate, using label and synonyms after the
pipeline's normalisation (`patterns.py`, first match):
- **same name:** a source name equals a name of the other class;
- **extra words:** one name's words are a strict subset of the other's;
- **no shared word:** no word in common;
- **partial overlap:** everything else.

"The other class" is the reference target for misses, and the predicted target otherwise.

| Cause | Task | Same name | Extra words | Partial overlap | No shared word |
|---|---|---:|---:|---:|---:|
| LLM "none" | NCIt → DOID (171) | 39 | 54 | 69 | 9 |
| | Neoplasms (127) | 71 | 42 | 11 | 3 |
| Unmapped class, LLM | NCIt → DOID (60) | 37 | 7 | 16 | 0 |
| | Neoplasms (628) | 97 | 344 | 185 | 2 |
| Unmapped class, anchor | NCIt → DOID (34) | 31 | 1 | 2 | 0 |
| No candidate | NCIt → DOID (25) | 0 | 0 | 9 | 16 |
| | Neoplasms (11) | 0 | 0 | 10 | 1 |
| Rejected | NCIt → DOID (38) | 2 | 6 | 22 | 8 |
| | Neoplasms (30) | 0 | 13 | 17 | 0 |

Three patterns recur:

1. **The LLM refuses a target whose label adds a qualifier that the source term implies.**
   Often the target even carries the source's name as a synonym:
   - "Fibrous hamartoma" against "Fibrous Hamartoma of Infancy" (synonym "Fibrous
     Hamartoma");
   - "Water-clear cell adenoma" against "Parathyroid Gland Water-Clear Cell Adenoma";
   - "Benign fibroadenoma" against "Breast Fibroadenoma".

   The LLM calls the target narrower. 71 of the 127 neoplasms "none" misses have a name in
   common with the reference target.
2. **Unmapped classes with a same-named or near-same-named target.** NCIt → DOID anchors
   map 31 classes to a DOID class of the same name, which the reference leaves out:
   "Astrocytoma", "Sleep Disorder", "Factor V Deficiency". On neoplasms the LLM's
   predictions for unmapped classes mostly differ by SNOMED's qualifiers:
   - "Primary … of …", where NCIt's class may also cover metastatic tumours;
   - "… of skin";
   - "Secondary malignant neoplasm of …".

   Some of these targets are already another class's reference target: 204 of the 643 on
   neoplasms (32%) and 27 of the 95 on NCIt → DOID. SNOMED often has a qualified class and a
   plain one, and the reference maps only one of them to that target.
3. **Misses before the LLM are synonyms with no shared word.**
   - **No candidate.** None of the 36 shares a name with the reference target, and 17 share
     no word. Most are eponyms or lay terms: "Stye" against "hordeolum", "Chalazion"
     against "meibomian cyst", "Encephalitis Lethargica" against "von Economo's disease".
   - **Rejected.** Some reference targets rank first but score below the cut: "Thyroid
     Storm" against "thyroid crisis".
   - **Some reference entries look wrong:** "Partial Remission" → "Prieto syndrome",
     "Periosteum" → "periostitis".

**The hierarchy relation** of a wrong pick to the reference target is mostly broader on
NCIt → DOID: 6 of 9 LLM picks. On neoplasms it is usually "not related" (25 of 27), but
that is because the Bio-ML files keep only part of the hierarchy: 52% of the NCIt neoplasm
classes have a labelled parent. That relation is not used further here.

## 3. Reading 120 sampled cases

The samples are seeded (seed 0, 30 per group). Claude was the only reader, judging from
labels, synonyms, named parents and the LLM's reason. **The verdicts need checking by a
person before they are cited.** All 120 are in `step4/manual_judgments.csv`, with a note
for each.

**Predictions for classes the reference leaves unmapped** (the benchmark counts every one
as a false positive):

| Sample (30 each) | Equivalent | Target broader | Target narrower | Wrong | Unclear |
|---|---:|---:|---:|---:|---:|
| Neoplasms | 18 | 7 | 3 | 1 | 1 |
| NCIt → DOID | 24 | 2 | 2 | 1 | 1 |

- **Most are real equivalences:** 18 of 30 on neoplasms (60%) and 24 of 30 on NCIt → DOID
  (80%).
- **Most of the rest are one step off in scope.** On neoplasms, NCIt's "Malignant X
  Neoplasm" covers primary and metastatic tumours, against SNOMED's "Primary" or
  "Secondary malignant neoplasm of X". A carcinoma is narrower than a malignant tumour.
- **Only 2 of the 60 are plainly wrong:** labial against buccal mucosa, and encephalocele
  against parietal foramina, through a shared synonym "cranium bifidum".
- **This agrees with the hand check of 40 validation matches** from the first runs, where
  27 were equivalent.

**Wrong targets for classes the reference maps** (both tasks):

| Sample | kgmatch wrong | Reference doubtful | Both defensible |
|---|---:|---:|---:|
| Wrong target (30 of 67) | 9 | 11 | 10 |

- **Only 9 of 30 are clear kgmatch errors.** Most of them are a broader pick, such as
  "cervical cancer" for "Cervical Carcinoma" when "cervix carcinoma" exists, or a related
  class when the reference target has the source's name as a synonym.
- **11 reference entries look wrong.** Examples:
  - "Type II Achondrogenesis" → "acromesomelic dysplasia, Grebe type";
  - "MYH-associated polyposis" → "Familial Adenomatous Polyposis";
  - "Basal cell carcinoma, nodular" → "Skin Micronodular Basal Cell Carcinoma".

  In each case kgmatch picked the class of the same name.
- **10 are defensible both ways.** Examples are AJCC v6 against v7 stage classes, two
  near-identical DOID classes, and SNOMED synonyms that cover both targets.

**The LLM answered "none" with a reference target shown** (both tasks):

| Sample | LLM too strict | Both defensible | Reference doubtful |
|---|---:|---:|---:|
| LLM "none" (30 of 298) | 21 | 7 | 2 |

- **21 of 30 are over-strict refusals, the pattern-1 cases above.** The LLM treats a
  qualifier that the term implies as making the target narrower (TAM and Down syndrome,
  monomorphic adenoma and salivary gland). It also refuses near-synonyms ("ESRD" against
  "end stage renal failure") and even a spelling variant ("Acrocephalosyndactyly" against
  "acrocephalosyndactylia").
- **7 are real differences of scope,** and in 2 the reference pairs a benign subset or a
  broader category.

## 4. How much of the output the reference can confirm

| Run | Test predictions | For unmapped classes | Measured precision | Precision on mapped classes | Estimated precision |
|---|---:|---:|---:|---:|---|
| NCIt → DOID | 3,038 | 95 (3%) | 0.965 | 0.996 | 0.990 (0.984–0.993) |
| Neoplasms | 2,943 | 643 (22%) | 0.763 | 0.976 | 0.894 (0.855–0.928) |

"Estimated precision" counts the predictions for unmapped classes at the sample's
equivalent rate (95% Wilson interval: 0.42–0.75 on neoplasms, 0.63–0.90 on NCIt → DOID).
It is strict: a broader or narrower target counts as wrong.

- **On neoplasms the measured precision understates the output by about 13 points.** The
  benchmark counts 643 predictions as false positives. By the sample, about 390 of them
  (270–480) are real equivalences that the reference lacks.
- **This is why Phase 1 alone beats the full pipeline under the benchmark** (0.815 against
  0.754). Phase 1 abstains on most unmapped classes, and the LLM maps them, mostly
  correctly.
- **On the classes the reference maps, the full pipeline is 0.976 precise.**
- **NCIt → DOID is hardly affected:** only 3% of its predictions are for unmapped classes.

## 5. What this suggests (not applied; the method stays frozen)

- **The LLM's "none" answers are the largest fixable loss on both tasks:** +0.028 and
  +0.026 F1 if all were fixed. About two-thirds of the sampled ones are over-strict.
  - **A generic signal is available:** the source's name appears among the target's
    synonyms.
  - **It is already a gated anchor tier, but switched off.** The exact-synonym tier failed
    the 0.97 validation gate (0.870 and 0.884). It could instead be passed to the LLM as
    evidence, or the prompt could say that a qualifier implied by the term does not narrow
    it.
  - **Either change would need choosing on validation,** as in step 2.
- **The neoplasms reference is one-to-many for 10% of its classes.** A validation-gated
  option to keep several targets, such as every shortlist candidate the LLM accepts, could
  recover part of the 331 misses. The 1:1 tiebreak would need rethinking with it.
- **For the paper's neoplasms result,** the analysis supports reporting it as a finding
  about partial references. The user decided this on 2026-12-01; the write-up is in
  `neoplasms_reporting.md`. The evidence:
  - the full pipeline is 0.976 precise on mapped classes;
  - by a hand-checked sample, about 60% of its predictions for unmapped classes are real
    equivalences;
  - the benchmark F1 that puts Phase 1 alone ahead counts every one of those as an error.

  These verdicts need a person's check first.
- **The reference's own errors are not rare.** 11 of 30 sampled wrong-target cases look
  like reference errors, and kgmatch picked the same-named class. The track's headline
  numbers carry that noise for every system.
