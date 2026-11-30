# Ontology pipeline, step 2: results

Run on 2026-11-30 by `step2_select.py`, which applied the rules in
[step2_rules.md](step2_rules.md) (committed in bc96ca4 before any answer was seen). Raw
numbers are in `step2_summary.json`; every answer is in `answers/`.

**Chosen:**
- `--prompt-text placeholder`;
- `--ignore-rule neutral`;
- `--demos own`;
- BioLORD-2023 as the encoder for all three presets, so Anatomy changes from bge-large.

Two choices sit close to a threshold: D1 passed by 0.02 points and D3 by 0.09 points.

## Questions

Validation close calls whose source has a reference target, minus the three solved-example
sources, under the generic string rules and each task's chosen encoder:

| Task | Questions | Role |
|---|---:|---|
| NCIt → DOID | 492 | decides |
| SNOMED → NCIt neoplasms | 425 | decides |
| Anatomy | 113 | check only |

The rules expected 495 and 428 Bio-ML questions before the examples were removed. Anatomy
has 113 rather than 95 because the encoder changed (D4).

## D4. Encoder (no LLM)

Validation Hits@1 after Phase 2:

| Task | bge-large | BioLORD-2023 | Chosen |
|---|---:|---:|---|
| NCIt → DOID | 0.938 | **0.944** | BioLORD (unchanged) |
| Neoplasms | 0.918 | **0.950** | BioLORD (unchanged) |
| Anatomy | 0.927 | **0.950** | BioLORD (was bge-large) |

## D1. Prompt text

Accuracy, with the fixed "ignore" wording and no solved examples:

| `--prompt-text` | Pooled (decides) | NCIt → DOID | Neoplasms | Anatomy (check) |
|---|---:|---:|---:|---:|
| placeholder | 0.8495 | 0.8638 | 0.8329 | 0.8496 |
| names | **0.8593** | 0.8638 | 0.8541 | 0.8673 |
| generic | 0.8539 | 0.8659 | 0.8400 | 0.9027 |
| curated (reference only) | 0.8528 | 0.8415 | 0.8659 | 0.8938 |

Paired differences on the pooled questions (bootstrap 95% interval):

| Difference | Points | Interval |
|---|---:|---|
| placeholder − names | −0.98 | −2.6 to +0.5 |
| placeholder − generic | −0.44 | −2.2 to +1.1 |
| names − generic | +0.55 | −0.8 to +2.0 |
| placeholder − curated | +0.33 | −1.3 to +2.2 |

**Result:**
- **names** is the most accurate. **placeholder** is 0.98 points behind, inside the 1-point
  margin, so the rule chooses placeholder.
- **The hand-written text (curated) is no better than the placeholder** (−0.3 points). It
  helps neoplasms (+3.3) and hurts NCIt → DOID (−2.2). The flag for "curated more than 3
  points better" is not raised.
- **On the Anatomy check, text helps:** generic 0.903 and curated 0.894 against
  placeholder 0.850. That is 113 questions and takes no part in the decision.

## D2. "Ignore" wording

| `--ignore-rule` (placeholder text) | Pooled | NCIt → DOID | Neoplasms | Anatomy (check) |
|---|---:|---:|---:|---:|
| fixed | 0.8495 | 0.8638 | 0.8329 | 0.8496 |
| neutral | 0.8506 | 0.8618 | 0.8376 | 0.8496 |

Neutral minus fixed is +0.11 points (−1.1 to +1.4). Fixed is not more than 1 point better,
so **neutral** is chosen. Dropping "species" and "Latin versus English" makes no
difference.

## D3. Solved examples

| `--demos` (placeholder, neutral) | Pooled | NCIt → DOID | Neoplasms | Anatomy (check) |
|---|---:|---:|---:|---:|
| none | 0.8506 | 0.8618 | 0.8376 | 0.8496 |
| own | **0.8615** | 0.8394 | 0.8871 | 0.7965 |

Own minus none is +1.09 points (−0.9 to +2.9). That is more than 1 point, so **own** is
chosen.

The pooled gain hides a split:
- **neoplasms** gains 5.0 points;
- **NCIt → DOID** loses 2.2 points;
- **the Anatomy check** loses 5.3 points.

**What changes** is mainly how often the LLM answers "none". Almost every changed answer
moves between "none" and a pick:

| Task | "None" answers, none → own | Fixed | Broken | Broken: pick → none |
|---|---|---:|---:|---:|
| NCIt → DOID | 75 → 82 | 19 | 30 | 29 |
| Neoplasms | 64 → 41 | 32 | 11 | 9 |
| Anatomy | 23 → 29 | 2 | 8 | 8 |

Picks are almost always right in every variant: 97–99% of picks are a reference target. So
the errors these questions measure are mostly "none" answers when a reference target was in
the shortlist.

**A limit of the question set.** The rules score only close calls whose source has a
reference target (see "Not decided here" in the rules). Most validation close calls have
none:

| Task | Validation close calls | With a reference target | Without |
|---|---:|---:|---:|
| NCIt → DOID | 852 | 495 | 357 |
| Neoplasms | 1,246 | 428 | 818 |
| Anatomy | 274 | 116 | 158 |

On the scored questions, a variant that answers "none" less often can only gain. On the
sources without a reference target, the same change adds predictions:
- **Bio-ML** scores each of them as a false positive.
- **Anatomy** has a complete reference, so each one is wrong.

On neoplasms, the examples cut "none" answers by about a third on the scored questions
(64 → 41). If they do the same on the 818 unscored close calls, the benchmark-protocol
precision falls, which is the same effect that already puts the full pipeline below
Phase 1 alone there (0.763 vs 0.815). The step 2 data cannot measure this, because none of
the 1,175 unscored Bio-ML close calls was asked.

## Choices now set as defaults

| Option | Default before | Default now |
|---|---|---|
| `--prompt-text` | placeholder | placeholder |
| `--ignore-rule` | fixed | neutral |
| `--demos` | none | own |
| Anatomy's encoder (`PRESETS`) | bge-large | BioLORD-2023 |
| `--string-rules` | generic | generic |

The stored first runs are rebuilt from the cache with:

```bash
--prompt-text curated --string-rules curated --ignore-rule fixed --demos none
```

For Anatomy, also add `--embedding-model BAAI/bge-large-en-v1.5`.

## Cost

Six variants of 1,030 questions (some curated answers came from the cache), about 2 hours
(09:30–11:31 IST) with gemma4:26b (digest 5571076f…), 4 parallel
requests and the answers cached.
