"""Workbook for a person to judge the 240 sampled error cases blind (paper: Section 7, protocol-ai).

The paper's error analysis reads eight seeded samples of 30 cases, all first judged by an AI
assistant (Claude): four Bio-ML samples in ontology_paper/step4/ (2022 runs) and four KG-track
samples in kgtrack_generic/step6/ (frozen split run). This script writes human_check.xlsx: one
sheet per sample with the material the assistant judged from and an empty verdict column, and
none of the assistant's verdicts. score_check.py reads the filled-in file back.

Material, as the assistant saw it:
  Bio-ML (step4/sample_<group>.jsonl): each class's label, synonyms and named parents, and, where
    the LLM made the decision, the five candidates it was shown (numbered as in its reason) and its
    stated reason.
  KG track (step6/sample_<group>.jsonl): each page's title, page type and the first 170
    characters of its abstract, parsed as step6/sample_cases.info() does from the 2017 dbkwik
    data (state/<pair>.desc.pkl); for "outside" cases, the source page the reference maps to
    kgmatch's target (state/<pair>.pkl), as sample_cases.py printed it.
Left out: the rule-based "pattern" tags, which the assistant's printout also showed. Added: a
page's address after its title where the page's label differs from it (one case, anchor-22, whose
label is just "Legends"), and "…" where an abstract is cut.

usage: make_workbook.py   -> human_check.xlsx in this folder (needs openpyxl)
"""
import json
import math
import pickle
import re
from pathlib import Path
from urllib.parse import unquote

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

HERE = Path(__file__).resolve().parent
ONTO = HERE.parent / "ontology_paper" / "step4"
KG = HERE.parent / "kgtrack_generic"
OUT = HERE / "human_check.xlsx"
N = 30
FIRST = 4  # first case row: title, question, header above it

# --- verdicts: the categories the assistant used (manual_judgments.py docstrings), defined ---------
ONTO_OUTSIDE = {
    "equivalent": "kgmatch's target means the same as the source class.",
    "target broader": "The target is more general than the source (the source is one kind of the target).",
    "target narrower": "The target is more specific than the source (the target is one kind of the source).",
    "wrong": "The target is a different class, neither broader nor narrower.",
    "unclear": "The material is not enough to decide.",
}
ONTO_NONE = {
    "LLM too strict": "The reference target means the same as the source, so the LLM should have chosen it.",
    "both defensible": "The reference target could fairly be judged equivalent or not.",
    "reference doubtful": "The reference target does not mean the same as the source, so \"none\" was right.",
}
ONTO_WRONG = {
    "kgmatch wrong": "The reference's target is right and kgmatch's is not.",
    "reference doubtful": "kgmatch's target is as good as or better than the reference's.",
    "both defensible": "Either target is a fair reading of the source.",
}
KG_UNJUDGED = {
    "correct": "The two pages describe the same entity.",
    "plausible": "A near match of the kind the reference itself accepts, such as a game item mapped "
                 "to the thing it depicts.",
    "wrong": "A different entity (often a disambiguation or homonym page).",
}
KG_ERRORS = {
    "kgmatch wrong": "The reference's target is the right page and kgmatch's is not.",
    "reference convention": "Both name the same entity; the reference follows a page convention of the "
                            "target wiki (e.g. a \"/Legends\" subpage, or the comics name for an MCU "
                            "character) that kgmatch did not.",
    "duplicate page": "kgmatch's match is right, but the source wiki has a second page for the entity and "
                      "the reference lists only that one.",
    "both disambiguation": "The reference and kgmatch both point at disambiguation pages.",
    "reference doubtful": "kgmatch's answer (or \"none\") is as good as or better than the reference's.",
    "both defensible": "Either target is a fair reading.",
    "unclear": "Too little text to judge.",
}
KG_OUTSIDE = {  # the same categories, worded for a source page the reference does not map
    "kgmatch wrong": "kgmatch's target is not this source page's match; the reference's own source page is.",
    "reference convention": "Both source pages name the same entity; the reference follows a page "
                            "convention of the wikis that kgmatch did not.",
    "duplicate page": "kgmatch's match is right: the two source pages describe the same entity, and the "
                      "reference lists only the other one.",
    "both disambiguation": "The pages involved are disambiguation pages.",
    "reference doubtful": "kgmatch's match fits this source page as well as or better than the "
                          "reference's source page.",
    "both defensible": "Either source page is a fair match for the target.",
    "unclear": "Too little text to judge.",
}

TASK = {"neoplas": "SNOMED CT → NCIt (neoplasms)", "ncit-doid": "NCIt → DOID"}
NO_REASON = {
    "outside_anchor": "(none: a string anchor made this mapping, without the LLM)",
    "anchor_wrong": "(none: a string anchor made this mapping, without the LLM)",
    "accept_wrong": "(none: auto-accepted without asking the LLM)",
}
KG_WHAT = {
    "LLM: answered none": "The LLM answered none.",
    "LLM: picked another candidate": "The LLM chose another page.",
    "LLM shortlist: reference page not among the 5 shown": "The reference page was not among the 5 pages "
                                                           "shown to the LLM.",
}

SHOWN = ("Candidates shown to the LLM", 30)
# sheet name, sample, title, question, verdicts, material columns (header, width)
SHEETS = [
    ("B1 Neoplasms unmapped", "outside_neoplas",
     "Neoplasms (SNOMED CT → NCIt): predictions for SNOMED classes the reference leaves unmapped",
     "kgmatch mapped each SNOMED class to an NCIt class; the reference has no mapping for it. "
     "How does kgmatch's target relate to the source class?",
     ONTO_OUTSIDE, [("Source class (SNOMED CT)", 38), ("kgmatch's target (NCIt)", 38), SHOWN, ("LLM's reason", 46)]),
    ("B2 NCIt unmapped", "outside_ncit",
     "NCIt → DOID: predictions for NCIt classes the reference leaves unmapped",
     "kgmatch mapped each NCIt class to a DOID class; the reference has no mapping for it. "
     "How does kgmatch's target relate to the source class?",
     ONTO_OUTSIDE, [("Source class (NCIt)", 38), ("kgmatch's target (DOID)", 38), SHOWN, ("LLM's reason", 46)]),
    ("B3 Bio-ML LLM none", "none",
     "Bio-ML: the LLM answered \"none\" although the reference target was among the candidates it was shown",
     "Should the LLM have chosen the reference target?",
     ONTO_NONE, [("Task", 15), ("Source class", 38), ("Reference target (shown to the LLM)", 38), SHOWN,
                 ("LLM's reason for \"none\"", 46)]),
    ("B4 Bio-ML wrong target", "wrong",
     "Bio-ML: kgmatch chose a different target from the reference's",
     "The reference maps the source class to the reference target; kgmatch chose another. Which is right?",
     ONTO_WRONG, [("Task", 15), ("Source class", 34), ("kgmatch's target", 34), ("Reference target", 34),
                  SHOWN, ("LLM's reason", 42)]),
    ("K1 KG unjudged", "unjudged",
     "KG track: predictions the reference cannot judge",
     "The source page is not in the reference, and kgmatch's target is not a reference target, so the "
     "benchmark never scores this match. Is it correct?",
     KG_UNJUDGED, [("Wikis (source → target)", 26), ("Source page", 50), ("kgmatch's target", 50)]),
    ("K2 KG anchors", "anchor",
     "KG track: an exact-title anchor mapped the page to a different target from the reference's",
     "kgmatch matched the source page by its exact title and did not ask the LLM. Which target is right?",
     KG_ERRORS, [("Wikis (source → target)", 26), ("Source page", 42), ("Reference target", 42),
                 ("kgmatch's target", 42)]),
    ("K3 KG LLM", "llm",
     "KG track: the LLM step missed the reference's target",
     "The LLM answered none, chose another page, or was not shown the reference page. Which is right?",
     KG_ERRORS, [("Wikis (source → target)", 26), ("What happened", 22), ("Source page", 40),
                 ("Reference target", 40), ("kgmatch's answer", 40)]),
    ("K4 KG outside", "outside",
     "KG track: a page outside the reference mapped to a target the reference gives to another page",
     "The source page is not in the reference. kgmatch mapped it to a target that the reference matches "
     "with a different source page. Is kgmatch's match right?",
     KG_OUTSIDE, [("Wikis (source → target)", 26), ("Source page (not in the reference)", 42),
                  ("kgmatch's target", 42), ("Source page the reference maps to that target", 42)]),
]
INPUT_COLS = [("Your verdict", 22), ("Looked up (optional)", 24), ("Note (optional)", 32)]


# --- case material -------------------------------------------------------------------------------
def onto_class(c):
    if not c:
        return "none"
    syn = "; ".join(c["synonyms"]) or "none listed"
    par = "; ".join(c["parents"]) or "none listed"
    return f"{c['label']}\nSynonyms: {syn}\nParents: {par}"


def onto_rows(group):
    rows = []
    for r in map(json.loads, (ONTO / f"sample_{group}.jsonl").open()):
        reason = r.get("llm_reason") or NO_REASON[r["cause"]]
        shown = ("\n".join(f"[{i}] {t}" for i, t in enumerate(r["shortlist"], 1)) if r.get("llm_reason")
                 else "(the LLM was not asked)")
        gold = "\n\n".join((f"Target {i + 1} of {len(r['gold'])}: " if len(r["gold"]) > 1 else "") + onto_class(g)
                           for i, g in enumerate(r["gold"]))
        if group.startswith("outside"):
            cells = [onto_class(r["source"]), onto_class(r["predicted"]), shown, reason]
        elif group == "none":
            cells = [TASK[r["task"]], onto_class(r["source"]), gold, shown, reason]
        else:
            cells = [TASK[r["task"]], onto_class(r["source"]), onto_class(r["predicted"]), gold, shown, reason]
        rows.append((r["id"], cells))
    return rows


def page(uri, desc, labels):
    """Title, type and abstract start, parsed as step6/sample_cases.info() does."""
    if not uri:
        return "none"
    d = desc.get(uri, "")
    typ = re.search(r"type: (.*)", d)
    ab = re.search(r"abstract: (.*)", d, re.S)
    ab = re.sub(r"\s+", " ", re.sub(r"\{\{.*?\}\}|\{\{[^}]*$", "", ab.group(1))).strip() if ab else ""
    address = unquote(uri.rsplit("/resource/", 1)[-1]).replace("_", " ")
    title = labels.get(uri) or address
    if title != address:  # e.g. the label "Legends" for "Padawan braid/Legends"
        title = f"{title} (page address: {address})"
    typ = typ.group(1).strip() if typ else "not given"
    ab = (ab[:170] + " …" if len(ab) > 170 else ab) or "none"
    return f"{title}\nType: {typ}\nAbstract: {ab}"


def wiki(uri):
    return re.search(r"webdatacommons\.org/([^/]+)/resource/", uri).group(1).removesuffix(".wikia.com")


def kg_rows(group):
    cases = [json.loads(line) for line in (KG / "step6" / f"sample_{group}.jsonl").open()]
    data = {}
    for p in sorted({c["pair"] for c in cases}):
        ex = pickle.load((KG / "state" / f"{p}.desc.pkl").open("rb"))
        gold = pickle.load((KG / "state" / f"{p}.pkl").open("rb"))["gold"]
        data[p] = ex["desc"], ex["labels"], {t: s for s, ts in gold.items() for t in ts}
    rows = []
    for c in cases:
        desc, labels, inv = data[c["pair"]]
        pg = lambda u: page(u, desc, labels)  # noqa: E731
        target = c.get("gold") or c["predicted"]
        wikis = f"{wiki(c['source'])} →\n{wiki(target)}"
        if group == "unjudged":
            cells = [wikis, pg(c["source"]), pg(c["predicted"])]
        elif group == "anchor":
            cells = [wikis, pg(c["source"]), pg(c["gold"]), pg(c["predicted"])]
        elif group == "llm":
            cells = [wikis, KG_WHAT[c["cause"]], pg(c["source"]), pg(c["gold"]), pg(c["predicted"])]
        else:
            cells = [wikis, pg(c["source"]), pg(c["predicted"]), pg(inv.get(c["predicted"]))]
        rows.append((f"{group}-{c['id']:02d}", cells))
    return rows


# --- layout --------------------------------------------------------------------------------------
FONT = Font(name="Arial", size=10)
BOLD = Font(name="Arial", size=10, bold=True)
TITLE = Font(name="Arial", size=13, bold=True)
GREY = PatternFill("solid", fgColor="D9D9D9")
YELLOW_HEAD = PatternFill("solid", fgColor="FFE699")
YELLOW = PatternFill("solid", fgColor="FFF2CC")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")


def lines(text, width):
    """Wrapped line count for Arial 10 in a column of this width (about one character per unit)."""
    return sum(max(1, math.ceil(len(par) / max(width - 2, 1))) for par in str(text).split("\n"))


def height(cells_widths):
    return min(409, 13 * max(lines(t, w) for t, w in cells_widths) + 6)


def put(ws, row, col, value, font=FONT, fill=None):
    cell = ws.cell(row=row, column=col, value=value)
    cell.font, cell.alignment, cell.border = font, WRAP, BOX
    if fill:
        cell.fill = fill
    return cell


def case_sheet(wb, name, group, title, question, verdicts, cols, rows):
    ws = wb.create_sheet(name)
    cols = [("Case", 18)] + cols + INPUT_COLS
    last = len(cols)
    ws.cell(row=1, column=1, value=f"{name.split()[0]} · {title}").font = TITLE
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=last)
    ws.cell(row=2, column=1, value=f"{question}  Choose one in \"Your verdict\": {' · '.join(verdicts)}. "
                                   "The \"Verdicts\" sheet defines each.").font = BOLD
    ws.cell(row=2, column=1).alignment = WRAP
    ws.row_dimensions[2].height = 13 * lines(ws.cell(row=2, column=1).value,
                                             sum(w for _, w in cols)) + 8
    for j, (head, width) in enumerate(cols, 1):
        put(ws, 3, j, head, BOLD, YELLOW_HEAD if j > last - len(INPUT_COLS) else GREY)
        ws.column_dimensions[get_column_letter(j)].width = width
    ws.row_dimensions[3].height = 30
    assert len(rows) == N, (group, len(rows))
    for i, (cid, cells) in enumerate(rows):
        r = FIRST + i
        put(ws, r, 1, cid, BOLD)
        for j, text in enumerate(cells, 2):
            put(ws, r, j, text)
        for j in range(last - len(INPUT_COLS) + 1, last + 1):
            put(ws, r, j, None, fill=YELLOW)
        ws.row_dimensions[r].height = height([(t, w) for t, (_, w) in zip(cells, cols[1:])])
    vcol = get_column_letter(last - len(INPUT_COLS) + 1)
    dv = DataValidation(type="list", formula1='"' + ",".join(verdicts) + '"', allow_blank=True,
                        showErrorMessage=True, errorTitle="Not a verdict",
                        error="Please choose one of the verdicts in the list.")
    assert len(dv.formula1) <= 255
    ws.add_data_validation(dv)
    dv.add(f"{vcol}{FIRST}:{vcol}{FIRST + N - 1}")
    ws.freeze_panes = f"B{FIRST}"
    ws.sheet_view.zoomScale = 110
    return vcol


README = [
    ("Why", "The paper's error analysis (Section 7) reads eight random samples of 30 cases. An AI "
            "assistant (Claude) judged all 240. The paper needs a person to judge the same cases "
            "independently. We will then report how often you and the assistant agree, and where you "
            "differ, your verdict is the one the paper uses."),
    ("Judge blind", "The assistant's verdicts are not in this workbook. Please don't look at them, or talk "
                    "the cases over with the authors, until you have finished."),
    ("What to do", "Sheets B1–B4 and K1–K4 each hold one sample of 30 cases and start with the question to "
                   "answer. For each case, read the material and choose a verdict from the drop-down list "
                   "in the yellow \"Your verdict\" column; the \"Verdicts\" sheet defines each one. The other "
                   "two yellow columns are optional: \"Looked up\" for anything you consulted beyond the "
                   "sheet, \"Note\" for a short reason or a doubt. Please leave everything else as it is, "
                   "including the case IDs and the order of the rows."),
    ("The material", "It is what the assistant saw. Ontology classes (B sheets): the label, synonyms and "
                     "named parents and, where the LLM decided, the five candidates it was shown and its "
                     "stated reason. Wiki pages (K sheets): the title, page type and first 170 characters of the abstract, from the "
                     "2017 data. You may look things up, for example in BioPortal, the NCI Thesaurus "
                     "browser or on the wikis (now on fandom.com, and changed since 2017); if you do, say "
                     "what in \"Looked up\"."),
    ("Order", "Sheets B1–B4 and K1 give numbers in the paper, so please do them first. K2–K4 support its "
              "description of the error patterns."),
    ("Time", "About 1 minute per ontology case and 1–2 minutes per wiki case: 4–6 hours in all. You can "
             "stop at any point and save; the progress table below shows how far you are."),
    ("When done", "Save the file and send it back to the first author."),
]
EXAMPLE = [
    ("Case", "example (made up; not in any sheet)"),
    ("Source class (SNOMED CT)", "Malignant neoplasm of thyroid gland\nSynonyms: Malignant tumour of thyroid "
                                 "gland\nParents: Malignant neoplasm of endocrine gland"),
    ("kgmatch's target (NCIt)", "Thyroid Gland Carcinoma\nSynonyms: Carcinoma of the Thyroid Gland\n"
                                "Parents: Malignant Thyroid Gland Neoplasm"),
    ("LLM's reason", "Thyroid gland carcinoma is a malignant neoplasm of the thyroid gland."),
    ("Your verdict", "target narrower"),
    ("Looked up (optional)", "NCI Thesaurus browser"),
    ("Note (optional)", "a carcinoma is one kind of malignant neoplasm"),
]


def readme_sheet(ws, progress):
    ws.title = "Read me"
    for col, width in zip("ABCDEFG", (16, 40, 40, 34, 18, 22, 30)):
        ws.column_dimensions[col].width = width
    ws.cell(row=1, column=1, value="Checking the sampled error judgements of the kgmatch paper").font = TITLE
    r = 3
    for head, text in README:
        ws.cell(row=r, column=1, value=head).font = BOLD
        ws.cell(row=r, column=1).alignment = WRAP
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=4)
        c = ws.cell(row=r, column=2, value=text)
        c.font, c.alignment = FONT, WRAP
        ws.row_dimensions[r].height = 13 * lines(text, 114) + 6
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="How a filled-in row looks").font = BOLD
    r += 1
    for j, (head, text) in enumerate(EXAMPLE, 1):
        put(ws, r, j, head, BOLD, YELLOW_HEAD if j > 4 else GREY)
        put(ws, r + 1, j, text, BOLD if j == 1 else FONT, YELLOW if j > 4 else None)
    ws.row_dimensions[r].height = 30
    ws.row_dimensions[r + 1].height = height([(t, w) for (_, t), w in zip(EXAMPLE, (16, 40, 40, 34, 18, 22, 30))])
    r += 3
    ws.cell(row=r, column=1, value="Progress").font = BOLD
    r += 1
    for j, head in enumerate(("Sheet", "Feeds", "Verdicts entered", "Cases"), 1):
        put(ws, r, j, head, BOLD, GREY)
    for name, feeds, vcol in progress:
        r += 1
        put(ws, r, 1, name)
        put(ws, r, 2, feeds)
        put(ws, r, 3, f"=COUNTA('{name}'!{vcol}{FIRST}:{vcol}{FIRST + N - 1})")
        put(ws, r, 4, N)
    put(ws, r + 1, 1, "Total", BOLD)
    put(ws, r + 1, 3, f"=SUM(C{r - len(progress) + 1}:C{r})", BOLD)
    put(ws, r + 1, 4, f"=SUM(D{r - len(progress) + 1}:D{r})", BOLD)


def verdict_sheet(wb):
    ws = wb.create_sheet("Verdicts")
    for col, width in zip("ABC", (26, 22, 90)):
        ws.column_dimensions[col].width = width
    ws.cell(row=1, column=1, value="What each verdict means").font = TITLE
    for j, head in enumerate(("Sheets", "Verdict", "Meaning"), 1):
        put(ws, 3, j, head, BOLD, GREY)
    r = 4
    for sheets, defs in (("B1, B2 (unmapped classes)", ONTO_OUTSIDE), ("B3 (LLM answered none)", ONTO_NONE),
                         ("B4 (wrong target)", ONTO_WRONG), ("K1 (unjudged predictions)", KG_UNJUDGED),
                         ("K2, K3 (anchors, LLM)", KG_ERRORS), ("K4 (outside pages)", KG_OUTSIDE)):
        for k, (v, meaning) in enumerate(defs.items()):
            put(ws, r, 1, sheets if k == 0 else "", BOLD)
            put(ws, r, 2, v, BOLD)
            put(ws, r, 3, meaning)
            ws.row_dimensions[r].height = 13 * lines(meaning, 90) + 6
            r += 1
    ws.freeze_panes = "A4"


def main():
    wb = Workbook()
    wb.properties.creator = "kgmatch"
    wb.properties.title = "kgmatch: blind check of the sampled error judgements"
    progress = []
    for name, group, title, question, verdicts, cols in SHEETS:
        rows = onto_rows(group) if name.startswith("B") else kg_rows(group)
        vcol = case_sheet(wb, name, group, title, question, verdicts, cols, rows)
        feeds = "numbers in the paper" if name[:2] in ("B1", "B2", "B3", "B4", "K1") else "error patterns"
        progress.append((name, feeds, vcol))
    readme_sheet(wb.worksheets[0], progress)
    verdict_sheet(wb)
    wb.move_sheet("Verdicts", offset=-(len(wb.sheetnames) - 2))
    wb.active = 0
    wb.calculation.fullCalcOnLoad = True
    wb.save(OUT)
    print(f"wrote {OUT.name}: sheets {wb.sheetnames}")


if __name__ == "__main__":
    main()
