"""Build ChromaDB vector store for CLA longevity knowledge."""

from __future__ import annotations

import json
import os

import chromadb
import pandas as pd
from sentence_transformers import SentenceTransformer


FACT_CARDS = [
    {"id": "fc001", "text": "SIRT1 (Sirtuin 1) is a NAD+-dependent deacetylase that regulates cellular senescence, DNA repair, and metabolic homeostasis. Upregulation of SIRT1 is consistently observed in centenarian PBMCs and is associated with extended healthspan in multiple model organisms."},
    {"id": "fc002", "text": "BCL2L1 (Bcl-xL) is an anti-apoptotic protein upregulated in centenarians compared to septuagenarians and young controls. It protects lymphocytes from apoptosis and is a key discriminator of exceptional longevity in transcriptomic studies."},
    {"id": "fc003", "text": "Akkermansia muciniphila is a mucus-degrading gut bacterium associated with metabolic health and reduced inflammaging. Its relative abundance decreases with age in Italian cohorts and is positively correlated with Mediterranean diet adherence."},
    {"id": "fc004", "text": "The Mediterranean Diet Score (MDS) quantifies adherence to the traditional Mediterranean diet on a 0-9 scale. Higher MDS is associated with lower all-cause mortality, better cognitive function, and increased gut microbiome alpha-diversity in Italian and Greek cohorts."},
    {"id": "fc005", "text": "Faecalibacterium prausnitzii is a major butyrate producer in the human gut. Its abundance is reduced in elderly individuals and centenarians, correlating with increased inflammatory markers (IL-6, TNF-alpha). It serves as an inverse biomarker of inflammaging."},
    {"id": "fc006", "text": "FOXO3A variants (particularly rs2802292) are the most replicated genetic association with human longevity, found enriched in Calabrian and Sardinian centenarians, as well as in Okinawan, German, and American centenarian cohorts."},
    {"id": "fc007", "text": "The mTOR signalling pathway integrates nutrient sensing with cell growth and autophagy. Reduced mTOR activity, whether through caloric restriction, rapamycin, or AMPK activation, extends lifespan in yeast, worms, flies, and mice."},
    {"id": "fc008", "text": "Inflammaging is a chronic, low-grade, sterile inflammatory state that accumulates with age. Key biomarkers include elevated IL-6, IL-1beta, TNF-alpha, and CRP. Centenarians paradoxically maintain low inflammaging despite advanced age, suggesting active anti-inflammatory mechanisms."},
    {"id": "fc009", "text": "Telomere length decreases with age and is modulated by lifestyle factors including diet, physical activity, and stress. Mediterranean diet adherence is positively correlated with leukocyte telomere length in multiple cross-sectional Italian cohort studies."},
    {"id": "fc010", "text": "Bifidobacterium longum is a probiotic species enriched in breast-fed infants and healthy elderly individuals. It produces short-chain fatty acids and B vitamins, modulates immune responses, and is positively associated with longevity in Japanese and Italian centenarian microbiome studies."},
]


def build_vector_store(
    abstracts_csv: str,
    kegg_json: str,
    persist_dir: str = "data/embeddings/chroma_db",
):
    """Build persistent ChromaDB collection from fact cards, PubMed, and KEGG."""
    try:
        os.makedirs(persist_dir, exist_ok=True)
        print("[RAG] Loading embedding model (all-MiniLM-L6-v2)...")
        model = SentenceTransformer("all-MiniLM-L6-v2")

        client = chromadb.PersistentClient(path=persist_dir)
        collection = client.get_or_create_collection(
            name="longevity_knowledge",
            metadata={"hnsw:space": "cosine"},
        )

        documents, metadatas, ids = [], [], []

        for fc in FACT_CARDS:
            documents.append(fc["text"])
            metadatas.append({"source": "fact_card", "id": fc["id"]})
            ids.append(fc["id"])

        if os.path.exists(abstracts_csv):
            df = pd.read_csv(abstracts_csv)
            for i, row in df.iterrows():
                text = f"{row.get('title', '')}. {row.get('abstract', '')}".strip()
                if len(text) < 50:
                    continue
                doc_id = f"pubmed_{row.get('pmid', i)}"
                documents.append(text[:2000])
                metadatas.append({"source": "pubmed", "pmid": str(row.get("pmid", ""))})
                ids.append(doc_id)

        if os.path.exists(kegg_json):
            with open(kegg_json, encoding="utf-8") as f:
                kegg = json.load(f)
            for pw_id, pw_data in kegg.items():
                genes = ", ".join(g.get("symbol", "") for g in pw_data.get("genes", [])[:20])
                text = f"KEGG Pathway {pw_id}: {pw_data.get('name', pw_id)}. Key genes: {genes}."
                documents.append(text)
                metadatas.append({"source": "kegg", "pathway_id": pw_id})
                ids.append(f"kegg_{pw_id}")

        seen = set()
        dedup = []
        for d, m, i in zip(documents, metadatas, ids):
            if i in seen:
                continue
            seen.add(i)
            dedup.append((d, m, i))
        if not dedup:
            raise ValueError("No documents available to index.")
        documents, metadatas, ids = zip(*dedup)

        batch_size = 64
        for start in range(0, len(documents), batch_size):
            batch_docs = documents[start : start + batch_size]
            batch_meta = metadatas[start : start + batch_size]
            batch_ids = ids[start : start + batch_size]
            embeddings = model.encode(list(batch_docs), show_progress_bar=False).tolist()
            collection.upsert(
                documents=list(batch_docs),
                embeddings=embeddings,
                metadatas=list(batch_meta),
                ids=list(batch_ids),
            )

        print(f"[RAG] Vector store built: {collection.count()} documents in {persist_dir}")
        return collection
    except Exception as exc:
        raise RuntimeError(f"Failed to build vector store: {exc}") from exc


if __name__ == "__main__":
    build_vector_store(
        abstracts_csv="data/raw/literature/longevity_abstracts.csv",
        kegg_json="data/raw/pathways/kegg_longevity_pathways.json",
    )
