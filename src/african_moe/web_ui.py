# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (A Technique)
# Commercial license available: see COMMERCIAL_LICENSE.md

"""Zero-dependency pure-Python Web UI for the Sovereign African Micro-Expert Sanctuary.

Bypasses Python 3.14 Streamlit/Tornado freezes using stdlib http.server + live SQLite!
Run with:
    python -m src.african_moe.web_ui
"""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sys
import tempfile
import urllib.parse
import webbrowser

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.african_moe.edge_sanctuary import build_default_african_sanctuary
from src.african_moe.sovereign_intake import NativeMorphemeTokenizer

_TMP = tempfile.mkdtemp(prefix="african_moe_webui_")
_SHARD = Path(_TMP) / "african_sanctuary.db"
PARISH, CORPORA = build_default_african_sanctuary(_SHARD)
TOKENIZER = NativeMorphemeTokenizer()

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Synoptics × Sweetbrier: Sovereign African Micro-Expert Sanctuary</title>
<style>
  body { background:#0d1117; color:#e6edf3; font-family:system-ui,-apple-system,sans-serif; max-width:980px; margin:2rem auto; padding:0 1.2rem; }
  h1 { color:#79c0ff; margin-bottom:0.2rem; }
  .sub { color:#8b949e; margin-bottom:1.5rem; font-size:0.92rem; }
  .pills button { background:#161b22; color:#c9d1d9; border:1px solid #30363d; border-radius:6px; padding:6px 11px; margin:0 6px 8px 0; cursor:pointer; }
  .pills button:hover { border-color:#58a6ff; color:#fff; }
  .row { display:flex; gap:8px; margin:12px 0 18px; }
  input { flex:1; background:#161b22; color:#fff; border:1px solid #30363d; border-radius:6px; padding:10px 12px; font-size:1rem; }
  .primary { background:#238636; color:#fff; border:none; border-radius:6px; padding:10px 18px; font-weight:600; cursor:pointer; }
  .grid { display:grid; grid-template-columns:repeat(3, 1fr); gap:12px; }
  .card { background:#161b22; border:1px solid #30363d; border-radius:8px; padding:14px; }
  .card h3 { margin:0 0 8px; font-size:0.98rem; color:#58a6ff; }
  pre { background:#010409; border:1px solid #30363d; border-radius:6px; padding:10px; overflow-x:auto; font-size:0.82rem; color:#a5d6ff; }
  .ok { color:#3fb950; font-weight:700; }
  .warn { color:#d29922; font-weight:700; }
</style>
</head>
<body>
  <h1>🌍 Synoptics × Sweetbrier: African Micro-Expert Sanctuary</h1>
  <div class="sub">Zero-Streamlit Pure Python 3.14 Server • 12 KB WITHOUT ROWID SQLite Shard • Quorum 3/3 (s💠FI🅰 swee☦brier, Hermes, Sock 🧦)</div>
  <div class="pills">
    <button onclick="setQ('Abeg my belle dey hot well well, kí ni ìtọ́jú ibà àti oògùn?')">Naija + Yorùbá Code-Switch</button>
    <button onclick="setQ('ọkọ́ ni irinṣẹ́ àgbẹ̀ lóko')">Yorùbá Hoe (ọkọ́)</button>
    <button onclick="setQ('ከፍተኛ ትኩሳት እና የወባ ምልክት ላለበት ሕፃን ምን መድኃኒት ይሰጣል?')">Amharic (አማርኛ)</button>
    <button onclick="setQ('Kwa homa kali na malaria kwa watoto, dawa ni gani?')">Kiswahili</button>
    <button onclick="setQ('ǃʼakwako ǂʼetsʼa ǀʼaa ishoko?')">Hadza Clicks (ǃ ǂ ǀ)</button>
    <button onclick="setQ('Uncharted rare syndrome XYZ-99')">Deadlock (&le;300B SMS)</button>
  </div>
  <div class="row">
    <input id="q" value="Abeg my belle dey hot well well, kí ni ìtọ́jú ibà àti oògùn?" />
    <button class="primary" onclick="runQ()">Route Query</button>
  </div>
  <div class="grid" id="cards"></div>
  <h4>Raw Verification &amp; Wire Receipt (`probabilistic_structural`):</h4>
  <pre id="raw"></pre>
<script>
function setQ(v){ document.getElementById('q').value = v; runQ(); }
async function runQ(){
  const q = document.getElementById('q').value;
  const r = await fetch('/api/route?q=' + encodeURIComponent(q));
  const d = await r.json();
  document.getElementById('cards').innerHTML = `
    <div class="card"><h3>⚡ Hermes Clade Router</h3>
      <div><b>Experts:</b> ${d.experts.join(', ')}</div>
      <div><b>Code-Switch:</b> ${d.code_switched} (λ=${d.lyapunov})</div>
      <div><b>GGUFs:</b> ${d.ggufs.join(', ')}</div>
    </div>
    <div class="card"><h3>💠 s💠FI🅰 Tonal &amp; Span Gate</h3>
      <div><b>Compression:</b> ${d.fertility.token_compression_ratio}x (${d.fertility.quadratic_attention_speedup}x O(L²))</div>
      <div><b>Box Attested:</b> <span class="${d.permissible?'ok':'warn'}">${d.permissible}</span></div>
    </div>
    <div class="card"><h3>🧦 Sock Edge Sanctuary</h3>
      <div><b>Resolved At:</b> ${d.level}</div>
      <div><b>Class:</b> <span class="${d.permissible?'ok':'warn'}">${d.epistemic_class}</span></div>
      <div><b>Egress Wire:</b> ${d.wire_size} bytes</div>
    </div>`;
  document.getElementById('raw').textContent = JSON.stringify(d, null, 2);
}
runQ();
</script>
</body>
</html>
"""


class SanctuaryHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return  # Keep console clean

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/route":
            qs = urllib.parse.parse_qs(parsed.query)
            q = qs.get("q", [""])[0]
            ruling = PARISH.process_query(q)
            fertility = TOKENIZER.estimate_fertility_savings(q, ruling.routing.primary_iso)
            payload = {
                "query": q,
                "permissible": ruling.is_permissible,
                "epistemic_class": ruling.epistemic_class,
                "level": ruling.resolved_at_level,
                "experts": ruling.routing.selected_experts,
                "ggufs": ruling.gguf_experts_invoked,
                "code_switched": ruling.routing.code_switched,
                "lyapunov": ruling.routing.lyapunov_lambda,
                "fertility": fertility,
                "wire_size": ruling.escalation_wire_size,
                "wire_packet": ruling.escalation_wire_bytes.decode("utf-8") if ruling.escalation_wire_bytes else None,
                "citation_receipt": ruling.citation_receipt,
            }
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
            return

        body = HTML_PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)


def main(port: int = 8765) -> None:
    url = f"http://127.0.0.1:{port}"
    server = HTTPServer(("127.0.0.1", port), SanctuaryHandler)
    print(f"🌍 Sanctuary Live at {url} (Zero Streamlit bloat! Press Ctrl+C to stop)")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSanctuary stopped cleanly.")


if __name__ == "__main__":
    main()
