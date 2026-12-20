"""Parallel review bookkeeping for the coordinator (section 8, OP-14).

Usage:
  python review.py batches RUN ROUND N   # splits the entries to check (round 1: submitted, round 2: fixed)
                                         # into N batch files evidence/review/to_review_rR_NN.json,
                                         # grouped by document, with the quote_match result for check 1
  python review.py apply RUN ROUND       # reads evidence/review/verdicts_rR_*.jsonl, checks that every
                                         # entry has exactly one verdict, appends them to evidence/verdicts.jsonl
                                         # and sets the statuses (round 1: accepted/rejected; round 2: accepted/removed)

Run quote_match.py RUN --round R before `batches`. Reviewer agents write only their own verdict file.
The batch files carry no documentary-agent reasoning or evidence statements (VR-1).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import read_jsonl, run_paths, write_json, write_jsonl  # noqa: E402
import state  # noqa: E402

FIELDS = ["entry_id", "question_id", "file_name", "file_pages", "printed_pages", "ocr", "quote"]


def review_dir(run) -> Path:
    return run_paths(run)["run"] / "evidence" / "review"


def make_batches(run, rnd: int, n: int) -> list[dict]:
    p = run_paths(run)
    want = "submitted" if rnd == 1 else "fixed"
    checks = {r["entry_id"]: r for r in read_jsonl(p["run"] / "evidence" / f"quote_checks_round{rnd}.jsonl")}
    todo = [e for e in read_jsonl(p["entries"]) if e["status"] == want]
    missing = [e["entry_id"] for e in todo if e["entry_id"] not in checks]
    if missing:
        raise SystemExit(f"run quote_match.py --round {rnd} first; no check for {missing[:5]}")
    by_doc: dict[str, list] = {}
    for e in todo:
        c = checks[e["entry_id"]]
        by_doc.setdefault(e["file_name"], []).append(
            {**{k: e.get(k) for k in FIELDS}, "script_check": c["quote_check"], "script_reason": c["reason"]})
    groups = sorted(by_doc.values(), key=len, reverse=True)
    batches = [[] for _ in range(max(1, min(n, len(groups))))]
    for g in groups:
        min(batches, key=len).extend(g)
    out = []
    for i, b in enumerate(batches, 1):
        path = review_dir(run) / f"to_review_r{rnd}_{i:02d}.json"
        write_json(path, b)
        out.append({"batch": f"{i:02d}", "entries": len(b), "file": str(path)})
    return out


def apply(run, rnd: int) -> dict:
    p = run_paths(run)
    want = "submitted" if rnd == 1 else "fixed"
    todo = {e["entry_id"] for e in read_jsonl(p["entries"]) if e["status"] == want}
    verdicts: dict[str, dict] = {}
    dupes = []
    for f in sorted(review_dir(run).glob(f"verdicts_r{rnd}_*.jsonl")):
        for v in read_jsonl(f):
            if v["entry_id"] in verdicts and verdicts[v["entry_id"]] != v:
                dupes.append(v["entry_id"])
            verdicts[v["entry_id"]] = {**v, "round": rnd}
    missing = sorted(todo - set(verdicts))
    if missing or dupes:
        raise SystemExit(json.dumps({"entries_without_verdict": missing, "conflicting_verdicts": dupes}))
    extra = sorted(set(verdicts) - todo)
    write_jsonl(p["verdicts"], read_jsonl(p["verdicts"]) + [verdicts[k] for k in sorted(todo)])
    ok_status, bad_status = ("accepted", "rejected") if rnd == 1 else ("accepted", "removed")
    counts = {ok_status: 0, bad_status: 0}
    for eid in sorted(todo):
        v = verdicts[eid]
        good = v.get("quote_check") == "pass" and v.get("relevance_check") == "pass"
        state.set_status(run, eid, ok_status if good else bad_status)
        counts[ok_status if good else bad_status] += 1
    return {"round": rnd, **counts, "ignored_verdicts_for_other_entries": extra}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["batches", "apply"])
    ap.add_argument("run")
    ap.add_argument("round", type=int, choices=[1, 2])
    ap.add_argument("n", type=int, nargs="?", default=4)
    a = ap.parse_args(argv)
    out = make_batches(a.run, a.round, a.n) if a.cmd == "batches" else apply(a.run, a.round)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
