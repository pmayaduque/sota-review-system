"""Journal quartiles from the SJR table (RS-6, RS-11).

Usage:
  python sjr_lookup.py RUN_DIR [--sjr logs/sjr.csv] [--year 2025]

The Colab notebook downloads the SCImago Journal Rank table (all journals, one year) to
logs/sjr.csv; it can also be downloaded by hand from https://www.scimagojr.com/journalrank.php
("Download data"). This script assigns the SJR best quartile to every journal or review article in
logs/screening.csv and logs/bibliography.csv: first by ISSN, then by exact (normalised) journal title.
Journals not in the table are marked `unranked`. It writes logs/sjr_quartiles.csv, one row per
venue, with how each was matched.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CSV_COLUMNS, read_csv, run_paths, write_csv  # noqa: E402

JOURNAL_TYPES = {"journal_article", "review_article"}


def norm_title(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\(.*?\)", " ", t).replace("&", " and ")
    return " ".join(re.findall(r"[a-z0-9]+", t))


def norm_issn(i: str) -> str:
    return re.sub(r"[^0-9X]", "", (i or "").upper())


def load_sjr(path: Path) -> tuple[dict, dict]:
    raw = path.read_text(encoding="utf-8-sig")
    sep = ";" if raw.count(";") > raw.count(",") else ","
    by_issn, by_title = {}, {}
    for r in csv.DictReader(io.StringIO(raw), delimiter=sep):
        q = (r.get("SJR Best Quartile") or "").strip()
        if q not in {"Q1", "Q2", "Q3", "Q4"}:
            q = "unranked"
        for i in re.split(r"[,;\s]+", r.get("Issn") or ""):
            if norm_issn(i):
                by_issn[norm_issn(i)] = q
        if r.get("Title"):
            by_title[norm_title(r["Title"])] = q
    return by_issn, by_title


def quartile_for(row: dict, by_issn: dict, by_title: dict) -> tuple[str, str]:
    for i in re.split(r"[,;\s]+", row.get("issn") or ""):
        if norm_issn(i) in by_issn:
            return by_issn[norm_issn(i)], "issn"
    t = norm_title(row.get("venue", ""))
    if t and t in by_title:
        return by_title[t], "title"
    return "unranked", "not in SJR table"


def assign(run, sjr: Path | None = None, year: str = "") -> dict:
    p = run_paths(run)
    sjr = Path(sjr) if sjr else p["sjr"]
    if not sjr.exists():
        raise SystemExit(f"no SJR table at {sjr}: the notebook downloads it (or download it by hand)")
    by_issn, by_title = load_sjr(sjr)
    report: dict[str, dict] = {}
    for key, cols in (("screening", CSV_COLUMNS["screening"]), ("bibliography", CSV_COLUMNS["bibliography"])):
        rows = read_csv(p[key])
        for r in rows:
            if r.get("document_type") not in JOURNAL_TYPES:
                continue
            q, how = quartile_for(r, by_issn, by_title)
            r["quartile"] = q
            report.setdefault(r.get("venue", ""), {"venue": r.get("venue", ""), "issn": r.get("issn", ""),
                                                   "best_quartile": q, "matched_by": how,
                                                   "sjr_year": year, "source": sjr.name})
        if rows:
            write_csv(p[key], rows, cols)
    out_rows = sorted(report.values(), key=lambda x: x["venue"])
    write_csv(p["run"] / "logs" / "sjr_quartiles.csv", out_rows,
              ["venue", "issn", "best_quartile", "matched_by", "sjr_year", "source"])
    counts: dict[str, int] = {}
    for r in out_rows:
        counts[r["best_quartile"]] = counts.get(r["best_quartile"], 0) + 1
    return {"venues": len(out_rows), "by_quartile": counts,
            "not_matched": [r["venue"] for r in out_rows if r["matched_by"] == "not in SJR table"]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--sjr")
    ap.add_argument("--year", default="")
    a = ap.parse_args(argv)
    print(json.dumps(assign(a.run, Path(a.sjr) if a.sjr else None, a.year), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
