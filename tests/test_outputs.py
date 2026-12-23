"""Answers and paper checks (AC-10, AC-11), reference selection on a run, outputs and run validation."""
import json
import shutil

import pytest

import build_outputs
import check_citations
import select_references
import state
import validate_run
from common import run_paths, write_json
from conftest import entry

GOOD = "The model reduced total cost by 12 per cent compared with the linear baseline."
LIFE = "Predictive maintenance extends the useful life of remanufactured parts."


def accepted_run(run):
    state.add_entry(run, entry("Q1-001", "Q1", "Smith_2021_short.pdf", [2], GOOD, printed_pages=["246"]))
    state.add_entry(run, entry("Q2-001", "Q2", "Smith_2021_short.pdf", [3], LIFE))
    state.start_round(run, 1)
    state.set_status(run, "Q1-001", "accepted")
    state.set_status(run, "Q2-001", "rejected")
    state.set_status(run, "Q2-001", "deleted")
    p = run_paths(run)
    p["answers"].write_text(
        "## Q1. What reduces cost?\n\n### Descriptive\n\nCircular models cut cost [Q1-001, Q1-099].\n\n"
        "### Discussion\n\nInterpretation: results may not generalise.\n\n"
        "## Q2. What extends life?\n\n### Discussion\n\nNo accepted evidence; studies measuring part life are needed.\n",
        encoding="utf-8")
    return p


def test_answers_check_removes_invalid_ids(run):
    p = accepted_run(run)
    res = check_citations.check_answers(run, fix=False)
    assert not res["ok"] and res["invalid_ids"] == ["Q1-099"]
    res = check_citations.check_answers(run, fix=True)
    assert res["ok"] and res["removed"] == ["Q1-099"]
    assert "Q1-099" not in p["answers"].read_text()
    assert "Q2-001" not in p["answers"].read_text()  # deleted entry never cited


def write_paper(p, extra_ref=False, cite_missing=False):
    refs = [{"doc_id": "Smith_2021_short", "authors": "Smith, J.; Lee, K.", "title": "Circular supply",
             "year": "2021", "venue": "J. Clean. Prod.", "doi": "10.1/abc", "document_type": "journal_article"}]
    if extra_ref:
        refs.append({"doc_id": "Lee_2020_other", "authors": "Lee, K.", "title": "Other", "year": "2020"})
    write_json(p["references"], refs)
    cite = "[@Smith_2021_short]" + ("; [@Ghost_2000]" if cite_missing else "")
    p["paper"].write_text(
        "# A state-of-the-art review of test topics\n\n## Abstract\n\nAim and findings.\n\n"
        "## Keywords\n\ncircularity; cost; maintenance; review\n\n## 1. Introduction\n\nContext.\n\n"
        "## 2. Methodology\n\nScopus search.\n\n## 3. Results\n\n### 3.1 Cost\n\n"
        f"Circular models cut cost {cite}.\n\n## 4. Conclusions\n\nDone.\n\n## References\n", encoding="utf-8")


def test_paper_check(run):
    p = accepted_run(run)
    write_paper(p)
    assert check_citations.check_paper(run)["ok"]
    write_paper(p, extra_ref=True, cite_missing=True)
    res = check_citations.check_paper(run)
    assert res["references_not_cited"] == ["Lee_2020_other"]
    assert res["cited_not_in_references"] == ["Ghost_2000"]


def test_select_references_on_run(run):
    p = accepted_run(run)
    check_citations.check_answers(run, fix=True)
    with pytest.raises(SystemExit) as e:
        select_references.main([str(run), "--methodological", "1"])
    assert e.value.code == 0
    sel = json.loads(p["reference_selection"].read_text())
    assert sel["selected"] == ["Smith_2021_short"]          # only documents with used evidence (RS-1, RS-10)
    assert "Smith_2021_short.pdf" in sel["protected"]


def test_apa_rendering():
    assert build_outputs.apa_intext({"authors": "Smith, J.", "year": "2021"}) == "Smith, 2021"
    assert build_outputs.apa_intext({"authors": "Smith, J.; Lee, K.", "year": "2021"}) == "Smith & Lee, 2021"
    assert build_outputs.apa_intext({"authors": "Smith, J.; Lee, K.; Kim, H.", "year": "2021"}) == "Smith et al., 2021"


def test_build_outputs_and_validate(run):
    p = accepted_run(run)
    check_citations.check_answers(run, fix=True)
    write_paper(p)
    assert build_outputs.build_workbook(run).exists()
    assert build_outputs.build_answers(run).exists()
    assert build_outputs.build_paper(run).exists()
    body, refs = build_outputs.render_paper(run)
    assert "(Smith & Lee, 2021)" in body and "https://doi.org/10.1/abc" in refs
    if shutil.which("soffice") or shutil.which("libreoffice"):
        assert 1 <= build_outputs.page_count_without_references(run) <= 30
    # minimal remaining files, then validate
    for k in ["search_log", "screening"]:
        p[k].write_text("x\n")
    p["reference_selection"].write_text(json.dumps({"selected": ["Smith_2021_short"], "methodological": 0}))
    p["verdicts"].write_text("")
    p["report"].write_text("# Run report\n")
    res = validate_run.validate(run)
    assert any("reading log" in x for x in res)  # documents have no reading-log rows yet (AC-2)


def test_apa_reference_format():
    from build_outputs import apa_reference
    r = apa_reference({"authors": "Lövdahl, Josefin; Hallstedt, Sophie I.; Chandima Ratnayake, R.M.", "year": 2023,
                       "title": "IMPLICATIONS OF EU INSTRUMENTS: DIGITAL PRODUCT PASSPORT", "venue": "Journal X",
                       "volume": "12", "issue": "3", "pages": "45-67", "doi": "https://doi.org/10.1/abc"})
    assert r == ("Lövdahl, J., Hallstedt, S. I., & Chandima Ratnayake, R. M. (2023). Implications of EU instruments: "
                 "Digital product passport. *Journal X*, *12*(3), 45\u201367. https://doi.org/10.1/abc")
    org = apa_reference({"authors": "European Commission", "year": "", "title": "DPP FAQ", "url": "https://x.eu/a b.pdf"})
    assert org.startswith("European Commission. (n.d.).") and org.endswith("https://x.eu/a%20b.pdf")


def test_validate_accepts_institution_prefix(run):
    import validate_run
    from common import CSV_COLUMNS, read_csv, run_paths, write_csv
    p = run_paths(run)
    cfg = json.loads(p["config"].read_text()); cfg["scope"] = "b"; p["config"].write_text(json.dumps(cfg))
    write_csv(p["institutions"], [{"institution_id": f"i{k}", "confirmed": "yes"} for k in range(10)],
              CSV_COLUMNS["institutions"])
    bib = read_csv(p["bibliography"])
    bib.append({"doc_id": "G", "file_name": "G.pdf", "document_type": "technical_report", "origin": "institution:i3"})
    write_csv(p["bibliography"], bib, CSV_COLUMNS["bibliography"])
    probs = validate_run.validate(run) if hasattr(validate_run, "validate") else validate_run.check(run)
    assert not any("G.pdf" in x for x in probs)


def test_control_characters_do_not_stop_the_workbook():
    assert build_outputs._cells(["12\x13 scenarios", 3]) == ["12  scenarios", 3]


def test_deep_headings_and_tables_reach_the_document():
    from docx import Document
    d = build_outputs.md_to_docx("##### Search frameworks\n\n| A | A long column |\n|---|---|\n| 1 | " + "text " * 40 + "|", Document())
    assert d.paragraphs[0].text == "Search frameworks" and d.paragraphs[0].style.name.startswith("Heading")
    a, b = d.tables[0].rows[1].cells
    assert b.width > 3 * a.width and d.tables[0].rows[0].cells[0].paragraphs[0].runs[0].bold


def test_truncation_asterisks_of_a_search_string_survive():
    from docx import Document
    d = build_outputs.md_to_docx('*Aim.* We use automat* OR design* AND "heuristic*" (*italic*).', Document())
    runs = d.paragraphs[0].runs
    assert "automat* OR design* AND \"heuristic*\"" in d.paragraphs[0].text
    assert [r.text for r in runs if r.italic] == ["Aim.", "italic"]
