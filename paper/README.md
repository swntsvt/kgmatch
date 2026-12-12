# Paper scripts (JIIS submission)

Snapshots of the two scripts that generate every number, table, chart and prompt listing of the
paper and its Online Resources. The manuscript keeps the working copies; these differ from them
only in the default of `REPO`, which here is this repository (`KGMATCH_REPO` still overrides it).

| File | Writes |
|---|---|
| `make_numbers.py` | `generated/numbers.tex` (every number as a LaTeX macro), `generated/tab_*.tex`, `generated/fig_*.tex` |
| `make_prompts.py` | `generated/prompt_*.txt`, the prompt templates of Online Resource 2, built by the runs' own functions |

`generated/` holds the outputs as submitted, so a rerun can be checked with `git diff`:

```bash
venv/bin/python paper/make_numbers.py
```

```bash
venv/bin/python paper/make_prompts.py
```

```bash
git diff --exit-code paper/generated
```

`make_numbers.py` needs the release's runs archive (two `predictions.csv` files are read) and the
Bio-ML reference files under `$KGMATCH_DATA_ROOT` (default `~/oaei_track_cache`); see the main
README, "Reproducing the paper". When `build/main.aux` from a compiled manuscript is absent, the
check that Online Resource text quotes the article's section and table numbers correctly is
skipped.

`release/` holds the archive README and the script that builds the data archives.
