# ExportPDF.py
import os, json, re, tempfile
import fitz
from backend.agents import PositionDetectionAgent


def _save_pixmap_to_temp_png(pix: fitz.Pixmap) -> str:
    """Create a closed temp path before asking PyMuPDF to write on Windows."""
    fd, png_path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    pix.save(png_path)
    return png_path

def _extract_json_obj_from_text(text: str):
    if isinstance(text, (dict, list)):
        return text
    if not isinstance(text, str):
        return None
    s = text.strip()
    try:
        return json.loads(s)
    except Exception:
        pass
    m = re.search(r"\{.*\}", s, flags=re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None



TITLE_MAP = {
    "pdfcheck": "Rechtschreibfehler",
    "plausicheck": "Plausifehler",
    "infocheck": "Abgleich Werbeliste Fehler",
    "cicheck": "CI-Konformität",
    "rechtskonformitaet": "Rechtskonformität",
}

def _pdfjs_rect_to_fitz_rect(rect: list, page_height: float) -> list:
    """
    Convert PDF.js rect [x1,y1,x2,y2] (origin bottom-left)
    to PyMuPDF rect [x1,y1,x2,y2] (origin top-left).
    """
    x1, y1, x2, y2 = [float(v) for v in rect]
    return [x1, page_height - y2, x2, page_height - y1]


async def export_pdf(input_path: str, output_path: str, page_issues: dict, run_type: str = "Run") -> None:
    """
    page_issues: dict like { page_index: [issue_dicts...] }
    """
    doc = fitz.open(input_path)

    for page_index, issues in page_issues.items():
        if not issues:
            continue
        if not (0 <= page_index < doc.page_count):
            continue

        page = doc.load_page(page_index)

        have_direct_bbox = True
        for it in issues:
            bb = (it or {}).get("bbox")
            if not (isinstance(bb, list) and len(bb) == 4):
                have_direct_bbox = False
                break
        
        if have_direct_bbox:
            pdf_rect = page.rect
        
            for it in issues:
                found = (it.get("Found") or it.get("found") or "").strip()
                sugg  = (it.get("Suggestion") or it.get("suggestion") or "").strip()
                issue_tool = (it.get("__tool") or run_type or "Run")
                display_title = TITLE_MAP.get(issue_tool, issue_tool)
        
                text = "\n".join([
                    f"Gefunden: {found}" if found else "",
                    f"Vorschlag: {sugg}" if sugg else ""
                ]).strip()
                if not text:
                    continue

                bbox = it["bbox"]

                if issue_tool in {"cicheck", "rechtskonformitaet"}:
                    bbox = _pdfjs_rect_to_fitz_rect(bbox, float(pdf_rect.height))

                x1, y1, x2, y2 = [float(v) for v in bbox]
                cx = (min(x1, x2) + max(x1, x2)) / 2.0
                cy = (min(y1, y2) + max(y1, y2)) / 2.0
        
                cx = max(0.0, min(cx, float(pdf_rect.width)))
                cy = max(0.0, min(cy, float(pdf_rect.height)))
        
                annot = page.add_text_annot(fitz.Point(cx, cy), text)
                annot.set_info(title=display_title)
                annot.update()
        
            continue

        pix = page.get_pixmap(dpi=150)
        img_w, img_h = pix.width, pix.height

        png_path = _save_pixmap_to_temp_png(pix)

        try:
            issues_payload = json.dumps({"Issues_list": issues}, ensure_ascii=False)
            llm_out = await PositionDetectionAgent(png_path, issues_payload, img_w, img_h)

            pos_obj = _extract_json_obj_from_text(llm_out) or {}
            pos_list = pos_obj.get("comments") or []

            anchors = {}
            for item in pos_list:
                try:
                    idx = int(item.get("index"))
                except Exception:
                    continue
                a = item.get("anchor")
                if isinstance(a, dict):
                    anchors[idx] = a

            pdf_rect = page.rect

            for idx, it in enumerate(issues):
                if not isinstance(it, dict):
                    continue

                found = (it.get("Found") or it.get("found") or "").strip()
                sugg  = (it.get("Suggestion") or it.get("suggestion") or "").strip()
                typ   = (it.get("Type") or it.get("type") or "").strip()
                sev   = (it.get("Severity") or it.get("severity") or "").strip()

                text = "\n".join([
                    f"Gefunden: {found}" if found else "",
                    f"Vorschlag: {sugg}" if sugg else ""
                ]).strip()
                if not text:
                    continue

                a = anchors.get(idx)
                if not a:
                    a = {"x": 20, "y": 40 + idx * 60, "w": 10, "h": 10}


                ax = float(a.get("x", 0)); ay = float(a.get("y", 0))
                aw = float(a.get("w", 0)); ah = float(a.get("h", 0))

                px = max(0.0, min(ax + aw / 2.0, img_w))
                py = max(0.0, min(ay + ah / 2.0, img_h))

                pdf_x = (px / img_w) * pdf_rect.width
                pdf_y = (py / img_h) * pdf_rect.height

                annot = page.add_text_annot(fitz.Point(pdf_x, pdf_y), text)
                issue_tool = (it.get("__tool") or run_type or "Run")
                display_title = TITLE_MAP.get(issue_tool, issue_tool)
                annot.set_info(title=display_title)
                annot.update()

        finally:
            try:
                os.unlink(png_path)
            except Exception:
                pass

    doc.save(output_path, deflate=True)
    doc.close()
