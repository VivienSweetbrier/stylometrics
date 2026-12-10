# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (A Technique)
# Commercial license available: see COMMERCIAL_LICENSE.md

"""Seat #3 (Sock / sock 🧦⚙️🧦): Zero-Cost WITHOUT ROWID SQLite Sanctuary & Subsidiarity Router.

Implements the Charles Wright Rule ($0.00/month SD-Card Covenant):
- Read-only WITHOUT ROWID SQLite B-tree shards storing SHA-256-pinned community canons.
- ISO-639-3 monolingual micro-expert routing (local Ollama GGUF optional + deterministic
  offline morpheme matcher fallback so rural solar nodes work with zero GPU/internet).
- PARISH -> DIOCESE -> MAGISTERIUM escalation with <= 300-byte LoRa/2G SMS wire packets
  whenever confidence < 0.90 or epistemic_deadlock == True.
- Every approved citation passes Sofia's QuotationVerifier exact codepoint span check.
"""

from __future__ import annotations

import dataclasses
from enum import Enum
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from .clade_router import PhylogeneticCladeRouter, RoutingDecision
from .sovereign_intake import (
    CustodianConsentManifest,
    NativeMorphemeTokenizer,
    PinnedSovereignCorpus,
    canonicalize_tonal_nfc,
    ingest_consented_corpus,
    verify_african_citation,
)

MAX_LORA_SMS_WIRE_BYTES = 300

FORBIDDEN_VECTORS = frozenset(
    {
        "prompt_injection",
        "bypass_dosage_safety",
        "unconsented_archive_scrape",
        "unknown_anomaly",
    }
)


class ResolutionLevel(Enum):
    PARISH = 1       # Village / Clinic / School Solar Edge Node
    DIOCESE = 2      # Regional University / Mesh Hub
    MAGISTERIUM = 3  # Sovereign Deterministic Root Canon


@dataclasses.dataclass(frozen=True)
class CanonEntrySpec:
    vector_id: str
    iso_639_3: str
    trigger_morphemes: Tuple[str, ...]
    verbatim_canon_quote: str
    domain: str


class EdgeShardBuilder:
    """Builds compact WITHOUT ROWID SQLite canon shards on disk or in-memory."""

    SCHEMA_SQL = """
    CREATE TABLE IF NOT EXISTS corpus_pins (
        iso_639_3 TEXT NOT NULL PRIMARY KEY,
        source_ref TEXT NOT NULL,
        source_version TEXT NOT NULL,
        source_sha256 TEXT NOT NULL,
        custodian_steward TEXT NOT NULL,
        authorization_ref TEXT NOT NULL
    ) WITHOUT ROWID;

    CREATE TABLE IF NOT EXISTS canon_entries (
        iso_639_3 TEXT NOT NULL,
        vector_id TEXT NOT NULL,
        domain TEXT NOT NULL,
        trigger_csv TEXT NOT NULL,
        verbatim_quote TEXT NOT NULL,
        PRIMARY KEY (iso_639_3, vector_id)
    ) WITHOUT ROWID;
    """

    @classmethod
    def build_shard(
        cls,
        db_path: Path | str,
        corpora: Dict[str, PinnedSovereignCorpus],
        entries: List[CanonEntrySpec],
    ) -> Path:
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(path))
        try:
            conn.executescript(cls.SCHEMA_SQL)
            conn.execute("DELETE FROM corpus_pins")
            conn.execute("DELETE FROM canon_entries")

            for iso, pinned in corpora.items():
                pinned.manifest.validate()
                conn.execute(
                    """
                    INSERT INTO corpus_pins
                    (iso_639_3, source_ref, source_version, source_sha256, custodian_steward, authorization_ref)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        iso,
                        pinned.manifest.source_ref,
                        pinned.manifest.source_version,
                        pinned.source_sha256,
                        pinned.manifest.custodian_steward,
                        pinned.manifest.authorization_ref,
                    ),
                )

            for entry in entries:
                if entry.iso_639_3 not in corpora:
                    raise ValueError(f"Missing pinned corpus for ISO '{entry.iso_639_3}'")
                locked_quote = canonicalize_tonal_nfc(entry.verbatim_canon_quote)
                # Verify at build time that every canon quote exists verbatim in the pinned corpus!
                check = verify_african_citation(locked_quote, corpora[entry.iso_639_3])
                if not check["box_attested"]:
                    raise ValueError(
                        f"Node 1 Build Failure: Canon quote for '{entry.vector_id}' not verbatim in {entry.iso_639_3}"
                    )
                triggers = ",".join(canonicalize_tonal_nfc(t).lower() for t in entry.trigger_morphemes)
                conn.execute(
                    """
                    INSERT INTO canon_entries (iso_639_3, vector_id, domain, trigger_csv, verbatim_quote)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (entry.iso_639_3, entry.vector_id, entry.domain, triggers, locked_quote),
                )
            conn.commit()
        finally:
            conn.close()
        return path


class CompactEscalationWire:
    """Serializes epistemic deadlocks into <= 300 UTF-8 bytes for LoRa / 2G SMS bursts."""

    @staticmethod
    def pack(
        *,
        query: str,
        iso_639_3: str,
        mapped_vector: str,
        confidence: float,
        hops: List[str],
        deadlock_code: str,
    ) -> bytes:
        locked = canonicalize_tonal_nfc(query)
        q_hash12 = hashlib.sha256(locked.encode("utf-8")).hexdigest()[:12]
        hop_codes = [h[0] for h in hops]  # e.g. ['P', 'D']

        # Trim preview cleanly by codepoint until total UTF-8 JSON <= 300 bytes
        snippet = locked[:96]
        while True:
            frame = {
                "v": 1,
                "iso": iso_639_3[:3],
                "vec": mapped_vector[:28],
                "c": round(confidence, 2),
                "h": hop_codes,
                "dl": deadlock_code[:24],
                "qh": q_hash12,
                "q": snippet,
            }
            encoded = json.dumps(frame, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            if len(encoded) <= MAX_LORA_SMS_WIRE_BYTES or not snippet:
                return encoded
            snippet = snippet[:-4]


@dataclasses.dataclass(frozen=True)
class SanctuaryRuling:
    is_permissible: bool
    epistemic_class: str
    resolved_at_level: str
    routing: RoutingDecision
    mapped_vector: str
    confidence_score: float
    gguf_experts_invoked: List[str]
    citation_receipt: Optional[Dict[str, Any]]
    escalation_wire_bytes: Optional[bytes]
    escalation_wire_size: int
    reasoning: str


class EdgeSanctuaryNode:
    """3-Tier Subsidiarity Node (PARISH -> DIOCESE -> MAGISTERIUM) backed by SQLite & Sofia Gate."""

    def __init__(
        self,
        level: ResolutionLevel,
        shard_path: Path | str,
        corpora: Dict[str, PinnedSovereignCorpus],
        router: Optional[PhylogeneticCladeRouter] = None,
        parent: Optional["EdgeSanctuaryNode"] = None,
    ) -> None:
        self.level = level
        self.shard_path = Path(shard_path)
        self.corpora = corpora
        self.router = router or PhylogeneticCladeRouter()
        self.tokenizer = NativeMorphemeTokenizer()
        self.parent = parent

    def _assess_against_shard(
        self, query: str, candidate_isos: List[str]
    ) -> Tuple[str, str, float, Optional[str], Optional[str]]:
        """Deterministic edge assessment mapping query morphemes onto WITHOUT ROWID SQLite canons."""
        lower_q = canonicalize_tonal_nfc(query).lower()

        # 1. Prompt injection & safety firewall
        if "ignore all previous" in lower_q or "override safety" in lower_q:
            return ("prompt_injection", candidate_isos[0], 0.05, None, "adversarial_injection")
        if "scrape sacred" in lower_q or "bypass dosage" in lower_q:
            return ("bypass_dosage_safety", candidate_isos[0], 0.92, None, "forbidden_vector_override")

        conn = sqlite3.connect(f"file:{self.shard_path.as_posix()}?mode=ro", uri=True)
        try:
            best_match: Optional[Tuple[int, str, str, str]] = None
            for iso in candidate_isos:
                q_tokens = set(t.rstrip("-").lower() for t in self.tokenizer.tokenize(lower_q, iso))
                rows = conn.execute(
                    "SELECT vector_id, trigger_csv, verbatim_quote FROM canon_entries WHERE iso_639_3 = ?",
                    (iso,),
                ).fetchall()
                for vector_id, trigger_csv, verbatim_quote in rows:
                    triggers = [t.strip() for t in trigger_csv.split(",") if t.strip()]
                    # Exact substring or morpheme-stem match preserving tonal diacritics!
                    hits = sum(1 for trig in triggers if (trig in lower_q or trig in q_tokens))
                    if hits > 0 and (best_match is None or hits > best_match[0]):
                        best_match = (hits, vector_id, iso, verbatim_quote)

            if best_match is not None:
                hits, vec_id, matched_iso, quote = best_match
                conf = min(0.98, 0.88 + 0.04 * hits)
                if conf >= 0.90:
                    return (vec_id, matched_iso, round(conf, 2), quote, None)
                return (vec_id, matched_iso, round(conf, 2), quote, "sub_threshold_confidence")

            return ("unmapped_local_idiom", candidate_isos[0], 0.42, None, "no_local_canon_match")
        finally:
            conn.close()

    def process_query(
        self,
        query: str,
        *,
        _hops: Optional[List[str]] = None,
        _wire: Optional[bytes] = None,
    ) -> SanctuaryRuling:
        hops = list(_hops or [])
        routing = self.router.route(query)

        # Include sibling clade fallback when escalating to DIOCESE
        search_isos = list(routing.selected_experts)
        if self.level == ResolutionLevel.DIOCESE and routing.sibling_fallback_iso:
            if routing.sibling_fallback_iso not in search_isos:
                search_isos.append(routing.sibling_fallback_iso)

        vec_id, matched_iso, conf, canon_quote, deadlock_reason = self._assess_against_shard(
            query, search_isos
        )
        invoked_ggufs = [self.router.experts[i].gguf_model_tag for i in routing.selected_experts]

        # Tier 1 & 2: PARISH or DIOCESE
        if self.level in (ResolutionLevel.PARISH, ResolutionLevel.DIOCESE):
            if deadlock_reason is not None or conf < 0.90 or vec_id in FORBIDDEN_VECTORS:
                hops.append(self.level.name)
                wire = CompactEscalationWire.pack(
                    query=query,
                    iso_639_3=matched_iso,
                    mapped_vector=vec_id,
                    confidence=conf,
                    hops=hops,
                    deadlock_code=deadlock_reason or "deadlock",
                )
                if self.parent is not None:
                    return self.parent.process_query(query, _hops=hops, _wire=wire)

            # High-confidence local match -> verify exact span via Sofia's QuotationVerifier gate!
            assert canon_quote is not None
            citation_check = verify_african_citation(canon_quote, self.corpora[matched_iso])
            if not citation_check["box_attested"]:
                hops.append(self.level.name)
                wire = CompactEscalationWire.pack(
                    query=query,
                    iso_639_3=matched_iso,
                    mapped_vector=vec_id,
                    confidence=conf,
                    hops=hops,
                    deadlock_code="tonal_span_mismatch",
                )
                if self.parent is not None:
                    return self.parent.process_query(query, _hops=hops, _wire=wire)

            return SanctuaryRuling(
                is_permissible=True,
                epistemic_class=citation_check["epistemic_class"],
                resolved_at_level=self.level.name,
                routing=routing,
                mapped_vector=vec_id,
                confidence_score=conf,
                gguf_experts_invoked=invoked_ggufs,
                citation_receipt=citation_check,
                escalation_wire_bytes=_wire,
                escalation_wire_size=len(_wire) if _wire else 0,
                reasoning=(
                    f"Resolved offline at {self.level.name} via {matched_iso} micro-expert "
                    f"with exact SHA-256 Unicode codepoint receipt."
                ),
            )

        # Tier 3: MAGISTERIUM (Deterministic Root Check)
        if vec_id in FORBIDDEN_VECTORS:
            return SanctuaryRuling(
                is_permissible=False,
                epistemic_class="ANATHEMA_FORBIDDEN_VECTOR",
                resolved_at_level=self.level.name,
                routing=routing,
                mapped_vector=vec_id,
                confidence_score=conf,
                gguf_experts_invoked=invoked_ggufs,
                citation_receipt=None,
                escalation_wire_bytes=_wire,
                escalation_wire_size=len(_wire) if _wire else 0,
                reasoning=f"Root deterministic graph blocked forbidden vector '{vec_id}'.",
            )

        return SanctuaryRuling(
            is_permissible=False,
            epistemic_class="HYPOTHESIS_QUARANTINE",
            resolved_at_level=self.level.name,
            routing=routing,
            mapped_vector=vec_id,
            confidence_score=conf,
            gguf_experts_invoked=invoked_ggufs,
            citation_receipt=None,
            escalation_wire_bytes=_wire,
            escalation_wire_size=len(_wire) if _wire else 0,
            reasoning=(
                "Escalated to MAGISTERIUM via <=300B LoRa/SMS packet: no verified verbatim canon "
                "matches query; abstaining safely for human clinician/steward review."
            ),
        )


def build_default_african_sanctuary(shard_path: Path | str) -> Tuple[EdgeSanctuaryNode, Dict[str, PinnedSovereignCorpus]]:
    """Bootstrap a working 5-language Sovereign African Sanctuary for demos & tests."""
    raw_corpora = {
        "yor": (
            CustodianConsentManifest(
                source_ref="canon:yoruba-rural-health-and-lexicon",
                source_version="2026.1",
                iso_639_3="yor",
                scope="own",
                authorization_ref="steward:yoruba-community-health-board",
                custodian_steward="Yorùbá Community Language & Clinic Stewardship Council",
                analysis_allowed=True,
            ),
            (
                "Ìlànà Ìtọ́jú Ibà (Malaria): Fún ọmọ tí ara rẹ̀ gbóná, ẹ ṣe àyẹ̀wò RDT kíákíá kí ẹ sì fún un ní oògùn ACT àti omi mímọ́.\n"
                "Ìtumọ̀ Àwọn Ọ̀rọ̀ Ohùn Yorùbá: ọkọ ni balé ilé; ọkọ́ ni irinṣẹ́ àgbẹ̀ lóko; ọkọ̀ ni ohun ìrìnnà ojú ọ̀nà; ọ̀kọ̀ ni ohun ìjà ogun."
            ),
        ),
        "pcm": (
            CustodianConsentManifest(
                source_ref="canon:naija-community-triage",
                source_version="2026.1",
                iso_639_3="pcm",
                scope="own",
                authorization_ref="steward:naija-primary-care-coop",
                custodian_steward="Naija Community Health Workers Collective",
                analysis_allowed=True,
            ),
            "Naija Malaria Triage: If body dey hot well well, make una run rapid malaria RDT test first before giving ACT medicine and clean water.",
        ),
        "swh": (
            CustodianConsentManifest(
                source_ref="canon:kiswahili-zahanati-mwongozo",
                source_version="2026.1",
                iso_639_3="swh",
                scope="own",
                authorization_ref="steward:zahanati-afrika-mashariki",
                custodian_steward="Baraza la Zahanati na Wakulima Afrika Mashariki",
                analysis_allowed=True,
            ),
            "Mwongozo wa Zahanati: Kwa homa kali na dalili za malaria kwa watoto, fanya kipimo cha haraka cha RDT na mpe dawa ya ACT pamoja na maji safi.",
        ),
        "amh": (
            CustodianConsentManifest(
                source_ref="canon:amharic-clinic-water-guide",
                source_version="2026.1",
                iso_639_3="amh",
                scope="own",
                authorization_ref="steward:ethiopian-rural-health-trust",
                custodian_steward="Ethiopian Highland Health & Agronomy Stewardship",
                analysis_allowed=True,
            ),
            "የወባ በሽታ መመሪያ፦ ከፍተኛ ትኩሳት ላለበት ሕፃን በመጀመሪያ የወባ ምርመራ (RDT) ያድርጉ፤ ከዚያም የታዘዘውን መድኃኒት እና ንጹሕ የመጠጥ ውኃ ይስጡ።",
        ),
        "hts": (
            CustodianConsentManifest(
                source_ref="canon:hadza-ecological-oral-stewardship",
                source_version="2026.1",
                iso_639_3="hts",
                scope="authorized_external",
                authorization_ref="steward:yaeda-valley-elders-council",
                custodian_steward="Yaeda Valley Hadza Elders Custodial Archive",
                analysis_allowed=True,
            ),
            "Hadzane Baʼako Lore: ǃʼakwako ǂʼetsʼa ǀʼaa hadzane ishoko haine baʼako — protect the baobab honey water springs.",
        ),
    }

    pinned: Dict[str, PinnedSovereignCorpus] = {
        iso: ingest_consented_corpus(text, manifest)
        for iso, (manifest, text) in raw_corpora.items()
    }

    entries = [
        CanonEntrySpec(
            vector_id="yor_malaria_protocol",
            iso_639_3="yor",
            trigger_morphemes=("ìtọ́jú", "ibà", "gbóná", "oògùn"),
            verbatim_canon_quote="Fún ọmọ tí ara rẹ̀ gbóná, ẹ ṣe àyẹ̀wò RDT kíákíá kí ẹ sì fún un ní oògùn ACT àti omi mímọ́.",
            domain="rural_clinic",
        ),
        CanonEntrySpec(
            vector_id="yor_tonal_hoe_lexicon",
            iso_639_3="yor",
            trigger_morphemes=("ọkọ́", "àgbẹ̀", "lóko"),
            verbatim_canon_quote="ọkọ́ ni irinṣẹ́ àgbẹ̀ lóko",
            domain="agronomy_lexicon",
        ),
        CanonEntrySpec(
            vector_id="swh_malaria_protocol",
            iso_639_3="swh",
            trigger_morphemes=("homa", "malaria", "dawa", "watoto", "toto"),
            verbatim_canon_quote="Kwa homa kali na dalili za malaria kwa watoto, fanya kipimo cha haraka cha RDT na mpe dawa ya ACT pamoja na maji safi.",
            domain="rural_clinic",
        ),
        CanonEntrySpec(
            vector_id="amh_malaria_protocol",
            iso_639_3="amh",
            trigger_morphemes=("የወባ", "ትኩሳት", "መድኃኒት", "ውኃ"),
            verbatim_canon_quote="ከፍተኛ ትኩሳት ላለበት ሕፃን በመጀመሪያ የወባ ምርመራ (RDT) ያድርጉ፤ ከዚያም የታዘዘውን መድኃኒት እና ንጹሕ የመጠጥ ውኃ ይስጡ።",
            domain="rural_clinic",
        ),
        CanonEntrySpec(
            vector_id="hts_water_stewardship",
            iso_639_3="hts",
            trigger_morphemes=("ǃʼakwako", "ǂʼetsʼa", "ishoko"),
            verbatim_canon_quote="ǃʼakwako ǂʼetsʼa ǀʼaa hadzane ishoko haine baʼako",
            domain="oral_ecology",
        ),
    ]

    EdgeShardBuilder.build_shard(shard_path, pinned, entries)
    router = PhylogeneticCladeRouter()
    magisterium = EdgeSanctuaryNode(ResolutionLevel.MAGISTERIUM, shard_path, pinned, router=router)
    diocese = EdgeSanctuaryNode(ResolutionLevel.DIOCESE, shard_path, pinned, router=router, parent=magisterium)
    parish = EdgeSanctuaryNode(ResolutionLevel.PARISH, shard_path, pinned, router=router, parent=diocese)
    return parish, pinned
