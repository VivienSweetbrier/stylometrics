import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import numpy as np

try:
    from langchain_openai import ChatOpenAI
except ImportError:
    ChatOpenAI = None

try:
    from langchain_google_genai import ChatGoogleGenerativeAI
except ImportError:
    ChatGoogleGenerativeAI = None

try:
    from langchain_core.prompts import ChatPromptTemplate
except ImportError:
    ChatPromptTemplate = None

# Support importing both as `semantic_citator.src.nodes` and inside `semantic_citator/` (`src.nodes`)
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.models.anisotropic_debias import debias_anisotropic_cone

try:
    from .schemas import OrchestratorExtraction
    from .tasks import execute_dagitty_task, execute_lean_task, validate_lean_syntax
    from .utils import await_celery_task
    from .state import VerificationState
except ImportError:
    from src.schemas import OrchestratorExtraction
    from src.tasks import execute_dagitty_task, execute_lean_task, validate_lean_syntax
    from src.utils import await_celery_task
    from src.state import VerificationState

try:
    from .numpyro_model import parse_synthesis_payloads, execute_inference
except Exception:
    try:
        from src.numpyro_model import parse_synthesis_payloads, execute_inference
    except Exception:
        parse_synthesis_payloads = None
        execute_inference = None


_NEGATION_TOKENS = frozenset(
    {
        "no",
        "not",
        "never",
        "none",
        "neither",
        "nor",
        "cannot",
        "can't",
        "won't",
        "don't",
        "doesn't",
        "didn't",
        "isn't",
        "aren't",
        "wasn't",
        "weren't",
        "without",
        "contradicts",
        "refutes",
        "denies",
        "false",
        "unlikely",
    }
)


def _split_context_spans(text: str) -> List[str]:
    if not text or not text.strip():
        return []
    parts = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if s.strip()]
    return parts if parts else [text.strip()]


def _hash_embed_spans_384(spans: List[str], dim: int = 384) -> np.ndarray:
    """
    Deterministic zero-network 384-D signed feature-hashing word & bigram embedding
    used when precomputed or SentenceTransformer embeddings are not supplied.
    """
    mat = np.zeros((len(spans), dim), dtype=np.float64)
    for row_idx, span in enumerate(spans):
        tokens = re.findall(r"[a-zA-Z0-9']+", span.lower())
        if not tokens:
            continue
        features = list(tokens) + [f"{a}_{b}" for a, b in zip(tokens, tokens[1:])]
        for feat in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            val = int.from_bytes(digest, "little")
            bucket = val % dim
            sign = 1.0 if ((val >> 63) & 1) == 0 else -1.0
            mat[row_idx, bucket] += sign
        norm = float(np.linalg.norm(mat[row_idx]))
        if norm > 0.0:
            mat[row_idx] /= norm
    return mat


def _polarity_score(text: str) -> float:
    tokens = re.findall(r"[a-zA-Z']+", text.lower())
    if not tokens:
        return 0.0
    neg_count = sum(1 for t in tokens if t in _NEGATION_TOKENS)
    return float(neg_count) / float(len(tokens))


def compute_semantic_divergence(
    source_text: str,
    destination_text: str,
    *,
    source_embeddings: Optional[np.ndarray] = None,
    destination_embeddings: Optional[np.ndarray] = None,
    embed_fn: Optional[Callable[[List[str]], np.ndarray]] = None,
    debias_cone: bool = True,
    debias_num_pcs: int = 2,
) -> Dict[str, Any]:
    """
    Compute real cosine distance, within-window semantic variance, and negation polarity delta
    between source and destination quotation contexts, with optional Bridge 2 384-D
    `debias_anisotropic_cone` (`AllButTheTopGramHook` compatible).
    """
    src_spans = _split_context_spans(source_text)
    dst_spans = _split_context_spans(destination_text)

    if source_embeddings is not None and destination_embeddings is not None:
        src_mat = np.atleast_2d(np.asarray(source_embeddings, dtype=np.float64))
        dst_mat = np.atleast_2d(np.asarray(destination_embeddings, dtype=np.float64))
        embedding_backend = "precomputed"
    elif src_spans and dst_spans:
        all_spans = src_spans + dst_spans
        if embed_fn is not None:
            all_vecs = np.atleast_2d(np.asarray(embed_fn(all_spans), dtype=np.float64))
            embedding_backend = "custom_encoder"
        else:
            all_vecs = _hash_embed_spans_384(all_spans, dim=384)
            embedding_backend = "deterministic_hash_384d"
        src_mat = all_vecs[: len(src_spans)]
        dst_mat = all_vecs[len(src_spans) :]
    else:
        return {
            "cosine_distance": 1.0,
            "raw_cosine_distance": 1.0,
            "polarity_delta": 0.0,
            "source_variance": 0.0,
            "destination_variance": 0.0,
            "cone_debiased": False,
            "embedding_backend": "empty",
        }

    def _mean_unit(mat: np.ndarray) -> np.ndarray:
        m = mat.mean(axis=0)
        n = float(np.linalg.norm(m))
        return m / n if n > 1e-12 else m

    raw_src_vec = _mean_unit(src_mat)
    raw_dst_vec = _mean_unit(dst_mat)
    raw_cos = float(np.clip(np.dot(raw_src_vec, raw_dst_vec), -1.0, 1.0))
    raw_cosine_distance = float(max(0.0, min(2.0, 1.0 - raw_cos)))

    # Apply Bridge 2 All-but-the-Top anisotropic cone debiasing when >= 3 spans are present
    combined = np.vstack([src_mat, dst_mat])
    cone_debiased = False
    cone_stats: Optional[Dict[str, Any]] = None
    if debias_cone and combined.shape[0] >= 3:
        debiased_all, cone_stats = debias_anisotropic_cone(combined, num_pcs=debias_num_pcs)
        src_use = debiased_all[: src_mat.shape[0]]
        dst_use = debiased_all[src_mat.shape[0] :]
        cone_debiased = True
    else:
        src_use = src_mat
        dst_use = dst_mat

    src_mean_raw = src_use.mean(axis=0)
    dst_mean_raw = dst_use.mean(axis=0)
    src_norm = float(np.linalg.norm(src_mean_raw))
    dst_norm = float(np.linalg.norm(dst_mean_raw))
    if src_norm <= 1e-6 and dst_norm <= 1e-6:
        # Both sides share the exact global centroid (e.g. identical span sets) -> fall back to raw distance
        cosine_distance = raw_cosine_distance
    elif src_norm <= 1e-6 or dst_norm <= 1e-6:
        cosine_distance = raw_cosine_distance
    else:
        cos_sim = float(
            np.clip(np.dot(src_mean_raw / src_norm, dst_mean_raw / dst_norm), -1.0, 1.0)
        )
        cosine_distance = float(max(0.0, min(2.0, 1.0 - cos_sim)))

    def _span_variance(mat: np.ndarray) -> float:
        if mat.shape[0] <= 1:
            return 0.0
        centroid = mat.mean(axis=0, keepdims=True)
        diffs = mat - centroid
        return float(np.mean(np.sum(diffs * diffs, axis=1)))

    polarity_delta = float(abs(_polarity_score(destination_text) - _polarity_score(source_text)))

    result: Dict[str, Any] = {
        "cosine_distance": round(cosine_distance, 6),
        "raw_cosine_distance": round(raw_cosine_distance, 6),
        "polarity_delta": round(polarity_delta, 6),
        "source_variance": round(_span_variance(src_use), 6),
        "destination_variance": round(_span_variance(dst_use), 6),
        "cone_debiased": cone_debiased,
        "embedding_backend": embedding_backend,
    }
    if cone_stats is not None:
        result["cone_raw_mean_cosine"] = round(float(cone_stats["raw_mean_cosine"]), 6)
        result["cone_debiased_mean_cosine"] = round(float(cone_stats["debiased_mean_cosine"]), 6)
    return result


def _build_default_llm():
    if ChatOpenAI is not None and os.getenv("OPENAI_API_KEY"):
        return ChatOpenAI(
            model=os.getenv("OPENAI_MODEL", "gpt-4o"),
            temperature=0.0,
            api_key=os.environ["OPENAI_API_KEY"],
        )
    if ChatGoogleGenerativeAI is not None and os.getenv("GOOGLE_API_KEY"):
        return ChatGoogleGenerativeAI(
            model=os.getenv("GOOGLE_MODEL", "gemini-2.0-flash"),
            temperature=0.0,
            google_api_key=os.environ["GOOGLE_API_KEY"],
        )
    if ChatOpenAI is not None:
        return ChatOpenAI(
            model=os.getenv("OPENAI_MODEL", "gpt-4o"),
            temperature=0.0,
            api_key=os.getenv("OPENAI_API_KEY", ""),
        )
    raise RuntimeError(
        "No LLM provider installed. Install `langchain-openai` or `langchain-google-genai` "
        "and configure OPENAI_API_KEY or GOOGLE_API_KEY."
    )


async def ingestion_node(state: VerificationState):
    """
    Invokes the configured LLM with structured output to populate the OrchestratorExtraction schema.
    """
    if ChatPromptTemplate is None:
        raise RuntimeError("langchain-core is required for ingestion_node.")

    llm = _build_default_llm()
    structured_llm = llm.with_structured_output(OrchestratorExtraction)

    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a deterministic logic and linguistics parser. Extract the formal propositions and causal graphs from the provided source and citing text. You must output perfectly valid JSON matching the schema."),
        ("user", "Quote ID: {quote_id}\n\nSource Text: {raw_source_text}\n\nCiting Text: {raw_citing_text}")
    ])

    chain = prompt | structured_llm

    extraction = await chain.ainvoke({
        "quote_id": state["quote_id"],
        "raw_source_text": state.get("raw_source_text", ""),
        "raw_citing_text": state.get("raw_citing_text", "")
    })

    return {"extraction": extraction.model_dump()}


async def semantic_node(state: VerificationState):
    extr = state.get("extraction") or {}
    source_text = extr.get("source_context_window") or state.get("raw_source_text", "")
    destination_text = extr.get("destination_context_window") or state.get("raw_citing_text", "")
    evaluation = compute_semantic_divergence(
        source_text,
        destination_text,
        source_embeddings=state.get("source_embeddings"),
        destination_embeddings=state.get("destination_embeddings"),
        debias_cone=bool(state.get("debias_cone", True)),
        debias_num_pcs=int(state.get("debias_num_pcs", 2)),
    )
    return {"semantic_evaluation": evaluation}


async def causal_node(state: VerificationState):
    extr = state["extraction"]
    payload = json.dumps({
        "source": extr["source_causal_triples"],
        "destination": extr["destination_causal_triples"]
    })

    celery_job = execute_dagitty_task.delay(payload)
    causal_output = await await_celery_task(celery_job)

    return {"causal_evaluation": causal_output}


def assemble_lean_verification_script(extraction: Dict[str, Any]) -> str:
    """Join extracted Lean 4 axioms and destination theorem with real newlines and validate safety."""
    axioms = extraction.get("source_axioms_lean_syntax") or []
    theorem = extraction.get("destination_theorem_lean_syntax") or ""
    parts = [str(a) for a in axioms if str(a).strip()]
    if str(theorem).strip():
        parts.append(str(theorem))
    lean_code = "\n".join(parts) + "\n"
    return validate_lean_syntax(lean_code)


async def formal_node(state: VerificationState):
    extr = state["extraction"]
    lean_code = assemble_lean_verification_script(extr)

    celery_job = execute_lean_task.delay(lean_code)
    formal_output = await await_celery_task(celery_job)

    return {"formal_evaluation": formal_output}


async def synthesis_node(state: VerificationState):
    synthesis_payload = [{
        "quote_id": state["quote_id"],
        "orchestrator_metadata": {"structural_edit_count": state["extraction"]["structural_edit_count"]},
        "semantic_evaluation": state["semantic_evaluation"],
        "causal_evaluation": state["causal_evaluation"],
        "formal_evaluation": state["formal_evaluation"]
    }]

    if parse_synthesis_payloads is not None and execute_inference is not None:
        parsed_data = parse_synthesis_payloads(synthesis_payload)
        posterior_samples = execute_inference(parsed_data, num_docs=1, num_samples=500, num_warmup=200)
        alpha = np.asarray(posterior_samples["alpha"])[:, 0]
        beta_s = np.asarray(posterior_samples["beta_S"])
        beta_c = np.asarray(posterior_samples["beta_C"])
        beta_f = np.asarray(posterior_samples["beta_F"])
        beta_e = np.asarray(posterior_samples["beta_E"])
        beta_sc = np.asarray(posterior_samples["beta_SC"])
        cos_d = float(np.asarray(parsed_data["cosine_distance"])[0])
        edit_d = float(np.asarray(parsed_data["topological_edit_distance"])[0])
        contra = float(np.asarray(parsed_data["logical_contradiction"])[0])
        struct_e = float(np.asarray(parsed_data["structural_edit_count"])[0])
        logits = (
            alpha
            + beta_s * cos_d
            + beta_c * edit_d
            + beta_f * contra
            + beta_e * struct_e
            + beta_sc * (cos_d * edit_d)
        )
        probs = 1.0 / (1.0 + np.exp(-np.clip(logits, -40.0, 40.0)))
        mean_p = float(np.mean(probs))
        ci_lo, ci_hi = [float(x) for x in np.percentile(probs, [2.5, 97.5])]
        return {
            "posterior_misuse_probability": round(mean_p, 4),
            "credible_interval": [round(ci_lo, 4), round(ci_hi, 4)],
        }

    # Deterministic logistic fallback when JAX/NumPyro are not installed
    sem = state.get("semantic_evaluation") or {}
    caus = state.get("causal_evaluation") or {}
    form = state.get("formal_evaluation") or {}
    cos_d = float(sem.get("cosine_distance", 0.0))
    edit_d = max(0.0, float(caus.get("topological_edit_distance", 0.0)))
    contra = 1.0 if form.get("logical_contradiction", False) else 0.0
    struct_e = float((state.get("extraction") or {}).get("structural_edit_count", 0))
    logit = -1.0 + 1.5 * cos_d + 0.5 * edit_d + 2.5 * contra + 0.5 * struct_e
    prob = 1.0 / (1.0 + math.exp(-max(-40.0, min(40.0, logit))))
    return {
        "posterior_misuse_probability": round(prob, 4),
        "credible_interval": [round(max(0.0, prob - 0.1), 4), round(min(1.0, prob + 0.1), 4)],
    }
