"""PDF helpers for reading (section 6) and verification (VR-2, VR-3).

Usage:
  python pdf_tools.py info FILE.pdf                 # page count, reading mode (RD-2), outline, scanned pages
  python pdf_tools.py text FILE.pdf PAGES [--ocr]   # text of file pages, e.g. 1-3,7 (1-based file pages)
  python pdf_tools.py render FILE.pdf PAGE OUT.png  # page image for visual inspection
  python pdf_tools.py printed FILE.pdf PAGE         # printed page label, if the PDF has one

File pages are positions in the PDF file starting at 1 (EV-3).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import FULL_READ_THRESHOLD  # noqa: E402

MIN_TEXT_CHARS = 40  # below this a page is treated as scanned (RD-7)


def parse_pages(spec: str, total: int) -> list[int]:
    out: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    bad = [p for p in out if p < 1 or p > total]
    if bad:
        raise SystemExit(f"pages out of range 1-{total}: {bad}")
    return out


def page_text(doc, page_no: int, ocr: bool = False) -> tuple[str, bool]:
    """Return (text, used_ocr) for a 1-based file page."""
    page = doc[page_no - 1]
    text = page.get_text("text")
    if len(text.strip()) >= MIN_TEXT_CHARS or not ocr:
        return text, False
    import pytesseract
    from PIL import Image
    pix = page.get_pixmap(dpi=300)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    return pytesseract.image_to_string(img, lang="eng+spa"), True


def info(path: str) -> dict:
    doc = pymupdf.open(path)
    total = doc.page_count
    scanned = [i + 1 for i in range(total) if len(doc[i].get_text("text").strip()) < MIN_TEXT_CHARS]
    toc = [{"level": lvl, "title": title, "file_page": page} for lvl, title, page in doc.get_toc()]
    mode = "full" if total < FULL_READ_THRESHOLD else ("sections" if toc else "sections_check_structure")
    return {
        "file": Path(path).name,
        "total_pages": total,
        "reading_mode_by_rule": mode,  # RD-2/RD-3; no outline -> the agent checks headings, else RD-5
        "outline": toc,
        "scanned_pages": scanned,
        "needs_ocr": bool(scanned),
        "has_page_labels": any(doc[i].get_label() for i in range(total)),
    }


def printed_label(path: str, page_no: int) -> str:
    doc = pymupdf.open(path)
    return doc[page_no - 1].get_label() or ""


def render(path: str, page_no: int, out: str, dpi: int = 150) -> None:
    doc = pymupdf.open(path)
    doc[page_no - 1].get_pixmap(dpi=dpi).save(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["info", "text", "render", "printed"])
    ap.add_argument("file")
    ap.add_argument("args", nargs="*")
    ap.add_argument("--ocr", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "info":
        print(json.dumps(info(a.file), indent=2, ensure_ascii=False))
    elif a.cmd == "text":
        doc = pymupdf.open(a.file)
        for p in parse_pages(a.args[0], doc.page_count):
            text, used = page_text(doc, p, a.ocr)
            print(f"===== file page {p}{' (OCR)' if used else ''} =====")
            print(text)
    elif a.cmd == "render":
        render(a.file, int(a.args[0]), a.args[1])
    elif a.cmd == "printed":
        print(printed_label(a.file, int(a.args[0])))


if __name__ == "__main__":
    main()
