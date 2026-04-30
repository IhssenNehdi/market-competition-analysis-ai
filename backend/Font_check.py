import fitz  # PyMuPDF
import json


def font_ci_issues_grouped(pdf_path: str, page_number: int, max_violations_per_font: int = 40):
    """
    Output:
    {
      "Issues_list": [
        {
          "Type": "Font",
          "Found": "Non-approved font detected: \"...\".",
          "violations": [
            { "text": "...", "bbox": [x0, y0, x1, y1], "page": N },
            ...
          ]
        }
      ]
    }
    """

    ALLOWED_KEYWORDS = ["akko"]  

    def is_allowed_font(font_name: str) -> bool:
        fn = (font_name or "").lower()
        return any(k in fn for k in ALLOWED_KEYWORDS)

    doc = fitz.open(pdf_path)
    page = doc.load_page(page_number - 1)
    H = page.rect.height
    text_dict = page.get_text("dict")

    viol = {}

    for block in text_dict.get("blocks", []):
        if block.get("type") != 0:
            continue

        for line in block.get("lines", []):
            for span in line.get("spans", []):
                font = span.get("font") or ""
                text = (span.get("text") or "").strip()
                bbox = span.get("bbox")  

                if not text or not font or not bbox:
                    continue

                if not is_allowed_font(font):
                    x0, y0, x1, y1 = bbox
                    bbox_pdf = [x0, H - y1, x1, H - y0]
                    bbox_norm = [round(b, 2) for b in bbox_pdf]
                    viol.setdefault(font, []).append((text, bbox_norm))

    doc.close()

    issues = []
    for font, items in viol.items():
        seen = set()
        uniq = []
        for t, b in items:
            key = (t, tuple(b))
            if key in seen:
                continue
            seen.add(key)
            uniq.append((t, b))

        uniq = uniq[:max_violations_per_font]

        issues.append({
            "Type": "Font",
            "Found": f'falsche Schriftart erkannt !! : "{font}".',
            "violations": [
                {"text": t, "bbox": b, "page": page_number}
                for t, b in uniq
            ]
        })

    return {"Issues_list": issues}