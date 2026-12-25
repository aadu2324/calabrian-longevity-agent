# Outputs: pre-correction artifacts

Everything in this directory was produced **before** the audit that the paper in
`paper/agenticls/` reports. It is kept unmodified, because the paper's argument
is that a defect of this kind is visible only by reading what was actually
produced. Nothing here has been edited to agree with the correction.

Read this before reading any number in this directory.

## What these files claim, and why it does not hold

`poster/CLA_ACM_BCB_2026_full_poster.pdf` and `abstract/results_summary.pdf`
present `AUC = 1.000`. The figures were built from `results/`, where
`robustness_summary.json` records, over 23 samples and 6 features, a
cross-validated AUC of 1.0, repeated cross-validation of 1.0 ± 0.0, holdout of
1.0 ± 0.0, and a permutation null of 0.4928 ± 0.1429 giving p = 0.0099. Read
together those look like a strong result that cleared a null-hypothesis check.

They do not. Two of the six features are computed from the group label, so the
classifier is recovering the label from itself. The permutation test did not
catch this because it permutes *after* the features are built, which is the
wrong scope for a leak introduced while building them. Permuting at the top of
the pipeline instead raises the null to 0.901 ± 0.071, and the observed AUC is
then no longer significant (p = 0.17). That measurement is E4, in
`paper/agenticls/experiments/`.

The CSVs under `results/` are the inputs to those figures and carry the same
defect.

## Also withdrawn

- **Data-source attributions.** The accompanying abstract attributed its
  transcriptomics to GEO GSE81089 and its microbiome data to a published
  Italian cohort. Neither describes these runs: both inputs came from seeded
  generators in this repository, and GSE81089 is a lung-tissue RNA-seq series
  rather than the cohort implied. No human data was used.
- **The inference** that molecular separation concentrates at the extremes of
  the age range, which rested on contrasts computed over differently sized
  simulations.

## Missing files

`abstract/abstract.tex` and `abstract/abstract.pdf` are not in this repository.
They carried co-author contact details and were removed from the git history
before the repository was made public; see `HISTORY-REWRITE.md` at the root.
`generate_abstract.py` and `generate_abstract_pdf.py` still reference them,
because they are the scripts that generate them locally.
