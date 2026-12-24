"""Clean body text (RD-9), cross-page quotes, garbled text layers (RD-7), reader and review batches (OP-14)."""
import json

import pymupdf
import pytest

import quote_match
import reader
import review
import state
from common import normalise, read_jsonl, run_paths
from conftest import make_pdf
from pdf_tools import clean_document, text_layer_ok

HEADER = "Journal of Circular Studies 12 (2024)"


def paged_pdf(path, bodies, refs_at=None, appendix_at=None):
    """Pages with a running header, a page-number footer, an optional reference list and appendix."""
    doc = pymupdf.open()
    for i, body in enumerate(bodies, 1):
        text = f"{HEADER}\n{body}\n{i}"
        if refs_at and i == refs_at:
            text = f"{HEADER}\nEnd of discussion.\nReferences\nSmith, J. (2020). A title. Journal.\n{i}"
        elif refs_at and i > refs_at and not (appendix_at and i >= appendix_at):
            text = f"{HEADER}\nLee, K. (2019). Another title. Journal.\n{i}"
        elif appendix_at and i >= appendix_at:
            text = f"{HEADER}\nAppendix A\nSurvey items on passport adoption.\n{i}"
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(72, 72, 520, 760), text, fontsize=11)
    doc.save(path)


def test_clean_document_drops_headers_footers_and_references(tmp_path):
    f = tmp_path / "a.pdf"
    paged_pdf(f, [f"Body text of page {i} about passports." for i in range(1, 9)], refs_at=6, appendix_at=8)
    c = clean_document(pymupdf.open(f))
    assert all(HEADER not in t for t in c["pages"])
    assert c["references_from_page"] == 6
    assert c["status"][6] == "references" and c["pages"][6] == ""
    assert c["status"][7] == "appendix" and "Survey items" in c["pages"][7]
    assert "End of discussion." in c["pages"][5] and "Smith" not in c["pages"][5]
    assert "Body text of page 2" in c["pages"][1]


def test_quote_across_page_break_matches(run):
    p = run_paths(run)
    bodies = ["Intro text about circularity and materials."] * 3 + \
             ["Firms report that the passport will be mandatory for batteries and", "textiles within a few years."] + \
             ["Closing text about policy."] * 2
    paged_pdf(p["documents"] / "Cross_2024_break.pdf", bodies)
    e = {"entry_id": "Q2-001", "question_id": "Q2", "file_name": "Cross_2024_break.pdf", "file_pages": [4, 5],
         "quote": "Firms report that the passport will be mandatory for batteries and textiles within a few years.",
         "evidence": "x"}
    assert quote_match.check_entry(e, p["documents"])["quote_check"] == "pass"
    one = quote_match.check_entry({**e, "quote": "textiles within a few years."}, p["documents"])
    assert one["quote_check"] == "fail" and "file page 5" in one["reason"]  # page 4 holds none of it


def test_soft_hyphen_line_break_joins_word():
    assert normalise("inte\u00ad\ngration") == "integration"
    assert normalise("lim\u00ad\n its") == "limits"


def test_garbled_text_layer_detected(tmp_path):
    good, bad = tmp_path / "g.pdf", tmp_path / "b.pdf"
    make_pdf(good, {1: "Digital product passports are being piloted in several sectors of the economy. " * 3})
    make_pdf(bad, {1: "\u0007\u0010\u0003\u0012\u0008\u0011\u0004 \u0013\u0005\u0002\u0007 " * 20})
    assert text_layer_ok(pymupdf.open(good))
    assert not text_layer_ok(pymupdf.open(bad))


def test_ocr_quote_absent_from_text_layer_goes_to_visual(run):
    e = {"entry_id": "Q1-001", "question_id": "Q1", "file_name": "Smith_2021_short.pdf", "file_pages": [2],
         "quote": "A sentence that only OCR could read.", "evidence": "x", "ocr": True}
    assert quote_match.check_entry(e, run_paths(run)["documents"])["quote_check"] == "needs_visual"


def test_reader_add_quote_checks_and_resumes(run):
    out = reader.make_batches(run, 2)
    assert sum(b["documents"] for b in out) == 2
    nn = next(b["batch"] for b in out
              if "Smith_2021_short.pdf" in json.loads(reader.batch_files(run, b["batch"])["docs"].read_text()))
    good = {"question_id": "Q1", "file_name": "Smith_2021_short.pdf", "file_pages": [2], "evidence": "cost",
            "quote": "The model reduced total cost by 12 per cent compared with the linear baseline."}
    assert reader.add_quote(run, nn, dict(good))["saved"]
    assert reader.add_quote(run, nn, dict(good))["saved"] is False            # duplicate
    wrong = {**good, "question_id": "Q2", "file_pages": [3]}
    r = reader.add_quote(run, nn, wrong)
    assert r["saved"] is False and "[2]" in r["reason"]                       # says where it is
    st = reader.status(run, nn)
    assert st["next"] == "Smith_2021_short.pdf" and st["entries_of_unfinished_docs"] == 1
    reader.doc_done(run, nn, {"file_name": "Smith_2021_short.pdf", "total_pages": 3, "reading_mode": "full",
                              "pages_read": "1-3"})
    assert reader.status(run, nn)["next"] is None
    with pytest.raises(SystemExit):
        reader.add_quote(run, nn, {**good, "file_name": "Lee_2020_other.pdf"})  # not this batch's document


def test_merge_and_review_apply(run):
    reader.make_batches(run, 1)
    reader.add_quote(run, "01", {"question_id": "Q1", "file_name": "Smith_2021_short.pdf", "file_pages": [2],
                                 "evidence": "cost",
                                 "quote": "The model reduced total cost by 12 per cent compared with the linear baseline."})
    with pytest.raises(SystemExit):
        reader.merge(run)                                                   # RD-1: unread documents
    for f in ("Smith_2021_short.pdf", "Lee_2020_other.pdf"):
        reader.doc_done(run, "01", {"file_name": f, "total_pages": 3, "reading_mode": "full", "pages_read": "1-3"})
    m = reader.merge(run)
    assert m["by_question"] == {"Q1": 1} and m["documents_without_entries"] == ["Lee_2020_other.pdf"]
    e = read_jsonl(run_paths(run)["entries"])[0]
    assert e["entry_id"] == "Q1-001" and e["quartile"] == "Q1"
    state.start_round(run, 1)
    quote_match.main([str(run), "--round", "1"])
    review.make_batches(run, 1, 4)
    with pytest.raises(SystemExit):
        review.apply(run, 1)                                                # no verdicts yet
    vdir = review.review_dir(run)
    (vdir / "verdicts_r1_01.jsonl").write_text(json.dumps(
        {"entry_id": "Q1-001", "quote_check": "pass", "quote_method": "script",
         "relevance_check": "pass", "reason": ""}) + "\n")
    assert review.apply(run, 1)["accepted"] == 1
    assert read_jsonl(run_paths(run)["entries"])[0]["status"] == "accepted"


def test_appendix_without_heading_is_kept_and_references_are_not(tmp_path):
    refs = "\n".join(f"Smith, J. ({2000 + i}). A title about passports and materials. Journal of Things, {i}." for i in range(20))
    prompt = "Prompt used to ask the model for a new operator and its description. " * 12
    doc = pymupdf.open()
    for text in ["Body text."] * 4 + ["End.\nReferences\n" + refs, refs, prompt, prompt + "Later page."]:
        doc.new_page().insert_textbox(pymupdf.Rect(50, 50, 560, 800), text, fontsize=9)
    f = tmp_path / "a.pdf"
    doc.save(f)
    c = clean_document(pymupdf.open(f))
    assert c["status"][5:] == ["references", "appendix", "appendix"] and "Prompt used" in c["pages"][6]


def test_appendix_heading_after_the_last_references(tmp_path):
    ref = "Smith, J. (2019). A title. Journal."
    doc = pymupdf.open()
    for text in ["Body."] * 3 + ["References\n" + ref, "\n".join([ref] * 9 + ["Appendix A", "Survey items."])]:
        doc.new_page().insert_textbox(pymupdf.Rect(50, 50, 560, 800), text, fontsize=9)
    f = tmp_path / "a.pdf"
    doc.save(f)
    c = clean_document(pymupdf.open(f))
    assert c["status"][4] == "appendix" and "Survey items" in c["pages"][4] and "Smith" not in c["pages"][4]
