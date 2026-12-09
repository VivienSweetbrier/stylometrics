# SPDX-License-Identifier: AGPL-3.0-or-later
"""
PURE-NUMPY 384-D ANISOTROPIC CONE DEBIASING HOOK (`src.models.anisotropic_debias`)
Bridge 2 (DarkSnail `AllButTheTopGramHook` CC0-1.0 -> `stylometrics` AGPL-3.0-or-later)

Implements Proposition 5.1 All-but-the-Top anisotropic cone debiasing (Mu & Viswanath 2018;
compatible with `darksnail.hooks.AllButTheTopGramHook.debias_anisotropic_cone` and
`darksnail.debias.debias_anisotropic_cone_np`) in zero-torch pure NumPy:
  1. Subtracts the corpus/batch mean vector mu.
  2. Extracts and removes the top `num_pcs` anisotropic principal directions via
     deterministic power iteration (seeded from the highest-energy centered row).
  3. Projects onto the unit sphere S^{d-1}.

Works natively on 384-D MiniLM (`all-MiniLM-L6-v2` / `paraphrase-multilingual-MiniLM-L12-v2`)
and arbitrary `(N, D)` or `(B, N, D)` embedding matrices with zero PyTorch dependency.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple
import numpy as np


def _mean_off_diagonal_cosine(x: np.ndarray, eps: float = 1e-8) -> float:
    n = x.shape[0]
    if n <= 1:
        return 0.0
    norms = np.linalg.norm(x, axis=-1, keepdims=True)
    x_unit = x / np.maximum(norms, eps)
    sim = x_unit @ x_unit.T
    mask = ~np.eye(n, dtype=bool)
    return float(sim[mask].mean())


def fit_anisotropic_cone(
    embeddings: np.ndarray,
    num_pcs: int = 2,
    power_iter_steps: int = 8,
    eps: float = 1e-8,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Fit mean vector `mu` of shape `(D,)` and top `k` orthonormal anisotropic principal
    components `pcs` of shape `(k, D)` via deterministic power iteration.
    """
    arr = np.asarray(embeddings, dtype=np.float64)
    if arr.ndim != 2:
        raise ValueError(f"Expected 2D embeddings (N, D), got shape {arr.shape}")
    n, d = arr.shape
    if n == 0:
        return np.zeros((d,), dtype=np.float64), np.zeros((0, d), dtype=np.float64)

    mu = arr.mean(axis=0)
    centered = arr - mu[None, :]
    k = max(0, min(int(num_pcs), max(0, n - 1), d))
    steps = max(4, int(power_iter_steps))

    pcs: List[np.ndarray] = []
    work = centered.copy()
    if n >= 3 and k > 0:
        for _ in range(k):
            row_norms = np.linalg.norm(work, axis=-1)
            max_idx = int(np.argmax(row_norms))
            if float(row_norms[max_idx]) <= eps:
                break
            v = work[max_idx] / (float(row_norms[max_idx]) + eps)
            for _ in range(steps):
                v_next = work.T @ (work @ v)
                v_norm = float(np.linalg.norm(v_next))
                if v_norm <= eps:
                    break
                v = v_next / v_norm
            work = work - np.outer(work @ v, v)
            pcs.append(v)

    pcs_arr = np.stack(pcs, axis=0) if pcs else np.zeros((0, d), dtype=np.float64)
    return mu, pcs_arr


def transform_anisotropic_cone(
    embeddings: np.ndarray,
    mean: np.ndarray,
    principal_components: np.ndarray,
    eps: float = 1e-8,
) -> np.ndarray:
    """Apply previously fitted `(mean, principal_components)` debiasing and project to S^{d-1}."""
    arr = np.asarray(embeddings, dtype=np.float64)
    was_1d = arr.ndim == 1
    if was_1d:
        arr = arr[None, :]
    centered = arr - np.asarray(mean, dtype=np.float64)[None, :]
    pcs = np.asarray(principal_components, dtype=np.float64)
    if pcs.size > 0 and pcs.shape[0] > 0:
        centered = centered - (centered @ pcs.T) @ pcs
    norms = np.linalg.norm(centered, axis=-1, keepdims=True)
    sphere = centered / (norms + eps)
    return sphere[0] if was_1d else sphere


def debias_anisotropic_cone(
    embeddings: np.ndarray,
    num_pcs: int = 2,
    power_iter_steps: int = 8,
    eps: float = 1e-8,
    prefer_darksnail: bool = True,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    Pure-NumPy All-but-the-Top anisotropic cone debiasing (`AllButTheTopGramHook` compatible).

    Accepts `(N, D)` or `(B, N, D)` embeddings (e.g., 384-D MiniLM vectors) and returns
    `(debiased_unit_embeddings, stats_dict)` with unit-sphere outputs in float32/float64
    matching the input floating dtype.
    """
    arr = np.asarray(embeddings)
    out_dtype = arr.dtype if np.issubdtype(arr.dtype, np.floating) else np.float32

    if prefer_darksnail and arr.ndim == 2:
        try:
            from darksnail.debias import debias_anisotropic_cone_np  # type: ignore

            res = debias_anisotropic_cone_np(arr, num_pcs=num_pcs)
            if isinstance(res, tuple) and len(res) == 2 and isinstance(res[1], dict):
                debiased_ext, ext_stats = res
                stats_copy = dict(ext_stats)
                stats_copy.setdefault("backend", "darksnail.debias")
                return np.asarray(debiased_ext, dtype=out_dtype), stats_copy
        except Exception:
            pass

    if arr.ndim == 2:
        batches = arr[None, :, :]
        is_2d = True
    elif arr.ndim == 3:
        batches = arr
        is_2d = False
    else:
        raise ValueError(f"Expected 2D (N, D) or 3D (B, N, D) embeddings, got shape {arr.shape}")

    b_count, _, d = batches.shape
    raw_cos_list: List[float] = []
    debiased_cos_list: List[float] = []
    out_batches: List[np.ndarray] = []
    pcs_batches: List[np.ndarray] = []
    means_batches: List[np.ndarray] = []

    for b in range(b_count):
        h_tok = np.asarray(batches[b], dtype=np.float64)
        raw_cos_list.append(_mean_off_diagonal_cosine(h_tok, eps=eps))
        mu, pcs = fit_anisotropic_cone(
            h_tok, num_pcs=num_pcs, power_iter_steps=power_iter_steps, eps=eps
        )
        h_sphere = transform_anisotropic_cone(h_tok, mu, pcs, eps=eps)
        debiased_cos_list.append(_mean_off_diagonal_cosine(h_sphere, eps=eps))
        out_batches.append(h_sphere)
        means_batches.append(mu)
        pcs_batches.append(pcs if pcs.shape[0] > 0 else np.zeros((1, d), dtype=np.float64))

    h_sphere_all = np.stack(out_batches, axis=0)
    sphere_norms = np.linalg.norm(h_sphere_all, axis=-1)
    nonzero_mask = sphere_norms > eps
    unit_sphere_err = (
        float(np.abs(sphere_norms[nonzero_mask] - 1.0).max()) if np.any(nonzero_mask) else 0.0
    )
    mean_vec_norm = float(np.linalg.norm(h_sphere_all.mean(axis=1), axis=-1).mean())

    stats: Dict[str, Any] = {
        "raw_mean_cosine": float(sum(raw_cos_list) / max(1, len(raw_cos_list))),
        "debiased_mean_cosine": float(sum(debiased_cos_list) / max(1, len(debiased_cos_list))),
        "unit_sphere_norm_error": unit_sphere_err,
        "debiased_centroid_norm": mean_vec_norm,
        "mean": means_batches[0] if is_2d else np.stack(means_batches, axis=0),
        "principal_components": pcs_batches[0] if is_2d else np.stack(pcs_batches, axis=0),
        "num_pcs_requested": int(num_pcs),
        "backend": "numpy_all_but_the_top",
    }
    result = h_sphere_all[0] if is_2d else h_sphere_all
    return result.astype(out_dtype, copy=False), stats
