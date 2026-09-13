from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch, Rectangle

ROOT = Path(__file__).resolve().parents[2]
ABSTRACT_DIR = ROOT / "outputs" / "abstract"
RESULTS_DIR = ROOT / "outputs" / "results"
POSTER_DIR = ROOT / "outputs" / "poster"


def panel(ax, title: str, accent: str = "#0369a1") -> None:
    ax.set_facecolor("#ffffff")
    ax.add_patch(
        FancyBboxPatch(
            (0, 0),
            1,
            1,
            transform=ax.transAxes,
            boxstyle="round,pad=0.012,rounding_size=0.02",
            linewidth=1.2,
            edgecolor="#d4dce8",
            facecolor="#ffffff",
            zorder=0,
        )
    )
    ax.add_patch(Rectangle((0.0, 0.92), 1, 0.08, transform=ax.transAxes, color=accent, zorder=1))
    ax.text(0.02, 0.96, title, transform=ax.transAxes, va="center", ha="left", fontsize=18, weight="bold", color="white")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)


def put_image(ax, path: Path) -> None:
    if path.exists():
        ax.imshow(plt.imread(path), aspect="auto")
        ax.axis("off")
    else:
        ax.text(0.5, 0.5, f"Missing file: {path.name}", ha="center", va="center", fontsize=14, color="#991b1b")


def main() -> None:
    POSTER_DIR.mkdir(parents=True, exist_ok=True)

    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.titlesize": 16,
            "axes.labelsize": 12,
            "xtick.labelsize": 10,
            "ytick.labelsize": 10,
        }
    )

    fpr = np.loadtxt(RESULTS_DIR / "roc_fpr.txt")
    tpr = np.loadtxt(RESULTS_DIR / "roc_tpr.txt")
    feat = pd.read_csv(RESULTS_DIR / "feature_importances.csv").sort_values("importance", ascending=True)
    shap_df = pd.read_csv(RESULTS_DIR / "shap_values.csv")
    shap_abs = shap_df.abs().mean().sort_values(ascending=True)
    rep_auc = pd.read_csv(RESULTS_DIR / "repeated_cv_auc.csv")["repeated_cv_auc"]
    hold_auc = pd.read_csv(RESULTS_DIR / "holdout_auc.csv")["holdout_auc"]
    perm_auc = pd.read_csv(RESULTS_DIR / "permutation_auc.csv")["permutation_auc"]

    with open(RESULTS_DIR / "robustness_summary.json", "r", encoding="utf-8") as f:
        robust = json.load(f)

    fig = plt.figure(figsize=(40, 28), facecolor="#edf3fb")
    gs = fig.add_gridspec(
        nrows=28,
        ncols=24,
        left=0.02,
        right=0.98,
        top=0.97,
        bottom=0.03,
        wspace=0.7,
        hspace=1.0,
    )

    # Header
    axh = fig.add_subplot(gs[0:3, :])
    axh.axis("off")
    axh.add_patch(
        FancyBboxPatch(
            (0, 0),
            1,
            1,
            transform=axh.transAxes,
            boxstyle="round,pad=0.015,rounding_size=0.03",
            linewidth=0,
            facecolor="#0b3c5d",
        )
    )
    axh.text(
        0.02,
        0.66,
        "CLA: Privacy-Preserving Agentic AI for Calabrian Longevity",
        fontsize=40,
        color="white",
        weight="bold",
        ha="left",
        va="center",
    )
    axh.text(
        0.02,
        0.28,
        "Aadarsh Sivaraman, Pranav Gadde, Pratayanch Sav, Naga Mudda (IMSA) | Krithik Mudda (Neuqua Valley High School)",
        fontsize=20,
        color="#d6e9ff",
        ha="left",
        va="center",
    )

    # Left column
    ax_intro = fig.add_subplot(gs[3:11, 0:8])
    panel(ax_intro, "Motivation and Data", accent="#1d4ed8")
    intro_text = (
        "CLA integrates multi-omics evidence with on-device reasoning for longevity-focused\n"
        "clinical decision support in Mediterranean populations.\n\n"
        "Data sources:\n"
        "- GEO GSE81089 transcriptomics (n=27)\n"
        "- Rampelli et al. microbiome proxy cohort (n=36)\n"
        "- Curated longevity knowledge base for RAG\n\n"
        "Core goals:\n"
        "- Privacy by local inference (no cloud dependency)\n"
        "- Interpretable fusion via Integrated Longevity Score (ILS)\n"
        "- Evidence-grounded Mediterranean diet reasoning"
    )
    ax_intro.text(0.04, 0.84, intro_text, transform=ax_intro.transAxes, ha="left", va="top", fontsize=14, color="#10243a", linespacing=1.4)

    ax_workflow = fig.add_subplot(gs[11:22, 0:8])
    panel(ax_workflow, "Workflow", accent="#2563eb")
    inner_work = ax_workflow.inset_axes([0.03, 0.05, 0.94, 0.84])
    put_image(inner_work, ABSTRACT_DIR / "workflow.png")

    ax_conc = fig.add_subplot(gs[22:28, 0:8])
    panel(ax_conc, "Conclusions and Next Steps", accent="#334155")
    conc = (
        "Findings:\n"
        "- 55 DEGs and significant microbiome diversity shifts\n"
        "- AUC=1.000 under out-of-fold CV on current cohort\n"
        "- SHAP and feature importance prioritize ILS and diet-linked features\n\n"
        "Camera-ready risk controls:\n"
        "- Repeated CV and repeated holdout stress tests\n"
        "- Label-permutation baseline with empirical p-value\n\n"
        "Remaining gap: external-cohort validation before clinical deployment."
    )
    ax_conc.text(0.04, 0.82, conc, transform=ax_conc.transAxes, ha="left", va="top", fontsize=13, color="#0f172a", linespacing=1.4)

    # Middle column
    ax_res = fig.add_subplot(gs[3:13, 8:16])
    panel(ax_res, "Integrated Results", accent="#0f766e")
    inner_res = ax_res.inset_axes([0.03, 0.05, 0.94, 0.84])
    put_image(inner_res, ABSTRACT_DIR / "results_summary.png")

    ax_roc = fig.add_subplot(gs[13:21, 8:12])
    panel(ax_roc, "ROC", accent="#0284c7")
    roc = ax_roc.inset_axes([0.15, 0.16, 0.78, 0.68])
    roc.plot(fpr, tpr, color="#0f766e", linewidth=3)
    roc.plot([0, 1], [0, 1], "--", color="#9ca3af", linewidth=1.5)
    roc.set_xlabel("False Positive Rate")
    roc.set_ylabel("True Positive Rate")
    roc.set_title("AUC = 1.000", fontsize=13)

    ax_feat = fig.add_subplot(gs[13:21, 12:16])
    panel(ax_feat, "Feature Importance", accent="#16a34a")
    fax = ax_feat.inset_axes([0.18, 0.16, 0.76, 0.68])
    feat_labels = feat["feature"].astype(str).tolist()
    feat_vals = feat["importance"].astype(float).to_numpy()
    feat_pos = np.arange(len(feat_labels))
    fax.barh(feat_pos, feat_vals, color="#10b981")
    fax.set_yticks(feat_pos)
    fax.set_yticklabels(feat_labels)
    fax.set_xlabel("Importance")

    ax_shap = fig.add_subplot(gs[21:28, 8:16])
    panel(ax_shap, "Explainability (Mean |SHAP|)", accent="#7c3aed")
    sax = ax_shap.inset_axes([0.18, 0.16, 0.76, 0.70])
    shap_labels = [str(x) for x in shap_abs.index.tolist()]
    shap_vals = np.asarray(shap_abs.values, dtype=float)
    shap_pos = np.arange(len(shap_labels))
    sax.barh(shap_pos, shap_vals, color="#8b5cf6")
    sax.set_yticks(shap_pos)
    sax.set_yticklabels(shap_labels)
    sax.set_xlabel("Mean |SHAP value|")

    # Right column
    ax_robust = fig.add_subplot(gs[3:17, 16:24])
    panel(ax_robust, "Validation Robustness", accent="#c2410c")
    ax_robust.text(
        0.04,
        0.86,
        (
            f"CV AUC: {robust['cv_auc']:.3f}\n"
            f"Repeated CV: {robust['repeated_cv_auc_mean']:.3f} +/- {robust['repeated_cv_auc_std']:.3f}\n"
            f"Holdout: {robust['holdout_auc_mean']:.3f} +/- {robust['holdout_auc_std']:.3f}\n"
            f"Permutation mean: {robust['perm_auc_mean']:.3f} +/- {robust['perm_auc_std']:.3f}\n"
            f"Permutation p-value: {robust['perm_p_value']:.4f}"
        ),
        transform=ax_robust.transAxes,
        ha="left",
        va="top",
        fontsize=13,
        color="#111827",
        linespacing=1.5,
    )
    rax = ax_robust.inset_axes([0.08, 0.09, 0.84, 0.45])
    rax.hist(perm_auc, bins=16, alpha=0.8, color="#f97316", label="Permutation AUC")
    rax.axvline(float(np.mean(rep_auc)), color="#1d4ed8", linewidth=2.5, label="Repeated CV mean")
    rax.axvline(float(np.mean(hold_auc)), color="#0f766e", linewidth=2.5, label="Holdout mean")
    rax.set_xlabel("AUC")
    rax.set_ylabel("Count")
    rax.legend(loc="upper left", fontsize=9, frameon=False)

    ax_limit = fig.add_subplot(gs[17:28, 16:24])
    panel(ax_limit, "Interpretation and Limitations", accent="#475569")
    limit_text = (
        "Why AUC=1.000 can still be credible here:\n"
        "- Label-shuffle baseline collapses near chance\n"
        "- Stable across repeated split strategies\n"
        "- Biological feature ranking aligns with prior literature\n\n"
        "Why caution remains necessary:\n"
        "- Modest sample size and proxy-derived diet score\n"
        "- Potential domain shift to external cohorts\n"
        "- Requires nested model selection and calibration studies\n\n"
        "CLA is positioned as translational, hypothesis-generating infrastructure."
    )
    ax_limit.text(0.04, 0.84, limit_text, transform=ax_limit.transAxes, ha="left", va="top", fontsize=13, color="#0f172a", linespacing=1.45)

    pdf_path = POSTER_DIR / "CLA_ACM_BCB_2026_full_poster.pdf"
    png_path = POSTER_DIR / "CLA_ACM_BCB_2026_full_poster.png"
    fig.savefig(pdf_path, bbox_inches="tight")
    fig.savefig(png_path, dpi=260, bbox_inches="tight")
    plt.close(fig)
    print(f"[Poster] Generated: {pdf_path}")
    print(f"[Poster] Generated: {png_path}")


if __name__ == "__main__":
    main()
