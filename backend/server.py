# server.py
from __future__ import annotations

import re
import os
import json
import math
import uuid
import tempfile
import asyncio
import hashlib

from pathlib import Path
from typing import Optional, Dict, Any, List

from db.db import get_document_by_sha256, connect
import sqlite3


import fitz  # pymupdf
from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.responses import JSONResponse, StreamingResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware

from backend.search.BM25_Excel_Search_Engine import bm25_lookup_in_excel

from backend.pipelines import info_pipeline
from backend.agents import (
    pdfAgent,
    PlausiCheckAgent,
    Match_and_Compare_Agent,
    Image_Analyzer,
    CI_Konformitaet_Agent,
    CI_Konformitaet_test_Agent,
    Rechtskonformitaet_Agent,
    Prod_Extractor_Agent,
    Wettbewerber_Match_and_Compare_Agent
)
from backend.ExportPDF import export_pdf

from backend.Font_check import font_ci_issues_grouped

from db.db import get_latest_run_id, get_latest_runs_map, get_upload_documents
from db.db import (
    init_db,
    insert_document,
    create_upload,
    add_upload_item,
    create_run,
    mark_run_started,
    mark_run_finished,
    update_run_progress,
    upsert_run_page_output,
    get_run,
    replace_issues_for_run_page,         
    get_issues_for_run_grouped, 
    insert_wettbewerb_product,
    get_wettbewerb_categories_overview,
    get_wettbewerb_products_for_category,
    format_wettbewerb_product_line,
    upsert_wettbewerb_category_match, 
    get_wettbewerb_category_match
)

from datetime import datetime, timezone



# -------------------------
# Config
# -------------------------

DB_PATH = os.environ.get("RUNS_DB_PATH", "db/runs.sqlite3")

STORAGE_DIR = os.environ.get("RUNS_STORAGE_DIR", "db/storage")
CI_INCLUDE_THINKING = os.environ.get("CI_INCLUDE_THINKING", "0") == "1"

Path(STORAGE_DIR).mkdir(parents=True, exist_ok=True)
init_db(DB_PATH)

app = FastAPI()


def _save_pixmap_to_temp_png(pix: fitz.Pixmap) -> str:
    """Create a closed temp path before asking PyMuPDF to write on Windows."""
    fd, png_path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    pix.save(png_path)
    return png_path

FRONTEND_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "FRONTEND_ORIGINS",
        "http://localhost:5500,http://127.0.0.1:5500,http://localhost:5501,http://127.0.0.1:5501,null"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    
)

# -------------------------
# Utils
# -------------------------



def _sha256_hex(data: bytes) -> str:
    """Return the SHA256 hex digest for raw file bytes."""
    return hashlib.sha256(data).hexdigest()



def make_json_safe(x):
    """Recursively convert values to JSON-safe Python primitives."""
    try:
        import numpy as np
        if isinstance(x, np.generic):
            x = x.item()
    except Exception:
        pass

    if isinstance(x, dict):
        return {k: make_json_safe(v) for k, v in x.items()}
    if isinstance(x, list):
        return [make_json_safe(v) for v in x]
    if isinstance(x, tuple):
        return [make_json_safe(v) for v in x]
    if isinstance(x, float):
        if math.isnan(x) or math.isinf(x):
            return None
        return x
    return x


def _try_parse_json(x):
    """agent_out sometimes is already JSON string; return parsed if possible."""
    if x is None:
        return None
    if isinstance(x, (dict, list)):
        return x
    if isinstance(x, str):
        s = x.strip()
        if not s:
            return x
        try:
            return json.loads(s)
        except Exception:
            return x
    return x


def _clip(s: str, n: int = 240) -> str:
    """Trim a string and cap it to `n` characters for compact logging/prompt text."""
    s = (s or "").strip()
    return s if len(s) <= n else (s[: n - 1] + "…")

def _safe_float(v):
    """Convert a value to `float` when possible, otherwise return `None`."""
    try:
        if v is None:
            return None
        return float(v)
    except Exception:
        return None

def _fmt_money(x):
    """Format a numeric money value with two decimals, or return an empty string."""
    x = _safe_float(x)
    return f"{x:.2f}" if x is not None else ""


def _best_effort_json(s: Any) -> Optional[dict]:
    """Try to parse a JSON object from a string, including wrapped model output."""
    if isinstance(s, dict):
        return s
    if not isinstance(s, str):
        return None
    txt = s.strip()
    if not txt:
        return None
    try:
        return json.loads(txt)
    except Exception:
        m = re.search(r"\{.*\}", txt, flags=re.S)
        if not m:
            return None
        try:
            return json.loads(m.group(0))
        except Exception:
            return None


def _product_line(p: dict) -> str:
    """
    Create a compact but LLM-friendly line for one product.
    Include identity + all three price layers + promo info.
    """
    def s(x):
        return "" if x is None else str(x).strip()

    doc_id = s(p.get("document_id"))
    doc_page = s(p.get("doc_page"))
    idx = s(p.get("product_index"))
    pid = s(p.get("product_id"))

    brand = s(p.get("brand_norm") or p.get("brand_raw"))
    name = s(p.get("product_name_norm") or p.get("product_name_raw"))
    size = s(p.get("size_norm") or p.get("size_raw"))
    count = s(p.get("count_norm") or p.get("count_raw"))

    price_regular = _fmt_money(p.get("price_regular"))
    price_offer = _fmt_money(p.get("price_offer"))
    price_member = _fmt_money(p.get("price_member"))

    unit_regular = _safe_float(p.get("unit_price_regular_value"))
    unit_offer = _safe_float(p.get("unit_price_offer_value"))
    unit_member = _safe_float(p.get("unit_price_member_value"))
    unit_unit = s(p.get("unit_price_unit"))

    promo_type = s(p.get("promo_type"))
    promo_details = _clip(s(p.get("promo_details")), 140)
    member_label = s(p.get("price_member_label"))

    mt = _clip(s(p.get("match_text")), 180)

    return (
        f"[product_id={pid}] "
        f"document_id={doc_id} | doc_page={doc_page} | product_index={idx} | "
        f"brand={brand} | name={name} | size={size} | count={count} | "
        f"match_text='{mt}' | "
        f"price_regular={price_regular or 'null'} | "
        f"price_offer={price_offer or 'null'} | "
        f"price_member={price_member or 'null'} | "
        f"unit_price_regular={((str(unit_regular) + '/' + unit_unit) if unit_regular is not None and unit_unit else 'null')} | "
        f"unit_price_offer={((str(unit_offer) + '/' + unit_unit) if unit_offer is not None and unit_unit else 'null')} | "
        f"unit_price_member={((str(unit_member) + '/' + unit_unit) if unit_member is not None and unit_unit else 'null')} | "
        f"member_label={member_label or 'null'} | "
        f"promo_type={promo_type or 'null'} | "
        f"promo_details='{promo_details}'"
    )


def build_category_bundle_text(
    *,
    run_id: str,
    category_path: str,
    per_doc_limit: Optional[int] = None,
) -> str:
    """
    Build ONE prompt text containing all docs’ products for this category.
    This text is fed to Wettbewerber_Match_and_Compare_Agent.
    """
    by_doc = get_wettbewerb_products_for_category(
        DB_PATH,
        run_id=run_id,
        category_path=category_path,
        per_doc_limit=per_doc_limit,
    )

    parts = []
    parts.append(f"COMPARE CATEGORY: {category_path}")

    for doc_id in sorted(by_doc.keys()):
        prods = by_doc[doc_id] or []
        parts.append(f"--- DOCUMENT {doc_id} ({len(prods)} products) ---")
        for p in prods:
            parts.append(_product_line(p))
        parts.append("")

 #   parts.append(
 #       "OUTPUT JSON SCHEMA:\n"
 #       "{\n"
 #       '  "category_path": "<same category>",\n'
 #       '  "match_groups": [\n'
 #       "    {\n"
 #       '      "match_id": "m1",\n'
 #       '      "match_level": "exact",\n'
 #       '      "confidence": 0.0,\n'
 #       '      "reason": "",\n'
 #       '      "matched_products": [\n'
 #       "        {\n"
 #       '          "product_id": "",\n'
 #       '          "document_id": ""\n'
 #       "        }\n"
 #       "      ],\n"
 #       '      "compare": {\n'
 #       '        "quantity_status": "",\n'
 #       '        "quantity": "",\n'
 #       '        "price_regular_status": "",\n'
 #       '        "price_regular": "",\n'
 #       '        "price_offer_status": "",\n'
 #       '        "price_offer": "",\n'
 #       '        "price_special_status": "",\n'
 #       '        "price_special": "",\n'
 #       '        "unit_price_regular_status": "",\n'
 #       '        "unit_price_regular": "",\n'
 #       '        "unit_price_offer_status": "",\n'
 #       '        "unit_price_offer": "",\n'
 #       '        "unit_price_special_status": "",\n'
 #       '        "unit_price_special": "",\n'
 #       '        "promo_type_status": "",\n'
 #       '        "promo_type": "",\n'
 #       '        "promo_details_status": "",\n'
 #       '        "promo_details": "",\n'
 #       '        "overall": ""\n'
 #       "      }\n"
 #       "    }\n"
 #       "  ],\n"
 #       '  "unmatched_product_ids": []\n'
 #       "}\n\n"
 #       "RULES:\n"
 #       "- A match group must contain products from at least 2 DIFFERENT document_id values.\n"
 #       "- Use ONLY product_id values that appear in the input.\n"
 #       "- Do NOT invent products, document_ids, or prices.\n"
 #       "- If quantity or package size differs significantly, do NOT match those products.\n"
 #       "- If uncertain, leave the product_id in unmatched_product_ids.\n"
 #       "- In compare text fields, mention document_id explicitly when describing differences.\n"
 #       "- Keep compare explanations concise and factual.\n"
 #   )

    return "\n".join(parts)




def _utc_now_iso():
    """Return the current UTC timestamp as an ISO 8601 string."""
    return datetime.now(timezone.utc).isoformat()

def _safe_float(v):
    """Convert a value to `float` for persistence helpers, treating empty strings as missing."""
    try:
        if v is None or v == "":
            return None
        return float(v)
    except Exception:
        return None

def _safe_json(v):
    """Serialize a value to JSON text, falling back to its string representation on failure."""
    try:
        return json.dumps(v, ensure_ascii=False)
    except Exception:
        return json.dumps(str(v), ensure_ascii=False)

def _build_match_text(p: dict) -> str:
    """Build a compact canonical product identity string for later matching/comparison."""
    parts = [
        p.get("brand_norm") or p.get("brand_raw"),
        p.get("product_name_norm") or p.get("product_name_raw"),
        p.get("size_norm") or p.get("size_raw"),
        p.get("count_norm") or p.get("count_raw"),
    ]
    return " ".join([str(x).strip() for x in parts if x]).strip().lower()


def _normalize_ci_payload(x: Any) -> dict:
    """Return {'Issues_list': [...]} shape for CI outputs."""
    parsed = _try_parse_json(x)
    if not isinstance(parsed, dict):
        return {"Issues_list": []}
    issues = parsed.get("Issues_list")
    if not isinstance(issues, list):
        issues = []
    if not CI_INCLUDE_THINKING:
        cleaned = []
        for it in issues:
            if isinstance(it, dict):
                obj = dict(it)
                obj.pop("thinking", None)
                obj.pop("Thought", None)
                obj.pop("thought", None)
                cleaned.append(obj)
            else:
                cleaned.append(it)
        issues = cleaned
    return {"Issues_list": issues}


def extract_pdf_pages_from_bytes(pdf_bytes: bytes):
    """Yield `(page_num_1based, total_pages, text)` tuples for each page in a PDF."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    total = len(doc)
    for i in range(total):
        text = doc[i].get_text("text") or ""
        yield (i + 1, total, text)
    doc.close()


def _issues_from_parsed(parsed: Any):
    """Try to locate issues list in parsed plausi/pdfcheck output."""
    issues = None
    if isinstance(parsed, dict):
        issues = parsed.get("Issues_list") or parsed.get("issues_list") or parsed.get("issues")
    if issues is None and isinstance(parsed, list):
        issues = parsed
    return issues if isinstance(issues, list) else None


def _persist_pdf_bytes_as_document(
    pdf_bytes: bytes,
    filename: str,
    content_type: str = "application/pdf",
):
    """Persist PDF bytes as a document record plus file on disk, reusing an existing SHA match."""
    sha = _sha256_hex(pdf_bytes)

    existing = get_document_by_sha256(DB_PATH, sha)
    if existing:
        return existing["document_id"], existing["storage_path"]

    doc_uuid = str(uuid.uuid4())
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename)
    storage_path = os.path.join(STORAGE_DIR, f"{doc_uuid}_{safe_name}")

    try:
        document_id = insert_document(
            DB_PATH,
            kind="pdf",
            original_name=filename,
            storage_path=storage_path,
            size_bytes=len(pdf_bytes),
            content_type=content_type,
            sha256=sha,
        )

        with open(storage_path, "wb") as f:
            f.write(pdf_bytes)

        return document_id, storage_path

    except sqlite3.IntegrityError:
        existing = get_document_by_sha256(DB_PATH, sha)
        if existing:
            return existing["document_id"], existing["storage_path"]
        raise



def _persist_bytes_as_document(
    data: bytes,
    filename: str,
    kind: str,
    content_type: str,
):
    """Persist arbitrary file bytes as a document record plus file on disk, deduplicated by SHA."""
    sha = _sha256_hex(data)

    existing = get_document_by_sha256(DB_PATH, sha)
    if existing:
        return existing["document_id"], existing["storage_path"]

    doc_uuid = str(uuid.uuid4())
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename)
    storage_path = os.path.join(STORAGE_DIR, f"{doc_uuid}_{safe_name}")

    try:
        document_id = insert_document(
            DB_PATH,
            kind=kind,
            original_name=filename,
            storage_path=storage_path,
            size_bytes=len(data),
            content_type=content_type,
            sha256=sha,
        )

        with open(storage_path, "wb") as f:
            f.write(data)

        return document_id, storage_path

    except sqlite3.IntegrityError:
        existing = get_document_by_sha256(DB_PATH, sha)
        if existing:
            return existing["document_id"], existing["storage_path"]
        raise





def abgleich_products_to_issues(parsed: Any) -> list:
    """
    Convert Abgleich/Infocheck page result into ExportPDF Issues_list format.
    """
    if not isinstance(parsed, dict):
        return []

    products = parsed.get("products")
    if not isinstance(products, list):
        return []

    out = []

    for prod in products:
        if not isinstance(prod, dict):
            continue

        mismatch = (prod.get("mismatch") or "").strip().upper()

        if mismatch == "HIGH":
            sev = "error"
        elif mismatch == "LOW":

            continue
        elif mismatch == "NONE":
            continue
        else:
            sev = "warn"

        title = (prod.get("title") or "").strip()
        variant = (prod.get("variant") or "").strip()
        marketing = (prod.get("marketing_info") or "").strip()

        pricing = prod.get("pricing") or {}
        offer = (pricing.get("normal_offer") or {}) if isinstance(pricing, dict) else {}
        price_after = (offer.get("price_after") or "").strip()
        price_before = (offer.get("price_before") or "").strip()
        price_per_kg = (offer.get("price_per_kg") or "").strip()

        found_lines = []
        if title:
            found_lines.append(title)
        if variant and "NONE" not in variant.upper():
            found_lines.append(f"Variant: {variant}")

        sugg_lines = []
        if price_after:
            sugg_lines.append(f"Preis: {price_after}")
        if price_before and "NONE" not in price_before.upper():
            sugg_lines.append(f"UVP: {price_before}")
        if price_per_kg and "NONE" not in price_per_kg.upper():
            sugg_lines.append(f"Grundpreis: {price_per_kg}")
        if marketing and "EXACT MATCH" not in marketing.upper():
            sugg_lines.append(f"Marketing: {marketing}")

        out.append({
            "Type": "Abgleich Werbeliste",
            "Severity": sev,
            "Found": "\n".join(found_lines).strip(),
            "Suggestion": "\n".join(sugg_lines).strip(),
        })

    return out




def _parse_compare(compare_val):
    """Parse a compare payload that may be a dict, JSON string, or wrapped model text."""
    if isinstance(compare_val, dict):
        return compare_val
    if not isinstance(compare_val, str):
        return None

    s = compare_val.strip()
    if not s:
        return None

    try:
        return json.loads(s)
    except Exception:
        m = re.search(r"\{.*\}", s, flags=re.S)
        if not m:
            return None
        try:
            return json.loads(m.group(0))
        except Exception:
            return None




def _ensure_upload_with_pdf(
    *, upload_id: Optional[str], pdf_bytes: bytes, filename: str, content_type: str
) -> str:
    """Return a single-PDF upload session, creating or validating the attached PDF as needed."""
    pdf_sha = _sha256_hex(pdf_bytes)

    if upload_id:
        docs = get_upload_documents(DB_PATH, upload_id)
        pdf_docs = docs.get("pdf") or []

        if len(pdf_docs) == 0:
            pdf_document_id, _ = _persist_pdf_bytes_as_document(pdf_bytes, filename, content_type)
            add_upload_item(DB_PATH, upload_id=upload_id, document_id=pdf_document_id, role="pdf")
            return upload_id

        if len(pdf_docs) == 1:
            stored_sha = pdf_docs[0]["sha256"]
            if stored_sha and stored_sha != pdf_sha:
                raise HTTPException(
                    status_code=400,
                    detail="upload_id refers to a different PDF (sha mismatch). Create a new upload session."
                )
            return upload_id

        raise HTTPException(
            status_code=400,
            detail="upload_id contains multiple PDFs; this endpoint expects a single-PDF upload session."
        )

    new_upload_id = create_upload(DB_PATH)
    pdf_document_id, _ = _persist_pdf_bytes_as_document(pdf_bytes, filename, content_type)
    add_upload_item(DB_PATH, upload_id=new_upload_id, document_id=pdf_document_id, role="pdf")
    return new_upload_id


def _bbox_obj_to_pdfjs_rect(b: dict, *, page_height_pt: float, dpi: float) -> list | None:
    """
    Convert bbox from rendered-image pixels (top-left origin) to PDF.js rect
    in PDF points (bottom-left origin): [x1,y1,x2,y2].
    """
    if not isinstance(b, dict):
        return None
    try:
        x = float(b.get("x", 0))
        y = float(b.get("y", 0))
        w = float(b.get("w", 0))
        h = float(b.get("h", 0))
    except Exception:
        return None

    if w <= 0 or h <= 0:
        return None

    pt_per_px = 72.0 / float(dpi)

    x1 = x * pt_per_px
    x2 = (x + w) * pt_per_px

    y_top = y * pt_per_px
    y_bottom = page_height_pt - (y_top + h * pt_per_px)

    y1 = y_bottom
    y2 = y_bottom + h * pt_per_px

    return [x1, y1, x2, y2]


def _normalize_issues_bboxes_to_pdfjs(parsed: dict, *, page: fitz.Page, dpi: float) -> dict:
    """
    Mutate parsed['Issues_list'] so every issue has a PDF.js-compatible bbox array
    if it originally came as {x,y,w,h}.
    """
    issues = parsed.get("Issues_list")
    if not isinstance(issues, list) or not issues:
        return parsed

    page_h = float(page.rect.height)  # points
    for it in issues:
        if not isinstance(it, dict):
            continue
        bb = it.get("bbox")
        if isinstance(bb, dict) and {"x", "y", "w", "h"}.issubset(bb.keys()):
            rect = _bbox_obj_to_pdfjs_rect(bb, page_height_pt=page_h, dpi=dpi)
            if rect:
                it["bbox"] = rect

    return parsed


# -------------------------
# Simple endpoints (single image) - per page
# -------------------------

@app.post("/api/infocheck")
async def api_infocheck(
    image: UploadFile = File(...),
    excel: Optional[UploadFile] = File(None),
):
    """Run the single-image infocheck pipeline and return one JSON response."""
    img_suffix = os.path.splitext(image.filename or "")[1] or ".png"
    with tempfile.NamedTemporaryFile(delete=False, suffix=img_suffix) as tmp_img:
        tmp_img.write(await image.read())
        img_path = tmp_img.name

    excel_path = None
    if excel is not None:
        xls_suffix = os.path.splitext(excel.filename or "")[1] or ".xlsx"
        with tempfile.NamedTemporaryFile(delete=False, suffix=xls_suffix) as tmp_xls:
            tmp_xls.write(await excel.read())
            excel_path = tmp_xls.name

    try:
        result = info_pipeline(img_path, excel_path=excel_path)
        return JSONResponse(make_json_safe(result))
    finally:
        try:
            os.remove(img_path)
        except Exception:
            pass
        if excel_path:
            try:
                os.remove(excel_path)
            except Exception:
                pass


# -------------------------
# Runs retrieval (DB-backed)
# -------------------------

@app.get("/api/runs/{run_id}")
async def api_get_run(run_id: str):
    """Return one stored run with page outputs from the database."""
    data = get_run(DB_PATH, run_id)
    if not data:
        raise HTTPException(status_code=404, detail="run_id not found")
    return JSONResponse(make_json_safe(data))

# -------------------------
# PDFCHECK (text per page)
# -------------------------

@app.post("/api/pdfcheck")
async def pdf_check(
    pdf: UploadFile = File(...),
    upload_id: Optional[str] = Form(None),
):
    """Run the text-based PDF spellcheck pipeline and stream page results as NDJSON."""
    if not (pdf.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file")

    pdf_bytes = await pdf.read()
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    total_pages = doc.page_count
    doc.close()



    run_id = create_run(
        DB_PATH,
        upload_id=upload_id,
        tool="pdfcheck",
        status="queued",
        pages_total=total_pages,
        params={"mode": "text"},

    )
    mark_run_started(DB_PATH, run_id)

    async def stream():
        yield json.dumps({"type": "start", "run_id": run_id, "upload_id": upload_id, "pages": total_pages}) + "\n"

        for page_num, _total, page_text in extract_pdf_pages_from_bytes(pdf_bytes):
            cleaned = (page_text or "").strip()
            agent_out = pdfAgent(cleaned)
            parsed = _try_parse_json(agent_out)

            page_output = {
                "text_chars": len(cleaned),
                "result_raw": agent_out,
                "result_parsed": parsed,
            }
            upsert_run_page_output(DB_PATH, run_id, page_num, status="done", output=make_json_safe(page_output))
            update_run_progress(DB_PATH, run_id, progress_page=page_num)

            payload = {"type": "page_result", "page": page_num, "text_chars": len(cleaned), "result": agent_out}
            yield json.dumps(payload, ensure_ascii=False) + "\n"

        mark_run_finished(DB_PATH, run_id, status="done")
        yield json.dumps({"type": "done", "run_id": run_id}) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson")



# -------------------------
# CI Konformitaet Agent
# -------------------------

@app.post("/api/cicheck")
async def ci_check(
    pdf: UploadFile = File(...),
    upload_id: Optional[str] = Form(None),
):
    """Run CI checks per page, persist detected issues, and stream NDJSON progress/results."""
    if not (pdf.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file")

    pdf_bytes = await pdf.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="Empty PDF")

    upload_id = _ensure_upload_with_pdf(
        upload_id=upload_id,
        pdf_bytes=pdf_bytes,
        filename=pdf.filename or "document.pdf",
        content_type=getattr(pdf, "content_type", "application/pdf"),
    )

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    total_pages = doc.page_count

    run_id = create_run(
        DB_PATH,
        upload_id=upload_id,
        tool="cicheck",
        status="queued",
        pages_total=total_pages,
        params={"dpi": 300},
    )
    mark_run_started(DB_PATH, run_id)

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp_pdf:
        tmp_pdf.write(pdf_bytes)
        tmp_pdf_path = tmp_pdf.name

    async def stream():
        yield json.dumps(
            {"type": "start", "run_id": run_id, "upload_id": upload_id, "pages": total_pages},
            ensure_ascii=False
        ) + "\n"

        for i in range(total_pages):
            page_num = i + 1
            page = doc.load_page(i)
            pix = page.get_pixmap(dpi=300)

            png_path = _save_pixmap_to_temp_png(pix)
            img_w, img_h = pix.width, pix.height

            try:
                agent_out_1 = await CI_Konformitaet_Agent(png_path, img_w, img_h)
                parsed_1 = _normalize_ci_payload(agent_out_1)

                pass_1_text = json.dumps(parsed_1, ensure_ascii=False)
                agent_out_2 = await CI_Konformitaet_test_Agent(png_path, img_w, img_h, pass_1_text)
                parsed_2 = _normalize_ci_payload(agent_out_2)

                merged_first_two = {
                    "Issues_list": (parsed_1.get("Issues_list") or []) + (parsed_2.get("Issues_list") or [])
                }
                pass_2_text = json.dumps(merged_first_two, ensure_ascii=False)
                agent_out_3 = await CI_Konformitaet_test_Agent(png_path, img_w, img_h, pass_2_text)
                parsed_3 = _normalize_ci_payload(agent_out_3)



                merged_first_three = {
                    "Issues_list": (parsed_1.get("Issues_list") or []) + (parsed_2.get("Issues_list") or []) + (parsed_3.get("Issues_list") or [])
                }


                pass_3_text = json.dumps(merged_first_three, ensure_ascii=False)
                agent_out_4 = await CI_Konformitaet_test_Agent(png_path, img_w, img_h, pass_3_text)
                parsed_4 = _normalize_ci_payload(agent_out_4)


                parsed = {
                    "Issues_list": (
                        (parsed_1.get("Issues_list") or [])
                        + (parsed_2.get("Issues_list") or [])
                        + (parsed_3.get("Issues_list") or [])
                        + (parsed_4.get("Issues_list") or [])
                    )
                }

                font_out = font_ci_issues_grouped(tmp_pdf_path, page_num)
                font_issues = (font_out or {}).get("Issues_list") if isinstance(font_out, dict) else None
                if isinstance(font_issues, list) and font_issues:
                    parsed["Issues_list"].extend(font_issues)

                parsed = _normalize_issues_bboxes_to_pdfjs(parsed, page=page, dpi=300)

                try:
                    replace_issues_for_run_page(
                        DB_PATH,
                        run_id=run_id,
                        page=page_num,
                        category="cicheck",
                        issues=parsed.get("Issues_list") or [],
                    )
                except Exception as e:
                    print("WARN: failed to persist issues:", e)

                merged_json_str = json.dumps(parsed, ensure_ascii=False)

                page_output = {
                    "text_chars": 0,
                    "result_raw": merged_json_str,  
                    "result_parsed": parsed,         
                }
                upsert_run_page_output(DB_PATH, run_id, page_num, status="done", output=make_json_safe(page_output))
                update_run_progress(DB_PATH, run_id, progress_page=page_num)

                yield json.dumps(
                    {"type": "page_result", "page": page_num, "text_chars": 0, "result": merged_json_str},
                    ensure_ascii=False
                ) + "\n"

            except Exception as e:
                err = {"error": str(e), "error_type": e.__class__.__name__}
                upsert_run_page_output(DB_PATH, run_id, page_num, status="error", error=err)
                update_run_progress(DB_PATH, run_id, progress_page=page_num)
                yield json.dumps({"type": "page_error", "page": page_num, "error": err}, ensure_ascii=False) + "\n"

            finally:
                try:
                    os.unlink(png_path)
                except Exception:
                    pass

        try:
            doc.close()
        except Exception:
            pass

        try:
            os.unlink(tmp_pdf_path)
        except Exception:
            pass

        mark_run_finished(DB_PATH, run_id, status="done")
        yield json.dumps({"type": "done", "run_id": run_id}, ensure_ascii=False) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson")











# -------------------------
# Rechtskonformität API
# -------------------------

@app.post("/api/rechtskonformitaet")
async def rechtskonformitaet_check(
    pdf: UploadFile = File(...),
    upload_id: Optional[str] = Form(None),
):
    """Run legal-compliance checks per PDF page, persist issues, and stream NDJSON results."""
    if not (pdf.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file")

    pdf_bytes = await pdf.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="Empty PDF")

    upload_id = _ensure_upload_with_pdf(
        upload_id=upload_id,
        pdf_bytes=pdf_bytes,
        filename=pdf.filename or "document.pdf",
        content_type=getattr(pdf, "content_type", "application/pdf"),
    )

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    total_pages = doc.page_count

    run_id = create_run(
        DB_PATH,
        upload_id=upload_id,
        tool="rechtskonformitaet",
        status="queued",
        pages_total=total_pages,
        params={"dpi": 300},
    )
    mark_run_started(DB_PATH, run_id)

    async def stream():
        yield json.dumps(
            {"type": "start", "run_id": run_id, "upload_id": upload_id, "pages": total_pages},
            ensure_ascii=False,
        ) + "\n"

        for i in range(total_pages):
            page_num = i + 1
            page = doc.load_page(i)
            pix = page.get_pixmap(dpi=300)

            png_path = _save_pixmap_to_temp_png(pix)
            img_w, img_h = pix.width, pix.height

            try:
                agent_out = await Rechtskonformitaet_Agent(png_path, img_w, img_h)
                parsed = _normalize_ci_payload(agent_out)
                parsed = _normalize_issues_bboxes_to_pdfjs(parsed, page=page, dpi=300)

                try:
                    replace_issues_for_run_page(
                        DB_PATH,
                        run_id=run_id,
                        page=page_num,
                        category="rechtskonformitaet",
                        issues=parsed.get("Issues_list") or [],
                    )
                except Exception as e:
                    print("WARN: failed to persist legal issues:", e)

                merged_json_str = json.dumps(parsed, ensure_ascii=False)
                page_output = {
                    "text_chars": 0,
                    "result_raw": merged_json_str,
                    "result_parsed": parsed,
                }
                upsert_run_page_output(DB_PATH, run_id, page_num, status="done", output=make_json_safe(page_output))
                update_run_progress(DB_PATH, run_id, progress_page=page_num)

                yield json.dumps(
                    {"type": "page_result", "page": page_num, "text_chars": 0, "result": merged_json_str},
                    ensure_ascii=False,
                ) + "\n"

            except Exception as e:
                err = {"error": str(e), "error_type": e.__class__.__name__}
                upsert_run_page_output(DB_PATH, run_id, page_num, status="error", error=err)
                update_run_progress(DB_PATH, run_id, progress_page=page_num)
                yield json.dumps({"type": "page_error", "page": page_num, "error": err}, ensure_ascii=False) + "\n"

            finally:
                try:
                    os.unlink(png_path)
                except Exception:
                    pass

        try:
            doc.close()
        except Exception:
            pass

        mark_run_finished(DB_PATH, run_id, status="done")
        yield json.dumps({"type": "done", "run_id": run_id}, ensure_ascii=False) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson")






# -------------------------
# plausi check API
# -------------------------

@app.post("/api/plausicheck")
async def plausi_check(
    pdf: UploadFile = File(...),
    upload_id: Optional[str] = Form(None),
):
    """Run plausibility checks per PDF page and stream page-level NDJSON output."""
    if not (pdf.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file")

    pdf_bytes = await pdf.read()
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    total_pages = doc.page_count


    run_id = create_run(
        DB_PATH,
        upload_id=upload_id,
        tool="plausicheck",
        status="queued",
        pages_total=total_pages,
        params={"dpi": 300},
    )
    mark_run_started(DB_PATH, run_id)

    async def stream():
        yield json.dumps({"type": "start", "run_id": run_id, "upload_id": upload_id, "pages": total_pages}) + "\n"

        for i in range(total_pages):
            page_num = i + 1
            page = doc.load_page(i)
            pix = page.get_pixmap(dpi=300)

            png_path = _save_pixmap_to_temp_png(pix)

            try:
                agent_out = await PlausiCheckAgent(png_path)
                parsed = _try_parse_json(agent_out)

                page_output = {"text_chars": 0, "result_raw": agent_out, "result_parsed": parsed}
                upsert_run_page_output(DB_PATH, run_id, page_num, status="done", output=make_json_safe(page_output))
                update_run_progress(DB_PATH, run_id, progress_page=page_num)

                yield json.dumps({"type": "page_result", "page": page_num, "text_chars": 0, "result": agent_out}, ensure_ascii=False) + "\n"

            except Exception as e:
                err = {"error": str(e), "error_type": e.__class__.__name__}
                upsert_run_page_output(DB_PATH, run_id, page_num, status="error", error=err)
                update_run_progress(DB_PATH, run_id, progress_page=page_num)
                yield json.dumps({"type": "page_error", "page": page_num, "error": err}, ensure_ascii=False) + "\n"

            finally:
                try:
                    os.unlink(png_path)
                except Exception:
                    pass

        try:
            doc.close()
        except Exception:
            pass

        mark_run_finished(DB_PATH, run_id, status="done")
        yield json.dumps({"type": "done", "run_id": run_id}) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson")





# -------------------------
# INFOCHECK over whole PDF (PDF + Excel) streaming
# -------------------------

def _phrase_from_product(p: dict) -> str:
    """Build a short search phrase from one extracted product for Excel retrieval."""
    return " ".join(x for x in [p.get("title"), p.get("variant")] if x).strip()



@app.post("/api/infocheck_pdf")
async def infocheck_pdf(
    pdf: UploadFile = File(...),
    excel: Optional[UploadFile] = File(None),
    dpi: int = 300,
    upload_id: Optional[str] = Form(None),
):
    """Run the PDF+Excel infocheck workflow and stream per-product comparison results."""
    if not (pdf.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file")

    pdf_bytes = await pdf.read()
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    total_pages = doc.page_count


    excel_path = None
    if excel is not None:
        xls_bytes = await excel.read()    

        excel_document_id, excel_path = _persist_bytes_as_document(
            xls_bytes,
            excel.filename or "data.xlsx",
            kind="excel",
            content_type=getattr(
                excel,
                "content_type",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ),
        )    

        add_upload_item(
            DB_PATH,
            upload_id=upload_id,
            document_id=excel_document_id,
            role="excel",
        )


    run_id = create_run(
        DB_PATH,
        upload_id=upload_id,
        tool="infocheck",
        status="queued",
        pages_total=total_pages,
        params={"dpi": dpi},
    )
    mark_run_started(DB_PATH, run_id)

    async def stream():
        yield json.dumps({"type": "start", "run_id": run_id, "upload_id": upload_id, "pages": total_pages}) + "\n"

        llm_sem = asyncio.Semaphore(6)  
        for i in range(total_pages):
            page_num = i + 1
            page = doc.load_page(i)
            pix = page.get_pixmap(dpi=dpi)

            png_path = _save_pixmap_to_temp_png(pix)
            try:
                print ("started extracting products")
                flyer_data = await asyncio.to_thread(Image_Analyzer, png_path)
                products = flyer_data.get("products", []) if isinstance(flyer_data, dict) else []
                phrases = [_phrase_from_product(p) for p in products]
            
                per_product_results = []
            
                async def process_one_product(product_index: int, product: dict, phrase: str):
                    print("started fuzzy search for product single")
                    candidates = await asyncio.to_thread(
                        bm25_lookup_in_excel,
                        excel_path=excel_path or "data.xlsx",
                        sheet_name=0,
                        text_columns=["Zusatztext", "Artikeltext"],
                        include_columns=[
                            "Artikeltext",
                            "Zusatztext",
                            "Mengentext",
                            "A-VK",
                            "UVP",
                            "Grundpreis",
                            "Preisvorteil",
                            "Rabatt-Vergünstigung(en)",
                            "Rabatt-Grundpreis",
                            "Rabatt-Preisvorteil",
                        ],
                        query=phrase,
                        top_n=5,
                        min_score=0.0,
                    )
            
                    print("started filter and compare on a single produuct")
                    async with llm_sem:
                        compare_text = await asyncio.to_thread(
                            Match_and_Compare_Agent,
                            product,
                            candidates
                        )
            
                    parsed_compare = None
                    try:
                        parsed_compare = json.loads(compare_text)
                    except Exception:
                        parsed_compare = compare_text
            
                    payload = {
                        "product_index": product_index,
                        "product": product,
                        "phrase": phrase,
                        "candidates": candidates,
                        "compare": parsed_compare,
                    }
                    return payload
            
                tasks = [
                    asyncio.create_task(process_one_product(j, p, ph))
                    for j, (p, ph) in enumerate(zip(products, phrases), start=1)
                ]
            
                for fut in asyncio.as_completed(tasks):
                    item = await fut
                    item = make_json_safe(item)
            
                    per_product_results.append(item)
            
                    yield json.dumps(
                        {
                            "type": "product_result",
                            "page": page_num,
                            "result": item
                        },
                        ensure_ascii=False
                    ) + "\n"
            
                page_result = make_json_safe({
                    "flyer_extractions": flyer_data,
                    "per_product": per_product_results,
                })
            
                upsert_run_page_output(DB_PATH, run_id, page_num, status="done", output=page_result)
                update_run_progress(DB_PATH, run_id, progress_page=page_num)
            
                yield json.dumps(
                    {"type": "page_done", "page": page_num, "products": len(per_product_results)},
                    ensure_ascii=False
                ) + "\n"
            except Exception as e:
                err = {"error": str(e), "error_type": e.__class__.__name__}
                upsert_run_page_output(DB_PATH, run_id, page_num, status="error", error=err)
                update_run_progress(DB_PATH, run_id, progress_page=page_num)
                yield json.dumps({"type": "page_error", "page": page_num, "error": err}, ensure_ascii=False) + "\n"

            finally:
                try:
                    os.unlink(png_path)
                except Exception:
                    pass

        try:
            doc.close()
        except Exception:
            pass

        mark_run_finished(DB_PATH, run_id, status="done")
        yield json.dumps({"type": "done", "run_id": run_id}, ensure_ascii=False) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson")







# -------------------------
# wettbewerbanalyze API
# -------------------------

@app.post("/api/wettbewerbanalyze")
async def wettbewerbanalyze(
    upload_id: str = Form(...),
    dpi: int = Form(300),
):
    """Extract products from all PDFs in a multi-PDF upload and persist them for later comparison."""
    docs = get_upload_documents(DB_PATH, upload_id)
    pdf_docs = docs.get("pdf") or []
    pdf_docs = [dict(r) for r in pdf_docs]  
    if len(pdf_docs) < 2:
        raise HTTPException(
            status_code=400,
            detail="Wettbewerbanalyze needs at least 2 PDFs attached to this upload_id.",
        )

    total_pages_all = 0
    pdf_meta = []
    for d in pdf_docs:
        storage_path = d.get("storage_path")
        if not storage_path or not os.path.exists(storage_path):
            raise HTTPException(
                status_code=400,
                detail=f"Missing storage file for document_id={d.get('document_id')}",
            )
        try:
            doc = fitz.open(storage_path)
            n = doc.page_count
            doc.close()
        except Exception:
            n = 0

        total_pages_all += n
        pdf_meta.append(
            {
                "document_id": d.get("document_id"),
                "original_name": d.get("original_name"),
                "pages": n,
            }
        )

    run_id = create_run(
        DB_PATH,
        upload_id=upload_id,
        tool="wettbewerbanalyze",
        status="queued",
        pages_total=total_pages_all,
        params={"dpi": dpi, "pdf_count": len(pdf_docs)},
    )
    mark_run_started(DB_PATH, run_id)

    async def stream():
        yield json.dumps(
            {
                "type": "start",
                "run_id": run_id,
                "upload_id": upload_id,
                "pdf_count": len(pdf_docs),
                "pages_total": total_pages_all,
                "pdfs": pdf_meta,
            },
            ensure_ascii=False,
        ) + "\n"

        global_page = 0 
        llm_sem = asyncio.Semaphore(3)  

        try:
            for pdf_idx, d in enumerate(pdf_docs, start=1):
                document_id = d.get("document_id")
                pdf_name = d.get("original_name") or f"pdf_{pdf_idx}"
                storage_path = d.get("storage_path")

                yield json.dumps(
                    {
                        "type": "doc_start",
                        "document_index": pdf_idx,
                        "document_id": document_id,
                        "filename": pdf_name,
                    },
                    ensure_ascii=False,
                ) + "\n"

                doc = fitz.open(storage_path)
                doc_pages = doc.page_count

                for i in range(doc_pages):
                    page_num = i + 1
                    page = doc.load_page(i)

                    pix = page.get_pixmap(dpi=dpi)
                    img_w, img_h = pix.width, pix.height

                    png_path = _save_pixmap_to_temp_png(pix)

                    global_page += 1

                    try:
                        async with llm_sem:
                            agent_out = await Prod_Extractor_Agent(png_path, img_w, img_h)

                        parsed = _try_parse_json(agent_out)

                        products = []
                        if isinstance(parsed, dict) and isinstance(parsed.get("products"), list):
                            products = parsed["products"]
                        
                        for idx, p in enumerate(products, start=1):
                            if not isinstance(p, dict):
                                continue
                        
                            bb = p.get("bbox") if isinstance(p.get("bbox"), dict) else {}
                        
                            row = {
                                "product_id": str(uuid.uuid4()),
                                "upload_id": upload_id,
                                "run_id": run_id,
                                "document_id": document_id,
                        
                                "run_page": global_page,
                                "doc_page": page_num,
                                "product_index": idx,
                        
                                "bbox_x": _safe_float(bb.get("x")),
                                "bbox_y": _safe_float(bb.get("y")),
                                "bbox_w": _safe_float(bb.get("w")),
                                "bbox_h": _safe_float(bb.get("h")),
                        
                                "category_path": str(p.get("category_path") or "unknown").strip(),
                                "category_conf": _safe_float(p.get("category_confidence")),
                        
                                "brand_norm": p.get("brand_norm") or None,
                                "product_name_norm": p.get("product_name_norm") or None,
                                "size_norm": p.get("size_norm") or None,
                                "count_norm": p.get("count_norm") or None,
                        
                                "brand_raw": p.get("brand_raw") or None,
                                "product_name_raw": p.get("product_name_raw") or None,
                                "size_raw": p.get("size_raw") or None,
                                "count_raw": p.get("count_raw") or None,
                        
                                "price_regular": _safe_float(p.get("price_regular")),
                                "price_offer": _safe_float(p.get("price_offer")),
                                "price_member": _safe_float(p.get("price_member")),
                        
                                "unit_price_regular_value": _safe_float(p.get("unit_price_regular_value")),
                                "unit_price_offer_value": _safe_float(p.get("unit_price_offer_value")),
                                "unit_price_member_value": _safe_float(p.get("unit_price_member_value")),
                                "unit_price_unit": p.get("unit_price_unit") or None,
                        
                                "price_member_label": p.get("price_member_label") or None,
                                "promo_type": p.get("promo_type") or None,
                                "promo_details": p.get("promo_details") or None,
                        
                                "key_tokens_json": _safe_json(p.get("key_tokens") or []),
                                "match_text": _build_match_text(p),
                        
                                "product_json": _safe_json(p),
                                "extracted_at": _utc_now_iso(),
                            }
                        
                            try:
                                insert_wettbewerb_product(DB_PATH, row)
                            except Exception as e:
                                print("WARN: insert_wettbewerb_product failed:", e)


                        page_payload = make_json_safe(
                            {
                                "document_id": document_id,
                                "document_index": pdf_idx,
                                "document_filename": pdf_name,
                                "doc_page": page_num,
                                "dpi": dpi,
                                "img_w": img_w,
                                "img_h": img_h,
                                "result_raw": agent_out,
                                "result_parsed": parsed,
                            }
                        )

                        upsert_run_page_output(
                            DB_PATH,
                            run_id,
                            global_page,
                            status="done",
                            output=page_payload,
                            document_id=document_id,
                            doc_page = page_num
                        )
                        update_run_progress(DB_PATH, run_id, progress_page=global_page)

                        products_count = 0
                        if isinstance(parsed, dict) and isinstance(parsed.get("products"), list):
                            products_count = len(parsed["products"])

                        yield json.dumps(
                            {
                                "type": "page_result",
                                "run_page": global_page,
                                "document_index": pdf_idx,
                                "document_id": document_id,
                                "doc_page": page_num,
                                "products": products_count,
                                "result": parsed,  # parsed dict or raw string
                            },
                            ensure_ascii=False,
                        ) + "\n"

                    except Exception as e:
                        err = {"error": str(e), "error_type": e.__class__.__name__}
                        upsert_run_page_output(DB_PATH, run_id, global_page, status="error", error=err)
                        update_run_progress(DB_PATH, run_id, progress_page=global_page)

                        yield json.dumps(
                            {
                                "type": "page_error",
                                "run_page": global_page,
                                "document_index": pdf_idx,
                                "document_id": document_id,
                                "doc_page": page_num,
                                "error": err,
                            },
                            ensure_ascii=False,
                        ) + "\n"

                    finally:
                        try:
                            os.unlink(png_path)
                        except Exception:
                            pass

                try:
                    doc.close()
                except Exception:
                    pass

                yield json.dumps(
                    {
                        "type": "doc_done",
                        "document_index": pdf_idx,
                        "document_id": document_id,
                        "filename": pdf_name,
                        "pages": doc_pages,
                    },
                    ensure_ascii=False,
                ) + "\n"

            categories = get_wettbewerb_categories_overview(DB_PATH, run_id=run_id)
            yield json.dumps(
                {
                    "type": "compare_phase_start",
                    "run_id": run_id,
                    "categories_total": len(categories),
                    "categories": [c.get("category_path") for c in categories],
                },
                ensure_ascii=False,
            ) + "\n"

            for cat_obj in categories:
                cat_path = (cat_obj.get("category_path") or "").strip()
                if not cat_path:
                    continue

                yield json.dumps(
                    {
                        "type": "category_start",
                        "run_id": run_id,
                        "category_path": cat_path,
                    },
                    ensure_ascii=False,
                ) + "\n"

                try:
                    prompt_text = build_category_bundle_text(
                        run_id=run_id,
                        category_path=cat_path,
                    )

                    print("======================== product comparer input ========================")
                    print(prompt_text)
                    print("======================== product comparer input ========================")

                    llm_out = await Wettbewerber_Match_and_Compare_Agent(prompt_text)
                    parsed_match = _best_effort_json(llm_out)

                    if not isinstance(parsed_match, dict):
                        raise ValueError("LLM did not return valid JSON object.")

                    parsed_match.setdefault("category_path", cat_path)

                    upsert_wettbewerb_category_match(
                        DB_PATH,
                        run_id=run_id,
                        category_path=cat_path,
                        status="done",
                        match_obj=make_json_safe(parsed_match),
                        error_message=None,
                    )

                    yield json.dumps(
                        {
                            "type": "category_done",
                            "run_id": run_id,
                            "category_path": cat_path,
                            "raw_output": llm_out,
                            "match": make_json_safe(parsed_match),
                        },
                        ensure_ascii=False,
                    ) + "\n"
                except Exception as e:
                    upsert_wettbewerb_category_match(
                        DB_PATH,
                        run_id=run_id,
                        category_path=cat_path,
                        status="error",
                        match_obj=None,
                        error_message=str(e),
                    )
                    yield json.dumps(
                        {
                            "type": "category_error",
                            "run_id": run_id,
                            "category_path": cat_path,
                            "error": str(e),
                        },
                        ensure_ascii=False,
                    ) + "\n"

            mark_run_finished(DB_PATH, run_id, status="done")
            yield json.dumps({"type": "done", "run_id": run_id}, ensure_ascii=False) + "\n"

        except Exception as e:
            mark_run_finished(DB_PATH, run_id, status="error", error_message=str(e))
            yield json.dumps(
                {"type": "fatal_error", "run_id": run_id, "error": str(e)},
                ensure_ascii=False,
            ) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson")



# -------------------------
# EXPORT PDF (reads issues from DB instead of runs/<id>.json)
# -------------------------

@app.post("/api/export_pdf")
async def export_pdf_API(
    pdf: UploadFile = File(...),
    upload_id: str = Form(...),
    export_mode: str = Form(...),  # pdfcheck | plausicheck | infocheck | merged_pdf_plausi
):
    """Export an annotated PDF using stored run outputs or persisted issue rows."""
    if not (pdf.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Bitte einen PDF hochladen...")

    allowed = {"pdfcheck", "plausicheck", "infocheck", "cicheck", "rechtskonformitaet", "merged_pdf_plausi"}
    if export_mode not in allowed:
        raise HTTPException(status_code=400, detail="Invalid export_mode")

    pdf_bytes = await pdf.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="Empty PDF")

    pdf_sha = _sha256_hex(pdf_bytes)

    docs = get_upload_documents(DB_PATH, upload_id)
    pdf_doc = docs.get("pdf")
    if not pdf_doc:
        raise HTTPException(status_code=400, detail="upload_id has no PDF attached (role='pdf'). Run an analysis first.")

    stored_sha = (pdf_doc.get("sha256") if isinstance(pdf_doc, dict) else pdf_doc["sha256"])
    if stored_sha and stored_sha != pdf_sha:
        raise HTTPException(
            status_code=400,
            detail="This PDF does not match the PDF associated with upload_id. "
                   "Please run analysis again for the currently uploaded PDF."
        )

    base = os.path.splitext(pdf.filename or "document.pdf")[0]
    out_name = f"{base}_kommentiert.pdf"

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_in:
        tmp_in.write(pdf_bytes)
        in_path = tmp_in.name

    fd, out_path = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)

    def need(tool: str) -> str:
        rid = get_latest_run_id(DB_PATH, upload_id=upload_id, tool=tool, status="done")
        if not rid:
            raise HTTPException(status_code=400, detail=f"No completed run found for tool={tool} in this upload_id")
        return rid

    try:
        if export_mode in {"cicheck", "rechtskonformitaet"}:
            run_id = need(export_mode)
            page_issues = get_issues_for_run_grouped(DB_PATH, run_id)  # {page_index0: [issue_dicts...]}
            await export_pdf(in_path, out_path, page_issues, run_type=export_mode)
            return FileResponse(out_path, media_type="application/pdf", filename=out_name)
        if export_mode == "merged_pdf_plausi":
            run_pairs = [("pdfcheck", need("pdfcheck")), ("plausicheck", need("plausicheck"))]
        else:
            run_pairs = [(export_mode, need(export_mode))]

        def build_page_issues_for_run(run_id: str, tool_name: str) -> Dict[int, list]:
            run_data = get_run(DB_PATH, run_id)
            if not run_data:
                raise HTTPException(status_code=404, detail=f"run_id not found in DB: {run_id}")

            run_type = tool_name  
            page_issues: Dict[int, list] = {}

            for p in run_data.get("pages") or []:
                page_num = int(p["page"])
                output = p.get("output")

                parsed = None
                if isinstance(output, dict) and "result_parsed" in output:
                    parsed = output.get("result_parsed")
                else:
                    parsed = output

                issues = _issues_from_parsed(parsed)

                if not issues and run_type == "infocheck" and isinstance(parsed, dict):
                    cmp = _parse_compare(parsed.get("compare"))
                    if isinstance(cmp, dict) and "products" in cmp:
                        issues = abgleich_products_to_issues(cmp)
                    else:
                        issues = []

                if issues:
                    page_index = page_num - 1
                    page_issues[page_index] = issues

            return page_issues

        if len(run_pairs) == 1:
            tool_name, run_id = run_pairs[0]
            page_issues = build_page_issues_for_run(run_id, tool_name)
            await export_pdf(in_path, out_path, page_issues, run_type=tool_name)

        else:
            fd2, mid_path = tempfile.mkstemp(suffix=".pdf")
            os.close(fd2)

            try:
                tool1, run1 = run_pairs[0]
                tool2, run2 = run_pairs[1]

                issues1 = build_page_issues_for_run(run1, tool1)
                issues2 = build_page_issues_for_run(run2, tool2)

                await export_pdf(in_path, mid_path, issues1, run_type=tool1)
                await export_pdf(mid_path, out_path, issues2, run_type=tool2)

            finally:
                try:
                    os.remove(mid_path)
                except Exception:
                    pass

        return FileResponse(out_path, media_type="application/pdf", filename=out_name)

    finally:
        try:
            os.remove(in_path)
        except Exception:
            pass




# -------------------------
# fetch latest runs from db
# -------------------------

@app.get("/api/uploads/{upload_id}/latest_runs")
async def api_latest_runs(upload_id: str):
    """Return the latest completed run IDs for each tool within one upload session."""
    tools = ["pdfcheck", "plausicheck", "infocheck", "cicheck", "rechtskonformitaet","wettbewerbanalyze"]
    latest = get_latest_runs_map(DB_PATH, upload_id=upload_id, tools=tools, status="done")
    return JSONResponse({"upload_id": upload_id, "latest": latest})






# -------------------------
# save the upload id upon uploading new file 
# -------------------------


@app.post("/api/uploads/start")
async def start_upload(pdf: UploadFile = File(...)):
    """Create a single-PDF upload session, persist the file, and return upload metadata."""
    if not (pdf.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file")

    pdf_bytes = await pdf.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="Empty file")

    upload_id = create_upload(DB_PATH)

    pdf_document_id, pdf_path = _persist_pdf_bytes_as_document(
        pdf_bytes,
        pdf.filename or "document.pdf",
        getattr(pdf, "content_type", "application/pdf"),
    )
    add_upload_item(DB_PATH, upload_id=upload_id, document_id=pdf_document_id, role="pdf")

    return JSONResponse({
        "upload_id": upload_id,
        "pdf_sha256": _sha256_hex(pdf_bytes),
        "pages": fitz.open(stream=pdf_bytes, filetype="pdf").page_count
    })



# -------------------------
# save the multiple uploads
# -------------------------

@app.post("/api/uploads/start_multi")
async def start_upload_multi(pdfs: List[UploadFile] = File(...)):
    """Create a multi-PDF upload session for Wettbewerb analysis and return stored PDF metadata."""
    if not pdfs:
        raise HTTPException(status_code=400, detail="No files uploaded")

    upload_id = create_upload(DB_PATH)

    infos = []
    for pdf in pdfs:
        if not (pdf.filename or "").lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail=f"Not a PDF: {pdf.filename}")

        pdf_bytes = await pdf.read()
        if not pdf_bytes:
            continue

        pdf_document_id, _ = _persist_pdf_bytes_as_document(
            pdf_bytes,
            pdf.filename or "document.pdf",
            getattr(pdf, "content_type", "application/pdf"),
        )
        add_upload_item(DB_PATH, upload_id=upload_id, document_id=pdf_document_id, role="pdf")

        try:
            pages = fitz.open(stream=pdf_bytes, filetype="pdf").page_count
        except Exception:
            pages = None

        infos.append({
            "filename": pdf.filename,
            "document_id": pdf_document_id,
            "pdf_sha256": _sha256_hex(pdf_bytes),
            "pages": pages,
        })

    return JSONResponse({"upload_id": upload_id, "pdfs": infos})







# -------------------------
# delete older uploads with no runs
# -------------------------

@app.post("/api/uploads/{upload_id}/abandon")
async def abandon_upload(upload_id: str):
    """Delete an upload session only if it has no associated runs yet."""
    with connect(DB_PATH) as conn:
        r = conn.execute("SELECT COUNT(*) AS n FROM runs WHERE upload_id=?", (upload_id,)).fetchone()
        if not r:
            raise HTTPException(status_code=404, detail="upload_id not found")

        if int(r["n"]) > 0:
            return JSONResponse({"upload_id": upload_id, "deleted": False, "reason": "has_runs"})

        conn.execute("DELETE FROM uploads WHERE upload_id=?", (upload_id,))
        return JSONResponse({"upload_id": upload_id, "deleted": True})
    


@app.get("/api/wettbewerb/{run_id}/categories")
async def api_wettbewerb_categories(run_id: str):
    """Return the eligible Wettbewerb categories overview for one extraction run."""
    cats = get_wettbewerb_categories_overview(DB_PATH, run_id=run_id)
    return JSONResponse({"run_id": run_id, "categories": cats})




@app.get("/api/wettbewerb/{run_id}/category_dump")
async def api_wettbewerb_category_dump(
    run_id: str,
    category_path: str,
    per_doc_limit: int = 0,   # 0 = no limit
):
    """Return grouped product lines for one category, mainly for debugging prompt input."""
    by_doc = get_wettbewerb_products_for_category(
        DB_PATH,
        run_id=run_id,
        category_path=category_path,
        per_doc_limit=(per_doc_limit if per_doc_limit > 0 else None),
    )

    blocks = {}
    for doc_id, products in by_doc.items():
        lines = [format_wettbewerb_product_line(p) for p in products]
        blocks[doc_id] = "\n".join(lines)

    return JSONResponse({
        "run_id": run_id,
        "category_path": category_path,
        "doc_ids": list(by_doc.keys()),
        "counts": {doc_id: len(v) for doc_id, v in by_doc.items()},
        "blocks": blocks,  
    })



@app.post("/api/wettbewerb/{run_id}/compare")
async def api_wettbewerb_compare(
    run_id: str,
    category_path: Optional[str] = Form(None),

    per_doc_limit: int = Form(0),

    max_categories: int = Form(0),

    force: int = Form(0),

    llm_concurrency: int = Form(2),
):
    """
    Compare extracted Wettbewerb products across documents category by category.

    Parameters:
    - `run_id`: extraction run whose persisted products should be compared.
    - `category_path`: optional single-category filter for targeted reruns/debugging.
    - `per_doc_limit`: optional prompt-size cap per document.
    - `max_categories`: optional limit on how many categories to process.
    - `force`: rerun categories even when a cached comparison exists.
    - `llm_concurrency`: max number of category comparison LLM calls in flight.

    Returns:
    - NDJSON stream with `start`, `category_start`, `category_done`, `category_error`, and `done` events.
    """

    cats = get_wettbewerb_categories_overview(DB_PATH, run_id=run_id)

    if not isinstance(cats, list) or not cats:
        raise HTTPException(status_code=400, detail="No categories found for this run_id. Did extraction run succeed?")

    if category_path:
        selected = [c for c in cats if (c.get("category_path") == category_path)]
        if not selected:
            raise HTTPException(status_code=404, detail="category_path not found for this run_id")
        cats = selected


    eligible = []
    for c in cats:
        docs_n = c.get("docs") or c.get("doc_count") or c.get("documents") or 0
        try:
            docs_n = int(docs_n)
        except Exception:
            docs_n = 0
        if docs_n >= 2:
            eligible.append(c)

    if not eligible:
        raise HTTPException(status_code=400, detail="No eligible categories with >= 2 documents.")

    if max_categories and max_categories > 0:
        eligible = eligible[: max_categories]

    sem = asyncio.Semaphore(max(1, int(llm_concurrency)))

    async def stream():
        yield json.dumps(
            {
                "type": "start",
                "run_id": run_id,
                "categories_total": len(eligible),
                "force": bool(force),
                "per_doc_limit": per_doc_limit,
                "max_categories": max_categories,
                "llm_concurrency": llm_concurrency,
            },
            ensure_ascii=False,
        ) + "\n"

        async def process_one_category(cat_obj: dict):
            cat_path = (cat_obj.get("category_path") or "").strip()
            if not cat_path:
                return {"type": "category_error", "category_path": "", "error": "missing category_path"}

            yield_payload_start = json.dumps(
                {"type": "category_start", "category_path": cat_path},
                ensure_ascii=False,
            ) + "\n"

            if not force:
                existing = get_wettbewerb_category_match(DB_PATH, run_id=run_id, category_path=cat_path)
                if existing and existing.get("status") == "done" and existing.get("match") is not None:
                    return {
                        "stream": [yield_payload_start],
                        "final": {
                            "type": "category_done",
                            "category_path": cat_path,
                            "cached": True,
                            "match": existing["match"],
                        },
                    }

            try:
                text = build_category_bundle_text(
                    run_id=run_id,
                    category_path=cat_path,
                    per_doc_limit=(per_doc_limit if per_doc_limit > 0 else None),
                )
            except Exception as e:
                upsert_wettbewerb_category_match(
                    DB_PATH,
                    run_id=run_id,
                    category_path=cat_path,
                    status="error",
                    match_obj=None,
                    error_message=str(e),
                )
                return {
                    "stream": [yield_payload_start],
                    "final": {
                        "type": "category_error",
                        "category_path": cat_path,
                        "error": str(e),
                    },
                }

            try:
                async with sem:
                    llm_out = await Wettbewerber_Match_and_Compare_Agent(text)

                parsed = _best_effort_json(llm_out)

                if not isinstance(parsed, dict):
                    raise ValueError("LLM did not return valid JSON object.")

                parsed.setdefault("category_path", cat_path)

                upsert_wettbewerb_category_match(
                    DB_PATH,
                    run_id=run_id,
                    category_path=cat_path,
                    status="done",
                    match_obj=make_json_safe(parsed),
                    error_message=None,
                )

                return {
                    "stream": [yield_payload_start],
                    "final": {
                        "type": "category_done",
                        "category_path": cat_path,
                        "cached": False,
                        "match": make_json_safe(parsed),
                    },
                }

            except Exception as e:
                upsert_wettbewerb_category_match(
                    DB_PATH,
                    run_id=run_id,
                    category_path=cat_path,
                    status="error",
                    match_obj=None,
                    error_message=str(e),
                )
                return {
                    "stream": [yield_payload_start],
                    "final": {
                        "type": "category_error",
                        "category_path": cat_path,
                        "error": str(e),
                    },
                }

        tasks = [asyncio.create_task(process_one_category(c)) for c in eligible]

        for fut in asyncio.as_completed(tasks):
            item = await fut
            for s in item.get("stream", []):
                yield s
            yield json.dumps(item["final"], ensure_ascii=False) + "\n"

        yield json.dumps({"type": "done", "run_id": run_id}, ensure_ascii=False) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson")
