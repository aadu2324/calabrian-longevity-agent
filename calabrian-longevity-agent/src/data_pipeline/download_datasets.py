"""Dataset acquisition and synthetic fallback generation for CLA."""

from __future__ import annotations

import io
import json
import os
import time
from typing import Dict, Tuple

import pandas as pd
import requests


def download_geo_gse81089(output_dir: str = "data/raw/transcriptomics") -> Tuple[pd.DataFrame, Dict[str, str]]:
    """Download centenarian PBMC microarray data from GEO GSE81089."""
    try:
        import GEOparse

        os.makedirs(output_dir, exist_ok=True)
        gse = GEOparse.get_GEO(geo="GSE81089", destdir=output_dir, silent=False)

        expr_data = {}
        group_map: Dict[str, str] = {}
        for gsm_name, gsm in gse.gsms.items():
            expr_data[gsm_name] = gsm.table["VALUE"]
            title = gsm.metadata.get("title", [""])[0].lower()
            if "centenar" in title:
                group_map[gsm_name] = "centenarian"
            elif "septuagenar" in title or "70" in title:
                group_map[gsm_name] = "septuagenarian"
            else:
                group_map[gsm_name] = "young"

        expr_df = pd.DataFrame(expr_data)
        platform = list(gse.gpls.values())[0]
        probe_gene = platform.table[["ID", "Gene Symbol"]].dropna()
        probe_gene = probe_gene.set_index("ID")["Gene Symbol"]
        expr_df = expr_df.merge(probe_gene, left_index=True, right_index=True)
        expr_df = expr_df.groupby("Gene Symbol").mean(numeric_only=True)

        expr_path = os.path.join(output_dir, "GSE81089_expression_matrix.csv")
        grp_path = os.path.join(output_dir, "GSE81089_sample_groups.csv")
        expr_df.to_csv(expr_path)
        pd.Series(group_map).to_csv(grp_path, header=["group"])
        print(f"[GSE81089] Saved expression matrix {expr_df.shape} to {expr_path}")
        return expr_df, group_map
    except Exception as exc:
        raise RuntimeError(f"Failed to download/process GSE81089: {exc}") from exc


def download_rampelli_microbiome(output_dir: str = "data/raw/microbiome") -> None:
    """Download Rampelli 2015 metadata or generate local proxy fallback."""
    os.makedirs(output_dir, exist_ok=True)
    url = (
        "https://raw.githubusercontent.com/waldronlab/curatedMetagenomicData"
        "/refs/heads/master/inst/extdata/sampleMetadata.csv"
    )
    try:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        meta = pd.read_csv(io.StringIO(resp.text))
        rampelli = meta[meta["study_name"].str.contains("Rampelli", na=False)]
        out_path = os.path.join(output_dir, "Rampelli2015_metadata.csv")
        rampelli.to_csv(out_path, index=False)
        print(f"[Rampelli2015] Downloaded metadata: {rampelli.shape}")
    except Exception as exc:
        print(f"[Rampelli2015] Network fetch failed ({exc}). Generating proxy dataset.")
        generate_rampelli_proxy(output_dir)


def generate_rampelli_proxy(output_dir: str) -> pd.DataFrame:
    """Generate a proxy microbiome dataset matching reported Rampelli 2015 trends."""
    try:
        import numpy as np

        os.makedirs(output_dir, exist_ok=True)
        np.random.seed(42)

        groups = {
            "young": {"n": 12, "shannon_mean": 3.12, "shannon_sd": 0.31},
            "elderly": {"n": 13, "shannon_mean": 2.84, "shannon_sd": 0.38},
            "centenarian": {"n": 11, "shannon_mean": 2.61, "shannon_sd": 0.42},
        }

        taxa_profiles = {
            "Akkermansia_muciniphila": {"young": 0.021, "elderly": 0.009, "centenarian": 0.004},
            "Bifidobacterium_longum": {"young": 0.028, "elderly": 0.015, "centenarian": 0.010},
            "Faecalibacterium_prausnitzii": {"young": 0.089, "elderly": 0.054, "centenarian": 0.031},
            "Bacteroides_fragilis": {"young": 0.041, "elderly": 0.071, "centenarian": 0.098},
            "Escherichia_coli": {"young": 0.018, "elderly": 0.049, "centenarian": 0.073},
            "Clostridium_perfringens": {"young": 0.003, "elderly": 0.011, "centenarian": 0.025},
            "Ruminococcus_gnavus": {"young": 0.012, "elderly": 0.038, "centenarian": 0.056},
            "Eubacterium_rectale": {"young": 0.077, "elderly": 0.058, "centenarian": 0.034},
            "Roseburia_intestinalis": {"young": 0.065, "elderly": 0.041, "centenarian": 0.022},
            "Prevotella_copri": {"young": 0.052, "elderly": 0.033, "centenarian": 0.019},
        }

        rows = []
        for group, params in groups.items():
            for i in range(params["n"]):
                row = {
                    "sample_id": f"{group}_{i:02d}",
                    "group": group,
                    "age_group": group,
                    "shannon": max(0.5, np.random.normal(params["shannon_mean"], params["shannon_sd"])),
                }
                for taxon, means in taxa_profiles.items():
                    noise = np.random.lognormal(mean=0, sigma=0.3)
                    row[taxon] = max(0.0, means[group] * noise)
                rows.append(row)

        df = pd.DataFrame(rows)
        out_path = os.path.join(output_dir, "Rampelli2015_proxy.csv")
        df.to_csv(out_path, index=False)
        print(f"[Rampelli2015-proxy] Generated {len(df)} samples.")
        return df
    except Exception as exc:
        raise RuntimeError(f"Failed to generate Rampelli proxy dataset: {exc}") from exc


def generate_mediterranean_diet_dataset(
    output_dir: str = "data/raw/diet",
    n_samples: int = 200,
) -> pd.DataFrame:
    """Generate MDS-synthetic dataset based on published scoring guidance."""
    try:
        import numpy as np

        np.random.seed(2024)
        os.makedirs(output_dir, exist_ok=True)

        components = [
            "vegetables",
            "legumes",
            "fruits_nuts",
            "cereals",
            "fish",
            "olive_oil_ratio",
            "dairy_low",
            "meat_low",
            "alcohol_moderate",
        ]

        ages = np.random.randint(40, 101, n_samples)
        sex = np.random.choice(["M", "F"], n_samples)
        base_mds = np.clip(np.random.normal(loc=4.5 + (ages - 40) * 0.025, scale=1.5), 0, 9).astype(int)

        rows = []
        for i in range(n_samples):
            mds = int(base_mds[i])
            row = {"sample_id": f"diet_{i:03d}", "age": int(ages[i]), "sex": sex[i], "mds": mds}
            assigned = np.random.choice(9, size=mds, replace=False) if mds > 0 else []
            for j, comp in enumerate(components):
                row[comp] = 1 if j in assigned else 0
            row["olive_oil_g_day"] = np.random.normal(30 + 8 * row["olive_oil_ratio"], 5)
            row["fish_g_day"] = np.random.normal(40 + 20 * row["fish"], 10)
            row["vegetables_g_day"] = np.random.normal(200 + 80 * row["vegetables"], 40)
            row["red_meat_g_day"] = np.random.normal(100 - 30 * row["meat_low"], 20)
            row["fiber_g_day"] = np.random.normal(18 + 6 * mds / 9, 4)
            rows.append(row)

        df = pd.DataFrame(rows)
        out_path = os.path.join(output_dir, "mediterranean_diet_scores.csv")
        df.to_csv(out_path, index=False)
        print(f"[MDS] Generated {len(df)} profiles. MDS range: {df.mds.min()}-{df.mds.max()}")
        return df
    except Exception as exc:
        raise RuntimeError(f"Failed to generate MDS dataset: {exc}") from exc


def download_kegg_longevity_pathways(output_dir: str = "data/raw/pathways") -> dict:
    """Download gene lists for longevity-associated KEGG pathways."""
    try:
        os.makedirs(output_dir, exist_ok=True)
        pathways = {
            "hsa04213": "Longevity regulating pathway",
            "hsa04150": "mTOR signaling pathway",
            "hsa04068": "FoxO signaling pathway",
            "hsa04152": "AMPK signaling pathway",
            "hsa04020": "Calcium signaling pathway",
            "hsa04210": "Apoptosis",
        }

        all_genes = {}
        for pathway_id, name in pathways.items():
            url = f"https://rest.kegg.jp/get/{pathway_id}"
            resp = requests.get(url, timeout=30)
            resp.raise_for_status()
            text = resp.text
            genes = []
            in_gene = False
            for line in text.split("\n"):
                if line.startswith("GENE"):
                    in_gene = True
                    parts = line.split()
                    if len(parts) >= 3:
                        genes.append(
                            {
                                "entrez_id": parts[1],
                                "symbol": parts[2].rstrip(";"),
                                "description": " ".join(parts[3:]),
                            }
                        )
                elif in_gene and line.startswith(" "):
                    parts = line.strip().split()
                    if len(parts) >= 2:
                        genes.append(
                            {
                                "entrez_id": parts[0],
                                "symbol": parts[1].rstrip(";"),
                                "description": " ".join(parts[2:]),
                            }
                        )
                elif in_gene and not line.startswith(" "):
                    break
            all_genes[pathway_id] = {"name": name, "genes": genes}
            print(f"[KEGG] {pathway_id} ({name}): {len(genes)} genes")

        out_path = os.path.join(output_dir, "kegg_longevity_pathways.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(all_genes, f, indent=2)
        return all_genes
    except Exception as exc:
        raise RuntimeError(f"Failed to download KEGG pathways: {exc}") from exc


def download_pubmed_longevity_abstracts(
    output_dir: str = "data/raw/literature",
    n_papers: int = 500,
) -> pd.DataFrame:
    """Download longevity-focused PubMed abstracts with Entrez."""
    try:
        from Bio import Entrez, Medline

        os.makedirs(output_dir, exist_ok=True)
        Entrez.email = "cla_project@example.com"

        queries = [
            "Calabrian centenarian longevity biomarkers",
            "Mediterranean diet microbiome gut health aging Italy",
            "SIRT1 longevity caloric restriction aging",
            "mTOR FOXO aging longevity pathway",
            "Akkermansia muciniphila aging centenarian",
            "telomere length aging Mediterranean diet",
            "gut microbiome diversity elderly Italian",
            "Bcl-xL apoptosis centenarian aging",
            "AMPK sirtuins caloric restriction lifespan",
            "longevity biomarkers inflammaging Italy Southern",
        ]

        all_records = []
        retmax_each = max(1, n_papers // len(queries))
        for query in queries:
            try:
                handle = Entrez.esearch(db="pubmed", term=query, retmax=retmax_each, usehistory="y")
                record = Entrez.read(handle)
                ids = record.get("IdList", [])
                if not ids:
                    continue
                time.sleep(0.4)
                fetch_handle = Entrez.efetch(db="pubmed", id=",".join(ids), rettype="medline", retmode="text")
                records = list(Medline.parse(fetch_handle))
                for r in records:
                    all_records.append(
                        {
                            "pmid": r.get("PMID", ""),
                            "title": r.get("TI", ""),
                            "abstract": r.get("AB", ""),
                            "authors": r.get("AU", []),
                            "journal": r.get("JT", ""),
                            "year": r.get("DP", ""),
                            "query": query,
                        }
                    )
                time.sleep(0.4)
                print(f"[PubMed] '{query}': {len(records)} abstracts")
            except Exception as inner_exc:
                print(f"[PubMed] Warning for query '{query}': {inner_exc}")

        df = pd.DataFrame(all_records).drop_duplicates(subset=["pmid"])
        if "abstract" in df.columns:
            df = df[df["abstract"].fillna("").str.len() > 100]
        out_path = os.path.join(output_dir, "longevity_abstracts.csv")
        df.to_csv(out_path, index=False)
        print(f"[PubMed] Total unique abstracts: {len(df)}")
        return df
    except Exception as exc:
        raise RuntimeError(f"Failed to download PubMed abstracts: {exc}") from exc


if __name__ == "__main__":
    download_geo_gse81089()
    download_rampelli_microbiome()
    generate_rampelli_proxy("data/raw/microbiome")
    generate_mediterranean_diet_dataset()
    download_kegg_longevity_pathways()
    download_pubmed_longevity_abstracts()
