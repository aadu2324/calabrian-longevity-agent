# Supplementary experiments

All data are synthetic. Each script writes JSON to `results/`; the paper reads
every number in its "Testing the Checks" section from those files.

| Script | Paper | Output |
|---|---|---|
| `e0_reexecute.py` | E0 (calls the pipeline's own classifier, diffs every output) | `results/e0_reexecute.json` |
| `e1_ablation.py` | E1 (feature ablation, re-implementing the same protocol) | `results/e1_ablation.json` |
| `e2_leakage_sweep.py` | E2 (leakage-strength sweep) | `results/e2_leakage_sweep.json` |
| `e3_label_flow.py` | E3 (static label-flow check) | `results/e3_label_flow.json` |
| `make_e2_figure.py` | Figure 3 | `../figures/e2_sweep.pdf` |

E0, E1 and E3 run from the root of the audited pipeline repository, because they
import its code and read its artifact files. E2 is self-contained.

```bash
# E0 and E1 with the pipeline's pinned dependencies
PINNED="--with numpy==1.26.4 --with pandas==2.2.2 --with scipy==1.13.0 --with scikit-learn==1.4.2 --with statsmodels==0.14.2"
uv run --no-project -p 3.11 $PINNED --with shap==0.45.1 python e0_reexecute.py
uv run --no-project -p 3.11 $PINNED python e1_ablation.py
# E2 as run for the paper (Python 3.12)
uv run --no-project -p 3.12 --with numpy==2.5.3 --with scipy==1.18.1 \
  --with scikit-learn==1.9.1 --with joblib==1.6.0 python e2_leakage_sweep.py
python e3_label_flow.py
```

`e2_leakage_sweep.json` also holds a `joint` block (permutation-significant
replicates in which the screen stayed silent). That block is computed by `joint_counts()` from the
per-replicate rows, with no additional model fitting.
