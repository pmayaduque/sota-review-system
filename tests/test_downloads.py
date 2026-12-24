"""The SOTA downloader (downloader/Code.gs, run in Node with stand-ins) and scripts/downloads.py."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

import downloads
from common import CSV_COLUMNS, read_csv, run_paths, write_csv
from test_acquire import ROWS, pdf_bytes

HERE = Path(__file__).resolve().parent
CODE = HERE.parent / "downloader" / "Code.gs"
node = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")


def play(tmp_path, items, web, **more):
    sc = {"request": {"run_id": "study", "email": "me@example.org", "moves": more.pop("moves", []), "searches": more.pop("searches", []),
                      "items": [{"title": "", "doi": "", "url": "", "oa_links": [], "skip_urls": [], **i} for i in items]},
          "web": web, **more}
    f = tmp_path / "scenario.json"
    f.write_text(json.dumps(sc))
    r = subprocess.run(["node", str(HERE / "downloader_mock.js"), str(CODE), str(f)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def paths(out):
    return {f["path"].removeprefix("SOTA reviews/") for f in out["files"]}


@node
def test_downloads_the_agents_link_first_and_finishes(tmp_path):
    out = play(tmp_path, [{"record_id": "R1", "doi": "10.1/a", "oa_links": ["https://arxiv.org/pdf/1"]}], {"arxiv.org/pdf/1": {"pdf": 100}})
    assert out["result"]["state"] == "done" and out["result"]["items"][0]["status"] == "downloaded"
    assert "study/documents/_incoming/R1.pdf" in paths(out) and "_downloader/done/r01.json" in paths(out)
    assert len(out["calls"]) == 1 and "mailto:me@example.org" in out["calls"][0]["agent"]
    assert out["timers"] == ["tick"]  # the extra timer is gone when there is no work left


@node
def test_a_block_is_tried_once_more_after_a_minute(tmp_path):
    out = play(tmp_path, [{"record_id": "R1", "oa_links": ["https://x.org/a.pdf"]}],
               {"x.org": [{"code": 403}, {"pdf": 10}]})
    at = [c["at"] for c in out["calls"] if "x.org" in c["url"]]
    assert out["result"]["items"][0]["status"] == "downloaded" and len(at) == 2 and at[1] - at[0] >= 60000


@node
def test_a_site_stops_after_its_second_block(tmp_path):
    items = [{"record_id": f"R{i}", "oa_links": [f"https://x.org/{i}.pdf"]} for i in range(5)]
    out = play(tmp_path, items, {"x.org": {"code": 403}})
    assert len([c for c in out["calls"] if "x.org" in c["url"]]) == 6
    assert {i["status"] for i in out["result"]["items"]} == {"not_obtained"} and out["result"]["state"] == "done"


@node
def test_publisher_page_needs_a_declared_licence_and_redirects_resolve(tmp_path):
    page = '<meta name="citation_pdf_url" content="/files/a.pdf">'
    web = {"doi.org/10.1/a": {"code": 302, "headers": {"Location": "https://pub.org/art/1"}},
           "pub.org/art/1": {"text": page}, "pub.org/files/a.pdf": {"pdf": 10}}
    closed = play(tmp_path, [{"record_id": "R1", "doi": "10.1/a"}], json.loads(json.dumps(web)))
    assert closed["result"]["items"][0]["status"] == "not_obtained" and closed["result"]["items"][0]["listed"] is False
    web["pub.org/art/1"]["text"] += '<a href="https://creativecommons.org/licenses/by/4.0/">'
    free = play(tmp_path, [{"record_id": "R1", "doi": "10.1/a"}], web)
    assert free["result"]["items"][0]["url"] == "https://pub.org/files/a.pdf"


@node
def test_title_search_wants_the_same_title(tmp_path):
    feed = "<entry><id>http://arxiv.org/abs/{}</id><title>{}</title></entry>"
    title = "Evolving search heuristics with language models"
    web = {"export.arxiv.org": {"text": feed.format("1", "Evolving search heuristics with\n language models") + feed.format("2", "Another paper altogether")},
           "arxiv.org/pdf/1": {"pdf": 10}, "zenodo.org": {"code": 500}}
    it = play(tmp_path, [{"record_id": "R1", "title": title}], web)["result"]["items"][0]
    assert it["url"] == "https://arxiv.org/pdf/1" and any("zenodo.org: HTTP 500" in e for e in it["errors"])


@node
def test_finds_a_retitled_preprint_by_authors(tmp_path):
    entry = "<entry><id>http://arxiv.org/abs/{}</id><title>{}</title><author><name>{}</name></author><author><name>{}</name></author></entry>"
    q = {"record_id": "R1", "title": "Evolving search heuristics for vehicle routing with language models", "authors": [["chen"], ["rossi"]]}
    web = {"export.arxiv.org/api": {"text": entry.format("7", "Vehicle routing heuristics evolved by language models", "Jun Chen", "Luca Rossi")
                                    + entry.format("8", "Vehicle routing heuristics evolved by language models", "Ana Paz", "Luca Rossi")},
           "export.arxiv.org/pdf/7": {"code": 500}, "arxiv.org/pdf/7": {"pdf": 10}}
    out = play(tmp_path, [q], web)
    it = out["result"]["items"][0]
    assert it["status"] == "downloaded" and it["url"] == "https://arxiv.org/pdf/7"
    assert not any("/8" in c["url"] for c in out["calls"])


@node
def test_doi_lookup_uses_every_index_and_skips_refused_copies(tmp_path):
    web = {"semanticscholar.org": {"json": {"externalIds": {"ArXiv": "2401.1"}}}, "arxiv.org/pdf/2401.1": {"pdf": 5},
           "europepmc/webservices": {"json": {"resultList": {"result": [{"title": "x", "pmcid": "PMC9", "isOpenAccess": "Y"}]}}},
           "europepmc.org/articles/PMC9?pdf=render": {"pdf": 5}}
    first = play(tmp_path, [{"record_id": "R1", "doi": "10.1/a"}], web)["result"]["items"][0]
    assert first["url"] == "https://export.arxiv.org/pdf/2401.1"
    again = play(tmp_path, [{"record_id": "R1", "doi": "10.1/a", "skip_urls": [first["url"]]}], web)
    assert again["result"]["items"][0]["url"] == "https://europepmc.org/articles/PMC9?pdf=render"
    assert not any("arxiv.org/pdf" in c["url"] for c in again["calls"])


@node
def test_connection_errors_get_a_second_attempt(tmp_path):
    out = play(tmp_path, [{"record_id": "R1", "oa_links": ["https://x.org/a.pdf"]}], {"x.org": [{"error": "Timeout"}, {"pdf": 5}]})
    assert out["result"]["items"][0]["status"] == "downloaded"


@node
def test_public_web_page_is_kept_when_there_is_no_pdf(tmp_path):
    item = {"record_id": "R1", "public_file": True, "url": "https://lab.org/post"}
    out = play(tmp_path, [item], {"lab.org/post": {"text": "<p>Report</p>"}})
    assert out["result"]["items"][0]["file"]["name"] == "R1.html" and "study/documents/_incoming/R1.html" in paths(out)
    known = play(tmp_path, [{**item, "oa_links": ["https://arxiv.org/pdf/5"]}], {"lab.org/post": {"text": "x"}, "arxiv.org/pdf/5": {"pdf": 5}})
    assert known["result"]["items"][0]["file"]["name"] == "R1.pdf"


@node
def test_searches_page_through_and_survive_the_time_limit(tmp_path):
    def feed(a, b):
        return {"text": "<opensearch:totalResults>250</opensearch:totalResults>" + "".join(
            f"<entry><id>http://arxiv.org/abs/{i}</id><title>T {i}</title><summary>A &amp; B</summary><published>2025-01-01</published></entry>" for i in range(a, b))}
    web = {"start=0&": feed(0, 100), "start=100&": feed(100, 199), "start=200&": feed(200, 250),
           "api.openalex.org": {"json": {"meta": {"count": 1}, "results": [{"id": "W1", "title": "O", "abstract_inverted_index": {"world": [1], "hello": [0]}, "publication_year": 2025,
                                "locations": [{"is_oa": True, "pdf_url": "https://x.org/o.pdf"}]}]}},
           "api.crossref.org": {"code": 500}}
    s = [{"id": n, "source": n, "query": "abs:x", "from_year": 2024, "to_year": 2027, "max": 1000} for n in ("arxiv", "openalex", "crossref")]
    out = play(tmp_path, [], web, searches=s, fetch_ms=100000)
    r = {x["id"]: x for x in out["result"]["searches"]}
    assert r["arxiv"]["count"] == 249 and r["arxiv"]["complete"] and out["ticks"] > 1
    assert r["openalex"]["count"] == 1 and r["crossref"]["done"] and not r["crossref"]["complete"] and r["crossref"]["errors"]
    recs = json.loads(out["texts"]["SOTA reviews/study/logs/downloader/openalex.json"])
    assert recs[0]["abstract"] == "hello world" and recs[0]["oa_links"] == "https://x.org/o.pdf"


@node
def test_time_limit_continues_without_repeating_requests(tmp_path):
    items = [{"record_id": f"R{i}", "oa_links": [f"https://x{i}.org/a.pdf"]} for i in range(20)]
    out = play(tmp_path, items, {".org/a.pdf": {"pdf": 10}}, fetch_ms=40000)
    assert out["ticks"] > 1 and out["result"]["state"] == "done"
    assert len(out["calls"]) == 20 and all(i["status"] == "downloaded" for i in out["result"]["items"])


@node
def test_large_files_get_parts_and_the_inbox_is_split_once(tmp_path):
    mb = 1024 * 1024
    out = play(tmp_path, [{"record_id": "R1", "oa_links": ["https://x.org/a.pdf"]}], {"x.org": {"pdf": 12 * mb}},
               inbox=[{"name": "big.pdf", "size": 17 * mb}, {"name": "small.pdf", "size": mb}], extra_ticks=2)
    got = paths(out)
    assert {"study/documents/_incoming/R1.pdf", "study/documents/_incoming/R1.pdf.part02of02",
            "_inbox/big.pdf", "_inbox/_parts/big.pdf.part03of03"} <= got
    assert len([x for x in got if "_parts/" in x]) == 3


@node
def test_moves_only_inbox_files_and_only_studies_inside_the_root(tmp_path):
    out = play(tmp_path, [], {}, inbox=[{"name": "a.pdf", "size": 5}],
               moves=[{"file_id": "a.pdf", "to": "documents", "name": "Rossi_2023_x.pdf"}, {"file_id": "status.json", "to": "documents", "name": "x"}])
    assert "study/documents/Rossi_2023_x.pdf" in paths(out) and "_downloader/status.json" in paths(out)
    assert [m["ok"] for m in out["result"]["moves"]] == [True, False]
    refused = play(tmp_path, [{"record_id": "R1", "oa_links": ["https://x.org/a.pdf"]}], {"x.org": {"pdf": 5}}, outside=True, extra_ticks=3)
    assert refused["result"] is None and refused["calls"] == [] and "_downloader/done/r01.json.error.txt" in paths(refused)


# ---------------------------------------------------------------- scripts/downloads.py


def new_run(tmp_path):
    run = tmp_path / "run"
    write_csv(run_paths(run)["screening"], ROWS, CSV_COLUMNS["screening"])
    return run


def item(rid, status="downloaded", **k):
    return {"record_id": rid, "status": status, "routes": [5, 1], "listed": True, "errors": [], "url": f"https://x.org/{rid}",
            "route": 5, "attempts": [{"n": 1, "route": 5, "url": f"https://x.org/{rid}", "result": "PDF", "at": "t1"}],
            "file": {"id": "id" + rid, "name": rid + ".pdf", "parts": []}, **k}


def test_request_collect_and_retry_round(tmp_path):
    run, inc = new_run(tmp_path), tmp_path / "inc"
    inc.mkdir()
    q = json.loads(Path(downloads.request(run, "FID", "me@example.org")["request"]).read_text())
    assert [i["record_id"] for i in q["items"]] == ["R2", "R1", "R3"] and q["run_folder_id"] == "FID"
    good = pdf_bytes(ROWS[1]["title"])
    (inc / "R2.pdf.part01of02").write_bytes(good[:500])
    (inc / "R2.pdf.part02of02").write_bytes(good[500:])
    (inc / "R1.pdf").write_bytes(pdf_bytes("Soil erosion in the Andes"))
    res = tmp_path / "res.json"
    blocked = [{"n": n, "route": 2, "url": "https://doi.org/10.1109/x", "result": "HTTP 403, block or bot check", "at": f"t{n}"} for n in (1, 2)]
    res.write_text(json.dumps({"state": "done", "items": [
        item("R2"), item("R1"), item("R3", "not_obtained", listed=False, attempts=blocked, routes=[5, 1, 2, 3, 4], file=None)]}))
    out = downloads.collect(run, res, inc)
    assert [f["record_id"] for f in out["filed"]] == ["R2"] and out["retry"] == ["R1"] and out["not_obtained"] == ["R3"]
    assert out["moves"] == [{"file_id": "idR2", "to": "documents", "name": out["filed"][0]["file"]}]
    rows = {r["record_id"]: r for r in read_csv(run_paths(run)["screening"])}
    assert rows["R2"]["download_status"] == "downloaded" and (run / "documents" / rows["R2"]["file_name"]).read_bytes() == good
    assert rows["R1"]["oa_listed"] == "yes" and "another document" in rows["R1"]["download_note"]
    assert rows["R3"]["oa_listed"] == "no" and "NOT tried: 5" in rows["R3"]["download_note"]
    n = len(read_csv(run_paths(run)["download_log"]))
    q2 = json.loads(Path(downloads.request(run, "FID", "me@example.org", 2, out["retry"])["request"]).read_text())
    assert [i["skip_urls"] for i in q2["items"]] == [["https://x.org/R1"]]
    again = downloads.collect(run, res, inc)  # safe to repeat
    assert again["filed"] == [] and len(read_csv(run_paths(run)["download_log"])) == n


def test_missing_parts_are_reported(tmp_path):
    (tmp_path / "a.pdf.part01of02").write_bytes(b"x")
    assert downloads.join(tmp_path) == {"joined": [], "incomplete": ["a.pdf"]}
    assert (tmp_path / "a.pdf.part01of02").exists()


def test_manual_list_holds_every_missing_document(tmp_path):
    import acquire
    run = new_run(tmp_path)
    assert [i["record_id"] for i in acquire.manual_list(run)["items"]] == ["R2", "R1", "R3"]


def test_a_retitled_preprint_is_never_accepted_on_its_looks_alone(tmp_path):
    import acquire
    run, inc, res = new_run(tmp_path), tmp_path / "inc", tmp_path / "res.json"
    inc.mkdir()
    rows = read_csv(run_paths(run)["screening"])
    rows[2]["authors"] = "Rossi L., Verdi M."
    write_csv(run_paths(run)["screening"], rows, CSV_COLUMNS["screening"])
    page = pdf_bytes("Rethinking governance models: European data spaces for product data\n{}".format("Luca Rossi, Mario Verdi"))
    assert acquire.copy_matches(page, rows[2], by_doi=True) and not acquire.copy_matches(page, rows[2], by_doi=False)
    assert not acquire.copy_matches(pdf_bytes("Rethinking governance models: data spaces for product data\nAna Paz"), rows[2], by_doi=True)
    res.write_text(json.dumps({"state": "done", "items": [item("R3")]}))
    for accept, key in ((None, "check"), (["-R3"], "retry"), (["R3"], "filed")):
        (inc / "R3.pdf").write_bytes(page)
        out = downloads.collect(run, res, inc, accept)
        assert [x if isinstance(x, str) else x["record_id"] for x in out[key]] == ["R3"]
    assert acquire.author_words("Chen, Jun; Li, K.") == [["chen", "jun"], ["li"]]


def test_a_file_linked_by_a_public_page_waits_for_the_look(tmp_path):
    """First run: the PDF of an institution's page was a 1996 paper that the page cited."""
    run, inc, res = new_run(tmp_path), tmp_path / "inc", tmp_path / "res.json"
    inc.mkdir()
    rows = read_csv(run_paths(run)["screening"])
    rows[0].update(document_type="other", doi="", url="https://lab.org/post")
    write_csv(run_paths(run)["screening"], rows, CSV_COLUMNS["screening"])
    res.write_text(json.dumps({"state": "done", "items": [item("R1", route=0, routes=[0], url="https://uni.org/cited.pdf")]}))
    for accept, key in ((None, "check"), (["-R1"], "retry")):
        (inc / "R1.pdf").write_bytes(pdf_bytes("Gadgets and linear programming"))
        out = downloads.collect(run, res, inc, accept)
        assert [x if isinstance(x, str) else x["record_id"] for x in out[key]] == ["R1"]


def test_search_records_join_the_screening_table_and_merge_with_published_versions(tmp_path):
    import dedupe
    run, d = new_run(tmp_path), tmp_path / "s"
    d.mkdir()
    (run / "run_config.json").write_text('{"time_window": {"from_year": 2022, "to_year": 2025}}')
    q = downloads.request(run, "F", "me@example.org", records=[], searches=[{"id": "S1", "source": "arxiv", "query": "abs:x"}])
    assert q["items"] == 0 and q["searches"] == 1
    (d / "S1.json").write_text(json.dumps([{"title": ROWS[2]["title"], "year": "2022", "type": "preprint", "url": "https://arxiv.org/pdf/1", "oa_links": "https://arxiv.org/pdf/1", "abstract": "abc"}]))
    res = tmp_path / "r.json"
    res.write_text(json.dumps({"items": [], "searches": [{"id": "S1", "done": True, "total": 1, "complete": True, "errors": []}]}))
    assert downloads.collect_search(run, Path(q["request"]), res, d)["S1"]["added"] == 1
    assert downloads.collect_search(run, Path(q["request"]), res, d)["S1"] == "already added"
    rows = read_csv(run_paths(run)["screening"])
    assert rows[-1]["record_id"] == "R0005" and dedupe.dedupe(rows) == 1
    assert rows[-1]["exclusion_reason"] == "duplicate of R3" and rows[2]["oa_links"] == "https://arxiv.org/pdf/1"


@pytest.mark.skipif(shutil.which("soffice") is None, reason="needs LibreOffice")
def test_a_public_web_page_becomes_a_pdf(tmp_path):
    (tmp_path / "a.html").write_text("<h1>Report</h1><p>" + "Heuristics written by models. " * 200 + "</p>")
    (tmp_path / "b.html").write_text("<script>draw()</script>")
    assert downloads.from_html(tmp_path / "a.html").read_bytes()[:4] == b"%PDF" and downloads.from_html(tmp_path / "b.html") is None
