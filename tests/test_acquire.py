"""Acquisition: intake of hand-downloaded files, manual list, closing (AQ-18 to AQ-22)."""
from pathlib import Path

import pymupdf

import acquire
from common import CSV_COLUMNS, read_csv, run_paths, write_csv

ROWS = [
    {"record_id": "R1", "source": "scopus", "title": "Digital product passports for circular textiles",
     "authors": "García, Ana; Smith, John", "year": "2025", "venue": "J. Cleaner Production",
     "doi": "10.1016/j.jclepro.2025.140001",
     "url": "https://www.sciencedirect.com/science/article/pii/S0959652625000012",
     "document_type": "journal_article", "decision": "included", "rank": "2", "download_status": "to_download"},
    {"record_id": "R2", "source": "springer", "title": "Blockchain traceability and the battery passport",
     "authors": "Müller, Klaus", "year": "2024", "venue": "Circular Economy and Sustainability",
     "doi": "10.1007/s43615-025-00690-5", "document_type": "journal_article",
     "decision": "included", "rank": "1", "download_status": "to_download"},
    {"record_id": "R3", "source": "scopus", "title": "Governance models for product data spaces in Europe",
     "authors": "Rossi, Luca", "year": "2023", "venue": "Information Systems", "doi": "10.1109/is.2023.55",
     "document_type": "journal_article", "decision": "included", "rank": "3", "download_status": "to_download"},
    {"record_id": "R4", "source": "scopus", "title": "Excluded paper", "decision": "excluded",
     "download_status": ""},
]


def pdf(path: Path, first_page: str, metadata: dict | None = None, pages: int = 3):
    doc = pymupdf.open()
    for i in range(pages):
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), first_page if i == 0 else "Body text " * 40,
                            fontsize=10)
    if metadata:
        doc.set_metadata(metadata)
    doc.save(path)
    return path


def setup_run(tmp_path):
    run = tmp_path / "run"
    write_csv(run_paths(run)["screening"], [dict(r) for r in ROWS], CSV_COLUMNS["screening"])
    inbox = tmp_path / "_inbox"
    inbox.mkdir()
    return run, inbox


def test_intake_recognises_by_file_name_metadata_and_title(tmp_path):
    run, inbox = setup_run(tmp_path)
    # ScienceDirect name with the PII; the text says nothing useful
    pdf(inbox / "1-s2.0-S0959652625000012-main.pdf", "Some unrelated words on the cover page.")
    # Springer name made of the DOI suffix
    pdf(inbox / "s43615-025-00690-5.pdf", "Cover")
    # renamed by the browser: recognised by title (with a line break and hyphenation) and DOI
    pdf(inbox / "download (3).pdf", "Information Systems 2023\nGovernance models for product data spa-\n"
        "ces in Europe\nLuca Rossi\nhttps://doi.org/10.1109/is.2023.55\nCited: 10.1016/j.jclepro.2025.140001")
    # a file from another study
    pdf(inbox / "other.pdf", "An unrelated study about soil erosion in the Andes.")
    res = acquire.intake(run, inbox)
    moved = {m["record_id"]: m for m in res["moved"]}
    assert set(moved) == {"R1", "R2", "R3"}
    assert moved["R1"]["renamed_to"] == "Garcia_2025_digital-product-passports-for-circular-textiles.pdf"
    assert moved["R2"]["renamed_to"] == "Muller_2024_blockchain-traceability-and-the-battery-passport.pdf"
    assert moved["R3"]["how"] == "DOI on first page"
    assert [x["file"] for x in res["left_in_inbox"]] == ["other.pdf"]
    assert (inbox / "other.pdf").exists()
    rows = {r["record_id"]: r for r in read_csv(run_paths(run)["screening"])}
    assert rows["R1"]["download_status"] == "downloaded"
    assert rows["R1"]["download_route"] == "researcher_manual"
    assert (run / "documents" / rows["R3"]["file_name"]).exists()
    assert len(read_csv(run_paths(run)["download_log"])) == 3


def test_metadata_doi_and_second_copy(tmp_path):
    run, inbox = setup_run(tmp_path)
    pdf(inbox / "a.pdf", "Cover", metadata={"subject": "doi:10.1109/IS.2023.55"})
    assert acquire.intake(run, inbox)["moved"][0]["how"] == "DOI in PDF metadata"
    pdf(inbox / "b.pdf", "Cover", metadata={"subject": "doi:10.1109/is.2023.55"})
    res = acquire.intake(run, inbox)
    assert res["moved"] == [] and res["already_in_study"][0]["record_id"] == "R3"
    assert (inbox / "already_in_study" / "b.pdf").exists()


def test_manual_list_close_and_bibliography(tmp_path):
    run, inbox = setup_run(tmp_path)
    pdf(inbox / "s43615-025-00690-5.pdf", "Cover")
    acquire.intake(run, inbox)
    res = acquire.manual_list(run)
    assert [i["record_id"] for i in res["items"]] == ["R1", "R3"]  # by rank, downloaded one left out
    assert res["items"][0]["udea_link"] == (
        "https://login.udea.lookproxy.com/login?url=https://www.sciencedirect.com/science/article/pii/S0959652625000012")
    assert res["items"][1]["udea_link"] == ""  # unknown publisher: DOI link only
    assert "UdeA:" in run_paths(run)["manual_list"].read_text()
    out = acquire.close(run)
    assert sorted(out["not_retrieved"]) == ["R1", "R3"]
    bib = read_csv(run_paths(run)["bibliography"])
    assert [b["doc_id"] for b in bib] == ["Muller_2024_blockchain-traceability-and-the-battery-passport"]
    assert out["by_status"] == {"downloaded": 1, "not_retrieved": 2}


def test_springer_links_and_names():
    assert acquire.links({"doi": "10.1007/978-3-031-1_5", "document_type": "book_chapter"})[0].endswith(
        "https://link.springer.com/chapter/10.1007/978-3-031-1_5")
    assert acquire.first_surname("van der Berg, Jan; Li, Wei") == "VanDerBerg"
    assert acquire.first_surname("Jan Smith and Wei Li") == "Smith"
    assert acquire.target_name({"authors": "", "title": "", "year": ""}, {"Anon_nd_untitled.pdf"}) == \
        "Anon_nd_untitled-2.pdf"


def test_record_known_only_by_link_gets_name_from_pdf_metadata(tmp_path):
    run = tmp_path / "run"
    write_csv(run_paths(run)["screening"], [{"record_id": "P1", "decision": "included", "rank": "1",
              "download_status": "to_download",
              "url": "https://www.sciencedirect.com/science/article/pii/S0923474826000834"}],
              CSV_COLUMNS["screening"])
    inbox = tmp_path / "in"
    inbox.mkdir()
    pdf(inbox / "1-s2.0-S0923474826000834-main.pdf", "Cover",
        metadata={"title": "Adoption of digital product passports", "author": "Ana García, John Smith",
                  "subject": "J. Eng. Tech. Mgmt, doi:10.1016/j.jengtecman.2026.101900",
                  "creationDate": "D:20260301120000"})
    res = acquire.intake(run, inbox)  # no email: no Crossref call
    assert res["moved"][0]["renamed_to"] == "Garcia_2026_adoption-of-digital-product-passports.pdf"
    row = read_csv(run_paths(run)["screening"])[0]
    assert row["doi"] == "10.1016/j.jengtecman.2026.101900"


class _Resp:
    def __init__(self, content=b"", js=None, status=200):
        self.content, self._js, self.status_code = content, js, status

    def json(self):
        return self._js


def test_open_access_downloads_and_never_retries_blocks(tmp_path, monkeypatch):
    run, _ = setup_run(tmp_path)
    calls = []

    def fake_get(url, email, **kw):
        calls.append(url)
        if "unpaywall" in url and "s43615" in url:
            return _Resp(js={"best_oa_location": {"url_for_pdf": "https://oa.example/p.pdf"}, "oa_locations": []})
        if "unpaywall" in url and "jclepro" in url:
            return _Resp(js={"best_oa_location": {"url_for_pdf": "https://blocked.example/x.pdf"}})
        if "unpaywall" in url or "openalex" in url:
            return _Resp(js={})
        if url == "https://oa.example/p.pdf":
            return _Resp(content=b"%PDF-1.7 fake")
        if url == "https://blocked.example/x.pdf":
            return _Resp(content=b"<html>Just a moment</html>", status=403)
        return _Resp(js={})

    monkeypatch.setattr(acquire, "_get", fake_get)
    monkeypatch.setattr(acquire.time, "sleep", lambda s: None)
    out = acquire.open_access(run, "me@example.org", 0)
    assert out["downloaded"] == ["Muller_2024_blockchain-traceability-and-the-battery-passport.pdf"]
    assert out["blocked"] == ["R1"] and out["not_found"] == ["R3"]
    assert calls.count("https://blocked.example/x.pdf") == 1  # logged, not retried
    rows = {r["record_id"]: r for r in read_csv(run_paths(run)["screening"])}
    assert rows["R2"]["download_route"] == "open_access"
    assert "HTTP 403" in rows["R1"]["download_note"] and rows["R1"]["download_status"] == "to_download"


def test_short_title_does_not_capture_longer_titles(tmp_path):
    """Pilot case: a record titled just "Digital product passport" must not swallow other papers."""
    run = tmp_path / "run"
    rows = [
        {"record_id": "C1", "title": "Digital product passport", "authors": "Anon, A", "year": "2024",
         "decision": "included", "download_status": "to_download", "doi": "10.1000/short"},
        {"record_id": "C2", "title": "Digital product passports in construction: barriers and opportunities",
         "authors": "Meda, Pedro", "year": "2024", "decision": "included", "download_status": "to_download",
         "doi": "10.35490/ec3.2024.233"},
        {"record_id": "C3", "title": "Ontology requirements for digital product passports in textiles",
         "authors": "Robal, T", "year": "2026", "decision": "included", "download_status": "to_download"},
    ]
    write_csv(run_paths(run)["screening"], rows, CSV_COLUMNS["screening"])
    inbox = tmp_path / "_inbox"
    inbox.mkdir()
    pdf(inbox / "a.pdf", "Digital product passports in construction: barriers and opportunities\n"
                         "Pedro Meda\nDigital product passport (DPP) is introduced by the ESPR.")
    pdf(inbox / "b.pdf", "Ontology requirements for digital product passports in textiles\nT. Robal\n"
                         "The digital product passport aims to share data.")
    res = acquire.intake(run, inbox)
    got = {m["file"]: m["record_id"] for m in res["moved"]}
    assert got == {"a.pdf": "C2", "b.pdf": "C3"}
    assert res["left_in_inbox"] == []


def test_landing_page_pdf_link_is_followed(tmp_path, monkeypatch):
    """Pilot case #39: the repository answered with an HTML page; its citation_pdf_url gives the PDF."""
    run, _ = setup_run(tmp_path)

    class R:
        def __init__(self, content=b"", status=200, ctype="application/pdf", text="", url=""):
            self.content, self.status_code, self.text, self.url = content, status, text, url
            self.headers = {"content-type": ctype}

        def json(self):
            return {}

    def fake_get(url, email, **kw):
        if "unpaywall" in url and "is.2023.55" in url:
            return type("J", (), {"json": lambda self: {"oa_locations": [
                {"url_for_landing_page": "https://run.example/handle/10362/1"}]}})()
        if url == "https://run.example/handle/10362/1":
            html = '<html><meta name="citation_pdf_url" content="https://run.example/bitstream/10362/1/a.pdf"></html>'
            return R(content=html.encode(), ctype="text/html; charset=utf-8", text=html, url=url)
        if url == "https://run.example/bitstream/10362/1/a.pdf":
            return R(content=b"%PDF-1.5 repo copy")
        return type("J", (), {"json": lambda self: {}})()

    monkeypatch.setattr(acquire, "_get", fake_get)
    monkeypatch.setattr(acquire.time, "sleep", lambda s: None)
    out = acquire.open_access(run, "me@example.org", 0)
    assert "Rossi_2023_governance-models-for-product-data-spaces.pdf" in out["downloaded"]


def test_manual_list_has_two_groups(tmp_path):
    run, _ = setup_run(tmp_path)
    p = run_paths(run)
    rows = read_csv(p["screening"])
    for r in rows:
        if r["record_id"] == "R3":
            r["oa_listed"] = "yes"
            r["download_note"] = "open-access copy listed but not obtained: run.example: HTTP 200, not a PDF"
    write_csv(p["screening"], rows, CSV_COLUMNS["screening"])
    ml = acquire.manual_list(run)
    assert ml["group_A_subscription"] == 2 and ml["group_B_free_not_obtained"] == 1
    text = p["manual_list"].read_text()
    assert text.index("## A.") < text.index("## B.")
    assert "UdeA:" not in text.split("## B.")[1]


def test_large_file_split_and_rejoined_with_same_pages(tmp_path, monkeypatch):
    run = tmp_path / "run"
    docs = run_paths(run)["documents"]
    docs.mkdir(parents=True)
    pdf(docs / "Big_2025_x.pdf", "Digital product passports are piloted in many sectors. " * 20, pages=12)
    monkeypatch.setattr(acquire, "TRANSFER_LIMIT_MB", 0.002)  # make the small test file "too large"
    out = acquire.prepare_file(run, "Big_2025_x.pdf")
    assert out["ocr"] == "not needed" and len(out["parts"]) > 1
    (docs / "Big_2025_x.pdf").unlink()                       # what the workspace lacks after transfer
    rebuilt = acquire.join_parts(run)["rebuilt"]
    assert rebuilt[0]["pages"] == 12
    assert pymupdf.open(docs / "Big_2025_x.pdf")[11].get_text().startswith("Body text")
