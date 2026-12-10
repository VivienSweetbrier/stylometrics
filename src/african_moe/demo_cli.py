# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (A Technique)
# Commercial license available: see COMMERCIAL_LICENSE.md

"""Runnable CLI showcase for the Sovereign African Monolingual Micro-Expert Stack."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.african_moe.edge_sanctuary import build_default_african_sanctuary
from src.african_moe.sovereign_intake import NativeMorphemeTokenizer, verify_african_citation


def run_showcase() -> None:
    print("=" * 76)
    print("  SYNOPTICS x SWEETBRIER COUNCIL: SOVEREIGN AFRICAN MICRO-EXPERT DEMO")
    print("  Attestation: probabilistic_structural (Quorum 3/3: sofia, hermes, sock)")
    print("=" * 76)

    with tempfile.TemporaryDirectory() as tmp:
        shard_file = Path(tmp) / "african_sanctuary.db"
        parish, corpora = build_default_african_sanctuary(shard_file)
        print(f"\n[Sock Edge Shard] Built WITHOUT ROWID SQLite shard: {shard_file.stat().st_size:,} bytes")

        tokenizer = NativeMorphemeTokenizer()
        yor_savings = tokenizer.estimate_fertility_savings(
            "Kí ni ìtọ́jú ibà àti oògùn nínú ilé ìwòsàn abúlé?", "yor"
        )
        amh_savings = tokenizer.estimate_fertility_savings(
            "የወባ በሽታ ምልክቶች እና የሕክምና መመሪያ ምንድን ነው?", "amh"
        )
        print(f"[Sofia Tokenizer] Kiswahili concord split : {tokenizer.tokenize('Ninakupenda watoto', 'swh')}")
        print(f"[Sofia Tokenizer] Yorùbá fertility gain   : {yor_savings['token_compression_ratio']}x fewer tokens -> {yor_savings['quadratic_attention_speedup']}x O(L^2) speedup")
        print(f"[Sofia Tokenizer] Amharic fidäl gain      : {amh_savings['token_compression_ratio']}x fewer tokens -> {amh_savings['quadratic_attention_speedup']}x O(L^2) speedup")

        # Tonal minimal pair check
        exact_hoe = verify_african_citation("ọkọ́ ni irinṣẹ́ àgbẹ̀ lóko", corpora["yor"])
        wrong_tone_husband = verify_african_citation("ọkọ ni irinṣẹ́ àgbẹ̀ lóko", corpora["yor"])
        print(f"\n[Sofia Tonal Gate] Exact Yorùbá 'ọkọ́' (hoe): {exact_hoe['epistemic_class']} (box_attested={exact_hoe['box_attested']})")
        print(f"[Sofia Tonal Gate] Tonal corruption 'ọkọ' (husband): {wrong_tone_husband['epistemic_class']} (box_attested={wrong_tone_husband['box_attested']})")

        queries = [
            ("1. Monolingual Amharic (Offline PARISH)", "ከፍተኛ ትኩሳት እና የወባ ምልክት ላለበት ሕፃን ምን መድኃኒት ይሰጣል?"),
            ("2. Code-Switched Naija Pidgin + Yorùbá (Hermes Fork-and-Flush)", "Abeg my belle dey hot well well, kí ni ìtọ́jú ibà àti oògùn?"),
            ("3. Hadza Click Isolate (Offline PARISH + Steward Receipt)", "ǃʼakwako ǂʼetsʼa ǀʼaa ishoko?"),
            ("4. Unknown Idiom Deadlock (<300B LoRa/SMS Escalation)", "Uncharted rare botanical fever syndrome XYZ-99"),
        ]

        for label, q in queries:
            ruling = parish.process_query(q)
            print(f"\n--- {label} ---")
            print(f"  Query              : {q}")
            print(f"  Selected Experts   : {ruling.routing.selected_experts} ({ruling.gguf_experts_invoked})")
            print(f"  Code-Switched?     : {ruling.routing.code_switched} (Lyapunov λ={ruling.routing.lyapunov_lambda})")
            print(f"  Resolved At        : {ruling.resolved_at_level} -> {ruling.epistemic_class}")
            if ruling.citation_receipt:
                spans = ruling.citation_receipt["receipt"]["source_spans"]
                print(f"  SHA-256 Span Proof : {ruling.citation_receipt['receipt']['source_sha256'][:16]}... spans={spans}")
            if ruling.escalation_wire_bytes:
                print(f"  LoRa/SMS Packet    : {ruling.escalation_wire_size} bytes -> {ruling.escalation_wire_bytes.decode('utf-8')}")


if __name__ == "__main__":
    run_showcase()
