"""Reading-mode rule (RD-2, threshold 35 pages) and page labels (EV-3)."""
import pdf_tools
from conftest import make_pdf


def test_reading_mode_threshold(tmp_path):
    short = tmp_path / "s.pdf"
    make_pdf(short, {i: f"page {i} text long enough to count as text content" for i in range(1, 35)})
    assert pdf_tools.info(str(short))["reading_mode_by_rule"] == "full"          # 34 pages: full
    long = tmp_path / "l.pdf"
    make_pdf(long, {i: f"page {i} text long enough to count as text content" for i in range(1, 36)},
             toc=[[1, "Introduction", 1], [1, "Results", 10]])
    assert pdf_tools.info(str(long))["reading_mode_by_rule"] == "sections"       # 35 pages: sections
    flat = tmp_path / "f.pdf"
    make_pdf(flat, {i: f"page {i} text long enough to count as text content" for i in range(1, 36)})
    assert pdf_tools.info(str(flat))["reading_mode_by_rule"] == "sections_check_structure"


def test_printed_page_label(tmp_path):
    f = tmp_path / "p.pdf"
    make_pdf(f, {1: "a" * 50, 2: "b" * 50}, labels=True)
    assert pdf_tools.printed_label(str(f), 2) == "246"
