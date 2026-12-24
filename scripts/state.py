"""Run state and evidence-entry bookkeeping (OP-8, EV-8, section 13.2).

Usage:
  python state.py init RUN_DIR --config run_config.json
  python state.py step RUN_DIR STEP {pending|in_progress|done}
  python state.py doc RUN_DIR FILE_NAME {pending|in_progress|done}
  python state.py next-doc RUN_DIR            # prints the next document not done, or nothing
  python state.py add-entry RUN_DIR ENTRY_JSON
  python state.py set-status RUN_DIR ENTRY_ID NEW_STATUS
  python state.py start-round RUN_DIR {1|2}
  python state.py stop RUN_DIR REASON
  python state.py resume RUN_DIR
  python state.py show RUN_DIR
"""
from __future__ import annotations

import argparse
import contextlib
import difflib
import fcntl
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (FINAL_STATUSES, RUN_SUBDIRS, check_transition, now, read_json,  # noqa: E402
                    read_jsonl, run_paths, write_json, write_jsonl)

REQUIRED_ENTRY_FIELDS = ["entry_id", "question_id", "file_name", "file_pages", "quote", "evidence"]


def load_state(run) -> dict:
    p = run_paths(run)
    return read_json(p["state"], default={
        "step": 0, "step_status": "pending", "documents": {}, "verification_round": 0,
        "stops": [], "updated_at": now()})


def save_state(run, state: dict) -> None:
    state["updated_at"] = now()
    write_json(run_paths(run)["state"], state)


def init_run(run, config_path) -> None:
    p = run_paths(run)
    if p["config"].exists():
        raise SystemExit("run_config.json already exists: a run folder is initialised once")
    for d in RUN_SUBDIRS:
        (p["run"] / d).mkdir(parents=True, exist_ok=True)
    (p["run"] / "logs").mkdir(exist_ok=True)
    (p["run"] / "evidence").mkdir(exist_ok=True)
    cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
    missing = [k for k in ("topic", "questions", "scope", "time_window", "download_permission")
               if k not in cfg]
    if missing:
        raise SystemExit(f"run_config is missing required inputs: {missing}")
    if cfg.get("download_permission") is not True:
        raise SystemExit("IN-6: download permission must be explicitly true")
    tw = cfg["time_window"]
    if not (isinstance(tw, dict) and "from_year" in tw and "to_year" in tw):
        raise SystemExit("IN-7: time_window needs from_year and to_year (no default)")
    write_json(p["config"], cfg)
    save_state(run, load_state(run))


def set_step(run, step: int, status: str) -> None:
    s = load_state(run)
    s["step"], s["step_status"] = int(step), status
    save_state(run, s)


def set_doc(run, name: str, status: str) -> None:
    s = load_state(run)
    s["documents"][name] = status
    save_state(run, s)


def next_doc(run) -> str | None:
    p = run_paths(run)
    s = load_state(run)
    for f in sorted(p["documents"].iterdir()) if p["documents"].exists() else []:
        if f.is_file() and s["documents"].get(f.name) != "done":
            return f.name
    return None


def add_entry(run, entry: dict) -> None:
    s = load_state(run)
    if s.get("verification_round", 0) >= 1:
        raise SystemExit("EV-8: the evidence set is closed; no entry may be added after verification starts")
    missing = [k for k in REQUIRED_ENTRY_FIELDS if not entry.get(k)]
    if missing:
        raise SystemExit(f"entry is missing fields: {missing}")
    p = run_paths(run)
    rows = read_jsonl(p["entries"])
    if any(r["entry_id"] == entry["entry_id"] for r in rows):
        raise SystemExit(f"duplicate entry id {entry['entry_id']}")
    entry.setdefault("printed_pages", [])
    entry.setdefault("ocr", False)
    entry["status"] = "submitted"
    entry["history"] = [{"status": "submitted", "at": now()}]
    rows.append(entry)
    write_jsonl(p["entries"], rows)


@contextlib.contextmanager
def _locked(path: Path):
    """Several agents may correct entries at the same time (OP-14): one writes, the others wait."""
    with open(path.with_name(".entries.lock"), "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def same_passage(old: str, new: str) -> bool:
    """CR-2: a fix may trim the quote or extend it to the text next to it, never replace it."""
    a, b = old.split(), new.split()
    m = difflib.SequenceMatcher(None, a, b, autojunk=False).find_longest_match(0, len(a), 0, len(b))
    return m.size >= 0.5 * min(len(a), len(b))


def set_status(run, entry_id: str, new: str, patch: dict | None = None) -> None:
    with _locked(run_paths(run)["entries"]):
        _set_status(run, entry_id, new, patch)


def _set_status(run, entry_id: str, new: str, patch: dict | None) -> None:
    p = run_paths(run)
    rows = read_jsonl(p["entries"])
    for r in rows:
        if r["entry_id"] == entry_id:
            check_transition(r["status"], new)
            if patch:
                if r["status"] != "rejected" or new != "fixed":
                    raise SystemExit("fields may only change when a rejected entry is fixed (CR-2)")
                allowed = {"quote", "file_pages", "printed_pages", "file_name", "question_id", "evidence", "ocr"}
                bad = set(patch) - allowed
                if bad:
                    raise SystemExit(f"a fix may not change {sorted(bad)} (CR-2)")
                if "quote" in patch and not same_passage(r["quote"], patch["quote"]):
                    raise SystemExit("the new quote is another passage: fix the same one or delete the entry (CR-2)")
                r.update(patch)
            r["status"] = new
            r["history"].append({"status": new, "at": now()})
            write_jsonl(p["entries"], rows)
            return
    raise SystemExit(f"no entry {entry_id}")


def start_round(run, n: int) -> None:
    s = load_state(run)
    if n == 2 and s.get("verification_round") != 1:
        raise SystemExit("round 2 follows round 1")
    if n > 2:
        raise SystemExit("CR-5: there is exactly one correction round")
    s["verification_round"] = n
    save_state(run, s)


def finalise(run) -> dict:
    """Step 7: fixed entries that were not accepted are removed; returns counts."""
    p = run_paths(run)
    rows = read_jsonl(p["entries"])
    counts: dict[str, int] = {}
    for r in rows:
        if r["status"] not in FINAL_STATUSES:
            raise SystemExit(f"{r['entry_id']} is still {r['status']}: verify it before step 7")
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    return counts


def stop(run, reason: str) -> None:
    s = load_state(run)
    s["stops"].append({"at": now(), "reason": reason, "resumed_at": None})
    save_state(run, s)


def resume(run) -> None:
    s = load_state(run)
    if s["stops"] and s["stops"][-1]["resumed_at"] is None:
        s["stops"][-1]["resumed_at"] = now()
    save_state(run, s)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd")
    ap.add_argument("run")
    ap.add_argument("args", nargs="*")
    ap.add_argument("--config")
    ap.add_argument("--patch", help="JSON object with corrected fields (fix only)")
    a = ap.parse_args(argv)
    if a.cmd == "init":
        init_run(a.run, a.config)
    elif a.cmd == "step":
        set_step(a.run, int(a.args[0]), a.args[1])
    elif a.cmd == "doc":
        set_doc(a.run, a.args[0], a.args[1])
    elif a.cmd == "next-doc":
        n = next_doc(a.run)
        if n:
            print(n)
    elif a.cmd == "add-entry":
        add_entry(a.run, json.loads(a.args[0]))
    elif a.cmd == "set-status":
        set_status(a.run, a.args[0], a.args[1], json.loads(a.patch) if a.patch else None)
    elif a.cmd == "start-round":
        start_round(a.run, int(a.args[0]))
    elif a.cmd == "finalise":
        print(json.dumps(finalise(a.run)))
    elif a.cmd == "stop":
        stop(a.run, " ".join(a.args))
    elif a.cmd == "resume":
        resume(a.run)
    elif a.cmd == "show":
        print(json.dumps(load_state(a.run), indent=2, ensure_ascii=False))
    else:
        raise SystemExit(f"unknown command {a.cmd}")


if __name__ == "__main__":
    main()
