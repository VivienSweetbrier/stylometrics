import pandas as pd
import numpy as np

try:
    from sklearn.cluster import HDBSCAN
except ImportError:
    HDBSCAN = None

try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    SentenceTransformer = None

from src.models.anisotropic_debias import (
    debias_anisotropic_cone,
    fit_anisotropic_cone,
    transform_anisotropic_cone,
)


def _reduce_embeddings_np(embeddings: np.ndarray, n_components: int) -> np.ndarray:
    arr = np.asarray(embeddings, dtype=np.float64)
    k = max(1, min(int(n_components), arr.shape[0], arr.shape[1]))
    centered = arr - arr.mean(axis=0, keepdims=True)
    _, _, vt = np.linalg.svd(centered, full_matrices=False)
    coords = centered @ vt[:k].T
    if coords.shape[1] < n_components:
        pad = np.zeros((coords.shape[0], n_components - coords.shape[1]), dtype=np.float64)
        coords = np.hstack([coords, pad])
    return coords


class ThreatClusteringEngine:
    def __init__(
        self,
        model_name='all-MiniLM-L6-v2',
        min_cluster_size=3,
        *,
        debias_cone: bool = True,
        debias_num_pcs: int = 2,
        model=None,
    ):
        """
        Initializes the clustering engine.
        Using a lightweight sentence transformer (384-D) for fast semantic embeddings,
        with optional Bridge 2 All-but-the-Top anisotropic cone debiasing.
        """
        if model is not None:
            self.model = model
        elif SentenceTransformer is not None:
            self.model = SentenceTransformer(model_name)
        else:
            raise ImportError(
                "sentence-transformers is required unless a custom `model` encoder is provided."
            )
        self.min_cluster_size = min_cluster_size
        self.debias_cone = bool(debias_cone)
        self.debias_num_pcs = int(debias_num_pcs)
        self.last_cone_stats = None
        self.clusterer = (
            HDBSCAN(
                min_cluster_size=self.min_cluster_size,
                metric='euclidean',
                cluster_selection_method='eom',
            )
            if HDBSCAN is not None
            else None
        )

    def cluster_documents(self, documents):
        """
        Takes a list of document dicts (must contain 'id' and 'text').
        Returns a DataFrame with clustering results.
        """
        if not documents:
            return pd.DataFrame()
            
        texts = [doc['text'] for doc in documents]
        ids = [doc['id'] for doc in documents]
        
        # 1. Generate Embeddings in safe batches to prevent GPU/RAM OOM
        embeddings = np.asarray(
            self.model.encode(texts, batch_size=32, show_progress_bar=False),
            dtype=np.float64,
        )

        # 1.25. Bridge 2 optional 384-D All-but-the-Top anisotropic cone debiasing
        if self.debias_cone and len(embeddings) >= 3:
            embeddings, self.last_cone_stats = debias_anisotropic_cone(
                embeddings, num_pcs=self.debias_num_pcs
            )
        else:
            self.last_cone_stats = None
        
        # 1.5. Dimensionality Reduction (UMAP or PCA/SVD fallback)
        try:
            import umap
            reducer = umap.UMAP(n_components=min(5, len(embeddings) - 1) if len(embeddings) > 2 else 2, random_state=42)
            reduced_embeddings = reducer.fit_transform(embeddings)
        except Exception:
            try:
                from sklearn.decomposition import PCA
                reducer = PCA(n_components=min(5, len(embeddings), embeddings.shape[1]))
                reduced_embeddings = reducer.fit_transform(embeddings)
            except ImportError:
                reduced_embeddings = _reduce_embeddings_np(embeddings, min(5, len(embeddings)))

        # 2. Perform HDBSCAN Clustering (with fallback when sklearn is absent)
        if self.clusterer is not None:
            cluster_labels = self.clusterer.fit_predict(reduced_embeddings)
            probabilities = self.clusterer.probabilities_
        else:
            cluster_labels = np.zeros(len(documents), dtype=int)
            probabilities = np.ones(len(documents), dtype=float)
        
        # 3. Format Results
        results = []
        for i in range(len(documents)):
            res = {
                "id": ids[i],
                "text": texts[i][:200] + "..." if len(texts[i]) > 200 else texts[i], # Snippet for UI
                "cluster_id": cluster_labels[i],
                "confidence": probabilities[i],
            }
            # Append any extra metadata from original docs
            for k, v in documents[i].items():
                if k not in res and k != 'text':
                    res[k] = v
            results.append(res)
            
        df = pd.DataFrame(results)
        
        # Sort so clusters are grouped, with noise (-1) at the end
        df = df.sort_values(by=['cluster_id', 'confidence'], ascending=[False, False])
        
        return df

    def get_cluster_summaries(self, df):
        """
        Generate summary stats for the clusters.
        """
        if df.empty:
            return {}
            
        summary = {}
        for cluster_id, group in df.groupby('cluster_id'):
            if cluster_id == -1:
                label = "Unassigned / Noise"
            else:
                label = f"Actor Group {cluster_id}"
                
            summary[label] = {
                "cluster_id": cluster_id,
                "count": len(group),
                "avg_confidence": group['confidence'].mean()
            }
        return summary

    def detect_stylometric_anomaly(self, baseline_docs, suspect_text):
        """
        Compare a suspect text against a baseline of verified emails using semantic/stylometric embeddings.
        Returns a mock UI-ready structure containing the data frame and intel brief.
        """
        baseline_texts = [doc['text'] for doc in baseline_docs]
        baseline_ids = [doc['id'] for doc in baseline_docs]
        
        # Get embeddings
        all_texts = baseline_texts + [suspect_text]
        embeddings = np.asarray(
            self.model.encode(all_texts, batch_size=32, show_progress_bar=False),
            dtype=np.float64,
        )
        
        baseline_embeddings = embeddings[:-1]
        suspect_embedding = embeddings[-1]

        # Optional Bridge 2 anisotropic cone debiasing (fit strictly on baseline to avoid leakage)
        cone_debiased = False
        if self.debias_cone and len(baseline_embeddings) >= 3:
            mu, pcs = fit_anisotropic_cone(baseline_embeddings, num_pcs=self.debias_num_pcs)
            baseline_embeddings = transform_anisotropic_cone(baseline_embeddings, mu, pcs)
            suspect_embedding = transform_anisotropic_cone(suspect_embedding, mu, pcs)
            embeddings = np.vstack([baseline_embeddings, suspect_embedding[None, :]])
            cone_debiased = True
        
        # Calculate centroid of baseline
        centroid = np.mean(baseline_embeddings, axis=0)
        
        # Calculate cosine similarity between suspect and baseline centroid
        from numpy.linalg import norm
        denom = max(float(norm(suspect_embedding) * norm(centroid)), 1e-12)
        cosine_sim = float(np.clip(np.dot(suspect_embedding, centroid) / denom, -1.0, 1.0))
        divergence_score = (1.0 - cosine_sim) * 100.0 # Convert to percentage divergence
        
        # Calculate 2D coordinates for UI graphing (UMAP/PCA/SVD fallback)
        try:
            import umap
            reducer = umap.UMAP(n_components=2, random_state=42)
            coords_2d = reducer.fit_transform(embeddings)
        except Exception:
            try:
                from sklearn.decomposition import PCA
                reducer = PCA(n_components=min(2, len(embeddings), embeddings.shape[1]))
                coords_2d = reducer.fit_transform(embeddings)
                if coords_2d.shape[1] < 2:
                    coords_2d = np.hstack([coords_2d, np.zeros((len(coords_2d), 2 - coords_2d.shape[1]))])
            except ImportError:
                coords_2d = _reduce_embeddings_np(embeddings, 2)
        
        results = []
        for i in range(len(baseline_docs)):
            results.append({
                'id': baseline_ids[i],
                'type': 'Verified Baseline',
                'x': float(coords_2d[i][0]),
                'y': float(coords_2d[i][1])
            })
            
        results.append({
            'id': 'Suspect Email',
            'type': 'Suspect Email',
            'x': float(coords_2d[-1][0]),
            'y': float(coords_2d[-1][1])
        })
        
        df_results = pd.DataFrame(results)
        
        # If divergence is > 15%, flag as fraud for the demo
        is_fraud = divergence_score > 15.0
        
        intel_briefs = {
            'anomaly_score': float(divergence_score),
            'is_fraud': bool(is_fraud),
            'suspect_text': suspect_text,
            'cone_debiased': cone_debiased,
        }
        
        return df_results, intel_briefs
