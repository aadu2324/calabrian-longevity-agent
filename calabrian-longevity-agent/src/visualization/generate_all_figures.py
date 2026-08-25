"""Generate all publication-quality figures for CLA outputs."""

from __future__ import annotations

import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from adjustText import adjust_text


def _ensure_output_dir(output_dir: str) -> None:
    os.makedirs(output_dir, exist_ok=True)


def plot_volcano(de_df, output_dir, comparison_label="centenarian_vs_young", fdr_thresh=0.05, lfc_thresh=1.0):
    try:
        _ensure_output_dir(output_dir)
        import matplotlib.patches as mpatches

        fig, ax = plt.subplots(figsize=(7, 5.5))
        df = de_df.copy()
        df["-log10FDR"] = -np.log10(df["FDR"].clip(lower=1e-10))
        sig_up = df[(df["FDR"] < fdr_thresh) & (df["log2FC"] > lfc_thresh)]
        sig_down = df[(df["FDR"] < fdr_thresh) & (df["log2FC"] < -lfc_thresh)]
        nonsig = df[~df.index.isin(sig_up.index.tolist() + sig_down.index.tolist())]

        ax.scatter(nonsig["log2FC"], nonsig["-log10FDR"], s=8, color="#D3D1C7", alpha=0.5, rasterized=True)
        ax.scatter(sig_up["log2FC"], sig_up["-log10FDR"], s=14, color="#1D9E75", alpha=0.85, zorder=3)
        ax.scatter(sig_down["log2FC"], sig_down["-log10FDR"], s=14, color="#D85A30", alpha=0.85, zorder=3)

        top_genes = pd.concat([sig_up.nlargest(6, "log2FC"), sig_down.nsmallest(6, "log2FC")]) if not (sig_up.empty and sig_down.empty) else pd.DataFrame()
        texts = [ax.text(row["log2FC"], row["-log10FDR"], row["gene"], fontsize=7.5, ha="center") for _, row in top_genes.iterrows()]
        if texts:
            adjust_text(texts, ax=ax, arrowprops=dict(arrowstyle="-", color="#888780", lw=0.6))

        ax.axhline(-np.log10(fdr_thresh), color="#888780", ls="--", lw=0.8)
        ax.axvline(lfc_thresh, color="#888780", ls="--", lw=0.8)
        ax.axvline(-lfc_thresh, color="#888780", ls="--", lw=0.8)

        ax.set_xlabel("log2 Fold Change (centenarians vs young)", fontsize=11)
        ax.set_ylabel("-log10(FDR)", fontsize=11)
        ax.set_title(f"Differentially expressed genes - {comparison_label.replace('_', ' ')}", fontsize=11, pad=8)

        patches = [
            mpatches.Patch(color="#1D9E75", label=f"Up ({len(sig_up)})"),
            mpatches.Patch(color="#D85A30", label=f"Down ({len(sig_down)})"),
            mpatches.Patch(color="#D3D1C7", label="Not significant"),
        ]
        ax.legend(handles=patches, fontsize=9, frameon=False)
        plt.tight_layout()
        for ext in ["pdf", "png"]:
            fig.savefig(f"{output_dir}/fig1_volcano_{comparison_label}.{ext}", dpi=300, bbox_inches="tight")
        plt.close(fig)
    except Exception as exc:
        raise RuntimeError(f"Failed to generate Figure 1 volcano: {exc}") from exc


def plot_longevity_heatmap(profile_df, groups, output_dir):
    try:
        _ensure_output_dir(output_dir)
        from matplotlib.patches import Patch

        col_order = ["young", "septuagenarian", "centenarian"]
        col_colors = {"young": "#378ADD", "septuagenarian": "#BA7517", "centenarian": "#1D9E75"}
        T = profile_df.T.copy()
        T["group"] = [groups.get(s, "unknown") for s in T.index]
        T = T.sort_values("group", key=lambda x: pd.Categorical(x, col_order))
        group_col = T.pop("group")
        lut = {g: col_colors.get(g, "#888780") for g in group_col.unique()}
        c_map = group_col.map(lut)

        g = sns.clustermap(
            T.T,
            col_cluster=False,
            row_cluster=True,
            cmap="RdBu_r",
            center=0,
            figsize=(10, 7),
            col_colors=c_map,
            yticklabels=True,
            xticklabels=False,
            cbar_pos=(0.02, 0.8, 0.03, 0.15),
            dendrogram_ratio=(0.12, 0),
        )
        g.ax_heatmap.set_ylabel("Longevity-associated genes", fontsize=10)
        g.ax_heatmap.set_title("Expression of longevity genes across age groups", fontsize=11, pad=6)

        legend_elements = [Patch(facecolor=v, label=k) for k, v in col_colors.items()]
        g.ax_heatmap.legend(handles=legend_elements, loc="upper right", bbox_to_anchor=(1.18, 1.1), fontsize=9, frameon=False)
        for ext in ["pdf", "png"]:
            g.savefig(f"{output_dir}/fig2_longevity_heatmap.{ext}", dpi=300, bbox_inches="tight")
        plt.close("all")
    except Exception as exc:
        raise RuntimeError(f"Failed to generate Figure 2 heatmap: {exc}") from exc


def plot_alpha_diversity(microbiome_df, output_dir):
    try:
        _ensure_output_dir(output_dir)
        from scipy.stats import mannwhitneyu

        order = ["young", "elderly", "centenarian"]
        palette = {"young": "#378ADD", "elderly": "#BA7517", "centenarian": "#1D9E75"}

        fig, ax = plt.subplots(figsize=(5.5, 4.5))
        data = microbiome_df[microbiome_df["group"].isin(order)].copy()

        sns.boxplot(
            data=data,
            x="group",
            y="shannon_computed",
            order=order,
            palette=palette,
            width=0.5,
            linewidth=1.2,
            fliersize=3,
            flierprops=dict(marker="o", markerfacecolor="#888780", alpha=0.6),
            ax=ax,
        )
        sns.stripplot(data=data, x="group", y="shannon_computed", order=order, color="#2C2C2A", size=4, alpha=0.5, jitter=True, ax=ax)

        pairs = [("young", "elderly"), ("elderly", "centenarian"), ("young", "centenarian")]
        y_max = data["shannon_computed"].max()
        for i, (g1, g2) in enumerate(pairs):
            v1 = data[data["group"] == g1]["shannon_computed"].values
            v2 = data[data["group"] == g2]["shannon_computed"].values
            _, p = mannwhitneyu(v1, v2, alternative="two-sided")
            stars = "***" if p < 0.001 else ("**" if p < 0.01 else ("*" if p < 0.05 else "ns"))
            x1 = order.index(g1)
            x2 = order.index(g2)
            y_ann = y_max + 0.05 * (i + 1)
            ax.plot([x1, x1, x2, x2], [y_ann - 0.02, y_ann, y_ann, y_ann - 0.02], lw=0.9, color="#444441")
            ax.text((x1 + x2) / 2, y_ann + 0.01, stars, ha="center", fontsize=10)

        ax.set_xlabel("Age group", fontsize=11)
        ax.set_ylabel("Shannon diversity index (H')", fontsize=11)
        ax.set_title("Gut microbiome alpha-diversity by age group\n(Rampelli et al. 2015, Italian cohort)", fontsize=10)
        ax.set_xticklabels(["Young (20-40)", "Elderly (65-79)", "Centenarian (99-104)"], fontsize=9)
        plt.tight_layout()
        for ext in ["pdf", "png"]:
            fig.savefig(f"{output_dir}/fig3_alpha_diversity.{ext}", dpi=300, bbox_inches="tight")
        plt.close(fig)
    except Exception as exc:
        raise RuntimeError(f"Failed to generate Figure 3 alpha diversity: {exc}") from exc


def plot_pcoa(pcoa_df, var_explained, output_dir):
    try:
        _ensure_output_dir(output_dir)
        colors = {"young": "#378ADD", "elderly": "#BA7517", "centenarian": "#1D9E75"}
        fig, ax = plt.subplots(figsize=(5.5, 4.5))
        for group, gdf in pcoa_df.groupby("group"):
            ax.scatter(gdf["PCo1"], gdf["PCo2"], c=colors.get(group, "#888780"), label=group.capitalize(), s=55, alpha=0.8, edgecolors="white", lw=0.5)
        ax.set_xlabel(f"PCo1 ({var_explained[0]*100:.1f}% variance)", fontsize=11)
        ax.set_ylabel(f"PCo2 ({var_explained[1]*100:.1f}% variance)", fontsize=11)
        ax.set_title("Beta-diversity (Bray-Curtis PCoA)", fontsize=11)
        ax.legend(fontsize=9, frameon=False)
        plt.tight_layout()
        for ext in ["pdf", "png"]:
            fig.savefig(f"{output_dir}/fig4_pcoa.{ext}", dpi=300, bbox_inches="tight")
        plt.close(fig)
    except Exception as exc:
        raise RuntimeError(f"Failed to generate Figure 4 PCoA: {exc}") from exc


def plot_pathway_enrichment(enrichment_df, output_dir):
    try:
        _ensure_output_dir(output_dir)
        df = enrichment_df[enrichment_df["p_value"] < 0.1].copy()
        df = df.sort_values("odds_ratio", ascending=True).head(10)
        if df.empty:
            print("[Fig 5] No enriched pathways to plot - skipping.")
            return

        fig, ax = plt.subplots(figsize=(7, 4))
        sizes = (df["n_overlap"] / df["n_overlap"].max()) * 200 + 30
        colors = [-np.log10(p + 1e-10) for p in df["p_value"]]
        sc = ax.scatter(df["odds_ratio"], range(len(df)), s=sizes, c=colors, cmap="YlOrRd", zorder=3, edgecolors="none")
        ax.set_yticks(range(len(df)))
        ax.set_yticklabels(df["pathway_name"], fontsize=9)
        ax.set_xlabel("Odds ratio", fontsize=11)
        ax.set_title("KEGG pathway enrichment - centenarian up-regulated DEGs", fontsize=10)
        ax.axvline(1, color="#888780", ls="--", lw=0.8)
        plt.colorbar(sc, ax=ax, label="-log10(p-value)", shrink=0.7)
        plt.tight_layout()
        for ext in ["pdf", "png"]:
            fig.savefig(f"{output_dir}/fig5_pathway_enrichment.{ext}", dpi=300, bbox_inches="tight")
        plt.close(fig)
    except Exception as exc:
        raise RuntimeError(f"Failed to generate Figure 5 enrichment: {exc}") from exc


def plot_ils_and_roc(ils_df, fpr, tpr, auc, output_dir):
    try:
        _ensure_output_dir(output_dir)
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))

        order = ["young", "elderly", "centenarian"]
        palette = {"young": "#378ADD", "elderly": "#BA7517", "centenarian": "#1D9E75"}
        data = ils_df[ils_df["group"].isin(order)]
        sns.violinplot(data=data, x="group", y="ILS", order=order, palette=palette, inner="quartile", linewidth=1.0, ax=ax1)
        ax1.set_xlabel("Age group", fontsize=11)
        ax1.set_ylabel("Integrated Longevity Score (ILS)", fontsize=11)
        ax1.set_title("ILS distribution by age group", fontsize=11)

        ax2.plot(fpr, tpr, color="#1D9E75", lw=2, label=f"AUC = {auc:.3f}")
        ax2.plot([0, 1], [0, 1], color="#D3D1C7", ls="--", lw=1.2)
        ax2.set_xlabel("False Positive Rate", fontsize=11)
        ax2.set_ylabel("True Positive Rate", fontsize=11)
        ax2.set_title("ROC - centenarian vs young classifier", fontsize=11)
        ax2.legend(fontsize=10, frameon=False)

        plt.tight_layout()
        for ext in ["pdf", "png"]:
            fig.savefig(f"{output_dir}/fig6_ils_roc.{ext}", dpi=300, bbox_inches="tight")
        plt.close(fig)
    except Exception as exc:
        raise RuntimeError(f"Failed to generate Figure 6 ILS/ROC: {exc}") from exc


def plot_cla_architecture(output_dir):
    try:
        _ensure_output_dir(output_dir)
        import matplotlib.patches as mpatches

        fig, ax = plt.subplots(figsize=(10, 5))
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 5)
        ax.axis("off")

        boxes = [
            ("Data Sources\n\nGEO GSE81089\nRampelli 2015\nKEGG REST API\nPubMed Entrez", 0.3, 1.5, 2.0, 2.5, "#E6F1FB"),
            ("Preprocessing\n\nLog2 norm\nQuantile norm\nCLR transform\nDiversity metrics", 2.8, 1.5, 2.0, 2.5, "#E1F5EE"),
            ("Vector Store\n\nChromaDB\nall-MiniLM-L6-v2\n500+ longevity\ndocuments", 5.3, 1.5, 2.0, 2.5, "#FAEEDA"),
            ("CLA Agent\n\nOllama (local)\nPhi-4 Mini /\nLlama 3.2:1b\nRAG pipeline", 7.8, 1.5, 2.0, 2.5, "#FAECE7"),
        ]

        for label, x, y, w, h, color in boxes:
            rect = mpatches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.1", fc=color, ec="#888780", lw=1.0)
            ax.add_patch(rect)
            ax.text(x + w / 2, y + h / 2, label, ha="center", va="center", fontsize=8.5, multialignment="center")

        arrow_props = dict(arrowstyle="->", color="#444441", lw=1.5, connectionstyle="arc3,rad=0.0")
        for i in range(len(boxes) - 1):
            x1 = boxes[i][1] + boxes[i][3]
            x2 = boxes[i + 1][1]
            y_mid = boxes[i][2] + boxes[i][4] / 2
            ax.annotate("", xy=(x2, y_mid), xytext=(x1, y_mid), arrowprops=arrow_props)

        ax.set_title("CLA System Architecture - Privacy-Preserving On-Device Longevity Agent", fontsize=11, pad=4)
        plt.tight_layout()
        for ext in ["pdf", "png"]:
            fig.savefig(f"{output_dir}/fig7_cla_architecture.{ext}", dpi=300, bbox_inches="tight")
        plt.close(fig)
    except Exception as exc:
        raise RuntimeError(f"Failed to generate Figure 7 architecture: {exc}") from exc
