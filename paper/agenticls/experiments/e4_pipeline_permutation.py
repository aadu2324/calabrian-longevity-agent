"""E4: permute the label at the TOP of the pipeline, not at the model.

The pipeline's own permutation test freezes the features and permutes the label
passed to the classifier. That scope cannot see a leak introduced while the
features are being built: `integrated_longevity_score` derives `mds_proxy` from
`df["group"]`, so a label permutation applied after feature construction leaves
the leaked feature keyed to the ORIGINAL label.

E4 moves the permutation upstream of feature construction. For each replicate
the group column is permuted among the 23 task samples, the features are
re-derived by calling the pipeline's own unmodified
`integrated_longevity_score`, and the same CV protocol is run. If a feature is
built from the label, it follows the permutation, the permuted replicates score
as well as the observed data, and the test FAILS to reject -- which is the
signature of leakage rather than of signal.

Run on three feature subsets to separate the two leak routes:

  full                  both routes present
  drop label lookup     route 1 (the MDS lookup in analysis code) removed;
                        route 2 (group-conditioned taxon draws in the data
                        generator) remains, baked into the committed taxa
                        columns and therefore NOT re-derived by a permutation
  diversity only        no label-derived feature

Run from the pipeline repository root:
  python ../paper/agenticls/experiments/e4_pipeline_permutation.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.preprocessing import LabelEncoder

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, ".")
from _env import capture_environment  # noqa: E402
from src.analysis.microbiome_analysis import integrated_longevity_score  # noqa: E402

OUT = Path(__file__).parent / "results" / "e4_pipeline_permutation.json"

# Identical to E1, which reproduces the pipeline's protocol exactly.
SUBSETS = {
    "full (as published)": ["ILS", "ils_diversity", "ils_taxa", "ils_mds", "shannon_computed", "richness"],
    "drop label lookup (MDS, ILS)": ["ils_diversity", "ils_taxa", "shannon_computed", "richness"],
    "diversity only": ["ils_diversity", "shannon_computed", "richness"],
}
TASK_GROUPS = ["centenarian", "young"]
N_PERM = 100
PERM_SEED = 123


def make_clf():
    return GradientBoostingClassifier(n_estimators=100, learning_rate=0.1, random_state=42)


def cv_auc(X, y):
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    proba = cross_val_predict(make_clf(), X, y, cv=cv, method="predict_proba")[:, 1]
    return float(roc_auc_score(y, proba))


def build_features(micro, de):
    """Exactly the pipeline's own feature construction, via its own function."""
    ils = integrated_longevity_score(micro, de)
    df = ils.merge(micro[["sample_id", "shannon_computed", "richness"]], on="sample_id")
    return df[df["group"].isin(TASK_GROUPS)]


def permute_task_labels(micro, rng):
    """Permute group among the task samples only; leave the elderly rows alone.

    This keeps the task's sample set and its 11/12 class balance identical to
    the observed data, so the only thing that changes is which sample carries
    which label -- the same thing the model-stage permutation changes, applied
    one stage earlier.
    """
    out = micro.copy()
    task_rows = out.index[out["group"].isin(TASK_GROUPS)]
    out.loc[task_rows, "group"] = rng.permutation(out.loc[task_rows, "group"].values)
    return out


def main():
    micro = pd.read_csv("data/processed/microbiome/microbiome_processed.csv")
    de = pd.read_csv("data/processed/transcriptomics/DE_centenarian_vs_young.csv")

    observed = build_features(micro, de)
    y_obs = LabelEncoder().fit_transform(observed["group"])

    # Re-derive the features once per permutation, not once per subset, so that
    # every subset sees the same permuted draws.
    rng = np.random.default_rng(PERM_SEED)
    permuted_frames = []
    for _ in range(N_PERM):
        pm = permute_task_labels(micro, rng)
        feats = build_features(pm, de)
        permuted_frames.append((feats, LabelEncoder().fit_transform(feats["group"])))

    results = {}
    for name, cols in SUBSETS.items():
        X_obs = observed[cols].fillna(0).values
        obs_auc = cv_auc(X_obs, y_obs)

        # Pipeline-scoped: features re-derived from the permuted label.
        perm = np.asarray([cv_auc(f[cols].fillna(0).values, yp) for f, yp in permuted_frames])
        p_pipe = float((np.sum(perm >= obs_auc) + 1) / (len(perm) + 1))

        # Model-scoped: the pipeline's own test. Same features, label permuted
        # after construction. Recorded here so the two scopes are comparable in
        # one file rather than across two experiments.
        mrng = np.random.default_rng(PERM_SEED)
        mperm = np.asarray([cv_auc(X_obs, mrng.permutation(y_obs)) for _ in range(N_PERM)])
        p_model = float((np.sum(mperm >= obs_auc) + 1) / (len(mperm) + 1))

        # The diagnostic signature is not the p-value alone: it is whether the
        # null RISES when the permutation is moved upstream. A null elevated far
        # above chance means the features were rebuilt from the permuted label.
        null_lift = float(perm.mean() - mperm.mean())
        if perm.mean() >= 0.6:
            verdict = ("label-derived features: the pipeline-scoped null rises to "
                       f"{perm.mean():.3f} and the test no longer rejects (p={p_pipe:.4f})")
        elif obs_auc >= 0.9:
            verdict = ("observed performance survives upstream permutation: not "
                       "produced by label flow in the analysis code")
        else:
            verdict = "no signal to explain at either scope"

        results[name] = {
            "features": cols,
            "observed_cv_auc": obs_auc,
            "pipeline_scoped": {
                "perm_auc_mean": float(perm.mean()),
                "perm_auc_std": float(perm.std(ddof=1)),
                "perm_auc_min": float(perm.min()),
                "perm_auc_max": float(perm.max()),
                "perm_frac_ge_observed": float(np.mean(perm >= obs_auc)),
                "perm_p_value": p_pipe,
            },
            "model_scoped": {
                "perm_auc_mean": float(mperm.mean()),
                "perm_auc_std": float(mperm.std(ddof=1)),
                "perm_p_value": p_model,
            },
            "null_lift_pipeline_minus_model": null_lift,
            "verdict": verdict,
        }

    results["environment"] = capture_environment()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2))

    for name, r in results.items():
        if name == "environment":
            continue
        pipe, mod = r["pipeline_scoped"], r["model_scoped"]
        print(f"{name:32s} obs={r['observed_cv_auc']:.4f}")
        print(f"    model-scoped    null={mod['perm_auc_mean']:.4f}+/-{mod['perm_auc_std']:.4f}"
              f"  p={mod['perm_p_value']:.4f}")
        print(f"    pipeline-scoped null={pipe['perm_auc_mean']:.4f}+/-{pipe['perm_auc_std']:.4f}"
              f"  p={pipe['perm_p_value']:.4f}   lift={r['null_lift_pipeline_minus_model']:+.4f}")
        print(f"    -> {r['verdict']}")


if __name__ == "__main__":
    main()
