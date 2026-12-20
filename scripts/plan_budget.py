"""Usage budget for steps 2 to 9 (OP-15, OP-16).

Usage:
  python plan_budget.py RUN_DIR                 # after acquisition: from the documents actually in documents/
  python plan_budget.py RUN_DIR --documents 80 --pages 18   # in step 0: from the planned numbers

Estimates the sub-agent tokens of reading, review, correction, answers and paper from the body pages
(reference lists excluded, long documents read by sections), using rates measured in the DPP pilot
(December 2026). Compares the estimate with the account's usage window from run_config.json
(`usage_window_tokens`) and reports how many windows the run needs at `max_parallel_agents`
agents at a time. These are estimates: the platform's real limits are not visible to the system.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import read_json, run_paths  # noqa: E402

# Rates from the DPP pilot: 80 documents, about 1,250 pages read, 990 entries.
TOKENS_PER_PAGE_READ = 2_400       # reading agent, including its instructions and tool calls
ENTRIES_PER_PAGE = 0.8
TOKENS_PER_ENTRY_REVIEWED = 1_500  # reviewer: page context for check 2
FIXED_TOKENS = {"correction": 70_000, "answers": 160_000, "paper": 120_000, "coordinator_per_agent": 15_000}
SECTIONS_CAP = 40                  # pages read in a long document (RD-3)
DEFAULT_WINDOW = 1_500_000         # tokens per 5-hour window; rough calibration from the pilot
DEFAULT_PARALLEL = 4


def body_pages(run) -> tuple[int, int]:
    import pymupdf
    from pdf_tools import clean_document

    docs = [f for f in run_paths(run)["documents"].glob("*.pdf")]
    pages = 0
    for f in docs:
        c = clean_document(pymupdf.open(f))
        pages += min(SECTIONS_CAP, sum(s != "references" for s in c["status"]))
    return len(docs), pages


def estimate(n_docs: int, pages: int, window: int, parallel: int) -> dict:
    entries = round(pages * ENTRIES_PER_PAGE)
    agents = parallel * 2 + 3  # reading and review batches, correction, answers, paper
    parts = {
        "reading": pages * TOKENS_PER_PAGE_READ,
        "review": entries * TOKENS_PER_ENTRY_REVIEWED,
        "correction": FIXED_TOKENS["correction"],
        "answers": FIXED_TOKENS["answers"],
        "paper": FIXED_TOKENS["paper"],
        "coordination": agents * FIXED_TOKENS["coordinator_per_agent"],
    }
    total = sum(parts.values())
    windows = math.ceil(total / window) if window else None
    return {"documents": n_docs, "pages_to_read": pages, "expected_entries": entries,
            "tokens_by_part": parts, "tokens_total": total, "usage_window_tokens": window,
            "max_parallel_agents": parallel, "windows_needed": windows,
            "fits_in_one_window": bool(window) and total <= window,
            "note": "estimate from pilot rates; if more than one window is needed, the run pauses at the limit "
                    "and waits for the researcher to ask to restart (OP-16)"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--documents", type=int)
    ap.add_argument("--pages", type=float, help="average body pages per document (planning in step 0)")
    a = ap.parse_args(argv)
    cfg = read_json(run_paths(a.run)["config"], default={}) or {}
    window = int(cfg.get("usage_window_tokens") or DEFAULT_WINDOW)
    parallel = int(cfg.get("max_parallel_agents") or DEFAULT_PARALLEL)
    if a.documents:
        n, pages = a.documents, round(a.documents * min(SECTIONS_CAP, a.pages or 18))
    else:
        n, pages = body_pages(a.run)
    print(json.dumps(estimate(n, pages, window, parallel), indent=2))


if __name__ == "__main__":
    main()
