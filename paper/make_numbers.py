"""Write the paper's tables and numbers (generated/*.tex) from the stored results. No number in the
paper is typed by hand: each comes from a result file named below, or, for published systems,
from the constants here, which carry their sources.

usage: <kgmatch>/venv/bin/python make_numbers.py    (from any folder; <kgmatch> is the code repository, REPO below)
"""
import json
import os
import subprocess
from pathlib import Path

PAPER = Path(__file__).resolve().parent
# The code and result files live in the kgmatch repository; KGMATCH_REPO overrides the default.
REPO = Path(os.environ.get("KGMATCH_REPO", Path(__file__).resolve().parents[1]))
ROOT = REPO
R = ROOT / "results"
KG = R / "kgtrack_generic"
ONTO = R / "ontology_paper"
OUT = PAPER / "generated"

PAIRS = {  # reference file name -> short name in the paper
    "marvelcinematicuniverse-marvel": "Marvel",
    "memoryalpha-memorybeta": "MA--MB",
    "memoryalpha-stexpanded": "STX--MA",
    "starwars-swg": "SWG--SW",
    "starwars-swtor": "SWTOR--SW",
}
# OAEI 2025 Knowledge Graph track, page F1 per pair and mean
# (https://oaei.ontologymatching.org/2025/results/knowledgegraph/index.html, as in README.md)
KG_PUBLISHED = {
    "DogMa": [0.80, 0.93, 0.95, 0.89, 0.93, 0.90],
    "TIM": [0.82, 0.92, 0.95, 0.81, 0.91, 0.88],
}
# Bio-ML equivalence matching, semi-supervised, global matching: (edition, P, R, F1), from the
# official results pages and the MILA paper, as in README.md "Comparison with published results".
# "best 2024": the highest semi-supervised F1 on the official 2024 page (checked 2026-12-02).
BIOML_PUBLISHED = {
    "ncit-doid": [
        ("Matcha-DL (best 2022)", "2022", 0.955, 0.801, 0.871),
        ("BERTMap", "2022", 0.823, 0.887, 0.854),
        ("AMD", "2022", 0.858, 0.770, 0.811),
        ("LogMap", "2022", 0.896, 0.661, 0.761),
        ("BioGITOM (best 2024)", "2024", 0.944, 0.884, 0.913),
        ("HybridOM", "2024", 0.895, 0.913, 0.904),
        ("LogMapBio", "2024", 0.811, 0.959, 0.879),
        ("MILA, Llama-3.1-70B (paper)", "2024", 0.967, 0.928, 0.947),
    ],
    "neoplas": [
        ("Matcha-DL (best 2022)", "2022", 0.956, 0.615, 0.748),
        ("BERTMap-Lite", "2022", 0.775, 0.713, 0.743),
        ("BERTMap", "2022", 0.575, 0.784, 0.664),
        ("LogMap", "2022", 0.783, 0.547, 0.644),
        ("HybridOM (best 2024)", "2024", 0.747, 0.718, 0.732),
        ("LogMapBio", "2024", 0.675, 0.793, 0.729),
        ("Matcha-DL (2023--24, MILA paper)", "2024", 0.806, 0.714, 0.757),
        ("MILA, Llama-3.1-70B (paper)", "2024", 0.926, 0.863, 0.893),
    ],
}
# The MILA rows are from its semi-supervised Tables 3 and 4 (arXiv 2501.11441v2, checked 2026-12-03;
# the Information Fusion page could not be opened). Its Table 3 prints F1 0.970 on NCIt-DOID, but
# its own P 0.967 and R 0.928 give 0.947, which the table shows.
MILA_PRINTED_F1_NCIT = 0.970
# MILA matches only the reference's source classes (Section 6, "restricted to those classes"), read
# 2026-12-06 in its released code, github.com/mariatab/MILA at commit 3571aac (2025-03-27):
# rip_pipeline.py takes source_entities from extract_reference_data() ("Step1: Extraction of source
# entities to be matched"); config.yaml sets the test input_file to "reference", read by
# user_methods/read_methods.py extract_and_save_entities_from_rdf(), which returns "the list of the first
# entities in the pairs"; the other read methods return a reference file's SrcEntity column. The paper's
# Tables 7 and 8 count "entities in reference dataset" (3,721 OMIM-ORDO and 3,804 neoplasms, the sizes of
# the full Bio-ML references; cost() asserts this for all five tasks).
# MILA's run times (arXiv 2501.11441v2, Section 5.6, read 2026-12-06), h:m:s per task: Table 6 KB building
# and Table 7 mapping prediction (both on "an Intel Core i5 (4 cores, 3.50 GHz) processor, 32 GB RAM and an
# AMD Radeon R9 M295X (4GB)"), Table 7 retrieve-identify-prompt pipeline (LLaMa-3.1 70B "via an inference
# endpoint, leveraging 4x NVIDIA L40S GPUs"), and Table 7's "entities in reference". Table 8: the same
# pipeline with LLaMa-3.3 8B on the desktop, and its retrieve-then-prompt baseline, which prompts the LLM
# for every entity. MILA reports no count of LLM queries.
MILA_RUNTIME = {  # task: (KB building, mapping prediction, 70B pipeline, entities in reference, 8B pipeline, 8B baseline)
    "ncit-doid": ("0:04:56", "0:26:39", "0:04:45", 4686, "0:20:07", "32:49:56"),
    "neoplas": ("0:17:06", "0:40:59", "0:11:32", 3804, "0:34:05", "26:11:24"),
    "omim-ordo": ("0:04:57", "0:21:32", "0:12:41", 3721, "0:43:51", "44:53:05"),
    "pharm": ("0:11:56", "0:36:51", "0:26:28", 5803, "2:03:31", "35:32:36"),
    "body": ("0:23:23", "2:08:34", "0:12:35", 7256, "0:44:59", "46:46:53"),  # SNOMED-FMA
}
# Unsupervised setting (whole reference scored, no training mappings), 2024 data: (P, R, F1).
# GenOM: Table 6 of the published article (World Wide Web 29(3):29, checked 2026-12-03), Qwen2.5-32B;
# its baselines match the unsupervised column of the official 2024 page (LogMapBio 0.908 on
# NCIt-DOID), so its scores are unsupervised. MILA: its Tables 1 and 2 (arXiv v2).
BIOML_UNSUPERVISED = {
    "ncit-doid": {"GenOM": (0.866, 0.937, 0.901), "MILA": (0.964, 0.932, 0.948)},
    "neoplas": {"GenOM": (0.747, 0.804, 0.774), "MILA": (0.928, 0.880, 0.903)},
}
# The other three Bio-ML 2024 equivalence tasks (run 2026-12-03/04), semi-supervised (P, R, F1).
# Best official entry: the Bio-ML 2024 results pages (equiv_match/OMIM-ORDO, SNOMED-NCIT_Pharm,
# SNOMED-FMA_Body), read 2026-12-04. MILA and Matcha-DL 2023--24: MILA's Tables 3 and 4 (arXiv
# 2501.11441v2), read word for word 2026-12-04. GenOM: its Table 6 (unsupervised, Qwen2.5-32B).
BIOML_MORE_PUBLISHED = {
    "omim-ordo": {"best": ("BioGITOM", 0.951, 0.773, 0.853), "MILA": (0.874, 0.784, 0.827),
                  "Matcha-DL": (0.745, 0.732, 0.738), "GenOM": (0.834, 0.643, 0.726)},
    "pharm": {"best": ("HybridOM", 0.884, 0.886, 0.885), "MILA": (0.979, 0.764, 0.858),
              "Matcha-DL": (0.903, 0.872, 0.888), "GenOM": (0.957, 0.622, 0.754)},
    "body": {"best": ("BioGITOM", 0.962, 0.886, 0.923), "MILA": (0.967, 0.815, 0.884),
             "Matcha-DL": (0.959, 0.825, 0.887), "GenOM": (0.902, 0.674, 0.771)},
}
# System papers (refs.bib), cited after the system's name in the comparison tables
SYSTEM_CITE = {"Matcha-DL": "matchadl2022", "BERTMap": "bertmap",
               "AMD": "amd2022", "LogMap": "logmap", "LogMapBio": "logmap2024", "BioGITOM": "biogitom2024",
               "HybridOM": "hybridom2024", "MILA": "mila2025", "Matcha": "matcha2025",
               "Agent-OM": "agentom2023", "ALIN": "alin2025", "LogMapLLM": "logmapllm2025"}


def cited(name):
    """'BioGITOM (best 2024)' -> 'BioGITOM~\\cite{biogitom2024} (best 2024)'."""
    head = name.split(" ")[0].rstrip(",")
    if head not in SYSTEM_CITE:
        return name
    return head + rf"~\cite{{{SYSTEM_CITE[head]}}}" + name[len(head):]


# OAEI Anatomy, whole reference: (P, R, F1, recall+ or None), as in step5_anatomy.md / README.md
ANATOMY_PUBLISHED = [
    ("Matcha (best 2022--2025)", 0.951, 0.931, 0.941, 0.82),
    ("MILA, Llama-3.1-70B (paper)", 0.974, 0.875, 0.922, None),
    ("Agent-OM", 0.959, 0.883, 0.920, 0.698),
    ("ALIN", 0.942, 0.884, 0.912, 0.70),
    ("LogMapLLM", 0.964, 0.842, 0.899, 0.588),
    ("StringEquiv baseline", 0.997, 0.622, 0.766, 0.0),
]
TASK_NAME = {"ncit-doid": r"NCIt$\rightarrow$DOID", "neoplas": r"SNOMED$\rightarrow$NCIt neoplasms",
             "omim-ordo": r"OMIM$\rightarrow$ORDO", "pharm": r"SNOMED$\rightarrow$NCIt pharm.",
             "body": r"SNOMED$\rightarrow$FMA body"}
MORE_TASKS = ("omim-ordo", "pharm", "body")
SHORT_NAME = {"ncit-doid": r"NCIt$\rightarrow$DOID", "neoplas": "Neoplasms", "omim-ordo": r"OMIM$\rightarrow$ORDO",
              "pharm": "Pharmacology", "body": "Body"}  # figure labels
NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")


def in_words(n):  # small counts in running text, so that "six 2022 runs" is not "6 2022 runs"
    return NUMBER_WORDS[n] if 0 <= n < len(NUMBER_WORDS) else f"{n:,}"


def load(path):
    return json.loads(Path(path).read_text())


def f3(x):
    return f"{x:.3f}"


def ci(c):
    return f"({c[0]:.3f}--{c[1]:.3f})"


def signed(x):
    return f"{x:+.3f}".replace("-", "$-$") if round(x, 3) != 0 else "0.000"


def dci(c):
    return f"({signed(c[0])} to {signed(c[1])})"


# Interval rows sit under their values in a smaller size. sn-jnl sets table text at 8bp, \footnotesize at 7pt
# and \scriptsize at 9pt (larger, unlike standard LaTeX), so \footnotesize is the smaller one here.
def small_ci(c):  # an interval on its own table row, under its value
    return rf"{{\footnotesize ({c[0]:.3f}--{c[1]:.3f})}}"


def small_dci(c):
    return rf"{{\footnotesize [{signed(c[0])}, {signed(c[1])}]}}"


def table(name, colspec, header, rows, caption, label, notes=None, pos="t"):
    lines = [rf"\begin{{table}}[{pos}]", r"\centering", rf"\caption{{{caption}}}", rf"\label{{{label}}}",
             r"\setlength{\tabcolsep}{3.5pt}",
             rf"\begin{{tabular}}{{@{{}}{colspec}@{{}}}}", r"\toprule", header + r" \\", r"\midrule"]
    for r in rows:
        lines.append(r"\midrule" if r == "MID" else r"\addlinespace" if r == "GAP" else r + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    if notes:
        lines.append(rf"\footnotetext{{{notes}}}")  # sn-jnl sets this as a table note (threeparttable)
    lines.append(r"\end{table}")
    (OUT / f"{name}.tex").write_text("\n".join(lines) + "\n")


macros = {}


def macro(name, value):
    macros[name] = value


def kg_track():
    rr = load(KG / "step6" / "replay_runs.json")
    floors, calls, held_floors, held_calls, held_all = [], 0, [], 0, []
    for pair in PAIRS:
        m = load(KG / pair / "metrics.json")
        floors.append(m["instances"]["phase1_2"]["test"]["f1"])
        calls += m["llm"]["calls"]
        h = load(KG / "other-pairs" / pair / "metrics.json")
        held_floors.append(h["instances"]["phase1_2"]["test"]["f1"])
        held_all.append(h["instances"]["phase1_2_3"]["all"]["f1"])  # all reference pages, as OAEI scores
        held_calls += h["llm"]["calls"]
    split, held, off = rr["split: as run"], rr["held-out: as run"], rr["held-out: anchor check off"]
    rows = []
    for i, (pair, short) in enumerate(PAIRS.items()):
        rows.append(" & ".join([short, f3(floors[i]), rf"\textbf{{{f3(split[pair]['f1'])}}}", f3(held_floors[i]),
                                rf"\textbf{{{f3(held[pair]['f1'])}}}",
                                f"{KG_PUBLISHED['DogMa'][i]:.2f}", f"{KG_PUBLISHED['TIM'][i]:.2f}"]))
    rows.append("MID")
    mean = lambda xs: sum(xs) / len(xs)  # noqa: E731
    rows.append(" & ".join(["Mean", f3(mean(floors)), rf"\textbf{{{f3(split['mean']['f1'])}}}", f3(mean(held_floors)),
                            rf"\textbf{{{f3(held['mean']['f1'])}}}",
                            f"{KG_PUBLISHED['DogMa'][5]:.2f}", f"{KG_PUBLISHED['TIM'][5]:.2f}"]))
    rows.append(" & ".join(["\\quad 95\\% CI", "", small_ci(split["mean"]["ci"]), "", small_ci(held["mean"]["ci"]), "", ""]))
    table("tab_kg", "lrrrrrr",
          r" & \multicolumn{2}{c}{Split} & \multicolumn{2}{c}{Held-out} & & \\"
          "\n" r" & \multicolumn{2}{c}{(20\% training)} & \multicolumn{2}{c}{(no own mappings)} & & \\"
          "\n" r"Pair & no LLM & \textbf{kgmatch} & no LLM & \textbf{kgmatch} & DogMa & TIM",
          rows,
          "OAEI Knowledge Graph track (v4): F1 on wiki pages, test split (80\\% of each pair's reference "
          "pages), with bootstrap 95\\% intervals for the means.",
          "tab:kg",
          r"DogMa~\cite{dogma2025} and TIM~\cite{tim2025}: OAEI 2025 results~\cite{oaei2025kg}, on all reference pages; they use no "
          r"reference mappings. On all reference pages the held-out run scores " + f3(mean(held_all)) + ".")
    d = rr["held-out: as run minus split: as run"]
    macro("KgSplitMean", f3(split["mean"]["f1"]))
    macro("KgSplitMeanCI", ci(split["mean"]["ci"]))
    macro("KgHeldMean", f3(held["mean"]["f1"]))
    macro("KgHeldMeanCI", ci(held["mean"]["ci"]))
    macro("KgHeldMinusSplit", signed(d["diff"]))
    macro("KgHeldMinusSplitCI", dci(d["ci"]))
    # Post hoc (the held-out run replayed with the anchor check off): in the text only, not in Table 2.
    changed = [p for p in PAIRS if off[p]["f1"] != held[p]["f1"]]
    assert changed == ["marvelcinematicuniverse-marvel"], changed  # the text says only Marvel changes
    macro("KgHeldCheckOffMean", f3(off["mean"]["f1"]))
    macro("KgHeldCheckOffMeanCI", ci(off["mean"]["ci"]))
    macro("KgMarvelHeld", f3(held[changed[0]]["f1"]))
    macro("KgMarvelHeldCheckOff", f3(off[changed[0]]["f1"]))
    macro("KgHeldAllPages", f3(mean(held_all)))
    macro("KgDogmaMean", f"{KG_PUBLISHED['DogMa'][5]:.2f}")
    macro("KgTimMean", f"{KG_PUBLISHED['TIM'][5]:.2f}")
    recovered = rr["held-out: anchor check off minus held-out: as run"]["diff"] / -d["diff"]
    macro("KgCheckOffShare", f"{100 * recovered:.0f}")  # share of the held-out loss the check-off replay recovers
    macro("KgSplitNoLlmMean", f3(mean(floors)))
    macro("KgSplitCalls", f"{calls:,}")
    macro("KgHeldCalls", f"{held_calls:,}")
    for run in ("split", "held-out"):
        info = load(KG / f"run_info.{run}.json")
        macro("KgMinutes" + ("Split" if run == "split" else "Held"), f"{info['minutes']:.0f}")
    melt = load(KG / "step6" / "melt" / "melt_vs_ours.json")
    worst = max(abs(v["melt"]["f1"] - v["ours_f1"]) for run in melt.values() for pair, kinds in run.items()
                if pair != "mean" for v in kinds.values())
    macro("KgMeltMaxDiff", f"{worst:.6f}")


def phase_rows(edition):
    """Rows of the by-phase table for NCIt -> DOID and neoplasms: our test protocol and the benchmark, with
    bootstrap intervals for the full pipeline. 2022: the frozen runs (intervals from step3/analysis.json);
    2024: the frozen 2024 runs (intervals from bioml2024/analysis.json, whose values must equal metrics.json)."""
    a = load(ONTO / "step3" / "analysis.json") if edition == "2022" else load(ONTO / "bioml2024" / "analysis.json")
    rows = []
    for task in ("ncit-doid", "neoplas"):
        m = load((ONTO if edition == "2022" else ONTO / "bioml2024") / task / "metrics.json")
        bench = m["benchmark"]
        rows.append(rf"\multicolumn{{7}}{{@{{}}l}}{{\textit{{{TASK_NAME[task]}}}}}")
        for phase, name in (("phase1_only", "Phase 1"), ("phase1_2", "Phase 1+2"), ("phase1_2_3", r"\textbf{Phase 1+2+3}")):
            t, b = m["test"]["matching"][phase], bench[phase]
            ba, br = b["all_predictions"], b["reference_sources_only"]
            rows.append(" & ".join([name, f3(t["f1"]), f3(t["accuracy"]),
                                    f3(ba["precision"]), f3(ba["recall"]), f3(ba["f1"]), f3(br["f1"])]))
        key = "frozen" if edition == "2022" else "2024"
        if edition == "2024":
            full = m["test"]["matching"]["phase1_2_3"], bench["phase1_2_3"]
            for k, v in (("test_f1", full[0]["f1"]), ("accuracy", full[0]["accuracy"]),
                         ("bench_all", full[1]["all_predictions"]["f1"]),
                         ("bench_ref", full[1]["reference_sources_only"]["f1"])):
                assert abs(a[task][k]["2024"]["value"] - v) < 1e-9, (task, k)
        rows.append(" & ".join(["\\quad 95\\% CI", small_ci(a[task]["test_f1"][key]["ci"]),
                                small_ci(a[task]["accuracy"][key]["ci"]), "", "",
                                small_ci(a[task]["bench_all"][key]["ci"]), small_ci(a[task]["bench_ref"][key]["ci"])]))
        if task == "ncit-doid":
            rows.append("MID")
    return rows


PHASE_HEADER = (r" & \multicolumn{2}{c}{Test split (ours)} & \multicolumn{4}{c}{Bio-ML benchmark (official)} \\"
                "\n" r"Matcher & F1 & Acc. & P & R & F1 & F1 ref.$^\dagger$")
PHASE_NOTE = r"$^\dagger$Benchmark F1 with predictions restricted to sources in the test reference."


def bioml_2022():
    for task in ("ncit-doid", "neoplas"):
        bench = load(ONTO / task / "metrics.json")["benchmark"]
        macro("Bio" + ("Ncit" if task == "ncit-doid" else "Neo") + "Bench", f3(bench["phase1_2_3"]["all_predictions"]["f1"]))
        macro("Bio" + ("Ncit" if task == "ncit-doid" else "Neo") + "BenchRef",
              f3(bench["phase1_2_3"]["reference_sources_only"]["f1"]))
        macro("Bio" + ("Ncit" if task == "ncit-doid" else "Neo") + "PhaseOneBench",
              f3(bench["phase1_only"]["all_predictions"]["f1"]))
        calls = load(ROOT / "configs" / "ontology_paper.json")["runs"][task]["close_calls"]["all"]
        macro("Bio" + ("Ncit" if task == "ncit-doid" else "Neo") + "CloseCalls", f"{calls:,}")
    caption = ("Bio-ML {}, equivalence matching, semi-supervised setting: the frozen runs, by phase. Our protocol "
               "scores the test split's sources; the benchmark scores every predicted pair with the training "
               "mappings ignored (checked against DeepOnto). Bootstrap 95\\% intervals.")
    # The article shows the 2024 runs; the 2022 runs (whose errors Section 7 samples) go to Online Resource 1.
    table("tab_bioml_phases", "lrrrrrr", PHASE_HEADER, phase_rows("2024"),
          caption.format("2024") + " Online Resource~1 gives the 2022 runs.", "tab:bioml-phases", PHASE_NOTE)
    esm_table("tab_bioml2022", "lrrrrrr", [PHASE_HEADER.replace(r"$^\dagger$", "") + r" \\"], phase_rows("2022"),
              caption.format("2022") + " " + PHASE_NOTE.replace(r"$^\dagger$", r"F1 ref.: "), "tab:bioml2022")
    bioml_published()


def bioml_published():
    """Published results. The article shows the 2024 edition; the 2022 runs and that year's official entries
    went to Online Resource 1 on 2026-12-06 (critical review, item 4), to make room for the routing table."""
    rows, rows22 = [], []
    for task in ("ncit-doid", "neoplas"):
        for ed, path, out in (("2024", ONTO / "bioml2024" / task / "metrics.json", rows),
                              ("2022", ONTO / task / "metrics.json", rows22)):
            out.append(rf"\multicolumn{{4}}{{@{{}}l}}{{\textit{{{TASK_NAME[task]}}}}}")
            b = load(path)["benchmark"]["phase1_2_3"]
            a, r = b["all_predictions"], b["reference_sources_only"]
            out.append(" & ".join([r"\textbf{kgmatch, frozen}", f3(a["precision"]), f3(a["recall"]),
                                   rf"\textbf{{{f3(a['f1'])}}}"]))
            out.append(" & ".join(["kgmatch, frozen, ref.\\ sources only", f3(r["precision"]),
                                   f3(r["recall"]), f3(r["f1"])]))
            for name, e, p, rc, f in BIOML_PUBLISHED[task]:
                if e == ed:
                    out.append(" & ".join([cited(name), f3(p), f3(rc), f3(f)]))
            if task == "ncit-doid":
                out.append("MID")
    mila_ncit = next(x for x in BIOML_PUBLISHED["ncit-doid"] if x[0].startswith("MILA"))
    assert abs(2 * mila_ncit[2] * mila_ncit[3] / (mila_ncit[2] + mila_ncit[3]) - mila_ncit[4]) < 5e-4
    un = BIOML_UNSUPERVISED
    table("tab_bioml_published", "lrrr", r"System & P & R & F1", rows,
          "Bio-ML 2024, semi-supervised global matching against published results. Online Resource~1 gives "
          "the frozen 2022 runs against that year's entries; the editions score the same classes and mappings "
          "(Section~\\ref{sec:protocol-data}).",
          "tab:bioml-published",
          notes="Published scores are from the official results pages~\\cite{bioml2024results}, "
          "except the rows marked (paper) and Matcha-DL 2023--24, which are from the semi-supervised tables "
          "of the MILA paper~\\cite{mila2025}. For NCIt$\\rightarrow$DOID that paper prints an F1 of "
          f"{MILA_PRINTED_F1_NCIT:.3f}; its precision and recall give {mila_ncit[4]:.3f}, shown here. "
          "GenOM~\\cite{genom2025} reports only the unsupervised setting, which scores the whole reference and "
          "so does not apply to a matcher trained on 30\\% of it. There it scores "
          f"{un['ncit-doid']['GenOM'][2]:.3f} on NCIt$\\rightarrow$DOID and {un['neoplas']['GenOM'][2]:.3f} on "
          f"neoplasms (2024 data, 32B model), and MILA {un['ncit-doid']['MILA'][2]:.3f} and "
          f"{un['neoplas']['MILA'][2]:.3f}.")
    esm_table("tab_bioml_published2022", "lrrr", [r"System & P & R & F1 \\"], rows22,
              "Bio-ML 2022, semi-supervised global matching: the frozen 2022 runs against the official 2022 "
              "entries~\\cite{bioml2022results}. The article reports the 2024 runs; "
              "Table~\\ref{tab:bioml2024} compares the two editions.",
              "tab:bioml-published2022")


def examples_ablation():
    a = load(ONTO / "ablation_no_demos" / "analysis.json")
    an = load(ONTO / "ablation_no_demos" / "analysis_anatomy.json")
    rows = []
    names = {"test_f1": "test F1", "accuracy": "accuracy", "bench_all": "benchmark F1", "bench_ref": "benchmark F1, ref.\\ src."}

    def block(title, data, metrics):
        rows.append(rf"\multicolumn{{6}}{{@{{}}l}}{{\textit{{{title}}}}}")
        for k, name in metrics:
            t = data[k]
            rows.append(" & ".join([name, f3(t["first"]["value"]), f3(t["no_demos"]["value"]), f3(t["frozen"]["value"]),
                                    signed(t["frozen_minus_no_demos"]["value"]), signed(t["no_demos_minus_first"]["value"])]))
            rows.append(" & ".join(["", "", "", "", small_dci(t["frozen_minus_no_demos"]["ci"]),
                                    small_dci(t["no_demos_minus_first"]["ci"])]))

    for task in ("ncit-doid", "neoplas"):
        block(TASK_NAME[task], a[task], names.items())
        rows.append("MID")
    block("Anatomy", an, (("test_f1", "test F1"), ("accuracy", "accuracy"), ("oaei_all", "OAEI F1")))
    table("tab_examples", "lrrrrr",
          r"Metric & First & No ex. & Frozen & Examples & Everything else",
          rows,
          "Labelled ablation, run after the frozen runs: the frozen settings without solved examples. "
          "``Examples'' is frozen minus no examples; ``everything else'' is no examples minus the first "
          "(hand-written) run, which on Anatomy also includes the string rules and the encoder. Paired "
          "bootstrap 95\\% intervals.",
          "tab:examples")
    macro("NeoExamplesAcc", signed(a["neoplas"]["accuracy"]["frozen_minus_no_demos"]["value"]))
    macro("NeoExamplesBench", signed(a["neoplas"]["bench_all"]["frozen_minus_no_demos"]["value"]))
    macro("NeoExamplesBenchRef", signed(a["neoplas"]["bench_ref"]["frozen_minus_no_demos"]["value"]))
    macro("AnaExamplesOaei", signed(an["oaei_all"]["frozen_minus_no_demos"]["value"]))
    macro("AnaNoExamplesOaei", f3(an["oaei_all"]["no_demos"]["value"]))


def neoplasms_partial():
    n = load(ONTO / "neoplasms_reporting.json")
    fp, est = n["full_pipeline"], n["estimated_benchmark_precision"]
    macro("NeoClasses", f"{n['classes']:,}")
    macro("NeoMapped", f"{n['with_a_mapping']:,}")
    macro("NeoMappedShare", f"{100 * n['with_a_mapping_share']:.1f}")
    macro("NeoFalsePositives", f"{fp['false_positives']:,}")
    macro("NeoFpNoMapping", f"{fp['no mapping']:,}")
    macro("NeoFpWrongTarget", f"{fp['wrong target, in reference']:,}")
    macro("NeoPrecisionOnRef", f3(fp["precision_on_reference_classes"]))
    macro("NeoSampleEquivalent", str(est["sample"]["equivalent"]))
    macro("NeoSampleN", str(est["sample"]["n"]))
    # Share of benchmark false positives on classes with no mapping (abstract): the same in both editions.
    fps = load(ONTO / "bioml2024" / "analysis.json")["neoplas"]["false_positives"]
    share = {ed: f"{100 * x['no mapping'] / sum(x.values()):.0f}" for ed, x in fps.items()}
    assert fps["2022"]["no mapping"] == fp["no mapping"] and sum(fps["2022"].values()) == fp["false_positives"]
    assert share["2022"] == share["2024"], share
    macro("NeoFpUnmappedShare", share["2024"])
    k, n_s = est["sample"]["equivalent"], est["sample"]["n"]
    lo, hi = wilson(k, n_s)
    macro("NeoSampleShare", f"{k / n_s:.2f}")
    macro("NeoSampleShareCI", f"({lo:.2f}--{hi:.2f})")
    macro("NeoEstPrecision", f"{est['value']:.2f}")
    macro("NeoEstPrecisionCI", f"({est['ci'][0]:.2f}--{est['ci'][1]:.2f})")
    macro("NeoMeasuredPrecision", f3(est["measured"]))


def anatomy():
    s = load(ONTO / "step5" / "analysis.json")
    rows = []
    for name, key in (("kgmatch, first run (hand-written text and rules)", "first"), (r"\textbf{kgmatch, frozen (generic)}", "frozen")):
        v = s["oaei_all"][key]
        rows.append(" & ".join([name, f3(v["precision"]), f3(v["recall"]), f3(v["value"]), f3(s["recall_plus"][key])]))
        if key == "frozen":
            rows.append(" & & & " + small_ci(v["ci"]) + " & ")
    for name, p, r, f, rp in ANATOMY_PUBLISHED:
        rows.append(" & ".join([cited(name), f3(p), f3(r), f3(f), "--" if rp is None else f"{rp:.3f}"]))
    table("tab_anatomy", "lrrrr", r"System & P & R & F1 & Recall+", rows,
          "OAEI Anatomy, whole reference (1,516 pairs). kgmatch tunes on 20\\% of the source classes' "
          "reference pairs, so its whole-reference score is not like-for-like with unsupervised OAEI systems. "
          "Other systems: OAEI 2025 results~\\cite{oaei2025anatomy}, except MILA~\\cite{mila2025}.",
          "tab:anatomy", pos="htbp")
    macro("AnaFrozenOaei", f3(s["oaei_all"]["frozen"]["value"]))
    macro("AnaFirstOaei", f3(s["oaei_all"]["first"]["value"]))
    macro("AnaFrozenPrecision", f3(s["oaei_all"]["frozen"]["precision"]))


def human_check():
    """Agreement between the AI assistant's first judgements and the blind human check
    (kgmatch results/human_check/: agreement_blind.json is the score of the workbook as first
    returned; agreement.json and the two manual_judgments.csv files hold the checker's verdicts
    after they corrected entry slips that contradicted their own notes)."""
    import csv
    hc = R / "human_check"
    blind, final = load(hc / "agreement_blind.json")["overall"], load(hc / "agreement.json")
    assert blind["judged"] == blind["of"] == final["overall"]["judged"] == final["overall"]["of"]
    macro("HcN", str(final["overall"]["judged"]))
    macro("HcBlindAgree", str(blind["agree"]))
    macro("HcBlindKappa", f"{blind['pooled_kappa']:.2f}")
    macro("HcAgree", str(final["overall"]["agree"]))
    macro("HcKappa", f"{final['overall']['pooled_kappa']:.2f}")
    for key, sheet in (("Neo", "B1 Neoplasms unmapped"), ("Kg", "K1 KG unjudged"),
                       ("None", "B3 Bio-ML LLM none"), ("Wrong", "B4 Bio-ML wrong target")):
        s = final["per_sheet"][sheet]
        assert s["judged"] == 30
        macro(f"HcAgree{key}", str(s["agree"]))
    # Slips: cases whose checker verdict changed after the first scoring; no verdict was settled
    # against the checker, so the article's figures are the checker's verdicts throughout.
    was = {r["case"]: r["reader"] for r in csv.DictReader(open(hc / "disagreements_blind.csv"))}
    now = {}
    for r in csv.DictReader(open(ONTO / "step4" / "manual_judgments.csv")):
        now[r["id"]] = r
    for r in csv.DictReader(open(KG / "step6" / "manual_judgments.csv")):
        now[f"{r['group']}-{int(r['id']):02d}"] = r
    assert len(now) == final["overall"]["judged"]
    assert all(r["verdict"] == r["verdict_reader"] and not r["settled_reason"] for r in now.values())
    slipped = [c for c, r in now.items() if was.get(c, r["verdict_ai"]) != r["verdict_reader"]]
    assert final["overall"]["agree"] - blind["agree"] <= len(slipped)
    assert all(c.startswith("wrong-") for c in slipped), slipped  # the text says: all on the wrong-target sample
    macro("HcSlips", str(len(slipped)))
    # Online Resource 3: agreement per sample, as returned and after the checker's corrections.
    per_blind = load(hc / "agreement_blind.json")["per_sheet"]
    kappa = lambda x: "--" if x is None else f"{x:.2f}".replace("-", "$-$")  # noqa: E731
    names = {"B1 Neoplasms unmapped": "Neoplasms: predictions for unmapped classes",
             "B2 NCIt unmapped": TASK_NAME["ncit-doid"] + ": predictions for unmapped classes",
             "B3 Bio-ML LLM none": "Bio-ML: the LLM answered ``none''",
             "B4 Bio-ML wrong target": "Bio-ML: a target other than the reference's",
             "K1 KG unjudged": "KG track: predictions the reference cannot judge",
             "K2 KG anchors": "KG track: anchor errors",
             "K3 KG LLM": "KG track: LLM-step errors",
             "K4 KG outside": "KG track: pages outside the reference"}
    assert set(names) == set(final["per_sheet"]) == set(per_blind)
    rows = []
    for sheet, name in names.items():
        b, f = per_blind[sheet], final["per_sheet"][sheet]
        rows.append(f"{name} & {f['judged']} & {b['agree']} & {kappa(b['kappa'])} & {f['agree']} & {kappa(f['kappa'])}")
    rows += ["MID", f"All (pooled $\\kappa$) & {final['overall']['judged']} & {blind['agree']} & "
                    f"{kappa(blind['pooled_kappa'])} & {final['overall']['agree']} & {kappa(final['overall']['pooled_kappa'])}"]
    esm_table("tab_human_check", "lrrrrr",
              [r" & & \multicolumn{2}{c}{As returned} & \multicolumn{2}{c}{After corrections} \\",
               r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}", r"Sample & $n$ & Agree & $\kappa$ & Agree & $\kappa$ \\"],
              rows,
              r"Agreement between the AI assistant's first judgements of the sampled errors and the blind human "
              rf"check (Section~{article_ref('sec:protocol-ai', '4.6')} of the article): cases given the same "
              r"verdict, and Cohen's $\kappa$. \emph{As returned}: the checker's workbook as first scored. "
              rf"\emph{{After corrections}}: after the checker corrected {len(slipped)} wrong-target verdicts that "
              r"their own notes contradicted; the article uses these verdicts.",
              "tab:human-check")


def wilson(k, n, z=1.96):
    p = k / n
    centre, half = p + z * z / (2 * n), z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5
    return (centre - half) / (1 + z * z / n), (centre + half) / (1 + z * z / n)


def kg_components():
    """Component ablations (step 4, bounds without new LLM calls, accept 99%, budget 2%)."""
    b = load(KG / "step4" / "bounds.json")
    s = load(KG / "step4" / "ablation_summary.json")

    def summary(per_pair):  # the file's own "mean" entry (floor and ceiling averaged, calls summed)
        m = per_pair["mean"]
        return m["floor"], m["ceiling"], m["calls"]

    rows = []
    variants = [("All components", summary(b["split accept 99.0% budget 2%"])),
                ("Without the pair scorer (route on fused score)", summary(b["split without the pair scorer (fused score)"])),
                ("Without link-based candidates", summary(b["split without link-based candidates"]))]
    for key, name in (("without dense scores", "Without dense scores"), ("hub cut 250 in-links", "Hub cut 250 in-links"),
                      ("hub cut 4,000 in-links", "Hub cut 4,000 in-links")):
        v = s[key]
        variants.append((name, (v["floor"], v["ceiling"], v["calls"])))
    for name, (fl, ce, calls) in variants:
        rows.append(" & ".join([name, f3(fl), f3(ce), f"{calls:,}"]))
    table("tab_kg_components", "lrrr", r"Variant & Floor & Ceiling & LLM calls", rows,
          "KG track, component ablations without new LLM calls (split setting, test split, mean of five "
          "pairs, accept 99\\% and budget 2\\% as when these variants were run; the frozen router accepts at 97\\%). Floor: F1 without the LLM. Ceiling: F1 if every LLM answer "
          "were right. Calls: page questions and anchor checks.",
          "tab:kg-components")
    base, noscorer = variants[0][1], variants[1][1]
    macro("KgScorerCallSaving", f"{100 * (1 - base[2] / noscorer[2]):.0f}")
    r = load(KG / "step4" / "replay_kgtrack.json")
    mean_f1 = lambda d: sum(v["f1"] for k, v in d.items() if k != "schema" and isinstance(v, dict) and "f1" in v) / 5  # noqa: E731
    macro("KgOneToOneGain", signed(mean_f1(r["as run"]) - mean_f1(r["no 1:1"])))
    rr = load(KG / "step6" / "replay_runs.json")
    macro("KgAnchorCheckGain", signed(-rr["split: anchor check off minus split: as run"]["diff"]))


def errors_by_stage():
    """Share of misses (FN) and false positives (FP) by stage: KG split run and both Bio-ML tasks."""
    stages = ["Anchors and auto-accept", "Candidates and routing", "LLM", "1:1 step",
              "Several reference targets", "Prediction outside the reference"]
    kg_map = {"anchor: exact-label target is wrong": 0, "anchor: re-pointed by the anchor check to a wrong page": 0,
              "auto-accept: wrong target": 0, "lost in the 1:1 step": 3,
              "no candidate: reference page never generated": 1,
              "rejected: reference page was a candidate but scored below the cut": 1,
              "LLM shortlist: reference page not among the 5 shown": 2, "LLM: answered none": 2,
              "LLM: picked another candidate": 2, "outside page mapped to a reference target": 5}
    onto_map = {"anchor_wrong": 0, "accept_wrong": 0, "no_candidate": 1, "rejected": 1, "llm_shortlist": 2,
                "llm_none": 2, "llm_other": 2, "one_to_one": 3, "several_targets": 4,
                "outside_anchor": 5, "outside_accept": 5, "outside_llm": 5}
    cols = {}
    kg = load(KG / "step6" / "errors.json")["split"]
    fn, fp = [0] * 6, [0] * 6
    for pair in PAIRS:
        for cause, v in kg[pair]["causes"].items():
            fn[kg_map[cause]] += v["fn"]
            fp[kg_map[cause]] += v["fp"]
    cols["kg"] = (fn, fp)
    # Bio-ML: the frozen 2024 runs (bioml2024/errors_2024.py runs step4/errors.py's attribution on them).
    # The sampled judgements of Section 7 stay on the 2022 runs (step4/), which make the same prediction
    # for most source classes; the shares go in the text.
    onto = load(ONTO / "bioml2024" / "errors.json")
    a24 = load(ONTO / "bioml2024" / "analysis.json")
    for task, key in (("ncit-doid", "Ncit"), ("neoplas", "Neo")):
        macro(f"{key}SameShareTwentyFour", f"{100 * a24[task]['same_prediction'] / a24[task]['sources']:.0f}")
        m24 = load(ONTO / "bioml2024" / task / "metrics.json")["test"]["matching"]["phase1_2_3"]
        assert all(onto[task]["test"][k] == m24[k] for k in ("tp", "predicted", "reference")), task
    for task in ("ncit-doid", "neoplas"):
        fn, fp = [0] * 6, [0] * 6
        for cause, v in onto[task]["causes"].items():
            fn[onto_map[cause]] += v["fn"]
            fp[onto_map[cause]] += v["fp"]
        cols[task] = (fn, fp)
    pct = lambda x, tot: f"{100 * x / tot:.0f}\\%" if tot else "--"  # noqa: E731
    rows = []
    for i, st in enumerate(stages):
        cells = [st]
        for fn, fp in cols.values():
            cells += [pct(fn[i], sum(fn)), pct(fp[i], sum(fp))]
        rows.append(" & ".join(cells))
    rows.append("MID")
    rows.append(" & ".join(["Total (count)"] + [f"{sum(c[0]):,} & {sum(c[1]):,}" for c in cols.values()]))
    heading = {"kg": "KG track", "ncit-doid": TASK_NAME["ncit-doid"], "neoplas": "Neoplasms"}
    header = (" & " + " & ".join(rf"\multicolumn{{2}}{{c}}{{{heading[k]}}}" for k in cols) + r" \\"
              + "".join(rf"\cmidrule(lr){{{2 * i + 2}-{2 * i + 3}}}" for i in range(len(cols))) + "\n"
              + "Stage" + " & FN & FP" * len(cols))
    table("tab_errors", "l" + r">{\raggedleft\arraybackslash}p{7.5mm}" * (2 * len(cols)), header, rows,
          "Where the errors come from, on the test splits of the frozen runs (KG track: the split run; "
          "Bio-ML: the 2024 runs): "
          "the share of misses (FN) and of false positives (FP) by the stage that caused them. "
          "Neoplasms is SNOMED$\\rightarrow$NCIt.",
          "tab:errors")
    neo = cols["neoplas"]
    macro("NeoSeveralTargetsFnShare", f"{100 * neo[0][4] / sum(neo[0]):.0f}")
    kgc = cols["kg"]
    macro("KgLlmFnShare", f"{100 * kgc[0][2] / sum(kgc[0]):.0f}")
    macro("KgBeforeLlmFnShare", f"{100 * kgc[0][1] / sum(kgc[0]):.0f}")
    macro("KgAnchorFnShare", f"{100 * kgc[0][0] / sum(kgc[0]):.0f}")


def kg_coverage_and_llm():
    c = load(KG / "step6" / "coverage.json")["split"]
    pred = sum(v["predictions"] for v in c.values())
    judged = sum(v["judged"] for v in c.values())
    macro("KgJudgedShare", f"{100 * judged / pred:.0f}")
    import csv
    rows = [r for r in csv.DictReader(open(KG / "step6" / "manual_judgments.csv")) if r["group"] == "unjudged"]
    n = len(rows)
    correct = sum(r["verdict"] == "correct" for r in rows)
    plausible = sum(r["verdict"] == "plausible" for r in rows)
    lo, hi = wilson(correct, n)
    macro("KgUnjudgedN", str(n))
    macro("KgUnjudgedStrict", f"{correct / n:.2f}")
    macro("KgUnjudgedStrictCI", f"({lo:.2f}--{hi:.2f})")
    lo, hi = wilson(correct + plausible, n)
    macro("KgUnjudgedLenient", f"{(correct + plausible) / n:.2f}")
    macro("KgUnjudgedLenientCI", f"({lo:.2f}--{hi:.2f})")
    e = load(KG / "step6" / "errors.json")["split"]
    tp, fp = sum(e[p]["tp"] for p in PAIRS), sum(e[p]["fp"] for p in PAIRS)
    macro("KgJudgedPrecision", f3(tp / (tp + fp)))
    for run, d in (("Split", KG), ("Held", KG / "other-pairs")):
        m = load(d / "marvelcinematicuniverse-marvel" / "metrics.json")["llm"]
        macro(f"KgMarvelLlmAcc{run}", f"{m['test_reference_right'] / m['test_reference_questions']:.2f}")
    melt = load(KG / "step6" / "melt" / "melt_vs_ours.json")["split"]["mean"]
    macro("KgClassFscore", f3(melt["class"]))
    macro("KgPropertyFscore", f3(melt["property"]))
    held = load(KG / "step6" / "errors.json")["held-out"]["marvelcinematicuniverse-marvel"]["causes"]
    macro("KgMarvelRepointBreaks", str(held["anchor: re-pointed by the anchor check to a wrong page"]["fn"]))


def extra_numbers():
    """Single figures cited in the text."""
    r = load(KG / "step4" / "replay_kgtrack.json")
    macro("KgFirstRunMean", f3(sum(v["f1"] for k, v in r["as run"].items() if k in PAIRS) / len(PAIRS)))
    # The first run also routed at accept 99%; its answers kept to the pages the frozen routing
    # (97%, 2%) asks are the like-for-like comparison with the frozen run's text.
    macro("KgFirstRunReplay", f3(r["accept 97%, budget 2%"]["mean"]["f1"]))
    macro("KgFirstRunReplayCI", ci(r["accept 97%, budget 2%"]["mean"]["ci"]))
    d = load(KG / "step4" / "first_run_diff.json")["total"]  # first_run_diff.py: pages, shortlists, examples
    assert d["pages_frozen"] == sum(load(KG / "summary.json")[p]["routing"]["llm"] for p in PAIRS)
    assert d["max_demos_differ"] == 1  # the text says "one of its three solved examples"
    macro("KgFirstRunExtraPages", f"{d['pages_first'] - d['pages_frozen']:,}")
    macro("KgFirstRunShortlistShare", f"{100 * d['shortlist_changed'] / d['pages_frozen']:.0f}")
    macro("KgFirstRunDemoPairs", in_words(d["pairs_with_a_different_demo"]))
    neo = load(ONTO / "neoplas" / "metrics.json")["benchmark"]["phase1_only"]["reference_sources_only"]
    macro("BioNeoPhaseOneBenchRef", f3(neo["f1"]))
    a = load(ONTO / "ablation_no_demos" / "analysis.json")
    for task, key in (("neoplas", "Neo"), ("ncit-doid", "Ncit")):
        for split in ("val", "test"):
            cc = a[task]["close_call_accuracy"][split]
            pts = lambda x: f"{100 * x:+.1f}".replace("-", "$-$")  # noqa: E731
            macro(f"{key}ExamplesCloseCall{split.capitalize()}", pts(cc["frozen_minus_no_demos"]["value"]))
            macro(f"{key}TextCloseCall{split.capitalize()}", pts(cc["no_demos_minus_first"]["value"]))
    text_effect = max(abs(a[t][m]["no_demos_minus_first"]["value"]) for t in ("ncit-doid", "neoplas")
                      for m in ("test_f1", "accuracy", "bench_all", "bench_ref"))
    macro("TextEffectMaxPoints", f"{100 * text_effect:.1f}")
    import csv
    rows = list(csv.DictReader(open(ONTO / "step4" / "manual_judgments.csv")))
    count = lambda g, v: sum(r["id"].rsplit("-", 1)[0] == g and r["verdict"] == v for r in rows)  # noqa: E731
    size = lambda g: sum(r["id"].rsplit("-", 1)[0] == g for r in rows)  # noqa: E731
    macro("OntoWrongN", str(size("wrong")))
    macro("OntoWrongRefDoubtful", str(count("wrong", "reference doubtful")))
    macro("OntoWrongKgmatch", str(count("wrong", "kgmatch wrong")))
    macro("OntoNoneN", str(size("none")))
    macro("OntoNoneTooStrict", str(count("none", "LLM too strict")))
    macro("OntoNoneDefensible", str(count("none", "both defensible")))
    macro("OntoNoneRefDoubtful", str(count("none", "reference doubtful")))
    assert count("none", "LLM too strict") + count("none", "both defensible") + count("none", "reference doubtful") == size("none")
    macro("NcitOutsideEquivalent", str(count("outside_ncit", "equivalent")))
    macro("NcitOutsideN", str(size("outside_ncit")))
    q = load(R / "ontology_step2" / "step2_summary.json")["questions"]
    macro("StepTwoNcitQuestions", str(q["ncit-doid"]["n"]))
    macro("StepTwoNeoQuestions", str(q["neoplas"]["n"]))
    macro("StepTwoAnatomyQuestions", str(q["anatomy"]["n"]))
    macro("KgSplitQuestions", str(load(KG / "step3" / "names.json")["questions"]))
    macro("KgHeldQuestions", str(load(KG / "step3" / "ho-none.json")["questions"]))
    u = load(ONTO / "bioml2024" / "unused_classes.json")
    for task, key in (("ncit-doid", "Ncit"), ("neoplas", "Neo")):
        for side in ("source", "target"):
            macro(f"{key}Unused{side.capitalize()}", f"{u[task][side]['unused']:,}")


def datasets():
    """Dataset sizes as the frozen runs saw them (query entities, reference pairs, labels used)."""
    import sys
    sys.path.insert(0, str(ROOT))
    from kgmatch.ontology import load_reference
    from kgmatch.pipeline import PRESETS
    rows = [r"\multicolumn{4}{@{}l}{\textit{OAEI Knowledge Graph track (v4): wiki pages}}"]
    for pair, short in PAIRS.items():
        m = load(KG / pair / "metrics.json")
        ref_all = m["instances"]["phase1_2_3"]["all"]["reference"]
        ref_test = m["instances"]["phase1_2_3"]["test"]["reference"]
        rows.append(" & ".join([short, f"{m['routing']['queries']:,}", f"{ref_all:,}", f"{ref_all - ref_test:,}"]))
    rows.append(r"\multicolumn{4}{@{}l}{\textit{Bio-ML, semi-supervised: classes}}")
    for task in ("ncit-doid", "neoplas") + MORE_TASKS:
        m = load(ONTO / task / "metrics.json") if task in ("ncit-doid", "neoplas") else \
            load(ONTO / "bioml2024" / task / "metrics.json")
        sources = sum(m["test"]["routing"].values()) + m["validation"]["sources"]
        test = sum(len(t) for t in load_reference(PRESETS[task]["reference"]).values())
        train = sum(len(t) for t in load_reference(PRESETS[task]["validation_reference"]).values())
        rows.append(" & ".join([TASK_NAME[task], f"{sources:,}", f"{test + train:,}", f"{train:,}"]))
    table("tab_datasets", "lrrr", r"Dataset & Source entities & Reference pairs & Used for training", rows,
          "Datasets. Source entities are the query wiki's pages or the source ontology's classes. Used for "
          "training: for the KG track, the validation split (20\\% of each pair's reference pages); for Bio-ML, the "
          "training mappings (30\\%). Everything else is test data. The 2024 edition scores the same "
          "classes; its added context classes are outside the task (Section~\\ref{sec:protocol-data}).",
          "tab:datasets")


def bioml_2024():
    """Bio-ML 2024 against 2022 on the same classes (results/ontology_paper/bioml2024/analysis.json, written
    by bioml2024/analyse.py after the runs). Skipped until that file exists; BIOML2024_ANALYSIS may point
    at another analysis file (e.g. one built from a dry run) to test the table."""
    import os
    path = Path(os.environ.get("BIOML2024_ANALYSIS", ONTO / "bioml2024" / "analysis.json"))
    if not path.exists():  # a visible placeholder until the 2024 runs are scored
        (OUT / "tab_bioml2024.tex").write_text(
            "\\todo{Bio-ML 2024 table: run the 2024 runs, then bioml2024/analyse.py, then make\\_numbers.py}\n")
        return
    a = load(path)
    names = (("test_f1", "test F1"), ("accuracy", "accuracy"), ("bench_all", "benchmark F1"),
             ("bench_ref", "benchmark F1, ref.\\ src."))
    rows = []
    for task in ("ncit-doid", "neoplas"):
        if task not in a:
            continue
        rows.append(rf"\multicolumn{{4}}{{@{{}}l}}{{\textit{{{TASK_NAME[task]}}}}}")
        for k, name in names:
            t = a[task][k]
            rows.append(" & ".join([name, f3(t["2022"]["value"]), f3(t["2024"]["value"]),
                                    signed(t["2024_minus_2022"]["value"])]))
            rows.append(" & ".join(["", small_ci(t["2022"]["ci"]), small_ci(t["2024"]["ci"]),
                                    small_dci(t["2024_minus_2022"]["ci"])]))
        key = "Ncit" if task == "ncit-doid" else "Neo"
        macro(f"Bio{key}BenchTwentyFour", f3(a[task]["bench_all"]["2024"]["value"]))
        macro(f"Bio{key}BenchRefTwentyFour", f3(a[task]["bench_ref"]["2024"]["value"]))
        macro(f"Bio{key}UnusedClasses", f"{a[task]['left_out_as_unused']:,}")
        macro(f"Bio{key}BenchTwentyFourCI", ci(a[task]["bench_all"]["2024"]["ci"]))
        macro(f"Bio{key}BenchDiffTwentyFour", signed(a[task]["bench_all"]["2024_minus_2022"]["value"]))
        macro(f"Bio{key}BenchDiffTwentyFourCI", dci(a[task]["bench_all"]["2024_minus_2022"]["ci"]))
        macro(f"Bio{key}BenchDiffTwentyFourAbs", f3(abs(a[task]["bench_all"]["2024_minus_2022"]["value"])))
        macro(f"Bio{key}CloseCallsTwentyFour", f"{a[task]['routes']['2024']['llm']:,}")
        macro(f"Bio{key}AnchoredTwentyTwo", f"{a[task]['routes']['2022']['anchor']:,}")
        macro(f"Bio{key}AnchorToLlmTwentyFour", f"{a[task]['route_changes'].get('anchor -> llm', 0):,}")
        macro(f"Bio{key}SamePredictions", f"{a[task]['same_prediction']:,}")
        macro(f"Bio{key}Sources", f"{a[task]['sources']:,}")
        macro(f"Bio{key}FpNoMappingTwentyFour", f"{a[task]['false_positives']['2024']['no mapping']:,}")
        syn = a[task]["settings"]["2024"]["anchors"]["exact synonym"]
        macro(f"Bio{key}SynonymMatchesTwentyFour", f"{syn['val_matches']:,}")
        macro(f"Bio{key}SynonymPrecisionTwentyFour", f3(syn["val_precision"]))
        for ed, path in (("", ONTO / task / "metrics.json"), ("TwentyFour", ONTO / "bioml2024" / task / "metrics.json")):
            b = load(path)["benchmark"]
            macro(f"Bio{key}BenchP{ed}", f3(b["phase1_2_3"]["all_predictions"]["precision"]))
            macro(f"Bio{key}BenchR{ed}", f3(b["phase1_2_3"]["all_predictions"]["recall"]))
            if ed:
                macro(f"Bio{key}PhaseOneBench{ed}", f3(b["phase1_only"]["all_predictions"]["f1"]))
        if task == "ncit-doid":
            rows.append("MID")
    esm_table("tab_bioml2024", "lrrr", [r"Metric & 2022 & 2024 & 2024 $-$ 2022 \\"], rows,
          "Bio-ML 2024 against 2022, frozen settings, on the same source classes and split (the 2024 "
          "context classes marked \\texttt{use\\_in\\_alignment = false} are left out, as the official "
          "evaluation ignores them). Bootstrap 95\\% intervals; the difference is paired.",
          "tab:bioml2024")


# Charts (pgfplots, drawn in the paper's own fonts). Colours: categorical slots 1 and 2 of the dataviz
# reference palette (blue #257DE0, orange #F47230; validated: CVD dE 26.6, normal-vision dE 35.2). The orange
# is below 3:1 on white, so each series also has its own marker and a legend. Grays de-emphasise the routes
# that skip the LLM. Colours are defined in main.tex (vizblue, vizorange, vizgray*). Text stays black; \scriptsize
# is 9pt in sn-jnl (larger than \footnotesize), so the charts use \footnotesize.
PHASES = (("phase1_only", "1"), ("phase1_2", "1--2"), ("phase1_2_3", "1--3"))


def fig_ranking():
    """Benchmark F1 against F1 on reference sources only, by phase, for the five frozen Bio-ML 2024 runs: against
    Phase 1 alone, the full pipeline scores lower under the benchmark but higher on reference sources on
    neoplasms, pharmacology and body (the ranking reversal of Section 7), and higher on both on NCIt -> DOID
    and OMIM -> ORDO; on pharmacology Phases 1-2 score higher than all three on both."""
    panels = [(SHORT_NAME[t], ONTO / "bioml2024" / t) for t in BIO24]
    b = {t: load(ONTO / "bioml2024" / t / "metrics.json")["benchmark"] for t in BIO24}
    for t in BIO24:
        assert b[t]["protocol"].startswith("Bio-ML"), t
    lo = min(b[t][ph][k]["f1"] for t in BIO24 for ph, _ in PHASES for k in ("all_predictions", "reference_sources_only"))
    assert lo >= 0.50, lo  # the y axis below starts at 0.50
    rev = lambda t, k: b[t]["phase1_only"][k]["f1"] > b[t]["phase1_2_3"][k]["f1"]  # noqa: E731
    assert [t for t in BIO24 if rev(t, "all_predictions") and not rev(t, "reference_sources_only")] == \
        ["neoplas", "pharm", "body"]
    assert all(b[t]["phase1_2_3"][k]["f1"] > b[t]["phase1_2"][k]["f1"] for t in ("ncit-doid", "omim-ordo")
               for k in ("all_predictions", "reference_sources_only"))
    assert all(b["pharm"]["phase1_2_3"][k]["f1"] < b["pharm"]["phase1_2"][k]["f1"]
               for k in ("all_predictions", "reference_sources_only"))
    macro("BioNeoPhaseOneBenchRefTwentyFour", f3(b["neoplas"]["phase1_only"]["reference_sources_only"]["f1"]))
    lines = [r"\begin{tikzpicture}[font=\footnotesize]",
             rf"\begin{{groupplot}}[group style={{group size={len(panels)} by 1, horizontal sep=3mm, y descriptions at=edge left}},",
             r"  width=20mm, height=34mm, scale only axis, ymin=0.50, ymax=0.96, ytick={0.50,0.60,...,0.90},",
             r"  yticklabel style={/pgf/number format/.cd, fixed, fixed zerofill, precision=2},",
             r"  symbolic x coords={1,1--2,1--3}, xtick=data, enlarge x limits=0.18,",
             r"  tick label style={font=\footnotesize}, title style={font=\footnotesize, yshift=-1mm, text height=1.6ex, text depth=0.3ex},",
             r"  ymajorgrids, major grid style={line width=0.2pt, draw=black!12}, axis line style={draw=black!35},",
             r"  tick style={draw=none}, axis x line*=bottom, axis y line*=left,",
             r"  every axis plot/.append style={line width=1pt, mark size=1.6pt}]"]
    for k, (t, (title, _)) in enumerate(zip(BIO24, panels)):
        opts = f"title={{{title}}}" + (", ylabel={F1}" if k == 0 else "")
        if k == 0:
            opts += (", legend to name=rankinglegend, legend columns=2, legend style={draw=none, "
                     "font=\\footnotesize, /tikz/every even column/.append style={column sep=4mm}}")
        lines.append(rf"\nextgroupplot[{opts}]")
        for key, style in (("all_predictions", "vizblue, mark=*"),
                           ("reference_sources_only", "vizorange, mark=square*")):
            pts = " ".join(f"({lab},{b[t][ph][key]['f1']:.4f})" for ph, lab in PHASES)
            lines.append(rf"\addplot[{style}] coordinates {{{pts}}};")
        if k == 0:
            lines.append(r"\addlegendentry{Benchmark (all predictions)}")
            lines.append(r"\addlegendentry{Reference sources only}")
    last = f"c{len(panels)}r1"
    lines += [r"\end{groupplot}",
              rf"\node[anchor=south] at ($(group c1r1.north west)!0.5!(group {last}.north east)+(0,5mm)$) "
              r"{\pgfplotslegendfromname{rankinglegend}};",
              rf"\node[anchor=north] at ($(group c1r1.south west)!0.5!(group {last}.south east)+(0,-4.5mm)$) "
              r"{Phases used};",
              r"\end{tikzpicture}"]
    (OUT / "fig_ranking.tex").write_text("\n".join(lines) + "\n")


def fig_routing():
    """Where each query page or source class goes, over both splits: anchored, auto-accepted, sent to the LLM
    as a close call, or rejected. Shares of all query entities; on MA--MB 11 pages had no candidate at all and
    are in no route. The KG track's anchor check also sends some anchors to the LLM (counted as anchored)."""
    rows = []
    for pair, short in PAIRS.items():
        r = load(KG / pair / "metrics.json")["routing"]
        rows.append((short, r["queries"], r["llm"], r["anchors"], r["accepted"], r["rejected"]))
        rows[-1] += (r["flagged_anchors"],)
    a = load(ONTO / "bioml2024" / "analysis.json")
    more = load(ONTO / "bioml2024" / "analysis_more.json")
    for task in BIO24:  # the frozen Bio-ML 2024 runs, both splits
        x = a[task] if task in a else more[task]
        r = x["routes"]["2024" if task in a else "all"]
        n = sum(r.values())
        assert n == x["sources"], (task, n, x["sources"])
        rows.append((SHORT_NAME[task], n, r["llm"], r["anchor"], r["accept"], r["reject"], 0))
    flagged = [100 * f / n for _, n, *_, f in rows if f]
    macro("KgFlaggedShareMin", f"{min(flagged):.0f}")
    macro("KgFlaggedShareMax", f"{max(flagged):.0f}")
    kg_llm = [100 * r[2] / r[1] for r in rows[:len(PAIRS)]]
    macro("KgLlmShareMin", f"{min(kg_llm):.0f}")
    macro("KgLlmShareMax", f"{max(kg_llm):.0f}")
    kg = rows[:len(PAIRS)]  # pages the LLM is asked about, all pairs: close calls plus anchor checks (abstract)
    macro("KgAskedShare", f"{100 * sum(r[2] + r[6] for r in kg) / sum(r[1] for r in kg):.0f}")
    keys = [f"r{i}" for i in range(len(rows))]  # plain coordinates; the names are printed as labels
    axis_keys = keys[:len(PAIRS)] + ["gap"] + keys[len(PAIRS):]  # an empty row between the two tracks
    lines = [r"\begin{tikzpicture}[font=\footnotesize]",
             r"\begin{axis}[xbar stacked, bar width=3.2mm, width=90mm, height=60mm, scale only axis,",
             r"  xmin=0, xmax=100, xtick={0,20,...,100}, xticklabel={\pgfmathprintnumber{\tick}\%},",
             f"  symbolic y coords={{{','.join(axis_keys)}}}, ytick=\\empty, y dir=reverse, enlarge y limits=0.07,",
             r"  tick label style={font=\footnotesize},",
             r"  xmajorgrids, major grid style={line width=0.2pt, draw=black!12}, axis line style={draw=black!35},",
             r"  tick style={draw=none}, axis x line*=bottom, axis y line=none, clip=false,",
             r"  legend style={at={(0.5,1.08)}, anchor=south, legend columns=4, draw=none, font=\footnotesize,",
             r"    /tikz/every even column/.append style={column sep=3mm}},",
             r"  area legend]"]
    for col, (label, style) in enumerate((("Sent to the LLM", "fill=vizblue"), ("Anchored", "fill=vizgrayA"),
                                          ("Auto-accepted", "fill=vizgrayB"), ("Rejected", "fill=vizgrayC"))):
        pts = " ".join(f"({100 * r[2 + col] / r[1]:.2f},{k})" for k, r in zip(keys, rows))
        lines.append(rf"\addplot[{style}, draw=white, line width=0.6pt] coordinates {{{pts}}};")
        lines.append(rf"\addlegendentry{{{label}}}")
    for k, (name, n, llm, *_) in zip(keys, rows):  # the row name on the left, the LLM share on the right
        lines.append(rf"\node[anchor=east, font=\footnotesize] at (axis cs:0,{k}) {{{name}\ }};")
        lines.append(rf"\node[anchor=east, font=\footnotesize] at (axis cs:100,{k}) [xshift=9mm] {{{100 * llm / n:.0f}\%}};")
    lines += [r"\node[anchor=south east, font=\footnotesize] at (axis cs:100,r0) [xshift=9mm, yshift=2.4mm] {LLM};",
              r"\end{axis}", r"\end{tikzpicture}"]
    (OUT / "fig_routing.tex").write_text("\n".join(lines) + "\n")

def bioml_more():
    """The frozen settings on the other three Bio-ML 2024 equivalence tasks
    (results/ontology_paper/bioml2024/analysis_more.json, written by bioml2024/analyse_more.py)."""
    import csv
    a = load(ONTO / "bioml2024" / "analysis_more.json")
    pub = BIOML_MORE_PUBLISHED
    rows = []
    for task in MORE_TASKS:
        t, b = a[task], a[task]["bench_all"]
        best = pub[task]["best"]
        rows.append(" & ".join([TASK_NAME[task], f3(b["precision"]["value"]), f3(b["recall"]["value"]),
                                rf"\textbf{{{f3(b['value'])}}}", f3(t["bench_ref"]["value"]),
                                f3(t["phases"]["phase1_only"]["all_predictions"]["f1"]),
                                best[0] + " " + f3(best[3]), f3(pub[task]["MILA"][2])]))
        rows.append(" & ".join(["", "", "", small_ci(b["ci"]), "", "", "", ""]))
        for name, (p_, r_, f_) in [("MILA", pub[task]["MILA"]), ("Matcha-DL", pub[task]["Matcha-DL"])] + \
                [(best[0], best[1:])]:
            assert abs(2 * p_ * r_ / (p_ + r_) - f_) < 1.2e-3, (task, name)
    md = [f3(pub[t]["Matcha-DL"][2]) for t in MORE_TASKS]
    gen = [f3(pub[t]["GenOM"][2]) for t in MORE_TASKS]
    table("tab_bioml_more", "lrrrrrlr",
          r"Task & P & R & F1 & Ref.$^\dagger$ & Phase 1 & Best 2024 entry & MILA",
          rows,
          "The frozen settings on the other three Bio-ML 2024 equivalence tasks: benchmark precision, recall "
          "and F1 (bootstrap 95\\% interval), against the best official 2024 entry and MILA (F1).",
          "tab:bioml-more",
          notes=r"$^\dagger$F1 on test-reference sources. Phase 1: F1 of Phase~1 alone. BioGITOM~\cite{biogitom2024} "
          r"and HybridOM~\cite{hybridom2024}: official pages~\cite{bioml2024results}; MILA~\cite{mila2025} "
          f"also gives Matcha-DL 2023--24 ({md[0]}, {md[1]}, {md[2]}); GenOM~\\cite{{genom2025}}, "
          f"unsupervised only: {gen[0]}, {gen[1]}, {gen[2]}.")
    key = {"omim-ordo": "Omim", "pharm": "Pharm", "body": "Body"}
    for task in MORE_TASKS:
        t, k = a[task], key[task]
        macro(f"{k}Bench", f3(t["bench_all"]["value"]))
        macro(f"{k}BenchCI", ci(t["bench_all"]["ci"]))
        macro(f"{k}BenchP", f3(t["bench_all"]["precision"]["value"]))
        macro(f"{k}BenchR", f3(t["bench_all"]["recall"]["value"]))
        macro(f"{k}BenchRef", f3(t["bench_ref"]["value"]))
        for ph, name in (("phase1_only", "PhaseOne"), ("phase1_2", "PhaseTwo")):
            v = t["phases"][ph]["all_predictions"]
            macro(f"{k}{name}Bench", f3(v["f1"]))
            macro(f"{k}{name}P", f3(v["precision"]))
            macro(f"{k}{name}R", f3(v["recall"]))
        macro(f"{k}CloseCalls", f"{t['routes']['all']['llm']:,}")
        macro(f"{k}Sources", f"{t['sources']:,}")
    o = a["omim-ordo"]
    macro("OmimBestGap", f3(BIOML_MORE_PUBLISHED["omim-ordo"]["best"][3] - round(o["bench_all"]["value"], 3)))
    macro("OmimLlmShare", f"{100 * o['routes']['all']['llm'] / o['sources']:.0f}")
    macro("OmimExactLabelPrecision", f"{o['settings']['anchors']['exact label']['val_precision']:.2f}")
    ph = a["pharm"]["none_answers"]["test, with reference target"]
    macro("PharmNoneShare", f"{100 * ph['share']:.0f}")
    macro("PharmNoneN", f"{ph['none']:,}")
    macro("PharmNoneAsked", f"{ph['asked']:,}")
    rows_ph = list(csv.DictReader(open(ONTO / "bioml2024" / "pharm" / "predictions.csv")))
    unanswered = [r for r in rows_ph if r["route"] == "llm" and r["split"] == "test" and r["gold"] and not r["predicted"]]
    assert len(unanswered) == ph["none"]
    macro("PharmNoneProduct", f"{sum(r['source_label'].lower().startswith('product containing') for r in unanswered):,}")
    bd = a["body"]
    rows_bd = list(csv.DictReader(open(ONTO / "bioml2024" / "body" / "predictions.csv")))
    import sys
    sys.path.insert(0, str(ROOT))
    from kgmatch.ontology import load_reference
    from kgmatch.pipeline import PRESETS
    mapped = set(load_reference(PRESETS["body-2024"]["reference"])) | set(load_reference(PRESETS["body-2024"]["validation_reference"]))
    fp = [r for r in rows_bd if r["predicted"] and r["source"] not in mapped]
    assert len(fp) == bd["false_positives"]["no mapping"]
    macro("BodyFpNoMapping", f"{len(fp):,}")
    macro("BodyFpEntire", f"{sum(r['source_label'].startswith('Entire ') for r in fp):,}")


def cost():
    """Run time, LLM questions and memory of every frozen run (results/cost/cost.json, written by
    results/cost/cost.py; the cold preparation times come from results/cost/measure_cold.py)."""
    c = load(R / "cost" / "cost.json")
    bio = ("ncit-doid-2024", "neoplas-2024", "omim-ordo-2024", "pharm-2024", "body-2024")
    names = {"kg-split": "KG track, split", "kg-held-out": "KG track, held-out", "anatomy": "Anatomy",
             "ncit-doid-2024": TASK_NAME["ncit-doid"], "neoplas-2024": "neoplasms",
             "omim-ordo-2024": TASK_NAME["omim-ordo"], "pharm-2024": "pharm.", "body-2024": "body"}
    rows = []
    for run in ("kg-split", "kg-held-out", "anatomy", "BIO", *bio):
        if run == "BIO":
            rows.append(r"\multicolumn{10}{@{}l}{\textit{Bio-ML 2024}}")
            continue
        r = c[run]
        rows.append(" & ".join([("\\quad " if run in bio else "") + names[run], f"{r['sources']:,}", f"{r['targets']:,}",
                                f"{r['questions']:,}", f"{r['new_answers']:,}", f"{r['seconds_per_answer']:.2f}",
                                f"{r['minutes_as_run']:.0f}", f"{r['cold']['wall_seconds'] / 60:.1f}",
                                f"{r['cold']['max_rss_bytes'] / 1e9:.1f}", f"{r['every_source_hours']:.0f}"]))
    lines = [r"\begin{table}[htbp]", r"\centering",
             r"\caption{Cost of each frozen run on one laptop (Apple M4 Pro, 64\,GB). Sources and targets: "
             r"entities on each side (KG track: wiki pages, summed over the five pairs). Questions: LLM questions "
             r"asked; new: those answered by the model, not the answer cache. s/answer: LLM time per new answer, "
             r"four requests in parallel. As run: wall time of the frozen run, which reused embeddings computed "
             r"while tuning. Cold: everything before the LLM, rerun after the runs on an empty cache, and its peak "
             r"memory; the LLM's quantised weights, served by Ollama, take another 17\,GB. Every source: estimated hours to "
             r"ask the LLM once per source entity at the same rate.}",
             r"\label{tab:cost}", r"\small", r"\setlength{\tabcolsep}{3.5pt}",
             r"\begin{tabular}{@{}lrrrrrrrrr@{}}", r"\toprule",
             r" & & & \multicolumn{3}{c}{LLM} & As run & \multicolumn{2}{c}{Cold} & Every \\",
             r"\cmidrule(lr){4-6}\cmidrule(lr){8-9}",
             r"Run & Sources & Targets & Questions & New & s/answer & (min) & (min) & (GB) & source (h) \\",
             r"\midrule", *[x + r" \\" for x in rows], r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (OUT / "tab_cost.tex").write_text("\n".join(lines) + "\n")

    kg = c["kg-split"]
    macro("KgSecondsPerAnswer", f"{kg['seconds_per_answer']:.1f}")
    macro("KgColdPrepMinutes", f"{kg['cold']['wall_seconds'] / 60:.0f}")
    macro("KgColdPrepShare", f"{100 * kg['cold']['wall_seconds'] / 60 / kg['minutes_as_run']:.0f}")
    macro("KgMaxTargetPages", f"{max(p['targets'] for p in kg['cold']['per_pair'].values()):,}")
    macro("KgEveryPageHours", f"{kg['every_source_hours']:.0f}")
    held = c["kg-held-out"]
    macro("KgHeldReused", f"{held['questions'] - held['new_answers']:,}")
    hours = [c[t]["minutes_as_run"] / 60 for t in bio]
    macro("BioHoursMin", f"{min(hours):.1f}")
    macro("BioHoursMax", f"{max(hours):.1f}")
    rate = [c[t]["seconds_per_answer"] for t in (*bio, "anatomy")]
    macro("BioSecondsMin", f"{min(rate):.1f}")
    macro("BioSecondsMax", f"{max(rate):.1f}")
    macro("BioQuestions", f"{sum(c[t]['questions'] for t in bio):,}")
    macro("BioReused", f"{sum(c[t]['questions'] - c[t]['new_answers'] for t in bio):,}")
    b = c["body-2024"]
    macro("BodyTargets", f"{b['targets']:,}")
    macro("BodyColdPrepMinutes", f"{b['cold']['wall_seconds'] / 60:.0f}")
    macro("BodyHours", f"{b['minutes_as_run'] / 60:.1f}")
    macro("BodyEverySourceHours", f"{b['every_source_hours']:.0f}")
    macro("PeakMemoryMax", f"{max(r['cold']['max_rss_bytes'] for r in c.values()) / 1e9:.0f}")

    # Against MILA's reported run times (MILA_RUNTIME). Ours from scratch: the frozen run's wall time with
    # its cached preparation replaced by the cold one, so that both include encoding.
    minutes = lambda hms: sum(int(x) * 60 ** i for i, x in enumerate(reversed(hms.split(":")))) / 60  # noqa: E731
    mila_total, mila_llm, ours, share = {}, {}, {}, {}
    for t, (kb, pred, llm, n_ref, *_) in MILA_RUNTIME.items():
        ref = load(ONTO / "bioml2024" / t / "metrics.json")["all"]["matching"]["phase1_only"]["reference"]
        assert ref == n_ref, f"{t}: MILA's reference has {n_ref} entities, ours {ref}"
        r = c[f"{t}-2024"]
        mila_total[t] = minutes(kb) + minutes(pred) + minutes(llm)
        mila_llm[t] = minutes(llm)
        ours[t] = r["minutes_as_run"] + (r["cold"]["wall_seconds"] - r["warm_prepare_seconds"]) / 60
        share[t] = n_ref / r["sources"]
    macro("MilaHoursMin", f"{min(mila_total.values()) / 60:.1f}")
    macro("MilaHoursMax", f"{max(mila_total.values()) / 60:.1f}")
    macro("MilaLlmMinutesMin", f"{min(mila_llm.values()):.0f}")
    macro("MilaLlmMinutesMax", f"{max(mila_llm.values()):.0f}")
    macro("MilaEightBMinutesMin", f"{min(minutes(v[4]) for v in MILA_RUNTIME.values()):.0f}")
    macro("MilaEightBHoursMax", f"{max(minutes(v[4]) for v in MILA_RUNTIME.values()) / 60:.1f}")
    macro("MilaBaselineHoursMin", f"{min(minutes(v[5]) for v in MILA_RUNTIME.values()) / 60:.0f}")
    macro("MilaBaselineHoursMax", f"{max(minutes(v[5]) for v in MILA_RUNTIME.values()) / 60:.0f}")
    macro("MilaRefMin", f"{min(v[3] for v in MILA_RUNTIME.values()):,}")
    macro("MilaRefMax", f"{max(v[3] for v in MILA_RUNTIME.values()):,}")
    macro("MilaShareMin", f"{100 * min(share.values()):.0f}")
    macro("MilaShareMax", f"{100 * max(share.values()):.0f}")
    ratio = [ours[t] / mila_total[t] for t in MILA_RUNTIME]
    macro("MilaRatioMin", f"{min(ratio):.1f}")
    macro("MilaRatioMax", f"{max(ratio):.1f}")
    print("MILA vs ours (min):", {t: (round(mila_total[t]), round(mila_llm[t]), round(ours[t]), f"{share[t]:.2f}")
                                  for t in MILA_RUNTIME})


def scorer_checks():
    c = load(ONTO / "deeponto_check" / "comparison.json")
    macro("DeepOntoRuns", str(len(c)))
    macro("DeepOntoRunsTwentyTwo", in_words(sum(not x["preset"].endswith("-2024") for x in c)))
    macro("DeepOntoRunsTwentyFour", in_words(sum(x["preset"].endswith("-2024") for x in c)))
    macro("DeepOntoAllSame", "yes" if all(x["same_as_deeponto"] for x in c) else "NO")


# Post-hoc ablations (Online Resource 4): run after every frozen result was known, under a plan committed
# before any new answer was seen (kgmatch commit 0707e42, results/review_runs/plan.md); results in
# kgmatch results/review_runs (commit 90fc50d). None of them changes the method or a reported number.
RR = R / "review_runs"
# Bio-ML 2024 local ranking, semi-supervised setting: (MRR, Hits@1) of every official entry that reports it,
# from the official results pages (equiv_match/NCIT-DOID, SNOMED-NCIT_Neoplas, OMIM-ORDO, SNOMED-NCIT_Pharm,
# SNOMED-FMA_Body under https://krr-oxford.github.io/OAEI-Bio-ML/2024/results/), read 2026-12-06. The page
# prints Matcha's neoplasms Hits@1 (0.936) above its MRR (0.889), which cannot both hold; it is not the best
# on either, so the comparison does not depend on it.
BIOML_LOCAL_RANKING = {
    "ncit-doid": {"BERTMap": (0.960, 0.938), "BERTMapLt": (0.890, 0.861), "BioSTransMatch": (0.906, 0.872),
                  "HybridOM": (0.952, 0.928), "Matcha": (0.902, 0.873)},
    "neoplas": {"BERTMap": (0.962, 0.938), "BERTMapLt": (0.891, 0.859), "BioSTransMatch": (0.855, 0.795),
                "HybridOM": (0.911, 0.870), "Matcha": (0.889, 0.936)},
    "omim-ordo": {"BERTMap": (0.891, 0.841), "BERTMapLt": (0.766, 0.716), "BioSTransMatch": (0.737, 0.672),
                  "HybridOM": (0.849, 0.792), "Matcha": (0.815, 0.782)},
    "pharm": {"BERTMap": (0.971, 0.953), "BERTMapLt": (0.849, 0.773), "BioSTransMatch": (0.957, 0.943),
              "HybridOM": (0.964, 0.936), "Matcha": (0.936, 0.921)},
    "body": {"BERTMap": (0.965, 0.947), "BERTMapLt": (0.892, 0.865), "BioSTransMatch": (0.855, 0.798),
             "HybridOM": (0.907, 0.861), "Matcha": (0.950, 0.935)},
}
BIO24 = ("ncit-doid", "neoplas", "omim-ordo", "pharm", "body")


def article_ref(label, number):
    """An article number quoted in the Online Resources, which cannot \\ref the article (their own tables and
    figures are S1, S2, ...). Checked against the last build of main.tex when there is one, so that a
    renumbered article cannot leave a stale number here."""
    import re
    aux = PAPER / "build" / "main.aux"
    if aux.exists():
        m = re.search(r"\\newlabel\{" + re.escape(label) + r"\}\{\{([^}]*)\}", aux.read_text())
        assert m and m.group(1) == number, f"{label} is {m and m.group(1)} in build/main.aux, not {number}"
    return number


def esm_table(name, colspec, header, rows, caption, label, size=r"\small"):
    """A table for the Online Resources (article class: no sn-jnl table notes, so notes go in the caption)."""
    lines = [r"\begin{table}[htbp]", r"\centering", rf"\caption{{{caption}}}", rf"\label{{{label}}}", size,
             r"\setlength{\tabcolsep}{4pt}", rf"\begin{{tabular}}{{@{{}}{colspec}@{{}}}}", r"\toprule", *header,
             r"\midrule"]
    lines += [r"\midrule" if r == "MID" else r"\addlinespace" if r == "GAP" else r + r" \\" for r in rows]
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (OUT / f"{name}.tex").write_text("\n".join(lines) + "\n")


def posthoc_routing():
    """R1 (ontology) and R3 (KG track): the frozen router against asking the LLM about every routed entity."""
    r3 = load(RR / "r3" / "scores.json")
    rows, diffs, ratios, nones, everything = [], [], [], [], []
    for run, name in (("anatomy", "Anatomy"), ("ncit-doid-2024", TASK_NAME["ncit-doid"] + " 2024")):
        s = load(RR / "r1" / run / "scores.json")
        m, q = s["metrics"]["test_f1"], s["questions"]
        ro, ev = m["router-off minus frozen"], m["everything minus frozen"]
        assert ro["ci"][0] <= 0 <= ro["ci"][1] and ev["ci"][1] < 0, run
        diffs.append(ro["value"])
        ratios.append(q["router-off"] / q["frozen"])
        everything.append(ev["value"])
        rej = s["llm_said_by_frozen_route"]["reject"]
        nones.append(rej["none"] / rej["asked"])
        rows.append(" & ".join([name, f"{q['frozen']:,}", f"{q['router-off']:,}", f"{q['everything']:,}",
                                f3(m["frozen"]["value"]), signed(ro["value"]), signed(ev["value"])]))
        rows.append(" & ".join(["", "", "", "", small_ci(m["frozen"]["ci"]), small_dci(ro["ci"]), small_dci(ev["ci"])]))
    rows.append("MID")
    for pair in ("starwars-swtor", "starwars-swg"):
        s = r3[pair]
        fr, ro = s["frozen"], s["router-off minus frozen"]
        assert ro["ci"][0] <= 0 <= ro["ci"][1], pair
        diffs.append(ro["value"])
        ratios.append(s["router-off"]["page_questions"] / fr["page_questions"])
        rej = s["llm_said_by_frozen_route"]["reject"]
        nones.append(rej["none"] / rej["asked"])
        rows.append(" & ".join([PAIRS[pair], f"{fr['page_questions']:,}", f"{s['router-off']['page_questions']:,}",
                                "--", f3(fr["test_f1"]), signed(ro["value"]), "--"]))
        rows.append(" & ".join(["", "", "", "", small_ci(fr["ci"]), small_dci(ro["ci"]), ""]))
    # In the article since 2026-12-06 (critical review, item 4); Online Resource 4 points to it.
    table("tab_posthoc_routing", "lrrrrrr",
          r" & \multicolumn{3}{c}{LLM questions} & & \multicolumn{2}{c}{Difference in test F1} \\"
          r" \cmidrule(lr){2-4}\cmidrule(lr){6-7}"
          "\n" r"Task or pair & Frozen & Router off & All & Frozen F1 & Router off & All",
          rows,
          r"Post hoc: the frozen router against asking the LLM about every entity, scored from the same "
          r"answers. \emph{Router off}: anchors are kept and every other entity with candidates is asked; "
          r"\emph{All}: anchors are asked too (ontology tasks only). Brackets: paired bootstrap 95\% intervals.",
          "tab:posthoc-routing",
          notes=r"Test-split F1 with greedy 1:1 for every variant, so the ontology frozen F1 differs from the "
          r"reported run, which settles 1:1 conflicts with the LLM, by at most 0.001; the KG figures equal "
          r"Table~\ref{tab:kg}. KG questions are page questions; anchor checks and schema questions are the "
          r"same in both variants.")
    macro("PhRouterOffDiffMin", signed(min(diffs)))
    macro("PhRouterOffDiffMax", signed(max(diffs)))
    macro("PhRouterOffRatioMin", f"{min(ratios):.1f}")
    macro("PhRouterOffRatioMax", f"{max(ratios):.1f}")
    macro("PhAllDiffMin", signed(min(everything)))  # the larger loss
    macro("PhAllDiffMax", signed(max(everything)))
    macro("PhAllLossMin", f3(-max(everything)))  # the same losses as positive numbers, for running text
    macro("PhAllLossMax", f3(-min(everything)))
    macro("PhRejectNoneMin", f"{100 * min(nones):.0f}")
    macro("PhRejectNoneMax", f"{100 * max(nones):.0f}")


def posthoc_curve():
    """R2: the router's two settings varied through the pipeline's own validation tuning, with R1's answers."""
    panels = []
    for run, title in (("anatomy", "Anatomy"), ("ncit-doid-2024", r"NCIt$\rightarrow$DOID 2024")):
        d = load(RR / "r2" / f"{run}.json")
        s = load(RR / "r1" / run / "scores.json")
        pts = d["points"]
        frozen = next(p for p in pts if p["frozen"])
        # the frozen reject setting with the lowest target precision tried: the change the text reports
        best = next(p for p in pts if p["target_precision"] == 0.9 and p["reject_quantile"] == frozen["reject_quantile"])
        assert best["front"] and best["test_f1"] >= frozen["test_f1"] and best["llm_share"] < frozen["llm_share"]
        panels.append((run, title, d, s, pts, frozen, best))
    lines = [r"\begin{tikzpicture}[font=\footnotesize]",
             r"\begin{groupplot}[group style={group size=2 by 1, horizontal sep=14mm},",
             r"  width=62mm, height=48mm, scale only axis, xmin=-3, xmax=103, xtick={0,20,...,100},",
             r"  xticklabel={\pgfmathprintnumber{\tick}\%}, xlabel={Source classes sent to the LLM},",
             r"  yticklabel style={/pgf/number format/.cd, fixed, fixed zerofill, precision=2},",
             r"  tick label style={font=\footnotesize}, title style={font=\footnotesize, text height=1.6ex, text depth=0.3ex},",
             r"  ymajorgrids, xmajorgrids, major grid style={line width=0.2pt, draw=black!12},",
             r"  axis line style={draw=black!35}, tick style={draw=none}, axis x line*=bottom, axis y line*=left]"]
    for k, (run, title, d, s, pts, frozen, best) in enumerate(panels):
        n = s["sources"]
        q = s["questions"]
        f1 = s["metrics"]["test_f1"]
        lo = min(min(p["test_f1"] for p in pts), d["marks"]["no_llm_test_f1"], f1["everything"]["value"])
        hi = max(p["test_f1"] for p in pts)
        opts = rf"title={{{title}}}, ymin={lo - 0.004:.3f}, ymax={hi + 0.004:.3f}"
        if k == 0:
            opts += (", ylabel={Test F1}, legend to name=curvelegend, legend columns=6, legend style={draw=none, "
                     "font=\\footnotesize, /tikz/every even column/.append style={column sep=3mm}}")
        lines.append(rf"\nextgroupplot[{opts}]")
        grid = " ".join(f"({100 * p['llm_share']:.2f},{p['test_f1']:.4f})" for p in pts)
        lines.append(rf"\addplot[only marks, mark=*, mark size=1.3pt, vizgrayB] coordinates {{{grid}}};")
        if k == 0:
            lines.append(r"\addlegendentry{setting}")
        front = sorted((p for p in pts if p["front"]), key=lambda p: p["llm_share"])
        fr = " ".join(f"({100 * p['llm_share']:.2f},{p['test_f1']:.4f})" for p in front)
        lines.append(rf"\addplot[vizblue, line width=1pt, mark=*, mark size=1.5pt] coordinates {{{fr}}};")
        if k == 0:
            lines.append(r"\addlegendentry{front}")
        marks = [(0.0, d["marks"]["no_llm_test_f1"], "no LLM", "square*, mark size=2.6pt"),
                 (100 * frozen["llm_share"], frozen["test_f1"], "frozen", "diamond*, mark size=4pt"),
                 (100 * q["router-off"] / n, f1["router-off"]["value"], "router off", "triangle*, mark size=3.4pt"),
                 (100 * q["everything"] / n, f1["everything"]["value"], "all", "pentagon*, mark size=3.4pt")]
        for x, y, label, mark in marks:  # identity by shape (legend), not by colour alone
            lines.append(rf"\addplot[only marks, mark={mark}, vizorange, mark options={{draw=white, line width=0.4pt}}] "
                         rf"coordinates {{({x:.2f},{y:.4f})}};")
            if k == 0:
                lines.append(rf"\addlegendentry{{{label}}}")
    lines += [r"\end{groupplot}",
              r"\node[anchor=south] at ($(group c1r1.north west)!0.5!(group c2r1.north east)+(0,7mm)$) "
              r"{\pgfplotslegendfromname{curvelegend}};",
              r"\end{tikzpicture}"]
    (OUT / "fig_posthoc_curve.tex").write_text("\n".join(lines) + "\n")
    for run, _, d, s, pts, frozen, best in panels:
        key = "Anatomy" if run == "anatomy" else "Ncit"
        macro(f"Ph{key}FrozenShare", f"{100 * frozen['llm_share']:.0f}")
        macro(f"Ph{key}FrozenFone", f3(frozen["test_f1"]))
        macro(f"Ph{key}BestShare", f"{100 * best['llm_share']:.0f}")
        macro(f"Ph{key}BestFone", f3(best["test_f1"]))
        macro(f"Ph{key}BestTarget", f"{best['target_precision']:.2f}")
        macro(f"Ph{key}BestQuestions", f"{best['routes']['llm']:,}")
        macro(f"Ph{key}FrozenQuestions", f"{frozen['routes']['llm']:,}")
        macro(f"Ph{key}FewerQuestions", f"{100 * (1 - best['routes']['llm'] / frozen['routes']['llm']):.0f}")
        macro(f"Ph{key}CurveMin", f3(min(p["test_f1"] for p in pts)))
        macro(f"Ph{key}CurveMax", f3(max(p["test_f1"] for p in pts)))
    assert all(b["target_precision"] == 0.9 for *_, b in panels)
    macro("PhFrozenTarget", f"{panels[0][5]['target_precision']:.2f}")


def posthoc_second_llm():
    """R4: gemma4:31b in place of gemma4:26b on the test-split close calls (and the 1:1 tiebreaks)."""
    probe = load(RR / "r4" / "probe.json")
    assert probe["decision"] == "test-only"
    cost = load(R / "cost" / "cost.json")
    rows, gains, rates, acc, asked = [], [], [], [], []
    for run, name, bench in (("anatomy", "Anatomy", "oaei_all"), ("ncit-doid-2024", TASK_NAME["ncit-doid"], "bench_all")):
        s = load(RR / "r4" / run / "scores.json")
        info = load(RR / "r4" / run / "run_info.json")
        m, cc = s["metrics"], s["close_call_accuracy"]
        t, b = m["test_f1"], m[bench]
        d, db = t["31b minus 26b (tiebreaks)"], b["31b minus 26b (tiebreaks)"]
        assert d["ci"][0] > 0
        gains.append(d["value"])
        rate26 = cost[run]["seconds_per_answer"]
        rates.append((rate26, s["seconds_per_answer"]))
        acc.append((cc["26b"], cc["31b"]))
        asked.append(f"{info['close_calls']:,} on {name}")
        rows.append(" & ".join([name, f"{cc['questions']:,}", f3(cc["26b"]), f3(cc["31b"]),
                                f3(t["26b as reported"]["value"]), f3(t["31b tiebreaks"]["value"]), signed(d["value"]),
                                signed(db["value"]), f"{rate26:.1f}", f"{s['seconds_per_answer']:.1f}"]))
        rows.append(" & ".join(["", "", "", "", "", "", small_dci(d["ci"]), small_dci(db["ci"]), "", ""]))
    esm_table("tab_posthoc_llm", "lrrrrrrrrr",
              [r" & & \multicolumn{2}{c}{Accuracy} & \multicolumn{3}{c}{Test F1} & Bench. F1 & \multicolumn{2}{c}{s/answer} \\",
               r"\cmidrule(lr){3-4}\cmidrule(lr){5-7}\cmidrule(lr){8-8}\cmidrule(lr){9-10}",
               r"Task & Judged & 26B & 31B & 26B & 31B & Diff. & Diff. & 26B & 31B \\"],
              rows,
              rf"A second LLM in the same place (post-hoc): Gemma~4 31B, dense, against the frozen 26B mixture of "
              rf"experts, with the frozen prompts, solved examples and decoding. A timing probe put the full run at "
              rf"{probe['full_hours']:.0f}\,h, over the planned 8\,h, so the 31B model answered only the test-split "
              rf"close calls ({' and '.join(asked)}) and settled the 1:1 conflicts; the other close calls keep the "
              r"26B answers. \emph{Judged}: test close calls whose reference target is in the shortlist, on which "
              r"accuracy is measured. Test F1 of the reported 26B run and with the 31B answers; Bench. F1: the "
              r"difference in benchmark F1 (Anatomy: whole OAEI reference; NCIt$\rightarrow$DOID 2024: Bio-ML "
              r"benchmark). s/answer: LLM time per new answer, four requests in parallel, on the same laptop. "
              r"Brackets: bootstrap 95\% intervals.",
              "tab:posthoc-llm")
    macro("PhLargeGainMin", signed(min(gains)))
    macro("PhLargeGainMax", signed(max(gains)))
    macro("PhLargeSlowdown", in_words(round(min(b / a for a, b in rates))))
    macro("PhLargeSecondsMin", f"{min(b for _, b in rates):.1f}")
    macro("PhLargeSecondsMax", f"{max(b for _, b in rates):.1f}")
    macro("PhLargeAccGainMin", f"{100 * min(b - a for a, b in acc):.0f}")
    macro("PhLargeAccGainMax", f"{100 * max(b - a for a, b in acc):.0f}")
    macro("PhLargeProbeHours", f"{probe['full_hours']:.0f}")


def posthoc_seeds():
    """R5: the split seed, against the width of the seed-13 bootstrap interval."""
    s = load(RR / "r5" / "scores.json")
    names = {"anatomy": "Anatomy", "ncit-doid-2024": TASK_NAME["ncit-doid"], "neoplas-2024": "neoplasms",
             "omim-ordo-2024": TASK_NAME["omim-ordo"], "pharm-2024": "pharm.", "body-2024": "body"}
    rows, within = [], []
    for mode, label in (("no-llm", "Without the LLM (Phases 1--2), seeds 1--5 and 13"),
                        ("llm", "Full pipeline, seeds 1, 2 and 13")):
        rows.append(rf"\multicolumn{{9}}{{@{{}}l}}{{\textit{{{label}}}}}")
        for run, name in names.items():
            key = f"{mode}/{run}"
            if key not in s:
                continue
            r = s[key]
            t, b = r["test_f1"], r["benchmark_f1"]
            within.append(t["range"] <= t["ci_width"] and b["range"] <= b["ci_width"])
            rows.append(" & ".join([r"\quad " + name, str(t["n"]), f3(t["mean"]), f"{t['sd']:.3f}",
                                    f"{t['min']:.3f}--{t['max']:.3f}", f3(t["ci_width"]),
                                    f"{b['min']:.3f}--{b['max']:.3f}", f3(b["ci_width"]),
                                    str(len({v['accept'] for v in r['seeds'].values()}))]))
    esm_table("tab_posthoc_seeds", "lrrrrrrrr",
              [r" & & \multicolumn{4}{c}{Test F1} & \multicolumn{2}{c}{Benchmark F1} & Accept \\",
               r"\cmidrule(lr){3-6}\cmidrule(lr){7-8}",
               r"Task & Seeds & Mean & SD & Range & CI width & Range & CI width & thresholds \\"],
              rows,
              r"The split seed (post-hoc): each task rerun with other seeds, everything else frozen; seed 13 is "
              r"the frozen run. A seed draws a new validation/test split on Anatomy, and on Bio-ML moves the "
              r"source classes without a mapping between validation and test and redraws the solved examples, "
              r"so the tuned thresholds can move. \emph{CI width}: width of the 95\% bootstrap interval of the "
              r"seed-13 run. \emph{Accept thresholds}: how many different auto-accept thresholds the seeds tuned. "
              r"Bio-ML tasks use the 2024 edition.",
              "tab:posthoc-seeds")
    no = [v for k, v in s.items() if k.startswith("no-llm/")]
    macro("PhSeedTasks", in_words(len(no)))
    macro("PhSeedRangeMax", f3(max(v["test_f1"]["range"] for v in no)))
    macro("PhSeedAllWithin", "yes" if all(within) else "NO")
    assert all(within), "a seed range is wider than the bootstrap interval: the Limitations must say so"
    llm = s["llm/ncit-doid-2024"]["test_f1"]
    macro("PhSeedLlmMin", f3(llm["min"]))
    macro("PhSeedLlmMax", f3(llm["max"]))
    macro("PhSeedLlmRange", f"{llm['range']:.4f}")
    macro("PhSeedNoLlmNcitRange", f3(s["no-llm/ncit-doid-2024"]["test_f1"]["range"]))


def posthoc_ranking():
    """A1: Bio-ML 2024 local ranking (no LLM) against the official entries."""
    rows, fused_h1, above = [], [], []
    for task in BIO24:
        a = load(RR / "a1" / f"{task}-2024.json")
        assert a["sources_not_loaded"] == 0 and a["candidates_not_loaded"] == 0
        pub = BIOML_LOCAL_RANKING[task]
        best_mrr = max(pub.items(), key=lambda kv: kv[1][0])
        best_h1 = max(pub.items(), key=lambda kv: kv[1][1])
        assert best_mrr[0] == best_h1[0] == "BERTMap", task
        f = a["fused"]
        assert all(f[k] > a[part][k] for k in ("hits_at_1", "mrr") for part in ("phase1", "phase2")), task
        fused_h1.append(f["hits_at_1"])
        above.append(f["mrr"] > best_mrr[1][0] and f["hits_at_1"] > best_h1[1][1])
        rows.append(" & ".join([TASK_NAME[task], f"{a['rows']:,}",
                                f3(a["phase1"]["hits_at_1"]), f3(a["phase1"]["mrr"]),
                                f3(a["phase2"]["hits_at_1"]), f3(a["phase2"]["mrr"]),
                                f3(f["hits_at_1"]), f3(f["hits_at_5"]), f3(f["mrr"]),
                                f3(best_h1[1][1]), f3(best_mrr[1][0])]))
    esm_table("tab_posthoc_ranking", "lrrrrrrrrrr",
              [r" & & \multicolumn{2}{c}{Lexical} & \multicolumn{2}{c}{Dense} & \multicolumn{3}{c}{Fused} "
               r"& \multicolumn{2}{c}{BERTMap} \\",
               r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(lr){7-9}\cmidrule(lr){10-11}",
               r"Task (2024) & Sources & H@1 & MRR & H@1 & MRR & H@1 & H@5 & MRR & H@1 & MRR \\"],
              rows,
              r"Bio-ML 2024 local ranking, without the LLM (post-hoc): each test source's 100 official candidates "
              r"ranked by the Phase~1 lexical score, the Phase~2 dense score and the frozen run's fused score, "
              r"with Hits@$k$ and MRR of the reference target as Bio-ML computes them. BERTMap: the best official "
              r"semi-supervised entry on both measures for every task, from the official results pages.",
              "tab:posthoc-ranking")
    macro("PhRankFusedHitsMin", f3(min(fused_h1)))
    macro("PhRankFusedHitsMax", f3(max(fused_h1)))
    macro("PhRankAboveBertmap", in_words(sum(above)))


def posthoc_engine():
    """Re-asking a seeded sample of frozen questions with the answer cache off (engine_check.py), on the
    Ollama build that the post-hoc runs used: how repeatable the answers are."""
    e = load(RR / "engine_check" / "engine_check.0.40.16.json")
    assert e["ollama_version"] == "0.40.16"
    onto = [e[r] for r in ("anatomy", "ncit-doid-2024")]
    kg = [e[p] for p in ("starwars-swtor", "starwars-swg")]
    macro("EngineOntoAsked", str(onto[0]["asked"]))
    assert all(x["asked"] == onto[0]["asked"] for x in onto)
    macro("EngineOntoSameMin", str(min(x["same_choice"] for x in onto)))
    macro("EngineOntoSameMax", str(max(x["same_choice"] for x in onto)))
    macro("EngineOntoTextMin", str(min(x["identical_text"] for x in onto)))
    macro("EngineOntoTextMax", str(max(x["identical_text"] for x in onto)))
    macro("EngineKgAsked", str(sum(x["asked"] for x in kg)))
    macro("EngineKgSame", str(sum(x["same_choice"] for x in kg)))


def posthoc_llm_check():
    """A2: a per-task validation check on whether to use the LLM, scored from the saved predictions."""
    a2 = load(RR / "a2" / "scores.json")["tasks"]
    names = {"anatomy": "Anatomy", "ncit-doid-2024": TASK_NAME["ncit-doid"], "neoplas-2024": "Neoplasms",
             "omim-ordo-2024": r"OMIM$\rightarrow$ORDO", "pharm-2024": "Pharmacology", "body-2024": "Body"}
    pick = {"phase1_only": "Phase 1", "phase1_2": "Phase 1+2", "phase1_2_3": "on"}
    rows, off = [], []
    for run, r in a2.items():
        v, b = r["validation_f1"], r.get("benchmark_f1")
        if b:  # the check switches the LLM off exactly where the frozen LLM lowers the benchmark score
            assert (not r["llm_on"]) == (b["phase1_2_3"] < max(b["phase1_only"], b["phase1_2"])), run
        if not r["llm_on"]:
            off.append(run)
        rows.append(" & ".join([names[run], f3(v["phase1_only"]), f3(v["phase1_2"]), f3(v["phase1_2_3"]),
                                pick[r["chosen"]] if r["llm_on"] else "off: " + pick[r["chosen"]],
                                f3(r["test_f1"]["frozen"]), f3(r["test_f1"]["checked"]),
                                f3(b["frozen"]) if b else "--", f3(b["checked"]) if b else "--"]))
    assert a2["anatomy"]["llm_on"] and sorted(off) == ["body-2024", "neoplas-2024", "pharm-2024"], off
    esm_table("tab_posthoc_llmcheck", "lrrrlrrrr",
              [r" & \multicolumn{3}{c}{Validation F1} & & \multicolumn{2}{c}{Test F1} & \multicolumn{2}{c}{Benchmark F1} \\",
               r"\cmidrule(lr){2-4}\cmidrule(lr){6-7}\cmidrule(lr){8-9}",
               r"Task & Phase 1 & Phase 1+2 & Full & LLM & Frozen & Checked & Frozen & Checked \\"],
              rows,
              r"A per-task check on the LLM, scored from the frozen runs' saved predictions (post-hoc; Bio-ML "
              r"tasks are the 2024 edition). The LLM stays on if the full pipeline's validation F1 is at least "
              r"that of the better no-LLM matcher; otherwise the task reports that matcher. Validation counts are "
              r"each run's counts over all sources minus its test counts.",
              "tab:posthoc-llmcheck")
    macro("PhCheckOffTasks", in_words(len(off)))
    for run, key in (("neoplas-2024", "Neo"), ("pharm-2024", "Pharm"), ("body-2024", "Body")):
        macro(f"PhCheck{key}Bench", f3(a2[run]["benchmark_f1"]["checked"]))


def posthoc():
    posthoc_engine()
    posthoc_routing()
    posthoc_curve()
    posthoc_second_llm()
    posthoc_seeds()
    posthoc_ranking()
    posthoc_llm_check()


def settings_origins():
    """Online Resource 3: every fixed setting of the frozen runs and where its value comes from.

    The values are checked against the frozen configurations and the code at the paper tags. The
    origins come from the repository's records (README, configs/*.json "decisions" and
    "fixed_in_code", results/kgtrack_generic/step4_results.md) and, for settings made before the
    repository existed (2026-11-29), from the development log: the anchor-tier analysis of
    2026-11-27 scored tier precision against whole references (test mappings included) of eight
    datasets, and the KG routing simulations of 2026-11-28 reported test-split numbers with a fixed
    2% budget."""
    oc, kc = load(REPO / "configs" / "ontology_paper.json"), load(REPO / "configs" / "kgtrack_paper.json")
    fo, fk, args = oc["fixed_in_code"], kc["fixed_in_code"], kc["common_args"]
    assert fo["phase1_candidates_k1"] == 20 and fo["shortlist_k2"] == 5 and fk["shortlist"] == 5
    assert "0.97" in fo["anchor_tier_gate"] and "10" in fo["anchor_tier_gate"]
    assert "0.99" in fo["auto_accept"] and "20" in fo["auto_accept"] and "1%" in fo["auto_reject"]
    assert fo["qualifier_examples"] == "location, side, part, number, subtype"
    assert fk["hub_cut_in_links"] == 1000
    assert args[args.index("--accept-precision") + 1] == "0.97" and args[args.index("--budget") + 1] == "0.02"
    assert "num_ctx 4096" in oc["models"]["decoding"] and "num_ctx 8192" in kc["models"]["decoding"]

    def at(tag, path):
        return subprocess.run(["git", "-C", str(REPO), "show", f"{tag}:{path}"], capture_output=True,
                              text=True, check=True).stdout
    pipe = at("ontology-paper-v1", "kgmatch/pipeline.py")
    for needle in ('"--k1", type=int, default=20', '"--k2", type=int, default=5',
                   '"--target-precision", type=float, default=0.99', '"--anchor-precision", type=float, default=0.97',
                   '"--reject-quantile", type=float, default=0.01', "min_support: int = 10", "min_accept: int = 20"):
        assert needle in pipe, needle
    pairs, kgllm = at("kgtrack-paper-v1", "kgmatch/kg_pairs.py"), at("kgtrack-paper-v1", "kgmatch/kg_llm.py")
    for needle in ("HUB_IN_LINKS = 1000", "page.abstract[:200]", "_hgb(300, learning_rate=0.08)",
                   "fold_of = {s: i % 5", "accept_target: float = 0.97, budget: float = 0.02",
                   "min_n: int = 20) -> dict:"):
        assert needle in pairs, needle
    assert "abstract[:300]" in kgllm

    dev = r"\emph{Development}"
    rows = [
        r"\multicolumn{3}{@{}l}{\textit{Ontologies (Bio-ML, Anatomy)}}",
        r"Candidates per source & 20, character 3--5-grams & Earlier study~\cite{sawant2026lexical} (best lexical retriever on Anatomy)",
        r"Anchor tiers & four; no edit-distance tier & " + dev + r": tier precision against whole references, test mappings included, of eight tasks, among them OMIM$\rightarrow$ORDO, pharmacology and body",
        r"Anchor gate & precision $\ge$ 0.97 on $\ge$ 10 matches & " + dev + r", same analysis: precise and imprecise tiers fell either side of 0.97",
        r"Entity text & label, synonyms, superclasses, part-of & Earlier study~\cite{sawant2026kgsemembed} (short form of the best template)",
        r"Encoder & BioLORD-2023 & Validation rule (Hits@1)",
        r"Shortlist & 5 candidates & Default",
        r"Accept target & precision $\ge$ 0.99 on $\ge$ 20 sources & Default; post hoc, 0.90 does better (Online Resource~4)",
        r"Reject cut & loses $\le$ 1\% of recoverable sources & Default",
        r"Tiers on, fusion weight, thresholds, 1:1 & per task & Validation, per task",
        r"1:1 conflicts & anchors keep their targets & Validation pilot (81 conflicts)",
        r"Prompt text, ``ignore'' line, examples & placeholder names, neutral, three own & Validation rule",
        r"Kinds of examples & first, lower and no candidate & Default",
        r"Qualifier examples & location, side, part, number, subtype & Default, one list for every task",
        r"LLM and decoding & Gemma~4 26B, 4-bit; temperature 0, seed 0; context 4,096 & Default (open weights, one laptop)",
        "GAP",
        r"\multicolumn{3}{@{}l}{\textit{Knowledge Graph track}}",
        r"Validation split & 20\% of each pair's pages & Default",
        r"Page text & first 200 characters of the abstract & Default",
        r"Encoder & bge-large-en-v1.5 & Earlier study~\cite{sawant2026kgsemembed}",
        r"Hub cut & 1,000 in-links & Default; development replays on the test split changed little "
        rf"(Table~{article_ref('tab:kg-components', '3')} of the article)",
        r"Pair scorer and router & gradient boosting, 300 iterations, rate 0.08, 5 folds & Default",
        r"Accept target & 97\% precision & " + dev + r": 99\% in the first full run; 97\% after replays that reported validation and test F1, better on both",
        r"Reject budget & 2\% of recoverable pages & " + dev + r": the fixed value of routing simulations scored on the test split; kept after replays compared 1, 2 and 5\%",
        r"Held-out thresholds & label-free, 97\% and 2\%, groups $\ge$ 20 & " + dev + r", same replays",
        r"Fusion weight, scorer, router, anchor check & learned & Validation (scorer and router pooled over pairs)",
        r"Wiki text, examples, questions per call & names; three own (none held-out); one & Validation rule",
        r"Prompt content & top 5, 300 abstract characters, fixed examples & Default",
        r"LLM decoding & temperature 0, seed 0; context 8,192 & Default",
    ]
    rr = r">{\raggedright\arraybackslash}"
    esm_table("tab_settings", rf"{rr}p{{38mm}}{rr}p{{45mm}}{rr}p{{70mm}}",
              [r"Setting & Value & Origin \\"], rows,
              r"Fixed settings of the frozen runs and where each value comes from. \emph{Default}: set when "
              r"the method was written and never tuned. \emph{Earlier study}: carried over from our studies on "
              r"Anatomy. \emph{Validation rule}: chosen on validation by a rule committed before any answer was "
              rf"seen (Section~{article_ref('sec:protocol-choices', '4.3')} of the article). "
              r"\emph{Validation, per task}: set by the pipeline from each "
              r"task's validation data. \emph{Development}: set before the freeze, with results that included "
              r"test mappings in view.",
              "tab:settings", size=r"\footnotesize")
    macro("SettingsDevCount", ["no", "one", "two", "three", "four", "five", "six", "seven"][sum(dev in r for r in rows)])


def main():
    OUT.mkdir(exist_ok=True)
    kg_track()
    bioml_2022()
    examples_ablation()
    neoplasms_partial()
    human_check()
    anatomy()
    kg_components()
    errors_by_stage()
    kg_coverage_and_llm()
    extra_numbers()
    datasets()
    bioml_2024()
    bioml_more()
    cost()
    settings_origins()
    scorer_checks()
    posthoc()
    fig_ranking()
    fig_routing()
    lines = ["% generated by paper/make_numbers.py from the stored results; do not edit"]
    lines += [rf"\newcommand{{\{k}}}{{{v}}}" for k, v in sorted(macros.items())]
    (OUT / "numbers.tex").write_text("\n".join(lines) + "\n")
    print(f"wrote {len(macros)} numbers, {len(list(OUT.glob('tab_*.tex')))} tables and "
          f"{len(list(OUT.glob('fig_*.tex')))} charts to {OUT}")


if __name__ == "__main__":
    main()
