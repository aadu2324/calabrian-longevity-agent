"""ML classifier for centenarian-vs-young prediction using ILS features."""

from __future__ import annotations

import os
import json

import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold, StratifiedShuffleSplit, cross_val_predict
from sklearn.preprocessing import LabelEncoder


def train_longevity_classifier(
    ils_df: pd.DataFrame,
    microbiome_df: pd.DataFrame,
    output_dir: str = "outputs/results",
):
    """Train and evaluate the binary longevity classifier with SHAP output."""
    try:
        os.makedirs(output_dir, exist_ok=True)

        merged = ils_df.merge(
            microbiome_df[
                ["sample_id", "shannon_computed", "richness"]
                + [
                    c
                    for c in microbiome_df.columns
                    if "_" in c
                    and c
                    not in [
                        "sample_id",
                        "age_group",
                        "group",
                        "mds_proxy",
                        "ils_diversity",
                        "ils_taxa",
                        "ils_mds",
                        "shannon_computed",  # already in explicit list above
                    ]
                ]
            ],
            on="sample_id",
            how="inner",
        )
        # Drop any duplicate columns introduced by the merge
        merged = merged.loc[:, ~merged.columns.duplicated()]
        merged = merged[merged["group"].isin(["centenarian", "young"])]
        if merged.empty:
            raise ValueError("No centenarian/young samples available for classification.")

        le = LabelEncoder()
        y = le.fit_transform(merged["group"])
        feature_cols = ["ILS", "ils_diversity", "ils_taxa", "ils_mds", "shannon_computed", "richness"]
        X = merged[feature_cols].fillna(0).values

        clf = GradientBoostingClassifier(
            n_estimators=100,
            learning_rate=0.1,
            random_state=42,
        )
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        y_prob = cross_val_predict(clf, X, y, cv=cv, method="predict_proba")[:, 1]
        auc = roc_auc_score(y, y_prob)
        fpr, tpr, _ = roc_curve(y, y_prob)

        print(f"[ML] Cross-validated AUC (centenarian vs young): {auc:.3f}")

        # --- Additional robustness checks to detect overfitting/leakage patterns ---
        # Repeated CV AUC distribution
        repeated_auc = []
        for seed in range(20):
            cv_rep = StratifiedKFold(n_splits=5, shuffle=True, random_state=100 + seed)
            y_rep = cross_val_predict(clf, X, y, cv=cv_rep, method="predict_proba")[:, 1]
            repeated_auc.append(float(roc_auc_score(y, y_rep)))

        # Repeated holdout AUC distribution
        holdout_auc = []
        sss = StratifiedShuffleSplit(n_splits=50, test_size=0.3, random_state=2026)
        for train_idx, test_idx in sss.split(X, y):
            clf_hold = GradientBoostingClassifier(
                n_estimators=100,
                learning_rate=0.1,
                random_state=42,
            )
            clf_hold.fit(X[train_idx], y[train_idx])
            y_test_prob = clf_hold.predict_proba(X[test_idx])[:, 1]
            holdout_auc.append(float(roc_auc_score(y[test_idx], y_test_prob)))

        # Label permutation baseline (null model under no signal)
        rng = np.random.default_rng(123)
        perm_auc = []
        for _ in range(100):
            y_perm = rng.permutation(y)
            y_perm_prob = cross_val_predict(clf, X, y_perm, cv=cv, method="predict_proba")[:, 1]
            perm_auc.append(float(roc_auc_score(y_perm, y_perm_prob)))

        perm_auc_arr = np.asarray(perm_auc, dtype=float)
        p_perm = float((np.sum(perm_auc_arr >= auc) + 1) / (len(perm_auc_arr) + 1))

        robustness_summary = {
            "n_samples": int(len(y)),
            "n_features": int(X.shape[1]),
            "cv_auc": float(auc),
            "repeated_cv_auc_mean": float(np.mean(repeated_auc)),
            "repeated_cv_auc_std": float(np.std(repeated_auc, ddof=1)),
            "repeated_cv_auc_min": float(np.min(repeated_auc)),
            "repeated_cv_auc_max": float(np.max(repeated_auc)),
            "holdout_auc_mean": float(np.mean(holdout_auc)),
            "holdout_auc_std": float(np.std(holdout_auc, ddof=1)),
            "holdout_auc_min": float(np.min(holdout_auc)),
            "holdout_auc_max": float(np.max(holdout_auc)),
            "perm_auc_mean": float(np.mean(perm_auc_arr)),
            "perm_auc_std": float(np.std(perm_auc_arr, ddof=1)),
            "perm_p_value": p_perm,
        }

        # ── SHAP explanations (non-critical — don't let SHAP failures break the run) ──
        try:
            clf.fit(X, y)
            explainer = shap.TreeExplainer(clf)
            sv = explainer.shap_values(X)

            # shap_values can be list-of-arrays (binary) or 2-D ndarray; normalise to 2-D
            if isinstance(sv, list):
                sv = sv[1]  # class-1 (centenarian) explanations
            if isinstance(sv, np.ndarray) and sv.ndim == 3:
                sv = sv[0]
            if isinstance(sv, np.ndarray):
                sv = sv[:, : len(feature_cols)]  # guard against extra SHAP bias column
                pd.DataFrame(sv, columns=feature_cols).to_csv(
                    f"{output_dir}/shap_values.csv", index=False
                )
            shap_values = sv
        except Exception as shap_exc:
            print(f"[ML] SHAP warning (non-fatal): {shap_exc}")
            shap_values = None

        np.savetxt(f"{output_dir}/roc_fpr.txt", fpr)
        np.savetxt(f"{output_dir}/roc_tpr.txt", tpr)
        pd.DataFrame(
            {"feature": feature_cols, "importance": clf.feature_importances_}
        ).to_csv(f"{output_dir}/feature_importances.csv", index=False)
        pd.DataFrame({"repeated_cv_auc": repeated_auc}).to_csv(
            f"{output_dir}/repeated_cv_auc.csv", index=False
        )
        pd.DataFrame({"holdout_auc": holdout_auc}).to_csv(
            f"{output_dir}/holdout_auc.csv", index=False
        )
        pd.DataFrame({"permutation_auc": perm_auc}).to_csv(
            f"{output_dir}/permutation_auc.csv", index=False
        )
        with open(f"{output_dir}/robustness_summary.json", "w", encoding="utf-8") as f:
            json.dump(robustness_summary, f, indent=2)

        return auc, fpr, tpr, shap_values, feature_cols
    except Exception as exc:
        raise RuntimeError(f"Classifier training failed: {exc}") from exc
