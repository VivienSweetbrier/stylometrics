# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (A Technique)
# Commercial license available: see COMMERCIAL_LICENSE.md

"""Seat #1 (s💠FI🅰 swee☦brier / sofia): Sovereign Intake, Tonal Lock & Citation Gate.

Enforces:
- Node 0 (Human Dignity & Anti-Extractive Consent): Explicit custodian stewardship
  manifests before any community archive or oral proverb corpus is ingested.
- Node 1 (Phenomenological Truth — probabilistic_structural): Upstream canonical NFC
  composition lock so composed vs. decomposed mobile keyboard tone marks align cleanly
  while preserving 100% literal codepoint verification in QuotationVerifier
  (normalization='none') across Yorùbá tonal minimal pairs, Kiswahili noun classes,
  Amharic Ge'ez fidäl, N'Ko/Adlam RTL joiners, and Khoisan clicks (ǀ ǁ ǂ ǃ).
- Node 2 (Subsidiarity & Zero Raw Body Leak): Verification receipts never echo raw
  sacred/community source text; non-verbatim claims enter HYPOTHESIS_QUARANTINE.
"""

from __future__ import annotations

import dataclasses
import hashlib
import hmac
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from src.models.quotation_verifier import QuotationVerifier

ALLOWED_SCOPES = frozenset({"own", "authorized_external", "synthetic"})
KHOISAN_CLICKS = frozenset({"ǀ", "ǁ", "ǂ", "ǃ", "ʘ"})

# Common Kiswahili subject, tense/aspect, and object concords for CPU pre-segmentation
_SWAHILI_SUBJECT_PREFIXES = ("ni", "u", "a", "tu", "m", "wa", "ki", "vi", "li", "ya", "i", "zi")
_SWAHILI_TENSE_PREFIXES = ("na", "li", "ta", "me", "hu", "ka", "ki", "nge", "ngali")
_SWAHILI_OBJECT_PREFIXES = ("ni", "ku", "m", "tu", "wa", "ki", "vi", "i", "zi", "ji")
_SWAHILI_NOUN_PREFIXES = ("mwa", "wa", "m", "ki", "vi", "ma", "u", "ka")


def _validate_clean_label(value: str, field_name: str, max_len: int = 512) -> str:
    if type(value) is not str or not value.strip() or len(value) > max_len:
        raise ValueError(f"{field_name} must be a nonblank string <= {max_len} chars")
    if any(unicodedata.category(ch) in ("Cc", "Cf", "Zl", "Zp") for ch in value):
        raise ValueError(f"{field_name} must not contain control/format/separator chars")
    value.encode("utf-8", errors="strict")
    return value


def canonicalize_tonal_nfc(text: str) -> str:
    """Lock Unicode composition to canonical NFC without stripping tones, clicks, or Cf joiners.

    Why NFC (not NFKC!):
    - NFC unifies NFD mobile keyboard sequences (e.g. 'o' + U+0323 + U+0301 -> 'ọ́'
      or 'ọ' + U+0301) into one deterministic codepoint sequence while keeping ALL
      tonal contrasts ('ọkọ', 'ọkọ́', 'ọkọ̀', 'ọ̀kọ̀'), Khoisan clicks ('ǀ', 'ǁ', 'ǂ', 'ǃ'),
      Ge'ez fidäl, and RTL ZWNJ/ZWJ ('\\u200c', '\\u200d') 100% intact.
    - NFKC, case-folding, and diacritic stripping remain strictly forbidden.
    """
    if type(text) is not str:
        raise ValueError("text must be str")
    text.encode("utf-8", errors="strict")
    return unicodedata.normalize("NFC", text)


@dataclasses.dataclass(frozen=True)
class CustodianConsentManifest:
    """Node 0 anti-extractive consent contract for African sovereign corpora."""

    source_ref: str
    source_version: str
    iso_639_3: str
    scope: str
    authorization_ref: str
    custodian_steward: str
    analysis_allowed: bool
    custodian_hmac_hex: Optional[str] = None

    def validate(self, shared_steward_key: Optional[bytes] = None) -> None:
        _validate_clean_label(self.source_ref, "source_ref")
        _validate_clean_label(self.source_version, "source_version")
        _validate_clean_label(self.iso_639_3, "iso_639_3", max_len=8)
        if not re.fullmatch(r"[a-z]{3}", self.iso_639_3):
            raise ValueError("iso_639_3 must be a 3-letter lowercase ISO-639-3 code")
        if self.scope not in ALLOWED_SCOPES:
            raise ValueError(f"scope must be one of {sorted(ALLOWED_SCOPES)}")
        _validate_clean_label(self.authorization_ref, "authorization_ref")
        _validate_clean_label(self.custodian_steward, "custodian_steward")
        if self.analysis_allowed is not True:
            raise PermissionError("Node 0 Consent Gate blocked intake: analysis_allowed is not True")
        if shared_steward_key is not None:
            if not self.custodian_hmac_hex:
                raise PermissionError("Node 0 Consent Gate requires custodian_hmac_hex")
            payload = (
                f"{self.source_ref}|{self.source_version}|{self.iso_639_3}|"
                f"{self.scope}|{self.authorization_ref}|{self.custodian_steward}"
            ).encode("utf-8")
            expected = hmac.new(shared_steward_key, payload, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(expected, self.custodian_hmac_hex):
                raise PermissionError("Node 0 Consent Gate: invalid custodian HMAC signature")


@dataclasses.dataclass(frozen=True)
class PinnedSovereignCorpus:
    """Immutable NFC-locked UTF-8 corpus snapshot with SHA-256 provenance pin."""

    manifest: CustodianConsentManifest
    canonical_bytes: bytes
    source_sha256: str
    char_count: int


def ingest_consented_corpus(
    raw_text: str,
    manifest: CustodianConsentManifest,
    *,
    shared_steward_key: Optional[bytes] = None,
) -> PinnedSovereignCorpus:
    """Validate Node 0 consent, apply Sofia's canonical NFC tonal lock, and pin SHA-256."""
    manifest.validate(shared_steward_key=shared_steward_key)
    locked_text = canonicalize_tonal_nfc(raw_text)
    if not locked_text.strip():
        raise ValueError("raw_text must not be empty")
    canonical_bytes = locked_text.encode("utf-8", errors="strict")
    digest = hashlib.sha256(canonical_bytes).hexdigest()
    return PinnedSovereignCorpus(
        manifest=manifest,
        canonical_bytes=canonical_bytes,
        source_sha256=digest,
        char_count=len(locked_text),
    )


def verify_african_citation(
    quoted_claim: str,
    corpus: PinnedSovereignCorpus,
    *,
    source_span: Optional[Tuple[int, int]] = None,
    verifier: Optional[QuotationVerifier] = None,
) -> Dict[str, Any]:
    """Verify a local-language claim against a SHA-256-pinned corpus without body leakage.

    Any tonal mismatch (e.g., Yorùbá 'ọkọ' vs 'ọkọ́') fails exact_source_match and
    routes immediately into HYPOTHESIS_QUARANTINE under Modal Functor □.
    """
    corpus.manifest.validate()
    locked_claim = canonicalize_tonal_nfc(quoted_claim)
    qv = verifier or QuotationVerifier()
    receipt = qv.verify_source_quote(
        locked_claim,
        corpus.canonical_bytes,
        expected_sha256=corpus.source_sha256,
        source_ref=corpus.manifest.source_ref,
        source_version=corpus.manifest.source_version,
        normalization="none",
        source_span=source_span,
    )
    is_exact = receipt["status"] == "exact_source_match"
    return {
        "epistemic_class": "VERIFIED_CITATION_SPAN" if is_exact else "HYPOTHESIS_QUARANTINE",
        "box_attested": is_exact,
        "attestation": "probabilistic_structural",
        "iso_639_3": corpus.manifest.iso_639_3,
        "custodian_steward": corpus.manifest.custodian_steward,
        "authorization_ref": corpus.manifest.authorization_ref,
        "receipt": receipt,
    }


class NativeMorphemeTokenizer:
    """CPU morpheme pre-segmenter curing multilingual BPE fragmentation for African SLMs."""

    # Word characters including combining marks, Khoisan clicks, apostrophe/glottal, and RTL joiners
    _WORD_RE = re.compile(r"[\w\u0300-\u036f\u01c0-\u01c4\u200c\u200d'’]+|[^\s\w]", re.UNICODE)

    def tokenize(self, text: str, iso_639_3: str) -> List[str]:
        locked = canonicalize_tonal_nfc(text)
        raw_tokens = self._WORD_RE.findall(locked)
        if iso_639_3 == "swh":
            out: List[str] = []
            for tok in raw_tokens:
                out.extend(self._segment_swahili_word(tok))
            return out
        return raw_tokens

    @staticmethod
    def _segment_swahili_word(word: str) -> List[str]:
        """Pre-segment agglutinative Kiswahili verb/noun concords without destroying stems."""
        lower = word.lower()
        if len(lower) < 6 or not lower.isalpha():
            return [word]

        # Try Subject + Tense + (optional Object) + Verb Stem (min stem length 4, e.g. 'penda', 'soma', 'tibu')
        for subj in sorted(_SWAHILI_SUBJECT_PREFIXES, key=len, reverse=True):
            if lower.startswith(subj):
                rem1 = lower[len(subj) :]
                for tense in sorted(_SWAHILI_TENSE_PREFIXES, key=len, reverse=True):
                    if rem1.startswith(tense):
                        rem2 = rem1[len(tense) :]
                        if len(rem2) >= 4:
                            for obj in sorted(_SWAHILI_OBJECT_PREFIXES, key=len, reverse=True):
                                if rem2.startswith(obj) and len(rem2) - len(obj) >= 4 and rem2.endswith(("a", "e", "i")):
                                    s_end = len(subj)
                                    t_end = s_end + len(tense)
                                    o_end = t_end + len(obj)
                                    return [
                                        word[:s_end] + "-",
                                        word[s_end:t_end] + "-",
                                        word[t_end:o_end] + "-",
                                        word[o_end:],
                                    ]
                            if rem2.endswith(("a", "e", "i")):
                                s_end = len(subj)
                                t_end = s_end + len(tense)
                                return [word[:s_end] + "-", word[s_end:t_end] + "-", word[t_end:]]

        # Noun class prefix + stem >= 4 chars (e.g. 'watoto' -> 'wa-', 'toto'; 'vitabu' -> 'vi-', 'tabu')
        for npfx in ("wa", "vi", "ki", "ma"):
            if lower.startswith(npfx) and len(lower) - len(npfx) >= 4:
                return [word[: len(npfx)] + "-", word[len(npfx) :]]
        return [word]

    def estimate_fertility_savings(self, text: str, iso_639_3: str) -> Dict[str, float]:
        """Compare native morpheme sequence length against naive ASCII-centric byte-fallback BPE."""
        native_tokens = self.tokenize(text, iso_639_3)
        # Simulate how an English-centric BPE fragments non-ASCII codepoints & long Bantu words
        locked = canonicalize_tonal_nfc(text)
        naive_subwords = 0
        for word in locked.split():
            ascii_run = 0
            for ch in word:
                if ord(ch) > 127:
                    # Non-ASCII tonal/fidäl/click chars typically split into 2-3 byte fallback tokens
                    naive_subwords += len(ch.encode("utf-8"))
                    ascii_run = 0
                else:
                    ascii_run += 1
                    if ascii_run == 3:
                        naive_subwords += 1
                        ascii_run = 0
            if ascii_run > 0:
                naive_subwords += 1

        n_native = max(1, len(native_tokens))
        n_naive = max(1, naive_subwords)
        length_ratio = n_naive / n_native
        return {
            "native_morpheme_count": float(n_native),
            "naive_multilingual_bpe_count": float(n_naive),
            "token_compression_ratio": round(length_ratio, 2),
            "quadratic_attention_speedup": round(length_ratio ** 2, 2),
        }
