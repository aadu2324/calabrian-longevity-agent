#!/usr/bin/env bash
# Build the arXiv submission tarball and verify it compiles in isolation.
#
# arXiv runs pdflatex repeatedly but never runs bibtex, so the bibliography
# must travel as main.bbl rather than references.bib. This script regenerates
# main.bbl from references.bib, packages only the files arXiv needs, then
# extracts the tarball into a scratch directory containing nothing else and
# compiles it there. A tarball that builds in that directory will build on
# arXiv; one that does not, will not.
#
# Usage: bash paper/make_arxiv_tarball.sh
set -euo pipefail

PAPER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_TARBALL="$PAPER_DIR/arxiv-submission.tar.gz"
STAGE="$(mktemp -d)"
CLEANROOM="$(mktemp -d)"
trap 'rm -rf "$STAGE" "$CLEANROOM"' EXIT

FIGURES=(workflow volcano alpha_diversity results_summary shap_mean_abs permutation_null)

echo "==> Refreshing main.bbl from references.bib"
cd "$PAPER_DIR"
pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null
bibtex main >/dev/null
pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null
pdflatex -interaction=nonstopmode -halt-on-error main.tex >/dev/null

echo "==> Staging submission files"
mkdir -p "$STAGE/figures"
cp main.tex main.bbl "$STAGE/"
for f in "${FIGURES[@]}"; do
  cp "figures/$f.pdf" "$STAGE/figures/"
done

echo "==> Writing $OUT_TARBALL"
tar --force-local --format=ustar -czf "$OUT_TARBALL" -C "$STAGE" main.tex main.bbl figures

echo "==> Clean-room test: extracting into an empty directory"
tar --force-local -xzf "$OUT_TARBALL" -C "$CLEANROOM"
cd "$CLEANROOM"
if [ -e references.bib ]; then
  echo "FAIL: references.bib leaked into the tarball; arXiv would ignore it anyway." >&2
  exit 1
fi

echo "==> Compiling without bibtex, the way arXiv does"
for pass in 1 2 3; do
  pdflatex -interaction=nonstopmode main.tex >"pass$pass.log" 2>&1
done

if grep -q "LaTeX Warning" pass3.log; then
  echo "FAIL: warnings remain after the final pass:" >&2
  grep "LaTeX Warning" pass3.log >&2
  exit 1
fi

pages="$(grep -o "Output written on main.pdf ([0-9]* pages" pass3.log | grep -o "[0-9]*")"
echo "==> OK: built $pages pages from the tarball alone, no warnings."
