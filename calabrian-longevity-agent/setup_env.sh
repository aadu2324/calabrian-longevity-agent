#!/usr/bin/env bash
set -euo pipefail

# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Upgrade pip
pip install --upgrade pip

# Core scientific stack
pip install numpy==1.26.4 pandas==2.2.2 scipy==1.13.0 scikit-learn==1.4.2 statsmodels==0.14.2

# Bioinformatics
pip install GEOparse==2.0.4 biopython==1.83 pydeseq2==0.4.11

# Microbiome
pip install scikit-bio==0.6.2

# Visualization
pip install matplotlib==3.8.4 seaborn==0.13.2 plotly==5.22.0 upsetplot==0.9.0 adjustText==1.1.1

# Machine learning
pip install xgboost==2.0.3 shap==0.45.1 umap-learn==0.5.6

# RAG / NLP
pip install langchain==0.2.1 langchain-community==0.2.1 chromadb==0.5.0 sentence-transformers==3.0.1 tiktoken==0.7.0

# PDF / poster generation
pip install reportlab==4.2.0 Pillow==10.3.0

# LaTeX abstract (requires system LaTeX)
pip install pylatex==1.4.2

# Utilities
pip install requests==2.32.2 tqdm==4.66.4 joblib==1.4.2 python-dotenv==1.0.1 rich==13.7.1

echo "Environment ready."
