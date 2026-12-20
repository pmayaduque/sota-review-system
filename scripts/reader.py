"""Reading commands for the documentary agent and the coordinator (section 6, 7; OP-14).

Several reading agents work in parallel, one batch of documents each. Each agent writes only
its own batch files, so no two agents write the same file; the coordinator merges them.

Usage (documentary agent, batch NN):
  python reader.py text RUN FILE PAGES                  # clean body text of file pages (RD-9)
  python reader.py add-quote RUN NN '<entry json>'      # checks the quote against the PDF, then saves it
  python reader.py doc-done RUN NN '<reading-log json>' # records the reading-log row; the document is done
  python reader.py status RUN NN                        # documents done and entries saved: where to resume

Usage (coordinator):
  python reader.py batches RUN N                        # splits documents/ into N batches by pages
  python reader.py merge RUN                            # numbers all batch entries into evidence/entries.jsonl
                                                        # and writes logs/reading_log.csv

Entry json for add-quote: question_id, file_name, file_pages, printed_pages (may be []), quote,
evidence, ocr (true only for quotes read with OCR). document_type and quartile come from the
bibliography; the entry id is given at merge.

add-quote refuses a quote that is not on the cited page(s) and says where it is, if it is
elsewhere in the file. An OCR quote is saved as needs_visual: the reviewer checks it on the image.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (CSV_COLUMNS, READING_MODES, normalise, read_csv, read_json,  # noqa: E402
                    read_jsonl, run_paths, write_csv, write_json, write_jsonl)
from pdf_tools import clean_document, parse_pages  # noqa: E402
from quote_match import check_entry  # noqa: E402
import state  # noqa: E402

READING_FIELDS = ["file_name", "total_pages", "reading_mode", "pages_read",
                  "section_selection_reason", "problems"]


def batch_dir(run) -> Path:
    return run_paths(run)["run"] / "evidence" / "batches"


def batch_files(run, nn: str) -> dict[str, Path]:
    d = batch_dir(run)
    return {"docs": d / f"docs_{nn}.json", "entries": d / f"entries_{nn}.jsonl",
            "reading": d / f"reading_{nn}.jsonl"}


# ---------------------------------------------------------------- agent commands
def clean_text(run, file_name: str, spec: str) -> str:
    doc = pymupdf.open(run_paths(run)["documents"] / file_name)
    c = clean_document(doc)
    out = []
    for p in parse_pages(spec, doc.page_count):
        out.append(f"===== file page {p} [{c['status'][p - 1]}] =====")
        out.append(c["pages"][p - 1])
    return "\n".join(out)


def add_quote(run, nn: str, entry: dict) -> dict:
    s = state.load_state(run)
    if s.get("verification_round", 0) >= 1:
        raise SystemExit("EV-8: the evidence set is closed")
    f = batch_files(run, nn)
    mine = read_json(f["docs"], default=[])
    if entry.get("file_name") not in mine:
        raise SystemExit(f"{entry.get('file_name')} is not in batch {nn}")
    missing = [k for k in ("question_id", "file_name", "file_pages", "quote", "evidence") if not entry.get(k)]
    if missing:
        raise SystemExit(f"entry is missing fields: {missing}")
    entry["file_pages"] = [int(p) for p in entry["file_pages"]]
    entry.setdefault("printed_pages", [])
    entry["ocr"] = bool(entry.get("ocr"))
    saved = read_jsonl(f["entries"])
    key = (entry["question_id"], entry["file_name"], normalise(entry["quote"]))
    if any((e["question_id"], e["file_name"], normalise(e["quote"])) == key for e in saved):
        return {"saved": False, "reason": "already saved (duplicate)"}
    res = check_entry({**entry, "entry_id": "new"}, run_paths(run)["documents"])
    if res["quote_check"] == "fail":
        return {"saved": False, "reason": res["reason"]}
    saved.append(entry)
    write_jsonl(f["entries"], saved)
    return {"saved": True, "check": res["quote_check"], "entries_in_batch": len(saved)}


def doc_done(run, nn: str, row: dict) -> dict:
    f = batch_files(run, nn)
    if row.get("file_name") not in read_json(f["docs"], default=[]):
        raise SystemExit(f"{row.get('file_name')} is not in batch {nn}")
    if row.get("reading_mode") not in READING_MODES:
        raise SystemExit(f"reading_mode must be one of {sorted(READING_MODES)}")
    rows = [r for r in read_jsonl(f["reading"]) if r["file_name"] != row["file_name"]]
    rows.append({k: row.get(k, "") for k in READING_FIELDS})
    write_jsonl(f["reading"], rows)
    return status(run, nn)


def status(run, nn: str) -> dict:
    f = batch_files(run, nn)
    docs = read_json(f["docs"], default=[])
    done = {r["file_name"] for r in read_jsonl(f["reading"])}
    ents = read_jsonl(f["entries"])
    return {"batch": nn, "documents": len(docs), "done": sorted(done),
            "next": next((d for d in docs if d not in done), None),
            "entries": len(ents),
            "entries_of_unfinished_docs": sum(e["file_name"] not in done for e in ents)}


# ---------------------------------------------------------------- coordinator commands
def make_batches(run, n: int) -> list[dict]:
    """Balance body pages (reference lists excluded) across n batches."""
    docs_dir = run_paths(run)["documents"]
    sizes = []
    for f in sorted(docs_dir.iterdir()):
        if f.suffix.lower() != ".pdf":
            continue
        c = clean_document(pymupdf.open(f))
        body = sum(st != "references" for st in c["status"])
        sizes.append((min(body, 40), f.name))  # long documents are read by sections (RD-3)
    sizes.sort(reverse=True)
    batches = [[0, []] for _ in range(n)]
    for w, name in sizes:
        b = min(batches, key=lambda x: x[0])
        b[0] += w
        b[1].append(name)
    out = []
    for i, (w, names) in enumerate(batches, 1):
        nn = f"{i:02d}"
        write_json(batch_files(run, nn)["docs"], names)
        out.append({"batch": nn, "documents": len(names), "weight_pages": w})
    return out


def merge(run) -> dict:
    p = run_paths(run)
    bib = {r["file_name"]: r for r in read_csv(p["bibliography"])}
    entries, reading = [], []
    for f in sorted(batch_dir(run).glob("entries_*.jsonl")):
        entries += read_jsonl(f)
    for f in sorted(batch_dir(run).glob("reading_*.jsonl")):
        reading += read_jsonl(f)
    if read_jsonl(p["entries"]):
        raise SystemExit("evidence/entries.jsonl already has entries: merge runs once")
    docs = sorted(x.name for x in p["documents"].iterdir() if x.suffix.lower() == ".pdf")
    unread = sorted(set(docs) - {r["file_name"] for r in reading})
    if unread:
        raise SystemExit(f"RD-1: documents without a reading-log row: {unread}")
    seen, n, yielded = set(), {}, {}
    for e in entries:
        key = (e["question_id"], e["file_name"], normalise(e["quote"]))
        if key in seen:
            continue
        seen.add(key)
        q = e["question_id"]
        n[q] = n.get(q, 0) + 1
        b = bib.get(e["file_name"], {})
        e = {**e, "entry_id": f"{q}-{n[q]:03d}", "document_type": b.get("document_type", ""),
             "quartile": b.get("quartile", "")}
        state.add_entry(run, e)
        yielded[e["file_name"]] = yielded.get(e["file_name"], 0) + 1
    rows = [{**r, "origin": bib.get(r["file_name"], {}).get("origin", ""),
             "yielded_evidence": "yes" if yielded.get(r["file_name"]) else "no", "in_references": ""}
            for r in reading]
    write_csv(p["reading_log"], rows, CSV_COLUMNS["reading_log"])
    return {"entries": sum(n.values()), "by_question": n, "documents": len(docs),
            "documents_without_entries": sorted(set(docs) - set(yielded))}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["text", "add-quote", "doc-done", "status", "batches", "merge"])
    ap.add_argument("run")
    ap.add_argument("args", nargs="*")
    a = ap.parse_args(argv)
    if a.cmd == "text":
        print(clean_text(a.run, a.args[0], a.args[1]))
        return
    if a.cmd == "add-quote":
        out = add_quote(a.run, a.args[0], json.loads(a.args[1]))
    elif a.cmd == "doc-done":
        out = doc_done(a.run, a.args[0], json.loads(a.args[1]))
    elif a.cmd == "status":
        out = status(a.run, a.args[0])
    elif a.cmd == "batches":
        out = make_batches(a.run, int(a.args[0]))
    else:
        out = merge(a.run)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
