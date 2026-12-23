"""Work with the SOTA downloader (downloader/Code.gs), the script that fetches the open copies
from the researcher's Google account (AQ-18, AQ-26 to AQ-28). Runs in the coordinator's workspace;
the storage connector carries the files both ways.

Usage:
  python downloads.py request RUN --folder-id ID --email EMAIL [--round 1] [--records R1,R2] [--moves MOVES.json]
  python downloads.py collect RUN --result RESULT.json --incoming DIR
  python downloads.py join DIR

request  Writes logs/downloader/<run>_r<NN>.json. Upload it to SOTA reviews/_downloader/requests.
         Items: every `to_download` record, or only --records. Copies rejected before are skipped.
         --moves: a JSON list {file_id, to, name}, made by `collect` or by the coordinator for the
         inbox files that `acquire.py intake` recognised, so the researcher's Drive is filed too.
collect  RESULT.json is the downloader's result (<study>/logs/downloader/); DIR holds the files of
         documents/_incoming brought into the workspace (large files as .partNNofMM). Checks each
         copy against its record (AQ-28), names it (AQ-11), files it in documents/, copies the
         attempts to the download log and writes `download_note`. Prints `retry`: records whose copy
         was the wrong document and need another round. Safe to repeat.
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
from common import CSV_COLUMNS, GREY_TYPES, now, read_csv, run_paths, write_csv, write_json  # noqa: E402

PART_RE = re.compile(r"^(?P<name>.+)\.part(?P<i>\d+)of(?P<n>\d+)$")
REJECTED = ["record_id", "url", "reason", "at"]


def _rejected(run: Path) -> Path:
    return run_paths(run)["run"] / "logs" / "rejected_copies.csv"


def request(run: Path, folder_id: str, email: str, round_: int = 1, records: list[str] | None = None,
            moves: list[dict] | None = None) -> dict:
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
                      "url": "" if "www.scopus.com" in url else url,
                      "oa_links": acquire._split_links(r["oa_links"]), "skip_urls": skip.get(r["record_id"], [])})
    run_id = p["run"].resolve().name
    out = p["run"] / "logs" / "downloader" / f"{run_id}_r{round_:02d}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    write_json(out, {"run_id": run_id, "run_folder_id": folder_id, "email": email, "created_at": now(),
                     "items": items, "moves": moves or []})
    return {"request": str(out), "items": len(items), "moves": len(moves or [])}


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


def collect(run: Path, result: Path, incoming: Path) -> dict:
    p, rows = acquire._load(run)
    p["documents"].mkdir(parents=True, exist_ok=True)
    res = json.loads(Path(result).read_text(encoding="utf-8"))
    parts = join(incoming)
    by = {r["record_id"]: r for r in rows}
    rejected = read_csv(_rejected(run))
    log = read_csv(p["download_log"])
    logged = {(r["record_id"], r["time"], r["detail"]) for r in log}
    out = {"state": res.get("state"), "filed": [], "retry": [], "not_obtained": [], "not_here_yet": [],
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
            content = f.read_bytes()
            public = it["route"] == 0
            if public or acquire.copy_matches(content, row, by_doi=it["route"] in {1, 2, 3}):
                name = acquire.target_name(row, acquire._taken(p))
                f.replace(p["documents"] / name)
                route = "public_site" if public else "open_access"
                acquire._mark_downloaded(row, name, route, f"from {it['url']}")
                log.append({"time": now(), "record_id": it["record_id"], "action": "download", "route": route,
                            "file_name": name, "doi": acquire.clean_doi(row["doi"]), "detail": it["url"]})
                out["filed"].append({"record_id": it["record_id"], "file": name})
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
    c = sub.add_parser("collect")
    c.add_argument("run")
    c.add_argument("--result", required=True)
    c.add_argument("--incoming", required=True)
    j = sub.add_parser("join")
    j.add_argument("dir")
    a = ap.parse_args(argv)
    if a.command == "request":
        moves = json.loads(Path(a.moves).read_text(encoding="utf-8")) if a.moves else None
        res = request(Path(a.run), a.folder_id, a.email, a.round, a.records.split(",") if a.records is not None else None, moves)
    elif a.command == "collect":
        res = collect(Path(a.run), Path(a.result), Path(a.incoming))
    else:
        res = join(Path(a.dir))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
