"""E5: where the scaler is fitted, and whether it changes a conclusion.

`integrated_longevity_score` fits a MinMaxScaler on every row of the frame it
is handed. The pipeline hands it all 36 samples and only then drops the 13
`elderly` rows, which no fold of the 23-sample task ever contains. Two things
are wrong with that, and they are separable:

  SCOPE  the scaler sees samples from outside the task at all
  FOLD   the scaler is fitted once on the whole task rather than per train fold

This experiment measures each independently, under three protocols:

  A  as published      scaler fitted on all 36 rows, then the task rows selected
  B  task rows only    scaler fitted on the 23 task rows, still outside the fold
  C  inside the fold   scaler fitted on each training fold only, via a sklearn
                       Pipeline, which is the textbook-correct placement

A->B isolates SCOPE; B->C isolates FOLD.

Run on every feature subset. The full set is expected to read 1.000 under all
three, because the label lookup separates the classes outright and no scaling
choice can undo that. The measurement that matters is therefore the one on the
subsets where leakage does NOT saturate the metric: that is where preprocessing
leakage could inflate a number someone would actually believe, and so where it
could change a conclusion.

Reports the per-sample feature displacement between protocols as well, since a
displacement of zero would mean the scaler's frame is irrelevant for that
feature and the whole question is moot for it.

Run from the pipeline repository root:
  python ../paper/agenticls/experiments/e5_scaler_scope.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, MinMaxScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, ".")
from _env import capture_environment  # noqa: E402
from src.analysis.microbiome_analysis import integrated_longevity_score  # noqa: E402

OUT = Path(__file__).parent / "results" / "e5_scaler_scope.json"

SUBSETS = {
    "full (as published)": ["ILS", "ils_diversity", "ils_taxa", "ils_mds", "shannon_computed", "richness"],
    "drop label lookup (MDS, ILS)": ["ils_diversity", "ils_taxa", "shannon_computed", "richness"],
    "diversity only": ["ils_diversity", "shannon_computed", "richness"],
}
TASK_GROUPS = ["centenarian", "young"]
# The scaled ILS terms; shannon_computed and richness are raw columns that the
# scaler never touches, so a displacement is only defined for these.
SCALED_COLS = ["ILS", "ils_diversity", "ils_taxa", "ils_mds"]


def make_clf():
    return GradientBoostingClassifier(n_estimators=100, learning_rate=0.1, random_state=42)


# A gradient-boosted tree splits on per-feature thresholds, so it is invariant
# to any monotone rescaling of a single feature: min--max scaling cannot move
# its CV AUC at all, whatever frame the scaler is fitted on. That is a property
# of the model, not evidence that the scaler is correctly placed. These two are
# scale-sensitive and are run to show that the same misplacement does move the
# number for a model that reads distances or coefficients.
SCALE_SENSITIVE = {
    "logistic regression": lambda: LogisticRegression(max_iter=5000),
    "k-NN (k=5)": lambda: KNeighborsClassifier(n_neighbors=5),
}


def cv():
    return StratifiedKFold(n_splits=5, shuffle=True, random_state=42)


def cv_auc(estimator, X, y):
    proba = cross_val_predict(estimator, X, y, cv=cv(), method="predict_proba")[:, 1]
    return float(roc_auc_score(y, proba))


def build(micro, de, task_only):
    """Call the pipeline's own feature builder on 36 rows or on 23.

    task_only=False reproduces the published path exactly: score all 36 samples,
    then select the task rows. task_only=True restricts the frame first, so the
    scaler never sees a sample the task does not contain.
    """
    frame = micro[micro["group"].isin(TASK_GROUPS)] if task_only else micro
    ils = integrated_longevity_score(frame, de)
    merged = ils.merge(micro[["sample_id", "shannon_computed", "richness"]], on="sample_id")
    # Row ORDER must not change. StratifiedKFold(shuffle=True, random_state=42)
    # assigns folds by position, so sorting here would silently alter the folds
    # and make E5's AUCs incomparable with E1's and E4's. Both paths filter the
    # same source frame, so they already align; that is asserted, not imposed.
    return merged[merged["group"].isin(TASK_GROUPS)].reset_index(drop=True)


def displacement(a, b):
    """Max and mean |difference| per scaled feature, on matched sample_ids."""
    assert list(a["sample_id"]) == list(b["sample_id"]), "sample alignment broke"
    return {c: {"max_abs": float(np.max(np.abs(a[c].values - b[c].values))),
                "mean_abs": float(np.mean(np.abs(a[c].values - b[c].values))),
                "range_36row": [float(a[c].min()), float(a[c].max())],
                "range_23row": [float(b[c].min()), float(b[c].max())]}
            for c in SCALED_COLS if c in a.columns and c in b.columns}


def main():
    micro = pd.read_csv("data/processed/microbiome/microbiome_processed.csv")
    de = pd.read_csv("data/processed/transcriptomics/DE_centenarian_vs_young.csv")

    # Precondition: mds_proxy must be absent, or integrated_longevity_score
    # would reuse a stored column instead of rebuilding it from the label, and
    # the scaler's frame would not matter the way this experiment assumes.
    assert "mds_proxy" not in micro.columns, "mds_proxy is stored; E5's premise does not hold"

    f36 = build(micro, de, task_only=False)   # protocols A and C
    f23 = build(micro, de, task_only=True)    # protocol B
    y = LabelEncoder().fit_transform(f36["group"])
    assert (y == LabelEncoder().fit_transform(f23["group"])).all(), "label order differs"

    results = {}
    for name, cols in SUBSETS.items():
        X36 = f36[cols].fillna(0).values
        X23 = f23[cols].fillna(0).values
        # C re-scales inside each training fold. The input is the published
        # feature matrix, so this isolates fold placement from frame choice.
        in_fold = Pipeline([("scale", MinMaxScaler()), ("clf", make_clf())])
        a = cv_auc(make_clf(), X36, y)
        b = cv_auc(make_clf(), X23, y)
        c = cv_auc(in_fold, X36, y)
        entry = {
            "A_as_published_36row_scaling": a,
            "B_task_rows_only_23row_scaling": b,
            "C_scaler_inside_the_fold": c,
            "scope_effect_B_minus_A": b - a,
            "fold_effect_C_minus_A": c - a,
            "conclusion_changed": bool(max(abs(b - a), abs(c - a)) >= 0.05),
        }
        for mname, factory in SCALE_SENSITIVE.items():
            sa = cv_auc(factory(), X36, y)
            sb = cv_auc(factory(), X23, y)
            sc = cv_auc(Pipeline([("scale", MinMaxScaler()), ("clf", factory())]), X36, y)
            entry[f"scale_sensitive::{mname}"] = {
                "A_as_published_36row_scaling": sa,
                "B_task_rows_only_23row_scaling": sb,
                "C_scaler_inside_the_fold": sc,
                "scope_effect_B_minus_A": sb - sa,
                "fold_effect_C_minus_A": sc - sa,
            }
        results[name] = entry

    payload = {
        "experiment": "E5: scaler scope and fold placement",
        "n_task_samples": int(len(f36)),
        "class_balance": {k: int(v) for k, v in f36["group"].value_counts().items()},
        "n_rows_seen_by_published_scaler": int(len(micro)),
        "n_rows_outside_the_task": int(len(micro) - len(f36)),
        "feature_displacement_36row_vs_23row": displacement(f36, f23),
        "protocols": results,
        "environment": capture_environment(),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"task n={payload['n_task_samples']}, scaler saw {payload['n_rows_seen_by_published_scaler']} rows "
          f"({payload['n_rows_outside_the_task']} outside the task)")
    print(f"\n{'subset':<30} {'A pub':>8} {'B 23row':>9} {'C infold':>9} {'changed?':>9}")
    for name, r in results.items():
        print(f"{name:<30} {r['A_as_published_36row_scaling']:>8.4f} "
              f"{r['B_task_rows_only_23row_scaling']:>9.4f} {r['C_scaler_inside_the_fold']:>9.4f} "
              f"{str(r['conclusion_changed']):>9}")
    print(f"\n{'subset':<30} {'model':<22} {'A pub':>8} {'B 23row':>9} {'C infold':>9}")
    for name, r in results.items():
        for key, s in r.items():
            if key.startswith("scale_sensitive::"):
                print(f"{name:<30} {key.split('::')[1]:<22} "
                      f"{s['A_as_published_36row_scaling']:>8.4f} "
                      f"{s['B_task_rows_only_23row_scaling']:>9.4f} "
                      f"{s['C_scaler_inside_the_fold']:>9.4f}")
    print("\nper-sample displacement, 36-row vs 23-row scaling:")
    for c, d in payload["feature_displacement_36row_vs_23row"].items():
        print(f"  {c:<16} max|d| {d['max_abs']:.6f}  mean|d| {d['mean_abs']:.6f}")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
