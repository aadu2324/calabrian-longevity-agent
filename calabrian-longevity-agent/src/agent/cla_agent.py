"""CLA on-device RAG agent using local ChromaDB and Ollama."""

from __future__ import annotations

import requests
import chromadb
import pandas as pd
from sentence_transformers import SentenceTransformer


SYSTEM_PROMPT = """You are CLA (Calabrian Longevity Agent), a specialised biomedical AI
assistant focused on healthy aging, centenarian biology, and the Mediterranean diet.
You have access to a curated knowledge base of longevity research from Italian centenarian
cohorts, KEGG pathway data, and peer-reviewed literature.

Rules:
1. Base your answers ONLY on the retrieved context provided below.
2. If the context does not contain sufficient information, say so clearly.
3. Cite specific genes, taxa, or studies when possible.
4. Do not give personal medical advice; frame responses as scientific summaries.
5. Be concise (3-5 sentences per response unless asked for more detail).
"""


class CLAAgent:
    """On-device CLA agent for retrieval and answer generation."""

    def __init__(
        self,
        chroma_dir: str = "data/embeddings/chroma_db",
        model_name: str = "llama3.2:1b",
        ollama_url: str = "http://localhost:11434",
    ):
        try:
            self.embed_model = SentenceTransformer("all-MiniLM-L6-v2")
            client = chromadb.PersistentClient(path=chroma_dir)
            self.collection = client.get_collection("longevity_knowledge")
            self.model_name = model_name
            self.ollama_url = ollama_url
            self.history = []
        except Exception as exc:
            raise RuntimeError(f"Failed to initialize CLAAgent: {exc}") from exc

    def retrieve(self, query: str, n_results: int = 5):
        """Retrieve top-N relevant context chunks from ChromaDB."""
        try:
            embedding = self.embed_model.encode([query]).tolist()
            results = self.collection.query(
                query_embeddings=embedding,
                n_results=n_results,
                include=["documents", "metadatas", "distances"],
            )
            docs = results["documents"][0]
            metas = results["metadatas"][0]
            dists = results["distances"][0]
            return list(zip(docs, metas, dists))
        except Exception as exc:
            raise RuntimeError(f"Retrieval failed: {exc}") from exc

    def ask(self, user_query: str, verbose: bool = False) -> str:
        """Query the local Ollama model with retrieved context."""
        try:
            retrieved = self.retrieve(user_query)
            context = "\n\n".join(f"[Source: {m.get('source', '?')}] {d}" for d, m, _ in retrieved)
            prompt = (
                f"{SYSTEM_PROMPT}\n\n"
                f"RETRIEVED CONTEXT:\n{context}\n\n"
                f"USER QUESTION: {user_query}\n\n"
                "ANSWER:"
            )
            if verbose:
                print(f"[CLA] Retrieved {len(retrieved)} context chunks.")

            payload = {
                "model": self.model_name,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.2, "num_predict": 300},
            }
            resp = requests.post(f"{self.ollama_url}/api/generate", json=payload, timeout=60)
            resp.raise_for_status()
            answer = resp.json().get("response", "").strip()

            self.history.append(
                {
                    "query": user_query,
                    "answer": answer,
                    "context_sources": [m.get("source") for _, m, _ in retrieved],
                }
            )
            return answer
        except Exception as exc:
            raise RuntimeError(f"Agent generation failed: {exc}") from exc

    def demo_session(self):
        """Run fixed demo questions and export outputs to CSV."""
        try:
            queries = [
                "What is the role of SIRT1 in centenarian longevity?",
                "How does Mediterranean diet adherence affect gut microbiome diversity in Italian elderly?",
                "Which gut bacteria are most strongly associated with healthy aging in Italian centenarians?",
                "Explain the relationship between mTOR signalling and caloric restriction in aging.",
                "What makes Calabrian centenarians biologically distinct from septuagenarians?",
            ]
            results = []
            for q in queries:
                print(f"\n[CLA DEMO] Q: {q}")
                a = self.ask(q, verbose=True)
                print(f"[CLA DEMO] A: {a}")
                results.append({"query": q, "answer": a})

            pd.DataFrame(results).to_csv("outputs/results/cla_demo_session.csv", index=False)
            return results
        except Exception as exc:
            raise RuntimeError(f"Demo session failed: {exc}") from exc


if __name__ == "__main__":
    CLAAgent().demo_session()
