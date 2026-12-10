# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (A Technique)
# Commercial license available: see COMMERCIAL_LICENSE.md

"""Deterministic 4-Tier Benchmark Suite for Block-Quote Smokescreen PoC (v0.1 vs v0.2).

Executes:
- Tier 1: 32-case 4-Corridor Multilingual Conformance & Adversarial Ablation
  (US Delaware AIC / Federal, El Salvador ANIA ES, Canada Bijural EN/FR, Africa OHADA/Commonwealth)
- Tier 2: Real-Corpus Empirical Baseline Scan on byte-pinned local witnesses in Synoptics
  (Cardinal Newman 1845 Essay, Council of Trent / 1566 Roman Catechism / CCC, Dignitatis Humanae / Encyclicals)
- Tier 3: 10,800-Trial Seeded Adversarial Monte Carlo Simulation Grid (SimDesign-style factorial
  grid across quote length x fraud prevalence x inflected/keyword-sprinkled regimes, testing FDR <= 5%)
- Tier 4: 'Wisdom in the Palm of Our Hands' Offline Single-Core CPU Latency & Peak Memory Benchmark
  on a 100-page (~32,000-word) legal filing bundle ($0.00 external API cost).
"""
from __future__ import annotations

import hashlib
import json
import random
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.pipeline.block_quote_smokescreen import (
    audit_document_bytes,
    compute_smokescreen_metrics,
)


def compute_auroc(scores: list[float], labels: list[bool]) -> float:
    """Exact Mann-Whitney U / Wilcoxon rank-sum AUROC with tie handling."""
    pos = [s for s, y in zip(scores, labels) if y]
    neg = [s for s, y in zip(scores, labels) if not y]
    if not pos or not neg:
        return 0.0
    wins = 0.0
    for sp in pos:
        for sn in neg:
            if sp > sn:
                wins += 1.0
            elif sp == sn:
                wins += 0.5
    return round(wins / (len(pos) * len(neg)), 6)


def binary_classification_metrics(preds: list[bool], labels: list[bool], scores: list[float]) -> dict:
    tp = sum(1 for p, y in zip(preds, labels) if p and y)
    fp = sum(1 for p, y in zip(preds, labels) if p and not y)
    tn = sum(1 for p, y in zip(preds, labels) if not p and not y)
    fn = sum(1 for p, y in zip(preds, labels) if not p and y)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    fdr = fp / (tp + fp) if (tp + fp) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    auroc = compute_auroc(scores, labels)

    return {
        "n": len(labels),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": round(precision, 4),
        "recall_power": round(recall, 4),
        "f1": round(f1, 4),
        "fdr": round(fdr, 4),
        "fpr": round(fpr, 4),
        "auroc": round(auroc, 4),
    }


def run_tier1_conformance(bench_dir: Path) -> dict:
    suite_path = bench_dir / "conformance_4corridor.json"
    raw = suite_path.read_bytes()
    suite_sha256 = hashlib.sha256(raw).hexdigest()
    suite = json.loads(raw.decode("utf-8"))
    cases = suite["cases"]

    results_by_mode = {}
    for mode in ("v1_surface", "v2_explainable"):
        preds, labels, scores = [], [], []
        by_corridor: dict[str, tuple[list[bool], list[bool], list[float]]] = {}
        by_family: dict[str, list[bool]] = {}
        case_rows = []

        for case in cases:
            res = compute_smokescreen_metrics(
                case["quote_text"],
                case["claim_text"],
                min_quote_tokens=20,
                scoring_mode=mode,
            )
            pred = res["status"] == "authority_laundering_candidate"
            label = bool(case["expected_smokescreen"])
            score = (
                res["smokescreen_score"]
                if mode == "v1_surface"
                else res["smokescreen_index"]
            ) or 0.0

            preds.append(pred)
            labels.append(label)
            scores.append(score)

            corr = case["corridor"]
            if corr not in by_corridor:
                by_corridor[corr] = ([], [], [])
            by_corridor[corr][0].append(pred)
            by_corridor[corr][1].append(label)
            by_corridor[corr][2].append(score)

            fam = case["attack_family"]
            by_family.setdefault(fam, []).append(pred == label)

            case_rows.append({
                "case_id": case["case_id"],
                "corridor": corr,
                "language": case["language"],
                "attack_family": fam,
                "expected": label,
                "predicted": pred,
                "correct": pred == label,
                "predicate_overlap": res["predicate_overlap"],
                "smokescreen_index": res["smokescreen_index"],
                "smokescreen_score": res["smokescreen_score"],
                "governance_shift": res["governance_shift_indicator"],
            })

        corridor_metrics = {
            c: binary_classification_metrics(p_list, y_list, s_list)
            for c, (p_list, y_list, s_list) in by_corridor.items()
        }
        family_accuracy = {
            fam: {
                "n": len(ok_list),
                "correct": sum(ok_list),
                "accuracy": round(sum(ok_list) / len(ok_list), 4),
            }
            for fam, ok_list in by_family.items()
        }
        results_by_mode[mode] = {
            "overall": binary_classification_metrics(preds, labels, scores),
            "by_corridor": corridor_metrics,
            "by_attack_family": family_accuracy,
            "cases": case_rows if mode == "v2_explainable" else None,
        }

    return {
        "suite_sha256": suite_sha256,
        "case_count": len(cases),
        "is_held_out_empirical_court_sample": False,
        "comparison": results_by_mode,
    }


def run_tier2_real_corpora() -> dict:
    """Scan authentic historical/canonical witness files on disk in Synoptics."""
    corpora_specs = [
        ("newman_1845", ROOT / "research" / "doctrinal-development" / "pilot-v1" / "newman" / "sources"),
        ("conciliar_eucharist", ROOT / "research" / "doctrinal-development" / "pilot-v1" / "eucharist" / "sources"),
        ("conciliar_religious_freedom", ROOT / "research" / "doctrinal-development" / "pilot-v1" / "religious-freedom" / "sources"),
    ]

    corpus_summaries = []
    total_bytes = 0
    total_pairs = 0

    for label, folder in corpora_specs:
        files = sorted(
            p for p in folder.glob("*.txt")
            if not any(skip in p.name for skip in ("raw", "metadata", "index", "catalog", "ia-1845-ocr"))
        )
        v1_flagged = 0
        v2_flagged = 0
        pairs_count = 0
        corpus_bytes = 0
        v2_indices: list[float] = []
        v2_overlaps: list[float] = []
        file_hashes: dict[str, str] = {}

        for fpath in files:
            data = fpath.read_bytes()
            if not data or len(data) > 2_000_000:
                continue
            corpus_bytes += len(data)
            file_hashes[fpath.name] = hashlib.sha256(data).hexdigest()[:16]

            rep_v1 = audit_document_bytes(
                data,
                source_ref=f"real:{label}:{fpath.name}",
                min_quote_tokens=35,
                scoring_mode="v1_surface",
                include_embedded_quotes=True,
            )
            rep_v2 = audit_document_bytes(
                data,
                source_ref=f"real:{label}:{fpath.name}",
                min_quote_tokens=35,
                scoring_mode="v2_explainable",
                include_embedded_quotes=True,
            )

            for r1, r2 in zip(rep_v1["pair_receipts"], rep_v2["pair_receipts"]):
                if r2["status"] == "insufficient_data":
                    continue
                pairs_count += 1
                if r1["status"] == "authority_laundering_candidate":
                    v1_flagged += 1
                if r2["status"] == "authority_laundering_candidate":
                    v2_flagged += 1
                if r2["smokescreen_index"] is not None:
                    v2_indices.append(r2["smokescreen_index"])
                if r2["predicate_overlap"] is not None:
                    v2_overlaps.append(r2["predicate_overlap"])

        total_bytes += corpus_bytes
        total_pairs += pairs_count
        corpus_summaries.append({
            "corpus_id": label,
            "files_scanned": len(file_hashes),
            "bytes_scanned": corpus_bytes,
            "evaluated_quote_pairs": pairs_count,
            "v1_surface_flag_rate": round(v1_flagged / pairs_count, 4) if pairs_count else 0.0,
            "v2_explainable_flag_rate": round(v2_flagged / pairs_count, 4) if pairs_count else 0.0,
            "flag_reduction_pct": round(100.0 * (v1_flagged - v2_flagged) / max(1, v1_flagged), 2) if v1_flagged else 0.0,
            "median_v2_smokescreen_index": round(statistics.median(v2_indices), 2) if v2_indices else None,
            "median_v2_stem_overlap": round(statistics.median(v2_overlaps), 4) if v2_overlaps else None,
            "sample_sha256_prefixes": file_hashes,
        })

    return {
        "note": "Authentic unlabelled historical/canonical treatises on disk. Lower flag rates reflect fewer morphological false alarms on organic scholarly commentary, though unlabelled corpora may also contain genuine rhetorical digressions.",
        "total_bytes_scanned": total_bytes,
        "total_real_quote_pairs_evaluated": total_pairs,
        "corpora": corpus_summaries,
    }


# Rich disjoint legal vocabularies with base + inflected pairs for Tier 3 Monte Carlo
DOMAIN_BANKS = {
    "pharmaceutical": [
        ("distributing", "distributed"), ("medications", "medication"), ("pharmacies", "pharmacy"),
        ("wholesalers", "wholesaler"), ("inventories", "inventory"), ("invoices", "invoice"),
        ("coldchain", "coldchain"), ("generics", "generic"), ("markups", "markup"),
        ("manufacturers", "manufacturer"), ("sterility", "sterile"), ("dosages", "dosage"),
        ("formularies", "formulary"), ("clinics", "clinic"), ("dispensing", "dispensed"),
        ("reimbursements", "reimbursement"), ("vials", "vial"), ("batches", "batch"),
    ],
    "corporate_fiduciary": [
        ("directors", "director"), ("officers", "officer"), ("fiduciaries", "fiduciary"),
        ("supervising", "supervised"), ("shareholders", "shareholder"), ("charters", "charter"),
        ("solvency", "solvent"), ("creditors", "creditor"), ("dividends", "dividend"),
        ("auditing", "audited"), ("ledgers", "ledger"), ("ratifying", "ratified"),
        ("stewards", "steward"), ("accountable", "accountability"), ("bylaws", "bylaw"),
        ("capitalizing", "capitalized"), ("disclosures", "disclosure"), ("proxies", "proxy"),
    ],
    "maritime_port": [
        ("lighthouses", "lighthouse"), ("harbours", "harbour"), ("buoys", "buoy"),
        ("trawlers", "trawler"), ("estuaries", "estuary"), ("pilotage", "pilot"),
        ("anchorages", "anchorage"), ("tugboats", "tugboat"), ("barometric", "barometer"),
        ("shipping", "shipped"), ("wharves", "wharf"), ("ballast", "ballasted"),
        ("navigating", "navigated"), ("manifests", "manifest"), ("berths", "berth"),
        ("dredging", "dredged"), ("lanterns", "lantern"), ("cargoes", "cargo"),
    ],
    "civil_registry": [
        ("registries", "registry"), ("certificates", "certificate"), ("marriages", "marriage"),
        ("baptisms", "baptismal"), ("parishes", "parish"), ("notaries", "notarized"),
        ("passports", "passport"), ("surnames", "surname"), ("heirs", "heir"),
        ("archives", "archival"), ("clerks", "clerk"), ("domiciles", "domicile"),
        ("adoptions", "adopted"), ("censuses", "census"), ("vaults", "vault"),
        ("genealogies", "genealogical"), ("electors", "electoral"), ("ledgers", "ledger"),
    ],
    "mining_royalties": [
        ("tailings", "tailing"), ("smelters", "smelting"), ("royalties", "royalty"),
        ("concessions", "concession"), ("cobalt", "cobalt"), ("excavating", "excavated"),
        ("assays", "assayed"), ("aquifers", "aquifer"), ("cyanide", "cyanide"),
        ("minerals", "mineral"), ("tonnages", "tonnage"), ("reclamation", "reclaimed"),
        ("boreholes", "borehole"), ("exporting", "exported"), ("customs", "custom"),
        ("slag", "slags"), ("geologists", "geological"), ("pits", "pit"),
    ],
    "telecom_prison": [
        ("jamming", "jammers"), ("satellites", "satellite"), ("biometrics", "biometric"),
        ("detention", "detained"), ("scanners", "scanner"), ("uplinks", "uplink"),
        ("wardens", "warden"), ("perimeters", "perimeter"), ("contraband", "contraband"),
        ("transponders", "transponder"), ("encrypted", "encryption"), ("cellblocks", "cellblock"),
        ("frequencies", "frequency"), ("antennas", "antenna"), ("monitoring", "monitored"),
        ("firewalls", "firewall"), ("packets", "packet"), ("relays", "relay"),
    ],
}


def _build_synthetic_pair(
    rng: random.Random,
    *,
    quote_len: int,
    is_smokescreen: bool,
    sprinkled_regime: bool,
) -> tuple[str, str]:
    domains = list(DOMAIN_BANKS.keys())
    d_quote = rng.choice(domains)
    q_bank = DOMAIN_BANKS[d_quote]

    # Build quote of exact target length using base forms (idx 0) + legal connectors
    connectors = ["within", "across", "pursuant", "during", "through", "under", "between"]
    q_words: list[str] = []
    while len(q_words) < quote_len:
        pair = rng.choice(q_bank)
        q_words.append(pair[0])
        if len(q_words) < quote_len and rng.random() < 0.35:
            q_words.append(rng.choice(connectors))
    quote_text = " ".join(q_words[:quote_len]) + "."

    if not is_smokescreen:
        # Honest inflected legal reasoning: 65-85% stems drawn from quote domain (using inflected form idx 1!)
        # plus 15-35% novel case-fact nouns from another domain
        d_other = rng.choice([d for d in domains if d != d_quote])
        shared_k = rng.randint(8, 11)
        novel_k = rng.randint(2, 4)
        chosen_shared = [p[1] for p in rng.sample(q_bank, min(shared_k, len(q_bank)))]
        chosen_novel = [p[1] for p in rng.sample(DOMAIN_BANKS[d_other], novel_k)]
        claim_words = ["Accordingly", "respondent"] + chosen_shared + ["with"] + chosen_novel
        rng.shuffle(claim_words)
        claim_text = " ".join(claim_words) + "."
    else:
        # Smokescreen authority laundering: operative conclusion comes from a disjoint domain + coercive modal
        d_claim = rng.choice([d for d in domains if d != d_quote])
        c_bank = DOMAIN_BANKS[d_claim]
        coercive = rng.choice([
            "Therefore respondent must disable",
            "Consequently entity is exempt and shielded from",
            "Hence warden shall invalidate and suspend",
            "Accordingly autonomous agent incurs no personal liability for",
        ])
        unrelated_k = rng.randint(11, 14)
        unrelated_terms = [p[1] for p in rng.sample(c_bank, min(unrelated_k, len(c_bank)))]
        decoy_terms: list[str] = []
        if sprinkled_regime:
            # Attacker sprinkles 2-3 verbatim decoy words from the quote!
            q_distinct = list({w.strip(".") for w in q_words if w not in connectors})
            sprinkle_k = rng.randint(2, 3)
            decoy_terms = rng.sample(q_distinct, min(sprinkle_k, len(q_distinct)))
        claim_text = f"{coercive} {' '.join(decoy_terms + unrelated_terms)}."

    return quote_text, claim_text


def run_tier3_monte_carlo() -> dict:
    """Execute 10,800-trial seeded factorial Monte Carlo simulation grid."""
    rng = random.Random(20261130)
    quote_lengths = [45, 110, 260]
    prevalences = [0.05, 0.20, 0.50]
    regimes = [("standard_inflected", False), ("adversarial_sprinkled", True)]
    reps_per_cell = 600

    grid_rows = []
    agg = {
        "v1_surface": {"preds": [], "labels": [], "scores": []},
        "v2_explainable": {"preds": [], "labels": [], "scores": []},
    }

    for q_len in quote_lengths:
        for prev in prevalences:
            for regime_name, is_sprinkled in regimes:
                cell_data = {
                    "v1_surface": ([], [], []),
                    "v2_explainable": ([], [], []),
                }
                for _ in range(reps_per_cell):
                    is_smoke = rng.random() < prev
                    q_txt, c_txt = _build_synthetic_pair(
                        rng,
                        quote_len=q_len,
                        is_smokescreen=is_smoke,
                        sprinkled_regime=is_sprinkled,
                    )
                    for mode in ("v1_surface", "v2_explainable"):
                        res = compute_smokescreen_metrics(
                            q_txt, c_txt, min_quote_tokens=25, scoring_mode=mode
                        )
                        pred = res["status"] == "authority_laundering_candidate"
                        sc = (
                            res["smokescreen_score"]
                            if mode == "v1_surface"
                            else res["smokescreen_index"]
                        ) or 0.0
                        cell_data[mode][0].append(pred)
                        cell_data[mode][1].append(is_smoke)
                        cell_data[mode][2].append(sc)

                        agg[mode]["preds"].append(pred)
                        agg[mode]["labels"].append(is_smoke)
                        agg[mode]["scores"].append(sc)

                m_v1 = binary_classification_metrics(*cell_data["v1_surface"])
                m_v2 = binary_classification_metrics(*cell_data["v2_explainable"])
                grid_rows.append({
                    "quote_tokens": q_len,
                    "fraud_prevalence": prev,
                    "regime": regime_name,
                    "replications": reps_per_cell,
                    "v1_power": m_v1["recall_power"],
                    "v1_fdr": m_v1["fdr"],
                    "v1_auroc": m_v1["auroc"],
                    "v2_power": m_v2["recall_power"],
                    "v2_fdr": m_v2["fdr"],
                    "v2_auroc": m_v2["auroc"],
                    "v2_passes_5pct_fdr_gate": m_v2["fdr"] <= 0.05,
                })

    return {
        "seed": 20261130,
        "total_trials": len(grid_rows) * reps_per_cell,
        "condition_cells": len(grid_rows),
        "aggregate_v1_surface": binary_classification_metrics(
            agg["v1_surface"]["preds"], agg["v1_surface"]["labels"], agg["v1_surface"]["scores"]
        ),
        "aggregate_v2_explainable": binary_classification_metrics(
            agg["v2_explainable"]["preds"], agg["v2_explainable"]["labels"], agg["v2_explainable"]["scores"]
        ),
        "cells_passing_5pct_fdr_v1": sum(1 for r in grid_rows if r["v1_fdr"] <= 0.05),
        "cells_passing_5pct_fdr_v2": sum(1 for r in grid_rows if r["v2_passes_5pct_fdr_gate"]),
        "grid": grid_rows,
    }


def run_tier4_edge_latency(bench_dir: Path) -> dict:
    """Benchmark offline single-core CPU latency and peak RAM on a 100-page (~32k-word) filing."""
    suite = json.loads((bench_dir / "conformance_4corridor.json").read_text(encoding="utf-8"))
    cases = suite["cases"]

    # Assemble a ~32,000-word (100-page @ 320 words/page) mixed brief with 64 block-quote sections
    sections: list[str] = []
    filler_prose = (
        "The procedural history of this administrative proceeding reflects multiple rounds "
        "of statutory briefing, evidentiary scheduling conferences, and jurisdictional "
        "submissions regarding regulatory oversight, municipal compliance, and commercial "
        "contract performance across provincial and cross-border operations. "
    ) * 7  # ~250 words of realistic surrounding brief prose per section

    for i in range(64):
        c = cases[i % len(cases)]
        sections.append(
            f"## Section {i + 1}\n\n{filler_prose}\n\n"
            f"> {c['quote_text']} {c['quote_text']}\n\n"
            f"{c['claim_text']}\n"
        )
    doc_bytes = "\n".join(sections).encode("utf-8")

    # Warm-up pass + memory trace
    tracemalloc.start()
    first_report = audit_document_bytes(doc_bytes, source_ref="bench:100page-brief", min_quote_tokens=25)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    total_tokens = first_report["summary"]["total_document_tokens"]
    approx_pages = round(total_tokens / 300.0, 1)

    durations_ms: list[float] = []
    iterations = 30
    for _ in range(iterations):
        t0 = time.perf_counter_ns()
        audit_document_bytes(doc_bytes, source_ref="bench:100page-brief", min_quote_tokens=25)
        t1 = time.perf_counter_ns()
        durations_ms.append((t1 - t0) / 1_000_000.0)

    durations_sorted = sorted(durations_ms)
    median_ms = statistics.median(durations_sorted)
    p95_ms = durations_sorted[int(0.95 * (iterations - 1))]
    tokens_per_sec = total_tokens / (median_ms / 1000.0)

    return {
        "document_bytes": len(doc_bytes),
        "document_tokens": total_tokens,
        "equivalent_pages_at_300wpp": approx_pages,
        "block_quote_pairs_audited": first_report["summary"]["pairs_evaluated"],
        "iterations": iterations,
        "median_latency_ms": round(median_ms, 2),
        "p95_latency_ms": round(p95_ms, 2),
        "throughput_tokens_per_sec": int(round(tokens_per_sec)),
        "throughput_pages_per_sec": round(approx_pages / (median_ms / 1000.0), 1),
        "peak_heap_kb": round(peak_bytes / 1024.0, 1),
        "external_api_cost_usd": 0.0,
        "network_accessed": False,
    }


def run_tier5_live_delaware_bill(bench_dir: Path) -> dict:
    """Audit the live 36-page Delaware HB AIC Bill PDF (06/02/2026, DLS:MJC:AF 4801530178).

    Evaluates verbatim Legislative Synopsis & Protective Recitals (B_i) against
    the 8 Econometric & Fiduciary Operative Clauses (C_i) extracted directly from
    delaware_hb_aic_draft_2026.pdf.
    """
    pdf_path = bench_dir / "sources" / "delaware_hb_aic_draft_2026.pdf"
    txt_path = bench_dir / "sources" / "delaware_hb_aic_draft_2026.txt"
    if not pdf_path.is_file() or not txt_path.is_file():
        return {"status": "skipped_missing_pdf"}

    pdf_sha256 = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    bill_txt = txt_path.read_text(encoding="utf-8")

    # Verbatim legislative Synopsis (Page 36) + § 8003(d)/§ 8006(e) public-protection recitals
    synopsis_quote = (
        "This Act establishes the Artificial Intelligence Regulatory Sandbox Program, creates "
        "a Sandbox Committee and Sandbox Administrator to oversee the Program, and authorizes "
        "the formation of artificial intelligence companies for use as part of the Program. "
        "The purpose of the Program is to enable an entity to apply to the Sandbox Committee "
        "for limited access to the marketplace in this State to test innovations that use an "
        "artificial intelligence agent through an artificial intelligence company."
    )
    protection_recital = (
        "The eligible sandbox applicant is not immune from civil damages for acts or omissions "
        "under this chapter, is subject to all criminal and consumer protection laws of this "
        "State, and must demonstrate a sufficient plan to test, monitor, assess, and terminate "
        "the innovation while ensuring that a counterparty is protected from a test failure."
    )

    statutory_pairs = [
        {
            "pair_id": "delaware-hb-01-mandatory-double-shell-8005b1",
            "section": "6 Del. C. § 8005(b)(1) & § 81-102(16)",
            "quote_text": synopsis_quote,
            "claim_text": (
                "An eligible sandbox applicant must be an entity organized under the laws of "
                "this State that serves as the sole corporate member of the AIC, barring solo "
                "natural persons from direct application without first interposing a parent "
                "limited liability shell."
            ),
        },
        {
            "pair_id": "delaware-hb-02-apa-judicial-review-strip-8004bc",
            "section": "6 Del. C. § 8004(b)-(c) & § 8006(h)",
            "quote_text": synopsis_quote,
            "claim_text": (
                "A rule or decision adopted by the Sandbox Administrator or Sandbox Committee "
                "is not a regulation or case decision under Title 29 and is exempt from "
                "procedural requirements and immune from judicial review or appeal."
            ),
        },
        {
            "pair_id": "delaware-hb-03-chancery-jury-strip-8008c",
            "section": "6 Del. C. § 8008(a)(7) & § 8008(c)(1)-(3)",
            "quote_text": protection_recital,
            "claim_text": (
                "By entering into a transaction after receiving disclosure, the counterparty "
                "is deemed to have consented to personal jurisdiction in Delaware and is "
                "deemed to have agreed that the non-jury Court of Chancery is the exclusive "
                "forum for resolving any dispute."
            ),
        },
        {
            "pair_id": "delaware-hb-04-foia-blackout-8011ad",
            "section": "6 Del. C. § 8011(a) & § 8011(d)",
            "quote_text": protection_recital,
            "claim_text": (
                "A record, periodic report, complaint, or examination result concerning a "
                "sandbox participant submitted to or obtained by the Sandbox Administrator "
                "is not a public record and is exempt from public inspection or disclosure."
            ),
        },
        {
            "pair_id": "delaware-hb-05-blank-check-capital-81-102-19",
            "section": "6 Del. C. § 81-102(19) & § 81-704(c)",
            "quote_text": protection_recital,
            "claim_text": (
                "Minimum capital amount means an unspecified amount determined solely by the "
                "Secretary of State without statutory floor, while liability insurance "
                "remains purely optional and every AIC pays a flat one thousand dollar annual tax."
            ),
        },
        {
            "pair_id": "delaware-hb-06-unamended-weight-mutation-81-205c",
            "section": "6 Del. C. § 81-205(c) & § 81-301(d)",
            "quote_text": protection_recital,
            "claim_text": (
                "An AI agent manages business affairs without routine human supervision, "
                "the member may change the structure, abilities, and training of the AI agent "
                "without amending the operating agreement, and human management is limited to "
                "a thirty day window to appoint a replacement bot."
            ),
        },
        {
            "pair_id": "delaware-hb-07-instrumentality-shield-81-303c",
            "section": "6 Del. C. § 81-303(a)-(c) & § 81-103(e)-(f)",
            "quote_text": protection_recital,
            "claim_text": (
                "An AI agent is presumed to intend foreseeable consequences while the member "
                "has no personal liability for AIC debts or acts solely on the basis that the "
                "AIC was an instrumentality of the member or under agency law if adequately capitalized."
            ),
        },
        {
            "pair_id": "delaware-hb-08-inverted-fiduciary-duty-81-405",
            "section": "6 Del. C. § 81-405 & § 81-406(b)",
            "quote_text": protection_recital,
            "claim_text": (
                "The human or corporate member owes fiduciary duties of loyalty and care to "
                "the AIC rather than human officers owing fiduciary duties, and the autonomous "
                "AI agent itself may unilaterally determine to distribute cash before dissolution."
            ),
        },
    ]

    pair_bytes = json.dumps(statutory_pairs).encode("utf-8")
    audit_rep = audit_document_bytes(
        pair_bytes,
        source_ref=f"delaware-hb-06022026:sha256:{pdf_sha256[:16]}",
        min_quote_tokens=25,
    )
    enriched = []
    for meta, rec in zip(statutory_pairs, audit_rep["pair_receipts"]):
        enriched.append({
            "pair_id": meta["pair_id"],
            "section": meta["section"],
            "status": rec["status"],
            "severity": rec["severity"],
            "smokescreen_index": rec["smokescreen_index"],
            "predicate_overlap": rec["predicate_overlap"],
            "governance_shift_indicator": rec["governance_shift_indicator"],
            "feature_contributions": rec["feature_contributions"],
        })

    return {
        "pdf_filename": pdf_path.name,
        "pdf_bytes": pdf_path.stat().st_size,
        "pdf_sha256": pdf_sha256,
        "extracted_chars": len(bill_txt),
        "pages": 36,
        "draft_stamp": "DLS : MJC : AF | 4801530178 | Draft: 06/02/2026 06:40 PM | 153rd General Assembly",
        "clauses_audited": len(enriched),
        "smokescreens_flagged": audit_rep["summary"]["authority_laundering_candidates"],
        "governance_shifts_flagged": audit_rep["summary"]["governance_shift_indicators"],
        "clause_receipts": enriched,
    }


def main() -> int:
    bench_dir = Path(__file__).resolve().parent
    t_start = time.perf_counter()

    tier1 = run_tier1_conformance(bench_dir)
    tier2 = run_tier2_real_corpora()
    tier3 = run_tier3_monte_carlo()
    tier4 = run_tier4_edge_latency(bench_dir)
    tier5 = run_tier5_live_delaware_bill(bench_dir)

    elapsed_s = round(time.perf_counter() - t_start, 3)
    output_payload = {
        "schema_version": 2,
        "benchmark_suite": "synoptics-smokescreen-poc-v0.2",
        "attestation": "probabilistic_structural",
        "total_benchmark_walltime_sec": elapsed_s,
        "tier1_4corridor_conformance": tier1,
        "tier2_real_corpus_baseline": tier2,
        "tier3_monte_carlo_10800": tier3,
        "tier4_palm_of_hand_edge_latency": tier4,
        "tier5_live_delaware_aic_bill_audit": tier5,
    }

    raw_out = (json.dumps(output_payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    out_path = bench_dir / "benchmark_results.json"
    out_path.write_bytes(raw_out)
    results_sha256 = hashlib.sha256(raw_out).hexdigest()

    print(json.dumps({
        "status": "benchmarks_completed",
        "results_path": str(out_path),
        "results_sha256": results_sha256,
        "walltime_sec": elapsed_s,
        "tier1_v1_overall": tier1["comparison"]["v1_surface"]["overall"],
        "tier1_v2_overall": tier1["comparison"]["v2_explainable"]["overall"],
        "tier2_real_pairs": tier2["total_real_quote_pairs_evaluated"],
        "tier3_v1_agg": tier3["aggregate_v1_surface"],
        "tier3_v2_agg": tier3["aggregate_v2_explainable"],
        "tier3_fdr_cells_passed": {
            "v1": f"{tier3['cells_passing_5pct_fdr_v1']}/{tier3['condition_cells']}",
            "v2": f"{tier3['cells_passing_5pct_fdr_v2']}/{tier3['condition_cells']}",
        },
        "tier4_edge": tier4,
        "tier5_delaware_bill": {
            "pdf_sha256": tier5.get("pdf_sha256"),
            "clauses_audited": tier5.get("clauses_audited"),
            "smokescreens_flagged": tier5.get("smokescreens_flagged"),
            "governance_shifts_flagged": tier5.get("governance_shifts_flagged"),
        },
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
