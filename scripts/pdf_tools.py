"""PDF helpers for reading (section 6) and verification (VR-2, VR-3).

Usage:
  python pdf_tools.py info FILE.pdf                 # page count, reading mode (RD-2), outline, scanned pages
  python pdf_tools.py text FILE.pdf PAGES [--ocr]   # text of file pages, e.g. 1-3,7 (1-based file pages)
  python pdf_tools.py render FILE.pdf PAGE OUT.png  # page image for visual inspection
  python pdf_tools.py printed FILE.pdf PAGE         # printed page label, if the PDF has one
  python pdf_tools.py clean FILE.pdf PAGES          # body text: running headers/footers removed (RD-9)
  python pdf_tools.py layer FILE.pdf                # is the text layer usable, or does it need OCR (RD-7)

File pages are positions in the PDF file starting at 1 (EV-3).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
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


# ---------------------------------------------------------------- clean body text (RD-9)
_EDGE_LINES = 3  # lines at the top and bottom of a page that may be running headers or footers
_PAGE_NO = re.compile(r"^(page\s*)?\d{1,4}(\s*(of|/|de)\s*\d{1,4})?$", re.I)
_REF_HEADING = re.compile(r"^\s*(\d+\.?\s*)?(references|bibliography|referencias|bibliograf\u00eda|"
                          r"literature cited|works cited|reference list)\s*$", re.I)
_APPENDIX_HEADING = re.compile(r"^\s*(appendix|appendices|annex|anexo|ap\u00e9ndice)\b", re.I)
_YEAR = re.compile(r"\b(?:19|20)\d\d[a-z]?\b")


def _edge_count(n_lines: int) -> int:
    """Edge lines to inspect: up to 3, never more than a third of the page's lines."""
    return min(_EDGE_LINES, n_lines // 3)


def _edge_key(line: str) -> str:
    """Running headers repeat with a changing page number: compare them with digits masked."""
    return re.sub(r"\d+", "#", line.strip().lower())


def running_lines(pages: list[str]) -> set[str]:
    """Keys of lines that repeat at the top or bottom of many pages (running headers and footers)."""
    if len(pages) < 3:
        return set()
    counts: Counter = Counter()
    for t in pages:
        lines = [l for l in t.splitlines() if l.strip()]
        k = _edge_count(len(lines))
        edge = lines[:k] + lines[-k:] if k else []
        counts.update({_edge_key(l) for l in edge})
    need = max(3, int(0.4 * len(pages)))
    return {k for k, c in counts.items() if c >= need and k}


def clean_page(text: str, running: set[str]) -> str:
    """Drop running headers/footers and bare page numbers from the top and bottom lines only."""
    lines = text.splitlines()
    idx = [i for i, l in enumerate(lines) if l.strip()]
    k = _edge_count(len(idx))
    edge = set(idx[:k] + idx[-k:]) if k else set()
    keep = [l for i, l in enumerate(lines)
            if not (i in edge and (_edge_key(l) in running or _PAGE_NO.match(l.strip())))]
    return "\n".join(keep)


def references_start(pages: list[str]) -> tuple[int, int] | None:
    """(page index, line index) of the last reference-list heading in the second half of the file."""
    found = None
    for pi in range(len(pages) // 2, len(pages)):
        for li, l in enumerate(pages[pi].splitlines()):
            if _REF_HEADING.match(l):
                found = (pi, li)
    return found


def looks_like_references(text: str) -> bool:
    """A page of references names a year every few lines (measured on 60 articles: 20 or more per 1,000 words;
    appendices without a heading: 0 to 10). A page with little text is taken as references."""
    words = len(text.split())
    return words < 80 or 1000 * len(_YEAR.findall(text)) / words >= 12


def clean_document(doc) -> dict:
    """Body text per file page: running headers/footers removed, reference list dropped,
    appendices after the reference list kept. File page numbers are unchanged (EV-3)."""
    raw = [doc[i].get_text("text") for i in range(doc.page_count)]
    running = running_lines(raw)
    pages = [clean_page(t, running) for t in raw]
    ref = references_start(pages)
    status = ["body"] * len(pages)
    if ref:
        pi, li = ref
        lines = pages[pi].splitlines()
        pages[pi] = "\n".join(lines[:li])
        appendix = False
        for j in range(pi + 1, len(pages)):
            if not appendix:
                body = pages[j].splitlines()
                head = next((n for n, l in enumerate(body) if _APPENDIX_HEADING.match(l)), None)
                if head is not None:  # the heading can come after the last references
                    appendix, pages[j] = True, "\n".join(body[head:])
                elif not looks_like_references(pages[j]):
                    appendix = True
            if appendix:
                status[j] = "appendix"
            else:
                status[j], pages[j] = "references", ""
        if not pages[pi].strip():
            status[pi] = "references"
    return {"pages": pages, "status": status, "running_lines_removed": sorted(running),
            "references_from_page": (ref[0] + 1) if ref else None}


def text_layer_ok(doc, sample: int = 6) -> bool:
    """False when the text layer is missing or garbled (font-encoding faults), so OCR is needed (RD-7)."""
    idx = list(range(doc.page_count))[:sample]
    text = "".join(doc[i].get_text("text") for i in idx)
    letters = [c for c in text if not c.isspace()]
    if len(letters) < MIN_TEXT_CHARS * max(1, len(idx) // 2):
        return False
    plain = sum(c.isascii() and (c.isalnum() or c in ".,;:()-'\"%/") or c.isalpha() for c in letters)
    words = re.findall(r"[A-Za-z\u00c0-\u024f]{2,}", text)
    vowelled = sum(bool(re.search(r"[aeiouyAEIOUY\u00e1\u00e9\u00ed\u00f3\u00fa]", w)) for w in words)
    return plain / len(letters) > 0.85 and bool(words) and vowelled / len(words) > 0.7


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
        "text_layer_ok": text_layer_ok(doc),
        "references_from_page": clean_document(doc)["references_from_page"],
    }


def printed_label(path: str, page_no: int) -> str:
    doc = pymupdf.open(path)
    return doc[page_no - 1].get_label() or ""


def render(path: str, page_no: int, out: str, dpi: int = 150) -> None:
    doc = pymupdf.open(path)
    doc[page_no - 1].get_pixmap(dpi=dpi).save(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["info", "text", "render", "printed", "clean", "layer"])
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
    elif a.cmd == "clean":
        doc = pymupdf.open(a.file)
        c = clean_document(doc)
        for p in parse_pages(a.args[0], doc.page_count):
            print(f"===== file page {p} [{c['status'][p - 1]}] =====")
            print(c["pages"][p - 1])
    elif a.cmd == "layer":
        print(json.dumps({"file": Path(a.file).name, "text_layer_ok": text_layer_ok(pymupdf.open(a.file))}))


if __name__ == "__main__":
    main()
