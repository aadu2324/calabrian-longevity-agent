#!/usr/bin/env python3
"""Build the named arXiv version of the AgenticLS paper and verify it.

This is the pdflatex counterpart to make_arxiv_tarball.sh. arXiv compiles
submissions with pdflatex and never runs bibtex, so the only build that
actually proves a tarball will work is a pdflatex build, from the tarball
alone, with no references.bib present. That is what this script does.

main.tex stays anonymous in the repository. This flips its build-mode switch
(\\anontrue -> \\anonfalse) in a staged copy only, which loads
arxiv_front.tex and names the authors.

Usage:  py paper/agenticls/make_arxiv_tarball.py
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

PAPER_DIR = Path(__file__).resolve().parent
OUT_TARBALL = PAPER_DIR / "arxiv-submission.tar.gz"
OUT_PDF = PAPER_DIR / "main_arxiv.pdf"

SOURCES = ["main.tex", "arxiv_front.tex", "neurips_2026.sty"]
FIGURES = ["workflow.pdf", "shap_mean_abs.pdf", "permutation_null.pdf", "e2_sweep.pdf"]
# Shipped in the tarball. references.bib is deliberately absent: the
# bibliography travels as main.bbl because arXiv does not run bibtex.
PACKAGED = SOURCES + ["main.bbl"]

ANON_ON = "\\anontrue % BUILD-MODE"
ANON_OFF = "\\anonfalse % BUILD-MODE"
BIB_CALL = "\\bibliography{references}"
BIB_INLINE = "\\input{main.bbl}"


def fail(msg: str) -> None:
    sys.exit(f"FAIL: {msg}")


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, errors="replace")


def stage(dest: Path) -> None:
    """Copy sources into dest and switch the build to the named version."""
    (dest / "figures").mkdir(parents=True, exist_ok=True)
    for name in SOURCES + ["references.bib"]:
        shutil.copy2(PAPER_DIR / name, dest / name)
    for name in FIGURES:
        shutil.copy2(PAPER_DIR / "figures" / name, dest / "figures" / name)

    tex = dest / "main.tex"
    src = tex.read_text(encoding="utf-8")
    if src.count(ANON_ON) != 1:
        fail(f"expected exactly one {ANON_ON!r} in main.tex")
    tex.write_text(src.replace(ANON_ON, ANON_OFF), encoding="utf-8")
    if ANON_OFF not in tex.read_text(encoding="utf-8"):
        fail("could not switch main.tex to the named arXiv build")


def build_bbl(stage_dir: Path) -> None:
    """pdflatex -> bibtex -> pdflatex x2, producing main.bbl."""
    r = run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"], stage_dir)
    if r.returncode != 0:
        fail("first pdflatex pass failed:\n" + r.stdout[-2500:])
    r = run(["bibtex", "main"], stage_dir)
    bbl = stage_dir / "main.bbl"
    if not bbl.exists() or not bbl.stat().st_size:
        fail("bibtex produced no main.bbl:\n" + r.stdout[-2000:])
    for _ in range(2):
        run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"], stage_dir)

    blg = stage_dir / "main.blg"
    if blg.exists():
        log = blg.read_text(encoding="utf-8", errors="replace")
        problems = [ln for ln in log.splitlines()
                    if re.search(r"^(Warning--|I couldn't|Repeated entry)", ln)]
        if problems:
            print("  bibtex warnings:")
            for ln in problems[:10]:
                print("    " + ln)


def inline_bibliography(stage_dir: Path) -> None:
    """Replace \\bibliography{references} with \\input{main.bbl}.

    Without this, a pdflatex run in the clean room would look for
    references.bib, which is not shipped.
    """
    tex = stage_dir / "main.tex"
    src = tex.read_text(encoding="utf-8")
    if src.count(BIB_CALL) != 1:
        fail(f"expected exactly one {BIB_CALL!r} in main.tex")
    tex.write_text(src.replace(BIB_CALL, BIB_INLINE), encoding="utf-8")


def write_tarball(stage_dir: Path) -> None:
    for name in PACKAGED:
        if not (stage_dir / name).exists():
            fail(f"{name} missing from the staged build")
    with tarfile.open(OUT_TARBALL, "w:gz", format=tarfile.USTAR_FORMAT) as tar:
        for name in PACKAGED:
            tar.add(stage_dir / name, arcname=name)
        tar.add(stage_dir / "figures", arcname="figures",
                filter=lambda ti: ti if ti.isdir() or ti.name.endswith(".pdf") else None)


def clean_room_test() -> int:
    """Extract into an empty directory and compile with pdflatex only."""
    with tempfile.TemporaryDirectory() as tmp:
        room = Path(tmp)
        with tarfile.open(OUT_TARBALL, "r:gz") as tar:
            tar.extractall(room, filter="data")

        for forbidden in ("references.bib", "figures/workflow_anon.png", "main_arxiv.pdf"):
            if (room / forbidden).exists():
                fail(f"unexpected file in tarball: {forbidden}")

        logs = []
        for i in (1, 2, 3):
            r = run(["pdflatex", "-interaction=nonstopmode", "main.tex"], room)
            logs.append(r.stdout)
            if r.returncode != 0 and i == 1:
                fail("clean-room pdflatex failed:\n" + r.stdout[-2500:])

        log = (room / "main.log").read_text(encoding="utf-8", errors="replace")
        undefined = re.findall(r"(?:Citation|Reference) [`'][^']*' .*undefined", log)
        if undefined:
            fail("undefined citations or references after the final pass:\n  "
                 + "\n  ".join(sorted(set(undefined))[:15]))
        if re.search(r"Warning: There were undefined", log):
            fail("LaTeX reports undefined references in the final pass")

        pages = re.search(r"Output written on main\.pdf \((\d+) pages", logs[-1])
        if not pages:
            fail("no PDF produced in the clean room")

        missing = [f for f in FIGURES if f"figures/{f}" not in log]
        if missing:
            fail(f"figures not loaded in clean-room build: {missing}")

        shutil.copy2(room / "main.pdf", OUT_PDF)
        warnings = [ln for ln in log.splitlines() if "LaTeX Warning" in ln]
        if warnings:
            print(f"  {len(warnings)} LaTeX warning(s) in the final pass:")
            for ln in warnings[:10]:
                print("    " + ln.strip())
        return int(pages.group(1))


def main() -> None:
    if shutil.which("pdflatex") is None:
        fail("pdflatex not found; it is the engine arXiv uses, so this must pass")

    with tempfile.TemporaryDirectory() as tmp:
        stage_dir = Path(tmp)
        print("==> Staging a named copy (\\anonfalse)")
        stage(stage_dir)
        print("==> pdflatex + bibtex to produce main.bbl")
        build_bbl(stage_dir)
        print("==> Inlining the bibliography (arXiv never runs bibtex)")
        inline_bibliography(stage_dir)
        shutil.copy2(stage_dir / "main.bbl", PAPER_DIR / "main.bbl")
        print(f"==> Writing {OUT_TARBALL.name}")
        write_tarball(stage_dir)

    print("==> Clean-room test: tarball contents only, pdflatex only")
    pages = clean_room_test()
    print(f"==> OK: {pages} pages from the tarball alone with pdflatex.")
    print(f"    tarball: {OUT_TARBALL}")
    print(f"    preview: {OUT_PDF}")


if __name__ == "__main__":
    main()
