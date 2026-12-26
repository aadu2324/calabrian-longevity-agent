# Calabrian Longevity Agent (CLA)

This repository holds two things: a local multi-omics discovery pipeline, and a
paper that audits that pipeline and corrects its own earlier published claims.

**Read the correction before the pipeline.** The pipeline reports a
cross-validated AUC of 1.000 that survived a permutation test. That number is
not evidence of a biological effect. Two of its six features are computed from
the group label, so the classifier is recovering the label from itself. The
permutation test did not catch it because the permutation is applied after the
features are built, which is the wrong scope for a leak introduced while
building them. Permuting at the top of the pipeline instead raises the null
from chance to 0.901 ± 0.071, at which point the observed AUC is no longer
significant (p = 0.17, 100 permutations).

## What is and is not claimed

- **No human data was used anywhere.** Every reported number was computed on
  synthetic or proxy data from seeded generators inside this repository.
- **The earlier data-source attributions are withdrawn.** A previous two-page
  version attributed its transcriptomics to GEO accession GSE81089 and its
  microbiome data to a published Italian cohort. Neither describes the runs
  that produced its numbers, and GSE81089 is in any case a lung-tissue RNA-seq
  series rather than the cohort implied. The inference that molecular
  separation concentrates at the extremes of the age range is withdrawn with
  them.
- **Conference status.** That two-page version was accepted as a poster
  abstract at ACM BCB 2026. It was not presented and does not appear in the
  proceedings. No formal withdrawal was filed, because the abstract was
  never published -- only accepted. What is withdrawn here is its data
  attributions and the inference resting on them, not the abstract's
  acceptance.
- **No LLM agent ran at any stage.** The pipeline is scripted end to end. The
  paper is a self-audit of scripted code, not an agentic-discovery result.

## Layout

| Path | What it is |
| --- | --- |
| `calabrian-longevity-agent/` | The audited pipeline, unmodified. Its own README documents the system as built, with corrections noted at the top. |
| `paper/agenticls/` | The current paper, its experiments (E0–E6) and the verifier. |
| `paper/` | The earlier 14-page preprint. |
| `HISTORY-REWRITE.md` | Record of the git-history rewrite that removed co-author contact details before release, and the mapping for commit identifiers cited in experiment provenance. |

## Reproducing the audit

The experiments are in `paper/agenticls/experiments/`. Each writes a JSON file
to `results/` recording its environment, including the commit it ran at.

```
python paper/agenticls/experiments/e4_pipeline_permutation.py
```

- **E1** ablates the feature set; **E4** compares permuting at the model against
  permuting at the top of the pipeline, which is the result above.
- **E5** measures the misplaced min–max scaler rather than assuming its effect:
  it moves no reported number, because a gradient-boosted tree is invariant to
  monotone rescaling of a single feature. Scale-sensitive models do move.
- **E6** scores the paper's own static leak checker (E3) on pattern classes
  drawn from the published taxonomy rather than from this repository. It
  detects 5 of 9 planted leaks and flags 1 of 5 legitimate label uses. The
  cases are synthetic and their author knew the checker, so this bounds
  behaviour on named pattern classes and is not an independent evaluation.

`paper/agenticls/verify_paper.py` checks that every number in the paper traces
to a result file on disk. It currently runs 127 checks. Run it after any edit:

```
python paper/agenticls/verify_paper.py
```

## Status

The paper is a preprint. Nothing here is peer-reviewed except the two-page
poster abstract noted above, which was accepted and never published; its
data attributions are withdrawn, its acceptance was not.

## Licence

Dual-licensed, because this repository holds two different kinds of work.

- **Code: MIT** ([`LICENSE`](LICENSE)). Every source file in the tree: the
  pipeline under `calabrian-longevity-agent/`, and the experiments, figure
  scripts and verifier under `paper/agenticls/`.
- **The paper, its figures and the result records: CC BY 4.0**
  ([`LICENSE-CC-BY-4.0.txt`](LICENSE-CC-BY-4.0.txt)). The LaTeX sources,
  bibliography, compiled PDFs, figures and tables under `paper/`; the JSON and
  CSV result files the paper cites; and the Markdown documentation here.

Attribution for the CC BY 4.0 material: Sivaraman, Gadde, Sav, Mudda and Mudda,
*CLA: A Local Multi-Omics Discovery Pipeline, and the Target Leakage Behind
Its Permutation-Validated AUC of 1.000*, 2026.

The paper argues that a defect of this kind is only visible to someone who
reads the code, so the code is licensed to be read, run and reused without
asking.
