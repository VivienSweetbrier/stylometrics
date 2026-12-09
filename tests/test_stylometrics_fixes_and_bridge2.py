# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Comprehensive Regression & Bridge 2 Integration Suite for `stylometrics`:
  - Syntax, packaging, and Docker Python 3.11 checks
  - Path traversal & atomic SQLite WAL/BEGIN IMMEDIATE job queue concurrency
  - Security: fail-closed env password, SwarmTrace HTML escaping, Lean & dagitty sanitization
  - Performance & stubs: O(E) UnifiedDocumentGraph, semantic_citator real similarity + lifespan pool,
    homer_burrows_delta active feature count, vectorized stylometrist_node & swarm_delta
  - Bridge 2: pure-NumPy 384-D `debias_anisotropic_cone` + causal Morse glint-vs-step filter
"""

from __future__ import annotations

import ast
import asyncio
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
import ctypes
import importlib
import json
from pathlib import Path
import sqlite3
import tempfile
import time

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


# ==============================================================================
# 1. SYNTAX, PACKAGING & DOCKERFILE CHECKS
# ==============================================================================


def test_all_python_files_parse_cleanly():
    errors = []
    for path in REPO_ROOT.rglob("*.py"):
        if ".git" in path.parts or "__pycache__" in path.parts:
            continue
        try:
            ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=str(path))
        except SyntaxError as exc:
            errors.append((str(path.relative_to(REPO_ROOT)), exc.lineno, exc.msg))
    assert errors == [], f"Syntax errors found: {errors}"


def test_universal_orchestrator_parse_perseus_xml_rejects_invalid_and_accepts_valid(tmp_path):
    from src.pipeline.universal_orchestrator import OntologyEngineer

    bad_file = tmp_path / "not_xml.txt"
    bad_file.write_text("plain text without xml header", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid XML"):
        OntologyEngineer.parse_perseus_xml(bad_file)

    good_file = tmp_path / "treebank.xml"
    good_file.write_text('<?xml version="1.0"?><treebank><sentence/></treebank>', encoding="utf-8")
    res = OntologyEngineer.parse_perseus_xml(good_file)
    assert res["format"] == "xml_treebank"


def test_dockerfiles_use_python_311_and_requirements_reconciled():
    ui_df = (REPO_ROOT / "Dockerfile.ui").read_text(encoding="utf-8")
    worker_df = (REPO_ROOT / "Dockerfile.worker").read_text(encoding="utf-8")
    assert "FROM python:3.11" in ui_df
    assert "FROM python:3.11" in worker_df

    reqs = {
        line.strip().lower()
        for line in (REPO_ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    for pkg in ("numpy", "scipy", "networkx", "spacy", "matplotlib", "pydantic", "requests", "pytest"):
        assert pkg in reqs, f"Missing reconciled dependency in requirements.txt: {pkg}"


# ==============================================================================
# 2. JOB QUEUE: PATH TRAVERSAL + ATOMIC WAL CONCURRENCY
# ==============================================================================


def test_job_queue_blocks_path_traversal_and_claims_atomically(tmp_path, monkeypatch):
    import src.pipeline.job_queue as jq

    monkeypatch.setattr(jq, "DATA_DIR", tmp_path)
    monkeypatch.setattr(jq, "DB_PATH", tmp_path / "threat_queue.db")
    monkeypatch.setattr(jq, "UPLOADS_DIR", tmp_path / "threat_uploads")
    monkeypatch.setattr(jq, "RESULTS_DIR", tmp_path / "threat_results")
    jq.RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    # Traversal payloads must be rejected
    for bad_name in ("../escape.csv", "..\\escape.csv", "a/../../etc/passwd", "", "   ", "foo\x00.csv"):
        with pytest.raises(ValueError):
            jq.upload_to_s3(b"data", bad_name)

    # Legitimate filename is stored strictly inside UPLOADS_DIR
    s3_key = jq.upload_to_s3(b"col\nhello\n", "subdir/evidence.csv")
    resolved = jq.resolve_upload_path(s3_key)
    assert resolved.exists()
    assert resolved.resolve().is_relative_to(jq.UPLOADS_DIR.resolve())

    # Verify WAL journal mode is active
    conn = jq._get_db()
    mode = conn.execute("PRAGMA journal_mode").fetchone()[0].lower()
    conn.close()
    assert mode == "wal"

    # Concurrent worker claim test: 12 approved jobs claimed by 12 simultaneous threads
    job_ids = []
    for idx in range(12):
        jid = jq.queue_job("2. Sockpuppet Networks", s3_key, text_col="col", extra_data={"idx": idx})
        job_ids.append(jid)

    conn = jq._get_db()
    conn.execute("UPDATE jobs SET status = 'approved_for_execution'")
    conn.commit()
    conn.close()

    with ThreadPoolExecutor(max_workers=12) as pool:
        claimed = list(pool.map(lambda _: jq.fetch_pending_job(), range(12)))

    claimed_ids = [c["job_id"] for c in claimed if c is not None]
    assert len(claimed_ids) == 12
    assert set(claimed_ids) == set(job_ids)
    assert jq.fetch_pending_job() is None


# ==============================================================================
# 3. SECURITY FIXES: NO HARDCODED PASSWORD, HTML XSS ESCAPING, LEAN/DAGITTY
# ==============================================================================


def test_cyber_app_has_no_hardcoded_password_and_fails_closed():
    cyber_src = (REPO_ROOT / "cyber_app.py").read_text(encoding="utf-8")
    assert "ThreatAdmin2026" not in cyber_src
    assert "SYNOPTICS_ADMIN_PASSWORD" in cyber_src

    from src.pipeline.admin_auth import verify_admin_password

    # Fail closed when env var unset or empty
    assert verify_admin_password("ThreatAdmin2026", env={}) is False
    assert verify_admin_password("", env={}) is False
    assert verify_admin_password("anything", env={"SYNOPTICS_ADMIN_PASSWORD": ""}) is False
    # Correct env secret succeeds, wrong fails
    assert verify_admin_password("s3cr3t-pass", env={"SYNOPTICS_ADMIN_PASSWORD": "s3cr3t-pass"}) is True
    assert verify_admin_password("wrong", env={"SYNOPTICS_ADMIN_PASSWORD": "s3cr3t-pass"}) is False


def test_swarmtrace_html_report_escapes_xss_payloads(tmp_path):
    from swarmtrace_cli import generate_html_report

    xss_agent = '<script>alert("xss")</script>'
    xss_page = 'page"><img src=x onerror=alert(1)>'
    xss_pat = '<svg/onload=alert(2)>'
    summary = {
        "network_summary": {
            "node_count": 2,
            "edge_count": 1,
            "density": 0.5,
            "top_coordinator_hubs": [
                {
                    "agent": xss_agent,
                    "pagerank": 0.75,
                    "in_citations": 3,
                    "out_queries": 1,
                    "total_edits": 5,
                }
            ],
        },
        "cascades": {
            "c1": {
                "found": True,
                "pattern": xss_pat,
                "origin_agent": xss_agent,
                "unique_adopter_agents": 2,
                "total_time_span_hours": 1.2,
                "timeline": [
                    {
                        "elapsed_minutes": 0,
                        "agent": xss_agent,
                        "page": xss_page,
                        "timestamp": "2026-01-01T00:00:00Z",
                    }
                ],
            }
        },
    }
    out_html = tmp_path / "report.html"
    generate_html_report(summary, out_html, input_source='<script>bad()</script>.jsonl')
    rendered = out_html.read_text(encoding="utf-8")

    assert "<script>" not in rendered
    assert "<img src=x" not in rendered
    assert "<svg/onload" not in rendered
    assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in rendered


def test_semantic_citator_sanitizes_lean_and_dagitty_inputs():
    from semantic_citator.src.tasks import (
        execute_dagitty_task,
        execute_lean_task,
        sanitize_dagitty_payload,
        validate_lean_syntax,
    )

    # Valid Lean syntax passes
    valid_lean = "axiom A : Prop\naxiom B : Prop\ntheorem t (h : A -> B) (a : A) : B := h a\n"
    assert validate_lean_syntax(valid_lean) == valid_lean

    # Unsafe Lean payloads rejected BEFORE spawning subprocess
    for unsafe_lean in (
        "#eval IO.println \"pwn\"",
        "def main : IO Unit := IO.println \"pwn\"",
        "@[extern \"system\"] opaque run : String -> IO Unit",
        "import IO\naxiom A : Prop",
        "unsafe def f : Nat := 0",
        "axiom A : Prop\x00",
    ):
        with pytest.raises(ValueError):
            validate_lean_syntax(unsafe_lean)
        res = execute_lean_task(None, unsafe_lean) if not hasattr(execute_lean_task, "run") else execute_lean_task.run(unsafe_lean)
        assert res["proof_state"] == "rejected_unsafe_syntax"

    # Valid dagitty JSON passes
    good_dag = json.dumps({
        "source": [{"subject": "Smoking", "relation": "causes", "object": "Lung_Cancer"}],
        "destination": [{"subject": "Smoking", "relation": "causes", "object": "Lung_Cancer"}],
    })
    assert "Smoking" in sanitize_dagitty_payload(good_dag)

    # Injection payloads into dagitty rejected
    for bad_node in ('A -> B }\nsystem("id")\ndag { C', "X; rm -rf /", "123invalid", "A\"B"):
        bad_dag = json.dumps({
            "source": [{"subject": bad_node, "relation": "causes", "object": "Y"}],
            "destination": [],
        })
        with pytest.raises(ValueError):
            sanitize_dagitty_payload(bad_dag)
        res = execute_dagitty_task(None, bad_dag) if not hasattr(execute_dagitty_task, "run") else execute_dagitty_task.run(bad_dag)
        assert "rejected_unsafe_dagitty_payload" in res["error"]

    # R script also validates identifiers independently
    r_src = (REPO_ROOT / "semantic_citator" / "evaluate_causal_topology.R").read_text(encoding="utf-8")
    assert "validate_dag_ident" in r_src


# ==============================================================================
# 4. ALGORITHMIC BOTTLENECKS & STUBS
# ==============================================================================


def test_unified_document_graph_scan_is_linear_oe_and_accurate():
    from src.pipeline.unified_document_graph import UnifiedDocumentGraph

    udg = UnifiedDocumentGraph()
    n_sents = 600
    tok_idx = 0
    for s in range(n_sents):
        # Inject one anomalous syntactic structure in sentences 300..302
        is_anom = 300 <= s <= 302
        pos_seq = ["ADV", "ADJ", "VERB", "NOUN"] if is_anom else ["DET", "NOUN", "VERB", "NOUN"]
        rel_seq = ["advmod", "amod", "ccomp"] if is_anom else ["det", "nsubj", "dobj"]
        ids = []
        for pos in pos_seq:
            nid = f"N{tok_idx}"
            udg.graph.add_node(nid, text=f"w{tok_idx}", pos=pos, dep="dep", sentence=s)
            ids.append(nid)
            tok_idx += 1
        for k in range(3):
            # Sequence edges connect adjacent tokens; syntactic dependency edges connect head -> child
            udg.graph.add_edge(ids[k], ids[k + 1], edge_type="sequence")
        udg.graph.add_edge(ids[2], ids[0], edge_type="syntactic_dependency", relation=rel_seq[0])
        udg.graph.add_edge(ids[2], ids[1], edge_type="syntactic_dependency", relation=rel_seq[1])
        udg.graph.add_edge(ids[2], ids[3], edge_type="syntactic_dependency", relation=rel_seq[2])

    t0 = time.perf_counter()
    results = udg.scan_for_structural_anomalies(chunk_size=3)
    elapsed = time.perf_counter() - t0

    assert len(results) == n_sents - 2
    assert results[0]["range"] == "Sentences 300 to 302"
    assert results[0]["z_score"] > 5.0
    assert elapsed < 1.5, f"O(E) scan took too long ({elapsed:.3f}s)"


def test_semantic_citator_nodes_real_similarity_lean_newline_and_lifespan_pool():
    from semantic_citator.src.nodes import (
        assemble_lean_verification_script,
        semantic_node,
    )

    # 1. Lean newline join bug fixed (actual newlines, no literal "\\n")
    script = assemble_lean_verification_script({
        "source_axioms_lean_syntax": ["axiom P : Prop", "axiom Q : Prop"],
        "destination_theorem_lean_syntax": "theorem pq (h : P) : P := h",
    })
    assert "\\n" not in script
    assert script.splitlines() == [
        "axiom P : Prop",
        "axiom Q : Prop",
        "theorem pq (h : P) : P := h",
    ]

    # 2. semantic_node returns real (non-0.45-stub) similarity & variance
    same_res = asyncio.run(
        semantic_node({
            "quote_id": "q1",
            "raw_source_text": "The policy lowers inflation over three years. Output grows steadily.",
            "raw_citing_text": "The policy lowers inflation over three years. Output grows steadily.",
        })
    )["semantic_evaluation"]
    diff_res = asyncio.run(
        semantic_node({
            "quote_id": "q2",
            "raw_source_text": "The policy lowers inflation over three years. Output grows steadily.",
            "raw_citing_text": "The policy never reduces inflation and triggers severe recession. Unemployment surges.",
        })
    )["semantic_evaluation"]

    assert same_res["cosine_distance"] < 1e-6
    assert diff_res["cosine_distance"] > 0.2
    assert diff_res["cosine_distance"] != 0.45
    assert diff_res["polarity_delta"] > 0.0
    assert diff_res["cone_debiased"] is True

    # 3. FastAPI lifespan opens Postgres pool ONCE across multiple HTTP requests
    import semantic_citator.src.main as sc_main
    from fastapi.testclient import TestClient

    pool_opens = {"count": 0}
    compile_calls = {"count": 0}
    invoked = []

    class _FakeSnap:
        values = {
            "posterior_misuse_probability": 0.42,
            "credible_interval": [0.3, 0.55],
            "formal_evaluation": {"logical_contradiction": False},
            "causal_evaluation": {"topological_edit_distance": 1},
        }
        next = ()

    class _FakeGraph:
        async def ainvoke(self, state, config=None):
            invoked.append((state["quote_id"], config))

        async def aget_state(self, config):
            return _FakeSnap()

    @asynccontextmanager
    async def _fake_pool():
        pool_opens["count"] += 1
        yield object()

    async def _fake_compile(pool):
        compile_calls["count"] += 1
        return _FakeGraph()

    orig_pool = sc_main.get_postgres_pool
    orig_compile = sc_main.compile_with_checkpointer
    sc_main.get_postgres_pool = _fake_pool
    sc_main.compile_with_checkpointer = _fake_compile
    try:
        with TestClient(sc_main.app) as client:
            r1 = client.post("/verify-quote/async", json={"quote_id": "q-1"})
            r2 = client.get("/verify-quote/status/q-1")
            r3 = client.get("/verify-quote/status/q-1")
            assert r1.status_code == 200
            assert r2.status_code == 200 and r2.json()["status"] == "completed"
            assert r3.status_code == 200
    finally:
        sc_main.get_postgres_pool = orig_pool
        sc_main.compile_with_checkpointer = orig_compile

    assert pool_opens["count"] == 1
    assert compile_calls["count"] == 1
    assert len(invoked) == 1


def test_homer_burrows_delta_uses_active_feature_count(tmp_path):
    from src.pipeline.homer_burrows_delta import run_burrows_delta

    db_dir = tmp_path / "a" / "b" / "c"
    db_dir.mkdir(parents=True)
    db_path = db_dir / "homer.db"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE words (id INTEGER PRIMARY KEY, text_source TEXT, pos TEXT)")
    # Only 5 distinct tags (< top_n_features=100)
    rows = []
    tags = ["NOUN", "VERB", "ADJ", "ADV", "PREP"]
    counts_by_book = {
        "Iliad_1": [40, 30, 15, 10, 5],
        "Iliad_2": [38, 32, 14, 11, 5],
        "Odyssey_1": [15, 20, 30, 20, 15],
    }
    wid = 1
    for book, counts in counts_by_book.items():
        for tag, cnt in zip(tags, counts):
            for _ in range(cnt):
                rows.append((wid, book, tag))
                wid += 1
    conn.executemany("INSERT INTO words VALUES (?, ?, ?)", rows)
    conn.commit()
    conn.close()

    res_df = run_burrows_delta(str(db_path), top_n_features=100)
    # With 5 active features, mean Manhattan Z-distance across 3 books is O(1.0), NOT shrunk by 20x!
    assert res_df is not None and not res_df.empty
    assert float(res_df["Raw_Delta"].max()) > 0.5


def test_vectorized_stylometrist_node_and_swarm_delta_parity(tmp_path):
    from src.models.stylometrist_node import compare_books, fetch_chunked_morphology
    from src.models.swarm_delta import SwarmDeltaEngine

    # 1. stylometrist_node vectorized chunking
    db_path = tmp_path / "mini.db"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE words (id INTEGER PRIMARY KEY, text_source TEXT, pos TEXT)")
    rows = []
    wid = 1
    for book, pattern in [
        ("ROM", ["N", "V", "P", "D", "N"]),
        ("GAL", ["N", "V", "P", "D", "N"]),
        ("TIT", ["A", "C", "A", "C", "R"]),
    ]:
        for i in range(250):
            rows.append((wid, book, pattern[i % len(pattern)]))
            wid += 1
    conn.executemany("INSERT INTO words VALUES (?, ?, ?)", rows)
    conn.commit()
    conn.close()

    chunks, labels, books = fetch_chunked_morphology(chunk_size=100, db_path=str(db_path))
    assert len(chunks) == 6  # 2 full 100-chunks per book; 50 remainder < 80 threshold
    assert books.count("ROM") == 2 and books.count("GAL") == 2 and books.count("TIT") == 2

    sims = compare_books("ROM", ["GAL", "TIT"], chunk_size=100, db_path=str(db_path))
    assert sims["GAL"] > sims["TIT"]

    # 2. SwarmDeltaEngine vectorized distance parity vs loop reference
    engine = SwarmDeltaEngine()
    corpus = {
        "a1": "the and of to in the and of, however, crucially!",
        "a2": "the and of to in the and of, however, notably!",
        "a3": "she would never go; why? because we can delve into it!",
        "a4": "furthermore, one may see two new men work long years.",
    }
    dist_df, z_df = engine.compute_burrows_delta(corpus)
    n_feat = z_df.shape[1]
    for a1 in corpus:
        for a2 in corpus:
            ref = float(np.sum(np.abs(z_df.loc[a1] - z_df.loc[a2])) / n_feat)
            assert abs(dist_df.loc[a1, a2] - ref) < 1e-12


# ==============================================================================
# 5. BRIDGE 2 SCAFFOLDS: 384-D CONE DEBIASING & CAUSAL MORSE FILTER
# ==============================================================================


def test_bridge2_384d_debias_anisotropic_cone_and_downstream_hooks():
    from src.models.anisotropic_debias import debias_anisotropic_cone
    from src.pipeline.node_phylogenetic_tree import compute_tradition_distance_matrix
    from src.pipeline.threat_clustering import ThreatClusteringEngine

    rng = np.random.default_rng(7)
    # Construct narrow anisotropic 384-D MiniLM-like cone (shared dominant direction + subtle signal)
    cone_axis = rng.normal(size=(1, 384))
    cone_axis /= np.linalg.norm(cone_axis)
    signal = rng.normal(scale=0.04, size=(12, 384))
    embs = np.repeat(cone_axis * 3.0, 12, axis=0) + signal

    debiased, stats = debias_anisotropic_cone(embs, num_pcs=2, prefer_darksnail=False)
    assert debiased.shape == (12, 384)
    assert stats["raw_mean_cosine"] > 0.85
    assert stats["debiased_mean_cosine"] < 0.25
    assert stats["unit_sphere_norm_error"] < 1e-5

    # Phylogenetic tree distance matrix hook
    dists_deb, cone_stats = compute_tradition_distance_matrix(list(embs), debias_cone=True, num_pcs=2)
    dists_raw, _ = compute_tradition_distance_matrix(list(embs), debias_cone=False)
    assert cone_stats is not None
    assert float(np.mean(dists_deb)) > float(np.mean(dists_raw))

    # ThreatClusteringEngine hook with stub 384-D encoder
    class _StubEncoder:
        def encode(self, texts, batch_size=32, show_progress_bar=False):
            out = []
            for idx, txt in enumerate(texts):
                local_rng = np.random.default_rng(100 + idx)
                offset = 0.08 * local_rng.normal(size=384)
                if "FRAUD" in txt:
                    offset = -0.8 * cone_axis[0] + 0.5 * local_rng.normal(size=384)
                out.append(cone_axis[0] * 3.0 + offset)
            return np.vstack(out)

    engine = ThreatClusteringEngine(model=_StubEncoder(), debias_cone=True, debias_num_pcs=2)
    docs = [{"id": f"d{i}", "text": f"normal email {i}"} for i in range(6)]
    df_c = engine.cluster_documents(docs)
    assert len(df_c) == 6
    assert engine.last_cone_stats is not None

    df_anom, brief = engine.detect_stylometric_anomaly(docs, "FRAUD wire transfer urgent")
    assert len(df_anom) == 7
    assert brief["cone_debiased"] is True
    assert brief["anomaly_score"] > 15.0


def test_bridge2_morse_causal_glint_vs_step_and_native_hooks():
    from src.pipeline.morse_gate_bridge import (
        CausalMorseGate1D,
        MORSE_GLINT_REJECTED,
        MORSE_STEP_MANEUVER,
        TriadMorseState,
        earthsnail_pick_changepoint,
        set_morse_native_overrides,
    )
    from src.pipeline.trajectory_drift import TrajectoryDriftDetector

    assert ctypes.sizeof(TriadMorseState) == 64

    # 1. Pure-Python 1-sample Morse fallback separates 1-turn glint from sustained step
    gate_glint = CausalMorseGate1D(variance=0.01, chi2_threshold=4.0, prefer_native=False)
    res_glint = gate_glint.filter_sequence([0.10, 0.11, 0.10, 2.50, 0.11, 0.10])
    assert res_glint["total_glints"] == 1
    assert res_glint["total_steps"] == 0
    assert res_glint["glint_indices"] == [4]

    gate_step = CausalMorseGate1D(variance=0.01, chi2_threshold=4.0, prefer_native=False)
    res_step = gate_step.filter_sequence([0.10, 0.11, 0.10, 2.50, 2.55, 2.52])
    assert res_step["total_steps"] == 1
    assert res_step["total_glints"] == 0
    assert res_step["step_indices"] == [4]

    # 2. TrajectoryDriftDetector with morse_filter=True suppresses 1-turn glint, confirms sustained shift,
    #    AND remains strictly causal (zero lookahead!)
    detector = TrajectoryDriftDetector(window_size=3, morse_filter=True, prefer_native_morse=False)
    base_turn = {"text": "the and of in to for with on at by from."}
    glitch_turn = {"text": "!!! ??? ### --- *** 12345 !!! ???"}
    shift_turn = {"text": "furthermore; however, delve crucially! specifically; notably!"}

    glint_trace = [base_turn, base_turn, base_turn, base_turn, base_turn, glitch_turn, base_turn, base_turn]
    glint_report = detector.analyze_agent_trajectory(glint_trace)
    assert glint_report["morse_summary"]["total_glints_rejected"] >= 1
    assert glint_report["morse_summary"]["total_steps_confirmed"] == 0
    assert [a for a in glint_report["alerts"] if a["type"] == "STYLE_SHIFT_REVIEW"] == []

    # Causality check under morse_filter=True
    prefix = [base_turn, base_turn, base_turn, base_turn, base_turn, shift_turn]
    future = [shift_turn, shift_turn, shift_turn]
    before = detector.analyze_agent_trajectory(prefix)
    after = detector.analyze_agent_trajectory(prefix + future)
    assert before["timeline"] == after["timeline"][: len(prefix)]
    assert before["alerts"] == [a for a in after["alerts"] if a["turn_index"] <= len(prefix)]
    assert after["morse_summary"]["total_steps_confirmed"] >= 1

    # 3. Native C-ABI hook dispatch (`triad-core` + `earthsnail`) via mock overrides
    hook_calls = {"triad": 0, "earthsnail": 0}

    def _mock_triad_step(state_ptr, obs, dt_ns):
        hook_calls["triad"] += 1
        return MORSE_STEP_MANEUVER if float(obs.value) > 1.0 else 0

    def _mock_es_pick(arr, n, sr, alg, p1, p2, p3, out_idx, out_peak, out_cf):
        hook_calls["earthsnail"] += 1
        out_idx._obj.value = 3
        out_peak._obj.value = 9.5
        return 0

    set_morse_native_overrides(
        triad_step_fn=_mock_triad_step,
        earthsnail_pick_fn=_mock_es_pick,
    )
    try:
        seq_res = detector.filter_causal_glint_vs_step([0.1, 0.2, 0.1, 2.0, 2.1], prefer_native=True)
        assert seq_res["backend"] == "triad_core_morse_1d"
        assert hook_calls["triad"] == 5
        assert hook_calls["earthsnail"] == 1
        assert seq_res["earthsnail_pick"]["pick_index"] == 3
    finally:
        set_morse_native_overrides(triad_step_fn=None, earthsnail_pick_fn=None)
