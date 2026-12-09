import json
import re
import subprocess
from typing import Any, Dict, List

try:
    from celery import Celery
except ImportError:
    Celery = None


_SAFE_DAG_IDENT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
_MAX_LEAN_BYTES = 32768
_FORBIDDEN_LEAN_PATTERNS = (
    re.compile(r"\b#eval\b"),
    re.compile(r"\b#check_failure\b"),
    re.compile(r"\b#run_cmd\b"),
    re.compile(r"\b#guard_msgs\b"),
    re.compile(r"\bIO\."),
    re.compile(r"\bSystem\."),
    re.compile(r"\bProcess\b"),
    re.compile(r"\bFilePath\b"),
    re.compile(r"@\s*\[\s*extern\b"),
    re.compile(r"\bextern\b"),
    re.compile(r"\bunsafe\b"),
    re.compile(r"\bimplemented_by\b"),
    re.compile(r"\bopen\s+IO\b"),
    re.compile(r"\bimport\s+IO\b"),
    re.compile(r"\bdef\s+main\b"),
    re.compile(r"\bpartial\s+def\b"),
    re.compile(r"\bmacro_rules\b"),
    re.compile(r"\belab\b"),
    re.compile(r"\brun_cmd\b"),
)


def validate_lean_syntax(lean_syntax: str) -> str:
    """
    Fail-closed validator rejecting dangerous IO, FFI, metaprogramming, or shell-execution
    constructs in LLM-generated Lean 4 syntax before passing it to `lean --stdin`.
    """
    if not isinstance(lean_syntax, str) or not lean_syntax.strip():
        raise ValueError("Lean syntax must be a non-empty string.")
    if "\x00" in lean_syntax:
        raise ValueError("Null byte rejected in Lean syntax.")
    if len(lean_syntax.encode("utf-8")) > _MAX_LEAN_BYTES:
        raise ValueError(f"Lean syntax exceeds maximum size ({_MAX_LEAN_BYTES} bytes).")
    for pat in _FORBIDDEN_LEAN_PATTERNS:
        if pat.search(lean_syntax):
            raise ValueError(
                f"Rejected unsafe Lean construct matching forbidden pattern: {pat.pattern}"
            )
    return lean_syntax


def sanitize_dagitty_payload(payload_json: str) -> str:
    """
    Validate and re-serialize a JSON causal-triple payload so every `subject` and `object`
    node name is strictly a safe identifier (`^[A-Za-z][A-Za-z0-9_]{0,63}$`), preventing
    DSL/code injection into R `dagitty()`.
    """
    if not isinstance(payload_json, str):
        raise ValueError("Dagitty payload must be a JSON string.")
    data = json.loads(payload_json)
    if not isinstance(data, dict):
        raise ValueError("Dagitty payload root must be a JSON object.")

    def _clean_triples(raw_list: Any, side: str) -> List[Dict[str, str]]:
        if raw_list is None:
            return []
        if not isinstance(raw_list, list):
            raise ValueError(f"Dagitty '{side}' triples must be a list.")
        cleaned: List[Dict[str, str]] = []
        for idx, item in enumerate(raw_list):
            if not isinstance(item, dict):
                raise ValueError(f"Invalid triple at {side}[{idx}].")
            subj = str(item.get("subject", "")).strip()
            obj = str(item.get("object", "")).strip()
            rel = str(item.get("relation", "causes")).strip()
            if not _SAFE_DAG_IDENT_RE.match(subj):
                raise ValueError(f"Unsafe dagitty subject identifier at {side}[{idx}]: {subj!r}")
            if not _SAFE_DAG_IDENT_RE.match(obj):
                raise ValueError(f"Unsafe dagitty object identifier at {side}[{idx}]: {obj!r}")
            if not _SAFE_DAG_IDENT_RE.match(rel):
                raise ValueError(f"Unsafe dagitty relation identifier at {side}[{idx}]: {rel!r}")
            cleaned.append({"subject": subj, "relation": rel, "object": obj})
        return cleaned

    sanitized = {
        "source": _clean_triples(data.get("source"), "source"),
        "destination": _clean_triples(data.get("destination"), "destination"),
    }
    return json.dumps(sanitized, separators=(",", ":"))


if Celery is not None:
    celery_app = Celery(
        "verification_workers",
        broker="redis://localhost:6379/0",
        backend="redis://localhost:6379/1",
    )
    celery_app.conf.task_time_limit = 10
    celery_app.conf.task_soft_time_limit = 8

    def _task_decorator(**kwargs):
        return celery_app.task(**kwargs)
else:
    celery_app = None

    def _task_decorator(**kwargs):
        def _wrap(fn):
            return fn
        return _wrap


@_task_decorator(name="execute_dagitty", bind=True)
def execute_dagitty_task(self, payload_json: str) -> dict:
    try:
        safe_payload = sanitize_dagitty_payload(payload_json)
    except (ValueError, json.JSONDecodeError) as exc:
        return {
            "topological_edit_distance": -1,
            "omitted_confounders": -1,
            "reversed_edges": -1,
            "error": f"rejected_unsafe_dagitty_payload: {exc}",
        }
    try:
        result = subprocess.run(
            ["Rscript", "evaluate_causal_topology.R", safe_payload],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            return json.loads(result.stdout)
        return {
            "topological_edit_distance": -1,
            "omitted_confounders": -1,
            "reversed_edges": -1,
            "error": result.stderr.strip(),
        }
    except subprocess.TimeoutExpired:
        return {"error": "R subprocess timeout"}


@_task_decorator(name="execute_lean", bind=True)
def execute_lean_task(self, lean_syntax: str) -> dict:
    try:
        safe_lean = validate_lean_syntax(lean_syntax)
    except ValueError as exc:
        return {
            "logical_contradiction": True,
            "proof_state": "rejected_unsafe_syntax",
            "error_trace": str(exc),
        }
    try:
        # Pure type-checking via `--stdin` (never `--run`, which executes IO `main`)
        result = subprocess.run(
            ["lean", "--stdin"],
            input=safe_lean,
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            return {"logical_contradiction": False, "proof_state": "verified"}
        return {
            "logical_contradiction": True,
            "proof_state": "falsified",
            "error_trace": result.stderr.strip(),
        }
    except subprocess.TimeoutExpired:
        return {"logical_contradiction": False, "proof_state": "timeout"}
