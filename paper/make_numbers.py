"""Write the paper's tables and numbers (generated/*.tex) from the stored results. No number in the
paper is typed by hand: each comes from a result file named below, or, for published systems,
from the constants here, which carry their sources.

usage: venv/bin/python paper/make_numbers.py    (from the repository root or anywhere)
"""
import json
from pathlib import Path

PAPER = Path(__file__).resolve().parent
ROOT = PAPER.parent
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
# official results pages and the MILA paper, as in README.md "Comparison with published results"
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
        ("Matcha-DL (2023--24, MILA paper)", "2024", 0.806, 0.714, 0.757),
        ("HybridOM", "2024", 0.747, 0.718, 0.732),
        ("LogMapBio", "2024", 0.675, 0.793, 0.729),
        ("MILA, Llama-3.1-70B (paper)", "2024", 0.926, 0.863, 0.893),
    ],
}
# OAEI Anatomy, whole reference: (P, R, F1, recall+ or None), as in step5_anatomy.md / README.md
ANATOMY_PUBLISHED = [
    ("Matcha (best 2022--2025)", 0.951, 0.931, 0.941, 0.82),
    ("MILA, Llama-3.1-70B (paper)", 0.974, 0.875, 0.922, None),
    ("Agent-OM", 0.959, 0.883, 0.920, 0.698),
    ("ALIN", 0.942, 0.884, 0.912, 0.70),
    ("LogMapLLM", 0.964, 0.842, 0.899, 0.588),
    ("StringEquiv baseline", 0.997, 0.622, 0.766, 0.0),
]
TASK_NAME = {"ncit-doid": r"NCIt $\rightarrow$ DOID", "neoplas": r"SNOMED $\rightarrow$ NCIt neoplasms"}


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


def small_ci(c):  # an interval on its own table row, under its value
    return rf"{{\scriptsize ({c[0]:.3f}--{c[1]:.3f})}}"


def small_dci(c):
    return rf"{{\scriptsize [{signed(c[0])}, {signed(c[1])}]}}"


def table(name, colspec, header, rows, caption, label, notes=None):
    lines = [r"\begin{table}[t]", r"\centering", rf"\caption{{{caption}}}", rf"\label{{{label}}}",
             r"\setlength{\tabcolsep}{3.5pt}",
             rf"\begin{{tabular}}{{@{{}}{colspec}@{{}}}}", r"\toprule", header + r" \\", r"\midrule"]
    for r in rows:
        lines.append(r"\midrule" if r == "MID" else r + r" \\")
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
    floors, calls, held_floors, held_calls = [], 0, [], 0
    for pair in PAIRS:
        m = load(KG / pair / "metrics.json")
        floors.append(m["instances"]["phase1_2"]["test"]["f1"])
        calls += m["llm"]["calls"]
        h = load(KG / "other-pairs" / pair / "metrics.json")
        held_floors.append(h["instances"]["phase1_2"]["test"]["f1"])
        held_calls += h["llm"]["calls"]
    split, held, off = rr["split: as run"], rr["held-out: as run"], rr["held-out: anchor check off"]
    rows = []
    for i, (pair, short) in enumerate(PAIRS.items()):
        rows.append(" & ".join([short, f3(floors[i]), rf"\textbf{{{f3(split[pair]['f1'])}}}", f3(held_floors[i]),
                                rf"\textbf{{{f3(held[pair]['f1'])}}}", f3(off[pair]["f1"]),
                                f"{KG_PUBLISHED['DogMa'][i]:.2f}", f"{KG_PUBLISHED['TIM'][i]:.2f}"]))
    rows.append("MID")
    mean = lambda xs: sum(xs) / len(xs)  # noqa: E731
    rows.append(" & ".join(["Mean", f3(mean(floors)), rf"\textbf{{{f3(split['mean']['f1'])}}}", f3(mean(held_floors)),
                            rf"\textbf{{{f3(held['mean']['f1'])}}}", f3(off["mean"]["f1"]),
                            f"{KG_PUBLISHED['DogMa'][5]:.2f}", f"{KG_PUBLISHED['TIM'][5]:.2f}"]))
    rows.append(" & ".join(["\\quad 95\\% CI", "", small_ci(split["mean"]["ci"]), "", small_ci(held["mean"]["ci"]),
                            small_ci(off["mean"]["ci"]), "", ""]))
    table("tab_kg", "lrrrrrrr",
          r" & \multicolumn{2}{c}{Split (20\% labels)} & \multicolumn{3}{c}{Held-out (no own labels)} & & \\"
          "\n" r"Pair & no LLM & \textbf{kgmatch} & no LLM & \textbf{kgmatch} & check off$^\dagger$ & DogMa & TIM",
          rows,
          "OAEI Knowledge Graph track (v4): F1 on wiki pages, test split (80\\% of each pair's reference "
          "pages), with bootstrap 95\\% intervals for the means.",
          "tab:kg",
          r"$^\dagger$Computed after the runs from the saved answers; not part of the frozen method. "
          r"DogMa and TIM (OAEI 2025) use no reference labels.")
    d = rr["held-out: as run minus split: as run"]
    macro("KgSplitMean", f3(split["mean"]["f1"]))
    macro("KgSplitMeanCI", ci(split["mean"]["ci"]))
    macro("KgHeldMean", f3(held["mean"]["f1"]))
    macro("KgHeldMeanCI", ci(held["mean"]["ci"]))
    macro("KgHeldMinusSplit", signed(d["diff"]))
    macro("KgHeldMinusSplitCI", dci(d["ci"]))
    macro("KgHeldCheckOffMean", f3(off["mean"]["f1"]))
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


def bioml_2022():
    a = load(ONTO / "step3" / "analysis.json")
    rows = []
    for task in ("ncit-doid", "neoplas"):
        m = load(ONTO / task / "metrics.json")
        bench = m["benchmark"]
        rows.append(rf"\multicolumn{{7}}{{@{{}}l}}{{\textit{{{TASK_NAME[task]}}}}}")
        for phase, name in (("phase1_only", "Phase 1"), ("phase1_2", "Phase 1+2"), ("phase1_2_3", r"\textbf{Phase 1+2+3}")):
            t, b = m["test"]["matching"][phase], bench[phase]
            ba, br = b["all_predictions"], b["reference_sources_only"]
            rows.append(" & ".join([name, f3(t["f1"]), f3(t["accuracy"]),
                                    f3(ba["precision"]), f3(ba["recall"]), f3(ba["f1"]), f3(br["f1"])]))
        rows.append(" & ".join(["\\quad 95\\% CI", small_ci(a[task]["test_f1"]["frozen"]["ci"]),
                                small_ci(a[task]["accuracy"]["frozen"]["ci"]), "", "",
                                small_ci(a[task]["bench_all"]["frozen"]["ci"]), small_ci(a[task]["bench_ref"]["frozen"]["ci"])]))
        if task == "ncit-doid":
            rows.append("MID")
        macro("Bio" + ("Ncit" if task == "ncit-doid" else "Neo") + "Bench", f3(bench["phase1_2_3"]["all_predictions"]["f1"]))
        macro("Bio" + ("Ncit" if task == "ncit-doid" else "Neo") + "BenchRef",
              f3(bench["phase1_2_3"]["reference_sources_only"]["f1"]))
        macro("Bio" + ("Ncit" if task == "ncit-doid" else "Neo") + "PhaseOneBench",
              f3(bench["phase1_only"]["all_predictions"]["f1"]))
        calls = load(ROOT / "configs" / "ontology_paper.json")["runs"][task]["close_calls"]["all"]
        macro("Bio" + ("Ncit" if task == "ncit-doid" else "Neo") + "CloseCalls", f"{calls:,}")
    table("tab_bioml2022", "lrrrrrr",
          r" & \multicolumn{2}{c}{Test split (ours)} & \multicolumn{4}{c}{Bio-ML benchmark (official)} \\"
          "\n" r"Matcher & F1 & Acc. & P & R & F1 & F1 ref.$^\dagger$",
          rows,
          "Bio-ML 2022, equivalence matching, semi-supervised setting: the frozen runs. Our protocol scores "
          "the test split's sources; the benchmark scores every predicted pair with the training mappings "
          "ignored (checked against DeepOnto). Bootstrap 95\\% intervals.",
          "tab:bioml2022",
          r"$^\dagger$Benchmark F1 with predictions restricted to sources in the test reference.")
    rows = []
    for task in ("ncit-doid", "neoplas"):
        b = load(ONTO / task / "metrics.json")["benchmark"]["phase1_2_3"]
        rows.append(rf"\multicolumn{{5}}{{@{{}}l}}{{\textit{{{TASK_NAME[task]}}}}}")
        rows.append(" & ".join([r"\textbf{kgmatch, frozen}", "2022", f3(b["all_predictions"]["precision"]),
                                f3(b["all_predictions"]["recall"]), rf"\textbf{{{f3(b['all_predictions']['f1'])}}}"]))
        rows.append(" & ".join(["kgmatch, frozen, ref.\\ sources only", "2022",
                                f3(b["reference_sources_only"]["precision"]), f3(b["reference_sources_only"]["recall"]),
                                f3(b["reference_sources_only"]["f1"])]))
        for name, ed, p, r, f in BIOML_PUBLISHED[task]:
            rows.append(" & ".join([name, ed, f3(p), f3(r), f3(f)]))
        if task == "ncit-doid":
            rows.append("MID")
    table("tab_bioml_published", "llrrr", r"System & Edition & P & R & F1", rows,
          "Bio-ML semi-supervised global matching against published results. The 2024 rows used the "
          "2023/2024 edition, whose scored classes and mappings equal 2022's (Section~\\ref{sec:protocol}); "
          "kgmatch on 2024 follows in Section~\\ref{sec:bioml2024}.",
          "tab:bioml-published")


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
    block("Anatomy (Online Resource 1)", an, (("test_f1", "test F1"), ("accuracy", "accuracy"), ("oaei_all", "OAEI F1")))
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
    macro("NeoEstPrecision", f"{est['value']:.2f}")
    macro("NeoEstPrecisionCI", f"({est['ci'][0]:.2f}--{est['ci'][1]:.2f})")
    macro("NeoMeasuredPrecision", f3(est["measured"]))


def anatomy():
    s = load(ONTO / "step5" / "analysis.json")
    rows = []
    for name, key in (("kgmatch, first run (hand-written text and rules)", "first"), (r"\textbf{kgmatch, frozen (generic)}", "frozen")):
        v = s["oaei_all"][key]
        rows.append(" & ".join([name, f3(v["precision"]), f3(v["recall"]),
                                f3(v["value"]) + (" " + ci(v["ci"]) if key == "frozen" else ""), f3(s["recall_plus"][key])]))
    for name, p, r, f, rp in ANATOMY_PUBLISHED:
        rows.append(" & ".join([name, f3(p), f3(r), f3(f), "--" if rp is None else f"{rp:.3f}"]))
    table("tab_anatomy", "lrrrr", r"System & P & R & F1 & Recall+", rows,
          "OAEI Anatomy, whole reference (1,516 pairs). kgmatch tunes on 20\\% of the source classes' "
          "reference pairs, so its whole-reference score is not like-for-like with unsupervised OAEI systems.",
          "tab:anatomy")
    macro("AnaFrozenOaei", f3(s["oaei_all"]["frozen"]["value"]))
    macro("AnaFirstOaei", f3(s["oaei_all"]["first"]["value"]))
    macro("AnaFrozenPrecision", f3(s["oaei_all"]["frozen"]["precision"]))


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
          "pairs, accept 99\\%, budget 2\\%). Floor: F1 without the LLM. Ceiling: F1 if every LLM answer "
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
    cols["KG track (split)"] = (fn, fp)
    onto = load(ONTO / "step4" / "errors.json")
    for task in ("ncit-doid", "neoplas"):
        fn, fp = [0] * 6, [0] * 6
        for cause, v in onto[task]["causes"].items():
            fn[onto_map[cause]] += v["fn"]
            fp[onto_map[cause]] += v["fp"]
        cols[TASK_NAME[task].replace(" neoplasms", "")] = (fn, fp)
    pct = lambda x, tot: f"{100 * x / tot:.0f}\\%" if tot else "--"  # noqa: E731
    rows = []
    for i, st in enumerate(stages):
        cells = [st]
        for fn, fp in cols.values():
            cells += [pct(fn[i], sum(fn)), pct(fp[i], sum(fp))]
        rows.append(" & ".join(cells))
    rows.append("MID")
    rows.append(" & ".join(["Total (count)"] + [f"{sum(c[0]):,} & {sum(c[1]):,}" for c in cols.values()]))
    header = (" & " + " & ".join(rf"\multicolumn{{2}}{{c}}{{{k}}}" for k in cols) + r" \\" + "\n"
              + "Stage" + " & FN & FP" * len(cols))
    table("tab_errors", "l" + "rr" * len(cols), header, rows,
          "Where the errors come from, on the test splits of the frozen runs: the share of misses (FN) and "
          "of false positives (FP) by the stage that caused them. Neoplasms is SNOMED$\\rightarrow$NCIt.",
          "tab:errors")
    neo = cols[TASK_NAME["neoplas"].replace(" neoplasms", "")]
    macro("NeoSeveralTargetsFnShare", f"{100 * neo[0][4] / sum(neo[0]):.0f}")
    kgc = cols["KG track (split)"]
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
    rows.append(r"\multicolumn{4}{@{}l}{\textit{Bio-ML 2022, semi-supervised: classes}}")
    for task in ("ncit-doid", "neoplas"):
        m = load(ONTO / task / "metrics.json")
        sources = sum(m["test"]["routing"].values()) + m["validation"]["sources"]
        test = sum(len(t) for t in load_reference(PRESETS[task]["reference"]).values())
        train = sum(len(t) for t in load_reference(PRESETS[task]["validation_reference"]).values())
        rows.append(" & ".join([TASK_NAME[task], f"{sources:,}", f"{test + train:,}", f"{train:,}"]))
    table("tab_datasets", "lrrr", r"Dataset & Source entities & Reference pairs & Used as labels", rows,
          "Datasets. Source entities are the query wiki's pages or the source ontology's classes. Labels: "
          "for the KG track, the validation split (20\\% of each pair's reference pages); for Bio-ML, the "
          "training mappings (30\\%). Everything else is test data.",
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
        if task == "ncit-doid":
            rows.append("MID")
    table("tab_bioml2024", "lrrr", r"Metric & 2022 & 2024 & 2024 $-$ 2022", rows,
          "Bio-ML 2024 against 2022, frozen settings, on the same source classes and split (the 2024 "
          "context classes marked \\texttt{use\\_in\\_alignment = false} are left out, as the official "
          "evaluation ignores them). Bootstrap 95\\% intervals; the difference is paired.",
          "tab:bioml2024")


def scorer_checks():
    c = load(ONTO / "deeponto_check" / "comparison.json")
    macro("DeepOntoRuns", str(len(c)))
    macro("DeepOntoAllSame", "yes" if all(x["same_as_deeponto"] for x in c) else "NO")


def main():
    OUT.mkdir(exist_ok=True)
    kg_track()
    bioml_2022()
    examples_ablation()
    neoplasms_partial()
    anatomy()
    kg_components()
    errors_by_stage()
    kg_coverage_and_llm()
    extra_numbers()
    datasets()
    bioml_2024()
    scorer_checks()
    lines = ["% generated by paper/make_numbers.py from the stored results; do not edit"]
    lines += [rf"\newcommand{{\{k}}}{{{v}}}" for k, v in sorted(macros.items())]
    (OUT / "numbers.tex").write_text("\n".join(lines) + "\n")
    print(f"wrote {len(macros)} numbers and {len(list(OUT.glob('tab_*.tex')))} tables to {OUT}")


if __name__ == "__main__":
    main()
