from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch, Rectangle


BASE = Path(__file__).resolve().parent
RESULTS = BASE.parent / "results"


def _draw_box(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    body: str,
    fc: str,
) -> None:
    box = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.018,rounding_size=0.02",
        linewidth=1.1,
        edgecolor="#1f2937",
        facecolor=fc,
    )
    ax.add_patch(box)
    ax.text(
        x + w / 2,
        y + h * 0.66,
        title,
        ha="center",
        va="center",
        fontsize=9,
        weight="bold",
        color="#0f172a",
    )
    ax.text(
        x + w / 2,
        y + h * 0.33,
        body,
        ha="center",
        va="center",
        fontsize=8,
        color="#111827",
    )


def _draw_card(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    body: str,
    fc: str,
    accent: str,
) -> None:
    # Soft drop shadow for visual depth in print and slides.
    shadow = FancyBboxPatch(
        (x + 0.006, y - 0.008),
        w,
        h,
        boxstyle="round,pad=0.012,rounding_size=0.018",
        linewidth=0,
        facecolor="#94a3b8",
        alpha=0.18,
        zorder=1,
    )
    ax.add_patch(shadow)

    card = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.012,rounding_size=0.018",
        linewidth=1.1,
        edgecolor="#334155",
        facecolor=fc,
        zorder=2,
    )
    ax.add_patch(card)

    ax.add_patch(Rectangle((x, y + h - 0.024), w, 0.024, facecolor=accent, edgecolor="none", zorder=3))

    ax.text(
        x + 0.015,
        y + h * 0.67,
        title,
        ha="left",
        va="center",
        fontsize=9.0,
        weight="bold",
        color="#0f172a",
        zorder=4,
    )
    ax.text(
        x + 0.015,
        y + h * 0.35,
        body,
        ha="left",
        va="center",
        fontsize=7.9,
        color="#1f2937",
        zorder=4,
    )


def make_workflow_figure(out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.4, 3.4))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # Background canvas.
    ax.add_patch(Rectangle((0.0, 0.0), 1.0, 1.0, facecolor="#f8fafc", edgecolor="none", zorder=0))

    # Stage lanes with restrained labeling.
    stages = [
        (0.02, 0.10, 0.28, 0.74, "Data", "#eef2ff"),
        (0.32, 0.10, 0.24, 0.74, "Fusion", "#ecfeff"),
        (0.58, 0.10, 0.19, 0.74, "Model", "#fef2f2"),
        (0.79, 0.10, 0.19, 0.74, "Agent", "#f5f3ff"),
    ]
    for x, y, w, h, label, color in stages:
        ax.add_patch(Rectangle((x, y), w, h, facecolor=color, edgecolor="#cbd5e1", linewidth=0.9, zorder=0.5))
        ax.text(x + 0.012, y + h + 0.014, label, fontsize=7.8, color="#475569", ha="left", va="bottom")

    _draw_card(
        ax,
        0.045,
        0.49,
        0.23,
        0.20,
        "Transcriptomic Signal",
        "GSE81089 (n=27)\nDEG + pathways",
        "#dbeafe",
        "#2563eb",
    )
    _draw_card(
        ax,
        0.045,
        0.23,
        0.23,
        0.20,
        "Microbiome Signal",
        "Rampelli et al. (n=36)\nDiversity + taxa",
        "#dcfce7",
        "#16a34a",
    )
    _draw_card(
        ax,
        0.35,
        0.36,
        0.19,
        0.20,
        "ILS Construction",
        "Diversity + taxa\n+ MDS fusion",
        "#fef9c3",
        "#ca8a04",
    )
    _draw_card(
        ax,
        0.605,
        0.36,
        0.145,
        0.20,
        "Classifier",
        "Gradient boosting\nAUC 1.000",
        "#fee2e2",
        "#dc2626",
    )
    _draw_card(
        ax,
        0.815,
        0.36,
        0.155,
        0.20,
        "CLA Agent",
        "RAG + Phi-4 Mini\nOn-device",
        "#ede9fe",
        "#7c3aed",
    )

    # Directed data flow.
    arrow = dict(arrowstyle="-|>", lw=1.7, color="#0f172a", shrinkA=3, shrinkB=4)
    ax.annotate("", xy=(0.35, 0.46), xytext=(0.275, 0.59), arrowprops=arrow)
    ax.annotate("", xy=(0.35, 0.46), xytext=(0.275, 0.30), arrowprops=arrow)
    ax.annotate("", xy=(0.605, 0.46), xytext=(0.54, 0.46), arrowprops=arrow)
    ax.annotate("", xy=(0.815, 0.46), xytext=(0.75, 0.46), arrowprops=arrow)

    ax.text(
        0.025,
        0.96,
        "Calabrian Longevity Agent: End-to-End Analytical Workflow",
        fontsize=9.3,
        weight="bold",
        color="#0f172a",
        ha="left",
        va="top",
    )

    fig.tight_layout()
    fig.savefig(out_path, format="pdf", bbox_inches="tight")
    fig.savefig(out_path.with_suffix(".png"), dpi=400, bbox_inches="tight")
    plt.close(fig)


def make_results_figure(out_path: Path) -> None:
    fpr = np.loadtxt(RESULTS / "roc_fpr.txt")
    tpr = np.loadtxt(RESULTS / "roc_tpr.txt")
    feat = pd.read_csv(RESULTS / "feature_importances.csv")
    feat = feat.sort_values("importance", ascending=False)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.2, 3.2))

    ax1.plot(fpr, tpr, color="#2563eb", lw=2)
    ax1.plot([0, 1], [0, 1], "--", color="#9ca3af", lw=1)
    ax1.set_xlabel("False Positive Rate")
    ax1.set_ylabel("True Positive Rate")
    ax1.set_title("ILS Classifier ROC")
    ax1.text(0.62, 0.15, "AUC = 1.000", fontsize=9, bbox=dict(facecolor="white", edgecolor="#d1d5db"))

    ax2.barh(feat["feature"], feat["importance"], color="#16a34a")
    ax2.invert_yaxis()
    ax2.set_xlabel("Importance")
    ax2.set_title("Feature Importance")

    fig.tight_layout()
    fig.savefig(out_path, format="pdf", bbox_inches="tight")
    fig.savefig(out_path.with_suffix(".png"), dpi=400, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    make_workflow_figure(BASE / "workflow.pdf")
    make_results_figure(BASE / "results_summary.pdf")
    print("Generated: workflow.pdf, results_summary.pdf")


if __name__ == "__main__":
    main()
