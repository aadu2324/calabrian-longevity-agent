#!/usr/bin/env bash
# Build the named arXiv version of the AgenticLS paper from the same source as
# the anonymous workshop copy, package it, and verify the tarball compiles in
# an empty directory.
#
# main.tex stays anonymous in the repository; this script flips its build-mode
# switch (\anontrue -> \anonfalse) in a staged copy only, which loads
# arxiv_front.tex. arXiv never runs bibtex, so main.bbl travels instead of
# references.bib.
#
# Engine note: this uses tectonic (XeTeX). arXiv compiles with pdflatex.
# The source avoids XeTeX-only features and carries \pdfoutput=1, but only
# arXiv's own preview is a true pdflatex check -- read it before announcing.
#
# Usage: TECTONIC=/path/to/tectonic bash paper/agenticls/make_arxiv_tarball.sh
#
# SUPERSEDED (2026-12-22) by make_arxiv_tarball.py, which builds with pdflatex,
# the engine arXiv actually uses, and fails on undefined citations or
# references as well. Both scripts write the SAME arxiv-submission.tar.gz, so
# running this one silently replaces a pdflatex-verified tarball with a
# tectonic-verified one -- a weaker guarantee for the same filename. It
# therefore refuses to run unless you opt in explicitly.
set -euo pipefail

if [ "${ALLOW_TECTONIC_BUILD:-0}" != "1" ]; then
  cat >&2 <<'GUARD'
make_arxiv_tarball.sh is superseded by make_arxiv_tarball.py.

  python paper/agenticls/make_arxiv_tarball.py

The Python build uses pdflatex (what arXiv runs) rather than tectonic/XeTeX,
and additionally fails on any undefined citation or reference. Both write the
same arxiv-submission.tar.gz, so this script would overwrite the verified
tarball with one checked by a different engine.

To run it anyway:  ALLOW_TECTONIC_BUILD=1 bash paper/agenticls/make_arxiv_tarball.sh
GUARD
  exit 2
fi

TECTONIC="${TECTONIC:-tectonic}"
PAPER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_TARBALL="$PAPER_DIR/arxiv-submission.tar.gz"
OUT_PDF="$PAPER_DIR/main_arxiv.pdf"
STAGE="$(mktemp -d)"
CLEANROOM="$(mktemp -d)"
trap 'rm -rf "$STAGE" "$CLEANROOM"' EXIT

FIGURES=(workflow.pdf shap_mean_abs.pdf permutation_null.pdf e2_sweep.pdf)

echo "==> Staging a named copy"
mkdir -p "$STAGE/figures"
cp "$PAPER_DIR"/{main.tex,arxiv_front.tex,neurips_2026.sty,references.bib} "$STAGE/"
for f in "${FIGURES[@]}"; do cp "$PAPER_DIR/figures/$f" "$STAGE/figures/"; done
sed -i.bak 's/^\\anontrue % BUILD-MODE/\\anonfalse % BUILD-MODE/' "$STAGE/main.tex"
rm "$STAGE/main.tex.bak"
if ! grep -q '^\\anonfalse % BUILD-MODE' "$STAGE/main.tex"; then
  echo "FAIL: could not switch main.tex to the arXiv build." >&2
  exit 1
fi

echo "==> Compiling to produce main.bbl"
(cd "$STAGE" && "$TECTONIC" --keep-intermediates main.tex >/dev/null 2>&1)
[ -s "$STAGE/main.bbl" ] || { echo "FAIL: no main.bbl produced." >&2; exit 1; }

echo "==> Inlining the bibliography (arXiv reads main.bbl; no bibtex anywhere)"
python3 - "$STAGE/main.tex" <<'PY'
import sys
path = sys.argv[1]
src = open(path).read()
old = "\\bibliography{references}"
if src.count(old) != 1:
    sys.exit("FAIL: expected exactly one \\bibliography{references}")
open(path, "w").write(src.replace(old, "\\input{main.bbl}"))
PY

echo "==> Writing $OUT_TARBALL"
tar --format=ustar -czf "$OUT_TARBALL" -C "$STAGE" \
  main.tex main.bbl arxiv_front.tex neurips_2026.sty figures

echo "==> Clean-room test: tarball contents only, no references.bib"
tar -xzf "$OUT_TARBALL" -C "$CLEANROOM"
if [ -e "$CLEANROOM/references.bib" ] || [ -e "$CLEANROOM/figures/workflow_anon.png" ]; then
  echo "FAIL: unexpected file in tarball." >&2
  exit 1
fi
(cd "$CLEANROOM" && "$TECTONIC" --keep-logs main.tex > build.log 2>&1) || {
  echo "FAIL: clean-room build failed:" >&2; tail -20 "$CLEANROOM/build.log" >&2; exit 1; }
if grep -qiE "Running BibTeX" "$CLEANROOM/build.log"; then
  echo "FAIL: BibTeX ran in the clean room; the tarball still depends on it." >&2
  exit 1
fi
if grep -qiE "(Citation|Reference) .* undefined" "$CLEANROOM/main.log"; then
  echo "FAIL: undefined citations or references in clean-room build:" >&2
  grep -iE "(Citation|Reference) .* undefined" "$CLEANROOM/main.log" >&2
  exit 1
fi
cp "$CLEANROOM/main.pdf" "$OUT_PDF"
echo "==> OK: $OUT_TARBALL builds on its own; preview at $OUT_PDF"
