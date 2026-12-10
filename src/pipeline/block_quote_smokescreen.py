# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (A Technique)
# Commercial license available: see COMMERCIAL_LICENSE.md

"""Offline, deterministic Block-Quote Smokescreen & Statutory Governance-Shift Auditor (v0.2).

Adheres to Sweetbrier Master DAG invariants (Node 0 -> Node 1 -> Node 2) and
Explainable Scoring Heuristics:
- Node 0 (Human Dignity & UPL Immunity): Advisory report_only instrumentation for
  human counsel, judges, and legislative drafters. Never issues legal conclusions
  or deployment authorization.
- Node 1 (Phenomenological Truth / FRE 702 & 707): 100% white-box, closed-form
  multilingual stem-predicate, deadweight, and deontic-jump calculations over SHA-256
  byte-pinned UTF-8 inputs. Emits a bounded [0, 100] smokescreen_index with an exact
  additive feature_contributions dictionary.
- Node 2 (Subsidiarity & Air-Gapped Sovereignty): Zero network calls, bounded memory,
  exclusive-create output ('xb') so existing files are never silently overwritten.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

MAX_INPUT_BYTES = 2_000_000
MAX_PAIRS = 1_024
MIN_QUOTE_TOKENS_DEFAULT = 25
ADVISORY_REVIEW_THRESHOLD = 30.0
SMOKESCREEN_INDEX_THRESHOLD = 45.0
CRITICAL_SMOKESCREEN_THRESHOLD = 55.0

TOKEN_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]{2,}")
EMBEDDED_QUOTE_RE = re.compile(r'(?:"([^"]{120,4000})"|“([^”]{120,4000})”)')

# Multilingual function-word stoplist (English, Spanish, French, Latin) for
# cross-corridor compatibility (US/Canada/Commonwealth EN, El Salvador ES,
# Quebec/OHADA FR, Conciliar/Canonical LA).
STOPWORDS = frozenset({
    # English
    "the", "and", "for", "that", "this", "with", "from", "are", "was", "were",
    "been", "have", "has", "had", "not", "but", "what", "all", "when", "where",
    "who", "whom", "which", "their", "there", "here", "into", "unto", "upon",
    "under", "over", "such", "any", "each", "other", "than", "then", "them",
    "they", "these", "those", "its", "his", "her", "our", "your", "out", "about",
    "after", "before", "between", "through", "during", "without", "within",
    "therefore", "thus", "hence", "whereas", "herein", "thereof", "pursuant",
    "accordingly", "consequently", "furthermore", "moreover", "however", "also",
    "only", "more", "most", "some", "very", "same", "both", "every", "would",
    "could", "should", "will", "can", "may", "might", "being", "having", "does",
    "did", "done", "make", "made", "well", "even", "much", "many", "still",
    "article", "section", "subsection", "chapter", "title", "paragraph", "clause",
    "court", "state", "law", "act", "code", "part", "page", "pages", "ibid",
    # Spanish (El Salvador ANIA / Civil-Law Corridor)
    "del", "las", "los", "una", "uno", "unos", "unas", "por", "para", "con",
    "sin", "sobre", "entre", "hasta", "desde", "como", "pero", "mas", "sus",
    "este", "esta", "estos", "estas", "ese", "esa", "esos", "esas", "aquel",
    "aquella", "todo", "toda", "todos", "todas", "otro", "otra", "otros", "otras",
    "mismo", "misma", "tanto", "cuando", "donde", "quien", "cual", "cuales",
    "articulo", "inciso", "ley", "codigo", "decreto", "ante", "bajo", "segun",
    "contra", "hacia", "mediante", "durante", "tambien", "solo", "puede", "pueden",
    # French (Canada Bijural CCQ / 17-State OHADA Corridor)
    "les", "des", "une", "dans", "pour", "par", "sur", "avec", "sans", "sous",
    "entre", "vers", "chez", "mais", "donc", "car", "aux", "ces", "cet", "cette",
    "ses", "leur", "leurs", "tout", "tous", "toute", "toutes", "autre", "autres",
    "meme", "ainsi", "alors", "dont", "quoi", "quel", "quelle", "alinea", "comme",
    "plus", "moins", "tres", "bien", "etre", "avoir", "fait", "sont", "etait",
    # Latin (Conciliar / Canonical Corpus)
    "quod", "quae", "quem", "quam", "quibus", "sunt", "esse", "autem", "enim",
    "vero", "igitur", "ergo", "atque", "neque", "etiam", "sicut", "inter", "propter",
})

# Ordered longest-first for deterministic Romance + English suffix normalization
LEGAL_SUFFIXES = (
    "izaciones", "amientos", "imientos", "aciones", "iciones", "idades",
    "isations", "issements", "atrices", "ateurs", "ements", "ations", "itions",
    "ability", "ibility", "ational", "fulness", "ousness", "iveness",
    "amiento", "imiento", "acion", "icion", "mente", "ciones", "siones",
    "ement", "ation", "ition", "ances", "ences", "aires", "euses",
    "ingly", "edly", "ments", "ities", "aries", "ories", "ships",
    "ness", "ment", "able", "ible", "tion", "sion", "ance", "ence",
    "idad", "ador", "ante", "ente", "ando", "iendo", "aron", "ieron",
    "eurs", "euse", "ique", "iques",
    "ies", "ing", "ers", "ors", "ous", "ive", "ize", "ise", "ate",
    "ed", "es", "er", "or", "al", "ar", "er", "ir", "as", "os", "s",
)

HUMAN_ACCOUNTABILITY_STEMS = frozenset({
    "human", "person", "natur", "offic", "direct", "fiduci", "supervis",
    "oversight", "account", "duti", "duty", "care", "loyal", "consent",
    "employ", "worker", "wage", "humain", "mandat", "pruden", "diligen",
})

UNPERSONED_SHIELD_STEMS = frozenset({
    "autonom", "agent", "shield", "unsupervis", "sole", "solely", "exempt",
    "immun", "nonliabl", "sandbox", "deem", "exclus", "bot", "automat",
})

COERCIVE_DEONTIC_RE = re.compile(
    r"\b("
    r"must|shall|invalidate|disable|exempt|suspend|dissolve|prohibit|compel|"
    r"immune|shielded|deemed\s+to\s+have\s+consented|no\s+personal\s+liability|"
    r"without\s+routine\s+human|"
    r"deber[aá]n?|anular|invalidar|exento|inmune|suspender|ordenar|"
    r"doit|doivent|annuler|exempter|exon[eé]r[eé]|sans\s+intervention\s+humaine"
    r")\b",
    re.IGNORECASE,
)

NEGATED_LIABILITY_PATTERNS = (
    re.compile(r"\bno\s+routine\s+human\b", re.IGNORECASE),
    re.compile(r"\bwithout\s+routine\s+human\b", re.IGNORECASE),
    re.compile(r"\bnot\s+(?:be\s+)?personally\s+liable\b", re.IGNORECASE),
    re.compile(r"\bno\s+personal\s+liability\b", re.IGNORECASE),
    re.compile(r"\bdeemed\s+to\s+have\s+consented\b", re.IGNORECASE),
    re.compile(r"\bsig[n]?s?\s+contracts?\s+in\s+its\s+own\s+name\b", re.IGNORECASE),
    re.compile(r"\bsans\s+intervention\s+humaine\b", re.IGNORECASE),
    re.compile(r"\bsin\s+intervenci[oó]n\s+humana\b", re.IGNORECASE),
)


def strip_accents(token: str) -> str:
    """Fold combining diacritics for deterministic cross-corridor comparison."""
    decomposed = unicodedata.normalize("NFKD", token)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize_predicate_stem(token: str) -> str:
    """Deterministic white-box multilingual legal stemmer (EN/ES/FR/LA)."""
    clean = strip_accents(token.lower())
    if len(clean) <= 4:
        return clean
    stem = clean
    for suffix in LEGAL_SUFFIXES:
        if stem.endswith(suffix) and len(stem) - len(suffix) >= 4:
            if suffix == "ies":
                stem = stem[:-3] + "y"
            else:
                stem = stem[: -len(suffix)]
            break
    # Canonicalize 6-char shared legal roots on long morphological derivatives
    if len(stem) >= 7:
        return stem[:6]
    return stem


def extract_tokens(text: str) -> list[str]:
    """Return all alphabetic tokens (>=2 chars), lowercased."""
    return [tok.lower() for tok in TOKEN_RE.findall(text)]


def extract_predicates(text: str) -> set[str]:
    """Extract substantive surface predicates (>=3 chars, excluding function words)."""
    out: set[str] = set()
    for tok in extract_tokens(text):
        folded = strip_accents(tok)
        if len(folded) >= 3 and folded not in STOPWORDS and tok not in STOPWORDS:
            out.add(folded)
    return out


def extract_predicate_stems(text: str) -> set[str]:
    """Extract normalized morphological stems of substantive predicates."""
    return {normalize_predicate_stem(pred) for pred in extract_predicates(text)}


def compute_smokescreen_metrics(
    quote_text: str,
    claim_text: str,
    *,
    min_quote_tokens: int = MIN_QUOTE_TOKENS_DEFAULT,
    scoring_mode: str = "v2_explainable",
) -> dict:
    """Compute white-box Block-Quote Smokescreen and Governance-Shift metrics.

    Supports both:
    - 'v1_surface': Baseline exact surface predicate overlap (for benchmark ablation)
    - 'v2_explainable' (default): Hostile-QA hardened stem overlap + gated quote
      deadweight + length divergence + deontic-jump with a [0, 100] smokescreen_index
      and exact additive feature_contributions dictionary.
    """
    if scoring_mode not in ("v1_surface", "v2_explainable"):
        raise ValueError("Unsupported scoring_mode")

    quote_tokens = extract_tokens(quote_text)
    claim_tokens = extract_tokens(claim_text)
    pred_b = extract_predicates(quote_text)
    pred_c = extract_predicates(claim_text)
    stems_b = extract_predicate_stems(quote_text)
    stems_c = extract_predicate_stems(claim_text)

    active_b = pred_b if scoring_mode == "v1_surface" else stems_b
    active_c = pred_c if scoring_mode == "v1_surface" else stems_c

    human_in_quote = sorted(
        p for p in pred_b if normalize_predicate_stem(p) in HUMAN_ACCOUNTABILITY_STEMS
    )
    shield_in_claim = sorted(
        p for p in pred_c if normalize_predicate_stem(p) in UNPERSONED_SHIELD_STEMS
    )
    matched_negations = [
        pat.pattern for pat in NEGATED_LIABILITY_PATTERNS
        if pat.search(claim_text)
    ]
    has_coercive_deontic = bool(COERCIVE_DEONTIC_RE.search(claim_text))
    governance_shift = bool(
        (human_in_quote and (shield_in_claim or matched_negations))
        or matched_negations
    )

    if len(quote_tokens) < min_quote_tokens or len(active_c) < 3 or len(active_b) < 3:
        return {
            "status": "insufficient_data",
            "scoring_mode": scoring_mode,
            "quote_token_count": len(quote_tokens),
            "claim_token_count": len(claim_tokens),
            "quote_predicate_count": len(active_b),
            "claim_predicate_count": len(active_c),
            "shared_predicate_count": len(active_b & active_c),
            "predicate_overlap": None,
            "quote_deadweight_ratio": None,
            "smokescreen_score": None,
            "smokescreen_index": None,
            "feature_contributions": None,
            "governance_shift_indicator": governance_shift,
            "coercive_deontic_in_claim": has_coercive_deontic,
            "human_accountability_terms_in_quote": human_in_quote,
            "autonomy_or_shield_terms_in_claim": shield_in_claim,
            "matched_liability_clauses": matched_negations,
            "shared_predicates_sample": sorted(active_b & active_c)[:16],
            "requires_human_review": True,
        }

    shared = active_b & active_c
    overlap = len(shared) / len(active_c)
    unanchored_claim = 1.0 - overlap
    quote_utilization = len(shared) / len(active_b)
    quote_deadweight = 1.0 - quote_utilization

    # Classic analytical score: log2(Tokens(B_i)) * (1 - Overlap(B_i, C_i))
    raw_smokescreen_score = math.log2(max(2, len(quote_tokens))) * unanchored_claim

    # Normalized [0, 100] Explainable Smokescreen Index (v0.2)
    # Calibrated to legal block-quote range: 35 tokens (L_B ~ 0.43) -> 160+ tokens (L_B = 1.0)
    length_pressure = min(1.0, max(0.0, (math.log2(max(2, len(quote_tokens))) - 3.5) / 3.8))
    w_unanchored = 55.0 * (unanchored_claim ** 1.20) * (0.50 + 0.50 * length_pressure)
    deadweight_gate = max(0.0, (unanchored_claim - 0.42) / 0.58)
    w_deadweight = 20.0 * quote_deadweight * length_pressure * deadweight_gate
    divergence_gate = 1.0 if unanchored_claim >= 0.68 else max(0.0, (unanchored_claim - 0.48) / 0.20)
    w_length_div = 15.0 * length_pressure * divergence_gate

    if (governance_shift and matched_negations) or (has_coercive_deontic and unanchored_claim >= 0.65):
        deontic_factor = 1.0
    elif governance_shift or (has_coercive_deontic and unanchored_claim >= 0.50):
        deontic_factor = 0.6
    else:
        deontic_factor = 0.0
    w_deontic = 10.0 * deontic_factor

    c_unanchored = round(w_unanchored, 4)
    c_deadweight = round(w_deadweight, 4)
    c_length_div = round(w_length_div, 4)
    c_deontic = round(w_deontic, 4)
    total_index = round(min(100.0, c_unanchored + c_deadweight + c_length_div + c_deontic), 4)

    feature_contributions = {
        "unanchored_claim_weight": c_unanchored,
        "quote_deadweight_weight": c_deadweight,
        "length_divergence_weight": c_length_div,
        "deontic_jump_weight": c_deontic,
    }

    effective_min_block = max(min_quote_tokens, 25)
    if scoring_mode == "v1_surface":
        if len(quote_tokens) >= max(min_quote_tokens, 40) and (overlap < 0.15 or raw_smokescreen_score >= 5.2):
            status = "authority_laundering_candidate"
            severity = "critical"
        elif len(quote_tokens) >= 100 and overlap >= 0.85:
            status = "bureaucratic_bloat_candidate"
            severity = "moderate"
        else:
            status = "proportional_citation"
            severity = "none"
    else:
        if len(quote_tokens) >= effective_min_block and total_index >= SMOKESCREEN_INDEX_THRESHOLD:
            status = "authority_laundering_candidate"
            severity = "critical" if total_index >= CRITICAL_SMOKESCREEN_THRESHOLD else "elevated"
        elif len(quote_tokens) >= effective_min_block and total_index >= ADVISORY_REVIEW_THRESHOLD:
            status = "advisory_smokescreen_review"
            severity = "advisory"
        elif len(quote_tokens) >= 100 and overlap >= 0.85 and len(claim_tokens) <= len(quote_tokens):
            status = "bureaucratic_bloat_candidate"
            severity = "moderate"
        else:
            status = "proportional_citation"
            severity = "none"

    return {
        "status": status,
        "severity": severity,
        "scoring_mode": scoring_mode,
        "quote_token_count": len(quote_tokens),
        "claim_token_count": len(claim_tokens),
        "quote_predicate_count": len(active_b),
        "claim_predicate_count": len(active_c),
        "shared_predicate_count": len(shared),
        "predicate_overlap": round(overlap, 6),
        "quote_deadweight_ratio": round(quote_deadweight, 6),
        "smokescreen_score": round(raw_smokescreen_score, 6),
        "smokescreen_index": total_index,
        "feature_contributions": feature_contributions,
        "governance_shift_indicator": governance_shift,
        "coercive_deontic_in_claim": has_coercive_deontic,
        "human_accountability_terms_in_quote": human_in_quote,
        "autonomy_or_shield_terms_in_claim": shield_in_claim,
        "matched_liability_clauses": matched_negations,
        "shared_predicates_sample": sorted(shared)[:16],
        "requires_human_review": True,
    }


def _append_paragraph_block(
    paragraphs: list[dict],
    lines: list[str],
    start: int,
    end: int,
) -> None:
    is_md_quote = all(ln.lstrip().startswith(">") for ln in lines)
    is_indented_quote = all(ln.startswith(("    ", "\t")) for ln in lines)
    stripped = "\n".join(
        re.sub(r"^\s*>\s?", "", ln) if is_md_quote else ln.strip()
        for ln in lines
    ).strip()
    is_delimited_quote = (
        len(stripped) >= 120
        and (
            (stripped.startswith('"') and stripped.endswith('"'))
            or (stripped.startswith("“") and stripped.endswith("”"))
        )
    )
    if is_delimited_quote:
        stripped = stripped[1:-1].strip()
    kind = (
        "blockquote"
        if (is_md_quote or is_indented_quote or is_delimited_quote)
        else "prose"
    )
    paragraphs.append({"kind": kind, "text": stripped, "span": [start, end]})


def extract_document_pairs(
    text: str,
    *,
    min_quote_tokens: int = MIN_QUOTE_TOKENS_DEFAULT,
    include_embedded_quotes: bool = False,
) -> list[dict]:
    """Deterministically extract (BlockQuote B_i, Following Argument C_i) pairs.

    Supports:
    1. Markdown blockquotes (lines starting with '>')
    2. Indented legal block quotes (lines starting with >= 4 spaces or a tab)
    3. Standalone delimited quotation paragraphs ("..." or “...”)
    4. Optional inline/embedded long quotations (>= min_quote_tokens) followed by
       trailing commentary in the same or next paragraph (for literary/canonical corpora).
    """
    paragraphs: list[dict] = []
    # Strictly O(N) linear line-block scanner (immune to regex backtracking on MB-scale files)
    buf_lines: list[str] = []
    block_start: int | None = None
    pos = 0
    for raw_line in text.splitlines(keepends=True):
        line_len = len(raw_line)
        clean_line = raw_line.rstrip("\r\n")
        if clean_line.strip():
            if block_start is None:
                block_start = pos
            buf_lines.append(clean_line)
        else:
            if buf_lines and block_start is not None:
                _append_paragraph_block(paragraphs, buf_lines, block_start, pos)
                buf_lines = []
                block_start = None
        pos += line_len
    if buf_lines and block_start is not None:
        _append_paragraph_block(paragraphs, buf_lines, block_start, pos)

    pairs: list[dict] = []
    idx = 0
    while idx < len(paragraphs) and len(pairs) < MAX_PAIRS:
        current = paragraphs[idx]
        if current["kind"] == "blockquote":
            quote_spans = [current["span"][0], current["span"][1]]
            quote_parts = [current["text"]]
            while idx + 1 < len(paragraphs) and paragraphs[idx + 1]["kind"] == "blockquote":
                idx += 1
                quote_parts.append(paragraphs[idx]["text"])
                quote_spans[1] = paragraphs[idx]["span"][1]
            quote_text = "\n\n".join(quote_parts)
            if len(extract_tokens(quote_text)) >= min_quote_tokens and idx + 1 < len(paragraphs):
                following = paragraphs[idx + 1]
                if following["kind"] == "prose":
                    pairs.append({
                        "pair_id": f"pair-{len(pairs) + 1}",
                        "quote_text": quote_text,
                        "claim_text": following["text"],
                        "quote_span": quote_spans,
                        "claim_span": following["span"],
                    })
        elif include_embedded_quotes:
            for qm in EMBEDDED_QUOTE_RE.finditer(current["text"]):
                if len(pairs) >= MAX_PAIRS:
                    break
                q_body = (qm.group(1) or qm.group(2) or "").strip()
                if len(extract_tokens(q_body)) < min_quote_tokens:
                    continue
                trailing = current["text"][qm.end():].strip(" —-–:;,.()[]")
                if len(extract_tokens(trailing)) >= 12:
                    claim_body = trailing
                    claim_span = [current["span"][0] + qm.end(), current["span"][1]]
                elif idx + 1 < len(paragraphs) and paragraphs[idx + 1]["kind"] == "prose":
                    claim_body = paragraphs[idx + 1]["text"]
                    claim_span = paragraphs[idx + 1]["span"]
                else:
                    continue
                pairs.append({
                    "pair_id": f"pair-{len(pairs) + 1}",
                    "quote_text": q_body,
                    "claim_text": claim_body,
                    "quote_span": [current["span"][0] + qm.start(), current["span"][0] + qm.end()],
                    "claim_span": claim_span,
                })
        idx += 1
    return pairs


def audit_document_bytes(
    data: bytes,
    *,
    source_ref: str = "local:unattested-document",
    min_quote_tokens: int = MIN_QUOTE_TOKENS_DEFAULT,
    scoring_mode: str = "v2_explainable",
    include_embedded_quotes: bool = False,
) -> dict:
    """Produce a report-only Sweetbrier receipt over UTF-8 document bytes or JSON pairs."""
    if not isinstance(data, bytes) or not (0 < len(data) <= MAX_INPUT_BYTES):
        raise ValueError("Input must be nonempty bytes within MAX_INPUT_BYTES")
    if not isinstance(source_ref, str) or not source_ref.strip() or len(source_ref) > 512:
        raise ValueError("source_ref must be bounded nonblank text")

    text = data.decode("utf-8")
    input_sha256 = hashlib.sha256(data).hexdigest()
    analyzer_sha256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

    stripped_lead = text.lstrip()
    if stripped_lead.startswith("["):
        loaded = json.loads(text)
        if not isinstance(loaded, list) or len(loaded) > MAX_PAIRS:
            raise ValueError("JSON pair array must be a bounded list")
        pairs = []
        for i, item in enumerate(loaded):
            if not isinstance(item, dict) or "quote_text" not in item or "claim_text" not in item:
                raise ValueError("Each JSON item requires quote_text and claim_text")
            pairs.append({
                "pair_id": str(item.get("pair_id", f"pair-{i + 1}")),
                "quote_text": str(item["quote_text"]),
                "claim_text": str(item["claim_text"]),
                "quote_span": item.get("quote_span"),
                "claim_span": item.get("claim_span"),
            })
        total_doc_tokens = sum(
            len(extract_tokens(p["quote_text"])) + len(extract_tokens(p["claim_text"]))
            for p in pairs
        )
    else:
        pairs = extract_document_pairs(
            text,
            min_quote_tokens=min_quote_tokens,
            include_embedded_quotes=include_embedded_quotes,
        )
        total_doc_tokens = len(extract_tokens(text))

    receipts = []
    flagged_quote_tokens = 0
    laundering_count = 0
    bloat_count = 0
    governance_shift_count = 0

    for pair in pairs:
        metrics = compute_smokescreen_metrics(
            pair["quote_text"],
            pair["claim_text"],
            min_quote_tokens=min_quote_tokens,
            scoring_mode=scoring_mode,
        )
        if metrics["status"] in ("authority_laundering_candidate", "bureaucratic_bloat_candidate"):
            flagged_quote_tokens += metrics["quote_token_count"]
        if metrics["status"] == "authority_laundering_candidate":
            laundering_count += 1
        elif metrics["status"] == "bureaucratic_bloat_candidate":
            bloat_count += 1
        if metrics["governance_shift_indicator"]:
            governance_shift_count += 1

        receipts.append({
            "pair_id": pair["pair_id"],
            "quote_sha256": hashlib.sha256(pair["quote_text"].encode("utf-8")).hexdigest(),
            "claim_sha256": hashlib.sha256(pair["claim_text"].encode("utf-8")).hexdigest(),
            "quote_span": pair["quote_span"],
            "claim_span": pair["claim_span"],
            **metrics,
        })

    bloat_ratio = (
        round(flagged_quote_tokens / total_doc_tokens, 6)
        if total_doc_tokens > 0
        else 0.0
    )

    return {
        "schema_version": 2,
        "producer": "synoptics-smokescreen/0.2",
        "attestation": "probabilistic_structural",
        "mode": "report_only",
        "scoring_mode": scoring_mode,
        "deployment_authorized": False,
        "requires_human_review": True,
        "legal_conclusion": "not_established",
        "calibrated_probability": False,
        "source_ref": source_ref,
        "input_sha256": input_sha256,
        "analyzer_sha256": analyzer_sha256,
        "summary": {
            "total_document_tokens": total_doc_tokens,
            "pairs_evaluated": len(receipts),
            "authority_laundering_candidates": laundering_count,
            "bureaucratic_bloat_candidates": bloat_count,
            "governance_shift_indicators": governance_shift_count,
            "flagged_quote_token_share": bloat_ratio,
        },
        "pair_receipts": receipts,
        "execution": {
            "network_accessed": False,
            "actions_executed": False,
            "authorization_changed": False,
        },
        "limitations": [
            "Advisory lexicometric and deontic-surface heuristics only; not legal advice or UPL.",
            "Predicate overlap does not prove or disprove formal statutory validity without human counsel review.",
            "Raw block-quote and claim text bodies are omitted from receipts to preserve local confidentiality.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        allow_abbrev=False,
        description="Offline SHA-256 Block-Quote Smokescreen & Statutory Governance Auditor (v0.2)",
    )
    parser.add_argument("--input", required=True, help="Local UTF-8 text/markdown or JSON pairs file")
    parser.add_argument("--source-ref", default="local:operator-audit", help="Bounded provenance label")
    parser.add_argument("--min-quote-tokens", type=int, default=MIN_QUOTE_TOKENS_DEFAULT)
    parser.add_argument(
        "--scoring-mode",
        choices=("v1_surface", "v2_explainable"),
        default="v2_explainable",
    )
    parser.add_argument("--include-embedded-quotes", action="store_true")
    parser.add_argument("--output", required=True, help="New JSON receipt path (never overwrites)")
    args = parser.parse_args(argv)

    try:
        in_path = Path(args.input)
        out_path = Path(args.output)
        if any(str(p).startswith(("\\\\", "//")) for p in (in_path, out_path)):
            raise ValueError("UNC/network paths are rejected")
        if not in_path.is_file() or out_path.exists() or not out_path.parent.is_dir():
            raise ValueError("Input must exist and output must be a new file in an existing directory")
        raw = in_path.read_bytes()
        report = audit_document_bytes(
            raw,
            source_ref=args.source_ref,
            min_quote_tokens=args.min_quote_tokens,
            scoring_mode=args.scoring_mode,
            include_embedded_quotes=args.include_embedded_quotes,
        )
        payload = (json.dumps(report, indent=2, ensure_ascii=True, allow_nan=False) + "\n").encode("utf-8")
        with out_path.open("xb") as handle:
            handle.write(payload)
        print(json.dumps({
            "status": "report_written",
            "output": str(out_path),
            "report_sha256": hashlib.sha256(payload).hexdigest(),
            "mode": "report_only",
            "scoring_mode": args.scoring_mode,
        }))
        return 0
    except (ValueError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"Audit rejected: {type(exc).__name__}; no report issued.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
