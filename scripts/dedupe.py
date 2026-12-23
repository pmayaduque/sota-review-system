"""Merge duplicate records across sources (AQ-8).

Usage:
  python dedupe.py RUN_DIR

Records in logs/screening.csv with the same DOI, or (when there is no DOI) the same
normalised title and year, are duplicates. The first record keeps its decision; the
others become `excluded` with reason `duplicate of <record_id>`. A preprint and its published
version (same title of five words or more, at most two years apart) are one record too: the
published one is kept. So are records of the same title when one source gives no DOI. The kept record receives the links to free copies of its duplicates.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CSV_COLUMNS, read_csv, run_paths, write_csv  # noqa: E402

SOURCE_ORDER = ["scopus", "sciencedirect", "springer", "openalex", "scispace", "crossref", "google_scholar", "arxiv"]


def norm_title(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def key(r: dict) -> str:
    doi = (r.get("doi") or "").lower().strip().removeprefix("https://doi.org/")
    return f"doi:{doi}" if doi else f"ty:{norm_title(r.get('title', ''))}|{r.get('year', '')}"


def dedupe(rows: list[dict]) -> int:
    def order(r):
        s = r.get("source", "")
        return SOURCE_ORDER.index(s) if s in SOURCE_ORDER else len(SOURCE_ORDER)

    seen: dict[str, str] = {}
    n = 0
    for r in sorted(rows, key=order):
        if (r.get("exclusion_reason") or "").startswith("duplicate of"):
            continue
        k = key(r)
        if k in seen and seen[k] != r["record_id"]:
            r["decision"], r["exclusion_reason"] = "excluded", f"duplicate of {seen[k]}"
            n += 1
        else:
            seen[k] = r["record_id"]
    # a preprint and its published version, or a record that one source gives without its DOI
    kept = [r for r in sorted(rows, key=lambda r: (_preprint(r), not r.get("doi"), order(r)))
            if not (r.get("exclusion_reason") or "").startswith("duplicate of")]
    titles: dict[str, dict] = {}
    for r in kept:
        t = norm_title(r.get("title", ""))
        if len(t.split()) < 5:
            continue
        first = titles.setdefault(t, r)
        if first is not r and _near(first, r) and (_preprint(r) or not first.get("doi") or not r.get("doi")):
            r["decision"], r["exclusion_reason"] = "excluded", f"duplicate of {first['record_id']}"
            n += 1
    _pass_links(rows)
    return n


def _preprint(r: dict) -> bool:
    return r.get("document_type") == "preprint" or r.get("source") == "arxiv" or "10.48550" in (r.get("doi") or "")


def _near(a: dict, b: dict) -> bool:
    try:
        return abs(int(a.get("year") or 0) - int(b.get("year") or 0)) <= 2 or not (a.get("year") and b.get("year"))
    except ValueError:
        return True


def _pass_links(rows: list[dict]) -> None:
    by = {r["record_id"]: r for r in rows}
    for r in rows:
        reason = r.get("exclusion_reason") or ""
        if not reason.startswith("duplicate of "):
            continue
        kept = by.get(reason.split()[2])
        links = [u for u in re.split(r"[;\s]+", " ".join([(kept or {}).get("oa_links") or "", r.get("oa_links") or "",
                 r["url"] if "arxiv.org" in (r.get("url") or "") else ""])) if u.startswith("http")]
        if kept and links:
            kept["oa_links"] = "; ".join(dict.fromkeys(links))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    a = ap.parse_args(argv)
    p = run_paths(a.run)
    rows = read_csv(p["screening"])
    n = dedupe(rows)
    write_csv(p["screening"], rows, CSV_COLUMNS["screening"])
    print(json.dumps({"records": len(rows), "duplicates_marked": n}))


if __name__ == "__main__":
    main()
