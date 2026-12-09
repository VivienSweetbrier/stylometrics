import os
import json
import uuid
import time
import datetime
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = Path(os.environ.get("SYNOPTICS_DATA_DIR", str(BASE_DIR))).resolve()
DB_PATH = DATA_DIR / "threat_queue.db"
UPLOADS_DIR = DATA_DIR / "threat_uploads"
RESULTS_DIR = DATA_DIR / "threat_results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

_SQLITE_BUSY_TIMEOUT_MS = 5000


def _sanitize_filename(filename: str) -> str:
    """
    Strip directory components and reject traversal payloads (`..`, empty, control chars).
    """
    if not isinstance(filename, str) or not filename.strip() or "\x00" in filename:
        raise ValueError("Invalid filename.")
    # Normalize Windows and POSIX separators before extracting basename
    normalized = filename.replace("\\", "/")
    if ".." in Path(normalized).parts:
        raise ValueError(f"Path traversal rejected in filename: {filename!r}")
    safe_name = Path(normalized).name
    if not safe_name or safe_name in {".", ".."}:
        raise ValueError(f"Invalid filename after sanitization: {filename!r}")
    return safe_name


def _resolve_contained(base_dir: Path, relative_name: str) -> Path:
    base_resolved = base_dir.resolve()
    safe_name = _sanitize_filename(relative_name)
    target = (base_resolved / safe_name).resolve()
    if not target.is_relative_to(base_resolved):
        raise ValueError(f"Resolved path escapes containment root: {relative_name!r}")
    return target


def _get_db(*, isolation_level="DEFERRED"):
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(
        DB_PATH,
        timeout=_SQLITE_BUSY_TIMEOUT_MS / 1000.0,
        isolation_level=isolation_level,
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute(f"PRAGMA busy_timeout={_SQLITE_BUSY_TIMEOUT_MS}")
    conn.execute('''
        CREATE TABLE IF NOT EXISTS jobs (
            job_id TEXT PRIMARY KEY,
            module TEXT,
            s3_key TEXT,
            text_col TEXT,
            extra_data TEXT,
            status TEXT,
            error_message TEXT,
            created_at TEXT
        )
    ''')
    if isolation_level is not None:
        conn.commit()
    return conn


def init_db():
    """Initialize the SQLite WAL job queue schema."""
    conn = _get_db()
    conn.close()


def approve_job(job_id: str) -> None:
    """Transition a pending job to `approved_for_execution`."""
    conn = _get_db()
    try:
        conn.execute("UPDATE jobs SET status = 'approved_for_execution' WHERE job_id = ?", (job_id,))
        conn.commit()
    finally:
        conn.close()


def upload_to_s3(file_bytes, filename):
    """Store uploaded bytes under the confined upload directory (path-traversal safe)."""
    upload_dir = UPLOADS_DIR
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = _sanitize_filename(filename)
    s3_key = f"{uuid.uuid4()}_{safe_name}"
    file_path = _resolve_contained(upload_dir, s3_key)
    with open(file_path, "wb") as f:
        f.write(file_bytes)
    return s3_key


def resolve_upload_path(s3_key: str) -> Path:
    """Resolve an uploaded `s3_key` strictly inside `UPLOADS_DIR`."""
    return _resolve_contained(UPLOADS_DIR, s3_key)


def queue_job(module, s3_key, text_col=None, extra_data=None):
    job_id = str(uuid.uuid4())
    conn = _get_db()
    try:
        conn.execute(
            "INSERT INTO jobs (job_id, module, s3_key, text_col, extra_data, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                job_id,
                module,
                s3_key,
                text_col,
                json.dumps(extra_data or {}),
                "pending_review",
                datetime.datetime.now(datetime.timezone.utc).isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return job_id


def get_job_status(job_id):
    conn = _get_db()
    try:
        row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
    finally:
        conn.close()

    if not row:
        return None

    status = row["status"]
    error_message = row["error_message"] or ""

    payload = None
    if status == "completed":
        result_path = _resolve_contained(RESULTS_DIR, f"{job_id}.json")
        if result_path.exists():
            with open(result_path, "r", encoding="utf-8") as f:
                payload = json.load(f)

    return {
        "status": status,
        "result_payload": payload,
        "error_message": error_message,
    }


def fetch_pending_job():
    """
    Atomically claim a single `approved_for_execution` job using SQLite `BEGIN IMMEDIATE`
    + WAL mode, preventing duplicate job execution across concurrent workers.
    """
    max_retries = 5
    for attempt in range(max_retries):
        conn = _get_db(isolation_level=None)
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT * FROM jobs WHERE status = 'approved_for_execution' "
                "ORDER BY created_at ASC, rowid ASC LIMIT 1"
            ).fetchone()
            if not row:
                conn.execute("COMMIT")
                return None

            job_id = row["job_id"]
            cur = conn.execute(
                "UPDATE jobs SET status = 'processing' "
                "WHERE job_id = ? AND status = 'approved_for_execution'",
                (job_id,),
            )
            if cur.rowcount != 1:
                conn.execute("ROLLBACK")
                continue

            conn.execute("COMMIT")
            return {
                "job_id": job_id,
                "module": row["module"],
                "s3_key": row["s3_key"],
                "text_col": row["text_col"],
                "extra_data": json.loads(row["extra_data"]) if row["extra_data"] else {},
            }
        except sqlite3.OperationalError as exc:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            if "locked" in str(exc).lower() and attempt + 1 < max_retries:
                time.sleep(0.02 * (attempt + 1))
                continue
            raise
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
        finally:
            conn.close()
    return None


def complete_job(job_id, result_payload):
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    result_path = _resolve_contained(RESULTS_DIR, f"{job_id}.json")
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(result_payload, f)

    conn = _get_db()
    try:
        conn.execute("UPDATE jobs SET status = 'completed' WHERE job_id = ?", (job_id,))
        conn.commit()
    finally:
        conn.close()


def fail_job(job_id, error_message):
    conn = _get_db()
    try:
        conn.execute(
            "UPDATE jobs SET status = 'failed', error_message = ? WHERE job_id = ?",
            (str(error_message), job_id),
        )
        conn.commit()
    finally:
        conn.close()
