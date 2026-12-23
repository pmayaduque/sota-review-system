"""Download priority when more records are included than max_downloads (AQ-17).

Usage:
  python rank_downloads.py RUN_DIR [--year 2026]

Reads logs/screening.csv and run_config.json, writes back `rank` and
`download_status` (`to_download` or `included_not_downloaded`) for every included record.

Rules (AQ-17):
  1. rank by relevance (high before medium), then journal quartile (Q1..Q4, unranked last),
     then citations per year since publication. Conferences and preprints have no quartile,
     so among themselves they are ranked by relevance and citations per year;
  2. up to 10% of places for review articles and, with scope (b), up to 20% for documents of
     the confirmed institutions (AC-17);
  3. the other places go in equal parts to journal articles, conference papers and preprints,
     so that a field published mostly at conferences is not left out by the quartile. Places a
     type cannot fill go to the other two, then to the ranking;
  4. safety net: every question keeps at least 3 tagged records among those selected,
     swapping out the lowest-ranked selections when needed.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CSV_COLUMNS, GREY_TYPES, QUARTILES, read_csv, read_json, run_paths, write_csv  # noqa: E402

REVIEW_SHARE = 0.10
GREY_SHARE = 0.20
BALANCED_TYPES = ("journal_article", "conference_paper", "preprint")
MIN_PER_QUESTION = 3


def _num(x, default=0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def sort_key(r: dict, year_now: int):
    rel = 0 if r.get("relevance") == "high" else 1
    q = r.get("quartile") or "unranked"
    qi = QUARTILES.index(q) if q in QUARTILES else len(QUARTILES) - 1
    age = max(1, year_now - int(_num(r.get("year"), year_now)) + 1)
    cpy = _num(r.get("citations")) / age
    return (rel, qi, -cpy, r.get("record_id", ""))


def tags(r: dict) -> set[str]:
    return {t.strip() for t in (r.get("question_tags") or "").split(";") if t.strip()}


def select(records: list[dict], max_n: int, scope: str, questions: list[str], year_now: int) -> list[dict]:
    ranked = sorted(records, key=lambda r: sort_key(r, year_now))
    for i, r in enumerate(ranked, 1):
        r["rank"] = str(i)
    if len(ranked) <= max_n:
        return ranked
    chosen: list[dict] = []
    ids: set[str] = set()

    def add(r):
        chosen.append(r)
        ids.add(r["record_id"])

    def take(pool, limit):
        for r in [r for r in pool if r["record_id"] not in ids][:max(0, min(limit, max_n - len(chosen)))]:
            add(r)

    def from_institution(r):
        return r.get("source") == "institutions"

    # grey literature enters only from the confirmed institutions (AC-17)
    eligible = [r for r in ranked if from_institution(r) or r.get("document_type") not in GREY_TYPES]
    take([r for r in eligible if r.get("document_type") == "review_article"], int(max_n * REVIEW_SHARE))
    if scope == "b":
        take([r for r in eligible if from_institution(r)], int(max_n * GREY_SHARE))
    pools = {t: [r for r in eligible if r.get("document_type") == t and r["record_id"] not in ids]
             for t in BALANCED_TYPES}
    while len(chosen) < max_n and any(pools.values()):  # one place each in turn: equal parts
        for t in BALANCED_TYPES:
            if pools[t] and len(chosen) < max_n:
                add(pools[t].pop(0))
    take(eligible, max_n)  # places still free return to the ranking

    # safety net per question
    for q in questions:
        while True:
            have = [c for c in chosen if q in tags(c)]
            if len(have) >= MIN_PER_QUESTION:
                break
            candidates = [r for r in eligible if r["record_id"] not in ids and q in tags(r)]
            if not candidates:
                break

            def removable(c):
                return all(len([x for x in chosen if t in tags(x)]) > MIN_PER_QUESTION for t in tags(c))

            victims = [c for c in sorted(chosen, key=lambda r: int(r["rank"]), reverse=True)
                       if q not in tags(c) and removable(c)]
            if not victims:
                break
            out, inn = victims[0], candidates[0]
            chosen.remove(out)
            ids.discard(out["record_id"])
            chosen.append(inn)
            ids.add(inn["record_id"])
    return chosen


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--year", type=int, default=date.today().year)
    a = ap.parse_args(argv)
    p = run_paths(a.run)
    cfg = read_json(p["config"], default={})
    rows = read_csv(p["screening"])
    included = [r for r in rows if r.get("decision") == "included"]
    chosen = select(included, int(cfg.get("max_downloads", 100)), cfg.get("scope", "a"),
                    [q["id"] for q in cfg.get("questions", [])], a.year)
    chosen_ids = {c["record_id"] for c in chosen}
    for r in included:
        r["download_status"] = "to_download" if r["record_id"] in chosen_ids else "included_not_downloaded"
    write_csv(p["screening"], rows, CSV_COLUMNS["screening"])
    print(json.dumps({"included": len(included), "to_download": len(chosen),
                      "included_not_downloaded": len(included) - len(chosen)}))


if __name__ == "__main__":
    main()
