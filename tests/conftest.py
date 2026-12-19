import json
import sys
from pathlib import Path

import pymupdf
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from common import CSV_COLUMNS, run_paths, write_csv  # noqa: E402
import state  # noqa: E402

SHORT_TEXT = {
    1: "Introduction. Circular supply chains reduce virgin material use.",
    2: "Results. The model reduced total cost by 12 per cent compared with the linear baseline.",
    3: "Conclusions. Predictive maintenance extends the useful life of remanufactured parts.",
}


def make_pdf(path: Path, pages: dict[int, str], toc=None, labels=False):
    doc = pymupdf.open()
    for i in range(1, max(pages) + 1):
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(72, 72, 520, 760), pages.get(i, f"Page {i} filler text " * 5),
                            fontsize=11)
    if toc:
        doc.set_toc(toc)
    if labels:
        doc.set_page_labels([{"startpage": 0, "prefix": "", "style": "D", "firstpagenum": 245}])
    doc.save(path)


@pytest.fixture
def run(tmp_path):
    cfg = {
        "topic": "test topic",
        "questions": [{"id": "Q1", "text": "What reduces cost?"}, {"id": "Q2", "text": "What extends life?"}],
        "scope": "a", "time_window": {"from_year": 2015, "to_year": 2025},
        "download_permission": True, "max_downloads": 100, "max_pages": 30,
    }
    cfg_path = tmp_path / "cfg.json"
    cfg_path.write_text(json.dumps(cfg))
    r = tmp_path / "run"
    state.init_run(r, cfg_path)
    p = run_paths(r)
    make_pdf(p["documents"] / "Smith_2021_short.pdf", SHORT_TEXT, labels=True)
    make_pdf(p["documents"] / "Lee_2020_other.pdf", {1: "Unrelated text about governance structures in municipal waste agencies."})
    write_csv(p["bibliography"], [
        {"doc_id": "Smith_2021_short", "file_name": "Smith_2021_short.pdf", "authors": "Smith, J.; Lee, K.",
         "title": "Circular supply", "year": "2021", "venue": "J. Clean. Prod.", "doi": "10.1/abc",
         "document_type": "journal_article", "quartile": "Q1"},
        {"doc_id": "Lee_2020_other", "file_name": "Lee_2020_other.pdf", "authors": "Lee, K.",
         "title": "Other", "year": "2020", "venue": "Policy", "document_type": "journal_article", "quartile": "Q3"},
    ], CSV_COLUMNS["bibliography"])
    return r


def entry(eid, q, f, pages, quote, **kw):
    return {"entry_id": eid, "question_id": q, "file_name": f, "file_pages": pages, "quote": quote,
            "evidence": "test", **kw}
