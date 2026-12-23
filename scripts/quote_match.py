"""Check 1 of the reviewer (VR-3): is the exact quote on the cited file page(s)?

Usage:
  python quote_match.py RUN_DIR --round 1      # checks entries with status 'submitted'
  python quote_match.py RUN_DIR --round 2      # checks entries with status 'fixed'

Writes evidence/quote_checks_round<N>.jsonl and prints a summary. Each result is
  pass               quote found on the cited page(s) under EV-2 normalisation
  fail               not found (reason says why: wrong file, page out of range, text differs)
  needs_visual       page has no extractable text, or the quote came from OCR (RD-7):
                     the reviewer must inspect the page image itself
The script reads the source PDF itself (VR-2); it never uses text supplied by the documentary agent.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import normalise, read_jsonl, run_paths, write_jsonl  # noqa: E402
from pdf_tools import clean_page, running_lines  # noqa: E402

MIN_TEXT_CHARS = 40
_HYPHEN_BREAK = re.compile(r"(\w)[-\u2010\u2011]\n[ \t]*(\w)")


def page_variants(raw: str) -> list[str]:
    """Two readings of end-of-line hyphens: dropped (econo-|my -> economy)
    and kept (cost-|effective -> cost-effective). EV-2 allows either."""
    dropped = normalise(raw)
    kept = normalise(_HYPHEN_BREAK.sub(r"\1-\2", raw))
    return list({dropped, kept})


def check_entry(entry: dict, docs_dir: Path) -> dict:
    res = {"entry_id": entry["entry_id"], "file_name": entry.get("file_name"),
           "file_pages": entry.get("file_pages")}
    f = docs_dir / entry.get("file_name", "")
    if not entry.get("file_name") or not f.is_file():
        return {**res, "quote_check": "fail", "reason": "named document not in the corpus"}
    try:
        doc = pymupdf.open(f)
    except Exception as e:  # noqa: BLE001
        return {**res, "quote_check": "needs_visual", "reason": f"cannot open PDF: {e}"}
    pages = sorted(int(p) for p in entry.get("file_pages") or [])
    if not pages:
        return {**res, "quote_check": "fail", "reason": "no file page given"}
    if pages[0] < 1 or pages[-1] > doc.page_count:
        return {**res, "quote_check": "fail", "reason": f"page out of range (file has {doc.page_count})"}
    if pages != list(range(pages[0], pages[-1] + 1)):
        return {**res, "quote_check": "fail", "reason": "cited pages are not consecutive"}
    raw = "\n".join(doc[p - 1].get_text("text") for p in pages)
    if any(len(doc[p - 1].get_text("text").strip()) < MIN_TEXT_CHARS for p in pages):
        return {**res, "quote_check": "needs_visual", "reason": "no extractable text on a cited page"}
    quote = normalise(entry["quote"])
    if not quote:
        return {**res, "quote_check": "fail", "reason": "empty quote"}
    found = any(quote in v for v in page_variants(raw))
    if not found and len(pages) > 1:
        # a quote across a page break: running headers/footers sit between the halves (EV-3, RD-9)
        running = running_lines([doc[i].get_text("text") for i in range(doc.page_count)])
        joined = "\n".join(clean_page(doc[p - 1].get_text("text"), running) for p in pages)
        found = any(quote in v for v in page_variants(joined))
    if not found and ("..." in entry["quote"] or "\u2026" in entry["quote"]):
        return {**res, "quote_check": "fail", "reason": "quote shortened with an ellipsis (EV-2)"}
    if found and len(pages) > 1:  # every cited page must hold part of the quote
        alone = [p for p in pages if any(quote in v for v in page_variants(doc[p - 1].get_text("text")))]
        if alone:
            return {**res, "quote_check": "fail", "reason": f"the whole quote is on file page {alone[0]}: cite only that page"}
    if found and entry.get("ocr"):
        return {**res, "quote_check": "needs_visual", "reason": "OCR quote: confirm against page image (RD-7)"}
    if found:
        return {**res, "quote_check": "pass", "reason": ""}
    if entry.get("ocr"):  # the text layer can be garbled (font-encoding fault); OCR quotes are checked on the page image
        return {**res, "quote_check": "needs_visual", "reason": "OCR quote not in the text layer: confirm against page image (RD-7)"}
    # diagnose a wrong page: is the quote elsewhere in the same file?
    elsewhere = [i + 1 for i in range(doc.page_count)
                 if any(quote in v for v in page_variants(doc[i].get_text("text")))]
    reason = (f"text not on cited page; found on file page(s) {elsewhere}" if elsewhere
              else "text not found on cited page(s)")
    return {**res, "quote_check": "fail", "reason": reason}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--round", type=int, choices=[1, 2], required=True)
    a = ap.parse_args(argv)
    p = run_paths(a.run)
    want = "submitted" if a.round == 1 else "fixed"
    entries = [e for e in read_jsonl(p["entries"]) if e["status"] == want]
    results = [check_entry(e, p["documents"]) for e in entries]
    out = p["run"] / "evidence" / f"quote_checks_round{a.round}.jsonl"
    write_jsonl(out, results)
    summary: dict[str, int] = {}
    for r in results:
        summary[r["quote_check"]] = summary.get(r["quote_check"], 0) + 1
    print(json.dumps({"round": a.round, "checked": len(results), **summary, "file": str(out)}))


if __name__ == "__main__":
    main()
