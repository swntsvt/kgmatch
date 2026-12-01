"""Build the flat upload folder JIIS asks for, and check the manuscript against its rules.

JIIS takes LaTeX only, with no subfolders: the source, style files, figures and the compiled PDF in
one folder. This script
  1. regenerates the numbers and tables (make_numbers.py) and compiles main.tex;
  2. writes submission/main.tex with every \\input{...} inlined (sections/, generated/), and copies
     refs.bib, the compiled .bbl, sn-jnl.cls, sn-basic.bst, any figures and main.pdf beside it;
  3. compiles that folder on its own, in a scratch copy, as the submission system will;
  4. reports what still blocks submission: TODO and outline markers, unchecked (VERIFY) citations,
     the page count (at most 25 including references), the abstract length (150-250 words) and the
     number of keywords (4-6).
It exits non-zero while anything blocks submission, but still writes the folder for inspection.

usage: cd paper && ../venv/bin/python make_submission.py
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PAPER = Path(__file__).resolve().parent
OUT = PAPER / "submission"
STYLE = ["sn-jnl.cls", "sn-basic.bst"]
FIGURE_EXT = {".pdf", ".eps", ".png", ".jpg", ".tif", ".tiff"}


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def latexmk(cwd, outdir=None):
    cmd = ["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error"]
    if outdir:
        cmd.append(f"-outdir={outdir}")
    return run(cmd + ["main.tex"], cwd)


def inline(path: Path, seen=()) -> str:
    """The file's text with each \\input{x} replaced by the text of x(.tex), recursively."""
    text = path.read_text()

    def repl(m):
        target = PAPER / m.group(1)
        target = target if target.suffix == ".tex" else target.with_suffix(".tex")
        if target in seen:
            sys.exit(f"circular \\input of {target}")
        return f"% ---- begin {target.relative_to(PAPER)}\n{inline(target, seen + (target,))}% ---- end {target.relative_to(PAPER)}\n"
    return re.sub(r"(?<!%)\\input\{([^}]+)\}", repl, text)


def pages(log: str) -> int:
    m = re.search(r"Output written on \S+ \((\d+) pages?", log)
    return int(m.group(1)) if m else -1


def main():
    if run([sys.executable, "make_numbers.py"], PAPER).returncode:
        sys.exit("make_numbers.py failed")
    if latexmk(PAPER, "build").returncode:
        sys.exit("main.tex does not compile; see build/main.log")
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    flat = inline(PAPER / "main.tex")
    (OUT / "main.tex").write_text(flat)
    for name in STYLE + ["refs.bib"]:
        shutil.copy(PAPER / name, OUT / name)
    shutil.copy(PAPER / "build" / "main.bbl", OUT / "main.bbl")
    for fig in (PAPER / "figures").glob("*") if (PAPER / "figures").exists() else []:
        if fig.suffix.lower() in FIGURE_EXT:
            shutil.copy(fig, OUT / fig.name)  # no subfolders: \includegraphics must use bare names
    shutil.copy(PAPER / "build" / "main.pdf", OUT / "main.pdf")

    with tempfile.TemporaryDirectory() as tmp:  # compile the flat folder alone
        for f in OUT.iterdir():
            if f.name != "main.pdf":
                shutil.copy(f, tmp)
        res = latexmk(Path(tmp))
        log = (Path(tmp) / "main.log").read_text(errors="replace") if (Path(tmp) / "main.log").exists() else ""
        standalone_ok = res.returncode == 0
    n_pages = pages(log)

    abstract = re.search(r"\\abstract\{(.*?)\}\s*\n\s*\\keywords", flat, re.S)
    words = 0
    if abstract:
        text = re.sub(r"\\outline\{[^}]*\}|\\todo\{[^}]*\}", " ", abstract.group(1))
        text = re.sub(r"\\[a-zA-Z]+\{\}|\\[a-zA-Z]+", " X ", text)  # a macro (often a number) counts as a word
        words = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9.\-]*", text))
    keywords = re.search(r"\\keywords\{(.*?)\}", flat, re.S)
    n_keywords = len([k for k in keywords.group(1).split(",") if k.strip()]) if keywords else 0
    todos = len(re.findall(r"\\todo\{", flat))
    outlines = len(re.findall(r"\\outline\{", flat))
    verify = len(re.findall(r"VERIFY", (PAPER / "refs.bib").read_text()))
    undefined = len(re.findall(r"undefined", log))

    checks = [
        ("flat folder compiles on its own", standalone_ok, ""),
        ("pages (at most 25, including references)", 0 < n_pages <= 25, str(n_pages)),
        ("abstract words (150-250)", 150 <= words <= 250, str(words)),
        ("keywords (4-6)", 4 <= n_keywords <= 6, str(n_keywords)),
        ("no \\todo markers", todos == 0, str(todos)),
        ("no outline (draft) text", outlines == 0, str(outlines)),
        ("no unchecked citations (VERIFY in refs.bib)", verify == 0, str(verify)),
        ("no undefined references or citations", undefined == 0, str(undefined)),
    ]
    print(f"wrote {OUT} ({len(list(OUT.iterdir()))} files)")
    for name, ok, value in checks:
        print(f"  [{'ok' if ok else 'BLOCKS'}] {name}{': ' + value if value else ''}")
    blocking = [c for c in checks if not c[1]]
    print("ready to upload" if not blocking else f"{len(blocking)} item(s) block submission")
    sys.exit(1 if blocking else 0)


if __name__ == "__main__":
    main()
