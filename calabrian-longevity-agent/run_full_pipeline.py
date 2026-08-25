#!/usr/bin/env python3
"""
CLA Full Pipeline — run this script to reproduce all results.
Usage: python run_full_pipeline.py [--skip-download] [--skip-agent]
"""

from __future__ import annotations

import argparse
import os
import traceback


def ensure_dirs() -> None:
    for d in [
        "outputs/figures",
        "outputs/results",
        "outputs/tables",
        "outputs/abstract",
        "outputs/poster",
        "data/raw/transcriptomics",
        "data/raw/microbiome",
        "data/raw/diet",
        "data/raw/pathways",
        "data/raw/literature",
        "data/processed/transcriptomics",
        "data/processed/microbiome",
        "data/embeddings/chroma_db",
    ]:
        os.makedirs(d, exist_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Skip data download (use cached data)",
    )
    parser.add_argument(
        "--skip-agent",
        action="store_true",
        help="Skip Ollama agent demo (requires Ollama running)",
    )
    args = parser.parse_args()

    ensure_dirs()

    try:
        if not args.skip_download:
            print("\n=== STEP 1: Data Acquisition ===")
            from src.data_pipeline.download_datasets import (
                download_geo_gse81089,
                download_kegg_longevity_pathways,
                download_pubmed_longevity_abstracts,
                generate_mediterranean_diet_dataset,
                generate_rampelli_proxy,
            )

            download_geo_gse81089()
            generate_rampelli_proxy("data/raw/microbiome")
            generate_mediterranean_diet_dataset()
            download_kegg_longevity_pathways()
            download_pubmed_longevity_abstracts()
        else:
            print("\n=== STEP 1: Skipped Download ===")

        print("\n=== STEP 2: Preprocessing ===")
        import pandas as pd
        from src.data_pipeline.preprocess import preprocess_microbiome, preprocess_transcriptomics

        expr_norm, de_cen_young, _ = preprocess_transcriptomics(
            "data/raw/transcriptomics/GSE81089_expression_matrix.csv",
            "data/raw/transcriptomics/GSE81089_sample_groups.csv",
        )
        groups = pd.read_csv("data/raw/transcriptomics/GSE81089_sample_groups.csv", index_col=0)["group"]

        micro_df, _, _ = preprocess_microbiome("data/raw/microbiome/Rampelli2015_proxy.csv")

        print("\n=== STEP 3: Transcriptomic Analysis ===")
        from src.analysis.transcriptomic_analysis import (
            longevity_gene_profile,
            pathway_enrichment,
            summarise_deg,
        )

        deg_summary = summarise_deg(de_cen_young)
        print(f"  DEG summary: {deg_summary}")

        enrichment = pathway_enrichment(de_cen_young, "data/raw/pathways/kegg_longevity_pathways.json")
        enrichment.to_csv("outputs/tables/pathway_enrichment.csv", index=False)

        gene_profile, gene_summary = longevity_gene_profile(expr_norm, groups)
        gene_summary.to_csv("outputs/tables/longevity_gene_profile.csv")

        print("\n=== STEP 4: Microbiome Analysis ===")
        from src.analysis.microbiome_analysis import (
            alpha_diversity_stats,
            diet_microbiome_correlation,
            integrated_longevity_score,
            pcoa_ordination,
        )

        _, h_stat, p_kw, _ = alpha_diversity_stats(micro_df)
        print(f"  Kruskal-Wallis H={h_stat:.3f}, p={p_kw:.4f}")

        pcoa_df, var_exp = pcoa_ordination("data/processed/microbiome/bray_curtis_distance.csv", micro_df)
        corr_df = diet_microbiome_correlation(micro_df, None)
        corr_df.to_csv("outputs/tables/diet_microbiome_correlation.csv", index=False)

        ils_df = integrated_longevity_score(micro_df, de_cen_young)
        ils_df.to_csv("outputs/results/integrated_longevity_scores.csv", index=False)

        print("\n=== STEP 5: Machine Learning Classifier ===")
        from src.analysis.ml_classifier import train_longevity_classifier

        auc, fpr, tpr, _, _ = train_longevity_classifier(ils_df, micro_df)

        print("\n=== STEP 6: Building RAG Knowledge Base ===")
        from src.rag.build_knowledge_base import build_vector_store

        collection = build_vector_store(
            abstracts_csv="data/raw/literature/longevity_abstracts.csv",
            kegg_json="data/raw/pathways/kegg_longevity_pathways.json",
        )

        if not args.skip_agent:
            print("\n=== STEP 7: CLA Agent Demo ===")
            from src.agent.cla_agent import CLAAgent

            CLAAgent().demo_session()
        else:
            print("\n=== STEP 7: Skipped Agent Demo ===")

        print("\n=== STEP 8: Generating Figures ===")
        from src.visualization.generate_all_figures import (
            plot_alpha_diversity,
            plot_cla_architecture,
            plot_ils_and_roc,
            plot_longevity_heatmap,
            plot_pathway_enrichment,
            plot_pcoa,
            plot_volcano,
        )

        out = "outputs/figures"
        plot_volcano(de_cen_young, out, "centenarian_vs_young")
        plot_longevity_heatmap(gene_profile, groups.to_dict(), out)
        plot_alpha_diversity(micro_df, out)
        plot_pcoa(pcoa_df, var_exp, out)
        plot_pathway_enrichment(enrichment, out)
        plot_ils_and_roc(ils_df, fpr, tpr, auc, out)
        plot_cla_architecture(out)

        print("\n=== STEP 9: Generating Abstract and Poster ===")
        from outputs.generate_abstract import compile_abstract
        from outputs.generate_poster import generate_poster

        compile_abstract(deg_summary=deg_summary, auc=auc, p_kw=p_kw, n_docs=collection.count())
        generate_poster(deg_summary=deg_summary, auc=auc, p_kw=p_kw, h_stat=h_stat, corr_df=corr_df)

        print("\n=== ALL DONE ===")
        print("Outputs:")
        print("  outputs/figures/   — 7 publication-quality figures (PDF + PNG)")
        print("  outputs/tables/    — 3 result tables (CSV)")
        print("  outputs/results/   — ILS scores, ROC data, SHAP values")
        print("  outputs/abstract/  — ACM BCB 2-page abstract (PDF)")
        print("  outputs/poster/    — A0 conference poster (PDF)")
        return 0
    except Exception as exc:
        print(f"[ERROR] Pipeline failed: {exc}")
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
