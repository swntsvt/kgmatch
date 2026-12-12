"""Read back the filled-in human_check.xlsx: agreement with the assistant, and the final verdicts.

The reader's verdicts are compared with the assistant's (ontology_paper/step4/manual_judgments.csv
and kgtrack_generic/step6/manual_judgments.csv): for each sample, the share of cases where the two
agree and Cohen's kappa; overall, the share and a pooled kappa (labels prefixed by sample). It also
prints each paper figure built on the samples under the assistant's, the reader's and the final
verdicts.

Disagreements settled by discussion go in a CSV with columns case, verdict, reason (default
settled.csv in this folder); a case not listed keeps the reader's verdict. With --write DIR the
script also writes the two judgement files with the final verdicts in `verdict` and the reader's
note in `note`, keeping the assistant's in verdict_ai and note_ai and the reader's own in
verdict_reader, looked_up and settled_reason. Copying them over the originals, then rerunning
ontology_paper/neoplasms_reporting.py and the paper's make_numbers.py, is a separate step.

usage: score_check.py FILLED.xlsx [--settled CSV] [--out DIR] [--write DIR]
   -> DIR/agreement.json and DIR/disagreements.csv (DIR: --out, default this folder)
"""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from make_workbook import FIRST, N, SHEETS  # noqa: E402  (sheet names, samples, verdict lists)

ONTO_CSV = HERE.parent / "ontology_paper" / "step4" / "manual_judgments.csv"
KG_CSV = HERE.parent / "kgtrack_generic" / "step6" / "manual_judgments.csv"


def assistant():
    """case id -> (sample, row of the judgement file), ids as the workbook shows them."""
    out = {}
    for r in csv.DictReader(ONTO_CSV.open()):
        out[r["id"]] = (r["id"].rsplit("-", 1)[0], r)
    for r in csv.DictReader(KG_CSV.open()):
        out[f"{r['group']}-{int(r['id']):02d}"] = (r["group"], r)
    return out


def read_workbook(path, ai):
    wb = load_workbook(path, read_only=False)
    reader, errors = {}, []
    for name, group, _, _, verdicts, _ in SHEETS:
        if name not in wb.sheetnames:
            errors.append(f"sheet {name!r} is missing")
            continue
        ws = wb[name]
        head = {ws.cell(row=FIRST - 1, column=j).value: j for j in range(1, ws.max_column + 1)}
        want = sorted(c for c, (g, _) in ai.items() if g == group)
        seen = []
        for r in range(FIRST, FIRST + N):
            cell = lambda h: ws.cell(row=r, column=head[h]).value  # noqa: E731
            cid = str(cell("Case") or "").strip()
            seen.append(cid)
            raw = str(cell("Your verdict") or "").strip()
            match = [v for v in verdicts if v.lower() == raw.lower()]
            if raw and not match:
                errors.append(f"{name} {cid}: {raw!r} is not one of {list(verdicts)}")
            reader[cid] = {"sample": group, "sheet": name, "verdict": match[0] if match else "",
                           "looked_up": str(cell("Looked up (optional)") or "").strip(),
                           "note": str(cell("Note (optional)") or "").strip()}
        if sorted(seen) != want:
            errors.append(f"{name}: the case IDs differ from the sample's ({sorted(set(want) - set(seen))[:3]} ...)")
    return reader, errors


def read_settled(path, reader):
    if not path.exists():
        return {}, []
    allowed = {g: set(v) for _, g, _, _, v, _ in SHEETS}
    settled, errors = {}, []
    for r in csv.DictReader(path.open()):
        cid, v = r["case"].strip(), r["verdict"].strip()
        if cid not in reader:
            errors.append(f"settled: unknown case {cid!r}")
        elif v not in allowed[reader[cid]["sample"]]:
            errors.append(f"settled {cid}: {v!r} is not a verdict of its sample")
        else:
            settled[cid] = {"verdict": v, "reason": r.get("reason", "").strip()}
    return settled, errors


def kappa(a, b):
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in ca) / n ** 2
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def figures(v):
    """The paper's figures built on the samples (make_numbers.py, neoplasms_reporting.py), from
    a mapping case -> verdict."""
    def count(sample, *verdicts):
        return sum(1 for c, x in v.items() if c.rsplit("-", 1)[0] == sample and x in verdicts)
    return {
        "NeoSampleEquivalent (of 30)": count("outside_neoplas", "equivalent"),
        "NcitOutsideEquivalent (of 30)": count("outside_ncit", "equivalent"),
        "OntoNoneTooStrict (of 30)": count("none", "LLM too strict"),
        "OntoWrongKgmatch (of 30)": count("wrong", "kgmatch wrong"),
        "OntoWrongRefDoubtful (of 30)": count("wrong", "reference doubtful"),
        "KgUnjudgedStrict": round(count("unjudged", "correct") / N, 2),
        "KgUnjudgedLenient": round(count("unjudged", "correct", "plausible") / N, 2),
    }


def write_final(out, ai, reader, settled):
    out.mkdir(parents=True, exist_ok=True)
    for src, name in ((ONTO_CSV, "ontology_step4_manual_judgments.csv"),
                      (KG_CSV, "kgtrack_step6_manual_judgments.csv")):
        rows = list(csv.DictReader(src.open()))
        fields = list(rows[0]) + ["verdict_ai", "note_ai", "verdict_reader", "looked_up", "settled_reason"]
        with (out / name).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            for r in rows:
                cid = r["id"] if src == ONTO_CSV else f"{r['group']}-{int(r['id']):02d}"
                h, s = reader[cid], settled.get(cid, {})
                w.writerow({**r, "verdict": s.get("verdict", h["verdict"]), "note": h["note"],
                            "verdict_ai": r["verdict"], "note_ai": r["note"], "verdict_reader": h["verdict"],
                            "looked_up": h["looked_up"], "settled_reason": s.get("reason", "")})
        print(f"wrote {out / name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("filled", type=Path)
    ap.add_argument("--settled", type=Path, default=HERE / "settled.csv")
    ap.add_argument("--out", type=Path, default=HERE)
    ap.add_argument("--write", type=Path)
    args = ap.parse_args()

    ai = assistant()
    reader, errors = read_workbook(args.filled, ai)
    settled, err2 = read_settled(args.settled, reader)
    errors += err2
    if errors:
        print("Problems in the filled-in file:", *errors, sep="\n  ")
        sys.exit(1)
    missing = [c for c, h in reader.items() if not h["verdict"]]

    per, a_all, b_all, disagree = {}, [], [], []
    for name, group, *_ in SHEETS:
        cases = [c for c, h in reader.items() if h["sample"] == group and h["verdict"]]
        a = [ai[c][1]["verdict"] for c in cases]
        b = [reader[c]["verdict"] for c in cases]
        agree = sum(x == y for x, y in zip(a, b))
        per[name] = {"sample": group, "judged": len(cases), "agree": agree,
                     "share": round(agree / len(cases), 3) if cases else None, "kappa": kappa(a, b),
                     "pairs (assistant, reader)": {f"{x} | {y}": k for (x, y), k in sorted(Counter(zip(a, b)).items())}}
        a_all += [f"{group}:{x}" for x in a]
        b_all += [f"{group}:{x}" for x in b]
        disagree += [{"case": c, "sheet": name, "assistant": ai[c][1]["verdict"], "assistant_note": ai[c][1]["note"],
                      "reader": reader[c]["verdict"], "reader_note": reader[c]["note"],
                      "looked_up": reader[c]["looked_up"], "settled": settled.get(c, {}).get("verdict", "")}
                     for c in cases if ai[c][1]["verdict"] != reader[c]["verdict"]]
    agree = sum(x == y for x, y in zip(a_all, b_all))
    overall = {"judged": len(a_all), "of": len(reader), "agree": agree,
               "share": round(agree / len(a_all), 3) if a_all else None, "pooled_kappa": kappa(a_all, b_all)}
    final = {c: settled.get(c, {}).get("verdict", h["verdict"]) for c, h in reader.items()}
    figs = {"assistant": figures({c: g[1]["verdict"] for c, g in ai.items()}),
            "reader": figures({c: h["verdict"] for c, h in reader.items()}), "final": figures(final)}

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "agreement.json").write_text(json.dumps(
        {"workbook": args.filled.name, "missing": missing, "overall": overall, "per_sheet": per,
         "settled": len(settled), "figures": figs}, indent=1) + "\n")
    with (args.out / "disagreements.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(disagree[0]) if disagree else ["case"])
        w.writeheader()
        w.writerows(disagree)

    print(f"verdicts entered: {len(a_all)} of {len(reader)}" + (f" ({len(missing)} missing)" if missing else ""))
    for name, p in per.items():
        print(f"  {name:24s} agree {p['agree']:2d}/{p['judged']:2d}  kappa {p['kappa']}")
    print(f"  {'all':24s} agree {agree}/{len(a_all)} ({overall['share']})  pooled kappa {overall['pooled_kappa']}")
    print(f"disagreements: {len(disagree)} -> {args.out / 'disagreements.csv'}; settled: {len(settled)}")
    print(f"{'figure':32s} {'assistant':>10s} {'reader':>8s} {'final':>8s}")
    for k in figs["assistant"]:
        print(f"  {k:30s} {figs['assistant'][k]:>10} {figs['reader'][k]:>8} {figs['final'][k]:>8}")
    if args.write:
        if missing:
            sys.exit(f"not writing: {len(missing)} cases have no verdict")
        write_final(args.write, ai, reader, settled)


if __name__ == "__main__":
    main()
