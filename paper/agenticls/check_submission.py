"""Check the arXiv submission packet against the artifacts it describes.

verify_paper.py checks that the paper's numbers trace to result files. This
checks the layer above it: that arxiv-metadata.txt still describes the PDF and
the tarball as they are now. Metadata goes stale silently -- a field written
from one build and submitted with another is wrong in exactly the way nobody
notices until it is public.

Run it immediately before submitting:

    python paper/agenticls/check_submission.py

It needs pdftotext (poppler). On Windows, Git for Windows ships one at
C:/Program Files/Git/mingw64/bin/pdftotext.exe; set PDFTOTEXT to override.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

PAPER = Path(__file__).resolve().parent
REPO = PAPER.parents[1]
PDF = PAPER / "main_arxiv.pdf"
TARBALL = PAPER / "arxiv-submission.tar.gz"
META = PAPER / "arxiv-metadata.txt"
REPO_URL = "https://github.com/aadu2324/calabrian-longevity-agent"

EXPECTED_FILES = sorted([
    "main.tex", "arxiv_front.tex", "neurips_2026.sty", "main.bbl",
    "figures/e2_sweep.pdf", "figures/permutation_null.pdf",
    "figures/shap_mean_abs.pdf", "figures/workflow.pdf",
])

ABSTRACT_LIMIT = 1920  # arXiv's metadata field limit.
EXPECTED_PAGES = 14

failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f"   [{detail}]" if detail else ""))
    if not ok:
        failures.append(label)


def normalise(s: str) -> str:
    """Collapse whitespace and fold the glyphs a PDF renders for ASCII input."""
    for src, dst in (("\u00ad", ""), ("\u2013", "--"), ("\u2014", "--"),
                     ("\u2018", "'"), ("\u2019", "'"), ("\u201c", '"'),
                     ("\u201d", '"'), ("\u2212", "-")):
        s = s.replace(src, dst)
    return re.sub(r"\s+", " ", s).strip()


def find_pdftotext() -> str:
    for candidate in (os.environ.get("PDFTOTEXT"), shutil.which("pdftotext"),
                      r"C:/Program Files/Git/mingw64/bin/pdftotext.exe"):
        if candidate and Path(candidate).exists():
            return candidate
    sys.exit("pdftotext not found; install poppler or set PDFTOTEXT")


def pdf_text() -> str:
    out = PAPER / "_submission_check.txt"
    subprocess.run([find_pdftotext(), "-q", str(PDF), str(out)], check=True)
    try:
        return out.read_text(encoding="utf-8", errors="replace")
    finally:
        out.unlink(missing_ok=True)


def section(meta: str, name: str) -> str:
    m = re.search(rf"^{name}[^\n]*\n=+\n\n(.*?)(?=\n=+\n[A-Z]|\Z)", meta, re.S | re.M)
    assert m, f"section {name} not found in arxiv-metadata.txt"
    return m.group(1).strip()


def main() -> int:
    for path in (PDF, TARBALL, META):
        if not path.exists():
            sys.exit(f"missing {path.name}; run make_arxiv_tarball.py first")

    text = pdf_text()
    flat = normalise(text)
    meta = META.read_text(encoding="utf-8")

    # pdftotext separates pages with a form feed.
    pages = text.count("\f")
    check(f"PDF is {EXPECTED_PAGES} pages", pages == EXPECTED_PAGES, f"{pages} pages")

    title = section(meta, "TITLE")
    check("metadata title matches the PDF", normalise(title) in flat)

    authors = [n.strip() for n in section(meta, "AUTHORS").splitlines()[0].split(",")]
    check("metadata lists 5 authors", len(authors) == 5, str(len(authors)))
    absent = [n for n in authors if n not in flat]
    check("every metadata author appears in the PDF", not absent, ", ".join(absent))
    check("the PDF is the named build, not the anonymous one",
          "Anonymous" not in text and "asivaraman@imsa.edu" in text)

    abstract = section(meta, "ABSTRACT")
    n_chars = len(" ".join(abstract.split()))
    check(f"abstract is within arXiv's {ABSTRACT_LIMIT}-character limit",
          n_chars <= ABSTRACT_LIMIT, f"{n_chars} chars")
    declared = re.search(r"ABSTRACT\s+\((\d+) characters", meta)
    check("the declared character count is the real one",
          bool(declared) and int(declared.group(1)) == n_chars,
          f"declared {declared.group(1) if declared else '?'}, actual {n_chars}")
    # The metadata documents one repair to the rendered text: pdftotext drops
    # the hyphen where "multi-omics" breaks across lines. Undo that here rather
    # than let it look like a divergence.
    rendered = normalise(re.sub(r"-\n", "", text)).replace("multiomics", "multi-omics")
    check("metadata abstract is the PDF's abstract verbatim",
          normalise(abstract) in rendered)

    comments = section(meta, "COMMENTS").split("\n\n")[0]
    check("comments field names the public repository", REPO_URL in comments)
    check("comments field states the conference status in full",
          "two-page version was accepted" in comments
          and "no formal withdrawal was filed" in comments)

    with tarfile.open(TARBALL) as tf:
        members = sorted(m.name for m in tf.getmembers() if m.isfile())
        tex = tf.extractfile("main.tex").read().decode("utf-8", "replace")
        front = tf.extractfile("arxiv_front.tex").read().decode("utf-8", "replace")
        bbl = tf.extractfile("main.bbl").read().decode("utf-8", "replace")

    check(f"tarball holds exactly the {len(EXPECTED_FILES)} expected files",
          members == EXPECTED_FILES,
          ", ".join(sorted(set(members) ^ set(EXPECTED_FILES))) or "exact match")
    check("tarball carries no PDF of the paper",
          not any(m.endswith(".pdf") and m.startswith("main") for m in members))
    check("tarball carries no references.bib (arXiv never runs bibtex)",
          "references.bib" not in members)
    check("tarball's main.tex is the named build", "\\anonfalse" in tex)
    check("pdfoutput is set in the first five lines of main.tex",
          any("\\pdfoutput=1" in line for line in tex.splitlines()[:5]))
    check("front matter in the tarball publishes the repository URL", REPO_URL in front)

    n_bibitems = len(re.findall(r"\\bibitem", bbl))
    check("main.bbl carries the bibliography", n_bibitems > 0, f"{n_bibitems} entries")
    check("metadata's citation count matches main.bbl",
          f"{n_bibitems} citations resolved" in meta, f"bbl has {n_bibitems}")

    # Count what the verifier prints, not its call sites: several checks run
    # inside loops, so the source count understates the real total.
    run = subprocess.run([sys.executable, str(PAPER / "verify_paper.py")],
                         capture_output=True, text=True, cwd=REPO)
    n_checks = len([l for l in run.stdout.splitlines()
                    if l.startswith(("PASS", "FAIL"))])
    check("verify_paper.py reports all checks passing",
          "ALL CHECKS PASS" in run.stdout, f"{n_checks} checks")
    declared_checks = re.search(r"(\d+) checks that re-derive", meta)
    check("metadata's verifier check count is current",
          bool(declared_checks) and int(declared_checks.group(1)) == n_checks,
          f"metadata says {declared_checks.group(1) if declared_checks else '?'}, "
          f"verifier ran {n_checks}")

    print()
    if failures:
        print(f"{len(failures)} failure(s) -- do not submit:")
        for f in failures:
            print("  -", f)
        return 1
    print("ALL SUBMISSION CHECKS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
