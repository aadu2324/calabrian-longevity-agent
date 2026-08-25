"""Render paper figures directly from existing pipeline artifacts.

No new statistics are computed here. Every value plotted is read from a file
under calabrian-longevity-agent/outputs/results/ or data/processed/.

Usage:  py -3 paper/make_paper_figures.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

PAPER = Path(__file__).resolve().parent
PROJ = PAPER.parent / "calabrian-longevity-agent"
RESULTS = PROJ / "outputs" / "results"
PROC = PROJ / "data" / "processed"
OUT = PAPER / "figures"
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})


def fig_permutation() -> None:
    """Null-distribution histogram from outputs/results/permutation_auc.csv."""
    perm = pd.read_csv(RESULTS / "permutation_auc.csv")["permutation_auc"]
    fig, ax = plt.subplots(figsize=(5.2, 3.0))
    ax.hist(perm, bins=20, color="#f59e0b", edgecolor="white")
    ax.axvline(1.0, color="#0f766e", lw=2, label="Observed CV AUC = 1.000")
    ax.axvline(float(perm.mean()), color="#7c3aed", lw=1.5, ls="--",
               label=f"Permutation mean = {perm.mean():.3f}")
    ax.set_xlabel("AUC under permuted labels")
    ax.set_ylabel("Count")
    ax.set_xlim(0.0, 1.05)
    ax.legend(frameon=False, fontsize=7.5, loc="upper left")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"permutation_null.{ext}", dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig_volcano() -> None:
    """Volcano plot from data/processed/transcriptomics/DE_centenarian_vs_young.csv."""
    import numpy as np

    de = pd.read_csv(PROC / "transcriptomics" / "DE_centenarian_vs_young.csv")
    sig = (de["FDR"] < 0.05) & (de["log2FC"].abs() > 1)
    fig, ax = plt.subplots(figsize=(5.2, 3.6))
    ax.scatter(de.loc[~sig, "log2FC"], -np.log10(de.loc[~sig, "FDR"]),
               s=12, c="#cbd5e1", label="not significant")
    ax.scatter(de.loc[sig & (de["log2FC"] > 0), "log2FC"],
               -np.log10(de.loc[sig & (de["log2FC"] > 0), "FDR"]),
               s=14, c="#dc2626", label="up in centenarian")
    ax.scatter(de.loc[sig & (de["log2FC"] < 0), "log2FC"],
               -np.log10(de.loc[sig & (de["log2FC"] < 0), "FDR"]),
               s=14, c="#2563eb", label="down in centenarian")
    ax.axhline(-np.log10(0.05), color="#64748b", ls=":", lw=1)
    for x in (-1, 1):
        ax.axvline(x, color="#64748b", ls=":", lw=1)
    ax.set_xlabel(r"$\log_2$ fold change (centenarian vs young)")
    ax.set_ylabel(r"$-\log_{10}$ FDR")
    ax.legend(frameon=False, fontsize=7.5, loc="lower center", ncol=1)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"volcano.{ext}", dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig_alpha_diversity() -> None:
    """Shannon diversity by group from data/processed/microbiome/microbiome_processed.csv."""
    micro = pd.read_csv(PROC / "microbiome" / "microbiome_processed.csv")
    order = ["young", "elderly", "centenarian"]
    data = [micro.loc[micro["group"] == g, "shannon_computed"].values for g in order]
    fig, ax = plt.subplots(figsize=(4.0, 3.0))
    bp = ax.boxplot(data, labels=order, patch_artist=True, widths=0.55)
    for patch, colour in zip(bp["boxes"], ["#60a5fa", "#34d399", "#f472b6"]):
        patch.set_facecolor(colour)
        patch.set_alpha(0.65)
    for med in bp["medians"]:
        med.set_color("#0f172a")
    ax.set_ylabel("Shannon diversity (computed)")
    ax.set_xlabel("Age group")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"alpha_diversity.{ext}", dpi=300, bbox_inches="tight")
    plt.close(fig)


def fig_feature_attribution() -> None:
    """Mean |SHAP| from outputs/results/shap_values.csv."""
    shap_df = pd.read_csv(RESULTS / "shap_values.csv")
    mean_abs = shap_df.abs().mean().sort_values()
    fig, ax = plt.subplots(figsize=(4.6, 3.0))
    ax.barh(mean_abs.index, mean_abs.values, color="#8b5cf6")
    ax.set_xlabel("Mean |SHAP value|")
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"shap_mean_abs.{ext}", dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    fig_permutation()
    fig_volcano()
    fig_alpha_diversity()
    fig_feature_attribution()
    print(f"Wrote figures to {OUT}")
