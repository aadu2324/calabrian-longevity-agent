"""E1: re-run the pipeline's exact classifier protocol on feature subsets.

Replicates src/analysis/ml_classifier.train_longevity_classifier (same model,
seeds, CV, repeated CV, holdout and permutation settings) without writing to
outputs/. The 'full' subset must reproduce outputs/results/robustness_summary.json
before any other subset is trusted.

Run from the pipeline repository root:  python ../paper/agenticls/experiments/e1_ablation.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, StratifiedShuffleSplit, cross_val_predict
from sklearn.preprocessing import LabelEncoder

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, ".")
from _env import capture_environment  # noqa: E402
from src.analysis.microbiome_analysis import integrated_longevity_score  # noqa: E402

OUT = Path(__file__).parent / "results" / "e1_ablation.json"
SUBSETS = {
    "full (as published)": ["ILS", "ils_diversity", "ils_taxa", "ils_mds", "shannon_computed", "richness"],
    "drop label lookup (MDS, ILS)": ["ils_diversity", "ils_taxa", "shannon_computed", "richness"],
    "diversity only": ["ils_diversity", "shannon_computed", "richness"],
}


def make_clf():
    return GradientBoostingClassifier(n_estimators=100, learning_rate=0.1, random_state=42)


def evaluate(X, y):
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    auc = roc_auc_score(y, cross_val_predict(make_clf(), X, y, cv=cv, method="predict_proba")[:, 1])
    rep = [
        roc_auc_score(y, cross_val_predict(
            make_clf(), X, y, cv=StratifiedKFold(5, shuffle=True, random_state=100 + s),
            method="predict_proba")[:, 1])
        for s in range(20)
    ]
    hold = []
    for tr, te in StratifiedShuffleSplit(n_splits=50, test_size=0.3, random_state=2026).split(X, y):
        m = make_clf().fit(X[tr], y[tr])
        hold.append(roc_auc_score(y[te], m.predict_proba(X[te])[:, 1]))
    rng = np.random.default_rng(123)
    perm = []
    for _ in range(100):
        yp = rng.permutation(y)
        perm.append(roc_auc_score(yp, cross_val_predict(make_clf(), X, yp, cv=cv, method="predict_proba")[:, 1]))
    perm = np.asarray(perm)
    return {
        "cv_auc": float(auc),
        "repeated_cv_auc_mean": float(np.mean(rep)), "repeated_cv_auc_std": float(np.std(rep, ddof=1)),
        "holdout_auc_mean": float(np.mean(hold)), "holdout_auc_std": float(np.std(hold, ddof=1)),
        "perm_auc_mean": float(perm.mean()), "perm_auc_std": float(perm.std(ddof=1)),
        "perm_p_value": float((np.sum(perm >= auc) + 1) / (len(perm) + 1)),
    }


def main():
    micro = pd.read_csv("data/processed/microbiome/microbiome_processed.csv")
    de = pd.read_csv("data/processed/transcriptomics/DE_centenarian_vs_young.csv")
    ils = integrated_longevity_score(micro, de)
    df = ils.merge(micro[["sample_id", "shannon_computed", "richness"]], on="sample_id")
    df = df[df["group"].isin(["centenarian", "young"])]
    y = LabelEncoder().fit_transform(df["group"])

    results = {name: evaluate(df[cols].fillna(0).values, y) | {"features": cols}
               for name, cols in SUBSETS.items()}

    published = json.loads(Path("outputs/results/robustness_summary.json").read_text())
    full = results["full (as published)"]
    exact_keys = ("cv_auc", "repeated_cv_auc_mean", "holdout_auc_mean", "perm_p_value")
    for key in exact_keys:
        if not np.isclose(full[key], published[key], atol=1e-9):
            raise SystemExit(f"Replication failed on {key}: {full[key]} vs {published[key]}")
    # Record the committed permutation null alongside the re-executed one. On
    # the environment now captured in this file they agree exactly; an earlier
    # run on an unrecorded host did not, so the comparison stays in the output.
    results["replication_check"] = {
        "exact_match": list(exact_keys),
        "perm_auc_mean": {"rerun": full["perm_auc_mean"], "committed": published["perm_auc_mean"]},
        "perm_auc_std": {"rerun": full["perm_auc_std"], "committed": published["perm_auc_std"]},
    }

    results["environment"] = capture_environment()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
