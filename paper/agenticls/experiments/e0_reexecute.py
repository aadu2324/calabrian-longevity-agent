"""E0: re-execute the pipeline's own classifier stage and diff it against the
committed artifacts.

Calls src.analysis.ml_classifier.train_longevity_classifier unmodified on the
committed inputs, writing to a temporary directory, then compares every output
with outputs/results/. Run from the pipeline repository root under the pinned
dependencies (see README.md).
"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, ".")
from _env import capture_environment  # noqa: E402
from src.analysis.microbiome_analysis import integrated_longevity_score  # noqa: E402
from src.analysis.ml_classifier import train_longevity_classifier  # noqa: E402

OUT = Path(__file__).parent / "results" / "e0_reexecute.json"
COMMITTED = Path("outputs/results")
CSV_OUTPUTS = ["repeated_cv_auc", "holdout_auc", "permutation_auc", "feature_importances", "shap_values"]


def main():
    micro = pd.read_csv("data/processed/microbiome/microbiome_processed.csv")
    de = pd.read_csv("data/processed/transcriptomics/DE_centenarian_vs_young.csv")
    with tempfile.TemporaryDirectory() as tmp:
        train_longevity_classifier(integrated_longevity_score(micro, de), micro, output_dir=tmp)
        rerun = json.loads((Path(tmp) / "robustness_summary.json").read_text())
        committed = json.loads((COMMITTED / "robustness_summary.json").read_text())
        summary = {k: {"rerun": rerun[k], "committed": v, "match": bool(np.isclose(rerun[k], v, atol=1e-9))}
                   for k, v in committed.items()}
        files = {}
        for name in CSV_OUTPUTS:
            a = pd.read_csv(Path(tmp) / f"{name}.csv").select_dtypes("number").to_numpy()
            b = pd.read_csv(COMMITTED / f"{name}.csv").select_dtypes("number").to_numpy()
            files[name] = {"match": bool(np.allclose(a, b, atol=1e-9)), "max_abs_diff": float(np.abs(a - b).max())}
    result = {"environment": capture_environment(), "robustness_summary": summary, "files": files}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
