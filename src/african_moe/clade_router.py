# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (A Technique)
# Commercial license available: see COMMERCIAL_LICENSE.md

"""Seat #2 (Hermes / hermes): L2-Medoid UPGMA Clade Router & Code-Switching Fork-and-Flush.

Zero-GPU, pure-CPU phylogenetic routing inspired by:
- src/pipeline/node_phylogenetic_tree.py (L2-normalized medoid selection + UPGMA cladogram)
- @DimitrisPapail Fork-and-Flush + @d_g_clark Cavity Lyapunov stability diagnostic

Routes monolingual queries to a single 250M–1B micro-expert in O(K), while detecting
mid-sentence code-switching (e.g., Naija Pidgin + Yorùbá, English/Sheng + Kiswahili)
via sliding-window clade divergence (λ_max < 0) and spawning T=2 flushed span specs.
"""

from __future__ import annotations

import dataclasses
import hashlib
import math
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from .sovereign_intake import KHOISAN_CLICKS, canonicalize_tonal_nfc

VECTOR_DIM = 256


def _l2_normalize(vec: List[float]) -> List[float]:
    norm = math.sqrt(sum(x * x for x in vec))
    if norm <= 1e-12:
        return [0.0] * len(vec)
    return [x / norm for x in vec]


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return max(-1.0, min(1.0, dot))


def _cosine_distance(a: List[float], b: List[float]) -> float:
    return max(0.0, min(2.0, 1.0 - _cosine_similarity(a, b)))


def embed_orthographic_morphemes(text: str, dim: int = VECTOR_DIM) -> List[float]:
    """Deterministic CPU feature projection capturing script, tones, clicks, and char n-grams."""
    locked = canonicalize_tonal_nfc(text).lower()
    vec = [0.0] * dim

    def bump(feature_key: str, weight: float = 1.0) -> None:
        digest = hashlib.blake2b(feature_key.encode("utf-8"), digest_size=4).digest()
        idx = int.from_bytes(digest, "little") % dim
        sign = 1.0 if (digest[0] & 1) == 0 else -1.0
        vec[idx] += sign * weight

    # 1. Explicit structural script & phonological cues (high-signal orthogonal channels)
    for ch in locked:
        cp = ord(ch)
        if 0x1200 <= cp <= 0x137F:
            bump("SCRIPT:GEEZ_FIDAL", 3.5)
        elif 0x07C0 <= cp <= 0x07FF:
            bump("SCRIPT:NKO", 3.5)
        elif 0x1E900 <= cp <= 0x1E95F:
            bump("SCRIPT:ADLAM", 3.5)
        elif ch in KHOISAN_CLICKS:
            bump(f"PHON:CLICK:{ch}", 4.5)
        elif ch in ("ẹ", "ọ", "ṣ"):
            bump(f"PHON:YORUBA_SUBDOT:{ch}", 4.0)
        elif unicodedata.category(ch).startswith("M") or ch in ("á", "à", "é", "è", "í", "ì", "ó", "ò", "ú", "ù"):
            bump("PHON:TONAL_DIACRITIC", 1.8)

    # Check NFD decomposed marks as additional tonal cue
    nfd = unicodedata.normalize("NFD", locked)
    for ch in nfd:
        if ord(ch) == 0x0323:  # combining dot below (Yorùbá / Igbo)
            bump("PHON:UNDERDOT", 3.0)
        elif ord(ch) in (0x0300, 0x0301):  # grave / acute tone
            bump(f"PHON:TONE:{ord(ch)}", 1.5)

    # 2. Word-level & character 2/3-gram projections
    words = re.findall(r"[\w\u0300-\u036f\u01c0-\u01c4']+", locked, flags=re.UNICODE)
    for w in words:
        bump(f"WORD:{w}", 2.2)
        if len(w) >= 4:
            bump(f"PFX2:{w[:2]}", 0.9)
            bump(f"PFX3:{w[:3]}", 1.1)
            bump(f"SFX2:{w[-2:]}", 0.8)
        padded = f"<{w}>"
        for n in (2, 3):
            for i in range(max(0, len(padded) - n + 1)):
                bump(f"G{n}:{padded[i:i+n]}", 0.6)

    return _l2_normalize(vec)


def compute_medoid(vectors: List[List[float]]) -> List[float]:
    """Select the L2-normalized exemplar closest to the mean (prevents vector cancellation)."""
    if not vectors:
        raise ValueError("vectors must be non-empty")
    dim = len(vectors[0])
    mean_vec = [sum(v[d] for v in vectors) / len(vectors) for d in range(dim)]
    best_idx = 0
    best_dist = float("inf")
    for idx, v in enumerate(vectors):
        dist = math.sqrt(sum((v[d] - mean_vec[d]) ** 2 for d in range(dim)))
        if dist < best_dist:
            best_dist = dist
            best_idx = idx
    return _l2_normalize(vectors[best_idx])


@dataclasses.dataclass(frozen=True)
class CladeExpertProfile:
    iso_639_3: str
    language_name: str
    phylum: str
    gguf_model_tag: str
    vocab_size: int
    medoid: List[float]


@dataclasses.dataclass(frozen=True)
class SpanForkSpec:
    """Context-flushed sub-query specification for code-switched clause spans."""

    span_index: int
    char_start: int
    char_end: int
    span_text: str
    iso_639_3: str
    gguf_model_tag: str
    similarity: float


@dataclasses.dataclass(frozen=True)
class RoutingDecision:
    primary_iso: str
    primary_model_tag: str
    selected_experts: List[str]
    confidence_margin: float
    lyapunov_lambda: float
    code_switched: bool
    fork_and_flush_triggered: bool
    fork_specs: List[SpanForkSpec]
    sibling_fallback_iso: Optional[str]


DEFAULT_AFRICAN_EXEMPLARS: Dict[str, Tuple[str, str, str, int, List[str]]] = {
    "yor": (
        "Yorùbá",
        "Niger-Congo (Volta-Niger)",
        "sweetbrier-yoruba-350m-q4_k_m.gguf",
        24000,
        [
            "Kí ni ìtọ́jú ibà àti otútù nínú ilé ìwòsàn abúlé?",
            "Ọkọ́ tuntun wà lọ́wọ́ àgbẹ̀ náà ní oko ọkọ rẹ̀.",
            "Ẹ jọ̀wọ́ ẹ fún ọmọ náà ní omi mímọ́ àti oògùn ìbà.",
        ],
    ),
    "pcm": (
        "Naija Pidgin",
        "West African Atlantic Creole",
        "sweetbrier-naija-300m-q4_k_m.gguf",
        18000,
        [
            "Abeg my belle dey hot well well, wetin be di medicine for malaria?",
            "How body dey today, make una check pikin temperature quick quick.",
            "No wahala, clinic nurse don talk say make we drink clean water.",
        ],
    ),
    "swh": (
        "Kiswahili",
        "Niger-Congo (Narrow Bantu)",
        "sweetbrier-kiswahili-400m-q4_k_m.gguf",
        24000,
        [
            "Dawa ya malaria na homa kali kwa watoto wadogo ni gani?",
            "Ninakupenda na tunawasaidia wakulima kupanda mahindi shambani.",
            "Tafadhali mpe mtoto maji safi ya kunywa katika zahanati ya kijiji.",
        ],
    ),
    "amh": (
        "Amharic (አማርኛ)",
        "Afroasiatic (Ethiosemitic)",
        "sweetbrier-amharic-400m-q4_k_m.gguf",
        28000,
        [
            "የወባ በሽታ ምልክቶች እና የሕክምና መመሪያ ምንድን ነው?",
            "ለሕፃናት ንጹሕ የመጠጥ ውኃ እና ተገቢ ክትባት መስጠት ያስፈልጋል።",
            "ገበሬዎች በክረምት ወቅት ስንዴና ጤፍ በደንብ ይዘራሉ።",
        ],
    ),
    "hts": (
        "Hadza (Hadzane)",
        "East African Rift Isolate",
        "sweetbrier-hadza-250m-q4_k_m.gguf",
        16000,
        [
            "ǃʼakwako ǂʼetsʼa ǀʼaa hadzane ishoko haine baʼako.",
            "ǁʼetsʼa ǃʼuma ǀʼoko akwaza hadza ǂʼixani.",
            "Ishoko ǃʼaa ǀʼetsʼi hadzane ǁʼakwa.",
        ],
    ),
}


class PhylogeneticCladeRouter:
    """Medoid UPGMA router across monolingual micro-experts with code-switch basin-hopping."""

    def __init__(
        self,
        exemplars: Optional[Dict[str, Tuple[str, str, str, int, List[str]]]] = None,
    ) -> None:
        raw = exemplars or DEFAULT_AFRICAN_EXEMPLARS
        if len(raw) < 2:
            raise ValueError("Need at least 2 language profiles to build UPGMA cladogram")

        self.experts: Dict[str, CladeExpertProfile] = {}
        for iso, (lang_name, phylum, model_tag, vocab_sz, sents) in raw.items():
            vecs = [embed_orthographic_morphemes(s) for s in sents]
            medoid = compute_medoid(vecs)
            self.experts[iso] = CladeExpertProfile(
                iso_639_3=iso,
                language_name=lang_name,
                phylum=phylum,
                gguf_model_tag=model_tag,
                vocab_size=vocab_sz,
                medoid=medoid,
            )
        self.cladogram = self._build_upgma_tree()

    def _build_upgma_tree(self) -> Dict[str, Any]:
        """Pure-Python UPGMA average-linkage clustering over cosine distances."""
        isos = sorted(self.experts.keys())
        clusters: Dict[int, Dict[str, Any]] = {
            i: {"id": i, "name": iso, "members": [iso], "tree": {"name": iso, "id": i}}
            for i, iso in enumerate(isos)
        }
        next_id = len(isos)

        def pair_dist(m1: List[str], m2: List[str]) -> float:
            total = 0.0
            for a in m1:
                for b in m2:
                    total += _cosine_distance(self.experts[a].medoid, self.experts[b].medoid)
            return total / (len(m1) * len(m2))

        while len(clusters) > 1:
            keys = sorted(clusters.keys())
            best_pair = (keys[0], keys[1])
            best_d = float("inf")
            for idx_i in range(len(keys)):
                for idx_j in range(idx_i + 1, len(keys)):
                    c1, c2 = keys[idx_i], keys[idx_j]
                    d = pair_dist(clusters[c1]["members"], clusters[c2]["members"])
                    if d < best_d:
                        best_d = d
                        best_pair = (c1, c2)

            left_k, right_k = best_pair
            left_c = clusters.pop(left_k)
            right_c = clusters.pop(right_k)
            merged_members = left_c["members"] + right_c["members"]
            clusters[next_id] = {
                "id": next_id,
                "members": merged_members,
                "tree": {
                    "id": next_id,
                    "distance": round(best_d, 4),
                    "children": [left_c["tree"], right_c["tree"]],
                },
            }
            next_id += 1

        return next(iter(clusters.values()))["tree"]

    def nearest_clade_sibling(self, iso_639_3: str) -> Optional[str]:
        """Find nearest UPGMA neighbor leaf for dialect-continuum backoff."""
        if iso_639_3 not in self.experts:
            return None
        target = self.experts[iso_639_3].medoid
        best_iso = None
        best_dist = float("inf")
        for other_iso, prof in self.experts.items():
            if other_iso == iso_639_3:
                continue
            d = _cosine_distance(target, prof.medoid)
            if d < best_dist:
                best_dist = d
                best_iso = other_iso
        return best_iso

    def _rank_text(self, text: str) -> List[Tuple[str, float]]:
        q_vec = embed_orthographic_morphemes(text)
        scored = [
            (iso, _cosine_similarity(q_vec, prof.medoid))
            for iso, prof in self.experts.items()
        ]
        scored.sort(key=lambda item: (-item[1], item[0]))
        return scored

    @staticmethod
    def _clause_spans(text: str) -> List[Tuple[int, int, str]]:
        """Split text into clause windows along punctuation to probe code-switching."""
        spans: List[Tuple[int, int, str]] = []
        cursor = 0
        for match in re.finditer(r"[,;—–|!?]+", text):
            seg = text[cursor : match.start()].strip()
            if len(seg.split()) >= 2:
                start = text.find(seg, cursor)
                spans.append((start, start + len(seg), seg))
            cursor = match.end()
        tail = text[cursor:].strip()
        if len(tail.split()) >= 2:
            start = text.find(tail, cursor)
            spans.append((start, start + len(tail), tail))

        if len(spans) >= 2:
            return spans

        # Fallback: split long unpunctuated sentence (>= 6 words) into two halves
        words = list(re.finditer(r"\S+", text))
        if len(words) >= 6:
            mid = len(words) // 2
            left_end = words[mid - 1].end()
            right_start = words[mid].start()
            return [
                (words[0].start(), left_end, text[words[0].start() : left_end]),
                (right_start, words[-1].end(), text[right_start : words[-1].end()]),
            ]
        return [(0, len(text), text)]

    def route(self, query: str) -> RoutingDecision:
        """Route query to 1 monolingual micro-expert, or trigger T=2 fork-and-flush on code-switch."""
        locked = canonicalize_tonal_nfc(query)
        global_ranked = self._rank_text(locked)
        top_iso, top_sim = global_ranked[0]
        second_sim = global_ranked[1][1]
        margin = max(0.0, top_sim - second_sim)

        clauses = self._clause_spans(locked)
        span_specs: List[SpanForkSpec] = []
        distinct_isos: List[str] = []

        for idx, (c_start, c_end, seg) in enumerate(clauses):
            seg_ranked = self._rank_text(seg)
            s_iso, s_sim = seg_ranked[0]
            s_margin = s_sim - seg_ranked[1][1]
            # Require confident local margin (>= 0.035) to declare a distinct clade switch
            chosen_iso = s_iso if s_margin >= 0.035 else top_iso
            if chosen_iso not in distinct_isos:
                distinct_isos.append(chosen_iso)
            span_specs.append(
                SpanForkSpec(
                    span_index=idx,
                    char_start=c_start,
                    char_end=c_end,
                    span_text=seg,
                    iso_639_3=chosen_iso,
                    gguf_model_tag=self.experts[chosen_iso].gguf_model_tag,
                    similarity=round(s_sim, 4),
                )
            )

        code_switched = len(distinct_isos) >= 2
        # Cavity Lyapunov proxy: negative when distinct clades pull trajectory apart
        lyapunov_lambda = round(-0.25 - margin if code_switched else (0.15 + margin), 4)
        selected = distinct_isos[:2] if code_switched else [top_iso]

        return RoutingDecision(
            primary_iso=top_iso,
            primary_model_tag=self.experts[top_iso].gguf_model_tag,
            selected_experts=selected,
            confidence_margin=round(margin, 4),
            lyapunov_lambda=lyapunov_lambda,
            code_switched=code_switched,
            fork_and_flush_triggered=code_switched,
            fork_specs=span_specs if code_switched else span_specs[:1],
            sibling_fallback_iso=self.nearest_clade_sibling(top_iso),
        )
