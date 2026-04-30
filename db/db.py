# db.py
from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple, List
from collections import defaultdict
from typing import DefaultDict

from typing import Dict, Any, List, Optional
from collections import defaultdict

def utc_now_iso() -> str:
    """Return the current UTC timestamp as an ISO 8601 string."""
    return datetime.now(timezone.utc).isoformat()


def _json_dumps(obj: Any) -> str:
    """Serialize a Python object to JSON for SQLite storage."""
    return json.dumps(obj, ensure_ascii=False)


@contextmanager
def connect(db_path: str):
    """Yield a SQLite connection with WAL, foreign keys, and auto commit/rollback handling."""
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_issues_for_run_page(db_path: str, run_id: str, page: int) -> None:
    """Delete all persisted issue rows for one run/page pair."""
    with connect(db_path) as conn:
        conn.execute("DELETE FROM issues WHERE run_id=? AND page=?", (run_id, int(page)))


def insert_issue(
    db_path: str,
    *,
    run_id: str,
    page: int,
    x: float,
    y: float,
    w: float,
    h: float,
    category: str,
    issue_type: str,
    message: Optional[str] = None,
    found: Optional[str] = None,
    suggestion: Optional[str] = None,
    severity: Optional[str] = None,
    confidence: Optional[float] = None,
    data: Optional[Dict[str, Any]] = None,
    created_at: Optional[str] = None,
) -> str:
    """Insert one issue record for a run page and return the generated issue ID."""
    issue_id = str(uuid.uuid4())
    created_at = created_at or utc_now_iso()

    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO issues (
              issue_id, run_id, page,
              x, y, w, h,
              category, issue_type,
              message, found, suggestion, severity, confidence,
              data_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                issue_id,
                run_id,
                int(page),
                float(x), float(y), float(w), float(h),
                category,
                issue_type,
                message,
                found,
                suggestion,
                severity,
                float(confidence) if confidence is not None else None,
                _json_dumps(data) if data is not None else None,
                created_at,
            ),
        )
    return issue_id




import json, uuid
from datetime import datetime

def insert_wettbewerb_product(db_path: str, row: dict):
    """Insert or update one extracted Wettbewerb product row in `wettbewerb_products`."""
    with connect(db_path) as conn:
        conn.execute("""
            INSERT INTO wettbewerb_products (
              product_id, upload_id, run_id, document_id,
              run_page, doc_page, product_index,

              bbox_x, bbox_y, bbox_w, bbox_h,

              category_path, category_conf,
              brand_norm, product_name_norm, size_norm, count_norm,
              brand_raw, product_name_raw, size_raw, count_raw,

              price_regular, price_offer, price_member,
              unit_price_regular_value, unit_price_offer_value, unit_price_member_value,
              unit_price_unit, price_member_label,

              promo_type, promo_details,
              key_tokens_json, match_text,

              product_json, extracted_at
            ) VALUES (
              :product_id, :upload_id, :run_id, :document_id,
              :run_page, :doc_page, :product_index,

              :bbox_x, :bbox_y, :bbox_w, :bbox_h,

              :category_path, :category_conf,
              :brand_norm, :product_name_norm, :size_norm, :count_norm,
              :brand_raw, :product_name_raw, :size_raw, :count_raw,

              :price_regular, :price_offer, :price_member,
              :unit_price_regular_value, :unit_price_offer_value, :unit_price_member_value,
              :unit_price_unit, :price_member_label,

              :promo_type, :promo_details,
              :key_tokens_json, :match_text,

              :product_json, :extracted_at
            )
            ON CONFLICT(run_id, document_id, doc_page, product_index)
            DO UPDATE SET

              bbox_x=excluded.bbox_x,
              bbox_y=excluded.bbox_y,
              bbox_w=excluded.bbox_w,
              bbox_h=excluded.bbox_h,

              category_path=excluded.category_path,
              category_conf=excluded.category_conf,
              brand_norm=excluded.brand_norm,
              product_name_norm=excluded.product_name_norm,
              size_norm=excluded.size_norm,
              count_norm=excluded.count_norm,

              price_regular=excluded.price_regular,
              price_offer=excluded.price_offer,
              price_member=excluded.price_member,

              unit_price_regular_value=excluded.unit_price_regular_value,
              unit_price_offer_value=excluded.unit_price_offer_value,
              unit_price_member_value=excluded.unit_price_member_value,
              unit_price_unit=excluded.unit_price_unit,
              price_member_label=excluded.price_member_label,

              promo_type=excluded.promo_type,
              promo_details=excluded.promo_details,
              key_tokens_json=excluded.key_tokens_json,
              match_text=excluded.match_text,
              product_json=excluded.product_json,
              extracted_at=excluded.extracted_at
        """, row)










def _bbox_array_to_xywh(bb: Any) -> Optional[Tuple[float, float, float, float]]:
    """
    Accept PDF.js bbox array [x1,y1,x2,y2] in PDF points and convert to x,y,w,h.
    """
    if not (isinstance(bb, list) and len(bb) == 4):
        return None
    try:
        x1, y1, x2, y2 = [float(v) for v in bb]
    except Exception:
        return None
    x = min(x1, x2)
    y = min(y1, y2)
    w = abs(x2 - x1)
    h = abs(y2 - y1)
    if w <= 0 or h <= 0:
        return None
    return (x, y, w, h)


def replace_issues_for_run_page(
    db_path: str,
    *,
    run_id: str,
    page: int,
    category: str,
    issues: List[Dict[str, Any]],
) -> int:
    """
    Replace issues for this (run_id,page).
    Supports:
    - direct issue bbox at issue["bbox"]
    - grouped violations at issue["violations"][i]["bbox"] (e.g. Font CI output)
    Returns number inserted.
    """
    delete_issues_for_run_page(db_path, run_id, page)

    inserted = 0
    for it in issues or []:
        if not isinstance(it, dict):
            continue

        issue_type = (it.get("Type") or it.get("type") or "Unknown").strip() or "Unknown"
        found = (it.get("Found") or it.get("found") or None)
        suggestion = (it.get("Suggestion") or it.get("suggestion") or None)
        severity = (it.get("Severity") or it.get("severity") or None)
        confidence = it.get("confidence", None)
        message = issue_type if issue_type and (found or suggestion) else None

        def _insert_one(*, bbox: Any, found_text: Optional[str], data_payload: Dict[str, Any], page_value: int):
            nonlocal inserted
            xywh = _bbox_array_to_xywh(bbox)
            if not xywh:
                return
            x, y, w, h = xywh
            insert_issue(
                db_path,
                run_id=run_id,
                page=page_value,
                x=x, y=y, w=w, h=h,
                category=category,
                issue_type=issue_type,
                message=message,
                found=found_text,
                suggestion=str(suggestion).strip() if isinstance(suggestion, str) else (suggestion if suggestion is not None else None),
                severity=str(severity).strip() if isinstance(severity, str) else (severity if severity is not None else None),
                confidence=float(confidence) if confidence is not None else None,
                data=data_payload,
            )
            inserted += 1

        direct_bbox = it.get("bbox")
        direct_found = str(found).strip() if isinstance(found, str) else (found if found is not None else None)
        _insert_one(
            bbox=direct_bbox,
            found_text=direct_found,
            data_payload=it,
            page_value=page,
        )

        violations = it.get("violations")
        if isinstance(violations, list):
            for v in violations:
                if not isinstance(v, dict):
                    continue
                v_bbox = v.get("bbox")
                v_text = (v.get("text") or "").strip()
                if isinstance(found, str) and found.strip() and v_text:
                    v_found = f"{found.strip()} Text: {v_text}"
                elif v_text:
                    v_found = f"Text: {v_text}"
                else:
                    v_found = direct_found

                page_value = int(v.get("page")) if isinstance(v.get("page"), int) else page
                _insert_one(
                    bbox=v_bbox,
                    found_text=v_found,
                    data_payload={"issue": it, "violation": v},
                    page_value=page_value,
                )

    return inserted


def get_issues_for_run_grouped(db_path: str, run_id: str) -> Dict[int, List[Dict[str, Any]]]:
    """
    Returns {page_index0: [issue_dicts...]} in your ExportPDF format.
    Pages are converted to 0-based page_index keys.
    """
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT page, category, issue_type, found, suggestion, severity, confidence,
                   x, y, w, h, data_json
            FROM issues
            WHERE run_id=?
            ORDER BY page ASC, rowid ASC
            """,
            (run_id,),
        ).fetchall()

    out: Dict[int, List[Dict[str, Any]]] = {}
    for r in rows:
        page_1based = int(r["page"])
        page_index0 = page_1based - 1

        issue = {
            "Type": r["issue_type"],
            "Found": r["found"] or "",
            "Suggestion": r["suggestion"] or "",
            "Severity": r["severity"] or "",
            "confidence": r["confidence"],
            "bbox": [
                float(r["x"]),
                float(r["y"]),
                float(r["x"]) + float(r["w"]),
                float(r["y"]) + float(r["h"]),
            ],
            "__tool": r["category"],
        }

        out.setdefault(page_index0, []).append(issue)

    return out



SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS documents (
  document_id    TEXT PRIMARY KEY,
  kind           TEXT NOT NULL,              -- 'pdf'|'excel'|'indd'
  original_name  TEXT NOT NULL,
  content_type   TEXT,
  size_bytes     INTEGER NOT NULL,
  sha256         TEXT,
  storage_path   TEXT NOT NULL,
  created_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_documents_kind  ON documents(kind);
CREATE INDEX IF NOT EXISTS idx_documents_sha256 ON documents(sha256);
CREATE UNIQUE INDEX IF NOT EXISTS ux_documents_sha256
ON documents(sha256)
WHERE sha256 IS NOT NULL;


CREATE TABLE IF NOT EXISTS uploads (
  upload_id   TEXT PRIMARY KEY,
  created_at  TEXT NOT NULL,
  client_meta TEXT
);

CREATE TABLE IF NOT EXISTS upload_items (
  upload_id    TEXT NOT NULL,
  document_id  TEXT NOT NULL,
  role         TEXT NOT NULL,                -- 'pdf'|'excel'|'indd'
  PRIMARY KEY (upload_id, document_id),
  FOREIGN KEY (upload_id) REFERENCES uploads(upload_id) ON DELETE CASCADE,
  FOREIGN KEY (document_id) REFERENCES documents(document_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS runs (
  run_id        TEXT PRIMARY KEY,
  upload_id     TEXT NOT NULL,
  tool          TEXT NOT NULL,               -- 'pdfcheck'|'plausicheck'|'rechtschreib'|'rechtskonform'|'infocheck'|'abgleich'|'ci_konform'
  status        TEXT NOT NULL,               -- 'queued'|'running'|'done'|'error'|'cancelled'
  created_at    TEXT NOT NULL,
  started_at    TEXT,
  finished_at   TEXT,
  pages_total   INTEGER,
  progress_page INTEGER,
  error_message TEXT,
  params_json   TEXT,
  FOREIGN KEY (upload_id) REFERENCES uploads(upload_id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_runs_upload  ON runs(upload_id);
CREATE INDEX IF NOT EXISTS idx_runs_tool    ON runs(tool);
CREATE INDEX IF NOT EXISTS idx_runs_status  ON runs(status);
CREATE INDEX IF NOT EXISTS idx_runs_created ON runs(created_at);

CREATE TABLE IF NOT EXISTS run_outputs (
  run_id       TEXT PRIMARY KEY,
  output_json  TEXT,
  error_json   TEXT,
  updated_at   TEXT NOT NULL,
  FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS run_page_outputs (
  run_id       TEXT NOT NULL,
  page         INTEGER NOT NULL,
  status       TEXT NOT NULL,                -- 'done'|'error'
  output_json  TEXT,
  error_json   TEXT,
  updated_at   TEXT NOT NULL,

  document_id   TEXT,
  doc_page      INTEGER,

  PRIMARY KEY (run_id, page),
  FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_run_page_outputs_status ON run_page_outputs(status);


CREATE TABLE IF NOT EXISTS issues (
  issue_id     TEXT PRIMARY KEY,
  run_id       TEXT NOT NULL,

  -- Where to highlight
  page         INTEGER NOT NULL,
  x            REAL NOT NULL,
  y            REAL NOT NULL,
  w            REAL NOT NULL,
  h            REAL NOT NULL,

  -- What it is
  category     TEXT NOT NULL,   -- e.g. 'rechtschreib'|'plausi'|'ci'|'abgleich'|'rechtskonform'
  issue_type   TEXT NOT NULL,   -- e.g. 'Logo'|'Font'|'PriceBubble'|'Mismatch'|'MissingInfo'...

  -- Useful, but optional depending on tool
  message      TEXT,            -- one-liner for UI
  found        TEXT,
  suggestion   TEXT,
  severity     INTEGER,         -- optional: 1..5
  confidence   REAL,            -- 0..1

  -- Tool-specific payload (keep the raw model output or structured fields)
  data_json    TEXT,

  created_at   TEXT NOT NULL,

  FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_issues_run_page   ON issues(run_id, page);
CREATE INDEX IF NOT EXISTS idx_issues_category   ON issues(category);
CREATE INDEX IF NOT EXISTS idx_issues_type       ON issues(issue_type);
CREATE INDEX IF NOT EXISTS idx_issues_confidence ON issues(confidence);



CREATE TABLE IF NOT EXISTS wettbewerb_products (
  product_id     TEXT PRIMARY KEY,      -- uuid

  upload_id      TEXT NOT NULL,
  run_id         TEXT NOT NULL,          -- the wettbewerbanalyze run that produced it
  document_id    TEXT NOT NULL,          -- which PDF it came from

  -- Page coordinates
  run_page       INTEGER NOT NULL,       -- page index inside the run (your global_page)
  doc_page       INTEGER NOT NULL,       -- page index inside the PDF (1-based)

  -- index of product inside page extraction
  product_index  INTEGER NOT NULL,       -- 1..N inside that page

  -- position inside page extraction
  bbox_x REAL,
  bbox_y REAL,
  bbox_w REAL,
  bbox_h REAL,

  -- categorization (from extractor)
  category_path  TEXT NOT NULL,
  category_conf  REAL,                  -- 0..1 if you have it, else NULL

  -- normalized identity fields (for grouping & chunking)
  brand_norm         TEXT,
  product_name_norm  TEXT,
  size_norm          TEXT,
  count_norm         TEXT,

  -- useful for quick display / debugging
  brand_raw                 TEXT,
  product_name_raw          TEXT,
  size_raw                  TEXT,
  count_raw                 TEXT,

  -- prices (optional but handy even before matching)
  price_regular             REAL,
  price_offer               REAL,
  price_member              REAL,
  unit_price_regular_value  REAL,
  unit_price_offer_value    REAL,
  unit_price_member_value   REAL,
  unit_price_unit           TEXT,
  price_member_label        TEXT,
  promo_type                TEXT,
  promo_details             TEXT,

  -- matching helper fields
  key_tokens_json TEXT,                 -- JSON array as TEXT
  match_text      TEXT,                 -- compact canonical text you build

  -- full payload from extractor (keep everything)
  product_json    TEXT NOT NULL,         -- raw parsed product object (JSON)
  extracted_at    TEXT NOT NULL,         -- ISO timestamp

  -- prevent duplicates when you re-run extraction on same run
  UNIQUE (run_id, document_id, doc_page, product_index)
);

CREATE INDEX IF NOT EXISTS idx_wettbewerb_products_upload
  ON wettbewerb_products(upload_id);

CREATE INDEX IF NOT EXISTS idx_wettbewerb_products_run
  ON wettbewerb_products(run_id);

CREATE INDEX IF NOT EXISTS idx_wettbewerb_products_doc
  ON wettbewerb_products(upload_id, document_id, doc_page);

CREATE INDEX IF NOT EXISTS idx_wettbewerb_products_cat
  ON wettbewerb_products(upload_id, category_path);

CREATE INDEX IF NOT EXISTS idx_wettbewerb_products_brand
  ON wettbewerb_products(upload_id, category_path, brand_norm);

CREATE INDEX IF NOT EXISTS idx_wettbewerb_products_name
  ON wettbewerb_products(upload_id, category_path, product_name_norm);


  


CREATE TABLE IF NOT EXISTS wettbewerb_category_matches (
  run_id        TEXT NOT NULL,
  category_path TEXT NOT NULL,

  status        TEXT NOT NULL,      -- 'done' | 'error'
  match_json    TEXT,               -- raw JSON from LLM (as TEXT)
  error_message TEXT,

  updated_at    TEXT NOT NULL,

  PRIMARY KEY (run_id, category_path),
  FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_wettbewerb_matches_run
  ON wettbewerb_category_matches(run_id);

CREATE INDEX IF NOT EXISTS idx_wettbewerb_matches_cat
  ON wettbewerb_category_matches(category_path);

"""


def init_db(db_path: str) -> None:
    """Create the SQLite schema and indexes if they do not already exist."""
    with connect(db_path) as conn:
        conn.executescript(SCHEMA_SQL)


# -------------------------
# Documents / Uploads
# -------------------------


def get_document_by_sha256(db_path: str, sha256: str):
    """Return the first stored document row matching the given SHA256, or `None`."""
    with connect(db_path) as conn:
        return conn.execute(
            "SELECT * FROM documents WHERE sha256=? LIMIT 1",
            (sha256,),
        ).fetchone()



def insert_document(
    db_path: str,
    *,
    kind: str,
    original_name: str,
    storage_path: str,
    size_bytes: int,
    content_type: Optional[str] = None,
    sha256: Optional[str] = None,
    created_at: Optional[str] = None,
) -> str:
    """Insert one document metadata row and return its generated `document_id`."""
    document_id = str(uuid.uuid4())
    created_at = created_at or utc_now_iso()
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO documents (document_id, kind, original_name, content_type, size_bytes, sha256, storage_path, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (document_id, kind, original_name, content_type, int(size_bytes), sha256, storage_path, created_at),
        )
    return document_id


def create_upload(db_path: str, *, client_meta: Optional[Dict[str, Any]] = None) -> str:
    """Create a new upload session and return its `upload_id`."""
    upload_id = str(uuid.uuid4())
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO uploads (upload_id, created_at, client_meta) VALUES (?, ?, ?)",
            (upload_id, utc_now_iso(), _json_dumps(client_meta) if client_meta is not None else None),
        )
    return upload_id


def add_upload_item(db_path: str, *, upload_id: str, document_id: str, role: str) -> None:
    """
    Link a document into an upload session.
    After the schema change, an upload can have multiple documents per role (e.g. many PDFs).
    """
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO upload_items (upload_id, document_id, role)
            VALUES (?, ?, ?)
            ON CONFLICT(upload_id, document_id) DO UPDATE SET role=excluded.role
            """,
            (upload_id, document_id, role),
        )




def get_upload_documents(db_path: str, upload_id: str) -> Dict[str, List[sqlite3.Row]]:
    """
    Returns {role: [document_rows...]}.
    Example: docs["pdf"] can contain multiple PDFs for Wettbewerb uploads.
    """
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT ui.role, d.*
            FROM upload_items ui
            JOIN documents d ON d.document_id = ui.document_id
            WHERE ui.upload_id = ?
            ORDER BY ui.role ASC, d.created_at ASC
            """,
            (upload_id,),
        ).fetchall()

    out: DefaultDict[str, List[sqlite3.Row]] = defaultdict(list)
    for r in rows:
        out[r["role"]].append(r)
    return dict(out)


# -------------------------
# Runs
# -------------------------

def create_run(
    db_path: str,
    *,
    upload_id: str,
    tool: str,
    status: str = "queued",
    pages_total: Optional[int] = None,
    params: Optional[Dict[str, Any]] = None,
) -> str:
    """Create a run record for one tool execution and return its `run_id`."""
    run_id = str(uuid.uuid4())
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO runs (run_id, upload_id, tool, status, created_at, pages_total, params_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                upload_id,
                tool,
                status,
                utc_now_iso(),
                int(pages_total) if pages_total is not None else None,
                _json_dumps(params) if params is not None else None,
            ),
        )
    return run_id


def mark_run_started(db_path: str, run_id: str) -> None:
    """Mark a run as `running` and set its start timestamp."""
    with connect(db_path) as conn:
        conn.execute(
            "UPDATE runs SET status='running', started_at=? WHERE run_id=?",
            (utc_now_iso(), run_id),
        )


def mark_run_finished(db_path: str, run_id: str, *, status: str = "done", error_message: Optional[str] = None) -> None:
    """Mark a run as finished with its final status and optional error message."""
    with connect(db_path) as conn:
        conn.execute(
            "UPDATE runs SET status=?, finished_at=?, error_message=? WHERE run_id=?",
            (status, utc_now_iso(), error_message, run_id),
        )


def update_run_progress(db_path: str, run_id: str, *, progress_page: int) -> None:
    """Update the latest processed page number for a run."""
    with connect(db_path) as conn:
        conn.execute(
            "UPDATE runs SET progress_page=? WHERE run_id=?",
            (int(progress_page), run_id),
        )


def upsert_run_output(db_path: str, run_id: str, *, output: Optional[Dict[str, Any]] = None, error: Optional[Dict[str, Any]] = None) -> None:
    """Insert or replace the run-level output/error payload for a run."""
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO run_outputs (run_id, output_json, error_json, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(run_id) DO UPDATE SET
              output_json=excluded.output_json,
              error_json=excluded.error_json,
              updated_at=excluded.updated_at
            """,
            (
                run_id,
                _json_dumps(output) if output is not None else None,
                _json_dumps(error) if error is not None else None,
                utc_now_iso(),
            ),
        )


def upsert_run_page_output(
    db_path: str,
    run_id: str,
    page: int,
    *,
    status: str,
    document_id=None,
    doc_page=None,
    output: Optional[Dict[str, Any]] = None,
    error: Optional[Dict[str, Any]] = None,
) -> None:
    """Insert or replace one page-level output/error payload for a run."""
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO run_page_outputs (
              run_id, page, status,
              output_json, error_json, updated_at,
              document_id, doc_page
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(run_id, page) DO UPDATE SET
              status=excluded.status,
              output_json=excluded.output_json,
              error_json=excluded.error_json,
              updated_at=excluded.updated_at,
              document_id=excluded.document_id,
              doc_page=excluded.doc_page
            """,
            (
                run_id,
                int(page),
                status,
                _json_dumps(output) if output is not None else None,
                _json_dumps(error) if error is not None else None,
                utc_now_iso(),
                document_id,
                int(doc_page) if doc_page is not None else None,
            ),
        )


def get_run(db_path: str, run_id: str) -> Optional[Dict[str, Any]]:
    """Return one run with its run-level output and ordered page outputs."""
    with connect(db_path) as conn:
        r = conn.execute("SELECT * FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if not r:
            return None

        out = conn.execute("SELECT * FROM run_outputs WHERE run_id=?", (run_id,)).fetchone()
        pages = conn.execute(
            "SELECT * FROM run_page_outputs WHERE run_id=? ORDER BY page ASC",
            (run_id,),
        ).fetchall()

    def loads(s: Optional[str]):
        return json.loads(s) if s else None

    return {
        "run": dict(r),
        "output": dict(out) if out else None,
        "pages": [
            {
                "page": p["page"],
                "status": p["status"],
                "output": loads(p["output_json"]),
                "error": loads(p["error_json"]),
                "updated_at": p["updated_at"],
                "document_id": p["document_id"],
                "doc_page": p["doc_page"],
            }
            for p in pages
        ],
    }



def get_latest_run_id(
    db_path: str,
    *,
    upload_id: str,
    tool: str,
    status: str = "done",
) -> Optional[str]:
    """
    Latest run for a tool within an upload.
    """
    with connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT run_id
            FROM runs
            WHERE upload_id=? AND tool=? AND status=?
            ORDER BY COALESCE(finished_at, started_at, created_at) DESC
            LIMIT 1
            """,
            (upload_id, tool, status),
        ).fetchone()
        return row["run_id"] if row else None


def get_latest_runs_map(
    db_path: str,
    *,
    upload_id: str,
    tools: List[str],
    status: str = "done",
) -> Dict[str, Optional[str]]:
    """Return `{tool: latest_run_id_or_none}` for the requested tools within one upload."""
    out: Dict[str, Optional[str]] = {}
    for t in tools:
        out[t] = get_latest_run_id(db_path, upload_id=upload_id, tool=t, status=status)
    return out


def _wettbewerb_category_bucket(category_path: Optional[str]) -> str:
    """Map detailed extractor categories to the coarse compare buckets used for now."""
    value = (category_path or "").strip().lower()
    if value == "food" or value.startswith("food>"):
        return "food"
    if value == "nonfood" or value.startswith("nonfood>"):
        return "non_food"
    return "other"






def get_wettbewerb_categories_overview(db_path: str, *, run_id: str) -> List[Dict[str, Any]]:
    """
    Returns list like:
    [
      {
        "category_path": "food",
        "total_products": 123,
        "by_doc": { "<document_id>": 44, ... },
        "doc_count": 2
      },
      ...
    ]
    Products are grouped into coarse compare buckets: `food`, `non_food`, and `other`.
    Only buckets with products from >= 2 different documents are included.
    """
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT category_path, document_id, COUNT(*) AS n
            FROM wettbewerb_products
            WHERE run_id = ?
            GROUP BY category_path, document_id
            ORDER BY category_path ASC
            """,
            (run_id,),
        ).fetchall()

    cat_map: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        cat = _wettbewerb_category_bucket(r["category_path"])
        doc_id = r["document_id"]
        n = int(r["n"])

        if cat not in cat_map:
            cat_map[cat] = {"category_path": cat, "total_products": 0, "by_doc": {}}

        cat_map[cat]["by_doc"][doc_id] = n
        cat_map[cat]["total_products"] += n

    out: List[Dict[str, Any]] = []
    for cat, obj in cat_map.items():
        obj["doc_count"] = len(obj["by_doc"])
        if obj["doc_count"] >= 2:
            out.append(obj)

    out.sort(key=lambda x: int(x.get("total_products") or 0), reverse=True)
    return out




def get_wettbewerb_products_for_category(
    db_path: str,
    *,
    run_id: str,
    category_path: str,
    per_doc_limit: Optional[int] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Returns products grouped by document_id for one coarse compare bucket:
    {
      "<doc_id>": [
        {
          "product_id": "...",
          "doc_page": 3,
          "run_page": 12,
          "product_index": 5,
          ...
        }
      ]
    }
    """
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
              product_id,
              document_id,
              run_page,
              doc_page,
              product_index,

              bbox_x,
              bbox_y,
              bbox_w,
              bbox_h,

              category_path,
              category_conf,

              brand_norm,
              product_name_norm,
              size_norm,
              count_norm,

              brand_raw,
              product_name_raw,
              size_raw,
              count_raw,

              price_regular,
              price_offer,
              price_member,

              unit_price_regular_value,
              unit_price_offer_value,
              unit_price_member_value,
              unit_price_unit,

              price_member_label,
              promo_type,
              promo_details,

              key_tokens_json,
              match_text
            FROM wettbewerb_products
            WHERE run_id = ?
            ORDER BY document_id ASC, doc_page ASC, product_index ASC
            """,
            (run_id,),
        ).fetchall()

    by_doc: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        row = dict(r)
        if _wettbewerb_category_bucket(row.get("category_path")) != category_path:
            continue
        by_doc[row["document_id"]].append(row)

    if per_doc_limit is not None and per_doc_limit > 0:
        for doc_id in list(by_doc.keys()):
            by_doc[doc_id] = by_doc[doc_id][: int(per_doc_limit)]

    return dict(by_doc)


def format_wettbewerb_product_line(p: Dict[str, Any]) -> str:
    """
    Compact, LLM-friendly single-line representation for debugging / dumping.
    """
    def s(x):
        return "" if x is None else str(x).strip()

    def fnum(x):
        try:
            return "" if x is None else str(float(x))
        except Exception:
            return ""

    pid = s(p.get("product_id"))
    brand = s(p.get("brand_norm") or p.get("brand_raw"))
    name = s(p.get("product_name_norm") or p.get("product_name_raw"))
    size = s(p.get("size_norm") or p.get("size_raw"))
    count = s(p.get("count_norm") or p.get("count_raw"))

    price_regular = fnum(p.get("price_regular"))
    price_offer = fnum(p.get("price_offer"))
    price_member = fnum(p.get("price_member"))

    unit_regular = fnum(p.get("unit_price_regular_value"))
    unit_offer = fnum(p.get("unit_price_offer_value"))
    unit_member = fnum(p.get("unit_price_member_value"))
    unit_unit = s(p.get("unit_price_unit"))

    promo_type = s(p.get("promo_type"))
    promo_details = s(p.get("promo_details"))
    member_label = s(p.get("price_member_label"))

    bbox = {
        "x": p.get("bbox_x"),
        "y": p.get("bbox_y"),
        "w": p.get("bbox_w"),
        "h": p.get("bbox_h"),
    }

    return (
        f"[{pid}] "
        f"brand={brand} | name={name} | size={size} | count={count} | "
        f"price_regular={price_regular or 'null'} | "
        f"price_offer={price_offer or 'null'} | "
        f"price_member={price_member or 'null'} | "
        f"unit_price_regular={((unit_regular + '/' + unit_unit) if unit_regular and unit_unit else 'null')} | "
        f"unit_price_offer={((unit_offer + '/' + unit_unit) if unit_offer and unit_unit else 'null')} | "
        f"unit_price_member={((unit_member + '/' + unit_unit) if unit_member and unit_unit else 'null')} | "
        f"member_label={member_label or 'null'} | "
        f"promo_type={promo_type or 'null'} | "
        f"promo_details='{promo_details}' | "
        f"doc_page={s(p.get('doc_page'))} | "
        f"bbox={json.dumps(bbox, ensure_ascii=False)}"
    )


def upsert_wettbewerb_category_match(
    db_path: str,
    *,
    run_id: str,
    category_path: str,
    status: str,
    match_obj: Optional[Dict[str, Any]] = None,
    error_message: Optional[str] = None,
) -> None:
    """Insert or update the stored comparison result for one run/category pair."""
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO wettbewerb_category_matches (
              run_id, category_path,
              status, match_json, error_message,
              updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(run_id, category_path) DO UPDATE SET
              status=excluded.status,
              match_json=excluded.match_json,
              error_message=excluded.error_message,
              updated_at=excluded.updated_at
            """,
            (
                run_id,
                category_path,
                status,
                _json_dumps(match_obj) if match_obj is not None else None,
                error_message,
                utc_now_iso(),
            ),
        )


def get_wettbewerb_category_match(
    db_path: str,
    *,
    run_id: str,
    category_path: str,
) -> Optional[Dict[str, Any]]:
    """Return the stored comparison payload for one run/category pair, if present."""
    with connect(db_path) as conn:
        r = conn.execute(
            """
            SELECT run_id, category_path, status, match_json, error_message, updated_at
            FROM wettbewerb_category_matches
            WHERE run_id=? AND category_path=?
            """,
            (run_id, category_path),
        ).fetchone()
        if not r:
            return None

    def loads(s: Optional[str]):
        return json.loads(s) if s else None

    return {
        "run_id": r["run_id"],
        "category_path": r["category_path"],
        "status": r["status"],
        "match": loads(r["match_json"]),
        "error_message": r["error_message"],
        "updated_at": r["updated_at"],
    }
