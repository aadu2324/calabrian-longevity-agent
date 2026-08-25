"""Preprocessing pipelines for transcriptomics and microbiome data."""

from __future__ import annotations

import os
from typing import Tuple

import numpy as np
import pandas as pd
from scipy import stats
from scipy.spatial.distance import braycurtis
from scipy.stats import entropy
from statsmodels.stats.multitest import multipletests


def _quantile_normalize(df: pd.DataFrame) -> pd.DataFrame:
    rank_mean = df.stack().groupby(df.rank(method="first").stack().astype(int)).mean()
    return df.rank(method="min").stack().astype(int).map(rank_mean).unstack()


def _differential_expression(
    expr_df: pd.DataFrame,
    groups_series: pd.Series,
    group_a: str,
    group_b: str,
) -> pd.DataFrame:
    cols_a = [c for c in groups_series[groups_series == group_a].index.tolist() if c in expr_df.columns]
    cols_b = [c for c in groups_series[groups_series == group_b].index.tolist() if c in expr_df.columns]

    results = []
    for gene in expr_df.index:
        a_vals = expr_df.loc[gene, cols_a].dropna().values
        b_vals = expr_df.loc[gene, cols_b].dropna().values
        if len(a_vals) < 2 or len(b_vals) < 2:
            continue
        t_stat, p_val = stats.ttest_ind(a_vals, b_vals, equal_var=False)
        log2fc = float(a_vals.mean() - b_vals.mean())
        results.append(
            {
                "gene": gene,
                "log2FC": log2fc,
                "t_stat": float(t_stat),
                "p_value": float(p_val),
                "mean_a": float(a_vals.mean()),
                "mean_b": float(b_vals.mean()),
            }
        )

    if not results:
        return pd.DataFrame(columns=["gene", "log2FC", "t_stat", "p_value", "mean_a", "mean_b", "FDR"])

    res_df = pd.DataFrame(results)
    _, fdr, _, _ = multipletests(res_df["p_value"].fillna(1), method="fdr_bh")
    res_df["FDR"] = fdr
    return res_df.sort_values("p_value")


def preprocess_transcriptomics(
    expr_csv: str,
    groups_csv: str,
    output_dir: str = "data/processed/transcriptomics",
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Run transcriptomics preprocessing and pairwise DE analysis."""
    try:
        os.makedirs(output_dir, exist_ok=True)
        expr = pd.read_csv(expr_csv, index_col=0)
        groups = pd.read_csv(groups_csv, index_col=0)["group"]

        expr = np.log2(expr.clip(lower=1.0))
        expr_norm = _quantile_normalize(expr)

        gene_var = expr_norm.var(axis=1)
        expr_norm = expr_norm[gene_var > gene_var.quantile(0.20)]

        de_cen_vs_young = _differential_expression(expr_norm, groups, "centenarian", "young")
        de_cen_vs_sep = _differential_expression(expr_norm, groups, "centenarian", "septuagenarian")
        de_sep_vs_young = _differential_expression(expr_norm, groups, "septuagenarian", "young")

        expr_norm.to_csv(f"{output_dir}/expression_normalized.csv")
        de_cen_vs_young.to_csv(f"{output_dir}/DE_centenarian_vs_young.csv", index=False)
        de_cen_vs_sep.to_csv(f"{output_dir}/DE_centenarian_vs_septua.csv", index=False)
        de_sep_vs_young.to_csv(f"{output_dir}/DE_septuagenarian_vs_young.csv", index=False)

        n_deg = ((de_cen_vs_young["FDR"] < 0.05) & (de_cen_vs_young["log2FC"].abs() > 1)).sum()
        print(f"[Preprocess] DEGs (FDR<0.05, |log2FC|>1): centenarian vs young: {n_deg}")
        return expr_norm, de_cen_vs_young, de_cen_vs_sep
    except Exception as exc:
        raise RuntimeError(f"Transcriptomics preprocessing failed: {exc}") from exc


def preprocess_microbiome(
    microbiome_csv: str,
    output_dir: str = "data/processed/microbiome",
):
    """Run microbiome preprocessing including CLR and Bray-Curtis matrix."""
    try:
        os.makedirs(output_dir, exist_ok=True)

        df = pd.read_csv(microbiome_csv)
        taxon_cols = [
            c
            for c in df.columns
            if c not in ["sample_id", "group", "age_group", "shannon", "mds_proxy", "ils_diversity", "ils_taxa", "ils_mds", "ILS"]
        ]

        taxa_df = df[taxon_cols].copy().clip(lower=0)
        row_sums = taxa_df.sum(axis=1)
        taxa_df = taxa_df.div(row_sums.where(row_sums > 0, 1), axis=0)

        eps = 1e-6
        taxa_clr = np.log(taxa_df + eps) - np.log(taxa_df + eps).mean(axis=1).values[:, None]
        taxa_clr_df = pd.DataFrame(taxa_clr, columns=taxon_cols, index=df.index)

        def shannon(row: pd.Series) -> float:
            p = row[row > 0]
            return float(entropy(p, base=2))

        df["shannon_computed"] = taxa_df.apply(shannon, axis=1)
        df["richness"] = (taxa_df > 0.001).sum(axis=1)

        bc_matrix = np.zeros((len(df), len(df)))
        for i in range(len(df)):
            for j in range(i + 1, len(df)):
                d = braycurtis(taxa_df.iloc[i], taxa_df.iloc[j])
                bc_matrix[i, j] = bc_matrix[j, i] = d
        bc_df = pd.DataFrame(bc_matrix, index=df["sample_id"], columns=df["sample_id"])

        df.to_csv(f"{output_dir}/microbiome_processed.csv", index=False)
        taxa_clr_df.to_csv(f"{output_dir}/microbiome_clr.csv")
        bc_df.to_csv(f"{output_dir}/bray_curtis_distance.csv")

        print(
            "[Microbiome] Processed "
            f"{len(df)} samples. Mean Shannon: {df.groupby('group')['shannon_computed'].mean().round(3).to_dict()}"
        )
        return df, taxa_clr_df, bc_df
    except Exception as exc:
        raise RuntimeError(f"Microbiome preprocessing failed: {exc}") from exc


if __name__ == "__main__":
    preprocess_transcriptomics(
        "data/raw/transcriptomics/GSE81089_expression_matrix.csv",
        "data/raw/transcriptomics/GSE81089_sample_groups.csv",
    )
    preprocess_microbiome("data/raw/microbiome/Rampelli2015_proxy.csv")
