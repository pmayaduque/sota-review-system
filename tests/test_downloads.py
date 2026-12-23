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
    sc = {"request": {"run_id": "study", "email": "me@example.org", "moves": more.pop("moves", []),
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


def test_manual_list_asks_for_the_first_ones_only(tmp_path):
    import acquire
    run = new_run(tmp_path)
    (run / "run_config.json").write_text('{"max_manual_downloads": 1}')
    items = acquire.manual_list(run)["items"]
    assert sorted((i["record_id"], i["asked"]) for i in items) == [("R1", "optional"), ("R2", "yes"), ("R3", "optional")]
    text = run_paths(run)["manual_list"].read_text()
    assert text.index("Blockchain") < text.index("optional (2)") < text.index("Digital product")
