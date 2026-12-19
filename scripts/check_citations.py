"""Citation checks for the answers (RA-8, AC-10) and the paper (WR-3, RS-2, AC-11).

Usage:
  python check_citations.py answers RUN_DIR [--fix]
  python check_citations.py paper RUN_DIR

answers: every entry id cited in answers/answers.md must be an accepted entry; each
question needs a Descriptive and a Discussion part. With --fix, invalid ids are removed
from the text (RA-8) and listed in the output. Writes answers/answer_citations.json
(entry ids and documents cited per question), used by select_references.py.

paper: every [@key] in paper/paper.md must be in paper/references.json and every
reference must be cited; the eight parts must be present; at most 100 references.
Exit code 1 when a check fails.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ENTRY_ID_RE, PAPER_KEY_RE, read_json, read_jsonl, run_paths, write_json  # noqa: E402

PAPER_PARTS = ["abstract", "keywords", "introduction", "methodology", "results", "conclusions", "references"]
MAX_REFERENCES = 100


def split_questions(md: str) -> dict[str, str]:
    parts = re.split(r"^##\s+(Q\d+)\b.*$", md, flags=re.M)
    return {parts[i]: parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def check_answers(run, fix: bool) -> dict:
    p = run_paths(run)
    md = p["answers"].read_text(encoding="utf-8")
    entries = {e["entry_id"]: e for e in read_jsonl(p["entries"])}
    accepted = {k for k, e in entries.items() if e["status"] == "accepted"}
    cited = set(ENTRY_ID_RE.findall(md))
    invalid = sorted(cited - accepted)
    if fix and invalid:
        for bad in invalid:
            md = re.sub(rf",\s*{bad}\b|\b{bad}\s*,\s*|\b{bad}\b", "", md)
        md = re.sub(r"\[\s*\]", "", md)
        p["answers"].write_text(md, encoding="utf-8")
    cfg = read_json(p["config"], default={})
    sections = split_questions(md)
    problems = []
    per_q = {}
    for q in [x["id"] for x in cfg.get("questions", [])] or sorted(sections):
        body = sections.get(q)
        if body is None:
            problems.append(f"{q}: no section")
            continue
        has_desc = re.search(r"^###\s+Descriptive", body, re.M)
        has_disc = re.search(r"^###\s+Discussion", body, re.M)
        if not has_disc:
            problems.append(f"{q}: no Discussion part")
        ids = sorted(set(ENTRY_ID_RE.findall(body)) & accepted)
        if not has_desc and ids:
            problems.append(f"{q}: evidence cited but no Descriptive part")
        per_q[q] = {"entry_ids": ids, "documents": sorted({entries[i]["file_name"] for i in ids})}
    write_json(p["run"] / "answers" / "answer_citations.json", per_q)
    ok = not problems and (fix or not invalid)
    return {"ok": ok, "invalid_ids": invalid, "removed": invalid if fix else [], "problems": problems}


def check_paper(run) -> dict:
    p = run_paths(run)
    md = p["paper"].read_text(encoding="utf-8")
    refs = read_json(p["references"], default=[])
    ref_keys = {r["doc_id"] for r in refs}
    body = md.split("\n# References")[0] if "\n# References" in md else md
    cited = set()
    for m in re.finditer(r"\[[^\]]*@[^\]]*\]", body):
        cited |= set(PAPER_KEY_RE.findall(m.group(0)))
    headings = [h.lower() for h in re.findall(r"^#{1,2}\s+(?:\d+\.?\s+)?(.+)$", md, re.M)]
    missing_parts = [part for part in PAPER_PARTS if not any(h.startswith(part) for h in headings)]
    problems = []
    if not re.match(r"^#\s+\S", md.strip()):
        problems.append("no title")
    if missing_parts:
        problems.append(f"missing parts: {missing_parts}")
    if len(refs) > MAX_REFERENCES:
        problems.append(f"{len(refs)} references (max {MAX_REFERENCES})")
    res = {"cited_not_in_references": sorted(cited - ref_keys),
           "references_not_cited": sorted(ref_keys - cited),
           "reference_count": len(refs), "problems": problems}
    res["ok"] = not (res["cited_not_in_references"] or res["references_not_cited"] or problems)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["answers", "paper"])
    ap.add_argument("run")
    ap.add_argument("--fix", action="store_true")
    a = ap.parse_args(argv)
    res = check_answers(a.run, a.fix) if a.what == "answers" else check_paper(a.run)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
