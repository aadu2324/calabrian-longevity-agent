# Calabrian Longevity Agent (CLA)

> **Corrections.** This file documents the pipeline as it was built, and is kept
> that way deliberately: the paper's argument is that this kind of defect is
> visible only by reading what was actually there. Three of its statements do
> not hold, and are corrected inline below and in full in [the repository
> README](../README.md) and the paper.
>
> 1. **The data attributions below are withdrawn.** No GSE81089 file is in this
>    repository and the committed matrix has synthetic sample identifiers, not
>    GSM accessions. Every reported number came from seeded generators here. No
>    human data was used.
> 2. **The classifier AUC is a target-leakage artifact, not a result.** Two of
>    the six features are computed from the group label.
> 3. **The poster abstract was accepted but never presented**, and does not
>    appear in the ACM BCB 2026 proceedings. No formal withdrawal was
>    filed; it was never published.

A privacy-preserving, on-device longevity research pipeline. Written for an
ACM BCB 2026 poster submission; see correction 3 above for what became of it.

## Project Overview
CLA integrates:
- Transcriptomics from a seeded synthetic generator in this repository
  (originally, and wrongly, attributed to centenarian PBMC data in GEO
  GSE81089 -- see correction 1)
- Gut microbiome profiles from a seeded proxy generator in this repository
  (originally attributed to Rampelli et al. 2015 -- see correction 1)
- Mediterranean Diet Score (MDS synthetic cohort)
- Local RAG knowledge base (PubMed + KEGG + curated fact cards)
- On-device LLM reasoning through Ollama (llama3.2:1b or phi4-mini)

The system is fully local after initial downloads, designed for privacy-sensitive biomedical workflows.

## Repository Structure
- `src/data_pipeline/`: dataset acquisition and preprocessing
- `src/analysis/`: transcriptomics, microbiome, and ML
- `src/rag/`: knowledge-base indexing and embeddings
- `src/agent/`: CLA on-device agent
- `src/visualization/`: publication-grade figure generation
- `outputs/`: abstract, poster, figures, results, tables
- `data/`: raw, processed, and embedding storage
- `notebooks/`: executable walkthrough notebooks

## Quickstart
1. Create environment:
```bash
bash setup_env.sh
source .venv/bin/activate
```

2. Pull local model:
```bash
ollama pull llama3.2:1b
# or
ollama pull phi4-mini
```

3. Run full pipeline:
```bash
python run_full_pipeline.py
```

4. Common alternate runs:
```bash
python run_full_pipeline.py --skip-agent
python run_full_pipeline.py --skip-download --skip-agent
```

## Datasets
- Transcriptomics: GEO GSE81089 (Borras et al., Aging 2016)
- Microbiome: Rampelli et al., Current Biology 2015 (network fallback proxy generator included)
- Diet: MDS synthetic dataset based on Trichopoulou scoring + Italian cohort statistics
- Pathways: KEGG REST API longevity-related pathways
- Literature: PubMed abstracts via Entrez API

## Figures Produced
The pipeline generates seven publication-quality figures in both PNG and PDF (300 DPI):
1. Volcano plot (DEG centenarian vs young)
2. Longevity gene heatmap
3. Alpha-diversity boxplot
4. PCoA beta-diversity ordination
5. Pathway enrichment dotplot
6. ILS distribution + ROC curve
7. CLA system architecture diagram

## Outputs
- `outputs/figures/`: all figures (PNG + PDF)
- `outputs/tables/`: pathway enrichment, gene profile, diet-microbiome correlations
- `outputs/results/`: ILS, ROC vectors, SHAP values, agent demo CSV
- `outputs/abstract/`: submission figures. The abstract sources themselves
  (`abstract.tex`, `abstract.pdf`) are not in this repository: they carried
  co-author contact details and were removed from the history before release
  (see `HISTORY-REWRITE.md`).
- `outputs/poster/`: A0 poster PDF

## Validation Targets
- DEG count (centenarian vs young): >50
- ILS classifier AUC: >0.75 -- **met, but meaningless.** The run reaches 1.000
  because two features are computed from the group label; this target measures
  leakage, not discrimination (correction 2).
- Kruskal-Wallis p-value: <0.05
- RAG docs indexed: >100
- Figures: 7 (each as PNG + PDF)

## Citation
If you use this code for academic work, cite the original datasets and methods:
- Borras et al., Aging (2016)
- Rampelli et al., Current Biology (2015)
- Trichopoulou et al., NEJM (2003)
- Franceschi et al., Nature Medicine (2017)

## Notes
- LaTeX abstract generation requires `pdflatex` and `acmart.cls` available on the host.
- Agent demo requires Ollama running locally at `http://localhost:11434`.
- If network-limited, microbiome proxy generation is automatically used.
