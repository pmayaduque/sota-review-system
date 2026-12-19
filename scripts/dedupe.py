"""Merge duplicate records across sources (AQ-8).

Usage:
  python dedupe.py RUN_DIR

Records in logs/screening.csv with the same DOI, or (when there is no DOI) the same
normalised title and year, are duplicates. The first record keeps its decision; the
others become `excluded` with reason `duplicate of <record_id>`.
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

SOURCE_ORDER = ["scopus", "sciencedirect", "springer", "scispace", "google_scholar"]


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
    return n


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
