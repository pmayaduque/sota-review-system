"""Check a run folder against the requirements before delivery (AC-2, AC-4, AC-8, AC-13, AC-16, AC-17).

Usage:
  python validate_run.py RUN_DIR

Prints a list of problems and exits 1 if there is any.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (FINAL_STATUSES, GREY_TYPES, TRANSITIONS, read_csv, read_json,  # noqa: E402
                    read_jsonl, run_paths)

REQUIRED = ["config", "state", "search_log", "screening", "bibliography", "reading_log",
            "entries", "verdicts", "answers", "paper", "references", "reference_selection", "report"]


def validate(run) -> list[str]:
    p = run_paths(run)
    probs = []
    for k in REQUIRED:
        if not p[k].exists():
            probs.append(f"missing {p[k].relative_to(p['run'])}")
    cfg = read_json(p["config"], default={})
    if cfg and "time_window" not in cfg:
        probs.append("run_config has no time_window (IN-7)")
    # AC-4: one reading-log row per document
    docs = sorted(f.name for f in p["documents"].iterdir() if f.is_file()) if p["documents"].exists() else []
    rows = read_csv(p["reading_log"])
    names = [r["file_name"] for r in rows]
    for d in docs:
        n = names.count(d)
        if n != 1:
            probs.append(f"reading log has {n} rows for {d} (needs exactly 1)")
    for n in set(names) - set(docs):
        probs.append(f"reading log row for {n}, which is not in documents/")
    # AC-8 / AC-16: entry statuses final and history follows the allowed transitions
    for e in read_jsonl(p["entries"]):
        if e["status"] not in FINAL_STATUSES:
            probs.append(f"{e['entry_id']} ends as {e['status']}")
        hist = [h["status"] for h in e.get("history", [])]
        if not hist or hist[0] != "submitted":
            probs.append(f"{e['entry_id']}: history does not start at submitted")
        for a, b in zip(hist, hist[1:]):
            if b not in TRANSITIONS.get(a, set()):
                probs.append(f"{e['entry_id']}: illegal transition {a} -> {b}")
    # AC-13 / AC-17: grey literature only with scope (b), from confirmed institutions
    bib = read_csv(p["bibliography"])
    grey = [b for b in bib if b.get("document_type") in GREY_TYPES]
    if cfg.get("scope") == "a" and grey:
        probs.append(f"scope (a) but {len(grey)} grey-literature documents in the corpus")
    if cfg.get("scope") == "b":
        inst = [r for r in read_csv(p["institutions"]) if str(r.get("confirmed")).lower() in ("yes", "true", "1")]
        reason = any("institutions" in str(x).lower() for x in cfg.get("decisions", []))  # AQ-16: the reason, in the settings
        if len(inst) < 10 and not reason:
            probs.append(f"scope (b) with {len(inst)} confirmed institutions (AQ-16 asks for at least 10, or a reason)")
        ids = {r["institution_id"] for r in inst}
        open_sources = {"sciencedirect", "scopus", "springer", "google_scholar", "scispace"}
        for b in grey:
            origin = (b.get("origin") or "").removeprefix("institution:")  # acquire.py writes "institution:<id>"
            if origin not in ids and origin not in open_sources:
                probs.append(f"{b['file_name']}: grey literature not from a confirmed institution")
    sel = read_json(p["reference_selection"], default={})
    if sel and len(sel.get("selected", [])) + sel.get("methodological", 0) > 100:
        probs.append("more than 100 references")
    return probs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("run")
    a = ap.parse_args(argv)
    probs = validate(a.run)
    print(json.dumps({"ok": not probs, "problems": probs}, indent=2, ensure_ascii=False))
    sys.exit(1 if probs else 0)


if __name__ == "__main__":
    main()
