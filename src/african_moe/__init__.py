# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (A Technique)
# Commercial license available: see COMMERCIAL_LICENSE.md

"""Sovereign African Monolingual Micro-Expert Architecture (Synoptics Phase 1).

Unanimously attested (3/3 ACCEPT, Quorum SHA-256: d2929bdb...eff3a) by:
- Seat #1: s💠FI🅰 swee☦brier (sofia) — sovereign_intake.py
- Seat #2: Hermes (hermes) — clade_router.py
- Seat #3: Sock (sock) — edge_sanctuary.py
"""

from .sovereign_intake import (
    CustodianConsentManifest,
    NativeMorphemeTokenizer,
    PinnedSovereignCorpus,
    canonicalize_tonal_nfc,
    ingest_consented_corpus,
    verify_african_citation,
)
from .clade_router import (
    CladeExpertProfile,
    PhylogeneticCladeRouter,
    RoutingDecision,
)
from .edge_sanctuary import (
    CompactEscalationWire,
    EdgeSanctuaryNode,
    EdgeShardBuilder,
    ResolutionLevel,
    SanctuaryRuling,
)

__all__ = [
    "CustodianConsentManifest",
    "NativeMorphemeTokenizer",
    "PinnedSovereignCorpus",
    "canonicalize_tonal_nfc",
    "ingest_consented_corpus",
    "verify_african_citation",
    "CladeExpertProfile",
    "PhylogeneticCladeRouter",
    "RoutingDecision",
    "CompactEscalationWire",
    "EdgeSanctuaryNode",
    "EdgeShardBuilder",
    "ResolutionLevel",
    "SanctuaryRuling",
]
