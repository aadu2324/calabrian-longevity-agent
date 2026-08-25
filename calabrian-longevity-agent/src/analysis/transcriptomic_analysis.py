"""Transcriptomic analysis for CLA centenarian PBMC workflow."""

from __future__ import annotations

import json
from typing import Dict, List, Tuple

import pandas as pd
from scipy.stats import fisher_exact
from statsmodels.stats.multitest import multipletests


def summarise_deg(de_df: pd.DataFrame, fdr_thresh: float = 0.05, lfc_thresh: float = 1.0) -> Dict[str, object]:
    """Return high-level summary statistics for DEG results."""
    try:
        sig = de_df[(de_df["FDR"] < fdr_thresh) & (de_df["log2FC"].abs() > lfc_thresh)]
        up = sig[sig["log2FC"] > 0]
        down = sig[sig["log2FC"] < 0]
        return {
            "total_tested": len(de_df),
            "total_sig": len(sig),
            "upregulated": len(up),
            "downregulated": len(down),
            "top_up_genes": up.nlargest(10, "log2FC")["gene"].tolist() if not up.empty else [],
            "top_down_genes": down.nsmallest(10, "log2FC")["gene"].tolist() if not down.empty else [],
        }
    except Exception as exc:
        raise RuntimeError(f"Failed to summarize DEGs: {exc}") from exc


def pathway_enrichment(
    de_df: pd.DataFrame,
    kegg_json: str,
    fdr_thresh: float = 0.05,
    lfc_thresh: float = 0.58,
) -> pd.DataFrame:
    """Run one-sided Fisher enrichment for KEGG pathway overlap."""
    try:
        with open(kegg_json, encoding="utf-8") as f:
            kegg = json.load(f)

        sig_genes = set(de_df[(de_df["FDR"] < fdr_thresh) & (de_df["log2FC"].abs() > lfc_thresh)]["gene"].str.upper())
        all_genes = set(de_df["gene"].str.upper())
        N = len(all_genes)
        K = len(sig_genes)

        results = []
        for pw_id, pw_data in kegg.items():
            pw_genes = set(g.get("symbol", "").upper() for g in pw_data.get("genes", []))
            overlap = sig_genes & pw_genes
            in_pw_sig = len(overlap)
            in_pw_bg = len(all_genes & pw_genes)
            contingency = [
                [in_pw_sig, max(0, K - in_pw_sig)],
                [max(0, in_pw_bg - in_pw_sig), max(0, N - K - (in_pw_bg - in_pw_sig))],
            ]
            or_, p_ = fisher_exact(contingency, alternative="greater")
            results.append(
                {
                    "pathway_id": pw_id,
                    "pathway_name": pw_data.get("name", pw_id),
                    "n_pathway_genes": len(pw_genes),
                    "n_overlap": in_pw_sig,
                    "odds_ratio": round(float(or_), 3),
                    "p_value": float(p_),
                    "overlap_genes": ", ".join(sorted(overlap)),
                }
            )

        res = pd.DataFrame(results)
        if res.empty:
            return res
        _, fdr, _, _ = multipletests(res["p_value"].fillna(1), method="fdr_bh")
        res["FDR"] = fdr
        return res.sort_values("p_value")
    except Exception as exc:
        raise RuntimeError(f"Pathway enrichment failed: {exc}") from exc


def longevity_gene_profile(
    expr_norm: pd.DataFrame,
    groups: pd.Series,
    genes_of_interest: List[str] | None = None,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Extract expression profiles for core longevity genes."""
    try:
        if genes_of_interest is None:
            genes_of_interest = [
                "SIRT1", "SIRT3", "FOXO3", "TP53", "BCL2L1",
                "MTOR", "AKT1", "IGF1R", "TERT", "TERC",
                "TNF", "IL6", "IL1B", "NFKB1", "MYC",
                "AMPK", "PRKAA1", "ATG5", "BECN1", "SOD2",
            ]
        available = [g for g in genes_of_interest if g in expr_norm.index]
        profile = expr_norm.loc[available]
        profile_grouped = profile.T.merge(groups.rename("group"), left_index=True, right_index=True)
        summary = profile_grouped.groupby("group").agg(["mean", "std"]).T
        return profile.loc[available], summary
    except Exception as exc:
        raise RuntimeError(f"Longevity gene profiling failed: {exc}") from exc
