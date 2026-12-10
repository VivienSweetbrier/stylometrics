# Synoptics: White-Box Legal Stylometrics, Formal Citation Verification & Causal Text Forensics

**License:** Dual-Licensed under **[GNU AGPL-3.0-or-later](./LICENSE)** (Open Public, Academic & Legal-Aid Commons) **+** **[Commercial Enterprise License](./COMMERCIAL_LICENSE.md)** (Proprietary SaaS, OEM & Closed Enterprise Deployments)  
**Live Zero-Cloud Browser Verifier:** [`https://atechnique.github.io/palm-auditor/`](https://atechnique.github.io/palm-auditor/)  
**Delaware AIC Bill Whitepaper & Portal:** [`https://atechnique.github.io/delaware-aic/`](https://atechnique.github.io/delaware-aic/)

---

**Synoptics** is an offline-first, neuro-symbolic computational linguistics and legal forensics toolkit engineered to verify quotation fidelity, detect statutory and brief "authority laundering" (*Block-Quote Smokescreens*), prove causal/propositional citation distortion, and map authorship and textual transmission across modern legal and ancient morphological corpora.

Unlike opaque LLM wrappers—which fail courtroom admissibility under **FRE 702 / *Daubert*** and Canadian ***R. v. Mohan*** because stochastic black boxes cannot state reproducible formulas or calibrated false-discovery bounds—every verification module in `Synoptics` produces **100% white-box, closed-form mathematical receipts** pinned to `SHA-256` input digests with `network_accessed = False`.

---

## Core Verification & Forensics Modules

1. **Block-Quote Smokescreen & Statutory Governance-Shift Auditor (`src/pipeline/block_quote_smokescreen.py`, `palm_auditor.html`):**
   - Catches bad-faith *authority laundering* where long verbatim block quotes ($B_i$) sit directly in front of logically unanchored conclusions ($C_i$), hardened against both honest morphological inflection drift (`EN / ES / FR / LA` legal stem normalizer) and adversarial keyword-sprinkling attacks.
   - Emits a normalized `[0, 100]` `smokescreen_index` with an exact additive `feature_contributions` dictionary (`200,033 tokens/sec` single-core CPU throughput in `2.65 MB` RAM; `AUROC = 1.0000` and `0.15%` critical-band False Discovery Rate across `10,800` seeded Monte Carlo trials in `research/smokescreen-benchmark/`).
   - Includes a zero-CDN, single-file offline HTML/JS browser verifier (`palm_auditor.html`) with built-in FIPS 180-4 `SHA-256` fallback for `file://` execution on phones and air-gapped laptops.
2. **Byte-Pinned Quotation-Integrity Verifier (`src/models/quotation_verifier.py`, `src/pipeline/quotation_review.py`):**
   - Bounded `250,000`-cell Needleman–Wunsch exact, whitespace-normalized, and interpolated-carrier verifier (`research/quotation-integrity/`).
   - Enforces a strict epistemic firewall: even a `100%` byte-exact quote retains `semantic_support="not_assessed"`, `deployment_authorized=False`, and `requires_human_review=True`.
3. **Tri-Modal Semantic Citator (`semantic_citator/`):**
   - Detects contextual quote-mining where lexical overlap is `100%` yet causal arrows are inverted or logical consequents affirmed—combining **`dagitty`** causal graph edit distance (`evaluate_causal_topology.R`), **`Lean 4`** propositional proof checking (`lean_verification.lean`), and **`NumPyro` / `SimDesign`** sceptical replication posteriors (`simulation.R`).
4. **TruthVector Daubert Legal Forensics (`app.py`, `src/data_loader/ingestion_engine.py`, `src/pipeline/unified_document_graph.py`, `src/pipeline/hmm_ip_tracker.py`):**
   - `SHA-256` chain-of-custody document ingestion (`BATES`-stamp stripping), sliding-window syntactic dependency `z`-score anomaly scanning, and hybrid function-word/POS Hidden Markov Model structural plagiarism tracking.
5. **Sovereign African MoE Tonal & Script Sanctuary (`src/african_moe/`, `african_moe_app.py`):**
   - Custodian-consented canonical `NFC` composition lock preserving Yorùbá tonal minimal pairs, Kiswahili noun-class concords, Amharic Ge'ez *fidäl*, N'Ko/Adlam RTL joiners, and Khoisan clicks (`ǀ ǁ ǂ ǃ`) with zero raw source-body leakage.
6. **Classical, Biblical & Swarm Stylometrics (`src/models/stylometrist_node.py`, `src/pipeline/philologist.py`, `src/models/swarm_delta.py`):**
   - Cumulative morphological Burrows's Delta, transposition-aware Greek sequence alignment, Stan hierarchical scribal-fatigue models (`fatigue.stan`, `latent_sources.stan`), and multi-agent swarm provenance auditing (`src/pipeline/defense_review.py`).

---

## Evidentiary & Regulatory Scope (UPL-Safe by Design)

All `Synoptics` engines operate strictly as **report-only forensic and lexicometric instrumentation** (`mode="report_only"`, `requires_human_review=True`, `deployment_authorized=False`, `legal_conclusion="not_established"`) for licensed attorneys, judges, legislative drafters, and researchers. `Synoptics` never provides autonomous legal representation or legal advice.

---

## Quick Verification & Benchmark Reproduction

```bash
# Run core smokescreen, quotation-integrity, African MoE, and defense test suites
python -B -m pytest tests/test_block_quote_smokescreen.py tests/test_quotation_integrity.py tests/test_quotation_review.py tests/test_defense_review.py tests/test_african_moe.py -v

# Reproduce the 5-tier Smokescreen PoC & Delaware Title 6 Ch. 80-81 audit (~43s)
python -B research/smokescreen-benchmark/run_benchmarks.py

# Audit any local statute or brief offline (writes exclusive new SHA-256 JSON receipt)
python -B -m src.pipeline.block_quote_smokescreen \
  --input research/smokescreen-benchmark/sources/delaware_hb_aic_draft_2026.txt \
  --source-ref "audit:delaware-hb-4801530178" \
  --output reports/delaware_smokescreen_receipt.json
```

---

## Dual-Licensing Summary

- **Open Source (`$0` — `AGPL-3.0-or-later`):** This program is free software: you can redistribute it and/or modify it under the terms of the **GNU Affero General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version**. See [`LICENSE`](./LICENSE) for the full text. If you run a modified or network-hosted service using `Synoptics`, you must provide full Corresponding Source to network users under `AGPL-3.0 § 13`.
- **Commercial / OEM Enterprise:** To embed `Synoptics` into closed-source LegalTech SaaS, proprietary internal firm portals, or commercial products without `AGPL-3.0` copyleft obligations, see **[COMMERCIAL_LICENSE.md](./COMMERCIAL_LICENSE.md)**.
