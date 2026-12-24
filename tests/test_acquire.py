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
    assert "ieeexplore.ieee.org" in res["items"][1]["udea_link"]
    assert acquire.links({"doi": "10.1145/1"})[0] == ""  # no library route known: DOI link only
    assert "UdeA:" in run_paths(run)["manual_list"].read_text()
    out = acquire.close(run)
    assert sorted(out["not_retrieved"]) == ["R1", "R3"]
    bib = read_csv(run_paths(run)["bibliography"])
    assert [b["doc_id"] for b in bib] == ["Muller_2024_blockchain-traceability-and-the-battery-passport"]
    assert out["by_status"] == {"downloaded": 1, "not_retrieved": 2}


def test_springer_links_and_names():
    assert acquire.links({"doi": "10.1109/TEVC.2025.3556186"})[0].startswith(acquire.PROXY_LOGIN + "https://ieeexplore.ieee.org/")
    assert acquire.mdpi_file("10.3390/a19010019") == (
        "https://mdpi-res.com/d_attachment/algorithms/algorithms-19-00019/article_deploy/algorithms-19-00019.pdf")
    assert acquire.mdpi_file("10.3390/drones10080571").endswith("/drones-10-00571.pdf") and not acquire.mdpi_file("10.3390/books978")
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


def pdf_bytes(first_page: str) -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_textbox(pymupdf.Rect(50, 50, 550, 800), first_page + "\n" + "Body text of the paper. " * 40)
    return doc.tobytes()


class _Resp:
    def __init__(self, content=b"", js=None, status=200):
        self.content, self._js, self.status_code = content, js, status

    def json(self):
        return self._js


def test_open_access_downloads_and_tries_a_block_twice(tmp_path, monkeypatch):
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
            return _Resp(content=pdf_bytes("Blockchain traceability and the battery passport"))
        if url == "https://blocked.example/x.pdf":
            return _Resp(content=b"<html>Just a moment</html>", status=403)
        return _Resp(js={})

    monkeypatch.setattr(acquire, "_get", fake_get)
    monkeypatch.setattr(acquire.time, "sleep", lambda s: None)
    out = acquire.open_access(run, "me@example.org", 0, 0)
    assert out["downloaded"] == ["Muller_2024_blockchain-traceability-and-the-battery-passport.pdf"]
    assert out["blocked"] == ["R1"] and out["not_found"] == ["R3"]
    assert calls.count("https://blocked.example/x.pdf") == 2  # a second attempt, never a third (AQ-20)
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
            r = R()
            r.json = lambda: {"oa_locations": [{"url_for_landing_page": "https://run.example/handle/10362/1"}]}
            return r
        if url == "https://run.example/handle/10362/1":
            html = '<html><meta name="citation_pdf_url" content="https://run.example/bitstream/10362/1/a.pdf"></html>'
            return R(content=html.encode(), ctype="text/html; charset=utf-8", text=html, url=url)
        if url == "https://run.example/bitstream/10362/1/a.pdf":
            return R(content=pdf_bytes("Governance models for product data spaces in Europe"))
        return R()

    monkeypatch.setattr(acquire, "_get", fake_get)
    monkeypatch.setattr(acquire.time, "sleep", lambda s: None)
    out = acquire.open_access(run, "me@example.org", 0, 0)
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


def oa_run(tmp_path, monkeypatch, rows, answers):
    """Run open_access on `rows`; `answers` maps part of an address to a response or a list of them."""
    run = tmp_path / "run"
    write_csv(run_paths(run)["screening"], rows, CSV_COLUMNS["screening"])
    clock, calls = [0.0], []

    def fake_get(url, email, **kw):
        calls.append((url, clock[0]))
        for part, a in answers.items():
            if part in url:
                return a.pop(0) if isinstance(a, list) else a
        return _Resp(js={})

    monkeypatch.setattr(acquire, "_get", fake_get)
    monkeypatch.setattr(acquire.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))
    monkeypatch.setattr(acquire.time, "monotonic", lambda: clock[0])
    out = acquire.open_access(run, "me@example.org", 1, 60)
    return out, {r["record_id"]: r for r in read_csv(run_paths(run)["screening"])}, calls, run


def test_second_attempt_waits_and_can_succeed(tmp_path, monkeypatch):
    out, rows, calls, run = oa_run(tmp_path, monkeypatch, [dict(ROWS[2], oa_links="https://repo.example/a.pdf", oa_checked="5;6")],
                                   {"repo.example": [_Resp(b"Just a moment...", status=403), _Resp(pdf_bytes(ROWS[2]["title"]))]})
    at = [t for u, t in calls if "repo.example" in u]
    assert len(out["downloaded"]) == 1 and len(at) == 2 and at[1] - at[0] >= 60
    log = [r["detail"] for r in read_csv(run_paths(run)["download_log"]) if r["action"] == "attempt"]
    assert any("attempt 1" in d and "block" in d for d in log) and any("attempt 2" in d for d in log)


def test_site_is_dropped_only_after_a_second_block(tmp_path, monkeypatch):
    rows = [dict(ROWS[2], record_id=f"R{i}", doi=f"10.1109/x.{i}", url=f"https://pub.example/{i}") for i in range(4)]
    out, got, calls, _ = oa_run(tmp_path, monkeypatch, rows, {"pub.example": _Resp(b"no", status=403)})
    hits = [u for u, _ in calls if "pub.example" in u]
    assert len(hits) == 5  # each record once, then one second attempt; the rest are not requested again
    assert sorted(out["not_found"]) == ["R0", "R1", "R2", "R3"]
    assert all(r["oa_listed"] == "no" for r in got.values())  # a blocked publisher page is not a free copy: group A
    assert "site stopped" in got["R3"]["download_note"]


def test_routes_tried_and_not_tried_are_named(tmp_path, monkeypatch):
    out, rows, _, _ = oa_run(tmp_path, monkeypatch, [dict(ROWS[2], oa_checked="5")],
                             {"zenodo": _Resp(status=500)})
    note = rows["R3"]["download_note"]
    assert note.startswith("no open-access copy found") and "4 title search" in note
    assert "NOT tried: 6" in note and "zenodo.org: HTTP 500" in note


def test_title_search_copy_is_checked_against_the_record(tmp_path, monkeypatch):
    t = ROWS[2]["title"]
    hit = _Resp(js={"hits": {"hits": [{"metadata": {"title": t}, "files": [
        {"key": "a.pdf", "links": {"self": "https://files.example/a.pdf"}}]}]}})
    out, rows, _, _ = oa_run(tmp_path / "a", monkeypatch, [dict(ROWS[2])],
                             {"zenodo": hit, "files.example": _Resp(pdf_bytes(t))})
    assert len(out["downloaded"]) == 1
    out, rows, _, run = oa_run(tmp_path / "b", monkeypatch, [dict(ROWS[2])],
                               {"zenodo": hit, "files.example": _Resp(pdf_bytes("Soil erosion in the Andes"))})
    assert out["downloaded"] == [] and out["blocked"] == ["R3"]
    assert "does not show this record" in rows["R3"]["download_note"] and not list((run / "documents").iterdir())


def test_publisher_pdf_is_followed_only_when_the_page_declares_open_access(tmp_path, monkeypatch):
    def page(extra):
        r = _Resp(('<meta name="citation_pdf_url" content="https://pdf.example/a.pdf">' + extra).encode())
        r.text, r.headers = r.content.decode(), {"content-type": "text/html"}
        return r
    row = dict(ROWS[2], url="https://pub.example/3")
    for name, extra, n in (("closed", "", 0), ("open", '<a href="https://creativecommons.org/licenses/by/4.0/">', 1)):
        out, _, _, _ = oa_run(tmp_path / name, monkeypatch, [row],
                              {"pub.example": page(extra), "pdf.example": _Resp(pdf_bytes(row["title"]))})
        assert len(out["downloaded"]) == n
