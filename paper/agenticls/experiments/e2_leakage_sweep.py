"""E2: how strong must leakage be before each check notices it?

Synthetic design matching the audited task: n = 23 (11 vs 12), five pure-noise
features plus one feature f = delta * y + N(0, 1). The same f arises whether
delta is a real effect or label leakage; the data cannot tell them apart, which
is the point. For each delta we run R replicates and record:
  - CV AUC (pipeline protocol: GBM, stratified 5-fold, seed 42),
  - whether the 100-permutation test gives p <= 0.05 ("validated"),
  - whether a single-feature screen (max single-feature AUC >= 0.95) fires.
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _env import capture_environment  # noqa: E402

# Resolution is overridable so a higher-resolution run can be produced without
# overwriting the committed artifact the paper's table cites. The suffix must
# cover EVERY overridable parameter: keying it on n_perm alone let a run with
# only E2_REPLICATES changed write to the default path and clobber that file.
N_PERM_ENV = int(os.environ.get("E2_N_PERM", "100"))
REPLICATES_ENV = int(os.environ.get("E2_REPLICATES", "20"))
_parts = ([] if N_PERM_ENV == 100 else [f"b{N_PERM_ENV}"]) + \
         ([] if REPLICATES_ENV == 20 else [f"r{REPLICATES_ENV}"])
_suffix = ("_" + "_".join(_parts)) if _parts else ""
OUT = Path(__file__).parent / "results" / f"e2_leakage_sweep{_suffix}.json"
DELTAS = [0.0, 0.5, 1.0, 1.5, 2.0, 2.75, 4.0]
REPLICATES = REPLICATES_ENV
N_PERM = N_PERM_ENV
N_NOISE = 5
SCREEN_THRESHOLD = 0.95
ALPHA = 0.05


def clf():
    return GradientBoostingClassifier(n_estimators=100, learning_rate=0.1, random_state=42)


def cv_auc(X, y, cv):
    return roc_auc_score(y, cross_val_predict(clf(), X, y, cv=cv, method="predict_proba")[:, 1])


def one_replicate(delta, rep):
    rng = np.random.default_rng(10_000 * rep + int(delta * 100))
    y = np.array([1] * 11 + [0] * 12)
    X = rng.normal(size=(23, N_NOISE + 1))
    X[:, 0] += delta * y
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    obs = cv_auc(X, y, cv)
    perm = np.array([cv_auc(X, yp, cv) for yp in (rng.permutation(y) for _ in range(N_PERM))])
    p = (np.sum(perm >= obs) + 1) / (N_PERM + 1)
    single = max(max(a, 1 - a) for a in (roc_auc_score(y, X[:, j]) for j in range(X.shape[1])))
    return {"delta": delta, "cv_auc": obs, "perm_p": p, "max_single_auc": single}


def joint_counts(rows):
    """Per delta: replicates the permutation test validates, and how many of
    those the single-feature screen leaves unflagged."""
    out = []
    for d in DELTAS:
        sig = [r for r in rows if r["delta"] == d and r["perm_p"] <= ALPHA]
        out.append({"delta": d, "n": sum(r["delta"] == d for r in rows), "perm_sig": len(sig),
                    "perm_sig_screen_silent": sum(r["max_single_auc"] < SCREEN_THRESHOLD for r in sig)})
    return out


def main():
    jobs = [(d, r) for d in DELTAS for r in range(REPLICATES)]
    rows = Parallel(n_jobs=-1)(delayed(one_replicate)(d, r) for d, r in jobs)
    summary = []
    for d in DELTAS:
        sub = [r for r in rows if r["delta"] == d]
        summary.append({
            "delta": d,
            "mean_cv_auc": float(np.mean([r["cv_auc"] for r in sub])),
            "frac_perm_significant": float(np.mean([r["perm_p"] <= ALPHA for r in sub])),
            "frac_screen_fires": float(np.mean([r["max_single_auc"] >= SCREEN_THRESHOLD for r in sub])),
            "mean_max_single_auc": float(np.mean([r["max_single_auc"] for r in sub])),
        })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "environment": capture_environment(),
        "config": {"deltas": DELTAS, "replicates": REPLICATES, "n_perm": N_PERM, "n_noise": N_NOISE,
                   "screen_threshold": SCREEN_THRESHOLD, "alpha": ALPHA, "n": 23},
        "summary": summary, "joint": joint_counts(rows), "replicates": rows}, indent=2))
    for s in summary:
        print(s)


if __name__ == "__main__":
    main()
