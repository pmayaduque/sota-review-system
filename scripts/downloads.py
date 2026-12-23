"""Work with the SOTA downloader (downloader/Code.gs), the script that fetches the open copies
from the researcher's Google account (AQ-18, AQ-26 to AQ-28). Runs in the coordinator's workspace;
the storage connector carries the files both ways.

Usage:
  python downloads.py request RUN --folder-id ID --email EMAIL [--round 1] [--records R1,R2]
                              [--moves MOVES.json] [--searches SEARCHES.json]
  python downloads.py collect RUN --result RESULT.json --incoming DIR [--accept R1,-R2]
  python downloads.py collect-search RUN --request REQUEST.json --result RESULT.json --dir DIR
  python downloads.py join DIR

request  Writes logs/downloader/<run>_r<NN>.json. Upload it to SOTA reviews/_downloader/requests.
         Items: every `to_download` record, or only --records. Copies rejected before are skipped.
         --moves: a JSON list {file_id, to, name}, made by `collect` or by the coordinator for the
         inbox files that `acquire.py intake` recognised, so the researcher's Drive is filed too.
         --searches: a JSON list {id, source, query, max}; source is arxiv, openalex or crossref,
         in that index's own syntax. The years come from run_config.json. For searches only, add
         --records "".
collect  RESULT.json is the downloader's result (<study>/logs/downloader/); DIR holds the files of
         documents/_incoming brought into the workspace (large files as .partNNofMM). Checks each
         copy against its record (AQ-28), names it (AQ-11), files it in documents/, copies the
         attempts to the download log and writes `download_note`. Prints `retry`: records whose copy
         was the wrong document and need another round. Under `check`: copies with another title
         but some of the authors. Compare their first page with the record's abstract, then repeat with
         --accept R1 (a version of the same work) or --accept=-R1 (another document). Safe to repeat.
         A public web page with no PDF arrives as .html and is converted (needs LibreOffice).
collect-search  Adds the records the downloader found (DIR holds logs/downloader/<search id>.json)
         to logs/screening.csv, their abstracts to logs/abstracts.csv and each search to
         logs/search_log.csv. Then run dedupe.py. A search already added is not added twice.
join     Rebuilds files split as NAME.partNNofMM in DIR (for example the researcher's large files
         from _inbox/_parts) and removes the parts.

Every command prints JSON.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import acquire  # noqa: E402
from common import CSV_COLUMNS, GREY_TYPES, now, read_csv, read_json, run_paths, write_csv, write_json  # noqa: E402

PART_RE = re.compile(r"^(?P<name>.+)\.part(?P<i>\d+)of(?P<n>\d+)$")
REJECTED = ["record_id", "url", "reason", "at"]


def _rejected(run: Path) -> Path:
    return run_paths(run)["run"] / "logs" / "rejected_copies.csv"


def request(run: Path, folder_id: str, email: str, round_: int = 1, records: list[str] | None = None,
            moves: list[dict] | None = None, searches: list[dict] | None = None) -> dict:
    p, rows = acquire._load(run)
    skip: dict[str, list[str]] = {}
    for r in read_csv(_rejected(run)):
        skip.setdefault(r["record_id"], []).append(r["url"])
    items = []
    todo = [r for r in rows if r["download_status"] == "to_download" and (records is None or r["record_id"] in records)]
    todo.sort(key=lambda r: ("arxiv.org" not in r["oa_links"], not r["oa_links"], acquire._rank(r)))  # direct copies first
    for r in todo:
        doi, url = acquire.clean_doi(r["doi"]), r["url"]
        public = not doi and r["document_type"] in GREY_TYPES and bool(url)  # AQ-12: public files only
        items.append({"record_id": r["record_id"], "title": r["title"], "doi": doi, "public_file": public,
                      "authors": acquire.author_words(r["authors"]),
                      "url": "" if "www.scopus.com" in url else url,
                      "oa_links": [x for x in [acquire.mdpi_file(doi)] if x] + acquire._split_links(r["oa_links"]), "skip_urls": skip.get(r["record_id"], [])})
    window = (read_json(p["run"] / "run_config.json", default={}) or {}).get("time_window") or {}
    if searches and not window.get("from_year"):
        raise SystemExit("run_config.json has no time_window: every search needs its years (IN-7)")
    searches = [{"max": 200 if s["source"] == "crossref" else 1000, **s, **window} for s in searches or []]
    run_id = p["run"].resolve().name
    out = p["run"] / "logs" / "downloader" / f"{run_id}_r{round_:02d}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    write_json(out, {"run_id": run_id, "run_folder_id": folder_id, "email": email, "created_at": now(),
                     "items": items, "moves": moves or [], "searches": searches})
    return {"request": str(out), "items": len(items), "moves": len(moves or []), "searches": len(searches)}


def from_html(page: Path) -> Path | None:
    """A public web page as PDF, so it is read and quoted like any document. None if it has no
    readable text (a page drawn by script, a cookie wall)."""
    import subprocess
    import pymupdf

    subprocess.run(["soffice", "--headless", "--convert-to", "pdf:writer_web_pdf_Export", "--outdir",
                    str(page.parent), str(page)], capture_output=True, timeout=300)
    pdf = page.with_suffix(".pdf")
    if not pdf.exists():
        return None
    with pymupdf.open(pdf) as doc:
        words = sum(len(p.get_text().split()) for p in doc)
    if words < 300:
        pdf.unlink()
        return None
    return pdf


TYPES = {"preprint": "preprint", "article": "journal_article", "journal-article": "journal_article", "review": "review_article",
         "book-chapter": "book_chapter", "proceedings-article": "conference_paper", "conference-paper": "conference_paper",
         "posted-content": "preprint", "report": "technical_report"}


def collect_search(run: Path, req: Path, result: Path, folder: Path) -> dict:
    p = run_paths(run)
    asked = {s["id"]: s for s in json.loads(Path(req).read_text(encoding="utf-8"))["searches"]}
    rows = read_csv(p["screening"])
    log = read_csv(p["search_log"])
    abstracts_file = p["screening"].with_name("abstracts.csv")
    abstracts = read_csv(abstracts_file)
    last = max([int(m[1]) for r in rows if (m := re.fullmatch(r"R(\d+)", r["record_id"]))] or [0])
    out = {}
    for s in json.loads(Path(result).read_text(encoding="utf-8"))["searches"]:
        q = asked[s["id"]]
        if any(r["search_id"] == s["id"] for r in log) or not s["done"]:
            out[s["id"]] = "already added" if s["done"] else "not finished"
            continue
        records = json.loads((folder / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', s['id'])}.json").read_text(encoding="utf-8"))
        for r in records:
            last += 1
            rid = f"R{last:04d}"
            kind = TYPES.get(r.get("type", ""), "other")
            row = {c: str(r.get(c) or "") for c in CSV_COLUMNS["screening"]}
            row.update(record_id=rid, source=q["source"], document_type=kind, quartile="", oa_links=r.get("oa_links") or "",
                       open_access="yes" if r.get("oa_links") else "")
            rows.append(row)
            abstracts.append({"record_id": rid, "abstract": r.get("abstract") or ""})
        log.append({"search_id": s["id"], "run_type": "search", "source": q["source"], "search_string": q["query"],
                    "filters": f"{q['from_year']}-{q['to_year']}", "run_at": now(), "hits": s["total"] or 0})
        out[s["id"]] = {"added": len(records), "hits": s["total"], "complete": s.get("complete", False), "errors": s["errors"]}
    write_csv(p["screening"], rows, CSV_COLUMNS["screening"])
    write_csv(p["search_log"], log, CSV_COLUMNS["search_log"])
    write_csv(abstracts_file, abstracts, ["record_id", "abstract"])
    return out


def join(folder: Path) -> dict:
    groups: dict[str, dict[int, Path]] = {}
    totals: dict[str, int] = {}
    for f in folder.iterdir() if folder.exists() else []:
        m = PART_RE.match(f.name)
        if m:
            groups.setdefault(m["name"], {})[int(m["i"])] = f
            totals[m["name"]] = int(m["n"])
    joined, incomplete = [], []
    for name, parts in groups.items():
        if set(parts) != set(range(1, totals[name] + 1)):
            incomplete.append(name)
            continue
        with open(folder / name, "wb") as fh:
            for i in sorted(parts):
                fh.write(parts[i].read_bytes())
        for f in parts.values():
            f.unlink()
        joined.append(name)
    return {"joined": sorted(joined), "incomplete": sorted(incomplete)}


def _note(item: dict, checked: str, rejected: bool) -> str:
    """Same wording as acquire.open_access: what was tried, and what was not (AQ-28)."""
    listed = item["listed"] or rejected
    out = "open-access copy listed but not obtained" if listed else "no open-access copy found"
    seen = [urlparse(a["url"]).netloc + ": " + a["result"] for a in item["attempts"] if a["result"] != "PDF"]
    if rejected:
        seen.append("a copy was found but it is another document")
    if seen:
        out += ": " + "; ".join(dict.fromkeys(seen))[:300]
    if item["routes"] == [0]:
        return out
    tried = sorted({r for r in item["routes"] if r in (1, 2, 3, 4)} | {int(x) for x in re.findall("[56]", checked)})
    out += "; routes tried: " + ", ".join(f"{r} {acquire.OA_ROUTES[r]}" for r in tried)
    missing = [f"{r} {acquire.OA_ROUTES[r]}" for r in acquire.OA_ROUTES if r not in tried]
    if missing:
        out += "; NOT tried: " + ", ".join(missing)
    if item["errors"]:
        out += "; index not answering: " + "; ".join(dict.fromkeys(item["errors"]))[:200]
    return out


def _first_page(content: bytes) -> str:
    import pymupdf

    try:
        with pymupdf.open(stream=content, filetype="pdf") as doc:
            return doc[0].get_text()
    except Exception:
        return ""


def _worth_a_look(row: dict, first_page: str) -> bool:
    title, people = acquire.likeness(row, first_page)
    return title >= 0.8 or (title >= 0.5 and (people is None or people > 0))


def collect(run: Path, result: Path, incoming: Path, accept: list[str] | None = None) -> dict:
    accept = accept or []
    p, rows = acquire._load(run)
    p["documents"].mkdir(parents=True, exist_ok=True)
    res = json.loads(Path(result).read_text(encoding="utf-8"))
    parts = join(incoming)
    by = {r["record_id"]: r for r in rows}
    rejected = read_csv(_rejected(run))
    log = read_csv(p["download_log"])
    logged = {(r["record_id"], r["time"], r["detail"]) for r in log}
    out = {"state": res.get("state"), "filed": [], "retry": [], "not_obtained": [], "not_here_yet": [], "check": [],
           "incomplete_parts": parts["incomplete"], "moves": []}
    for it in res["items"]:
        row = by.get(it["record_id"])
        if row is None:
            continue
        for a in it["attempts"]:
            detail = f"attempt {a['n']}: {a['url']}: {a['result']}"
            if (it["record_id"], a["at"], detail) not in logged:
                log.append({"time": a["at"], "record_id": it["record_id"], "action": "attempt",
                            "route": acquire.OA_ROUTES.get(a["route"], "public file"), "file_name": "",
                            "doi": acquire.clean_doi(row["doi"]), "detail": detail})
        if row["download_status"] != "to_download":
            continue
        if it["status"] == "downloaded":
            f = incoming / it["file"]["name"]
            if not f.exists():
                out["not_here_yet"].append({"record_id": it["record_id"], "file": it["file"]})
                continue
            if f.suffix == ".html":
                f = from_html(f)
                if f is None:
                    row["download_note"], row["oa_listed"] = "public web page without readable text: " + it["url"], "yes"
                    out["not_obtained"].append(it["record_id"])
                    continue
            content = f.read_bytes()
            public = it["route"] == 0
            # A public page often links other people's papers: a PDF taken from its links needs the look (AQ-28)
            own = public and (it["file"]["name"].endswith(".html") or it["url"].split("?")[0] == row["url"].split("?")[0])
            refused = "-" + it["record_id"] in accept
            matches = not refused and (own or it["record_id"] in accept
                                       or acquire.copy_matches(content, row, by_doi=it["route"] in {1, 2, 3}))
            first = "" if matches or refused else _first_page(content)
            if not matches and not refused and (public or _worth_a_look(row, first)):
                out["check"].append({"record_id": it["record_id"], "title": row["title"], "authors": row["authors"],
                                     "file": str(f), "first_page": " ".join(first.split())[:900]})
                continue
            if matches:
                name = acquire.target_name(row, acquire._taken(p))
                f.replace(p["documents"] / name)
                route = "public_site" if public else "open_access"
                acquire._mark_downloaded(row, name, route, f"from {it['url']}")
                log.append({"time": now(), "record_id": it["record_id"], "action": "download", "route": route,
                            "file_name": name, "doi": acquire.clean_doi(row["doi"]), "detail": it["url"]})
                out["filed"].append({"record_id": it["record_id"], "file": name})
                if it["file"]["name"].endswith(".pdf"):
                    out["moves"].append({"file_id": it["file"]["id"], "to": "documents", "name": name})
            else:
                f.unlink()
                rejected.append({"record_id": it["record_id"], "url": it["url"], "at": now(),
                                 "reason": "the PDF does not show this record's title or DOI"})
                row["download_note"], row["oa_listed"] = _note(it, row["oa_checked"], True), "yes"
                out["retry"].append(it["record_id"])
        elif it["status"] == "not_obtained":
            again = any(r["record_id"] == it["record_id"] for r in rejected)
            row["download_note"] = _note(it, row["oa_checked"], again)
            row["oa_listed"] = "yes" if it["listed"] or again else "no"
            out["not_obtained"].append(it["record_id"])
        acquire._save(p, rows)  # after every record: a stop loses nothing
        write_csv(p["download_log"], log, CSV_COLUMNS["download_log"])
        write_csv(_rejected(run), rejected, REJECTED)
    write_csv(p["download_log"], log, CSV_COLUMNS["download_log"])
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    q = sub.add_parser("request")
    q.add_argument("run")
    q.add_argument("--folder-id", required=True)
    q.add_argument("--email", required=True)
    q.add_argument("--round", type=int, default=1)
    q.add_argument("--records")
    q.add_argument("--moves")
    q.add_argument("--searches")
    c = sub.add_parser("collect")
    c.add_argument("run")
    c.add_argument("--result", required=True)
    c.add_argument("--incoming", required=True)
    c.add_argument("--accept")
    h = sub.add_parser("collect-search")
    h.add_argument("run")
    h.add_argument("--request", required=True)
    h.add_argument("--result", required=True)
    h.add_argument("--dir", required=True)
    j = sub.add_parser("join")
    j.add_argument("dir")
    a = ap.parse_args(argv)
    if a.command == "request":
        moves = json.loads(Path(a.moves).read_text(encoding="utf-8")) if a.moves else None
        searches = json.loads(Path(a.searches).read_text(encoding="utf-8")) if a.searches else None
        res = request(Path(a.run), a.folder_id, a.email, a.round, a.records.split(",") if a.records is not None else None,
                      moves, searches)
    elif a.command == "collect-search":
        res = collect_search(Path(a.run), Path(a.request), Path(a.result), Path(a.dir))
    elif a.command == "collect":
        res = collect(Path(a.run), Path(a.result), Path(a.incoming), a.accept.split(",") if a.accept else None)
    else:
        res = join(Path(a.dir))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
