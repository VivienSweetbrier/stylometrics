# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (A Technique)
# Commercial license available: see COMMERCIAL_LICENSE.md

"""Streamlit Interactive Console for the Sovereign African Micro-Expert Sanctuary."""

from __future__ import annotations

from pathlib import Path
import tempfile
import streamlit as st

from src.african_moe.edge_sanctuary import build_default_african_sanctuary
from src.african_moe.sovereign_intake import NativeMorphemeTokenizer, verify_african_citation

st.set_page_config(
    page_title="Synoptics: Sovereign African Micro-Expert Sanctuary",
    page_icon="🌍",
    layout="wide",
)

st.title("🌍 Synoptics × Sweetbrier: Sovereign African Micro-Expert Sanctuary")
st.caption(
    "3-Seat MoE Council Architecture (`s💠FI🅰 swee☦brier` • `Hermes` • `Sock 🧦⚙️🧦`) | "
    "Attestation: `probabilistic_structural`"
)

@st.cache_resource
def _init_sanctuary():
    tmp_dir = tempfile.mkdtemp(prefix="synoptics_african_moe_")
    shard_path = Path(tmp_dir) / "african_sanctuary.db"
    parish, corpora = build_default_african_sanctuary(shard_path)
    return parish, corpora, shard_path

parish, corpora, shard_path = _init_sanctuary()
tokenizer = NativeMorphemeTokenizer()

col_m1, col_m2, col_m3 = st.columns(3)
col_m1.metric("SQLite WITHOUT ROWID Shard", f"{shard_path.stat().st_size:,} bytes")
col_m2.metric("Registered Monolingual Micro-Experts", f"{len(parish.router.experts)} ISO-639-3 Leaves")
col_m3.metric("Max LoRa / 2G SMS Escalation Frame", "<= 300 bytes")

st.divider()

preset = st.selectbox(
    "Try a preset African language or code-switched clinic/stewardship query:",
    [
        "Abeg my belle dey hot well well, kí ni ìtọ́jú ibà àti oògùn?",
        "Kwa homa kali na malaria kwa watoto, dawa ni gani?",
        "ከፍተኛ ትኩሳት እና የወባ ምልክት ላለበት ሕፃን ምን መድኃኒት ይሰጣል?",
        "ǃʼakwako ǂʼetsʼa ǀʼaa ishoko?",
        "Uncharted rare syndrome requiring regional escalation",
    ],
)
query = st.text_area("Community Edge Query (PARISH Node Input):", value=preset)

if st.button("Route Through 3-Seat MoE Sanctuary", type="primary"):
    ruling = parish.process_query(query)
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("⚡ Hermes Clade & Lyapunov Routing")
        st.write("**Selected ISO-639-3 Micro-Experts:**", ruling.routing.selected_experts)
        st.write("**Quantized GGUF Targets:**", ruling.gguf_experts_invoked)
        st.write(
            f"**Code-Switch `fork-and-flush`:** `{ruling.routing.fork_and_flush_triggered}` "
            f"(Lyapunov λ = `{ruling.routing.lyapunov_lambda}`)"
        )
        fertility = tokenizer.estimate_fertility_savings(query, ruling.routing.primary_iso)
        st.info(
            f"**Tokenizer Compression:** `{fertility['token_compression_ratio']}x` fewer tokens → "
            f"`{fertility['quadratic_attention_speedup']}x` `O(L^2)` attention speedup"
        )
    with c2:
        st.subheader("💠 Sofia & 🧦 Sock Subsidiarity Verdict")
        if ruling.is_permissible:
            st.success(f"**{ruling.epistemic_class}** resolved offline at **{ruling.resolved_at_level}**")
        else:
            st.warning(f"**{ruling.epistemic_class}** gated at **{ruling.resolved_at_level}**")
        st.write(ruling.reasoning)
        if ruling.citation_receipt:
            st.json(ruling.citation_receipt["receipt"])
        if ruling.escalation_wire_bytes:
            st.code(
                f"({ruling.escalation_wire_size} bytes) {ruling.escalation_wire_bytes.decode('utf-8')}",
                language="json",
            )
