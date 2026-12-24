"""Reference selection (section 12: RS-1 to RS-10).

Usage:
  python select_references.py RUN_DIR [--methodological N]

Inputs: answers/answers.md, answers/answer_citations.json (from check_citations.py answers),
logs/bibliography.csv, evidence/entries.jsonl.
Output: paper/reference_selection.json with the selected doc_ids, the dropped ones, the
protected ones, the mix by type and quartile (RS-9) and any statement left uncited (RS-8).
Exit code 2 if protected references alone exceed the limit (RS-4): the writer stops.

Candidates are only documents whose accepted evidence is cited in the answers (RS-1);
documents with no used evidence are never forced in (RS-10). 100 is a maximum, not a target.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ENTRY_ID_RE, GREY_TYPES, QUARTILES, read_csv, read_json, read_jsonl, run_paths, write_json  # noqa: E402

MAX_REFERENCES = 100
MAX_METHODOLOGICAL = 3
MIN_PER_TYPE = 5


def category(doc_type: str) -> str:
    if doc_type in ("journal_article", "review_article"):
        return "journal_article"
    if doc_type in GREY_TYPES:
        return "grey_literature"
    return doc_type or "grey_literature"


def statements(answers_md: str, entries: dict) -> list[set[str]]:
    """Each bracketed citation group is one statement; returns the documents supporting it."""
    out = []
    for m in re.finditer(r"\[([^\]]*Q\d+-\d{3,}[^\]]*)\]", answers_md):
        docs = {entries[i]["file_name"] for i in ENTRY_ID_RE.findall(m.group(1)) if i in entries}
        if docs:
            out.append(docs)
    return out


def select(cands: list[dict], protected: set[str], limit: int) -> tuple[list[dict], str | None]:
    """cands: dicts with doc_id, file_name, category, quartile, entries, year."""
    if len(cands) <= limit:
        return cands, None
    prot = [c for c in cands if c["file_name"] in protected]
    if len(prot) > limit:
        return prot, f"{len(prot)} protected references exceed the limit of {limit} (RS-4)"
    chosen = {c["doc_id"]: c for c in prot}
    rest = [c for c in cands if c["doc_id"] not in chosen]

    def rank(c):
        if c["category"] == "journal_article":
            q = c.get("quartile") or "unranked"
            qi = QUARTILES.index(q) if q in QUARTILES else len(QUARTILES)
            return (qi, -c["entries"], -int(c.get("year") or 0))
        return (-c["entries"], -int(c.get("year") or 0))  # RS-7 (issuer standing is judged by the writer)

    cats = sorted({c["category"] for c in cands})
    total = len(cands)
    room = limit - len(chosen)
    # proportional quota per category, at least MIN_PER_TYPE or all of its candidates (RS-5)
    n_cat = {cat: sum(1 for c in cands if c["category"] == cat) for cat in cats}
    floor = {cat: min(MIN_PER_TYPE, n_cat[cat]) for cat in cats}
    quota = {cat: max(floor[cat], round(limit * n_cat[cat] / total)) for cat in cats}

    def fill(targets):
        nonlocal room
        for cat in cats:
            have = sum(1 for c in chosen.values() if c["category"] == cat)
            for c in sorted([c for c in rest if c["category"] == cat and c["doc_id"] not in chosen], key=rank):
                if have >= targets[cat] or room <= 0:
                    break
                chosen[c["doc_id"]] = c
                have += 1
                room -= 1

    fill(floor)   # every type present keeps its minimum first
    fill(quota)   # then its proportional share
    # fill any leftover room by overall rank, then trim if rounding overshot
    leftover = sorted([c for c in rest if c["doc_id"] not in chosen], key=rank)
    for c in leftover:
        if len(chosen) >= limit:
            break
        chosen[c["doc_id"]] = c
    if len(chosen) > limit:
        removable = sorted([c for c in chosen.values() if c["file_name"] not in protected], key=rank, reverse=True)
        for c in removable[: len(chosen) - limit]:
            del chosen[c["doc_id"]]
    return list(chosen.values()), None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--methodological", type=int, default=0)
    a = ap.parse_args(argv)
    if a.methodological > MAX_METHODOLOGICAL:
        raise SystemExit(f"at most {MAX_METHODOLOGICAL} methodological references (RS-2)")
    p = run_paths(a.run)
    entries = {e["entry_id"]: e for e in read_jsonl(p["entries"]) if e["status"] == "accepted"}
    md = p["answers"].read_text(encoding="utf-8")
    stmts = statements(md, entries)
    used_docs = set().union(*stmts) if stmts else set()
    protected = {next(iter(s)) for s in stmts if len(s) == 1}
    bib = {r["file_name"]: r for r in read_csv(p["bibliography"])}
    cands = []
    for f in sorted(used_docs):
        b = bib.get(f, {})
        cands.append({"doc_id": b.get("doc_id") or Path(f).stem, "file_name": f,
                      "category": category(b.get("document_type", "")),
                      "document_type": b.get("document_type", ""), "quartile": b.get("quartile", ""),
                      "year": b.get("year", "") or 0,
                      "entries": sum(1 for e in entries.values() if e["file_name"] == f)})
    limit = MAX_REFERENCES - a.methodological
    chosen, error = select(cands, protected, limit)
    chosen_files = {c["file_name"] for c in chosen}
    uncited = [sorted(s) for s in stmts if not (s & chosen_files)]
    mix: dict = {}
    for c in chosen:
        mix.setdefault(c["category"], 0)
        mix[c["category"]] += 1
    quartiles: dict = {}
    for c in chosen:
        if c["category"] == "journal_article":
            q = c.get("quartile") or "unranked"
            quartiles[q] = quartiles.get(q, 0) + 1
    result = {"limit": limit, "methodological": a.methodological, "candidates": len(cands),
              "selected": [c["doc_id"] for c in chosen],
              "dropped": [c["doc_id"] for c in cands if c["file_name"] not in chosen_files],
              "protected": sorted(protected), "mix_by_type": mix, "journal_quartiles": quartiles,
              "statements_left_uncited": uncited, "error": error}
    write_json(p["reference_selection"], result)
    print(json.dumps({k: v for k, v in result.items() if k not in ("selected", "dropped")}, indent=2))
    sys.exit(2 if error else 0)


if __name__ == "__main__":
    main()
